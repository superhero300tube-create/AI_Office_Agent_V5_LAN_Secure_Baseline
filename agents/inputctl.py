"""माउस आणि कीबोर्ड (Windows user32, ctypes)."""
import ctypes
import platform

KEYS = {"enter": 0x0D, "esc": 0x1B, "tab": 0x09, "backspace": 0x08, "delete": 0x2E, "space": 0x20,
        "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "home": 0x24, "end": 0x23,
        "pageup": 0x21, "pagedown": 0x22}
COMBOS = {"copy": "C", "paste": "V", "cut": "X", "undo": "Z", "redo": "Y", "save": "S", "selectall": "A"}
EXTENDED = {0x2E, 0x25, 0x26, 0x27, 0x28, 0x24, 0x23, 0x21, 0x22}


def user32():
    if platform.system() != "Windows":
        raise RuntimeError("हे काम फक्त Windows वर होते")
    u = ctypes.windll.user32
    u.SetProcessDPIAware()
    return u


def move_to(x, y):
    """x, y: मुख्य स्क्रीनवरील प्रमाण 0 ते 1."""
    u = user32()
    x, y = min(1.0, max(0.0, float(x))), min(1.0, max(0.0, float(y)))
    u.SetCursorPos(int(x * (u.GetSystemMetrics(0) - 1)), int(y * (u.GetSystemMetrics(1) - 1)))


def move_by(dx, dy):
    u = user32()

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
    p = POINT()
    u.GetCursorPos(ctypes.byref(p))
    u.SetCursorPos(p.x + int(dx), p.y + int(dy))


def click(button="left", times=1):
    u = user32()
    down, up = (0x0008, 0x0010) if button == "right" else (0x0002, 0x0004)
    for _ in range(times):
        u.mouse_event(down, 0, 0, 0, 0)
        u.mouse_event(up, 0, 0, 0, 0)


def scroll(amount):
    user32().mouse_event(0x0800, 0, 0, ctypes.c_int(int(amount) * 120), 0)


def press(name):
    name = str(name).lower()
    if name not in KEYS and name not in COMBOS:
        raise ValueError("चालणाऱ्या keys: " + ", ".join(list(KEYS) + list(COMBOS)))
    u = user32()
    if name in COMBOS:
        vk = ord(COMBOS[name])
        u.keybd_event(0x11, 0, 0, 0)
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)
        u.keybd_event(0x11, 0, 2, 0)
    else:
        vk = KEYS[name]
        flag = 1 if vk in EXTENDED else 0
        u.keybd_event(vk, 0, flag, 0)
        u.keybd_event(vk, 0, flag | 2, 0)


def type_text(text):
    """Unicode टायपिंग (मराठी/हिंदीसह)."""
    u = user32()
    word, dword, long, ptr = ctypes.c_ushort, ctypes.c_ulong, ctypes.c_long, ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", word), ("wScan", word), ("dwFlags", dword), ("time", dword), ("extra", ptr)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", long), ("dy", long), ("data", dword), ("flags", dword), ("time", dword), ("extra", ptr)]

    class UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", dword), ("u", UNION)]

    data = str(text)[:2000].replace("\r\n", "\n").encode("utf-16-le")
    for i in range(0, len(data), 2):
        code = int.from_bytes(data[i:i + 2], "little")
        if code == 10:
            press("enter")
            continue
        for flags in (0x0004, 0x0006):
            item = INPUT(1, UNION(ki=KEYBDINPUT(0, code, flags, 0, 0)))
            u.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))
