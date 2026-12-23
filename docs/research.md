# Research notes: KORG Kontrol Editor 2.4.0 and nanoPAD data formats

This is an English summary of the reverse-engineering work done before this project was created.

## KORG Kontrol Editor (Windows, X07840 = nanoPAD)

- Installed at `C:\Program Files\KORG\KORG KONTROL Editor\KORG KONTROL Editor.exe`; JUCE application, 37 MB,
  version 2.4.0. Product defaults live in `Products\nanoPAD\`.
- Class names in the binary include `X07840SysExGenerator`, `X07840SceneData`, `X07840GlobalData`,
  `X07840ParameterStrings.xml`, `X10830*` (nanoPAD2), `X07820*` (nanoKEY), `X07850*` (nanoKONTROL), etc.
- Embedded UI string table (`X07840ParameterStrings.xml`) lists controllers: Common, X-Y Pad Common, X-Y Pad, Trigger Pad;
  parameters: Scene Name 1..12, MIDI Channel, X-Y Pad Touch/Release Enable, Control Change Number, On Value, Off Value,
  Attack Time, Release Time, Assign Type, Polarity, CC/Note Number 1..8, Pad Behavior, Roll/Flam Enable,
  Global MIDI Channel, Velocity Curve, Const Velocity Value.
- Editor menu items relevant to data transfer: Receive Scene Set, Write Scene Set, Receive Scene Data, Write Scene Data
  (Communication menu); `Save Scene Data Dump Message...`, `Save Global Data Dump Message...` (File menu, writes `.syx`).
- Editor preferences (`%APPDATA%\Korg\KorgKontrolEditor\PreferencesData.xml`) store manual MIDI port names;
  the old version wrote names with an extra " 1" (`nanoPAD 1 PAD`) which do not match the driver's real port names
  `nanoPAD PAD` / `nanoPAD CTRL` — the source of the "Failed to open the MIDI port" error.

## Editor file containers

All editor files are a 32-byte header + payload. Header (little-endian):

| Offset | Size | Meaning |
|---|---|---|
| 0x00 | 8 | magic: 4 chars product code (`7840`) + 4 chars type (`GlbD`, `ScnD`, `ScnS`) |
| 0x08 | 2 | header size = 32 |
| 0x0A | 2 | declared payload size (scene 240; scene set 1088; global 64) |
| 0x0C | 4 | 0 |
| 0x10 | 2 | 0; 0x12: 0xFFFF |
| 0x14 | 4 | item count (1 for scene/global, 4 for scene set) |
| 0x18 | 4 | item payload size (240 for scene, 64 for global) |
| 0x1C | 4 | 0xFFFFFFFF |

- `nanoPAD Global.nanopad_glob`: 96 B = `7840GlbD` + header + 64-byte global payload.
- `nanoPAD Scene Set.nanopad_set`: 1120 B = `7840ScnS` + header + 4 × (`7840ScnD` + 32-byte header + 240-byte scene payload).
- Single scene file (`7840ScnD` + header + 240): 272 B.
- nanoPAD2: magics `0830GlbD` / `0830ScnD` / `0830ScnS`; global 80 B (47 payload + 0xFF padding),
  scene set 548 B = 4 × (32 + 97); payload 97 B = 16 pads × 6 bytes + 1 trailing byte, no scene name.
- No file-level checksum. Payload layout is the same 240/64-byte structure as in the device SysEx dumps
  (see `protocol.md`, TABLE 1/2); only the container and the 7→8 packing differ.
- Verified: `tests/test_containers.py` loads the KORG reference files and saves them back byte-for-byte.

## How the protocol was verified

- Official «nanoPAD MIDI Implementation» (Korg, 2008-12-04, copy in `reference/`) gives frames, 7→8 packing and TABLE 1/2.
- Live capture (`captures/probe-01.jsonl`, 2026-12-23, Windows 10, real nanoPAD via WinMM):
  identity reply, search reply, global dump (85 B → 64 B), scene dump (289 B → 240 B, scene `Chromatic 0`).
- Scene Change (`1F 14 0s`) replies `5F 4F 0s` + ACK; reading scene 1 gives `Chromatic 1` (notes 60..71).
- Writing the same scene back returns ACK and reads back identically; full slot write (`1F 11 0s`) was tested with identical data.
- Global payload bytes 3..63 are marked "dummy" in the official document but the real device returns non-zero tail bytes;
  the editor's reference file is also non-zero there. The code keeps them untouched (`Global.opaque`).

## Open / not verified

- Exact semantics of global bytes 49..63 (looks like calibration/service data).
- nanoPAD2 and other devices (see `devices.md`).
- Whether `164 0s` etc. other commands exist beyond the documented set (not needed so far).
- Behaviour under Linux ALSA via mido/rtmidi (not yet run on Linux hardware).

## Links

- Official MIDI implementation (Korg CDN, copy in `reference/nanoPAD_MIDIimp.txt`).
- SysEx Controls (open-source nano-series editor, GPL-3.0): https://codeberg.org/soyer/sysex-controls
- NanoPAD2ControllerEditor: https://github.com/khremeviuc1004/NanoPAD2ControllerEditor
- KORG Kontrol Editor page: https://www.korg.com/us/support/download/software/1/253/1354
- KORG USB-MIDI Driver page: https://www.korg.com/us/support/download/driver/1/253/3541
- nanoPAD manual: https://www.korg.com/us/support/download/manual/1/253/2714
