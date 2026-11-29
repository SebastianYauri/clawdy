"""The "Connect your watch" window: one QR code to scan with the phone, and that's it.

Scanning opens the Clawdy Android app (clawdy://link?server=…&topic=…), which then listens to
Clawdy's private topic and turns each notice into a phone notification that the watch mirrors.
A smaller code downloads the app. When the phone links it says hello on the topic (tag
`clawdy-linked`), and the window shows it.
"""
import json
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request

import clawdy_qr
import clawdy_watch
from clawdy_i18n import t as tr

APK = "https://github.com/SebastianYauri/clawdy/releases/latest/download/Clawdy-android.apk"
LINKED_TAG = "clawdy-linked"
BG, CARD, TXT, DIM, ORANGE, GREEN = "#1c1a17", "#26221f", "#f5ede0", "#9e968c", "#d97757", "#73c773"

_open = None


def deep_link(w, pc=None):
    """What the big QR holds: the notices' topic and, for the live screen, this PC's address
    on the home network (the phone shows Clawdy and the bars while it's on the same Wi-Fi)."""
    link = "clawdy://link?server=%s&topic=%s" % (urllib.parse.quote(w["server"], safe=""), w["topic"])
    if pc:
        link += "&pc=" + urllib.parse.quote(pc, safe="")
    return link


def linked_phone(w, since):
    """The phone's name if one linked to this topic after `since` (epoch seconds), else None."""
    url = "%s/%s/json?poll=1&since=%d&tags=%s" % (w["server"], w["topic"], int(since), LINKED_TAG)
    try:
        body = urllib.request.urlopen(url, timeout=8).read().decode("utf-8", "replace")
    except Exception:
        return None
    for line in body.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("event") == "message" and LINKED_TAG in (m.get("tags") or []):
            return (m.get("message") or "").partition(":")[2].strip() or "?"
    return None


def draw_qr(canvas, text, x, y, size):
    """A QR code with its white quiet zone, `size` pixels wide, at x, y."""
    m = clawdy_qr.matrix(text)
    n = len(m) + 8
    px = max(1, size // n)
    side = px * n
    canvas.create_rectangle(x, y, x + side, y + side, fill="#ffffff", outline="")
    for r, row in enumerate(m):
        for c, dark in enumerate(row):
            if dark:
                x0, y0 = x + (c + 4) * px, y + (r + 4) * px
                canvas.create_rectangle(x0, y0, x0 + px, y0 + px, fill="#000000", outline="")
    return side


def open_window(root, family="Segoe UI"):
    """Show the window (one at a time). Picks a private topic if there isn't one yet."""
    global _open
    if _open is not None:
        try:
            _open.deiconify()
            _open.lift()
            _open.focus_force()
            return _open
        except tk.TclError:
            _open = None
    w = clawdy_watch.settings() or clawdy_watch.setup()
    pc = clawdy_watch.app_url(clawdy_watch.app_setup())    # the live screen asks this PC directly
    win = _open = tk.Toplevel(root)
    win.title(tr("watchwin.title"))
    win.configure(bg=BG)
    win.resizable(False, False)
    try:
        win.wm_attributes("-topmost", True)
    except tk.TclError:
        pass

    def label(text, size=10, color=TXT, bold=False, pady=(0, 0), wrap=340):
        tk.Label(win, text=text, bg=BG, fg=color, font=(family, size, "bold" if bold else "normal"),
                 justify="left", anchor="w", wraplength=wrap).pack(fill="x", padx=20, pady=pady)

    label(tr("watchwin.title"), 15, ORANGE, True, (18, 2))
    label(tr("watchwin.intro"), 9, DIM, pady=(0, 12))

    # step 1: get ntfy (small code to the store)
    row = tk.Frame(win, bg=BG)
    row.pack(fill="x", padx=20)
    tk.Label(row, text=tr("watchwin.step1"), bg=BG, fg=TXT, font=(family, 10), justify="left",
             anchor="w", wraplength=230).pack(side="left", fill="x", expand=True)
    small = tk.Canvas(row, width=110, height=110, bg=BG, highlightthickness=0)
    small.pack(side="right")
    draw_qr(small, APK, 0, 0, 110)

    # step 2: the code that links the phone
    label(tr("watchwin.step2"), 10, TXT, pady=(14, 6))
    big = tk.Canvas(win, width=240, height=240, bg=BG, highlightthickness=0)
    big.pack()
    draw_qr(big, deep_link(w, pc), 0, 0, 240)
    label(tr("watchwin.manual", topic=w["topic"]), 8, DIM, pady=(6, 0))

    # step 3: let the watch show it
    label(tr("watchwin.step3"), 10, TXT, pady=(14, 0))

    status = tk.Label(win, text="", bg=BG, fg=GREEN, font=(family, 9))
    status.pack(fill="x", padx=20, pady=(10, 0))

    def test():
        status.config(text=tr("watchwin.sending"), fg=DIM)
        win.update_idletasks()
        err = clawdy_watch.post(tr("watch.test_title"), tr("watch.test_body"), "test")
        status.config(text=tr("watch.failed", err=err) if err else tr("watchwin.sent"), fg=ORANGE if err else GREEN)

    opened = time.time() - 5

    def watch_for_phone():
        """Poll the topic while the window is open; say so when a phone links."""
        while _open is win:
            name = linked_phone(w, opened)
            if name:
                try:
                    win.after(0, lambda: status.config(text=tr("watchwin.linked", phone=name), fg=GREEN))
                except (tk.TclError, RuntimeError):
                    pass
                return
            time.sleep(3)

    threading.Thread(target=watch_for_phone, daemon=True).start()

    def close():
        global _open
        _open = None
        win.destroy()

    buttons = tk.Frame(win, bg=BG)
    buttons.pack(fill="x", padx=20, pady=(10, 18))
    for text, cmd, color in ((tr("watchwin.test"), test, ORANGE), (tr("watchwin.close"), close, CARD)):
        tk.Button(buttons, text=text, command=cmd, bg=color, fg=TXT, activebackground=color,
                  activeforeground=TXT, relief="flat", bd=0, padx=14, pady=6,
                  font=(family, 10, "bold"), cursor="hand2").pack(side="left", padx=(0, 8))
    win.protocol("WM_DELETE_WINDOW", close)
    win.bind("<Escape>", lambda e: close())
    win.update_idletasks()
    x = (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
    y = max(20, (win.winfo_screenheight() - win.winfo_reqheight()) // 2)
    win.geometry("+%d+%d" % (x, y))
    win.focus_force()
    return win


if __name__ == "__main__":          # python clawdy_watchwin.py: just the window
    r = tk.Tk()
    r.withdraw()
    open_window(r).bind("<Destroy>", lambda e: r.after(10, r.destroy))
    r.mainloop()
