#!/usr/bin/env python3
"""Keep the default Vivaldi profile running with DevTools on loopback port 9222 under Sway.

Works with the native package (/opt/vivaldi) and the Flathub app. It only keeps the browser
alive; tmux-windows places it on workspace 1 at login.
"""

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import time


if Path("/opt/vivaldi/vivaldi-bin").exists():
    APP = ["/usr/bin/vivaldi-stable"]
    EXE, COMM = "/opt/vivaldi/vivaldi-bin", b"vivaldi-bin\n"
else:
    APP = ["/usr/bin/flatpak", "run", "com.vivaldi.Vivaldi"]
    EXE, COMM = "/app/vivaldi/vivaldi", b"vivaldi\n"
PORT = 9222
PROFILE = None
POLL_INTERVAL = 4
ABSENT_GRACE = 5
STARTUP_GRACE = 30
STABLE_TIME = 120
RETRY_DELAYS = (15, 45, 120)


@dataclass(frozen=True)
class Browser:
    pid: int
    started: str


def browser_at(proc):
    try:
        if proc.stat().st_uid != os.getuid() or (proc / "comm").read_bytes() != COMM:
            return None
        if os.readlink(proc / "exe") != EXE:
            return None
        raw = (proc / "cmdline").read_bytes().replace(b"\0", b" ")
        # Chromium may rewrite argv as one space-delimited process title.
        if re.search(rb"(?:^|\s)--type(?:=|\s)", raw):
            return None
        if PROFILE is None:
            if re.search(rb"(?:^|\s)--user-data-dir(?:=|\s)", raw):
                return None
        elif os.fsencode(f"--user-data-dir={PROFILE} ") not in raw:
            return None
        fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
        return Browser(int(proc.name), fields[19])
    except (OSError, IndexError):
        return None


def browsers():
    return [
        browser for proc in Path("/proc").iterdir() if proc.name.isdecimal()
        if (browser := browser_at(proc)) is not None
    ]


def devtools(browser):
    """Return healthy, unavailable, or busy for this browser and TCP port."""
    output = subprocess.check_output(
        ["/usr/sbin/ss", "-H", "-ltnp", f"sport = :{PORT}"], text=True, timeout=4
    )
    for line in output.splitlines():
        address = line.split()[3]
        if (
            browser is None or not re.search(rf"\bpid={browser.pid},", line)
            or address not in (f"127.0.0.1:{PORT}", f"[::1]:{PORT}")
        ):
            return "busy"
    if not output:
        return "unavailable"
    connection = HTTPConnection("127.0.0.1", PORT, timeout=1.5)
    try:
        connection.request("GET", "/json/version")
        response = connection.getresponse()
        if response.status == 200:
            info = json.loads(response.read(32 * 1024))
            url = info.get("webSocketDebuggerUrl", "")
            if url.startswith(f"ws://127.0.0.1:{PORT}/devtools/browser/"):
                return "healthy"
    except (OSError, ValueError, HTTPException):
        pass
    finally:
        connection.close()
    return "unavailable"


def desktop_available():
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    sway_socket = os.environ.get("SWAYSOCK", "")
    display = os.environ.get("WAYLAND_DISPLAY", "")
    return (
        sway_socket and display and Path(sway_socket).is_socket()
        and (runtime / display).is_socket()
    )


def launch():
    return subprocess.Popen([
        *APP, "--restore-last-session",
        "--remote-debugging-address=127.0.0.1", f"--remote-debugging-port={PORT}",
    ])


def gracefully_stop(browser):
    try:
        fd = os.pidfd_open(browser.pid)
    except ProcessLookupError:
        return
    try:
        proc = Path("/proc") / str(browser.pid)
        if browser_at(proc) != browser:
            return
        # Chromium handles SIGINT as a normal quit. SIGTERM is the system
        # session-ending path and can skip Vivaldi's regular session shutdown.
        caught = re.search(r"^SigCgt:\s*([0-9a-f]+)", (proc / "status").read_text(), re.MULTILINE)
        if not caught or not int(caught[1], 16) & (1 << (signal.SIGINT - 1)):
            print(f"Vivaldi PID {browser.pid} has no graceful SIGINT handler. Waiting for it to exit.")
            return
        print(f"DevTools stayed unavailable. Closing Vivaldi PID {browser.pid} gracefully to restore its session with DevTools.")
        signal.pidfd_send_signal(fd, signal.SIGINT)
        poller = select.poll()
        poller.register(fd, select.POLLIN)
        if not poller.poll(20000):
            print(f"Vivaldi PID {browser.pid} is still open. Recovery will continue after it exits. Check for Vivaldi's exit confirmation.")
    except ProcessLookupError:
        pass
    finally:
        os.close(fd)


class Supervisor:
    def __init__(self):
        self.initial = True
        self.browser = None
        self.changed_at = time.monotonic()
        self.healthy_since = None
        self.unavailable_since = None
        self.next_attempt = 0
        self.attempts = 0
        self.shutdown_requested = None
        self.launcher = None
        self.last_diagnostic = None

    def diagnostic(self, message):
        if self.last_diagnostic != message:
            print(message)
            self.last_diagnostic = message

    def step(self):
        running = browsers()
        if len(running) > 1:
            self.diagnostic("Multiple default Vivaldi processes detected. Waiting for the active browser.")
            return
        browser = running[0] if running else None
        now = time.monotonic()
        if browser != self.browser:
            self.browser = browser
            self.changed_at = now
            self.healthy_since = None
            self.unavailable_since = None
            if browser is not None:
                self.shutdown_requested = None
        self.initial = False

        if self.launcher is not None and self.launcher.poll() is not None:
            self.launcher = None
        health = devtools(browser)
        if health == "healthy":
            self.unavailable_since = None
            self.diagnostic(f"Watching Vivaldi PID {browser.pid}. DevTools is healthy on loopback port {PORT}.")
            if self.healthy_since is None:
                self.healthy_since = now
            elif now - self.healthy_since >= STABLE_TIME:
                self.attempts = 0
                self.next_attempt = 0
            return

        self.healthy_since = None
        if health == "busy":
            self.unavailable_since = None
            self.diagnostic(f"Port {PORT} has an incompatible listener. Waiting to recover Vivaldi.")
            return
        if browser is not None:
            if self.unavailable_since is None:
                self.unavailable_since = now
            if now - self.unavailable_since < STARTUP_GRACE:
                return
        elif now - self.changed_at < ABSENT_GRACE:
            return
        if browser is None and self.launcher is not None:
            return
        if browser is not None and self.shutdown_requested == browser:
            return
        finishing_replacement = browser is None and self.shutdown_requested is not None
        if not finishing_replacement:
            if self.attempts >= len(RETRY_DELAYS):
                self.diagnostic("Vivaldi recovery reached its attempt limit. Waiting for a healthy browser.")
                return
            if now < self.next_attempt:
                return

        # Recheck immediately before signaling or launching, in case an
        # independent invoker has just started the browser or its debugger.
        if browsers() != running:
            return
        if devtools(browser) != "unavailable":
            self.unavailable_since = None
            return
        if not finishing_replacement:
            self.next_attempt = now + RETRY_DELAYS[self.attempts]
            self.attempts += 1
        if browser:
            self.shutdown_requested = browser
            gracefully_stop(browser)
        if not desktop_available() or browsers() or devtools(None) == "busy":
            return
        print(f"Starting Vivaldi with session restore and DevTools on loopback port {PORT} (attempt {self.attempts}).")
        self.launcher = launch()
        self.shutdown_requested = None
        self.changed_at = time.monotonic()


if __name__ == "__main__":
    if not desktop_available():
        raise SystemExit("The Sway or Wayland socket is unavailable.")
    supervisor = Supervisor()
    while desktop_available():
        try:
            supervisor.step()
        except (OSError, subprocess.SubprocessError, ValueError):
            supervisor.diagnostic("A Vivaldi or Sway probe failed. Retrying.")
        time.sleep(POLL_INTERVAL)
