"""स्क्रीनच्या डाव्या वरच्या कोपऱ्यातील 3 x 2 इंच कंट्रोल पॅनल."""
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox

import remote
import server
import settings
from agents import control
from panel_labels import LABELS



class Panel:
    def __init__(self):
        self.cfg = server.CFG
        self.web = server.make_server()
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.remote = None
        self.root = tk.Tk()
        self.root.title("AI सहाय्यक")
        inch = self.root.winfo_fpixels("1i")
        self.root.geometry(f"{int(3 * inch)}x{int(2 * inch)}+0+0")
        self.root.attributes("-topmost", True)
        self.power = tk.Button(self.root, command=self.toggle, fg="white", font=("Segoe UI", 12, "bold"))
        self.power.pack(fill="x", padx=6, pady=4)
        self.status = tk.Label(self.root, justify="left", wraplength=int(2.8 * inch))
        self.status.pack(fill="x", padx=6)
        row = tk.Frame(self.root)
        row.pack(side="bottom", pady=4)
        for text, command in (("चॅट उघडा", self.chat), ("Settings", self.settings), ("लहान करा", self.root.iconify)):
            tk.Button(row, text=text, command=command).pack(side="left", padx=3)
        self.apply_remote()
        self.refresh()

    def chat(self):
        webbrowser.open(f"http://127.0.0.1:{self.cfg['port']}")

    def toggle(self):
        control.state["power"] = not control.state["power"]
        self.apply_remote()

    def apply_remote(self):
        wanted = control.state["power"] and control.state["remote"]
        if wanted and not self.remote:
            try:
                self.remote = remote.Remote(self.cfg, int(self.cfg.get("remote_port", 8766)))
            except OSError as e:
                control.state["remote"] = False
                messagebox.showerror("रिमोट", f"सुरू झाला नाही: {e}")
        elif not wanted and self.remote:
            self.remote.stop()
            self.remote = None

    def refresh(self):
        on = control.state["power"]
        self.power.config(text="● ON  (बंद करण्यासाठी दाबा)" if on else "○ OFF  (सुरू करण्यासाठी दाबा)",
                          bg="#1b7f3b" if on else "#9b1c1c")
        if self.remote:
            phone = "📱 फोन जोडलेला आहे" if self.remote.connected() else "फोनची वाट पाहत आहे"
            text = (f"फोनवर: http://{remote.local_ip()}:{self.cfg.get('remote_port', 8766)}\n"
                    f"कोड: {self.remote.token}\n{phone}")
        else:
            text = "रिमोट बंद"
        self.status.config(text=text)
        self.root.after(1000, self.refresh)

    def settings(self):
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.attributes("-topmost", True)
        boxes = {}
        for name, label in LABELS.items():
            boxes[name] = tk.BooleanVar(value=control.state[name])
            tk.Checkbutton(win, text=label, variable=boxes[name]).pack(anchor="w", padx=10)
        fields = {}
        for key in ("llm_provider", "llm_url", "llm_model", "llm_api_key", "font_family"):
            tk.Label(win, text=key).pack(anchor="w", padx=10)
            fields[key] = tk.Entry(win, width=48, show="*" if key == "llm_api_key" else "")
            fields[key].insert(0, str(self.cfg.get(key, "")))
            fields[key].pack(padx=10)

        def save():
            if boxes["shell"].get() and not control.state["shell"] and not messagebox.askyesno(
                    "धोका", "PowerShell/CMD ने फाइल कायमच्या डिलीट होऊ शकतात. चालू करायचे?", parent=win):
                return
            for name, var in boxes.items():
                control.state[name] = var.get()
            for key, entry in fields.items():
                self.cfg[key] = entry.get().strip()
            settings.save(self.cfg)
            self.apply_remote()
            win.destroy()

        tk.Button(win, text="सेव्ह करा", command=save).pack(pady=8)

    def run(self):
        self.root.mainloop()
        if self.remote:
            self.remote.stop()
        self.web.shutdown()


if __name__ == "__main__":
    try:
        Panel().run()
    except OSError as e:
        messagebox.showerror("AI सहाय्यक", f"सुरू झाले नाही (आधीच चालू आहे का?): {e}")
