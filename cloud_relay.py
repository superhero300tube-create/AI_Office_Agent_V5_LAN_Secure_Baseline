"""Internet portal relay. It never executes PC commands on the cloud host."""
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import defaultdict, deque
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, Response
import base64
import binascii

app = FastAPI(title="AI Office Agent V5 Secure Relay")
OWNER_USERNAME = os.getenv("OWNER_USERNAME", "owner")
OWNER_PASSWORD = os.getenv("OWNER_PASSWORD", "")
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "")
SESSION_SECRET = os.getenv("SESSION_SECRET", "")
# Temporary public portal mode for controlled testing. Keep False for normal use.
PORTAL_TEST_MODE = False  # Require owner login for remote desktop
sessions = {}
login_attempts = defaultdict(deque)
jobs = deque(maxlen=100)
results = deque(maxlen=100)
device_last_seen = 0.0
remote_requested = False
remote_active = False
remote_frame = b''
remote_frame_time = 0.0
remote_actions = deque(maxlen=100)
remote_results = deque(maxlen=30)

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


@app.get("/api/remote/status")
async def remote_status(request: Request):
    owner(request)
    return {"requested":remote_requested,"active":remote_active,"frame_age":(time.time()-remote_frame_time) if remote_frame_time else None,"queued":len(remote_actions)}

@app.post("/api/remote/request")
async def remote_request(request: Request):
    global remote_requested
    raw, record = owner(request)
    check_csrf(request, record)
    if not remote_requested and not remote_active:
        remote_requested = True
        remote_actions.append({"id":secrets.token_hex(8),"kind":"start"})
    return {"ok":True,"message":"PC वर YES दाबून screen session मंजूर करा."}

@app.post("/api/remote/stop")
async def remote_stop(request: Request):
    global remote_requested, remote_active
    raw, record = owner(request)
    check_csrf(request, record)
    remote_requested = False
    remote_active = False
    remote_actions.append({"id":secrets.token_hex(8),"kind":"stop"})
    return {"ok":True,"message":"Remote session बंद करण्याची विनंती पाठवली."}

@app.get("/api/remote/frame")
async def remote_get_frame(request: Request):
    owner(request)
    if not remote_active or not remote_frame:
        raise HTTPException(404,"Remote screen is not active")
    return Response(content=remote_frame,media_type="image/jpeg",headers={"Cache-Control":"no-store"})

@app.post("/api/remote/action")
async def remote_action(request: Request):
    raw, record = owner(request)
    check_csrf(request, record)
    if not remote_active:
        raise HTTPException(409,"PC ने Remote Desktop session मंजूर केलेले नाही.")
    body = await request.json()
    kind = str(body.get("kind",""))
    if kind not in {"move","click","key","hotkey","type","scroll"}:
        raise HTTPException(400,"Unsupported action")
    action = {"id":secrets.token_hex(8),"kind":kind}
    if kind in {"move","click"}:
        try:
            x,y = float(body.get("x")),float(body.get("y"))
        except (TypeError,ValueError):
            raise HTTPException(400,"Invalid coordinates")
        if not (0 <= x <= 1 and 0 <= y <= 1):
            raise HTTPException(400,"Invalid coordinates")
        if kind == "move":
            action.update({"x":x,"y":y})
        else:
            button = str(body.get("button","left"))
            if button not in {"left","right","middle"}:
                raise HTTPException(400,"Invalid mouse button")
            action.update({"x":x,"y":y,"button":button})
    elif kind == "key":
        key = str(body.get("key","")).lower()
        allowed_keys = set("abcdefghijklmnopqrstuvwxyz0123456789") | {"ctrl","shift","alt","win","enter","esc","tab","backspace","delete","space","up","down","left","right","home","end","pageup","pagedown","insert","capslock","printscreen","pause","numlock","f1","f2","f3","f4","f5","f6","f7","f8","f9","f10","f11","f12","-","=","[","]","\\",";",",",".","/","+","*"}
        if key not in allowed_keys:
            raise HTTPException(400,"Key not allowed")
        action["key"] = key
    elif kind == "hotkey":
        keys = body.get("keys", [])
        allowed = set("abcdefghijklmnopqrstuvwxyz0123456789") | {"ctrl","shift","alt","win","enter","esc","tab","backspace","delete","space","up","down","left","right","home","end","pageup","pagedown","insert","capslock","printscreen","pause","numlock","f1","f2","f3","f4","f5","f6","f7","f8","f9","f10","f11","f12","-","=","[","]","\\",";",",",".","/","+","*"}
        if not isinstance(keys, list) or not 1 <= len(keys) <= 6 or any(str(k).lower() not in allowed for k in keys):
            raise HTTPException(400,"Invalid hotkey")
        action["keys"] = [str(k).lower() for k in keys]
    elif kind == "type":
        value = str(body.get("text",""))
        if not value or len(value) > 200:
            raise HTTPException(400,"Text must be 1-200 characters")
        action["text"] = value
    else:
        amount = int(body.get("amount",0))
        if amount not in {-5,-3,-1,1,3,5}:
            raise HTTPException(400,"Invalid scroll amount")
        action["amount"] = amount
    if len(remote_actions) >= 90:
        raise HTTPException(429,"Remote action queue is full")
    remote_actions.append(action)
    return {"ok":True,"id":action["id"],"message":"PC terminal वर YES मंजूर केल्यावरच कृती होईल."}

@app.get("/agent/remote/poll")
async def remote_agent_poll(request: Request):
    check_device(request)
    if remote_actions:
        return {"action":remote_actions.popleft()}
    return {"action":None}

@app.post("/agent/remote/state")
async def remote_agent_state(request: Request):
    global remote_active, remote_requested
    check_device(request)
    body = await request.json()
    remote_active = bool(body.get("active",False))
    if not remote_active:
        remote_requested = False
    return {"ok":True,"active":remote_active}

@app.post("/agent/remote/frame")
async def remote_agent_frame(request: Request):
    global remote_frame, remote_frame_time
    check_device(request)
    if not remote_active:
        raise HTTPException(409,"Remote session is not active")
    body = await request.json()
    try:
        frame = base64.b64decode(str(body.get("jpeg","")),validate=True)
    except (binascii.Error,ValueError):
        raise HTTPException(400,"Invalid image data")
    if not frame.startswith(bytes([255,216])) or len(frame) > 2000000:
        raise HTTPException(400,"JPEG must be valid and under 2 MB")
    remote_frame = frame
    remote_frame_time = time.time()
    return {"ok":True}

@app.post("/agent/remote/result")
async def remote_agent_result(request: Request):
    check_device(request)
    body = await request.json()
    remote_results.append({"id":str(body.get("id",""))[:40],"ok":bool(body.get("ok")),"message":str(body.get("message",""))[:300],"time":int(time.time())})
    return {"ok":True}

HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Office Agent V5</title>
<style>body{font:16px system-ui;max-width:760px;margin:40px auto;padding:0 16px;background:#101827;color:#eef}section{background:#1d2a40;padding:20px;border-radius:14px;margin:14px 0}input,textarea,button{font:inherit;padding:12px;border-radius:8px;border:0;margin:6px 0;width:100%;box-sizing:border-box}button{background:#6da9ff;color:#081323;font-weight:700;cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}.muted{color:#b7c4d8}.keyboard-shell{background:#0b1220;border:1px solid #53627a;border-radius:14px;padding:10px;margin-top:10px;box-shadow:inset 0 1px 0 #34445e}.keyboard-row{display:flex;gap:5px;margin:5px 0;justify-content:center}.keycap{flex:1;min-width:0;height:42px;padding:3px 2px!important;margin:0!important;border:1px solid #72839c!important;border-bottom:4px solid #42516a!important;border-radius:7px!important;background:linear-gradient(180deg,#f5f7fb,#cbd5e1)!important;color:#111827!important;font-weight:700;font-size:12px!important;box-shadow:0 2px 3px #0008;touch-action:manipulation}.keycap:active{transform:translateY(2px);border-bottom-width:2px!important}.keycap.mod{background:linear-gradient(180deg,#ffe29a,#d69a28)!important}.keycap.wide{flex:1.6}.keycap.xwide{flex:2.2}.keycap.space{flex:5}.keyboard-main{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;align-items:start}.keyboard-side{display:grid;grid-template-columns:repeat(3,minmax(30px,1fr));gap:4px}.keyboard-side .keycap{height:42px}@media(max-width:480px){.keyboard-shell{padding:6px}.keyboard-row{gap:3px}.keycap{height:36px;font-size:10px!important}.keyboard-side{grid-template-columns:repeat(3,minmax(26px,1fr));gap:3px}}</style>
<h1>AI Office Agent V5</h1><p class="muted">Secure remote request portal · PC approval required for every request</p>
<section id="testNotice" hidden><strong>TEST MODE:</strong> Owner login is temporarily disabled. PC approval is still required for every request.</section>
<section id="login"><h2>Owner login</h2><input id="user" autocomplete="username" placeholder="Username"><input id="pass" type="password" autocomplete="current-password" placeholder="Password"><button onclick="login()">Sign in</button></section>
<section id="app" hidden><h2>Windows PC</h2><p id="status">Checking connection…</p><textarea id="message" rows="4" placeholder="PC Agent ला काम सांगा — मराठी / हिंदी / English"></textarea><div style="display:grid;grid-template-columns:1fr 1fr;gap:8px"><button onclick="send()">Send text command</button><button id="voiceButton" type="button" onclick="toggleVoice()">🎙️ Voice message</button></div><p id="voiceStatus" class="muted">Text किंवा voice message वापरा. Voice साठी browser microphone permission आवश्यक आहे.</p><pre id="output"></pre>

<section id="remote"><h2>Secure Remote Desktop</h2><p id="remoteStatus">Session बंद आहे.</p><button onclick="remoteStart()">PC Screen सुरू करा</button><button onclick="remoteStop()">Session बंद करा</button><button onclick="saveScreenshot()">Screenshot</button><div id="screenViewport" style="display:none;width:100%;height:65vh;overflow:auto;background:#080d16;border:1px solid #526078;touch-action:pan-x pan-y;overscroll-behavior:contain"><img id="screen" alt="PC screen" style="display:block;width:100%;height:auto;max-width:none;object-fit:fill;touch-action:manipulation;user-select:none"></div><div style="display:flex;gap:8px;align-items:center"><button type="button" onclick="changeZoom(-0.25)">− Zoom Out</button><span id="zoomLabel">100%</span><button type="button" onclick="changeZoom(0.25)">+ Zoom In</button><button type="button" onclick="resetZoom()">Reset</button></div><p class="muted">स्क्रीनवर जिथे बोट ठेवाल तिथे click होईल. खाली click mode निवडा.</p><div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px"><button onclick="remoteClick('left')">Left Click Mode</button><button onclick="remoteClick('right')">Right Click Mode</button><button onclick="remoteClick('middle')">Middle Click Mode</button><button onclick="remoteKey('enter')">Enter</button><button onclick="remoteKey('esc')">Esc</button><button onclick="remoteKey('tab')">Tab</button><button onclick="remoteScroll(3)">Scroll Up</button><button onclick="remoteScroll(-3)">Scroll Down</button></div><input id="remoteText" maxlength="200" placeholder="PC वर टाइप करण्यासाठी मजकूर"><button onclick="remoteType()">Type on PC</button><h3>पूर्ण PC Keyboard</h3><p class="muted">Ctrl / Shift / Alt / Win निवडा; नंतर अक्षर किंवा shortcut key दाबा.</p><div class="keyboard-shell"><div id="modifierKeys" class="keyboard-row"></div><div id="functionKeyboard"></div><div class="keyboard-main"><div id="fullKeyboard"></div><div><p class="muted">Navigation</p><div id="navigationKeyboard" class="keyboard-side"></div><p class="muted">Number Pad</p><div id="numpadKeyboard" class="keyboard-side"></div></div></div></div><p class="muted">Remote session सुरू करताना PC वर एकदा YES द्या. Session सुरू असताना स्क्रीनवरील touch थेट निवडलेल्या click mode ने काम करेल.</p></section>
</section>

<script>
let csrf="";
const TEST_MODE = __TEST_MODE__;
const el=(id)=>document.getElementById(id);
if(TEST_MODE){el("testNotice").hidden=false;el("app").hidden=false;}
async function api(path,body){const r=await fetch(path,{method:body!==undefined?"POST":"GET",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:body!==undefined?JSON.stringify(body):undefined});const d=await r.json().catch(()=>({detail:"Invalid server response"}));if(!r.ok)throw Error(d.detail||("HTTP "+r.status));return d}
async function login(){const button=el("login").querySelector("button");button.disabled=true;try{const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username:el("user").value,password:el("pass").value})});const d=await r.json().catch(()=>({detail:"Invalid server response"}));if(!r.ok)throw Error(d.detail||("HTTP "+r.status));csrf=d.csrf;el("login").hidden=true;el("app").hidden=false;await refresh()}catch(e){alert("Login failed: "+e.message)}finally{button.disabled=false}}
async function send(){try{const text=el("message").value.trim();if(!text)throw Error("Please enter a request.");const d=await api("/api/command",{message:text});el("output").textContent="YOU: "+text+"\\n\\nAgent request queued: "+d.job_id+"\\n"+d.note+"\\n\\nWindows PC terminal वर YES दिल्यानंतरच Agent काम सुरू करेल.";el("message").value=""}catch(e){alert("Send failed: "+e.message)}}\nlet voiceRecognition=null;\nfunction toggleVoice(){const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;if(!Speech){el("voiceStatus").textContent="या browser मध्ये voice input उपलब्ध नाही. Chrome वापरा किंवा text टाइप करा.";return}if(voiceRecognition){voiceRecognition.stop();voiceRecognition=null;el("voiceButton").textContent="🎙️ Voice message";return}voiceRecognition=new Speech();voiceRecognition.lang="mr-IN";voiceRecognition.continuous=false;voiceRecognition.interimResults=true;voiceRecognition.onstart=()=>{el("voiceButton").textContent="⏹️ Stop voice";el("voiceStatus").textContent="ऐकत आहे… बोला.";};voiceRecognition.onresult=e=>{let finalText="";for(let i=e.resultIndex;i<e.results.length;i++){if(e.results[i].isFinal)finalText+=e.results[i][0].transcript}if(finalText){el("message").value=(el("message").value+" "+finalText).trim();el("voiceStatus").textContent="Voice text तयार आहे. Send दाबून Agent कडे पाठवा."}};voiceRecognition.onerror=e=>{el("voiceStatus").textContent="Voice error: "+e.error+" — microphone permission तपासा."};voiceRecognition.onend=()=>{voiceRecognition=null;el("voiceButton").textContent="🎙️ Voice message"};voiceRecognition.start()}
async function refresh(){try{const d=await api("/api/status");el("status").textContent=d.device_connected?"Windows PC connected":"Windows PC offline · Start start_cloud_agent.bat on your PC";if(d.last_result)el("output").textContent="Latest PC response:\\n"+d.last_result.reply}catch(e){el("status").textContent="Backend error: "+e.message}}

async function remoteApi(path,body){const r=await fetch(path,{method:body!==undefined?"POST":"GET",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:body!==undefined?JSON.stringify(body):undefined});const d=await r.json().catch(()=>({detail:"Server error"}));if(!r.ok)throw Error(d.detail||("HTTP "+r.status));return d}
async function remoteStart(){try{const d=await remoteApi("/api/remote/request",{});el("remoteStatus").textContent=d.message}catch(e){alert(e.message)}}
async function remoteStop(){try{const d=await remoteApi("/api/remote/stop",{});el("remoteStatus").textContent=d.message;el("screenViewport").style.display="none"}catch(e){alert(e.message)}}
async function remoteSend(data){try{const d=await remoteApi("/api/remote/action",data);el("remoteStatus").textContent=d.message}catch(e){alert(e.message)}}
let remotePoint={x:0.5,y:0.5};let clickButton="left";let screenZoom=1;let modifiers=new Set();let pinchStartDistance=0;let pinchStartZoom=1;let pinchMidpoint={x:0,y:0};let suppressScreenTap=false;
function touchDistance(t1,t2){const dx=t2.clientX-t1.clientX,dy=t2.clientY-t1.clientY;return Math.hypot(dx,dy)}
function handlePinchStart(e){if(e.touches.length===2){pinchStartDistance=touchDistance(e.touches[0],e.touches[1]);pinchStartZoom=screenZoom;const r=el("screenViewport").getBoundingClientRect();pinchMidpoint={x:(e.touches[0].clientX+e.touches[1].clientX)/2-r.left,y:(e.touches[0].clientY+e.touches[1].clientY)/2-r.top};suppressScreenTap=true;e.preventDefault()}}
function handlePinchMove(e){if(e.touches.length===2&&pinchStartDistance>0){e.preventDefault();const ratio=touchDistance(e.touches[0],e.touches[1])/pinchStartDistance;const next=Math.max(1,Math.min(3,pinchStartZoom*ratio));const factor=next/screenZoom;const viewport=el("screenViewport");const anchorX=viewport.scrollLeft+pinchMidpoint.x,anchorY=viewport.scrollTop+pinchMidpoint.y;screenZoom=next;applyZoom();viewport.scrollLeft=Math.max(0,anchorX*factor-pinchMidpoint.x);viewport.scrollTop=Math.max(0,anchorY*factor-pinchMidpoint.y)}}
function handlePinchEnd(e){if(e.touches.length<2)pinchStartDistance=0;if(e.changedTouches.length&&suppressScreenTap){setTimeout(()=>{suppressScreenTap=false},350)}}
function applyZoom(){el("screen").style.width=(screenZoom*100)+"%";el("zoomLabel").textContent=Math.round(screenZoom*100)+"%"}
function changeZoom(delta){screenZoom=Math.max(1,Math.min(3,screenZoom+delta));applyZoom()}
function resetZoom(){screenZoom=1;applyZoom();el("screenViewport").scrollTo({left:0,top:0,behavior:"smooth"})}
function remoteClick(button){clickButton=button;el("remoteStatus").textContent=button.toUpperCase()+" CLICK MODE निवडला. आता PC स्क्रीनवर touch करा."}
function remoteKey(key){const keys=[...modifiers,key];remoteSend({kind:keys.length>1?"hotkey":"key",...(keys.length>1?{keys}:{key})});modifiers.clear();renderModifiers()}
function toggleModifier(key){if(modifiers.has(key))modifiers.delete(key);else modifiers.add(key);renderModifiers()}
function keyButton(label,key,container,cls=""){const b=document.createElement("button");b.type="button";b.className="keycap "+cls;b.textContent=label;b.onclick=()=>remoteKey(key);(typeof container==="string"?el(container):container).appendChild(b)}
function makeRow(container,items){const row=document.createElement("div");row.className="keyboard-row";items.forEach(x=>keyButton(x[0],x[1],row,x[2]||""));el(container).appendChild(row)}
function renderModifiers(){el("modifierKeys").innerHTML="";["ctrl","shift","alt","win"].forEach(k=>{const b=document.createElement("button");b.type="button";b.className="keycap wide"+(modifiers.has(k)?" mod":"");b.textContent=k.toUpperCase()+(modifiers.has(k)?" ✓":"");b.onclick=()=>toggleModifier(k);el("modifierKeys").appendChild(b)})}
function buildKeyboard(){renderModifiers();["functionKeyboard","fullKeyboard","navigationKeyboard","numpadKeyboard"].forEach(id=>el(id).innerHTML="");
makeRow("functionKeyboard",[["Esc","esc"],...Array.from({length:12},(_,i)=>["F"+(i+1),"f"+(i+1)])]);
makeRow("fullKeyboard",[["~","`"],["1","1"],["2","2"],["3","3"],["4","4"],["5","5"],["6","6"],["7","7"],["8","8"],["9","9"],["0","0"],["-","-"],["=","="],["Backspace","backspace","wide"]]);
makeRow("fullKeyboard",[["Tab","tab","wide"],...Array.from("qwertyuiop",k=>[k.toUpperCase(),k]),["[","["],["]","]"],["\\","\\"]]);
makeRow("fullKeyboard",[["Caps","capslock","wide"],...Array.from("asdfghjkl",k=>[k.toUpperCase(),k]),[";",";"],["'","'"],["Enter","enter","wide"]]);
makeRow("fullKeyboard",[["Shift","shift","xwide"],...Array.from("zxcvbnm",k=>[k.toUpperCase(),k]),[",",","],[".", "."],["/","/"],["Shift","shift","xwide"]]);
makeRow("fullKeyboard",[["Ctrl","ctrl","wide"],["Win","win","wide"],["Alt","alt","wide"],["Space","space","space"],["Alt","alt","wide"],["Ctrl","ctrl","wide"]]);
[["Ins","insert"],["Home","home"],["PgUp","pageup"],["Del","delete"],["End","end"],["PgDn","pagedown"],["↑","up"],["←","left"],["↓","down"],["→","right"],["PrtSc","printscreen"],["Pause","pause"]].forEach(x=>keyButton(x[0],x[1],"navigationKeyboard"));
[["Num","numlock"],["/","/"],["*","*"],["-","-"],["7","7"],["8","8"],["9","9"],["+","+"],["4","4"],["5","5"],["6","6"],["1","1"],["2","2"],["3","3"],["Enter","enter"],["0","0"],[".","." ]].forEach(x=>keyButton(x[0],x[1],"numpadKeyboard"))}function saveScreenshot(){const img=el("screen");if(!img.src||!img.naturalWidth){alert("PC screen frame उपलब्ध नाही.");return}const a=document.createElement("a");a.href=img.src;a.download="PC-Screenshot-"+new Date().toISOString().replace(/[:.]/g,"-")+".jpg";a.click()}
function remoteType(){const value=el("remoteText").value;if(value){remoteSend({kind:"type",text:value});el("remoteText").value=""}}
function remoteScroll(amount){remoteSend({kind:"scroll",amount})}
const screenViewport=el("screenViewport");
screenViewport.addEventListener("touchstart",handlePinchStart,{passive:false});
screenViewport.addEventListener("touchmove",handlePinchMove,{passive:false});
screenViewport.addEventListener("touchend",handlePinchEnd,{passive:false});
screenViewport.addEventListener("touchcancel",handlePinchEnd,{passive:false});
el("screen").addEventListener("click",e=>{
  if(suppressScreenTap){e.preventDefault();return}
  e.preventDefault();
  const r=e.currentTarget.getBoundingClientRect();
  const px=e.clientX-r.left, py=e.clientY-r.top;
  if(px<0||py<0||px>r.width||py>r.height)return;
  remotePoint={x:px/r.width,y:py/r.height};
  remoteSend({kind:"click",button:clickButton,x:remotePoint.x,y:remotePoint.y});
});
async function refreshRemote(){if(el("app").hidden)return;try{const d=await remoteApi("/api/remote/status");el("remoteStatus").textContent=d.active?"PC screen active · frame age "+(d.frame_age===null?"—":Math.round(d.frame_age)+"s"):(d.requested?"PC approval pending":"Session बंद आहे.");if(d.active){const r=await fetch("/api/remote/frame?ts="+Date.now());if(r.ok){const blob=await r.blob();const old=el("screen").dataset.url;if(old)URL.revokeObjectURL(old);const url=URL.createObjectURL(blob);el("screen").src=url;el("screen").dataset.url=url;el("screenViewport").style.display="block";applyZoom()}}}catch(e){el("remoteStatus").textContent=e.message}}
setInterval(refreshRemote,1800);

async function logout(){try{await api("/api/logout",{})}catch(e){}location.reload()}
buildKeyboard();
if(TEST_MODE)refresh();
setInterval(()=>{if(!el("app").hidden)refresh()},7000);
</script></html>""".replace("__TEST_MODE__", "true" if PORTAL_TEST_MODE else "false")
