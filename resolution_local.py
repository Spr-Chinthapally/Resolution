from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from http.client import HTTPConnection

class Frontend(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(Path(__file__).parent / "frontend/build"), **kwargs)

    def do_GET(self):
        if urlsplit(self.path).path == "/app":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        if (self.path not in ("/resolution/2", "/resolution/4")
                or self.headers.get("Host") != "127.0.0.1:3002"
                or self.headers.get("Origin") != "http://127.0.0.1:3002"
                or self.headers.get("X-Resolution") != "local"):
            return self.send_error(403)
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or not 0 < int(length) <= 25 * 1024**2:
            return self.send_error(413)
        conn = HTTPConnection("127.0.0.1", 8188, timeout=630)
        try:
            conn.request("POST", self.path, self.rfile.read(int(length)), {"X-Resolution": "local"})
            response = conn.getresponse()
            status, body = response.status, response.read()
        except OSError:
            status, body = 503, b"Cannot reach ComfyUI on port 8188."
        finally:
            conn.close()
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "image/png" if status == 200 else "text/plain")
        self.end_headers()
        self.wfile.write(body)

ThreadingHTTPServer(("127.0.0.1", 3002), Frontend).serve_forever()
