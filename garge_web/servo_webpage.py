# Gesture-Key Garage Door - Pico W demo (no gyro, no 3 lights yet)
# Stand-ins:  gyro  -> Left / Right / Forward buttons on the web page
#             lights -> Pico's onboard LED (on = locked, off = unlocked/open, blinking = open too long)

import network
import socket
import time
from machine import Pin, PWM

# ---------- SETTINGS (change these) ----------
AP_NAME = "GarageDemo"          # the Wi-Fi network the Pico creates
AP_PASSWORD = "garage1234"      # at least 8 characters
OPEN_LIMIT = 30      # seconds before the "open too long" warning (use 10 for testing)
SERVO_PIN = 15                  # servo signal wire is on GP15 (same as your working test)
CLOSED_ANGLE = 0
OPEN_ANGLE = 180                 # same angle as your working servo test
# ---------------------------------------------

led = Pin("LED", Pin.OUT)

servo = PWM(Pin(SERVO_PIN))
servo.freq(50)
angle = CLOSED_ANGLE


def set_angle(a):
    duty = int(1638 + (a / 180) * 6553)
    servo.duty_u16(duty)


def move_to(target):
    # move slowly so the door does not slam
    global angle
    while angle != target:
        if target > angle:
            angle = min(angle + 5, target)
        else:
            angle = max(angle - 5, target)
        set_angle(angle)
        time.sleep(0.02)


set_angle(CLOSED_ANGLE)

# ---------- STATE ----------
state = "locked"          # locked / unlocked / open
seq = 0                   # how many secret moves are correct so far
order = ["left", "right", "forward"]
opened_at = 0
msg = "Locked. Do the secret moves."


def is_warn():
    return state == "open" and (time.time() - opened_at) > OPEN_LIMIT


# ---------- WEB PAGE ----------
PAGE = """<!DOCTYPE html><html><head>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Garage monitor</title>
<style>
body{font-family:sans-serif;text-align:center;margin:16px;background:#f4f4f4}
h2{margin:8px 0}
#s{padding:10px;border-radius:10px;color:#fff;background:#c00;font-size:22px}
#warn{color:#fff;background:#c00;padding:10px;margin:10px 0;border-radius:10px;display:none}
button{font-size:20px;padding:14px 18px;margin:6px;border:0;border-radius:10px;background:#333;color:#fff}
.k{background:#6a4cc9}
#m{color:#444;min-height:24px}
</style></head><body>
<h2>Garage monitor</h2>
<div id="s">...</div>
<div id="warn">WARNING: the door has been open too long!</div>
<p id="m"></p>
<p>Gyro key (simulated)<br>
<button class="k" onclick="go('tilt/left')">Left</button>
<button class="k" onclick="go('tilt/right')">Right</button>
<button class="k" onclick="go('tilt/forward')">Forward</button></p>
<p>Door<br>
<button onclick="go('open')">Open door</button>
<button onclick="go('close')">Close door</button></p>
<script>
var colors={locked:'#c00',unlocked:'#2a8a2a',open:'#2a8a2a'};
function show(d){
 var s=document.getElementById('s');
 s.textContent=d.state.toUpperCase();
 s.style.background=d.warn?'#c00':(colors[d.state]||'#888');
 document.getElementById('m').textContent=d.msg;
 document.getElementById('warn').style.display=d.warn?'block':'none';
}
function go(p){fetch('/'+p).then(function(r){return r.json()}).then(show)}
function poll(){fetch('/status').then(function(r){return r.json()}).then(show).catch(function(){})}
setInterval(poll,1000);poll();
</script></body></html>"""


def status_json():
    return '{"state":"%s","msg":"%s","warn":%s}' % (
        state, msg, "true" if is_warn() else "false")


def handle(path):
    global state, seq, msg, opened_at
    if path.startswith("/tilt/"):
        d = path.split("/")[2]
        if state != "locked":
            msg = "Already unlocked."
        elif d == order[seq]:
            seq += 1
            if seq == 3:
                seq = 0
                state = "unlocked"
                msg = "Unlocked! You can open the door."
            else:
                msg = "Good. Keep going."
        else:
            seq = 0
            msg = "Wrong move. Starting over."
    elif path == "/open":
        if state == "locked":
            msg = "Locked. Do the secret moves first."
        elif state == "unlocked":
            msg = "Door opening..."
            move_to(OPEN_ANGLE)
            state = "open"
            opened_at = time.time()
            msg = "Door is open."
    elif path == "/close":
        if state == "open":
            msg = "Door closing..."
            move_to(CLOSED_ANGLE)
            state = "locked"
            msg = "Door closed and locked."
        elif state == "unlocked":
            msg = "Door is already closed."
        else:
            msg = "Door is already locked."


# ---------- WI-FI ----------
network.country("FI")
ap = network.WLAN(network.AP_IF)
ap.config(essid=AP_NAME, password=AP_PASSWORD)
ap.active(True)
while not ap.active():
    time.sleep(0.1)

ip = ap.ifconfig()[0]
print("1) On your phone, join Wi-Fi: " + AP_NAME + " (password " + AP_PASSWORD + ")")
print("2) Then open http://" + ip)

# ---------- SERVER ----------
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("0.0.0.0", 80))
s.listen(3)
s.settimeout(0.3)

while True:
    # "red light" stand-in
    if is_warn():
        led.value((time.ticks_ms() // 400) % 2)
    elif state == "locked":
        led.on()
    else:
        led.off()

    try:
        cl, addr = s.accept()
    except OSError:
        continue

    try:
        cl.settimeout(2)
        req = cl.recv(1024).decode()
        parts = req.split(" ")
        path = parts[1] if len(parts) > 1 else "/"
        if path == "/favicon.ico":
            cl.send("HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n")
        else:
            if path == "/":
                body, ctype = PAGE, "text/html"
            else:
                if path != "/status":
                    handle(path)
                body, ctype = status_json(), "application/json"
            cl.send("HTTP/1.1 200 OK\r\nContent-Type: %s\r\nConnection: close\r\n\r\n" % ctype)
            cl.send(body)
    except Exception as e:
        print("error:", e)
    finally:
        cl.close()