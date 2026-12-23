"""Cross-platform MIDI transport for SysEx.

Windows: WinMM via ctypes (no external dependencies).
Linux: native ALSA (sequencer via libasound ctypes, rawmidi fallback),
       then mido + python-rtmidi as a fallback.
macOS: mido + python-rtmidi (`pip install mido python-rtmidi`).

Unified interface:
    transport.send(bytes)          — send a SysEx frame (F0 ... F7)
    transport.poll(timeout)        — return a list of incoming messages (bytes)
    transport.close()
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass

__all__ = ["TransportError", "PortInfo", "BACKEND_CHOICES", "list_ports",
           "suggest_nanopad_ports", "open_transport", "WinMMTransport",
           "MidoTransport"]


class TransportError(RuntimeError):
    pass


@dataclass
class PortInfo:
    name: str
    direction: str  # "in" | "out"


# =====================================================================================
# Windows: WinMM (ctypes)
# =====================================================================================

if sys.platform == "win32":
    _winmm = ctypes.WinDLL("winmm", use_last_error=True)
    _MAXPNAMELEN = 32
    _MMSYSERR_NOERROR = 0
    _CALLBACK_FUNCTION = 0x00030000
    _CALLBACK_NULL = 0
    _MIM_DATA = 0x3C3
    _MIM_LONGDATA = 0x3C4
    _MIM_LONGERROR = 0x3C6
    _MHDR_DONE = 0x00000001

    class _MIDIINCAPSW(ctypes.Structure):
        _fields_ = [("wMid", ctypes.c_ushort), ("wPid", ctypes.c_ushort),
                    ("vDriverVersion", ctypes.c_uint),
                    ("szPname", ctypes.c_wchar * _MAXPNAMELEN), ("dwSupport", ctypes.c_uint)]

    class _MIDIOUTCAPSW(ctypes.Structure):
        _fields_ = [("wMid", ctypes.c_ushort), ("wPid", ctypes.c_ushort),
                    ("vDriverVersion", ctypes.c_uint),
                    ("szPname", ctypes.c_wchar * _MAXPNAMELEN),
                    ("wTechnology", ctypes.c_ushort), ("wVoices", ctypes.c_ushort),
                    ("wNotes", ctypes.c_ushort), ("wChannelMask", ctypes.c_ushort),
                    ("dwSupport", ctypes.c_uint)]

    class _MIDIHDR(ctypes.Structure):
        _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", ctypes.c_uint),
                    ("dwBytesRecorded", ctypes.c_uint), ("dwUser", ctypes.c_void_p),
                    ("dwFlags", ctypes.c_uint), ("lpNext", ctypes.c_void_p),
                    ("reserved", ctypes.c_void_p)]

    _CALLBACK = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                   ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    _HMIDIIN = ctypes.c_void_p
    _HMIDIOUT = ctypes.c_void_p
    _LPMIDIHDR = ctypes.POINTER(_MIDIHDR)

    _winmm.midiInGetNumDevs.restype = ctypes.c_uint
    _winmm.midiOutGetNumDevs.restype = ctypes.c_uint
    _winmm.midiInGetDevCapsW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MIDIINCAPSW), ctypes.c_uint]
    _winmm.midiOutGetDevCapsW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MIDIOUTCAPSW), ctypes.c_uint]
    _winmm.midiInOpen.argtypes = [ctypes.POINTER(_HMIDIIN), ctypes.c_uint, _CALLBACK, ctypes.c_void_p, ctypes.c_uint]
    _winmm.midiOutOpen.argtypes = [ctypes.POINTER(_HMIDIOUT), ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    _winmm.midiInPrepareHeader.argtypes = [_HMIDIIN, _LPMIDIHDR, ctypes.c_uint]
    _winmm.midiInUnprepareHeader.argtypes = [_HMIDIIN, _LPMIDIHDR, ctypes.c_uint]
    _winmm.midiInAddBuffer.argtypes = [_HMIDIIN, _LPMIDIHDR, ctypes.c_uint]
    _winmm.midiInStart.argtypes = [_HMIDIIN]
    _winmm.midiInStop.argtypes = [_HMIDIIN]
    _winmm.midiInReset.argtypes = [_HMIDIIN]
    _winmm.midiInClose.argtypes = [_HMIDIIN]
    _winmm.midiOutPrepareHeader.argtypes = [_HMIDIOUT, _LPMIDIHDR, ctypes.c_uint]
    _winmm.midiOutUnprepareHeader.argtypes = [_HMIDIOUT, _LPMIDIHDR, ctypes.c_uint]
    _winmm.midiOutLongMsg.argtypes = [_HMIDIOUT, _LPMIDIHDR, ctypes.c_uint]
    _winmm.midiOutShortMsg.argtypes = [_HMIDIOUT, ctypes.c_uint]
    _winmm.midiOutReset.argtypes = [_HMIDIOUT]
    _winmm.midiOutClose.argtypes = [_HMIDIOUT]

    def _winmm_inputs() -> list[str]:
        out = []
        for i in range(_winmm.midiInGetNumDevs()):
            caps = _MIDIINCAPSW()
            if _winmm.midiInGetDevCapsW(ctypes.c_void_p(i), ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                out.append(caps.szPname)
        return out

    def _winmm_outputs() -> list[str]:
        out = []
        for i in range(_winmm.midiOutGetNumDevs()):
            caps = _MIDIOUTCAPSW()
            if _winmm.midiOutGetDevCapsW(ctypes.c_void_p(i), ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                out.append(caps.szPname)
        return out

    class _WinMMInput:
        """Receives MIDI messages (short + SysEx) via WinMM."""

        def __init__(self, name: str):
            names = _winmm_inputs()
            if name not in names:
                raise TransportError("MIDI IN port not found: %r" % name)
            self.device_index = names.index(name)
            self.messages: list[tuple[float, str, bytes]] = []
            self._lock = threading.Lock()
            self._bufs = []
            self._cb = _CALLBACK(self._callback)
            self._h = _HMIDIIN()
            rc = _winmm.midiInOpen(ctypes.byref(self._h), self.device_index, self._cb, None, _CALLBACK_FUNCTION)
            if rc != _MMSYSERR_NOERROR:
                raise TransportError("midiInOpen(%r) failed: rc=%d" % (name, rc))
            for _ in range(8):
                self._add_buffer()
            rc = _winmm.midiInStart(self._h)
            if rc != _MMSYSERR_NOERROR:
                self._close_handle()
                raise TransportError("midiInStart failed: rc=%d" % rc)

        def _add_buffer(self):
            size = 8192
            raw = ctypes.create_string_buffer(size)
            hdr = _MIDIHDR()
            hdr.lpData = ctypes.cast(raw, ctypes.c_void_p)
            hdr.dwBufferLength = size
            hdr.dwFlags = 0
            rc = _winmm.midiInPrepareHeader(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if rc != 0:
                raise TransportError("midiInPrepareHeader failed: rc=%d" % rc)
            rc = _winmm.midiInAddBuffer(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if rc != 0:
                raise TransportError("midiInAddBuffer failed: rc=%d" % rc)
            self._bufs.append((hdr, raw))

        def _callback(self, hmidiin, msg, instance, param1, param2):
            try:
                if msg == _MIM_DATA:
                    v = int(param1)
                    data = bytes((v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF))
                    with self._lock:
                        self.messages.append((time.time(), "short", data))
                elif msg == _MIM_LONGDATA:
                    hdr = _MIDIHDR.from_address(int(param1))
                    data = ctypes.string_at(hdr.lpData, hdr.dwBytesRecorded)
                    kind = "sysex" if data[:1] == b"\xf0" else "other"
                    with self._lock:
                        self.messages.append((time.time(), kind, bytes(data)))
                    _winmm.midiInAddBuffer(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            except Exception:
                pass

        def drain(self):
            with self._lock:
                out = list(self.messages)
                self.messages.clear()
            return out

        def _close_handle(self):
            try:
                _winmm.midiInStop(self._h)
            except Exception:
                pass
            try:
                _winmm.midiInReset(self._h)
            except Exception:
                pass
            for hdr, raw in self._bufs:
                try:
                    _winmm.midiInUnprepareHeader(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
                except Exception:
                    pass
            self._bufs.clear()
            try:
                _winmm.midiInClose(self._h)
            except Exception:
                pass

        def close(self):
            self._close_handle()

    class _WinMMOutput:
        def __init__(self, name: str):
            names = _winmm_outputs()
            if name not in names:
                raise TransportError("MIDI OUT port not found: %r" % name)
            self.device_index = names.index(name)
            self._h = _HMIDIOUT()
            rc = _winmm.midiOutOpen(ctypes.byref(self._h), self.device_index, None, None, _CALLBACK_NULL)
            if rc != _MMSYSERR_NOERROR:
                raise TransportError("midiOutOpen(%r) failed: rc=%d" % (name, rc))

        def send_sysex(self, data: bytes, timeout: float = 2.0):
            buf = ctypes.create_string_buffer(bytes(data), len(data))
            hdr = _MIDIHDR()
            hdr.lpData = ctypes.cast(buf, ctypes.c_void_p)
            hdr.dwBufferLength = len(data)
            hdr.dwFlags = 0
            rc = _winmm.midiOutPrepareHeader(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if rc != 0:
                raise TransportError("midiOutPrepareHeader failed: rc=%d" % rc)
            rc = _winmm.midiOutLongMsg(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if rc != 0:
                _winmm.midiOutUnprepareHeader(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))
                raise TransportError("midiOutLongMsg failed: rc=%d" % rc)
            t0 = time.time()
            while not (hdr.dwFlags & _MHDR_DONE) and time.time() - t0 < timeout:
                time.sleep(0.001)
            _winmm.midiOutUnprepareHeader(self._h, ctypes.byref(hdr), ctypes.sizeof(hdr))

        def close(self):
            try:
                _winmm.midiOutReset(self._h)
            except Exception:
                pass
            try:
                _winmm.midiOutClose(self._h)
            except Exception:
                pass

    class WinMMTransport:
        backend = "winmm"

        def __init__(self, in_name: str, out_name: str):
            self.in_name, self.out_name = in_name, out_name
            self._in = None
            self._out = None
            try:
                self._in = _WinMMInput(in_name)
                self._out = _WinMMOutput(out_name)
            except Exception:
                self.close()
                raise

        def send(self, data: bytes):
            if data[:1] == b"\xf0" and data[-1:] == b"\xf7":
                self._out.send_sysex(data)
            else:
                raise TransportError("WinMMTransport.send expects a SysEx frame")

        def poll(self, timeout: float = 0.0) -> list[bytes]:
            end = time.time() + max(0.0, timeout)
            out = []
            while True:
                for (_, _, data) in self._in.drain():
                    out.append(data)
                if time.time() >= end:
                    break
                time.sleep(0.01)
            return out

        def close(self):
            if self._in is not None:
                self._in.close()
                self._in = None
            if self._out is not None:
                self._out.close()
                self._out = None
else:
    WinMMTransport = None  # type: ignore


# =====================================================================================
# mido (Linux ALSA / macOS CoreMIDI / optional on Windows)
# =====================================================================================

class MidoTransport:
    backend = "mido"

    def __init__(self, in_name: str, out_name: str):
        try:
            import mido  # noqa: WPS433
        except ImportError as exc:
            raise TransportError("On Linux/macOS install the dependencies: pip install mido python-rtmidi") from exc
        self._mido = mido
        self.in_name, self.out_name = in_name, out_name
        try:
            self._in = mido.open_input(in_name)
            self._out = mido.open_output(out_name)
        except Exception as exc:
            try:
                self._in.close()
            except Exception:
                pass
            raise TransportError("Failed to open mido MIDI ports (%r / %r): %s" % (in_name, out_name, exc)) from exc

    def send(self, data: bytes):
        if data[:1] == b"\xf0" and data[-1:] == b"\xf7":
            self._out.send(self._mido.Message("sysex", data=list(data[1:-1])))
        else:
            self._out.send(self._mido.Message.from_bytes(list(data)))

    def poll(self, timeout: float = 0.0) -> list[bytes]:
        end = time.time() + max(0.0, timeout)
        out = []
        while True:
            for msg in self._in.iter_pending():
                if msg.type == "sysex":
                    out.append(bytes([0xF0]) + bytes(msg.data) + bytes([0xF7]))
                else:
                    try:
                        out.append(bytes(msg.bytes()))
                    except Exception:
                        pass
            if time.time() >= end:
                break
            time.sleep(0.01)
        return out

    def close(self):
        for port in (getattr(self, "_in", None), getattr(self, "_out", None)):
            if port is not None:
                try:
                    port.close()
                except Exception:
                    pass
        self._in = None
        self._out = None


# =====================================================================================
# Shared functions
# =====================================================================================

BACKEND_CHOICES = ("auto", "alsa", "aseq", "rawmidi", "winmm", "mido")


def _auto_chain() -> list[str]:
    if sys.platform == "win32":
        return ["winmm", "mido"]
    if sys.platform.startswith("linux"):
        return ["aseq", "rawmidi", "mido"]
    return ["mido"]


def _list_ports_backend(backend: str) -> tuple[list[str], list[str]]:
    if backend in ("aseq", "rawmidi"):
        if not sys.platform.startswith("linux"):
            raise TransportError("%s backend is available on Linux only" % backend)
        from . import alsa  # noqa: WPS433
        try:
            if backend == "aseq":
                return alsa.list_seq_ports()
            return alsa.list_rawmidi_ports()
        except alsa.AlsaError as exc:
            raise TransportError(str(exc)) from exc
    if backend == "winmm":
        if sys.platform != "win32":
            raise TransportError("WinMM is available on Windows only")
        return _winmm_inputs(), _winmm_outputs()
    if backend == "mido":
        try:
            import mido  # noqa: WPS433
        except ImportError as exc:
            raise TransportError("mido is not installed: pip install mido python-rtmidi") from exc
        try:
            return list(mido.get_input_names()), list(mido.get_output_names())
        except Exception as exc:
            raise TransportError("mido backend failed: %s" % exc) from exc
    raise TransportError("unknown backend: %r" % backend)


def list_ports(backend: str = "auto") -> tuple[list[str], list[str]]:
    """Return (inputs, outputs) — MIDI port names for the current platform."""
    if backend == "auto":
        errors = []
        for name in _auto_chain():
            try:
                ins, outs = _list_ports_backend(name)
            except TransportError as exc:
                errors.append("%s: %s" % (name, exc))
                continue
            if ins or outs:
                return ins, outs
        if errors:
            raise TransportError("no MIDI ports found (%s)" % "; ".join(errors))
        return [], []
    if backend == "alsa":
        if not sys.platform.startswith("linux"):
            raise TransportError("the ALSA backend is available on Linux only")
        errors = []
        for name in ("aseq", "rawmidi"):
            try:
                ins, outs = _list_ports_backend(name)
            except TransportError as exc:
                errors.append("%s: %s" % (name, exc))
                continue
            if ins or outs:
                return ins, outs
        raise TransportError("no ALSA MIDI ports found (%s)" % "; ".join(errors))
    return _list_ports_backend(backend)


def suggest_nanopad_ports(inputs: list[str], outputs: list[str]) -> tuple[str | None, str | None]:
    """Pick a nanoPAD port pair: IN = ...PAD, OUT = ...CTRL."""
    ins = [n for n in inputs if "nanopad" in n.lower()]
    outs = [n for n in outputs if "nanopad" in n.lower()]
    in_pref = next((n for n in ins if "pad" in n.lower()), ins[0] if ins else None)
    out_pref = next((n for n in outs if "ctrl" in n.lower()), None)
    if out_pref is None:
        out_pref = next((n for n in outs if n != in_pref), outs[0] if outs else None)
    return in_pref, out_pref


def _open_backend_transport(backend: str, in_name: str, out_name: str):
    if backend in ("aseq", "rawmidi"):
        if not sys.platform.startswith("linux"):
            raise TransportError("%s backend is available on Linux only" % backend)
        from . import alsa  # noqa: WPS433
        try:
            if backend == "aseq":
                return alsa.AlsaSeqTransport(in_name, out_name)
            return alsa.RawMidiTransport(in_name, out_name)
        except alsa.AlsaError as exc:
            raise TransportError(str(exc)) from exc
    if backend == "winmm":
        if sys.platform != "win32" or WinMMTransport is None:
            raise TransportError("WinMM is available on Windows only")
        return WinMMTransport(in_name, out_name)
    if backend == "mido":
        return MidoTransport(in_name, out_name)
    raise TransportError("unknown backend: %r" % backend)


def open_transport(in_name: str | None = None, out_name: str | None = None,
                   backend: str = "auto", ports: tuple[list[str], list[str]] | None = None):
    """Open the transport; auto prefers native ALSA on Linux and WinMM on Windows."""
    if backend == "auto":
        chain = _auto_chain()
    elif backend == "alsa":
        if not sys.platform.startswith("linux"):
            raise TransportError("the ALSA backend is available on Linux only")
        chain = ["aseq", "rawmidi"]
    else:
        chain = [backend]
    errors = []
    for name in chain:
        try:
            use_in, use_out = in_name, out_name
            if not use_in or not use_out:
                ins, outs = ports if ports is not None else _list_ports_backend(name)
                sug_in, sug_out = suggest_nanopad_ports(ins, outs)
                use_in = use_in or sug_in
                use_out = use_out or sug_out
            if not use_in or not use_out:
                errors.append("%s: no nanoPAD ports" % name)
                continue
            return _open_backend_transport(name, use_in, use_out)
        except TransportError as exc:
            errors.append("%s: %s" % (name, exc))
    raise TransportError("Could not open nanoPAD MIDI transport (%s)" % "; ".join(errors))
