"""Shared pieces for tmux sessions shown as Foot windows on one or more Sway desktops.

A desktop lists the tmux hosts it shows in ~/.config/dotfiles/tmux-hosts, one SSH destination
per line (me@10.147.17.9). Each host is tagged by the last part of its IPv4 address, so a window
for session "controller" on 10.147.17.9 has the Wayland app-id tmux.9.controller. Its title stays
the bare session name. A host that is this machine is attached locally, without SSH.
"""

import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "dotfiles"
HOSTS_FILE = CONFIG_DIR / "tmux-hosts"
LEGACY_SOURCE = CONFIG_DIR / "tmux-source"
NAME = re.compile(r"^[A-Za-z0-9_-]+$")
APP_ID = re.compile(r"^tmux\.(\d+)\.([A-Za-z0-9_-]+)$")
LOCAL = "local"


def local_addresses():
    out = subprocess.run(["ip", "-4", "-o", "addr"], capture_output=True, text=True, timeout=3).stdout
    return {line.split()[3].split("/")[0] for line in out.splitlines() if len(line.split()) > 3}


def own_address():
    """This machine's ZeroTier address, or its first non-loopback IPv4 address."""
    out = subprocess.run(["ip", "-4", "-o", "addr"], capture_output=True, text=True, timeout=3).stdout
    rows = [(line.split()[1], line.split()[3].split("/")[0]) for line in out.splitlines() if len(line.split()) > 3]
    for prefer in (lambda dev: dev.startswith("zt"), lambda dev: dev != "lo"):
        for dev, addr in rows:
            if prefer(dev):
                return addr
    return "127.0.0.1"


def address_of(dest):
    host = dest.rsplit("@", 1)[-1]
    try:
        ipaddress.IPv4Address(host)
        return host
    except ValueError:
        return socket.gethostbyname(host)


def tag_of(address):
    return address.rsplit(".", 1)[-1]


class Host:
    def __init__(self, dest, address, local):
        self.dest = dest            # SSH destination as written in the config
        self.address = address
        self.tag = tag_of(address)
        self.local = local

    def command(self, argv, tty=False):
        """argv to run a command on this host: directly when local, over SSH otherwise."""
        # "~/x" runs from the home directory either way; over SSH it is passed as the relative path "x".
        if self.local:
            return [os.path.expanduser(a) if a.startswith("~/") else a for a in argv]
        import shlex
        argv = [a[2:] if a.startswith("~/") else a for a in argv]
        opts = ["-t"] if tty else ["-nT"]
        return ["ssh", *opts, "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "--", self.dest, shlex.join(argv)]

    def run(self, argv, timeout=15):
        return subprocess.run(self.command(argv), capture_output=True, text=True, timeout=timeout)

    def sessions(self):
        """Session names on this host, oldest first; [] when its tmux server isn't running."""
        r = self.run(["tmux", "list-sessions", "-F", "#{session_created}\t#{session_name}"])
        if r.returncode:
            if r.returncode == 1 and ("no server" in r.stderr or "error connecting" in r.stderr):
                return []
            raise OSError(f"can't list tmux sessions on {self.dest}: {r.stderr.strip() or r.returncode}")
        rows = sorted(line.split("\t", 1) for line in r.stdout.splitlines() if "\t" in line)
        return [name for _, name in rows if NAME.match(name)]

    def __repr__(self):
        return f"Host({self.tag} {self.dest}{' local' if self.local else ''})"


def configured_hosts():
    """The hosts this desktop shows. Without a config file: tmux-source if present, else this machine."""
    lines = []
    for path in (HOSTS_FILE, LEGACY_SOURCE):
        try:
            lines = [l.split("#", 1)[0].strip() for l in path.read_text().splitlines()]
            lines = [l for l in lines if l]
            break
        except FileNotFoundError:
            continue
    mine = local_addresses()
    hosts, seen = [], set()
    for dest in lines:
        if dest.startswith("-") or any(c.isspace() for c in dest):
            raise ValueError(f"Bad SSH destination in {HOSTS_FILE}: {dest!r}")
        address = address_of(dest)
        host = Host(dest, address, address in mine)
        if host.tag in seen:
            raise ValueError(f"Two hosts in {HOSTS_FILE} end in .{host.tag}")
        seen.add(host.tag)
        hosts.append(host)
    if not hosts:
        hosts = [Host(LOCAL, own_address(), True)]
    return hosts


def host_by_tag(tag, hosts=None):
    """A configured host, or this machine when the tag is its own even if it isn't listed."""
    host = next((h for h in hosts or configured_hosts() if h.tag == tag), None)
    if host is None and tag == tag_of(own_address()):
        host = Host(LOCAL, own_address(), True)
    return host


def app_id(host, name):
    return f"tmux.{host.tag}.{name}"


# ------------------------------------------------------------------ sway
def find_sway_socket():
    """Use the running Sway's socket, also from SSH or a stale environment."""
    uid = os.getuid()
    pid = subprocess.run(["pgrep", "-xo", "-U", str(uid), "sway"], capture_output=True, text=True).stdout.strip()
    sock = f"/run/user/{uid}/sway-ipc.{uid}.{pid}.sock" if pid else ""
    if sock and os.path.exists(sock):
        os.environ["SWAYSOCK"] = sock
        return True
    return bool(os.environ.get("SWAYSOCK"))


IPC_TYPES = {"command": 0, "get_workspaces": 1, "get_outputs": 3, "get_tree": 4}


def ipc(kind, payload=""):
    """One request over Sway's socket: much faster than starting swaymsg for each command."""
    import socket as sock
    import struct
    with sock.socket(sock.AF_UNIX, sock.SOCK_STREAM) as s:
        s.settimeout(10)
        s.connect(os.environ["SWAYSOCK"])
        data = payload.encode()
        s.sendall(b"i3-ipc" + struct.pack("=II", len(data), IPC_TYPES[kind]) + data)
        head = b""
        while len(head) < 14:
            chunk = s.recv(14 - len(head))
            if not chunk:
                raise OSError("Sway closed the IPC socket")
            head += chunk
        size = struct.unpack("=I", head[6:10])[0]
        body = bytearray()
        while len(body) < size:
            chunk = s.recv(size - len(body))
            if not chunk:
                raise OSError("Sway closed the IPC socket")
            body += chunk
    return json.loads(body)


def subscribe(events):
    """A connected socket subscribed to these Sway events; read them with read_event()."""
    import socket as sock
    import struct
    s = sock.socket(sock.AF_UNIX, sock.SOCK_STREAM)
    s.connect(os.environ["SWAYSOCK"])
    data = json.dumps(events).encode()
    s.sendall(b"i3-ipc" + struct.pack("=II", len(data), 2) + data)
    read_event(s)  # the {"success": true} reply
    return s


def read_event(s):
    """(event type number without the high bit, payload) from a subscribed socket."""
    import struct

    def exact(n):
        buf = bytearray()
        while len(buf) < n:
            chunk = s.recv(n - len(buf))
            if not chunk:
                raise OSError("Sway closed the IPC socket")
            buf += chunk
        return bytes(buf)
    size, kind = struct.unpack("=II", exact(14)[6:])
    return kind & 0x7FFFFFFF, json.loads(exact(size))


def sway(*args, check=True):
    """sway("-t", "get_tree") for a query; otherwise the args form one command (several, joined by ";")."""
    if args[:1] == ("-t",):
        return ipc(args[1])
    command = " ".join(args)
    out = ipc("command", command)
    if check and not all(x.get("success", True) for x in out):
        errors = "; ".join(x.get("error", "?") for x in out if not x.get("success", True))
        raise RuntimeError(f"sway: {command[:200]}: {errors}")
    return out


def walk(node, parent=None, ws=None):
    if node.get("type") == "workspace":
        ws = node["name"]
    yield node, parent, ws
    for key in ("nodes", "floating_nodes"):
        for child in node.get(key, []):
            yield from walk(child, node, ws)


def tmux_windows(tree=None):
    """{(tag, name): container} for every tmux window in Sway."""
    found = {}
    for node, _, ws in walk(tree or sway("-t", "get_tree")):
        m = APP_ID.match(node.get("app_id") or "")
        if m and ws != "__i3_scratch":
            found.setdefault((m[1], m[2]), node)
    return found
