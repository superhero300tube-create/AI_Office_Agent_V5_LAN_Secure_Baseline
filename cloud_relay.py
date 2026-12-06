"""Internet portal relay. It never executes PC commands on the cloud host."""
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import defaultdict, deque
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(title="AI Office Agent V5 Secure Relay")
OWNER_USERNAME = os.getenv("OWNER_USERNAME", "owner")
OWNER_PASSWORD = os.getenv("OWNER_PASSWORD", "")
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "")
SESSION_SECRET = os.getenv("SESSION_SECRET", "")
# Temporary public portal mode for controlled testing. Keep False for normal use.
PORTAL_TEST_MODE = os.getenv("PORTAL_TEST_MODE", "false").lower() in ("1", "true", "yes", "on")
sessions = {}
login_attempts = defaultdict(deque)
jobs = deque(maxlen=100)
results = deque(maxlen=100)
device_last_seen = 0.0

def ready():
    return bool(OWNER_PASSWORD and DEVICE_TOKEN and len(SESSION_SECRET) >= 32)

def signed_session():
    raw = secrets.token_urlsafe(32)
    sig = hmac.new(SESSION_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return raw + "." + sig

def valid_session(value):
    if not ready() or not value or "." not in value:
        return None
    raw, sig = value.rsplit(".", 1)
    expected = hmac.new(SESSION_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    record = sessions.get(raw)
    if not record or record["expires"] < time.time():
        sessions.pop(raw, None)
        return None
    return raw, record

def owner(request):
    if PORTAL_TEST_MODE:
        return ("test-mode", {"csrf": ""})
    value = request.cookies.get("v5_session")
    found = valid_session(value)
    if not found:
        raise HTTPException(401, "Please sign in")
    return found

def check_csrf(request, record):
    if PORTAL_TEST_MODE:
        return
    if not hmac.compare_digest(request.headers.get("X-CSRF-Token", ""), record["csrf"]):
        raise HTTPException(403, "CSRF check failed")

def check_device(request):
    supplied = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if not ready() or not hmac.compare_digest(supplied, DEVICE_TOKEN):
        raise HTTPException(401, "Device authentication failed")

@app.get("/health")
def health():
    return {"status":"ok", "configured":ready()}

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML

@app.post("/api/login")
async def login(request: Request, response: Response):
    if PORTAL_TEST_MODE:
        return {"ok": True, "test_mode": True, "note": "Login is disabled for testing."}
    if not ready():
        raise HTTPException(503, "Portal setup required: configure OWNER_PASSWORD, DEVICE_TOKEN and SESSION_SECRET.")
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    attempts = login_attempts[ip]
    while attempts and attempts[0] < now - 600:
        attempts.popleft()
    if len(attempts) >= 8:
        raise HTTPException(429, "Too many login attempts. Try again later.")
    body = await request.json()
    username = str(body.get("username", ""))
    password = str(body.get("password", ""))
    if not (hmac.compare_digest(username, OWNER_USERNAME) and hmac.compare_digest(password, OWNER_PASSWORD)):
        attempts.append(now)
        raise HTTPException(401, "Invalid username or password")
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    sessions[token] = {"csrf":csrf, "expires":now + 12*60*60}
    response.set_cookie("v5_session", signed_session_for(token), httponly=True, secure=True, samesite="strict", max_age=43200, path="/")
    return {"ok":True, "csrf":csrf}

def signed_session_for(raw):
    sig = hmac.new(SESSION_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return raw + "." + sig

@app.post("/api/logout")
async def logout(request: Request):
    raw, record = owner(request)
    check_csrf(request, record)
    sessions.pop(raw, None)
    response = JSONResponse({"ok":True})
    response.delete_cookie("v5_session", path="/")
    return response

@app.get("/api/status")
async def status(request: Request):
    owner(request)
    return {"device_connected": time.time() - device_last_seen < 45, "pending":len(jobs), "last_result":results[-1] if results else None}

@app.post("/api/command")
async def command(request: Request):
    raw, record = owner(request)
    check_csrf(request, record)
    body = await request.json()
    message = str(body.get("message", "")).strip()
    if not message or len(message) > 2000:
        raise HTTPException(400, "Message must be 1–2000 characters")
    job = {"id":secrets.token_hex(12), "message":message, "created":int(time.time())}
    jobs.append(job)
    return {"ok":True, "job_id":job["id"], "note":"Waiting for the Windows PC to approve this request."}

@app.get("/agent/poll")
async def poll(request: Request):
    global device_last_seen
    check_device(request)
    device_last_seen = time.time()
    if jobs:
        return {"job":jobs.popleft()}
    return {"job":None}

@app.post("/agent/result")
async def result(request: Request):
    check_device(request)
    body = await request.json()
    results.append({"id":str(body.get("id",""))[:40], "reply":str(body.get("reply",""))[:4000], "time":int(time.time())})
    return {"ok":True}

HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Office Agent V5</title>
<style>body{font:16px system-ui;max-width:760px;margin:40px auto;padding:0 16px;background:#101827;color:#eef}section{background:#1d2a40;padding:20px;border-radius:14px;margin:14px 0}input,textarea,button{font:inherit;padding:12px;border-radius:8px;border:0;margin:6px 0;width:100%;box-sizing:border-box}button{background:#6da9ff;color:#081323;font-weight:700;cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}.muted{color:#b7c4d8}</style>
<h1>AI Office Agent V5</h1><p class="muted">Secure remote request portal · PC approval required for every request</p>
<section id="testNotice" hidden><strong>TEST MODE:</strong> Owner login is temporarily disabled. PC approval is still required for every request.</section>
<section id="login" hidden><h2>Owner login</h2><input id="user" autocomplete="username" placeholder="Username"><input id="pass" type="password" autocomplete="current-password" placeholder="Password"><button onclick="login()">Sign in</button></section>
<section id="app"><h2>Windows PC</h2><p id="status">Checking connection…</p><textarea id="message" rows="4" placeholder="Enter a request for your Windows PC agent"></textarea><button onclick="send()">Send request</button><pre id="output"></pre><button onclick="logout()">Sign out</button></section>
<script>
let csrf="";
const TEST_MODE = __TEST_MODE__;
const el=(id)=>document.getElementById(id);
if(TEST_MODE){el("testNotice").hidden=false;el("app").hidden=false;}
async function api(path,body){const r=await fetch(path,{method:body!==undefined?"POST":"GET",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:body!==undefined?JSON.stringify(body):undefined});const d=await r.json().catch(()=>({detail:"Invalid server response"}));if(!r.ok)throw Error(d.detail||("HTTP "+r.status));return d}
async function login(){const button=el("login").querySelector("button");button.disabled=true;try{const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username:el("user").value,password:el("pass").value})});const d=await r.json().catch(()=>({detail:"Invalid server response"}));if(!r.ok)throw Error(d.detail||("HTTP "+r.status));csrf=d.csrf;el("login").hidden=true;el("app").hidden=false;await refresh()}catch(e){alert("Login failed: "+e.message)}finally{button.disabled=false}}
async function send(){try{const text=el("message").value.trim();if(!text)throw Error("Please enter a request.");const d=await api("/api/command",{message:text});el("output").textContent="Request queued: "+d.job_id+"\n"+d.note;el("message").value=""}catch(e){alert("Send failed: "+e.message)}}
async function refresh(){try{const d=await api("/api/status");el("status").textContent=d.device_connected?"Windows PC connected":"Windows PC offline · Start start_cloud_agent.bat on your PC";if(d.last_result)el("output").textContent="Latest PC response:\n"+d.last_result.reply}catch(e){el("status").textContent="Backend error: "+e.message}}
async function logout(){try{await api("/api/logout",{})}catch(e){}location.reload()}
if(TEST_MODE)refresh();
setInterval(()=>{if(!el("app").hidden)refresh()},7000);
</script></html>""".replace("__TEST_MODE__", "true" if PORTAL_TEST_MODE else "false")
