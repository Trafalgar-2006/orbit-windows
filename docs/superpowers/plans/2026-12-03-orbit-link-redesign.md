# Orbit 0.3 for Windows (Tools, Fixes, Redesign) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Scope change (2026-12-03, owner):** "just make it for the laptop ... let's just stick to the laptop". The phone app and the phone-laptop link are out. That work is kept, unmerged, on branch `archive/phone-link`.

**Goal:** A finished Windows Orbit 0.3: Open-app/link wheel items, a Mic mute tool, the Windows bug fixes, and every laptop screen redrawn in the "Orbit, redrawn" style.

**Architecture:** Extend the existing desktop app in place: settings model (`orbit/core/settings.py`), tools (`orbit/core/tools.py`), Windows output (`orbit/platform/windows/output.py`), Settings window (Qt Widgets) and overlay (QML).

**Tech Stack:** Python 3.11, PySide6 6.12, pycaw, pytest, PyInstaller.

**Spec:** `docs/superpowers/specs/2026-12-03-orbit-link-redesign-design.md` (goals 2-5 and the redesign section; the link sections no longer apply)

## Global Constraints

- Palette: stone #DAD5CB, card #EEEBE5, raised #F6F4F0, ink #1B1A18, ink-2 #5C5850, line #CFC9BE, lavender #B7A4FF, lav-ink #2A2150, coral #FF6A47; night #181715 / #24221F / #2D2B27 / #F1EDE6 / #A8A296 / #3A3732.
- Font: Bricolage Grotesque (OFL, `orbit/ui/fonts/`), loaded with QFontDatabase. Version 0.3.0.
- `python -m pytest -q tests` stays green; nothing under `android/` changes.

## Review Focus

1. A saved settings.json from 0.2.1 (shortcuts without a kind) still loads and works.
2. "Open app or link" with an empty or missing target does nothing harmful.
3. No microphone (or pycaw can't reach it): the Mic tool says so instead of crashing.
4. Light, dark and "match system" all stay readable (contrast) in Settings, wheel and HUD.
5. A second launch of Orbit.exe always shows Settings (issue #2).

---

### Task 0: Fix blank icons (Qt 6.12) — done (3e0925d)

### Task 1: Open an app or link from the wheel
- [ ] Test: `settings.apply` with `{"id":"a1","label":"Spotify","kind":"launch","target":"spotify"}` yields an `action` tool with run `launch:spotify` and icon `app`; an old shortcut without `kind` still yields `keys:`; an empty target is dropped.
- [ ] `shortcut_tool(sc)` handles `kind`; the Shortcuts rows in Settings get a "Keys / Open" choice and a target field. Green. Commit.

### Task 2: Mic tool
- [ ] Test with a fake output: `MicTool` press toggles `out.mic_toggle()` and the HUD says "Mic off" / "Mic on"; turning steps the volume; `mic_toggle()` returning None → HUD "No microphone found".
- [ ] `Output.mic_toggle() -> bool | None` (base: None); Windows: pycaw default capture endpoint mute. `mic` tool in config.toml (off the wheel by default). Green. Commit.

### Task 3: Windows fixes
- [ ] #2: launching Orbit when it's already running opens Settings (exists); a plain first launch that isn't autostart also opens Settings. Test the argument rule.
- [ ] Commit.

### Task 4: Redesign
- [ ] Settings window: palette, font, pill buttons, cards, light + dark.
- [ ] Wheel + HUD (QML): cream disc with ink outline, ink-filled selection, lavender moon on the rim; ink pill HUD with lavender chip and meter. Dark appearance keeps the same shapes.
- [ ] Tray icon colors. Screenshots (offscreen grab) in both appearances, fix what looks wrong. Commit.

### Task 5: Build and finish
- [ ] Version 0.3.0, release notes, README.
- [ ] `python packaging/windows/build_exe.py` + `tools/startup_check.py` on the result; Inno Setup installer if `iscc` exists.
- [ ] Full tests, whole-branch review, fix findings, final commit.
