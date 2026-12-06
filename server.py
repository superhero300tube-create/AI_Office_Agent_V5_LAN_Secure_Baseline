"""चालवा: python server.py  मग ब्राउझरमध्ये http://127.0.0.1:8765"""
import base64
import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import remote
import settings
from agents import control
from agents.orchestrator import Orchestrator

ROOT = Path(__file__).resolve().parent
CFG = settings.load()
PORT = CFG["port"]
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
agent = Orchestrator(CFG)
state = {"image": ""}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # pythonw मध्ये console नसतो
        pass

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS or self.path != "/":
            return self.send(404, {"error": "not found"})
        self.send(200, (ROOT / "static" / "index.html").read_bytes(), "text/html")

    def do_POST(self):
        origin = self.headers.get("Origin")
        # इतर वेबसाइटना या स्थानिक सर्व्हरला आदेश देता येऊ नयेत
        if (self.headers.get("Host") not in HOSTS
                or (origin and origin.split("//")[-1] not in HOSTS)
                or self.headers.get("Content-Type") != "application/json"):
            return self.send(403, {"error": "forbidden"})
        if not control.state["power"]:
            return self.send(403, {"reply": "सहाय्यक OFF आहे."})
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > 30_000_000:
                return self.send(413, {"reply": "फोटो खूप मोठा आहे (कमाल सुमारे 20 MB)"})
            data = json.loads(self.rfile.read(length))
            if self.path == "/upload":
                ext = Path(data["name"]).suffix.lower()
                if ext not in {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".psd"}:
                    return self.send(400, {"reply": "हा फोटो प्रकार चालत नाही"})
                (ROOT / "uploads").mkdir(exist_ok=True)
                path = ROOT / "uploads" / f"photo_{int(time.time() * 1000)}{ext}"
                path.write_bytes(base64.b64decode(data["data"]))
                state["image"] = path.as_posix()
                return self.send(200, {"reply": "फोटो मिळाला."})
            if self.path == "/chat":
                with remote.LOCK:
                    reply = agent.handle(data["message"], data.get("news", ""), state["image"])
                return self.send(200, {"reply": reply})
            self.send(404, {"error": "not found"})
        except Exception as e:
            self.send(500, {"reply": f"अडचण: {e}"})


def make_server():
    return HTTPServer(("127.0.0.1", PORT), Handler)


if __name__ == "__main__":
    print(f"उघडा: http://127.0.0.1:{PORT}   (बंद करण्यासाठी Ctrl+C)")
    make_server().serve_forever()
