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


def _fake_schtasks(monkeypatch, xml_args):
    """schtasks stand-in: a task whose action has these arguments (None = no task)."""
    from orbit.platform.windows import autostart
    calls = []

    class R:
        def __init__(self, rc, out=""):
            self.returncode, self.stdout, self.stderr = rc, out, ""

    def run(cmd, **k):
        calls.append(cmd)
        if "/Query" in cmd:
            if xml_args is None:
                return R(1)
            return R(0, f"<Task><Actions><Exec><Command>C:\Orbit\Orbit.exe</Command>{xml_args}</Exec></Actions></Task>")
        return R(0)

    monkeypatch.setattr(autostart.subprocess, "run", run)
    monkeypatch.setattr(autostart.sys, "executable", r"C:\Orbit\Orbit.exe")
    return autostart, calls


def test_a_sign_in_task_from_0_2_is_updated_to_start_quietly(monkeypatch):
    autostart, calls = _fake_schtasks(monkeypatch, "")                     # 0.2.1's task: no arguments
    autostart.refresh()
    assert any("/Create" in c and c[c.index("/TR") + 1].endswith("--background") for c in calls)


def test_an_up_to_date_or_missing_sign_in_task_is_left_alone(monkeypatch):
    autostart, calls = _fake_schtasks(monkeypatch, "<Arguments>--background</Arguments>")
    autostart.refresh()
    assert not any("/Create" in c for c in calls)
    autostart, calls = _fake_schtasks(monkeypatch, None)                   # Start with Windows is off
    autostart.refresh()
    assert not any("/Create" in c for c in calls)
