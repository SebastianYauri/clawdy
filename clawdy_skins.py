"""Pixel art layers for the character: 32×32 PNGs read with Tk itself (no image
library needed), turned into rectangles in Clawdy's sprite units.

Each image pixel is half of one of Clawdy's pixels. Clawdy's body sits in the
middle: its head starts at row 12, the eyes are at columns 10-11 and 20-21,
rows 16-19, the legs end at row 29. The built-in parts live in assets/parts/,
the user's own whole skins in <config>/skins/ (see clawdy_character.py).
"""
import os
import time

CELL = 3                  # sprite units per image pixel of a 32×32 part (a Clawdy pixel is 6)
X0, Y0 = -48, -63         # the sprite point at the image's top-left corner
SIZE = 32                 # the part grid; a 64×64 image is an HD part: twice the detail, same place


class Skins:
    """Loads PNGs on demand as runs of rectangles and notices when they change."""

    def __init__(self, tk_module):
        self.tk = tk_module
        self.cache = {}                    # path -> (mtime, runs)
        self.last = {}                     # path -> (checked at, runs): the disk is asked once a second
        self.splits = {}                   # path -> (mtime, (paint, overlay)) for body parts and skins
        self.natives = {}                  # path -> (mtime, (scale, {(x, y): color})) at the image's own size

    def runs(self, path):
        hit = self.last.get(path)
        if hit and time.time() - hit[0] < 1.0:
            return hit[1]
        runs = self._runs(path)
        self.last[path] = (time.time(), runs)
        return runs

    def _runs(self, path):
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            self.cache.pop(path, None)
            return None
        hit = self.cache.get(path)
        if hit and hit[0] == mtime:
            return hit[1]
        try:
            runs = self.load(path)
        except Exception:
            runs = None                    # half-saved or not a PNG: draw nothing
            note_failure(path)
        self.cache[path] = (mtime, runs)
        return runs

    def skin(self, path, cells):
        """(paint, overlay runs) of a body part or skin, see split_skin(); cached by file."""
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            return {}, []
        hit = self.splits.get(path)
        if hit and hit[0] == mtime:
            return hit[1]
        try:
            f, pix = self.native(path)
            out = split_skin(pix, cells, f)
        except Exception:
            out = ({}, [])
            note_failure(path)
        self.splits[path] = (mtime, out)
        return out

    def native(self, path):
        """(scale, {(px, py): '#rrggbb'}) at the image's own resolution: scale 1 for a 32×32
        part, 2 for a 64×64 HD part. Cached by file."""
        mtime = os.path.getmtime(path)
        hit = self.natives.get(path)
        if hit and hit[0] == mtime:
            return hit[1]
        img = self.tk.PhotoImage(file=path)
        f = 2 if min(img.width(), img.height()) >= 2 * SIZE else 1
        n = SIZE * f
        w, h = min(img.width(), n), min(img.height(), n)
        out = {}
        for py in range(h):
            for px in range(w):
                if not img.transparency_get(px, py):
                    r, g, b = img.get(px, py)[:3]
                    out[(px, py)] = "#%02x%02x%02x" % (r, g, b)
        self.natives[path] = (mtime, (f, out))
        return f, out

    def pixels(self, path):
        """{(px, py): '#rrggbb'} on the 32×32 part grid, for previews, walks and flattening:
        an HD part gives each 2×2 block its most common colour (if at least half is drawn)."""
        f, pix = self.native(path)
        if f == 1:
            return dict(pix)
        votes = {}
        for (x, y), col in pix.items():
            votes.setdefault((x // f, y // f), []).append(col)
        out = {}
        for cell, cols in votes.items():
            if len(cols) * 2 >= f * f:
                out[cell] = max(set(cols), key=cols.count)
        return out

    def load(self, path):
        """[(x, y, w, h, '#rrggbb')] in sprite units: same-color pixels merged into blocks,
        at the image's own resolution (an HD part draws with half-size pixels)."""
        f, pix = self.native(path)
        return merge_runs(pix, SIZE * f, CELL / f)


_NOTED = set()


def note_failure(path):
    """A part that can't be read is skipped, but written once to clawdy.log, so a costume that
    doesn't show on someone's machine can be explained."""
    if path in _NOTED:
        return
    _NOTED.add(path)
    try:
        import traceback
        from datetime import datetime
        import clawdy_system as cs
        from clawdy_version import VERSION
        with open(os.path.join(os.path.dirname(cs.USAGE_CACHE), "clawdy.log"), "a", encoding="utf-8") as f:
            f.write("%s Clawdy %s: can't read %s\n%s\n" % (datetime.now().isoformat(timespec="seconds"), VERSION,
                                                           path, traceback.format_exc()))
    except Exception:
        pass


def merge_runs(pix, n=SIZE, cell=CELL):
    """{(px, py): color} on an n×n grid -> [(x, y, w, h, color)] in sprite units, `cell` units
    per pixel: same-colour pixels merged into blocks."""
    runs = []
    for py in range(n):
        run = None
        for px in range(n + 1):
            col = pix.get((px, py))
            if run and col == run[1]:
                run[2] += 1
                continue
            if run:
                runs.append((run[0], py, run[2], 1, run[1]))
            run = [px, col, 1] if col else None
    merged = []
    for x, y, n, _, col in runs:
        for m in merged:
            if m[0] == x and m[2] == n and m[4] == col and m[1] + m[3] == y:
                m[3] += 1
                break
        else:
            merged.append([x, y, n, 1, col])
    return [(X0 + x * cell, Y0 + y * cell, w * cell, h * cell, col) for x, y, w, h, col in merged]


def split_skin(pix, cells, f=1):
    """A body part or whole skin becomes paint on the body and an overlay for the rest.

    `cells` are the (row, col) cells of Clawdy's sprite that make up its body, arms and legs;
    a cell is the image pixel at (2 + col, 12 + row). Returns ({(row, col): [(dx, dy,
    w, h, color)]} in sprite units inside the cell, [overlay runs]) — the paint moves with the
    limb it is on, the overlay (a hat brim, a cape, a tree's branches) stays put."""
    paint, rest = {}, dict(pix)
    sub = CELL / f
    for r, c in cells:                          # a cell is one pixel of a 32×32 part, f×f of an HD one
        subs = []
        for j in range(f):
            for i in range(f):
                col = rest.pop((f * (2 + c) + i, f * (12 + r) + j), None)
                if col:
                    subs.append((i * sub, j * sub, sub, sub, col))
        if subs:
            paint[(r, c)] = subs
    return paint, merge_runs(rest, SIZE * f, sub)


def frame_runs(tk_module, path):
    """[(x, y, w, h, '#rrggbb')] of a whole image, one unit per image pixel, any size:
    the frames of the bigger animations (the sleigh) are drawn straight from PNGs."""
    img = tk_module.PhotoImage(file=path)
    w, h = img.width(), img.height()
    runs = []
    for py in range(h):
        run = None
        for px in range(w + 1):
            col = None
            if px < w and not img.transparency_get(px, py):
                r, g, b = img.get(px, py)[:3]
                col = "#%02x%02x%02x" % (r, g, b)
            if run and col == run[1]:
                run[2] += 1
                continue
            if run:
                runs.append([run[0], py, run[2], 1, run[1]])
            run = [px, col, 1] if col else None
    merged = []
    for x, y, n, _, col in runs:
        for m in merged:
            if m[0] == x and m[2] == n and m[4] == col and m[1] + m[3] == y:
                m[3] += 1
                break
        else:
            merged.append([x, y, n, 1, col])
    return [tuple(m) for m in merged], w, h


def write_png(tk_module, path, pix):
    """A 32×32 PNG from {(px, py): '#rrggbb'}; everything else transparent."""
    img = tk_module.PhotoImage(width=SIZE, height=SIZE)
    for py in range(SIZE):
        for px in range(SIZE):
            col = pix.get((px, py))
            if col:
                img.put(col, (px, py))
            else:
                img.transparency_set(px, py, True)
    img.write(path, format="png")


def export_templates(widget, tk_module, sprite, colors, layer_paths, skins):
    """Into the skins folder: a reference of Clawdy's body and the current look
    flattened, so they can be opened in a pixel art editor and drawn over."""
    import clawdy_character as character
    out = character.skins_folder()
    os.makedirs(out, exist_ok=True)
    body = {}
    for r, row in enumerate(sprite):
        for c, ch in enumerate(row):
            if ch in colors:
                body[(2 + c, 12 + r)] = colors[ch]
    write_png(tk_module, os.path.join(out, "_clawdy-reference.png"), body)
    look = {}
    for path in layer_paths:
        try:
            look.update(skins.pixels(path))
        except Exception:
            pass
    write_png(tk_module, os.path.join(out, "_current-look.png"), look)
    with open(os.path.join(out, "LEEME - README.txt"), "w", encoding="utf-8") as f:
        f.write(README)
    return out


README = """Clawdy skins / Skins de Clawdy

EN: Draw a 32x32 PNG in a pixel art editor such as Pixelorama (free) and save it
in this folder, e.g. my-skin.png. It appears under "My skins" in Clawdy's
Customize skin window and is drawn over Clawdy, moving with it. Each pixel is
half a Clawdy pixel; use _clawdy-reference.png as a guide layer to see where
the body is (leave the eyes clear so they stay alive), and _current-look.png
is what you're wearing now, flattened, to start from. A file named
my-skin_back.png is drawn behind Clawdy (capes). Files starting with _ are
ignored. A 64x64 PNG is an HD skin: same layout at twice the detail (each
pixel of the 32x32 grid becomes 2x2).

ES: Dibuja un PNG de 32x32 en un editor de pixel art como Pixelorama (gratis) y
guardalo en esta carpeta, por ejemplo mi-skin.png. Aparece en "Mis skins" en la
ventana Personalizar skin de Clawdy y se dibuja sobre Clawdy, moviendose con el.
Cada pixel es medio pixel de Clawdy; usa _clawdy-reference.png como capa guia
para ver donde esta el cuerpo (deja los ojos libres para que sigan vivos), y
_current-look.png es lo que llevas puesto ahora, aplanado, para partir de ahi.
Un archivo mi-skin_back.png se dibuja detras de Clawdy (capas). Los archivos
que empiezan con _ se ignoran.
"""
