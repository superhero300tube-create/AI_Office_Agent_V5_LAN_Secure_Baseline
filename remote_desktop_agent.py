"""Secure remote desktop companion. Every session and input action needs local YES approval."""
import base64, json, os, threading, time, urllib.request
import mss
from PIL import Image
import pyautogui
BASE = os.getenv("CLOUD_RELAY_URL", "").rstrip("/")
TOKEN = os.getenv("CLOUD_DEVICE_TOKEN", "")
stop_event = threading.Event()
active_event = threading.Event()

def call(path, payload=None, timeout=20):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())

def capture_loop():
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        while not stop_event.is_set():
            if active_event.is_set():
                try:
                    shot = sct.grab(monitor)
                    img = Image.frombytes("RGB", shot.size, shot.rgb)
                    img.thumbnail((1440, 900))
                    from io import BytesIO
                    buf = BytesIO()
                    img.save(buf, format="JPEG", quality=55, optimize=True)
                    call("/agent/remote/frame", {"jpeg":base64.b64encode(buf.getvalue()).decode()}, timeout=25)
                except Exception as e:
                    print("Screen stream:", e)
            time.sleep(1.2)

def run_action(a):
    kind = a.get("kind")
    if kind == "move":
        pyautogui.moveTo(int(a["x"]*pyautogui.size().width), int(a["y"]*pyautogui.size().height), duration=0.15)
    elif kind == "click":
        pyautogui.click(int(a["x"]*pyautogui.size().width), int(a["y"]*pyautogui.size().height), button=a.get("button","left"))
    elif kind == "key":
        pyautogui.press(a["key"])
    elif kind == "type":
        pyautogui.write(a["text"], interval=0.02)
    elif kind == "scroll":
        pyautogui.scroll(int(a["amount"]))

def main():
    if not BASE.startswith("https://") or not TOKEN:
        raise SystemExit("Set CLOUD_RELAY_URL (https://...) and CLOUD_DEVICE_TOKEN.")
    print("Secure Remote Desktop companion. Keep this terminal visible.")
    print("A PC-side YES is required to start the session and for EVERY input action.")
    threading.Thread(target=capture_loop, daemon=True).start()
    while not stop_event.is_set():
        try:
            data = call("/agent/remote/poll")
            a = data.get("action")
            if not a:
                time.sleep(1)
                continue
            kind = a.get("kind")
            if kind == "start":
                answer = input("Mobile requested screen access. Approve session? Type YES: ").strip()
                if answer == "YES":
                    active_event.set()
                    call("/agent/remote/state", {"active":True})
                    print("Remote screen active. Stop from mobile or Ctrl+C.")
                else:
                    call("/agent/remote/state", {"active":False})
                    print("Session denied.")
            elif kind == "stop":
                active_event.clear()
                call("/agent/remote/state", {"active":False})
                print("Remote session stopped.")
            elif active_event.is_set() and kind == "move":
                run_action(a)
            elif active_event.is_set():
                print("Mobile input action:", kind, a)
                answer = input("Approve this exact click/key/type/scroll? Type YES: ").strip()
                if answer == "YES":
                    try:
                        run_action(a)
                        call("/agent/remote/result", {"id":a.get("id"),"ok":True,"message":"Executed"})
                    except Exception as e:
                        call("/agent/remote/result", {"id":a.get("id"),"ok":False,"message":str(e)})
                else:
                    call("/agent/remote/result", {"id":a.get("id"),"ok":False,"message":"Declined locally"})
            else:
                print("Ignored action: no active local session.")
        except KeyboardInterrupt:
            stop_event.set()
        except Exception as e:
            print("Relay error:", e)
            time.sleep(3)
    active_event.clear()
    try: call("/agent/remote/state", {"active":False})
    except Exception: pass

if __name__ == "__main__":
    main()
