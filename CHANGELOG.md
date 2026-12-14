# Changelog

All notable changes to Clawdy are listed here. Versions follow
[Semantic Versioning](https://semver.org/).

## 1.4.11

- **Two screens: Clawdy stays on its own.** Fixes for every system:
  - A pet left on the second monitor came back on the primary at every start;
    it now returns to its spot on the monitor where you left it.
  - With monitors stacked one above the other, the pet could take the other
    one's floor (it only looked at the horizontal position).
  - On Windows, a monitor left of or above the primary has negative
    coordinates; the pet looked for its floor on the wrong screen.
  - Dragged to the other monitor, the pet walked back to the old one's range
    for up to 30 seconds.
  - The sleigh and the freighter flew off the edge and showed up on the next
    screen; they now fade out at the edge of their own monitor and fade back
    in from the other side. Flying costumes don't loop into the next screen
    or up into one above.
  - macOS: desktop walks stand on the Dock of the monitor they're on, not a
    fixed 70 px above the bottom.
  - Settings and the skin creator opened on the other screen when Clawdy sat
    at the left edge of the second one.
  - A pet couldn't be dragged up onto a monitor above; dropped on another
    monitor, it took the old one's floor for a moment.
  - The spot where you drop the card is saved exactly (it lost the last bit
    of the drag).
  - The spider's hop to the ceiling peeked into a screen above.
  - A new automatic test (packaging/ci/monitors_test.py) checks all of this
    on Windows, macOS and Linux on every change.
- **Switching the computer on: numbers, not "loading"**
  - When the usage server says "too many requests" (it does, often right
    after boot), Clawdy shows the numbers Claude Code itself shows in its
    status line, as soon as it draws them, instead of empty rings for 5
    minutes or more. Also while offline or until the session is renewed.
  - Started again while still rate limited, with nothing saved yet, it
    pulsed "loading" for up to 5 minutes. Now it comes out with the note.
  - A new automatic test (packaging/ci/startup_test.py) starts the real app
    the way a boot goes (no network yet, session expired overnight, rate
    limited…) on Windows, macOS and Linux.
- **Your share card wears your skin.** *Share my usage* drew the old blocky
  Clawdy in plain orange; it now draws the Clawdy you see on screen, with its
  outline and tones, and whatever costume or skin you have on (HD ones in HD).
- **Generic costume names.** The costumes and collections that nod to films and
  comics now have generic names (Superheroes, Space saga, Wizard school; Giant,
  Spider, old master, dark knight, robot, bounty hunter, co-pilot, wizard,
  bookworm, headmaster, potions master, dark lord…), and the quotes they said
  are gone. Your saved costume keeps working.
- **Smoother throws.** The pet's window follows the position Clawdy asks for, not
  the one the window manager confirms a frame or two later (frames repeated, then
  jumped double), and each frame is shown as soon as it's made instead of on a
  separate timer that skipped one every so often.
- **Every desktop ride ships on Linux.** The .deb now carries all the ride frames
  (the co-pilot's freighter was missing, so he walked instead of flying).
- **A costume part that can't be read is written to clawdy.log** instead of being
  skipped silently.

## 1.4.10

- **The pet stays where you put it.** It used to stroll along the whole bottom
  edge and end up on the other side of the screen. Now it only wanders a short
  way around the spot where you left it (or where it landed after a throw, or
  the corner you picked) and walks back to that spot when it stops.
- **A real laser sword duel.** The crew's duel is a 12-second choreography: they
  run in and trade a flurry of six blows high and low with parries, lock blades
  and circle round until they swap sides, one throws the other back with a
  push of the mind, then hurls its sword spinning like a boomerang while the
  other ducks under it, the other leaps right over its head (sides swap back),
  a low sweep is jumped, they pirouette past each other, run in for one huge
  clash that knocks them both back, and step back to salute. Every clash flashes where the
  blades actually cross (a bright core, a star and a ring) with a spray of
  sparks and a little shake, and fast swings leave a thin arc of light.
- **New space and wizard costumes, each with its own move.** An old master joins the
  collection (green sword; lifts stones with the mind, then a flip). The dark knight breathes
  and draws his red blade, the robot projects a flickering hologram, the bounty hunter
  hops on his jetpack ("On my way!"), the co-pilot flies off across the
  top of the screen in his freighter, and the wizard chases a golden winged ball until he
  catches it. The headmaster has a new robe of stars, a gold-banded hat and half-moon
  spectacles; the potions master black hair, a frock coat and cape, and a bubbling cauldron;
  the dark lord a pale, noseless face, tattered robes and a green skull in the sky.
- **More detail.** The dark knight's helmet now frames his face with flared
  sides, angular lenses, cheekbones and tusks; the trooper has a dome, ear
  caps and a frown; the bounty hunter a rangefinder, a metal shine, pauldrons
  and a longer cape; the co-pilot a shaggy coat, a pale muzzle, nose and a bandolier
  with silver boxes; the old master wrinkles, a heavy brow, longer ears and a robe with a
  pale tunic and rope belt; the young wizards a house crest, and the bookworm
  her big bushy hair and a stack of books.
- **No more gaps while spinning, smoother on slow machines.** Turned pixels overlap
  a hair so no empty pixels show between them, and a machine that can't draw 60
  frames a second gets a steady 30 instead of stutters.
- **System monitors show Clawdy's own memory.** On Linux, Clawdy started from a
  terminal (the installer, or relaunched after an update) shared that
  terminal's group, so tools like GNOME Resources showed everything in it
  (e.g. a Claude Code session) as "Clawdy", around 800 MB. It now starts in its
  own app scope: tens of MB.
- **Throws at full speed on slower machines.** The flight is computed from the
  real time elapsed, in small steps, so a machine that draws fewer frames still
  sees the pet fly as far and as fast instead of in slow motion; and it draws
  at 60 fps while flying.

## 1.4.9

- **Fix: the pet stands flush on the bottom edge.** Its window is placed from
  where the feet are actually drawn, scaled with the chosen size, against the
  bottom of each monitor: above the taskbar on Windows and the Dock on macOS,
  on the screen's own edge on Linux (GNOME reserves the whole bottom strip for
  a dock that only covers the middle), so there's no gap under it at any size; it can't be dragged below
  the floor or off the monitor's sides either.
- **Fix: the corner buttons.** They move Clawdy to that corner of the monitor
  it is on now (not of the whole desktop) and the spot is kept; in pet mode the
  top corners perch it on the top edge. The chosen corner stays highlighted.
- **Fix: the pet vanished on some two-monitor Linux setups.** Monitors were
  only found with `xrandr` (and the top bar with `xprop`); where those tools
  aren't installed, Clawdy took the whole desktop as one screen and the pet's
  floor could fall where no monitor shows it. Monitors and each one's usable
  area now come from GTK when the tools are missing, and the .deb declares
  what it needs (python3-gi, GTK 3) and recommends the X utilities.
- **Space saga and Wizard school collections.** Twelve new HD costumes, each with
  its own trick and desktop walk. Space saga: Knight (tunic, swings a blue
  laser sword), Dark knight (black helmet and mask with the chest box, a red sword, a
  cape), Trooper (white armour, fires "pew" and misses, marches stiffly), Robot
  (blue and white dome, rocks and beeps, rolls along the floor), Hunter (T-visor
  helmet, a hop on the jetpack, flies off on it) and Co-pilot (fur and
  bandolier, roars). Wizard school: Wizard (messy hair, round glasses, scar,
  scarf, sparks from the wand), Bookworm (bushy hair, levitates a feather),
  Ginger (orange hair, freckles, a knitted jumper, panics at a spider), Headmaster
  (starry hat, long beard, a phoenix of sparks), Potions (curtains of black
  hair, buttoned coat and cape, stirs the cauldron) and Dark lord (pale, red
  eyes, a green spell in black smoke). The young wizards leave on a broom,
  the others float off in their own aura. Each collection has its own section
  and icon in the creator.
- **Laser sword duels.** With a space knight or dark knight costume, when several sessions work
  at once two of the little crew Clawdys fence over the big one's head, one
  blue blade and one red, sparks flying when they clash.
- **Each hero goes out its own way.** On desktop walks Iron flies off on blue
  jets, Thunder is pulled through the air in a trail of sparks, Doom
  levitates in a green aura, Giant crosses the bottom of the screen in huge
  leaps, Captain jogs along it leaning forward, and Spider hangs and swings
  from the top of the screen on a white web instead of a rope.
- **Throw your pet.** In pet mode, put Clawdy down anywhere and it stays there
  (it remembers the spot); fling it and it flies with gravity, bounces off the
  edges of the screen and the floor, losing a little energy each time with a
  puff of dust, gets dizzy and rolls to a stop. A click catches it in the air,
  on the spot ("caught!").
- **HD parts and skins.** A part or skin can be a 64×64 PNG: same layout as the
  32×32 ones at twice the detail (thin lines, curves, bevels), drawn with
  half-size pixels and still moving with the limbs. 32×32 parts keep working
  as they are. Spider is the first HD costume: round lens eyes with a fine rim
  and a glint, a one-pixel web radiating from the nose, a bevelled suit.
- **Presets by collection.** The creator's Presets tab groups them: Classics,
  Halloween, Christmas and Superheroes, each with its own little
  pixel icon (ours, not anyone's logo), and Auto explained in a line.
- **Six superheroes.** Presets Iron (red and gold suit,
  glowing eye slits, a glowing chest core), Captain (winged helmet, star suit, striped
  boots), Thunder (winged helm, chest plates, a red cape behind), Giant (green,
  heavy brows, torn purple shorts), Spider (mask with big white eyes and
  a web, blue legs) and Doom (green hood, steel mask with the eyes showing
  through, green cape). Each has its trick: Iron lifts off on blue jets
  and hovers about; Captain throws the shield, it arcs away and comes back to
  the hand; Thunder raises the hammer and lightning answers; Giant leaps and
  slams the ground (dust, shake); Spider swings on a web; Doom fires twin green
  blasts with a "DOOM!". And their specials: the core charging, shield up,
  hammer spinning, a flex and a roar, a web shot ("thwip"), the cape flaring.
  hammer spinning, a flex and a roar, a web shot ("thwip"), the cape flaring.
- **A finer Clawdy.** The body is drawn at the costumes' resolution now (twice
  the detail): a dark outline, a highlight along the top, shade along the
  bottom, rounded corners, outlined arms and legs, and a glint in each eye.
  Same size on screen; every costume lands on it pixel for pixel. A contact
  shadow sits under it (translucent on the desktop in pet mode) and lifts when
  it jumps.
- **Walks along the bottom of the screen, in profile.** Desktop walks now mostly
  rappel down to the bottom edge, turn sideways and stroll along it (one eye on
  the leading edge, a front and a back leg stepping, the near arm swinging, a
  bob on every step), turn to face you to look around and wave, and stroll
  back; the ceiling swing comes up now and then. The profile is the same
  half-pixel body and costume, seen from the side.
- **The same body on desktop walks.** Walks, hangs, climbs and hops are drawn
  from the same half-pixel sprite as the widget, with outlined limbs and eye
  glints, and costumes paint it cell by cell there too.
- **Motion with weight.** Landings are a damped spring instead of a frozen
  squash, Clawdy leans into the direction it walks with a bounce in the body,
  whatever sits on its head lags behind sudden moves and catches up, blinks
  vary (sometimes a double one), and it draws at 60 fps while moving.
- **A finer sleigh.** Santa's and the reindeer's sleigh flight is rendered at
  twice the detail with 12 frames: the reindeer gallop with their hooves
  lifting, heads nodding and tails flicking, bells bounce on the harness,
  Rudolph's nose glows, the sleigh rocks, the hat's pompom sways and the gifts
  ride behind. The flight itself accelerates off the porthole with a little
  overshoot, swoops across the top of the screen, comes round from the other
  side and glides in with a flare before landing, trailing magic dust that
  drifts down.

## 1.4.7

- **Your sessions' context, model and cost.** Clawdy registers a Claude Code
  status line next to its hooks (only if you don't have one): after every turn
  it learns the session's model, how full its context window is and what it
  has cost, and shows a short line in Claude Code's bar (`Clawdy · Opus 5.5 ·
  ctx 16% · 5h 32% · 7d 37%`). The chats tree shows "ctx 16%" per open
  session, and when one passes 85% Clawdy sweats and warns you that it will
  compact soon. **Disconnect** removes it.
- **What a session is waiting for.** "Permission: Bash git push…" or "asks you
  something" instead of a bare "needs your permission".
- **Smoother desktop walks.** Walking along the floor is a four-frame cycle now
  (contact, pass with a bob and the arms swinging, contact, pass with the other
  pair) instead of two feet alternating; hops have a crouch, the air and a
  landing squash. Frankenstein's stomp and the pumpkin's bounces use them too.
- **A shorter, tidier skin creator.** Presets, head, face, body and your own
  skins are tabs now, so the window fits on any screen (it used to grow past
  the bottom edge as parts were added). The hovered or worn part's name shows
  next to the group's title.
- **Costumes are worn, not laid on top.** A body part (or a whole skin) now paints
  Clawdy's body, arms and legs cell by cell, so a raised arm keeps its sleeve
  and a step moves the sock: no second body peeking out underneath. Only what
  sticks out of the body (a cape, the tree's branches, a hat brim) is drawn over
  it. The same on desktop walks.
- **Every Christmas outfit moves its own way.** Walks: the reindeer trots on two
  beats with its antlers swaying, the elf skips on tiptoe with the bell on its
  hat ringing, the snowman slides and rocks without a step and leaves snow, the
  gingerbread waddles stiff as a cookie and drops crumbs on the turns, the tree
  hops along in one piece with its baubles jiggling, Santa strolls with a belly
  bounce. Tricks: the reindeer prances with jingle bells and a glowing nose, the
  elf wraps a present in a whirl of ribbon and holds it up, the snowman melts
  into a puddle (eyes and all) and pops back in a flurry, the gingerbread runs
  "as fast as it can", the tree puts on a light show. Specials: Rudolph lights
  the way, the elf's jingle hop, the snowman shivers, the gingerbread crumbles
  and shrugs, the tree shakes its baubles loose. They all breathe little clouds
  in the cold. On desktop walks the tree hops along the bottom of the screen,
  the snowman slides and the gingerbread runs.

## 1.4.5

- **Fix: Clawdy stayed a dark, empty card after install.** When the first
  usage request could not succeed right away (session expired overnight, no
  network yet, an API error), the mascot never came out: only the loading dots.
  It now appears regardless, with the last numbers or empty rings and a note,
  and keeps retrying. Any error while drawing a frame is now written to
  `clawdy.log` in Clawdy's cache folder and shown as a note instead of
  freezing the window.
- **Pet mode uses a fraction of the CPU** (about 38% of a core down to 8% with a
  costume on): the GTK pet window gets its drawing commands directly instead of
  Clawdy building and reading back hundreds of invisible Tk items per frame;
  identical frames aren't repainted; idle frame rate 24.
- **Popups stay on their monitor.** The menu and the skin creator open inside
  the monitor they belong to (upwards from the bottom edge), and the menu closes
  again when you click away on Wayland.
- **Christmas wardrobe.** New hand-drawn parts (elf hat, antlers, top hat, red
  nose, carrot, snow coat, gingerbread, tree, sweater) and presets Elf,
  Reindeer, Snowman, Gingerbread and Tree; in **Auto** Clawdy wears a different
  one each day of the season, with snow. Santa and the reindeer take a sleigh
  (rendered in 3D, pixel style) across the top of the screen on their walks.
  Parts can be animated (`name_f2.png`, `name_f3.png`…).

## 1.4.4

- **Back to the chat you already have open.** In the chats tree, sessions whose
  Claude Code is still running are listed under *Open now*, and clicking one
  brings its terminal to the front instead of starting a second copy: the very
  tab in tmux, kitty, WezTerm, Terminal.app and iTerm2; the window on Windows
  and X11. On GNOME Wayland apps may not raise each other's windows, so the
  first click installs a tiny GNOME Shell extension of Clawdy's ("Clawdy
  Focus", removed again by **Disconnect**) that does it from inside the shell;
  until GNOME loads it you get its "is ready" notice instead. The tab gets
  marked with a bell.
  The hook now records Claude Code's own pid (its shell exits at once), its
  tty and the terminal's markers, so open sessions are detected reliably.
- **The panel stays on screen.** It picks the side to slide out on from the
  monitor Clawdy is on (not the whole desktop), flips sides when it wouldn't
  fit, and keeps itself inside that monitor even when Clawdy hangs off an edge.
  It also folds away while you carry Clawdy around.
- **Clawdy survives plugging screens in and out.** When a monitor is added,
  removed or moved, Clawdy notices within a few seconds and, if it was left in
  a spot no screen covers any more, steps back onto the nearest one (pets to
  that screen's floor). Its home corner is now a corner of the primary monitor,
  not of the whole desktop.
- **A crew for parallel sessions.** When several Claude Code or Codex sessions
  work at the same time, each extra one gets a mini Clawdy beside the big one
  (dressed the same), acting out its own state: tapping away, hopping on
  commands, "…" while thinking. They pop in with a puff of smoke and sparks,
  and leave with confetti when their session finishes. Two fit in the rings,
  four in pet mode; more show as "+N".
- **Pet mode.** **Settings… → Pet mode**: no card, no rings; Clawdy stands on
  the bottom edge of the screen (above the taskbar or Dock), wanders left and
  right while it walks, keeps acting out what Claude or Codex is doing, and
  the usage panel slides out when you hover it. Click it for the chats tree as
  usual; drag it along the edge. The usual settings apply: **Size**, **Corner**
  (left or right end of the edge), **Pin in place** (stays put) and **Walks**
  (roams or not).
- **Livelier animations.** The witch's flight is a figure-eight swoop: she
  leans into the turns, dives, her hat trails in the wind and the broom leaves
  a trail of sparkles and speed lines, inside the rings and on desktop walks.
  The ghost's sheet ripples while it floats. Parts can now wobble on their own
  (hats, capes, sheets), which later animations will use.
- **Clawdy as a Codex Pet.** `codex-pet/` holds Clawdy (and each costume) in
  the Codex Pets format. Every row is eight designed keyframes: a run that
  leans into the stride with dust and speed lines, a wave with hearts, a jump
  with crouch, stretch, stars at the top and a squash on landing, a failure
  with X eyes and smoke, waiting with a sweat drop, working with code flying
  off the laptop and a review with the magnifying glass. The effects are small
  pixel-art sprites (`assets/parts/fx`) drawn on the same 32×32 grid as the
  costume parts, so they can be edited in Pixelorama too. **Settings… →
  Install as a Codex pet** copies it into `~/.codex/pets`; then `/pet` in Codex.
- **Antigravity (Gemini) support.** Google's Antigravity CLI, the successor of
  Gemini CLI, is a third source: Clawdy installs its hooks alongside Claude
  Code's, reacts to its tools and model calls, counts its sessions in the crew,
  notifies "Gemini finished", lists and resumes its conversations and opens
  `agy` from **+**. Quota: agy hands its state, quota included, to a status
  line command after every turn; Clawdy registers one (it shows model, 5h/7d
  quota and context in agy's bar) and keeps the numbers: Gemini and Claude/GPT
  pools, 5-hour and weekly windows. The desktop app's language server is read
  directly when it runs. Pick the source in **Usage from** or on first run.
- **Codex support.** Clawdy now works with OpenAI's Codex CLI: it reads your
  ChatGPT plan's 5-hour and weekly limits and what Codex is doing from the
  session files Codex writes (`~/.codex/sessions`), with no setup, network or
  key. Animations, pace, alerts and "Codex finished" notifications all work.
  It's chosen automatically when Claude Code isn't installed, or pick it in
  **Settings… → Usage from** (Auto · Claude · Codex).
  With Codex as the source, **+** opens a new Codex chat (the Codex app where
  there is one, else the CLI in a terminal) and clicking Clawdy lists your
  Codex threads: open ones with what they're doing, recent ones to resume, and
  new chats in recent projects.
- **Redrawn costumes.** The witch, Santa, Frankenstein and vampire costumes are
  now pixel art drawn at twice Clawdy's resolution, with outlines, shading and
  highlights (the vampire's cape has a high collar and a crimson lining).
- **Draw your own skin.** Every part is a 32×32 PNG. **Draw my own…** in the
  creator exports a body reference and your current look; draw over them in any
  pixel art editor (Pixelorama is free) and import the result.

## 1.4.3

- **New costume: Frankenstein.** Flat-top hair, stitches and neck bolts; it
  stomps stiffly with its arms out, and its special move is a jolt of
  lightning through the bolts.
- **Desktop walks in costume.** The vampire flies off as a bat, the ghost floats
  (half see-through) and says boo, the witch rides her broom, the pumpkin
  bounces, Frankenstein climbs down to the bottom of the screen and stomps, and
  Santa keeps his hat on.
- **Pace.** The panel shows, for each limit, whether it lasts until it resets
  (*enough until reset*) or when it will fill at your pace of the last hour
  (*full in 1h 20m*). If one would fill within 45 minutes, before resetting, you
  get a notification.
- **Renewed.** When a limit you had used past 50 % resets, you get a
  notification and Clawdy dances: you can carry on.
- **The chats tree shows what each open session is doing**: what Claude is up
  to and for how long, *needs your permission* (in orange, at the top), or
  *finished 5m ago*.
- **Pick Clawdy up.** Drag it and it dangles from the mouse: it stretches with
  joy going up ("Wheee!"), squashes and sweats going down, and swings behind the
  movement. Shake it (or throw it) and it gets dizzy, with X eyes and stars
  circling its head; put it down gently and it bounces.
- **Pin button** in the top-left corner (just the icon): click it and Clawdy
  stays in place, dragging no longer moves it; click again to free it. Also in
  Settings as **Pin in place**.
- **Share my usage** now opens the image in your viewer instead of a post on X.
- Menus close half a second after the mouse leaves them, and when you click Clawdy.

## 1.4.2

- Menus close by themselves: if the mouse never reaches one (for example
  Settings opened from the tray), it closes after a few seconds, and clicking
  anywhere else closes it right away.

## 1.4.1

- **"Claude finished" / "Claude needs you" notifications.** When a Claude Code
  task that took 5 minutes or more finishes (choose 30 s, 1, 2 or 5 min in the
  menu), or Claude stops halfway to ask
  your permission, you get a notification with the project name, an 8-bit
  sound and a line under Clawdy (**Done!** / **Needs you!**). Turn it off with
  **Notify when Claude is done**.
- **Share my usage.** A new menu item (also in the tray) saves a pixel-art card
  with Clawdy and your limits to your Pictures folder and opens it.
- The tray / menu bar icon shows the version and has **Settings…**, which opens
  Clawdy's own menu window with every option.
- **Install with one command:** `irm …/get.ps1 | iex` on Windows,
  `curl -fsSL …/get.sh | sh` on macOS and Linux, plus a
  [Scoop bucket](https://github.com/SebastianYauri/scoop-bucket) and a
  [Homebrew tap](https://github.com/SebastianYauri/homebrew-tap). Copies
  installed with Scoop leave updates to `scoop update clawdy`.

## 1.4.0

- Alerts near your limits: when any limit crosses 80 % or 95 %, Clawdy raises
  the alarm and you get a system notification, once per reset window. Turn it
  off from the right-click menu.
- 8-bit alert sound (bip-bip-biiip) with the alerts; mute it with **Sounds**
  in the menu.
- During an alert the bottom line reads, for example, **5h at 82%!** in red.

## 1.3.1

- Windows build goes back to PyInstaller's stock bootloader. The self-compiled
  one in 1.3.0 made Microsoft Defender's machine-learning engine flag the
  installer as a false positive, so 1.3.0 was pulled back to a pre-release.
- New releases are published as pre-releases first and promoted after a
  VirusTotal check.

## 1.3.0

- Works without Claude Code: with only the Claude desktop app, Clawdy keeps its
  animations, chat button and walks, with empty rings and a **Click to see your
  usage** prompt. One click (and one confirmation) installs Claude Code in the
  background and opens the browser: just click Authorize, no terminal or
  commands. When Claude Code is installed but signed out, the click just signs in.
- The welcome screen offers to connect your usage right away when Claude Code
  isn't set up, so the only step left is clicking Authorize in the browser.
- Installing from source on Linux now adds Clawdy to the applications menu, so
  you can find and reopen it after quitting.
- New app icon: a crisp, pixel-perfect Clawdy at every size.
- Click Clawdy for your Claude Code chats: bring an open one to the front,
  resume a recent one in a terminal, or start a new chat in a recent project.

## 1.2.0

- Desktop walks: while you're using Claude Code or the Claude app, now and
  then Clawdy goes for a walk on the taskbar (Windows) or hangs from the top of
  the screen (Linux, macOS) and climbs back home on a rope. Toggle it from the
  right-click menu; `clawdy --walk` sends it out right away.

## 1.1.0

- More animations while you code: each Claude Code state now rotates through
  several of them. Thinking lights an *aha!* bulb or paces around, writing takes
  coffee breaks or goes turbo with the keyboard on fire, commands show a
  scrolling terminal, reading uses a magnifying glass, and finishing a task
  brings a victory dance or fireworks.
- Clawdy takes a nap after 15 minutes without Claude Code activity.
- Usage is up to date right after you turn on your computer: Clawdy no longer
  spends a request on an expired session (it waits for Claude Code to renew it
  and refreshes the moment it does), retries within seconds when the network
  isn't up yet, and refreshes as soon as the computer wakes from sleep.
- Limits that already reset show 0 % instead of yesterday's numbers.
- Tray icon (menu bar on macOS) to show or hide Clawdy, open a new chat,
  refresh, change settings and quit. Hidden, Clawdy keeps running in the
  background.
- New intro: until fresh usage arrives the widget stays empty with a quiet
  loading pulse. Then Clawdy walks in carrying a beach ball, throws it on the
  floor and the rings fill up from 0 as the numbers count up.

## 1.0.0

First public release.

- Compact widget with three antialiased usage rings around an animated Clawdy.
- Side panel that slides out on hover with every limit and its reset time.
- **+** button that opens a new chat in the Claude app, or on claude.ai.
- Live reactions to Claude Code through hooks: thinking, writing, commands,
  reading, subagents, compacting, waiting for you, errors and done.
- Costumes with their own animations and props: witch, pumpkin, ghost, vampire
  and Santa, plus *Auto* by date.
- Custom dark right-click menu: size, costume, pinned panel, hooks, start at login.
- Welcome screen that asks before changing anything.
- Installers for Windows, Ubuntu/Debian and macOS, with automatic updates.
- English and Spanish interface, following the system language.
