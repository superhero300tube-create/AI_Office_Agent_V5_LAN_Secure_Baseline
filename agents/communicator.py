"""संवाद एजंट: वापरकर्ता ↔ ब्रेन ↔ कार्यकारी एजंट."""
from . import brain, executor, inbox

YES = {"हो", "होय", "yes", "ho", "haa", "han", "हां", "ok"}


class Communicator:
    def __init__(self, cfg):
        self.cfg = cfg
        self.history = []
        self.pending = None  # पुष्टीची वाट पाहणारे काम

    def handle(self, message, news="", image=""):
        context = {"news": news, "image": image, "font": self.cfg["font_family"],
                   "styles": self.cfg.get("styles", {}), "headlineSize": self.cfg["headline_size"], "bodySize": self.cfg["body_size"]}
        if self.pending:
            tasks, context = self.pending
            self.pending = None
            if message.strip().lower().rstrip(".!") in YES:
                return self._run(tasks, context, "")
            return "ठीक आहे, डिलीट रद्द केले. पुढचा आदेश सांगा."

        plan, note = brain.understand(self.cfg, message, self.history)
        self.history += [{"role": "user", "content": message},
                         {"role": "assistant", "content": str(plan)}]
        self.history = self.history[-12:]
        if plan["question"]:
            return (note + " " + plan["question"]).strip()
        tasks = inbox.attach(plan["tasks"], news, image)
        if any(t["action"] == "delete" for t in tasks):
            self.pending = (tasks, context)
            return "हे डिलीट करू का? 'हो' किंवा 'नाही' सांगा."
        return self._run(tasks, context, note)

    def _run(self, tasks, context, note):
        results = executor.execute(self.cfg, tasks, context)
        lines = [note] if note else []
        lines += [("✅ " if r["ok"] else "❌ ") + r["message"] for r in results]
        if all(r["ok"] for r in results):
            lines.append("काम पूर्ण झाले.")
        else:
            lines.append("काम अडले आहे. दुसरा पर्याय किंवा हवी असलेली माहिती सांगा.")
        return "\n".join(lines)
