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
    assert "python3 -m http.server" in source
    assert "--bind 127.0.0.1" in source
    assert "--directory" in source
    assert "& echo $!" in source
    assert "on quit" in source
    assert 'do shell script "kill " & serverPID' in source
    assert "HRP_APP_PORT" in source
    assert "HRP_APP_HEADLESS" in source
    assert "open location" in source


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
