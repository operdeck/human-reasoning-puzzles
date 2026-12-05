"""Build a macOS app bundle that opens the puzzle player, with a generated icon.

The bundle uses an AppleScript stub instead of a raw shell executable: macOS
expects a GUI app to finish launching, which a long-running shell script never
does, so a script-only bundle bounces in the Dock forever. The stub starts a
local static server for the built web player in the background, finishes
launching, and stops the server when the app is quit. It serves the site under
its published `/human-reasoning-puzzles/` base path, because the prerendered base
tag, the manifest and the offline service worker all use that absolute root.

Run `npm run export && npm run build` in `web/` first (or pass `--build`), so
`web/dist` holds the player with its exported puzzles.
"""

import argparse
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).parents[1]
APP_NAME = "Human Reasoning Puzzles"
DEFAULT_APP_PATH = Path.home() / "Applications" / f"{APP_NAME}.app"
BUNDLE_IDENTIFIER = "com.operdeck.humanreasoningpuzzles"
LOG_PATH = "/tmp/human-reasoning-puzzles.log"
DEFAULT_PORT = "8791"
# Prerendered pages carry `<base href="/human-reasoning-puzzles/">` and the
# manifest and service worker use the same absolute root, so the local server
# must expose the built site under that path instead of at `/`.
SITE_ROOT = "human-reasoning-puzzles"
SERVE_ROOT = "/tmp/human-reasoning-puzzles-site"
ICONSET_SIZES = (16, 32, 128, 256, 512)
CREAM = (248, 243, 231, 255)
ORANGE = (224, 122, 56, 255)


def render_icon(path: Path) -> None:
    """Render a 1024px dark tile with a cream lattice and one orange loop."""
    size = 1024
    background = Image.new("RGBA", (size, size))
    pixels = background.load()
    top = (24, 33, 46)
    bottom = (43, 61, 84)
    for y in range(size):
        ratio = y / (size - 1)
        color = tuple(
            round(top[index] + (bottom[index] - top[index]) * ratio) for index in range(3)
        ) + (255,)
        for x in range(size):
            pixels[x, y] = color

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size, size], radius=225, fill=255)
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    icon.paste(background, (0, 0), mask)

    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle(
        [26, 26, size - 26, size - 26], radius=205, outline=(255, 253, 248, 48), width=7
    )

    left, top_edge, cell = 200, 200, 156
    for step in range(5):
        x = left + step * cell
        y = top_edge + step * cell
        draw.rounded_rectangle(
            [x - 5, top_edge - 5, x + 5, top_edge + 4 * cell + 5], radius=5, fill=CREAM
        )
        draw.rounded_rectangle([left - 5, y - 5, left + 4 * cell + 5, y + 5], radius=5, fill=CREAM)
    loop = [left + cell, top_edge + cell, left + 3 * cell, top_edge + 3 * cell]
    draw.rounded_rectangle(loop, radius=54, outline=ORANGE, width=30)
    draw.rounded_rectangle(
        [loop[0] + 34, loop[1] + 34, loop[2] - 34, loop[3] - 34],
        radius=24,
        outline=ORANGE,
        width=22,
    )
    icon.save(path)


def build_icns(source_png: Path, output: Path) -> None:
    """Convert a 1024px PNG into an .icns through iconutil."""
    with tempfile.TemporaryDirectory() as directory:
        iconset = Path(directory) / "AppIcon.iconset"
        iconset.mkdir()
        for size in ICONSET_SIZES:
            for scale, suffix in ((1, ""), (2, "@2x")):
                pixels = size * scale
                subprocess.run(
                    [
                        "sips",
                        "-z",
                        str(pixels),
                        str(pixels),
                        str(source_png),
                        "--out",
                        str(iconset / f"icon_{size}x{size}{suffix}.png"),
                    ],
                    check=True,
                    capture_output=True,
                )
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(output)], check=True)


def applescript_source(repo: Path) -> str:
    """Return the stub that serves `web/dist` in the background and stops it on quit."""
    return f'''property serverPID : missing value
property appPort : "{DEFAULT_PORT}"
property siteRoot : "{SITE_ROOT}"
property serveRoot : "{SERVE_ROOT}"

on pickPort(startPort)
  set basePort to startPort as integer
  repeat with step from 0 to 20
    set candidate to (basePort + step) as string
    try
      do shell script "nc -z -G 1 -w 1 127.0.0.1 " & candidate & " > /dev/null 2>&1"
      -- a service answers on this port; try the next one
    on error
      return candidate
    end try
  end repeat
  return ""
end pickPort

on siteURL()
  return "http://127.0.0.1:" & appPort & "/" & siteRoot & "/"
end siteURL

on run
  set repoPath to "{repo}"
  set sitePath to repoPath & "/web/dist"
  set logPath to "{LOG_PATH}"
  set testPort to system attribute "HRP_APP_PORT"
  if testPort is not "" then set appPort to testPort
  set headless to system attribute "HRP_APP_HEADLESS"
  set chosenPort to pickPort(appPort)
  if chosenPort is "" then
    display alert "{APP_NAME}" message "No free local port near " & appPort & ". Set HRP_APP_PORT to another port and try again."
    return
  end if
  set appPort to chosenPort
  try
    do shell script "test -f " & quoted form of (sitePath & "/index.html")
  on error
    display alert "{APP_NAME}" message "The web player is not built yet. Run this once in the repository:" & return & return & "cd web" & return & "npm ci" & return & "npm run export" & return & "npm run build" & return & return & "Or rebuild this app with --build."
    return
  end try
  try
    do shell script "mkdir -p " & quoted form of serveRoot & " && ln -sfn " & quoted form of sitePath & " " & quoted form of (serveRoot & "/" & siteRoot)
  on error errMsg
    display alert "{APP_NAME}" message "Could not prepare the local player: " & errMsg
    return
  end try
  set venvPython to repoPath & "/.venv/bin/python"
  -- The backgrounded job must be the subshell that execs the server, so `$!` is
  -- the server's own PID. A leading `cd ... && export ... &&` would background a
  -- wrapper shell instead, and quitting would kill that shell and orphan the server.
  set launchCommand to "( export PATH=$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH; if [ -x " & quoted form of venvPython & " ]; then exec " & quoted form of venvPython & " -m http.server " & appPort & " --bind 127.0.0.1 --directory " & quoted form of serveRoot & "; else exec python3 -m http.server " & appPort & " --bind 127.0.0.1 --directory " & quoted form of serveRoot & "; fi ) >> " & quoted form of logPath & " 2>&1 & echo $!"
  try
    set serverPID to (do shell script launchCommand) as integer
  on error errMsg
    display alert "{APP_NAME}" message "Could not start the local player: " & errMsg
    return
  end try
  set ready to false
  repeat 50 times
    try
      do shell script "curl -fsS --max-time 1 " & quoted form of siteURL() & " > /dev/null 2>&1"
      set ready to true
      exit repeat
    on error
      delay 0.2
    end try
  end repeat
  if not ready then
    display alert "{APP_NAME}" message "The local player did not answer on port " & appPort & ". See " & logPath & "."
    return
  end if
  if headless is "" then
    do shell script "(open " & quoted form of siteURL() & " > /dev/null 2>&1 &)"
  end if
end run

on reopen
  do shell script "(open " & quoted form of siteURL() & " > /dev/null 2>&1 &)"
end reopen

on quit
  if serverPID is not missing value then
    try
      do shell script "kill " & serverPID
    end try
    set serverPID to missing value
  end if
  continue quit
end quit
'''


def build_app(app_path: Path, repo: Path, *, force: bool = False) -> None:
    """Create the .app bundle, icon, launcher stub, and ad-hoc signature."""
    if sys.platform != "darwin":
        raise SystemExit("The macOS app bundle can only be built on macOS")
    if app_path.exists():
        if not force:
            raise SystemExit(f"{app_path} already exists; pass --force to rebuild it")
        shutil.rmtree(app_path)

    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        script_path = temp / "launcher.applescript"
        script_path.write_text(applescript_source(repo), encoding="utf-8")
        subprocess.run(
            ["osacompile", "-s", "-o", str(app_path), str(script_path)],
            check=True,
            capture_output=True,
        )

        icon_png = temp / "icon.png"
        render_icon(icon_png)
        icns = temp / "AppIcon.icns"
        build_icns(icon_png, icns)
        resources = app_path / "Contents" / "Resources"
        # AppleScript apps ship a default applet icon and asset catalog that win
        # over a separately named icon, so replace them like Finder's paste-icon does.
        shutil.copyfile(icns, resources / "applet.icns")
        for legacy in ("Assets.car", "applet.rsrc"):
            (resources / legacy).unlink(missing_ok=True)

    info_path = app_path / "Contents" / "Info.plist"
    with info_path.open("rb") as handle:
        info = plistlib.load(handle)
    info.update(
        {
            "CFBundleDisplayName": APP_NAME,
            "CFBundleName": APP_NAME,
            "CFBundleIdentifier": BUNDLE_IDENTIFIER,
            "CFBundleShortVersionString": "0.1.0",
            "CFBundleVersion": "1",
            "CFBundleIconFile": "applet",
            "LSApplicationCategoryType": "public.app-category.puzzle-games",
            "NSHighResolutionCapable": True,
        }
    )
    with info_path.open("wb") as handle:
        plistlib.dump(info, handle)

    subprocess.run(
        ["codesign", "--force", "--deep", "--sign", "-", str(app_path)],
        check=False,
        capture_output=True,
    )
    subprocess.run(["touch", str(app_path)], check=True)
    register = Path(
        "/System/Library/Frameworks/CoreServices.framework/Frameworks/"
        "LaunchServices.framework/Support/lsregister"
    )
    if register.exists():
        subprocess.run([str(register), "-f", str(app_path)], check=False, capture_output=True)


def build_player(repo: Path) -> None:
    """Run the web export and build, so `web/dist` holds the player and every puzzle."""
    web = repo / "web"
    for script in ("export", "build"):
        subprocess.run(["npm", "run", script], cwd=web, check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Build the {APP_NAME} macOS app bundle.")
    parser.add_argument("--app-path", type=Path, default=DEFAULT_APP_PATH)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--force", action="store_true", help="replace an existing app bundle")
    parser.add_argument(
        "--build",
        action="store_true",
        help="run the web export and build first (needs npm ci in web/)",
    )
    parser.add_argument(
        "--print-script",
        action="store_true",
        help="print the AppleScript stub and stop, for debugging or review",
    )
    args = parser.parse_args(argv)

    if args.print_script:
        print(applescript_source(args.repo))
        return 0
    for tool in ("osacompile", "sips", "iconutil"):
        if shutil.which(tool) is None:
            raise SystemExit(f"Missing macOS tool: {tool}")
    if args.build:
        build_player(args.repo)
    elif not (args.repo / "web" / "dist" / "index.html").is_file():
        raise SystemExit(
            f"{args.repo / 'web' / 'dist'} is not built; run with --build "
            "or build the web player first"
        )

    build_app(args.app_path, args.repo, force=args.force)
    print(f"Built {args.app_path}")
    print("Drag the app to the Dock. Quit from its Dock menu stops the local player.")
    print(f"Server log: {LOG_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
