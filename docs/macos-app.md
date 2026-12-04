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

1. `on run` finds a free local port, starting at `8791` and trying the next ones.
2. It checks that `web/dist/index.html` exists.
3. It links `web/dist` into a small serve directory as `human-reasoning-puzzles` and
   starts `python3 -m http.server` on `127.0.0.1:<port>` serving that directory
   (the repository's `.venv/bin/python` when present), in the background, and
   records its PID.
4. It waits until the page answers, then opens
   `http://127.0.0.1:<port>/human-reasoning-puzzles/` in the default browser.
5. Clicking the Dock icon again re-opens that page (`on reopen`).
6. `on quit` kills the server before quitting.

The player is served under `/human-reasoning-puzzles/`, not at `/`, because the
prerendered home page carries a `<base>` tag pointing at that root and the
manifest and service worker use the same absolute paths. Serving `web/dist` at
`/` answers the page itself but sends every asset, the manifest and the worker to
`/human-reasoning-puzzles/...`, so the local player renders blank; the serve
directory holds a symlink named after the base path to make the published URLs
resolve unchanged.

The app is compiled as a **stay-open applet** (`osacompile -s`); a plain applet
finishes `on run` and terminates at once, and its own quit handler then kills the
server before the browser can connect. Staying open is what keeps the local
player alive until you quit.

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

For debugging, the stub honours `HRP_APP_PORT` (a starting port) and
`HRP_APP_HEADLESS=1` (serve without opening a browser). Print it, then run it
from a terminal:

```bash
uv run python scripts/install_macos_app.py --print-script > /tmp/launcher.applescript
HRP_APP_PORT=8615 HRP_APP_HEADLESS=1 osascript /tmp/launcher.applescript
```

The printed stub keeps serving after `osascript` returns (only the app bundle
runs `on quit`); stop that server with `pkill -f "http.server 8615"`.

Or start the same server by hand:

```bash
mkdir -p /tmp/human-reasoning-puzzles-site
ln -sfn "$PWD/web/dist" /tmp/human-reasoning-puzzles-site/human-reasoning-puzzles
python3 -m http.server 8791 --bind 127.0.0.1 --directory /tmp/human-reasoning-puzzles-site
```

Then open <http://127.0.0.1:8791/human-reasoning-puzzles/>.

If `8791` is taken, the app tries the next free ports; set `HRP_APP_PORT` to
start somewhere else.
