# web.py - the phone's web page: shows the state, OPEN / CLOSE buttons, warning
#   /         the page
#   /status   state as JSON (the page asks this every second)
#   /open     OPEN button  -> works only when the key has unlocked the garage
#   /close    CLOSE button
# Uses no hardware: `app` gives status() and web_open() / web_close().
import json

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio

PAGE = b"""<!DOCTYPE html><html><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Garage</title>
<style>
body{font-family:sans-serif;text-align:center;margin:16px;background:#f4f4f4}
#s{padding:14px;border-radius:12px;color:#fff;background:#888;font-size:24px;margin:10px 0}
#warn{color:#fff;background:#c00;padding:12px;margin:10px 0;border-radius:12px;display:none;font-weight:bold}
#m{color:#444;min-height:24px}
#d{color:#666;font-size:14px}
button{font-size:22px;padding:16px 22px;margin:8px;border:0;border-radius:12px;background:#333;color:#fff;min-width:130px}
button:disabled{background:#bbb}
</style></head><body>
<h2>Garage</h2>
<div id="s">...</div>
<div id="warn">WARNING: the door has been open too long!</div>
<p id="m"></p>
<p><button id="o" onclick="go('open')">Open</button><button id="c" onclick="go('close')">Close</button></p>
<p id="d"></p>
<script>
var colors={LOCKED:'#c00',WAITING:'#d9a400',UNLOCKED:'#2a8a2a',OPEN:'#2a8a2a',OPEN_TOO_LONG:'#c00'};
function show(d){
 var s=document.getElementById('s');
 s.textContent=d.state.replace(/_/g,' ');
 s.style.background=colors[d.state]||'#888';
 document.getElementById('warn').style.display=d.warn?'block':'none';
 document.getElementById('m').textContent=d.msg;
 document.getElementById('o').disabled=d.state!='UNLOCKED';
 document.getElementById('c').disabled=!(d.state=='UNLOCKED'||d.door_open);
 document.getElementById('d').textContent='Door: '+(d.door_open?'open':'closed')+' | wrong tries: '+d.wrong_tries;
}
function go(p){fetch('/'+p).then(function(r){return r.json()}).then(show)}
function poll(){fetch('/status').then(function(r){return r.json()}).then(show).catch(function(){})}
setInterval(poll,1000);poll();
</script></body></html>"""


def _response(body, ctype, status="200 OK"):
    return (b"HTTP/1.1 " + status.encode() + b"\r\nContent-Type: " + ctype.encode()
            + b"\r\nContent-Length: " + str(len(body)).encode()
            + b"\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n" + body)


def make_handler(app):
    async def handle(reader, writer):
        try:
            line = await reader.readline()
            while True:                         # skip the request headers
                h = await reader.readline()
                if not h or h == b"\r\n":
                    break
            parts = line.decode().split(" ")
            path = parts[1] if len(parts) > 1 else "/"
            if path == "/":
                resp = _response(PAGE, "text/html; charset=utf-8")
            elif path in ("/status", "/open", "/close"):
                if path == "/open":
                    app.web_open()
                elif path == "/close":
                    app.web_close()
                resp = _response(json.dumps(app.status()).encode(), "application/json")
            else:
                resp = _response(b"not found", "text/plain", "404 Not Found")
            writer.write(resp)
            await writer.drain()
        except Exception as e:
            print("[web] error:", e)
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
    return handle


async def serve(app, port=80):
    """Start the web server in the background (returns right away)."""
    return await asyncio.start_server(make_handler(app), "0.0.0.0", port)
