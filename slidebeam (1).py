#!/usr/bin/env python3
"""
SlideBEAM - PPT Controller
Run this on your laptop. Open the shown URL on your phone.
Requires: pip install flask pyautogui qrcode pillow
"""

import threading, socket, random, string, time, os, sys

# ── Check & install dependencies ──────────────────────────────────────────────
def install(pkg):
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "-q"])

for pkg in ["flask", "pyautogui", "qrcode[pil]", "pillow"]:
    try:
        if pkg == "qrcode[pil]": import qrcode
        elif pkg == "flask": import flask
        elif pkg == "pyautogui": import pyautogui
        elif pkg == "pillow": import PIL
    except ImportError:
        print(f"Installing {pkg}...")
        install(pkg)

import flask
from flask import Flask, render_template_string, jsonify, request, send_file
import pyautogui
import qrcode
import io

pyautogui.FAILSAFE = False

app = Flask(__name__)

# ── State ─────────────────────────────────────────────────────────────────────
state = {
    "slide": 1,
    "connected": False,
    "token": ''.join(random.choices(string.ascii_uppercase + string.digits, k=4)) + '-' +
             ''.join(random.choices(string.ascii_uppercase + string.digits, k=4)),
    "clients": []
}

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

LOCAL_IP = get_local_ip()
PORT = 5000

# ── SSE event queue ───────────────────────────────────────────────────────────
import queue
event_queues = []

def push_event(data):
    dead = []
    for q in event_queues:
        try: q.put_nowait(data)
        except: dead.append(q)
    for q in dead: event_queues.remove(q)

# ── Remote HTML page ──────────────────────────────────────────────────────────
REMOTE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>PPT Remote</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
:root{--bg:#0c0c14;--s1:#12121c;--s2:#1a1a26;--acc:#7c6fff;--grn:#22d98a;--amb:#fbbf24;--red:#f87171;--pnk:#ff6b9d;--tx:#e8e8f2;--tx2:#8080a8;--tx3:#404060;--bd:#2a2a3a}
html,body{height:100%;background:var(--bg);color:var(--tx);font-family:system-ui,sans-serif;font-size:14px;overflow-x:hidden}
body{display:flex;flex-direction:column;max-width:480px;margin:0 auto}
#bar{padding:13px 18px;background:var(--s1);border-bottom:1px solid var(--bd);display:flex;align-items:center;justify-content:space-between;flex-shrink:0}
.logo{font-size:17px;font-weight:800;letter-spacing:1px}.logo span{color:var(--acc)}
.pill{display:flex;align-items:center;gap:6px;font-size:11px;font-family:monospace;padding:4px 12px;border-radius:20px;border:1px solid #333;background:var(--s2)}
.dot{width:8px;height:8px;border-radius:50%}.dg{background:var(--grn);box-shadow:0 0 6px var(--grn)}
#body{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:14px}

/* SLIDE NUMBER */
#slide-card{background:var(--s2);border:1px solid #2a2a40;border-radius:14px;padding:24px;text-align:center}
#slide-num{font-size:72px;font-weight:800;font-family:monospace;color:var(--tx);line-height:1}
#slide-lbl{font-size:13px;color:var(--tx2);margin-top:6px}

/* SWIPE HINT */
#swipe-zone{background:var(--s2);border:1px dashed #35354a;border-radius:12px;padding:20px;text-align:center;color:var(--tx3);font-size:12px;position:relative;overflow:hidden;min-height:80px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:4px;cursor:pointer;user-select:none;-webkit-user-select:none;touch-action:pan-y}
#swipe-zone:active{background:var(--s1)}
.sw-icon{font-size:24px}.sw-txt{font-size:11px;color:var(--tx3)}

/* MAIN NAV BUTTONS */
.nav-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.nav-btn{padding:28px 16px;border-radius:14px;border:none;font-size:16px;font-weight:700;font-family:inherit;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:8px;transition:all .1s;user-select:none;-webkit-user-select:none}
.nav-btn:active{transform:scale(.94);filter:brightness(.85)}
.nav-btn .nb-icon{font-size:32px;line-height:1}
.btn-prev{background:#1a1a30;color:var(--tx);border:1px solid #35354a}
.btn-next{background:var(--acc);color:#fff}

/* FEATURE ROW */
.feat-row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}
.fb{background:var(--s2);border:1px solid #2a2a40;border-radius:12px;padding:16px 8px;display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer;transition:all .1s;user-select:none;-webkit-user-select:none}
.fb:active{transform:scale(.93);background:var(--s1)}
.fb.on{border-color:var(--pnk);background:rgba(255,107,157,.1)}
.fi{font-size:22px;line-height:1}.fl{font-size:11px;color:var(--tx2);font-weight:500}.fb.on .fl{color:var(--pnk)}

/* SEEK */
.seek-wrap{background:var(--s2);border:1px solid #2a2a40;border-radius:12px;padding:16px}
.seek-label{font-size:11px;color:var(--tx3);margin-bottom:10px;font-weight:500;letter-spacing:.5px;text-transform:uppercase}
input[type=range]{width:100%;-webkit-appearance:none;height:6px;background:#2a2a40;border-radius:3px;outline:none}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:26px;height:26px;border-radius:50%;background:var(--acc);cursor:pointer;border:3px solid var(--bg)}

/* STATUS */
#status{background:var(--s2);border:1px solid #2a2a40;border-radius:10px;padding:12px 14px;font-size:11px;font-family:monospace;color:var(--tx2);line-height:1.8}

/* TOAST */
#toast{position:fixed;bottom:28px;left:50%;transform:translateX(-50%) translateY(20px);background:#1e1e2e;border:1px solid #35354a;color:var(--tx);font-size:13px;padding:10px 24px;border-radius:24px;opacity:0;transition:all .2s;pointer-events:none;z-index:99;white-space:nowrap}
#toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
</style>
</head>
<body>
<div id="bar">
  <div class="logo"><span>PPT</span> Remote</div>
  <div class="pill"><div class="dot dg"></div><span>Connected</span></div>
</div>

<div id="body">

  <div id="slide-card">
    <div id="slide-num">1</div>
    <div id="slide-lbl">Current Slide</div>
  </div>

  <div id="swipe-zone">
    <div class="sw-icon">&#8592; &#8594;</div>
    <div class="sw-txt">Swipe left to go NEXT &nbsp;·&nbsp; Swipe right to go PREV</div>
  </div>

  <div class="nav-grid">
    <div class="nav-btn btn-prev" onclick="action('prev')">
      <div class="nb-icon">&#9664;</div>
      <div>Previous</div>
    </div>
    <div class="nav-btn btn-next" onclick="action('next')">
      <div class="nb-icon">&#9654;</div>
      <div>Next</div>
    </div>
  </div>

  <div class="feat-row">
    <div class="fb" onclick="action('first')"><div class="fi">&#9198;</div><div class="fl">First</div></div>
    <div class="fb" onclick="action('last')"><div class="fi">&#9197;</div><div class="fl">Last</div></div>
    <div class="fb" id="fb-bo" onclick="toggle('bo')"><div class="fi">&#9608;</div><div class="fl">Blackout</div></div>
    <div class="fb" id="fb-f5" onclick="action('f5')"><div class="fi">&#9654;&#9646;</div><div class="fl">Slideshow</div></div>
    <div class="fb" id="fb-esc" onclick="action('esc')"><div class="fi">&#9729;</div><div class="fl">Exit Show</div></div>
    <div class="fb" id="fb-laser" onclick="toggle('laser')"><div class="fi">&#9679;</div><div class="fl">Laser Ptr</div></div>
  </div>

  <div class="seek-wrap">
    <div class="seek-label">Jump to slide</div>
    <input type="range" id="seeker" min="1" max="100" value="1" oninput="seekSlide(this.value)">
    <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--tx3);margin-top:6px">
      <span>1</span><span id="seek-cur">Slide 1</span><span id="seek-max">100</span>
    </div>
  </div>

  <div id="status">Connected to laptop. Use buttons above to control your presentation.</div>

</div>

<div id="toast"></div>

<script>
var slideNum = 1, boOn = false, laserOn = false;
var swX = 0, swT = 0;

function action(cmd) {
  fetch('/action/' + cmd)
    .then(r => r.json())
    .then(d => {
      if (d.slide) { slideNum = d.slide; document.getElementById('slide-num').textContent = slideNum; document.getElementById('seeker').value = slideNum; document.getElementById('seek-cur').textContent = 'Slide ' + slideNum; }
      showToast(d.msg || cmd);
    })
    .catch(() => showToast('Error — is laptop app running?'));
  try { navigator.vibrate && navigator.vibrate(35); } catch(e) {}
}

function toggle(what) {
  if (what === 'bo') {
    boOn = !boOn;
    document.getElementById('fb-bo').classList.toggle('on', boOn);
    action('bo');
  } else if (what === 'laser') {
    laserOn = !laserOn;
    document.getElementById('fb-laser').classList.toggle('on', laserOn);
    action('laser');
  }
}

function seekSlide(v) {
  slideNum = parseInt(v);
  document.getElementById('seek-cur').textContent = 'Slide ' + slideNum;
  document.getElementById('slide-num').textContent = slideNum;
}
document.getElementById('seeker').addEventListener('change', function() { action('goto_' + this.value); });

// SSE for state sync
var es = new EventSource('/stream');
es.onmessage = function(e) {
  var d = JSON.parse(e.data);
  if (d.slide) {
    slideNum = d.slide;
    document.getElementById('slide-num').textContent = slideNum;
    document.getElementById('seeker').value = slideNum;
    document.getElementById('seek-cur').textContent = 'Slide ' + slideNum;
  }
};

// Swipe
var sz = document.getElementById('swipe-zone');
sz.addEventListener('touchstart', function(e) { swX = e.touches[0].clientX; swT = Date.now(); }, {passive:true});
sz.addEventListener('touchend', function(e) {
  var dx = e.changedTouches[0].clientX - swX, dt = Date.now() - swT;
  if (Math.abs(dx) > 50 && dt < 600) {
    if (dx < 0) action('next'); else action('prev');
    try { navigator.vibrate && navigator.vibrate(50); } catch(e) {}
  }
}, {passive:true});
sz.addEventListener('mousedown', function(e) { swX = e.clientX; swT = Date.now(); });
sz.addEventListener('mouseup', function(e) { var dx = e.clientX - swX; if (Math.abs(dx) > 50 && Date.now() - swT < 600) { if (dx < 0) action('next'); else action('prev'); } });

function showToast(m) {
  var el = document.getElementById('toast');
  el.textContent = m; el.classList.add('show');
  clearTimeout(el._t); el._t = setTimeout(function() { el.classList.remove('show'); }, 2000);
}

document.getElementById('status').textContent = 'Connected! Use buttons to control your PPT.';
</script>
</body>
</html>"""

# ── Flask routes ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template_string(HOST_HTML, ip=LOCAL_IP, port=PORT, token=state['token'])

@app.route('/remote')
def remote():
    return REMOTE_HTML

@app.route('/qr.png')
def qr_image():
    url = f"http://{LOCAL_IP}:{PORT}/remote"
    img = qrcode.make(url)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png')

@app.route('/action/<cmd>')
def action(cmd):
    try:
        if cmd == 'next':
            pyautogui.press('right')
            state['slide'] = min(state['slide'] + 1, 999)
            msg = f"→ Slide {state['slide']}"
        elif cmd == 'prev':
            pyautogui.press('left')
            state['slide'] = max(state['slide'] - 1, 1)
            msg = f"← Slide {state['slide']}"
        elif cmd == 'first':
            pyautogui.hotkey('ctrl', 'home')
            state['slide'] = 1
            msg = "⏮ First slide"
        elif cmd == 'last':
            pyautogui.hotkey('ctrl', 'end')
            msg = "⏭ Last slide"
        elif cmd == 'bo':
            pyautogui.press('b')
            msg = "Blackout toggled"
        elif cmd == 'f5':
            pyautogui.press('f5')
            msg = "▶ Slideshow started"
        elif cmd == 'esc':
            pyautogui.press('esc')
            msg = "⏹ Slideshow ended"
        elif cmd == 'laser':
            pyautogui.press('l')
            msg = "Laser pointer"
        elif cmd.startswith('goto_'):
            n = int(cmd.split('_')[1])
            # Go to specific slide: type number then Enter in PPT
            pyautogui.hotkey('ctrl', 'home')
            time.sleep(0.1)
            for i in range(n - 1):
                pyautogui.press('right')
                time.sleep(0.02)
            state['slide'] = n
            msg = f"Jumped to slide {n}"
        else:
            msg = cmd
        push_event({'slide': state['slide']})
        return jsonify({'ok': True, 'slide': state['slide'], 'msg': msg})
    except Exception as e:
        return jsonify({'ok': False, 'msg': str(e)})

@app.route('/stream')
def stream():
    q = queue.Queue()
    event_queues.append(q)
    def generate():
        yield f"data: {flask.json.dumps({'slide': state['slide']})}\n\n"
        while True:
            try:
                data = q.get(timeout=30)
                yield f"data: {flask.json.dumps(data)}\n\n"
            except queue.Empty:
                yield ": ping\n\n"
    return app.response_class(generate(), mimetype='text/event-stream',
        headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})

@app.route('/newtoken', methods=['POST'])
def newtoken():
    state['token'] = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4)) + '-' + \
                     ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return jsonify({'token': state['token']})

# ── Host HTML ─────────────────────────────────────────────────────────────────
HOST_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SlideBEAM — Host</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#0c0c14;--s1:#12121c;--s2:#1a1a26;--acc:#7c6fff;--grn:#22d98a;--amb:#fbbf24;--red:#f87171;--tx:#e8e8f2;--tx2:#8080a8;--tx3:#404060;--bd:#2a2a3a}
html,body{height:100%;background:var(--bg);color:var(--tx);font-family:system-ui,sans-serif;font-size:13px}
body{display:flex;flex-direction:column;overflow:hidden}
#bar{display:flex;align-items:center;gap:12px;padding:11px 20px;background:var(--s1);border-bottom:1px solid var(--bd);flex-shrink:0}
.logo{font-size:16px;font-weight:800;letter-spacing:1px}.logo span{color:var(--acc)}
.badge{background:var(--grn);color:#000;font-size:10px;font-weight:700;padding:2px 8px;border-radius:10px}
.gap{flex:1}
.hbtn{background:var(--s2);border:1px solid #35354a;color:var(--tx2);font-size:11px;padding:6px 13px;border-radius:7px;cursor:pointer;font-family:inherit;transition:all .15s}
.hbtn:hover{border-color:var(--acc);color:var(--tx)}
#main{display:flex;flex:1;overflow:hidden}
#left{flex:1;padding:20px;overflow-y:auto;display:flex;flex-direction:column;gap:16px}
#right{width:280px;background:var(--s1);border-left:1px solid var(--bd);padding:20px;overflow-y:auto;display:flex;flex-direction:column;gap:16px}

.card{background:var(--s2);border:1px solid #2a2a40;border-radius:12px;padding:18px}
.card h3{font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:var(--tx3);font-weight:600;margin-bottom:14px}

/* Status */
.status-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.stat-box{background:var(--bg);border:1px solid #2a2a40;border-radius:8px;padding:12px;text-align:center}
.stat-val{font-size:22px;font-weight:700;font-family:monospace;color:var(--acc)}
.stat-lbl{font-size:10px;color:var(--tx3);margin-top:3px}

/* Steps */
.steps{display:flex;flex-direction:column;gap:10px}
.step{display:flex;gap:12px;align-items:flex-start}
.step-num{width:26px;height:26px;border-radius:50%;background:var(--acc);color:#fff;font-weight:700;font-size:12px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.step-txt{font-size:12px;color:var(--tx2);line-height:1.6;padding-top:3px}
.step-txt strong{color:var(--tx)}

/* URL box */
.url-box{background:var(--bg);border:1px solid #35354a;border-radius:8px;padding:12px 14px;font-family:monospace;font-size:13px;color:var(--acc);word-break:break-all;text-align:center;cursor:pointer;transition:border-color .15s}
.url-box:hover{border-color:var(--acc)}
.url-hint{font-size:10px;color:var(--tx3);text-align:center;margin-top:6px}

/* QR */
#qr-container{display:flex;justify-content:center}
#qr-container img{border-radius:10px;border:3px solid #fff}
.token-display{background:var(--bg);border:1px solid #35354a;border-radius:8px;padding:10px;text-align:center;font-family:monospace;font-size:18px;font-weight:700;color:var(--acc);letter-spacing:3px;margin-top:8px}

/* Controls */
.ctrl-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.cbtn{padding:16px 12px;border-radius:10px;border:1px solid #35354a;background:var(--bg);color:var(--tx);font-size:13px;font-weight:600;font-family:inherit;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;transition:all .12s}
.cbtn:hover{border-color:var(--acc);background:var(--s2)}.cbtn:active{transform:scale(.96)}
.cbtn.next{background:var(--acc);border-color:var(--acc);color:#fff}.cbtn.next:hover{background:#6a5ef0}
.cbtn.prev{font-size:13px}
.cbtn-full{grid-column:1/-1}

/* Log */
#log{background:var(--bg);border:1px solid #2a2a40;border-radius:8px;padding:10px;max-height:150px;overflow-y:auto;font-size:10px;font-family:monospace;color:var(--tx2);line-height:1.8}
</style>
</head>
<body>
<div id="bar">
  <div class="logo"><span>SLIDE</span>BEAM</div>
  <span class="badge">RUNNING ✓</span>
  <div class="gap"></div>
  <button class="hbtn" onclick="newToken()">&#8635; New QR</button>
</div>

<div id="main">
  <div id="left">
    <div class="card">
      <h3>How to connect your phone</h3>
      <div class="steps">
        <div class="step"><div class="step-num">1</div><div class="step-txt"><strong>Open your PPT/Google Slides</strong> on this laptop as normal. Keep it open.</div></div>
        <div class="step"><div class="step-num">2</div><div class="step-txt"><strong>Click anywhere on your presentation</strong> so it has keyboard focus.</div></div>
        <div class="step"><div class="step-num">3</div><div class="step-txt"><strong>Scan the QR code</strong> with your phone camera — or open this URL on phone:</div></div>
      </div>
      <div class="url-box" onclick="copyURL()" id="urlbox">http://{{ ip }}:{{ port }}/remote</div>
      <div class="url-hint">Tap to copy &nbsp;·&nbsp; Phone must be on same WiFi as laptop</div>
    </div>

    <div class="card">
      <h3>Control from laptop too</h3>
      <div class="ctrl-grid">
        <button class="cbtn prev" onclick="doAction('prev')">&#9664; Previous</button>
        <button class="cbtn next" onclick="doAction('next')">Next &#9654;</button>
        <button class="cbtn" onclick="doAction('f5')">&#9654;&#9646; Start Show (F5)</button>
        <button class="cbtn" onclick="doAction('esc')">&#9729; End Show (Esc)</button>
        <button class="cbtn" onclick="doAction('first')">&#9198; First Slide</button>
        <button class="cbtn" onclick="doAction('last')">&#9197; Last Slide</button>
        <button class="cbtn cbtn-full" onclick="doAction('bo')">&#9608; Toggle Blackout (B key)</button>
      </div>
    </div>

    <div class="card">
      <h3>Activity Log</h3>
      <div id="log">Waiting for phone commands...\n</div>
    </div>
  </div>

  <div id="right">
    <div class="card">
      <h3>Slide Status</h3>
      <div class="status-grid">
        <div class="stat-box"><div class="stat-val" id="cur-slide">1</div><div class="stat-lbl">Current Slide</div></div>
        <div class="stat-box"><div class="stat-val" id="connections" style="color:var(--grn)">0</div><div class="stat-lbl">Phone Connections</div></div>
      </div>
    </div>

    <div class="card">
      <h3>Scan QR with phone</h3>
      <div id="qr-container">
        <img src="/qr.png" width="200" height="200" alt="QR Code">
      </div>
      <div class="token-display" id="tok">{{ token }}</div>
      <div style="font-size:10px;color:var(--tx3);text-align:center;margin-top:6px">Session token — tap New QR to refresh</div>
    </div>

    <div class="card">
      <h3>Keyboard Shortcuts</h3>
      <div style="font-size:11px;color:var(--tx2);line-height:2">
        <span style="color:var(--acc)">→ / Space</span> &nbsp; Next slide<br>
        <span style="color:var(--acc)">←</span> &nbsp; Previous slide<br>
        <span style="color:var(--acc)">F5</span> &nbsp; Start slideshow<br>
        <span style="color:var(--acc)">Esc</span> &nbsp; End slideshow<br>
        <span style="color:var(--acc)">B</span> &nbsp; Black screen<br>
        <span style="color:var(--acc)">Ctrl+Home</span> &nbsp; First slide<br>
        <span style="color:var(--acc)">Ctrl+End</span> &nbsp; Last slide
      </div>
    </div>
  </div>
</div>

<script>
var es = new EventSource('/stream');
es.onmessage = function(e) {
  var d = JSON.parse(e.data);
  if (d.slide) document.getElementById('cur-slide').textContent = d.slide;
};

function doAction(cmd) {
  fetch('/action/' + cmd).then(r => r.json()).then(d => {
    addLog(d.msg);
    if (d.slide) document.getElementById('cur-slide').textContent = d.slide;
  });
}

function addLog(msg) {
  var el = document.getElementById('log');
  var now = new Date();
  var t = now.getHours() + ':' + String(now.getMinutes()).padStart(2,'0');
  el.textContent = t + ' — ' + msg + '\\n' + el.textContent;
  if (el.textContent.length > 1000) el.textContent = el.textContent.slice(0, 1000);
}

function copyURL() {
  var url = document.getElementById('urlbox').textContent;
  navigator.clipboard.writeText(url).then(function() {
    document.getElementById('urlbox').textContent = 'Copied!';
    setTimeout(function(){ document.getElementById('urlbox').textContent = url; }, 1500);
  });
}

function newToken() {
  fetch('/newtoken', {method:'POST'}).then(r=>r.json()).then(d=>{
    document.getElementById('tok').textContent = d.token;
    document.getElementById('qr-container').innerHTML = '<img src="/qr.png?t=' + Date.now() + '" width="200" height="200" alt="QR">';
  });
}
</script>
</body>
</html>"""

# ── Start ─────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print("\n" + "="*54)
    print("  ✅  SlideBEAM is RUNNING!")
    print("="*54)
    print(f"\n  📺  Host page:   http://localhost:{PORT}")
    print(f"  📱  Phone URL:   http://{LOCAL_IP}:{PORT}/remote")
    print(f"\n  STEPS:")
    print(f"  1. Open your PPT / Google Slides on this laptop")
    print(f"  2. Click on the presentation so it has focus")
    print(f"  3. Scan QR from host page OR open phone URL above")
    print(f"  4. Use phone to control slides ✓")
    print(f"\n  (Both laptop and phone must be on same WiFi)")
    print("="*54 + "\n")

    import webbrowser
    threading.Timer(1.2, lambda: webbrowser.open(f'http://localhost:{PORT}')).start()
    app.run(host='0.0.0.0', port=PORT, debug=False, threaded=True)
