---
name: vivaldi-pilot
description: Pilot the operator's running Vivaldi desktop browser (their existing signed-in profile) on whichever machine they are working from - this one, or the desktop they SSHed in from. Use when asked to operate or inspect that browser or when the user says vivaldi-pilot.
---

# Vivaldi Pilot

The browser to drive is the operator's own, on the machine they are sitting at. Ask `~/.local/bin/operator-host`: it prints `local` when the operator is at this machine, or `USER@ADDRESS` when this shell (or the tmux session it runs in, as of the last attach) came in over SSH from that address. `OPERATOR_HOST` overrides it. Scope browser inspection to the requested tab since this is the user's everyday profile.

Each desktop runs Vivaldi under `vivaldi-devtools.service`, with CDP on `127.0.0.1:9222` and WebDriver (`vivaldi-webdriver.service`) on `127.0.0.1:9515`. Vivaldi may be the native package or the Flatpak (`com.vivaldi.Vivaldi`); the endpoints are the same.

## Connect

```bash
browser_host=$(~/.local/bin/operator-host)
if [ "$browser_host" = local ]; then
  webdriver=http://127.0.0.1:9515 cdp=http://127.0.0.1:9222
else
  tunnel_dir=$(mktemp -d)
  tunnel_socket="$tunnel_dir/ssh"
  trap 'ssh -S "$tunnel_socket" -O exit "$browser_host" >/dev/null 2>&1 || true; rmdir -- "$tunnel_dir"' EXIT
  ssh -M -S "$tunnel_socket" -fNT -o BatchMode=yes -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:19515:127.0.0.1:9515 -L 127.0.0.1:19222:127.0.0.1:9222 "$browser_host"
  webdriver=http://127.0.0.1:19515 cdp=http://127.0.0.1:19222
fi
curl -fsS "$webdriver/status"
# Perform browser work in this shell before the trap closes the tunnel.
```

For a tunnel, choose other local ports if these are occupied; keep the remote ports fixed. For CDP, connect an available tool to `$cdp` or use the WebSocket URL from `/json/version` (rewrite its port to the local one) for browser-level commands. Use `/json/list` when you need a specific page target.

## Operate the live browser

- For WebDriver, send `POST /session` to the forwarded WebDriver endpoint with this body. ChromeDriver resolves the debugger address on the Vivaldi host, so always use port 9222 here, even through a tunnel.

  ```json
  {"capabilities":{"alwaysMatch":{"browserName":"chrome","goog:chromeOptions":{"debuggerAddress":"127.0.0.1:9222"}}}}
  ```

- When the user asks to open a site, create a new tab and switch to its handle. For an existing tab, identify the requested target before operating. Bring the target forward when the user expects to watch.
- After clicking, wait for navigation and check the target URL or state. Inspect newly opened tabs if the original tab stays put. If a WebDriver click leaves an unchanged foreground tab, CDP can bring that page forward and dispatch the click using the element's current bounds. Check for prior success before repeating a click, especially one that could submit an action.
- End your WebDriver session with `DELETE /session/<id>` or disconnect the CDP client when finished. Leave the requested browser tab open unless the task calls for closing it.

If the endpoints are down, check the user units `vivaldi-devtools.service` and `vivaldi-webdriver.service` on the browser host (over SSH when it is remote). The browser starts with Sway. ChromeDriver (`~/.local/share/vivaldi-webdriver/chromedriver`) must match the Chromium major in `/json/version`'s User-Agent; get it from Chrome for Testing when Vivaldi updates. Keep any service changes within the user's requested scope.
