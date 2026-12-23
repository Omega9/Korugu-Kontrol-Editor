import tempfile
import unittest
from pathlib import Path
from unittest import mock

from korugu import alsa
from korugu import transport


SEQ_CLIENTS = """Client info
  cur  clients : 8
  peak clients : 24
  max  clients : 192

Client   0 : "System" [Kernel Legacy]
  Port   0 : "Timer" (Rwe-) [In/Out]
    Connecting To: 142:0
  Port   1 : "Announce" (R-e-) [In]
    Connecting To: 142:0
Client  14 : "Midi Through" [Kernel Legacy]
  Port   0 : "Midi Through Port-0" (RWe-) [In/Out]
Client  28 : "nanoPAD" [Kernel Legacy]
  Port   0 : "nanoPAD _ CTRL" (RWeX) [In/Out]
Client 142 : "PipeWire-System" [User Legacy]
  Port   0 : "input" (rwe-) [In/Out]
Client 150 : "korugu" [User Legacy]
  Port   0 : "io" (RWe-) [In/Out]
"""

CARDS = """ 0 [U88es          ]: USB-Audio - USB Keystation 88es
                      M-Audio USB Keystation 88es at usb-0000:06:00.3-1, full speed
 3 [nanoPAD        ]: USB-Audio - nanoPAD
                      KORG INC. nanoPAD at usb-0000:01:00.0-2, full speed
"""


def _sysex_frame(size: int) -> bytes:
    data = bytes((i % 127) for i in range(size - 2))
    return b"\xf0" + data + b"\xf7"


class AlsaPortDiscoveryTests(unittest.TestCase):
    def test_parse_seq_clients_filters_system_pipewire_and_korugu(self):
        ports = alsa.parse_seq_clients(SEQ_CLIENTS)
        self.assertIn((28, 0, "nanoPAD", "nanoPAD _ CTRL"), ports)
        self.assertIn((14, 0, "Midi Through", "Midi Through Port-0"), ports)
        names = [cname for _, _, cname, _ in ports]
        self.assertNotIn("System", names)
        self.assertNotIn("PipeWire-System", names)
        self.assertNotIn("korugu", names)

    def test_list_seq_ports_formats_rtmidi_style_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp) / "clients"
            proc.write_text(SEQ_CLIENTS, encoding="utf-8")
            ins, outs = alsa.list_seq_ports(str(proc))
        expected = [
            "Midi Through:Midi Through Port-0 14:0",
            "nanoPAD:nanoPAD _ CTRL 28:0",
        ]
        self.assertEqual(ins, expected)
        self.assertEqual(outs, expected)

    def test_parse_seq_address(self):
        self.assertEqual(alsa.parse_seq_address("nanoPAD:nanoPAD _ CTRL 28:0"), (28, 0))
        with self.assertRaises(alsa.AlsaError):
            alsa.parse_seq_address("nanoPAD:midiC3D0")

    def test_list_rawmidi_ports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev = root / "snd"
            dev.mkdir()
            for name in ("midiC3D0", "midiC0D0", "controlC3", "seq"):
                (dev / name).write_bytes(b"")
            cards = root / "cards"
            cards.write_text(CARDS, encoding="utf-8")
            ins, outs = alsa.list_rawmidi_ports(str(dev), str(cards))
        self.assertEqual(ins, ["U88es:midiC0D0", "nanoPAD:midiC3D0"])
        self.assertEqual(outs, ins)

    def test_rawmidi_node_path(self):
        self.assertEqual(alsa.rawmidi_node_path("nanoPAD:midiC3D0"), "/dev/snd/midiC3D0")
        self.assertEqual(alsa.rawmidi_node_path("/dev/snd/midiC3D0"), "/dev/snd/midiC3D0")
        with self.assertRaises(alsa.AlsaError):
            alsa.rawmidi_node_path("nanoPAD:nanoPAD _ CTRL 28:0")


class MidiStreamDecoderTests(unittest.TestCase):
    def test_reassembles_fragmented_large_sysex(self):
        frame = _sysex_frame(289)
        decoder = alsa.MidiStreamDecoder()
        self.assertEqual(decoder.feed(frame[:256]), [])
        self.assertEqual(decoder.feed(frame[256:]), [frame])

    def test_reassembles_byte_by_byte(self):
        frame = _sysex_frame(85)
        decoder = alsa.MidiStreamDecoder()
        out = []
        for b in frame:
            out.extend(decoder.feed(bytes((b,))))
        self.assertEqual(out, [frame])

    def test_splits_short_messages_and_mixed_stream(self):
        frame = _sysex_frame(10)
        chunk = bytes((0x90, 60, 127, 0xB0, 7, 100)) + frame + bytes((0x80, 60, 0, 0xF8))
        decoder = alsa.MidiStreamDecoder()
        self.assertEqual(
            decoder.feed(chunk),
            [bytes((0x90, 60, 127)), bytes((0xB0, 7, 100)), frame,
             bytes((0x80, 60, 0)), bytes((0xF8,))],
        )

    def test_ignores_orphan_data_bytes(self):
        decoder = alsa.MidiStreamDecoder()
        self.assertEqual(decoder.feed(bytes((0x40, 0x41))), [])
        self.assertEqual(decoder.feed(bytes((0x90, 60, 127))), [bytes((0x90, 60, 127))])


class BackendSelectionTests(unittest.TestCase):
    def test_auto_chain_linux_prefers_native_alsa_then_mido(self):
        with mock.patch("korugu.transport.sys.platform", "linux"):
            self.assertEqual(transport._auto_chain(), ["aseq", "rawmidi", "mido"])

    def test_auto_chain_windows_and_macos(self):
        with mock.patch("korugu.transport.sys.platform", "win32"):
            self.assertEqual(transport._auto_chain(), ["winmm", "mido"])
        with mock.patch("korugu.transport.sys.platform", "darwin"):
            self.assertEqual(transport._auto_chain(), ["mido"])

    def test_list_ports_auto_falls_back_from_aseq_to_rawmidi(self):
        calls = []

        def fake_ports(backend):
            calls.append(backend)
            if backend == "aseq":
                raise transport.TransportError("no libasound")
            return ["nanoPAD:midiC3D0"], ["nanoPAD:midiC3D0"]

        with mock.patch.object(transport, "_auto_chain", return_value=["aseq", "rawmidi", "mido"]), \
                mock.patch.object(transport, "_list_ports_backend", side_effect=fake_ports):
            ins, outs = transport.list_ports("auto")
        self.assertEqual(calls, ["aseq", "rawmidi"])
        self.assertEqual(ins, ["nanoPAD:midiC3D0"])
        self.assertEqual(outs, ins)

    def test_open_transport_auto_falls_back_to_rawmidi(self):
        calls = []
        sentinel = object()

        def fake_ports(backend):
            calls.append(("list", backend))
            if backend == "aseq":
                raise transport.TransportError("no libasound")
            return ["nanoPAD:midiC3D0"], ["nanoPAD:midiC3D0"]

        def fake_open(backend, in_name, out_name):
            calls.append(("open", backend, in_name, out_name))
            return sentinel

        with mock.patch.object(transport, "_auto_chain", return_value=["aseq", "rawmidi", "mido"]), \
                mock.patch.object(transport, "_list_ports_backend", side_effect=fake_ports), \
                mock.patch.object(transport, "_open_backend_transport", side_effect=fake_open):
            t = transport.open_transport()
        self.assertIs(t, sentinel)
        self.assertEqual(calls, [
            ("list", "aseq"),
            ("list", "rawmidi"),
            ("open", "rawmidi", "nanoPAD:midiC3D0", "nanoPAD:midiC3D0"),
        ])

    def test_suggest_nanopad_ports_accepts_native_linux_names(self):
        for name in ("nanoPAD:nanoPAD _ CTRL 28:0", "nanoPAD:midiC3D0"):
            si, so = transport.suggest_nanopad_ports([name], [name])
            self.assertEqual((si, so), (name, name))


if __name__ == "__main__":
    unittest.main()
