"""Outbound cloud connector. All incoming requests require explicit local console approval."""
import json
import os
import time
import urllib.error
import urllib.request

import settings
from agents.orchestrator import Orchestrator

BASE = os.getenv("CLOUD_RELAY_URL", "").rstrip("/")
TOKEN = os.getenv("CLOUD_DEVICE_TOKEN", "")

def call(path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers={
        "Authorization":"Bearer " + TOKEN,
        "Content-Type":"application/json"
    })
    with urllib.request.urlopen(req, timeout=35) as response:
        return json.loads(response.read().decode("utf-8"))

def main():
    if not BASE.startswith("https://") or not TOKEN:
        raise SystemExit("Set CLOUD_RELAY_URL (https://...) and CLOUD_DEVICE_TOKEN before starting.")
    cfg = settings.load()
    agent = Orchestrator(cfg)
    print("AI Office Agent V5 cloud connector started.")
    print("Requests will NOT run until you approve them here. Press Ctrl+C to stop.")
    while True:
        try:
            data = call("/agent/poll")
            job = data.get("job")
            if not job:
                time.sleep(5)
                continue
            print("\nRemote request:", job.get("message",""))
            answer = input("Approve on this Windows PC? Type YES to run: ").strip()
            if answer == "YES":
                try:
                    reply = str(agent.handle(job["message"]))[:4000]
                except Exception as exc:
                    reply = "Agent error: " + str(exc)
            else:
                reply = "Declined locally on the Windows PC."
            call("/agent/result", {"id":job.get("id",""), "reply":reply})
            print("Request completed.")
        except KeyboardInterrupt:
            raise
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            print("Relay connection issue:", exc)
            time.sleep(8)

if __name__ == "__main__":
    main()
