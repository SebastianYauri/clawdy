#!/usr/bin/env python3
"""A rough picture of the watch app on each screen shape (round, rectangular, long band), at
each device's real size, drawn with Pillow from the same numbers as pages/index/index.ux.
It is a mock-up, not a screenshot: check the real look in AIoT-IDE's simulator.

    python watch/vela/tools/preview_layouts.py   -> watch/vela/preview.png
"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
SPR = os.path.join(APP, "src", "common", "clawdy")
TRACK, TXT, DIM = (52, 48, 43), (245, 237, 224), (150, 142, 132)
GREEN, YELLOW, RED = (115, 199, 115), (242, 196, 64), (232, 90, 79)
RINGS = [("5h", 72), ("sem", 41), ("Opus", 93)]
STATE, DETAIL = "Ejecutando", "clawdy · 5h: 4h 19m"


def color(p):
    return RED if p >= 90 else YELLOW if p >= 70 else GREEN


def font(size):
    for name in ("segoeui.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def centered(d, cx, y, text, size, fill):
    f = font(size)
    w = d.textlength(text, font=f)
    d.text((cx - w / 2, y), text, font=f, fill=fill)


def screen(name, w, h, shape):
    k = w / 480.0                                     # design units -> pixels
    H = round(480 * h / w)
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    sprite = Image.open(os.path.join(SPR, "building_0.png"))
    if shape != "pill":
        for (label, p), r in zip(RINGS, (218, 186, 154)):
            box = [(240 - r - 13) * k, (240 - r - 13) * k, (240 + r + 13) * k, (240 + r + 13) * k]
            d.ellipse(box, outline=TRACK, width=max(1, round(26 * k)))
            d.arc(box, -90, -90 + 3.6 * p, fill=color(p), width=max(1, round(26 * k)))
        sp = sprite.resize((round(176 * k), round(136 * k)), Image.NEAREST)
        img.paste(sp, (round((240 - 88) * k), round(124 * k)), sp)
        centered(d, 240 * k, 262 * k, STATE, round(34 * k), TXT)
        f = font(round(30 * k))
        nums = [str(p) for _, p in RINGS]
        total = sum(d.textlength(n, font=f) for n in nums) + 24 * k * (len(nums) - 1)
        x = 240 * k - total / 2
        for (_, p), n in zip(RINGS, nums):
            d.text((x, 306 * k), n, font=f, fill=color(p))
            x += d.textlength(n, font=f) + 24 * k
        if shape == "rect":
            centered(d, 240 * k, 488 * k, DETAIL, round(26 * k), DIM)
    else:
        sp = sprite.resize((round(352 * k), round(272 * k)), Image.NEAREST)
        img.paste(sp, (round(64 * k), round(60 * k)), sp)
        centered(d, 240 * k, 344 * k, STATE, round(64 * k), TXT)
        y = 444
        for label, p in RINGS:
            d.text((48 * k, y * k), label, font=font(round(52 * k)), fill=TXT)
            t = "%d%%" % p
            f = font(round(52 * k))
            d.text((432 * k - d.textlength(t, font=f), y * k), t, font=f, fill=color(p))
            y += 70
            d.rounded_rectangle([48 * k, y * k, 432 * k, (y + 30) * k], radius=15 * k, fill=TRACK)
            d.rounded_rectangle([48 * k, y * k, (48 + 384 * p / 100) * k, (y + 30) * k], radius=15 * k, fill=color(p))
            y += 70
        centered(d, 240 * k, y * k + 20 * k, "clawdy", round(40 * k), DIM)
    # the screen's outline
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    if shape == "circle":
        md.ellipse([0, 0, w - 1, h - 1], 255)
    else:
        md.rounded_rectangle([0, 0, w - 1, h - 1], radius=w // 2 if shape == "pill" else w // 6, fill=255)
    out = Image.new("RGB", (w, h), (40, 40, 40))
    out.paste(img, (0, 0), mask)
    return name, out


def main():
    shots = [screen("Watch S4 · 466x466", 466, 466, "circle"),
             screen("Redmi Watch 5 · 432x514", 432, 514, "rect"),
             screen("Band 9 Pro · 336x480", 336, 480, "rect"),
             screen("Band 9 · 192x490", 192, 490, "pill")]
    W = sum(s.width for _, s in shots) + 40 * (len(shots) + 1)
    sheet = Image.new("RGB", (W, 600), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    x = 40
    for name, s in shots:
        sheet.paste(s, (x, 30))
        d.text((x, 560), name, font=font(18), fill=DIM)
        x += s.width + 40
    path = os.path.join(APP, "preview.png")
    sheet.save(path)
    print(path)


if __name__ == "__main__":
    main()
