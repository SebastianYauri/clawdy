"""Switching the computer on: Clawdy starts by itself and must come out with numbers, or with a
note that says why not, never pulse "loading" on and on.

Each case is the REAL app (not demo mode) in a throwaway home, with a fake Claude Code session
and a local stand-in for the usage server, so it runs the same on every system and never
touches a real account. Cases are what a boot really looks like:

  ok               the usual: numbers right away
  offline          no network yet at boot: numbers once the network comes up (it waits a few
                   seconds first, as right after boot the network is often still on its way)
  offline_long     the network never comes: out anyway, with the note
  expired          Claude Code's session expired overnight: a note, numbers once it's renewed
  expired_cache    the same with last night's numbers on screen meanwhile
  rate             the usage server says 429: Claude Code's own numbers (its status line)
                   fill in as soon as it draws
  rate_statusline  429, but Claude Code drew its status line minutes ago: those numbers at once
  rate_restart     started again while still rate limited, nothing cached: comes out anyway
                   (it used to pulse "loading" for up to 5 minutes)

    python packaging/ci/startup_test.py [case…]      exit 1 on any failure
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CASES = ["ok", "offline", "offline_long", "expired", "expired_cache", "rate", "rate_statusline", "rate_restart"]

# what must be on screen, and by when (seconds after start)
EXPECT = {
    "ok":              [(5, True, [12], False)],
    "offline":         [(40, True, [12], False)],
    "offline_long":    [(25, True, None, True)],
    "expired":         [(5, True, None, True), (40, True, [12], False)],
    "expired_cache":   [(5, True, [91], True), (40, True, [12], False)],
    "rate":            [(5, True, None, True), (25, True, [41], False)],
    "rate_statusline": [(5, True, [37, 64], False)],
    "rate_restart":    [(5, True, None, True)],
}

CHILD = r'''
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, __ROOT__)
import clawdy_gui as g
CASE, H, T0 = __CASE__, __HOME__, time.time()
mode = {"m": "down" if CASE.startswith("offline") else "429" if CASE.startswith("rate") else "ok"}
class Hd(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if mode["m"] == "429":
            self.send_response(429); self.send_header("retry-after", "30"); self.end_headers(); return
        body = json.dumps({"limits": [{"kind": "session", "percent": 12, "resets_at": None}]}).encode()
        self.send_response(200); self.end_headers(); self.wfile.write(body)
srv = HTTPServer(("127.0.0.1", 0), Hd)
threading.Thread(target=srv.serve_forever, daemon=True).start()
real = "http://127.0.0.1:%d/usage" % srv.server_address[1]
g.URL = "http://127.0.0.1:9/usage" if mode["m"] == "down" else real      # down: nobody listens
RATE = os.path.join(os.path.dirname(g.cs.USAGE_CACHE), "claude-rate.json")
# on macOS Claude Code keeps its session in the login Keychain: the test's session stands in for it
CRED = os.path.join(H, ".claude", ".credentials.json")
def keychain(secret):
    try:
        return open(CRED).read() if secret else "ok"
    except OSError:
        return None
g.cs._keychain = keychain
# how long each start-up step takes (on the macOS runner the window came 35 s late)
def timed(owner, name):
    f = getattr(owner, name, None)
    if not callable(f):
        return
    def wrap(*a, **k):
        t = time.time()
        try:
            return f(*a, **k)
        finally:
            if time.time() - t > 0.5:
                print("SLOW %s %.1fs" % (name, time.time() - t), flush=True)
    setattr(owner, name, wrap)
import tkinter
for owner, name in ((g.cs, "single_instance"), (g, "dpi_aware"), (tkinter, "Tk"), (g, "hide_from_dock"),
                    (g.cs, "load_config"), (g.cs, "resource")):
    timed(owner, name)
seen = []
orig = g.Widget.__init__
def init(self, *a, **k):
    global T0
    t_init = time.time()
    orig(self, *a, **k)
    print("STARTED %.1f %.1f" % (t_init - T0, time.time() - T0), flush=True)
    T0 = t_init                                # the checks count from the moment the window exists
    W, done = self, set()
    def watch():
        t = time.time() - T0
        st = W.st
        nums = [round(b[1]) for b in g.bars(st.data)] if st.data else None
        seen.append([round(t, 1), bool(W.ready), nums, bool(st.error)])
        if CASE == "offline" and t > 8 and "net" not in done:            # the network comes up
            done.add("net"); g.URL = real
        if CASE.startswith("expired") and t > 8 and "renew" not in done:  # Claude Code renews it
            done.add("renew")
            p = os.path.join(H, ".claude", ".credentials.json")
            c = json.load(open(p)); c["claudeAiOauth"]["expiresAt"] = int((time.time() + 8 * 3600) * 1000)
            json.dump(c, open(p, "w"))
        if CASE == "rate" and t > 8 and "sl" not in done:                 # Claude Code draws its status line
            done.add("sl")
            json.dump({"ts": time.time(), "rate_limits": {"five_hour": {"used_percentage": 41,
                       "resets_at": time.time() + 7200}}}, open(RATE, "w"))
        if t > __LAST__:
            print("SEEN " + json.dumps(seen), flush=True)
            os._exit(0)
        W.root.after(250, watch)
    watch()
g.Widget.__init__ = init
g.run()
'''


def run(case):
    home = tempfile.mkdtemp(prefix="clawdy-boot-")
    env = dict(os.environ, HOME=home, USERPROFILE=home, CLAWDY_LANG="en",
               APPDATA=os.path.join(home, "Roaming"), LOCALAPPDATA=os.path.join(home, "Local"),
               XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_CACHE_HOME=os.path.join(home, ".cache"))
    paths = json.loads(subprocess.run(
        [sys.executable, "-c", "import sys, json; sys.path.insert(0, %r); import clawdy_system as cs; "
         "print(json.dumps([cs.CONFIG, cs.USAGE_CACHE, cs.CREDENTIALS]))" % ROOT],
        env=env, capture_output=True, text=True).stdout)
    config, cache, cred = paths
    for p in paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
    now = time.time()
    exp = now - 3600 if case.startswith("expired") else now + 8 * 3600
    json.dump({"claudeAiOauth": {"accessToken": "test-token", "refreshToken": "test-refresh",
                                 "expiresAt": int(exp * 1000)}}, open(cred, "w"))
    json.dump({"setup_done": True, "source": "claude", "size": 1.0, "walks": False, "alerts": False,
               "pos": [20, 20]}, open(config, "w"))
    if case == "expired_cache":
        json.dump({"data": {"limits": [{"kind": "session", "percent": 91, "resets_at": None}]},
                   "updated": now - 14 * 3600, "retry_at": 0}, open(cache, "w"))
    if case == "rate_restart":
        json.dump({"data": None, "updated": 0, "retry_at": now + 200}, open(cache, "w"))
    if case == "rate_statusline":
        json.dump({"ts": now - 120, "rate_limits": {
            "five_hour": {"used_percentage": 37, "resets_at": now + 7200},
            "seven_day": {"used_percentage": 64, "resets_at": now + 90000}}},
            open(os.path.join(os.path.dirname(cache), "claude-rate.json"), "w"))
    last = max(t for t, *_ in EXPECT[case]) + 1
    code = (CHILD.replace("__ROOT__", repr(ROOT)).replace("__CASE__", repr(case))
            .replace("__HOME__", repr(home)).replace("__LAST__", str(last)))
    try:
        r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=last + 90)
        line = next((l for l in r.stdout.splitlines() if l.startswith("SEEN ")), None)
        started = next((l for l in r.stdout.splitlines() if l.startswith("STARTED ")), "")
        for l in r.stdout.splitlines():
            if l.startswith("SLOW "):
                print("  (slow start-up step: %s)" % l[5:], flush=True)
        if started:
            print("  (window built %ss to %ss after start)" % tuple(started.split()[1:3]), flush=True)
        if not line:
            return [(case, False, "no result:\n" + (r.stdout + r.stderr)[-1500:])]
        seen = json.loads(line[5:])
    except subprocess.TimeoutExpired:
        return [(case, False, "timed out")]
    finally:
        shutil.rmtree(home, ignore_errors=True)
    out = []
    for by, ready, nums, note in EXPECT[case]:
        hit = next((s for s in seen if s[0] <= by and s[1] == ready and s[2] == nums and s[3] == note), None)
        last_seen = [s for s in seen if s[0] <= by][-1:] or seen[:1]
        out.append(("by %2ds: %s, numbers %s%s" % (by, "out" if ready else "loading", nums, ", with a note" if note else ""),
                    hit is not None, "" if hit else "saw [t, out, numbers, note] = %s" % last_seen))
    return out


def main():
    total = failed = 0
    for case in sys.argv[1:] or CASES:
        print("== %s" % case, flush=True)
        for name, ok, detail in run(case):
            total += 1
            failed += not ok
            print("  %s  %-46s %s" % ("ok  " if ok else "FAIL", name, detail), flush=True)
    print("%d of %d checks passed" % (total - failed, total))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
