"""config.json वाचणे/लिहिणे आणि सेटिंग्ज लागू करणे."""
import json
from pathlib import Path

from agents import control

PATH = Path(__file__).resolve().parent / "config.json"
SAVED = ("remote", "screen", "mouse", "shell")


def load():
    cfg = json.loads(PATH.read_text(encoding="utf-8-sig"))
    for name in SAVED:
        control.state[name] = bool(cfg.get("allow_" + name, False))
    return cfg


def save(cfg):
    for name in SAVED:
        cfg["allow_" + name] = control.state[name]
    PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
