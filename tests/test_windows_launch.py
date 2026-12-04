"""Apps and links opened from the wheel never inherit Orbit's admin rights."""
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows launcher")


@pytest.fixture
def launcher(monkeypatch):
    import subprocess
    from orbit.platform.windows import output
    opened = []
    monkeypatch.setattr(output.os, "startfile", lambda t: opened.append(("startfile", t)), raising=False)
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **k: opened.append(("popen", cmd)))
    monkeypatch.setattr(output, "find_start_menu_app", lambda n: r"C:\Start\Spotify.lnk" if n == "Spotify" else None)
    monkeypatch.setattr(output, "find_store_app", lambda n: None)
    out = output.WindowsOutput.__new__(output.WindowsOutput)

    def go(target, admin):
        monkeypatch.setattr(output, "_elevated", lambda: admin)
        opened.clear()
        out._launch(target)
        return list(opened)
    return go


def test_elevated_orbit_opens_links_and_apps_through_the_desktop(launcher):
    assert launcher("https://youtube.com", admin=True) == [("popen", ["explorer.exe", "https://youtube.com"])]
    assert launcher("Spotify", admin=True) == [("popen", ["explorer.exe", r"C:\Start\Spotify.lnk"])]
    got = launcher("notepad", admin=True)
    assert got[0][0] == "popen" and got[0][1][0] == "explorer.exe" and got[0][1][1].lower().endswith("notepad.exe")


def test_without_admin_rights_nothing_changes(launcher):
    assert launcher("https://youtube.com", admin=False) == [("startfile", "https://youtube.com")]
    assert launcher("Spotify", admin=False) == [("startfile", r"C:\Start\Spotify.lnk")]
