"""Loopback-only HTTP Range media server for safe video/image streaming in PyWebView."""

from __future__ import annotations

import mimetypes
import re
import secrets
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Tuple
from urllib.parse import quote, unquote, urlparse


MIME_OVERRIDES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
}

CHUNK_SIZE = 65536
_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")


def _parse_range(header_value: str, file_size: int) -> Tuple[int, int] | None:
    if not header_value or file_size <= 0:
        return None
    match = _RANGE_RE.match(header_value.strip())
    if not match:
        return None
    start_s, end_s = match.group(1), match.group(2)
    if not start_s and not end_s:
        return None
    if not start_s:
        suffix = int(end_s)
        if suffix <= 0:
            return None
        start = max(0, file_size - suffix)
        end = file_size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else file_size - 1
        if start >= file_size:
            return None
        end = min(end, file_size - 1)
    if start > end:
        return None
    return start, end


class LocalMediaServer:
    """Serves read-only files strictly inside root_dir on 127.0.0.1 with Range support."""

    def __init__(self, root_dir: Path) -> None:
        self._root_dir = root_dir.resolve()
        self._root_dir.mkdir(parents=True, exist_ok=True)
        self._token = secrets.token_urlsafe(24)
        self._prefix = f"/media/{self._token}/"
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0
        self._start()

    def _start(self) -> None:
        root_dir = self._root_dir
        prefix = self._prefix

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def _send_common_headers(self) -> None:
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Range")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")

            def do_OPTIONS(self) -> None:  # noqa: N802
                self.send_response(HTTPStatus.NO_CONTENT)
                self._send_common_headers()
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_HEAD(self) -> None:  # noqa: N802
                self._serve(send_body=False)

            def do_GET(self) -> None:  # noqa: N802
                self._serve(send_body=True)

            def _resolve_target(self) -> tuple[Path | None, int]:
                parsed = urlparse(self.path)
                req_path = unquote(parsed.path)
                if not req_path.startswith(prefix):
                    return None, HTTPStatus.FORBIDDEN
                rel_str = req_path[len(prefix) :].lstrip("/")
                if not rel_str:
                    return None, HTTPStatus.NOT_FOUND
                # Reject hidden segments such as .thumbs except when explicitly safe
                try:
                    candidate = (root_dir / rel_str).resolve()
                    candidate.relative_to(root_dir)
                except (ValueError, OSError):
                    return None, HTTPStatus.FORBIDDEN
                if not candidate.is_file():
                    return None, HTTPStatus.NOT_FOUND
                if candidate.suffix.lower() not in MIME_OVERRIDES:
                    return None, HTTPStatus.FORBIDDEN
                return candidate, HTTPStatus.OK

            def _serve(self, send_body: bool) -> None:
                target, status = self._resolve_target()
                if target is None:
                    self.send_response(status)
                    self._send_common_headers()
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return

                try:
                    file_size = target.stat().st_size
                except OSError:
                    self.send_response(HTTPStatus.NOT_FOUND)
                    self._send_common_headers()
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return

                ext = target.suffix.lower()
                mime = MIME_OVERRIDES.get(ext) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                range_header = self.headers.get("Range")
                if range_header:
                    byte_range = _parse_range(range_header, file_size)
                    if byte_range is None:
                        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                        self._send_common_headers()
                        self.send_header("Content-Range", f"bytes */{file_size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    start, end = byte_range
                    length = end - start + 1
                    self.send_response(HTTPStatus.PARTIAL_CONTENT)
                    self._send_common_headers()
                    self.send_header("Content-Type", mime)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                    self.send_header("Content-Length", str(length))
                    self.send_header("Connection", "close")
                    self.end_headers()
                else:
                    start, length = 0, file_size
                    self.send_response(HTTPStatus.OK)
                    self._send_common_headers()
                    self.send_header("Content-Type", mime)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Length", str(length))
                    self.send_header("Connection", "close")
                    self.end_headers()

                if not send_body:
                    return

                try:
                    with target.open("rb") as fh:
                        fh.seek(start)
                        remaining = length
                        while remaining > 0:
                            chunk = fh.read(min(CHUNK_SIZE, remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.daemon_threads = True
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="studio01-media-server",
            daemon=True,
        )
        self._thread.start()

    def url_for(self, file_path: Path) -> str:
        """Build a tokenized localhost URL for a file inside root_dir."""
        resolved = file_path.resolve()
        rel = resolved.relative_to(self._root_dir).as_posix()
        encoded_rel = "/".join(quote(part, safe="") for part in rel.split("/"))
        try:
            ver = resolved.stat().st_mtime_ns
        except OSError:
            ver = 0
        return f"http://127.0.0.1:{self.port}{self._prefix}{encoded_rel}?v={ver}"

    def close(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
