import tempfile
import unittest
from pathlib import Path

from korugu import containers as c
from korugu import protocol as p

FIX = Path(__file__).resolve().parent / "fixtures"
GLOB = FIX / "nanoPAD Global.nanopad_glob"
SET = FIX / "nanoPAD Scene Set.nanopad_set"


class TestContainers(unittest.TestCase):
    def test_global_load_and_roundtrip(self):
        g = c.load_global_file(GLOB)
        self.assertEqual((g.midi_channel, g.velocity_curve, g.const_velocity), (0, 1, 127))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out.nanopad_glob"
            c.save_global_file(out, g)
            self.assertEqual(out.read_bytes(), GLOB.read_bytes())

    def test_scene_set_load_and_roundtrip(self):
        scenes = c.load_scene_set_file(SET)
        self.assertEqual([s.name for s in scenes], ["Drum Kit", "Chromatic 1", "Chromatic 2", "Chromatic 3"])
        self.assertEqual([s.pads[0].numbers[0] for s in scenes], [39, 60, 72, 84])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out.nanopad_set"
            c.save_scene_set_file(out, scenes)
            self.assertEqual(out.read_bytes(), SET.read_bytes())

    def test_scene_file_roundtrip_and_dispatch(self):
        scenes = c.load_scene_set_file(SET)
        with tempfile.TemporaryDirectory() as d:
            sf = Path(d) / "one.nanopad_data"
            c.save_scene_file(sf, scenes[1])
            kind, data = c.load_editor_file(sf)
            self.assertEqual(kind, "scene")
            self.assertEqual(data.to_bytes(), scenes[1].to_bytes())
            kind, data = c.load_editor_file(SET)
            self.assertEqual(kind, "scenes")
            self.assertEqual(len(data), 4)
            kind, data = c.load_editor_file(GLOB)
            self.assertEqual(kind, "global")

    def test_bad_file(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.bin"
            bad.write_bytes(b"nope")
            with self.assertRaises(c.ContainerError):
                c.load_scene_set_file(bad)


if __name__ == "__main__":
    unittest.main()
