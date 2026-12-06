"""परवानगी विचारून सेटिंग्ज करणे आणि Desktop shortcut बनवणे. Admin अधिकार लागत नाहीत."""
import platform
import sys
from pathlib import Path

import settings
from agents import control, winps
from panel_labels import LABELS

ROOT = Path(__file__).resolve().parent


def ask(question):
    return input(question + " [y/N]: ").strip().lower() in ("y", "yes", "हो")


def main():
    if platform.system() != "Windows":
        sys.exit("इन्स्टॉलर फक्त Windows साठी आहे")
    print("AI सहाय्यक: हे ॲप तुमच्या आदेशाने ॲप उघडू शकते, फाइल तयार करू शकते आणि ब्राउझर चालवू शकते.")
    if not ask("इन्स्टॉल करायचे?"):
        return
    cfg = settings.load()
    for name, label in LABELS.items():
        control.state[name] = ask(f"परवानगी द्यायची: {label}?")
    settings.save(cfg)
    if ask("Desktop वर shortcut बनवायचा?"):
        winps.run("$d=[Environment]::GetFolderPath('Desktop');"
                  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'AI Sahayyak.lnk'));"
                  "$s.TargetPath=[string]$a.exe;$s.Arguments=[string]$a.args;$s.WorkingDirectory=[string]$a.dir;$s.Save()",
                  {"exe": str(Path(sys.executable).with_name("pythonw.exe")),
                   "args": f'"{ROOT / "panel.py"}"', "dir": str(ROOT)})
    print("झाले. Shortcut किंवा start_panel.bat ने सुरू करा.")


if __name__ == "__main__":
    main()
