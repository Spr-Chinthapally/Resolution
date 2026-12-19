from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from fidelity import enlarge

import lab_api

class Frontend(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(Path(__file__).parent / "frontend/build-lab"), **kwargs)

    def log_message(self, *args):
        pass  # never log download tokens

    def do_GET(self):
        if self.path.startswith("/download/"):
            return lab_api.download(self,self.path.split("/")[-1])
        if urlsplit(self.path).path == "/app":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        if (urlsplit(self.path).path not in ("/resolution/2", "/resolution/4", "/lab/preview", "/lab/export")
                or self.headers.get("Host") != "127.0.0.1:3003"
                or self.headers.get("Origin") != "http://127.0.0.1:3003"
                or self.headers.get("X-Resolution") != "local"):
            return self.send_error(403)
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or not 0 < int(length) <= 25 * 1024**2:
            return self.send_error(413)
        if self.path.startswith("/lab/"):
            return lab_api.process(self, int(length))
        if not lab_api.slot.acquire(False):
            return lab_api.reply(self,409,b"Busy")
        try:
            data = self.rfile.read(int(length))
            body = enlarge(data, int(self.path[-1]))
            lab_api.reply(self,200,body,'image/png')
        except (OSError, ValueError, RuntimeError):
            lab_api.reply(self,400,b"Unable to enhance this photo.")
        finally:
            lab_api.slot.release()


ThreadingHTTPServer(("127.0.0.1", 3003), Frontend).serve_forever()
