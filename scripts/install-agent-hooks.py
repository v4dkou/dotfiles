#!/usr/bin/env python3
"""Point Claude Code's Stop/Notification hooks and Codex's notify at `tmux-alert hook`.

Only touches agents that are set up on this machine (~/.claude, ~/.codex). Leaves every other
setting alone, replaces the older agent-attention-bell entries, and keeps a backup of a file it
changes. Codex's notify is only set when it is unset or already points at a bell script.
"""
import json
import os
from pathlib import Path
import re
import shutil
import time

HOME = Path.home()
HOOK = str(HOME / ".local/bin/tmux-alert") + " hook"
OLD = re.compile(r"(agent-attention-bell|tmux-alert hook)$")


def backup(path):
    dest = path.with_name(f"{path.name}.backup.{time.time_ns()}")
    shutil.copy2(path, dest)
    return dest


def replace(path, text):
    stage = path.with_name(path.name + ".dotfiles-new")
    stage.write_text(text)
    os.chmod(stage, path.stat().st_mode & 0o777)
    stage.replace(path)


def claude():
    path = HOME / ".claude/settings.json"
    if not path.parent.is_dir():
        return
    data = json.loads(path.read_text()) if path.exists() else {}
    hooks = data.setdefault("hooks", {})
    changed = False
    for event in ("Stop", "Notification"):
        groups = hooks.setdefault(event, [])
        for group in groups:
            kept = [h for h in group.get("hooks", []) if not OLD.search(h.get("command", "")) or h.get("command") == HOOK]
            if kept != group.get("hooks", []):
                group["hooks"], changed = kept, True
        groups[:] = [g for g in groups if g.get("hooks")]
        if not any(h.get("command") == HOOK for g in groups for h in g.get("hooks", [])):
            groups.append({"hooks": [{"type": "command", "command": HOOK, "timeout": 5}]})
            changed = True
    if changed:
        if path.exists():
            print(f"Backed up {path} to {backup(path)}")
        else:
            path.write_text("{}")
        replace(path, json.dumps(data, indent=2) + "\n")
        print("Claude Code hooks ring tmux-alert")


def codex():
    path = HOME / ".codex/config.toml"
    if not path.parent.is_dir():
        return
    text = path.read_text() if path.exists() else ""
    want = f'notify = ["{HOME}/.local/bin/tmux-alert", "hook"]'
    line = re.search(r"(?m)^notify\s*=.*$", text)
    if line and line[0] == want:
        return
    if line and not re.search(r"agent-attention-bell|tmux-alert", line[0]):
        print(f"Codex already notifies something else; left it: {line[0]}")
        return
    if path.exists():
        print(f"Backed up {path} to {backup(path)}")
    # notify is a top-level key: it must come before the first [table].
    text = text.replace(line[0], want) if line else want + "\n" + text
    if not path.exists():
        path.write_text("")
    replace(path, text)
    print("Codex notify rings tmux-alert")


if __name__ == "__main__":
    claude()
    codex()
