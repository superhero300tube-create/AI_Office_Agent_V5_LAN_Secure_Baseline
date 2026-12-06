"""फोनसाठी सर्व्हर (घरच्या Wi-Fi वर). प्रत्येक विनंतीला pairing कोड लागतो."""
import hmac
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agents import control, inputctl, winps
from agents.orchestrator import Orchestrator

ROOT = Path(__file__).resolve().parent
LOCK = threading.Lock()  # एका वेळी एकच काम

SCREEN = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
          "Add-Type 'using System.Runtime.InteropServices; public class D{[DllImport(\"user32.dll\")]public static extern bool SetProcessDPIAware();}';"
          "$null=[D]::SetProcessDPIAware();"
          "$r=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;"
          "$b=New-Object System.Drawing.Bitmap $r.Width,$r.Height;"
          "$g=[System.Drawing.Graphics]::FromImage($b);$g.CopyFromScreen($r.Location,[System.Drawing.Point]::Empty,$r.Size);"
          "$s=New-Object System.Drawing.Bitmap $b,1280,([int](1280*$r.Height/$r.Width));"
          "$m=New-Object IO.MemoryStream;$s.Save($m,[System.Drawing.Imaging.ImageFormat]::Jpeg);"
          "[Convert]::ToBase64String($m.ToArray())")


class Remote:
    def __init__(self, cfg, port=8766):
        self.token = secrets.token_hex(32)  # 256-bit pairing secret
        self.failed = 0
        self.last_seen = 0.0
        self.agent = Orchestrator(cfg, remote=True)
        self.server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(self))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def connected(self):
        return time.time() - self.last_seen < 15


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # काहीही पाठवले जात नाही
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def handle_post(remote, path, data):
    # Browser must explicitly approve every remote command/action.
    if not isinstance(data, dict) or data.get("approved") is not True:
        raise PermissionError("या कृतीसाठी स्पष्ट परवानगी आवश्यक आहे")
    if path == "/cmd":
        with LOCK:
            return {"reply": remote.agent.handle(str(data["message"]))}
    if path == "/screen":
        control.require("screen", "स्क्रीन पाहणे")
        return {"image": winps.run(SCREEN)}
    if path == "/input":
        control.require("mouse", "माउस-कीबोर्ड")
        kind = data.get("kind")
        if kind == "tap":
            inputctl.move_to(data["x"], data["y"])
            inputctl.click("right" if data.get("right") else "left")
        elif kind == "scroll":
            inputctl.scroll(max(-10, min(10, int(data["amount"]))))
        elif kind == "key":
            inputctl.press(data["name"])
        elif kind == "type":
            inputctl.type_text(data["text"])
        else:
            raise ValueError("अज्ञात क्रिया")
        return {"reply": "ok"}
    raise ValueError("अज्ञात पत्ता")


def make_handler(remote):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def log_message(self, *args):  # pythonw मध्ये console नसतो
            pass

        def send(self, code, body, ctype="application/json"):
            if isinstance(body, dict):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/":
                return self.send(404, {"error": "not found"})
            self.send(200, (ROOT / "static" / "mobile.html").read_bytes(), "text/html")

        def do_POST(self):
            if not (control.state["power"] and control.state["remote"]):
                return self.send(403, {"error": "रिमोट बंद आहे"})
            if remote.failed >= 10:
                return self.send(429, {"error": "खूप चुकीचे कोड. PC वर ॲप पुन्हा सुरू करा"})
            if not hmac.compare_digest(self.headers.get("X-Token", "").encode(), remote.token.encode()):
                remote.failed += 1
                return self.send(401, {"error": "pairing कोड चुकीचा"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 100_000:
                    return self.send(413, {"error": "विनंती खूप मोठी"})
                data = json.loads(self.rfile.read(length))
                remote.last_seen = time.time()
                self.send(200, handle_post(remote, self.path, data))
            except Exception as e:
                self.send(400, {"error": str(e)})
    return Handler
