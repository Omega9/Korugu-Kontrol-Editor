import unittest

from korugu import ops
from korugu import protocol as p
from korugu.device import NanoPadSession, NoResponseError, DeviceRejectedError


class FakeTransport:
    """nanoPAD emulator: responds to SysEx requests the same way as a live device."""

    backend = "fake"

    def __init__(self, scenes, g, channel=0):
        self.in_name = "nanoPAD PAD"
        self.out_name = "nanoPAD CTRL"
        self.channel = channel
        self.slots = [s.to_bytes() for s in scenes]
        self.current = 0
        self.ram = bytearray(self.slots[0])
        self.glob = g.to_bytes()
        self.outbox = []
        self.verbose = False
        self.answered = True

    # -- helpers --
    def _reply(self, data: bytes):
        self.outbox.append(bytes(data))

    def _hdr(self, body: bytes) -> bytes:
        return bytes((0xF0, 0x42, 0x40 | self.channel, 0x00, 0x01, 0x03, 0x00)) + body + b"\xF7"

    def _ack(self):
        self._reply(self._hdr(bytes((0x5F, 0x23, 0x00))))

    # -- transport API --
    def send(self, data: bytes):
        if not self.answered:
            return
        data = bytes(data)
        if data == p.identity_request():
            self._reply(bytes((0xF0, 0x7E, self.channel, 0x06, 0x02, 0x42, 0x03, 0x01, 0x00, 0x00,
                               0x29, 0x00, 0x00, 0x00, 0xF7)))
            return
        if len(data) >= 5 and data[:4] == bytes((0xF0, 0x42, 0x50, 0x00)):
            echo = data[4]
            self._reply(bytes((0xF0, 0x42, 0x50, 0x01, self.channel, echo, 0x03, 0x01, 0x00, 0x00,
                               0x29, 0x00, 0x00, 0x00, 0xF7)))
            return
        if data[:2] == b"\xf0\x42" and data[3:7] == bytes((0x00, 0x01, 0x03, 0x00)):
            cmd = data[7]
            if cmd == 0x1F:
                func, arg = data[8], data[9]
                if func == p.FN_SCENE_DUMP_REQ:
                    self._reply(self._hdr(bytes((0x7F, 0x7F, 0x02, 0x02, 0x14, 0x40)) + p.pack78(bytes(self.ram))))
                elif func == p.FN_GLOBAL_DUMP_REQ:
                    self._reply(self._hdr(bytes((0x7F, 0x4B, 0x51)) + p.pack78(self.glob)))
                elif func == p.FN_SCENE_CHANGE_REQ:
                    self.current = arg & 3
                    self.ram = bytearray(self.slots[self.current])
                    self._reply(self._hdr(bytes((0x5F, 0x4F, self.current))))
                    self._ack()
                elif func == p.FN_SCENE_WRITE_REQ:
                    self.slots[arg & 3] = bytes(self.ram)
                    self._reply(self._hdr(bytes((0x5F, 0x4F, arg & 3))))
                    self._reply(self._hdr(bytes((0x5F, 0x21, 0x00))))
            elif cmd == 0x7F:
                if data[8] == 0x7F and data[12] == 0x40:
                    self.ram = bytearray(p.unpack78(data[13:-1]))
                    self._ack()
                elif data[8] == 0x4B and data[9] == 0x51:
                    self.glob = p.unpack78(data[10:-1])
                    self._ack()
            return

    def poll(self, timeout: float = 0.0):
        out, self.outbox = self.outbox, []
        return out

    def close(self):
        pass


class TestSession(unittest.TestCase):
    def setUp(self):
        self.scenes = ops.default_scenes()
        self.scenes[0].name = "My Kit"
        self.scenes[1].name = "My Chromatic"
        self.g = ops.default_global()
        self.g.midi_channel = 3
        self.t = FakeTransport(self.scenes, self.g)
        self.s = NanoPadSession(self.t)

    def test_discover_sets_channel(self):
        self.t.channel = 5
        info = self.s.discover()
        self.assertEqual(self.s.channel, 5)
        self.assertEqual(info.channel, 5)
        self.assertTrue(info.version_hex)

    def test_read_scene_and_global(self):
        sc = self.s.read_scene()
        self.assertEqual(sc.name, "My Kit")
        g = self.s.read_global()
        self.assertEqual(g.midi_channel, 3)

    def test_write_scene_ack(self):
        new = ops.copy_scene(self.scenes[0])
        new.name = "Edited"
        self.s.write_scene(new)
        self.assertEqual(self.t.ram, new.to_bytes())

    def test_change_scene(self):
        self.s.change_scene(2)
        self.assertEqual(self.t.current, 2)
        self.assertEqual(self.s.read_scene().name, "Chromatic 2")

    def test_read_scene_set_and_restore(self):
        scenes = self.s.read_scene_set(restore=1)
        self.assertEqual([s.name for s in scenes], ["My Kit", "My Chromatic", "Chromatic 2", "Chromatic 3"])
        self.assertEqual(self.t.current, 1)

    def test_write_scene_to_slot(self):
        new = ops.copy_scene(self.scenes[1])
        new.name = "Slot 2 New"
        self.s.write_scene_to_slot(new, 1)
        self.assertEqual(self.t.current, 1)
        self.assertEqual(bytes(self.t.slots[1]), new.to_bytes())
        self.assertEqual(self.s.read_scene().name, "Slot 2 New")

    def test_write_scene_set(self):
        newscenes = [ops.copy_scene(s) for s in self.scenes]
        for i, s in enumerate(newscenes):
            s.name = "Set %d" % i
        self.s.write_scene_set(newscenes, restore=0)
        self.assertEqual(self.t.current, 0)
        for i in range(4):
            self.assertEqual(bytes(self.t.slots[i]), newscenes[i].to_bytes())

    def test_no_response(self):
        self.t.answered = False
        with self.assertRaises(NoResponseError):
            self.s.read_scene()

    def test_global_write(self):
        g2 = ops.default_global()
        g2.midi_channel = 7
        g2.velocity_curve = 2
        self.s.write_global(g2)
        self.assertEqual(self.t.glob, g2.to_bytes())


if __name__ == "__main__":
    unittest.main()
