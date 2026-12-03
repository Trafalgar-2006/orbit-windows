"""Opening Orbit yourself shows it; the sign-in start stays in the tray (issue #2)."""
from orbit import app


def test_opening_orbit_yourself_shows_settings():
    assert app.show_on_start(app.parse_args([])) is True
    assert app.show_on_start(app.parse_args(["--no-elevate"])) is True
    assert app.show_on_start(app.parse_args(["--autostart", "on"])) is True     # the installer's "Start Orbit now"


def test_the_sign_in_start_stays_in_the_tray():
    assert app.show_on_start(app.parse_args(["--background"])) is False


def test_the_sign_in_task_starts_in_the_background(monkeypatch):
    from orbit.platform.windows import autostart
    seen = []

    class R:
        returncode, stdout, stderr = 0, "", ""

    monkeypatch.setattr(autostart.subprocess, "run", lambda cmd, **k: seen.append(cmd) or R())
    monkeypatch.setattr(autostart.sys, "executable", r"C:\Program Files\Orbit\Orbit.exe")
    assert autostart.set_enabled(True)
    tr = seen[0][seen[0].index("/TR") + 1]
    assert tr == r'"C:\Program Files\Orbit\Orbit.exe" --background'
