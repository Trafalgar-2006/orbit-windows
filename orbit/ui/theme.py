"""Orbit, redrawn: one palette and one font for Settings, the wheel and the HUD.

Warm stone and ink. Lavender marks "where you are now" (the picked tool, the On
switch). Coral marks "this needs you" (a warning). Night is the same world with
the lights down. Every text colour here passes WCAG AA (4.5:1) on its background.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("orbit.ui")
FONT_FILE = Path(__file__).with_name("fonts") / "BricolageGrotesque.ttf"
FAMILY = "Bricolage Grotesque"

LAVENDER = "#B7A4FF"
LAV_INK = "#2A2150"           # text on lavender (6.8:1)
CORAL = "#FF6A47"


@dataclass(frozen=True)
class Colors:
    ground: str      # window background
    card: str        # grouped rows
    raised: str      # fields, menus
    ink: str         # text
    ink2: str        # secondary text (>= 4.5:1 on ground and card)
    line: str        # hairlines
    warn: str        # warnings as text (>= 4.5:1)
    field: str       # input fill
    hover: str       # hover fill


DAY = Colors(ground="#DAD5CB", card="#EEEBE5", raised="#F6F4F0", ink="#1B1A18", ink2="#5C5850",
             line="#CFC9BE", warn="#9B3B22", field="#F6F4F0", hover="#E3DED5")
NIGHT = Colors(ground="#181715", card="#24221F", raised="#2D2B27", ink="#F1EDE6", ink2="#A8A296",
               line="#3A3732", warn="#FF8A6B", field="#2D2B27", hover="#36332E")


def colors(dark: bool) -> Colors:
    return NIGHT if dark else DAY


_loaded: str | None = None


def load_font() -> str:
    """Register the bundled font once; returns the family name to use (system font if it fails)."""
    global _loaded
    if _loaded is None:
        from PySide6.QtGui import QFontDatabase
        fid = QFontDatabase.addApplicationFont(str(FONT_FILE))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _loaded = fams[0] if fams else ""
        if not fams:
            log.warning("couldn't load %s; using the system font", FONT_FILE.name)
    return _loaded


# symbols the brand font doesn't draw (check marks, arrows, middle dots) come from these
FALLBACK = ("Segoe UI", "Segoe UI Symbol", "Helvetica Neue", "Arial")


def font():
    """The UI font: Bricolage Grotesque, falling back per character to the system's."""
    from PySide6.QtGui import QFont, QFontDatabase
    fam = load_font()
    f = QFontDatabase.systemFont(QFontDatabase.GeneralFont)
    f.setFamilies([*([fam] if fam else []), *FALLBACK, f.family()])
    return f
