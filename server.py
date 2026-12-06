"""Local HTTP server + background Bilibili refresh API for the knowledge dashboard."""

import argparse
import json
import sys
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

from backend import analyzer, config
from backend.scheduler import RefreshScheduler
from backend.storage import DashboardStorage

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml; charset=utf-8",
    ".ico": "image/x-icon",
}


def make_handler(scheduler: RefreshScheduler, root_dir: Path):
    root_resolved = root_dir.resolve()

    class DashboardHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args) -> None:
            # Keep server output concise
            sys.stdout.write(f"[HTTP] {self.address_string()} - {format % args}\n")

        def _send_json(self, status: int, payload: object, no_store: bool = True) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if no_store:
                self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, file_path: Path) -> None:
            if not file_path.exists() or not file_path.is_file():
                self.send_error(404, "File not found")
                return
            suffix = file_path.suffix.lower()
            mime = MIME_TYPES.get(suffix, "application/octet-stream")
            data = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            if suffix in (".html", ".js", ".css"):
                self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = urllib.parse.unquote(parsed.path)

            if path == "/api/dashboard":
                latest = analyzer.read_latest()
                if latest is None:
                    status = scheduler.get_status()
                    latest = analyzer.build_mock_dashboard(
                        updated_at=status.get("lastRun"),
                        next_update_at=status.get("nextRun"),
                        last_error=status.get("lastError"),
                    )
                self._send_json(200, latest, no_store=True)
                return

            if path == "/api/status":
                self._send_json(200, scheduler.get_status(), no_store=True)
                return

            if path == "/" or path == "":
                rel = "index.html"
            else:
                rel = path.lstrip("/")

            try:
                candidate = (root_resolved / rel).resolve()
                candidate.relative_to(root_resolved)
            except Exception:
                self.send_error(403, "Forbidden")
                return

            # Block direct browsing of internal backend/data sqlite files
            if candidate.is_dir():
                candidate = candidate / "index.html"

            self._send_file(candidate)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/refresh":
                started = scheduler.trigger_now()
                if started:
                    self._send_json(202, {"started": True}, no_store=True)
                else:
                    self._send_json(
                        202,
                        {"started": False, "reason": "running"},
                        no_store=True,
                    )
                return
            self.send_error(404, "Not found")

    return DashboardHandler


def main(argv: Optional[list] = None) -> None:
    parser = argparse.ArgumentParser(description="知识付费大数据可视化大屏服务")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="启动后不自动打开浏览器",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=config.PORT,
        help="HTTP 监听端口（默认 8000）",
    )
    args = parser.parse_args(argv)

    storage = DashboardStorage()
    scheduler = RefreshScheduler(storage=storage)
    handler_cls = make_handler(scheduler, config.BASE_DIR)

    server = ThreadingHTTPServer((config.HOST, args.port), handler_cls)
    url = f"http://{config.HOST}:{args.port}/"
    print(f"知识付费大数据分析平台已启动: {url}")
    print(f"自动采集间隔: {config.INTERVAL_MINUTES} 分钟（可通过环境变量 KD_INTERVAL 修改）")
    print("按 Ctrl+C 停止服务")

    scheduler.start()
    if not args.no_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止服务...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
