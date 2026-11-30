"""The character creator: a dark window in Clawdy's style with a live preview,
a row of colors, a row of parts per slot, the user's own skins and presets.
Every click applies at once to the widget and is remembered."""
import math
import os
import shutil
import time

import clawdy_character as character
from clawdy_i18n import t as tr

MW, PAD = 400, 12
TILE, GAP = 44, 47
PER_ROW = (MW - 2 * PAD + (GAP - TILE)) // GAP
PREVIEW_H = 118
# the presets, by collection: (key, [presets]); each gets a header with its own little icon
GROUPS = [("classic", ["none", "cowboy", "chef", "pirate", "astronaut", "ninja"]),
          ("halloween", ["witch", "pumpkin", "ghost", "vampire", "frank"]),
          ("xmas", ["santa", "elf", "reindeer", "snowman", "gingerbread", "tree"]),
          ("avengers", ["iron", "captain", "thunder", "hulk", "spidey", "doom"]),
          ("starwars", ["jedi", "sith", "trooper", "droid", "hunter", "wookiee"]),
          ("potter", ["wizard", "bookworm", "ginger", "headmaster", "potions", "darklord"])]


class Creator:
    def __init__(self, w, x_root, y_root):
        import tkinter as tk
        from clawdy_gui import CARD, ORANGE, DIM, TXT, hx, round_rect
        self.tk, self.hx, self.round_rect = tk, hx, round_rect
        self.CARD, self.ORANGE, self.DIM, self.TXT = CARD, ORANGE, DIM, TXT
        self.w, self.k = w, w.k
        self.closed, self.hover, self.hits = False, None, []
        self.flash_text, self.flash_until = "", 0.0
        self.t0, self.pop_at = time.time(), -1.0
        self.tab = "presets"                 # one group of tiles at a time keeps the window short
        self.win = tk.Toplevel(w.root)
        self.h = self.layout_height()
        pw, ph = round(MW * self.k), round(self.h * self.k)
        self.canvas = w.make_window(self.win, pw, ph)
        self.win.geometry("+%d+%d" % w.fit_on_monitor(x_root, y_root, pw, ph))
        self.win.update_idletasks()
        w.round_corners(self.win, pw, ph, radius=14)
        c = self.canvas
        c.bind("<Motion>", self.on_motion)
        c.bind("<Enter>", self.on_motion)
        c.bind("<Leave>", lambda e: self.set_hover(None))
        c.bind("<Button-1>", self.on_click)
        self.win.bind("<Escape>", lambda e: self.close())
        self.draw()
        try:
            self.win.focus_force()
        except tk.TclError:
            pass
        self.win.after(120, self.tick)

    # -------- layout --------
    def tabs(self):
        out = ["presets"] + list(character.SLOTS)
        if character.user_skins():
            out.append("skin")
        return out

    def rows(self):
        """[(kind, label, y)] top to bottom, in units: colour, the tabs, one tab's tiles, buttons."""
        y = 34 + PREVIEW_H + 12
        out = [("color", tr("creator.color"), y)]
        y += 36
        out.append(("tabs", "", y))
        y += 30
        if self.tab not in self.tabs():
            self.tab = "presets"
        if self.tab == "presets":
            out.append(("presets", tr("creator.presets"), y))
            y += 18 + 24 + 6                                  # the Auto pill
            for key, names in GROUPS:
                y += 20 + ((len(names) + 5) // 6) * 24 + 4   # header + rows of pills
            y += 2
        else:
            n = len(character.PARTS[self.tab]) + 1 if self.tab != "skin" else len(character.user_skins()) + 1
            out.append((self.tab, tr("creator." + ("mine" if self.tab == "skin" else self.tab)), y))
            y += 18 + self.tile_rows(n) * GAP + 7
        out.append(("buttons", "", y))
        return out

    @staticmethod
    def tile_rows(n):
        return (n + PER_ROW - 1) // PER_ROW

    def layout_height(self):
        return self.rows()[-1][2] + 26 + PAD

    # -------- drawing --------
    def draw(self):
        c, k, w = self.canvas, self.k, self.w
        hx = self.hx
        S = lambda v: v * k
        fam = w.fam
        font = lambda size, bold=False: (fam, max(6, round(size * w.scale)), "bold" if bold else "normal")
        c.delete("all")
        self.hits = []
        self.round_rect(c, 0, 0, S(MW) - 1, S(self.h) - 1, S(14), fill=hx(self.CARD),
                        outline=hx((0.30, 0.27, 0.25)))
        c.create_text(S(PAD), S(14), text=tr("creator.title"), anchor="w", fill=hx(self.ORANGE), font=font(11, True))
        self.button(MW - PAD - 18, 5, 18, 18, "×", self.close, plain=True)

        # preview
        px0, py0, px1, py1 = PAD, 34, MW - PAD, 34 + PREVIEW_H
        self.round_rect(c, S(px0), S(py0), S(px1), S(py1), S(10), fill=hx((0.15, 0.135, 0.125)), outline="")
        ch = w.character_now()
        pose = self.pose(time.time() - self.t0)
        w.draw_still(c, S(MW / 2), S(py0 + PREVIEW_H / 2 + 14), 1.3 * k, ch, **pose)
        name = next((tr("costume." + p) for p in character.PRESET_ORDER if character.matches(ch, p)), None)
        if w.costume_pref == "auto":
            name = tr("costume.auto") + " · " + tr("costume." + w.costume())
        c.create_text(S(px0 + 10), S(py0 + 11), text=name or tr("creator.custom"), anchor="w", fill=hx(self.DIM), font=font(7))
        if time.time() < self.flash_until:
            c.create_text(S(px1 - 10), S(py0 + 11), text=self.flash_text, anchor="e", fill=hx(self.ORANGE), font=font(7, True))

        for kind, label, y in self.rows():
            if kind == "buttons":
                labels = [(tr("creator.random"), self.random), (tr("creator.import"), self.import_png),
                          (tr("creator.draw"), self.draw_own), (tr("creator.close"), self.close)]
                bw = (MW - 2 * PAD - 3 * 6) / 4
                for i, (text, fn) in enumerate(labels):
                    self.button(PAD + i * (bw + 6), y, bw, 22, text, fn)
                continue
            if kind == "tabs":
                names = self.tabs()
                tw = (MW - 2 * PAD - (len(names) - 1) * 5) / len(names)
                for i, name in enumerate(names):
                    text = tr("creator." + ("mine" if name == "skin" else name))
                    self.pill(PAD + i * (tw + 5), y, tw, 22, text, name == self.tab, lambda name=name: self.show(name))
                continue
            if kind in character.SLOTS or kind == "skin":        # the hovered (else the worn) part's name
                hov = self.hover if isinstance(self.hover, tuple) and self.hover[0] == kind else None
                pick = hov[1] if hov else ch.get(kind)
                if pick:
                    label += "  ·  " + (pick if kind == "skin" else tr("part." + pick))
                else:
                    label += "  ·  " + tr("creator.none")
            c.create_text(S(PAD), S(y + 6), text=label, anchor="w", fill=hx(self.DIM), font=font(7, True))
            if kind == "color":
                for i, (key, rgb) in enumerate(character.COLORS):
                    cx, cy = PAD + 10 + i * 26 + 60, y + 6
                    r = 8 if key == ch["color"] else 6.5
                    if key == ch["color"]:
                        c.create_oval(S(cx - 10), S(cy - 10), S(cx + 10), S(cy + 10), outline=hx(self.ORANGE), width=max(1, round(S(1.5))))
                    c.create_oval(S(cx - r), S(cy - r), S(cx + r), S(cy + r), fill=hx(rgb), outline="")
                    self.hits.append(((cx - 11, cy - 11, cx + 11, cy + 11), lambda key=key: self.set("color", key)))
            elif kind == "presets":
                pw = (MW - 2 * PAD - 5 * 4) / 6
                on = w.costume_pref == "auto"
                self.pill(PAD, y + 18, pw, 20, tr("costume.auto"), on, lambda: self.preset("auto"))
                c.create_text(S(PAD + pw + 10), S(y + 28), text=tr("creator.auto_hint"), anchor="w", fill=hx(self.DIM), font=font(6.5))
                yy = y + 18 + 24 + 6
                for key, names in GROUPS:
                    self.icon(key, PAD, yy + 2)
                    c.create_text(S(PAD + 18), S(yy + 8), text=tr("creator.group." + key), anchor="w",
                                  fill=hx(self.DIM), font=font(7, True))
                    yy += 20
                    for i, p in enumerate(names):
                        col, row = i % 6, i // 6
                        x1, y1 = PAD + col * (pw + 4), yy + row * 24
                        on = w.costume_pref != "auto" and character.matches(ch, p)
                        self.pill(x1, y1, pw, 20, tr("costume." + p), on, lambda p=p: self.preset(p))
                    yy += ((len(names) + 5) // 6) * 24 + 4
            else:
                options = [None] + (character.PARTS[kind] if kind != "skin" else [n for n, _ in character.user_skins()])
                for i, opt in enumerate(options):
                    x1, y1 = PAD + (i % PER_ROW) * GAP, y + 16 + (i // PER_ROW) * GAP
                    on = (ch.get(kind) == opt) if kind != "skin" else (ch.get("skin") == opt)
                    hot = self.hover == (kind, opt)
                    fill = (0.30, 0.22, 0.19) if on else ((0.22, 0.20, 0.19) if hot else (0.17, 0.155, 0.145))
                    self.round_rect(c, S(x1), S(y1), S(x1 + TILE), S(y1 + TILE), S(6), fill=hx(fill),
                                    outline=hx(self.ORANGE) if on else "")
                    self.tile(kind, opt, x1, y1)
                    self.hits.append(((x1, y1, x1 + TILE, y1 + TILE), lambda kind=kind, opt=opt: self.set(kind, opt)))
                    self.hits[-1] = (self.hits[-1][0], self.hits[-1][1], (kind, opt))

    def pose(self, t):
        """A little show that loops: idle, wave, jump, look around, spin, squash."""
        p = dict(eye="open", arm_l=0.0, arm_r=0.0, eye_dx=0.0, eye_dy=0.0, step=None, tuck=False,
                 dy=0.0, sx=1.0, sy=1.0, rot=0.0)
        q = t % 12.0
        if (t % 3.7) < 0.14 and q < 9:
            p["eye"] = "closed"
        if q < 3.0:                                      # idle: breathe and bob
            p["dy"] = math.sin(t * 2.2) * 1.5
            p["sy"] = 1 + math.sin(t * 2.2) * 0.012
        elif q < 5.0:                                    # wave
            p["arm_r"] = -9 + math.sin(t * 16) * 4
            p["eye"] = "happy"
        elif q < 7.0:                                    # two hops
            h = abs(math.sin((q - 5.0) * math.pi))
            p["dy"] = -h * 17
            p["sy"], p["sx"] = 1 + 0.08 * h, 1 - 0.05 * h
            p["tuck"] = h > 0.35
            if h < 0.08:
                p["sy"], p["sx"] = 0.9, 1.08
        elif q < 9.0:                                    # look around
            p["eye_dx"] = -2.5 if (q - 7.0) < 0.7 else (2.5 if (q - 7.0) < 1.4 else 0.0)
            p["step"] = int(t * 2) % 2 if (q - 7.0) > 1.4 else None
        elif q < 10.5:                                   # spin
            a = (q - 9.0) / 1.5 * 2 * math.pi
            p["sx"] = math.cos(a)
            p["eye"] = "back" if p["sx"] < 0 else "open"
            p["dy"] = -abs(math.sin(a)) * 4
        else:                                            # stretch and yawn
            s = math.sin((q - 10.5) / 1.5 * math.pi)
            p["sy"], p["sx"] = 1 + 0.16 * s, 1 - 0.08 * s
            p["arm_l"] = p["arm_r"] = -8 * s
            p["eye"] = "closed" if s > 0.3 else "open"
        since = time.time() - self.pop_at
        if 0 <= since < 0.3:                             # something was just picked: a little pop
            b = math.sin(since / 0.3 * math.pi)
            p["sy"] *= 1 + 0.18 * b
            p["sx"] *= 1 + 0.12 * b
        return p

    def tile(self, slot, name, x1, y1):
        """Clawdy wearing just this part (or nothing), small."""
        k, w = self.k, self.w
        s = 0.46 * k
        cx, cy = (x1 + TILE / 2) * k, (y1 + TILE / 2 + 9) * k
        ch = {"color": w.character_now()["color"], slot: name}
        w.draw_still(self.canvas, cx, cy, s, ch, "open")

    def icon(self, key, x, y):
        """A 12×12 pixel icon for a collection, drawn by hand: ours, not anyone's logo."""
        c, k = self.canvas, self.k
        S = lambda v: v * k
        hx = self.hx

        def px(gx, gy, col, w_=1, h_=1):
            c.create_rectangle(S(x + gx), S(y + gy), S(x + gx + w_), S(y + gy + h_), fill=hx(col), width=0)
        if key == "classic":                                  # a little Clawdy
            px(1, 2, (0.85, 0.47, 0.34), 10, 7)
            px(0, 4, (0.85, 0.47, 0.34), 12, 2)
            px(3, 4, (0.1, 0.08, 0.07), 1, 2)
            px(8, 4, (0.1, 0.08, 0.07), 1, 2)
            px(3, 9, (0.70, 0.36, 0.26), 1, 2)
            px(8, 9, (0.70, 0.36, 0.26), 1, 2)
        elif key == "halloween":                              # a pumpkin
            px(5, 0, (0.31, 0.55, 0.21), 2, 2)
            px(1, 2, (0.95, 0.55, 0.15), 10, 8)
            px(0, 4, (0.95, 0.55, 0.15), 12, 5)
            px(3, 5, (0.25, 0.12, 0.05), 2, 2)
            px(7, 5, (0.25, 0.12, 0.05), 2, 2)
            px(4, 8, (0.25, 0.12, 0.05), 4, 1)
        elif key == "xmas":                                   # a tree with a star
            px(5, 0, (1.0, 0.85, 0.35), 2, 2)
            px(4, 2, (0.18, 0.62, 0.31), 4, 2)
            px(3, 4, (0.18, 0.62, 0.31), 6, 2)
            px(2, 6, (0.18, 0.62, 0.31), 8, 2)
            px(1, 8, (0.18, 0.62, 0.31), 10, 2)
            px(5, 10, (0.45, 0.28, 0.12), 2, 2)
            px(4, 5, (1.0, 0.29, 0.29)); px(7, 7, (0.35, 0.80, 1.0)); px(3, 9, (1.0, 0.85, 0.35))
        elif key == "starwars":                               # a lightsaber
            px(2, 9, (0.55, 0.57, 0.62), 3, 2)
            px(1, 9, (0.25, 0.26, 0.30), 1, 2)
            for i in range(7):
                px(5 + i, 8 - i, (0.55, 0.85, 1.0), 1, 1)
                px(5 + i, 9 - i, (0.85, 0.96, 1.0), 1, 1)
        elif key == "potter":                                 # a lightning bolt
            for gx, gy, w_ in ((6, 0, 3), (5, 2, 3), (4, 4, 3), (4, 5, 6), (6, 6, 3), (5, 8, 3), (4, 10, 2)):
                px(gx, gy, (1.0, 0.82, 0.25), w_, 2 if gy < 10 else 2)
        elif key == "avengers":                               # an A in a ring
            px(2, 0, (0.75, 0.78, 0.84), 8, 1); px(2, 11, (0.75, 0.78, 0.84), 8, 1)
            px(0, 2, (0.75, 0.78, 0.84), 1, 8); px(11, 2, (0.75, 0.78, 0.84), 1, 8)
            px(1, 1, (0.75, 0.78, 0.84)); px(10, 1, (0.75, 0.78, 0.84)); px(1, 10, (0.75, 0.78, 0.84)); px(10, 10, (0.75, 0.78, 0.84))
            px(5, 2, (0.90, 0.92, 0.96), 2, 1); px(4, 3, (0.90, 0.92, 0.96), 1, 3); px(7, 3, (0.90, 0.92, 0.96), 1, 3)
            px(3, 6, (0.90, 0.92, 0.96), 1, 4); px(8, 6, (0.90, 0.92, 0.96), 1, 4); px(4, 6, (0.90, 0.92, 0.96), 4, 1)
            px(8, 9, (0.90, 0.92, 0.96), 2, 1)

    def pill(self, x, y, w_, h, text, on, fn):
        c, k = self.canvas, self.k
        S = lambda v: v * k
        hot = self.hover == text
        fill = self.ORANGE if on else ((0.26, 0.23, 0.22) if hot else (0.19, 0.17, 0.16))
        self.round_rect(c, S(x), S(y), S(x + w_), S(y + h), S(8), fill=self.hx(fill), outline="")
        c.create_text(S(x + w_ / 2), S(y + h / 2), text=text, fill=self.hx((0.12, 0.09, 0.08) if on else self.TXT),
                      font=(self.w.fam, max(6, round(6.5 * self.w.scale)), "bold" if on else "normal"))
        self.hits.append(((x, y, x + w_, y + h), fn, text))

    def button(self, x, y, w_, h, text, fn, plain=False):
        c, k = self.canvas, self.k
        S = lambda v: v * k
        hot = self.hover == text
        if not plain:
            self.round_rect(c, S(x), S(y), S(x + w_), S(y + h), S(8),
                            fill=self.hx((0.28, 0.24, 0.22) if hot else (0.21, 0.19, 0.18)), outline="")
        c.create_text(S(x + w_ / 2), S(y + h / 2), text=text,
                      fill=self.hx(self.ORANGE if (hot or plain) else self.TXT),
                      font=(self.w.fam, max(6, round((9 if plain else 6.5) * self.w.scale)), "bold"))
        self.hits.append(((x, y, x + w_, y + h), fn, text))

    # -------- behaviour --------
    def find(self, ev):
        x, y = ev.x / self.k, ev.y / self.k
        for box, fn, *tag in self.hits:
            if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
                return fn, (tag[0] if tag else None)
        return None, None

    def set_hover(self, tag):
        if tag != self.hover:
            self.hover = tag
            self.draw()

    def show(self, tab):
        self.tab = tab
        self.hover = None
        self.refit()

    def on_motion(self, ev):
        fn, tag = self.find(ev)
        self.set_hover(tag if fn else None)

    def on_click(self, ev):
        fn, _ = self.find(ev)
        if fn:
            fn()

    def set(self, slot, value):
        ch = dict(self.w.character_now())
        self.pop_at = time.time()
        if slot == "skin":
            ch["skin"] = None if ch.get("skin") == value else value
        elif slot == "color":
            ch["color"], ch["color_preset"] = value, False
        else:
            ch["skin"] = None
            ch[slot] = value
        self.apply(ch)

    def preset(self, name):
        if name == "auto":
            self.w.set_costume("auto")
        else:
            cur = self.w.character
            base = "orange" if cur.get("color_preset") else cur["color"]   # a preset's own colour doesn't stick
            self.apply(character.preset(name, base))
        self.refit()

    def random(self):
        self.apply(character.shuffle(self.w.character_now()))

    def apply(self, ch):
        self.w.set_character(ch)
        self.pop_at = time.time()
        self.draw()

    def import_png(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(parent=self.win, title=tr("creator.import"),
                                          filetypes=[("PNG", "*.png")])
        if not path:
            return
        try:
            img = self.tk.PhotoImage(file=path)
            ok = (img.width(), img.height()) in ((32, 32), (64, 64))     # a part, or an HD part
        except Exception:
            ok = False
        if not ok:
            self.say(tr("creator.bad_png"))
            return
        name = os.path.splitext(os.path.basename(path))[0].replace(" ", "-")
        os.makedirs(character.skins_folder(), exist_ok=True)
        shutil.copy2(path, os.path.join(character.skins_folder(), name + ".png"))
        ch = dict(self.w.character_now())
        ch["skin"] = name
        self.apply(ch)
        self.refit()

    def draw_own(self):
        self.w.design_costumes()

    def say(self, text):
        self.flash_text, self.flash_until = text, time.time() + 3
        self.draw()

    def refit(self):
        """Rows may have appeared or gone (user skins): resize the window."""
        h = self.layout_height()
        if h != self.h:
            self.h = h
            pw, ph = round(MW * self.k), round(h * self.k)
            self.canvas.config(width=pw, height=ph)
            self.win.geometry("%dx%d" % (pw, ph))
            self.win.update_idletasks()
            self.w.round_corners(self.win, pw, ph, radius=14)
        self.draw()

    def tick(self):
        if self.closed:
            return
        self.draw()                                    # the preview plays its little show
        self.win.after(50, self.tick)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.w.popup_menu is self:
            self.w.popup_menu = None
        try:
            self.win.destroy()
        except Exception:
            pass
