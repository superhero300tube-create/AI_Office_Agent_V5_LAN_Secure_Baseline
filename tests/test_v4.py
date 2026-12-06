import json, sys, unittest, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import remote
from agents import control
from agents.orchestrator import Orchestrator

CFG = {"mock_mode": True, "llm_model": "", "font_family": "Mangal", "headline_size": 48, "body_size": 10}

class T(unittest.TestCase):
    def setUp(self):
        control.state.update(power=True, remote=True, screen=False, mouse=False, shell=False)

    def test_defaults_block(self):
        o = Orchestrator(CFG)
        self.assertIn("बंद आहे", o.handle("click"))
        o.handle("cmd dir")
        self.assertIn("बंद आहे", o.handle("हो"))

    def test_remote_no_shell(self):
        control.state["shell"] = True
        self.assertIn("फोनवरून चालत नाही", Orchestrator(CFG, remote=True).handle("powershell Get-Date"))

    def test_power_off(self):
        control.state["power"] = False
        self.assertIn("OFF", Orchestrator(CFG).handle("calc 1+1"))

    def test_http_auth(self):
        r = remote.Remote(CFG, 0)
        url = f"http://127.0.0.1:{r.server.server_address[1]}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def post(path, body, token):
            req = urllib.request.Request(url + path, json.dumps(body).encode(), {"X-Token": token})
            try:
                with opener.open(req, timeout=5) as res:
                    return res.status, json.load(res)
            except urllib.error.HTTPError as e:
                return e.code, json.load(e)
        try:
            self.assertEqual(post("/cmd", {"message": "calc 2+2"}, "bad")[0], 401)
            self.assertEqual(post("/cmd", {"message": "calc 2+2"}, r.token)[0], 400)
            self.assertIn("= 4", post("/cmd", {"message": "calc 2+2", "approved": True}, r.token)[1]["reply"])
            self.assertEqual(post("/screen", {"approved": True}, r.token)[0], 400)
            self.assertEqual(post("/input", {"kind": "key", "name": "enter", "approved": True}, r.token)[0], 400)
            control.state["remote"] = False
            self.assertEqual(post("/cmd", {"message": "calc 2+2", "approved": True}, r.token)[0], 403)
        finally:
            r.stop()

if __name__ == "__main__":
    unittest.main()
