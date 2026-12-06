"""inbox फोल्डर: 1.txt + 1.jpg, 2.txt + 2.jpg ... (पहिली ओळ = हेडलाईन)."""
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "inbox"
IMAGES = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".psd")


def read_text(path):
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):  # Notepad "Unicode"
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def attach(tasks, pasted="", uploaded="", folder=FOLDER):
    """प्रत्येक कामाला त्याच्या क्रमांकाची बातमी आणि फोटो जोडतो.
    क्रमांक 1 साठी पेस्ट/अपलोड केलेले प्रथम; नाहीतर inbox फोल्डर."""
    out = []
    for task in tasks:
        t = dict(task)
        slot = t.get("slot", 1)
        news = pasted if slot == 1 else ""
        text_file = folder / f"{slot}.txt"
        if t["action"] in ("place_headline", "place_body") and not news.strip() and text_file.is_file():
            news = read_text(text_file)
        image = uploaded if slot == 1 else ""
        if not image:
            for ext in IMAGES:
                if (folder / f"{slot}{ext}").is_file():
                    image = (folder / f"{slot}{ext}").as_posix()
                    break
        lines = news.strip().splitlines()
        t["headline"] = lines[0].strip() if lines else ""
        t["body"] = "\n".join(lines[1:]).strip() if len(lines) > 1 else news.strip()
        t["image"] = image
        out.append(t)
    return out
