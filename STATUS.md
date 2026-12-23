# Project Status

Date: 2026-12-23. Project: **Korugu Kontrol Editor** (`C:\Users\omega9\MEGAsync\Korugu Kontrol Editor\`;
Linux working copy `/home/omega9/GIT/Korugu Kontrol Editor/`).
All code, comments and docs are in English; Russian exists only as GUI localization in `korugu_gui/i18n.py`
(enabled via View → Language → Русский).

## What exists

- **Protocol** (original nanoPAD, X07840): `docs/protocol.md` — frame `F0 42 4g 00 01 03 00`, requests
  `1F 10 00` / `1F 0E 00` / `1F 14 0s` / `1F 11 0s`, dumps `7F 7F 02 02 14 40` (240 bytes) and `7F 4B 51` (64 bytes),
  replies `5F 23/24/21/22/4F`, 7→8-bit packing, no checksum.
- **Core** `korugu/`: `protocol.py`, `containers.py` (`.nanopad_set` 1120, `.nanopad_glob` 96, `.nanopad_data` 272),
  `alsa.py` (native Linux ALSA: sequencer via `libasound` ctypes, rawmidi fallback, MIDI stream/reassembly decoder),
  `transport.py` (backend selection: Linux `aseq` → `rawmidi` → `mido`; Windows `winmm` → `mido`; macOS `mido`),
  `device.py` (session), `profiles.py`, `ops.py`, `cli.py`.
- **CLI** `python -m korugu`: list, info, dump-scene, dump-global, backup, restore, write-scene, write-global,
  scene, scene-write, diff, inspect, monitor — English output; `--backend {auto,alsa,aseq,rawmidi,winmm,mido}`.
- **GUI** `korugu_gui/` (PySide6): tabs Scenes / Global / Tools / Monitor, View → Language (English default, Русский),
  File/Device/Help menus, `--lang`, `--tab`, `--connect`, `--screenshot`.
- **Tests** `tests/`: 36 tests pass (`python -m unittest discover -s tests -v`), including `test_alsa.py`.
- **Docs**: `README.md`, `docs/protocol.md`, `docs/devices.md`, `docs/research.md`, `AGENTS.md`, `reference/nanoPAD_MIDIimp.txt`.

## Verified on a live nanoPAD (Windows 10, Python 3.15, PySide6 6.12.1)

- `python -m korugu list / info`: ports, identity reply `F0 7E 00 06 02 42 03 01 00 00 29 00 00 00 F7`, search reply with channel 0.
- `dump-scene`: scene `Chromatic 0`, 12 pads (39,48,45,43,51,49,36,38,40,42,44,46), X-Y CC#2/CC#64.
- `dump-global`: `00 01 7f … 5a 00 79 01 a7 01 7f 00 0b 00 0b ff ff ff ff`.
- `backup`: all 4 scenes (`Chromatic 0..3`) + global read.
- `write-scene --slot 0 --yes --verify`: change_scene + dump + Scene Write + read-back match (same data as already stored).
- GUI: connect, read all scenes, edit model reactivity, language switch EN→RU→EN preserves connection/data (current screenshot: `screenshot.png`).

## Verified on a live nanoPAD (Linux, Python 3.14, PySide6 6.12.1)

- Native ALSA `aseq` backend (no third-party Python packages): `list`, `info` (identity + search replies),
  `dump-scene`, `dump-global`, `backup` (all 4 scenes + global); `backup` output matches rawmidi/mido reads.
- Native ALSA `rawmidi` fallback (`/dev/snd/midiC3D0`): `info`, `dump-scene`, `backup` work.
- `write-scene` with changed data: scene 0 renamed to `Aseq write`, Pad 1 note 48 → 60; write + readback via `aseq`
  matches; reloading from memory via `aseq` and reading via `rawmidi` both return the modified scene.
  Original scene restored via `rawmidi` write + readback matches; final scene is `Chromatic 0`, Pad 1 note 48.
- GUI: offscreen launch with auto backend connects over `aseq`, reads all scenes; screenshots checked (EN/RU).
- `mido` + `python-rtmidi` fallback on Linux also works; all 36 unit tests pass.

## Not tested / intentionally skipped

- `restore` and GUI "Write all to device" (overwrites all slots) — implemented, not executed on the device.
- `write-global` with changed values — not sent.
- macOS (CoreMIDI via `mido` + `python-rtmidi`) — not run yet.
- Packaging (PyInstaller/CI/AppImage) — not done.
- Other devices (nanoPAD2, nanoKONTROL2, nanoKEY2) — profile stub + plan only (`docs/devices.md`).

## Next steps

1. Verify the `mido`/CoreMIDI backend and GUI on macOS.
2. Add nanoPAD2 (`X10830`, dev_id `00 01 12 00`, 16 pads × 6 bytes, scene 97 bytes, `0830*` containers) and test on hardware.
3. Optionally add nanoKONTROL2 / nanoKEY2 (family protocol, see SysEx Controls).
4. Add packaging and CI modeled on NRGZ (Windows zip, Linux tarball/AppImage, macOS dmg).
