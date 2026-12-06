"""InDesign कार्यकारी एजंट: कार्य-सूची ExtendScript द्वारे InDesign मध्ये चालवतो."""
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build_script(tasks, context, result_path):
    library = (ROOT / "jsx" / "actions.jsx").read_text(encoding="utf-8")
    # json.dumps (ASCII) हे सुरक्षित JavaScript literal आहे
    return (library + "\nrunTasks(" + json.dumps(tasks) + "," + json.dumps(context)
            + "," + json.dumps(Path(result_path).as_posix()) + ");\n")


def _launch(script_path):
    p = Path(script_path).as_posix()
    system = platform.system()
    if system == "Windows":
        env = dict(os.environ, AGENT_JSX=p)
        ps = ("$ErrorActionPreference='Stop';"
              "$app = New-Object -ComObject InDesign.Application;"
              "$code = '$.evalFile(File(\"' + $env:AGENT_JSX.Replace('\"','') + '\"))';"
              "$app.DoScript($code, 1246973031) | Out-Null")
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps]
    elif system == "Darwin":
        env = None
        cmd = ["osascript", "-e",
               'tell application id "com.adobe.InDesign" to do script '
               f'(POSIX file {json.dumps(p, ensure_ascii=False)}) language javascript']
    else:
        raise RuntimeError("InDesign फक्त Windows किंवा macOS वर चालते")
    done = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                          timeout=180, env=env)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip()[:400])


def execute(cfg, tasks, context):
    """प्रत्येक पायरीचा निकाल: [{ok, action, message}]"""
    if cfg.get("mock_mode"):
        return [{"ok": True, "action": t["action"], "message": "(सराव मोड) " + t["action"]}
                for t in tasks]
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "task.jsx"
        result = Path(tmp) / "result.txt"
        script.write_text(build_script(tasks, context, result), encoding="utf-8-sig")
        try:
            _launch(script)
            lines = result.read_text(encoding="utf-8-sig").splitlines()
        except Exception as e:
            return [{"ok": False, "action": "connect", "message": f"InDesign शी संपर्क झाला नाही: {e}"}]
    out = []
    for line in lines:
        parts = line.split("\t", 2)
        if len(parts) == 3:
            out.append({"ok": parts[0] == "OK", "action": parts[1], "message": parts[2]})
    return out or [{"ok": False, "action": "result", "message": "InDesign कडून निकाल आला नाही"}]
