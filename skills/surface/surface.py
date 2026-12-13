#!/usr/bin/env python3
"""surface NAME: show a tmux session of this host as a Foot window in the operator's Sway.

The operator's desktop is what ~/.local/bin/operator-host says: this machine, or the one they
SSHed in from. There `tmux-windows open` reuses the session's window or opens one as a tab next
to the other tmux windows. Never changes the layout, closes windows or types into anything.
"""
import argparse, json, os, re, shlex, subprocess, sys, time

sys.dont_write_bytecode = True
TOOL = ".local/bin/tmux-windows"  # relative to the home directory on the desktop


def operator_host():
    r = subprocess.run([os.path.expanduser("~/.local/bin/operator-host")], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "local"


def own_address():
    """This host's address as the desktop knows it: the server side of the operator's SSH."""
    conn = os.environ.get("SSH_CONNECTION", "")
    if os.environ.get("TMUX"):
        line = subprocess.run(["tmux", "show-environment", "SSH_CONNECTION"],
                              capture_output=True, text=True).stdout.strip()
        conn = line.partition("=")[2] if line.startswith("SSH_CONNECTION=") else conn
    parts = conn.split()
    return parts[2] if len(parts) == 4 else None


def on_desktop(desktop, args):
    if desktop == "local":
        return [os.path.join(os.path.expanduser("~"), TOOL), *args]
    return ["ssh", "-nT", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", desktop, shlex.join([TOOL, *args])]


def out(code, **kw):
    print(json.dumps(kw))
    return code


def main():
    ap = argparse.ArgumentParser(description="Show a tmux session in Sway on the operator's desktop.")
    ap.add_argument("name", help="exact tmux session name on this machine")
    ap.add_argument("--no-focus", action="store_true", help="open it if needed, but leave the focus alone")
    ap.add_argument("--check", action="store_true", help="only report its window; change nothing (exit 13 if none)")
    ap.add_argument("--dry-run", action="store_true", help="print the commands it would run on the desktop")
    a = ap.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.name):
        return out(2, error="invalid session name")
    if subprocess.run(["tmux", "has-session", "-t", "=" + a.name], capture_output=True).returncode:
        return out(12, error="no tmux session with that exact name", session=a.name)
    desktop = operator_host()
    addr = "local" if desktop == "local" else own_address()
    if addr is None:
        return out(10, error="can't tell this host's address from SSH_CONNECTION", desktop=desktop)
    status = on_desktop(desktop, ["status", "--host", addr, a.name])
    steps = [] if a.check else [on_desktop(desktop, ["open", "--host", addr] + ([] if a.no_focus else ["--focus"]) + [a.name])]
    if a.dry_run:
        return out(0, desktop=desktop, host=addr, commands=[shlex.join(c) for c in steps + [status]])
    try:
        for cmd in steps:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if r.returncode == 255 and desktop != "local":
                return out(10, error="ssh to the desktop failed", detail=r.stderr.strip()[-300:])
            if r.returncode:
                return out(11, error="tmux-windows open failed on the desktop", detail=r.stderr.strip()[-300:])
            if "opened" in r.stdout:
                time.sleep(1.5)  # a window that can't attach closes again right away
        r = subprocess.run(status, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return out(10, error="the desktop didn't answer in time; run --check before trying again")
    if r.returncode == 255 and desktop != "local":
        return out(10, error="ssh to the desktop failed", detail=r.stderr.strip()[-300:])
    if r.returncode not in (0, 13) or not r.stdout.strip():
        return out(11, error="tmux-windows status failed on the desktop", detail=r.stderr.strip()[-300:])
    res = json.loads(r.stdout.strip().splitlines()[-1])
    res["desktop"] = desktop
    res["tmux_clients"] = len(subprocess.run(["tmux", "list-clients", "-t", "=" + a.name, "-F", "x"],
                                             capture_output=True, text=True).stdout.split())
    if r.returncode == 13:
        if not a.check:
            res["error"] = "no window appeared, or it closed right away; run --check before trying again"
        return out(13 if a.check else 15, **res)
    if not a.check and not a.no_focus and not (res["visible"] and res["focused"]):
        return out(17, error="the window exists but isn't in front", **res)
    return out(0, **res)


if __name__ == "__main__":
    sys.exit(main())
