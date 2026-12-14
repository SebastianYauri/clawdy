"""Two monitors, on every system: Clawdy, its windows, its pet and its walks stay on ONE monitor.

CI machines have a single screen, so this splits the real screen into two simulated monitors
and makes Clawdy see them: the per-system functions that list monitors and give a monitor's
floor (xrandr/GDK on Linux, EnumDisplayMonitors/MonitorFromPoint on Windows, NSScreen on macOS)
are replaced by ones that answer with that layout. Everything else is the real app in demo
mode, with its own config folder, driven the way a person uses it: hover, click, right-click,
Settings, the skin creator, the corner buttons, dragging the card and the pet to the other
monitor, throwing the pet, unplugging a monitor, and the desktop walks of several costumes.
Every window it opens must stay on the monitor Clawdy is on (on a real second screen it would
show up there instead), and nothing may raise an error (the animations run all along).

Layouts: "side" (A | B, A primary), "stacked" (A above B), "left" (B | A: the primary on the
right, so the other monitor starts at x = 0 and the primary doesn't).

    python packaging/ci/monitors_test.py              every scenario, exit 1 on any failure
    python packaging/ci/monitors_test.py <scenario>   just one
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

SCENARIOS = ["actions_side", "actions_stacked", "actions_left", "restart_pet_side", "restart_pet_stacked",
             "restart_pet_left", "walk_sleigh", "walk_freighter", "walk_fly", "walk_fly_stacked", "walk_floor",
             "walk_web", "walk_plain"]

# Runs inside the app's process: fake the monitors, start the app, run the script, print JSON.
CHILD = r'''
import json, os, sys, time, traceback
sys.path.insert(0, __ROOT__)
import tkinter as tk
probe = tk.Tk(); SW, SH = probe.winfo_screenwidth(), probe.winfo_screenheight(); probe.destroy()
import clawdy_walk as w
import clawdy_gui as g

SCEN = __SCEN__
LAYOUT = "stacked" if "stacked" in SCEN else "left" if SCEN.endswith("left") else "side"
hw, hh = SW // 2, SH // 2
if LAYOUT == "stacked":
    A, B = (0, 0, SW, hh), (0, hh, SW, SH)
elif LAYOUT == "left":
    A, B = (hw, 0, SW, SH), (0, 0, hw, SH)
else:
    A, B = (0, 0, hw, SH), (hw, 0, SW, SH)
MONS = [(A, True), (B, False)]
DOCK = 40                                   # a taskbar/Dock on the primary only

def nearest(x, y):
    return w.nearest_monitor(MONS, x, y)
def floor_of(rect):
    return rect[3] - DOCK if tuple(rect) == MONS[0][0] else rect[3]

w._monitors_linux = lambda: MONS
w._monitors_windows = lambda: MONS
w._monitors_mac = lambda: MONS
w.monitors = lambda sw, sh: MONS or [((0, 0, sw, sh), True)]
w._monitor_windows = lambda x, y: (nearest(x, y), floor_of(nearest(x, y)))
w._monitor_mac = lambda x, y, sw, sh: (nearest(x, y), nearest(x, y)[1])
w._monitor_linux = lambda x, y, sw, sh: (nearest(x, y), nearest(x, y)[1])
w.workarea_bottom = lambda rect: floor_of(rect)
w.workarea_top = lambda rect: None

out = {"scenario": SCEN, "A": A, "B": B, "screen": [SW, SH], "steps": [], "errors": []}

def inside(rect, r):
    x, y, ww, hh_ = r
    return rect[0] <= x and x + ww <= rect[2] and rect[1] <= y and y + hh_ <= rect[3]

def wrect(win):
    win.update_idletasks()
    return (win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height())

class Ev:
    def __init__(self, x, y, xr, yr):
        self.x, self.y, self.x_root, self.y_root = x, y, xr, yr

def finish():
    print("RESULT " + json.dumps(out), flush=True)
    os._exit(0)

orig_log = g.Widget.log
def log(self, *a):                          # the app's own error log: an exception anywhere is a failure
    if any(isinstance(v, BaseException) for v in a):
        out["errors"].append(" ".join(str(v) for v in a)[:300])
    return orig_log(self, *a)
g.Widget.log = log

orig = g.Widget.__init__
def init(self, *a, **k):
    orig(self, *a, **k)
    W = self
    K = W.k
    cw, h = round(g.CW * K), round(g.H * K)

    def card():
        """What shows: the card, or for a pet its body down to its feet (the pet's window goes on
        below the feet, transparent, so the feet can stand right on the floor)."""
        x, y = W.win_xy()
        return (x, y, cw, round(g.FEET_Y * K) if W.pet else h)

    def step(name, ok, detail):
        out["steps"].append([name, bool(ok), detail])

    def check_on(name, mon, r, extra=""):
        if r[3] > mon[3] - mon[1]:               # taller than the monitor (small simulated halves
            r = (r[0], r[1], r[2], mon[3] - r[1])  # on a CI screen): its top and sides must be on it
            extra += " (taller than the monitor: top and sides checked)"
        step(name, inside(mon, r), "window %s, monitor %s%s" % (list(r), list(mon), extra))

    # ------------------------------------------------------------ the script
    script = []
    def later(ms):
        def deco(f):
            script.append((ms, f))
            return f
        return deco

    if SCEN.startswith("restart_pet"):
        @later(3500)
        def back():
            mon, floor = W.pet_floor()
            x, y = W.win_xy()
            cfg = g.cs.load_config()
            step("pet comes back to its monitor", tuple(mon) == B, "pet on %s, expected %s" % (list(mon), list(B)))
            step("pet comes back to its spot", x == cfg["pet_x"], "x=%d, saved %d" % (x, cfg["pet_x"]))
            step("pet stands on that monitor's floor", y == floor, "y=%d, floor %d" % (y, floor))

    elif SCEN.startswith("walk"):
        st = {"bad": [], "frames": 0, "t0": None}
        @later(2500)
        def go():
            W.ready, W.intro_t0, W.next_trip = True, None, 0
            W.maybe_walk(force=True)
            st["t0"] = time.time()
            step("walk starts", W.walk is not None, "mode %s" % getattr(W.walk, "mode", None))
            if W.walk:
                step("walk takes Clawdy's monitor", tuple(W.walk.mon) == B, "walk monitor %s" % (list(W.walk.mon),))
            watch()
        def watch():
            wk = W.walk
            if wk is not None:
                try:
                    r = wrect(wk.win)
                    if r[0] > -9000 and r[2] > 1 and getattr(wk, "_alpha", 1.0) > 0.02:
                        st["frames"] += 1
                        if not inside(B, r) and len(st["bad"]) < 4:
                            st["bad"].append([round(wk.t, 2), wk.phases[min(wk.i, len(wk.phases) - 1)][0]] + list(r))
                except tk.TclError:
                    pass
            if wk is None or time.time() - st["t0"] > 45:
                step("walk never leaves its monitor", not st["bad"] and st["frames"] > 20,
                     "%d frames, outside: %s" % (st["frames"], st["bad"] or "never"))
                step("walk ends back home", wk is None, "")
                W.root.after(200, finish_checks)
                return
            W.root.after(25, watch)

    else:   # actions_*: everything a person does, Clawdy starting at B's edge next to A
        @later(2500)
        def start():
            check_on("card starts on B", B, card())
        @later(300)
        def hover():
            W.on_motion(Ev(cw // 2, h // 3, 0, 0))
        @later(1500)
        def hover_check():
            step("hover opens the panel", W.e > 0.5, "e=%.2f" % W.e)
            check_on("panel stays on B", B, wrect(W.panel))
            W.on_leave(None)
        @later(1200)
        def click():
            x, y, _, _ = card()
            W.sessions_menu(x + 5, y + h - 5)
        @later(500)
        def click_check():
            check_on("click: chats menu on B", B, wrect(W.popup_menu.win))
            W.popup_menu.close()
        @later(300)
        def right():
            x, y, _, _ = card()
            W.popup(Ev(5, h - 5, x + 5, y + h - 5))
        @later(500)
        def right_check():
            check_on("right-click menu on B", B, wrect(W.popup_menu.win))
            W.popup_menu.close()
        @later(300)
        def settings():
            W.open_settings()
        @later(600)
        def settings_check():
            check_on("Settings on B", B, wrect(W.popup_menu.win))
            W.popup_menu.close()
        @later(300)
        def creator():
            W.open_creator()
        @later(1200)
        def creator_check():
            check_on("skin creator on B", B, wrect(W.popup_menu.win))
            W.popup_menu.close()
        for c in ("tl", "tr", "bl", "br"):
            def corner(c=c):
                W.set_corner(c)
            def corner_check(c=c):
                r = card()
                near_left = r[0] - B[0] < (B[2] - r[0] - r[2])
                near_top = r[1] - B[1] < (B[3] - r[1] - r[3])
                check_on("corner %s on B" % c, B, r, " (%s)" % ("left" if near_left else "right"))
                step("corner %s is that corner" % c, near_left == ("l" in c) and near_top == ("t" in c), "")
            script.append((300, corner))
            script.append((500, corner_check))

        def drag(to_x, to_y, slow=True):
            x, y, _, _ = card()
            W.press(Ev(cw // 2, h // 2 - 10, x + cw // 2, y + h // 2 - 10))
            steps = 12
            for i in range(1, steps + 1):
                W.drag(Ev(0, 0, round(x + cw // 2 + (to_x - x) * i / steps), round(y + h // 2 - 10 + (to_y - y) * i / steps)))
            if slow:
                W._vel = (0.0, 0.0)
            W.release(Ev(0, 0, to_x + cw // 2, to_y + h // 2 - 10))

        @later(300)
        def drag_card():
            drag((A[0] + A[2]) // 2 - cw // 2, (A[1] + A[3]) // 2 - h // 2)
        @later(700)
        def drag_card_check():
            check_on("card dragged to A stays on A", A, card())
            pos = g.cs.load_config().get("pos")
            step("dragged spot is saved on A", pos and inside(A, (pos[0], pos[1], cw, h)), "pos %s" % (pos,))
        @later(300)
        def card_back():
            W.set_corner("tl")                  # on A now; then to B's edge next to A
            W.move_to(*(lambda: ((B[0] + 2, B[1] + 200) if LAYOUT != "stacked" else (B[0] + 200, B[1] + 2)))())
        @later(400)
        def pet_on():
            W.v_pet.set(True)
            W.toggle_pet()
        @later(2500)
        def pet_on_check():
            mon, floor = W.pet_floor()
            step("pet mode: the pet is on B", tuple(mon) == B, "pet monitor %s" % (list(mon),))
            check_on("pet window on B", B, card())
        @later(300)
        def pet_drag():
            drag((A[0] + A[2]) // 2, floor_of(A) - h - 30)
        @later(2500)
        def pet_drag_check():
            mon, floor = W.pet_floor()
            x, y = W.win_xy()
            cfg = g.cs.load_config()
            step("pet dropped on A lands on A", tuple(mon) == A, "pet monitor %s" % (list(mon),))
            step("pet dropped on A stands on A's floor", abs(y - floor) <= 2, "y=%d floor=%d" % (y, floor))
            my = cfg.get("pet_mon_y")
            step("pet's monitor is saved (A)", my is not None and A[1] <= my < A[3], "pet_mon_y=%s" % my)
        fl = {"bad": [], "t0": None, "n": 0}
        @later(300)
        def throw():
            x, y = W.win_xy()
            vx = 3200.0 if LAYOUT == "side" else -3200.0       # towards B
            vy = 3200.0 if LAYOUT == "stacked" else -1800.0
            W._fling = [float(x), float(y), vx, vy, time.time()]
            fl["t0"] = time.time()
            watch_fling()
        def watch_fling():
            r = card()
            fl["n"] += 1
            if not inside(A, r) and len(fl["bad"]) < 4:
                fl["bad"].append(list(r))
            if W._fling and time.time() - fl["t0"] < 8:
                W.root.after(20, watch_fling)
            else:
                step("thrown towards B, the pet stays on A", not fl["bad"], "%d frames, outside: %s" % (fl["n"], fl["bad"] or "never"))
                mon, floor = W.pet_floor()
                step("the throw ends on A's floor", W._fling is None and abs(W.win_xy()[1] - floor) <= 2,
                     "y=%d floor=%d" % (W.win_xy()[1], floor))
        script.append((9000, lambda: None))
        @later(300)
        def pet_corner():
            W.set_corner("tr")
        @later(600)
        def pet_corner_check():
            check_on("pet corner on A", A, card())
        @later(300)
        def pet_off():
            W.v_pet.set(False)
            W.toggle_pet()
        @later(1200)
        def to_b():
            W.move_to(B[0] + 100, B[1] + 100)
            g.cs.update_config(pos=[B[0] + 100, B[1] + 100])
        @later(600)
        def unplug():
            MONS[:] = [(A, True)]
            W.watch_screens()
        @later(1500)
        def unplug_check():
            check_on("B unplugged: Clawdy comes back to A", A, card())
        @later(300)
        def crew():
            now = time.time()
            W.update_crew([("s1", "typing", now), ("s2", "building", now), ("s3", "reading", now)], now)
        @later(2500)
        def crew_check():
            step("crew of sessions draws", len(W.crew) == 2, "%d minis" % len(W.crew))

    def finish_checks():
        step("no errors in the app (animations ran all along)", not out["errors"], "; ".join(out["errors"][:3]))
        finish()

    def run(i=0):
        if i >= len(script):
            if not SCEN.startswith("walk"):
                finish_checks()
            return
        ms, f = script[i]
        def call():
            try:
                f()
            except Exception:
                out["steps"].append([getattr(f, "__name__", "step"), False, traceback.format_exc()[-400:]])
            run(i + 1)
        W.root.after(ms, call)
    run()
    W.root.after(120000, finish)                 # never hang CI

g.Widget.__init__ = init
g.run(demo=True)
'''


def config_for(scen, sw, sh):
    """The saved state each scenario starts from (B: the second monitor, where Clawdy is)."""
    cfg = {"setup_done": True, "size": 1.0, "walks": False, "source": "claude", "alerts": False,
           "costume": "none", "character": {"color": "orange"}, "corner": "br"}
    hw, hh = sw // 2, sh // 2
    stacked, left = "stacked" in scen, scen.endswith("left")
    if scen.startswith("restart_pet"):
        if stacked:
            cfg.update(pet=True, pet_x=sw // 3, pet_y=None, pet_mon_y=hh + hh // 2)
        elif left:
            cfg.update(pet=True, pet_x=hw // 3, pet_y=None, pet_mon_y=sh // 2)
        else:
            cfg.update(pet=True, pet_x=hw + hw // 2, pet_y=None, pet_mon_y=sh // 2)
    elif scen.startswith("actions"):
        # on B, right at its edge next to A: menus and windows that open "to the left" or
        # "above" would land on A
        cfg.update(pet=False, pos=[sw // 3, hh + 2] if stacked else [2, sh // 3] if left else [hw + 2, sh // 3])
    else:
        costume = {"walk_sleigh": "santa", "walk_freighter": "wookiee", "walk_fly": "witch",
                   "walk_fly_stacked": "witch", "walk_floor": "frank", "walk_web": "spidey",
                   "walk_plain": "none"}[scen]
        sys.path.insert(0, ROOT)
        import clawdy_character as c
        ch = {"color": "orange", "skin": None, "color_preset": False}
        ch.update({s: None for s in c.SLOTS})
        ch.update(c.PRESETS[costume])
        cfg.update(pet=False, walks=True, costume=costume, character=ch)
        cfg["pos"] = [sw // 2, hh + 10] if stacked else [hw + hw // 2 - 60, sh // 3]
    return cfg


def screen_size():
    import tkinter as tk
    r = tk.Tk()
    s = r.winfo_screenwidth(), r.winfo_screenheight()
    r.destroy()
    return s


def run(scen):
    sw, sh = screen_size()
    home = tempfile.mkdtemp(prefix="clawdy-mon-")
    env = dict(os.environ, HOME=home, USERPROFILE=home, CLAWDY_LANG="en",
               APPDATA=os.path.join(home, "Roaming"), LOCALAPPDATA=os.path.join(home, "Local"),
               XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_CACHE_HOME=os.path.join(home, ".cache"))
    where = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import clawdy_system as cs; print(cs.CONFIG)" % ROOT],
                           env=env, capture_output=True, text=True).stdout.strip()
    os.makedirs(os.path.dirname(where), exist_ok=True)
    with open(where, "w") as f:
        json.dump(config_for(scen, sw, sh), f)
    code = CHILD.replace("__ROOT__", repr(ROOT)).replace("__SCEN__", repr(scen))
    try:
        r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=180)
        line = next((l for l in r.stdout.splitlines() if l.startswith("RESULT ")), None)
        if not line:
            return [[scen, False, "no result:\n" + (r.stdout + r.stderr)[-1500:]]]
        return json.loads(line[7:])["steps"]
    except subprocess.TimeoutExpired:
        return [[scen, False, "timed out"]]
    finally:
        shutil.rmtree(home, ignore_errors=True)


def main():
    scens = sys.argv[1:] or SCENARIOS
    total = failed = 0
    for scen in scens:
        print("== %s" % scen, flush=True)
        for name, ok, detail in run(scen):
            total += 1
            failed += not ok
            print("  %s  %-48s %s" % ("ok  " if ok else "FAIL", name, detail if not ok or os.environ.get("VERBOSE") else ""), flush=True)
    print("%d of %d checks passed" % (total - failed, total))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
