#!/usr/bin/env python3
"""Clawdy watch face for the Redmi Watch 5 Lite (410x502 AMOLED).

Writes a Mi Create project (https://github.com/ooflet/Mi-Create): Clawdy inside the three
usage rings, the time, the date and the battery. The face is drawn once: the watch can't take
data from a computer, so the rings are a fixed gauge (green up to 70 %, yellow to 90 %,
red after that). Live usage arrives as notifications instead (`clawdy --watch-setup`).

    python watch/face/make_clawdy_face.py              -> watch/face/build/Clawdy/Clawdy.fprj
    python watch/face/make_clawdy_face.py --aod        -> a dark, low-light version (Clawdy_AOD)
    python watch/face/make_clawdy_face.py --lang en    -> English weekdays
    python watch/face/make_clawdy_face.py --compile    -> also build the .face with Mi Create's compiler

Needs Pillow. Open the .fprj in Mi Create (device: Redmi Watch 5 Lite) and press Build, or use
--compile if Mi Create is installed. Install the result with Gadgetbridge (see watch/README.md).

Lessons from people who build faces for this watch (n35tef/redmi-watch5lite-claude-faces):
at most 14 widgets, everything static is baked into the background, number lists carry 11
images (0-9 plus a blank), 8-bit palette PNGs, and no animations (they make the watch restart).
"""
import argparse
import math
import os
import subprocess
import sys
from xml.sax.saxutils import quoteattr

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from clawdy_share import FONT, SPRITE  # noqa: E402  (Clawdy's own pixel crab and font)

W, H = 410, 502
DEVICE = "3652"                      # Mi Create's device type for the Redmi Watch 5 Lite
ORANGE = (217, 119, 87)
EYE = (26, 20, 18)
TXT = (245, 237, 224)
DIM = (150, 142, 132)
TRACK = (52, 47, 43)
GREEN, YELLOW, RED = (115, 199, 115), (242, 196, 64), (232, 90, 79)

# data sources (Value_Src / Index_Src) as Mi Create writes them for this watch
SRC_HOUR, SRC_MIN, SRC_DAY, SRC_WEEKDAY, SRC_BATTERY = "0811", "1011", "1812", "2012", "0841"

WEEKDAYS = {"es": ["DOM", "LUN", "MAR", "MIE", "JUE", "VIE", "SAB"],
            "en": ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]}
RING_LABELS = {"es": ("5H", "SEM", "MOD"), "en": ("5H", "WK", "MOD")}

CX, CY = W // 2, 268                  # centre of the rings and of Clawdy
RINGS = (150, 124, 98)                # outer: 5-hour session, middle: weekly, inner: weekly per model
RING_W = 16


# ------------------------------------------------------------------ drawing

def text_size(text, cell, gap=1):
    return len(text) * (5 + gap) * cell - gap * cell, 7 * cell


def draw_text(d, x, y, text, cell, color, gap=1):
    for ch in text.upper():
        glyph = FONT.get(ch)
        if glyph:
            for i, on in enumerate(glyph):
                if on == "#":
                    r, c = divmod(i, 5)
                    d.rectangle([x + c * cell, y + r * cell, x + c * cell + cell - 1, y + r * cell + cell - 1], color)
        x += (5 + gap) * cell


def glyph_image(ch, cell, color, pad=0):
    w, h = text_size("0", cell)
    img = Image.new("RGB", (w + 2 * pad, h), (0, 0, 0))
    if ch != " ":
        draw_text(ImageDraw.Draw(img), pad, 0, ch, cell, color)
    return img


def draw_mascot(d, cx, cy, px, body, eye):
    x0 = cx - len(SPRITE[0]) * px // 2
    y0 = cy - len(SPRITE) * px // 2
    for r, row in enumerate(SPRITE):
        for c, ch in enumerate(row):
            if ch != ".":
                d.rectangle([x0 + c * px, y0 + r * px, x0 + (c + 1) * px - 1, y0 + (r + 1) * px - 1],
                            eye if ch == "E" else body)


GAP = 40                              # degrees left open at 12 o'clock for the ring's name


def draw_ring(img, r, width, dim):
    """A track open at the top plus the colour scale: green to 70 %, yellow to 90 %, red to
    100 %, clockwise from the gap. Drawn 4x larger and scaled down so the arcs come out smooth."""
    s = 4
    big = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    box = [(CX - r) * s, (CY - r) * s, (CX + r) * s, (CY + r) * s]
    k = 0.45 if dim else 1.0
    fade = lambda c: tuple(round(v * k) for v in c)
    start, span = -90 + GAP / 2, 360 - GAP
    for a0, a1, col in ((0, 70, GREEN), (70, 90, YELLOW), (90, 100, RED)):
        d.arc(box, start + span * a0 / 100 + (1.2 if a0 else 0), start + span * a1 / 100,
              fill=fade(col) + (255,), width=width * s)
    small = big.resize((W, H), Image.LANCZOS)
    img.paste(small, (0, 0), small)


def background(lang, dim):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    for r in RINGS:
        draw_ring(img, r, RING_W, dim)
    d = ImageDraw.Draw(img)
    k = 0.45 if dim else 1.0
    fade = lambda c: tuple(round(v * k) for v in c)
    draw_mascot(d, CX, CY + 4, 11, fade(ORANGE), EYE)
    # each ring's name sits in its gap at 12 o'clock
    for r, label in zip(RINGS, RING_LABELS[lang]):
        tw, th = text_size(label, 2)
        draw_text(d, CX - tw // 2, CY - r + (RING_W - th) // 2, label, 2, fade(TXT))
    # the colon of the clock, the % of the battery and a small title
    draw_text(d, CX - 3 * DIG_CELL, 30, ":", DIG_CELL, fade(TXT))
    draw_text(d, BAT_X + 3 * BAT_STEP, BOTTOM_Y, "%", 3, fade(DIM))
    tw, _ = text_size("CLAWDY", 2)
    draw_text(d, CX - tw // 2, H - 34, "CLAWDY", 2, fade(ORANGE))
    return img


# clock and bottom row positions
DIG_CELL = 6
DIG_W, DIG_H = text_size("0", DIG_CELL)        # 30 x 42
DIG_STEP = DIG_W + DIG_CELL
HOUR_X = CX - 24 - 2 * DIG_STEP + DIG_CELL
MIN_X = CX + 24
SMALL_CELL = 3
SMALL_W, SMALL_H = text_size("0", SMALL_CELL)  # 15 x 21
BAT_STEP = SMALL_W + SMALL_CELL
BOTTOM_Y = 436
DATE_X = 40
DAY_X = DATE_X + 3 * (5 + 1) * SMALL_CELL + 6
BAT_X = W - 40 - 4 * BAT_STEP


# ------------------------------------------------------------------ project

def to_palette(img, colors=255):
    return img.convert("RGB").quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE)


def widget(shape, name, x, y, w, h, **extra):
    attrs = {"Shape": shape, "Name": name, "X": x, "Y": y, "Width": w, "Height": h,
             "Alpha": 255, "Visible_Src": "0"}
    attrs.update(extra)
    return "    <Widget %s/>" % " ".join("%s=%s" % (k, quoteattr(str(v))) for k, v in attrs.items())


def build(out, lang, dim, face_name):
    imgdir = os.path.join(out, "images")
    os.makedirs(imgdir, exist_ok=True)
    save = lambda im, name, n=255: to_palette(im, n).save(os.path.join(imgdir, name))
    k = 0.45 if dim else 1.0
    fade = lambda c: tuple(round(v * k) for v in c)

    bg = background(lang, dim)
    save(bg, "bg.png")
    thumb = bg.resize((244, 298), Image.LANCZOS)
    save(thumb, "thumb.png", 64)

    # number lists: 0-9 plus a blank (a missing value must not index past the end)
    lists = {"time": (DIG_CELL, fade(TXT)), "small": (SMALL_CELL, fade(TXT))}
    names = {}
    for key, (cell, col) in lists.items():
        files = []
        for ch in "0123456789 ":
            name = "%s_%s.png" % (key, "blank" if ch == " " else ch)
            save(glyph_image(ch, cell, col), name, 4)
            files.append(name)
        names[key] = "|".join(files)
    weekday_files = []
    for i, day in enumerate(WEEKDAYS[lang]):
        w, h = text_size(day, SMALL_CELL)
        im = Image.new("RGB", (w, h), (0, 0, 0))
        draw_text(ImageDraw.Draw(im), 0, 0, day, SMALL_CELL, fade(ORANGE))
        name = "weekday_%d.png" % i
        save(im, name, 4)
        weekday_files.append("(%d):%s" % (i, name))
    wd_w, _ = text_size("MIE", SMALL_CELL)

    widgets = [
        widget("30", "background", 0, 0, W, H, Bitmap="bg.png"),
        widget("32", "time_hour", HOUR_X, 30, 2 * DIG_STEP, DIG_H, BitmapList=names["time"],
               Digits=2, Alignment=0, Value_Src=SRC_HOUR, Spacing=DIG_CELL, Blanking=0),
        widget("32", "time_min", MIN_X, 30, 2 * DIG_STEP, DIG_H, BitmapList=names["time"],
               Digits=2, Alignment=0, Value_Src=SRC_MIN, Spacing=DIG_CELL, Blanking=0),
        widget("31", "date_weekday", DATE_X, BOTTOM_Y, wd_w, SMALL_H, BitmapList="|".join(weekday_files),
               Index_Src=SRC_WEEKDAY, Alignment=0, DefaultIndex=0, Spacing=0, Blanking=0),
        widget("32", "date_day", DAY_X, BOTTOM_Y, 2 * BAT_STEP, SMALL_H, BitmapList=names["small"],
               Digits=2, Alignment=0, Value_Src=SRC_DAY, Spacing=SMALL_CELL, Blanking=1),
        widget("32", "battery", BAT_X, BOTTOM_Y, 3 * BAT_STEP, SMALL_H, BitmapList=names["small"],
               Digits=3, Alignment=0, Value_Src=SRC_BATTERY, Spacing=SMALL_CELL, Blanking=1),
    ]
    assert len(widgets) <= 14
    fprj = os.path.join(out, face_name + ".fprj")
    with open(fprj, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n')
        f.write('<FaceProject DeviceType="%s" Id="">\n' % DEVICE)
        f.write('  <Screen Title=%s Bitmap="thumb.png">\n' % quoteattr(face_name))
        f.write("\n".join(widgets) + "\n")
        f.write("  </Screen>\n</FaceProject>\n")
    preview(out, bg, dim)
    return fprj


def preview(out, bg, dim):
    """What the face looks like at 10:08 on Wednesday the 29th with 76 % battery."""
    img = bg.copy()
    d = ImageDraw.Draw(img)
    k = 0.45 if dim else 1.0
    col = tuple(round(v * k) for v in TXT)
    for i, ch in enumerate("10"):
        draw_text(d, HOUR_X + i * DIG_STEP, 30, ch, DIG_CELL, col)
    for i, ch in enumerate("08"):
        draw_text(d, MIN_X + i * DIG_STEP, 30, ch, DIG_CELL, col)
    draw_text(d, DATE_X, BOTTOM_Y, "MIE", SMALL_CELL, tuple(round(v * k) for v in ORANGE))
    draw_text(d, DAY_X, BOTTOM_Y, "29", SMALL_CELL, col)
    draw_text(d, BAT_X + BAT_STEP, BOTTOM_Y, "76", SMALL_CELL, col)
    img.save(os.path.join(out, "preview.png"))


def compile_face(fprj, face_name, face_id):
    """Mi Create's compiler (closed source, Windows), or EasyFace's Gen2 compiler, which Mi Create
    ships too, given in CLAWDY_FACE_COMPILER (that's how CI builds the face)."""
    exe = os.environ.get("CLAWDY_FACE_COMPILER")
    if exe:
        mc = os.path.dirname(os.path.abspath(exe))
    else:
        mc = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Mi Create")
        exe = os.path.join(mc, "compiler", "compile.exe")
    if not os.path.exists(exe):
        sys.exit("Mi Create isn't installed (%s). Open %s in Mi Create and press Build instead." % (exe, fprj))
    fprj = os.path.abspath(fprj)
    outdir = os.path.join(os.path.dirname(fprj), "output")
    os.makedirs(outdir, exist_ok=True)
    # the last argument is what Mi Create itself passes; the watch ignores it
    # Output goes to a file, not a pipe (a child it starts can't keep us waiting), it gets a few
    # keystrokes in case it asks for one, and it has 3 minutes.
    log = os.path.join(outdir, "compile.log")
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.Popen([exe, "-b", fprj, outdir, face_name + ".face", "1461256429"], cwd=mc,
                             stdin=subprocess.PIPE, stdout=lf, stderr=subprocess.STDOUT)
        try:
            p.communicate(input=b"\n" * 10, timeout=180)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            p.kill()
            sys.exit("the compiler didn't finish in 3 minutes:\n" + open(log, errors="replace").read()[-2000:])

    class r:                            # what the code below reads
        stdout = open(log, encoding="utf-8", errors="replace").read()
        stderr = ""
        returncode = p.returncode
    print(r.stdout[-2000:], r.stderr[-2000:])
    if "No Errors" not in r.stdout and not os.path.exists(os.path.join(outdir, face_name + ".face")):
        sys.exit("compile failed (exit %s)" % r.returncode)
    face = os.path.join(outdir, face_name + ".face")
    with open(face, "r+b") as f:        # the 9-digit face id lives at byte 0x28
        f.seek(0x28)
        f.write(face_id.encode("ascii"))
    binf = face[:-5] + ".bin"           # Gadgetbridge wants .bin
    with open(face, "rb") as a, open(binf, "wb") as b:
        b.write(a.read())
    return binf


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--aod", action="store_true", help="dark, low-light version for always-on display")
    ap.add_argument("--lang", choices=sorted(WEEKDAYS), default="es")
    ap.add_argument("--out", default=os.path.join(HERE, "build"))
    ap.add_argument("--compile", action="store_true", help="build the .face/.bin with Mi Create's compiler")
    a = ap.parse_args()
    face_name = "Clawdy_AOD" if a.aod else "Clawdy"
    face_id = "167220002" if a.aod else "167220001"     # unique 9-digit ids, so both can be installed
    out = os.path.join(a.out, face_name)
    fprj = build(out, a.lang, a.aod, face_name)
    print("project:", fprj)
    print("preview:", os.path.join(out, "preview.png"))
    if a.compile:
        print("watch face:", compile_face(fprj, face_name, face_id))


if __name__ == "__main__":
    main()
