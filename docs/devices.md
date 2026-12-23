# Other KORG nano devices: known facts and how to add them

The KORG nano family shares one SysEx structure:

```
F0 42 4g 00 01 <Software Project bytes> 00 <cd> ...
```

For the original nanoPAD (project `000103H`) the prefix is `F0 42 4g 00 01 03 00`, commands follow the same scheme:
`1F` — requests (2-byte format), `7F` — data dumps, `5F` — replies (ACK/NAK/Write Complete/Scene Change/…).
Differences are the Software Project bytes, data sizes/layout and KORG Editor file signatures.

| Device | KORG Editor code | Software Project (`dev_id`) | Scenes | Pads | Scene size | Editor files | Status |
|---|---|---|---|---|---|---|---|
| **KORG nanoPAD** (original) | `X07840` | `00 01 03 00` (`000103H`) | 4 | 12 | 240 B | `.nanopad_set` 1120, `.nanopad_glob` 96 (`7840ScnS`/`7840ScnD`/`7840GlbD`) | **implemented and verified** |
| KORG nanoPAD2 | `X10830` | `00 01 12 00` (`000112H`) | 4 | 16 | 97 B (16 × 6 + 1) | `.nanopad2_set` 548, `.nanopad2_glob` 80 (`0830ScnS`/`0830ScnD`/`0830GlbD`) | planned |
| KORG nanoKONTROL2 | — | — | — | — | — | `.nktrl2_data` / `.nktrl2_set` | planned |
| KORG nanoKEY2 | — | — | — | — | — | `.nanokey2_data` / `.nanokey2_set` | planned |

nanoPAD2 data come from static analysis of KORG Kontrol Editor files (see `research.md`): scene = 16 pads × 6 bytes + 1 trailing byte,
no scene name; global = 47 payload bytes + `0xFF` padding. Commands are probably the same `1F/7F/5F`, but **not verified on a live nanoPAD2**.

## How to add a device

1. **Profile** — `korugu/profiles.py`: add a `DeviceProfile` (key, name, `sysex_dev_id`, sizes, scene/pad counts) and register it in `PROFILES`.
2. **Codec** — new module (or extension of `protocol.py`): scene/pad/global dataclasses for the new sizes, `from_bytes`/`to_bytes`;
   reuse `pack78`/`unpack78` and the generic `Message` parser. nanoPAD2 pad record is 6 bytes instead of 16 → a separate `Pad2`/`Scene2` type.
3. **Containers** — `korugu/containers.py`: signatures `0830*` and sizes 548/80 for `.nanopad2_set` / `.nanopad2_glob`.
4. **Session** — `NanoPadSession` is command-parameterized; take size checks (`SCENE_SIZE`, `GLOBAL_SIZE`) from the profile.
5. **GUI** — add the fields/editor for the device (nanoPAD2: 16 pads, 4 CC/Note numbers each, no scene name).
6. **Tests** — add fixtures from `Products\nanoPAD2\` and byte-exact round-trip tests like `tests/test_containers.py`.
7. **Hardware check** — confirm `identity`/`search` (`dev_id`, channel), dumps, and one harmless write with read-back.

## Public references

- Official Korg «nanoPAD MIDI Implementation» (Rev 1.00, 2008.12.04) — `reference/nanoPAD_MIDIimp.txt`.
- **SysEx Controls** (GPL-3.0, C/GTK4/ALSA) — has modules `src/nanopad1`, `src/nanopad2`, `src/nanokontrol2`, `src/nanokeys2`
  (use as a map of hypotheses for other devices): https://codeberg.org/soyer/sysex-controls , https://github.com/soyersoyer/sysex-controls
- **NanoPAD2ControllerEditor** (community editor, nanoPAD2 data format): https://github.com/khremeviuc1004/NanoPAD2ControllerEditor
- KORG downloads: Kontrol Editor https://www.korg.com/us/support/download/software/1/253/1354 ,
  driver https://www.korg.com/us/support/download/driver/1/253/3541 , manual https://www.korg.com/us/support/download/manual/1/253/2714
