"""Korg nanoPAD (original, project X07840) SysEx protocol codec.

No external dependencies. Verified on a live device (captures/probe-01.jsonl).
Protocol details: docs/protocol.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

KORG_ID = 0x42
DEV_ID = bytes((0x00, 0x01, 0x03, 0x00))  # Software Project 000103H + Sub ID 00
SCENE_SIZE = 240
GLOBAL_SIZE = 64
NUM_PADS = 12
PAD_SIZE = 16
SCENE_NAME_LEN = 12
SCENE_COUNT = 4

# Function IDs
FN_SCENE_CHANGE = 0x4F
FN_ACK = 0x23
FN_NAK = 0x24
FN_WRITE_COMPLETE = 0x21
FN_WRITE_ERROR = 0x22
FN_SCENE_DUMP = 0x40
FN_GLOBAL_DUMP = 0x51
FN_SCENE_DUMP_REQ = 0x10
FN_GLOBAL_DUMP_REQ = 0x0E
FN_SCENE_WRITE_REQ = 0x11
FN_SCENE_CHANGE_REQ = 0x14

ASSIGN_NONE, ASSIGN_CC, ASSIGN_NOTE = 0, 1, 2
XY_ASSIGN_NONE, XY_ASSIGN_CC, XY_ASSIGN_PB = 0, 1, 2
NO_VALUE = 128  # Note#/CC# = 0x80 -> No Assign

# Device -> host responses (command 0x5F)
RESPONSE_KINDS = {
    FN_ACK: "ack",
    FN_NAK: "nak",
    FN_WRITE_COMPLETE: "write_complete",
    FN_WRITE_ERROR: "write_error",
    FN_SCENE_CHANGE: "scene_change",
}


def pack78(data: bytes) -> bytes:
    """Pack 8-bit data into a 7-bit MIDI stream (groups of 7 bytes).

    Bit j (from LSB, j=0..6) of the first byte of a group is the high bit of data byte j.
    """
    out = bytearray()
    for i in range(0, len(data), 7):
        grp = data[i:i + 7]
        hi = 0
        for j, x in enumerate(grp):
            hi |= ((x >> 7) & 1) << j
        out.append(hi)
        out.extend(x & 0x7F for x in grp)
    return bytes(out)


def unpack78(data: bytes) -> bytes:
    """Inverse operation to pack78."""
    out = bytearray()
    for i in range(0, len(data), 8):
        grp = data[i:i + 8]
        hi = grp[0]
        for j, x in enumerate(grp[1:]):
            out.append(x | (((hi >> j) & 1) << 7))
    return bytes(out)


def _frame(ch: int, body: bytes) -> bytes:
    """Korg nanoPAD SysEx frame: F0 42 4g 00 01 03 00 <body> F7."""
    return bytes((0xF0, KORG_ID, 0x40 | (ch & 0x0F))) + DEV_ID + body + b"\xF7"


# --- host -> device requests ------------------------------------------------

def identity_request(device_id: int = 0x7F) -> bytes:
    return bytes((0xF0, 0x7E, device_id & 0x7F, 0x06, 0x01, 0xF7))


def search_device_request(echo_id: int = 0x01) -> bytes:
    return bytes((0xF0, KORG_ID, 0x50, 0x00, echo_id & 0x7F, 0xF7))


def port_detect_request(ch: int = 0, sub_id: int = 0x00, echo_id: int = 0x01) -> bytes:
    sub_id = 0x7F if sub_id == 0x7F else 0x00
    return bytes((0xF0, KORG_ID, 0x40 | (ch & 0x0F), 0x00, 0x01, 0x03, sub_id,
                  0x1E, 0x00, echo_id & 0x7F, 0xF7))


def scene_dump_request(ch: int = 0) -> bytes:
    return _frame(ch, bytes((0x1F, FN_SCENE_DUMP_REQ, 0x00)))


def global_dump_request(ch: int = 0) -> bytes:
    return _frame(ch, bytes((0x1F, FN_GLOBAL_DUMP_REQ, 0x00)))


def scene_change_request(ch: int, scene: int) -> bytes:
    return _frame(ch, bytes((0x1F, FN_SCENE_CHANGE_REQ, scene & 0x03)))


def scene_write_request(ch: int, scene: int) -> bytes:
    return _frame(ch, bytes((0x1F, FN_SCENE_WRITE_REQ, scene & 0x03)))


def scene_dump_message(ch: int, scene_data: bytes) -> bytes:
    """Current scene Data Dump (host -> device): writes to the current RAM scene."""
    if len(scene_data) != SCENE_SIZE:
        raise ValueError("scene data must be %d bytes, got %d" % (SCENE_SIZE, len(scene_data)))
    packed = pack78(scene_data)
    if len(packed) != 275:
        raise AssertionError("packed scene length is %d, expected 275" % len(packed))
    body = bytes((0x7F, 0x7F, 0x02, 0x02, 0x14, FN_SCENE_DUMP)) + packed
    return _frame(ch, body)


def global_dump_message(ch: int, global_data: bytes) -> bytes:
    """Global settings Data Dump (host -> device): writes to internal memory."""
    if len(global_data) != GLOBAL_SIZE:
        raise ValueError("global data must be %d bytes, got %d" % (GLOBAL_SIZE, len(global_data)))
    packed = pack78(global_data)
    if len(packed) != 74:
        raise AssertionError("packed global length is %d, expected 74" % len(packed))
    body = bytes((0x7F, 0x4B, FN_GLOBAL_DUMP)) + packed
    return _frame(ch, body)


# --- parsing device -> host responses ---------------------------------------

@dataclass
class Message:
    kind: str                  # identity_reply | search_reply | scene_dump | global_dump | ack | ...
    ch: Optional[int] = None
    raw: bytes = b""
    data: bytes = b""          # unpacked 240/64 bytes for dump responses
    echo_id: Optional[int] = None
    scene: Optional[int] = None
    func: Optional[int] = None
    extra: dict = field(default_factory=dict)


def parse_sysex(raw: bytes) -> Optional[Message]:
    raw = bytes(raw)
    if len(raw) < 6 or raw[0] != 0xF0 or raw[-1] != 0xF7:
        return None
    b = raw[1:-1]
    # Universal Identity Reply: 7E 0g 06 02 42 03 01 00 00 vv vv vv vv
    if len(b) >= 12 and b[0] == 0x7E and b[2] == 0x06 and b[3] == 0x02:
        return Message("identity_reply", ch=b[1] & 0x0F, raw=raw,
                       extra={"device_id": b[1], "version": bytes(b[9:13])})
    # Search Device Reply: 42 50 01 0g dd 03 01 00 00 vv vv vv vv
    if len(b) >= 12 and b[0] == KORG_ID and b[1] == 0x50 and b[2] == 0x01:
        return Message("search_reply", ch=b[3] & 0x0F, raw=raw, echo_id=b[4],
                       extra={"version": bytes(b[9:13])})
    # Native SysEx: 42 4g 00 01 03 00 <cmd> ...
    if len(b) >= 8 and b[0] == KORG_ID and (b[1] & 0xF0) == 0x40 and b[2:6] == DEV_ID:
        ch = b[1] & 0x0F
        cmd = b[6]
        if cmd == 0x5F:
            func = b[7]
            arg = b[8] if len(b) > 8 else 0
            if func in RESPONSE_KINDS:
                return Message(RESPONSE_KINDS[func], ch=ch, raw=raw, func=func,
                               scene=arg if func == FN_SCENE_CHANGE else None)
        if cmd == 0x7F:
            # Current Scene Data Dump: 7F 7F 02 02 14 40 <275 bytes> F7
            if len(b) >= 12 and b[7] == 0x7F and b[11] == FN_SCENE_DUMP and len(b) - 12 == 275:
                return Message("scene_dump", ch=ch, raw=raw, func=FN_SCENE_DUMP,
                               data=unpack78(b[12:]))
            # Global Data Dump: 7F 4B 51 <74 bytes> F7
            if len(b) >= 9 and b[7] == 0x4B and b[8] == FN_GLOBAL_DUMP and len(b) - 9 == 74:
                return Message("global_dump", ch=ch, raw=raw, func=FN_GLOBAL_DUMP,
                               data=unpack78(b[9:]))
        return Message("unknown", ch=ch, raw=raw)
    return Message("unknown", raw=raw)


# --- data structures --------------------------------------------------------

@dataclass
class XYPad:
    midi_channel: int = 16        # 0..15 | 16 = Global
    x_assign: int = 1             # 0 none, 1 CC, 2 Pitch Bend
    x_cc: int = 2
    x_polarity: int = 0           # 0 normal, 1 reverse
    y_assign: int = 1
    y_cc: int = 64
    y_polarity: int = 0
    touch_assign: int = 0         # 0 none, 1 CC
    touch_cc: int = 16
    touch_off: int = 0
    touch_on: int = 127
    touch_attack: int = 0
    touch_release: int = 0

    @classmethod
    def from_bytes(cls, block: bytes) -> "XYPad":
        """block is the 16-byte X-Y block (scene offsets 16..31)."""
        return cls(*block[:13])

    def to_bytes(self) -> bytes:
        return bytes((self.midi_channel, self.x_assign, self.x_cc, self.x_polarity,
                      self.y_assign, self.y_cc, self.y_polarity, self.touch_assign,
                      self.touch_cc, self.touch_off, self.touch_on, self.touch_attack,
                      self.touch_release)) + b"\x00\x00\x00"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TriggerPad:
    midi_channel: int = 16        # 0..15 | 16 = Global
    assign_type: int = 2          # 0 none, 1 CC, 2 Note
    numbers: list = field(default_factory=lambda: [60] + [NO_VALUE] * 7)  # 8 values
    switch_type: int = 0          # 0 momentary, 1 toggle
    cc_off: int = 0
    cc_on: int = 127
    roll_flam: int = 1            # 0 disable, 1 enable

    @classmethod
    def from_bytes(cls, record: bytes) -> "TriggerPad":
        if len(record) != PAD_SIZE:
            raise ValueError("pad record must be %d bytes" % PAD_SIZE)
        return cls(record[0], record[1], list(record[2:10]), record[10], record[11], record[12], record[13])

    def to_bytes(self) -> bytes:
        if len(self.numbers) != 8:
            raise ValueError("need 8 note/CC numbers")
        return bytes((self.midi_channel & 0xFF, self.assign_type & 0xFF)) + \
            bytes(x & 0xFF for x in self.numbers) + \
            bytes((self.switch_type & 0xFF, self.cc_off & 0xFF, self.cc_on & 0xFF,
                   self.roll_flam & 0xFF)) + b"\x00\x00"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["numbers"] = list(self.numbers)
        return d


@dataclass
class Scene:
    name: str = "Init"
    xy: XYPad = field(default_factory=XYPad)
    pads: list = field(default_factory=lambda: [TriggerPad() for _ in range(NUM_PADS)])
    tail: bytes = b"\x00" * 16    # 224..239: zeros in the reference files; kept as is

    @classmethod
    def from_bytes(cls, b: bytes) -> "Scene":
        if len(b) != SCENE_SIZE:
            raise ValueError("scene must be %d bytes, got %d" % (SCENE_SIZE, len(b)))
        name = b[0:SCENE_NAME_LEN].split(b"\x00")[0].decode("ascii", "replace").rstrip()
        return cls(name=name, xy=XYPad.from_bytes(b[16:32]),
                   pads=[TriggerPad.from_bytes(b[32 + i * PAD_SIZE: 32 + (i + 1) * PAD_SIZE])
                         for i in range(NUM_PADS)],
                   tail=bytes(b[224:240]))

    def to_bytes(self) -> bytes:
        nm = self.name.encode("ascii", "replace")[:SCENE_NAME_LEN].ljust(SCENE_NAME_LEN, b" ")
        body = bytearray(nm + b"\x00\x00\x00\x00")
        body += self.xy.to_bytes()
        for p in self.pads:
            body += p.to_bytes()
        body += bytes(self.tail).ljust(16, b"\x00")[:16]
        if len(body) != SCENE_SIZE:
            raise AssertionError("scene length %d != %d" % (len(body), SCENE_SIZE))
        return bytes(body)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "xy": self.xy.to_dict(),
            "pads": [p.to_dict() for p in self.pads],
            "tail_hex": bytes(self.tail).hex(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Scene":
        tail = bytes.fromhex(d.get("tail_hex", "")) or b"\x00" * 16
        pads = [TriggerPad(
            midi_channel=int(p.get("midi_channel", 16)),
            assign_type=int(p.get("assign_type", 2)),
            numbers=[int(x) for x in p.get("numbers", [60] + [NO_VALUE] * 7)],
            switch_type=int(p.get("switch_type", 0)),
            cc_off=int(p.get("cc_off", 0)),
            cc_on=int(p.get("cc_on", 127)),
            roll_flam=int(p.get("roll_flam", 1)),
        ) for p in d.get("pads", [])]
        if len(pads) != NUM_PADS:
            raise ValueError("scene must contain %d pads" % NUM_PADS)
        xy = XYPad(**{k: int(v) for k, v in d.get("xy", {}).items()})
        return cls(name=str(d.get("name", "")), xy=xy, pads=pads, tail=tail)


@dataclass
class Global:
    midi_channel: int = 0         # 0..15
    velocity_curve: int = 1       # 0..3 = Curve1..3 / Const
    const_velocity: int = 127     # 1..127
    opaque: bytes = b"\x00" * 61  # bytes 3..63: officially dummy; the device returns non-zeros, kept as is

    @classmethod
    def from_bytes(cls, b: bytes) -> "Global":
        if len(b) != GLOBAL_SIZE:
            raise ValueError("global must be %d bytes, got %d" % (GLOBAL_SIZE, len(b)))
        return cls(b[0], b[1], b[2], bytes(b[3:64]))

    def to_bytes(self) -> bytes:
        out = bytes((self.midi_channel & 0xFF, self.velocity_curve & 0xFF,
                     self.const_velocity & 0xFF)) + bytes(self.opaque).ljust(61, b"\x00")[:61]
        if len(out) != GLOBAL_SIZE:
            raise AssertionError("global length %d != %d" % (len(out), GLOBAL_SIZE))
        return out

    def to_dict(self) -> dict:
        return {
            "midi_channel": self.midi_channel,
            "velocity_curve": self.velocity_curve,
            "const_velocity": self.const_velocity,
            "opaque_hex": bytes(self.opaque).hex(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Global":
        opaque = bytes.fromhex(d.get("opaque_hex", "")) or b"\x00" * 61
        return cls(int(d.get("midi_channel", 0)), int(d.get("velocity_curve", 1)),
                   int(d.get("const_velocity", 127)), opaque)


NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(n: int) -> str:
    """MIDI note -> name (C4 = 60). 128 -> 'No Assign'."""
    if n == NO_VALUE:
        return "No Assign"
    if n < 0 or n > 127:
        return str(n)
    return "%s%d" % (NOTE_NAMES[n % 12], n // 12 - 1)


if __name__ == "__main__":
    import json
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "captures/probe-01.jsonl"
    for line in open(path, encoding="utf-8"):
        rec = json.loads(line)
        if rec.get("kind") != "sysex":
            continue
        m = parse_sysex(bytes.fromhex(rec["hex"]))
        if m.kind == "scene_dump":
            sc = Scene.from_bytes(m.data)
            print("scene:", repr(sc.name), "pads:", [p.numbers[0] for p in sc.pads])
            assert sc.to_bytes() == m.data
        elif m.kind == "global_dump":
            g = Global.from_bytes(m.data)
            print("global: ch=%d velcurve=%d constvel=%d" % (g.midi_channel, g.velocity_curve, g.const_velocity))
            assert g.to_bytes() == m.data
        else:
            print(m.kind, m.extra)
