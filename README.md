<p align="center">
  <img src="docs/media/banner.png" alt="Clawdy: your Claude usage, with an animated buddy" width="100%">
</p>

<p align="center">
  <a href="https://github.com/SebastianYauri/clawdy/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/SebastianYauri/clawdy?color=d97757&label=download"></a>
  <a href="https://github.com/SebastianYauri/clawdy/actions/workflows/build.yml"><img alt="Build" src="https://github.com/SebastianYauri/clawdy/actions/workflows/build.yml/badge.svg"></a>
  <img alt="Windows | macOS | Linux" src="https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-2a2421">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-2a2421"></a>
</p>

**Clawdy** is a tiny desktop buddy that sits in a corner of your screen and
shows **how much of your Claude plan you've used** (or your ChatGPT plan's
Codex limits, if you use the Codex CLI; it also reacts to Google's Antigravity
CLI, the successor of Gemini CLI). While Claude Code works,
Clawdy acts it out: it thinks, types on its laptop, hammers away at commands,
juggles subagents… and throws confetti when the job is done.

<p align="center">
  <img src="docs/media/desktop.gif" alt="Clawdy in the corner of the screen, reacting while Claude Code edits a file" width="100%">
</p>
<p align="center"><sub>Clawdy reacting live to a Claude Code session · <a href="docs/media/desktop.mp4">watch in HD (MP4)</a></sub></p>

## Install

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/SebastianYauri/clawdy/main/get.ps1 | iex
```

**macOS and Linux** (Terminal):

```sh
curl -fsSL https://raw.githubusercontent.com/SebastianYauri/clawdy/main/get.sh | sh
```

**Scoop** (Windows):

```powershell
scoop bucket add sebastianyauri https://github.com/SebastianYauri/scoop-bucket
scoop install clawdy
```

**Homebrew** (Mac):

```sh
brew install --cask sebastianyauri/tap/clawdy
```

Prefer a regular installer? Grab it from the [latest release](https://github.com/SebastianYauri/clawdy/releases/latest)
(see [Download](#download) for details). Free, no API key, updates itself.

## Features

- **Usage at a glance.** Three rings around Clawdy show your 5-hour session,
  your weekly limit and, if your plan has one, a per-model weekly limit.
  Green, yellow from 70 %, red from 90 %.
- **Details on hover.** Move the mouse over it and a panel slides out with every
  limit and when it resets, including paid extra usage if you turned it on.

  <p align="center"><img src="docs/media/hover.png" alt="Hovering Clawdy slides out a panel with every usage limit" width="520"></p>

- **Reacts to Claude Code.** Through Claude Code hooks, Clawdy knows when Claude
  is thinking, writing code, running commands, reading files, using subagents,
  compacting context, waiting for you or hitting an error. Each state rotates
  through a few animations so long sessions stay fun: a light bulb going *aha!*,
  coffee breaks, turbo typing with a keyboard on fire, a scrolling terminal, a
  magnifying glass, victory dances and fireworks. Leave it alone long enough and
  it takes a nap.
- **Make it yours.** **Customize skin…** opens a character creator: pick a body
  color and mix heads, faces and bodies with a live preview, or hit *Random*.
  Over 30 one-click costumes come in six collections (Classics, Halloween,
  Christmas, Superheroes, Space saga and Wizard school), each with its own
  tricks, props and way of going out on a walk, and *Auto* dresses up by itself
  for Halloween and Christmas. Draw your own skin (32×32, or 64×64 for HD
  detail) in any pixel art editor and import it. See [Costumes and skins](#costumes-and-skins).
- **Alerts near your limits.** At 80 % and 95 % of any limit Clawdy raises the
  alarm and sends a system notification, once per reset window.
- **Will it last?** From your last hour of use the panel tells you, for each
  limit, *full in 1h 20m* (red) or *enough until reset* (green). If a limit is
  on course to fill within 45 minutes, before it resets, you get a heads-up.
- **Back in business.** When a limit you had used past 50 % resets, Clawdy
  dances and tells you that you can carry on.
- **"Claude finished" and "Claude needs you".** Started a long task and switched
  to another window? When Claude Code finishes a long task (5 minutes or more by default; pick
  30 s, 1, 2 or 5 min in the menu) or stops halfway
  to ask your permission, you get a notification and a little 8-bit
  sound, and Clawdy tells you which project it was.
- **Share your usage.** Right-click → **Share my usage** saves a pixel-art card
  with Clawdy and your limits to your Pictures folder and opens it, ready to
  post wherever you like.

  <p align="center"><img src="docs/media/share-card.png" alt="The share card: Clawdy in its rings and every limit with its percentage" width="600"></p>

- **Desktop walks.** While you're using Claude, now and then Clawdy leaves its
  porthole: on Windows it rappels down to the taskbar, strolls along it and
  climbs back up a rope; on Linux and macOS it hangs from the top of the screen,
  swings along and slides back down a rope. Click it to get a wave. You can turn
  walks off from the right-click menu.
- **A whole crew.** Running several Claude Code or Codex sessions at once?
  Each extra session gets a mini Clawdy beside the big one, acting out its own
  state; they pop in with a puff and leave with confetti when their job ends.
  Dressed as a space knight, two of the crew fight a laser sword duel over the
  big one's head.
- **Pet mode.** Prefer a desktop pet? Turn on **Settings… → Pet mode**: the card
  and rings go away and Clawdy stands on the bottom edge of your screen, still
  acting out what Claude or Codex is doing. Put it down anywhere and it stays
  there, wandering a short way around that spot. Fling it and it flies with
  gravity, bounces off the edges with a puff of dust, gets dizzy and rolls to a
  stop; click it in the air to catch it. Hover it and the usage panel slides
  out. Size, Corner, Pin and Walks in Settings apply to the pet too.
- **One click to a new chat.** The **+** button opens a new chat in the Claude
  desktop app, or on claude.ai if the app isn't installed.
- **Updates itself.** Checks GitHub Releases at start-up and every 6 hours.
- **Works with Codex too.** Use OpenAI's Codex CLI instead of (or besides)
  Claude Code? Clawdy reads Codex's 5-hour and weekly limits and what it's
  doing straight from the session files Codex already writes: no setup, no key.
  It picks Codex by itself when Claude Code isn't installed, or choose
  **Settings… → Usage from**. The **+** button and the chats tree then open Codex
  instead (the app if you have it, else the CLI).
- **A Codex pet too.** Clawdy ships as a [Codex Pet](codex-pet/): **Settings… →
  Install as a Codex pet** and it shows up inside the Codex app and CLI with
  `/pet`, with every costume available as a separate pet.
- **Each session's context, model and cost.** Clawdy also registers a Claude
  Code **status line** (only if you don't have one; it leaves yours alone):
  after every turn it learns the session's model, how full its context window
  is and what it has cost, and prints a short line in Claude Code's bar
  (`Clawdy · Opus 5.5 · ctx 16% · 5h 32% · 7d 37%`). The chats tree shows
  `ctx 16%` per open session and what a waiting session wants ("permission:
  Bash git push…"), and when a context passes 85% Clawdy sweats and warns you
  it will compact soon. *Disconnect* removes it with the hooks.
- **Gemini too, via Antigravity CLI.** Google replaced Gemini CLI with the
  Antigravity CLI (`agy`); Clawdy hooks into it (`~/.gemini/config/hooks.json`,
  installed with *React to Claude Code*) and acts out what it does, counts its
  sessions in the crew and notifies when a task is done. The quota comes
  through agy's **status line**: Clawdy registers a one-line status command
  (`~/.gemini/antigravity-cli/settings.json`, shows model, 5h/7d quota and
  context in agy's own bar) and keeps the numbers agy passes it: Gemini and
  Claude/GPT pools, 5-hour and weekly windows. It refreshes with every turn
  you take in agy. The Antigravity **desktop app** is read directly when it
  runs (its language server). **+** opens `agy` and the chats tree resumes
  its conversations.
- **Free and private.** No API key, no extra cost, no servers, no telemetry.
- **English and Spanish**, following your system language.

<p align="center">
  <img src="docs/media/states.gif" alt="Thinking, idle, done, compacting, needs you, subagents, something failed and running commands" width="760">
</p>

<p align="center">
  <img src="docs/media/moods.gif" alt="Thinking, aha!, pacing, typing, coffee break, turbo mode, hammering, terminal, reading, inspecting, victory dance and fireworks" width="760">
</p>

## Download

### One command

Paste one line in a terminal and Clawdy installs and opens. No browser
downloads, so no SmartScreen or Gatekeeper warnings either.

| Your computer | Command |
|---|---|
| **Windows** (PowerShell) | `irm https://raw.githubusercontent.com/SebastianYauri/clawdy/main/get.ps1 \| iex` |
| **macOS / Linux** (Terminal) | `curl -fsSL https://raw.githubusercontent.com/SebastianYauri/clawdy/main/get.sh \| sh` |
| **Windows** ([Scoop](https://scoop.sh)) | `scoop bucket add sebastianyauri https://github.com/SebastianYauri/scoop-bucket`<br>`scoop install clawdy` |
| **Mac** ([Homebrew](https://brew.sh)) | `brew install --cask sebastianyauri/tap/clawdy` |

The scripts are short and readable: [get.ps1](get.ps1), [get.sh](get.sh). On
Ubuntu/Debian `get.sh` installs the `.deb` (it asks for your password); on Intel
Macs, Fedora, Arch and others it installs from source with Python.

### Or download the installer

Get the file for your computer from the
**[latest release](https://github.com/SebastianYauri/clawdy/releases/latest)**:

| Your computer | File | How to install |
|---|---|---|
| **Windows 10 / 11** | `Clawdy-Setup.exe` | Double-click it and follow the steps. No admin rights needed. |
| **Ubuntu, Debian, Mint** | `clawdy_…_all.deb` | Double-click it → **Install**, or `sudo apt install ./clawdy_*_all.deb`. |
| **Mac (Apple silicon)** | `Clawdy-mac.dmg` | Open it and drag *Clawdy* into *Applications*. |

Clawdy reads your usage from [Claude Code](https://claude.com/claude-code). Only
have the Claude desktop app? Clawdy still works (mascot, chat button, walks), and
clicking **Click to see your usage** sets Claude Code up for you in the
background with the official installer: all you do is click **Authorize** in the
browser window that opens. No terminal, no commands. The first time Clawdy opens it
explains what it does and asks before connecting to Claude Code or starting at
login, which plan to show (Claude or Codex), which corner to sit in and lets you
pick a skin.

> [!NOTE]
> **Edge blocks the download?** New apps aren't "commonly downloaded" yet. Open
> the downloads list (**Ctrl + J**), point at `Clawdy-Setup.exe`, click **⋯** →
> **Keep**, then **Show more** → **Keep anyway**.
>
> **Windows says "Windows protected your PC"?** That's normal for new apps
> without a paid code-signing certificate. Click **More info** → **Run anyway**.
> It only happens once.
>
> **macOS says "Apple could not verify Clawdy is free of malware"?** The Mac build
> isn't signed with a paid Apple Developer ID yet, so the first launch needs one
> extra step (later updates don't):
> 1. Click **Done** in that dialog.
> 2. Open **System Settings → Privacy & Security**, scroll down to *"Clawdy was
>    blocked…"* and click **Open Anyway**, then confirm with your password.
>
> Prefer the Terminal? `xattr -dr com.apple.quarantine /Applications/Clawdy.app`
> does the same.
>
> When macOS then asks whether *Clawdy* may use *Claude Code-credentials*, click
> **Always Allow**: that's your Claude Code session, which Clawdy needs to read
> your usage. macOS may ask this again after an update.

**Windows Package Manager:** `winget install SebastianYauri.Clawdy` is coming soon; the
package is [in review](https://github.com/microsoft/winget-pkgs/pull/462441). Installing with
winget skips the browser and SmartScreen warnings.

**Other systems** (Intel Macs, Fedora, Arch…): use `get.sh` above, or with
Python 3.8+ and tkinter clone the repo and run `python3 install.py`. See
[Building](docs/building.md).

## Using it

| Do this | To |
|---|---|
| Hover | Slide out the panel with every limit and its reset time |
| Click Clawdy | Your Claude Code chats: each open one with what it's doing (*Writing · for 12m*, *needs your permission · 2m*, *finished 5m ago*) so you can jump to the one that needs you; resume a recent one, or start a new chat in a recent project |
| Click **+** | Start a new Claude chat |
| Click the **pin** (top left) | Pin Clawdy in place so dragging doesn't move it; click again to free it |
| Drag | Move Clawdy anywhere: it dangles from the mouse, and gets dizzy if you shake it |
| Right-click | Open the menu |
| Tray / menu bar icon | Show or hide Clawdy, new chat, share, refresh, every setting, quit |

<p align="center">
  <img src="docs/media/menu.png" alt="The right-click menu" width="300">
</p>

The right-click menu has the tools: new chat, **Share my usage**, refresh and
check for updates. **Settings…** (there or in the tray icon) opens every option:
React to Claude Code, Open at login, walks, alerts, notifications and how long a
task must take to notify you, sounds, size and costume.

Clawdy also has an icon in the system tray (the menu bar on macOS). Choose
**Hide (keep in tray)** to tuck it away: it keeps running in the background and
you can bring it back, or quit, from that icon.

### Costumes and skins

<p align="center">
  <img src="docs/media/skins-classic.gif" alt="Classic Clawdy, cowboy, chef, pirate, astronaut and ninja" width="760">
  <img src="docs/media/skins-halloween.gif" alt="Witch, pumpkin, ghost, vampire and Frankenstein" width="634">
  <img src="docs/media/skins-christmas.gif" alt="Santa, elf, reindeer, snowman, gingerbread and Christmas tree" width="760">
</p>

Right-click → **Settings… → Customize skin…** opens the character creator:
color, head, face and body parts that combine freely (a green chef with
glasses and a scarf is fine), a *Random* button, and **Import PNG…** for skins
you draw yourself. The **Presets** tab groups the costumes by collection:

| Collection | Costumes |
|---|---|
| **Classics** | Clawdy, cowboy, chef, pirate, astronaut, ninja |
| **Halloween** | witch, pumpkin, ghost, vampire, Frankenstein |
| **Christmas** | Santa, elf, reindeer, snowman, gingerbread, tree |
| **Superheroes** | Iron, Captain, Thunder, Giant, Spider, Doom |
| **Space saga** | old master, dark knight, trooper, robot, bounty hunter, co-pilot |
| **Wizard school** | wizard, bookworm, ginger, headmaster, potions master, dark lord |

Every costume has its own tricks. The witch flies on her broom, reads a
crystal ball while Claude thinks and stirs a cauldron when commands run; the
ghost floats and says boo; Frankenstein gets jolted by lightning; Santa pulls
out presents. Captain throws a shield that arcs back to the hand, Thunder calls
down lightning with the hammer, the robot projects a hologram, the wizard chases
a golden winged ball, the potions master brews.

They go out on their desktop walks their own way too: the vampire flies off as
a bat, the witch rides her broom, the pumpkin bounces, Iron flies on blue jets,
Spider swings from the top of the screen on a web, the co-pilot crosses the sky
in his freighter, and the young wizards leave on a broom.

The costumes are original pixel art drawn for Clawdy, with generic names. They
are playful nods, not official characters: Clawdy isn't affiliated with any
film, comic or book franchise.

### Draw your own skin

Parts and skins are 32×32 PNGs (each pixel is half a Clawdy pixel), or 64×64
for HD detail (thin lines, curves, bevels) with the same layout, so you can
draw them in any pixel art editor: [Pixelorama](https://pixelorama.org) (free,
Windows/macOS/Linux), Aseprite, LibreSprite or Piskel. In the creator, **Draw
my own…** exports a reference of Clawdy's body and your current look, flattened,
into the skins folder and opens it; draw over them, save as `my-skin.png` and
**Import PNG…** it (or just drop it in that folder). Leave the eyes clear so
they keep blinking; `my-skin_back.png` goes behind Clawdy. Skins move with
Clawdy: they jump, spin and squash too.

## Does it cost anything?

No. Clawdy reads the same numbers you see with `/usage` in Claude Code, using
the session Claude Code already has on your computer. Checking costs nothing
from your plan and uses no API key. It asks at most once every 5 minutes.

Everything stays on your computer. The only other request Clawdy makes is to
this GitHub repository, to see whether there is a new version. Details in
[How it works](docs/how-it-works.md).

## Is it safe?

Clawdy is open source and every installer is built from this repository by
[GitHub Actions](https://github.com/SebastianYauri/clawdy/actions), never on a
personal computer. Each release lists the SHA-256 of its files in
`SHA256SUMS.txt`.

✅ **68 of 72 antivirus engines find nothing** in the current Windows installer, including
Microsoft Defender, Kaspersky, ESET, Malwarebytes, McAfee, Sophos, Symantec and BitDefender.
The few remaining ones are known false positives that show up for most Python desktop apps.
You can also skip the installer entirely: `python3 install.py` runs Clawdy straight from the source code.

## Updates

- **Windows and macOS** update silently and reopen. Installed with Scoop? Run
  `scoop update clawdy`.
- **Ubuntu/Debian** shows *"click to update"*; the system then asks for your
  password, like any package install.
- Right-click → **Check for updates** to look right away.

## Uninstall

- **Windows**: Settings → Apps → *Clawdy* → Uninstall. This also disconnects it
  from Claude Code.
- **Ubuntu/Debian**: first right-click Clawdy and turn off *React to Claude
  Code*, then `sudo apt remove clawdy`. (If you skip the first step nothing
  breaks: the hook simply does nothing once Clawdy is gone.)
- **macOS**: right-click Clawdy, turn off *React to Claude Code* and *Open at
  login*, quit, and move the app to the Trash.
- **From source**: `python3 install.py --uninstall`.

## Documentation

- [How it works](docs/how-it-works.md): usage data, hooks, files it touches, updates
- [Building](docs/building.md): run from source, build the installers
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## Credits

Clawdy is a fan project inspired by Clawd, the Claude Code mascot, and by
[Clawdmeter](https://github.com/HermannBjorgvin/Clawdmeter) and
[Clawd on Desk](https://github.com/rullerzhou-afk/clawd-on-desk). All artwork
and animation is drawn in code; no files from those projects are used.

Not affiliated with or endorsed by Anthropic. Claude and Claude Code are
trademarks of Anthropic.

Released under the [MIT License](LICENSE).
