# Orbit 0.3: phone + laptop link, new tools, redesign

Status: approved in conversation (mockup `redesign-v3`), 2026-12-03.

**Scope change, 2026-12-03:** the owner cut this to the Windows laptop app only. Goal 1 (the
phone link) and everything Android below are out; that work is parked on branch
`archive/phone-link`. Goals 2-5 and the redesign apply to the laptop.

## Why

Orbit turns buttons you already own (earbuds, volume keys, a keyboard knob) into a wheel of
tools. Today the phone app and the laptop app never talk to each other. The owner wants one
pair of earbuds, connected to the phone, to drive the laptop too, and to switch between the
two with one tap. The current look is a generic dark theme. It should become warm and
characterful (reference: chitti.cat) while staying clean and native.

## Goals

1. **Link.** Pair phone and laptop once (scan a QR code on the laptop). After that, one tap
   (the phone's Phone / Laptop switch, or the "Laptop" item on the phone's wheel) sends every
   button press to the laptop. The laptop's wheel gets a "Phone" item that hands control back.
2. **Open an app or link** as a wheel item on both platforms (GitHub issue #4).
3. **Mic tool.** Press mutes / unmutes the microphone (Windows, Android); turning changes the
   volume, so it works as a "call" tool.
4. **Bug fixes.** Icons missing with Qt 6.12 (found while building). Volume tool not changing
   the volume on Android (#6, #8). Scroll also moving the volume (#7), as far as the hardware
   allows. #1 is already fixed in 0.2.1 (Nothing OS x10 volume readings); keep its test.
5. **Redesign** every screen: phone app, desktop settings, the wheel and the HUD.

## Non-goals

- The laptop's own buttons controlling the phone (the link is phone -> laptop only).
- Moving the earbuds' Bluetooth audio between devices.
- Internet relay, accounts, more than one linked phone per laptop.
- macOS link UI testing (no Mac here). The macOS build must keep working; Mic is
  Windows / Android only.

## Anti-goals (would make it a failure even if it "works")

- Anyone else on the same Wi-Fi can drive the laptop.
- The phone controls the laptop silently when the link is down (presses must fall back to
  the phone, visibly).
- New internet traffic other than the local link.
- The redesign copies chitti's cat or breaks Android conventions (Back, insets, 48dp targets).

## Approaches considered

| | How | Trade-off |
|---|---|---|
| **A. Local Wi-Fi (chosen)** | Laptop listens on TCP 47810; phone connects; QR carries a secret key | Fast, private, no accounts. Needs same Wi-Fi (or Tailscale). Windows firewall must allow it. |
| B. Bluetooth phone->laptop | RFCOMM / BLE | Works without Wi-Fi, but Windows Bluetooth programming is fragile and the buds already use the link. |
| C. Cloud relay | Server in between | Works anywhere; needs internet, accounts and a server, and breaks "nothing leaves your devices". |

The owner picked A.

## Design

### Link protocol v1 (shared by Python and Kotlin)

- **Pairing code** (QR): `orbit://pair?v=1&id=<laptop id>&name=<laptop name>&k=<key>&p=<port>&h=<ip,ip>`.
  `id`: 16 hex chars. `k`: 32 random bytes, base64url without padding. `h`: the laptop's
  IPv4 addresses (Wi-Fi first). The phone stores all of it. "Make a new code" makes a new key,
  which unlinks the old phone.
- **Transport:** TCP, one UTF-8 line per message, max 4096 bytes per line.
- **Handshake** (nonces: 16 random bytes, base64url):
  1. phone -> `{"t":"hello","v":1,"id":<phone id>,"name":<phone name>,"n":<nc>}`
  2. laptop -> `{"t":"challenge","v":1,"id":<laptop id>,"n":<ns>,"mac":H(k,"orbit1|s|nc|ns")}`
  3. phone checks the laptop's mac (wrong key = not our laptop), then -> `{"t":"auth","mac":H(k,"orbit1|c|nc|ns")}`
  4. laptop checks it; both derive `sk = H(k,"orbit1|session|nc|ns")`.
  `H` = HMAC-SHA256, hex. Macs are compared in constant time. A failed handshake closes the
  connection.
- **Frames after the handshake:** `<seq> <mac> <json>`, `mac = H(sk, "<dir>|<seq>|<json>")`,
  dir `c` for phone->laptop, `s` for laptop->phone. `seq` starts at 1 and goes up by exactly
  one, so a frame cannot be replayed, reordered or bounced back.
- **Messages:** phone->laptop: `ev` (`k` = rotate|click|double|triple|hold, `d` = delta,
  `a` = action or null), `target` (`on` = phone is / is no longer driving the laptop), `ping`.
  Laptop->phone: `back` (hand control back), `pong`. Either side drops the link after 30 s
  of silence; the phone pings every 10 s.
- **Forwarded actions:** turns, presses, `select`, `open_wheel`, `last_tool`, `assistant`.
  Anything else a control is bound to (media keys, launch a phone app, phone shortcuts) still
  runs on the phone.
- **Discovery:** the phone first tries the stored addresses. If none answers, it broadcasts
  `ORBIT? <laptop id>` on UDP 47810; the laptop answers `ORBIT! <laptop id> <tcp port>` to
  the sender only. The UDP and TCP port are the same number, so one firewall rule covers both.
- **Test vectors** with fixed keys and nonces live in both test suites, so the Python and
  Kotlin code provably compute the same macs.

### Desktop (Python / Qt)

- `orbit/core/link.py`: the protocol, no Qt (pairing code, handshake, frames, key store).
- `orbit/link_server.py`: `QTcpServer` + `QUdpSocket` on the Qt main thread (no locks).
  Remote events enter the engine with the source `controller:link`, so the Volume tool changes
  the laptop's volume.
- Engine: a one-shot `phone` wheel item, shown only while a phone is driving the laptop.
- Key store: `%LOCALAPPDATA%\Orbit\link.json` (or `~/.orbit/link.json`).
- Installer: adds an inbound firewall rule for Orbit.exe on Private networks; uninstall
  removes it.

### Android (Kotlin / Compose)

- `core/Link.kt`: the same protocol, pure Kotlin (unit-tested on the JVM).
- `LinkClient`: one socket on `Dispatchers.IO`, reconnects with backoff (1 s up to 30 s),
  runs while Orbit is on and a laptop is linked. Its state (offline / connecting / linked) is
  a `StateFlow` for the UI.
- `Orbit.target` (Phone / Laptop): while Laptop is on and linked, the accessibility service
  forwards events instead of handling them. The engine steps aside: the wheel closes, the
  tool lets go, and the buds' volume is held (no passthrough, no duck). If the link drops, the
  target goes back to Phone and the HUD says so.
- A "Laptop" one-shot wheel item appears when a laptop is linked.
- Pairing: an in-app scanner (Google Play services code scanner, no camera permission), plus
  an `orbit://pair` link handler, so a scan from the phone's own camera app also works.
- New permissions: `INTERNET` (local link only), `MODIFY_AUDIO_SETTINGS` (mic mute), and a
  `<queries>` entry for launcher apps (the app picker).

### Tools

- **Open an app / link.** Desktop: a shortcut row can be "Press keys" or "Open app or link"
  (`launch:` action, which already exists). Android: "Open an app" in Customize, picked from
  installed apps.
- **Mic.** Press toggles the default microphone's mute (Windows Core Audio through pycaw;
  Android `AudioManager.setMicrophoneMute`); turning = volume. HUD: "Mic off" / "Mic on".

### Redesign ("Orbit, redrawn")

- Palette: stone `#DAD5CB`, card `#EEEBE5`, raised `#F6F4F0`, ink `#1B1A18`, ink-2 `#5C5850`,
  lavender `#B7A4FF` (where you are now), coral `#FF6A47` (needs you). Night: `#181715` /
  `#24221F` / `#F1EDE6`.
- Type: Bricolage Grotesque (OFL), bundled on both platforms; heavy and tight (-0.04em) for
  headings.
- Shapes: full pills for buttons and switches, 18 px rounded cards, a thick ink outline on
  the wheel.
- Mascot: a round earbud with a lavender ear tip and a moon on a dotted orbit; a worried
  face for errors. Drawn as vectors.
- Phone home: wordmark + on switch, headline that says what the buds drive now, mascot with
  a speech bubble, Phone / Laptop segmented switch, rows (current tool, Controls, Wheel,
  Devices). Error state: coral tag, plain words, one "Try again" button.
- Wheel: cream disc, ink outline, selected item ink-filled, lavender device item, a lavender
  moon on the rim pointing at the selection; HUD: ink pill with a lavender icon chip and a
  meter.
- Desktop settings: the same palette and pills via the stylesheet, plus a Devices section with
  the QR code.

## Constraints

- Python 3.11+, PySide6; Kotlin, minSdk 26, targetSdk 36. Existing tests stay green.
- No new runtime dependencies beyond the ones approved: `segno` (QR drawing), the Bricolage
  font, `play-services-code-scanner`.
- License: MIT + attribution. Keep "Based on Orbit by Yemcube" credit in About / README.

## Calls made by the builder (owner can override)

- Port 47810 (TCP + UDP).
- One linked phone per laptop; "Make a new code" replaces it.
- The phone keeps the link open while Orbit is on (instant switching, live status) rather
  than connecting on demand.
- Mic is a sticky tool (press = mute, turn = volume), not a one-shot item.
- Version 0.3.0 on both apps.

## Left to the builder

File layout inside each app, exact copy, animation timings, test structure.
