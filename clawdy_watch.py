"""Clawdy on your wrist, two independent ways, both off until you turn them on.

Notices: what the widget announces (Claude finished, Claude needs your permission, a limit is
close) is also pushed to your phone through ntfy (https://ntfy.sh); the phone mirrors it to
any watch or band, which vibrates. For watches that can't run apps.

    clawdy --watch-setup [server]   pick a private topic (default server https://ntfy.sh)
    clawdy --watch-test             send a test notice
    clawdy --watch-off              stop sending

The watch app (watch/vela, for Xiaomi watches with HyperOS / Vela that run quick apps) asks the
widget for the usage rings and what Claude Code is doing, over your home network:
`GET http://<this PC>:<port>/clawdy?k=<token>` answers a small JSON.

    clawdy --watch-app [app folder]   turn it on; with the folder, write its src/config.js
    clawdy --watch-app-off            turn it off

Only what you'd see on the watch leaves your computer: the state, the project folder's name,
the permission being asked and your usage percentages.
"""
import json
import os
import secrets
import socket
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import clawdy_system as cs
from clawdy_i18n import LANG, t as tr
from clawdy_version import VERSION

DEFAULT_SERVER = "https://ntfy.sh"
TOPIC_CHARS = "abcdefghjkmnpqrstuvwxyz23456789"   # nothing that reads two ways (l/I/1, O/0) if typed by hand
PRIORITY = {"ask": "high", "alert": "high", "done": "default", "test": "default"}


def settings():
    """{"server", "topic"} when the watch is set up, else None."""
    w = cs.load_config().get("watch")
    if isinstance(w, dict) and w.get("topic"):
        return {"server": (w.get("server") or DEFAULT_SERVER).rstrip("/"), "topic": str(w["topic"])}
    return None


def topic_url(w=None):
    w = w or settings()
    return "%s/%s" % (w["server"], w["topic"]) if w else None


def summary(bars):
    """`5h 72% · sem 40% · Opus 55%` from [(name, percent, reset)] (the widget's bars)."""
    parts = []
    for name, p, _ in bars[:3]:
        parts.append("%s %d%%" % (_short(name), round(p)))
    return " · ".join(parts)


def _short(name):
    if name == tr("limit.session"):
        return tr("short.session")
    if name == tr("limit.weekly"):
        return tr("short.weekly")
    if name == tr("limit.extra"):
        return tr("short.extra")
    return name.replace(tr("limit.weekly_model", model="").strip(), "").strip() or name


def _ascii_header(text):
    """Non-ASCII in a header gets mangled; ntfy decodes RFC 2047, so accents survive."""
    try:
        text.encode("ascii")
        return text
    except UnicodeEncodeError:
        import base64
        return "=?UTF-8?B?%s?=" % base64.b64encode(text.encode("utf-8")).decode("ascii")


def post(title, body, kind="done", w=None, timeout=8):
    """Send one notice now. Returns None on success, else an error message."""
    w = w or settings()
    if not w:
        return "watch not set up"
    req = urllib.request.Request(topic_url(w), data=body.encode("utf-8"), method="POST", headers={
        "Title": _ascii_header(title),
        "Priority": PRIORITY.get(kind, "default"),
        "Tags": {"ask": "warning", "alert": "red_circle", "done": "white_check_mark"}.get(kind, "crab"),
        "User-Agent": "clawdy/" + VERSION,
    })
    try:
        urllib.request.urlopen(req, timeout=timeout).read()
        return None
    except Exception as e:  # offline, server down…: the desktop notice still showed
        return str(e)


WEATHER_TAG = "clawdy-weather"
WEATHER_STATES = ("idle", "thinking", "typing", "building", "reading", "groove", "juggling", "sweeping",
                  "notification", "error", "happy", "offline")


def post_weather(session, weekly, model, state, w=None, timeout=8):
    """Clawdy's live state for the "Clawdy Live" watch face: the phone app passes it to the
    watch as weather through Gadgetbridge (never shown as a notice). Returns None or an error."""
    w = w or settings()
    if not w:
        return "watch not set up"
    body = json.dumps({"s": round(float(session)), "w": round(float(weekly)), "m": round(float(model)),
                       "state": state if state in WEATHER_STATES else "idle"})
    req = urllib.request.Request(topic_url(w), data=body.encode("utf-8"), method="POST", headers={
        "Tags": WEATHER_TAG, "Priority": "min", "User-Agent": "clawdy/" + VERSION})
    try:
        urllib.request.urlopen(req, timeout=timeout).read()
        return None
    except Exception as e:
        return str(e)


def send(title, body, kind="done", bars=None):
    """Fire and forget from the widget: never blocks the UI, never raises."""
    w = settings()
    if not w:
        return
    if bars:
        s = summary(bars)
        if s:
            body = "%s\n%s" % (body, s) if body else s
    threading.Thread(target=post, args=(title, body, kind, w), daemon=True).start()


def setup(server=None):
    """Choose a random, hard-to-guess topic (anyone who knows it can read it)."""
    old = settings() or {}
    w = {"server": (server or old.get("server") or DEFAULT_SERVER).rstrip("/"),
         "topic": old.get("topic") or "clawdy-" + "".join(secrets.choice(TOPIC_CHARS) for _ in range(16))}
    cs.update_config(watch=w)
    return w


def off():
    cs.update_config(watch=None)


# ------------------------------------------------------------------ the watch app's server

APP_PORT = 47647


def app_settings():
    """{"port", "token"} when the watch app is turned on, else None."""
    a = cs.load_config().get("watch_app")
    if isinstance(a, dict) and a.get("token"):
        return {"port": int(a.get("port") or APP_PORT), "token": str(a["token"]), "ip": a.get("ip")}
    return None


def app_setup(port=None, ip=None):
    old = app_settings() or {}
    a = {"port": int(port or old.get("port") or APP_PORT), "token": old.get("token") or secrets.token_hex(8),
         "ip": ip or old.get("ip")}
    cs.update_config(watch_app=a)
    return a


def lan_ips():
    """This computer's IPv4 addresses, likeliest home-network one first: private ranges, then
    link-local (some routers hand those out), then the rest (VPNs such as Hamachi or Radmin)."""
    found = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 53))          # the default route's address; nothing is sent
        found.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    try:
        found += [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass

    def rank(ip):
        if ip.startswith(("192.168.", "10.")) or (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31):
            return 0
        return 1 if ip.startswith("169.254.") else 2

    out = []
    for ip in sorted(found, key=rank):
        if ip not in out and not ip.startswith("127."):
            out.append(ip)
    return out or ["127.0.0.1"]


def lan_ip():
    a = app_settings() or {}
    return a.get("ip") or lan_ips()[0]


def app_url(a=None):
    a = a or app_settings()
    return "http://%s:%d/clawdy?k=%s" % (a.get("ip") or lan_ips()[0], a["port"], a["token"]) if a else None


# what the phone's deck buttons may ask for (focus and custom take an `id`)
ACTIONS = ("focus", "walk", "newchat", "costume", "custom",
           "play", "next", "prev", "volup", "voldown", "mute")


class _Handler(BaseHTTPRequestHandler):
    provider = None
    actor = None
    framer = None
    token = ""

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(url.query)
        key = q.get("k", [""])[0]
        path = url.path.rstrip("/")
        if path not in ("/clawdy", "/clawdy/do", "/clawdy/frame") or not secrets.compare_digest(key, self.token):
            self.send_response(404)
            self.end_headers()
            return
        try:
            if path == "/clawdy/frame":      # Clawdy exactly as the PC draws it, for the deck
                f = self.framer() if self.framer else None
                body, code = json.dumps(_compact(f) if f else {"v": 1, "ops": []}, separators=(",", ":")), 200
            elif path == "/clawdy/do":       # a deck button: /clawdy/do?k=…&a=focus
                act, arg = q.get("a", [""])[0], q.get("id", [None])[0]
                ok = act in ACTIONS and self.actor is not None and bool(self.actor(act, arg))
                body, code = json.dumps({"v": 1, "ok": ok}), 200
            else:
                body, code = json.dumps(self.provider(), ensure_ascii=False, separators=(",", ":")), 200
        except Exception as e:  # never take the widget down for the watch
            body, code = json.dumps({"v": 1, "error": str(e)[:80]}), 500
        body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


_server = None


def _compact(frame):
    """Recorded drawing commands as small JSON: colors as 0xRRGGBB (alpha in shadows as a
    fifth value), coordinates rounded to a tenth."""
    ops = []
    for op in frame.get("ops") or []:
        col = op[2]
        rgb = (round(col[0] * 255) << 16) | (round(col[1] * 255) << 8) | round(col[2] * 255)
        item = [op[0][0], [round(v, 1) for v in op[1]], rgb]
        if len(col) == 4:
            item.append(round(col[3], 2))          # shadow alpha
        if op[0] == "line":
            item.append(op[3])
        elif op[0] == "arc":
            item += [op[3], op[4], op[5]]
        elif op[0] == "text":
            item = ["t", [round(v, 1) for v in op[1]], rgb, op[3], op[5], 1 if op[6] else 0, op[7]]
        ops.append(item)
    return {"v": 1, "t": frame.get("t"), "cx": frame.get("cx"), "cy": frame.get("cy"), "r": frame.get("r"), "ops": ops}


def serve(provider, actor=None, framer=None):
    """Answer the watch app and the phone in the background (no-op while it's off).
    `provider()` returns the snapshot to send; `actor(name)` runs a deck button (ACTIONS).
    Returns the URL, or None."""
    global _server
    a = app_settings()
    if not a:
        return None
    if not _server:
        handler = type("Handler", (_Handler,), {"provider": staticmethod(provider), "token": a["token"],
                                                "actor": staticmethod(actor) if actor else None,
                                                "framer": staticmethod(framer) if framer else None})
        try:
            _server = ThreadingHTTPServer(("0.0.0.0", a["port"]), handler)
        except OSError:
            return None                     # the port is taken
        _server.daemon_threads = True
        threading.Thread(target=_server.serve_forever, daemon=True).start()
    return app_url(a)


def stop():
    global _server
    if _server:
        _server.shutdown()
        _server.server_close()
        _server = None


def snapshot(state, sessions, bars, until=None, label=None):
    """The watch app's view: what Claude Code is doing, when it last finished and last asked
    for permission (the watch buzzes when these move), and up to three usage rings.
    `sessions` are the hook's per-session state dicts."""
    done = ask = 0
    ask_text = where = None
    latest = 0
    for s in sessions:
        done = max(done, s.get("done", 0))
        if s.get("ask_kind") == "permission" and s.get("ask", 0) > ask:
            ask, ask_text = s["ask"], s.get("ask_text")
        if s.get("cwd") and s.get("ts", 0) > latest:
            latest, where = s["ts"], os.path.basename(os.path.normpath(s["cwd"]))
    rings = [{"k": _short(name), "pct": round(float(p), 1), "reset": until(reset) if until and reset else None}
             for name, p, reset in (bars or [])[:3]]
    chats = [{"id": c.get("id"), "project": c.get("project") or "~", "state": c.get("state") or "idle"}
             for c in sessions if c.get("id")][:3]
    try:
        import clawdy_deck
        buttons = [b["label"] for b in clawdy_deck.custom_buttons()]
    except Exception:
        buttons = []
    return {"v": 1, "now": round(time.time()), "state": state or "idle",
            "label": label(state) if label and state else None,
            "done": round(done), "ask": round(ask), "ask_text": ask_text, "where": where, "rings": rings,
            "chats": chats, "buttons": buttons, "lang": LANG}


def write_vela_config(folder, url):
    """src/config.js of the quick app, so the watch knows where to ask."""
    path = os.path.join(folder, "src", "config.js")
    if not os.path.isdir(os.path.dirname(path)):
        raise OSError("not a Clawdy watch app folder: %s" % folder)
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Written by `clawdy --watch-app`: where the watch asks for Clawdy's state.\n")
        f.write("export default { url: %s }\n" % json.dumps(url))
    return path


def main(argv):
    """The --watch-* commands. Prints for a console build; returns the exit code."""
    out, ok = [], True
    if "--watch-weather" in argv:
        # clawdy --watch-weather 72 41 93 building   (5-hour %, weekly %, per-model %, state)
        i = argv.index("--watch-weather")
        args = argv[i + 1:i + 5]
        try:
            s, wk, m = (float(x) for x in args[:3])
            state = args[3] if len(args) > 3 else "idle"
            err = post_weather(s, wk, m, state)
        except ValueError:
            err = "usage: --watch-weather <5h %%> <weekly %%> <model %%> [%s]" % "|".join(WEATHER_STATES)
        ok = not err
        out.append(tr("watch.failed", err=err) if err else "%s → %s" % (" ".join(args), topic_url()))
    elif "--watch-app-off" in argv:
        cs.update_config(watch_app=None)
        out.append(tr("watch.app_off"))
    elif "--watch-app" in argv:
        i = argv.index("--watch-app")
        ip = argv[argv.index("--ip") + 1] if "--ip" in argv and argv.index("--ip") + 1 < len(argv) else None
        url = app_url(app_setup(ip=ip))
        out.append(tr("watch.app_ready", url=url))
        others = [x for x in lan_ips() if x != lan_ip()]
        if others:
            out.append(tr("watch.app_other_ips", ips=", ".join(others)))
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            try:
                out.append(tr("watch.app_config", path=write_vela_config(argv[i + 1], url)))
            except OSError as e:
                ok = False
                out.append(str(e))
    elif "--watch-off" in argv:
        off()
        out.append(tr("watch.off"))
    elif "--watch-setup" in argv:
        i = argv.index("--watch-setup")
        server = argv[i + 1] if i + 1 < len(argv) and argv[i + 1].startswith("http") else None
        w = setup(server)
        out.append(tr("watch.ready", url=topic_url(w), topic=w["topic"], server=w["server"]))
        err = post(tr("watch.test_title"), tr("watch.test_body"), "test", w)
        if err:
            ok = False
            out.append(tr("watch.failed", err=err))
    elif "--watch-test" in argv:
        err = post(tr("watch.test_title"), tr("watch.test_body"), "test")
        ok = not err
        out.append(tr("watch.failed", err=err) if err else tr("watch.sent", url=topic_url()))
    text = "\n".join(out)
    try:
        print(text)
    except Exception:
        pass
    try:                                    # a windowed .exe has no console: leave it on disk too
        with open(os.path.join(cs.cache_dir(), "watch.txt"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass
    return 0 if ok else 1
