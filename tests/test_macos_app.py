"""Tests for the macOS app builder's platform-independent parts."""

from pathlib import Path

from PIL import Image

from scripts.install_macos_app import (
    APP_NAME,
    DEFAULT_APP_PATH,
    applescript_source,
    render_icon,
)


def test_applescript_serves_the_built_player_and_stops_it_on_quit():
    repo = Path("/Users/example/human-reasoning-puzzles")

    source = applescript_source(repo)

    assert 'set repoPath to "/Users/example/human-reasoning-puzzles"' in source
    assert 'repoPath & "/web/dist"' in source
    assert 'quoted form of (sitePath & "/index.html")' in source
    assert "npm run export" in source
    assert "npm run build" in source
    assert 'property appPort : "8791"' in source
    assert 'property siteRoot : "human-reasoning-puzzles"' in source
    assert 'property serveRoot : "/tmp/human-reasoning-puzzles-site"' in source
    assert "on pickPort" in source
    assert "nc -z -G 1 -w 1 127.0.0.1" in source
    assert ".venv/bin/python -m http.server" not in source
    assert 'set venvPython to repoPath & "/.venv/bin/python"' in source
    assert 'exec " & quoted form of venvPython & " -m http.server' in source
    assert "python3 -m http.server" in source
    assert "--bind 127.0.0.1" in source
    assert "& echo $!" in source
    assert 'do shell script "mkdir -p "' in source
    assert 'ln -sfn "' in source
    assert 'quoted form of (serveRoot & "/" & siteRoot)' in source
    assert "quoted form of serveRoot" in source
    assert "curl -fsS --max-time 1" in source
    assert "on siteURL" in source
    assert 'return "http://127.0.0.1:" & appPort & "/" & siteRoot & "/"' in source
    assert source.count("quoted form of siteURL()") == 3
    assert "on reopen" in source
    assert "on quit" in source
    assert 'do shell script "kill " & serverPID' in source
    assert "HRP_APP_PORT" in source
    assert "HRP_APP_HEADLESS" in source


def test_default_app_path_lives_in_the_user_applications_folder():
    assert APP_NAME == "Human Reasoning Puzzles"
    assert DEFAULT_APP_PATH.name == "Human Reasoning Puzzles.app"
    assert DEFAULT_APP_PATH.parent.name == "Applications"


def test_the_icon_renders_as_a_1024px_tile(tmp_path):
    png = tmp_path / "icon.png"

    render_icon(png)

    with Image.open(png) as icon:
        assert icon.size == (1024, 1024)
        assert icon.mode == "RGBA"
