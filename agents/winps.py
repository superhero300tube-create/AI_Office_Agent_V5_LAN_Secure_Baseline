"""Windows PowerShell चालवणे. डेटा फक्त environment variable मधून जातो (कोडमध्ये मिसळत नाही)."""
import json
import os
import platform
import subprocess

HEADER = ("$ErrorActionPreference='Stop';"
          "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
          "$a = $env:AGENT_ARGS | ConvertFrom-Json;")


def run(script, args=None):
    if platform.system() != "Windows":
        raise RuntimeError("हे काम फक्त Windows वर होते")
    env = dict(os.environ, AGENT_ARGS=json.dumps(args or {}))
    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-STA", "-Command", HEADER + script],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=120, env=env)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip()[:300])
    return done.stdout.strip()
