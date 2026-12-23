# Korugu Kontrol Editor

Cross-platform configurator for **KORG nanoPAD** (original, USB `VID_0944/PID_010E`, internal code `X07840`) —
a free replacement for KORG Kontrol Editor, plus a CLI and a pure-Python protocol library.
Inspired by [NRGZ](https://github.com/Omega9/NRGZ) for the You Rock Guitar.

![Scenes tab](captures/gui-en-connected.png)

## Layout

| Path | Contents |
|---|---|
| `korugu/` | Pure-Python core (no Qt): SysEx protocol, KORG Editor containers, transports (native Linux ALSA, WinMM, mido fallback), device session, operations, CLI |
| `korugu_gui/` | Qt Widgets panel (PySide6): `app.py`, EN/RU translations in `i18n.py` |
| `tests/` | `unittest`: codec, containers (byte-exact), session on an emulated device, ALSA parsers/decoder — 36 tests |
| `docs/` | `protocol.md` (verified nanoPAD protocol), `devices.md`, `research.md` (editor files, links) |
| `reference/` | Official Korg `nanoPAD MIDI Implementation` (Rev 1.00, 2008.12.04) |
| `captures/` | Live SysEx captures, JSON dumps/backups, GUI screenshots |
| `AGENTS.md` | Short context for AI agents / new developers: what is known, verified and how to continue |

## Run

```bash
# GUI (Windows: WinMM via ctypes; Linux: native ALSA via ctypes;
# macOS or optional Linux fallback: mido + python-rtmidi)
python -m pip install PySide6-Essentials
python -m pip install mido python-rtmidi        # macOS or optional Linux fallback
python -m korugu_gui                            # UI language: English by default
python -m korugu_gui --lang ru                  # start in Russian
python -m korugu_gui --connect                  # connect and read the device on startup

# CLI
python -m korugu list
python -m korugu info
python -m korugu dump-scene --json scene.json --syx scene.syx
python -m korugu dump-global --json global.json
python -m korugu backup -o backup.json          # global + all 4 scenes
python -m korugu write-scene backup.json --scene-index 2 --slot 2 --yes --verify
python -m korugu restore backup.json --yes      # global + scenes 0..3
python -m korugu diff a.json b.json
python -m korugu monitor

# Tests
python -m unittest discover -s tests -v
```

`pip install -e .` provides the `korugu` and `korugu-editor` console scripts. The core has no third-party dependencies.

## Transport backends

`--backend` (CLI) selects a transport; `auto` uses this order:

| Platform | `auto` order | Notes |
|---|---|---|
| Windows | `winmm` → `mido` | WinMM via ctypes, no pip packages |
| Linux | `aseq` → `rawmidi` → `mido` | `aseq`: ALSA sequencer via `libasound` (ctypes); `rawmidi`: `/dev/snd/midiC*D*` fallback; `mido` as last fallback |
| macOS | `mido` | requires `mido` + `python-rtmidi` |

Explicit values: `auto`, `alsa` (`aseq` → `rawmidi`), `aseq`, `rawmidi`, `winmm`, `mido`.
The native Linux backends need no third-party Python packages and work alongside PipeWire.

## Launch scripts

| Script | Platform | Purpose |
|---|---|---|
| `run-windows.bat` | Windows | GUI with a console window; connects on startup |
| `run-windows-silent.vbs` | Windows | GUI without a console window (for a desktop shortcut) |
| `run-linux.sh` | Linux | GUI; checks Python and PySide6, connects on startup |
| `korugu-cli.bat` | Windows | CLI wrapper, e.g. `korugu-cli.bat info` |
| `korugu-cli.sh` | Linux | CLI wrapper, e.g. `./korugu-cli.sh info` |

All launchers `cd` into the project folder themselves and forward extra arguments (`--lang ru`, `--tab 3`, ...).
On Linux run `chmod +x run-linux.sh korugu-cli.sh` once after copying.

## Interface language

The GUI is English by default. **View → Language → Русский** switches the whole interface to Russian live
(no restart; connection, edited data and selected scene are preserved). The Russian strings live only in
`korugu_gui/i18n.py`; English message keys are the source strings.

## What it can do

Reproduces KORG Kontrol Editor: 4 scenes (name, X-Y Pad and Pad-Touch, 12 Trigger Pads with 8 Note/CC numbers,
Momentary/Toggle, CC off/on, Roll/Flam), Global data (MIDI channel, Velocity Curve, Const Velocity),
read/write scene / scene set / global, open/save `.nanopad_set` and `.nanopad_glob`, export `.syx` dumps.
Extras: JSON backup/restore, scene transpose, chromatic pad layout, copy/reset scene, MIDI monitor,
diff/inspect CLI commands, scriptable library API.

## Platforms and status

- **Windows 10** (Python 3.15, PySide6 6.12.1): verified on a live nanoPAD — see `STATUS.md`.
- **Linux** (Python 3.14, PySide6 6.12.1): verified on a live nanoPAD with the native ALSA backend
  (`aseq` primary, `rawmidi` fallback, `mido` optional fallback): read, backup, write/verify/restore and GUI.
  No Korg driver is required — the device is a standard USB-MIDI class device.
- **macOS**: `mido` + `python-rtmidi` backend is implemented but not tested yet.

## Limitations and next steps

- Only the original nanoPAD (`X07840`) is implemented and verified. See `docs/devices.md` for adding nanoPAD2, nanoKONTROL2, nanoKEY2.
- `restore` / "Write all to device" was not executed on the real device (to avoid overwriting user scenes); writes were tested with identical data only.
- No packaging (PyInstaller/CI/AppImage) yet.
- Byte areas marked "dummy" (global 3..63, scene tail) are preserved as read and not interpreted.


## UI notes

- The Scenes tab shows a line-art view of the nanoPAD (chassis, X-Y pad with current CC/PB assignment, 12 pads with note names);
  clicking a pad selects it. Drawing is implemented by `NanoPadLineArt` in `korugu_gui/app.py`.
- The Monitor tab starts listening automatically when opened while connected (and when connecting on that tab);
  a status line explains whether monitoring is active. Incoming Note On/Off, CC, Pitch Bend and SysEx are shown as hex.
- Rollback backups for the line-art/monitor changes: `backups/app.py.before-lineart.bak`, `backups/i18n.py.before-lineart.bak`.
