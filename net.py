# net.py - Wi-Fi, NTP time and MQTT publishing
#
# Every MQTT message is JSON with a running number and the send time, so the
# server side can count lost messages and measure the delay (plan, Section 4):
#   <MQTT_TOPIC>/event  {"seq": 12, "t": 1765900000123, "event": "unlocked", ...}
#   <MQTT_TOPIC>/raw    {"seq": 13, "t": 1765900000143, "x": 1.2, "y": -0.4, "z": 0.1}
import time
import json
import network
import config

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio


def log(*args):
    print("[net]", *args)


# ---------- Wi-Fi ----------
def connect_wifi():
    """Join the Wi-Fi in wifi_secrets.py. Returns the IP address, or None."""
    try:
        import wifi_secrets
    except ImportError:
        log("wifi_secrets.py missing (SSID + PASSWORD, see README)")
        return None
    try:
        network.country("FI")
    except Exception:
        pass
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    try:
        wlan.config(pm=0xA11140)        # power saving off -> faster replies
    except Exception:
        pass
    log("joining Wi-Fi", wifi_secrets.SSID)
    wlan.connect(wifi_secrets.SSID, wifi_secrets.PASSWORD)
    t0 = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), t0) > config.WIFI_TIMEOUT_S * 1000:
            log("Wi-Fi failed, status", wlan.status())
            wlan.active(False)
            return None
        time.sleep_ms(200)
    return wlan.ifconfig()[0]


def start_access_point():
    """The Pico makes its own Wi-Fi (no internet -> web page only)."""
    ap = network.WLAN(network.AP_IF)
    ap.config(essid=config.AP_NAME, password=config.AP_PASSWORD)
    ap.active(True)
    while not ap.active():
        time.sleep_ms(100)
    return ap.ifconfig()[0]


# ---------- clock (for message timestamps) ----------
# Some MicroPython ports count time from 2000, others from 1970 -> fix to Unix time.
_EPOCH_FIX = 946684800 if time.gmtime(0)[0] == 2000 else 0
_base_ms = None
_base_ticks = 0


def sync_time(tries=3):
    """Set the clock from the internet (NTP). Returns True if it worked."""
    global _base_ms, _base_ticks
    try:
        import ntptime
    except ImportError:
        log("ntptime missing")
        return False
    for _ in range(tries):
        try:
            ntptime.settime()
            break
        except Exception as e:
            log("NTP failed:", e)
            time.sleep_ms(500)
    else:
        return False
    s = time.time()
    while time.time() == s:             # wait for the next full second -> ms accuracy
        pass
    _base_ticks = time.ticks_ms()
    _base_ms = (time.time() + _EPOCH_FIX) * 1000
    return True


def now_ms():
    """Unix time in milliseconds (0 if the clock has not been set)."""
    if _base_ms is None:
        return 0
    return _base_ms + time.ticks_diff(time.ticks_ms(), _base_ticks)


# ---------- MQTT ----------
class Mqtt:
    """Messages go to a queue; run() sends them in the background and
    reconnects if the connection drops. Nothing here stops the garage."""

    MAX_QUEUE = 200

    def __init__(self):
        self.enabled = False
        self.client = None
        self.queue = []
        self.seq = 0        # running message number
        self.sent = 0
        self.dropped = 0    # thrown away because the queue was full

    def start(self):
        try:
            from umqtt.simple import MQTTClient
        except ImportError:
            log("umqtt.simple missing -> MQTT off. Install it in Thonny:",
                "Tools -> Manage packages -> 'micropython-umqtt.simple'")
            return
        import machine
        import binascii
        cid = b"pico-garage-" + binascii.hexlify(machine.unique_id())
        self._new_client = lambda: MQTTClient(cid, config.MQTT_BROKER,
                                              port=config.MQTT_PORT, keepalive=60)
        self.enabled = True

    def publish(self, kind, data):
        """kind = "event" or "raw". Adds seq + t and queues the message."""
        if not self.enabled:
            return
        self.seq += 1
        data["seq"] = self.seq
        data["t"] = now_ms()
        data["sc"] = config.MQTT_SCENARIO
        if len(self.queue) >= self.MAX_QUEUE:
            self.queue.pop(0)
            self.dropped += 1
        self.queue.append(("%s/%s" % (config.MQTT_TOPIC, kind), json.dumps(data)))

    SOCKET_TIMEOUT_S = 2    # a stuck send gives up after this -> reconnect

    def _connect(self):
        t0 = time.ticks_ms()
        c = self._new_client()
        try:
            c.connect(timeout=self.SOCKET_TIMEOUT_S)   # newer umqtt.simple
        except TypeError:
            c.connect()                                # older umqtt.simple
        c.sock.settimeout(self.SOCKET_TIMEOUT_S)
        self.client = c
        self._last_ping = time.ticks_ms()
        log("MQTT connected to", config.MQTT_BROKER,
            "(%d ms)" % time.ticks_diff(time.ticks_ms(), t0))

    def _drop(self, e):
        log("MQTT error:", e)
        try:
            self.client.sock.close()
        except Exception:
            pass
        self.client = None

    async def run(self):
        if not self.enabled:
            return
        while True:
            if self.client is None:
                try:
                    self._connect()
                except Exception as e:
                    log("MQTT connect failed:", e, "- retry in 10 s")
                    self.client = None
                    await asyncio.sleep(10)
                    continue
            try:
                t0 = time.ticks_ms()
                n = 0
                while self.queue and n < 20:    # at most 20 at a time -> others get turns
                    topic, msg = self.queue[0]
                    self.client.publish(topic, msg)
                    self.queue.pop(0)
                    self.sent += 1
                    n += 1
                if time.ticks_diff(time.ticks_ms(), self._last_ping) > 30000:
                    self.client.ping()          # keeps the connection alive
                    self.client.check_msg()     # reads the broker's answer
                    self.client.sock.settimeout(self.SOCKET_TIMEOUT_S)
                    self._last_ping = time.ticks_ms()
                took = time.ticks_diff(time.ticks_ms(), t0)
                if took > 200:
                    log("slow MQTT send: %d messages took %d ms" % (n, took))
            except Exception as e:
                self._drop(e)
                continue
            await asyncio.sleep_ms(20)
