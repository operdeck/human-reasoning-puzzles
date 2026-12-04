# macOS app shortcut

The repo can build a real macOS app bundle with its own Dock icon:

```bash
uv run python scripts/install_macos_app.py --build --force
```

It writes `~/Applications/Human Reasoning Puzzles.app` and prints how to install
it. Drag the app into the Dock (or find it in Launchpad). Quit from the Dock
icon's menu to stop the local player.

## What the app runs

The app is a shortcut to the browser player, served from the repository rather
than from GitHub Pages:

1. `on run` checks that `web/dist/index.html` exists.
2. It starts `python3 -m http.server` on `127.0.0.1:8765`, serving `web/dist`.
3. It opens `http://127.0.0.1:8765/` in the default browser.
4. `on quit` kills the server.

`web/dist` is git-ignored and holds the exported puzzles and the built site. The
app does not build it: run `npm ci`, `npm run export` and `npm run build` in
`web/` first, or pass `--build` (which runs the export and build for you). If
`web/dist` is missing, the app shows an alert with those commands.

The server log is `/tmp/human-reasoning-puzzles.log`. Closing the browser tab
does not stop the app; use the Dock's Quit.

## Why a script-only `.app` bounces

macOS expects a GUI app to finish launching. A bundle whose executable is a
long-running shell script never reports that, so its Dock icon bounces
indefinitely. The generated bundle avoids this by using an AppleScript stub: the
app finishes launching normally, `on run` starts the server in the background and
records its PID, and `on quit` kills that PID before quitting.

## Icon and rebuilds

The script generates a 1024 px icon (dark tile, cream lattice, orange loop),
converts it to `.icns`, and replaces the AppleScript app's default icon
resources. Rebuild after moving the repository or changing the launcher:

```bash
uv run python scripts/install_macos_app.py --repo /path/to/human-reasoning-puzzles --force
```

If the Dock keeps showing an old icon, run `killall Dock` once to refresh the
cache.

Requirements: macOS with `osacompile`, `sips` and `iconutil` (all built in), plus
Pillow from the repository's dev dependencies.

For debugging, the stub honours `HRP_APP_PORT` (another port) and
`HRP_APP_HEADLESS=1` (serve without opening a browser). Print it, then run it
from a terminal:

```bash
uv run python scripts/install_macos_app.py --print-script > /tmp/launcher.applescript
HRP_APP_PORT=8615 HRP_APP_HEADLESS=1 osascript /tmp/launcher.applescript
```

Or start the same server by hand:

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory web/dist
```
