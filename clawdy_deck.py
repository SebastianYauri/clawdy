"""What the phone's deck buttons do on this computer, besides Clawdy's own (go to Claude,
new chat, costume, walk, handled by the widget): music and volume keys, and the user's own
buttons from config.json:

    "deck_buttons": [
        {"label": "🎮 Steam", "open": "steam://open/main"},
        {"label": "📁 Proyectos", "open": "C:\\\\Users\\\\me\\\\code"},
        {"label": "🧪 Tests", "run": "npm test", "cwd": "C:\\\\Users\\\\me\\\\code\\\\app"}
    ]

`open` opens a file, folder, app or link the way a double click would; `run` runs a command
line in a new terminal window so you see what it does.
"""
import os
import shlex
import shutil
import subprocess
import sys

import clawdy_system as cs

MEDIA = ("play", "next", "prev", "volup", "voldown", "mute")

# Windows virtual-key codes of the media keys
_VK = {"play": 0xB3, "next": 0xB0, "prev": 0xB1, "volup": 0xAF, "voldown": 0xAE, "mute": 0xAD}
# Linux: playerctl for music, pactl for the volume
_LINUX = {"play": ["playerctl", "play-pause"], "next": ["playerctl", "next"], "prev": ["playerctl", "previous"],
          "volup": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"],
          "voldown": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"],
          "mute": ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"]}
# macOS: the system's own media keys aren't scriptable without extra tools; Music and volume are
_MAC = {"play": 'tell application "Music" to playpause', "next": 'tell application "Music" to next track',
        "prev": 'tell application "Music" to previous track',
        "volup": "set volume output volume ((output volume of (get volume settings)) + 6)",
        "voldown": "set volume output volume ((output volume of (get volume settings)) - 6)",
        "mute": "set volume output muted (not (output muted of (get volume settings)))"}


def media(name):
    """Press a media key (play/pause, next, previous, volume up/down, mute). True if sent."""
    if name not in MEDIA:
        return False
    try:
        if cs.WIN:
            import ctypes
            vk = _VK[name]
            ctypes.windll.user32.keybd_event(vk, 0, 1, 0)        # KEYEVENTF_EXTENDEDKEY
            ctypes.windll.user32.keybd_event(vk, 0, 1 | 2, 0)    # … | KEYEVENTF_KEYUP
            return True
        if cs.MAC:
            subprocess.Popen(["osascript", "-e", _MAC[name]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        cmd = _LINUX[name]
        if shutil.which(cmd[0]):
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception:
        pass
    return False


def custom_buttons():
    """[{"label", "open" | "run", "cwd"?}] from config.json, at most 12."""
    out = []
    for b in cs.load_config().get("deck_buttons") or []:
        if isinstance(b, dict) and b.get("label") and (b.get("open") or b.get("run")):
            out.append({k: str(b[k]) for k in ("label", "open", "run", "cwd") if b.get(k)})
    return out[:12]


def run_custom(index):
    """Run the user's button number `index`. True if started."""
    buttons = custom_buttons()
    try:
        b = buttons[int(index)]
    except (ValueError, IndexError, TypeError):
        return False
    try:
        if b.get("open"):
            target = b["open"]
            if cs.WIN:
                os.startfile(target)
            elif cs.MAC:
                subprocess.Popen(["open", target])
            else:
                subprocess.Popen(["xdg-open", target])
            return True
        cmd = b["run"]
        if b.get("cwd"):
            cwd = b["cwd"]
            if cs.WIN:
                cmd = "Set-Location -LiteralPath '%s'; %s" % (cwd.replace("'", "''"), cmd)
            else:
                cmd = "cd %s && %s" % (shlex.quote(cwd), cmd)
        return bool(cs.open_terminal(cmd))
    except Exception:
        return False


if __name__ == "__main__":        # python clawdy_deck.py play
    print(media(sys.argv[1]) if len(sys.argv) > 1 else custom_buttons())
