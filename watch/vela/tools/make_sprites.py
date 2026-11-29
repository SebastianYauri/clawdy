#!/usr/bin/env python3
"""Clawdy's frames for the watch app: one short pixel-art loop per state, drawn from the same
sprite as the desktop share card, plus the app icon.

    python watch/vela/tools/make_sprites.py

Writes src/common/clawdy/<state>_<n>.png, src/common/frames.js and src/common/logo.png.
Needs Pillow.
"""
import json
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(APP)))
from clawdy_share import SPRITE  # noqa: E402

CELL = 8                       # pixels per sprite cell
GW, GH = 22, 17                # grid: room around Clawdy for props
OX, OY = 4, 6                  # where the 14x9 body goes in the grid
ORANGE = (217, 119, 87, 255)
EYE = (26, 20, 18, 255)
WHITE = (245, 237, 224, 255)
DIM = (150, 142, 132, 255)
GREY = (110, 104, 98, 255)
YELLOW = (242, 196, 64, 255)
RED = (232, 90, 79, 255)
GREEN = (115, 199, 115, 255)
BLUE = (102, 166, 235, 255)
WOOD = (150, 100, 60, 255)
CONFETTI = [RED, BLUE, YELLOW, GREEN, (215, 128, 230, 255)]


class Frame:
    def __init__(self):
        self.img = Image.new("RGBA", (GW * CELL, GH * CELL), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def px(self, x, y, color):
        if 0 <= x < GW and 0 <= y < GH:
            self.d.rectangle([x * CELL, y * CELL, (x + 1) * CELL - 1, (y + 1) * CELL - 1], color)

    def dots(self, pts, color):
        for x, y in pts:
            self.px(x, y, color)

    def body(self, dy=0, body=ORANGE, eyes="open", legs=0, arms_up=False):
        """Clawdy. eyes: open, closed, x, wide. legs: 0/1 to step. arms_up: raise the claws."""
        for r, row in enumerate(SPRITE):
            for c, ch in enumerate(row):
                if ch == ".":
                    continue
                x, y = OX + c, OY + r + dy
                if ch == "A" and arms_up:
                    y -= 2
                if ch == "L" and legs and c in (3, 8):
                    continue                            # lift alternate legs
                if ch == "L" and legs and c in (5, 10):
                    y -= 0
                if ch == "E":
                    if eyes == "closed":
                        self.px(x, y, body)
                        if r == 3:
                            self.px(x, y, EYE)
                        continue
                    if eyes == "x":
                        self.px(x, y, body)
                        continue
                    self.px(x, y, EYE)
                    continue
                self.px(x, y, body)
        if eyes == "x":                                  # little crosses where the eyes were
            for ex in (OX + 4, OX + 9):
                y = OY + 2 + dy
                self.dots([(ex - 1, y), (ex + 1, y), (ex, y + 1), (ex - 1, y + 2), (ex + 1, y + 2)], EYE)
        if arms_up:                                      # fill the arm's shoulder
            self.dots([(OX, OY + 2 + dy), (OX + 1, OY + 2 + dy), (OX + 12, OY + 2 + dy), (OX + 13, OY + 2 + dy)],
                      body)

    def text(self, x, y, rows, color):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == "#":
                    self.px(x + i, y + j, color)


Z = ["###", "..#", ".#.", "#..", "###"]
BANG = ["#", "#", "#", ".", "#"]
QUESTION = ["##.", "..#", ".#.", "...", ".#."]


def idle():
    out = []
    for i in range(2):
        f = Frame()
        f.body(eyes="closed", dy=i)
        f.text(17, 1 + i, Z, DIM)
        if i:
            f.text(19, 0, ["##", ".#", "##"], DIM)
        out.append(f)
    return out


def thinking():
    out = []
    for n in range(1, 4):
        f = Frame()
        f.body()
        f.dots([(16, 4), (17, 3)], WHITE)                # bubble tail
        f.d.rectangle([14 * CELL, 0, 21 * CELL - 1, 3 * CELL - 1], WHITE)
        for k in range(n):
            f.px(15 + 2 * k, 1, EYE)
        out.append(f)
    return out


def typing():
    out = []
    for i in range(3):
        f = Frame()
        f.body(dy=0, legs=i % 2)
        # laptop in front
        f.d.rectangle([7 * CELL, 13 * CELL, 15 * CELL - 1, 14 * CELL - 1], GREY)
        f.d.rectangle([6 * CELL, 14 * CELL, 16 * CELL - 1, 15 * CELL - 1], DIM)
        f.text(1 + i * 6 % 14, 1, [["#.#", ".#.", "#.#"], ["##", "#.", "##"], [".#", "#.", ".#"]][i], BLUE)
        out.append(f)
    return out


def building():
    out = []
    for up in (True, False):
        f = Frame()
        f.body(arms_up=up)
        hx, hy = (18, 1) if up else (19, 6)
        f.d.rectangle([hx * CELL, hy * CELL, (hx + 1) * CELL - 1, (hy + 4) * CELL - 1], WOOD)   # handle
        f.d.rectangle([(hx - 1) * CELL, hy * CELL, (hx + 3) * CELL - 1, (hy + 1) * CELL - 1], DIM)
        if not up:
            f.dots([(21, 9), (20, 10), (21, 11)], YELLOW)   # sparks
        out.append(f)
    return out


def reading():
    out = []
    for i in range(2):
        f = Frame()
        f.body()
        f.d.rectangle([6 * CELL, 11 * CELL, 16 * CELL - 1, 16 * CELL - 1], BLUE)
        f.d.rectangle([7 * CELL, 12 * CELL, 15 * CELL - 1, 15 * CELL - 1], WHITE)
        f.d.line([11 * CELL, 12 * CELL, 11 * CELL, 15 * CELL], fill=GREY, width=2)
        for row in (13, 14):
            f.d.line([(8 if i == 0 else 12) * CELL, row * CELL + 3, (10 if i == 0 else 14) * CELL, row * CELL + 3],
                     fill=GREY, width=2)
        out.append(f)
    return out


def groove():
    out = []
    for i in range(2):
        f = Frame()
        f.body(dy=i, legs=i)
        y = OY - 1 + i
        f.d.rectangle([(OX + 1) * CELL, y * CELL, (OX + 13) * CELL - 1, y * CELL + 3], GREY)   # headband
        f.dots([(OX + 1, y + 1), (OX + 1, y + 2), (OX + 12, y + 1), (OX + 12, y + 2)], RED)
        f.text(1 if i else 18, 2, [".#", ".#", "##"], YELLOW)  # notes
        out.append(f)
    return out


def juggling():
    spots = [[(3, 3), (11, 0), (18, 3)], [(6, 1), (14, 1), (19, 5)], [(2, 5), (9, 1), (16, 1)]]
    out = []
    for i, pts in enumerate(spots):
        f = Frame()
        f.body(arms_up=i != 1)
        for (x, y), col in zip(pts, (RED, BLUE, GREEN)):
            f.d.ellipse([x * CELL, y * CELL, (x + 2) * CELL - 1, (y + 2) * CELL - 1], col)
        out.append(f)
    return out


def sweeping():
    out = []
    for i in range(2):
        f = Frame()
        f.body(legs=i)
        x = 1 if i == 0 else 17
        f.d.line([x * CELL + 20, 6 * CELL, (x + 1) * CELL, 15 * CELL], fill=WOOD, width=6)
        f.d.rectangle([(x - 1) * CELL, 15 * CELL, (x + 3) * CELL - 1, 17 * CELL - 1], YELLOW)
        f.dots([(x + 4, 16), (x + 5, 15)], DIM)
        out.append(f)
    return out


def notification():
    out = []
    for col in (YELLOW, WHITE):
        f = Frame()
        f.body(arms_up=col == YELLOW, eyes="open")
        f.text(10, 0, BANG, col)
        f.text(11, 0, BANG, col)
        out.append(f)
    return out


def error():
    out = []
    for i in range(2):
        f = Frame()
        f.body(eyes="x")
        for (x, y) in ((16 + i, 2 - i), (18 + i, 1), (17, 0 + i)):
            f.d.ellipse([x * CELL, y * CELL, (x + 2) * CELL, (y + 2) * CELL], GREY)
        out.append(f)
    return out


def happy():
    bits = [[(1, 2), (6, 0), (15, 1), (20, 3), (3, 8), (19, 9)], [(2, 4), (8, 1), (13, 0), (19, 1), (1, 10), (20, 11)],
            [(1, 6), (5, 2), (16, 3), (20, 6), (2, 12), (19, 13)]]
    out = []
    for i, pts in enumerate(bits):
        f = Frame()
        f.body(dy=-2 if i == 1 else 0, arms_up=True)
        for k, p in enumerate(pts):
            f.px(p[0], p[1], CONFETTI[(k + i) % len(CONFETTI)])
        out.append(f)
    return out


def offline():
    out = []
    for i in range(2):
        f = Frame()
        f.body(body=GREY, eyes="closed" if i else "open")
        f.text(17, 1, QUESTION, WHITE)
        out.append(f)
    return out


STATES = {"idle": idle, "thinking": thinking, "typing": typing, "building": building, "reading": reading,
          "groove": groove, "juggling": juggling, "sweeping": sweeping, "notification": notification,
          "error": error, "happy": happy, "offline": offline}


def main():
    folder = os.path.join(APP, "src", "common", "clawdy")
    os.makedirs(folder, exist_ok=True)
    counts = {}
    for state, make in STATES.items():
        frames = make()
        counts[state] = len(frames)
        for i, f in enumerate(frames):
            f.img.save(os.path.join(folder, "%s_%d.png" % (state, i)))
    with open(os.path.join(APP, "src", "common", "frames.js"), "w", encoding="utf-8") as f:
        f.write("// Written by tools/make_sprites.py: frames per state.\n")
        f.write("export default %s\n" % json.dumps(counts))
    # app icon: Clawdy on a dark circle, 192x192
    icon = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
    d = ImageDraw.Draw(icon)
    d.ellipse([0, 0, 191, 191], (28, 25, 23, 255))
    f = Frame()
    f.body()
    crab = f.img.crop((OX * CELL, OY * CELL, (OX + 14) * CELL, (OY + 9) * CELL))
    crab = crab.resize((140, 90), Image.NEAREST)
    icon.paste(crab, (26, 51), crab)
    icon.save(os.path.join(APP, "src", "common", "logo.png"))
    # a contact sheet to look at
    sheet = Image.new("RGBA", (GW * CELL * 3, GH * CELL * len(STATES)), (0, 0, 0, 255))
    for row, (state, make) in enumerate(STATES.items()):
        for col, fr in enumerate(make()[:3]):
            sheet.paste(fr.img, (col * GW * CELL, row * GH * CELL), fr.img)
    sheet.save(os.path.join(HERE, "sprites_sheet.png"))
    print("frames:", counts)


if __name__ == "__main__":
    main()
