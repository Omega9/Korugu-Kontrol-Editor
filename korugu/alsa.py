"""Native ALSA MIDI access for Linux without third-party Python packages.

Two transports are provided:

* :class:`AlsaSeqTransport` — ALSA sequencer via ``libasound`` (ctypes).
  Works alongside PipeWire and DAWs, and is the preferred Linux transport.
* :class:`RawMidiTransport` — fallback through ``/dev/snd/midiC*D*`` nodes.
  The node is usually held by PipeWire, so this is only a fallback.

The module is importable on every platform; ``libasound`` is loaded lazily
when a transport is actually opened.
"""
from __future__ import annotations

import ctypes as C
import os
import re
import select
import time

__all__ = [
    "AlsaError",
    "AlsaSeqTransport",
    "RawMidiTransport",
    "MidiStreamDecoder",
    "parse_seq_clients",
    "list_seq_ports",
    "parse_seq_address",
    "list_rawmidi_ports",
    "rawmidi_node_path",
]


class AlsaError(RuntimeError):
    """ALSA native transport error."""


# =====================================================================================
# ALSA sequencer API (libasound via ctypes), modelled after the NRGZ yrg-control code
# =====================================================================================

SND_SEQ_OPEN_DUPLEX = 3
SND_SEQ_QUEUE_DIRECT = 253

PORT_CAP_READ = 0x01
PORT_CAP_WRITE = 0x02
PORT_CAP_SUBS_READ = 0x20
PORT_CAP_SUBS_WRITE = 0x40

PORT_TYPE_MIDI_GENERIC = 0x02
PORT_TYPE_APPLICATION = 0x100000

EAGAIN = 11

CLIENT_RE = re.compile(r'^Client\s+(\d+)\s+:\s+"([^"]*)"')
PORT_RE = re.compile(r'^\s+Port\s+(\d+)\s+:\s+"([^"]*)"')
SEQ_ADDR_RE = re.compile(r"(\d+):(\d+)\s*$")


class _RealTime(C.Structure):
    _fields_ = [("tv_sec", C.c_uint), ("tv_nsec", C.c_uint)]


class _Timestamp(C.Union):
    _fields_ = [("tick", C.c_uint), ("time", _RealTime)]


class _Addr(C.Structure):
    _fields_ = [("client", C.c_ubyte), ("port", C.c_ubyte)]


class _Ext(C.Structure):
    _fields_ = [("len", C.c_uint), ("ptr", C.c_void_p)]


class _Note(C.Structure):
    _fields_ = [("channel", C.c_ubyte), ("note", C.c_ubyte),
                ("velocity", C.c_ubyte), ("off_velocity", C.c_ubyte),
                ("duration", C.c_uint)]


class _Ctrl(C.Structure):
    _fields_ = [("channel", C.c_ubyte), ("unused", C.c_ubyte * 3),
                ("param", C.c_uint), ("value", C.c_int)]


class _Data(C.Union):
    _fields_ = [("note", _Note), ("ctrl", _Ctrl),
                ("raw8", C.c_ubyte * 12), ("ext", _Ext)]


class Event(C.Structure):
    _fields_ = [("type", C.c_ubyte), ("flags", C.c_ubyte),
                ("tag", C.c_ubyte), ("queue", C.c_ubyte),
                ("time", _Timestamp),
                ("source", _Addr), ("dest", _Addr),
                ("data", _Data)]


_lib = None


def _setup(lib):
    lib.snd_seq_open.argtypes = [C.POINTER(C.c_void_p), C.c_char_p, C.c_int, C.c_int]
    lib.snd_seq_set_client_name.argtypes = [C.c_void_p, C.c_char_p]
    lib.snd_seq_client_id.argtypes = [C.c_void_p]
    lib.snd_seq_client_id.restype = C.c_int
    lib.snd_seq_create_simple_port.argtypes = [C.c_void_p, C.c_char_p, C.c_uint, C.c_uint]
    lib.snd_seq_create_simple_port.restype = C.c_int
    lib.snd_seq_connect_to.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int]
    lib.snd_seq_connect_from.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int]
    lib.snd_seq_event_output.argtypes = [C.c_void_p, C.POINTER(Event)]
    lib.snd_seq_drain_output.argtypes = [C.c_void_p]
    lib.snd_seq_event_input.argtypes = [C.c_void_p, C.POINTER(C.POINTER(Event))]
    lib.snd_seq_event_input.restype = C.c_int
    lib.snd_seq_close.argtypes = [C.c_void_p]
    lib.snd_midi_event_new.argtypes = [C.c_size_t, C.POINTER(C.c_void_p)]
    lib.snd_midi_event_no_status.argtypes = [C.c_void_p, C.c_int]
    lib.snd_midi_event_encode.argtypes = [C.c_void_p, C.POINTER(C.c_ubyte),
                                          C.c_long, C.POINTER(Event)]
    lib.snd_midi_event_encode.restype = C.c_long
    lib.snd_midi_event_decode.argtypes = [C.c_void_p, C.POINTER(C.c_ubyte),
                                          C.c_long, C.POINTER(Event)]
    lib.snd_midi_event_decode.restype = C.c_long
    lib.snd_midi_event_free.argtypes = [C.c_void_p]


def _load_lib():
    global _lib
    if _lib is not None:
        return _lib
    last = None
    for name in ("libasound.so.2", "libasound.so"):
        try:
            lib = C.CDLL(name)
            break
        except OSError as exc:
            last = exc
    else:
        raise AlsaError("libasound not available: %s" % last)
    if C.sizeof(Event) != 32:
        raise AlsaError("unexpected snd_seq_event_t size %d" % C.sizeof(Event))
    _setup(lib)
    _lib = lib
    return lib


def _check(code: int, what: str) -> int:
    if code < 0:
        raise AlsaError("%s failed: %d" % (what, code))
    return code


# =====================================================================================
# Port discovery
# =====================================================================================

def parse_seq_clients(text: str) -> list[tuple[int, int, str, str]]:
    """Parse /proc/asound/seq/clients into (client, port, client name, port name)."""
    ports: list[tuple[int, int, str, str]] = []
    client: tuple[int, str] | None = None
    for line in text.splitlines():
        m = CLIENT_RE.match(line)
        if m:
            client = (int(m.group(1)), m.group(2))
            continue
        m = PORT_RE.match(line)
        if m and client is not None:
            cid, cname = client
            if cname == "System" or cname.startswith("PipeWire-") or cname.lower().startswith("korugu"):
                continue
            ports.append((cid, int(m.group(1)), cname, m.group(2)))
    return ports


def list_seq_ports(proc_path: str = "/proc/asound/seq/clients") -> tuple[list[str], list[str]]:
    """Return (inputs, outputs) from the ALSA sequencer port list."""
    try:
        with open(proc_path, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as exc:
        raise AlsaError("cannot read ALSA sequencer clients: %s" % exc) from exc
    names = ["%s:%s %d:%d" % (cname, pname, cid, pid)
             for cid, pid, cname, pname in parse_seq_clients(text)]
    return names, list(names)


def parse_seq_address(name: str) -> tuple[int, int]:
    """Extract (client, port) from an ALSA sequencer port name."""
    m = SEQ_ADDR_RE.search(name or "")
    if not m:
        raise AlsaError("not an ALSA sequencer port name: %r" % name)
    return int(m.group(1)), int(m.group(2))


CARD_RE = re.compile(r"^\s*(\d+)\s+\[([^\]]*)\]:\s*(\S+)\s+-\s*(.*)$")
RAWMIDI_NODE_RE = re.compile(r"midiC(\d+)D(\d+)")


def _parse_cards(text: str) -> dict[int, str]:
    cards: dict[int, str] = {}
    for line in text.splitlines():
        m = CARD_RE.match(line)
        if m:
            cards[int(m.group(1))] = m.group(2).strip() or "card%s" % m.group(1)
    return cards


def list_rawmidi_ports(dev_dir: str = "/dev/snd",
                       cards_path: str = "/proc/asound/cards") -> tuple[list[str], list[str]]:
    """Return (inputs, outputs) for rawmidi nodes such as ``nanoPAD:midiC3D0``."""
    try:
        entries = sorted(os.listdir(dev_dir))
    except OSError as exc:
        raise AlsaError("cannot list %s: %s" % (dev_dir, exc)) from exc
    try:
        with open(cards_path, "r", encoding="utf-8") as f:
            cards = _parse_cards(f.read())
    except OSError:
        cards = {}
    names = []
    for entry in entries:
        m = RAWMIDI_NODE_RE.fullmatch(entry)
        if not m:
            continue
        card = int(m.group(1))
        names.append("%s:%s" % (cards.get(card, "card%d" % card), entry))
    return names, list(names)


def rawmidi_node_path(name: str) -> str:
    """Resolve a rawmidi port name (or node name) to a /dev/snd path."""
    m = RAWMIDI_NODE_RE.search(name or "")
    if not m:
        raise AlsaError("not an ALSA rawmidi device name: %r" % name)
    return os.path.join("/dev/snd", m.group(0))


# =====================================================================================
# ALSA sequencer transport
# =====================================================================================

class AlsaSeqTransport:
    """Bidirectional nanoPAD transport over one ALSA sequencer port."""

    backend = "aseq"

    def __init__(self, in_name: str, out_name: str):
        self.in_name = in_name
        self.out_name = out_name
        self.lib = _load_lib()
        self.src = parse_seq_address(in_name)
        self.dst = parse_seq_address(out_name)
        self.seq = C.c_void_p()
        self.parser = C.c_void_p()
        self.closed = False
        self._buf = (C.c_ubyte * 4096)()
        self._decoder = MidiStreamDecoder()
        try:
            _check(self.lib.snd_seq_open(C.byref(self.seq), b"default",
                                         SND_SEQ_OPEN_DUPLEX, 1), "snd_seq_open")
            _check(self.lib.snd_seq_set_client_name(self.seq, b"korugu"), "set_client_name")
            self.client_id = self.lib.snd_seq_client_id(self.seq)
            caps = PORT_CAP_READ | PORT_CAP_WRITE | PORT_CAP_SUBS_READ | PORT_CAP_SUBS_WRITE
            self.port = _check(self.lib.snd_seq_create_simple_port(
                self.seq, b"io", caps,
                PORT_TYPE_MIDI_GENERIC | PORT_TYPE_APPLICATION), "create_simple_port")
            _check(self.lib.snd_seq_connect_to(
                self.seq, self.port, self.dst[0], self.dst[1]), "connect_to")
            _check(self.lib.snd_seq_connect_from(
                self.seq, self.port, self.src[0], self.src[1]), "connect_from")
            _check(self.lib.snd_midi_event_new(4096, C.byref(self.parser)), "midi_event_new")
            self.lib.snd_midi_event_no_status(self.parser, 0)
        except Exception:
            self.close()
            raise

    def send(self, data: bytes):
        data = bytes(data)
        if not data:
            return
        src = (C.c_ubyte * len(data)).from_buffer_copy(data)
        pos = 0
        while pos < len(data):
            ev = Event()
            ptr = C.cast(C.byref(src, pos), C.POINTER(C.c_ubyte))
            n = self.lib.snd_midi_event_encode(
                self.parser, ptr, C.c_long(len(data) - pos), C.byref(ev))
            if n < 0:
                raise AlsaError("snd_midi_event_encode failed: %d" % n)
            if n == 0:
                raise AlsaError("incomplete MIDI message")
            pos += int(n)
            if ev.type:
                self._output(ev)

    def _output(self, ev):
        ev.source.client = self.client_id & 0xFF
        ev.source.port = self.port & 0xFF
        ev.dest.client = self.dst[0] & 0xFF
        ev.dest.port = self.dst[1] & 0xFF
        ev.queue = SND_SEQ_QUEUE_DIRECT
        deadline = time.monotonic() + 1.0
        while True:
            rc = self.lib.snd_seq_event_output(self.seq, C.byref(ev))
            if rc != -EAGAIN:
                _check(rc, "event_output")
                break
            if time.monotonic() >= deadline:
                raise AlsaError("snd_seq_event_output timed out")
            time.sleep(0.005)
        _check(self.lib.snd_seq_drain_output(self.seq), "drain_output")

    def _read_events(self, out: list[bytes]):
        while True:
            ptr = C.POINTER(Event)()
            rc = self.lib.snd_seq_event_input(self.seq, C.byref(ptr))
            if rc >= 0 and ptr:
                n = self.lib.snd_midi_event_decode(
                    self.parser, self._buf, C.c_long(len(self._buf)), ptr)
                if n > 0:
                    # The kernel splits large SysEx events at 256 bytes; feed the
                    # decoded bytes through the stream decoder to reassemble them.
                    out.extend(self._decoder.feed(bytes(bytearray(self._buf[:n]))))
                continue
            if rc == -EAGAIN:
                return
            if rc < 0:
                raise AlsaError("snd_seq_event_input failed: %d" % rc)
            return

    def poll(self, timeout: float = 0.0) -> list[bytes]:
        end = time.monotonic() + max(0.0, timeout)
        out: list[bytes] = []
        while True:
            self._read_events(out)
            if out or time.monotonic() >= end:
                return out
            time.sleep(0.005)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.parser:
            try:
                self.lib.snd_midi_event_free(self.parser)
            except Exception:
                pass
            self.parser = C.c_void_p()
        if self.seq:
            try:
                self.lib.snd_seq_close(self.seq)
            except Exception:
                pass
            self.seq = C.c_void_p()


# =====================================================================================
# Rawmidi fallback
# =====================================================================================

class MidiStreamDecoder:
    """Split a raw MIDI byte stream into complete messages (SysEx and short ones)."""

    def __init__(self):
        self._status = 0
        self._need = 0
        self._buf = bytearray()

    @staticmethod
    def _data_len(status: int) -> int:
        if 0x80 <= status <= 0xBF or 0xE0 <= status <= 0xEF:
            return 2
        if 0xC0 <= status <= 0xDF:
            return 1
        if status in (0xF1, 0xF3):
            return 1
        if status == 0xF2:
            return 2
        return 0

    def feed(self, chunk: bytes) -> list[bytes]:
        out: list[bytes] = []
        for b in bytes(chunk):
            if b >= 0xF8:  # realtime bytes may occur anywhere, even inside SysEx
                out.append(bytes((b,)))
                continue
            if self._status == 0xF0:
                if b == 0xF7:
                    self._buf.append(b)
                    out.append(bytes(self._buf))
                    self._buf.clear()
                    self._status = 0
                    self._need = 0
                elif b == 0xF0:
                    self._buf = bytearray((b,))
                elif b & 0x80:
                    self._buf.clear()
                    self._status = 0
                    self._need = 0
                    self._start(b, out)
                else:
                    self._buf.append(b)
                continue
            if b & 0x80:
                self._start(b, out)
                continue
            if self._status:
                self._buf.append(b)
                if len(self._buf) == self._need + 1:
                    out.append(bytes(self._buf))
                    self._buf.clear()
                    self._status = 0
                    self._need = 0
            # orphan data bytes outside a message are ignored
        return out

    def _start(self, status: int, out: list[bytes]):
        self._status = status
        self._buf = bytearray((status,))
        if status == 0xF0:
            return
        if status == 0xF6:
            out.append(bytes((status,)))
            self._status = 0
            self._buf.clear()
            return
        n = self._data_len(status)
        if n == 0:
            # stray F7 or unsupported system-common byte: drop
            self._status = 0
            self._buf.clear()
        else:
            self._need = n


class RawMidiTransport:
    """Fallback transport over /dev/snd/midiC*D* (one duplex node for nanoPAD)."""

    backend = "rawmidi"

    def __init__(self, in_name: str, out_name: str):
        self.in_name = in_name
        self.out_name = out_name
        in_path = rawmidi_node_path(in_name)
        out_path = rawmidi_node_path(out_name)
        self._in_fd = None
        self._out_fd = None
        self._decoder = MidiStreamDecoder()
        try:
            fd = os.open(in_path, os.O_RDWR | os.O_NONBLOCK)
            self._in_fd = fd
            if out_path == in_path:
                self._out_fd = fd
            else:
                self._out_fd = os.open(out_path, os.O_RDWR | os.O_NONBLOCK)
        except OSError as exc:
            self.close()
            raise AlsaError(
                "cannot open rawmidi %s: %s (is it busy with PipeWire or another app?)"
                % (in_path, exc)) from exc

    def send(self, data: bytes):
        data = bytes(data)
        if not data:
            return
        deadline = time.monotonic() + 2.0
        pos = 0
        while pos < len(data):
            try:
                pos += os.write(self._out_fd, data[pos:])
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise AlsaError("rawmidi write timed out")
                select.select([], [self._out_fd], [], 0.05)
            except OSError as exc:
                raise AlsaError("rawmidi write failed: %s" % exc) from exc

    def poll(self, timeout: float = 0.0) -> list[bytes]:
        end = time.monotonic() + max(0.0, timeout)
        out: list[bytes] = []
        fd = self._in_fd
        while True:
            wait = 0.0 if out else max(0.0, end - time.monotonic())
            r, _, _ = select.select([fd], [], [], wait)
            if r:
                try:
                    chunk = os.read(fd, 4096)
                except BlockingIOError:
                    chunk = b""
                except OSError as exc:
                    raise AlsaError("rawmidi read failed: %s" % exc) from exc
                if chunk:
                    out.extend(self._decoder.feed(chunk))
                    continue
            if out or time.monotonic() >= end:
                return out

    def close(self):
        fds = {self._in_fd, self._out_fd}
        self._in_fd = None
        self._out_fd = None
        for fd in fds:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
