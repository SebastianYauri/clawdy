#!/usr/bin/env python3
"""Clawdy Live: an animated watch face with live usage bars for the Redmi Watch 5 Lite, a watch
that can't run apps. EXPERIMENTAL.

How the data gets there: the watch can't take data from a computer, but a face can show the
weather, and Gadgetbridge lets any phone app set the weather. So Clawdy's Android app passes
the PC's state as weather (android/.../Weather.java):

    temperature        (2031) = 5-hour session %
    today's maximum    (1832) = weekly %
    today's minimum    (2032) = weekly % for one model
    weather icon index (3031) = what Claude Code is doing (Clawdy's pose and caption)

and Clawdy moves with the clock: an image list keyed on the seconds' last digit (1911) shows
one of 10 frames each second.

    python watch/face/make_clawdy_live.py           -> build/Clawdy_Live (all three bars)
    python watch/face/make_clawdy_live.py --safe    -> build/Clawdy_Live_Safe (only the 5-hour bar,
                                                       if the watch rejects today's max/min)
    python watch/face/make_clawdy_live.py --compile -> also the .bin, with Mi Create's compiler

Unconfirmed on this watch (test them): seconds-driven image lists, image lists keyed on the
temperature and on the weather icon, and codes 1832/2032 (documented for the Redmi Watch 5,
not the 5 Lite). If the watch restarts with the face, try --safe.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from clawdy_share import SPRITE  # noqa: E402
from make_clawdy_face import (W, H, DEVICE, ORANGE, EYE, TXT, DIM, TRACK, GREEN, YELLOW, RED,  # noqa: E402
                              SRC_HOUR, SRC_MIN, draw_text, text_size, glyph_image, to_palette,
                              widget, compile_face)
from xml.sax.saxutils import quoteattr  # noqa: E402

SRC_SEC_DIGIT = "1911"       # last digit of the seconds, 0-9
SRC_TEMP = "2031"            # weather temperature, °C   -> 5-hour %
SRC_TODAY_MAX = "1832"       # today's maximum           -> weekly %
SRC_TODAY_MIN = "2032"       # today's minimum           -> per-model weekly %
SRC_ICON = "3031"            # weather icon index        -> Claude Code's state

# weather icon index (from Gadgetbridge's OpenWeatherMap -> Xiaomi mapping) -> state
POSES = [(0, "idle"), (1, "thinking"), (2, "typing"), (4, "building"), (5, "notification"), (6, "error"),
         (7, "reading"), (8, "groove"), (10, "juggling"), (14, "happy"), (18, "offline"), (20, "sweeping")]
CAPTION = {
    "es": {"idle": "ESPERANDO", "thinking": "PENSANDO", "typing": "ESCRIBIENDO", "building": "EJECUTANDO",
           "notification": "TE NECESITA!", "error": "ALGO FALLO!", "reading": "LEYENDO", "groove": "SUBAGENTE",
           "juggling": "SUBAGENTES", "happy": "TERMINO!", "offline": "SIN CONEXION", "sweeping": "COMPACTANDO"},
    "en": {"idle": "WAITING", "thinking": "THINKING", "typing": "WRITING", "building": "RUNNING",
           "notification": "NEEDS YOU!", "error": "FAILED!", "reading": "READING", "groove": "SUBAGENT",
           "juggling": "SUBAGENTS", "happy": "DONE!", "offline": "OFFLINE", "sweeping": "COMPACTING"},
}
LABELS = {"es": ("5H", "SEM", "MOD"), "en": ("5H", "WK", "MOD")}

# layout (pixels on the 410x502 screen)
TIME_Y, TIME_CELL = 22, 5
POSE_Y, POSE_W, POSE_H = 84, 330, 30
CRAB_PX = 13
CRAB_W, CRAB_H = 14 * CRAB_PX, 11 * CRAB_PX          # 9 rows + room to bob and lift a leg
CRAB_Y = 124
BAR_X, BAR_W, BAR_H = 92, 210, 18
ROWS_Y = (300, 352, 404)
NUM_CELL = 3
STEPS = list(range(0, 101, 5))                          # one bar picture per 5 %


def bar_color(p):
    return RED if p >= 90 else YELLOW if p >= 70 else GREEN


def crab_frame(i):
    """10 frames, one per second: a little bob, stepping legs, a blink on the last one."""
    img = Image.new("RGB", (CRAB_W, CRAB_H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    dy = 1 if i % 4 in (1, 2) else 0
    blink = i == 9
    for r, row in enumerate(SPRITE):
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            y = r + dy
            if ch == "L" and (c in (3, 8)) == (i % 2 == 0):
                y -= 1 if r == len(SPRITE) - 1 else 0     # lift every other leg
            color = ORANGE
            if ch == "E":
                color = ORANGE if blink and r == 2 else EYE
            x0, y0 = c * CRAB_PX, (y + 1) * CRAB_PX
            d.rectangle([x0, y0, x0 + CRAB_PX - 1, y0 + CRAB_PX - 1], color)
    return img


def pose_image(state, lang):
    """The caption under the clock with a small sign of what Clawdy is doing."""
    img = Image.new("RGB", (POSE_W, POSE_H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    color = {"notification": YELLOW, "error": RED, "happy": GREEN, "offline": DIM}.get(state, TXT)
    text = CAPTION[lang][state]
    tw, th = text_size(text, 3)
    icon = {"thinking": "...", "typing": "</>", "building": "!", "notification": "!!", "error": "X",
            "reading": "=", "happy": "*", "offline": "?"}.get(state, "")
    iw = text_size(icon, 3)[0] + 12 if icon else 0
    x = (POSE_W - tw - iw) // 2
    if icon:
        draw_text(d, x, (POSE_H - th) // 2, icon, 3, ORANGE if state != "offline" else DIM)
        x += iw
    draw_text(d, x, (POSE_H - th) // 2, text, 3, color)
    return img


def bar_image(p):
    img = Image.new("RGB", (BAR_W, BAR_H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, BAR_W - 1, BAR_H - 1], radius=BAR_H // 2, fill=TRACK)
    if p > 0:
        d.rounded_rectangle([0, 0, max(BAR_H, round(BAR_W * p / 100)) - 1, BAR_H - 1], radius=BAR_H // 2,
                            fill=bar_color(p))
    return img


def background(lang, rows):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    cw = text_size("0", TIME_CELL)[0]
    draw_text(d, W // 2 - 3 * TIME_CELL, TIME_Y, ":", TIME_CELL, TXT)
    for (label, y) in zip(LABELS[lang][:rows], ROWS_Y):
        draw_text(d, 34, y + 1, label, 2, DIM)
        draw_text(d, BAR_X + BAR_W + 12 + 3 * (text_size("0", NUM_CELL)[0] + NUM_CELL), y - 1, "%", NUM_CELL, DIM)
    tw, _ = text_size("CLAWDY", 2)
    draw_text(d, (W - tw) // 2, H - 40, "CLAWDY", 2, ORANGE)
    return img, cw


def build(out, lang, rows, name):
    imgdir = os.path.join(out, "images")
    os.makedirs(imgdir, exist_ok=True)

    def save(im, fname, n=255):
        to_palette(im, n).save(os.path.join(imgdir, fname))
        return fname

    bg, cw = background(lang, rows)
    save(bg, "bg.png")
    thumb = preview(bg, lang, rows)
    save(thumb.resize((244, 298), Image.LANCZOS), "thumb.png", 64)
    thumb.save(os.path.join(out, "preview.png"))

    # clock digits (0-9 + blank) and percentage digits (0-9, minus, dot: temperature lists need 12)
    time_files = "|".join(save(glyph_image(ch, TIME_CELL, TXT), "t_%s.png" % ("blank" if ch == " " else ch), 4)
                          for ch in "0123456789 ")
    num_files = [save(glyph_image(ch, NUM_CELL, TXT), "n_%s.png" % ch, 4) for ch in "0123456789"]
    num_files.append(save(glyph_image("-", NUM_CELL, TXT), "n_minus.png", 4))
    num_files.append(save(glyph_image(".", NUM_CELL, TXT), "n_dot.png", 4))
    num_files = "|".join(num_files)
    crab = "|".join("(%d):%s" % (i, save(crab_frame(i), "crab_%d.png" % i, 16)) for i in range(10))
    poses = "|".join("(%d):%s" % (idx, save(pose_image(state, lang), "pose_%s.png" % state, 16))
                     for idx, state in POSES)
    bars = "|".join("(%d):%s" % (p, save(bar_image(p), "bar_%03d.png" % p, 16)) for p in STEPS)

    tstep = cw + TIME_CELL
    nw, nh = text_size("0", NUM_CELL)
    widgets = [
        widget("30", "background", 0, 0, W, H, Bitmap="bg.png"),
        widget("32", "time_hour", W // 2 - 18 - 2 * tstep + TIME_CELL, TIME_Y, 2 * tstep, 7 * TIME_CELL,
               BitmapList=time_files, Digits=2, Alignment=0, Value_Src=SRC_HOUR, Spacing=TIME_CELL, Blanking=0),
        widget("32", "time_min", W // 2 + 18, TIME_Y, 2 * tstep, 7 * TIME_CELL,
               BitmapList=time_files, Digits=2, Alignment=0, Value_Src=SRC_MIN, Spacing=TIME_CELL, Blanking=0),
        widget("31", "claude_state", (W - POSE_W) // 2, POSE_Y, POSE_W, POSE_H, BitmapList=poses,
               Index_Src=SRC_ICON, Alignment=0, DefaultIndex=0, Spacing=0, Blanking=0),
        widget("31", "clawdy", (W - CRAB_W) // 2, CRAB_Y, CRAB_W, CRAB_H, BitmapList=crab,
               Index_Src=SRC_SEC_DIGIT, Alignment=0, DefaultIndex=0, Spacing=0, Blanking=0),
    ]
    for k, (src, y) in enumerate(zip((SRC_TEMP, SRC_TODAY_MAX, SRC_TODAY_MIN)[:rows], ROWS_Y)):
        widgets.append(widget("31", "bar_%d" % k, BAR_X, y, BAR_W, BAR_H, BitmapList=bars, Index_Src=src,
                              Alignment=0, DefaultIndex=0, Spacing=0, Blanking=0))
        widgets.append(widget("32", "pct_%d" % k, BAR_X + BAR_W + 12, y - 1, 3 * (nw + NUM_CELL), nh,
                              BitmapList=num_files, Digits=3, Alignment=0, Value_Src=src, Spacing=NUM_CELL,
                              Blanking=1))
    assert len(widgets) <= 14, len(widgets)
    fprj = os.path.join(out, name + ".fprj")
    with open(fprj, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n')
        f.write('<FaceProject DeviceType="%s" Id="">\n' % DEVICE)
        f.write('  <Screen Title=%s Bitmap="thumb.png">\n' % quoteattr(name))
        f.write("\n".join(widgets) + "\n")
        f.write("  </Screen>\n</FaceProject>\n")
    size = sum(os.path.getsize(os.path.join(imgdir, x)) for x in os.listdir(imgdir))
    return fprj, len(widgets), size


def preview(bg, lang, rows, state="building", values=(72, 41, 93), frame=0):
    img = bg.copy()
    d = ImageDraw.Draw(img)
    cw = text_size("0", TIME_CELL)[0]
    tstep = cw + TIME_CELL
    for i, ch in enumerate("10"):
        draw_text(d, W // 2 - 18 - 2 * tstep + TIME_CELL + i * tstep, TIME_Y, ch, TIME_CELL, TXT)
    for i, ch in enumerate("08"):
        draw_text(d, W // 2 + 18 + i * tstep, TIME_Y, ch, TIME_CELL, TXT)
    img.paste(pose_image(state, lang), ((W - POSE_W) // 2, POSE_Y))
    img.paste(crab_frame(frame), ((W - CRAB_W) // 2, CRAB_Y))
    nw, _ = text_size("0", NUM_CELL)
    for p, y in zip(values[:rows], ROWS_Y):
        img.paste(bar_image(p - p % 5), (BAR_X, y))
        s = str(p).rjust(3)
        for i, ch in enumerate(s):
            if ch != " ":
                draw_text(d, BAR_X + BAR_W + 12 + i * (nw + NUM_CELL), y - 1, ch, NUM_CELL, TXT)
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--safe", action="store_true", help="only the 5-hour bar (temperature)")
    ap.add_argument("--lang", choices=sorted(CAPTION), default="es")
    ap.add_argument("--out", default=os.path.join(HERE, "build"))
    ap.add_argument("--compile", action="store_true")
    a = ap.parse_args()
    name = "Clawdy_Live_Safe" if a.safe else "Clawdy_Live"
    fid = "167220004" if a.safe else "167220003"
    out = os.path.join(a.out, name)
    fprj, n, size = build(out, a.lang, 1 if a.safe else 3, name)
    print("project:", fprj, "(%d widgets, %d KB of images)" % (n, size // 1024))
    print("preview:", os.path.join(out, "preview.png"))
    if a.compile:
        print("watch face:", compile_face(fprj, name, fid))


if __name__ == "__main__":
    main()
