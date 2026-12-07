import ast
import contextlib
import importlib.util
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "codebase_analyzer.py"


def load_analyzer():
    spec = importlib.util.spec_from_file_location("codebase_analyzer", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analyzer = load_analyzer()

# Built from pieces so this test file does not itself look like a leaked token.
FAKE_ATLASSIAN_TOKEN = "ATA" + "TT" + "3xFfGF0abcdefghij1234567890"


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def sample_repo(root: Path) -> None:
    write(root, "src/pkg/__init__.py", '"""Package."""\n')
    write(root, "src/pkg/app.py", (
        '"""App."""\n'
        "import json\n"
        "import requests\n\n\n"
        "class App:\n"
        '    """The app."""\n\n'
        "    def handle(self, method, target):\n"
        '        path = target\n'
        '        if method == "GET" and path == "/api/items":\n'
        "            return 200\n"
        '        if method == "POST" and path.startswith("/api/items/") and path.endswith("/done"):\n'
        "            return 200\n"
        "        return 404\n\n\n"
        "def risky():\n"
        "    try:\n"
        "        return json.loads('{}')\n"
        "    except Exception:\n"
        "        pass\n\n\n"
        "def busy(a):\n"
        + "".join(f"    if a == {i}:\n        return {i}\n" for i in range(12))
        + "    return -1\n"
    ))
    write(root, "src/pkg/orphan.py", "# TO" + "DO wire this up\nVALUE = 1\n")
    write(root, "tests/test_app.py", "import unittest\n\nfrom pkg.app import App\n\n\nclass T(unittest.TestCase):\n    def test_one(self):\n        App()\n")


class DeterminismTests(unittest.TestCase):
    def test_same_tree_gives_identical_report_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as directory:
            sample_repo(Path(directory))
            first = analyzer.analyze(Path(directory))
            second = analyzer.analyze(Path(directory))
        self.assertEqual(first, second)
        self.assertEqual(first["fingerprint"], second["fingerprint"])
        self.assertEqual(len(first["fingerprint"]), 64)

    def test_fingerprint_changes_when_a_file_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample_repo(root)
            before = analyzer.analyze(root)["fingerprint"]
            write(root, "src/pkg/orphan.py", "VALUE = 2\n")
            self.assertNotEqual(before, analyzer.analyze(root)["fingerprint"])

    def test_report_holds_no_timestamp_or_absolute_path(self):
        with tempfile.TemporaryDirectory() as directory:
            sample_repo(Path(directory))
            text = json.dumps(analyzer.analyze(Path(directory)))
            self.assertNotIn(directory, text)
            self.assertNotIn("T00:", text)

    def test_json_output_round_trips(self):
        with tempfile.TemporaryDirectory() as directory:
            sample_repo(Path(directory))
            report = analyzer.analyze(Path(directory))
        self.assertEqual(json.loads(analyzer.render(report, "json")), report)


class NoLlmNoNetworkTests(unittest.TestCase):
    def test_analyzer_imports_only_the_standard_library(self):
        foreign = [n for n in analyzer.own_imports(SCRIPT) if n not in analyzer.stdlib_names()]
        self.assertEqual(foreign, [])

    def test_no_network_client_name_is_imported_by_the_analyzer(self):
        names = set(analyzer.own_imports(SCRIPT))
        self.assertFalse(names & {"openai", "anthropic", "requests", "httpx", "urllib3", "aiohttp"})
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        imported = [
            alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
        ]
        self.assertNotIn("urllib.request", imported)
        self.assertNotIn("http.client", imported)

    def test_proof_passes_and_restores_the_socket_functions(self):
        before = (vars(socket.socket).get("connect"), socket.create_connection, socket.getaddrinfo)
        with tempfile.TemporaryDirectory() as directory:
            sample_repo(Path(directory))
            passed, lines = analyzer.run_proof(Path(directory))
        self.assertTrue(passed, "\n".join(lines))
        self.assertIn("RESULT: PASS", lines[-1])
        self.assertEqual(before, (vars(socket.socket).get("connect"), socket.create_connection, socket.getaddrinfo))

    def test_proof_fails_when_the_analysis_touches_the_network(self):
        def leaky(root):
            socket.create_connection(("example.invalid", 80))

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(analyzer.NetworkBlocked):
                analyzer.run_proof(Path(directory), analyzer=leaky)
        self.assertNotIn("blocked", getattr(socket.create_connection, "__name__", ""))

    def test_proof_fails_when_two_runs_differ(self):
        runs = []

        def drifting(root):
            runs.append(1)
            return {"analyzer": {"llm_calls": 0}, "fingerprint": f"{len(runs):064d}"}

        with tempfile.TemporaryDirectory() as directory:
            passed, lines = analyzer.run_proof(Path(directory), analyzer=drifting)
        self.assertFalse(passed)
        self.assertIn("RESULT: FAIL", lines[-1])


class FactExtractionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        sample_repo(self.root)
        self.report = analyzer.analyze(self.root)

    def tearDown(self):
        self.directory.cleanup()

    def rules(self):
        return {(f["rule"], f["file"]) for f in self.report["findings"]}

    def test_routes_are_read_from_the_dispatch_code(self):
        found = {(r["method"], r["path"]) for r in self.report["routes"]}
        self.assertEqual(found, {("GET", "/api/items"), ("POST", "/api/items/*/done")})

    def test_third_party_import_is_reported_and_stdlib_and_local_are_not(self):
        self.assertEqual(list(self.report["third_party_imports"]), ["requests"])

    def test_swallowed_exception_and_complexity_are_findings(self):
        self.assertIn(("CA-ERR-1", "src/pkg/app.py"), self.rules())
        self.assertIn(("CA-CX-1", "src/pkg/app.py"), self.rules())

    def test_module_never_named_in_tests_is_reported(self):
        self.assertEqual(self.report["untested_modules"], ["src/pkg/orphan.py"])

    def test_marker_is_reported_as_info(self):
        marker = [f for f in self.report["findings"] if f["rule"] == "CA-MARK-1"]
        self.assertEqual([(f["file"], f["line"], f["severity"]) for f in marker], [("src/pkg/orphan.py", 1, "info")])

    def test_test_functions_are_counted(self):
        self.assertEqual(self.report["tests"], {"tests/test_app.py": {"tests": 1}})

    def test_findings_are_sorted_errors_first(self):
        ranks = [analyzer.SEVERITY_RANK[f["severity"]] for f in self.report["findings"]]
        self.assertEqual(ranks, sorted(ranks))


class SecretHandlingTests(unittest.TestCase):
    def test_sensitive_files_are_listed_and_never_opened(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, ".env", f"TOKEN={FAKE_ATLASSIAN_TOKEN}\n")
            write(root, ".env.example", "TOKEN=\n")
            write(root, "config/jira.local.json", '{"apiToken": "' + FAKE_ATLASSIAN_TOKEN + '"}')
            write(root, "deploy.pem", "-----BEGIN " + "PRIVATE KEY-----\n")
            report = analyzer.analyze(root)
        skipped = report["skipped"]["sensitive_not_opened"]
        self.assertEqual(skipped, [".env", "config/jira.local.json", "deploy.pem"])
        self.assertIn(".env.example", report["files"])
        self.assertEqual([f for f in report["findings"] if f["rule"] == "CA-SEC-1"], [])

    def test_secret_literal_is_reported_without_its_value(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "notes.md", f"token: {FAKE_ATLASSIAN_TOKEN}\n")
            report = analyzer.analyze(root)
            rendered = analyzer.render(report, "text") + analyzer.render(report, "json")
        hits = [f for f in report["findings"] if f["rule"] == "CA-SEC-1"]
        self.assertEqual([(h["file"], h["line"], h["severity"]) for h in hits], [("notes.md", 1, "error")])
        self.assertNotIn(FAKE_ATLASSIAN_TOKEN, rendered)

    def test_placeholder_values_are_not_flagged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "example.json", '{"apiToken": "<your-token-here>", "password": "changeme"}\n')
            self.assertEqual(analyzer.analyze(root)["findings"], [])


class EdgeCaseTests(unittest.TestCase):
    def test_empty_directory_reports_not_found_instead_of_guessing(self):
        with tempfile.TemporaryDirectory() as directory:
            report = analyzer.analyze(Path(directory))
            text = analyzer.render(report, "text")
        self.assertIsNone(report["summary"]["docstring_coverage_pct"])
        self.assertIsNone(report["summary"]["max_complexity"])
        self.assertEqual(report["routes"], [])
        self.assertIn(analyzer.NOT_FOUND, text)

    def test_syntax_error_is_an_error_finding_not_a_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            write(Path(directory), "broken.py", "def (:\n")
            report = analyzer.analyze(Path(directory))
        self.assertEqual([(f["rule"], f["severity"]) for f in report["findings"]], [("CA-SYN-1", "error")])

    def test_binary_file_is_skipped_not_read(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "logo.png").write_bytes(b"\x89PNG\x00\x00data")
            report = analyzer.analyze(Path(directory))
        self.assertEqual(report["skipped"]["binary_or_oversized"], ["logo.png"])
        self.assertEqual(report["files"], {})

    def test_excluded_directories_are_not_walked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, ".git/config", "x")
            write(root, "runs/run-1.json", "{}")
            write(root, "docs/output/report.md", "x")
            write(root, "kept.md", "x\n")
            self.assertEqual(list(analyzer.analyze(root)["files"]), ["kept.md"])


class CommandLineTests(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = analyzer.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_bad_root_is_rejected_with_a_clear_error(self):
        code, _, err = self.run_main("--root", str(ROOT / "does-not-exist"))
        self.assertEqual(code, 2)
        self.assertIn("is not a directory", err)

    def test_bad_format_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            analyzer.parse_args(["--format", "xml"])
        self.assertEqual(raised.exception.code, 2)

    def test_check_exits_1_on_an_error_finding_and_0_when_clean(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "ok.py", '"""Ok."""\nVALUE = 1\n')
            self.assertEqual(self.run_main("--root", directory, "--check")[0], 0)
            write(root, "broken.py", "def (:\n")
            self.assertEqual(self.run_main("--root", directory, "--check")[0], 1)

    def test_fail_on_warning_is_stricter_than_the_default(self):
        with tempfile.TemporaryDirectory() as directory:
            write(Path(directory), "a.py", "try:\n    pass\nexcept Exception:\n    pass\n")
            self.assertEqual(self.run_main("--root", directory, "--check")[0], 0)
            self.assertEqual(self.run_main("--root", directory, "--check", "--fail-on", "warning")[0], 1)

    def test_out_writes_the_report_to_a_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "a.py", '"""A."""\n')
            target = root / "reports" / "analysis.md"
            code, out, _ = self.run_main("--root", directory, "--format", "markdown", "--out", str(target))
            self.assertEqual(code, 0)
            self.assertIn("| Metric | Value |", target.read_text(encoding="utf-8"))
            self.assertIn("Wrote markdown report", out)

    def test_prove_no_llm_exits_0_on_the_real_repository(self):
        code, out, _ = self.run_main("--root", str(ROOT), "--prove-no-llm")
        self.assertEqual(code, 0, out)
        self.assertIn("RESULT: PASS", out)


class RepositoryReportTests(unittest.TestCase):
    def test_hold_shelf_routes_are_found_in_the_real_server(self):
        report = analyzer.analyze(ROOT)
        found = {(r["method"], r["path"]) for r in report["routes"]}
        self.assertIn(("GET", "/api/holds"), found)
        self.assertIn(("POST", "/api/holds/*/pickup"), found)

    def test_real_repository_has_no_secret_like_literal(self):
        report = analyzer.analyze(ROOT)
        self.assertEqual([f for f in report["findings"] if f["rule"] == "CA-SEC-1"], [])


if __name__ == "__main__":
    unittest.main()
