"""मुख्य एजंट: आदेश → योग्य तज्ज्ञ एजंट → पायरीपायरीने काम → निकाल."""
import json
import re

from . import brain, control, tools
from .communicator import YES, Communicator


def system_prompt():
    lines = [f"{a}.{b}({v['args']})" for (a, b), v in tools.REGISTRY.items()]
    return ("तू संगणक कामांचा नियोजक आहेस. वापरकर्ता मराठी, हिंदी, English किंवा Hinglish मध्ये तोडके बोलतो.\n"
            "फक्त JSON दे: {\"steps\":[{\"agent\":\"..\",\"action\":\"..\",\"args\":{}}],\"question\":\"\"}\n"
            "उपलब्ध क्रिया:\n" + "\n".join(lines) +
            "\nindesign.command(text): InDesign चे कोणतेही पेज काम; वापरकर्त्याचे शब्द जसेच्या तसे दे. आधी लिहिलेली बातमी पेजवर लावायची असल्यास args मध्ये \"news\":\"$last\" पण दे.\n"
            "args मध्ये \"$news\" = बातमी बॉक्स, \"$image\" = अपलोड फोटो, \"$last\" = आधीच्या पायरीचा निकाल.\n"
            "फोन नंबर, तथ्ये किंवा नावे अंदाजाने भरू नको. अस्पष्ट असल्यास steps रिकामे व question विचार.")


def validate(plan):
    steps = plan.get("steps") or []
    for s in steps:
        key = (s.get("agent"), s.get("action"))
        if key != ("indesign", "command") and key not in tools.REGISTRY:
            raise ValueError(f"अज्ञात क्रिया: {key}")
        if not isinstance(s.setdefault("args", {}), dict):
            raise ValueError("args चुकीचे")
    return {"steps": steps[:10], "question": str(plan.get("question") or "")}


def step(agent, action, **args):
    return {"steps": [{"agent": agent, "action": action, "args": args}], "question": ""}


def rules(message):
    """LLM नसताना मर्यादित आदेश."""
    m = message.strip()
    low = m.lower()
    rest = lambda pattern: re.sub(pattern, "", m, flags=re.I).strip(" :,-")
    if low.startswith(("google ", "youtube ")):
        site, query = m.split(" ", 1)
        return step("search", site.lower(), query=query)
    if low.startswith(("whatsapp ", "व्हॉट्सॲप ")):
        match = re.match(r"\S+\s+(\+?\d{10,13})?\s*(.*)", m, re.S)
        return step("whatsapp", "draft", phone=match.group(1) or "", text=match.group(2))
    if low.startswith(("type ", "टाईप ", "टाइप ")):
        return step("typing", "type", text=m.split(" ", 1)[1])
    if low.startswith(("calc ", "गणित ")):
        return step("calculator", "calculate", expression=m.split(" ", 1)[1])
    if low.startswith(("open ", "उघड ")):
        target = m.split(" ", 1)[1].strip()
        if "." in target:
            return step("chrome", "open_url", url=target)
        return step("windows", "open_app", name=target)
    if low.startswith(("powershell ", "cmd ")):
        name, command = m.split(" ", 1)
        return step(name.lower(), "run", command=command)
    if low in ("click", "क्लिक", "double click", "right click"):
        return step("input", "click", button="right" if "right" in low else "left", times=2 if "double" in low else 1)
    if low in ("scroll down", "scroll up", "खाली scroll", "वर scroll"):
        return step("input", "scroll", amount=3 if low in ("scroll up", "वर scroll") else -3)
    if low.startswith("press "):
        return step("input", "key", name=low.split(" ", 1)[1].strip())
    if low.startswith("todo "):
        return step("planner", "add", text=rest(r"^todo"))
    if low in ("todo", "यादी"):
        return step("planner", "list")
    if "screenshot" in low or "स्क्रीनशॉट" in low:
        return step("screenshot", "capture")
    if "system info" in low:
        return step("system", "info")
    if re.search(r"page|पेज|headline|हेडलाईन|शीर्षक|indesign", low):
        return step("indesign", "command", text=m)
    return {"steps": [], "question": "समजले नाही. README मधील उदाहरणासारखे सांगा किंवा LLM जोडा."}


class Orchestrator:
    def __init__(self, cfg, remote=False):
        self.remote = remote
        self.cfg = cfg
        self.indesign = Communicator(cfg)
        self.history = []
        self.pending = None

    def plan(self, message):
        if not self.cfg.get("llm_model"):
            return rules(message)
        try:
            messages = [{"role": "system", "content": system_prompt()}] + self.history[-6:] + [
                {"role": "user", "content": message}]
            raw = brain.chat(self.cfg, messages)
            return validate(json.loads(re.search(r"\{.*\}", raw, re.S).group(0)))
        except Exception as e:
            return {"steps": [], "question": f"LLM कडून योग्य उत्तर आले नाही ({e}). पुन्हा सांगा."}

    def handle(self, message, news="", image=""):
        if not control.state["power"]:
            self.pending = self.indesign.pending = None
            return "सहाय्यक OFF आहे."
        if self.indesign.pending:  # InDesign डिलीट पुष्टी
            return self.indesign.handle(message, news, image)
        if self.pending:
            steps, self.pending = self.pending, None
            if message.strip().lower().rstrip(".!") in YES:
                return self.run(steps, news, image)
            return "काम रद्द केले."
        plan = self.plan(message)
        self.history = (self.history + [{"role": "user", "content": message},
                        {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)}])[-12:]
        if plan["question"] or not plan["steps"]:
            return plan["question"] or "काय करायचे ते पुन्हा सांगा."
        steps = plan["steps"]
        if self.remote and any(s["agent"] in ("powershell", "cmd") for s in steps):
            return "PowerShell/CMD फोनवरून चालत नाही."
        if any(tools.REGISTRY.get((s["agent"], s["action"]), {}).get("confirm") for s in steps):
            self.pending = steps
            shown = "\n".join(f"{s['agent']}.{s['action']} {json.dumps(s['args'], ensure_ascii=False)}" for s in steps)
            return shown + "\nहे करू का? 'हो' किंवा 'नाही'. ($news/$last म्हणजे बातमी बॉक्स/आधीचा निकाल)"
        return self.run(steps, news, image)

    def run(self, steps, news, image):
        lines, last = [], ""
        for i, s in enumerate(steps):
            values = {"$news": news, "$image": image, "$last": last}
            args = {k: values.get(v, v) if isinstance(v, str) else v for k, v in s["args"].items()}
            try:
                if s["agent"] == "indesign":
                    # आधीचा लेखन निकाल InDesign ला बातमी म्हणून देता येतो
                    last = self.indesign.handle(str(args.get("text", "")), last if args.get("news") == last and last else news, image)
                    if "❌" in last or self.indesign.pending or "पूर्ण" not in last:
                        lines.append(last)
                        break
                else:
                    if s["agent"] == "coreldraw" and s["action"] == "import_image":
                        args["path"] = image
                    last = tools.REGISTRY[(s["agent"], s["action"])]["fn"](self.cfg, args)
                lines.append(f"✅ [{s['agent']}] {last}")
            except Exception as e:
                left = len(steps) - i - 1
                lines.append(f"❌ [{s['agent']}] {e}" + (f"\nउरलेल्या {left} पायऱ्या थांबवल्या." if left else ""))
                break
        return "\n".join(lines)
