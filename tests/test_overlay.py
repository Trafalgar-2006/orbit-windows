"""The wheel and HUD (Overlay.qml) load. On Windows with the Microsoft Store Python,
Qt's QML plugins only load once PySide6's folder is on the DLL search path."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from orbit.core import config  # noqa: E402


def test_overlay_loads_and_has_both_windows():
    from orbit.ui.qtui import QtUI
    QApplication.instance() or QApplication([])
    cfg, _ = config.load(platform="windows")
    ui = QtUI(cfg)
    assert [w.objectName() for w in ui.windows] == ["orbitWheel", "orbitHud"]
