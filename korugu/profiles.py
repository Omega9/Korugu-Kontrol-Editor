"""Device profiles for Korg nano devices and extension points.

The original nanoPAD (X07840) is fully implemented and verified on a live device.
Other devices in the series use the same Korg family SysEx protocol
(F0 42 4g 00 01 <project> 00 ...): 1F — 2-byte requests, 7F — dumps,
5F — replies; the Software Project (dev_id), sizes and data format differ.

To add a device:
  1. Add a DeviceProfile to PROFILES (this file).
  2. Add the data model/codec (Scene/Global for its data size).
  3. If needed, add a UI profile (field/editor set).
Example for nanoPAD2: docs/devices.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class DeviceProfile:
    key: str
    display_name: str
    sysex_dev_id: bytes                    # 4 bytes: Software Project (3) + Sub ID
    family_lsb: int = 0x03
    family_msb: int = 0x01
    scene_count: int = 4
    pad_count: int = 12
    scene_size: int = 240
    global_size: int = 64
    implemented: bool = True
    notes: str = ""


NANOPAD = DeviceProfile(
    key="nanopad",
    display_name="KORG nanoPAD",
    sysex_dev_id=bytes((0x00, 0x01, 0x03, 0x00)),
    family_lsb=0x03,
    family_msb=0x01,
    scene_count=4,
    pad_count=12,
    scene_size=240,
    global_size=64,
    implemented=True,
    notes="Verified on a live device (Windows 10, 2026-12-23): identity, search, dump scene/global, write+ACK.",
)

# Planned/exploratory devices (not included in the working codec).
# Data from official documents and community projects (see docs/sources.md in nanopad-linux).
PLANNED: dict[str, dict] = {
    "nanopad2": {
        "display_name": "KORG nanoPAD2",
        "sysex_dev_id": "00 01 12 00",
        "notes": "Software Project 000112H; 4 scenes, 16 pads, 97-byte scene (16×6+1?), no scene name; "
                 "the 1F/7F/5F commands are the same. Needs confirmation on a live device.",
    },
    "nanokontrol2": {
        "display_name": "KORG nanoKONTROL2",
        "notes": "Korg nano family protocol; see the open-source SysEx Controls project (src/nanopad2, src/nanokontrol2).",
    },
    "nanokey2": {
        "display_name": "KORG nanoKEY2",
        "notes": "Korg nano family protocol; see the open-source SysEx Controls project.",
    },
}

PROFILES: dict[str, DeviceProfile] = {NANOPAD.key: NANOPAD}


def get_profile(key: str = "nanopad") -> DeviceProfile:
    try:
        return PROFILES[key]
    except KeyError as exc:
        raise KeyError("unknown device profile: %r (available: %s)" % (key, ", ".join(PROFILES))) from exc
