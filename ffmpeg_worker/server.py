"""Tiny HTTP server that lives in the FFmpeg container (P1 ex 2 and 5).

The API writes files to the shared volume and sends only the *command*
here. Files never travel over HTTP. Standard library only.

POST /run {"tool": "ffmpeg" | "ffprobe", "args": [...], "timeout": 600}
"""
import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ALLOWED_TOOLS = {
    "ffmpeg": os.getenv("FFMPEG_BIN", "ffmpeg"),
    "ffprobe": os.getenv("FFPROBE_BIN", "ffprobe"),
}
# Encoding uses every core: more than 2 at once only makes all of them slow.
SLOTS = threading.Semaphore(int(os.getenv("MAX_PROCESSES", "2")))


def run_tool(tool, args, timeout):
    """Run one command. A list of args (no shell) avoids shell injection."""
    with SLOTS:
        start = time.perf_counter()
        try:
            done = subprocess.run(
                [ALLOWED_TOOLS[tool], *args], capture_output=True,
                timeout=timeout, stdin=subprocess.DEVNULL, check=False)
            code, out, err = done.returncode, done.stdout, done.stderr
        except subprocess.TimeoutExpired:
            code, out, err = 124, b"", b"timeout: the command took too long"
        seconds = time.perf_counter() - start
    return {"returncode": code, "seconds": round(seconds, 3),
            "stdout": out.decode(errors="replace"),
            "stderr": err.decode(errors="replace")[-20000:]}


class Handler(BaseHTTPRequestHandler):
    """Two routes: GET /health and POST /run."""

    def _reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (name imposed by http.server)
        if self.path == "/health":
            self._reply(200, {"status": "ok"})
        else:
            self._reply(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802
        if self.path != "/run":
            self._reply(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            request = json.loads(self.rfile.read(length))
            tool = request["tool"]
            args = [str(arg) for arg in request["args"]]
            timeout = float(request.get("timeout", 600))
        except (ValueError, KeyError, TypeError):
            self._reply(400, {"error": "bad request"})
            return
        if tool not in ALLOWED_TOOLS:
            self._reply(400, {"error": "tool not allowed"})
            return
        self._reply(200, run_tool(tool, args, timeout))

    def log_message(self, *args):
        """Silence the default access log."""


def make_server(host="0.0.0.0", port=9000):
    """Build the server (the tests use port 0 = any free port)."""
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    make_server().serve_forever()
