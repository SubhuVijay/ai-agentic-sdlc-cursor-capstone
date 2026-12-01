"""Local hold-shelf page and API. The standard library is the only dependency."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from holdshelf.catalog import Catalog

STATIC = Path(__file__).resolve().parent / "static" / "index.html"
HOST = "127.0.0.1"
PORT = 8765

DEFAULT_WINDOW_DAYS = 7
MAX_WINDOW_DAYS = 365
MAX_WINDOW_TEXT_LENGTH = 10
WINDOW_PATTERN = re.compile(r"-?[0-9]+")
WINDOW_ERROR = "window must be a whole number from 1 to 365."


class ShelfApp:
    def __init__(
        self,
        catalog: Catalog | None = None,
        today: date | Callable[[], date] | None = None,
    ) -> None:
        self.catalog = catalog if catalog is not None else Catalog()
        self._today = date.today if today is None else today

    def _current_today(self) -> date:
        """Resolve today once for a request: a fixed date or a callable."""
        return self._today() if callable(self._today) else self._today

    @staticmethod
    def _parse_window(query: str) -> tuple[int | None, str | None]:
        """Return (window, None) for a valid query, or (None, fixed message) for any bad one."""
        values = parse_qs(query, keep_blank_values=True).get("window")
        if values is None:
            return DEFAULT_WINDOW_DAYS, None
        if len(values) != 1:
            return None, WINDOW_ERROR
        raw = values[0]
        if len(raw) > MAX_WINDOW_TEXT_LENGTH or not WINDOW_PATTERN.fullmatch(raw):
            return None, WINDOW_ERROR
        window = int(raw)
        if not 1 <= window <= MAX_WINDOW_DAYS:
            return None, WINDOW_ERROR
        return window, None

    def handle(self, method: str, target: str) -> tuple[int, object]:
        parsed = urlparse(target)
        path = unquote(parsed.path)
        if method == "GET" and path == "/api/health":
            return 200, {"status": "ok"}
        if method == "GET" and path == "/api/holds":
            return 200, {"holds": self.catalog.list_holds()}
        if method == "GET" and path == "/api/holds/overdue":
            return self._overdue(parsed.query)
        if method == "POST" and path.startswith("/api/holds/") and path.endswith("/pickup"):
            hold_id = path.removeprefix("/api/holds/").removesuffix("/pickup").strip("/")
            return self._pickup(hold_id)
        if method == "GET" and path == "/":
            return 200, STATIC.read_text(encoding="utf-8")
        return 404, {"error": "That page or hold was not found."}

    def _overdue(self, query: str) -> tuple[int, dict]:
        window, message = self._parse_window(query)
        if message is not None:
            return 400, {"error": message}
        holds = self.catalog.list_overdue_holds(window, today=self._current_today())
        return 200, {"windowDays": window, "holds": holds}

    def _pickup(self, hold_id: str) -> tuple[int, dict]:
        if not hold_id:
            return 400, {"error": "A hold id is required."}
        outcome, hold = self.catalog.mark_picked_up(hold_id)
        if outcome == "missing":
            return 404, {"error": f"Hold {hold_id} was not found."}
        if outcome == "already":
            return 409, {"error": f"Hold {hold_id} is already picked up."}
        return 200, {"hold": hold}


def serve(host: str = HOST, port: int = PORT, catalog: Catalog | None = None) -> None:
    app = ShelfApp(catalog)
    handler = _handler_for(app)
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Hold shelf at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def _handler_for(app: ShelfApp):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self._respond()

        def do_POST(self) -> None:  # noqa: N802
            self._respond()

        def _respond(self) -> None:
            status, payload = app.handle(self.command, self.path)
            if isinstance(payload, str):
                body = payload.encode("utf-8")
                content_type = "text/html; charset=utf-8"
            else:
                body = json.dumps(payload).encode("utf-8")
                content_type = "application/json"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            return

    return Handler
