# AGENTS.md — context for AI agents and developers

This file gives the full working context for continuing development on a Linux machine.

## Project

**Korugu Kontrol Editor** — a cross-platform (Windows/Linux/macOS) replacement for KORG Kontrol Editor for the
**original KORG nanoPAD** (USB `VID_0944 / PID_010E`, code `X07840`, SySex project `000103H`).
It consists of a pure-Python core (`korugu/`) with a CLI and a PySide6 Qt Widgets GUI (`korugu_gui/`).
Inspired by the author's NRGZ project (MIDI guitar configurator: pure-Python CLI + Qt panel + tests + docs + captures).

Current state: **working and verified on Windows 10 with a real nanoPAD**; 22 unit tests pass.
Linux/macOS transport uses `mido` + `python-rtmidi` and is not yet tested on real hardware.

## Layout

```
korugu/                 core, no Qt dependency
  protocol.py           SysEx frame builder/parser, 7<->8 packing, Scene/Global/XYPad/TriggerPad dataclasses
  containers.py         KORG Kontrol Editor files: .nanopad_set (1120 B), .nanopad_glob (96 B), .nanopad_data (272 B)
  transport.py          WinMM (ctypes, Windows) / mido (Linux/macOS) transports; port listing and auto-pairing
  device.py             NanoPadSession: discover, read_scene, read_global, read_scene_set, write_scene, write_global,
                        change_scene, write_scene_to_memory, write_scene_to_slot, write_scene_set
  profiles.py           DeviceProfile dataclass + registry (only nanoPAD implemented; PLANNED notes for others)
  ops.py                defaults, transpose, chromatic layout, backup JSON, diff
  cli.py, __main__.py   `python -m korugu ...` CLI
korugu_gui/             PySide6 GUI: app.py, i18n.py (EN keys + RU dictionary), __init__.py
tests/                  unittest + fixtures (Korg reference .nanopad_set/.nanopad_glob) + FakeTransport emulator
docs/                   protocol.md, devices.md, research.md
reference/              official nanoPAD MIDI Implementation text (Korg, 2008-12-04)
captures/               live probe-01.jsonl, JSON dumps, backups, GUI screenshots (en/ru)
```

## Commands

```bash
python -m unittest discover -s tests -v      # 22 tests, no hardware required
python -m korugu list / info
python -m korugu dump-scene --json scene.json --syx scene.syx
python -m korugu dump-global --json global.json
python -m korugu backup -o backup.json
python -m korugu write-scene backup.json --scene-index 2 --slot 2 --yes --verify
python -m korugu restore backup.json --yes   # destructive on device: writes global + all 4 scenes
python -m korugu diff a.json b.json
python -m korugu monitor
python -m korugu_gui [--connect] [--lang en|ru] [--tab 0..3] [--screenshot out.png] [--screenshot-delay ms]
```

Dependencies: core — none; GUI — `PySide6-Essentials`; Linux/macOS transport — `mido` + `python-rtmidi`.
On Linux no Korg driver is needed (USB-MIDI class device; ports `nanoPAD PAD` / `nanoPAD CTRL`).
Run everything from the project root (imports `korugu` / `korugu_gui` resolve from there).

## Hard facts about the protocol (verified on a live device; details in docs/protocol.md)

- Frame: `F0 42 4g 00 01 03 00 cd ... F7`; `4g` = `0x40 | global_channel`; software project `00 01 03`.
- Host→device: scene dump request `1F 10 00`; global dump request `1F 0E 00`; scene change `1F 14 0s`;
  scene write (RAM→memory slot s) `1F 11 0s`. Universal identity `F0 7E 7F 06 01 F7`; search device `F0 42 50 00 dd F7`.
- Device→host: scene dump `7F 7F 02 02 14 40 + 275 packed bytes` (13-byte header, total 289 B) → 240 bytes;
  global dump `7F 4B 51 + 74 packed bytes` (total 85 B) → 64 bytes; replies `5F 23 00` ACK, `5F 24 00` NAK,
  `5F 21 00` Write Completed, `5F 22 00` Write Error, `5F 4F 0s` Scene Change.
- 7→8 packing: bit j (LSB numbering, j=0..6) of the first byte = MSB (bit 7) of data byte j; next 7 bytes = low 7 bits.
- No checksum anywhere. Scene data 240 B / global 64 B layouts: TABLE 1/2 in docs/protocol.md.
- Global bytes 3..63 are officially dummy but the device returns non-zero tail bytes — preserve them as read (`Global.opaque`).
- Scene Change returns two frames (`scene_change` + `ack`); a dump request returns only the *current* scene, so reading a scene set
  cycles `change_scene(i)` → `read_scene()` for i=0..3 (optionally `restore`).
- Write path: `change_scene(slot)` → Scene Data Dump → `1F 11 0slot` (Scene Write Request) → Write Completed; verified with identical data.
- KORG Editor files wrap the same 240/64-byte payloads in 32-byte containers (`7840ScnS`, `7840ScnD`, `7840GlbD`); see docs/research.md.

## Conventions and requirements

- All code, comments, docstrings, CLI output and docs are in **English**.
- Russian is allowed **only** in `korugu_gui/i18n.py` (RU dictionary). UI strings go through `tr()`; English keys are the source.
  Language is switched live via **View → Language** (or `set_language("ru")`), default English.
- Do not rename existing public API / dataclass fields / JSON keys (`format`, `version`, `device`, `global`, `scenes`, ...)
  without updating tests, GUI and docs.
- Tests use no hardware: `tests/test_device.py` contains `FakeTransport` emulating the device; keep it in sync with protocol changes.
- Never run destructive writes (`restore`, GUI Write all) on a device without a backup; `captures/device-backup.json` holds the user's current scenes.

## Known gaps / next tasks

1. Verify `mido` transport and GUI on Linux (`pip install PySide6-Essentials mido python-rtmidi`; `amidi -l`, `python -m korugu list`).
2. Add nanoPAD2 (`X10830`, dev_id `00 01 12 00`, 16 pads × 6 bytes, 97-byte scene, containers `0830*`) — see docs/devices.md.
3. Packaging/CI (PyInstaller/AppImage/etc.) if needed; NRGZ is the reference pattern.
4. Unverified: full write of modified scenes/global to hardware, other devices, macOS.


## Recent changes (2026-12-23)

- Added `NanoPadLineArt` (vector line-art of the device, clickable pads) to the Scenes tab; backup copies are in `backups/`.
- Monitor tab auto-starts when opened while connected; status label shows the monitoring state (EN/RU).
- Files: GUI opens/saves `.nanopad_set` and `.nanopad_glob`; core/CLI also handle `.nanopad_data` (single scene).
