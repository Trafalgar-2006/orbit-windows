"""Custom key-shortcut wheel items and the Claude shortcut."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from orbit.core import actions, config as config_mod, settings as st, shortcuts  # noqa: E402
from orbit.core.engine import Engine  # noqa: E402
from orbit.core.events import Capability, InputEvent, Kind  # noqa: E402
from tests.test_engine import FakeOut, FakeRot, FakeSrc, FakeUI  # noqa: E402


def test_qt_names_become_orbit_combos():
    assert shortcuts.from_qt("Ctrl+Alt+V", "win32") == "ctrl+alt+v"
    assert shortcuts.from_qt("Meta+Shift+S", "win32") == "win+shift+s"
    assert shortcuts.from_qt("Ctrl+Shift+PgDown", "win32") == "ctrl+shift+pagedown"
    assert shortcuts.from_qt("Ctrl++", "win32") == "ctrl+plus"
    assert shortcuts.from_qt("F5", "win32") == "f5"
    # macOS: Qt calls Cmd "Ctrl" and Control "Meta"
    assert shortcuts.from_qt("Ctrl+Shift+4", "darwin") == "cmd+shift+4"
    assert shortcuts.from_qt("Meta+Alt+Space", "darwin") == "ctrl+alt+space"
    assert shortcuts.from_qt("", "win32") == ""


def test_round_trip_and_pretty():
    for combo in ("ctrl+alt+v", "win+shift+s", "ctrl+pagedown"):
        assert shortcuts.from_qt(shortcuts.to_qt(combo, "win32"), "win32") == combo
    assert shortcuts.from_qt(shortcuts.to_qt("cmd+shift+4", "darwin"), "darwin") == "cmd+shift+4"
    assert shortcuts.pretty("ctrl+alt+v", "win32") == "Ctrl + Alt + V"
    assert shortcuts.pretty("cmd+shift+4", "darwin") == "⌘⇧4"


def test_shortcut_items_join_the_wheel_and_press_their_keys():
    cfg, _ = config_mod.load(platform="windows", user_settings={
        "shortcuts": [{"id": "abc123", "label": "Snip", "keys": "win+shift+s"}]})
    tid = st.shortcut_tool_id("abc123")
    assert tid in cfg["wheel"]["items"]
    out = FakeOut()
    e = Engine(cfg, out, FakeUI(), [FakeRot(), FakeSrc((Capability.CLICKS, Capability.HOLD))])
    e.handle(InputEvent(Kind.DOUBLE, 0, "t"))
    e.handle(InputEvent(Kind.ROTATE, e.wheel_ids.index(tid) - e.index, "t"))
    e.handle(InputEvent(Kind.CLICK, 0, "t"))
    assert ("keys", "win+shift+s") in out.log


def test_saved_order_keeps_shortcuts_where_the_user_put_them():
    base, _ = config_mod.load(platform="windows")
    tid = st.shortcut_tool_id("abc123")
    s = {"shortcuts": [{"id": "abc123", "label": "Snip", "keys": "win+shift+s"}],
         "wheel": {"order": [tid, "volume", "scroll"], "enabled": [tid, "scroll"]}}
    assert st.apply(base, s)["wheel"]["items"] == [tid, "scroll"]


def test_shortcut_without_keys_is_ignored():
    base, _ = config_mod.load(platform="windows")
    out = st.apply(base, {"shortcuts": [{"id": "x1", "label": "Empty", "keys": ""}]})
    assert st.shortcut_tool_id("x1") not in out["tools"]


def test_claude_shortcut_action_uses_the_setting():
    cfg, _ = config_mod.load(platform="windows", user_settings={"claude_shortcut": "ctrl+shift+space"})
    out = FakeOut()
    e = Engine(cfg, out, FakeUI(), [FakeRot(), FakeSrc((Capability.CLICKS, Capability.HOLD))])
    actions.parse("claude_shortcut")(e)
    assert ("keys", "ctrl+shift+space") in out.log


def test_zoom_is_off_by_default():
    cfg, _ = config_mod.load(platform="windows")
    assert "zoom" not in cfg["wheel"]["items"] and "zoom" in cfg["tools"]


def test_window_adds_records_and_removes_shortcuts(tmp_path):
    from PySide6.QtWidgets import QApplication
    from orbit.ui.settings_window import SettingsWindow
    QApplication.instance() or QApplication([])
    base, _ = config_mod.load(platform="windows")
    saved = []
    w = SettingsWindow(base, {}, True, "#7C9CFF", saved.append, settings_path=tmp_path / "s.json")
    w.add_shortcut()
    sid = next(iter(w.sc_rows))
    row = w.sc_rows[sid]
    row.label.setText("Snip")
    w.shortcut_renamed(sid)
    row.keys.setText("win+shift+s")
    assert st.shortcut_tool_id(sid) in [t for t, *_ in w.preview.items]
    w.save()
    s = saved[-1]
    assert s["shortcuts"] == [{"id": sid, "label": "Snip", "keys": "win+shift+s"}]
    assert not hasattr(w, "claude_keys")                      # no Claude section any more
    assert st.shortcut_tool_id(sid) in s["wheel"]["enabled"]
    w2 = SettingsWindow(base, {**s, "claude_shortcut": "ctrl+shift+space"}, True, "#7C9CFF", saved.append,
                        settings_path=tmp_path / "s.json")
    assert w2.collect()["claude_shortcut"] == "ctrl+shift+space"   # an earlier choice is kept
    w2.remove_shortcut(sid)
    assert w2.collect()["shortcuts"] == [] and st.shortcut_tool_id(sid) not in w2.order


def test_window_keeps_old_gestures_and_saves_scroll_feel(tmp_path):
    from PySide6.QtWidgets import QApplication
    from orbit.ui.settings_window import SettingsWindow
    QApplication.instance() or QApplication([])
    base, _ = config_mod.load(platform="windows")
    saved = []
    w = SettingsWindow(base, {"gestures": {"triple": "launch:Spotify"}}, True, "#7C9CFF", saved.append,
                       settings_path=tmp_path / "s.json")
    w.fast_scroll.slider.setValue(round(2.5 / 0.5))
    w.save()
    s = saved[-1]
    assert s["gestures"] == {"triple": "launch:Spotify"}         # an older settings.json's choice survives a save
    assert s["scroll"]["max_gain"] == 2.5
    cfg = st.apply(base, s)
    assert cfg["tools"]["scroll"]["max_gain"] == 2.5


def test_open_items_launch_an_app_or_link():
    cfg, _ = config_mod.load(platform="windows", user_settings={"shortcuts": [
        {"id": "app1", "label": "Spotify", "kind": "launch", "target": "Spotify"},
        {"id": "web1", "label": "Mail", "kind": "launch", "target": "https://mail.google.com"},
        {"id": "old1", "label": "Snip", "keys": "win+shift+s"},              # saved by 0.2.1: no kind
        {"id": "bad1", "label": "Nothing", "kind": "launch", "target": "  "},
    ], "wheel": {"enabled": ["volume", "shortcut_app1", "shortcut_web1", "shortcut_old1"]}})
    app = cfg["tools"][st.shortcut_tool_id("app1")]
    assert app["run"] == "launch:Spotify" and app["icon"] == "app"
    assert cfg["tools"][st.shortcut_tool_id("web1")]["run"] == "launch:https://mail.google.com"
    assert cfg["tools"][st.shortcut_tool_id("old1")]["run"] == "keys:win+shift+s"
    assert st.shortcut_tool_id("bad1") not in cfg["tools"]                   # empty target: left out

    out = FakeOut()
    e = Engine(cfg, out, FakeUI(), [FakeRot(), FakeSrc((Capability.CLICKS, Capability.HOLD))])
    tid = st.shortcut_tool_id("app1")
    e.handle(InputEvent(Kind.DOUBLE, 0, "t"))
    e.handle(InputEvent(Kind.ROTATE, e.wheel_ids.index(tid) - e.index, "t"))
    e.handle(InputEvent(Kind.CLICK, 0, "t"))
    assert ("launch", "Spotify") in out.log


def test_window_adds_an_open_item_and_saves_it(tmp_path):
    from PySide6.QtWidgets import QApplication
    from orbit.ui.settings_window import SettingsWindow
    QApplication.instance() or QApplication([])
    base, _ = config_mod.load(platform="windows")
    saved = []
    w = SettingsWindow(base, {}, True, "#7C9CFF", saved.append, settings_path=tmp_path / "s.json")
    w.add_open_item()
    sid = next(iter(w.sc_rows))
    row = w.sc_rows[sid]
    row.label.setText("Spotify")
    w.shortcut_renamed(sid)
    row.target.setText("Spotify")
    w.save()
    assert saved[-1]["shortcuts"] == [{"id": sid, "label": "Spotify", "kind": "launch", "target": "Spotify"}]
    assert w.tools[st.shortcut_tool_id(sid)].icon == "app"


def test_mic_is_available_but_off_by_default():
    cfg, _ = config_mod.load(platform="windows")
    assert "mic" not in cfg["wheel"]["items"] and cfg["tools"]["mic"]["type"] == "mic"


def test_a_web_address_without_https_still_opens_as_a_link():
    def run(target):
        return st.shortcut_tool({"id": "x", "label": "x", "kind": "launch", "target": target})["run"]
    assert run("youtube.com") == "launch:https://youtube.com"
    assert run("www.youtube.com/watch?v=1") == "launch:https://www.youtube.com/watch?v=1"
    assert run("x.com") == "launch:https://x.com"
    assert run("https://mail.google.com") == "launch:https://mail.google.com"     # already a link
    for app in ("Spotify", "notepad.exe", "Visual Studio Code", r"C:\Tools\app.exe", "game.lnk", "run.bat"):
        assert run(app) == f"launch:{app}"                                      # apps stay apps
