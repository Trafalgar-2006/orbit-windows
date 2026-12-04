"""User settings from the Settings window, layered over config.toml.

config.toml stays the hand-edited source (with its comments); the window writes a
small settings.json next to the user config and this module applies it on load:

    {
      "wheel": {"order": ["volume", "scroll", ...],     # every tool, in wheel order
                "enabled": ["volume", "scroll"]},       # the ones switched on
      "default_tool": "volume",
      "appearance": "system",                           # system | dark | light
      "claude_shortcut": "ctrl+alt+v",                  # Claude's Quick Entry shortcut
      "scroll": {"max_gain": 3.5, "notches_per_detent": 1.0},   # this computer's scroll feel
      "shortcuts": [{"id": "sc1a2b", "label": "Snip", "keys": "win+shift+s"}],
                                                        # wheel items that press a key combo
      "gestures": {"click": "media:play_pause", "double": "open_wheel",
                   "triple": "last_tool", "hold": ["keys:ctrl+alt+v", "..."]}
    }

A gesture set to "open_wheel" joins gestures.open_wheel; any other action removes
it from there. Missing keys keep what config.toml says.
"""
from __future__ import annotations

import copy
import json
import re
import logging
from pathlib import Path

from orbit.core import config as config_mod

log = logging.getLogger("orbit.settings")

GESTURES = ("click", "double", "triple", "hold")
OPEN_WHEEL = "open_wheel"


def path() -> Path:
    return config_mod.user_config_path().with_name("settings.json")


def load(p: Path | None = None) -> dict:
    """settings.json, cleaned: it can be edited by hand, so anything malformed is dropped
    here, once, rather than tripping up the Settings window or the engine later."""
    p = p or path()
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        log.exception("settings.json unreadable, ignoring it")
        return {}
    if not isinstance(s, dict):
        log.warning("settings.json isn't a settings object, ignoring it")
        return {}
    if "shortcuts" in s:
        s["shortcuts"] = clean_shortcuts(s["shortcuts"])
    return s


def clean_shortcuts(raw) -> list[dict]:
    """The usable shortcut rows: text fields only, ids as text, unusable rows dropped."""
    out = []
    for sc in raw if isinstance(raw, list) else []:
        if not isinstance(sc, dict) or sc.get("id") in (None, ""):
            continue
        sc = {**sc, "id": str(sc["id"])}
        if not isinstance(sc.get("label"), str):
            sc["label"] = "Open" if sc.get("kind") == "launch" else "Shortcut"
        if shortcut_usable(sc):
            out.append(sc)
        else:
            log.warning("settings.json: dropped an unusable shortcut (%s)", sc["id"])
    return out


def save(s: dict, p: Path | None = None) -> Path:
    p = p or path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2), encoding="utf-8")
    tmp.replace(p)
    return p


def shortcut_tool_id(sid: str) -> str:
    return f"shortcut_{sid}"


def shortcut_usable(sc: dict) -> bool:
    """A saved shortcut that does something: keys to press, or an app / link to open."""
    if not isinstance(sc, dict) or not sc.get("id"):
        return False
    if sc.get("kind") == "launch":
        return isinstance(sc.get("target"), str) and bool(sc["target"].strip())
    return isinstance(sc.get("keys"), str) and bool(sc["keys"].strip())


# "youtube.com", "www.x.com/watch?v=1": a website someone typed without https://
_SITE = re.compile(r"(?i)^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.([a-z]{2,24})(:\d+)?([/?#]\S*)?$")
_FILE_TYPES = {"exe", "lnk", "bat", "cmd", "msc", "ps1", "vbs", "url", "msi", "cpl", "txt", "pdf"}


def as_link(target: str) -> str:
    """An app name or path stays as it is; a bare web address gets https:// in front."""
    t = target.strip()
    m = _SITE.match(t)
    if "://" in t or not m or m.group(3).lower() in _FILE_TYPES:
        return t
    return "https://" + t


def shortcut_tool(sc: dict) -> dict:
    """A one-shot wheel item: presses a key combo, or opens an app or link, when picked."""
    if sc.get("kind") == "launch":
        return {"type": "action", "label": sc.get("label") or "Open", "icon": "app",
                "run": f"launch:{as_link(sc['target'])}"}
    return {"type": "action", "label": sc.get("label") or "Shortcut", "icon": "keyboard",
            "run": f"keys:{sc['keys']}"}


def gesture_action(cfg: dict, g: str):
    """What a gesture does in a (merged) config: 'open_wheel', an action string/list, or 'none'."""
    opens = cfg["gestures"].get("open_wheel", [])
    opens = [opens] if isinstance(opens, str) else opens
    if g in opens:
        return OPEN_WHEEL
    return cfg["gestures"].get(g, "none")


def wheel_order(cfg: dict) -> tuple[list[str], list[str]]:
    """(every tool in wheel order, the enabled ones) for a config."""
    enabled = list(cfg["wheel"]["items"]) or list(cfg["tools"])
    order = enabled + [t for t in cfg["tools"] if t not in enabled]
    return order, enabled


def apply(cfg: dict, s: dict) -> dict:
    """cfg with settings `s` layered on. Unknown tool ids are dropped, never fatal."""
    cfg = copy.deepcopy(cfg)
    sc_feel = s.get("scroll") or {}
    if "scroll" in cfg["tools"]:
        for k in ("max_gain", "notches_per_detent"):
            if isinstance(sc_feel.get(k), (int, float)) and sc_feel[k] > 0:
                cfg["tools"]["scroll"][k] = float(sc_feel[k])
    if s.get("claude_shortcut"):
        cfg.setdefault("claude", {})["shortcut"] = s["claude_shortcut"]
    added = []
    for sc in s.get("shortcuts") or []:
        if shortcut_usable(sc):
            tid = shortcut_tool_id(sc["id"])
            cfg["tools"][tid] = shortcut_tool(sc)
            added.append(tid)
    w = s.get("wheel") or {}
    if added and "enabled" not in w:            # no saved order yet: new shortcuts join the wheel
        cfg["wheel"]["items"] = [t for t in cfg["wheel"]["items"] if t in cfg["tools"]] + added
    if "enabled" in w:
        order = [t for t in w.get("order", []) if t in cfg["tools"]]
        order += [t for t in cfg["tools"] if t not in order]
        enabled = set(w["enabled"])
        items = [t for t in order if t in enabled]
        if items:
            cfg["wheel"]["items"] = items[:12]
    if s.get("appearance") in config_mod.APPEARANCES:
        cfg["ui"]["appearance"] = s["appearance"]
    if s.get("wheel_media") in ("resume", "pause", "off"):
        cfg["wheel"]["media"] = s["wheel_media"]
    dt = s.get("default_tool")
    if dt in cfg["tools"]:
        cfg["default_tool"] = dt
    g = cfg["gestures"]
    opens = g.get("open_wheel", [])
    opens = [opens] if isinstance(opens, str) else list(opens)
    for name, act in (s.get("gestures") or {}).items():
        if name not in GESTURES:
            continue
        if act == OPEN_WHEEL:
            if name not in opens:
                opens.append(name)
            g.pop(name, None)
        else:
            if name in opens:
                opens.remove(name)
            g[name] = act
    g["open_wheel"] = opens
    return cfg
