#!/usr/bin/env python3
"""Install from source (Intel Macs, Fedora, Arch and other systems).

On Windows, Ubuntu/Debian and Apple Silicon Macs the installers on the
Releases page are easier.

    python3 install.py              copy to ~/.clawdy and open it
    python3 install.py --uninstall  remove everything
"""
import os
import shutil
import subprocess
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(os.path.expanduser("~"), ".clawdy")
HOME = os.path.expanduser("~")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
MENU = os.path.join(DATA, "applications", "clawdy.desktop")
ICON = os.path.join(DATA, "icons", "hicolor", "256x256", "apps", "clawdy.png")
FILES = ["clawdy.py", "clawdy_gui.py", "clawdy_hook.py", "clawdy_system.py",
         "clawdy_update.py", "clawdy_version.py", "clawdy_i18n.py", "clawdy_tray.py", "clawdy_walk.py",
         "clawdy_sessions.py", "clawdy_share.py", "clawdy_skins.py", "clawdy_codex.py",
         "clawdy_character.py", "clawdy_creator.py", "clawdy_petgtk.py", "clawdy_agy.py"]


def add_to_menu(main_py):
    """Linux: an entry in the applications menu, so Clawdy can be found and reopened."""
    if not sys.platform.startswith("linux"):
        return
    os.makedirs(os.path.dirname(ICON), exist_ok=True)
    shutil.copy2(os.path.join(SRC, "assets", "icon.png"), ICON)
    os.makedirs(os.path.dirname(MENU), exist_ok=True)
    with open(MENU, "w") as f:
        f.write("[Desktop Entry]\nType=Application\nName=Clawdy\nGenericName=Claude usage\n"
                "Comment=Your Claude usage, with an animated buddy\n"
                "Exec=%s %s\nIcon=%s\nTerminal=false\nCategories=Utility;\n"
                "Keywords=claude;clawd;usage;uso;\n"
                % (sys.executable, main_py, os.path.join(DEST, "assets", "icon.png")))
    subprocess.call(["update-desktop-database", os.path.dirname(MENU)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if shutil.which("update-desktop-database") else None


def main():
    main_py = os.path.join(DEST, "clawdy.py")
    if "--uninstall" in sys.argv:
        if os.path.exists(main_py):
            subprocess.call([sys.executable, main_py, "--uninstall"])
        shutil.rmtree(DEST, ignore_errors=True)
        for f in (MENU, ICON):
            if os.path.exists(f):
                os.remove(f)
        print("Clawdy was removed.")
        return
    try:
        import tkinter  # noqa: F401
    except ImportError:
        sys.exit("tkinter is missing. macOS: brew install python-tk · Fedora: sudo dnf install python3-tkinter"
                 " · Arch: sudo pacman -S tk · Debian/Ubuntu: sudo apt install python3-tk")
    if os.path.exists(main_py):
        subprocess.call([sys.executable, main_py, "--quit"])
    os.makedirs(os.path.join(DEST, "assets"), exist_ok=True)
    for f in FILES:
        shutil.copy2(os.path.join(SRC, f), os.path.join(DEST, f))
    for asset in ("icon.png", "alert.wav", "done.wav", "ask.wav"):
        shutil.copy2(os.path.join(SRC, "assets", asset), os.path.join(DEST, "assets", asset))
    shutil.rmtree(os.path.join(DEST, "assets", "skins"), ignore_errors=True)
    shutil.rmtree(os.path.join(DEST, "assets", "parts"), ignore_errors=True)
    shutil.copytree(os.path.join(SRC, "assets", "parts"), os.path.join(DEST, "assets", "parts"))
    shutil.rmtree(os.path.join(DEST, "assets", "codex-pet"), ignore_errors=True)
    shutil.copytree(os.path.join(SRC, "assets", "codex-pet"), os.path.join(DEST, "assets", "codex-pet"))
    shutil.rmtree(os.path.join(DEST, "assets", "anim"), ignore_errors=True)
    shutil.copytree(os.path.join(SRC, "assets", "anim"), os.path.join(DEST, "assets", "anim"))
    shutil.rmtree(os.path.join(DEST, "assets", "gnome"), ignore_errors=True)
    shutil.copytree(os.path.join(SRC, "assets", "gnome"), os.path.join(DEST, "assets", "gnome"))
    add_to_menu(main_py)
    launch = [sys.executable, main_py]
    if sys.platform.startswith("linux") and shutil.which("systemd-run"):    # its own app scope (see own_scope)
        launch = ["systemd-run", "--user", "--scope", "--quiet", "--collect",
                  "--unit=app-clawdy-%d" % os.getpid(), "--description=Clawdy"] + launch
    subprocess.Popen(launch, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("Done: Clawdy is open. The first time it asks what to connect.")


if __name__ == "__main__":
    main()
