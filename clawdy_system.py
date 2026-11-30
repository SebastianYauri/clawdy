"""Everything that touches the operating system: paths, settings, Claude Code
hooks, start at login, the Claude session token and the single-instance lock."""
import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
import zlib

from clawdy_i18n import t

HOME = os.path.expanduser("~")
WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
FROZEN = getattr(sys, "frozen", False)

APP = "Clawdy"
HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "clawdy.py")
SETTINGS = os.path.join(HOME, ".claude", "settings.json")
CREDENTIALS = os.path.join(HOME, ".claude", ".credentials.json")
KEYCHAIN_SERVICE = "Claude Code-credentials"

EVENTS = ["UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
          "Stop", "StopFailure", "SubagentStart", "SubagentStop", "Notification",
          "PermissionRequest", "PreCompact", "PostCompact", "SessionStart", "SessionEnd"]

# How our entries are recognised inside settings.json (the last four are pre-release names).
MARKERS = ("clawdy.py", "clawdy.exe", "clawdy.app/",
           "clawd_usage.py", "clawd_hook.py", "clawdusage.exe", "clawd usage.app/")


# ------------------------------------------------------------------- paths

def _base(kind):
    if WIN:
        env = "LOCALAPPDATA" if kind == "cache" else "APPDATA"
        sub = "Local" if kind == "cache" else "Roaming"
        return os.environ.get(env) or os.path.join(HOME, "AppData", sub)
    if MAC:
        return os.path.join(HOME, "Library", "Caches" if kind == "cache" else "Application Support")
    env = "XDG_CACHE_HOME" if kind == "cache" else "XDG_CONFIG_HOME"
    return os.environ.get(env) or os.path.join(HOME, ".cache" if kind == "cache" else ".config")


def cache_dir():
    return os.path.join(_base("cache"), "clawdy")


def config_dir():
    return os.path.join(_base("config"), "clawdy")


SESSIONS = os.path.join(cache_dir(), "sessions")
USAGE_CACHE = os.path.join(cache_dir(), "usage.json")
CONFIG = os.path.join(config_dir(), "config.json")

# Derived from the config path, so two users logged in on one machine don't block each other.
LOCK_PORT = 40000 + zlib.crc32(config_dir().encode("utf-8")) % 20000


def resource(*parts):
    """A file bundled with the program (works from source and from PyInstaller)."""
    return os.path.join(getattr(sys, "_MEIPASS", HERE), *parts)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def load_config():
    try:
        return json.load(open(CONFIG, encoding="utf-8-sig"))
    except Exception:
        return {}


def save_config(cfg):
    write_json(CONFIG, cfg)


_config_lock = threading.Lock()


def update_config(**changes):
    """Read-modify-write under a lock: the fetch thread and the UI both call it."""
    with _config_lock:
        cfg = load_config()
        cfg.update(changes)
        try:
            save_config(cfg)
        except OSError:
            pass


# ------------------------------------------------------------ Claude session

def _keychain(secret):
    """On macOS Claude Code keeps its session in the login Keychain, not in a file."""
    user = os.environ.get("USER") or os.path.basename(HOME)
    cmd = ["security", "find-generic-password", "-a", user, "-s", KEYCHAIN_SERVICE]
    if secret:
        cmd.append("-w")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    raw = r.stdout.strip()
    if secret and raw and len(raw) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in raw):
        try:                                        # `security -w` sometimes prints hex
            raw = bytes.fromhex(raw).decode("utf-8")
        except ValueError:
            pass
    return raw if secret else "ok"


def read_session():
    """(access token, expiry in epoch seconds or None). Raises FileNotFoundError when signed out."""
    raw = _keychain(True) if MAC else None
    if raw is None:
        raw = open(CREDENTIALS, encoding="utf-8").read()
    oauth = json.loads(raw)["claudeAiOauth"]
    exp = oauth.get("expiresAt")
    return oauth["accessToken"], (exp / 1000.0 if exp else None)


def read_token():
    return read_session()[0]


def session_stamp():
    """Changes whenever Claude Code renews its session (cheap; None on macOS)."""
    try:
        return os.path.getmtime(CREDENTIALS)
    except OSError:
        return None


def logged_in():
    # Only checks that the Keychain item exists: reading the secret would prompt.
    return os.path.exists(CREDENTIALS) or (MAC and _keychain(False) is not None)


# ------------------------------------------------------------ launching us

def _gui_python():
    exe = sys.executable
    if WIN:
        w = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(w):
            return w
    return exe


def launch_cmd():
    """argv that opens the widget."""
    if FROZEN:
        return [sys.executable]
    return [_gui_python(), MAIN]


def own_scope(cmd):
    """On Linux with systemd, the command wrapped to run in its own transient app scope, so system
    monitors (GNOME Resources, System Monitor) count Clawdy alone, not the terminal or the app that
    happened to start it (e.g. the Claude Code session that installed or updated it)."""
    if WIN or MAC or not shutil.which("systemd-run"):
        return list(cmd)
    unit = "app-clawdy-%d-%d" % (os.getpid(), int(time.time() * 1000) % 100000)
    return ["systemd-run", "--user", "--scope", "--quiet", "--collect", "--unit=" + unit,
            "--description=Clawdy"] + list(cmd)


def hook_entry():
    """Our entry for Claude Code's settings.json."""
    base = {"type": "command", "async": True, "timeout": 10}
    if WIN:
        # Exec form (no shell), so it behaves the same under PowerShell and Git Bash.
        if FROZEN:
            return dict(base, command=sys.executable, args=["--hook"])
        return dict(base, command=sys.executable, args=[MAIN, "--hook"])
    # Guarded: if the program is removed without disconnecting, the hook is a no-op.
    target = sys.executable if FROZEN else MAIN
    run = "%s --hook" % shlex.quote(sys.executable) if FROZEN else \
          "%s %s --hook" % (shlex.quote(sys.executable), shlex.quote(MAIN))
    return dict(base, command="[ -f %s ] && %s || true" % (shlex.quote(target), run))


STATUS_FLAG = "--statusline-claude"


def statusline_entry():
    """Our status line for Claude Code: it runs after every turn with the session's model,
    context use and cost on stdin (see clawdy_hook.statusline)."""
    cmd = hook_command_prefix() + " " + STATUS_FLAG
    return {"type": "command", "command": cmd if WIN else cmd + " || true"}


def statusline_ours(sl):
    cmd = str(sl.get("command", "")) if isinstance(sl, dict) else ""
    return STATUS_FLAG in cmd and any(m in cmd.lower() for m in MARKERS)


def statusline_installed():
    try:
        return statusline_ours(_read_settings().get("statusLine"))
    except Exception:
        return False


def hook_command_prefix():
    """`<program>` as one shell string, for tools that take a command line (Antigravity)."""
    if WIN:
        return '"%s"' % sys.executable if FROZEN else '"%s" "%s"' % (sys.executable, MAIN)
    target = sys.executable if FROZEN else MAIN
    run = shlex.quote(sys.executable) if FROZEN else "%s %s" % (shlex.quote(sys.executable), shlex.quote(MAIN))
    return "[ -f %s ] && %s" % (shlex.quote(target), run)


# ------------------------------------------------------------ hooks

def _is_ours(h):
    blob = " ".join([str(h.get("command", ""))] + [str(a) for a in h.get("args", [])]).lower()
    return any(m in blob for m in MARKERS)


def _read_settings():
    if not os.path.exists(SETTINGS):
        return {}
    return json.load(open(SETTINGS, encoding="utf-8-sig"))


def hooks_installed():
    try:
        hooks = _read_settings().get("hooks") or {}
    except Exception:
        return False
    return any(_is_ours(h) for groups in hooks.values() for g in groups or []
               for h in g.get("hooks", []))


def set_hooks(on):
    """Add or remove our hooks without touching anyone else's. Returns an error or None."""
    try:
        data = _read_settings()
    except Exception as e:
        return t("system.read_settings", e=e)
    if os.path.exists(SETTINGS):
        try:
            shutil.copy2(SETTINGS, SETTINGS + ".clawdy-backup")
        except OSError:
            pass

    hooks = data.get("hooks") or {}
    for ev in list(hooks):
        groups = []
        for g in hooks.get(ev) or []:
            g = dict(g)
            g["hooks"] = [h for h in g.get("hooks", []) if not _is_ours(h)]
            if g["hooks"]:
                groups.append(g)
        if groups:
            hooks[ev] = groups
        else:
            hooks.pop(ev, None)
    if on:
        entry = hook_entry()
        for ev in EVENTS:
            hooks.setdefault(ev, []).append({"hooks": [dict(entry)]})
    if hooks:
        data["hooks"] = hooks
    else:
        data.pop("hooks", None)
    sl = data.get("statusLine")                # our status line too; someone else's is left alone
    if on and (not isinstance(sl, dict) or not sl.get("command") or statusline_ours(sl)):
        data["statusLine"] = statusline_entry()
    elif not on and statusline_ours(sl):
        data.pop("statusLine", None)
    try:
        import clawdy_agy                      # Antigravity CLI hooks come and go with these
        if clawdy_agy.installed():
            clawdy_agy.set_hooks(on)
    except Exception:
        pass
    if not data and not os.path.exists(SETTINGS):
        return None
    try:
        write_json(SETTINGS, data)
    except Exception as e:
        return t("system.save_settings", e=e)
    return None


# ------------------------------------------------------------ start at login

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_MAC_LABEL = "com.clawdy.app"


def _desktop_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
    return os.path.join(base, "autostart", "clawdy.desktop")


def _mac_agent():
    return os.path.join(HOME, "Library", "LaunchAgents", _MAC_LABEL + ".plist")


def autostart_enabled():
    if WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
                winreg.QueryValueEx(k, APP)
            return True
        except OSError:
            return False
    return os.path.exists(_mac_agent() if MAC else _desktop_file())


def set_autostart(on):
    cmd = launch_cmd()
    if WIN:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            if on:
                winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, " ".join('"%s"' % c for c in cmd))
            else:
                try:
                    winreg.DeleteValue(k, APP)
                except OSError:
                    pass
        return
    if MAC:
        path = _mac_agent()
        if on:
            args = "".join("<string>%s</string>" % c for c in cmd)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w").write(
                '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC '
                '"-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0"><dict><key>Label</key><string>%s</string>'
                '<key>ProgramArguments</key><array>%s</array>'
                '<key>RunAtLoad</key><true/></dict></plist>\n' % (_MAC_LABEL, args))
        elif os.path.exists(path):
            os.remove(path)
        return
    path = _desktop_file()
    if on:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        packaged = MAIN.startswith("/usr/lib/clawdy/")
        exe = "clawdy" if packaged else " ".join('"%s"' % c if " " in c else c for c in cmd)
        icon = "clawdy" if packaged else resource("assets", "icon.png")
        open(path, "w").write(
            "[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=%s\nIcon=%s\n"
            "X-GNOME-Autostart-Delay=10\n" % (APP, t("system.desktop_comment"), exe, icon))
    elif os.path.exists(path):
        os.remove(path)


# ------------------------------------------------------------ new chat

CHAT_APP = "claude://claude.ai/new?surface=chat"     # the link the Claude app itself uses
CHAT_WEB = "https://claude.ai/new"


def claude_app_installed():
    """Is there a Claude desktop app registered for claude:// links?"""
    if WIN:
        import ctypes
        from ctypes import wintypes
        size = wintypes.DWORD(260)
        buf = ctypes.create_unicode_buffer(260)
        try:
            # ASSOCF_IS_PROTOCOL + ASSOCSTR_EXECUTABLE: covers classic and Store apps.
            hr = ctypes.windll.shlwapi.AssocQueryStringW(0x1000, 2, "claude", None, buf, ctypes.byref(size))
            if hr == 0 and buf.value:
                return True
        except Exception:
            pass
        try:
            import winreg
            winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "claude").Close()
            return True
        except OSError:
            return False
    if MAC:
        return any(os.path.isdir(p) for p in ("/Applications/Claude.app",
                                              os.path.join(HOME, "Applications", "Claude.app")))
    try:
        out = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/claude"],
                             capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return False
    return bool(out)


INSTALL_SH = "curl -fsSL https://claude.ai/install.sh | bash"
INSTALL_PS = "irm https://claude.ai/install.ps1 | iex"


CODEX_WEB = "https://chatgpt.com/codex"


def codex_cli_path():
    """Where the Codex CLI is, or None (GUI apps often get a short PATH)."""
    found = shutil.which("codex")
    if found:
        return found
    names = ("codex.cmd", "codex.exe") if WIN else ("codex",)
    for d in (os.path.join(HOME, ".local", "bin"), "/opt/homebrew/bin", "/usr/local/bin",
              os.path.join(HOME, ".npm-global", "bin"), os.path.join(os.environ.get("APPDATA", ""), "npm")):
        for n in names:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                return p
    return None


def codex_app():
    """The Codex desktop app, if installed (macOS and Windows only)."""
    if MAC:
        for p in ("/Applications/Codex.app", os.path.join(HOME, "Applications", "Codex.app")):
            if os.path.isdir(p):
                return p
    if WIN:
        for p in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Codex", "Codex.exe"),
                  os.path.join(os.environ.get("LOCALAPPDATA", ""), "Codex", "Codex.exe"),
                  os.path.join(os.environ.get("PROGRAMFILES", ""), "Codex", "Codex.exe")):
            if os.path.isfile(p):
                return p
    return None


def open_new_codex_chat():
    """The Codex app if there is one, else the CLI in a terminal, else the web."""
    app = codex_app()
    try:
        if app and MAC:
            subprocess.Popen(["open", "-a", app])
            return True
        if app and WIN:
            os.startfile(app)
            return True
    except Exception:
        pass
    cli = codex_cli_path()
    if cli and open_terminal(('& "%s"' % cli) if WIN else "'%s'" % cli.replace("'", "'\\''")):
        return True
    import webbrowser
    webbrowser.open(CODEX_WEB)
    return False


def claude_code_path():
    """Where the Claude Code CLI is, or None. GUI apps often get a short PATH, so look around."""
    found = shutil.which("claude")
    if found:
        return found
    exe = "claude.exe" if WIN else "claude"
    for d in (os.path.join(HOME, ".local", "bin"), os.path.join(HOME, ".claude", "local"),
              "/opt/homebrew/bin", "/usr/local/bin", os.path.join(HOME, ".npm-global", "bin"),
              os.path.join(os.environ.get("APPDATA", ""), "npm")):
        p = os.path.join(d, exe)
        if os.path.isfile(p):
            return p
    return None


def _terminal(cmd):
    """Run a shell command in a new, visible terminal window."""
    if WIN:
        subprocess.Popen(["powershell", "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                         creationflags=0x00000010)
        return True
    if MAC:
        script = 'tell application "Terminal" to do script "%s"' % cmd.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.Popen(["osascript", "-e", script, "-e", 'tell application "Terminal" to activate'])
        return True
    run = "%s; echo; read -p 'Press Enter to close…' _" % cmd
    for term, args in (("ptyxis", ["--new-window", "--", "bash", "-lc", run]),
                       ("kgx", ["--", "bash", "-lc", run]), ("gnome-terminal", ["--", "bash", "-lc", run]),
                       ("konsole", ["-e", "bash", "-lc", run]), ("x-terminal-emulator", ["-e", "bash", "-lc", run]),
                       ("xfce4-terminal", ["-x", "bash", "-lc", run]), ("xterm", ["-e", "bash", "-lc", run])):
        if shutil.which(term):
            subprocess.Popen([term] + args, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    return False


_HIDDEN = 0x08000000 if WIN else 0          # CREATE_NO_WINDOW


def install_claude_code(timeout=600):
    """Run the official Claude Code installer in the background. Returns the CLI path or None."""
    if WIN:
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
               "-Command", INSTALL_PS]
    else:
        cmd = ["bash", "-c", INSTALL_SH]
    try:
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=timeout, creationflags=_HIDDEN, cwd=HOME)
    except Exception:
        return None
    return claude_code_path()


def start_claude_login(path):
    """Start `claude auth login` without a terminal. It opens the browser and finishes by
    itself once the user clicks Authorize. Returns the process (to stop it later) or None."""
    try:
        return subprocess.Popen([path, "auth", "login", "--claudeai"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=_HIDDEN, cwd=HOME, start_new_session=not WIN)
    except Exception:
        return None


def open_terminal(cmd):
    return _terminal(cmd)


def connect_claude_code():
    """Install Claude Code if needed and sign in, in a terminal the user can see.
    Falls back to the setup page when no terminal can be opened."""
    path = claude_code_path()
    if WIN:
        cmd = ('& "%s" auth login' % path) if path else \
            '%s; & "$env:USERPROFILE\\.local\\bin\\claude.exe" auth login' % INSTALL_PS
    else:
        cmd = ("'%s' auth login" % path) if path else "%s && ~/.local/bin/claude auth login" % INSTALL_SH
    try:
        if _terminal(cmd):
            return True
    except Exception:
        pass
    import webbrowser
    webbrowser.open("https://docs.claude.com/en/docs/claude-code/setup")
    return False


def pid_alive(pid):
    if not pid:
        return False
    if WIN:
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259                 # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False


def _ancestors(pid):
    """pid, its parent, grandparent… (best effort, up to 12 levels)."""
    chain, pid = [], int(pid)
    parents = {}
    if WIN:
        import ctypes
        from ctypes import wintypes

        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
        k32 = ctypes.windll.kernel32
        snap = k32.CreateToolhelp32Snapshot(2, 0)
        pe = PE()
        pe.dwSize = ctypes.sizeof(PE)
        ok = k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            parents[pe.th32ProcessID] = (pe.th32ParentProcessID, pe.szExeFile.lower())
            ok = k32.Process32NextW(snap, ctypes.byref(pe))
        k32.CloseHandle(snap)
    while pid > 1 and pid not in chain and len(chain) < 12:
        chain.append(pid)
        try:
            if WIN:
                pid = parents.get(pid, (0, ""))[0]
            elif MAC:
                pid = int(subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True,
                                         text=True, timeout=2).stdout.strip() or 0)
            else:
                with open("/proc/%d/stat" % pid) as f:
                    pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except Exception:
            break
    return chain, parents


SHELLS = {"sh", "bash", "zsh", "fish", "dash", "ksh", "cmd.exe", "powershell.exe", "pwsh.exe", "conhost.exe"}
TERM_VARS = ("TERM_PROGRAM", "TMUX_PANE", "KITTY_WINDOW_ID", "WEZTERM_PANE", "WT_SESSION", "ITERM_SESSION_ID",
             "TERM_SESSION_ID", "GNOME_TERMINAL_SCREEN", "PTYXIS_VERSION", "KONSOLE_DBUS_SESSION", "WINDOWID")


def _proc_names(chain, parents):
    """{pid: process name} for a chain of pids."""
    if WIN:
        return {p: parents.get(p, (0, ""))[1] for p in chain}
    names = {}
    if MAC:
        try:
            out = subprocess.run(["ps", "-o", "pid=,comm=", "-p", ",".join(str(p) for p in chain)],
                                 capture_output=True, text=True, timeout=2).stdout
            for line in out.splitlines():
                pid, _, comm = line.strip().partition(" ")
                names[int(pid)] = os.path.basename(comm.strip()).lower()
        except Exception:
            pass
        return names
    for p in chain:
        try:
            with open("/proc/%d/comm" % p) as f:
                names[p] = f.read().strip().lower()
        except OSError:
            pass
    return names


def session_anchor():
    """From inside a hook: what finding this session's window later takes. The hook's parent
    is only a shell that exits at once, so the pid kept is Claude Code's own; with it its
    tty and the terminal's markers from the environment (ids and names, never secrets)."""
    out = {"pid": os.getppid()}
    try:
        chain, parents = _ancestors(os.getppid())
        names = _proc_names(chain, parents)
        for p in chain:
            if names.get(p, "") not in SHELLS:
                out["pid"] = p
                break
    except Exception:
        pass
    try:
        if MAC:
            tty = subprocess.run(["ps", "-o", "tty=", "-p", str(out["pid"])], capture_output=True,
                                 text=True, timeout=2).stdout.strip()
            if tty and tty != "??":
                out["tty"] = "/dev/" + tty
        elif not WIN:
            out["tty"] = os.readlink("/proc/%d/fd/0" % out["pid"])
    except Exception:
        pass
    term = {k: os.environ[k][:80] for k in TERM_VARS if os.environ.get(k)}
    if term:
        out["term"] = term
    return out


def focus_session(session):
    """Bring the window, and the tab where the terminal lets us, that hosts this Claude Code
    session to the front. True when it was raised, "notice" when the desktop only offers the
    user a way there (GNOME's "is ready" notification), False when nothing could be done."""
    pid, tty, term = session.get("pid"), session.get("tty") or "", session.get("term") or {}
    try:
        if term.get("TMUX_PANE") and shutil.which("tmux"):               # the right pane, inside tmux
            subprocess.run(["tmux", "select-window", "-t", term["TMUX_PANE"]], capture_output=True, timeout=2)
            subprocess.run(["tmux", "select-pane", "-t", term["TMUX_PANE"]], capture_output=True, timeout=2)
        if term.get("WEZTERM_PANE") and shutil.which("wezterm"):
            if subprocess.run(["wezterm", "cli", "activate-pane", "--pane-id", term["WEZTERM_PANE"]],
                              capture_output=True, timeout=3).returncode == 0:
                return True
        if term.get("KITTY_WINDOW_ID") and shutil.which("kitten"):
            if subprocess.run(["kitten", "@", "focus-window", "--match", "id:" + term["KITTY_WINDOW_ID"]],
                              capture_output=True, timeout=3).returncode == 0:
                return True
    except Exception:
        pass
    try:
        if WIN:
            return _focus_windows(pid)
        if MAC:
            return _focus_mac(pid, tty, term)
        return _focus_linux(pid, tty, term)
    except Exception:
        return False


def _focus_windows(pid):
    import ctypes
    from ctypes import wintypes
    chain, parents = _ancestors(pid)
    user32 = ctypes.windll.user32
    skip = {"explorer.exe", "svchost.exe", "services.exe", "wininit.exe"}
    ok_pids = [p for p in chain if parents.get(p, (0, ""))[1] not in skip]
    found = {}

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value in ok_pids and owner.value not in found:
                found[owner.value] = hwnd
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(visit), 0)
    for p in ok_pids:                                     # closest ancestor first
        if p in found:
            user32.ShowWindow(found[p], 9)                # SW_RESTORE
            return bool(user32.SetForegroundWindow(found[p]))
    return False


_TAB_SCRIPTS = {
    "Apple_Terminal": '''tell application "Terminal"
  repeat with w in windows
    repeat with t in tabs of w
      if tty of t is "%s" then
        set selected tab of w to t
        set index of w to 1
        activate
        return "yes"
      end if
    end repeat
  end repeat
end tell
return "no"''',
    "iTerm.app": '''tell application "iTerm2"
  repeat with w in windows
    repeat with t in tabs of w
      repeat with s in sessions of t
        if tty of s is "%s" then
          select s
          select t
          activate
          return "yes"
        end if
      end repeat
    end repeat
  end repeat
end tell
return "no"''',
}


def _focus_mac(pid, tty, term):
    script = _TAB_SCRIPTS.get(term.get("TERM_PROGRAM", ""))
    if script and tty:                                    # Terminal and iTerm2 can pick the tab by tty
        try:
            r = subprocess.run(["osascript", "-e", script % tty], capture_output=True, text=True, timeout=6)
            if "yes" in r.stdout:
                return True
        except Exception:
            pass
    chain, _ = _ancestors(pid)
    for p in chain:                                       # else the app that owns the process
        try:
            path = subprocess.run(["ps", "-o", "comm=", "-p", str(p)], capture_output=True,
                                  text=True, timeout=2).stdout.strip()
        except Exception:
            continue
        if ".app/" in path:
            subprocess.Popen(["open", "-a", path.split(".app/")[0] + ".app"])
            return True
    return False


def _focus_linux(pid, tty, term):
    if shutil.which("xdotool") and (not os.environ.get("WAYLAND_DISPLAY") or term.get("WINDOWID")):
        chain, _ = _ancestors(pid)
        for p in chain:
            out = subprocess.run(["xdotool", "search", "--pid", str(p)], capture_output=True,
                                 text=True, timeout=2).stdout.split()
            if out:
                return subprocess.run(["xdotool", "windowactivate", out[-1]],
                                      capture_output=True, timeout=2).returncode == 0
    if os.environ.get("WAYLAND_DISPLAY") and gnome_focus_installed():
        # GNOME Wayland: only the Shell may raise a window, and Clawdy's extension asks it to
        owner = _pty_owner(tty) if tty else None
        chain = _ancestors(pid)[0] if pid else []
        for p in ([owner] if owner else []) + [p for p in chain if p != owner]:
            if _shell_activate(p):
                _ring(tty)
                return True
    if term.get("PTYXIS_VERSION") and shutil.which("gdbus"):
        # Wayland: no app may raise another's window. Asked over D-Bus, Ptyxis presents its own
        # (it doesn't open a new one) and GNOME, refusing the focus, shows its "is ready" notice:
        # one click away. The tab can't be chosen from outside: a bell on the session's tty
        # marks it so it stands out.
        subprocess.run(["gdbus", "call", "--session", "--dest", "org.gnome.Ptyxis", "--object-path",
                        "/org/gnome/Ptyxis", "--method", "org.freedesktop.Application.Activate", "{}"],
                       capture_output=True, timeout=3)
        _ring(tty)
        return "notice"
    if tty and os.environ.get("WAYLAND_DISPLAY"):
        _ring(tty)
    return False


GNOME_EXT = "focus@clawdy.app"
GNOME_EXT_DIR = os.path.join(HOME, ".local", "share", "gnome-shell", "extensions", GNOME_EXT)


def on_gnome_wayland():
    return (not WIN and not MAC and bool(os.environ.get("WAYLAND_DISPLAY"))
            and "gnome" in (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower())


def gnome_focus_installed():
    return os.path.isfile(os.path.join(GNOME_EXT_DIR, "extension.js"))


def gnome_focus_live():
    """True when GNOME Shell answers on Clawdy's extension (installed and loaded)."""
    try:
        r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path",
                            "/app/clawdy/Focus", "--method", "app.clawdy.Focus.Version"],
                           capture_output=True, text=True, timeout=3)
        return r.returncode == 0
    except Exception:
        return False


def install_gnome_focus():
    """Copy Clawdy's tiny GNOME Shell extension into place and enable it. Returns "live" when
    GNOME took it right away, "relogin" when it needs the next login, or an error."""
    src = resource("assets", "gnome", GNOME_EXT)
    try:
        if os.path.isdir(GNOME_EXT_DIR):
            shutil.rmtree(GNOME_EXT_DIR)
        shutil.copytree(src, GNOME_EXT_DIR)
        subprocess.run(["gnome-extensions", "enable", GNOME_EXT], capture_output=True, timeout=10)
    except Exception as e:
        return str(e)[:100]
    for _ in range(10):
        if gnome_focus_live():
            return "live"
        time.sleep(0.3)
    # GNOME Shell only scans the extensions folder at login, so `enable` of a brand-new one is
    # refused: list it in the setting ourselves and it starts enabled at the next login.
    try:
        import ast
        cur = subprocess.run(["gsettings", "get", "org.gnome.shell", "enabled-extensions"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        names = ast.literal_eval(cur.split(" ", 1)[1] if cur.startswith("@") else cur) if cur else []
        if GNOME_EXT not in names:
            names.append(GNOME_EXT)
            subprocess.run(["gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(list(names))],
                           capture_output=True, timeout=5)
    except Exception:
        pass
    return "relogin"


def remove_gnome_focus():
    if not os.path.isdir(GNOME_EXT_DIR):
        return
    try:
        subprocess.run(["gnome-extensions", "disable", GNOME_EXT], capture_output=True, timeout=10)
    except Exception:
        pass
    shutil.rmtree(GNOME_EXT_DIR, ignore_errors=True)


def _shell_activate(pid):
    """Ask GNOME Shell, through Clawdy's extension, to raise the window of a process."""
    try:
        r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path",
                            "/app/clawdy/Focus", "--method", "app.clawdy.Focus.ActivateByPid", str(int(pid))],
                           capture_output=True, text=True, timeout=3)
        return r.returncode == 0 and "true" in r.stdout
    except Exception:
        return False


def _pty_owner(tty):
    """The process holding the master side of a pty (the terminal emulator), on Linux."""
    try:
        index = int(tty.rsplit("/", 1)[1])
    except (ValueError, IndexError):
        return None
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        fds = "/proc/%s/fd" % name
        try:
            for fd in os.listdir(fds):
                if os.readlink(os.path.join(fds, fd)) != "/dev/ptmx":
                    continue
                with open("/proc/%s/fdinfo/%s" % (name, fd)) as f:
                    if ("tty-index:\t%d\n" % index) in f.read():
                        return int(name)
        except OSError:
            continue
    return None


def _ring(tty):
    try:
        with open(tty, "w") as f:
            f.write("\a")
    except OSError:
        pass


def play_sound(name):
    """Play assets/<name>.wav without blocking. Best effort; never raises."""
    path = resource("assets", name + ".wav")
    if not os.path.exists(path):
        return False
    try:
        if WIN:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return True
        players = [["afplay", path]] if MAC else [["pw-play", path], ["paplay", path], ["aplay", "-q", path]]
        for cmd in players:
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
    except Exception:
        pass
    return False


def notify(title, body, tray=None):
    """A system notification. Best effort; never raises."""
    try:
        if WIN:
            if tray and tray.active:
                tray.icon.notify(body, title)
                return True
            return False
        if MAC:
            esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.Popen(["osascript", "-e", 'display notification "%s" with title "%s"' % (esc(body), esc(title))])
            return True
        if shutil.which("notify-send"):
            icon = resource("assets", "icon.png")
            subprocess.Popen(["notify-send", "-a", APP, "-i", icon, title, body],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception:
        pass
    return False


def claude_running():
    """Is the Claude desktop app or Claude Code running? Cheap enough to call every ~30 s."""
    names = {"claude", "claude-desktop", "claude.exe"}
    try:
        if WIN:
            out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                                 timeout=5, creationflags=0x08000000).stdout
            return any(line.split(",")[0].strip('"').lower() in names for line in out.splitlines())
        if MAC:
            out = subprocess.run(["ps", "-axco", "comm"], capture_output=True, text=True, timeout=5).stdout
            return any(line.strip().lower() in names for line in out.splitlines())
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    with open("/proc/%s/comm" % pid) as f:
                        if f.read().strip().lower() in names:
                            return True
                except OSError:
                    pass
    except Exception:
        pass
    return False


def open_new_chat(use_app):
    if use_app:
        try:
            if WIN:
                os.startfile(CHAT_APP)
            elif MAC:
                subprocess.Popen(["open", CHAT_APP])
            else:
                subprocess.Popen(["xdg-open", CHAT_APP], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            return
        except Exception:
            pass
    import webbrowser
    webbrowser.open(CHAT_WEB)


# ------------------------------------------------------------ single instance

def single_instance():
    """Claim the local port. Returns the listening socket, or None if another copy runs."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if WIN:
            s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", 0x4), 1)
        s.bind(("127.0.0.1", LOCK_PORT))
        s.listen(1)
        s.setblocking(False)
        return s
    except OSError:
        s.close()
        return None


def send_to_running(message):
    try:
        with socket.create_connection(("127.0.0.1", LOCK_PORT), timeout=1) as c:
            c.sendall(message)
        return True
    except OSError:
        return False


def ask_running_to_quit(wait=3.0):
    """Ask the running copy to quit and wait until it has let go of its files."""
    if not send_to_running(b"quit"):
        return False
    end = time.time() + wait
    while time.time() < end:
        time.sleep(0.2)
        try:
            socket.create_connection(("127.0.0.1", LOCK_PORT), timeout=0.3).close()
        except OSError:
            return True
    return True


# ------------------------------------------------------------ install / uninstall

def setup(hooks=True, autostart=True):
    err = set_hooks(hooks)
    try:
        set_autostart(autostart)
    except Exception as e:
        err = err or t("system.autostart", e=e)
    update_config(setup_done=True)
    return err


def uninstall():
    ask_running_to_quit()
    remove_gnome_focus()
    set_hooks(False)
    try:
        set_autostart(False)
    except Exception:
        pass
    for d in (config_dir(), cache_dir()):
        shutil.rmtree(d, ignore_errors=True)
