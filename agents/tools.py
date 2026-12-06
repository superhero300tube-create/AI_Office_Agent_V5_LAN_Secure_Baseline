"""20 तज्ज्ञ एजंट. प्रत्येक क्रिया ठरलेली आहे; मनमानी command चालवता येत नाही."""
import ast
import csv
import datetime
import json
import operator
import os
import platform
import shutil
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path

from . import brain, control, inputctl, winps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
REGISTRY = {}


def tool(agent, action, args="", confirm=False):
    def add(fn):
        REGISTRY[(agent, action)] = {"fn": fn, "args": args, "confirm": confirm}
        return fn
    return add


def need(a, key):
    value = str(a.get(key) or "").strip()
    if not value:
        raise ValueError(f"'{key}' माहिती हवी आहे")
    return value


def new_path(ext, prefix):
    OUT.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return OUT / f"{prefix}_{stamp}.{ext}"


def open_target(target):
    if platform.system() != "Windows":
        raise RuntimeError("हे काम फक्त Windows वर होते")
    os.startfile(target)


# 1 CorelDRAW
def corel(cfg, body, args):
    version = int(cfg.get("corel_version", 16))  # 16 = X6
    app = f"$c = New-Object -ComObject CorelDRAW.Application.{version};"
    winps.run(app + "$c.Visible = $true;" + body, args)

@tool("coreldraw", "new_document")
def corel_new(cfg, a):
    corel(cfg, "$null = $c.CreateDocument()", {})
    return "CorelDRAW मध्ये नवीन फाइल उघडली"

@tool("coreldraw", "add_text", "text")
def corel_text(cfg, a):
    corel(cfg, "$null = $c.ActiveLayer.CreateArtisticText(1, 5, [string]$a.text)", {"text": need(a, "text")})
    return "CorelDRAW मध्ये मजकूर टाकला (font तपासा)"

@tool("coreldraw", "import_image", "path")
def corel_import(cfg, a):
    path = Path(a.get("path") or "")
    if not path.is_file():
        raise ValueError("आधी फोटो अपलोड करा")
    corel(cfg, "$c.ActiveLayer.Import([string]$a.path)", {"path": str(path)})
    return "CorelDRAW मध्ये फोटो आणला"

@tool("coreldraw", "export_pdf")
def corel_pdf(cfg, a):
    path = new_path("pdf", "corel")
    corel(cfg, "$c.ActiveDocument.PublishToPDF([string]$a.path)", {"path": str(path)})
    return f"PDF: {path}"


# 2 Windows
@tool("windows", "open_app", "name")
def open_app(cfg, a):
    name = need(a, "name").lower()
    apps = cfg.get("apps", {})
    if name not in apps:
        raise ValueError("परवानगी यादीत नाही. उपलब्ध: " + ", ".join(apps))
    open_target(apps[name])
    return name + " उघडले"

@tool("windows", "open_settings")
def settings(cfg, a):
    open_target("ms-settings:")
    return "Windows Settings उघडले"

@tool("windows", "lock", confirm=True)
def lock(cfg, a):
    winps.run("rundll32.exe user32.dll,LockWorkStation")
    return "संगणक lock केला"


# 3 फाइल
@tool("files", "create_folder", "name")
def folder(cfg, a):
    name = Path(need(a, "name")).name
    if name in ("", ".", ".."):
        raise ValueError("फोल्डरचे नाव चुकीचे")
    (OUT / name).mkdir(parents=True, exist_ok=True)
    return f"फोल्डर तयार: {OUT / name}"

@tool("files", "find", "name")
def find(cfg, a):
    query = need(a, "name").lower()
    hits = []
    for base in [OUT] + [Path(p).expanduser() for p in cfg.get("search_folders", [])]:
        for dirpath, _, names in os.walk(base):
            hits += [os.path.join(dirpath, n) for n in names if query in n.lower()]
            if len(hits) >= 10:
                break
    return "\n".join(hits[:10]) or "फाइल सापडली नाही"


# 4, 5 ब्राउझर व शोध
def browse(url):
    if not webbrowser.open(url):
        raise RuntimeError("ब्राउझर उघडता आला नाही")

@tool("chrome", "open_url", "url")
def open_url(cfg, a):
    url = need(a, "url")
    if "://" not in url:
        url = "https://" + url
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise ValueError("फक्त वेबसाइट पत्ता चालतो")
    browse(url)
    return "उघडले: " + url

@tool("search", "google", "query")
def google(cfg, a):
    browse("https://www.google.com/search?q=" + urllib.parse.quote(need(a, "query")))
    return "Google शोध उघडला"

@tool("search", "youtube", "query")
def youtube(cfg, a):
    browse("https://www.youtube.com/results?search_query=" + urllib.parse.quote(need(a, "query")))
    return "YouTube शोध उघडला"


# 6, 7 WhatsApp व ईमेल: फक्त मसुदा; Send वापरकर्ता दाबतो
@tool("whatsapp", "draft", "phone,text", confirm=True)
def whatsapp(cfg, a):
    phone = "".join(ch for ch in str(a.get("phone") or "") if ch.isdigit())
    if len(phone) == 10:
        phone = "91" + phone
    url = "https://wa.me/" + phone + "?text=" + urllib.parse.quote(need(a, "text"))
    browse(url)
    return "WhatsApp मसुदा उघडला. तपासून Send तुम्ही दाबा."

@tool("email", "draft", "to,subject,text", confirm=True)
def email(cfg, a):
    q = urllib.parse.urlencode({"subject": a.get("subject", ""), "body": need(a, "text")},
                               quote_via=urllib.parse.quote)
    browse("mailto:" + urllib.parse.quote(str(a.get("to", "")), safe="@.") + "?" + q)
    return "ईमेल मसुदा उघडला. तपासून पाठवा."


# 8 Word
@tool("word", "create", "text")
def word(cfg, a):
    path = new_path("docx", "word")
    winps.run("$w = New-Object -ComObject Word.Application; $w.Visible=$true; $d=$w.Documents.Add();"
              "$d.Content.Text = [string]$a.text; $d.SaveAs2([string]$a.path)",
              {"text": need(a, "text").replace("\n", "\r"), "path": str(path)})
    return f"Word फाइल: {path}"


# 9 Excel (CSV, Excel मध्ये उघडते)
def cell(value):
    s = str(value)
    try:
        float(s)
        return s
    except ValueError:
        # formula injection टाळणे
        return "'" + s if s.startswith(("=", "+", "-", "@", "\t", "\r")) else s

@tool("excel", "create", "rows,total")
def excel(cfg, a):
    rows = a.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, list) for r in rows):
        raise ValueError("rows हव्यात, उदा. [[\"नाव\",\"रक्कम\"],[\"अ\",100]]")
    table = [[cell(v) for v in r] for r in rows]
    if a.get("total") and len(rows) > 1:
        line = ["एकूण"]
        for i in range(1, len(rows[0])):
            try:
                line.append(sum(float(r[i]) for r in rows[1:]))
            except (ValueError, TypeError, IndexError):
                line.append("")
        table.append(line)
    path = new_path("csv", "sheet")
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(table)
    return f"Excel साठी फाइल: {path}"


# 10 PowerPoint
@tool("powerpoint", "create", "slides")
def powerpoint(cfg, a):
    slides = a.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ValueError("slides हव्यात: [{\"title\":..,\"text\":..}]")
    path = new_path("pptx", "slides")
    winps.run("$p=New-Object -ComObject PowerPoint.Application; $d=$p.Presentations.Add(); $i=1;"
              "foreach($s in $a.slides){$x=$d.Slides.Add($i,2);"
              "$x.Shapes.Item(1).TextFrame.TextRange.Text=[string]$s.title;"
              "$x.Shapes.Item(2).TextFrame.TextRange.Text=[string]$s.text; $i++};"
              "$d.SaveAs([string]$a.path)", {"slides": slides, "path": str(path)})
    return f"PowerPoint फाइल: {path}"


# 11 टायपिंग, 16 Notepad
def save_text(text, prefix):
    path = new_path("txt", prefix)
    path.write_text(text, encoding="utf-8-sig")
    return path

@tool("typing", "type", "text")
def typing(cfg, a):
    text = need(a, "text")
    path = save_text(text, "typed")
    note = ""
    if platform.system() == "Windows":
        winps.run("Set-Clipboard -Value ([string]$a.text)", {"text": text})
        note = " Clipboard वर कॉपी केले (Ctrl+V)."
    return f"{text}\n[सेव्ह: {path}]{note}"

@tool("notepad", "open_note", "text")
def notepad(cfg, a):
    path = save_text(need(a, "text"), "note")
    open_target(str(path))
    return f"Notepad मध्ये उघडले: {path}"


# 12-15 लेखन एजंट (LLM आवश्यक)
def write(cfg, system, text):
    if not cfg.get("llm_model"):
        raise RuntimeError("या कामासाठी config.json मध्ये LLM मॉडेल जोडा")
    out = brain.chat(cfg, [{"role": "system", "content": system}, {"role": "user", "content": text}]).strip()
    if not out:
        raise RuntimeError("LLM ने रिकामे उत्तर दिले")
    save_text(out, "draft")
    return out

@tool("newswriter", "write", "facts,language")
def news(cfg, a):
    return write(cfg, "वृत्तपत्र बातमी लिही. फक्त दिलेली तथ्ये वापर; नावे, आकडे, विधाने स्वतः तयार करू नको. "
                 "पहिली ओळ हेडलाईन. भाषा: " + str(a.get("language") or "मराठी"), need(a, "facts"))

@tool("article", "write", "topic,language")
def article(cfg, a):
    return write(cfg, "लेखाचा मसुदा लिही. खात्री नसलेली तथ्ये [तपासा] अशी खूण कर; खोटी अवतरणे तयार करू नको. "
                 "भाषा: " + str(a.get("language") or "मराठी"), need(a, "topic"))

@tool("translator", "translate", "text,language")
def translate(cfg, a):
    return write(cfg, "अर्थ न बदलता फक्त भाषांतर दे. भाषा: " + need(a, "language"), need(a, "text"))

@tool("proofreader", "check", "text")
def proofread(cfg, a):
    return write(cfg, "फक्त शुद्धलेखन व व्याकरण दुरुस्त करून मजकूर दे; तथ्ये बदलू नको.", need(a, "text"))


# 17 Screenshot
@tool("screenshot", "capture")
def screenshot(cfg, a):
    path = new_path("png", "screen")
    winps.run("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
              "$r=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
              "$b=New-Object System.Drawing.Bitmap $r.Width,$r.Height;"
              "$g=[System.Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($r.Location,[System.Drawing.Point]::Empty,$r.Size);"
              "$b.Save([string]$a.path)", {"path": str(path)})
    return f"Screenshot: {path}"


# 18 सिस्टम
@tool("system", "info")
def info(cfg, a):
    d = shutil.disk_usage(ROOT)
    return (f"{platform.system()} {platform.release()}, वेळ {datetime.datetime.now():%d-%m-%Y %H:%M}, "
            f"मोकळी जागा {d.free // 10**9} GB / {d.total // 10**9} GB")


# 19 गणित (eval न वापरता)
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

def evaluate(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](evaluate(node.left), evaluate(node.right))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -evaluate(node.operand)
    raise ValueError("फक्त + - * / गणित चालते")

@tool("calculator", "calculate", "expression")
def calculate(cfg, a):
    expr = need(a, "expression")[:200]
    return f"{expr} = {evaluate(ast.parse(expr, mode='eval').body)}"


# 20 कामांची यादी
def todos():
    path = OUT / "todo.json"
    return path, json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []

@tool("planner", "add", "text")
def todo_add(cfg, a):
    OUT.mkdir(exist_ok=True)
    path, items = todos()
    items.append(need(a, "text"))
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return "यादीत जोडले"

@tool("planner", "list")
def todo_list(cfg, a):
    return "\n".join(f"{i}. {t}" for i, t in enumerate(todos()[1], 1)) or "यादी रिकामी आहे"


# माउस/कीबोर्ड एजंट
def mouse_tool(action, args=""):
    def add(fn):
        def guarded(cfg, a):
            control.require("mouse", "माउस-कीबोर्ड")
            return fn(cfg, a)
        tool("input", action, args)(guarded)
        return fn
    return add

@mouse_tool("move", "dx,dy")
def m_move(cfg, a):
    inputctl.move_by(a.get("dx", 0), a.get("dy", 0))
    return "cursor हलवला"

@mouse_tool("click", "button,times")
def m_click(cfg, a):
    inputctl.click(a.get("button", "left"), min(2, max(1, int(a.get("times", 1)))))
    return "click केले"

@mouse_tool("scroll", "amount")
def m_scroll(cfg, a):
    inputctl.scroll(max(-20, min(20, int(a.get("amount", -3)))))
    return "scroll केले"

@mouse_tool("key", "name")
def m_key(cfg, a):
    inputctl.press(need(a, "name"))
    return "key दाबली: " + a["name"]

@mouse_tool("type", "text")
def m_type(cfg, a):
    inputctl.type_text(need(a, "text"))
    return "सक्रिय विंडोमध्ये टाईप केले"


# PowerShell आणि CMD एजंट: बंद by default, प्रत्येक command आधी पुष्टी
def shell(argv, a):
    control.require("shell", "PowerShell/CMD")
    command = need(a, "command")
    if command.startswith("$news") or command in ("$last", "$image"):
        raise ValueError("command थेट लिहा")
    if platform.system() != "Windows":
        raise RuntimeError("हे काम फक्त Windows वर होते")
    done = subprocess.run(argv + [command], capture_output=True, text=True, errors="replace",
                          timeout=60, stdin=subprocess.DEVNULL, cwd=str(Path.home()))
    out = (done.stdout + done.stderr).strip()[:3000]
    if done.returncode != 0:
        raise RuntimeError(out or f"error code {done.returncode}")
    return out or "command पूर्ण झाली"

@tool("powershell", "run", "command", confirm=True)
def ps_run(cfg, a):
    return shell(["powershell", "-NoProfile", "-NonInteractive", "-Command"], a)

@tool("cmd", "run", "command", confirm=True)
def cmd_run(cfg, a):
    return shell(["cmd", "/d", "/c"], a)
