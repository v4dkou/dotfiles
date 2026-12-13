---
name: surface
description: Show a tmux session as a foot terminal window in the operator's sway (this machine, or the one they SSHed in from) and bring it to the front. Reuses its window if one is open, otherwise opens one next to the other agent windows without changing the layout. Use when the operator says "surface", "$surface", "show me that session", "bring it up" or "I don't see a window", or after you start a tmux session they asked to see.
---

# Surface a tmux session

Run this on the tmux host (the machine whose tmux has the session). The operator sees sessions as
foot windows in sway on the desktop they work from, which `~/.local/bin/operator-host` reports:
`local` (they sit at this machine) or `USER@ADDRESS` (the desktop they SSHed in from).
`OPERATOR_HOST` overrides it. The script runs `~/.local/bin/tmux-windows` on that desktop, which
must list this host in its `~/.config/dotfiles/tmux-hosts`.

```bash
S=~/.agents/skills/surface/surface.py
python3 $S NAME             # bring it to the front, opening a window if needed
python3 $S NAME --no-focus  # open it if needed, but leave the operator's focus alone
python3 $S NAME --check     # only report its window; changes nothing
python3 $S NAME --dry-run   # print the commands it would run on the desktop
```

`NAME` is the exact tmux session name (`tmux ls`): letters, digits, `-` and `_`. Pick it from the list.
If more than one session could be the right one, ask. If you were asked to start a new session,
create it in tmux first, then surface it:

```bash
tmux new-session -d -s NAME -c DIR -e COLORTERM=truecolor "COMMAND"
```

Don't append `; exec bash`: when the agent exits, the session should end, and with it its windows on
every desktop. A leftover shell would keep dead windows around.

`DIR` defaults to the directory named in `~/.config/dotfiles/agent-default-dir` on the tmux host, if that file exists; use
another only when the task is entirely about a different repo. Otherwise `DIR` is the project the work is about, so Claude and Codex load its `CLAUDE.md` / `AGENTS.md`. That
applies even when the work happens in a worktree or a sandbox. Never use a bare parent directory
that has no project instructions.

Codex may stop at an update prompt. Choose **Skip**, not "Update now": send `Down`, check that
Skip is selected, then send `Enter`.

Each window has the Wayland app-id `tmux.<tag>.<session>` (tag = last part of this host's IPv4
address) and runs `tmux-windows attach`, which reconnects by itself after a dropped connection. To
reopen every missing window on a desktop, run `tmux-windows open` there.

## Rules

- **Only take focus when the operator asks to see that session.** Otherwise use `--no-focus`.
- **Never change the operator's layout,** and never close, move or resize their windows.
- **Surfacing doesn't send anything to the session.** Never type into it unless you were asked to.
- **Report what the output says.** Say it's in front only if `visible` and `focused` are both true. A
  floating window could still cover part of it.
- **Don't open a second window** because the first run looked slow. Run `--check` first.

## Output and exit codes

It prints one JSON line: `tag`, `name`, `con_id`, `visible`, `focused`, `urgent`, `desktop`, and
`tmux_clients` (attached tmux clients; 0 after opening means the window isn't attached, so tell the
operator), or `error` and `detail`.

| Code | Meaning |
| --- | --- |
| 0 | Done. With `--check`, it has a window |
| 2 | Invalid name or arguments |
| 10 | The desktop can't be reached or didn't answer in time. Run `--check` before trying again |
| 11 | `tmux-windows` failed on the desktop (sway not running, this host not in its `tmux-hosts`); see `detail` |
| 12 | No tmux session with that exact name on this host |
| 13 | `--check` only: no window for that session |
| 15 | The window didn't appear or closed right away |
| 17 | The window exists but isn't in front |
