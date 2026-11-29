"""Clawdy on your wrist: the same notices the widget shows (Claude finished, Claude needs your
permission, a limit is close) are also pushed to your phone through ntfy (https://ntfy.sh),
and the phone mirrors them to the watch, which vibrates.

Works with any watch that shows phone notifications (it was made for the Redmi Watch 5 Lite,
which can't run third-party apps). Off until you run `clawdy --watch-setup`.

    clawdy --watch-setup [server]   pick a private topic (default server https://ntfy.sh)
    clawdy --watch-test             send a test notice
    clawdy --watch-off              stop sending

Only what you'd see in the notice leaves your computer: the title, the project folder's name
and your usage percentages. Nothing is sent while it's off.
"""
import os
import secrets
import threading
import urllib.request

import clawdy_system as cs
from clawdy_i18n import t as tr
from clawdy_version import VERSION

DEFAULT_SERVER = "https://ntfy.sh"
PRIORITY = {"ask": "high", "alert": "high", "done": "default", "test": "default"}


def settings():
    """{"server", "topic"} when the watch is set up, else None."""
    w = cs.load_config().get("watch")
    if isinstance(w, dict) and w.get("topic"):
        return {"server": (w.get("server") or DEFAULT_SERVER).rstrip("/"), "topic": str(w["topic"])}
    return None


def topic_url(w=None):
    w = w or settings()
    return "%s/%s" % (w["server"], w["topic"]) if w else None


def summary(bars):
    """`5h 72% · sem 40% · Opus 55%` from [(name, percent, reset)] (the widget's bars)."""
    parts = []
    for name, p, _ in bars[:3]:
        parts.append("%s %d%%" % (_short(name), round(p)))
    return " · ".join(parts)


def _short(name):
    if name == tr("limit.session"):
        return tr("short.session")
    if name == tr("limit.weekly"):
        return tr("short.weekly")
    if name == tr("limit.extra"):
        return tr("short.extra")
    return name.replace(tr("limit.weekly_model", model="").strip(), "").strip() or name


def _ascii_header(text):
    """Non-ASCII in a header gets mangled; ntfy decodes RFC 2047, so accents survive."""
    try:
        text.encode("ascii")
        return text
    except UnicodeEncodeError:
        import base64
        return "=?UTF-8?B?%s?=" % base64.b64encode(text.encode("utf-8")).decode("ascii")


def post(title, body, kind="done", w=None, timeout=8):
    """Send one notice now. Returns None on success, else an error message."""
    w = w or settings()
    if not w:
        return "watch not set up"
    req = urllib.request.Request(topic_url(w), data=body.encode("utf-8"), method="POST", headers={
        "Title": _ascii_header(title),
        "Priority": PRIORITY.get(kind, "default"),
        "Tags": {"ask": "warning", "alert": "red_circle", "done": "white_check_mark"}.get(kind, "crab"),
        "User-Agent": "clawdy/" + VERSION,
    })
    try:
        urllib.request.urlopen(req, timeout=timeout).read()
        return None
    except Exception as e:  # offline, server down…: the desktop notice still showed
        return str(e)


def send(title, body, kind="done", bars=None):
    """Fire and forget from the widget: never blocks the UI, never raises."""
    w = settings()
    if not w:
        return
    if bars:
        s = summary(bars)
        if s:
            body = "%s\n%s" % (body, s) if body else s
    threading.Thread(target=post, args=(title, body, kind, w), daemon=True).start()


def setup(server=None):
    """Choose a random, hard-to-guess topic (anyone who knows it can read it)."""
    old = settings() or {}
    w = {"server": (server or old.get("server") or DEFAULT_SERVER).rstrip("/"),
         "topic": old.get("topic") or "clawdy-" + secrets.token_urlsafe(12).replace("_", "x").replace("-", "x")}
    cs.update_config(watch=w)
    return w


def off():
    cs.update_config(watch=None)


def main(argv):
    """The --watch-* commands. Prints for a console build; returns the exit code."""
    out, ok = [], True
    if "--watch-off" in argv:
        off()
        out.append(tr("watch.off"))
    elif "--watch-setup" in argv:
        i = argv.index("--watch-setup")
        server = argv[i + 1] if i + 1 < len(argv) and argv[i + 1].startswith("http") else None
        w = setup(server)
        out.append(tr("watch.ready", url=topic_url(w), topic=w["topic"], server=w["server"]))
        err = post(tr("watch.test_title"), tr("watch.test_body"), "test", w)
        if err:
            ok = False
            out.append(tr("watch.failed", err=err))
    elif "--watch-test" in argv:
        err = post(tr("watch.test_title"), tr("watch.test_body"), "test")
        ok = not err
        out.append(tr("watch.failed", err=err) if err else tr("watch.sent", url=topic_url()))
    text = "\n".join(out)
    try:
        print(text)
    except Exception:
        pass
    try:                                    # a windowed .exe has no console: leave it on disk too
        with open(os.path.join(cs.cache_dir(), "watch.txt"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass
    return 0 if ok else 1
