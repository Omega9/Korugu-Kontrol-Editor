# KORG nanoPAD (original, X07840) — protocol reference

Device: original **KORG nanoPAD** (USB `VID_0944 / PID_010E`, internal product code in KORG Kontrol Editor: **X07840**).
Software Project ID: **`000103H`**, Sub ID `00`.
Sources: official Korg «nanoPAD MIDI Implementation» (`reference/nanoPAD_MIDIimp.txt`, Rev 1.00, 2008.12.04)
and live verification on a real device (`captures/probe-01.jsonl`, 2026-12-23).

## 1. Ports

The nanoPAD exposes two MIDI devices (two WinMM names on Windows; two ALSA raw-MIDI devices on Linux):

| Port | Direction | Purpose |
|---|---|---|
| `nanoPAD PAD` | device → host (IN) | replies, dumps |
| `nanoPAD CTRL` | host → device (OUT) | requests, data dumps |

On Linux the USB-MIDI class driver exposes one bidirectional ALSA sequencer port
`nanoPAD:nanoPAD _ CTRL 28:0` (client `nanoPAD`, port 0) and one rawmidi node
`/dev/snd/midiC3D0`; both carry IN and OUT traffic. The native Korugu backend prefers
the sequencer port (`aseq`) and falls back to rawmidi.

## 2. SysEx frame

```
F0 42 4g 00 01 03 00 cd nn dd ... F7
```

| Byte | Meaning |
|---|---|
| `F0` | Exclusive Status |
| `42` | KORG Manufacturer ID |
| `4g` | `0x40 | g`, where `g` = Global MIDI Channel (`0..15`); the device answers with its own value (0 here → `40`) |
| `00 01 03` | Software Project nanoPAD = `000103H` |
| `00` | Sub ID |
| `cd` | `0dvmmmmm`: `d` direction (`1`: controller→host, `0`: host→controller); `v` format (`0`: 2-byte format, `1`: variable); `mmmmm` command number |
| `nn dd...` | command operands |
| `F7` | EOX |

Device replies carry `d=1` (`5F`, `7F`, `7E`).

## 3. Host → device commands

| Request | Frame (hex) | Reply |
|---|---|---|
| Identity Request (Universal) | `F0 7E 7F 06 01 F7` | Identity Reply |
| Search Device Request | `F0 42 50 00 dd F7` (`dd` = Echo ID 1..127) | Search Device Reply |
| Port Detect Request | `F0 42 4g 00 01 03 tt 1E 00 pp F7` (`tt`=`00` nanoPAD / `7F` all-call; `pp` echo) | Port Detect |
| **Current Scene Data Dump Request** | `F0 42 4g 00 01 03 00 1F 10 00 F7` | Scene Dump (`7F … 40`) or NAK |
| **Global Data Dump Request** | `F0 42 4g 00 01 03 00 1F 0E 00 F7` | Global Dump (`7F 4B 51 …`) or NAK |
| **Scene Change Request** | `F0 42 4g 00 01 03 00 1F 14 0s F7`, `s`=0..3 | Scene Change (`5F 4F 0s`) + ACK (`5F 23 00`) or NAK |
| **Scene Write Request** | `F0 42 4g 00 01 03 00 1F 11 0s F7`, `s`=0..3 — store current scene (RAM) into internal memory slot `s` | Scene Change (`5F 4F 0s`) + Write Completed (`5F 21 00`) or Write Error (`5F 22 00`) |

`ss` = scene number `0..3` (the nanoPAD has 4 scenes).

## 4. Device → host replies

| Message | Frame (hex) | Meaning |
|---|---|---|
| Identity Reply | `F0 7E 0g 06 02 42 03 01 00 00 vv vv vv vv F7` | Korg `42`, Family `03 01` = nanoPAD, Member `00 00`, version |
| Search Device Reply | `F0 42 50 01 0g dd 03 01 00 00 vv vv vv vv F7` | `dd` = echo, `0g` = global channel |
| ACK (Data Load Completed) | `F0 42 4g 00 01 03 00 5F 23 00 F7` | dump accepted |
| NAK (Data Load Error) | `F0 42 4g 00 01 03 00 5F 24 00 F7` | dump / request rejected |
| Write Completed | `F0 42 4g 00 01 03 00 5F 21 00 F7` | scene written to memory |
| Write Error | `F0 42 4g 00 01 03 00 5F 22 00 F7` | write error |
| Scene Change | `F0 42 4g 00 01 03 00 5F 4F 0s F7` | scene switched |
| Port Detect | `F0 42 4g 00 01 03 00 7E 05 pp 01 00 01 00 F7` | Port Detect reply |

(The official document has a typo in the header of table (10): `42,4g,6E,mm`; actually it is `F0 42 4g 00 01 03 00 5F 22 00 F7`.)

## 5. Data dumps and 7→8 packing

Data bytes are 8-bit (may contain values ≥ 0x80), so they are packed into 7-bit MIDI: **7 data bytes → 8 MIDI bytes**.
The first byte carries the high bits (`b7`), the next 7 bytes carry the low 7 bits of each data byte.
Bit order: **bit `j` (LSB numbering, j=0..6) of the first byte = bit `b7` of data byte `j`**:

```python
hi = sum(((d[j] >> 7) & 1) << j for j in range(7))
midi = bytes([hi] + [x & 0x7F for x in d[0:7]])
# reverse:
d[j] = midi[j + 1] | (((hi >> j) & 1) << 7)
```

Verified: `pack78(unpack78(payload)) == payload` on the live scene dump.

### 5.1 Current Scene Data Dump

```
F0 42 4g 00 01 03 00 7F 7F 02 02 14 40 <275 packed bytes> F7
```
- `7F 7F` — Data Dump (over 0x7F data), `02` — 2-byte structure, `02 14` — Num of Data MSB/LSB = `2*128 + 20 = 276` = 1 (function) + 275 (data); `40` — Function ID «Current Scene Data Dump».
- Total message: **289 bytes** (13-byte header + 275 + `F7`).
- 275 bytes unpack to **240 bytes** of scene data: `240 = 7*34 + 2` → `8*34 + (2+1) = 275`.

### 5.2 Global Data Dump

```
F0 42 4g 00 01 03 00 7F 4B 51 <74 bytes> F7
```
- `4B` = 75 = 1 (function) + 74; `51` — Function ID «Global Data Dump».
- Total message: **85 bytes** (10-byte header + 74 + `F7`); 74 bytes unpack to **64 bytes** (`64 = 7*9 + 1` → `8*9 + (1+1) = 74`).

### 5.3 Writing to the device

- **Scene Data Dump** (host→device) — the same frame `… 7F 7F 02 02 14 40 <275> F7`: the device stores it into the **current scene (RAM)** and replies `ACK`/`NAK`. To store in permanent memory slot `s`, send Scene Write Request (`1F 11 0s`) afterwards.
- **Global Data Dump** (host→device) — `… 7F 4B 51 <74> F7`: stores global settings directly into internal memory and replies `ACK`/`NAK`.
- **There is no checksum** in any format: neither in the official specification, nor in live frames, nor in editor files. Integrity relies on the MIDI transport.

## 6. Scene data — 240 bytes (TABLE 1 of the official document)

```
+0x00 .. +0x0B  12 bytes  scene name ASCII (not null-terminated; KORG Editor pads with spaces to 12)
+0x0C .. +0x0F   4 bytes  00 00 00 00 (dummy)
+0x10 .. +0x1F  16 bytes  X-Y Pad / Pad-Touch Common parameters
+0x20 .. +0xDF 192 bytes  12 × Trigger Pad (16 bytes each)
+0xE0 .. +0xEF  16 bytes  dummy (zeros)
```

### 6.1 X-Y Pad Common (offsets 16..28)

| Offset | Field | Value |
|---|---|---|
| 16 | X-Y Pad MIDI Ch | 0..15 = channel 1..16, **16 = Global MIDI Ch** |
| 17 | X-axis assign type | 0 No Assign, 1 CC, 2 Pitch Bend |
| 18 | X-axis CC# | 0..127 |
| 19 | X-axis polarity | 0 Normal, 1 Reverse |
| 20 | Y-axis assign type | 0/1/2 |
| 21 | Y-axis CC# | 0..127 |
| 22 | Y-axis polarity | 0/1 |
| 23 | Pad-Touch assign type | 0 No Assign, 1 CC |
| 24 | Pad-Touch CC# | 0..127 |
| 25 | Pad-Touch off value | 0..127 |
| 26 | Pad-Touch on value | 0..127 |
| 27 | Pad-Touch attack time | 0..127 |
| 28 | Pad-Touch release time | 0..127 |
| 29..31 | dummy | 0 |

Live example (scene `Chromatic 0`): `10 01 02 00 01 40 00 00 10 00 7f 00 00 00 00 00`
→ X-Y channel Global, X = CC#2, Y = CC#64, Pad-Touch CC#16, on=127.

### 6.2 Trigger Pad (16 bytes; pad 1 at offset 32, pad 12 at offset 208)

| Offset in record | Field | Value |
|---|---|---|
| +0 | MIDI Ch | 0..15 = channel 1..16, 16 = Global |
| +1 | Assign type | 0 No Assign, 1 CC, 2 Note |
| +2..+9 | Note# 1..8 / CC# 1..8 | 0..127; **128 (`0x80`) = No Assign** |
| +10 | Switch type (Pad Behavior) | 0 Momentary, 1 Toggle |
| +11 | CC off value | 0..127 |
| +12 | CC on value | 0..127 |
| +13 | Roll/Flam enable | 0 Disable, 1 Enable |
| +14..+15 | dummy | 0 |

Live example (pad 1 of scene `Chromatic 0`): `10 02 27 80 80 80 80 80 80 80 00 00 7f 01 00 00`
→ Global channel, Note, note 0x27 = 39 (D#2), other 7 numbers No Assign, Momentary, on 127, Roll/Flam enabled.

> Note: the reference file `Product\nanoPAD\nanoPAD Scene Set.nanopad_set` uses the **same** 240-byte layout.

## 7. Global data — 64 bytes (TABLE 2)

| Offset | Field | Value |
|---|---|---|
| 0 | Global MIDI Channel | 0..15 (channel 1..16) |
| 1 | Velocity curve | 0..3 = Curve1..3 / Const |
| 2 | Const velocity value | 1..127 |
| 3..63 | dummy (officially) | 0 |

Live example (user's device): `00 01 7f` + zeros + non-zero bytes 49..63 at the tail:
`… 00 5a 00 79 01 a7 01 7f 00 0b 00 0b ff ff ff ff`.
The device really returns non-zero bytes in the «dummy» area (looks like service/calibration data; the KORG editor reference file also has non-zero bytes `51 00 71 01 c2 01 9d 00 1e 00 21 00`). **Practice: keep bytes 3..63 as read; do not zero them.**

## 8. Live verification (2026-12-23, Windows 10, real nanoPAD)

Capture: `captures/probe-01.jsonl`. Only safe read requests were sent:

| Sent | Device replied |
|---|---|
| `F0 7E 7F 06 01 F7` | `F0 7E 00 06 02 42 03 01 00 00 29 00 00 00 F7` — nanoPAD, global channel 0 ("1"), Family 03 01 |
| `F0 42 50 00 01 F7` | `F0 42 50 01 00 01 03 01 00 00 29 00 00 00 F7` (echo `01`) |
| `F0 42 40 00 01 03 00 1F 0E 00 F7` | 85 bytes: `… 7F 4B 51` + 74 packed → 64 bytes: `00 01 7f …` |
| `F0 42 40 00 01 03 00 1F 10 00 F7` | 289 bytes: `… 7F 7F 02 02 14 40` + 275 → 240 bytes: scene **`Chromatic 0`**, 12 pads (notes 39,48,45,43,51,49,36,38,40,42,44,46), X-Y: CC2/CC64 |

Additional checks:
- **Scene Change Request** `1F 14 01` → replies `5F 4F 01` (Scene Change) + `5F 23 00` (ACK); a following dump request returns scene `Chromatic 1` (notes 60..71); `1F 14 00` restores scene 0.
- **Write without changes**: `scene_dump_message` with the same 240 bytes → device replies `F0 42 40 00 01 03 00 5F 23 00 F7` (**ACK**); reading back gives identical bytes.
- **Full store**: `change_scene(s)` + dump + `1F 11 0s` (Scene Write Request) → Write Completed + read-back match (performed with identical data only).

## 9. KORG Kontrol Editor files (X07840)

The editor stores the same 240/64 bytes inside its own 32-byte container — see `docs/research.md`:

- `7840GlbD` + 32-byte header + 64 bytes = **96 bytes** (`.nanopad_glob`);
- `7840ScnD` + 32 + 240 = 272 bytes (single scene, `.nanopad_data`);
- `7840ScnS` + 4 × (`7840ScnD` + 240) = **1120 bytes** (`.nanopad_set`).

So editor files and device SysEx data differ only by container and 7→8 packing; the payload format is the same.
The editor has «Save Scene Data Dump Message…» / «Save Global Data Dump Message…» commands that produce `.syx` dumps.

## 10. Notes for Linux

- No KORG driver is needed on Linux: the device is a standard USB-MIDI class device; ALSA exposes two rawmidi devices (`nanoPAD PAD` / `nanoPAD CTRL`) or an ALSA sequencer client `nanoPAD` with two ports.
- Open-source reference project for the nano series: **SysEx Controls** (GPL-3.0, C/GTK4/ALSA) — module `src/nanopad1` exists but original nanoPAD is marked untested; details in `docs/research.md`.
