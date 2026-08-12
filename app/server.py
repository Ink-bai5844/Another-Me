"""零依赖 HTTP 服务器：静态 Web 控制台 + /api JSON 接口。"""
from __future__ import annotations

import json
import mimetypes
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import config
from .api import Api

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, data_dir=None, web_dir=None, legacy_web_dir=None):
        self.api = Api(data_dir)
        self.web_dir = Path(web_dir or config.WEB_DIR)
        self.legacy_web_dir = Path(legacy_web_dir or config.LEGACY_WEB_DIR)
        super().__init__(addr, Handler)


class Handler(BaseHTTPRequestHandler):
    server: AppServer
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, status, headers, body: bytes):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _static(self, path: str):
        requested = path.lstrip("/")
        legacy = requested == "legacy" or requested.startswith("legacy/")
        rel = requested[7:].lstrip("/") if legacy else requested
        rel = rel or "index.html"
        if ".." in rel or rel.startswith("/"):
            self._send(404, {}, b"not found")
            return
        full = None
        root = self.server.legacy_web_dir if legacy else self.server.web_dir
        candidates = [root / rel]
        if rel == "index.html" or rel == "":
            candidates.insert(0, root / "index.html")
        for c in candidates:
            if c.exists() and c.is_file():
                full = c
                break
        if full is None:
            self._send(404, {}, b"not found")
            return
        ctype = mimetypes.guess_type(str(full))[0] or "application/octet-stream"
        data = full.read_bytes()
        if legacy and rel == "index.html":
            data = data.replace(b'href="/style.css"', b'href="/legacy/style.css"')
            data = data.replace(b'src="/app.js"', b'src="/legacy/app.js"')
        self._send(200, {"Content-Type": ctype}, data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            q = {k: (v[0] if v else "") for k, v in parse_qs(parsed.query).items()}
            status, headers, body = self.server.api.handle("GET", parsed.path, q, b"")
            self._send(status, headers, body)
        else:
            self._static(parsed.path)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        parsed = urlparse(self.path)
        status, headers, out = self.server.api.handle("POST", parsed.path, {}, body)
        self._send(status, headers, out)

    def do_PUT(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        parsed = urlparse(self.path)
        status, headers, out = self.server.api.handle("PUT", parsed.path, {}, body)
        self._send(status, headers, out)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        status, headers, out = self.server.api.handle("DELETE", parsed.path, {}, b"")
        self._send(status, headers, out)
