# Orbit 0.3 (Link, Tools, Redesign) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let earbuds on the phone drive the laptop (one-tap switch), add Open-app and Mic tools, fix the known bugs, and redraw every screen in the "Orbit, redrawn" style.

**Architecture:** A small shared protocol (HMAC-authenticated JSON lines over TCP) implemented twice: `orbit/core/link.py` (pure Python) and `core/Link.kt` (pure Kotlin), proved identical by shared test vectors. The laptop runs a Qt `QTcpServer`; the phone runs a coroutine client. The phone decides where each event goes (`Orbit.target`); remote events enter the laptop engine like any other control.

**Tech Stack:** Python 3.11, PySide6 6.12, pytest, segno; Kotlin 2.1, Compose (BOM 2025.05.01), JUnit 4, play-services-code-scanner.

**Spec:** `docs/superpowers/specs/2026-12-03-orbit-link-redesign-design.md`

## Global Constraints

- Port 47810, TCP and UDP. Protocol version 1. Max line 4096 bytes. Ping every 10 s, drop after 30 s of silence.
- HMAC-SHA256 hex; mac strings: `orbit1|s|nc|ns`, `orbit1|c|nc|ns`, `orbit1|session|nc|ns`, frames `<dir>|<seq>|<json>`.
- Pairing URI: `orbit://pair?v=1&id=&name=&k=&p=&h=` (k = 32 bytes base64url, no padding; id = 16 hex).
- Remote event source on the laptop: `controller:link`.
- Palette: stone #DAD5CB, card #EEEBE5, raised #F6F4F0, ink #1B1A18, ink-2 #5C5850, lavender #B7A4FF, lav-ink #2A2150, coral #FF6A47; night #181715 / #24221F / #2D2B27 / #F1EDE6 / #A8A296.
- Font: Bricolage Grotesque (OFL), bundled. Version 0.3.0.
- Existing tests stay green: `python -m pytest -q tests`, `./gradlew testDebugUnitTest`.

## Review Focus

1. Wrong key / stranger on the Wi-Fi: a client with a bad mac never gets an event into the engine. (Task 1, 2)
2. Replayed or reordered frame: rejected, connection closed. (Task 1, 3)
3. Laptop asleep / link drops while Laptop is the target: phone falls back to Phone, says so, nothing lost. (Task 4)
4. Huge or junk line from the network (no newline, invalid JSON, wrong types): dropped without a crash. (Task 1, 2)
5. Phone app restarted while Laptop was selected: starts on Phone, never stuck forwarding. (Task 4)

---

### Task 0: Fix blank icons (Qt 6.12)

**Files:** Modify `orbit/ui/assets.py`, `packaging/windows/build_exe.py`; Test: existing `tests/test_settings_window.py::test_rows_in_order_menu_first`.

- [ ] Run the failing test (FAIL: icon isNull).
- [ ] Import `PySide6.QtSvg` in `orbit/ui/assets.py` so the SVG plugin is ready before any QIcon is built (Qt 6.12 no longer loads it on demand for file-based QIcons).
- [ ] Test passes; suite green. Add `PySide6.QtSvg` hidden import to the PyInstaller build. Commit.

### Task 1: Python link protocol (`orbit/core/link.py`)

**Interfaces – Produces:**
- `PORT = 47810`, `VERSION = 1`, `MAX_LINE = 4096`, `FORWARDABLE = {"select", "open_wheel", "last_tool", "assistant"}`
- `new_key() -> str`, `new_id() -> str`, `mac(key: bytes, msg: str) -> str`, `b64e(b) -> str`, `b64d(s) -> bytes`
- `pair_uri(laptop_id, name, key, port, hosts) -> str`; `parse_pair_uri(uri) -> Pairing | None`
- `ServerHandshake(key: bytes, laptop_id: str)`: `.on_hello(dict) -> dict | None`, `.on_auth(dict) -> Session | None`
- `ClientHandshake(key, phone_id, name)`: `.hello() -> dict`, `.on_challenge(dict) -> dict | None`, `.session`
- `Session(sk: bytes, send_dir: str, recv_dir: str)`: `.seal(obj) -> str`, `.open(line) -> dict | None`
- `msg_to_event(msg) -> InputEvent | None` (validates `k`, `d` int in -20..20, `a` in FORWARDABLE or None)
- `LinkStore(path)`: `.load() -> dict`, `.save(dict)`; fields `id`, `key`, `phone`

- [ ] Write `tests/test_link.py`: fixed vectors (key = bytes(range(32)), nc = b64e(b"\x01"*16), ns = b64e(b"\x02"*16)) → server mac, client mac, session key; full round trip; wrong key rejected; replayed, out-of-order and bounced frames → None; oversized / non-JSON / wrong-typed messages → None; pair URI round trip.
- [ ] Run: FAIL. Implement with stdlib only (`hmac.compare_digest` for every check). Run: PASS. Commit.

### Task 2: Laptop link server + Phone wheel item

**Files:** Create `orbit/link_server.py`; modify `orbit/app.py`, `orbit/core/engine.py`; Test `tests/test_link_server.py`, `tests/test_engine.py`.

**Interfaces – Produces:** `LinkServer(store, post, on_change)`: `.start() -> bool`, `.stop()`, `.state` ("off" | "waiting" | "linked"), `.driving`, `.phone_name`, `.code() -> str`, `.new_code() -> str`, `.unlink()`, `.hand_back()`. Engine: `set_remote(driving: bool, hand_back: Callable[[], None])` adds/removes one-shot item `phone` at the end of the wheel.

- [ ] Tests: plain-socket client against `LinkServer` on 127.0.0.1: good handshake → linked; `ev` rotate +2 → posted `InputEvent(ROTATE, 2, "controller:link")`; bad key → closed, nothing posted; `target on` → driving. Engine: `set_remote(True, cb)` adds `phone`; committing it calls `cb`.
- [ ] Implement (UDP discovery answers only its own id; a new phone connection replaces the old; 30 s idle timeout). Wire into `app.py` and the tray status. Green. Commit.

### Task 3: Kotlin link protocol (`core/Link.kt`)

**Interfaces – Produces:** `object Link` (constants, `mac`, `b64e/b64d`, `parsePairUri`, `route(target, linked, ev)`), `Pairing`, `ClientHandshake`, `Session`, `eventMessage(ev): String?`, a minimal flat-JSON encoder/parser (org.json is stubbed in JVM tests).

- [ ] `LinkTest.kt`: the same vectors as Task 1; replay / reorder / bounce rejected; pair URI edge cases; `eventMessage` drops non-forwardable actions; `route` rules.
- [ ] Implement (javax.crypto.Mac, SecureRandom, java.util.Base64). Green. Commit.

### Task 4: Phone link client + target switching

**Files:** Create `LinkClient.kt`, `LinkStore.kt`; modify `Orbit.kt`, `OrbitAccessibilityService.kt`, `core/Engine.kt` (`standBy`), `core/Tools.kt` (`laptop` item), `AndroidManifest.xml`.

**Interfaces – Produces:** `Orbit.link.state: StateFlow<LinkState>` (Unpaired / Offline / Connecting / Linked(name)), `Orbit.target: StateFlow<Target>` (PHONE / LAPTOP, never persisted), `Orbit.setTarget(t)`, `LinkClient.send(ev): Boolean`.

- [ ] Client: stored hosts first (2 s timeout), then UDP discovery, handshake, read loop, ping 10 s, backoff 1 s → 30 s. `back` → PHONE. Drop while LAPTOP → PHONE + HUD "Laptop offline".
- [ ] Service routes events with `Link.route`; target change → `engine.standBy()` and `target on/off` to the laptop.
- [ ] Green. Commit.

### Task 5: Pairing UI on both sides + end-to-end on the Pixel 8a

- [ ] Desktop Settings "Devices": QR (segno), "Make a new code", linked phone row + Unlink. Test it.
- [ ] Android: Devices screen with in-app scanner (GmsBarcodeScanning), `orbit://pair` deep link, Unlink.
- [ ] E2E: desktop from source, `adb shell am start -d "<uri>"`, switch to Laptop, inject events through the debug broadcast, confirm in the laptop log; stop the desktop → phone shows Offline and Phone. Commit.

### Task 6: Open-app and Mic tools

- [ ] Desktop: shortcut kind `keys` | `launch`; `MicTool` (press toggles mute via `out.mic_toggle()`, turn = volume; Windows via pycaw). Tests with a fake output.
- [ ] Android: `MicTool` (`Actions.micToggle()`), app items from settings (`apps`), "Add an app" picker. Tests.
- [ ] Green. Commit.

### Task 7: Android volume bugs (#6, #8, #7)

- [ ] Reproduce on the Pixel with the debug log, write a failing JVM test for the root cause, fix it in the shared function, keep every VolumeDial test. Commit with the evidence.

### Task 8: Redesign

- [ ] Fonts on both platforms (OFL.txt included).
- [ ] Android theme (light + night), home screen per mockup, Compose `Mascot(mood)`, error card.
- [ ] Wheel + HUD on both platforms (cream disc, ink outline, ink selection, lavender device item and moon, ink pill HUD).
- [ ] Desktop settings stylesheet and paint code.
- [ ] Screenshots (phone light / dark / large font via adb; desktop via Qt grab), fix what looks wrong. Commit.

### Task 9: Release builds, docs, review

- [ ] Version 0.3.0, release notes, README (Link, new tools), firewall rule in `orbit.iss`.
- [ ] Release APK; PyInstaller app + `tools/startup_check.py`; installer if Inno Setup exists.
- [ ] Full test runs, Android lint, whole-branch review (code + security reviewers), fix findings, final commit.
