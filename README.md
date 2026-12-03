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

## Custom Sway controls

`Super` is the modifier used here. For the standard shortcuts, see
[Sway's default keybindings](https://github.com/swaywm/sway/blob/master/config.in#L59).

| Action | Control |
| --- | --- |
| Switch to the previous / next tab | Scroll up / down over the tab strip |
| Close a tab or window | Middle-click its tab or window border |
| Focus the first / last tab in the active tabbed or stacked group | `Super+Home` / `Super+End` |
| Move the current tab to the first / last position in its group | `Super+Shift+Home` / `Super+Shift+End` |
| Find and focus an open tmux session's Foot window | `Super+t` |
| Switch to the next / previous workspace | Hold the middle button away from tabs and borders, then flick left / right |
| Click by tapping | Tap the touchpad |
| Switch between US and Russian keyboard layouts | `Alt+Shift` or `Ctrl+Space` |
| Use an additional Super key | `Caps Lock` |
| Copy a screenshot of the current display / focused window / selected area | `Shift+Print` / `Shift+Alt+Print` / `Shift+Ctrl+Print` |
| Record the screen / a selected area to `~/Videos` | `Super+Shift+Print` / `Super+Shift+Alt+Print` |
| Stop recording | `Super+Shift+F9` |
| Pin / unpin a floating window across workspaces on its display | `Super+Shift+F10` |
| Pause cmus playback | `Super+F11` |
| Lock the screen | `Super+F12` |
| Raise / lower output volume by 5% | `Super` + keypad `+` / `-` |

The GIF uses real Vivaldi and Foot windows on an isolated **1368×800** display.
Its recording source is [record-demo.py](scripts/record-demo.py). The browser CSS
also has a separate [visual regression check](scripts/verify-vivaldi.sh).

## Workstation tools

`Super+t` opens a local rofi menu for the local tmux server. To use a remote
server, put its SSH destination in `~/.config/dotfiles/tmux-source` and give
each remote Foot window a fixed title matching its tmux session name. The
remote session order refreshes in the background.

Run `./setup.sh --tools-only` from a checkout to link these helpers on an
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

When tmux and Sway run on separate machines, put the Sway PC's SSH destination
in `~/.config/dotfiles/msga-desktop` on the tmux host. Both `msga-desktop` and
`tmux-source` respect `XDG_CONFIG_HOME`.
