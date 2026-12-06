import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agents import tools
from agents.orchestrator import Orchestrator, rules, validate

CFG = {"mock_mode": True, "llm_model": "", "font_family": "Mangal", "headline_size": 48, "body_size": 10}

class T(unittest.TestCase):
    def test_twenty(self):
        self.assertEqual(len({a for a, _ in tools.REGISTRY}), 23)
    def test_calc(self):
        self.assertIn("= 100", Orchestrator(CFG).handle("calc 25*4"))
        self.assertIn("❌", Orchestrator(CFG).handle("calc __import__('os')"))
    def test_confirm(self):
        o = Orchestrator(CFG)
        self.assertIn("करू का", o.handle("whatsapp 9000000000 hi"))
        self.assertIn("रद्द", o.handle("नाही"))
    def test_indesign_route(self):
        self.assertIn("पूर्ण", Orchestrator(CFG).handle("page 1 headline lav"))
    def test_unknown(self):
        with self.assertRaises(ValueError):
            validate({"steps": [{"agent": "windows", "action": "shell"}]})
    def test_formula(self):
        self.assertEqual(tools.cell("=1+1"), "'=1+1")

if __name__ == "__main__":
    unittest.main()
