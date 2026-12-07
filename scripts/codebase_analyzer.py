#!/usr/bin/env python3
"""Deterministic codebase analyzer. It never calls an LLM or the network.

Every fact in the report comes from the file system, Python's ``ast`` module,
and fixed regular expressions. The same tree always produces the same report
and the same ``fingerprint``, so the output can be diffed, cached, and used as
a CI check.

    python scripts/codebase_analyzer.py                    # text report
    python scripts/codebase_analyzer.py --format json      # machine-readable
    python scripts/codebase_analyzer.py --format markdown --out docs/output/analysis.md
    python scripts/codebase_analyzer.py --check            # exit 1 on error findings
    python scripts/codebase_analyzer.py --prove-no-llm     # offline + determinism proof

Secrets: files that hold credentials (``.env``, ``config/jira.local.json``,
key files) are listed as skipped and never opened. A secret-like literal is
reported by file, line, and kind only. The value is never printed.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import socket
import sys
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

NOT_FOUND = "Not Found"

EXCLUDED_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "runs", "dist", "build", "htmlcov",
}
EXCLUDED_PATHS = {"docs/output"}
SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx")
SENSITIVE_NAMES = {"credentials.json", "id_rsa", "id_dsa", "id_ed25519", "id_ecdsa"}
SENSITIVE_PATHS = {"config/jira.local.json"}
ENV_ALLOWED = {".env.example", ".env.sample"}
MAX_FILE_BYTES = 1_000_000

LANGUAGES = {
    ".py": "Python", ".md": "Markdown", ".mdc": "Markdown", ".json": "JSON",
    ".html": "HTML", ".js": "JavaScript", ".css": "CSS", ".yml": "YAML",
    ".yaml": "YAML", ".toml": "TOML", ".txt": "Text",
}
CODE_LANGUAGES = {"Python", "HTML", "JavaScript", "CSS"}

COMPLEXITY_LIMIT = 10
FUNCTION_LENGTH_LIMIT = 60
SEVERITY_RANK = {"error": 0, "warning": 1, "info": 2}

MARKER = re.compile(r"(?:#|//|<!--)\s*(TODO|FIXME|HACK|XXX)\b")
SECRET_PATTERNS = (
    ("atlassian-api-token", re.compile(r"ATATT[0-9A-Za-z_\-=]{10,}")),
    ("aws-access-key-id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private-key-block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("bearer-token", re.compile(r"(?i)\bbearer\s+[0-9A-Za-z._\-]{20,}")),
    (
        "assigned-secret",
        re.compile(
            r"""(?ix)\b(api[_-]?token|api[_-]?key|password|secret)\b["']?\s*[:=]\s*["']([^"'\s]{8,})["']"""
        ),
    ),
)
PLACEHOLDER = re.compile(
    r"(?i)^(<.*>|your[-_ ].*|example.*|.*\.\.\.|.*-value|.*(dummy|fake|sample).*|changeme|placeholder|x{4,}|\*{4,})$"
)

NETWORK_CLIENT_MODULES = (
    "openai", "anthropic", "cohere", "litellm", "langchain", "requests",
    "httpx", "urllib3", "aiohttp", "http.client", "urllib.request",
)

STDLIB_FALLBACK = {
    "__future__", "argparse", "ast", "base64", "collections", "contextlib",
    "dataclasses", "datetime", "functools", "hashlib", "http", "importlib",
    "io", "itertools", "json", "os", "pathlib", "re", "shutil", "socket",
    "subprocess", "sys", "tempfile", "textwrap", "time", "typing", "unittest",
    "urllib", "uuid", "zipfile",
}

SDLC_GATES = (
    ("1 Requirements", "artifacts/requirements-agent/requirements.md"),
    ("2 Architecture", "artifacts/architect/architecture.md"),
    ("3 Design review", "artifacts/design-reviewer/design-review.md"),
    ("4 Implementation plan", "artifacts/planner/impl-plan.md"),
    ("6 Code review", "artifacts/code-reviewer/code-review.md"),
    ("7 Verify", "artifacts/verifier/verification-report.md"),
    ("8 Pull request", "artifacts/release-agent/pull-request.md"),
)


# ---------------------------------------------------------------- discovery

def is_sensitive(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1].lower()
    if name.startswith(".env") and name not in ENV_ALLOWED:
        return True
    return rel in SENSITIVE_PATHS or name in SENSITIVE_NAMES or name.endswith(SENSITIVE_SUFFIXES)


def discover(root: Path) -> Tuple[List[str], List[str]]:
    """Return (readable relative paths, sensitive relative paths), both sorted."""
    readable: List[str] = []
    sensitive: List[str] = []
    for current, dirs, files in os.walk(root):
        here = Path(current).relative_to(root).as_posix()
        dirs[:] = sorted(
            d for d in dirs
            if d not in EXCLUDED_DIRS and (f"{here}/{d}" if here != "." else d) not in EXCLUDED_PATHS
        )
        for name in sorted(files):
            rel = name if here == "." else f"{here}/{name}"
            (sensitive if is_sensitive(rel) else readable).append(rel)
    return sorted(readable), sorted(sensitive)


def read_text(path: Path) -> Optional[str]:
    """Return the file text, or None for a binary or oversized file."""
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:1024]:
        return None
    return data.decode("utf-8", errors="replace")


# ------------------------------------------------------------ python (ast)

def stdlib_names() -> Set[str]:
    return set(getattr(sys, "stdlib_module_names", STDLIB_FALLBACK)) | {"__future__"}


def imported_roots(tree: ast.AST) -> Set[str]:
    roots: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def complexity(func: ast.AST) -> int:
    """Cyclomatic complexity of one function body. Nested defs count on their own."""
    score = 1
    stack = list(ast.iter_child_nodes(func))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp)):
            score += 1
        elif isinstance(node, ast.BoolOp):
            score += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            score += 1 + len(node.ifs)
        stack.extend(ast.iter_child_nodes(node))
    return score


def collect_functions(tree: ast.Module) -> List[dict]:
    found: List[dict] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qualname = f"{prefix}{child.name}"
                found.append({
                    "name": qualname,
                    "line": child.lineno,
                    "length": (child.end_lineno or child.lineno) - child.lineno + 1,
                    "args": len(child.args.args) + len(child.args.kwonlyargs),
                    "complexity": complexity(child),
                    "documented": ast.get_docstring(child) is not None,
                    "public": not child.name.startswith("_"),
                })
                visit(child, f"{qualname}.")
            elif isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.")
            else:
                visit(child, prefix)

    visit(tree, "")
    return found


def collect_classes(tree: ast.Module) -> List[dict]:
    return [
        {"name": node.name, "line": node.lineno, "documented": ast.get_docstring(node) is not None}
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
    ]


def string_constant(node: ast.AST) -> Optional[str]:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def name_equals_constant(clause: ast.AST) -> Optional[Tuple[str, str]]:
    """Read ``name == "literal"`` into (name, literal)."""
    if not (isinstance(clause, ast.Compare) and len(clause.ops) == 1 and isinstance(clause.ops[0], ast.Eq)):
        return None
    value = string_constant(clause.comparators[0])
    if isinstance(clause.left, ast.Name) and value is not None:
        return clause.left.id, value
    return None


def path_string_call(clause: ast.AST) -> Optional[Tuple[str, str]]:
    """Read ``path.startswith("x")`` or ``path.endswith("x")`` into (attribute, literal)."""
    if not (isinstance(clause, ast.Call) and isinstance(clause.func, ast.Attribute) and len(clause.args) == 1):
        return None
    owner, value = clause.func.value, string_constant(clause.args[0])
    if isinstance(owner, ast.Name) and owner.id == "path" and value is not None:
        return clause.func.attr, value
    return None


def route_from_test(test: ast.AST) -> Optional[Tuple[str, str]]:
    """Read ``method == "X" and path == "/y"`` style dispatch into (method, path)."""
    clauses = test.values if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And) else [test]
    compared = dict(pair for pair in map(name_equals_constant, clauses) if pair)
    calls = dict(pair for pair in map(path_string_call, clauses) if pair)
    method, equal = compared.get("method"), compared.get("path")
    if method is None:
        return None
    if equal is not None:
        return method, equal
    if "startswith" in calls or "endswith" in calls:
        return method, f"{calls.get('startswith', '')}*{calls.get('endswith', '')}"
    return None


def collect_routes(tree: ast.Module) -> List[dict]:
    routes = []
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            route = route_from_test(node.test)
            if route:
                routes.append({"method": route[0], "path": route[1], "line": node.lineno})
    return sorted(routes, key=lambda r: (r["line"], r["method"], r["path"]))


def swallowed_exceptions(tree: ast.Module) -> List[int]:
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            broad = node.type is None or (isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"})
            if broad and all(isinstance(stmt, ast.Pass) for stmt in node.body):
                lines.append(node.lineno)
    return sorted(lines)


def count_tests(tree: ast.Module) -> int:
    return sum(
        1 for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")
    )


def analyze_python(rel: str, text: str) -> dict:
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as error:
        return {"syntax_error": {"line": error.lineno or 0, "message": error.msg}}
    return {
        "docstring": ast.get_docstring(tree) is not None,
        "classes": collect_classes(tree),
        "functions": collect_functions(tree),
        "routes": collect_routes(tree),
        "imports": sorted(imported_roots(tree)),
        "swallowed_exceptions": swallowed_exceptions(tree),
        "tests": count_tests(tree),
    }


# -------------------------------------------------------------- text scans

def line_counts(text: str, language: str) -> dict:
    lines = text.splitlines()
    blank = sum(1 for line in lines if not line.strip())
    comment = sum(1 for line in lines if language == "Python" and line.strip().startswith("#"))
    return {"lines": len(lines), "blank": blank, "code": len(lines) - blank - comment}


def scan_markers(text: str) -> List[dict]:
    return [
        {"line": number, "marker": match.group(1)}
        for number, line in enumerate(text.splitlines(), 1)
        for match in [MARKER.search(line)] if match
    ]


def scan_secrets(text: str) -> List[dict]:
    """Report file position and kind only. The matched value is never kept."""
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        for kind, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if not match:
                continue
            value = match.group(match.lastindex) if kind == "assigned-secret" else match.group(0)
            if kind == "assigned-secret" and PLACEHOLDER.match(value):
                continue
            hits.append({"line": number, "kind": kind})
            break
    return hits


# ------------------------------------------------------------- aggregation

def local_roots(paths: Iterable[str]) -> Set[str]:
    roots: Set[str] = set()
    for rel in paths:
        if rel.endswith(".py"):
            parts = rel[:-3].split("/")
            roots.add(parts[-1])
            roots.update(parts[1:2] if parts[0] == "src" and len(parts) > 2 else [])
    return roots


def is_test_file(rel: str) -> bool:
    return rel.startswith("tests/")


def untested_modules(files: Dict[str, dict], texts: Dict[str, str]) -> List[str]:
    """Modules whose name never appears in any file under tests/ (name reference)."""
    test_text = "\n".join(text for rel, text in sorted(texts.items()) if is_test_file(rel))
    missing = []
    for rel in sorted(files):
        if not rel.endswith(".py") or is_test_file(rel) or "syntax_error" in files[rel]:
            continue
        stem = rel[:-3].rsplit("/", 1)[-1]
        if stem in {"__init__", "__main__"}:
            continue
        if not re.search(rf"\b{re.escape(stem)}\b", test_text):
            missing.append(rel)
    return missing


def build_findings(files: Dict[str, dict], untested: List[str], third_party: Dict[str, List[str]]) -> List[dict]:
    findings: List[dict] = []

    def add(rule: str, severity: str, rel: str, line: int, message: str) -> None:
        findings.append({"rule": rule, "severity": severity, "file": rel, "line": line, "message": message})

    for rel, info in files.items():
        if "syntax_error" in info:
            err = info["syntax_error"]
            add("CA-SYN-1", "error", rel, err["line"], f"Syntax error: {err['message']}")
        for hit in info.get("secrets", []):
            add("CA-SEC-1", "error", rel, hit["line"], f"Secret-like literal ({hit['kind']}). Value not shown.")
        for line in info.get("swallowed_exceptions", []):
            add("CA-ERR-1", "warning", rel, line, "Broad except that only passes hides the failure.")
        for func in info.get("functions", []):
            if func["complexity"] > COMPLEXITY_LIMIT:
                add("CA-CX-1", "warning", rel, func["line"],
                    f"{func['name']} has complexity {func['complexity']} (limit {COMPLEXITY_LIMIT}).")
            if func["length"] > FUNCTION_LENGTH_LIMIT:
                add("CA-LEN-1", "warning", rel, func["line"],
                    f"{func['name']} is {func['length']} lines (limit {FUNCTION_LENGTH_LIMIT}).")
        for marker in info.get("markers", []):
            add("CA-MARK-1", "info", rel, marker["line"], f"{marker['marker']} marker left in code.")
    for rel in untested:
        add("CA-TEST-1", "warning", rel, 1, "No file under tests/ mentions this module by name.")
    for package, users in sorted(third_party.items()):
        add("CA-DEP-1", "info", users[0], 1, f"Third-party import '{package}' used by {len(users)} file(s).")
    return sorted(findings, key=lambda f: (SEVERITY_RANK[f["severity"]], f["file"], f["line"], f["rule"]))


def sdlc_status(root: Path) -> dict:
    agents_dir = root / ".cursor" / "agents"
    agents = sorted(p.stem for p in agents_dir.glob("*.md")) if agents_dir.is_dir() else []
    return {
        "gates": [{"step": name, "artifact": rel, "present": (root / rel).is_file()} for name, rel in SDLC_GATES],
        "agents": agents,
    }


def summarize(files: Dict[str, dict], languages: Dict[str, dict], findings: List[dict]) -> dict:
    functions = [f for info in files.values() for f in info.get("functions", [])]
    classes = [c for info in files.values() for c in info.get("classes", [])]
    public = [f for f in functions if f["public"]] + classes
    documented = sum(1 for item in public if item["documented"])
    worst = max(functions, key=lambda f: (f["complexity"], f["name"]), default=None)
    return {
        "files": len(files),
        "lines": sum(v["lines"] for v in languages.values()),
        "python_functions": len(functions),
        "python_classes": len(classes),
        "tests": sum(info.get("tests", 0) for info in files.values()),
        "docstring_coverage_pct": round(100 * documented / len(public), 1) if public else None,
        "max_complexity": worst["complexity"] if worst else None,
        "findings": {sev: sum(1 for f in findings if f["severity"] == sev) for sev in SEVERITY_RANK},
    }


def fingerprint(report: dict) -> str:
    body = {k: v for k, v in report.items() if k != "fingerprint"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def analyze(root: Path) -> dict:
    root = Path(root).resolve()
    readable, sensitive = discover(root)
    files: Dict[str, dict] = {}
    texts: Dict[str, str] = {}
    languages: Dict[str, dict] = {}
    binary: List[str] = []

    for rel in readable:
        text = read_text(root / rel)
        if text is None:
            binary.append(rel)
            continue
        language = LANGUAGES.get(Path(rel).suffix.lower(), "Other")
        counts = line_counts(text, language)
        info = dict(counts, language=language)
        if language == "Python":
            info.update(analyze_python(rel, text))
        if language in CODE_LANGUAGES:
            info["markers"] = scan_markers(text)
        info["secrets"] = scan_secrets(text)
        files[rel], texts[rel] = info, text
        bucket = languages.setdefault(language, {"files": 0, "lines": 0, "code": 0})
        bucket["files"] += 1
        bucket["lines"] += counts["lines"]
        bucket["code"] += counts["code"]

    local, stdlib = local_roots(readable), stdlib_names()
    third_party: Dict[str, List[str]] = {}
    for rel, info in files.items():
        for name in info.get("imports", []):
            if name not in stdlib and name not in local:
                third_party.setdefault(name, []).append(rel)

    untested = untested_modules(files, texts)
    findings = build_findings(files, untested, {k: sorted(v) for k, v in third_party.items()})
    routes = [
        {"file": rel, **route}
        for rel, info in sorted(files.items()) for route in info.get("routes", [])
    ]
    test_files = {
        rel: {"tests": info["tests"]} for rel, info in sorted(files.items())
        if is_test_file(rel) and info.get("tests")
    }
    report = {
        "analyzer": {"name": "codebase_analyzer", "llm_calls": 0, "network_calls": 0, "mode": "deterministic"},
        "root": root.name,
        "summary": summarize(files, languages, findings),
        "languages": dict(sorted(languages.items())),
        "skipped": {"sensitive_not_opened": sensitive, "binary_or_oversized": binary},
        "routes": routes,
        "tests": test_files,
        "untested_modules": untested,
        "third_party_imports": {k: sorted(v) for k, v in sorted(third_party.items())},
        "sdlc": sdlc_status(root),
        "findings": findings,
        "files": {
            rel: {k: v for k, v in info.items() if k in {"language", "lines", "blank", "code", "functions", "classes"}}
            for rel, info in sorted(files.items())
        },
    }
    report["fingerprint"] = fingerprint(report)
    return report


# --------------------------------------------------------------- rendering

def table(headers: List[str], rows: List[List[str]], markdown: bool) -> List[str]:
    if markdown:
        lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        return lines + ["| " + " | ".join(row) + " |" for row in rows]
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *rows)] if rows else [len(h) for h in headers]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    return [fmt.format(*headers), fmt.format(*("-" * w for w in widths))] + [fmt.format(*row) for row in rows]


def render(report: dict, fmt: str) -> str:
    if fmt == "json":
        return json.dumps(report, indent=2, sort_keys=True) + "\n"
    md = fmt == "markdown"
    head = (lambda text: f"\n## {text}\n") if md else (lambda text: f"\n{text}\n{'=' * len(text)}")
    s = report["summary"]
    out = [f"# Codebase analysis: {report['root']}" if md else f"Codebase analysis: {report['root']}"]
    out.append("Deterministic run. LLM calls: 0. Network calls: 0.")
    out.append(f"Fingerprint: {report['fingerprint']}")

    out.append(head("Summary"))
    coverage = NOT_FOUND if s["docstring_coverage_pct"] is None else f"{s['docstring_coverage_pct']}%"
    out += table(["Metric", "Value"], [
        ["Files analyzed", str(s["files"])], ["Lines", str(s["lines"])],
        ["Python classes", str(s["python_classes"])], ["Python functions", str(s["python_functions"])],
        ["Test functions", str(s["tests"])], ["Docstring coverage (public)", coverage],
        ["Highest complexity", NOT_FOUND if s["max_complexity"] is None else str(s["max_complexity"])],
        ["Findings (error/warning/info)", "{error}/{warning}/{info}".format(**s["findings"])],
    ], md)

    out.append(head("Languages"))
    out += table(["Language", "Files", "Lines", "Code"], [
        [name, str(v["files"]), str(v["lines"]), str(v["code"])] for name, v in report["languages"].items()
    ], md)

    out.append(head("HTTP routes (read from code)"))
    out += table(["Method", "Path", "Location"], [
        [r["method"], r["path"], f"{r['file']}:{r['line']}"] for r in report["routes"]
    ], md) if report["routes"] else [NOT_FOUND]

    out.append(head("SDLC gates (file presence)"))
    out += table(["Step", "Artifact", "Present"], [
        [g["step"], g["artifact"], "yes" if g["present"] else "no"] for g in report["sdlc"]["gates"]
    ], md)
    out.append("Sub-agents: " + (", ".join(report["sdlc"]["agents"]) or NOT_FOUND))

    out.append(head("Skipped"))
    sensitive = report["skipped"]["sensitive_not_opened"]
    out.append("Sensitive files not opened: " + (", ".join(sensitive) if sensitive else "none"))
    out.append(f"Binary or oversized files: {len(report['skipped']['binary_or_oversized'])}")

    out.append(head("Findings"))
    if report["findings"]:
        out += table(["Severity", "Rule", "Location", "Message"], [
            [f["severity"], f["rule"], f"{f['file']}:{f['line']}", f["message"]] for f in report["findings"]
        ], md)
    else:
        out.append("None")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- proof

class NetworkBlocked(RuntimeError):
    """Raised if analysis ever tries to open a network connection."""


def own_imports(path: Path) -> List[str]:
    return sorted(imported_roots(ast.parse(path.read_text(encoding="utf-8"))))


def run_proof(root: Path, analyzer: Optional[Callable[[Path], dict]] = None) -> Tuple[bool, List[str]]:
    """Analyze twice with every socket entry point blocked, then report evidence."""
    run = analyzer or analyze
    attempts: List[str] = []

    def blocked(name: str):
        def guard(*_args, **_kwargs):
            attempts.append(name)
            raise NetworkBlocked(f"{name} blocked: the analyzer must not use the network")
        return guard

    targets = [(socket.socket, "connect"), (socket.socket, "connect_ex"), (socket, "create_connection"), (socket, "getaddrinfo")]
    already_loaded = set(sys.modules)
    saved = [(owner, attr, vars(owner).get(attr)) for owner, attr in targets]
    for owner, attr in targets:
        setattr(owner, attr, blocked(f"socket.{attr}"))
    try:
        first, second = run(root), run(root)
    finally:
        for owner, attr, original in saved:
            if original is None:
                delattr(owner, attr)
            else:
                setattr(owner, attr, original)

    stdlib = stdlib_names()
    foreign = [name for name in own_imports(Path(__file__)) if name not in stdlib]
    loaded = [name for name in NETWORK_CLIENT_MODULES if name in sys.modules and name not in already_loaded]
    checks = [
        ("analyzer imports only the standard library", not foreign, ", ".join(foreign) or "none outside stdlib"),
        ("no LLM or HTTP client module loaded by the analysis", not loaded, ", ".join(loaded) or "none loaded"),
        ("network calls attempted while blocked", not attempts, f"{len(attempts)} attempted"),
        ("run 1 and run 2 are byte-identical", first == second, f"{first['fingerprint'][:16]} vs {second['fingerprint'][:16]}"),
        ("report declares zero LLM calls", first["analyzer"]["llm_calls"] == 0, "llm_calls = 0"),
    ]
    lines = ["No-LLM proof", "============"]
    for label, ok, detail in checks:
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {label}: {detail}")
    passed = all(ok for _, ok, _ in checks)
    lines.append(f"Fingerprint: {first['fingerprint']}")
    lines.append("RESULT: PASS - deterministic, offline, no model involved" if passed else "RESULT: FAIL")
    return passed, lines


# --------------------------------------------------------------------- cli

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic codebase analyzer. No LLM, no network.")
    parser.add_argument("--root", default=".", help="repository root to analyze (default: current directory)")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    parser.add_argument("--out", help="write the report to this file instead of stdout")
    parser.add_argument("--check", action="store_true", help="exit 1 when a finding reaches --fail-on")
    parser.add_argument("--fail-on", choices=tuple(SEVERITY_RANK), default="error")
    parser.add_argument("--prove-no-llm", action="store_true", help="show offline and determinism evidence")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"error: --root {args.root!r} is not a directory", file=sys.stderr)
        return 2
    if args.prove_no_llm:
        passed, lines = run_proof(root)
        print("\n".join(lines))
        return 0 if passed else 1

    report = analyze(root)
    text = render(report, args.format)
    if args.out:
        target = Path(args.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {args.format} report to {target.as_posix()} (fingerprint {report['fingerprint'][:16]})")
    else:
        sys.stdout.write(text)

    if args.check:
        limit = SEVERITY_RANK[args.fail_on]
        return 1 if any(SEVERITY_RANK[f["severity"]] <= limit for f in report["findings"]) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
