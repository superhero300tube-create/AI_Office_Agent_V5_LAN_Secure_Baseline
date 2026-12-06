import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agents import brain, inbox
from agents.communicator import Communicator

CFG = {"mock_mode": True, "llm_model": "", "font_family": "Mangal", "headline_size": 48, "body_size": 10}

class T(unittest.TestCase):
    def one(self, msg):
        return brain.rules(msg)["tasks"][0]
    def test_hinglish(self):
        t = self.one("1 no. page chya mani headline la hi news lava")
        self.assertEqual((t["action"], t["page"], t["target"]), ("place_headline", 1, "main_headline"))
    def test_marathi(self):
        t = self.one("पेज २ वर उजव्या बाजूला फोटो लावा")
        self.assertEqual((t["action"], t["page"], t["position"]), ("place_image", 2, "right"))
    def test_size_columns(self):
        self.assertEqual(self.one("headline size 60")["size"], 60)
        self.assertEqual(self.one("page 1 news 4 column")["columns"], 4)
    def test_unclear(self):
        self.assertTrue(brain.rules("abc xyz")["question"])
    def test_reject_unknown(self):
        with self.assertRaises(ValueError):
            brain.validate({"tasks": [{"action": "run_shell"}]})
    def test_delete_confirm(self):
        c = Communicator(CFG)
        self.assertIn("डिलीट करू", c.handle("page 1 photo delete"))
        self.assertIn("पूर्ण", c.handle("हो"))
    def test_slot(self):
        self.assertEqual(self.one("page 1 news 2 lav")["slot"], 2)
        self.assertNotIn("slot", self.one("page 1 news 4 column"))
    def test_inbox(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "2.txt").write_text("शीर्षक\nमजकूर", encoding="utf-8")
            t = inbox.attach([{"action": "place_body", "slot": 2}], "दुसरी", "x.jpg", Path(d))[0]
        self.assertEqual((t["headline"], t["body"], t["image"]), ("शीर्षक", "मजकूर", ""))

if __name__ == "__main__":
    unittest.main()
