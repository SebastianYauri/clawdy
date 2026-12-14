"""Clawdy's window: an animated Clawd with your Claude usage.

Drag with the left button, right-click for the menu.
"""
import json
import math
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import clawdy_system as cs
import clawdy_update as cu
from clawdy_i18n import STRINGS, t as tr
from clawdy_system import SESSIONS
from clawdy_tray import Tray
from clawdy_walk import Walk
import clawdy_sessions as sessions
import clawdy_codex as codex
import clawdy_agy as agy
import clawdy_share
import clawdy_skins
import clawdy_character as character
from clawdy_version import VERSION

tk = None            # imported in run(): the hook doesn't need tkinter

URL = "https://api.anthropic.com/api/oauth/usage"
POLL = 300          # seconds between usage requests
UPDATE_EVERY = 6 * 3600             # look for new versions every 6 hours
FPS, FPS_FAST = 24, 60             # frames/s when idle and while the panel moves
# Compact view: a vertical column. Expanding opens a side panel (towards the
# free side of the screen); the column itself never moves.
CW, H = 104, 114                    # compact column
FEET_Y = H - 11                     # where a pet's feet are drawn, down its window (measured)
PW = 170                            # side panel
SCENE_W = 300                       # the scene is drawn at this width…
SCENE_K = 0.62                      # …and scaled down by this
RING_C = (52, 54)                   # ring center
RING_RS = (48, 43, 38)              # nested, thin, close to the edge
RING_W = 3.5
HOP = 0.42                          # lower jumps: Clawdy lives inside the rings
REACH = 0.55                        # floating props are pulled closer…
PART_REACH = 0.6                    # …and particles too, so they fit in the porthole
FAR_PROPS = ("bubble", "balls", "bang", "err", "hammer", "broom", "crystal", "cauldron", "bulb")
# Each Claude Code state rotates through a few animations so long sessions stay fun.
VARIANTS = {"thinking": ("bubble", "bulb", "pace"), "typing": ("laptop", "coffee", "turbo"),
            "building": ("hammer", "terminal"), "reading": ("book", "magnifier"),
            "happy": ("confetti", "dance", "fireworks")}
VARIANT_SECS = 7.0
NAP_AFTER = 15 * 60                # no Claude Code activity for this long: take a nap
TRIP_EVERY = (10 * 60, 20 * 60)    # while you use Claude, now and then Clawdy goes for a walk
IN_USE_FOR = 10 * 60               # Claude Code activity this recent counts as "using Claude"
ALERT_AT = (80, 95)                 # percent: Clawdy raises the alarm (once per reset window)
PACE_WINDOW = (15 * 60, 90 * 60)    # the pace compares with a sample 15–90 minutes old
PACE_ALERT = 45 * 60                # warn when a limit would fill within this, before it resets
RENEW_FROM = 50                     # announce a reset when the limit was at least this full
DONE_AFTER = ((30, "30 s"), (60, "1 min"), (120, "2 min"), (300, "5 min"))   # notify for tasks this long
ASK_GAP = 20                        # one "Claude needs you" per session within this many seconds
# Intro once fresh usage arrives: walk in carrying a ball, throw it down, rings fill up.
INTRO_WALK, INTRO_WIND, INTRO_FILL, INTRO_END = 1.4, 0.35, 0.9, 4.2
PLUS = (93, 11)                     # new chat button, in the free corner
PLUS_R = 9
PIN = (11, 11)                      # pin in place, in the other free corner
PIN_R = 8
INFO_Y = H - 7                      # bottom line: names, or what's going on
SIZES = ((0.8, "size.small"), (1.0, "size.normal"), (1.3, "size.large"))
OPEN_AFTER, CLOSE_AFTER, SPEED = 0.25, 0.4, 3.2    # s, s, views/s


def ease(t):
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


_RGB = {}


def rgb(color):
    """'#rrggbb' -> (r, g, b) in 0..1, cached."""
    v = _RGB.get(color)
    if v is None:
        v = _RGB[color] = (int(color[1:3], 16) / 255, int(color[3:5], 16) / 255, int(color[5:7], 16) / 255)
    return v


def clamp(t):
    return max(0.0, min(1.0, t))

# ---------------------------------------------------------------- colors

CARD = (0.11, 0.10, 0.09)
ORANGE = (0.851, 0.467, 0.341)
ORANGE_D = (0.70, 0.36, 0.26)
DARK = (0.10, 0.08, 0.07)
TXT = (0.96, 0.93, 0.88)
DIM = (0.62, 0.59, 0.55)
KEY = "#ff00ff"      # color Windows makes transparent


NO_BLEND = False      # pet mode: there is no card behind, so faded colors would turn into dark specks


def hx(rgb, a=1.0):
    """Tk color. The background is opaque, so alpha is blended against the card."""
    if a < 1.0 and not NO_BLEND:
        rgb = tuple(c * a + b * (1 - a) for c, b in zip(rgb, CARD))
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c * 255))) for c in rgb)


# ---------------------------------------------------------------- Clawd

# Half-pixel cells, the resolution of the costumes: X body, H highlight, S shade, x outline,
# E eye, A arm, a arm outline, L leg, l leg outline. Same size on screen as the old 14×9 body.
SPRITE = [
    "......xxxxxxxxxxxxxxxx......",
    "....xxHHHHHHHHHHHHHHHHxx....",
    "....xHHHHXXXXXXXXXXXXXXx....",
    "....xHXXXXXXXXXXXXXXXXXx....",
    "....xXXXEEXXXXXXXXEEXXXx....",
    "aaaaxXXXEEXXXXXXXXEEXXXxaaaa",
    "aAAAxXXXEEXXXXXXXXEEXXXxAAAa",
    "aAAAxXXXEEXXXXXXXXEEXXXxAAAa",
    "aAAAxXXXXXXXXXXXXXXXXXXxAAAa",
    "aAAAxXXXXXXXXXXXXXXXXXXxAAAa",
    "aaaaxXXXXXXXXXXXXXXXXXXxaaaa",
    "....xSXXXXXXXXXXXXXXXXSx....",
    "....xxSSSSSSSSSSSSSSSSxx....",
    "......xxxxxxxxxxxxxxxx......",
    ".....lLLllLLl..lLLllLLl.....",
    ".....lLLllLLl..lLLllLLl.....",
    ".....lLLllLLl..lLLllLLl.....",
    ".....llllllll..llllllll.....",
]
assert all(len(r) == 28 for r in SPRITE)
PX = 3
LEG_COLS = ((5, 8), (9, 12), (15, 18), (19, 22))      # each leg with its outline
SW, SH = len(SPRITE[0]) * PX, len(SPRITE) * PX



def _sprite_blocks():
    """The sprite as a few rectangles: drawing 90 separate pixels per frame is slow.
    Returns [(part, row0, col0, row1, col1)]; eyes are separate."""
    parts = {}
    for r, row in enumerate(SPRITE):
        for c, ch in enumerate(row):
            if ch in "XE":
                key = ("body", "body")
            elif ch == "H":
                key = ("body", "hi")
            elif ch == "S":
                key = ("body", "sh")
            elif ch == "x":
                key = ("body", "out")
            elif ch in "Aa":
                key = ("arm_l" if c < len(row) // 2 else "arm_r", "body" if ch == "A" else "out")
            elif ch in "Ll":
                leg = next(i for i, (a, b) in enumerate(LEG_COLS) if a <= c <= b)
                key = ("leg%d" % leg, "leg" if ch == "L" else "out")
            else:
                continue
            parts.setdefault(key, set()).add((r, c))
    blocks = []
    for key, cells in parts.items():
        runs = {}                       # runs per row…
        for r in sorted({r for r, _ in cells}):
            cols = sorted(c for rr, c in cells if rr == r)
            start = prev = cols[0]
            for c in cols[1:] + [None]:
                if c != (prev + 1 if prev is not None else None):
                    runs.setdefault((start, prev), []).append(r)
                    start = c
                prev = c
        for (c0, c1), rows in runs.items():   # …and identical consecutive rows merge
            r0 = prev = rows[0]
            for r in rows[1:] + [None]:
                if r != prev + 1:
                    blocks.append((key[0], key[1], r0, c0, prev, c1))
                    r0 = r
                prev = r
    blocks.sort(key=lambda b: ("out", "body", "leg", "hi", "sh").index(b[1]))   # outline under, tones on top
    return blocks


def _eyes():
    """[(row, col)] of the top-left cell of each eye (an eye is 2×4 cells)."""
    cells = [(r, c) for r, row in enumerate(SPRITE) for c, ch in enumerate(row) if ch == "E"]
    out = []
    for r, c in cells:
        if (r - 1, c) not in cells and (r, c - 1) not in cells:
            out.append((r, c))
    return out


BLOCKS = _sprite_blocks()
EYES = _eyes()
BODY_CELLS = [(r, c) for r, row in enumerate(SPRITE) for c, ch in enumerate(row) if ch != "."]

# idle routine, when Claude Code isn't doing anything
ACTS = ["walk", "jump", "wave", "walk", "look", "spin", "dance", "special", "walk", "stretch", "flip"]

SPOOKY = ("witch", "pumpkin", "ghost", "vampire", "frank")
# In costume the special move shows up more often, plus its own "trick"
COSTUME_ACTS = ["walk", "special", "jump", "look", "trick", "special", "spin", "trick", "stretch", "flip"]
TRICKS = {"witch": "fly", "vampire": "bat", "ghost": "float", "pumpkin": "roll", "santa": "present",
          "frank": "zombie", "reindeer": "prance", "elf": "wrap", "snowman": "melt",
          "gingerbread": "catchme", "tree": "lightshow", "iron": "repulsor", "captain": "shield",
          "thunder": "lightning", "hulk": "smash", "spidey": "websling", "doom": "doomblast",
          "jedi": "saber", "sith": "choke", "trooper": "blaster", "droid": "hologram", "hunter": "thisway",
          "wookiee": "roarwook", "wizard": "snitch", "bookworm": "levitate", "ginger": "spider",
          "headmaster": "phoenix", "potions": "brew", "darklord": "darkspell",
          "yoda": "forcelift", "dumbledore": "phoenix", "snape": "always", "voldemort": "darkmark"}
# Claude Code work props, in costume
THEMED = {("witch", "bubble"): "crystal", ("witch", "laptop"): "spellbook", ("witch", "book"): "spellbook",
          ("witch", "hammer"): "cauldron", ("santa", "laptop"): "gift"}
PALETTES = {
    "witch": [(0.75, 0.45, 0.95), (1.0, 0.85, 0.35), (0.55, 0.85, 1.0)],
    "pumpkin": [(0.95, 0.55, 0.15), (0.60, 0.35, 0.80), (0.45, 0.78, 0.32)],
    "ghost": [(0.95, 0.95, 1.0), (0.72, 0.74, 0.85), (0.60, 0.85, 1.0)],
    "vampire": [(0.88, 0.14, 0.20), (0.62, 0.55, 0.72), (0.95, 0.95, 0.95)],
    "santa": [(0.90, 0.16, 0.16), (0.22, 0.72, 0.32), (1.0, 1.0, 1.0), (1.0, 0.85, 0.35)],
    "frank": [(0.55, 0.85, 0.40), (0.70, 0.90, 1.0), (1.0, 0.95, 0.45)],
    "reindeer": [(0.55, 0.35, 0.17), (1.0, 0.25, 0.25), (1.0, 0.85, 0.35), (1.0, 1.0, 1.0)],
    "elf": [(0.18, 0.62, 0.31), (0.83, 0.16, 0.16), (1.0, 0.85, 0.35)],
    "snowman": [(0.96, 0.97, 1.0), (0.55, 0.80, 1.0), (1.0, 0.55, 0.16)],
    "gingerbread": [(0.75, 0.50, 0.25), (1.0, 1.0, 1.0), (1.0, 0.35, 0.55), (0.35, 0.80, 1.0)],
    "tree": [(0.18, 0.62, 0.31), (1.0, 0.29, 0.29), (1.0, 0.85, 0.35), (0.35, 0.80, 1.0)],
    "iron": [(0.78, 0.14, 0.17), (0.95, 0.76, 0.31), (0.56, 0.91, 1.0)],
    "captain": [(0.18, 0.36, 0.85), (1.0, 1.0, 1.0), (0.85, 0.19, 0.23)],
    "thunder": [(0.79, 0.82, 0.88), (0.78, 0.14, 0.17), (1.0, 0.92, 0.45)],
    "hulk": [(0.33, 0.72, 0.50), (0.48, 0.25, 0.71), (0.62, 0.38, 0.84)],
    "spidey": [(0.82, 0.17, 0.21), (0.11, 0.25, 0.61), (1.0, 1.0, 1.0)],
    "doom": [(0.18, 0.54, 0.29), (0.73, 0.76, 0.81), (0.31, 0.70, 0.42)],
}
BLUE_GLOW = (0.56, 0.91, 1.0)
# how each costume walks: (speed, step rate) in the porthole; the branch in draw_clawd shapes the rest
GAITS = {"reindeer": (60, 9), "elf": (70, 16), "snowman": (35, 4), "gingerbread": (40, 6), "tree": (38, 5),
         "santa": (42, 8)}
BAUBLES = [(1.0, 0.29, 0.29), (0.35, 0.80, 1.0), (1.0, 0.85, 0.35), (0.95, 0.45, 0.85)]
MAGIC = [(0.75, 0.45, 0.95), (1.0, 0.85, 0.35), (0.55, 0.85, 1.0)]


def season(today=None):
    """Which holiday it is; picks the automatic costume."""
    d = today or datetime.now()
    md = (d.month, d.day)
    if (10, 15) <= md <= (11, 2):
        return "halloween"
    if md >= (12, 10) or md <= (1, 6):
        return "christmas"
    return None

def label(state, short=False):
    """What Clawdy is doing, in words. `short` fits the narrow column."""
    key = "act." + state
    if short and key + ".short" in STRINGS:
        key += ".short"
    return tr(key)


# how long a state lasts without new events (seconds)
TTL = {"happy": 5, "error": 3, "notification": 300}
PRIO = {"happy": 1, "thinking": 2, "reading": 3, "typing": 3, "building": 3, "sweeping": 3,
        "groove": 4, "juggling": 5, "error": 6, "notification": 7}
CODE = ["{", "}", ";", "<>", "/", "=", "()", "[]", "=>"]
CONFETTI = [(0.95, 0.4, 0.4), (0.4, 0.75, 0.95), (0.95, 0.85, 0.35), (0.5, 0.85, 0.5), (0.85, 0.5, 0.9)]


WORKING = ("thinking", "typing", "building", "reading", "sweeping", "groove", "juggling")


def read_activity(now):
    """The most relevant state across open Claude Code (and Codex) sessions."""
    return read_sessions(now)[0]


def read_sessions(now):
    """(best state, [(session id, state, ts)]) across open Claude Code and Codex sessions."""
    best, active = None, []
    try:
        names = os.listdir(SESSIONS)
    except OSError:
        names = []
    for sid, s in codex.sessions(now).items():
        state = s.get("state")
        if state and state != "idle" and now - s.get("ts", 0) <= TTL.get(state, 300) and state in PRIO:
            active.append((sid, state, s.get("ts", 0)))
            if best is None or PRIO[state] > PRIO[best]:
                best = state
    for name in names:
        if not name.endswith(".json"):
            continue
        path = os.path.join(SESSIONS, name)
        try:
            s = json.load(open(path))
        except Exception:
            continue
        state, ts = s.get("state"), s.get("ts", 0)
        if now - ts > 3600 and not cs.pid_alive(s.get("pid")):
            try:
                os.remove(path)          # abandoned session
            except OSError:
                pass
            continue
        if not state or state == "idle" or now - ts > TTL.get(state, 300):
            continue
        subs = s.get("subagents", 0)
        if subs and state in ("thinking", "typing", "building", "reading"):
            state = "juggling" if subs >= 2 else "groove"
        active.append((name[:-5], state, ts))
        if best is None or PRIO[state] > PRIO[best]:
            best = state
    return best, active


# ---------------------------------------------------------------- usage

class State:
    """The last known usage. Cached on disk so reopening the widget neither
    fires another request nor loses what was shown."""

    def __init__(self):
        self.data = None
        self.error = None
        self.updated = 0.0
        self.retry_at = 0.0
        self.need = None                    # "install" / "login" / "renew": Claude Code isn't ready
        self.load()

    def load(self):
        try:
            c = json.load(open(cs.USAGE_CACHE))
        except Exception:
            return
        self.data = c.get("data")
        self.updated = c.get("updated", 0)
        self.retry_at = c.get("retry_at", 0)
        if self.retry_at > time.time():
            self.error = tr("error.rate_limited")

    def save(self):
        try:
            cs.write_json(cs.USAGE_CACHE, {"data": self.data, "updated": self.updated,
                                           "retry_at": self.retry_at})
        except Exception:
            pass

    def fresh(self):
        return self.data is not None and time.time() - self.updated < POLL


def source():
    """Where usage comes from: "claude", "codex" (OpenAI Codex CLI) or "agy" (Google Antigravity CLI)."""
    pref = cs.load_config().get("source", "auto")
    if pref in ("claude", "codex", "agy"):
        return pref
    if cs.logged_in():
        return "claude"
    if codex.installed():
        return "codex"
    return "agy" if agy.installed() else "claude"


def source_name(src=None):
    return {"codex": "Codex", "agy": "Gemini"}.get(src or source(), "Claude")


def fetch_agy(st):
    """Antigravity doesn't share its quota: only an exhausted one shows (from its log)."""
    st.need, st.retry_at = None, 0
    if not agy.installed():
        st.need, st.error = "agy", tr("need.agy")
        return "auth"
    data = agy.usage() or {"limits": [], "source": "agy", "note": "error.agy_none"}
    st.data, st.error, st.updated = data, None, time.time()
    st.save()
    return "ok"


def fetch_codex(st):
    """Codex writes its limits into its own session files: read them, no request needed."""
    data = codex.usage()
    st.need, st.retry_at = None, 0
    if not data:
        if not (codex.installed() or cs.codex_cli_path() or cs.codex_app()):
            st.need, st.error = "codex", tr("need.codex")
            return "auth"
        st.error = tr("error.codex_none")
        return "error"
    st.data, st.error, st.updated = data, None, time.time()
    st.save()
    return "ok"


RATE_FILE = os.path.join(os.path.dirname(cs.USAGE_CACHE), "claude-rate.json")


def from_statusline(st, keep_error=False):
    """Claude Code's own numbers, when the usage request can't give them (rate limited, no
    network, the session not renewed yet). Clawdy's status line (clawdy_hook.py) saves the
    5-hour and weekly percentages Claude Code shows it, with their resets, every time it draws;
    they're used when newer than the last answer from the server. Without this, a 429 right
    after switching the computer on (the usage endpoint limits hard) left the rings empty for
    5 minutes or more, though Claude Code was showing the numbers all along. Returns True if
    the numbers changed."""
    try:
        c = json.load(open(RATE_FILE))
        ts, rl = float(c["ts"]), c["rate_limits"]
    except Exception:
        return False
    if ts <= st.updated or ts > time.time() + 60 or not isinstance(rl, dict):
        return False
    data = {"source": "statusline"}
    for key in ("five_hour", "seven_day"):
        w = rl.get(key)
        if isinstance(w, dict) and w.get("used_percentage") is not None:
            reset = w.get("resets_at")
            data[key] = {"utilization": float(w["used_percentage"]),
                         "resets_at": datetime.fromtimestamp(float(reset), timezone.utc).isoformat() if reset else None}
    if len(data) == 1:
        return False
    st.data, st.updated = data, ts
    if not keep_error:
        st.error = None
    st.save()
    return True


def fetch(st):
    """One usage request. Returns "ok", "expired", "rate", "auth", "offline", "error" or "skip"."""
    if source() == "codex":
        return fetch_codex(st)
    if source() == "agy":
        return fetch_agy(st)
    if (st.data or {}).get("source") in ("codex", "agy"):
        st.data, st.updated = None, 0.0         # cached numbers of another source: not Claude's
    if time.time() < st.retry_at or st.fresh():
        return "skip"
    try:
        tok, expires = cs.read_session()
        if expires and expires < time.time() + 20:
            st.error, st.need = tr("error.renew"), "renew"   # don't spend a request on a dead token
            from_statusline(st, keep_error=True)
            return "expired"
        req = urllib.request.Request(URL, headers={
            "Authorization": "Bearer " + tok,
            "anthropic-beta": "oauth-2025-04-20",
            "User-Agent": "clawdy/" + VERSION})
        st.data = json.loads(urllib.request.urlopen(req, timeout=20).read())
        st.error, st.updated, st.retry_at, st.need = None, time.time(), 0, None
        st.save()
        return "ok"
    except urllib.error.HTTPError as e:
        if e.code == 429:
            try:
                wait = int(e.headers.get("retry-after") or 0)
            except ValueError:
                wait = 0
            st.retry_at = time.time() + max(wait, 300)
            st.error = tr("error.rate_limited")
            st.save()
            from_statusline(st)
            return "rate"
        if e.code == 401:
            st.error, st.need = tr("error.renew"), "renew"
            return "auth"
        st.error = "HTTP %d" % e.code
    except (FileNotFoundError, KeyError):
        st.need = "login" if cs.claude_code_path() else "install"   # e.g. only the desktop app
        st.error = tr("need." + st.need)
        return "auth"
    except (urllib.error.URLError, OSError):
        st.error = tr("error.offline")
        from_statusline(st)
        return "offline"
    except Exception as e:
        st.error = str(e)[:40]
    return "error"


def demo_data():
    now = datetime.now(timezone.utc)
    iso = lambda h: (now + timedelta(hours=h)).isoformat()
    return {"limits": [
        {"kind": "session", "percent": 34, "resets_at": iso(3.4)},
        {"kind": "weekly_all", "percent": 58, "resets_at": iso(61)},
        {"kind": "weekly_scoped", "percent": 76, "resets_at": iso(61),
         "scope": {"model": {"display_name": "Opus"}}}]}


DEMO_STATES = [None, "thinking", "typing", "building", "reading", "groove",
               "juggling", "notification", "error", "sweeping", "happy"]


def until(iso):
    if not iso:
        return ""
    try:
        s = (datetime.fromisoformat(iso) - datetime.now(timezone.utc)).total_seconds()
    except ValueError:
        return ""
    if s <= 0:
        return tr("time.now")
    d, r = divmod(int(s), 86400)
    h, m = r // 3600, r % 3600 // 60
    return "%dd %dh" % (d, h) if d else ("%dh %dm" % (h, m) if h else "%dm" % m)


def duration(secs):
    m, s = divmod(int(secs), 60)
    h, m = divmod(m, 60)
    return "%dh %dm" % (h, m) if h else ("%dm" % m if m else "%ds" % s)


def secs_until(iso):
    try:
        return (datetime.fromisoformat(iso) - datetime.now(timezone.utc)).total_seconds()
    except (TypeError, ValueError):
        return None


def pace(hist, name, p, reset, now):
    """Seconds until this limit fills at the pace of the last hour, or None if it isn't climbing."""
    old = [(t, row[name][0]) for t, row in hist
           if name in row and row[name][1] == reset and PACE_WINDOW[0] <= now - t <= PACE_WINDOW[1]]
    if not old or p >= 100:
        return None
    t0, p0 = min(old)
    rate = (p - p0) / (now - t0)
    return (100 - p) / rate if rate > 0.0005 / 60 else None


ORDER = {"session": 0, "weekly_all": 1, "weekly_scoped": 2, "spend": 3}


def bars(data):
    """[(label, percent, resets_at)] for whatever limits the account has.

    Session and weekly almost always; a per-model weekly limit (Fable, Opus…)
    only on some plans; and the monthly spend if paid extra usage is enabled."""
    found = []
    for lim in data.get("limits") or []:
        kind = lim.get("kind")
        if kind == "session":
            name = tr("limit.session")
        elif kind == "weekly_all":
            name = tr("limit.weekly")
        elif kind == "spend":
            name = tr("limit.extra")
        else:
            model = ((lim.get("scope") or {}).get("model") or {}).get("display_name")
            name = tr("limit.weekly_model", model=model) if model else tr("limit.other")
        pct, reset = float(lim.get("percent") or 0), lim.get("resets_at")
        if _passed(reset):                 # cached data from before a reset: it's 0 now
            pct, reset = 0.0, None
        group = ((lim.get("scope") or {}).get("model") or {}).get("display_name")
        if group and kind in ("session", "weekly_all"):     # several model pools, each with both windows
            name = "%s %s" % (group.split()[0], tr("short.session" if kind == "session" else "short.weekly"))
        found.append((ORDER.get(kind, 9), name, pct, reset))
    out = [(n, p, r) for _, n, p, r in sorted(found, key=lambda f: f[0])]
    if not out:
        for key, name in (("five_hour", tr("limit.session")), ("seven_day", tr("limit.weekly"))):
            w = data.get(key)
            if w:
                reset = w.get("resets_at")
                out.append((name, 0.0 if _passed(reset) else float(w.get("utilization") or 0),
                            None if _passed(reset) else reset))
    return out


def _passed(iso):
    try:
        if not iso:
            return False
        when = datetime.fromisoformat(iso)
        if when.tzinfo is None:                 # a naive time can't be compared to an aware one
            when = when.replace(tzinfo=timezone.utc)
        return when <= datetime.now(timezone.utc)
    except (ValueError, TypeError):
        return False


def short_name(name):
    """A two or three letter name for the narrow column."""
    known = {tr("limit.session"): tr("short.session"), tr("limit.weekly"): tr("short.weekly"),
             tr("limit.extra"): tr("short.extra")}
    return known.get(name, name.replace(tr("limit.weekly") + " ", "")[:6])


def bar_color(p):
    if p >= 90:
        return (0.90, 0.30, 0.25)
    if p >= 70:
        return (0.95, 0.70, 0.25)
    return (0.45, 0.78, 0.45)


# ---------------------------------------------------------------- drawing

class Xform:
    """Translate + rotate + scale, for drawing the sprite."""

    def __init__(self, tx, ty, sx=1.0, sy=1.0, rot=0.0):
        self.tx, self.ty, self.sx, self.sy, self.rot = tx, ty, sx, sy, rot
        self.co, self.si = math.cos(rot), math.sin(rot)

    def pt(self, x, y):
        x, y = x * self.sx, y * self.sy
        return self.tx + x * self.co - y * self.si, self.ty + x * self.si + y * self.co


def rounded_rects(x, y, w, h, r):
    """A rounded rectangle as a list of rectangles (for SHAPE)."""
    r = int(max(0, min(r, w // 2, h // 2)))
    out = []
    for i in range(r):
        d = r - i - 0.5
        inset = int(round(r - math.sqrt(max(0.0, r * r - d * d))))
        out.append((x + inset, y + i, w - 2 * inset, 1))
        out.append((x + inset, y + h - 1 - i, w - 2 * inset, 1))
    out.append((x, y + r, w, h - 2 * r))
    return out


class Shaper:
    """Clips the visible area of a window (X11 and XWayland) with the SHAPE extension."""

    def __init__(self, root):
        import ctypes
        import ctypes.util
        c = ctypes
        x11 = c.cdll.LoadLibrary(c.util.find_library("X11") or "libX11.so.6")
        xext = c.cdll.LoadLibrary(c.util.find_library("Xext") or "libXext.so.6")
        x11.XOpenDisplay.restype = c.c_void_p
        x11.XOpenDisplay.argtypes = [c.c_char_p]
        x11.XFlush.argtypes = [c.c_void_p]
        xext.XShapeQueryExtension.argtypes = [c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_int)]

        class XRect(c.Structure):
            _fields_ = [("x", c.c_short), ("y", c.c_short),
                        ("width", c.c_ushort), ("height", c.c_ushort)]

        xext.XShapeCombineRectangles.argtypes = [c.c_void_p, c.c_ulong, c.c_int, c.c_int, c.c_int,
                                                 c.POINTER(XRect), c.c_int, c.c_int, c.c_int]
        self.dpy = x11.XOpenDisplay(root.winfo_screen().encode())
        if not self.dpy:
            raise OSError("no X display")
        a, b = c.c_int(), c.c_int()
        if not xext.XShapeQueryExtension(self.dpy, c.byref(a), c.byref(b)):
            raise OSError("no SHAPE extension")
        # The outer Tk window must be clipped. For borderless windows "wm frame"
        # returns the inner one, so ask X for the parent.
        x11.XQueryTree.argtypes = [c.c_void_p, c.c_ulong, c.POINTER(c.c_ulong), c.POINTER(c.c_ulong),
                                   c.POINTER(c.POINTER(c.c_ulong)), c.POINTER(c.c_uint)]
        x11.XFree.argtypes = [c.c_void_p]
        inner = root.winfo_id()
        rt, parent, kids, n = c.c_ulong(), c.c_ulong(), c.POINTER(c.c_ulong)(), c.c_uint()
        if not x11.XQueryTree(self.dpy, inner, c.byref(rt), c.byref(parent), c.byref(kids), c.byref(n)):
            raise OSError("XQueryTree failed")
        if kids:
            x11.XFree(kids)
        self.win = parent.value if parent.value and parent.value != rt.value else inner
        self.x11, self.xext, self.XRect = x11, xext, XRect

    def set(self, rects, visible=True, mouse=True):
        arr = (self.XRect * len(rects))(*[self.XRect(int(x), int(y), max(0, int(w)), max(0, int(h)))
                                          for x, y, w, h in rects])
        for kind, on in ((0, visible), (2, mouse)):   # 0: bounding, 2: input
            if on:
                self.xext.XShapeCombineRectangles(self.dpy, self.win, kind, 0, 0, arr, len(rects), 0, 0)
        self.x11.XFlush(self.dpy)


class Widget:
    """The column is a fixed window; the panel is a second window that slides
    out from behind it while fading in. The compositor (Wayland especially) only
    has to move windows and change their opacity: resizing or reshaping them
    mid-animation is what flickers."""

    def __init__(self, root, demo=False):
        self.root = root
        self.demo = demo
        self.st = State()
        if demo:
            self.st.data, self.st.updated, self.st.error = demo_data(), time.time(), None
        self.t0 = time.time()
        self._last = self.t0
        self._act_read = 0.0
        self._work_prev, self._work_t, self._work_seed = None, 0.0, 0
        self._last_work = time.time()
        self.work = None
        self.pos, self.dir, self.act_i, self.act_t = 0.0, 1, 0, 0.0
        self.parts, self.landed, self.emit, self.hammer = [], False, 0.0, 0.0
        self.fscale, self.mouse, self._drag = 1.0, None, False
        self._dropped = 0.0                          # when Clawdy was last put down after a drag
        self.pinned = bool(cs.load_config().get("expanded"))
        self.e = 0.0                                # 0 = compact, 1 = expanded
        self.target, self.in_since, self.out_since = 0, None, None
        self.panel_left = True                      # the panel opens to the left
        self._mon_cache = None                      # (when, rect) of the monitor Clawdy was last on
        self._screens = None                        # the monitor layout, to notice a screen plugged or unplugged
        self._pet_frame = None                      # the last frame handed to the GTK pet window
        self._xy = None                             # where the window was last asked to go
        self._fling = None                          # pet thrown: [x, y, vx, vy, last time]
        self._duel_last = {}                        # duelists' last x, to step their feet
        self._rec = None                            # drawing commands being recorded for it (see rect())
        self._crashes = set()                       # frame exceptions already written to clawdy.log
        self._palettes = {}                         # body colour -> sprite palette
        self._motion = None                         # (pos, dy, time) of the last frame, for follow-through
        self._anchor = False                        # True while the Tk window is a 1-px anchor (GTK pet)
        self.col_in = self.panel_in = False
        self.left_at = 0.0
        self._hover_last = time.time()
        self.has_app = cs.claude_app_installed()
        self.plus_hover, self.plus_click, self._plus_last = 0.0, -10.0, time.time()
        self._placed, self._skey, self._pkey = False, None, None
        self._ring_img, self._ring_key = None, None
        self._smooth = {}
        self.ready = False                      # no fresh usage yet: the widget waits empty
        self.intro_t0 = self.fill_t0 = None
        self.ball = None
        self.panel_out, self._ppos, self._palpha = False, None, None
        self.upd_state, self.upd_info, self.upd_msg, self.upd_msg_until = None, None, None, 0.0
        self.upd_quit = False
        cfg0 = cs.load_config()
        self.costume_pref = cfg0.get("costume", "auto")
        self.character = character.load(cfg0)
        if self.costume_pref in character.PRESETS and not cfg0.get("character"):   # settings from older versions
            self.character = character.preset(self.costume_pref)
            self.costume_pref = "custom"
        elif self.costume_pref not in ("auto", "custom"):
            self.costume_pref = "custom"
        self._hat = {}
        self.force, self.batform, self._was_bat, self.fly_dy = None, False, False, 0.0
        self._bat_at = 0.0
        self.dbg = None
        if os.environ.get("CLAWDY_DEBUG"):
            os.makedirs(cs.cache_dir(), exist_ok=True)
            self.dbg = open(os.path.join(cs.cache_dir(), "debug.log"), "w", buffering=1)


        self.keyed = False
        self.base_k = max(1.0, min(3.0, root.winfo_fpixels("1i") / 96.0))
        self.scale = float(cs.load_config().get("size", 1.0))
        self.k = self.base_k * self.scale
        k = self.k
        self.canvas = self.make_window(root, round(CW * k), round(H * k))
        self.col_canvas = self.canvas
        self.panel = tk.Toplevel(root)
        self.pcanvas = self.make_window(self.panel, round(PW * k), round(H * k))
        self.panel.withdraw()

        c = self.col_canvas
        c.bind("<Button-1>", self.press)
        c.bind("<B1-Motion>", self.drag)
        c.bind("<ButtonRelease-1>", self.release)
        # Use enter/leave events: under XWayland, querying the pointer returns a
        # stale position once it leaves the window.
        c.bind("<Enter>", self.on_motion)
        c.bind("<Motion>", self.on_motion)
        c.bind("<Leave>", self.on_leave)
        c.bind("<Button-3>", self.popup)
        if cs.MAC:                                   # right-click is button 2 on macOS
            c.bind("<Button-2>", self.popup)
            c.bind("<Control-Button-1>", self.popup)
        p = self.pcanvas
        p.bind("<Enter>", self.on_panel_enter)
        p.bind("<Motion>", self.on_panel_enter)
        p.bind("<Leave>", self.on_panel_leave)
        p.bind("<Button-1>", self.press_panel)
        p.bind("<B1-Motion>", self.drag)
        p.bind("<ButtonRelease-1>", self.release)
        p.bind("<Button-3>", self.popup)
        if cs.MAC:
            p.bind("<Button-2>", self.popup)
            p.bind("<Control-Button-1>", self.popup)

        self.v_hooks = tk.BooleanVar(value=cs.hooks_installed())
        if self.v_hooks.get() and agy.installed() and not (agy.hooks_installed() and agy.statusline_installed()):
            try:
                agy.set_hooks(True)          # hooks + status line (the quota comes through the latter)
            except Exception:
                pass
        self.v_start = tk.BooleanVar(value=cs.autostart_enabled())
        self.v_pin = tk.BooleanVar(value=self.pinned)
        self.popup_menu = None
        self.hidden = False
        self.v_walks = tk.BooleanVar(value=cs.load_config().get("walks", True))
        self.v_alerts = tk.BooleanVar(value=cs.load_config().get("alerts", True))
        self.v_sounds = tk.BooleanVar(value=cs.load_config().get("sounds", True))
        self._alerts = []                   # filled by the fetch thread, shown on the Tk thread
        self.alarm_until, self.alarm_text = 0.0, ""
        self.v_tasks = tk.BooleanVar(value=cs.load_config().get("tasks", True))
        self.done_after = int(cs.load_config().get("done_after", 300))
        self._marks, self._asked, self._told = None, {}, {}
        self.note_until, self.note_text, self.note_color = 0.0, "", ORANGE
        self.held = False                    # being carried around with the mouse
        self.pet = bool(cs.load_config().get("pet", False))   # pet mode: no card, Clawdy roams the bottom edge
        self.v_pet = tk.BooleanVar(value=self.pet)
        self.pet_shaper, self.cur_act = None, None
        self.part_fx = {}                    # per-slot (dx, dy, rot) wobble for the current frame
        self.petwin = None                   # Linux: the transparent GTK window that shows the pet
        self.crew = {}                       # other sessions working at the same time: mini Clawdys
        self.skins = clawdy_skins.Skins(tk)  # costumes drawn in a pixel art editor, if any
        self.hist = self.load_history()      # [(time, {limit: (percent, resets_at)})] for the pace
        self._fresh = False                  # new usage arrived (set by the fetch thread)
        self._renew = {}                     # limits worth announcing when they reset
        if demo:                             # a made-up last hour, so the demo shows a pace
            then = time.time() - 40 * 60
            self.hist = [(then, {n: (p - (25 if i == 0 else 2), r) for i, (n, p, r) in enumerate(bars(self.st.data))})]
        self.v_lock = tk.BooleanVar(value=bool(cs.load_config().get("locked", False)))
        self.pin_hover, self.pin_click = 0.0, -10.0
        self._vel, self._last_drag = (0.0, 0.0), None
        self._shakes, self._shake_dir = [], 0
        self.dizzy_until = self.land_until = 0.0
        self.walk, self.away = None, False
        self.setup_phase = None              # installing Claude Code / waiting for the browser
        soon = os.environ.get("CLAWDY_WALK_IN")
        self.next_trip = time.time() + (float(soon) if soon else random.uniform(*TRIP_EVERY))
        self._walk_clock = time.perf_counter()
        self.tray = Tray(self, cs.resource("assets", "icon.png")) if not demo else None

        self.fam = self.pick_font(["Segoe UI", "DejaVu Sans", "Helvetica Neue", "Helvetica"])
        self.mono = self.pick_font(["Consolas", "DejaVu Sans Mono", "Menlo", "Courier"])

        self._next_fetch, self._backoff, self._fetching, self._gen = 0.0, 0, False, 0
        self._pace = {}                        # limit name -> seconds until full, from after_data
        self._stamp, self._last_sync = cs.session_stamp(), time.time()
        self.sync()
        if not demo:
            root.after(5000, self.auto_update)
        self.tick()

    def make_window(self, win, w, h):
        win.overrideredirect(True)
        win.title(cs.APP)
        try:
            win.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        # Rounded corners: a color key on Windows, real transparency on macOS,
        # and SHAPE on Linux (see place()).
        bg = hx(CARD)
        try:
            win.wm_attributes("-transparentcolor", KEY)
            self.keyed, bg = True, KEY
        except tk.TclError:
            if cs.MAC:
                try:
                    win.wm_attributes("-transparent", True)
                    win.config(bg="systemTransparent")
                    self.keyed, bg = True, "systemTransparent"
                except tk.TclError:
                    pass
        canvas = tk.Canvas(win, width=w, height=h, bg=bg, highlightthickness=0, bd=0)
        canvas.pack()
        win.geometry("%dx%d+%d+%d" % (w, h, -10000, -10000))     # off-screen until place()
        return canvas

    def pick_font(self, names):
        try:
            from tkinter import font as tkfont
            have = set(tkfont.families(self.root))
        except Exception:
            return names[-1]
        for n in names:
            if n in have:
                return n
        return names[-1]

    # ------------------------------------------------ windows

    def round_corners(self, win, w, h, radius=16):
        """Fixed rounded-corner clip (Linux), applied once per window."""
        if self.keyed or not sys.platform.startswith("linux"):
            return False
        try:
            win.update_idletasks()
            Shaper(win).set(rounded_rects(0, 0, w, h, round(radius * self.k)))
            return True
        except Exception:
            return False

    def place(self):
        """First frame with the window mapped: corners and position."""
        k = self.k
        cw, pw, h = round(CW * k), round(PW * k), round(H * k)
        self.rounded = self.keyed or self.round_corners(self.root, cw, h)
        # the panel stays mapped but off-screen until needed
        self.panel.deiconify()
        self.panel.update_idletasks()
        self.round_corners(self.panel, pw, h)
        self.set_alpha(0.0)
        self.move_to(*self.home_xy())
        self._placed = True
        self.root.after(5000, self.watch_screens)

    def pet_floor(self, x=None, y=None):
        """Cached for a couple of seconds per monitor: it's asked every frame while walking or flying.
        The point is (x, y), by default the middle of the window. The cache is reused only while
        that point is inside the cached monitor on BOTH axes: with two screens stacked one above
        the other, the same x is on both, and the pet used to get the other one's floor."""
        k = self.k
        px, py = self._pet_point(x, y)
        c = getattr(self, "_floor_cache", None)
        now = time.time()
        if c and now - c[0] < 2.0 and c[1][0] <= px < c[1][2] and c[1][1] <= py < c[1][3] and c[3] == k:
            return c[1], c[2]
        mon, fy = self._pet_floor(px, py)
        self._floor_cache = (now, mon, fy, k)
        return mon, fy

    def _pet_point(self, x=None, y=None):
        """The point that says which monitor the pet is on: the middle of its window unless given.
        Not clamped to winfo_screenwidth/height: on Windows those are the PRIMARY monitor's size,
        and a monitor left of or above it has negative coordinates; clamping moved the point onto
        the wrong screen and the pet fell to another monitor's floor."""
        k = self.k
        # win_xy(): where the pet was last moved to; winfo_rootx/y lag a frame or two behind, so
        # right after a drop on the other monitor they still said the old one
        wx, wy = self.win_xy()
        px = wx + round(CW * k) // 2 if x is None else x
        py = wy + round(H * k) // 2 if y is None else y
        return px, py

    def _pet_floor(self, px, py):
        """(monitor rect, y of the window) so a pet stands on the bottom edge, above the taskbar/Dock,
        of the monitor under (px, py)."""
        from clawdy_walk import _monitor_windows, _monitor_linux, _monitor_mac
        k = self.k
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        from clawdy_walk import workarea_bottom
        try:
            if cs.WIN:
                mon, floor = _monitor_windows(px, py)          # above the taskbar
            elif cs.MAC:
                mon = _monitor_mac(px, py, sw, sh)[0]
                floor = workarea_bottom(mon) or mon[3] - round(70 * k)   # above the Dock
            else:
                mon = _monitor_linux(px, py, sw, sh)[0]
                # the real bottom edge: GNOME reserves the whole bottom strip for a dock that only
                # covers the middle (and is often hidden), so its work area would leave a gap
                floor = mon[3]
        except Exception:
            mon, floor = (0, 0, sw, sh), sh
        # the pet's feet are drawn FEET_Y units down the window (see draw()), so the window goes
        # where they land exactly on the floor, at any size and on any monitor
        return mon, round(floor - FEET_Y * k)

    def home_xy(self):
        """Where Clawdy goes: where it was left, else the chosen corner (top right by default)."""
        k = self.k
        cw, h = round(CW * k), round(H * k)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        cfg = cs.load_config()
        if self.pet:                                   # on the floor; left or right per the corner setting
            x = cfg.get("pet_x")
            # the monitor it was left on: at start-up the window isn't there yet (it's wherever
            # Tk put it), so asking "where am I" gave the primary and a pet left on the second
            # screen was sent back to the primary's corner on every start
            if x is not None and cfg.get("pet_mon_y") is not None:
                mon, y = self.pet_floor(x + cw // 2, cfg["pet_mon_y"])
            else:
                mon, y = self.pet_floor()
            if x is None or not (mon[0] <= x <= mon[2] - cw):
                x = mon[0] + round(120 * k) if "l" in cfg.get("corner", "tr") else mon[2] - cw - round(120 * k)
            py = cfg.get("pet_y")
            if py is not None and mon[1] <= py <= y:   # left up on the screen: it stays perched there
                y = py
            return int(x), int(y)
        from clawdy_walk import monitors, nearest_monitor
        mons = monitors(sw, sh)
        pos = cfg.get("pos")
        if pos and self._monitor_of(mons, pos[0] + cw // 2, pos[1] + h // 2):
            return int(pos[0]), int(pos[1])
        # the chosen corner of the primary monitor (not of the whole desktop: with two screens that
        # corner can be in the void) or, if Clawdy was left on a screen that is gone, the nearest one
        cx, cy = (pos[0] + cw // 2, pos[1] + h // 2) if pos else (0, 0)
        mon = nearest_monitor(mons, cx, cy) if pos else next((r for r, p in mons if p), mons[0][0])
        corner = cfg.get("corner", "tr")
        x = mon[0] + round(30 * k) if "l" in corner else mon[2] - cw - round(30 * k)
        y = mon[1] + round(60 * k) if "t" in corner else mon[3] - h - round(60 * k)
        return x, y

    def fit_on_monitor(self, x, y, w, h):
        """Where to put a w×h window asked for at (x, y): inside the monitor under that point,
        above the point when there's no room below (Clawdy on the bottom edge)."""
        try:
            mx0, my0, mx1, my1 = self.monitor_at(x, y)
        except Exception:
            mx0, my0, mx1, my1 = 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        fx = max(mx0 + 4, min(x, mx1 - w - 4))
        fy = y
        if fy + h > my1 - 4:
            fy = y - h if y - h >= my0 + 4 else my1 - h - 4
        return fx, max(my0 + 4, fy)

    @staticmethod
    def _monitor_of(mons, x, y):
        """The monitor rect under a point, or None when the point is in the void."""
        return next((r for r, _ in mons if r[0] <= x < r[2] and r[1] <= y < r[3]), None)

    def watch_screens(self):
        """Every few seconds: if a screen was plugged in, unplugged or moved, forget what we knew
        about monitors and make sure Clawdy is still on one; a window left in the void is lost."""
        try:
            from clawdy_walk import monitors
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            layout = tuple(monitors(sw, sh))
            if self._screens is not None and layout != self._screens:
                self._mon_cache = None
                self._floor_cache = None          # a floor from the old layout could be in the void now
                if self.walk:
                    self.end_walk(home=False)
                self.ensure_visible(layout)
            self._screens = layout
        except tk.TclError:
            return
        except Exception:
            pass
        self.root.after(5000, self.watch_screens)

    def ensure_visible(self, mons):
        """Bring Clawdy back onto a real monitor if its middle is on none of them."""
        k = self.k
        cw, h = round(CW * k), round(H * k)
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if self._monitor_of(mons, x + cw // 2, y + h // 2) or self.held or self._drag:
            return
        self.move_to(*self.home_xy())

    def toggle_pet(self):
        """Switch between the card and a free-roaming pet."""
        self.pet = self.v_pet.get()
        cs.update_config(pet=self.pet)
        k = self.k
        cw, h = round(CW * k), round(H * k)
        self._skey = None
        self.canvas.delete("all")
        if self.pet:
            self.intro_t0 = None
            if self.walk:
                self.end_walk()
        else:
            if self.petwin:
                self.petwin.close()
                self.petwin = None
            self.pet_shaper = None
            self.anchor(False)
            self.round_corners(self.root, cw, h)
        self.move_to(*self.home_xy())
        if self.tray:
            self.tray.refresh()

    def pet_gtk(self):
        """Linux: start (once) the transparent GTK window that mirrors the pet. False elsewhere."""
        if self.keyed or not sys.platform.startswith("linux") or os.environ.get("CLAWDY_NO_GTK"):
            return False
        if self.petwin is None:
            try:
                import clawdy_petgtk
                if not clawdy_petgtk.available():
                    self.petwin = False
                    return False
                self.petwin = clawdy_petgtk.PetWindow(self, own_loop=not (self.tray and self.tray.active))
                if self.pet_shaper is None:
                    self.pet_shaper = Shaper(self.root)
                self.pet_shaper.set([(0, 0, 1, 1)])      # the Tk window becomes a 1-pixel anchor
                self.anchor(True)
            except Exception as e:
                self.log("pet gtk", e)
                self.petwin = False
        return bool(self.petwin)

    def card_w(self):
        return round(CW * self.k)

    def anchor(self, on):
        """GTK pet: the Tk window shrinks to 1×1 so Tk stops rendering a canvas nobody sees
        (the GTK window paints the frame); the canvas items are still there to snapshot."""
        if on == self._anchor:
            return
        self._anchor = on
        try:
            if on:
                self.root.geometry("1x1")
            else:
                self.root.geometry("%dx%d" % (self.card_w(), round(H * self.k)))
        except tk.TclError:
            pass

    def pet_shape(self):
        """Linux: clip the window to what was drawn, so the desktop shows through."""
        if self.keyed or not sys.platform.startswith("linux"):
            return
        try:
            if self.pet_shaper is None:
                self.pet_shaper = Shaper(self.root)
            c, rects = self.canvas, []
            for item in c.find_withtag("dyn"):
                if c.type(item) == "rectangle":           # exact: the sprite and its parts
                    x0, y0, x1, y1 = c.coords(item)
                    x0, y0, x1, y1 = round(x0), round(y0), round(x1), round(y1)
                    if x1 > x0 and y1 > y0:
                        rects.append((x0, y0, x1 - x0, y1 - y0))
                else:                                     # particles, props, text: their box
                    b = c.bbox(item)
                    if b and b[2] > b[0] and b[3] > b[1]:
                        rects.append((b[0], b[1], b[2] - b[0], b[3] - b[1]))
            rects = rects or [(0, 0, 1, 1)]
            prev = getattr(self, "_pet_rects", None)
            if rects != prev:
                self._pet_rects = rects
                # reveal old+new, paint everything, then trim to the new shape: whatever just
                # appeared was painted before it became visible, so the background never shows
                self.pet_shaper.set((prev or []) + rects)
                c.update_idletasks()
                self.pet_shaper.set(rects)
        except Exception as e:
            self.log("pet shape", e)
            self.pet_shaper = None

    def pet_clamp(self, x, y):
        """Keep a pet on its monitor: not below the floor, not past the sides or the top."""
        cw = round(CW * self.k)
        # the monitor where it's being taken (the middle of where it would be), not the one the
        # window is on now: with monitors stacked, that one's top stopped a pet being dragged up
        # onto the screen above (packaging/ci/monitors_test.py, actions_stacked)
        mon, floor = self.pet_floor(x + cw / 2, y + round(FEET_Y * self.k) / 2)
        x = max(mon[0], min(mon[2] - cw, x))
        y = max(mon[1], min(floor, y))
        return int(x), int(y)

    def fling_step(self):
        """A thrown pet: gravity, bounces off the monitor's edges and the floor, losing energy
        on each hit, rolling to a stop on the floor."""
        x, y, vx, vy, last = self._fling
        now = time.time()
        k = self.k
        cw, h = round(CW * k), round(H * k)
        mon, floor = self.pet_floor(x + cw / 2)
        top = mon[1]
        # real elapsed time, in small steps: on a slow machine the flight covers the same ground
        # in the same time (fewer frames), instead of turning into slow motion
        elapsed = min(0.25, max(0.0, now - last))
        hit = False
        while elapsed > 1e-4:
            dt = min(0.012, elapsed)
            elapsed -= dt
            x, y, vx, vy, h_ = self._fling_sub(x, y, vx, vy, dt, mon, top, floor, cw, k)
            hit = hit or h_
        if hit:
            self.force, self.act_t = "jump", 0.0           # a squash on every bounce
            for i in range(5):
                a = random.uniform(0, 2 * math.pi)
                self.spawn("dust", SCENE_W / 2, 108, math.cos(a) * 50, math.sin(a) * 30, 0.4)
            self.dizzy_until = now + 1.6
        self.move_to(round(x), round(y))
        if y >= floor and vy == 0.0 and abs(vx) < 25 * k:   # at rest
            self._fling = None
            self.force = None
            cs.update_config(pet_x=round(x), pet_y=None, pet_mon_y=(mon[1] + mon[3]) // 2)
            self._home_cache = None
            return
        self._fling = [x, y, vx, vy, now]

    @staticmethod
    def _fling_sub(x, y, vx, vy, dt, mon, top, floor, cw, k):
        """One small physics step of a thrown pet. Returns (x, y, vx, vy, bounced)."""
        hit = False
        if not (y >= floor and vy == 0.0):
            vy += 2600 * k * dt                               # gravity
        x, y = x + vx * dt, y + vy * dt
        if x < mon[0]:
            x, vx, hit = mon[0], -vx * 0.62, True
        elif x > mon[2] - cw:
            x, vx, hit = mon[2] - cw, -vx * 0.62, True
        if y < top:
            y, vy, hit = top, -vy * 0.5, True
        if y >= floor:
            y = floor
            if abs(vy) > 160 * k:
                vy, hit = -vy * 0.55, True
                vx *= 0.8
            else:
                vy = 0.0
                vx *= 0.86 ** (dt * 60)                        # rolling friction, per second not per frame
        return x, y, vx, vy, hit

    def pet_roam(self, dt):
        """Pets wander along the bottom edge while they walk; the desktop walks are theirs already."""
        if self._fling or abs(self.win_xy()[1] - self.pet_floor()[1]) > 3:
            return                                # perched up on the screen, or flying: no walking
        if self._drag or self.col_in or self.panel_in or self.popup_menu or self.e > 0:
            return
        k = self.k
        cw = round(CW * k)
        mon = self.pet_floor()[0]                 # cached 2 s per monitor; follows a drag to another screen
        home = self.pet_home()
        x0 = self.win_xy()[0]
        walking = (self.v_walks.get() and not self.v_lock.get()
                   and self.cur_act in ("walk", "run", "zombie"))
        if walking:                               # a short stroll around its spot, never across the screen
            reach = 70 * k
            lo, hi = max(mon[0], home - reach), min(mon[2] - cw, home + reach)
            x = x0 + self.dir * (28 if self.cur_act == "walk" else 60) * k * dt
            if x < lo:
                x, self.dir = lo, 1
            elif x > hi:
                x, self.dir = hi, -1
        elif abs(x0 - home) > 2:                  # done walking: back to where you left it
            step = 40 * k * dt
            x = x0 + max(-step, min(step, home - x0))
            self.dir = 1 if home > x0 else -1
        else:
            return
        self.move_to(round(x), self.win_xy()[1])

    def pet_home(self):
        """The x where the pet was left (dragged, dropped or sent to a corner), read now and then."""
        now = time.time()
        c = getattr(self, "_home_cache", None)
        if c is None or now - c[0] > 2.0:
            x = cs.load_config().get("pet_x")
            if x is None:
                x = self.win_xy()[0]
            self._home_cache = c = (now, int(x))
        return c[1]

    def set_corner(self, corner):
        """Move to a corner of the monitor Clawdy is on now (not of the whole desktop), and stay
        there: the spot is saved like a drag. A pet takes the corner too, perched at the top."""
        k = self.k
        cw, h = round(CW * k), round(H * k)
        self._fling = None
        cx = self.root.winfo_rootx() + cw // 2
        cy = self.root.winfo_rooty() + h // 2
        if self.pet:
            mon, floor = self.pet_floor(cx)
            top = self.monitor_at(cx, max(mon[1], min(mon[3] - 1, cy)))[1]
            x = mon[0] + round(24 * k) if "l" in corner else mon[2] - cw - round(24 * k)
            y = top if "t" in corner else floor
            cs.update_config(corner=corner, pos=None, pet_x=x, pet_y=y if "t" in corner else None,
                             pet_mon_y=(mon[1] + mon[3]) // 2)
            self._home_cache = None
        else:
            mon = self.monitor_at(cx, cy)                  # (x0, top below the bar, x1, y1)
            x = mon[0] + round(30 * k) if "l" in corner else mon[2] - cw - round(30 * k)
            y = mon[1] + round(30 * k) if "t" in corner else mon[3] - h - round(60 * k)
            cs.update_config(corner=corner, pos=[x, y])
        self.move_to(x, y)
        self._pet_frame = None

    # ------------------------------------------------ updates

    def auto_update(self):
        self.check_updates(False)
        self.root.after(UPDATE_EVERY * 1000, self.auto_update)

    def check_updates(self, manual):
        """Look for a new version in the background and install it when possible."""
        self.log("CHECK updates", "kind=%s" % cu.install_kind())

        def work():
            try:
                info = cu.check()
            except Exception as e:
                cu.log("check failed: %s" % e)
                if manual:
                    self.flash(tr("update.offline"))
                return
            if not info:
                if manual:
                    self.flash(tr("update.latest"))
                return
            self.upd_info = info
            kind = cu.install_kind()
            if kind in ("exe", "app", "source") and (manual or cu.should_auto_apply(info)):
                self.install_update()
            else:
                self.upd_state = "available"
        threading.Thread(target=work, daemon=True).start()

    def install_update(self):
        info = self.upd_info
        if not info:
            return
        if cu.install_kind() in ("manual", "dev"):
            import webbrowser
            webbrowser.open(info["url"])
            return
        self.upd_state = "applying"

        def work():
            try:
                r = cu.apply(info)
            except Exception as e:
                cu.log("failed: %s" % e)
                r = tr("update.failed")
            if r == "restart":
                self.upd_quit = True            # tick() exits; another process reopens us
            elif r is None:
                self.upd_state = "installing"   # the installer will close us
            else:
                self.upd_state = "available"
                self.flash(r)
        threading.Thread(target=work, daemon=True).start()

    def flash(self, msg, secs=5):
        self.upd_msg, self.upd_msg_until = msg, time.time() + secs

    def update_label(self):
        if self.upd_msg and time.time() < self.upd_msg_until:
            return self.upd_msg, DIM
        if self.upd_state == "available" and self.upd_info:
            return tr("update.available", v=self.upd_info["version"]), ORANGE
        if self.upd_state in ("applying", "installing"):
            return tr("update.applying"), ORANGE
        return None

    def costume(self):
        """Which built-in costume Clawdy behaves like right now (tricks, walks, props)."""
        if self.costume_pref == "auto":
            if season() == "christmas":                   # a different Christmas outfit every day
                return character.XMAS[datetime.now().timetuple().tm_yday % len(character.XMAS)]
            return "witch" if season() == "halloween" else "none"
        return character.identity(self.character)

    def character_now(self):
        if self.costume_pref == "auto":
            return character.preset(self.costume(), self.character["color"])
        return self.character

    def move_to(self, x, y):
        """Moves the window and remembers where: the window manager confirms a move a frame or two
        later, and the pet's GTK window must follow the position asked for, not the stale one."""
        x, y = int(round(x)), int(round(y))
        self._xy = (x, y)
        self.root.geometry("+%d+%d" % (x, y))

    def win_xy(self):
        if self.pet and self._xy:                 # the pet only moves when we move it
            return self._xy
        return self.root.winfo_x(), self.root.winfo_y()

    def set_costume(self, value):
        """A preset by name, or "auto" for the seasonal one."""
        if value == "auto":
            self.costume_pref = "auto"
            cs.update_config(costume="auto")
        else:
            self.set_character(character.preset(value, self.character["color"]))
        self.force, self.act_t = "special", 0.0                   # show it off right away

    def set_character(self, ch):
        self.character, self.costume_pref = ch, "custom"
        character.save(ch)
        cs.update_config(costume="custom")
        self._hat = {}
        if self.tray:
            self.tray.refresh()

    def body_colors(self, ch=None):
        """(body, legs, eyes) Tk colors for a character."""
        rgb = character.color_rgb(ch or self.character_now())
        lum = 0.3 * rgb[0] + 0.59 * rgb[1] + 0.11 * rgb[2]
        eyes = DARK if lum > 0.35 else (0.96, 0.94, 0.90)
        return hx(rgb), hx(tuple(c * 0.82 for c in rgb)), hx(eyes)

    def body_palette(self, ch=None):
        """Tk colors per sprite role: body, hi (light), sh (shade), leg, out (outline), eye."""
        rgb = character.color_rgb(ch or self.character_now())
        key = tuple(rgb)
        pal = self._palettes.get(key)
        if pal is None:
            lum = 0.3 * rgb[0] + 0.59 * rgb[1] + 0.11 * rgb[2]
            hi = tuple(min(1.0, c + (1 - c) * 0.28) for c in rgb)
            sh = tuple(c * 0.80 for c in rgb)
            out = tuple(c * 0.34 for c in rgb)
            pal = self._palettes[key] = {"body": hx(rgb), "hi": hx(hi), "sh": hx(sh), "leg": hx(sh),
                                         "out": hx(out), "eye": hx(DARK if lum > 0.35 else (0.96, 0.94, 0.90)),
                                         "glint": hx((1.0, 1.0, 1.0))}
        return pal

    def hat_top(self, ch=None):
        """Sprite y of the highest pixel of what's on Clawdy's head (-27 = bare)."""
        ch = ch or self.character_now()
        key = tuple(ch.get(k) for k in ("head", "face", "body", "skin"))
        if key not in self._hat:
            top = -27
            for path in character.layers(ch, "front"):
                for _, y, _, _, _ in self.skins.runs(path) or []:
                    top = min(top, y)
            self._hat[key] = top
        return self._hat[key]

    def draw_still(self, canvas, cx, cy, scale, ch=None, eye="open", arm_l=0.0, arm_r=0.0, eye_dx=0.0,
                   eye_dy=0.0, step=None, tuck=False, dy=0.0, sx=1.0, sy=1.0, rot=0.0):
        """Clawdy in a given pose, drawn onto another canvas (previews). (cx, cy) is the body center."""
        saved, self.canvas = self.canvas, canvas
        try:
            xf = Xform(cx, cy + (dy + SH / 2 * (1 - sy)) * scale, scale * sx, scale * sy, rot)   # anchored at the feet
            self.draw_costume(xf, None, "back", 0, 0.6, eye, eye_dx, ch)
            self.draw_sprite(xf, arm_l, arm_r, eye, eye_dx, eye_dy, step, tuck, ch)
            self.draw_costume(xf, None, "front", 0, 0.6, eye, eye_dx, ch)
        finally:
            self.canvas = saved

    def open_creator(self):
        from clawdy_creator import Creator
        if self.popup_menu:
            self.popup_menu.close()
        if self.hidden:
            x, y = self.root.winfo_pointerxy()
        else:
            x, y = self.beside(round(400 * self.k), up=120)
        self.popup_menu = Creator(self, x, y)

    def beside(self, width, up=0):
        """Where a window `width` wide opens next to Clawdy: on its left, or on its right when
        there's no room on the left OF THIS MONITOR. It used to check the left edge of the whole
        desktop (x < 4), so with Clawdy at the left edge of a second screen, Settings and the skin
        creator opened on the other screen (packaging/ci/monitors_test.py)."""
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        mon = self.monitor_at(rx + self.card_w() // 2, ry + round(H * self.k) // 2)
        x = rx - width - 8
        if x < mon[0] + 4:
            x = rx + self.card_w() + 8
        return x, max(mon[1] + 4, ry - up)

    def set_scale(self, scale):
        """Resize the widget now and remember it."""
        self.scale = scale
        cfg = cs.load_config()
        cfg["size"] = scale
        try:
            cs.save_config(cfg)
        except OSError:
            pass
        right = self.root.winfo_x() + self.card_w()                 # keep the right edge in place
        self.k = self.base_k * scale
        k = self.k
        cw, pw, h = round(CW * k), round(PW * k), round(H * k)
        self.col_canvas.config(width=cw, height=h)
        self.pcanvas.config(width=pw, height=h)
        if self._anchor:
            self.move_to(right - cw, self.win_xy()[1])
        else:
            self.root.geometry("%dx%d+%d+%d" % (cw, h, right - cw, self.win_xy()[1]))
            self._xy = (right - cw, self.win_xy()[1])
        self.panel.geometry("%dx%d" % (pw, h))
        self.root.update_idletasks()
        if self.pet:
            self.move_to(self.win_xy()[0], self.pet_floor()[1])   # feet back on the floor
        else:
            self.round_corners(self.root, cw, h)
        self.round_corners(self.panel, pw, h)
        self._skey = self._pkey = self._ring_key = self._ppos = None

    def set_alpha(self, a):
        a = round(a, 2)
        if a != self._palpha:
            self._palpha = a
            try:
                self.panel.wm_attributes("-alpha", max(0.0, min(1.0, a)))
            except tk.TclError:
                pass

    def monitor_at(self, x, y):
        """(x0, top, x1, y1) of the monitor under a point, top below the system bar if any. The
        last answer is reused while the point stays on that monitor: xrandr is a process."""
        now = time.time()
        c = self._mon_cache
        if c and now - c[0] < 30 and c[1][0] <= x < c[1][2] and c[1][1] <= y < c[1][3]:
            return c[2]
        from clawdy_walk import _monitor_windows, _monitor_linux, _monitor_mac
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        try:
            if cs.WIN:
                rect, top = _monitor_windows(x, y)[0], None
            elif cs.MAC:
                rect, top = _monitor_mac(x, y, sw, sh)
            else:
                rect, top = _monitor_linux(x, y, sw, sh)
        except Exception:
            rect, top = (0, 0, sw, sh), None
        usable = (rect[0], top if top is not None else rect[1], rect[2], rect[3])
        self._mon_cache = (now, tuple(rect), usable)
        return usable

    def pick_side(self):
        """Open the panel towards the free side of the monitor Clawdy is on; if it wouldn't fit
        there, the other side."""
        k = self.k
        rx, ry = self.root.winfo_x(), self.root.winfo_y()
        cw, pw, h, gap = round(CW * k), round(PW * k), round(H * k), round(6 * k)
        mon = self.monitor_at(rx + cw // 2, ry + h // 2)
        left = rx + cw / 2 > (mon[0] + mon[2]) / 2
        if left and rx - pw - gap < mon[0] and rx + cw + gap + pw <= mon[2]:
            left = False
        elif not left and rx + cw + gap + pw > mon[2] and rx - pw - gap >= mon[0]:
            left = True
        self.panel_left = left

    def place_panel(self):
        """Slide the panel out from behind the column towards the free side, kept inside the
        monitor even when Clawdy itself hangs off an edge."""
        k = self.k
        if self.e <= 0.0:
            if self.panel_out:
                self.panel_out = False
                self.set_alpha(0.0)
                self.panel.geometry("+%d+%d" % (-10000, -10000))
                self._ppos = None
            return
        rx, ry = self.root.winfo_x(), self.root.winfo_y()
        cw, pw, h, gap = round(CW * k), round(PW * k), round(H * k), round(6 * k)
        if self.panel_left:
            start, end = rx + cw - pw, rx - pw - gap
        else:
            start, end = rx, rx + cw + gap
        x = round(lerp(start, end, ease(self.e)))
        mon = self.monitor_at(rx + cw // 2, ry + h // 2)
        if mon[3] - mon[1] >= h:
            ry = max(mon[1], min(mon[3] - h, ry))
        if not self.panel_out:
            self.panel_out = True
            self.panel.lift()
            self.root.lift()                 # column always above the panel
            if self.popup_menu:              # and the menu above everything
                self.popup_menu.win.lift()
        if (x, ry) != self._ppos:
            self._ppos = (x, ry)
            self.panel.geometry("+%d+%d" % (x, ry))
        self.set_alpha(clamp(self.e * 1.5))

    def plus_at(self):
        return PLUS[0], PLUS[1], PLUS_R

    def on_plus(self, mx, my):
        x, y, r = self.plus_at()
        return math.hypot(mx - x, my - y) < r + 3

    def on_pin(self, mx, my):
        return math.hypot(mx - PIN[0], my - PIN[1]) < PIN_R + 3

    def toggle_lock(self, flip=True):
        """Pin Clawdy in place: dragging no longer moves it (clicks still work)."""
        if flip:
            self.v_lock.set(not self.v_lock.get())
        cs.update_config(locked=self.v_lock.get())
        self.pin_click = time.time()
        self.note_until, self.note_color = time.time() + 1.6, ORANGE
        self.note_text = tr("pin.on" if self.v_lock.get() else "pin.off")

    def press(self, ev):
        if self.popup_menu:
            self.popup_menu.close()
        if self.pet and self._fling:             # caught in the air: it stops right there, in your hand
            self._fling = None
            self.force = None
            self.press_panel(ev)
            self.held = True
            self._press = None                   # a catch, not a click: no menu on release
            self.note_until, self.note_text, self.note_color = time.time() + 1.0, tr("drag.caught"), ORANGE
            return
        if ev.y / self.k > INFO_Y - 7 and self.upd_state == "available":
            self._drag = False
            self.install_update()
            return
        if ev.y / self.k > INFO_Y - 9 and self.no_usage() and not self.setup_phase:
            self._drag = False
            if self.st.need in ("codex", "agy"):
                import webbrowser
                webbrowser.open(cs.CODEX_WEB if self.st.need == "codex" else agy.WEB)
            else:
                self.setup_claude_code()
            return
        if self.on_plus(ev.x / self.k, ev.y / self.k) and not self.pet:
            self._drag = False
            self.new_chat()
            return
        if self.on_pin(ev.x / self.k, ev.y / self.k) and not self.pet:
            self._drag = False
            self._press = None
            self.toggle_lock()
            return
        self.press_panel(ev)

    def press_panel(self, ev):
        if self.popup_menu:
            self.popup_menu.close()
        self._press = (ev.x_root, ev.y_root, time.time())
        self._drag = not self.v_lock.get()       # pinned: clicks work, dragging doesn't move it
        self._dx, self._dy = ev.x_root - self.win_xy()[0], ev.y_root - self.win_xy()[1]

    def toggle_pin(self):
        self.pinned = self.v_pin.get()
        cfg = cs.load_config()
        cfg["expanded"] = self.pinned
        try:
            cs.save_config(cfg)
        except OSError:
            pass

    def update_view(self):
        """Expand on hover, collapse when the mouse leaves."""
        now = time.time()
        dt = min(now - self._hover_last, 0.1)
        self._hover_last = now
        # Moving from the column to the panel crosses a gap: leaving for less
        # than 0.15 s doesn't count.
        inside = self.col_in or self.panel_in or now - self.left_at < 0.15
        if not (self.col_in or now - self.left_at < 0.15):
            self.mouse = None
        # Hovering the + while compact doesn't expand, so the button doesn't run away.
        over_plus = self.e < 0.5 and self.mouse is not None and not self.pet and (self.on_plus(*self.mouse)
                                                                                  or self.on_pin(*self.mouse))
        carried = self.held or now - self._dropped < 0.5     # being moved: the panel stays away
        hot = inside and not over_plus and not carried
        if hot:
            self.out_since, self.in_since = None, self.in_since or now
        else:
            self.in_since, self.out_since = None, self.out_since or now

        if carried:
            target = 0
        elif self.pinned or (inside and self.e >= 0.5):
            target = 1
        elif hot and now - self.in_since >= OPEN_AFTER:
            target = 1
        elif not inside and self.target == 1 and now - self.out_since < CLOSE_AFTER:
            target = 1
        else:
            target = 0
        if target == 1 and self.target == 0 and self.e == 0.0:
            self.pick_side()
        if target != self.target:
            self.log("DECIDE", "open" if target else "close", "inside=%s e=%.2f" % (inside, self.e))
        self.target = target
        step = dt * SPEED
        self.e = clamp(self.e + step) if target else clamp(self.e - step)
        self.place_panel()

    def chat_key(self, kind):
        """Which "new chat" label applies: Codex, the Claude app or claude.ai."""
        if source() == "codex":
            return kind + ".chat_codex" if kind == "menu" else "chat.codex"
        if source() == "agy":
            return kind + ".chat_agy" if kind == "menu" else "chat.agy"
        if kind == "menu":
            return "menu.chat_app" if self.has_app else "menu.chat_web"
        return "chat.app" if self.has_app else "chat.web"

    def new_chat(self):
        self.plus_click = time.time()
        if source() == "codex":
            cs.open_new_codex_chat()
        elif source() == "agy":
            agy.open_new_chat()
        else:
            cs.open_new_chat(self.has_app)
        self.force, self.act_t = "wave", 0.0                 # Clawdy waves
        for i in range(4):
            self.spawn("heart", SCENE_W / 2 + (i - 1.5) * 16, 40, (i - 1.5) * 10, -45, 1.4)

    def release(self, ev):
        self._drag = False
        if self.held:
            self.held = False
            self._dropped = time.time()
            if self.pet:                         # put down: it stays there; thrown: it flies and bounces
                vx, vy = self._vel
                if math.hypot(vx, vy) > 700:
                    self._fling = [float(self.win_xy()[0]), float(self.win_xy()[1]),
                                   max(-3200.0, min(3200.0, vx)), max(-3200.0, min(3200.0, vy)), time.time()]
                else:
                    x, y = self.pet_clamp(*self.win_xy())
                    floor = self.pet_floor(x + round(CW * self.k) / 2)[1]
                    if floor - y < 90 * self.k:          # put down near the floor: it lands on it
                        self._fling = [float(x), float(y), 0.0, 0.0, time.time()]
                    else:                                # up on the screen: it stays perched there
                        self.move_to(x, y)
                        mon = self.pet_floor(x + round(CW * self.k) / 2)[0]
                        cs.update_config(pet_x=x, pet_y=y, pet_mon_y=(mon[1] + mon[3]) // 2)
                        self._home_cache = None
            else:
                # remembered across restarts: where the drag put it (_xy), not winfo_x/y, which the
                # window manager confirms a frame or two later (the last bit of the drag was lost)
                x, y = self._xy or (self.root.winfo_x(), self.root.winfo_y())
                cs.update_config(pos=[x, y])
            now = time.time()
            shaken = len([t for t in self._shakes if now - t < 1.2]) >= 4
            if shaken or math.hypot(*self._vel) > 2500:
                self.dizzy_until = now + 2.4     # shaken or thrown: dizzy
                self.note_until, self.note_text, self.note_color = self.dizzy_until, tr("drag.dizzy"), ORANGE
            else:
                self.land_until = now + 0.6      # put down: a little bounce
            self._vel, self._last_drag, self._shakes, self._shake_dir = (0.0, 0.0), None, [], 0
        p, self._press = getattr(self, "_press", None), None
        if p and abs(ev.x_root - p[0]) + abs(ev.y_root - p[1]) < 5 and time.time() - p[2] < 0.5:
            self.sessions_menu(ev.x_root, ev.y_root)     # a click, not a drag

    def sessions_menu(self, x, y):
        """Click on Clawdy: open chats, recent chats and new chats, as one tree."""
        if self.popup_menu:
            self.popup_menu.close()
        now = time.time()
        src = source()
        codex_mode, agy_mode = src == "codex", src == "agy"
        if codex_mode:
            opened = [dict(s, id=s["sid"], project=os.path.basename(os.path.normpath(s["cwd"])) if s.get("cwd") else "Codex",
                           pid=None) for s in codex.sessions(now).values() if s.get("sid")]
            opened.sort(key=lambda s: -s["ts"])
            recent = codex.recent(exclude={s["id"] for s in opened}, limit=5)
        elif agy_mode:
            opened = [dict(s, id=s["id"][4:]) for s in sessions.open_sessions(now) if s["id"].startswith("agy-")]
            recent = agy.recent(exclude={s["id"] for s in opened}, limit=5)
        else:
            opened = [s for s in sessions.open_sessions(now) if not s["id"].startswith("agy-")]
            recent = sessions.recent_sessions(exclude={s["id"] for s in opened}, limit=5)
        projects = sessions.recent_projects(recent, opened)

        def age(ts):
            s = max(0, now - ts)
            if s < 60:
                return "%ds" % s
            if s < 3600:
                return "%dm" % (s // 60)
            if s < 86400:
                return "%dh" % (s // 3600)
            return tr("sessions.yesterday") if s < 172800 else "%dd" % (s // 86400)

        def short(text, n):
            return text if len(text) <= n else text[:n - 1] + "…"

        def focus(s):
            if codex_mode:                   # no window to raise: reopen the thread in a terminal
                sessions.resume_codex(s)
            else:
                got = cs.focus_session(s)
                if got == "notice" and cs.on_gnome_wayland() and not cs.gnome_focus_installed():
                    self.flash(tr("focus.installing"), 6)      # Clawdy's own 30-line extension; gone with --uninstall
                    self.root.update_idletasks()
                    how = cs.install_gnome_focus()
                    if how == "live":
                        got = cs.focus_session(s)
                    else:
                        self.flash(tr("focus.relogin") if how == "relogin" else how, 8)
                        return
                if got == "notice":
                    self.flash(tr("sessions.notice"), 5)
                elif not got:
                    if agy_mode:
                        agy.resume(s)
                    else:
                        self.flash(tr("sessions.cant_focus"), 4)

        resume = sessions.resume_codex if codex_mode else (agy.resume if agy_mode else sessions.resume)
        new_in = sessions.new_codex_in if codex_mode else (agy.new_chat_in if agy_mode else sessions.new_chat_in)
        items = [("title", "Codex" if codex_mode else ("Antigravity" if agy_mode else tr("sessions.title")), "")]
        if opened:
            items.append(("section", tr("sessions.open")))
            for s in opened[:5]:
                detail, urgent = self.session_detail(s, now, age)
                items.append(("action", short(s["project"], 16), lambda s=s: focus(s), None,
                              detail, ORANGE if urgent else None,
                              ORANGE if urgent else (0.45, 0.78, 0.45)))
        if recent:
            items.append(("section", tr("sessions.recent")))
            for s in recent:
                items.append(("action", short(s["title"], 25), lambda s=s: resume(s), None,
                              "%s · %s" % (short(s["project"], 12), age(s["ts"])), None, None))
        if projects:
            items.append(("pills", tr("sessions.new"),
                          [(p, "+ " + short(os.path.basename(p) or p, 10)) for p in projects],
                          lambda: None, new_in, 3, "close"))
        if len(items) == 1:
            items.append(("note", tr("sessions.none")))
        self.popup_menu = PopupMenu(self, x, y, items=items, width=300)

    def watch_context(self, now):
        """A session whose context is nearly full gets one warning (it will compact soon)."""
        if now - getattr(self, "_ctx_at", 0) < 15:
            return
        self._ctx_at = now
        warned = getattr(self, "_ctx_warned", None)
        if warned is None:
            warned = self._ctx_warned = {}
        for s in sessions.open_sessions(now):
            ctx = s.get("ctx")
            if ctx is None:
                continue
            if ctx >= 85 and not warned.get(s["id"]):
                warned[s["id"]] = True
                what = str(s.get("project") or "")
                what = what[:14] + ("…" if len(what) > 14 else "")
                self.flash(tr("sessions.ctx_high", p=round(ctx), what=what), 8)
                for _ in range(3):
                    self.spawn("drop", SCENE_W / 2 + random.uniform(-16, 16), 70, random.uniform(-10, 10), -20, 1.0)
            elif ctx < 60:
                warned.pop(s["id"], None)

    def session_detail(self, s, now, age):
        """What an open session is up to, in a few words: (text, needs you?)."""
        working = s["started"] and s["started"] > max(s["done"], 0)
        if s["state"] == "notification" and s.get("ask_kind") == "permission" and s["ask"] >= s["started"]:
            what = s.get("ask_text")
            if what:
                return tr("sessions.permission_for", what=what[:26] + ("…" if len(what) > 26 else ""), t=age(s["ask"])), True
            return tr("sessions.permission", t=age(s["ask"])), True
        if s["state"] == "notification" and s.get("ask_kind") == "waiting" and s["ask"] >= s["started"]:
            return tr("sessions.question", t=age(s["ask"])), True
        if s["state"] == "error":
            return label("error", short=True), True
        ctx = " · " + tr("sessions.ctx", p=round(s["ctx"])) if (s.get("ctx") or 0) >= 1 else ""
        if working and s["state"] in PRIO and s["state"] not in ("happy", "notification"):
            return tr("sessions.working", what=label(s["state"], short=True), t=age(s["started"])) + ctx, False
        if s["done"]:
            return tr("sessions.done_ago", t=age(s["done"])) + ctx, False
        return tr("sessions.idle") + ctx, False

    def log(self, *parts):
        if self.dbg:
            self.dbg.write("%.3f %s\n" % (time.time() % 1000, " ".join(str(p) for p in parts)))

    def crash(self, e):
        """An exception while drawing a frame: write it to clawdy.log (once per kind) and show a
        note, so a bug shows as a message instead of a frozen dark card."""
        import traceback
        key = (type(e).__name__, str(e)[:80])
        if key in self._crashes:
            return
        self._crashes.add(key)
        try:
            with open(os.path.join(os.path.dirname(cs.USAGE_CACHE), "clawdy.log"), "a", encoding="utf-8") as f:
                f.write("%s Clawdy %s\n%s\n" % (datetime.now().isoformat(timespec="seconds"), VERSION,
                                               traceback.format_exc()))
        except OSError:
            pass
        try:
            self.flash("%s: %s" % (type(e).__name__, str(e)[:40]), 30)
        except Exception:
            pass

    def on_motion(self, ev):
        if not self.col_in:
            self.log("ENTER column", ev.x, ev.y, "e=%.2f" % self.e)
        self.col_in = True
        self.mouse = (ev.x / self.k, ev.y / self.k)

    def on_leave(self, ev):
        self.log("LEAVE column", "e=%.2f" % self.e)
        self.col_in = False
        self.left_at = time.time()

    def on_panel_enter(self, ev):
        if not self.panel_in:
            self.log("ENTER panel", "e=%.2f" % self.e)
        self.panel_in = True

    def on_panel_leave(self, ev):
        self.log("LEAVE panel", "e=%.2f" % self.e)
        self.panel_in = False
        self.left_at = time.time()

    def drag(self, ev):
        if not self._drag:
            return
        nx, ny = ev.x_root - self._dx, ev.y_root - self._dy
        if self.pet:                              # a pet can't be pushed through the floor or off the sides
            nx, ny = self.pet_clamp(nx, ny)
        self.move_to(nx, ny)
        now = time.time()
        p = getattr(self, "_press", None)
        if p and not self.held and abs(ev.x_root - p[0]) + abs(ev.y_root - p[1]) >= 6:
            self.held = True                 # picked up
            self._fling = None
        if self.held:
            self.note_until, self.note_text, self.note_color = now + 0.4, tr("drag.held"), ORANGE
        last = self._last_drag
        self._last_drag = (ev.x_root, ev.y_root, now)
        if last and now > last[2]:
            dt = max(now - last[2], 0.008)
            vx, vy = (ev.x_root - last[0]) / dt, (ev.y_root - last[1]) / dt
            ox, oy = self._vel
            self._vel = (ox * 0.6 + vx * 0.4, oy * 0.6 + vy * 0.4)
            d = 1 if vy > 250 else (-1 if vy < -250 else 0)
            if d and d != self._shake_dir:   # a change of direction: one shake
                self._shake_dir = d
                self._shakes = [t for t in self._shakes if now - t < 1.2] + [now]

    def popup(self, ev):
        if self.popup_menu:
            self.popup_menu.close()
        self.popup_menu = PopupMenu(self, ev.x_root, ev.y_root)

    def settings_items(self):
        w = self
        return [
            ("title", tr("menu.settings").rstrip("…."), "v" + VERSION),
            ("toggle", tr("menu.hooks"), w.v_hooks, w.toggle_hooks),
            ("toggle", tr("menu.autostart"), w.v_start, w.toggle_start),
            ("toggle", tr("menu.pin"), w.v_pin, w.toggle_pin),
            ("toggle", tr("menu.lock"), w.v_lock, lambda: w.toggle_lock(flip=False)),
            ("toggle", tr("menu.pet"), w.v_pet, w.toggle_pet),
            ("toggle", tr("menu.walks"), w.v_walks, w.toggle_walks),
            ("toggle", tr("menu.alerts"), w.v_alerts, w.toggle_alerts),
            ("toggle", tr("menu.tasks"), w.v_tasks, w.toggle_tasks),
            ("toggle", tr("menu.sounds"), w.v_sounds, w.toggle_sounds),
            ("sep",),
            ("pills", tr("menu.source"), [("auto", tr("costume.auto")), ("claude", "Claude"), ("codex", "Codex"), ("agy", "Gemini")],
             lambda: cs.load_config().get("source", "auto"), w.set_source, 4),
            ("pills", tr("menu.done_after"), list(DONE_AFTER), lambda: w.done_after, w.set_done_after, 4),
            ("pills", tr("menu.corner"), [("tl", "↖"), ("tr", "↗"), ("bl", "↙"), ("br", "↘")],
             lambda: cs.load_config().get("corner", "tr"), w.set_corner, 4),
            ("pills", tr("menu.size"), [(v, tr(l)) for v, l in SIZES], lambda: w.scale, w.set_scale, 3),
            ("action", tr("menu.skin"), lambda: w.root.after(50, w.open_creator)),
            ("action", tr("menu.codexpet"), w.install_codex_pet),
        ]

    def share_figure(self):
        """The Clawdy you're wearing, flattened for the share card: {(x, y): (r, g, b)} on the
        parts' grid (64×64 if any part or skin is HD, else 32×32). Back layers, then the body
        (same sprite and tones as on screen), then the costume and skin on top. It used to be the
        old blocky body in plain orange, whatever you had on."""
        pal = self.body_palette()
        colors = {"X": pal["body"], "A": pal["body"], "L": pal["leg"], "E": pal["eye"], "H": pal["hi"],
                  "S": pal["sh"], "x": pal["out"], "a": pal["out"], "l": pal["out"]}
        ch = self.character_now()
        back, front = character.layers(ch, "back"), character.layers(ch, "front")
        natives = []
        for path in back + front:
            try:
                natives.append((path in back, *self.skins.native(path)))
            except Exception:
                pass                                   # a part that can't be read: leave it out
        f = max([n[1] for n in natives] + [1])
        rgb = lambda col: tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
        out = {}

        def put(layer_f, pix):
            k = f // layer_f                            # a 32×32 part on an HD card: each pixel 2×2
            for (x, y), col in pix.items():
                for dy in range(k):
                    for dx in range(k):
                        out[(x * k + dx, y * k + dy)] = rgb(col)
        for is_back, lf, pix in natives:
            if is_back:
                put(lf, pix)
        put(1, {(2 + c, 12 + r): colors[ch_] for r, row in enumerate(SPRITE) for c, ch_ in enumerate(row) if ch_ in colors})
        for is_back, lf, pix in natives:
            if not is_back:
                put(lf, pix)
        return out

    def design_costumes(self):
        """Export a body reference and the current look as PNGs and open the folder to draw over them."""
        try:
            pal = self.body_palette()
            colors = {"X": pal["body"], "A": pal["body"], "L": pal["leg"], "E": pal["eye"], "H": pal["hi"],
                      "S": pal["sh"], "x": pal["out"], "a": pal["out"], "l": pal["out"]}
            ch = self.character_now()
            paths = character.layers(ch, "back") + character.layers(ch, "front")
            folder = clawdy_skins.export_templates(self, tk, SPRITE, colors, paths, self.skins)
            clawdy_share.show(folder)
        except Exception as e:
            self.log("design", e)
            self.flash(tr("share.failed"), 4)

    def install_codex_pet(self):
        """Copy the bundled Clawdy pet into Codex's pets folder (Codex app and CLI load it with /pet)."""
        import shutil
        if not os.path.isdir(codex.HOME):
            self.flash(tr("codexpet.none"), 5)
            return
        src = cs.resource("assets", "codex-pet")
        try:
            for name in os.listdir(src):
                shutil.copytree(os.path.join(src, name), os.path.join(codex.HOME, "pets", name), dirs_exist_ok=True)
        except Exception as e:
            self.log("codex pet", e)
            self.flash(tr("share.failed"), 4)
            return
        self.flash(tr("codexpet.done"), 10)

    def open_settings(self):
        """The settings window: next to Clawdy, or at the pointer when Clawdy is hidden."""
        if self.popup_menu:
            self.popup_menu.close()
        if self.hidden:
            x, y = self.root.winfo_pointerxy()
        else:
            x, y = self.beside(round(PopupMenu.MW * self.k))
        self.popup_menu = PopupMenu(self, x, y, items=self.settings_items())

    def toggle_hooks(self):
        err = cs.set_hooks(self.v_hooks.get())
        if err:
            self.v_hooks.set(cs.hooks_installed())
            self.st.error = err[:60]

    def toggle_start(self):
        try:
            cs.set_autostart(self.v_start.get())
        except Exception:
            self.v_start.set(cs.autostart_enabled())

    def refresh(self):
        """Fetch now (menu, or something worth checking right away)."""
        if self.demo or self._fetching:
            return
        self._fetching = True

        gen = self._gen

        def work():
            try:
                outcome = fetch(self.st)
                if gen != self._gen:            # the source changed meanwhile: drop this result
                    self.st.data, self.st.updated, self.st.error = None, 0.0, None
                    self._next_fetch = 0.0
                    return
                self._after_fetch(outcome)
            finally:
                self._fetching = False
        threading.Thread(target=work, daemon=True).start()

    def _after_fetch(self, outcome):
        now = time.time()
        if outcome == "ok" and self.st.data:
            self.queue_alerts()
            self._fresh = True                  # the Tk thread records it (see after_data)
        if not self.ready and self.st.data and not self.st.error and self.st.fresh():
            self.start_intro()
        elif not self.ready and (self.st.data or self.st.need or self._backoff >= 2
                                 or outcome != "offline"):
            # no fresh numbers yet (Claude Code's session expired overnight, no network right after
            # boot, rate limited…): still come out, with the last numbers or empty rings and the
            # note, instead of pulsing dots until Claude Code is opened. "skip" too: started again
            # while still rate limited, with nothing cached, it pulsed "loading" for up to 5 minutes
            self.start_intro()
        if outcome == "offline":                # e.g. right after boot: retry soon, then back off
            self._backoff = min(self._backoff + 1, 6)
            self._next_fetch = now + min(5 * 2 ** (self._backoff - 1), POLL)
            return
        self._backoff = 0
        if outcome in ("expired", "auth"):      # wait for Claude Code to renew the session
            self._next_fetch = now + 60
        elif outcome == "rate":
            self._next_fetch = self.st.retry_at
        elif outcome == "skip":                 # still fresh, or still rate limited
            self._next_fetch = max(self.st.retry_at, self.st.updated + POLL)
        else:
            self._next_fetch = now + (20 if source() in ("codex", "agy") else POLL)   # local files: cheap

    def setup_claude_code(self, ask=True):
        """Install Claude Code if needed and sign in, without any terminal: the only
        thing the user does is approve in the browser."""
        from tkinter import messagebox
        if self.setup_phase:
            return
        login_only = cs.claude_code_path() is not None
        if ask and not messagebox.askyesno(tr("need.ask_title"),
                                           tr("need.ask_login" if login_only else "need.ask"), parent=self.root):
            return
        self.setup_phase = "browser" if login_only else "installing"

        def work():
            path = cs.claude_code_path() or cs.install_claude_code()
            if not path:                        # last resort: the visible terminal
                self.setup_phase = None
                cs.connect_claude_code()
                self.flash(tr("need.opened"), 60)
                return
            self.setup_phase = "browser"
            proc = cs.start_claude_login(path)
            try:                                # finishes by itself once the user approves
                proc and proc.wait(timeout=600)
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass
            self.setup_phase = None
            self._stamp = None                  # make sync() look at the new session right away
            self._next_fetch = 0.0
        threading.Thread(target=work, daemon=True).start()

    def no_usage(self):
        """No Claude Code session to read usage from: Clawdy works, the rings stay empty."""
        return self.st.need in ("install", "login", "codex", "agy")

    def start_intro(self):
        if self.pet:                                  # no rings to fill: just appear
            self.ready, self.intro_t0, self.fill_t0, self.ball = True, None, None, None
            return
        self.ready, self.intro_t0, self.fill_t0, self.ball = True, time.time(), None, None

    def fill(self):
        """0 → 1 while the rings fill up after the ball lands."""
        if not self.ready:
            return 0.0
        if self.intro_t0 is None:
            return 1.0
        if self.fill_t0 is None:
            return 0.0
        return ease(clamp((time.time() - self.fill_t0) / INTRO_FILL))

    def maybe_walk(self, force=False):
        now = time.time()
        if self.pet:                             # a pet is already out and about
            return
        if self.walk or (not force and (now < self.next_trip or not self.v_walks.get())):
            return
        if not force and not self.using_claude(now):
            self.next_trip = now + 60          # only while you're using Claude
            return
        busy = (self.work in ("notification", "error") or self.hidden or self.e > 0 or self._drag
                or not (self.ready or self.no_usage()) or self.intro_t0 is not None or self.popup_menu)
        if not force:
            busy = busy or self.col_in or self.panel_in
        if busy:
            self.next_trip = now + 60
            return
        try:
            self.walk = Walk(self)
            self.away = True
        except Exception:
            self.walk = None
        self.next_trip = now + random.uniform(*TRIP_EVERY)

    def using_claude(self, now):
        if now - self._last_work < IN_USE_FOR:
            return True
        if now - getattr(self, "_running_at", 0) > 30:
            self._running_at = now
            self._running = cs.claude_running()
        return self._running

    def end_walk(self, home=True):
        if self.walk:
            self.walk.close()
        self.walk, self.away = None, False
        if home:                               # back in the porthole with a little hop
            self.force, self.act_t = "jump", 0.0
            for i in range(7):
                a = math.pi + i * math.pi / 6
                self.spawn("spark", SCENE_W / 2, 108, math.cos(a) * 60, math.sin(a) * 50, 0.7)

    def queue_alerts(self):
        """Note limits that just crossed 80 % / 95 %, once per reset window."""
        if not self.v_alerts.get():
            return
        cfg = cs.load_config()
        seen = cfg.get("alerted") or []
        new = []
        for name, p, reset in bars(self.st.data):
            for level in ALERT_AT:
                key = "%s|%s|%d" % (name, reset or "", level)
                if p >= level and key not in seen:
                    seen.append(key)
                    if level == max(l for l in ALERT_AT if p >= l):   # only the highest one now
                        new.append((name, p, reset))
        if new:
            cs.update_config(alerted=seen[-60:])
            self._alerts.extend(new)
        elif len(seen) != len(cfg.get("alerted") or []):
            cs.update_config(alerted=seen[-60:])

    def show_alerts(self):
        while self._alerts:
            name, p, reset = self._alerts.pop(0)
            who = source_name((self.st.data or {}).get("source"))
            body = tr("alert.body", who=who, t=until(reset)) if reset else tr("alert.body_nr", who=who)
            cs.notify(tr("alert.title", name=name, p=round(p)), body, self.tray)
            if self.v_sounds.get():
                cs.play_sound("alert")
            self.force, self.act_t = "alarm", 0.0
            self.alarm_until = time.time() + 4.0
            self.alarm_text = tr("alert.short", name=short_name(name), p=round(p))

    # ------------------------------------------------ pace and renewals

    def load_history(self):
        try:
            return [(t, {n: tuple(v) for n, v in row.items()})
                    for t, row in json.load(open(os.path.join(cs.cache_dir(), "history.json")))]
        except Exception:
            return []

    def after_data(self):
        """New usage: remember it for the pace, warn if a limit is filling too fast,
        and watch the full ones so their reset can be announced."""
        now = time.time()
        rows = bars(self.st.data)
        self.hist = [h for h in self.hist if now - h[0] < 6 * 3600]
        if not self.hist or now - self.hist[-1][0] > 60:
            self.hist.append((now, {n: (p, r) for n, p, r in rows}))
            try:
                cs.write_json(os.path.join(cs.cache_dir(), "history.json"), self.hist)
            except OSError:
                pass
        self._pace = {}
        for name, p, reset in rows:
            if p >= RENEW_FROM and reset:
                self._renew[name] = (p, reset)
            eta = pace(self.hist, name, p, reset, now) if reset else None
            if eta:
                self._pace[name] = eta + now    # when it would be full
            if not (reset and self.v_alerts.get()) or p >= ALERT_AT[-1]:
                continue
            left = secs_until(reset)
            if eta and left and eta < left and eta <= PACE_ALERT:
                seen = cs.load_config().get("paced") or []
                key = "%s|%s" % (name, reset)
                if key not in seen:
                    cs.update_config(paced=(seen + [key])[-30:])
                    self.announce(tr("pace.alert_title", name=name),
                                  tr("pace.alert_body", t=duration(eta), r=until(reset)),
                                  "alert", tr("pace.short", t=duration(eta)), (0.95, 0.40, 0.35))

    def check_renewals(self):
        """A limit that was getting full just reset: say you can carry on."""
        for name, (p, reset) in list(self._renew.items()):
            left = secs_until(reset)
            if left is not None and left <= 0:
                del self._renew[name]
                if self.v_alerts.get() and -left < 3600:      # not hours late (e.g. after a long sleep)
                    who = source_name((self.st.data or {}).get("source"))
                    self.announce(tr("renew.title", name=name), tr("renew.body", p=round(p), who=who),
                                  "done", tr("renew.short"), (0.45, 0.78, 0.45))
                    self.force, self.act_t = "dance", 0.0

    def toggle_alerts(self):
        cs.update_config(alerts=self.v_alerts.get())

    def share(self):
        """Save a picture of Clawdy with your usage (in Pictures) and open it."""
        rows = bars(self.st.data) if self.st.data else []
        if not rows:
            self.flash(tr("share.no_data"))
            return
        rows = [(n, p, bar_color(p), tr("time.resets_in", t=until(r)) if r else "") for n, p, r in rows]
        try:
            figure = self.share_figure()       # here: Tk images can only be read on this thread
        except Exception as e:
            self.log("share", e)
            figure = None

        def work():
            try:
                title = tr({"codex": "share.title_codex", "agy": "share.title_agy"}.get((self.st.data or {}).get("source"), "share.title"))
                body = tuple(round(v * 255) for v in character.color_rgb(self.character_now()))
                path = clawdy_share.save_card(clawdy_share.make_card(rows, title, tr("share.footer", link=clawdy_share.LINK),
                                                                     body=body, figure=figure))
            except Exception as e:
                self.root.after(0, lambda: self.flash(tr("share.failed", e=str(e)[:40])))
                return

            def done():
                clawdy_share.show(path)
                self.flash(tr("share.saved"), 8)
            self.root.after(0, done)
        threading.Thread(target=work, daemon=True).start()

    def toggle_tasks(self):
        cs.update_config(tasks=self.v_tasks.get())

    def set_source(self, value):
        """Claude or Codex: forget the other one's numbers and read again now."""
        cs.update_config(source=value)
        self._gen += 1                          # results of a fetch already running are discarded
        self.st.data, self.st.updated, self.st.retry_at, self.st.error = None, 0.0, 0.0, None
        self.hist, self._renew, self._pace = [], {}, {}
        self._next_fetch = 0.0
        self.refresh()

    def set_done_after(self, secs):
        self.done_after = secs
        cs.update_config(done_after=secs)

    def check_tasks(self):
        """Announce tasks that finished and Claude waiting for you, once each,
        from the marks the hook leaves in each session's state file."""
        found = {}
        try:
            names = os.listdir(SESSIONS)
        except OSError:
            names = []
        for name in names:
            if name.endswith(".json"):
                try:
                    found[name[:-5]] = json.load(open(os.path.join(SESSIONS, name)))
                except Exception:
                    pass
        found.update(codex.sessions())
        first, prev = self._marks is None, self._marks or {}
        self._marks = {sid: (s.get("done", 0), s.get("ask", 0)) for sid, s in found.items()}
        if first or self.demo or not self.v_tasks.get():
            return                              # at start-up, only remember what was already there
        now = time.time()
        for sid, s in found.items():
            # a session we weren't tracking (new, or idle long enough to be dropped): only
            # marks from the last half minute count, not what happened before we looked
            done0, ask0 = prev.get(sid, (now - 30, now - 30))
            who = "Codex" if sid.startswith("codex-") else ("Gemini" if sid.startswith("agy-") else "Claude")
            where = os.path.basename(os.path.normpath(s["cwd"])) if s.get("cwd") else who
            ask, done = s.get("ask", 0), s.get("done", 0)
            # only a permission prompt stops a task halfway; "waiting for your reply"
            # comes after it already finished, which the "done" notice covers
            if (ask > ask0 and ask > done and s.get("ask_kind") == "permission"
                    and ask - self._asked.get(sid, 0) > ASK_GAP):
                self._asked[sid] = ask
                self.announce(tr("task.ask_title", who=who), tr("task.permission", where=where), "ask",
                              tr("task.ask_short"), ORANGE)
            elif done > done0 and done > self._told.get(sid, 0) and s.get("took", 0) >= self.done_after:
                self._told[sid] = done
                self.announce(tr("task.done_title", who=who), tr("task.done_body", where=where, t=duration(s["took"])),
                              "done", tr("task.done_short"), (0.45, 0.78, 0.45))

    def announce(self, title, body, sound, short, color):
        cs.notify(title, body, self.tray)
        if self.v_sounds.get():
            cs.play_sound(sound)
        self.note_until, self.note_text, self.note_color = time.time() + 6.0, short, color

    def toggle_sounds(self):
        cs.update_config(sounds=self.v_sounds.get())
        if self.v_sounds.get():
            cs.play_sound("alert")               # a preview

    def toggle_walks(self):
        cs.update_config(walks=self.v_walks.get())
        if not self.v_walks.get() and self.walk:
            self.end_walk()

    def sync(self):
        """Runs every 2 s without touching the network unless a request is due."""
        self.maybe_walk()
        self.check_tasks()
        if self._fresh:
            self._fresh = False
            self.after_data()
        self.check_renewals()
        if self._alerts and not self.hidden:
            self.show_alerts()
        if self.demo and not self.ready and time.time() - self.t0 > 1.5:
            self.start_intro()
        if not self.demo:
            now = time.time()
            if now - self._last_sync > 30:       # woke up from suspend
                self._next_fetch = 0.0
                self.st.updated = 0.0
            self._last_sync = now
            stamp = cs.session_stamp()
            if stamp != self._stamp:            # Claude Code renewed its session
                self._stamp = stamp
                if self.st.error:
                    self._next_fetch, self.st.retry_at = 0.0, 0.0
            # while the server can't answer (rate limited, offline, session to renew), take Claude
            # Code's numbers as its status line saves them, without waiting for the next request
            if self.st.error and source() == "claude" and not self._fetching \
                    and from_statusline(self.st, keep_error=self.st.need == "renew"):
                self._fresh = True
                if not self.ready:
                    self.start_intro()
            if now >= self._next_fetch:
                self.refresh()
        self.root.after(2000, self.sync)

    def visible(self):
        return not self.hidden

    def hide(self):
        """Keep running in the background: still checks usage, draws nothing."""
        if self.popup_menu:
            self.popup_menu.close()
        self.hidden = True
        self.panel.withdraw()
        self.root.withdraw()
        if self.tray:
            self.tray.refresh()

    def show(self):
        if not self.hidden:
            return
        self.hidden = False
        self.root.deiconify()
        self.panel.deiconify()
        self._ppos = self._palpha = None
        self._skey = self._pkey = None
        self.root.lift()
        if self.tray:
            self.tray.refresh()

    def toggle_visible(self):
        self.hide() if not self.hidden else self.show()

    def flip(self, var, apply):
        """Toggle a menu setting from outside the right-click menu (the tray)."""
        var.set(not var.get())
        apply()
        if self.tray:
            self.tray.refresh()

    def greet(self):
        """The program was opened again: wave so the user finds us."""
        self.show()
        self.root.deiconify()
        self.root.lift()
        self.pos, self.emit = 0.0, 0.0
        for i in range(6):
            self.spawn("heart", SCENE_W / 2 + (i - 2.5) * 14, 50, (i - 2.5) * 8, -40, 1.6)

    def tick(self):
        if self.upd_quit:
            self.root.destroy()
            return
        if self.hidden:                     # in the tray: nothing to draw
            if self.walk:
                self.end_walk(home=False)
            self.root.after(500, self.tick)
            return
        now_pc = time.perf_counter()
        wdt, self._walk_clock = min(now_pc - self._walk_clock, 0.1), now_pc
        if self.pet and self._placed and self._fling and not self.held:
            self.fling_step()
        if self.pet and self._placed:
            if self.petwin:
                self.petwin.poll()
            self.pet_roam(wdt)
        if self.walk:
            if self.work in ("notification", "error") or self._drag or not self.v_walks.get():
                self.end_walk()                 # Claude Code needs you: hurry home
            elif not self.walk.step(wdt):
                self.end_walk()
        try:
            if not self._placed:
                if not self.root.winfo_ismapped():
                    self.root.after(30, self.tick)
                    return
                self.place()
            t_draw = time.perf_counter()
            self.update_view()
            self.draw()
            took = time.perf_counter() - t_draw     # how long a frame takes on this machine
            self._frame_cost = 0.9 * getattr(self, "_frame_cost", took) + 0.1 * took
        except tk.TclError:
            return
        except Exception as e:                  # a bug in one frame must not freeze the window
            self.crash(e)
        moving = (self.cur_act not in (None, "sleep", "look", "stand", "stretch") or self.walk or self.away
                  or self._fling)
        busy = (0.0 < self.e < 1.0 or self.col_in or self.panel_in or self.target != self.e or moving
                or self.held or time.time() < max(self.dizzy_until, self.land_until))
        fast = FPS_FAST if getattr(self, "_frame_cost", 0) < 0.6 / FPS_FAST else 30   # a slow machine: a steady 30
        period = 1.0 / (fast if busy else FPS)
        now = time.perf_counter()
        due = getattr(self, "_due", now) + period
        if due < now:                    # running late: don't try to catch up
            due = now + period / 2
        self._due = due
        self.root.after(max(1, round((due - now) * 1000)), self.tick)

    # ------------------------------------------------ primitives

    # While self._rec is a list (GTK pet window), the primitives append plain drawing commands
    # to it instead of making Tk canvas items: the Tk window is a 1-px anchor there and nobody
    # would see them, and a costume is a few hundred items a frame.

    def rect(self, x, y, w, h, color):
        if self._rec is not None:
            self._rec.append(("rectangle", [x, y, x + w, y + h], rgb(color)))
            return
        self.canvas.create_rectangle(x, y, x + w, y + h, fill=color, width=0)

    def oval(self, cx, cy, rx, ry, color):
        if self._rec is not None:
            self._rec.append(("oval", [cx - rx, cy - ry, cx + rx, cy + ry], rgb(color)))
            return
        self.canvas.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, fill=color, width=0)

    def poly(self, pts, color):
        if self._rec is not None:
            self._rec.append(("polygon", [v for p in pts for v in p], rgb(color)))
            return
        self.canvas.create_polygon(pts, fill=color, width=0)

    def line(self, pts, color, width=1):
        if self._rec is not None:
            self._rec.append(("line", list(pts), rgb(color), width))
            return
        self.canvas.create_line(pts, fill=color, width=width)

    def shadow(self, cx, cy, rx, ry, a):
        """A soft contact shadow: blended with the card, or translucent on the desktop (pet)."""
        if self._rec is not None:
            self._rec.append(("oval", [cx - rx, cy - ry, cx + rx, cy + ry], (0.0, 0.0, 0.0, 0.55 * a)))
            return
        if self.pet:
            return                                   # a shaped Tk window can't blend with the desktop
        self.oval(cx, cy, rx, ry, hx((0, 0, 0), a))

    def arc(self, x0, y0, x1, y1, start, extent, color, width=1):
        """An open arc (Tk angles: degrees counter-clockwise from 3 o'clock)."""
        if self._rec is not None:
            self._rec.append(("arc", [x0, y0, x1, y1], rgb(color), start, extent, width))
            return
        self.canvas.create_arc(x0, y0, x1, y1, start=start, extent=extent, style="arc", outline=color, width=width)

    def text(self, x, y, s, color, size=12, bold=False, anchor="w", mono=False):
        size = max(5, round(size * self.fscale * self.scale))
        if self._rec is not None:
            self._rec.append(("text", [x, y], rgb(color), s, self.mono if mono else self.fam, size, bold, anchor))
            return
        self.canvas.create_text(x, y, text=s, fill=color, anchor=anchor,
                                font=(self.mono if mono else self.fam, size,
                                      "bold" if bold else "normal"))

    def rec_transform(self, start, fn):
        """Apply fn(x, y) -> (x, y) to every recorded command since index `start`."""
        for op in self._rec[start:]:
            pts = op[1]
            for i in range(0, len(pts), 2):
                pts[i], pts[i + 1] = fn(pts[i], pts[i + 1])

    def lw(self, w):
        return max(1, round(w * self.fscale * self.scale))

    def px_rect(self, xf, x, y, color, w=PX, h=PX):
        """One sprite block, transformed."""
        if self._rec is not None:
            self.blocks(xf, [(x, y, w, h, color)])
            return
        if xf.rot:
            self.poly([xf.pt(x, y), xf.pt(x + w, y), xf.pt(x + w, y + h), xf.pt(x, y + h)], color)
        else:
            x0, y0 = xf.pt(x, y)
            x1, y1 = xf.pt(x + w, y + h)
            self.canvas.create_rectangle(round(x0), round(y0), round(x1), round(y1), fill=color, width=0)

    # ------------------------------------------------ Clawd

    def spawn(self, kind, x, y, vx=0.0, vy=-20.0, life=1.5, **extra):
        p = {"k": kind, "x": x, "y": y, "vx": vx, "vy": vy, "life": life, "max": life}
        p.update(extra)
        self.parts.append(p)

    def draw_clawd(self, cx, by, top):
        now = time.time()
        t = now - self.t0
        dt = min(now - self._last, 0.1)
        self._last = now

        if not self.ready and not self.no_usage():   # waiting for usage: just a quiet loading pulse
            for i in range(3):
                a = 0.25 + 0.6 * max(0.0, math.sin(t * 4 - i * 0.8))
                self.oval(cx - 14 + i * 14, by - 24, 4, 4, hx(DIM, a))
            return
        if self.away:                          # out for a walk: the porthole is empty
            self.draw_parts(dt, t)
            return
        if self.intro_t0 is not None:
            if self.draw_intro(cx, by, now - self.intro_t0, dt, t):
                return
            self.intro_t0 = None
            self.act_t, self.force = 0.0, "wave"
        if self.demo:
            self.work = DEMO_STATES[int(t / 3.0) % len(DEMO_STATES)]
        elif now - self._act_read > 0.25:
            self._act_read = now
            self.work, active = read_sessions(now)
            self.watch_context(now)
            self.update_crew(active, now)
        work = self.work
        if work != self._work_prev:
            self._work_prev, self._work_t = work, 0.0
            self._work_seed += 1
        self._work_t += dt
        if work:
            self._last_work = now
        vs = VARIANTS.get(work)
        variant = vs[(self._work_seed + int(self._work_t / VARIANT_SECS)) % len(vs)] if vs else None

        energy = 1 + top / 100 * 1.5          # more usage = faster
        panic = top >= 90
        DUR = 3.6
        costume = self.costume()
        acts = COSTUME_ACTS if costume != "none" else ACTS
        self.act_t += dt * energy
        if self.act_t >= DUR:
            self.act_t = 0.0
            self.act_i = (self.act_i + 1) % len(acts)
            self.landed = False
            self.force = None
        act = self.force or acts[self.act_i % len(acts)]
        if act == "trick":
            act = TRICKS.get(costume, "dance")
        if panic and act == "walk" and costume != "ghost":
            act = "run"
        if top < 10 and act == "look":
            act = "sleep"
        if not self.demo and now - self._last_work > NAP_AFTER and act not in ("wave", "special"):
            act = "sleep"
        p = self.act_t / DUR
        if work:
            act = work
        self.cur_act = act
        if time.time() < self.alarm_until:      # a limit alert beats everything else
            act = "alarm"
        if self.held:                           # …except being picked up
            act = "held"
        elif now < self.dizzy_until:
            act = "dizzy"
        elif now < self.land_until:
            act = "land"

        dy = sx = sy = rot = 0.0
        glow = 0.6
        sx = sy = 1.0
        self.part_fx = {}
        arm_l = arm_r = 0.0
        eye_dx, eye_dy, eye = self.dir * 1.0, 0.0, "open"
        step, tuck, props = None, False, []
        lim = 12                               # scene units
        self.emit -= dt
        if work and work != "sweeping":        # stay centered while working
            self.pos *= 1 - min(1.0, dt * 3)

        self.batform = False
        if act == "walk" and costume == "ghost":    # the ghost doesn't walk, it floats
            self.pos += self.dir * 30 * dt
            if abs(self.pos) > lim:
                self.pos = math.copysign(lim, self.pos)
                self.dir *= -1
            dy = -6 - math.sin(t * 2.5) * 3
            arm_l = arm_r = math.sin(t * 3) * 2
        elif act in ("walk", "run"):
            gait = costume if act == "walk" and costume in GAITS else None
            v, f = GAITS.get(gait, (55, 10)) if act == "walk" else (140, 18)
            v, f = v * energy, f * energy
            self.pos += self.dir * v * dt
            turned = False
            if abs(self.pos) > lim:
                self.pos = math.copysign(lim, self.pos)
                self.dir *= -1
                turned = True
            dy = -abs(math.sin(t * f)) * 3
            step = int(t * f / math.pi * 2) % 2
            sw = math.sin(t * f) * 3
            arm_l, arm_r = sw, -sw
            rot = self.dir * 0.035                   # leans into the direction it walks
            sy = 1 + 0.02 * math.sin(t * f * 2)      # a little bounce in the body
            if gait == "reindeer":               # a two-beat trot, antlers swaying
                beat = math.sin(t * f * 0.7)
                dy = -abs(beat) * 6
                rot = self.dir * beat * 0.06
                arm_l, arm_r = -2 + beat * 2, -2 - beat * 2
                self.part_fx["head"] = (-self.dir * beat * 1.2, abs(beat) * 0.6, -self.dir * beat * 0.05)
            elif gait == "elf":                  # tiptoe skips, the bell rings on each one
                dy = -abs(math.sin(t * f)) * 5
                sy = 1 + 0.04 * math.sin(t * f * 2)
                eye = "happy"
                self.part_fx["head"] = (math.sin(t * f * 2) * 0.7, 0, math.sin(t * f * 2) * 0.04)
                if self.emit <= 0 and random.random() < 0.35:
                    self.spawn("jingle", cx + self.pos - self.dir * 10, by - SH - 8, -self.dir * 12, -22, 0.9)
                    self.emit = 0.6
            elif gait == "snowman":              # slides along, rocking, no steps: it has no legs to speak of
                step = None
                rot = math.sin(t * 4) * 0.1
                dy = -abs(math.sin(t * 4)) * 1
                arm_l = arm_r = math.sin(t * 4) * 2
                if self.emit <= 0:
                    self.spawn("snow", cx + self.pos - self.dir * SW / 2, by - 2, -self.dir * 20, -8, 0.6,
                               ph=random.uniform(0, 6))
                    self.emit = 0.12
            elif gait == "gingerbread":          # a stiff cookie waddle, crumbs on the turns
                k2 = int(t * 6) % 2
                step = k2
                rot = 0.1 if k2 else -0.1
                dy = -1.5 * k2
                arm_l = arm_r = -6
                eye = "happy"
                if turned:
                    for _ in range(3):
                        self.spawn("crumb", cx + self.pos, by - 3, random.uniform(-25, 25), random.uniform(-25, -5), 0.7)
            elif gait == "tree":                 # hops along as one piece, baubles jiggling
                q = (t * 2.4) % 1
                air = math.sin(q * math.pi)
                dy = -air * 14 * HOP
                step = None
                tuck = q < 0.85
                sy = 1 + 0.06 * air if q < 0.85 else 0.9
                sx = 1 - 0.04 * air if q < 0.85 else 1.1
                self.part_fx["body"] = (math.sin(t * 16) * (0.8 if q > 0.85 else 0.2), 0, 0)
            elif gait == "santa":                # a jolly stroll, belly bouncing
                sy = 1 + 0.05 * abs(math.sin(t * f))
                sx = 1 - 0.03 * abs(math.sin(t * f))
                eye = "happy"
                arm_l, arm_r = -2 + sw * 0.6, -2 - sw * 0.6
            if act == "run":
                arm_l, arm_r = -6 + sw, -6 - sw
                eye = "scared"
                if self.emit <= 0:
                    self.spawn("dust", cx + self.pos - self.dir * SW / 2, by, -self.dir * 25, -6, 0.4)
                    self.emit = 0.08
        elif act in ("jump", "flip"):
            q = (p * 2) % 1 if act == "jump" else p
            if q < 0.2:
                sy, sx = 0.82, 1.12
            elif q < 0.75:
                k = (q - 0.2) / 0.55
                dy = -math.sin(k * math.pi) * (34 if act == "jump" else 30) * HOP
                sy, sx = 1.08, 0.94
                arm_l = arm_r = -6
                tuck = True
                eye = "happy"
                if act == "flip":
                    rot = self.dir * k * 2 * math.pi
                self.landed = False
            elif q < 0.9:                            # landing: a damped spring, not a frozen squash
                u = (q - 0.75) / 0.15
                sy = 1 - 0.15 * math.cos(u * 2.6) * math.exp(-u * 1.8)
                sx = 1 + 0.12 * math.cos(u * 2.6) * math.exp(-u * 1.8)
                if not self.landed:
                    self.landed = True
                    for i in range(7):
                        a = math.pi + i * math.pi / 6
                        self.spawn("spark", cx + self.pos, by - 4, math.cos(a) * 60, math.sin(a) * 50, 0.7)
        elif act == "wave":
            arm_r = -9 + math.sin(t * 16) * 4
            eye = "happy"
            dy = -abs(math.sin(t * 5)) * 2
            if self.emit <= 0:
                self.spawn("heart", cx + self.pos + SW / 2, by - SH, 15, -30, 1.4)
                self.emit = 0.7
        elif act == "dance":
            rot = math.sin(t * 7) * 0.18
            dy = -abs(math.sin(t * 7)) * 6
            arm_l = -6 if math.sin(t * 7) > 0 else 2
            arm_r = 2 if math.sin(t * 7) > 0 else -6
            step = int(t * 7 / math.pi) % 2
            eye = "happy"
            self.pos += math.sin(t * 3.5) * 25 * dt
            if self.emit <= 0:
                side = 1 if int(t * 2) % 2 else -1
                self.spawn("note", cx + self.pos + side * (SW / 2 + 6), by - SH, side * 15, -35, 1.6)
                self.emit = 0.45
        elif act == "look":
            eye_dx = -2.5 if p < 0.33 else (2.5 if p < 0.66 else 0)
            if 0.66 < p < 0.7 and self.emit <= 0:
                self.spawn("?", cx + self.pos + 10, by - SH - 6, 0, -18, 1.2)
                self.emit = 1.0
        elif act == "sleep":
            sy, sx = 0.93 + math.sin(t * 2) * 0.03, 1.04
            eye = "closed"
            if self.emit <= 0:
                self.spawn("z", cx + self.pos + SW / 2 - 4, by - SH, 12, -18, 2.0)
                self.emit = 0.8

        elif act == "spin":                     # two full turns
            sx = math.cos(p * 4 * math.pi)
            if sx < 0:
                eye = "back"                      # no eyes from behind
            dy = -abs(math.sin(p * 4 * math.pi)) * 3
        elif act == "stretch":                  # stretch and yawn
            q = math.sin(min(p / 0.7, 1.0) * math.pi)
            sy, sx = 1 + 0.16 * q, 1 - 0.08 * q
            arm_l = arm_r = -8 * q
            eye = "closed" if q > 0.3 else "open"
        elif act == "special":                  # each costume's special move
            c = self.costume()
            if c == "witch":                    # spell with sparkles
                arm_r = -9 + math.sin(t * 10) * 2
                eye = "happy"
                if self.emit <= 0:
                    self.spawn("star", cx + self.pos + SW / 2 + 6, by - SH + 12,
                               random.uniform(-30, 40), random.uniform(-70, -30), 1.0,
                               col=random.choice(MAGIC))
                    self.emit = 0.07
            elif c == "ghost":                  # boo!
                q = (p * 2) % 1
                arm_l = arm_r = -9
                eye = "scared"
                sy = 1 + 0.12 * math.sin(q * math.pi)
                if q < 0.08 and self.emit <= 0:
                    self.spawn("boo", cx + self.pos, by - SH - 6, 0, -18, 1.3)
                    self.emit = 0.6
            elif c == "pumpkin":                # the candle inside flares up
                glow = 0.55 + 0.45 * abs(math.sin(t * 7))
                dy = -abs(math.sin(t * 3)) * 3
            elif c == "vampire":                # raise the cape, bats fly out
                arm_l = arm_r = -9
                eye = "scared"
                dy = -abs(math.sin(t * 3)) * 2
                if self.emit <= 0:
                    d = random.choice((-1, 1))
                    self.spawn("bat", cx + self.pos + d * 10, by - SH, d * 70, random.uniform(-40, -15), 1.6,
                               ph=random.uniform(0, 6))
                    self.emit = 0.35
            elif c == "frank":                  # IT'S ALIVE: lightning through the bolts
                q = (p * 2) % 1
                eye = "scared" if q < 0.35 else "open"
                self.pos += math.sin(t * 60) * (1.2 if q < 0.35 else 0)
                arm_l = arm_r = -9 if q < 0.35 else -4
                if q < 0.35 and self.emit <= 0:
                    for d in (-1, 1):
                        self.spawn("spark", cx + self.pos + d * (SW / 2 + 6), by - SH / 2 + 4,
                                   d * random.uniform(20, 60), random.uniform(-60, -10), 0.5)
                    self.emit = 0.08
            elif c == "santa":                  # ho ho ho!
                q = (p * 3) % 1
                dy = -math.sin(q * math.pi) * 22 * HOP
                eye = "happy"
                if q < 0.06 and self.emit <= 0:
                    self.spawn("jo", cx + self.pos, by - SH - 16, 0, -16, 1.2)
                    self.emit = 0.4
            elif c == "reindeer":               # the nose lights the way
                q = (p * 2) % 1
                lit = q < 0.6
                eye = "happy" if lit else "open"
                dy = -abs(math.sin(t * 5)) * 2 if lit else 0
                arm_l = arm_r = -4 if lit else 0
                if lit and self.emit <= 0:
                    self.spawn("glow", cx + self.pos, by - SH * 0.42, 0, 0, 0.35, r=14 + 6 * math.sin(t * 9))
                    self.spawn("star", cx + self.pos + random.uniform(-10, 10), by - SH * 0.42 + random.uniform(-6, 6),
                               random.uniform(-25, 25), random.uniform(-40, -5), 0.6, col=(1.0, 0.35, 0.35))
                    self.emit = 0.09
            elif c == "elf":                    # a little jingle hop, the bell rings
                q = (p * 4) % 1
                dy = -math.sin(q * math.pi) * 10 * HOP
                eye = "happy"
                self.part_fx["head"] = (math.sin(t * 22) * 0.9, 0, math.sin(t * 22) * 0.05)
                if q < 0.1 and self.emit <= 0:
                    self.spawn("jingle", cx + self.pos + 14, by - SH - 14, 10, -26, 1.1)
                    self.emit = 0.3
            elif c == "snowman":                # shivers in the cold
                self.pos += math.sin(t * 50) * 0.8
                eye = "scared" if (t % 1.2) < 0.6 else "closed"
                sy = 0.97
                if self.emit <= 0:
                    self.spawn("snow", cx + self.pos + random.uniform(-30, 30), by - SH - 20, 0, 20, 2.0,
                               ph=random.uniform(0, 6))
                    if random.random() < 0.3:
                        self.spawn("puff", cx + self.pos + self.dir * 8, by - SH * 0.45, self.dir * 12, -10, 0.7)
                    self.emit = 0.18
            elif c == "gingerbread":            # crumbles a little and shrugs
                q = (p * 2) % 1
                if q < 0.4:
                    self.pos += math.sin(t * 40) * 0.6
                    eye = "scared"
                    if self.emit <= 0:
                        self.spawn("crumb", cx + self.pos + random.uniform(-SW / 2, SW / 2), by - 4,
                                   random.uniform(-20, 20), random.uniform(-10, 10), 0.8)
                        self.emit = 0.07
                else:
                    arm_l = arm_r = -8
                    eye = "happy"
            elif c == "tree":                   # shake: baubles come loose
                q = (p * 2) % 1
                rot = math.sin(t * 24) * 0.06 if q < 0.45 else 0
                eye = "scared" if q < 0.45 else "happy"
                self.part_fx["body"] = (math.sin(t * 24) * 1.2 if q < 0.45 else 0, 0, 0)
                if q < 0.45 and self.emit <= 0:
                    self.spawn("bauble", cx + self.pos + random.uniform(-SW / 2, SW / 2), by - SH * random.uniform(0.3, 0.9),
                               random.uniform(-30, 30), random.uniform(-40, 0), 1.0, col=random.choice(BAUBLES))
                    self.emit = 0.12
            elif c == "iron":                   # the arc reactor charges up
                dy = -abs(math.sin(t * 3)) * 3
                arm_l = arm_r = 2
                if self.emit <= 0:
                    self.spawn("glow", cx + self.pos, by - SH * 0.3, 0, 0, 0.3, r=9 + 4 * math.sin(t * 10), col=BLUE_GLOW)
                    self.spawn("star", cx + self.pos + random.uniform(-6, 6), by - SH * 0.3, random.uniform(-30, 30),
                               random.uniform(-40, 10), 0.5, col=BLUE_GLOW)
                    self.emit = 0.08
            elif c == "captain":                # shield up
                props.append("shield")
                arm_l = -6
                eye = "open"
                eye_dx = self.dir * 2
                if self.emit <= 0:
                    self.spawn("star", cx + self.pos - SW / 2 - 14 + random.uniform(-6, 6), by - SH / 2 + random.uniform(-10, 10),
                               random.uniform(-20, 20), random.uniform(-30, 0), 0.6, col=random.choice(PALETTES["captain"]))
                    self.emit = 0.2
            elif c == "thunder":                # spins the hammer
                props.append("mjolnir")
                self.hammer = t * 14
                arm_r = -8
                eye = "open"
                if self.emit <= 0:
                    self.spawn("spark", cx + self.pos + SW / 2 + random.uniform(-10, 24), by - SH - 10 + random.uniform(-12, 12),
                               random.uniform(-50, 50), random.uniform(-40, 20), 0.4)
                    self.emit = 0.06
            elif c == "hulk":                   # flexes and roars
                q = (p * 2) % 1
                sx, sy = 1.16, 0.96
                arm_l = arm_r = -9
                eye = "scared" if q < 0.5 else "open"
                self.pos += math.sin(t * 40) * (0.6 if q < 0.5 else 0)
                if q < 0.06 and self.emit <= 0:
                    self.spawn("roar", cx + self.pos, by - SH - 16, 0, -14, 1.1)
                    self.emit = 0.5
            elif c == "spidey":                 # thwip: a web shot to the side
                q = (p * 2) % 1
                arm_r = -3 if q < 0.3 else -6
                sy = 0.92
                eye = "open"
                if 0.3 < q < 0.34 and self.emit <= 0:
                    self.spawn("webline", cx + self.pos + SW / 2 - 2, by - SH / 2, 0, 0, 0.55, dx=90, dy=-40)
                    self.spawn("thwip", cx + self.pos + SW / 2 + 10, by - SH - 8, 10, -16, 0.9)
                    self.emit = 0.45
            elif c == "doom":                   # DOOM!
                q = (p * 2) % 1
                arm_l = arm_r = -8 if q < 0.5 else -3
                self.part_fx["body"] = (math.sin(t * 6) * 1.2, 0, math.sin(t * 6) * 0.04)   # the cape flares
                if q < 0.08 and self.emit <= 0:
                    self.spawn("doom", cx + self.pos, by - SH - 18, 0, -12, 1.3)
                    self.emit = 0.5
                if self.emit <= 0:
                    self.spawn("star", cx + self.pos + random.choice((-1, 1)) * (SW / 2 + 8), by - SH / 2 + random.uniform(-8, 8),
                               random.uniform(-20, 20), random.uniform(-50, -10), 0.6, col=(0.31, 0.90, 0.42))
                    self.emit = 0.12
            else:                               # no costume: wave
                arm_r = -9 + math.sin(t * 16) * 4
                eye = "happy"
                if self.emit <= 0:
                    self.spawn("heart", cx + self.pos + SW / 2, by - SH, 15, -30, 1.4)
                    self.emit = 0.7

        # --- the sagas' signature moves ---
        elif act == "forcelift":                 # the old master: lifts the rocks with the mind, then a flip with the saber
            q = p
            if q < 0.6:
                arm_r = -9
                eye = "closed" if (t % 1.6) < 1.2 else "open"
                if self.emit <= 0:
                    for _ in range(2):
                        self.spawn("rock", cx + self.pos + random.uniform(-40, 40), by - 2, random.uniform(-4, 4),
                                   -random.uniform(18, 34), 1.4, r=random.uniform(2, 4.5))
                    self.emit = 0.18
            else:                                # the little master's acrobatics
                u = (q - 0.6) / 0.4
                dy = -math.sin(u * math.pi) * 26 * HOP
                rot = u * 2 * math.pi * self.dir
                tuck = True
                props.append("saber")
                self.saber_ang = u * 6
        elif act == "choke":                     # the dark knight: the hand rises, the breathing, the red blade
            q = p
            arm_r = -9 if q < 0.6 else -4
            if q >= 0.6:
                props.append("saber")
                self.saber_ang = -0.2
            if self.emit <= 0:
                self.spawn("txt", cx + self.pos, by - SH - 12, 0, -10, 1.0, txt="kshhh" if int(t) % 2 else "hhhooo", center=True, size=8)
                self.emit = 1.0
        elif act == "hologram":                  # the robot: projects a flickering blue hologram
            props.append("holo")
            rot = math.sin(t * 6) * 0.04
            step = None
            if self.emit <= 0:
                self.spawn("txt", cx + self.pos - 10, by - SH - 14, 0, -14, 0.8, txt=random.choice(("bip", "bwoop", "dwee")))
                self.emit = 0.9
        elif act == "thisway":                   # the bounty hunter: a jetpack hop and the creed
            lift = math.sin(min(1.0, p * 1.4) * math.pi)
            dy = -lift * 26
            tuck = True
            arm_l = arm_r = 2
            if self.emit <= 0 and lift > 0.1:
                for d in (-1, 1):
                    self.spawn("spark", cx + self.pos + d * 8, by + dy + 2, random.uniform(-15, 15), random.uniform(60, 110), 0.3)
                self.spawn("puff", cx + self.pos, by + dy + 6, 0, 40, 0.5)
                self.emit = 0.05
            if 0.75 < p < 0.8 and not getattr(self, "_creed", False):
                self._creed = True
                self.spawn("txt", cx + self.pos, by - SH - 14, 0, -10, 1.6, txt="On my way!", center=True, size=8)
            if p < 0.1:
                self._creed = False
        elif act == "snitch":                    # the wizard: the golden ball zips round, he snatches it
            q = p
            props.append("wand") if q > 0.85 else None
            sx_ = math.sin(t * 5.3) * 38
            sy_ = -SH - 10 + math.sin(t * 7.9) * 14
            if q < 0.8:
                self.spawn("snitch", cx + sx_, by + sy_, 0, 0, 0.05)
                eye_dx = max(-2.5, min(2.5, (sx_ - self.pos) / 12))
                eye_dy = -1.5
                self.pos += max(-60 * dt, min(60 * dt, (sx_ - self.pos) * dt * 2))
                arm_r = -6
            else:                                # caught!
                arm_r = -9
                eye = "happy"
                dy = -abs(math.sin(t * 6)) * 3
                if q < 0.84 and self.emit <= 0:
                    self.spawn("snitch", cx + self.pos + SW / 2 + 4, by - SH - 6, 0, 0, 0.6)
                    self.spawn("txt", cx + self.pos, by - SH - 16, 0, -14, 1.0, txt="caught it!", center=True, size=8)
                    self.emit = 0.5
        elif act == "always":                    # the potions master: the cape sweeps round, a potion, "Always."
            q = p
            spin_ = q < 0.35
            if spin_:                            # the billowing turn
                sx = math.cos(q / 0.35 * 2 * math.pi)
                self.part_fx["body"] = (math.sin(q * 30) * 1.5, 0, math.sin(q * 30) * 0.08)
            else:
                props.append("cauldron")
                arm_r = -4 + math.sin(t * 6) * 3
                if self.emit <= 0:
                    self.spawn("bubble", cx + self.pos + SW / 2 + 16 + random.uniform(-6, 6), by - 20, 0, -30, 0.9)
                    self.emit = 0.25
                if 0.6 < q < 0.64 and not getattr(self, "_always", False):
                    self._always = True
                    self.spawn("txt", cx + self.pos, by - SH - 14, 0, -10, 1.6, txt="Brewing…", center=True, size=8)
            if q < 0.1:
                self._always = False
            eye = "closed" if (t % 2.2) < 0.9 else "open"
        elif act == "darkmark":                  # the dark lord: the killing curse and the skull in the sky in the sky
            q = p
            props.append("wand")
            arm_r = -8
            if q < 0.4 and self.emit <= 0:
                self.spawn("star", cx + self.pos + SW / 2 + 18, by - SH / 2 - 4, random.uniform(140, 220), random.uniform(-15, 15), 0.45,
                           col=random.choice(((0.31, 0.95, 0.42), (0.85, 1.0, 0.85))))
                self.emit = 0.03
            if 0.45 < q < 0.5 and not getattr(self, "_mark", False):
                self._mark = True
                self.spawn("skull", cx + self.pos, by - SH - 34, 0, -4, 2.2)
            if q < 0.1:
                self._mark = False

        # --- the sagas' tricks ---
        elif act == "saber":                     # knight / dark knight: ignite, a flourish, a guard
            props.append("saber")
            self.saber_ang = (-0.3 + 1.3 * math.sin(t * 5)) if p < 0.7 else -0.6
            arm_r = -8
            eye = "open"
            dy = -abs(math.sin(t * 5)) * 2
            if p < 0.05 and self.emit <= 0:
                self.spawn("txt", cx + self.pos + SW / 2 + 8, by - SH - 10, 0, -18, 0.8, txt="vrmm")
                self.emit = 0.5
        elif act == "blaster":                   # Trooper: pew pew, never hits anything
            q = (p * 3) % 1
            arm_r = -4
            props.append("blaster")
            eye = "open"
            if q < 0.06 and self.emit <= 0:
                self.spawn("laser", cx + self.pos + SW / 2 + 14, by - SH / 2 - 2, 220, random.uniform(-80, -20), 0.5)
                self.spawn("txt", cx + self.pos + SW / 2 + 6, by - SH - 6, 0, -16, 0.7, txt="pew")
                self.emit = 0.2
        elif act == "beep":                      # Droid: rocks side to side and beeps
            rot = math.sin(t * 9) * 0.12
            self.pos = math.sin(t * 2.2) * 8
            step = None
            if self.emit <= 0:
                self.spawn("txt", cx + self.pos, by - SH - 18, random.uniform(-8, 8), -18, 0.8,
                           txt=random.choice(("bip", "bop", "biiip", "wrr")))
                self.emit = 0.45
        elif act == "jetpack":                   # Hunter: a short hop on the jetpack
            lift = math.sin(min(1.0, p * 1.4) * math.pi)
            dy = -lift * 26
            tuck = True
            arm_l = arm_r = 2
            if self.emit <= 0 and lift > 0.1:
                for d in (-1, 1):
                    self.spawn("spark", cx + self.pos + d * 8, by + dy + 2, random.uniform(-15, 15), random.uniform(60, 110), 0.3)
                self.spawn("puff", cx + self.pos, by + dy + 6, 0, 40, 0.5)
                self.emit = 0.05
        elif act == "roarwook":                  # Wookiee: a big roar
            q = (p * 2) % 1
            sx, sy = 1.08, 1.04
            arm_l = arm_r = -9
            eye = "closed" if q < 0.5 else "open"
            if q < 0.06 and self.emit <= 0:
                self.spawn("roar", cx + self.pos, by - SH - 16, 0, -14, 1.1)
                self.emit = 0.5
        elif act == "spell":                     # Wizard: a wand flick and a burst of sparks
            props.append("wand")
            arm_r = -9 + math.sin(t * 14) * 2
            eye = "open"
            if self.emit <= 0:
                self.spawn("star", cx + self.pos + SW / 2 + 16, by - SH - 4, random.uniform(-40, 60), random.uniform(-60, 0), 0.7,
                           col=random.choice(((1.0, 0.82, 0.25), (1.0, 1.0, 1.0), (0.65, 0.35, 0.2))))
                self.emit = 0.06
        elif act == "levitate":                  # Bookworm: a feather rises and floats
            props.append("wand")
            arm_r = -8
            eye = "happy"
            if self.emit <= 0:
                self.spawn("feather", cx + self.pos + 16, by - SH - 20 - math.sin(t * 2) * 6, 0, -6, 0.35)
                self.emit = 0.3
        elif act == "spider":                    # Ginger: a spider drops in front of him, he panics
            q = p
            if q < 0.35:
                eye = "open"
                if self.emit <= 0:
                    self.spawn("spiderp", cx + self.pos + 18, by - SH - 30 + q * 120, 0, 0, 0.12)
                    self.emit = 0.08
            else:
                eye = "scared"
                arm_l = arm_r = -9
                self.pos += math.sin(t * 40) * 1.2
                if q < 0.4 and self.emit <= 0:
                    self.spawn("txt", cx + self.pos, by - SH - 10, 0, -18, 0.9, txt="AAH!")
                    self.emit = 0.5
        elif act == "phoenix":                   # Headmaster: a phoenix of sparks circles him
            props.append("wand")
            arm_r = -9
            eye = "happy"
            if self.emit <= 0:
                a = t * 4
                self.spawn("star", cx + self.pos + math.cos(a) * 34, by - SH / 2 + math.sin(a) * 18, 0, -10, 0.6,
                           col=random.choice(((1.0, 0.45, 0.2), (1.0, 0.82, 0.25))))
                self.emit = 0.04
        elif act == "brew":                      # Potions: stirs the cauldron
            props.append("cauldron")
            arm_r = -4 + math.sin(t * 6) * 3
            eye = "closed" if (t % 2) < 1 else "open"
            if self.emit <= 0:
                self.spawn("bubble", cx + self.pos + SW / 2 + 16 + random.uniform(-6, 6), by - 20, 0, -30, 0.9)
                self.emit = 0.2
        elif act == "darkspell":                 # Dark lord: a bolt of green and black smoke
            props.append("wand")
            arm_r = -6
            eye = "open"
            if self.emit <= 0:
                self.spawn("star", cx + self.pos + SW / 2 + 18, by - SH / 2 - 4, random.uniform(120, 200), random.uniform(-20, 20), 0.5,
                           col=random.choice(((0.31, 0.95, 0.42), (0.75, 1.0, 0.8))))
                if random.random() < 0.3:
                    self.spawn("puff", cx + self.pos, by - SH / 2, random.uniform(-20, 20), -20, 0.8)
                self.emit = 0.04

        # --- the heroes' tricks ---
        elif act == "repulsor":                  # Iron: lifts off on the repulsors and hovers about
            lift = min(1.0, p / 0.18)
            dy = -lift * 26 - math.sin(t * 2.2) * 4
            self.pos = math.sin(t * 1.1) * 11 * lift
            rot = -math.cos(t * 1.1) * 0.08 * lift
            arm_l = arm_r = 3                    # palms down
            tuck = True
            eye = "open"
            if self.emit <= 0 and lift > 0.2:
                for d in (-1, 1):
                    self.spawn("star", cx + self.pos + d * (SW / 2 - 6), by + dy + 2, random.uniform(-12, 12),
                               random.uniform(50, 90), 0.3, col=BLUE_GLOW)
                self.spawn("glow", cx + self.pos, by + dy + 4, 0, 0, 0.2, r=16, col=BLUE_GLOW)
                self.emit = 0.04
        elif act == "shield":                    # Captain: throws the shield and catches it
            q = p
            if q < 0.22:                         # wind-up
                arm_l = -8
                rot = -self.dir * 0.12 * (q / 0.22)
                props.append("shield")
                eye = "open"
                eye_dx = self.dir * 2.5
            elif q < 0.85:                       # away and back
                u = (q - 0.22) / 0.63
                if u < 0.02 and self.emit <= 0:
                    hx_, hy_ = cx + self.pos - SW / 2, by - SH / 2
                    self.spawn("disc", hx_, hy_, 0, 0, 1.5, x0=hx_, y0=hy_, dir=-1)
                    self.emit = 0.4
                arm_l = -3 + 5 * math.sin(u * math.pi)
                rot = self.dir * 0.06 * math.sin(u * math.pi)
                eye_dx = self.dir * 2.5
            else:                                # caught
                props.append("shield")
                arm_l = -6
                eye = "happy"
                dy = -abs(math.sin(t * 6)) * 2
        elif act == "lightning":                 # Thunder: raises the hammer, lightning answers
            q = p
            props.append("mjolnir")
            self.hammer = -0.3 + 0.3 * math.sin(t * 2) if q > 0.3 else 0.8 - 1.1 * (q / 0.3)
            arm_r = -9 if q > 0.25 else -9 * (q / 0.25)
            eye = "open" if q < 0.3 else "scared"
            self.part_fx["body"] = (math.sin(t * 7) * 0.8, 0, 0)
            if q > 0.3 and self.emit <= 0:
                if random.random() < 0.45:
                    self.spawn("bolt", cx + self.pos + SW / 2 + 12, by - SH - 34, 0, 0, 0.18)
                for _ in range(2):
                    self.spawn("spark", cx + self.pos + SW / 2 + 12 + random.uniform(-10, 10), by - SH - 30,
                               random.uniform(-70, 70), random.uniform(-40, 40), 0.35)
                self.emit = 0.09
        elif act == "smash":                     # the giant: leaps and slams the ground
            q = p
            if q < 0.2:                          # crouch
                sy, sx = 1 - 0.2 * (q / 0.2), 1 + 0.15 * (q / 0.2)
                eye = "scared"
            elif q < 0.55:                       # up
                u = (q - 0.2) / 0.35
                dy = -math.sin(u * math.pi) * 48 * HOP
                sy, sx = 1.08, 0.94
                arm_l = arm_r = -9
                tuck = True
                eye = "scared"
            elif q < 0.72:                       # the slam
                u = (q - 0.55) / 0.17
                sy, sx = 0.76 + 0.24 * u, 1.24 - 0.24 * u
                self.pos += math.sin(t * 60) * 2.5 * (1 - u)
                arm_l = arm_r = 3
                eye = "scared"
                if u < 0.08 and self.emit <= 0:
                    for i in range(14):
                        a = math.pi + i * math.pi / 13
                        self.spawn("dust", cx + self.pos + math.cos(a) * 20, by - 2, math.cos(a) * 110, math.sin(a) * 30 - 10, 0.7)
                    for i in range(8):
                        self.spawn("spark", cx + self.pos + random.uniform(-30, 30), by - 4, random.uniform(-80, 80),
                                   random.uniform(-90, -20), 0.6)
                    self.emit = 0.3
            else:                                # stands tall
                arm_l = arm_r = -9
                sx = 1.1
                eye = "open"
        elif act == "websling":                  # the spider: swings on a web from above
            ax, ay = 8, -SH - 18                 # the anchor, up and a little to the right of home
            L = 34
            th = math.sin(t * 2.2) * 0.85
            self.pos = ax + math.sin(th) * L
            dy = ay + math.cos(th) * L + SH * 0.1
            rot = -th * 0.45
            tuck = True
            arm_r = -9
            eye = "happy"
            self.spawn("webline", cx + self.pos + 6, by + dy - SH + 4, 0, 0, 0.05,
                       dx=cx + ax - (cx + self.pos + 6), dy=by + ay - (by + dy - SH + 4), abs_=True)
        elif act == "doomblast":                 # Doom: twin blasts of green energy
            q = p
            arm_l = arm_r = -5 if q > 0.15 else -5 * (q / 0.15)
            self.part_fx["body"] = (math.sin(t * 9) * 1.4, 0, math.sin(t * 9) * 0.05)
            eye = "open"
            if q > 0.15 and self.emit <= 0:
                for d in (-1, 1):
                    self.spawn("star", cx + self.pos + d * (SW / 2 + 4), by - SH / 2 - 2, d * random.uniform(90, 150),
                               random.uniform(-25, 25), 0.55, col=random.choice(((0.31, 0.90, 0.42), (0.75, 1.0, 0.8))))
                self.emit = 0.03
            if 0.48 < q < 0.52 and self.emit > -1 and not getattr(self, "_doom_said", False):
                self.spawn("doom", cx + self.pos, by - SH - 18, 0, -12, 1.3)
                self._doom_said = True
            if q < 0.1:
                self._doom_said = False

        elif act == "prance":                    # reindeer: a canter with bells, nose aglow
            beat = (t * 2.2) % 1                 # two quick hops and a breath
            hop = math.sin(beat * 2 * math.pi) if beat < 0.5 else 0
            self.pos += self.dir * 34 * dt
            if abs(self.pos) > lim:
                self.pos = math.copysign(lim, self.pos)
                self.dir *= -1
            dy = -abs(hop) * 12 * HOP
            rot = self.dir * hop * 0.12
            step = int(t * 7) % 2
            arm_l, arm_r = -3 - hop * 3, -3 + hop * 3
            eye = "happy"
            self.part_fx["head"] = (-self.dir * hop * 1.5, hop * 0.8, -self.dir * hop * 0.08)   # antlers sway
            if self.emit <= 0:
                self.spawn("glow", cx + self.pos + self.dir * 2, by - SH * 0.42, 0, 0, 0.3,
                           r=10 + 3 * math.sin(t * 8))
                if beat < 0.06 or 0.25 < beat < 0.31:
                    self.spawn("jingle", cx + self.pos - self.dir * 12, by - SH * 0.6,
                               -self.dir * 18, -24, 1.0)
                self.emit = 0.08
        elif act == "wrap":                      # elf: wraps a present in a whirl of ribbon
            q = p
            if q < 0.7:
                arm_l = -6 + math.sin(t * 18) * 4
                arm_r = -6 - math.sin(t * 18) * 4
                dy = -abs(math.sin(t * 9)) * 2
                eye = "open"
                eye_dx = math.sin(t * 9) * 2
                if self.emit <= 0:
                    a = t * 9
                    self.spawn("conf", cx + self.pos + math.cos(a) * 16, by - SH / 2 + math.sin(a) * 10,
                               math.cos(a) * 30, -20 + math.sin(a) * 20, 0.8,
                               col=random.choice(((0.83, 0.16, 0.16), (0.18, 0.62, 0.31), (1.0, 0.85, 0.35))),
                               spin=random.uniform(0, 6))
                    self.emit = 0.05
            else:                                # ta-da: the gift, held high
                props.append("gift")
                arm_l = arm_r = -9
                eye = "happy"
                dy = -abs(math.sin(t * 6)) * 3
                if q < 0.74 and self.emit <= 0:
                    for _ in range(6):
                        self.spawn("star", cx + self.pos, by - SH - 10, random.uniform(-50, 50),
                                   random.uniform(-70, -20), 0.9, col=random.choice(PALETTES["elf"]))
                    self.emit = 0.5
        elif act == "melt":                      # snowman: melts into a puddle and pops back
            q = p
            if q < 0.45:                         # going down
                m = ease(q / 0.45)
                sy, sx = 1 - 0.65 * m, 1 + 0.5 * m
                eye = "scared"
                dy = 0
                if self.emit <= 0:
                    self.spawn("drop", cx + self.pos + random.uniform(-SW / 2, SW / 2), by - 2, random.uniform(-20, 20), -10, 0.6)
                    self.emit = 0.12
            elif q < 0.7:                        # a puddle with eyes
                sy, sx = 0.35, 1.5
                eye = "x" if (t % 1.0) < 0.5 else "scared"
            else:                                # pop! back in shape, a flurry of snow
                m = ease((q - 0.7) / 0.3)
                sy = 0.35 + (1.12 - 0.35) * m if m < 0.8 else 1.12 - 0.12 * (m - 0.8) / 0.2
                sx = 1.5 - 0.5 * m
                eye = "happy"
                if q < 0.74 and self.emit <= 0:
                    for i in range(12):
                        a = i * math.pi / 6
                        self.spawn("snow", cx + self.pos + math.cos(a) * 8, by - SH / 2 + math.sin(a) * 6,
                                   math.cos(a) * 60, math.sin(a) * 40 - 20, 1.0, ph=random.uniform(0, 6))
                    self.emit = 0.4
        elif act == "catchme":                   # gingerbread: run, run, as fast as you can
            v = 150
            self.pos += self.dir * v * dt
            if abs(self.pos) > lim:
                self.pos = math.copysign(lim, self.pos)
                self.dir *= -1
                for _ in range(5):               # skids at the turn
                    self.spawn("crumb", cx + self.pos, by - 3, -self.dir * random.uniform(20, 60),
                               random.uniform(-30, -5), 0.7)
            f = 18
            dy = -abs(math.sin(t * f)) * 3
            step = int(t * f / math.pi * 2) % 2
            rot = self.dir * 0.14
            arm_l, arm_r = -6 + math.sin(t * f) * 3, -6 - math.sin(t * f) * 3
            eye = "happy"
            eye_dx = self.dir * 2.5
            if self.emit <= 0:
                self.spawn("dust", cx + self.pos - self.dir * SW / 2, by, -self.dir * 30, -6, 0.4)
                self.emit = 0.07
        elif act == "lightshow":                 # tree: the lights chase, the star shines
            rot = math.sin(t * 2.2) * 0.05
            self.part_fx["body"] = (math.sin(t * 2.2) * 0.6, 0, 0)
            eye = "happy"
            dy = -abs(math.sin(t * 2.2)) * 1.5
            if self.emit <= 0:
                i = int(t * 10)
                a = i * 2.4                      # a spiral of lights up the tree
                h = (i % 8) / 8
                self.spawn("star", cx + self.pos + math.cos(a) * (SW / 2 + 2) * (1 - 0.6 * h),
                           by - SH * (0.15 + 0.8 * h), 0, -4, 0.5, col=BAUBLES[i % len(BAUBLES)])
                if i % 8 == 7:
                    self.spawn("spark", cx + self.pos + random.uniform(-6, 6), by - SH - 14 + random.uniform(-4, 4),
                               random.uniform(-30, 30), random.uniform(-40, -10), 0.6)
                self.emit = 0.1

        elif act == "fly":                       # witch: a figure-eight swoop on the broom
            ang = p * 2 * math.pi
            speed = math.cos(ang)                  # +1 flying right, -1 flying left
            self.pos = math.sin(ang) * 13
            self.dir = 1 if speed >= 0 else -1
            dy = -8 - math.sin(ang * 2) * 7 - abs(math.sin(t * 9)) * 1.5
            rot = speed * 0.26 - math.sin(ang * 2) * 0.08        # leans into the turns, nose down on dives
            tuck, eye = True, "happy"
            arm_l = arm_r = -3
            self.part_fx["head"] = (-self.dir * 3 * abs(speed), 1.2 * abs(speed) + math.sin(t * 14) * 0.6,
                                    -self.dir * 0.22 * abs(speed))     # the hat trails in the wind
            props.append("broomfly")
            if self.emit <= 0:
                for i in range(2):
                    self.spawn("star", cx + self.pos - self.dir * (44 + i * 8), by + dy - 4 + random.uniform(-4, 4),
                               -self.dir * (25 + random.uniform(0, 20)), random.uniform(-12, 12), 0.7,
                               col=random.choice(MAGIC))
                if abs(speed) > 0.6:               # speed lines behind the broom
                    self.spawn("spark", cx + self.pos - self.dir * 52, by + dy - 10 + random.uniform(-6, 6),
                               -self.dir * 70, 0, 0.3)
                self.emit = 0.045
        elif act == "bat":                       # vampire: turns into a bat
            self.batform = 0.12 < p < 0.88
            if self.batform != self._was_bat:    # puff of smoke on transform
                for i in range(10):
                    a = i * math.pi / 5
                    self.spawn("puff", cx + self.pos + math.cos(a) * 12, by - SH / 2 + math.sin(a) * 10,
                               math.cos(a) * 40, math.sin(a) * 30, 0.6)
            self._was_bat = self.batform
            if self.batform:
                self.pos = math.sin(t * 1.6) * 10
                dy = -8 - math.sin(t * 5) * 4
        elif act == "float":                     # ghost: floating loop, the sheet ripples
            ang = p * 2 * math.pi
            self.pos = math.sin(ang) * 12
            dy = -7 - math.sin(ang * 2) * 6
            arm_l = arm_r = -4 + math.sin(t * 6) * 2
            rot = math.sin(ang) * 0.08
            self.part_fx["body"] = (math.sin(t * 5) * 0.5, math.sin(t * 4) * 0.8, math.sin(t * 3.3) * 0.035)
            eye = "happy"
        elif act == "zombie":                    # Frankenstein: stiff stomp, arms out front
            self.pos += self.dir * 14 * dt
            if abs(self.pos) > lim * 0.8:
                self.pos = math.copysign(lim * 0.8, self.pos)
                self.dir *= -1
            step = int(t * 3) % 2
            rot = (0.08 if step else -0.08)
            dy = -1.5 * step
            arm_l = arm_r = -6
            eye = "closed" if (t % 2.5) < 0.9 else "open"
        elif act == "roll":                      # pumpkin: rolls side to side
            q = math.sin(p * 2 * math.pi)
            self.pos = q * 12
            rot = self.pos / 12 * math.pi
            tuck = True
        elif act == "present":                   # Santa: pulls out a present
            props.append("gift")
            dy = -abs(math.sin(t * 4)) * 2
            arm_l = arm_r = -5
            eye = "happy"
            if 0.55 < p < 0.6 and self.emit <= 0:
                for _ in range(8):
                    self.spawn("star", cx + self.pos, by - 24, random.uniform(-50, 50),
                               random.uniform(-80, -30), 1.0, col=random.choice(PALETTES["santa"]))
                self.emit = 0.3

        # --- states coming from Claude Code ---
        elif act == "thinking" and variant == "pace":   # paces around, hand on chin
            self.pos += self.dir * 22 * dt
            if abs(self.pos) > lim * 0.8:
                self.pos = math.copysign(lim * 0.8, self.pos)
                self.dir *= -1
            step = int(t * 6 / math.pi) % 2
            arm_r = -5
            eye_dx, eye_dy = self.dir * 2, -1.5
            if self.emit <= 0:
                self.spawn("dots", cx + self.pos + self.dir * 14, by - SH - 4, 0, -14, 1.2)
                self.emit = 1.1
        elif act == "thinking" and variant == "bulb":   # a light bulb flickers on: aha!
            q = (self._work_t % VARIANT_SECS) / VARIANT_SECS
            self.bulb = 0.0 if q < 0.25 else (1.0 if q > 0.45 else float(int(t * 14) % 2))
            eye_dx, eye_dy = 0.0, -2.5
            eye = "happy" if self.bulb >= 1 else "open"
            arm_r = -9 if self.bulb >= 1 else -3
            dy = -abs(math.sin(t * 6)) * 3 if self.bulb >= 1 else 0
            props.append("bulb")
            if self.bulb >= 1 and self.emit <= 0:
                self.spawn("spark", cx + self.pos + random.uniform(-14, 14), by - SH - 34,
                           random.uniform(-40, 40), random.uniform(-50, -10), 0.6)
                self.emit = 0.2
        elif act == "thinking":
            eye_dx, eye_dy = 1.5, -2
            dy = -abs(math.sin(t * 2)) * 2
            arm_r = -4 + math.sin(t * 3)
            props.append("bubble")
        elif act == "typing" and variant == "coffee":    # types, then sips coffee
            q = t % 3.0
            sip = q > 2.0
            eye_dy = 2 if not sip else -1
            eye = "happy" if sip else "open"
            arm_l = -9 if sip else (2 if int(t * 12) % 2 else -2)
            arm_r = 2 if int(t * 12 + 1) % 2 else -2
            self.sip = sip
            props += ["laptop", "mug"]
            if not sip and self.emit <= 0:
                self.spawn("txt", cx + self.pos + random.uniform(-20, 20), by - 30,
                           random.uniform(-10, 10), -35, 1.1, txt=random.choice(CODE))
                self.emit = 0.3
        elif act == "typing" and variant == "turbo":     # furious typing: the keyboard is on fire
            eye_dy, eye = 2, "scared"
            arm_l = 3 if int(t * 26) % 2 else -3
            arm_r = -arm_l
            self.pos += math.sin(t * 40) * 0.5
            props += ["laptop", "flames"]
            if self.emit <= 0:
                self.spawn("txt", cx + self.pos + random.uniform(-24, 24), by - 30,
                           random.uniform(-30, 30), random.uniform(-60, -35), 0.9, txt=random.choice(CODE))
                if random.random() < 0.3:
                    self.spawn("drop", cx + self.pos + SW / 2 - 6, by - SH + 6, 14, -14, 0.8)
                self.emit = 0.09
        elif act == "typing":
            eye_dy = 2
            arm_l = 2 if int(t * 14) % 2 else -2
            arm_r = -arm_l
            props.append("laptop")
            if self.emit <= 0:
                if costume in ("witch", "santa"):    # sparkles instead of code
                    self.spawn("star", cx + self.pos + random.uniform(-18, 18), by - 30,
                               random.uniform(-10, 10), -35, 1.0, col=random.choice(PALETTES[costume]))
                else:
                    self.spawn("txt", cx + self.pos + random.uniform(-20, 20), by - 30,
                               random.uniform(-10, 10), -35, 1.1, txt=random.choice(CODE))
                self.emit = 0.22
        elif act == "building" and variant == "terminal":   # watches a terminal scroll by
            eye_dx = 2.5
            eye_dy = -1 + ((t * 2) % 1) * 2
            arm_r = -3
            dy = -abs(math.sin(t * 2)) * 1.5
            props.append("terminal")
        elif act == "building":
            ph = (t * 1.8) % 1
            self.hammer = 2.0 - ph / 0.6 * 2.3 if ph < 0.6 else -0.3 + min(1, (ph - 0.6) / 0.1) * 2.3
            arm_r = -6 if ph < 0.6 else 2
            if ph >= 0.7 and not self.landed:
                self.landed = True
                sy, sx = 0.92, 1.05
                for _ in range(5):
                    a = -math.pi / 2 + random.uniform(-1.1, 1.1)
                    if costume == "witch":            # cauldron bubbles
                        self.spawn("bubble", cx + self.pos + SW / 2 + 10 + random.uniform(-10, 10), by - 22,
                                   random.uniform(-8, 8), random.uniform(-45, -25), 1.0)
                    else:
                        self.spawn("spark", cx + self.pos + SW / 2 + 22, by - 10,
                                   math.cos(a) * 70, math.sin(a) * 70, 0.5)
            elif ph < 0.6:
                self.landed = False
            props.append("hammer")
        elif act == "reading" and variant == "magnifier":   # inspects every line with a magnifier
            sweep = math.sin(t * 1.6)
            eye_dx, eye_dy = sweep * 2.5, 1
            arm_r = -4 + sweep * 2
            dy = -abs(math.sin(t * 3)) * 1
            self.lens = sweep
            props.append("magnifier")
        elif act == "reading":
            eye_dy = 2
            eye_dx = -2 + ((t * 0.7) % 1) * 4
            props.append("book")
        elif act == "groove":
            sx = 1 + math.sin(t * 8) * 0.04
            dy = -abs(math.sin(t * 4)) * 5
            eye = "happy"
            step = int(t * 4 / math.pi) % 2
            props.append("headphones")
            if self.emit <= 0:
                side = random.choice((-1, 1))
                self.spawn("note", cx + self.pos + side * (SW / 2 + 4), by - SH, side * 18, -30, 1.5)
                self.emit = 0.5
        elif act == "juggling":
            eye_dy = -2
            arm_l = -5 if math.sin(t * 8) > 0 else 1
            arm_r = 1 if math.sin(t * 8) > 0 else -5
            props.append("balls")
        elif act == "held":                     # dangling from the mouse
            vx, vy = self._vel
            rot = max(-0.45, min(0.45, -vx / 2200))           # swings behind the movement
            up = max(0.0, min(1.0, -vy / 1500))
            down = max(0.0, min(1.0, vy / 1500))
            sy, sx = 1 + 0.18 * up - 0.12 * down, 1 - 0.08 * up + 0.1 * down
            arm_l = arm_r = -9 + math.sin(t * 16) * 2
            step = int(t * 10) % 2                            # little legs kicking
            eye = "happy" if up > 0.3 else ("scared" if down > 0.3 or abs(vx) > 1200 else "open")
            eye_dx, eye_dy = max(-2, min(2, vx / 600)), max(-2, min(2, vy / 600))
            dy = -4 + math.sin(t * 6) * 1.5
            if (abs(vx) + abs(vy) > 1200) and self.emit <= 0:
                self.spawn("drop", cx + self.pos + random.choice((-1, 1)) * (SW / 2 - 4), by - SH + 8,
                           -vx / 60, -vy / 60 - 10, 0.6)
                self.emit = 0.12
        elif act == "dizzy":                    # shaken too hard: stars around the head
            left = self.dizzy_until - now
            rot = math.sin(t * 5) * 0.18
            self.pos += math.sin(t * 5) * 0.6
            eye = "x" if left > 1.0 else "closed"
            arm_l, arm_r = math.sin(t * 5) * 4, -math.sin(t * 5) * 4
            if self.emit <= 0:
                a = t * 7
                # a halo above the head (and the hat); particles get pulled toward the
                # center by PART_REACH, so the offsets are spread out to make up for it
                lift = (min(self.hat_top(), -27) - 10) / PART_REACH
                self.spawn("star", cx + self.pos + math.cos(a) * 24 / PART_REACH,
                           by - SH / 2 + lift + math.sin(a) * 4 / PART_REACH,
                           0, 0, 0.25, col=(1.0, 0.85, 0.3))
                self.emit = 0.06
        elif act == "land":                     # put down: squash and bounce
            q = 1 - (self.land_until - now) / 0.6
            bump = math.sin(min(q, 1.0) * math.pi)
            sy, sx = 1 - 0.22 * bump * (1 - q), 1 + 0.16 * bump * (1 - q)
            eye = "happy"
            if q < 0.08 and self.emit <= 0:
                for i in (-1, 1):
                    self.spawn("dust", cx + self.pos + i * SW / 2, by, i * 30, -8, 0.5)
                self.emit = 0.3
        elif act == "error":
            eye = "x"
            self.pos += math.sin(t * 50) * 1.2
            sy = 0.95
            props.append("err")
            if self.emit <= 0:
                self.spawn("dust", cx + self.pos + random.uniform(-15, 15), by - SH, 0, -25, 1.0)
                self.emit = 0.15
        elif act == "alarm":                     # a limit is getting close
            dy = -abs(math.sin(t * 9)) * 7
            arm_l = arm_r = -9 + math.sin(t * 18) * 3
            eye = "scared"
            self.pos += math.sin(t * 40) * 0.8
            props.append("err")
            if self.emit <= 0:
                self.spawn("drop", cx + self.pos + SW / 2 - 6, by - SH + 6 + dy, 14, -16, 0.8)
                self.emit = 0.25
        elif act == "notification":
            dy = -abs(math.sin(t * 7)) * 6
            arm_l = arm_r = -8 + math.sin(t * 14) * 3
            eye = "scared"
            props.append("bang")
        elif act == "sweeping":
            self.pos += self.dir * 35 * dt
            if abs(self.pos) > lim * 0.7:
                self.pos = math.copysign(lim * 0.7, self.pos)
                self.dir *= -1
            step = int(t * 8 / math.pi) % 2
            props.append("broom")
            if self.emit <= 0:
                self.spawn("dust", cx + self.pos + self.dir * (SW / 2 + 14), by, self.dir * 30, -10, 0.6)
                self.emit = 0.12
        elif act == "happy" and variant == "dance":     # victory dance
            rot = math.sin(t * 8) * 0.2
            dy = -abs(math.sin(t * 8)) * 7
            arm_l = -7 if math.sin(t * 8) > 0 else 1
            arm_r = 1 if math.sin(t * 8) > 0 else -7
            step = int(t * 8 / math.pi) % 2
            eye = "happy"
            if self.emit <= 0:
                side = random.choice((-1, 1))
                self.spawn("note", cx + self.pos + side * (SW / 2 + 6), by - SH, side * 18, -35, 1.4)
                self.spawn("conf", cx + self.pos + random.uniform(-40, 40), by - SH - 10,
                           random.uniform(-30, 30), random.uniform(-80, -30), 1.4,
                           col=random.choice(PALETTES.get(costume, CONFETTI)), spin=random.uniform(0, 6))
                self.emit = 0.3
        elif act == "happy" and variant == "fireworks":  # fireworks behind Clawdy
            eye, arm_l, arm_r = "happy", -8, -8
            dy = -abs(math.sin(t * 3)) * 3
            if self.emit <= 0:
                ox, oy = cx + random.uniform(-45, 45), by - SH - random.uniform(10, 30)
                col = random.choice(PALETTES.get(costume, CONFETTI))
                for i in range(14):
                    a = i * math.pi / 7
                    self.spawn("fw", ox, oy, math.cos(a) * 85, math.sin(a) * 85, 1.1, col=col)
                self.emit = 0.45
        elif act == "happy":
            q = (t * 2.2) % 1
            dy = -math.sin(q * math.pi) * 22 * HOP
            arm_l = arm_r = -7
            eye = "happy"
            tuck = q > 0.1
            if self.emit <= 0:
                pal = PALETTES.get(costume, CONFETTI)
                for _ in range(4):
                    kind = "star" if costume in ("witch", "santa") else "conf"
                    self.spawn(kind, cx + self.pos + random.uniform(-40, 40), by - SH - 10,
                               random.uniform(-40, 40), random.uniform(-90, -30), 1.6,
                               col=random.choice(pal), spin=random.uniform(0, 6))
                if costume == "santa":
                    self.spawn("snow", cx + random.uniform(-60, 60), 20, 0, 25, 3.0, ph=random.uniform(0, 6))
                self.emit = 0.15

        if costume == "elf" and act in ("jump", "flip", "dance", "wave"):   # the bell on the hat swings
            self.part_fx["head"] = (math.sin(t * 20) * 0.8, 0, math.sin(t * 20) * 0.05)
        if costume in character.XMAS and act in ("look", "sleep", "stretch") and self.emit <= 0 and random.random() < 0.4:
            self.spawn("puff", cx + self.pos + self.dir * 8, by - SH * 0.45, self.dir * 14, -8, 0.8)   # cold breath
            self.emit = 1.6

        if eye == "open":
            ph = t % 4.3                               # blinks: now and then a double one
            if ph < 0.11 or (0.26 < ph < 0.37 and int(t // 4.3) % 3 == 0):
                eye = "closed"
        if panic and not work:
            self.pos += math.sin(t * 45) * 0.6
        if top >= 70 and not work and self.emit <= 0 and act not in ("dance", "wave", "sleep", "run"):
            self.spawn("drop", cx + self.pos + SW / 2 - 6, by - SH + 6 + dy, 10, -10, 0.9)
            self.emit = 0.5

        props = [THEMED.get((costume, pr), pr) for pr in props]
        self.fly_dy = dy
        if costume in SPOOKY and now - self._bat_at > 7:      # a bat now and then
            self._bat_at = now + random.uniform(0, 4)
            d = random.choice((-1, 1))
            self.spawn("bat", cx - d * 95, random.uniform(28, 60), d * 75, 0, 2.6,
                       ph=random.uniform(0, 6))
        elif costume in character.XMAS and random.random() < dt * 3:  # snow
            self.spawn("snow", cx + random.uniform(-75, 75), 18, random.uniform(-6, 6), 20, 4.5,
                       ph=random.uniform(0, 6))

        if self.pet:                            # the pet's window does the moving: drawn off-centre,
            self.pos = 0.0                      # it would be cut by its own edges
        bx = cx + self.pos
        if time.time() < getattr(self, "shake_until", 0):      # a saber clash nearby: a little shake
            bx += random.uniform(-1.5, 1.5)
        k = max(0.3, 1 + dy / 60)
        self.shadow(bx, by + 3, SW / 2 * k * sx, 3.5, 0.35 * k)   # contact shadow, lighter when airborne
        # follow-through: whatever sits on the head lags behind sudden moves
        if "head" not in self.part_fx and self._motion and not self.away:
            ppos, pdy, pt = self._motion
            el = max(1e-3, t - pt)
            if el < 0.2:
                vx, vy = (self.pos - ppos) / el, (dy - pdy) / el
                lag = lambda v, m: max(-m, min(m, -v * 0.014))
                if abs(vx) > 8 or abs(vy) > 8:
                    self.part_fx["head"] = (lag(vx, 2.5), lag(vy, 2.0), max(-0.1, min(0.1, -vx * 0.0009)))
        self._motion = (self.pos, dy, t)

        xf = Xform(bx, by + dy - SH / 2 * sy, sx, sy, rot)   # anchored at the feet
        if self.batform:
            self.draw_big_bat(bx, by + dy - SH / 2, t)
        else:
            self.draw_costume(xf, costume, "back", t, glow, eye, eye_dx)
            self.draw_sprite(xf, arm_l, arm_r, eye, eye_dx, eye_dy, step, tuck)
            self.draw_costume(xf, costume, "front", t, glow, eye, eye_dx)
        self.draw_props(props, bx, by, by + dy - SH, t, arm_r)
        self.draw_crew(cx, by, t)
        self._center = (bx, by + dy - SH / 2)
        self.draw_parts(dt, t)

    def update_crew(self, active, now):
        """Sessions working besides the main one get a mini Clawdy each (they pop in and out)."""
        working = [(sid, st, ts) for sid, st, ts in active if st in WORKING]
        if len(working) >= 2:
            working.sort(key=lambda a: (-PRIO[a[1]], -a[2]))
            others = working[1:]                   # the first one is who the big Clawdy acts out
        else:
            others = []
        seen = set()
        for sid, st, _ in others:
            seen.add(sid)
            e = self.crew.setdefault(sid, {"born": now, "popped": False})
            e["state"], e["gone"] = st, None
        for sid, e in list(self.crew.items()):
            if sid not in seen:
                if e.get("gone") is None:
                    e["gone"] = now
                elif now - e["gone"] > 0.6:
                    del self.crew[sid]

    def draw_crew(self, cx, by, t):
        """Mini Clawdys beside the big one, one per other working session, in a little wave."""
        if not self.crew or self.demo and not self.crew:
            return
        now = time.time()
        slots = [-44, 44, -64, 64] if self.pet else [-44, 44]
        MS = 0.38
        shown = list(self.crew.items())
        duel = self.costume() in character.SABERS and len([e for _, e in shown if e.get("gone") is None]) >= 2
        hands = []
        for i, (sid, e) in enumerate(shown[:len(slots)]):
            age = now - e["born"]
            s = MS * (0.5 + 0.5 * ease(clamp(age / 0.3)) + 0.18 * math.sin(clamp(age / 0.45) * math.pi))   # pops in
            if e.get("gone") is not None:
                s *= max(0.0, 1 - (now - e["gone"]) / 0.4)
            if s < 0.03:
                continue
            ph = i * 0.9
            state = e["state"]
            x, feet = cx + slots[i], by + 2
            if duel and i < 2:                     # a duelist: the choreography moves it
                hands.append(self.draw_duelist(i, cx, feet, s, t))
                if not e["popped"]:
                    e["popped"] = True
                continue
            hop = abs(math.sin(t * 5 + ph)) * (3.5 if state in ("building", "juggling", "groove") else 1.2)
            arm = -6 + math.sin(t * 12 + ph) * 3 if state == "typing" else (-3 if state == "reading" else 0.0)
            step = int(t * 6 + ph) % 2 if state in ("building", "sweeping") else None
            xf = Xform(x, feet - hop - SH / 2 * s, s, s, math.sin(t * 3 + ph) * 0.06)
            self.draw_costume(xf, None, "back", t, 0.6, "happy", 0)
            self.draw_sprite(xf, arm, arm, "happy", 0, 0, step, False)
            self.draw_costume(xf, None, "front", t, 0.6, "happy", 0)
            top = feet - hop - (27 - min(self.hat_top(), -27) + 27) * s
            if state == "thinking" and int(t * 2 + ph) % 2:
                self.text(x, top - 5, "…", hx(TXT), 6, bold=True, anchor="center")
            if not e["popped"]:                    # arrival: a puff and a ring of sparks
                e["popped"] = True
                for j in range(8):
                    a = j * math.pi / 4
                    self.spawn("puff", x + math.cos(a) * 8, feet - SH * MS / 2 + math.sin(a) * 6,
                               math.cos(a) * 45, math.sin(a) * 35, 0.5)
                    self.spawn("spark", x, feet - SH * MS / 2, math.cos(a) * 70, math.sin(a) * 55 - 20, 0.5)
            if e.get("gone") is not None and not e.get("waved"):   # leaving: confetti
                e["waved"] = True
                for j in range(10):
                    self.spawn("conf", x, feet - SH * MS / 2, random.uniform(-60, 60), random.uniform(-90, -30), 0.9,
                               col=random.choice(CONFETTI), spin=random.uniform(0, 6))
        if len(hands) == 2:
            self.draw_duel(hands, t)
        extra = len(shown) - len(slots)
        if extra > 0:
            self.text(cx + slots[-1], by - SH * MS - 16, "+%d" % extra, hx(ORANGE), 6, bold=True, anchor="center")

    # the duel: (name, seconds). Sides swap twice (the bladelock circle and the leap), so each
    # round ends with both back where they started.
    DUEL = [("approach", 0.7), ("flurry", 1.6), ("circle", 1.0), ("push", 0.9), ("throw", 1.3),
            ("leap", 1.0), ("sweep", 0.8), ("pirouette", 0.9), ("power", 1.0), ("salute", 1.0)]
    DUEL_T = sum(d for _, d in DUEL)

    def duel_poses(self, u):
        """Both duelists at time u of the round: [dict(x, lift, rot, spin, ang, eye, sy, hand,
        thrown)] for left-starting (0) and right-starting (1). x is from the centre; ang is the
        blade from vertical, positive towards the one each faces; hand False = the saber is away
        (thrown); thrown = (x, y offset, spin angle) of a flying saber."""
        ease_ = lambda q: q * q * (3 - 2 * q)
        name, q, t0 = None, 0.0, 0.0
        for n, d in self.DUEL:
            if u < t0 + d:
                name, q = n, (u - t0) / d
                break
            t0 += d
        else:
            name, q = "salute", 1.0
        P = [dict(x=-44.0, lift=0.0, rot=0.0, spin=1.0, ang=0.3, eye="open", sy=1.0, hand=True, thrown=None),
             dict(x=44.0, lift=0.0, rot=0.0, spin=1.0, ang=0.3, eye="open", sy=1.0, hand=True, thrown=None)]
        L, R = P
        if name == "approach":                       # run in
            e = ease_(q)
            L["x"], R["x"] = -44 + 26 * e, 44 - 26 * e
            L["lift"] = R["lift"] = abs(math.sin(q * 9)) * 2
            L["ang"] = R["ang"] = 0.3 + 0.5 * e
        elif name == "flurry":                       # six quick blows, alternating, high and low
            k = q * 6
            beat, b = int(k), k % 1
            for j, me in enumerate(P):
                attacking = (beat % 2 == 0) == (j == 0)
                high = beat % 3 != 1
                side = -1 if j == 0 else 1
                if attacking:
                    lunge = math.sin(min(1.0, b / 0.5) * math.pi)
                    me["x"] = side * (18 - 6 * lunge)
                    me["ang"] = (-0.5 + 2.1 * min(1.0, b / 0.45)) if high else (2.4 - 1.0 * min(1.0, b / 0.45))
                else:
                    me["x"] = side * (18 + 2 * math.sin(b * math.pi))
                    me["ang"] = 0.75 if high else 1.95
                    me["sy"] = 0.96 if not high else 1.0
        elif name == "circle":                       # locked blades, circling round: they swap sides
            th = math.pi * ease_(q)
            r = 14
            L["x"], R["x"] = -r * math.cos(th), r * math.cos(th)
            L["lift"] = R["lift"] = math.sin(th) * 4
            L["ang"] = R["ang"] = 0.95
            L["eye"] = R["eye"] = "scared"
        elif name == "push":                         # (sides swapped) the right one, now left, pushes
            L["x"] = 14 + 26 * ease_(min(1.0, q * 1.5))  # the pushed one slides away, to the right
            L["sy"], L["ang"], L["eye"] = 0.94, 1.6, "scared"
            R["x"] = -14
            R["ang"] = -0.4                              # the saber held back, the other hand pushes
            R["push"] = q < 0.45
        elif name == "throw":                        # the far one throws its saber; the other ducks
            L["x"], R["x"] = 40, -14
            L["hand"] = False
            out_ = math.sin(q * math.pi)
            sx_ = 40 - 54 * out_ - 6 * out_ * out_
            L["thrown"] = (sx_, -6 - math.sin(q * 2 * math.pi) * 6, q * 30)
            L["ang"] = 0.6
            R["sy"] = 0.62 if 0.25 < q < 0.75 else 1.0   # ducks under it
            R["ang"] = 1.9
            R["eye"] = "scared" if 0.25 < q < 0.75 else "open"
        elif name == "leap":                         # the near one leaps right over: sides swap back
            R["x"] = -14 + 46 * ease_(q)
            R["lift"] = math.sin(q * math.pi) * 34
            R["rot"] = q * 2 * math.pi
            R["ang"] = 0.2
            L["x"] = 40 - 58 * ease_(q)
            L["ang"] = 0.5 + q * 0.6
        elif name == "sweep":                        # a low sweep; the other jumps over the blade
            L["x"], R["x"] = -18, 30 - 12 * ease_(min(1.0, q * 2))
            L["ang"], L["sy"] = 2.5 - 1.6 * q, 0.85
            R["lift"] = math.sin(min(1.0, q * 1.3) * math.pi) * 18
            R["ang"] = 0.4
        elif name == "pirouette":                    # both spin, blades swinging round
            for j, me in enumerate(P):
                side = -1 if j == 0 else 1
                me["x"] = side * (18 + math.sin(q * math.pi) * 4)
                me["spin"] = math.cos(q * 4 * math.pi + j)
                me["ang"] = 1.2 + math.sin(q * 4 * math.pi) * 1.1
                me["lift"] = abs(math.sin(q * 2 * math.pi)) * 6
        elif name == "power":                        # run in, one huge clash, knocked back
            if q < 0.45:
                e = ease_(q / 0.45)
                L["x"], R["x"] = -30 + 18 * e, 30 - 18 * e
                L["ang"] = R["ang"] = -0.6 + 1.6 * e
            else:
                e = ease_((q - 0.45) / 0.55)
                L["x"], R["x"] = -12 - 22 * e, 12 + 22 * e
                L["lift"] = R["lift"] = math.sin(e * math.pi) * 8
                L["rot"], R["rot"] = -0.4 * math.sin(e * math.pi), 0.4 * math.sin(e * math.pi)
                L["ang"] = R["ang"] = 0.3
                L["eye"] = R["eye"] = "scared"
                if q < 0.5:
                    L["big"] = True
        else:                                        # back to their places, a salute
            e = ease_(q)
            L["x"], R["x"] = -34 - 10 * e, 34 + 10 * e
            L["ang"] = R["ang"] = 0.0 if q > 0.4 else 0.4
            L["eye"] = R["eye"] = "happy" if q > 0.4 else "open"
        return P

    def draw_duelist(self, i, cx, feet, s, t):
        u = t % self.DUEL_T
        P = self.duel_poses(u)
        me, other = P[i], P[1 - i]
        d = 1 if other["x"] >= me["x"] else -1        # faces the other one
        x = cx + me["x"]
        sy = me["sy"]
        xf = Xform(x, feet - me["lift"] - SH / 2 * s * sy, s * me["spin"] * d, s * sy, me["rot"] * d)
        eye = me["eye"]
        moving = abs(me["x"] - self._duel_last.get(i, me["x"])) > 0.3 and me["lift"] < 2
        self._duel_last[i] = me["x"]
        self.draw_costume(xf, None, "back", t, 0.6, eye, 0)
        self.draw_sprite(xf, -2, -7 if me["hand"] else -2, eye, 1.5, 0, int(t * 10) % 2 if moving else None,
                         me["lift"] > 4)
        self.draw_costume(xf, None, "front", t, 0.6, eye, 0)
        hx_, hy_ = xf.pt(SW / 2 + 1, -SH * 0.12)
        if me.get("push"):                           # a push of the mind: ripples from the open hand
            if self.emit <= 0:
                self.spawn("ripple", hx_ + d * 4, hy_, d * 70, 0, 0.45)
                self.emit = 0.08
        thrown = None
        if me["thrown"]:
            tx_, ty_, a_ = me["thrown"]
            thrown = (cx + tx_, feet - SH * s * 0.6 + ty_, a_)
        if me.get("big"):
            self._duel_big = True
        return (hx_, hy_, d * (1 if me["spin"] >= 0 else -1), s, me["ang"] + me["rot"], me["hand"], thrown)

    def draw_duel(self, hands, t):
        """The blades: a glow, a white core and a fading arc behind fast swings; where they
        meet, a flash, a star, a ring and a spray of sparks, and a little shake."""
        own = character.SABERS[self.costume()]
        other = "#ff3b3b" if own != "#ff3b3b" else "#5ad0ff"
        segs = []
        trails = getattr(self, "_duel_trails", None)
        if trails is None:
            trails = self._duel_trails = [[], []]
        for j, (hx_, hy_, d, s, ang, in_hand, thrown) in enumerate(hands):
            L = 30 * s / 0.38 * 0.62
            if not in_hand and thrown:               # the saber flies, spinning
                cxs, cys, spin_ = thrown
                ca, sa = math.cos(spin_), math.sin(spin_)
                hx_, hy_ = cxs - sa * L / 2, cys + ca * L / 2
                tx, ty = cxs + sa * L / 2, cys - ca * L / 2
                bx_, by_ = hx_, hy_
            else:
                tx, ty = hx_ + d * math.sin(ang) * L, hy_ - math.cos(ang) * L
                bx_, by_ = hx_ + d * math.sin(ang) * 4, hy_ - math.cos(ang) * 4
            col = own if j == 0 else other
            glow = tuple(int(col[k:k + 2], 16) / 255 for k in (1, 3, 5))
            tr_ = trails[j]
            tr_.append((bx_, by_, tx, ty))
            del tr_[:-4]
            bright = tuple(min(1, c + 0.35) for c in glow)
            for n in range(len(tr_) - 1):                            # a thin slash arc, only on fast swings
                ex0, ey0 = tr_[n][2], tr_[n][3]
                ex1, ey1 = tr_[n + 1][2], tr_[n + 1][3]
                if math.hypot(ex1 - ex0, ey1 - ey0) > 4:
                    w_ = 1.2 + n
                    self.line((ex0, ey0, ex1, ey1), hx(bright, 0.35 + 0.2 * n), self.lw(w_))
            self.line((hx_, hy_, bx_, by_), hx((0.62, 0.64, 0.70)), self.lw(3.5))           # the hilt
            self.line((bx_, by_, tx, ty), hx(glow, 0.40), self.lw(7))
            self.line((bx_, by_, tx, ty), hx(glow, 0.75), self.lw(4.5))
            self.line((bx_, by_, tx, ty), hx(tuple(min(1, c + 0.6) for c in glow)), self.lw(2))
            segs.append((bx_, by_, tx, ty))
        p = self._seg_cross(segs[0], segs[1])
        big = getattr(self, "_duel_big", False)
        self._duel_big = False
        if p and (self.emit <= 0 or big and not getattr(self, "_big_done", False)):   # the blades meet
            mx, my = p
            self.spawn("flare", mx, my, 0, 0, 0.55 if big else 0.32)
            if big:
                self._big_done = True
                self.spawn("flare", mx, my, 0, 0, 0.8)
                self.shake_until = time.time() + 0.35
            for _ in range(22 if big else 10):
                a = random.uniform(0, 2 * math.pi)
                v = random.uniform(40, 120)
                self.spawn("spark", mx, my, math.cos(a) * v, math.sin(a) * v - 30, 0.4)
            if not big:
                self.shake_until = time.time() + 0.12
            self.emit = 0.16
        if not big:
            self._big_done = False

    @staticmethod
    def _seg_cross(a, b):
        """The point where two segments cross, or None."""
        x1, y1, x2, y2 = a
        x3, y3, x4, y4 = b
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-6:
            return None
        t_ = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        u_ = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / den
        if 0 <= t_ <= 1 and 0 <= u_ <= 1:
            return x1 + t_ * (x2 - x1), y1 + t_ * (y2 - y1)
        return None

    def draw_intro(self, cx, by, it, dt, t):
        """Clawdy walks in with a ball, throws it on the floor and the rings fill up.
        Returns False once the intro is over."""
        if it > INTRO_END:
            return False
        costume = self.costume()
        sx = sy = 1.0
        dy = rot = 0.0
        arm_l = arm_r = -9.0
        eye, step, tuck = "open", None, False
        throw_at = INTRO_WALK + INTRO_WIND
        if it < INTRO_WALK:                                  # walk in from the left
            k = it / INTRO_WALK
            self.pos = lerp(-58, 0, 1 - (1 - k) ** 2)
            self.dir = 1
            step = int(t * 12 / math.pi) % 2
            dy = -abs(math.sin(t * 12)) * 2.5
        elif it < throw_at:                                  # wind up
            self.pos = 0.0
            q = (it - INTRO_WALK) / INTRO_WIND
            sy, sx = 1 - 0.12 * q, 1 + 0.06 * q
            arm_l = arm_r = -9 - 3 * q
        else:                                                # thrown: arms down, happy
            self.pos = 0.0
            q = min(1.0, (it - throw_at) / 0.15)
            arm_l = arm_r = lerp(-12, 2, q)
            sy = 1 + 0.06 * math.sin(min(1.0, (it - throw_at) / 0.3) * math.pi)
            eye = "happy" if self.fill_t0 else "open"
        bx = cx + self.pos
        self.oval(bx, by + 3, SW / 2, 3.5, hx((0, 0, 0), 0.35))
        xf = Xform(bx, by + dy - SH / 2 * sy, sx, sy, rot)
        self.draw_costume(xf, costume, "back", t, 0.6, eye, 0)
        self.draw_sprite(xf, arm_l, arm_r, eye, 0, -1, step, tuck)
        self.draw_costume(xf, costume, "front", t, 0.6, eye, 0)
        top_y = by + dy - SH * sy
        hat = (-self.hat_top() - 27) * 0.8
        R = 11
        if it < throw_at:                                    # carried above the head
            self.ball = None
            self.draw_ball(bx, top_y - hat - R - 2 + (3 * (it - INTRO_WALK) / INTRO_WIND if it > INTRO_WALK else 0), R, t)
        else:
            b = self.ball
            if b is None:
                b = self.ball = {"x": bx, "y": top_y - hat - R - 2, "vx": 60.0, "vy": 120.0, "hits": 0, "spin": 0.0}
            b["vy"] += 900 * dt
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            b["spin"] += b["vx"] * dt / R
            if b["y"] > by - R and b["vy"] > 0:              # bounce on the floor
                b["y"] = by - R
                b["vy"] *= -0.55
                b["vx"] *= 0.92
                b["hits"] += 1
                if b["hits"] == 1:
                    self.fill_t0 = time.time()
                    for i in range(9):
                        a = math.pi + i * math.pi / 8
                        self.spawn("spark", b["x"], by - 2, math.cos(a) * 80, math.sin(a) * 60, 0.6)
                if abs(b["vy"]) < 40:
                    b["vy"] = 0.0
            fade = clamp((INTRO_END - it) / 0.25)      # it rolls out behind the rings
            self.draw_ball(b["x"], b["y"], R, b["spin"], fade)
        self._center = (bx, by - SH / 2)
        self.draw_parts(dt, t)
        return True

    def draw_ball(self, x, y, r, spin, a=1.0):
        """A beach ball in the usage colors."""
        cols = [(0.45, 0.78, 0.45), (0.95, 0.70, 0.25), (0.90, 0.30, 0.25)]
        self.oval(x, y, r, r, hx((0.97, 0.95, 0.92), a))
        bf = Xform(x, y, 1, 1, spin)
        for i, col in enumerate(cols):
            a0 = i * 2 * math.pi / 3
            pts = [bf.pt(0, 0)] + [bf.pt(math.cos(a0 + j * 0.35) * r * 0.95, math.sin(a0 + j * 0.35) * r * 0.95)
                                   for j in range(4)]
            self.poly(pts, hx(col, a))
        self.oval(x, y, 2.5, 2.5, hx((0.97, 0.95, 0.92), a))
        self.oval(x - r * 0.4, y - r * 0.45, 2.5, 2, hx((1, 1, 1), 0.8 * a))

    def skin_paths(self, ch):
        """The images painted onto the body itself: the body part, then a whole skin on top."""
        out = []
        if ch.get("body"):
            out.append(character.part_now("body", ch["body"]))
        if ch.get("skin"):
            out.append(os.path.join(character.skins_folder(), ch["skin"] + ".png"))
        return out

    def body_paint(self, ch):
        """{(row, col): [(dx, dy, w, h, color)]}: the costume's pixels that sit on Clawdy's body,
        arms and legs, so they move with them (no second body showing underneath)."""
        paint = {}
        for path in self.skin_paths(ch):
            for cell, subs in self.skins.skin(path, BODY_CELLS)[0].items():
                paint.setdefault(cell, []).extend(subs)
        return paint

    def draw_sprite(self, xf, arm_l, arm_r, eye, eye_dx, eye_dy, step, tuck, ch=None):
        pal = self.body_palette(ch)
        dark = pal["eye"]
        paint = self.body_paint(ch or self.character_now())
        x0, y0 = -SW / 2, -SH / 2
        runs = []
        for key, role, r0, c0, r1, c1 in BLOCKS:
            x, y = x0 + c0 * PX, y0 + r0 * PX
            w, h = (c1 - c0 + 1) * PX, (r1 - r0 + 1) * PX
            if key.startswith("leg"):
                if tuck or (step is not None and (key in ("leg0", "leg2")) == bool(step)):
                    y -= 3
            elif key == "arm_l":
                y += arm_l
            elif key == "arm_r":
                y += arm_r
            runs.append((x, y, w, h, pal[role]))
            if paint:
                for r in range(r0, r1 + 1):
                    for c in range(c0, c1 + 1):
                        for dx, dy, pw, ph, col in paint.get((r, c), ()):
                            runs.append((x + (c - c0) * PX + dx, y + (r - r0) * PX + dy, pw, ph, col))
        self.blocks(xf, runs)

        E = 2 * PX                                   # an eye: one old cell wide, two tall
        for r, c in EYES:
            if paint and any((r + j, c + i) in paint for j in range(2) for i in range(2)):
                continue                             # a mask covers this eye (its upper half): it brings its own
            x, y = x0 + c * PX, y0 + r * PX
            ex = x + eye_dx
            if eye == "open":
                self.px_rect(xf, ex, y + eye_dy, dark, E, 2 * E)
                self.px_rect(xf, ex + 1, y + eye_dy + 1, pal["glint"], 2, 2)       # a glint of light
            elif eye == "scared":
                self.poly([xf.pt(ex - 1, y - 2), xf.pt(ex + E + 1, y - 2),
                           xf.pt(ex + E + 1, y + 2 * E + 2), xf.pt(ex - 1, y + 2 * E + 2)], dark)
                self.px_rect(xf, ex + 1, y + 1, pal["glint"], 2, 2)
            elif eye == "closed":
                self.poly([xf.pt(x - 1, y + E + 3), xf.pt(x + E + 1, y + E + 3),
                           xf.pt(x + E + 1, y + E + 5), xf.pt(x - 1, y + E + 5)], dark)
            elif eye == "happy":                        # ^ ^ eyes
                for ox, oy in ((-2, 5), (1, 2), (5, 5)):
                    self.poly([xf.pt(x + ox, y + oy), xf.pt(x + ox + 3, y + oy),
                               xf.pt(x + ox + 3, y + oy + 3), xf.pt(x + ox, y + oy + 3)], dark)
            elif eye == "x":                            # X eyes
                for ox, oy in ((0, 0), (4, 0), (2, 3), (0, 6), (4, 6)):
                    self.poly([xf.pt(x - 1 + ox, y + 1 + oy), xf.pt(x + 2 + ox, y + 1 + oy),
                               xf.pt(x + 2 + ox, y + 4 + oy), xf.pt(x - 1 + ox, y + 4 + oy)], dark)

    def draw_big_bat(self, x, y, t):
        """The vampire in bat form."""
        f = math.sin(t * 14)
        rim, body = hx((0.62, 0.55, 0.72)), hx((0.22, 0.17, 0.28))
        for c, grow in ((rim, 3), (body, 0)):        # light rim first, then the body
            g = grow
            self.poly([(x - 8, y - 4), (x - 44 - g, y - 12 - 16 * f - g), (x - 34, y + 6 + g),
                       (x - 24, y + 2), (x - 14, y + 10 + g)], c)
            self.poly([(x + 8, y - 4), (x + 44 + g, y - 12 - 16 * f - g), (x + 34, y + 6 + g),
                       (x + 24, y + 2), (x + 14, y + 10 + g)], c)
            self.oval(x, y + 2, 12 + g, 13 + g, c)
            self.poly([(x - 10, y - 8), (x - 9 - g, y - 21 - g), (x - 2, y - 10)], c)    # ears
            self.poly([(x + 10, y - 8), (x + 9 + g, y - 21 - g), (x + 2, y - 10)], c)
        red = hx((1.0, 0.25, 0.25))
        self.rect(x - 6, y - 2, 4, 4, red)
        self.rect(x + 2, y - 2, 4, 4, red)
        white = hx((0.97, 0.97, 0.97))
        self.poly([(x - 4, y + 6), (x - 1, y + 6), (x - 2.5, y + 10)], white)
        self.poly([(x + 1, y + 6), (x + 4, y + 6), (x + 2.5, y + 10)], white)

    def draw_costume(self, xf, c, layer, t, glow, eye, eye_dx, ch=None):
        """The character's layers (parts and skins, as PNG rectangles) share Clawdy's
        transform, so they jump, spin and squash with it. `c` is kept for callers."""
        ch = ch or self.character_now()
        for path in character.layers(ch, layer):
            slot = os.path.basename(os.path.dirname(path))
            fx = self.part_fx.get(slot) if ch is self.character_now() else None
            if layer == "front" and path in self.skin_paths(ch):
                fx = None                            # painted onto the body: it moves with the body, whole
            pxf = xf
            if fx:                                   # e.g. a hat trailing in the wind
                tx, ty = xf.pt(fx[0], fx[1])
                pxf = Xform(tx, ty, xf.sx, xf.sy, xf.rot + fx[2])
            if layer == "front" and path in self.skin_paths(ch):
                runs = self.skins.skin(path, BODY_CELLS)[1]      # only what sticks out of the body
            else:
                runs = self.skins.runs(path) or []
            self.blocks(pxf, runs)

    def blocks(self, xf, runs):
        """Many sprite blocks at once: one Tcl command instead of one call per block (a costume
        is a few hundred blocks a frame; the round trips were a third of a core)."""
        if not runs:
            return
        if xf.rot:                                   # turned blocks overlap a little: no seams between them
            ex, ey = 0.45 / max(0.05, abs(xf.sx)), 0.45 / max(0.05, abs(xf.sy))
            runs = [(x - ex, y - ey, bw + 2 * ex, bh + 2 * ey, col) for x, y, bw, bh, col in runs]
        if self._rec is not None:
            rec = self._rec
            if xf.rot:
                for x, y, bw, bh, col in runs:
                    rec.append(("polygon", [*xf.pt(x, y), *xf.pt(x + bw, y), *xf.pt(x + bw, y + bh), *xf.pt(x, y + bh)],
                                rgb(col)))
            else:
                for x, y, bw, bh, col in runs:
                    x0, y0 = xf.pt(x, y)
                    x1, y1 = xf.pt(x + bw, y + bh)
                    rec.append(("rectangle", [round(x0), round(y0), round(x1), round(y1)], rgb(col)))
            return
        w = self.canvas._w
        if xf.rot:
            data = " ".join("%.1f %.1f %.1f %.1f %.1f %.1f %.1f %.1f %s" % (*xf.pt(x, y), *xf.pt(x + bw, y),
                                                                            *xf.pt(x + bw, y + bh), *xf.pt(x, y + bh), col)
                            for x, y, bw, bh, col in runs)
            self.root.tk.eval("foreach {a b c d e f g h col} {%s} {%s create polygon $a $b $c $d $e $f $g $h -fill $col -width 0}"
                              % (data, w))
        else:
            parts = []
            for x, y, bw, bh, col in runs:
                x0, y0 = xf.pt(x, y)
                x1, y1 = xf.pt(x + bw, y + bh)
                parts.append("%d %d %d %d %s" % (round(x0), round(y0), round(x1), round(y1), col))
            self.root.tk.eval("foreach {a b c d col} {%s} {%s create rectangle $a $b $c $d -fill $col -width 0}"
                              % (" ".join(parts), w))

    def draw_props(self, props, bx, by, bt, t, arm_r):
        """Floating props are pulled towards Clawdy so the whole animation fits in
        the porthole; props it holds stay put."""
        cx, cy = bx, bt + SH / 2
        for pr in props:
            if self._rec is not None:
                start = len(self._rec)
                self.draw_prop(pr, bx, by, bt, t, arm_r)
                if pr in FAR_PROPS:
                    self.rec_transform(start, lambda x, y: ((x - cx) * REACH + cx, (y - cy) * REACH + cy))
                continue
            mark = self.canvas.create_line(0, 0, 0, 0)
            self.draw_prop(pr, bx, by, bt, t, arm_r)
            if pr in FAR_PROPS:
                for item in self.canvas.find_all():
                    if item > mark:
                        self.canvas.addtag_withtag("near", item)
                self.canvas.scale("near", cx, cy, REACH, REACH)
                self.canvas.dtag("near", "near")
            self.canvas.delete(mark)

    def draw_prop(self, pr, bx, by, bt, t, arm_r):
        props = (pr,)
        dark = hx((0.12, 0.11, 0.10))
        costume = self.costume()
        if pr == "crystal":                              # crystal ball
            ox, oy = bx + SW / 2 + 18, by - 26
            self.poly([(ox - 9, oy + 14), (ox + 9, oy + 14), (ox + 6, oy + 8), (ox - 6, oy + 8)],
                      hx((0.85, 0.65, 0.25)))
            self.oval(ox, oy - 4, 18, 18, hx((0.80, 0.66, 0.98)))
            self.oval(ox, oy - 4, 15, 15, hx((0.55, 0.38, 0.85)))
            for i in range(3):
                a = t * 3 + i * 2.1
                self.oval(ox + math.cos(a) * 7, oy - 4 + math.sin(a) * 6, 3, 3, hx((0.85, 0.80, 1.0)))
            self.oval(ox - 6, oy - 11, 3.5, 3, hx((1, 1, 1)))
            return
        if pr == "spellbook":                            # spellbook
            for side in (-1, 1):
                x = bx if side > 0 else bx - 20
                self.rect(x - 1, by - 27, 22, 18, hx((0.45, 0.25, 0.65)))
                self.rect(x + 1, by - 25, 18, 14, hx((0.97, 0.93, 0.80)))
                for i in range(3):
                    self.rect(x + 4, by - 22 + i * 4, 12, 1, hx((0.45, 0.25, 0.65), 0.6))
            self.rect(bx - 2, by - 28, 4, 20, hx((1.0, 0.85, 0.35)))      # golden spine
            return
        if pr == "cauldron":                             # bubbling cauldron
            ox, oy = bx + SW / 2 + 10, by - 10
            self.oval(ox, oy, 20, 13, hx((0.45, 0.40, 0.52)))
            self.oval(ox, oy, 18, 11, hx((0.18, 0.16, 0.20)))
            self.oval(ox, oy - 9, 16, 4, hx((0.40, 0.85, 0.35)))
            sx_, sy_ = bx + SW / 2 - 4, bt + 22 + arm_r
            self.line((sx_, sy_, ox - 4 + math.sin(t * 6) * 8, oy - 8), hx((0.55, 0.36, 0.20)), self.lw(3))
            return
        if pr == "gift":                                 # present in hand
            gx, gy = bx, by - 22 + math.sin(t * 4) * 1.5
            self.rect(gx - 16, gy, 32, 20, hx((0.86, 0.16, 0.16)))
            self.rect(gx - 3, gy, 6, 20, hx((0.22, 0.72, 0.32)))
            self.rect(gx - 16, gy + 7, 32, 5, hx((0.22, 0.72, 0.32)))
            self.poly([(gx, gy), (gx - 10, gy - 7), (gx - 8, gy + 1)], hx((0.22, 0.72, 0.32)))
            self.poly([(gx, gy), (gx + 10, gy - 7), (gx + 8, gy + 1)], hx((0.22, 0.72, 0.32)))
            return
        if pr == "broomfly":                             # flying broom, under Clawdy
            d = self.dir
            y = by + self.fly_dy - 2
            self.line((bx + d * 40, y - 6, bx - d * 36, y + 2), hx((0.62, 0.40, 0.22)), self.lw(4))
            self.poly([(bx - d * 34, y - 3), (bx - d * 52, y - 12), (bx - d * 56, y + 4),
                       (bx - d * 52, y + 14), (bx - d * 34, y + 7)], hx((0.92, 0.75, 0.35)))
            return
        for pr in props:
            if pr == "bubble":
                col = hx((0.95, 0.93, 0.90))
                self.oval(bx + SW / 2 - 2, bt - 2, 2.5, 2.5, col)
                self.oval(bx + SW / 2 + 6, bt - 10, 4, 4, col)
                self.oval(bx + SW / 2 + 28, bt - 28, 26, 15, col)
                for i in range(3):
                    on = int(t * 3) % 4 > i
                    self.oval(bx + SW / 2 + 18 + i * 10, bt - 28, 3, 3,
                              dark if on else hx((0.12, 0.11, 0.10), 0.3))
            elif pr == "laptop":
                self.rect(bx - 24, by - 26, 48, 18, hx((0.55, 0.56, 0.60)))
                self.oval(bx, by - 17, 3, 3, hx((0.60, 0.85, 1.0), 0.5 + 0.5 * abs(math.sin(t * 3))))
                self.rect(bx - 28, by - 8, 56, 5, hx((0.40, 0.41, 0.45)))
            elif pr == "shield":                            # on the left arm
                sx_, sy_ = bx - SW / 2 - 6, bt + 22
                for rr, col in ((13, (0.85, 0.19, 0.23)), (10, (1, 1, 1)), (7, (0.85, 0.19, 0.23)), (4.5, (0.18, 0.36, 0.85))):
                    self.oval(sx_, sy_, rr, rr, hx(col))
                pts = []
                for i in range(10):
                    a = -math.pi / 2 + i * math.pi / 5
                    r_ = 4 if i % 2 == 0 else 1.7
                    pts.append((sx_ + math.cos(a) * r_, sy_ + math.sin(a) * r_))
                self.poly(pts, hx((1, 1, 1)))
            elif pr == "saber":                             # a laser sword in the right hand
                col = character.SABERS.get(costume, "#5ad0ff")
                glow = tuple(int(col[i:i + 2], 16) / 255 for i in (1, 3, 5))
                hx0, hy0 = bx + SW / 2 - 2, bt + 24 + arm_r
                a = getattr(self, "saber_ang", -0.3)
                ex, ey = hx0 + math.sin(a) * 40, hy0 - math.cos(a) * 40
                mx, my = hx0 + math.sin(a) * 7, hy0 - math.cos(a) * 7
                self.line((hx0, hy0, mx, my), hx((0.55, 0.57, 0.62)), self.lw(4))
                self.line((mx, my, ex, ey), hx(glow, 0.45), self.lw(7))
                self.line((mx, my, ex, ey), hx(tuple(min(1, c + 0.55) for c in glow)), self.lw(3))
            elif pr == "holo":                              # a blue hologram of Clawdy, flickering
                g = 1.7
                ox, oy = bx + SW / 2 + 4, bt - 6
                if int(t * 14) % 7:
                    col = hx((0.45, 0.75, 1.0))
                    self.poly([(bx + SW * 0.15, bt + SH * 0.3), (ox - 9 * g, oy + 12 * g), (ox + 9 * g, oy + 12 * g)],
                              hx((0.45, 0.75, 1.0), 0.18))
                    self.rect(ox - 7 * g, oy - 4 * g, 14 * g, 10 * g, col)
                    self.rect(ox - 9 * g, oy, 2 * g, 3 * g, col)
                    self.rect(ox + 7 * g, oy, 2 * g, 3 * g, col)
                    for lx in (-5, -2, 2, 5):
                        self.rect(ox + lx * g, oy + 6 * g, 1 * g, 3 * g, col)
                    for ly in range(-4, 6, 2):
                        self.line((ox - 7 * g, oy + ly * g, ox + 7 * g, oy + ly * g), hx((0.2, 0.4, 0.7)), self.lw(0.6))
                    self.rect(ox - 4 * g, oy - 1 * g, 1.5 * g, 2.5 * g, hx((0.1, 0.2, 0.4)))
                    self.rect(ox + 2.5 * g, oy - 1 * g, 1.5 * g, 2.5 * g, hx((0.1, 0.2, 0.4)))
            elif pr == "blaster":                           # a white blaster
                ox, oy = bx + SW / 2 + 2, bt + 22 + arm_r
                self.rect(ox, oy - 4, 16, 5, hx((0.12, 0.12, 0.14)))
                self.rect(ox + 2, oy - 5, 9, 3, hx((0.92, 0.93, 0.95)))
                self.rect(ox + 3, oy + 1, 3, 5, hx((0.12, 0.12, 0.14)))
            elif pr == "wand":                              # a wand with a glowing tip
                hx0, hy0 = bx + SW / 2 - 2, bt + 22 + arm_r
                ex, ey = hx0 + 14, hy0 - 12
                self.line((hx0, hy0, ex, ey), hx((0.42, 0.26, 0.14)), self.lw(2.5))
                self.oval(ex, ey, 2.5, 2.5, hx((1.0, 0.95, 0.7)))
            elif pr == "mjolnir":                           # in the right hand, angle self.hammer
                hx0, hy0 = bx + SW / 2 - 4, bt + 22 + arm_r
                th = self.hammer
                ex, ey = hx0 + math.sin(th) * 26, hy0 - math.cos(th) * 26
                self.line((hx0, hy0, ex, ey), hx((0.45, 0.30, 0.18)), self.lw(3))
                hd = Xform(ex, ey, 1, 1, th)
                self.poly([hd.pt(-11, -7), hd.pt(11, -7), hd.pt(11, 6), hd.pt(-11, 6)], hx((0.62, 0.66, 0.74)))
                self.poly([hd.pt(-11, -7), hd.pt(11, -7), hd.pt(11, -3), hd.pt(-11, -3)], hx((0.80, 0.84, 0.90)))
            elif pr == "hammer":
                self.rect(bx + SW / 2 + 12, by - 8, 20, 8, hx((0.45, 0.45, 0.48)))
                hx0, hy0 = bx + SW / 2 - 4, bt + 22 + arm_r
                th = self.hammer
                ex, ey = hx0 + math.sin(th) * 24, hy0 - math.cos(th) * 24
                self.line((hx0, hy0, ex, ey), hx((0.55, 0.36, 0.20)), self.lw(3))
                hd = Xform(ex, ey, 1, 1, th)
                self.poly([hd.pt(-8, -5), hd.pt(8, -5), hd.pt(8, 4), hd.pt(-8, 4)], hx((0.70, 0.70, 0.75)))
            elif pr == "book":
                for side in (-1, 1):
                    x = bx if side > 0 else bx - 20
                    self.rect(x - 1, by - 27, 22, 18, hx((0.55, 0.30, 0.20)))
                    self.rect(x + 1, by - 25, 18, 14, hx((0.97, 0.95, 0.88)))
                    for i in range(4):
                        self.rect(x + 4, by - 22 + i * 3, 12, 1, hx((0.30, 0.30, 0.30), 0.6))
            elif pr == "headphones":
                self.arc(bx - SW / 2 + 10, bt - 4, bx + SW / 2 - 10, bt + 20, 0, 180, dark, self.lw(4))
                for x in (bx - SW / 2 + 7, bx + SW / 2 - 15):
                    self.rect(x, bt + 4, 8, 15, hx((0.85, 0.25, 0.30)))
            elif pr == "balls":
                balls = {"pumpkin": [(0.95, 0.55, 0.15)] * 3, "witch": [(0.95, 0.55, 0.15)] * 3,
                         "santa": [(0.86, 0.16, 0.16), (0.22, 0.72, 0.32), (1.0, 0.85, 0.35)],
                         "ghost": [(0.55, 0.85, 1.0), (0.78, 0.62, 1.0), (0.55, 0.85, 1.0)],   # will-o'-the-wisps
                         "vampire": [(0.88, 0.14, 0.20), (0.62, 0.55, 0.72), (0.88, 0.14, 0.20)]
                         }.get(costume, [(0.9, 0.3, 0.3), (0.35, 0.65, 0.95), (0.95, 0.8, 0.3)])
                for i, col in enumerate(balls):
                    a = t * 4.5 + i * 2 * math.pi / 3
                    self.oval(bx + math.cos(a) * 36, bt + 2 - abs(math.sin(a)) * 24, 9, 9, hx(col))
            elif pr in ("bang", "err"):
                col = (0.95, 0.75, 0.20) if pr == "bang" else (0.90, 0.30, 0.25)
                yb = bt - 26 - abs(math.sin(t * 7)) * 4 - (-self.hat_top() - 27) * 1.1   # above any hat
                self.oval(bx, yb, 13, 13, hx(col))
                self.text(bx, yb, "!", dark, 14, bold=True, anchor="center")
            elif pr == "bulb":
                on = getattr(self, "bulb", 0.0)
                ox, oy = (bx + SW / 2 + 20, bt - 18) if self.hat_top() < -32 else (bx, bt - 34)   # beside a hat
                if on:
                    self.oval(ox, oy, 30, 30, hx((1.0, 0.92, 0.45), 0.22))
                    for i in range(8):
                        a = i * math.pi / 4 + t
                        self.line((ox + math.cos(a) * 22, oy + math.sin(a) * 22,
                                   ox + math.cos(a) * 30, oy + math.sin(a) * 30), hx((1.0, 0.92, 0.45)), self.lw(3))
                self.oval(ox, oy, 17, 17, hx((1.0, 0.92, 0.45) if on else (0.55, 0.55, 0.50)))
                self.oval(ox - 5, oy - 6, 4, 4, hx((1, 1, 1), 0.8 if on else 0.3))
                self.rect(ox - 8, oy + 14, 16, 10, hx((0.60, 0.62, 0.66)))
                self.rect(ox - 6, oy + 24, 12, 4, hx((0.40, 0.42, 0.46)))
            elif pr == "mug":
                sip = getattr(self, "sip", False)
                mx, my = (bx - SW / 2 + 2, bt + 18) if sip else (bx - SW / 2 - 10, by - 14)
                self.rect(mx - 6, my, 12, 12, hx((0.95, 0.95, 0.92)))
                self.rect(mx - 4, my + 2, 8, 3, hx((0.45, 0.28, 0.18)))
                self.arc(mx + 3, my + 2, mx + 11, my + 9, -90, 180, hx((0.95, 0.95, 0.92)), self.lw(2))
                for i in range(2):
                    wob = math.sin(t * 4 + i * 2) * 2
                    self.oval(mx - 2 + i * 4 + wob, my - 5 - ((t * 10 + i * 5) % 8), 1.5, 2,
                              hx((0.85, 0.85, 0.85), 0.6))
            elif pr == "flames":
                for i in range(5):
                    fx = bx - 22 + i * 11
                    h = 7 + abs(math.sin(t * 13 + i * 1.7)) * 9
                    self.poly([(fx - 5, by - 8), (fx + 5, by - 8), (fx, by - 8 - h)], hx((0.98, 0.55, 0.15)))
                    self.poly([(fx - 2.5, by - 8), (fx + 2.5, by - 8), (fx, by - 8 - h * 0.55)],
                              hx((1.0, 0.88, 0.35)))
            elif pr == "terminal":
                ox, oy = bx + 26, by - 24                  # in front of Clawdy, inside the porthole
                self.rect(ox - 24, oy - 18, 48, 34, hx((0.30, 0.32, 0.36)))
                self.rect(ox - 21, oy - 15, 42, 25, hx((0.06, 0.07, 0.08)))
                scroll = int(t * 6)
                for i in range(4):
                    w = 10 + ((scroll + i) * 7) % 24
                    self.rect(ox - 18, oy - 12 + i * 5, w, 3, hx((0.45, 0.85, 0.45)))
                prog = (t * 0.35) % 1
                self.rect(ox - 21, oy + 12, 42, 4, hx((0.20, 0.21, 0.24)))
                self.rect(ox - 21, oy + 12, 42 * prog, 4, hx((0.45, 0.85, 0.45)))
                self.rect(ox - 5, oy + 16, 10, 8, hx((0.30, 0.32, 0.36)))
            elif pr == "magnifier":
                lx = bx + getattr(self, "lens", 0.0) * 16
                ly = by - 20
                for side in (-1, 1):                     # an open book underneath
                    x = bx if side > 0 else bx - 20
                    self.rect(x - 1, by - 21, 22, 13, hx((0.55, 0.30, 0.20)))
                    self.rect(x + 1, by - 19, 18, 9, hx((0.97, 0.95, 0.88)))
                self.line((lx + 7, ly + 7, lx + 16, ly + 16), hx((0.55, 0.36, 0.20)), self.lw(4))
                self.oval(lx, ly, 10, 10, hx((0.75, 0.76, 0.80)))
                self.oval(lx, ly, 8, 8, hx((0.70, 0.88, 1.0)))
                self.oval(lx - 3, ly - 3, 2.5, 2, hx((1, 1, 1)))
            elif pr == "broom":
                d = self.dir
                sweep = math.sin(t * 9) * 6
                hx0, hy0 = bx + d * (SW / 2 - 4), bt + 24
                fx, fy = bx + d * (SW / 2 + 16) + sweep, by - 2
                self.line((hx0, hy0, fx, fy - 6), hx((0.55, 0.36, 0.20)), self.lw(3))
                self.poly([(fx - 8, fy), (fx + 8, fy), (fx + 4, fy - 8), (fx - 4, fy - 8)],
                          hx((0.85, 0.70, 0.35)))

    def draw_parts(self, dt, t):
        alive = []
        for q in self.parts:
            q["life"] -= dt
            if q["life"] <= 0:
                continue
            alive.append(q)
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            if q["k"] in ("spark", "drop", "conf", "fw", "bauble", "crumb"):
                q["vy"] += 120 * dt
            if q["k"] == "disc":                             # the shield: out, around and back
                u = 1 - q["life"] / q["max"]
                q["x"] = q["x0"] + q["dir"] * math.sin(u * math.pi) * 74
                q["y"] = q["y0"] - math.sin(u * math.pi) * 26 - math.sin(u * 2 * math.pi) * 8
            a = q["life"] / q["max"]
            if self.pet and a < 0.4:          # no card behind: a faded particle would be a dark speck
                continue
            x, y, k = q["x"], q["y"], q["k"]
            ccx, ccy = getattr(self, "_center", (x, y))   # closer to Clawdy, to fit the porthole
            x, y = ccx + (x - ccx) * PART_REACH, ccy + (y - ccy) * PART_REACH
            if k == "spark":
                col = hx((1, 0.85, 0.4), a)
                self.rect(x - 1, y - 4, 2, 8, col)
                self.rect(x - 4, y - 1, 8, 2, col)
            elif k == "conf":
                cf = Xform(x, y, 1, 1, t * 8 + q["spin"])
                self.poly([cf.pt(-3, -1.5), cf.pt(3, -1.5), cf.pt(3, 1.5), cf.pt(-3, 1.5)], hx(q["col"], a))
            elif k == "txt":
                self.text(x, y, q["txt"], hx(q.get("col", (0.55, 0.85, 0.60)), a), q.get("size", 10), bold=True,
                          mono=True, anchor="center" if q.get("center") else "w")
            elif k == "dust":
                self.oval(x, y, 2 + (1 - a) * 3, 2 + (1 - a) * 3, hx((0.70, 0.65, 0.60), a * 0.6))
            elif k == "drop":
                self.oval(x, y, 4, 5, hx((0.55, 0.80, 1.0), a))
            elif k == "bat":                                # flapping bat
                f = math.sin(t * 18 + q["ph"])
                y += math.sin(t * 4 + q["ph"]) * 4
                col = hx((0.55, 0.42, 0.68), min(1.0, a * 3))   # violet reads on the dark card
                self.oval(x, y, 3.5, 3.5, col)
                self.poly([(x - 2, y), (x - 14, y - 2 - 7 * f), (x - 9, y + 3)], col)
                self.poly([(x + 2, y), (x + 14, y - 2 - 7 * f), (x + 9, y + 3)], col)
                eye = hx((1.0, 0.85, 0.3), min(1.0, a * 3))
                self.rect(x - 2, y - 1.5, 1.5, 1.5, eye)
                self.rect(x + 0.5, y - 1.5, 1.5, 1.5, eye)
            elif k == "rock":                               # a stone lifted by the mind
                rr = q.get("r", 3)
                self.oval(x, y + math.sin(t * 2 + rr) * 2, rr, rr * 0.8, hx((0.55, 0.52, 0.48), min(1, a * 2)))
                self.oval(x - rr * 0.3, y - rr * 0.3, rr * 0.4, rr * 0.3, hx((0.72, 0.70, 0.66), min(1, a * 2)))
            elif k == "snitch":                             # the golden ball, wings a blur
                w_ = 6 * abs(math.sin(t * 40))
                self.poly([(x - 1, y), (x - 9, y - 2 - w_), (x - 7, y + 1)], hx((0.95, 0.95, 0.88), min(1, a * 4)))
                self.poly([(x + 1, y), (x + 9, y - 2 - w_), (x + 7, y + 1)], hx((0.95, 0.95, 0.88), min(1, a * 4)))
                self.oval(x, y, 2.6, 2.6, hx((1.0, 0.82, 0.25)))
                self.oval(x - 0.8, y - 0.8, 0.9, 0.9, hx((1.0, 1.0, 0.8)))
            elif k == "skull":                              # the skull in the sky: a green skull with a serpent
                g = hx((0.31, 0.95, 0.42), min(1.0, a * 2))
                self.oval(x, y, 11, 10, g)
                self.oval(x - 4, y - 1, 3, 3.4, hx((0.05, 0.15, 0.07)))
                self.oval(x + 4, y - 1, 3, 3.4, hx((0.05, 0.15, 0.07)))
                self.rect(x - 4, y + 6, 8, 5, g)
                for i_ in range(3):
                    self.rect(x - 3 + i_ * 2.4, y + 7, 1, 3, hx((0.05, 0.15, 0.07)))
                pts = [(x + 2 + math.sin(n * 0.9 + t * 3) * 6, y + 9 + n * 3) for n in range(7)]
                self.line([v for pt_ in pts for v in pt_], g, self.lw(2))
            elif k == "ripple":                             # a push of the mind
                r = 4 + (1 - a) * 10
                self.arc(x - r * 0.6, y - r, x + r * 0.6, y + r, -60, 120, hx((0.75, 0.85, 1.0), a), self.lw(1.5))
            elif k == "flare":                              # a saber clash: a bright flash, a star, a ring
                f = 1 - a
                r = 4 + f * 12
                self.arc(x - r, y - r, x + r, y + r, 0, 359, hx((1.0, 0.95, 0.75)), self.lw(1.5 * a + 0.5))
                self.oval(x, y, 2.5 + 3 * a, 2.5 + 3 * a, hx((1.0, 0.98, 0.85)))
                self.oval(x, y, 1.5 + 1.5 * a, 1.5 + 1.5 * a, hx((1, 1, 1)))
                L = 5 + 15 * a
                self.line((x - L, y, x + L, y), hx((1, 1, 0.9)), self.lw(1.5 + a))
                self.line((x, y - L, x, y + L), hx((1, 1, 0.9)), self.lw(1.5 + a))
                M = L * 0.55
                self.line((x - M, y - M, x + M, y + M), hx((1, 0.92, 0.6)), self.lw(1))
                self.line((x - M, y + M, x + M, y - M), hx((1, 0.92, 0.6)), self.lw(1))
            elif k == "laser":                              # a red blaster bolt
                self.line((x, y, x - q["vx"] * 0.06, y - q["vy"] * 0.06), hx((1.0, 0.25, 0.25), a), self.lw(3))
            elif k == "feather":                            # a floating feather
                fx_ = x + math.sin(t * 3) * 6
                ff = Xform(fx_, y, 1, 1, math.sin(t * 3) * 0.5)
                self.poly([ff.pt(0, -9), ff.pt(3, -3), ff.pt(2, 6), ff.pt(-2, 6), ff.pt(-3, -3)], hx((0.97, 0.95, 0.9), a))
                self.line((fx_, y - 8, fx_, y + 9), hx((0.7, 0.66, 0.6), a), self.lw(1))
            elif k == "spiderp":                            # a spider on its thread
                self.line((x, y - 60, x, y), hx((0.85, 0.85, 0.9), a), self.lw(1))
                self.oval(x, y, 4, 3.5, hx((0.12, 0.1, 0.1), a))
                for d in (-1, 1):
                    for j in range(3):
                        self.line((x + d * 2, y - 1 + j * 1.5, x + d * 8, y - 3 + j * 3), hx((0.12, 0.1, 0.1), a), self.lw(1))
            elif k == "bubble":
                self.oval(x, y, 3, 3, hx((0.45, 0.90, 0.40), a))
            elif k == "glow":                               # a warm halo (Rudolph's nose, a reactor)
                r = q["r"] * (0.5 + 0.3 * a)
                col = q.get("col") or (1.0, 0.62, 0.58)
                self.oval(x, y, r * 0.55, r * 0.5, hx(col, a * 0.55))
                self.oval(x, y, r * 0.32, r * 0.3, hx(tuple(min(1, c_ + 0.2) for c_ in col), a * 0.8))
            elif k == "disc":                               # the shield in flight
                sf = Xform(x, y, 1, 1, t * 14)
                for rr, col in ((12, (0.85, 0.19, 0.23)), (9.3, (1, 1, 1)), (6.6, (0.85, 0.19, 0.23)), (4, (0.18, 0.36, 0.85))):
                    self.oval(x, y, rr, rr, hx(col))
                self.poly([sf.pt(0, -3.4), sf.pt(3.2, 2.6), sf.pt(-3.2, 2.6)], hx((1, 1, 1)))
            elif k == "bolt":                               # a lightning bolt from above
                pts = [(x, y - 70)]
                for i in range(1, 7):
                    pts.append((x + random.uniform(-9, 9) * (1 if i < 6 else 0), y - 70 + i * 70 / 6))
                flat = [v for pt_ in pts for v in pt_]
                self.line(flat, hx((1.0, 0.98, 0.75)), self.lw(2.5))
                self.line(flat, hx((1.0, 1.0, 1.0)), self.lw(1))
            elif k == "webline":                            # a strand of web
                if q.get("abs_"):
                    self.line((x, y, x + q["dx"], y + q["dy"]), hx((0.92, 0.92, 0.95), a), self.lw(2))
                else:
                    self.line((x, y, x + q["dx"] * (1 - a), y + q["dy"] * (1 - a)), hx((0.92, 0.92, 0.95), a), self.lw(1.2))
            elif k == "bauble":
                self.oval(x, y, 4, 4, hx(q["col"], a))
                self.oval(x - 1.3, y - 1.3, 1.3, 1.3, hx((1, 1, 1), a * 0.9))
            elif k == "crumb":
                self.rect(x - 1.5, y - 1.5, 3, 3, hx((0.62, 0.40, 0.18), a))
            elif k == "jingle":
                tx = x + math.sin(t * 5 + y) * 3
                for ox, oy in ((-1.5, 0), (1.5, 0), (0, -1.5), (0, 1.5)):
                    self.text(tx + ox, y + oy, "♪", hx((0.30, 0.20, 0.05), a), 14, bold=True, anchor="center")
                self.text(tx, y, "♪", hx((1.0, 0.85, 0.35), a), 14, bold=True, anchor="center")
            elif k == "fw":
                self.rect(x - 2.5, y - 2.5, 5, 5, hx(q["col"], a))
                self.rect(x - q["vx"] * 0.05 - 1.5, y - q["vy"] * 0.05 - 1.5, 3, 3, hx(q["col"], a * 0.5))
            elif k == "puff":
                r = 4 + (1 - a) * 6
                self.oval(x, y, r, r, hx((0.72, 0.70, 0.78), a * 0.8))
            elif k == "snow":
                x += math.sin(t * 2 + q["ph"]) * 4
                self.rect(x - 1.5, y - 1.5, 3, 3, hx((0.95, 0.97, 1.0), min(1.0, a * 2)))
            elif k == "star":
                col = hx(q["col"], a)
                sf = Xform(x, y, 1, 1, t * 6)
                self.poly([sf.pt(0, -5), sf.pt(1.5, -1.5), sf.pt(5, 0), sf.pt(1.5, 1.5),
                           sf.pt(0, 5), sf.pt(-1.5, 1.5), sf.pt(-5, 0), sf.pt(-1.5, -1.5)], col)
            else:
                glyph, col, size = {"heart": ("♥", (0.95, 0.4, 0.5), 13),
                                    "note": ("♪", (0.95, 0.85, 0.5), 14),
                                    "z": ("z", TXT, int(10 + (1 - a) * 5)),
                                    "?": ("?", TXT, 15),
                                    "dots": ("…", TXT, 15),
                                    "boo": (tr("say.boo"), (0.97, 0.97, 1.0), 16),
                                    "jo": (tr("say.ho"), (1.0, 1.0, 1.0), 13),
                                    "doom": ("DOOM!", (0.40, 0.95, 0.50), 15),
                                    "roar": ("RAAWR!" if self.costume() == "wookiee" else "RAAH!",
                                             (0.95, 0.75, 0.45) if self.costume() == "wookiee" else (0.55, 0.95, 0.60), 15),
                                    "thwip": ("thwip", (0.95, 0.95, 1.0), 11)}[k]
                tx = x + math.sin(t * 4 + y) * 3
                if k in ("boo", "jo", "doom", "roar"):   # dark outline: readable on anything
                    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                        self.text(tx + ox, y + oy, glyph, hx((0.10, 0.08, 0.08), a), size, bold=True,
                                  anchor="center")
                self.text(tx, y, glyph, hx(col, a), size, bold=True, anchor="center")
        self.parts = alive[-60:]

    # ------------------------------------------------ full frame

    def draw(self):
        st = self.st
        rows = bars(st.data) if st.data else []
        tracks = len(rows[:len(RING_RS)]) or 2
        f = self.fill()
        if f <= 0:
            rows = []                       # no fresh usage yet: empty rings, no numbers
        elif f < 1:
            q = round(f * 14) / 14          # a few steps: each one re-renders the rings
            rows = [(n, p * q, r) for n, p, r in rows]
        near = bool(self.mouse and self.on_plus(*self.mouse))
        self.near_pin = bool(self.mouse and self.on_pin(*self.mouse))
        key = (tuple((n, round(p), r) for n, p, r in rows), self.work, near, self.near_pin, st.error, self.setup_phase,
               time.time() < self.alarm_until, time.time() < self.note_until and self.note_text,
               st.updated, st.retry_at > time.time(), int(time.time() // 30), self.update_label())
        if self.pet:                        # free-roaming pet: just Clawdy, the desktop shows through
            gtk = self.pet_gtk()
            if gtk:
                self._rec = []              # commands for the GTK window; nothing goes to Tk
            else:
                self.canvas.delete("all")
            mark = None if gtk else self.canvas.create_line(0, 0, 0, 0)
            top = max((p for _, p, _ in rows), default=0)
            PET_K = 0.95                    # the feet land at H - 8 = FEET_Y (see _pet_floor)
            globals()["NO_BLEND"] = True          # only while drawing the pet: menus and panels keep blending
            try:
                self.draw_scene(top, PET_K, CW / 2, H - 8 - 27 * PET_K)
            finally:
                globals()["NO_BLEND"] = False
            if time.time() < self.alarm_until or time.time() < self.note_until:
                text = self.alarm_text if time.time() < self.alarm_until else self.note_text
                col = (0.95, 0.40, 0.35) if time.time() < self.alarm_until else self.note_color
                self.text(CW / 2, 8, text, hx(col), 6, bold=True, anchor="center")
            self.layer(mark, "dyn")
            if gtk:
                ops, self._rec = self._rec, None
                frame = (*self.win_xy(), self.card_w(), round(H * self.k), ops)
                if frame != self._pet_frame:          # nothing changed: nothing to repaint
                    self._pet_frame = frame
                    self.petwin.push(*frame)
            else:
                self.pet_shape()
            if self.panel_out or self.e > 0:
                self.draw_panel_window(rows, key)
            return
        if key != self._skey:               # rebuild the static layer only when something changed
            self._skey = key
            self.canvas.delete("bg")
            self.canvas.delete("static")
            mark = self.canvas.create_line(0, 0, 0, 0)
            self.card(CW)
            self.layer(mark, "bg")
            mark = self.canvas.create_line(0, 0, 0, 0)
            self.draw_rings(0, rows, tracks)
            self.draw_column(0, rows, near)
            self.layer(mark, "static")
            self.canvas.tag_lower("bg")
        self.canvas.delete("dyn")
        mark = self.canvas.create_line(0, 0, 0, 0)
        top = max((p for _, p, _ in rows), default=0)
        # Center the whole figure, hat included, in the porthole.
        drop = (-self.hat_top() - 27) / 2 * SCENE_K
        self.draw_scene(top, SCENE_K, RING_C[0], RING_C[1] + drop)
        pmark = self.canvas.create_line(0, 0, 0, 0)
        self.plus()
        self.pin()
        for item in self.canvas.find_all():
            if item > pmark:
                self.canvas.addtag_withtag("plus", item)
        self.canvas.delete(pmark)
        self.layer(mark, "dyn")
        # Clawdy sits between the background and the rings: the rings are a round
        # porthole and anything outside it passes behind. The button is on top.
        self.canvas.tag_raise("static")
        self.canvas.tag_raise("plus")
        if self.panel_out:
            self.draw_panel_window(rows, key)

    def layer(self, mark, tag):
        """Tag everything drawn after `mark` and scale it to screen size."""
        if self._rec is not None:
            if self.k != 1.0:
                kk = self.k
                self.rec_transform(0, lambda x, y: (x * kk, y * kk))
            return
        w = self.canvas._w
        self.root.tk.eval("foreach i [%s find all] {if {$i > %d} {%s addtag %s withtag $i}}" % (w, mark, w, tag))
        self.canvas.delete(mark)
        if self.k != 1.0:
            self.canvas.scale(tag, 0, 0, self.k, self.k)   # moves positions; images keep their size

    def card(self, w):
        card = hx(CARD)
        if self.rounded:                    # rounded corners
            r = 16
            self.rect(r, 0, w - 2 * r, H, card)
            self.rect(0, r, w, H - 2 * r, card)
            for cx, cy in ((r, r), (w - r, r), (r, H - r), (w - r, H - r)):
                self.oval(cx, cy, r, r, card)
        else:
            self.rect(0, 0, w, H, card)
            self.canvas.create_rectangle(0, 0, w - 1, H - 1, outline=hx((0.25, 0.23, 0.21)), width=1)

    def draw_panel_window(self, rows, key):
        """The panel lives in its own window and is redrawn only when data changes."""
        if key == self._pkey:
            return
        self._pkey = key
        main, self.canvas = self.canvas, self.pcanvas
        try:
            self.canvas.delete("all")
            mark = self.canvas.create_line(0, 0, 0, 0)
            self.card(PW)
            self.draw_panel(0, rows, 1.0)
            self.layer(mark, "panel")
        finally:
            self.canvas = main

    def draw_rings(self, cx, rows, tracks=2):
        pcts = tuple(round(p) for _, p, _ in rows[:len(RING_RS)]) or (None,) * tracks
        if (pcts, self.k) != self._ring_key:
            self._ring_key = (pcts, self.k)
            self._ring_img = self.ring_image(pcts)
        # the image is already at screen resolution: place it by its center
        self.canvas.create_image(cx + RING_C[0], RING_C[1], image=self._ring_img)
        for x in (cx, cx + CW - 2):            # the image stops ~1 px short of the card edges
            self.rect(x, 16, 2, RING_C[1] + RING_RS[0] - 16, hx(CARD))

    def ring_image(self, pcts):
        """Antialiased rings with round caps, rasterized by hand (Tk can't).

        Drawn over the card color, so no alpha is needed. The inside of the
        porthole is transparent. Rebuilt only when the percentages change."""
        k = self.k
        size = int(math.ceil(2 * (RING_RS[0] + RING_W / 2 + 2) * k))
        c = size / 2.0
        half = RING_W * k / 2.0
        track = tuple(1 * 0.09 + b * 0.91 for b in CARD)
        rings = []
        hole = RING_RS[len(pcts) - 1] * k        # the innermost ring is the porthole edge
        clear = []
        for r, p in zip(RING_RS, pcts):
            rr = r * k
            ext = 270.0 * min(p, 100) / 100 if p else 0.0
            def cap(a, rr=rr):
                return rr * math.cos(math.radians(a)), -rr * math.sin(math.radians(a))
            rings.append((rr, ext, cap(225), cap(225 - 270), cap(225 - ext),
                          bar_color(p) if p else None))

        def cover(dx, dy, dist, t, rr, span, c0, c1):
            if t <= span:
                d = abs(dist - rr) - half
            else:
                d = min(math.hypot(dx - c0[0], dy - c0[1]), math.hypot(dx - c1[0], dy - c1[1])) - half
            return 0.0 if d >= 0.5 else (1.0 if d <= -0.5 else 0.5 - d)

        rows = []
        for py in range(size):
            dy = py + 0.5 - c
            row = []
            for px in range(size):
                dx = px + 0.5 - c
                dist = math.hypot(dx, dy)
                col = CARD
                hit = False
                for rr, ext, cs0, ct1, cf1, fcol in rings:
                    if abs(dist - rr) > half + 1:
                        continue
                    t = (225.0 - math.degrees(math.atan2(-dy, dx))) % 360.0
                    a = cover(dx, dy, dist, t, rr, 270.0, cs0, ct1)
                    if a:
                        hit = True
                        col = tuple(x * a + y * (1 - a) for x, y in zip(track, col))
                    if fcol:
                        a = cover(dx, dy, dist, t, rr, ext, cs0, cf1)
                        if a:
                            col = tuple(x * a + y * (1 - a) for x, y in zip(fcol, col))
                if dist < hole and not hit:
                    clear.append((px, py))        # inside the porthole: Clawdy shows through
                row.append(hx(col))
            rows.append("{" + " ".join(row) + "}")
        img = tk.PhotoImage(width=size, height=size)
        img.put(" ".join(rows))
        for px, py in clear:
            img.transparency_set(px, py, True)
        return img

    def draw_column(self, cx, rows, near):
        # one number per ring in the bottom gap, outer to inner
        shown = rows[:len(RING_RS)]
        step = 21
        num_y = RING_C[1] + 43
        xs = [cx + RING_C[0] + (i - (len(shown) - 1) / 2) * step for i in range(len(shown))]
        for x, (name, p, _) in zip(xs, shown):
            self.text(x, num_y, "%.0f" % p, hx(bar_color(p)), 8, bold=True, anchor="center")
        if not shown:
            self.text(cx + RING_C[0], num_y, "—", hx(DIM), 8, bold=True, anchor="center")

        # bottom line: the most important thing to say, else the names
        mid = cx + CW / 2
        upd = self.update_label()
        if near:
            self.text(mid, INFO_Y, tr(self.chat_key("short")), hx(TXT), 6, anchor="center")
        elif getattr(self, "near_pin", False):
            self.text(mid, INFO_Y, tr("pin.hint_off" if self.v_lock.get() else "pin.hint_on"),
                      hx(TXT), 6, anchor="center")
        elif upd:
            self.text(mid, INFO_Y, upd[0], hx(upd[1]), 5, bold=True, anchor="center")
        elif time.time() < self.alarm_until:     # a limit alert is on
            self.text(mid, INFO_Y, self.alarm_text, hx((0.95, 0.40, 0.35)), 6, bold=True, anchor="center")
        elif time.time() < self.note_until:      # a task finished, or Claude needs you
            self.text(mid, INFO_Y, self.note_text, hx(self.note_color), 6, bold=True, anchor="center")
        elif self.work:
            self.text(mid, INFO_Y, label(self.work, short=True), hx(ORANGE), 6, bold=True, anchor="center")
        elif not rows and self.setup_phase:
            self.text(mid, INFO_Y, tr("need." + self.setup_phase), hx(ORANGE), 5, bold=True, anchor="center")
        elif not rows and self.no_usage():     # clickable: sets up Claude Code
            self.text(mid, INFO_Y, tr("need." + self.st.need), hx(ORANGE), 5, bold=True, anchor="center")
        elif not rows:
            self.text(mid, INFO_Y, self.status_msg()[:22], hx(DIM), 5, anchor="center")
        else:
            for x, (name, _, _) in zip(xs, shown):
                self.text(x, INFO_Y, short_name(name), hx(DIM), 5, anchor="center")

    def draw_panel(self, px, rows, a):
        st = self.st
        x0, x1 = px + 11, px + PW - 11
        src = (st.data or {}).get("source")
        title = {"codex": "panel.title_codex", "agy": "panel.title_agy"}.get(src, "panel.title")
        self.text(x0, 9, tr(title), hx(DIM, a), 5, bold=True)
        if not rows:                      # no limits to show: the status, wrapped to fit the panel
            import textwrap
            lines = textwrap.wrap(self.status_msg(), 30)[:4] or [""]
            y0 = H / 2 - (len(lines) - 1) * 6
            for i, line in enumerate(lines):
                self.text(px + PW / 2, y0 + i * 12, line, hx(DIM, a), 6 if len(lines) > 1 else 7, anchor="center")
        shown = rows[:4]
        tight = len(shown) > 3            # with 4 limits the reset goes on the same line
        gap = 21 if tight else 27
        y = 22
        for name, p, reset in shown:
            self.text(x0, y, name, hx(TXT, a), 7)
            self.text(x1, y, "%.0f%%" % p, hx(TXT, a), 7, bold=True, anchor="e")
            if reset:
                if tight:
                    self.text(x1 - 26, y, until(reset), hx(DIM, a), 5, anchor="e")
                else:
                    self.text(x0, y + 15, tr("time.resets_in", t=until(reset)), hx(DIM, a), 5)
                    full_at, left = self._pace.get(name), secs_until(reset)
                    eta = full_at - time.time() if full_at else None
                    if eta and eta > 0 and left:
                        if eta < left:
                            self.text(x1, y + 15, tr("pace.full", t=duration(eta)), hx((0.95, 0.45, 0.38), a),
                                      5, bold=True, anchor="e")
                        else:
                            self.text(x1, y + 15, tr("pace.ok"), hx((0.45, 0.78, 0.45), a), 5, anchor="e")
            self.rect(x0, y + 6, x1 - x0, 3, hx((1, 1, 1), 0.12 * a))
            self.rect(x0, y + 6, (x1 - x0) * min(p, 100) / 100, 3, hx(bar_color(p), a))
            y += gap
        if self.work:
            self.text(x0, H - 8, label(self.work), hx(ORANGE, a), 5, bold=True)
        elif st.error:
            self.text(x0, H - 8, st.error, hx(DIM, a), 5)
        elif st.updated:
            self.text(x0, H - 8, tr("time.updated", t=datetime.fromtimestamp(st.updated).strftime("%H:%M")),
                      hx(DIM, a), 5)

    def status_msg(self):
        st = self.st
        if st.error and st.retry_at > time.time():
            return tr("status.waiting", t=until(
                datetime.fromtimestamp(st.retry_at, timezone.utc).isoformat()))
        if (st.data or {}).get("note") and not st.error:
            return tr(st.data["note"])
        return st.error or tr("status.loading")

    def draw_scene(self, top, k, ax, ay):
        """Clawdy and its props, drawn at full scale and then moved into place."""
        if self._rec is not None:
            start = len(self._rec)
            self.fscale = k
            try:
                self.draw_clawd(SCENE_W / 2, 112, top)
            finally:
                self.fscale = 1.0
            dx, dy = ax - SCENE_W / 2, ay - 85
            self.rec_transform(start, lambda x, y: ((x - SCENE_W / 2) * k + SCENE_W / 2 + dx, (y - 85) * k + 85 + dy))
            return
        mark = self.canvas.create_line(0, 0, 0, 0)
        self.fscale = k
        try:
            self.draw_clawd(SCENE_W / 2, 112, top)
        finally:
            self.fscale = 1.0
        for item in self.canvas.find_all():
            if item > mark:
                self.canvas.addtag_withtag("scene", item)
        self.canvas.delete(mark)
        if k != 1.0:
            self.canvas.scale("scene", SCENE_W / 2, 85, k, k)
        self.canvas.move("scene", ax - SCENE_W / 2, ay - 85)
        self.canvas.dtag("scene", "scene")

    def gauge(self, cx, cy, r, width, p, a=1.0, track=0.13):
        """A ring open at the bottom, filling clockwise."""
        box = (cx - r, cy - r, cx + r, cy + r)
        self.canvas.create_arc(*box, start=225, extent=-270, style="arc",
                               outline=hx((1, 1, 1), track * a), width=width)
        if p is None or p <= 0:
            return
        col = hx(bar_color(p), a)
        ext = -270 * min(p, 100) / 100
        self.canvas.create_arc(*box, start=225, extent=ext, style="arc", outline=col, width=width)
        for ang in (225, 225 + ext):                     # round caps
            x, y = cx + r * math.cos(math.radians(ang)), cy - r * math.sin(math.radians(ang))
            self.oval(x, y, width / 2, width / 2, col)

    def plus(self):
        """New chat button: pulses when idle, turns on hover and ripples on click."""
        x, y, r = self.plus_at()
        now = time.time()
        dt = min(now - self._plus_last, 0.1)
        self._plus_last = now
        near = bool(self.mouse and self.on_plus(*self.mouse))
        self.plus_hover += ((1.0 if near else 0.0) - self.plus_hover) * min(1.0, dt * 12)
        hv = ease(clamp(self.plus_hover))
        since = now - self.plus_click

        if hv < 0.05 and since > 1.0:               # idle: a soft halo every 3.5 s
            ph = (now % 3.5) / 1.4
            if ph < 1.0:
                self.halo(x, y, r + 1 + ph * 4, 1.0, ORANGE, 0.45 * (1 - ph))
        if since < 0.55:                            # click: an expanding ripple
            q = since / 0.55
            self.halo(x, y, r + 2 + ease(q) * 9, (2.5 - q) / 2, (0.95, 0.65, 0.5), 0.8 * (1 - q))

        press = math.sin(math.pi * min(since / 0.2, 1.0)) if since < 0.2 else 0.0
        rad = r * (1 + 0.12 * hv - 0.14 * press)
        spin = 90 * hv + (180 * ease(min(since / 0.45, 1.0)) if since < 0.45 else 0.0)
        key = ("btn", round(rad * self.k * 4), round(hv * 12), round(spin % 90 / 3) % 30)
        img = self.smooth_image(key, lambda: self.button_pixels(rad, hv, spin))
        self.canvas.create_image(x, y, image=img)

    def pin(self):
        """Pin button: just the icon. Tilted and dim when free, upright and orange when pinned."""
        near = bool(self.mouse and self.on_pin(*self.mouse))
        self.pin_hover += ((1.0 if near else 0.0) - self.pin_hover) * 0.25
        hv = ease(clamp(self.pin_hover))
        on = self.v_lock.get()
        since = time.time() - self.pin_click
        pop = math.sin(math.pi * min(since / 0.25, 1.0)) if since < 0.25 else 0.0
        key = ("pin", on, round(hv * 8), round(pop * 6))
        img = self.smooth_image(key, lambda: self.pin_pixels(on, hv, pop))
        self.canvas.create_image(PIN[0], PIN[1], image=img)

    def pin_pixels(self, on, hv, pop):
        k = self.k * (1 + 0.15 * hv + 0.2 * pop)
        col = ORANGE if on else tuple(lerp(a, b, hv) for a, b in zip(DIM, TXT))
        alpha = 1.0 if on else 0.55 + 0.45 * hv
        ang = 0.0 if on else math.radians(40)
        ca, sa = math.cos(ang), math.sin(ang)

        def capsule(x, y, ax, ay, bx, by, r):
            vx, vy = bx - ax, by - ay
            t = clamp(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy or 1))
            return clamp(r + 0.5 - math.hypot(x - ax - vx * t, y - ay - vy * t))

        def pixel(dx, dy):
            x, y = dx * ca + dy * sa, -dx * sa + dy * ca                 # pin space, y down
            u = k
            c = max(capsule(x, y, -2.6 * u, -4.6 * u, 2.6 * u, -4.6 * u, 1.5 * u),   # head
                    capsule(x, y, 0, -4.2 * u, 0, -0.8 * u, 1.7 * u),               # body
                    capsule(x, y, -3.6 * u, -0.3 * u, 3.6 * u, -0.3 * u, 1.0 * u),  # collar
                    capsule(x, y, 0, 0, 0, 5.2 * u, 0.5 * u))                       # needle
            return col, c * alpha
        return int(math.ceil(14 * k)) | 1, pixel

    def halo(self, x, y, rr, half, col, a):
        key = ("halo", round(rr * self.k * 2), round(half * 4), round(a * 20), col)
        img = self.smooth_image(key, lambda: self.halo_pixels(rr, half, col, a))
        self.canvas.create_image(x, y, image=img)

    def smooth_image(self, key, make):
        """Antialiased images for the + button, cached per screen scale."""
        cache = self._smooth
        if cache.get("k") != self.k or len(cache) > 800:
            cache.clear()
            cache["k"] = self.k
        if key not in cache:
            cache[key] = self.raster(*make())
        return cache[key]

    def raster(self, size, pixel):
        """A size×size PhotoImage; pixel(dx, dy) returns (rgb, coverage) around the center."""
        img = tk.PhotoImage(width=size, height=size)
        c = size / 2.0
        rows, clear = [], []
        for py in range(size):
            row = []
            for px in range(size):
                col, a = pixel(px + 0.5 - c, py + 0.5 - c)
                if a < 0.04:
                    clear.append((px, py))
                    a = 0.0
                row.append(hx(tuple(f * a + b * (1 - a) for f, b in zip(col, CARD))))
            rows.append("{" + " ".join(row) + "}")
        img.put(" ".join(rows))
        for px, py in clear:
            img.transparency_set(px, py, True)
        return img

    def button_pixels(self, rad, hv, spin):
        k = self.k
        R = rad * k
        arm, th = R * 0.43, 1.5 * k
        fill = tuple(lerp(a, b, hv) for a, b in zip(ORANGE, (0.95, 0.60, 0.47)))
        ca, sa = math.cos(math.radians(spin)), math.sin(math.radians(spin))

        def pixel(dx, dy):
            disc = clamp(R - math.hypot(dx, dy) + 0.5)
            if not disc:
                return fill, 0.0
            u, v = abs(dx * ca + dy * sa), abs(-dx * sa + dy * ca)
            cross = max(clamp(0.5 - max(u - arm, v - th)), clamp(0.5 - max(v - arm, u - th)))
            return tuple(lerp(f, 1.0, cross) for f in fill), disc
        return int(math.ceil(2 * R + 2)) | 1, pixel

    def halo_pixels(self, rr, half, col, a):
        k = self.k
        R, hw = rr * k, max(half * k, 0.6)

        def pixel(dx, dy):
            return col, a * clamp(hw + 0.5 - abs(math.hypot(dx, dy) - R))
        return int(math.ceil(2 * (R + hw) + 2)) | 1, pixel


# ---------------------------------------------------------------- menu

def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """Rounded rectangle (smoothed polygon)."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


GRACE = 3.0                            # seconds a menu waits for the mouse before closing by itself
LEAVE_CLOSE = 0.45                     # …and how long it stays once the mouse leaves it. Wayland doesn't
                                       # tell borderless windows about clicks elsewhere, so this is the cue


class PopupMenu:
    """Right-click menu in Clawdy's style: dark and rounded, with switches and
    pills instead of checkboxes and submenus."""

    MW, ROW, PAD = 236, 26, 10

    def __init__(self, w, x_root, y_root, items=None, width=None):
        self.w, self.k = w, w.k
        self.hover, self.closed = None, False
        self._fonts = {}
        self.opened = self.last_motion = time.time()
        self.outside_since = None
        self.left_at = self.opened + GRACE      # never reached by the mouse (e.g. opened from the tray): close soon
        if width:
            self.MW = width
        self.items = items or [
            ("title", "Clawdy", "v" + VERSION),
            ("action", tr(w.chat_key("menu")), w.new_chat),
            ("action", tr("menu.share"), w.share),
            ("action", tr("menu.refresh"), w.refresh),
            ("action", tr("menu.updates"), lambda: w.check_updates(True)),
            ("sep",),
            ("action", tr("menu.settings"), lambda: w.root.after(50, w.open_settings)),
            ("action", tr("menu.quit"), w.root.destroy, "danger"),
        ]
        if not items and w.tray and w.tray.active:
            self.items.insert(-1, ("action", tr("menu.hide"), w.hide))
        self.layout()
        k = self.k
        self.win = tk.Toplevel(w.root)
        pw, ph = round(self.MW * k), round(self.h * k)
        self.canvas = w.make_window(self.win, pw, ph)
        self.win.geometry("+%d+%d" % w.fit_on_monitor(x_root, y_root, pw, ph))
        self.win.update_idletasks()
        w.round_corners(self.win, pw, ph, radius=12)
        c = self.canvas
        c.bind("<Enter>", self.on_motion)
        c.bind("<Motion>", self.on_motion)
        c.bind("<Leave>", self.on_leave)
        c.bind("<Button-1>", self.on_click)
        for seq in ("<Button-3>", "<Button-2>"):
            c.bind(seq, lambda e: self.close())
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.bind("<FocusOut>", lambda e: self.win.after(150, self.check_focus))
        self.draw()
        try:
            self.win.focus_force()
        except tk.TclError:
            pass
        self.win.after(250, self.watch)

    def measure(self, text, font):
        from tkinter import font as tkfont
        key = tuple(font)
        f = self._fonts.get(key)
        if f is None:
            f = self._fonts[key] = tkfont.Font(root=self.win, font=font)
        return f.measure(text)

    def fit(self, text, font, room):
        """The text, cut with an ellipsis so it is at most `room` pixels wide."""
        if self.measure(text, font) <= room:
            return text
        lo, hi = 0, len(text)
        while lo < hi:                           # the longest prefix that fits
            mid = (lo + hi + 1) // 2
            if self.measure(text[:mid] + "…", font) <= room:
                lo = mid
            else:
                hi = mid - 1
        return (text[:lo].rstrip() + "…") if lo else "…"

    # -------- layout --------
    def layout(self):
        """Where everything goes: [(kind, item, x1, y1, x2, y2, extra)]."""
        P, R, W = self.PAD, self.ROW, self.MW
        y, self.hits, self.drawn = P, [], []
        for it in self.items:
            kind = it[0]
            if kind == "title":
                self.drawn.append(("title", it, P, y, W - P, y + 22))
                y += 26
            elif kind == "sep":
                self.drawn.append(("sep", it, P, y + 4, W - P, y + 4))
                y += 9
            elif kind in ("section", "note"):
                self.drawn.append((kind, it, P, y, W - P, y + 20))
                y += 20
            elif kind in ("action", "toggle"):
                box = (P - 4, y, W - P + 4, y + R)
                self.drawn.append((kind, it, *box))
                self.hits.append((box, it, None))
                y += R
            elif kind == "pills":
                _, label, options, get, set_, per_row = it[:6]
                self.drawn.append(("label", it, P, y, W - P, y + 18))
                y += 18
                pw = (W - 2 * P - (per_row - 1) * 5) / per_row
                for i, (value, text) in enumerate(options):
                    col, row = i % per_row, i // per_row
                    x1 = P + col * (pw + 5)
                    y1 = y + row * 24
                    box = (x1, y1, x1 + pw, y1 + 20)
                    self.drawn.append(("pill", (it, value, text), *box))
                    self.hits.append((box, it, value))
                y += ((len(options) + per_row - 1) // per_row) * 24 + 4
        self.h = y + P - 4

    # -------- drawing --------
    def draw(self):
        c, k, w = self.canvas, self.k, self.w
        c.delete("all")
        S = lambda v: v * k
        fam = w.fam
        font = lambda size, bold=False: (fam, max(6, round(size * w.scale)), "bold" if bold else "normal")
        round_rect(c, 0, 0, S(self.MW) - 1, S(self.h) - 1, S(12), fill=hx(CARD),
                   outline=hx((0.30, 0.27, 0.25)), width=1)
        for d in self.drawn:
            kind, it, x1, y1, x2, y2 = d
            hov = self.hover is not None and self.hover[0] == (x1, y1, x2, y2)
            if kind == "title":
                c.create_text(S(x1), S(y1 + 10), text=it[1], fill=hx(ORANGE), anchor="w", font=font(10, True))
                c.create_text(S(x2), S(y1 + 10), text=it[2], fill=hx(DIM), anchor="e", font=font(7))
            elif kind == "sep":
                c.create_line(S(x1), S(y1), S(x2), S(y2), fill=hx((1, 1, 1), 0.10), width=1)
            elif kind == "label":
                c.create_text(S(x1), S(y1 + 9), text=it[1], fill=hx(DIM), anchor="w", font=font(7, True))
            elif kind == "section":
                c.create_text(S(x1), S(y1 + 12), text=it[1].upper(), fill=hx(DIM), anchor="w", font=font(7, True))
            elif kind == "note":
                c.create_text(S(x1 + 8), S(y1 + 10), text=it[1], fill=hx(DIM), anchor="w", font=font(8))
            elif kind in ("action", "toggle"):
                if hov:
                    round_rect(c, S(x1), S(y1 + 1), S(x2), S(y2 - 1), S(7), fill=hx((1, 1, 1), 0.08), width=0)
                danger = kind == "action" and len(it) > 3 and it[3] == "danger"
                col = (0.95, 0.45, 0.40) if danger else TXT
                lx = x1 + 8
                if kind == "action" and len(it) > 6 and it[6]:          # status dot
                    c.create_oval(S(lx), S((y1 + y2) / 2 - 3), S(lx + 6), S((y1 + y2) / 2 + 3),
                                  fill=hx(it[6]), width=0)
                    lx += 12
                label = it[1]
                if kind == "action" and len(it) > 4 and it[4]:          # detail on the right
                    c.create_text(S(x2 - 6), S((y1 + y2) / 2), text=it[4], fill=hx(it[5] or DIM),
                                  anchor="e", font=font(7))
                    room = S(x2 - 6) - S(lx) - self.measure(it[4], font(7)) - S(10)
                    label = self.fit(label, font(9), room)              # never runs into the detail
                c.create_text(S(lx), S((y1 + y2) / 2), text=label, fill=hx(col), anchor="w", font=font(9))
                if kind == "toggle":                       # switch
                    on = bool(it[2].get())
                    tx2, ty = S(x2 - 8), S((y1 + y2) / 2)
                    tw, th = S(26), S(14)
                    round_rect(c, tx2 - tw, ty - th / 2, tx2, ty + th / 2, th / 2,
                               fill=hx(ORANGE if on else (0.32, 0.30, 0.28)), width=0)
                    kx = tx2 - th / 2 if on else tx2 - tw + th / 2
                    c.create_oval(kx - S(5), ty - S(5), kx + S(5), ty + S(5), fill=hx((1, 1, 1)), width=0)
            elif kind == "pill":
                item, value, text = it
                sel = item[3]() == value
                fill = ORANGE if sel else ((0.30, 0.28, 0.26) if hov else (0.20, 0.19, 0.17))
                round_rect(c, S(x1), S(y1), S(x2), S(y2), S(10), fill=hx(fill), width=0)
                c.create_text(S((x1 + x2) / 2), S((y1 + y2) / 2), text=text,
                              fill=hx((1, 1, 1) if sel else TXT), font=font(7, sel))

    # -------- interaction --------
    def find(self, ev):
        x, y = ev.x / self.k, ev.y / self.k
        for box, it, value in self.hits:
            if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
                return box, it, value
        return None

    def on_motion(self, ev):
        self.left_at, self.last_motion = None, time.time()
        hit = self.find(ev)
        if (hit and hit[0]) != (self.hover and self.hover[0]):
            self.hover = hit
            self.draw()

    def on_leave(self, ev):
        self.left_at = time.time()
        if self.hover:
            self.hover = None
            self.draw()

    def on_click(self, ev):
        hit = self.find(ev)
        if not hit:
            return
        _, it, value = hit
        kind = it[0]
        if kind == "action":
            self.close()
            it[2]()
        elif kind == "toggle":
            it[2].set(not it[2].get())
            it[3]()
            self.draw()
            self.win.lift()
        elif kind == "pills":
            it[4](value)
            if it[4] == self.w.set_scale or len(it) > 6:   # resized, or a launcher: close
                self.close()
            else:
                self.draw()

    def pointer_inside(self):
        try:
            px, py = self.win.winfo_pointerxy()
            x, y = self.win.winfo_rootx(), self.win.winfo_rooty()
            return x <= px < x + self.win.winfo_width() and y <= py < y + self.win.winfo_height()
        except tk.TclError:
            return False

    def watch(self):
        """Close by itself once the mouse has been gone for a while."""
        if self.closed:
            return
        now = time.time()
        # A menu that opens under a still cursor gets no Enter event; the pointer position says it
        # is there. Only early on: once the pointer leaves to a Wayland window, X11 keeps reporting
        # its last position inside the menu, and the menu would never close.
        inside = self.pointer_inside()
        if inside:
            if now - self.opened < 1.5:
                self.left_at = None
            self.outside_since = None
        else:                                   # the pointer is seen elsewhere: that's enough, no
            if self.outside_since is None:      # need to wait for a Leave event that may never come
                self.outside_since = now
            elif now - self.outside_since > 0.5 and now - self.opened > 0.6:
                self.close()
                return
        if self.left_at and now - self.left_at > LEAVE_CLOSE:
            self.close()
            return
        if now - self.last_motion > 4:          # no motion over the menu for a while: the pointer is
            self.close()                        # elsewhere (Wayland doesn't always say it left)
            return
        self.win.after(200, self.watch)

    def check_focus(self):
        if self.closed:
            return
        try:
            focus = self.win.focus_get()
        except (tk.TclError, KeyError):
            focus = None
        if focus is None and time.time() - self.opened > 0.4:   # clicked somewhere else
            if time.time() - self.opened < 1.5 and self.pointer_inside():
                return
            self.close()

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.w.popup_menu is self:
            self.w.popup_menu = None
        try:
            self.win.destroy()
        except tk.TclError:
            pass


# ---------------------------------------------------------------- welcome

class Welcome:
    """First run: explain what it does and ask before touching anything."""

    def __init__(self, root, on_done):
        from tkinter import ttk
        self.root, self.on_done = root, on_done
        win = self.win = tk.Toplevel(root)
        win.title(tr("welcome.title"))
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.skip)
        style = ttk.Style(win)
        if not cs.WIN and not cs.MAC and "clam" in style.theme_names():
            style.theme_use("clam")

        k = max(1.0, min(3.0, root.winfo_fpixels("1i") / 96.0))
        banner = tk.Canvas(win, width=round(420 * k), height=round(120 * k),
                           bg=hx(CARD), highlightthickness=0)
        banner.pack(fill="x")
        px = 7 * k
        x0, y0 = 210 * k - len(SPRITE[0]) * px / 2, 60 * k - len(SPRITE) * px / 2
        for r, row in enumerate(SPRITE):
            for c, ch in enumerate(row):
                if ch != ".":
                    col = {"E": DARK, "L": ORANGE_D, "S": ORANGE_D, "H": tuple(min(1, c + (1 - c) * 0.28) for c in ORANGE),
                           "x": tuple(c * 0.34 for c in ORANGE), "a": tuple(c * 0.34 for c in ORANGE),
                           "l": tuple(c * 0.34 for c in ORANGE)}.get(ch, ORANGE)
                    banner.create_rectangle(x0 + c * px, y0 + r * px, x0 + (c + 1) * px,
                                            y0 + (r + 1) * px, fill=hx(col), width=0)

        body = ttk.Frame(win, padding=(24, 16, 24, 20))
        body.pack(fill="both")
        ttk.Label(body, text=tr("welcome.hi"), font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        ttk.Label(body, wraplength=round(370 * k), justify="left",
                  text=tr("welcome.intro")
                  ).pack(anchor="w", pady=(6, 12))
        if not cs.logged_in() and not codex.installed() and not agy.installed():
            ttk.Label(body, wraplength=round(370 * k), justify="left", foreground="#b5482a",
                      text=tr("welcome.no_login")).pack(anchor="w", pady=(0, 12))

        row = ttk.Frame(body)                       # which plan to show
        row.pack(anchor="w", pady=(0, 8))
        ttk.Label(row, text=tr("welcome.source")).pack(side="left", padx=(0, 8))
        self.v_source = tk.StringVar(value="auto")
        for value, text in (("auto", tr("welcome.src_auto")), ("claude", "Claude"), ("codex", "Codex (GPT)"), ("agy", "Gemini")):
            ttk.Radiobutton(row, text=text, value=value, variable=self.v_source).pack(side="left", padx=(0, 10))
        row = ttk.Frame(body)                       # which corner
        row.pack(anchor="w", pady=(0, 10))
        ttk.Label(row, text=tr("welcome.corner")).pack(side="left", padx=(0, 8))
        self.v_corner = tk.StringVar(value="tr")
        for value, text in (("tl", "↖"), ("tr", "↗"), ("bl", "↙"), ("br", "↘")):
            ttk.Radiobutton(row, text=text, value=value, variable=self.v_corner).pack(side="left", padx=(0, 6))

        self.v_hooks = tk.BooleanVar(value=True)
        self.v_start = tk.BooleanVar(value=True)
        self.v_connect = tk.BooleanVar(value=not cs.logged_in())
        if not cs.logged_in():              # only the desktop app: offer to set Claude Code up
            ttk.Checkbutton(body, text=tr("welcome.connect"), variable=self.v_connect).pack(anchor="w", pady=(0, 4))
        ttk.Checkbutton(body, text=tr("welcome.hooks"),
                        variable=self.v_hooks).pack(anchor="w")
        ttk.Checkbutton(body, text=tr("welcome.autostart"),
                        variable=self.v_start).pack(anchor="w", pady=(4, 0))
        self.v_tasks = tk.BooleanVar(value=True)
        ttk.Checkbutton(body, text=tr("welcome.tasks"),
                        variable=self.v_tasks).pack(anchor="w", pady=(4, 0))
        self.v_skin = tk.BooleanVar(value=True)
        ttk.Checkbutton(body, text=tr("welcome.skin"),
                        variable=self.v_skin).pack(anchor="w", pady=(4, 0))
        ttk.Label(body, foreground="#777777", wraplength=round(370 * k), justify="left",
                  text=tr("welcome.hint")
                  ).pack(anchor="w", pady=(10, 14))
        btn = ttk.Button(body, text=tr("welcome.start"), command=self.done)
        btn.pack(anchor="e")
        btn.focus_set()
        win.bind("<Return>", lambda e: self.done())

        win.update_idletasks()
        x = (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (win.winfo_screenheight() - win.winfo_reqheight()) // 3
        win.geometry("+%d+%d" % (x, y))
        win.lift()
        win.focus_force()

    def done(self):
        err = cs.setup(hooks=self.v_hooks.get(), autostart=self.v_start.get())
        cs.update_config(tasks=self.v_tasks.get(), source=self.v_source.get(), corner=self.v_corner.get())
        self.win.destroy()
        self.on_done(err, connect=self.v_connect.get(), skin=self.v_skin.get())

    def skip(self):
        """Closing the welcome changes nothing; it shows again next time."""
        self.win.destroy()
        self.on_done(None)


# ---------------------------------------------------------------- startup

def dpi_aware():
    if not cs.WIN:
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def hide_from_dock():
    """A widget doesn't belong in the Dock. Tk registers a regular app at startup
    (it ignores LSUIElement), so switch the activation policy afterwards."""
    try:
        import ctypes
        import ctypes.util
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        get = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc))
        set_policy = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(
            ("objc_msgSend", objc))
        app = get(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
        set_policy(app, objc.sel_registerName(b"setActivationPolicy:"), 1)   # 1 = accessory
    except Exception:
        pass


def run(demo=False, selftest=0):
    global tk
    try:
        import tkinter
    except ImportError:
        if sys.stdout:
            print(tr("run.no_tk"))
        return 1
    tk = tkinter

    lock = cs.single_instance()
    if lock is None and not (demo or selftest):
        try:
            import socket
            with socket.create_connection(("127.0.0.1", cs.LOCK_PORT), timeout=1) as c:
                c.sendall(b"show")             # already running: make it wave
        except OSError:
            pass
        return 0

    dpi_aware()
    root = tk.Tk()
    root.withdraw()
    if cs.MAC:
        # Tk on macOS assumes 72 points per inch; 96 matches Windows and Linux.
        root.tk.call("tk", "scaling", 96 / 72)
        hide_from_dock()
    try:
        root.iconphoto(True, tk.PhotoImage(file=cs.resource("assets", "icon.png")))
    except Exception:
        pass

    app = {"widget": None, "welcome": None}

    def start(err=None, connect=False, skin=False):
        app["welcome"] = None
        w = app["widget"] = Widget(root, demo=demo)
        if connect:                            # agreed in the welcome screen: no second question
            root.after(1500, lambda: w.setup_claude_code(ask=False))
        if skin:                               # asked to pick a skin right away
            root.after(2500, w.open_creator)
        if err:
            w.st.error = err[:60]
        root.deiconify()
        if selftest:
            root.after(selftest * 1000, root.destroy)

    def poll_lock():
        """Listen to other copies or the uninstaller, also during the welcome."""
        msg = b""
        try:
            conn, _ = lock.accept()
        except (BlockingIOError, OSError):
            conn = None
        if conn:
            try:
                conn.settimeout(0.5)
                msg = conn.recv(16)
            except OSError:
                pass
            finally:
                conn.close()
        if msg.startswith(b"quit"):
            root.destroy()
            return
        try:                                   # a failing action must never stop the listening
            if msg.startswith(b"creator") and app["widget"]:      # `clawdy --skin`: open the creator
                app["widget"].open_creator()
            if msg.startswith(b"walk") and app["widget"]:
                app["widget"].maybe_walk(force=True)
                if not app["widget"].walk:
                    app["widget"].flash(tr("walk.busy"), 4)
            if msg.startswith(b"show"):
                if app["widget"]:
                    app["widget"].greet()
                elif app["welcome"]:
                    app["welcome"].win.lift()
                    app["welcome"].win.focus_force()
        except Exception as e:
            if app["widget"]:
                app["widget"].log("lock message", msg, e)
        root.after(200, poll_lock)

    if lock:
        poll_lock()
    if cs.load_config().get("setup_done") or demo or selftest:
        start()
    else:
        app["welcome"] = Welcome(root, on_done=start)
    root.mainloop()
    if app["widget"] and app["widget"].tray:
        app["widget"].tray.stop()
    return 0
