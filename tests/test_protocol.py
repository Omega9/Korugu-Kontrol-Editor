import json
import unittest
from pathlib import Path

import korugu as np

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "captures" / "probe-01.jsonl"


class TestPacking(unittest.TestCase):
    def test_roundtrip_randomish(self):
        data = bytes(range(256)) * 3
        packed = np.pack78(data)
        self.assertEqual(np.unpack78(packed), data)

    def test_captured_scene_payload(self):
        recs = [json.loads(l) for l in CAPTURE.read_text(encoding="utf-8").splitlines() if l.strip()]
        sysex = [bytes.fromhex(r["hex"]) for r in recs if r.get("kind") == "sysex"]
        scene_frame = next(b for b in sysex if b[:13] == bytes.fromhex("f0 42 40 00 01 03 00 7f 7f 02 02 14 40"))
        payload = scene_frame[13:-1]
        self.assertEqual(len(payload), 275)
        self.assertEqual(np.pack78(np.unpack78(payload)), payload)


class TestParseCapture(unittest.TestCase):
    def setUp(self):
        recs = [json.loads(l) for l in CAPTURE.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.msgs = [np.parse_sysex(bytes.fromhex(r["hex"])) for r in recs if r.get("kind") == "sysex"]

    def test_kinds(self):
        kinds = [m.kind for m in self.msgs]
        self.assertEqual(kinds, ["identity_reply", "search_reply", "global_dump", "scene_dump"])

    def test_scene_dump(self):
        m = next(m for m in self.msgs if m.kind == "scene_dump")
        self.assertEqual(len(m.data), np.SCENE_SIZE)
        sc = np.Scene.from_bytes(m.data)
        self.assertEqual(sc.name, "Chromatic 0")
        self.assertEqual([p.numbers[0] for p in sc.pads],
                         [39, 48, 45, 43, 51, 49, 36, 38, 40, 42, 44, 46])
        self.assertEqual(sc.xy.midi_channel, 16)
        self.assertEqual(sc.xy.x_cc, 2)
        self.assertEqual(sc.xy.y_cc, 64)
        self.assertEqual(sc.to_bytes(), m.data)
        # dict round-trip
        self.assertEqual(np.Scene.from_dict(sc.to_dict()).to_bytes(), m.data)

    def test_global_dump(self):
        m = next(m for m in self.msgs if m.kind == "global_dump")
        g = np.Global.from_bytes(m.data)
        self.assertEqual((g.midi_channel, g.velocity_curve, g.const_velocity), (0, 1, 127))
        self.assertEqual(g.to_bytes(), m.data)
        self.assertEqual(np.Global.from_dict(g.to_dict()).to_bytes(), m.data)

    def test_search_channel(self):
        m = next(m for m in self.msgs if m.kind == "search_reply")
        self.assertEqual(m.ch, 0)
        self.assertEqual(m.echo_id, 1)


class TestMessageBuilders(unittest.TestCase):
    def test_scene_dump_message_size(self):
        sc = np.Scene.from_dict({"name": "Test", "xy": {}, "pads": [{} for _ in range(12)]})
        msg = np.scene_dump_message(0, sc.to_bytes())
        self.assertEqual(len(msg), 289)
        self.assertEqual(msg[:13], bytes.fromhex("f0 42 40 00 01 03 00 7f 7f 02 02 14 40"))
        self.assertEqual(msg[-1], 0xF7)

    def test_global_dump_message_size(self):
        g = np.Global()
        msg = np.global_dump_message(0, g.to_bytes())
        self.assertEqual(len(msg), 85)
        self.assertEqual(msg[:10], bytes.fromhex("f0 42 40 00 01 03 00 7f 4b 51"))

    def test_note_name(self):
        self.assertEqual(np.note_name(60), "C4")
        self.assertEqual(np.note_name(39), "D#2")
        self.assertEqual(np.note_name(np.NO_VALUE), "No Assign")


if __name__ == "__main__":
    unittest.main()
