"""AI ब्रेन एजंट: तोडक्या आदेशाचा अर्थ लावून कार्य-सूची बनवतो."""
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ACTIONS = {"place_headline", "place_body", "place_image", "set_size", "move",
           "set_columns", "fit_text", "delete", "cut", "copy", "paste", "undo",
           "save", "export_pdf", "check_page", "wrap"}
TARGETS = {"main_headline", "sub_headline", "body", "image", "selection"}
POSITIONS = {"top", "bottom", "left", "right", "center", "full"}


def validate(plan):
    """LLM चे उत्तर तपासतो; यादीबाहेरील काहीही चालत नाही."""
    if not isinstance(plan, dict):
        raise ValueError("plan is not an object")
    question = str(plan.get("question") or "").strip()
    tasks = plan.get("tasks") or []
    if not isinstance(tasks, list):
        raise ValueError("tasks is not a list")
    clean = []
    for t in tasks:
        if not isinstance(t, dict) or t.get("action") not in ACTIONS:
            raise ValueError(f"unknown action: {t}")
        c = {"action": t["action"], "page": max(1, int(t.get("page") or 1))}
        if t.get("target") in TARGETS:
            c["target"] = t["target"]
        if t.get("position") in POSITIONS:
            c["position"] = t["position"]
        if t.get("size"):
            c["size"] = min(300, max(4, float(t["size"])))
        if t.get("columns"):
            c["columns"] = min(12, max(1, int(t["columns"])))
        if t.get("slot"):
            c["slot"] = min(20, max(1, int(t["slot"])))
        if t.get("text"):
            c["text"] = str(t["text"])
        clean.append(c)
    if not clean and not question:
        question = "काय करायचे ते समजले नाही. पेज नंबर आणि काम पुन्हा सांगा."
    return {"tasks": clean, "question": question}


def chat(cfg, messages):
    """LLM कडून मजकूर उत्तर."""
    payload = {"model": cfg["llm_model"], "messages": messages, "stream": False}
    headers = {"Content-Type": "application/json"}
    if cfg.get("llm_api_key"):
        headers["Authorization"] = "Bearer " + cfg["llm_api_key"]
    req = urllib.request.Request(cfg["llm_url"], json.dumps(payload).encode(), headers)
    with urllib.request.urlopen(req, timeout=100) as r:
        data = json.load(r)
    if cfg["llm_provider"] == "ollama":
        return data["message"]["content"]
    return data["choices"][0]["message"]["content"]  # OpenAI-compatible


def call_llm(cfg, message, history):
    system = (ROOT / "prompts" / "brain_prompt.txt").read_text(encoding="utf-8")
    messages = [{"role": "system", "content": system}] + history[-6:] + [
        {"role": "user", "content": message}]
    content = chat(cfg, messages)
    match = re.search(r"\{.*\}", content, re.S)
    if not match:
        raise ValueError("LLM ने JSON दिले नाही")
    return validate(json.loads(match.group(0)))


DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def rules(message):
    """LLM नसताना साध्या आदेशांसाठी नियम-आधारित पर्याय."""
    m = message.translate(DIGITS).lower()

    def has(*words):
        return any(w in m for w in words)

    pm = (re.search(r"(\d+)\s*(?:no\.?|number|नंबर|नं\.?)?\s*(?:page|पेज|पान)", m)
          or re.search(r"(?:page|पेज|पान)\s*(?:no\.?|number|नंबर|नं\.?)?\s*(\d+)", m))
    page = int(pm.group(1)) if pm else 1

    target = None
    if has("sub head", "subhead", "उपशीर्षक", "सब हेड"):
        target = "sub_headline"
    elif has("head", "heding", "hading", "हेड", "शीर्षक", "मथळा"):
        target = "main_headline"
    elif has("image", "photo", "img", "फोटो", "इमेज", "चित्र"):
        target = "image"
    elif has("news", "body", "text", "majkur", "बातमी", "मजकूर", "न्यूज"):
        target = "body"

    position = None
    for name, words in {
        "right": ("right", "ujvi", "उजव", "राईट"), "left": ("left", "davi", "डाव", "लेफ्ट"),
        "top": ("top", "var ", "वर ", "टॉप"), "bottom": ("bottom", "khali", "खाली"),
        "center": ("center", "centre", "madhye", "मध्यभागी"),
    }.items():
        if has(*words):
            position = name
            break

    task = {"page": page}
    slot = re.search(
        r"(?:news|headline|heading|photo|image|बातमी|फोटो|हेडलाईन|शीर्षक)\s*(?:no\.?\s*|नं\.?\s*)?(\d+)(?!\d)"
        r"(?!\s*(?:column|colum|col|कॉलम|स्तंभ|pt|point|size|साईज|no|नं|page|पेज|पान))", m)
    if slot:
        task["slot"] = int(slot.group(1))
    if target:
        task["target"] = target
    if position:
        task["position"] = position

    simple = [("undo", ("undo", "मागे घे", "परत घे")), ("export_pdf", ("pdf",)),
              ("save", ("save", "सेव्ह", "जतन")), ("copy", ("copy", "कॉपी")),
              ("cut", ("cut", "कट कर")), ("paste", ("paste", "पेस्ट")),
              ("delete", ("delete", "remove", "kadh", "काढ", "डिलीट")),
              ("check_page", ("check", "तपास")), ("wrap", ("wrap", "रॅप"))]
    for action, words in simple:
        if has(*words):
            return validate({"tasks": [dict(task, action=action)]})

    sm = (re.search(r"(?:size|साईज|साइज)\s*(\d+)", m)
          or re.search(r"(\d+)\s*(?:pt|point|size|साईज|साइज)", m))
    cm = re.search(r"(\d+)\s*(?:column|colum|col\b|कॉलम|स्तंभ)", m)
    tasks = []
    placing = has("lav", "लाव", "लावा", "place", "insert", "टाक", "भर", "bhar", "lagao", "लगाओ", "dal")
    if placing and target:
        action = {"main_headline": "place_headline", "sub_headline": "place_headline",
                  "image": "place_image", "body": "place_body"}[target]
        tasks.append(dict(task, action=action))
    elif position and target and has("sarak", "move", "सरक", "हलव"):
        tasks.append(dict(task, action="move"))
    if sm:
        tasks.append(dict(task, action="set_size", size=int(sm.group(1))))
    if cm:
        tasks.append(dict(task, action="set_columns", target="body", columns=int(cm.group(1))))
    if has("set kar", "sext", "सेट", "fit", "बसव"):
        tasks.append(dict(task, action="fit_text", target=target or "main_headline"))
    return validate({"tasks": tasks})


def understand(cfg, message, history):
    """(plan, सूचना) परत करतो."""
    if cfg.get("llm_model"):
        try:
            return call_llm(cfg, message, history), ""
        except Exception as e:
            return rules(message), f"LLM वापरता आला नाही ({e}); साधे नियम वापरले."
    return rules(message), ""
