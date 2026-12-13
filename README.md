# A quiet Fedora desktop

Minimalistic Sway, Vivaldi and Foot. No visual clutter: no visible panel,
workspace strip, system tray, or row of settings buttons. Just your windows.

![A 1368×800 desktop demo: quiet Vivaldi tabs, grayscale favicons revealing color on hover, browser-style Sway tabs and Foot terminals](docs/demo.gif)

## How it feels

- **Windows behave like browser tabs.** Scroll over the tab strip to switch
  tabs or middle-click a tab to close it.
- **Vivaldi stays out of the way.** One unstacked tab hides the whole browser
  header. More tabs bring it back. Favicons stay grayscale until you hover the
  tab strip, when their colors return.
- **Your browser preferences come along.** Mouse-wheel tab switching, tab layout,
  the dark theme, menu layout, hidden address/bookmark/panel bars, native window decorations
  and other portable UI choices are installed from [preferences.json](vivaldi/preferences.json).
  Browsing history, sessions, passwords and extensions stay on their own PC.
- **Foot matches the desktop.** A dark, plain terminal with minimal window
  borders. The first terminal starts `time.sh`, putting the time and free space
  in its title; another updater is never started while one is already running.

You keep track of your workspaces yourself. There is no always-visible workspace
map, network icon, volume widget, or Bluetooth menu. Open controls from a terminal
when you need them:

| Task | Command |
| --- | --- |
| Audio devices and volume | `pavucontrol` |
| Network and Wi-Fi | `nmcli` or `nmcli device wifi list` |
| Bluetooth | `bluetoothctl` |

## Install or update

**Tested only on Fedora Sway 42 and Fedora Sway Atomic 41.** The installer handles
packages, input-device access, Vivaldi installation and the preferences.
An existing Vivaldi installation is kept; otherwise Vivaldi is installed from Flathub.

```sh
curl -fsSL https://raw.githubusercontent.com/v4dkou/dotfiles/master/install.sh | bash
```

Run in a terminal as your normal desktop user and allow the package installation
when prompted. Close Vivaldi for its preferences to be applied. Then log out and
back in for the desktop environment and input permissions to take effect.
Rerun the same command for updates. Existing configurations are backed up.
The installer keeps a normal clone (an existing one in `~/dotfiles` or `~/.dotfiles`,
otherwise a new `~/.dotfiles`) and links the configs into it, so `git pull` in that
clone updates the desktop. A clone with local changes is left as it is.

To keep a machine's own copy of one config folder, list its name (for example `foot`)
in `~/.config/dotfiles/keep-local`. Per-machine Sway settings, such as outputs, go in
`~/.config/sway/config.d/local*.conf`, which git ignores.

## Custom Sway controls

`Super` is the modifier used here. For the standard shortcuts, see
[Sway's default keybindings](https://github.com/swaywm/sway/blob/master/config.in#L59).

| Action | Control |
| --- | --- |
| Switch to the previous / next tab | Scroll up / down over the tab strip |
| Close a tab or window | Middle-click its tab or window border |
| Focus the first / last tab in the active tabbed or stacked group | `Super+Home` / `Super+End` |
| Move the current tab to the first / last position in its group | `Super+Shift+Home` / `Super+Shift+End` |
| Find a tmux session on any host and bring its Foot window forward | `Super+t` |
| Show which host each tmux tab belongs to (`9 controller`) | Hold `Super+\`` |
| Switch workspace 1 on this monitor between the stack and grid layouts | `Super+Tab` |
| Switch to the next / previous workspace | Hold the middle button away from tabs and borders, then flick left / right |
| Click by tapping | Tap the touchpad |
| Switch between US and Russian keyboard layouts | `Alt+Shift` or `Ctrl+Space` |
| Use an additional Super key | `Caps Lock` |
| Copy a screenshot of the current display / focused window / selected area | `Shift+Print` / `Shift+Alt+Print` / `Shift+Ctrl+Print` |
| Start, pause or resume recording the screen with [screenrec](.local/bin/screenrec) / record a selected area to `~/Videos` | `Super+Shift+Print` / `Super+Shift+Alt+Print` |
| Stop and save the recording | `Super+Shift+F9` |
| Pin / unpin a floating window across workspaces on its display | `Super+Shift+F10` |
| Pause cmus playback | `Super+F11` |
| Lock the screen | `Super+F12` |
| Raise / lower output volume by 5% | `Super` + keypad `+` / `-` |

The GIF uses real Vivaldi and Foot windows on an isolated **1368×800** display.
Its recording source is [record-demo.py](scripts/record-demo.py). The browser CSS
also has a separate [visual regression check](scripts/verify-vivaldi.sh).

## Agent skills

Two skills for coding agents running in tmux live in [skills](skills):

- [surface](skills/surface/SKILL.md) shows a tmux session as a window on the
  desktop you work from (this machine or the one you SSHed in from) and can bring it forward.
- [vivaldi-pilot](skills/vivaldi-pilot/SKILL.md) drives your running Vivaldi on
  that desktop through its CDP and WebDriver endpoints, tunnelled over SSH when remote.

`setup.sh` links each one into `~/.claude/skills` (Claude Code) and
`~/.agents/skills` (Codex).

## Workstation tools

### tmux sessions as windows

Every tmux session gets its own Foot window, titled with the session name. The
sessions can come from this machine and from other machines. List their SSH
destinations in `~/.config/dotfiles/tmux-hosts`, one per line:

```
me@10.147.17.9
me@10.147.17.1
```

Each host is known by the last number of its address: `9`, `1`. Hold `Super+\``
to see it on the tabs. Sessions on this machine attach directly, the rest over
SSH, and a window reconnects by itself after a network drop. With no file, only
this machine's sessions are shown.

At login, `tmux-windows login` opens a window for every session and starts
KeePassXC and Obsidian if they are installed. It then lays out workspace 1 on the
agent monitor: the one named in `~/.config/dotfiles/agent-output` (connector,
Sway output description or serial), else the first one listed in
`~/.config/dotfiles/layout`, else the leftmost. That file gives each listed
monitor its preset, one line per monitor:

```
DP-2 stack
Dell Inc. DELL U2720Q 8LXMZ13 grid stack=4 browser=8
```

- `stack` (the default): the tmux windows stacked on the left half, Vivaldi and
  MSGA as tabs on the right.
- `grid`: a 2×4 grid of the six Claude, Codex or omp sessions with the latest tmux
  activity, a stack of all other windows, and Vivaldi with MSGA. The cells are
  numbered 1–4 on the top row and 5–8 below. By default the stack is in the top-left
  cell (`stack=1`) and the browser in the bottom-left one (`browser=5`). Set either
  at the end of the line.

`Super+Tab` switches between them. Each layout comes back the way you last left
it: rearrange the cells, move the stack or browser cell, split a group (say, two
Vivaldi windows one above the other), resize, or pick other tabs, and switching
away and back restores all of it, including the stack's order and each group's
selected tab. The grid's session cells still take the most recently active
sessions. The settings above only shape a layout until you change it yourself.
`tmux-windows watch`, which is always running, handles the key and records your
changes, so switching never waits for the disk. Its state is kept in
`$XDG_RUNTIME_DIR` and copied to `~/.local/state/tmux-windows`. Delete that copy
to go back to the defaults.
KeePassXC and Obsidian float above either layout as one tabbed group in the upper
left. `tmux-windows open`, `tmux-windows layout` and `tmux-windows --help` work at
any time.

When Claude Code or Codex needs you, its session's tab turns red on every desktop
that shows it. Focusing the tab on one desktop clears it everywhere. A desktop that
opens the session later still shows alerts nobody has seen. On the tmux host,
setup points Claude's Stop and Notification hooks and Codex's `notify` at
`tmux-alert hook`. That rings the tmux bell, and the tmux config passes the bell
on to the desktops. The tmux host needs SSH access to the desktops for this.

Every tmux host records its own running Claude, Codex and omp sessions every minute
with `agent-sessions watch`: Sway starts it on a desktop, and `agent-sessions.service`
runs it on a host without Sway (`./setup.sh --tools-only` installs it there). At the
first login after a reboot, the desktop restarts the sessions of every host in
`tmux-hosts` that rebooted since its last record, and opens their windows. A host that
reboots while the desktop stays up is restored within a minute or two. A host that
can't be reached is tried again every minute. `agent-sessions restore --dry-run`
shows, host by host, what would start; the log is
`~/.local/state/agent-sessions/restore.log`.

### Vivaldi with DevTools

`vivaldi-devtools.service` keeps the default Vivaldi profile running, from the
package or the Flatpak. DevTools listens only on `127.0.0.1:9222`.
`vivaldi-webdriver.service` runs ChromeDriver on port 9515 in a sandbox, and it
downloads the matching version after a Vivaldi update. Agents on this machine, or
over an SSH tunnel, use these ports to work with your signed-in browser.

### Optional services

`./setup.sh --enable wayvnc` or `--enable syncthing` adds a user service for this
machine, and each choice is remembered in `~/.config/dotfiles/features`.
WayVNC reads its own `~/.config/wayvnc/config` and an `env` file in the same
folder: `WAYVNC=` gives the binary, `WAYVNC_OUTPUT=` the output.

Run `./setup.sh --tools-only` from a checkout to link only the commands, on an
existing Sway desktop or tmux host.

### Agent inquiries

Use `~/.local/libexec/msga-controller-inquiry` on the tmux host as the handler
in MSGA or from another caller. It accepts plain text on stdin, opens a rofi
session picker, and checks that the selected tmux session has a single
available Claude or Codex pane. If the tmux host has the `surface` skill
installed, the inquiry also asks the agent to bring forward the relevant work
session.

```sh
printf '%s\n' 'Summarize the current changes.' | ~/.local/libexec/msga-controller-inquiry
```

The handler reports delivery or queue acceptance on stdout. Escape prints
`MSGA inquiry cancelled.` and exits successfully. `--roster` lists session
names as JSON. `--check` reports the foreground agent and composer state in
the `controller` session. Install `python3-websockets` on the tmux host to
queue inquiries for Codex sessions with a draft.

When tmux and Sway run on separate machines, the handler opens its menu on the
desktop that called it over SSH. To always use one desktop, put its SSH
destination in `~/.config/dotfiles/msga-desktop` on the tmux host.

MSGA starts at login where `~/.local/bin/msga` exists. Commands such as
`msga-slack` find the desktop you're working from with `operator-host`. It prints
`local`, or the `user@address` you SSHed in from, also inside tmux.
