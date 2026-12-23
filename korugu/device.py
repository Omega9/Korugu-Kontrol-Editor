"""High-level session for Korg nanoPAD (original, X07840)."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional

from . import protocol as p
from .protocol import Message, Scene, Global, parse_sysex


class DeviceError(RuntimeError):
    """Base error for device communication."""


class NoResponseError(DeviceError):
    """The device did not respond to a request (timeout)."""


class DeviceRejectedError(DeviceError):
    """The device replied with NAK / Write Error."""


@dataclass
class DeviceInfo:
    channel: int = 0
    version: bytes = b""
    identity: Optional[Message] = None
    search: Optional[Message] = None

    @property
    def version_hex(self) -> str:
        return bytes(self.version).hex(" ") if self.version else ""


class NanoPadSession:
    """High-level operations over an open nanoPAD transport."""

    def __init__(self, transport, channel: int = 0):
        self.t = transport
        self.channel = channel & 0x0F
        self.info: Optional[DeviceInfo] = None

    # -- low level --------------------------------------------------------- #

    def close(self):
        self.t.close()

    def _drain(self):
        self.t.poll(0.0)

    def _wait(self, kinds, timeout: float = 1.5) -> Optional[Message]:
        end = time.time() + timeout
        while True:
            for raw in self.t.poll(0.03):
                m = parse_sysex(raw)
                if m is not None and m.kind in kinds:
                    return m
            if time.time() >= end:
                return None

    def _expect(self, frame: bytes, kinds, timeout: float, what: str) -> Message:
        self._drain()
        self.t.send(frame)
        m = self._wait(kinds, timeout)
        if m is None:
            raise NoResponseError("no response from nanoPAD: %s" % what)
        if m.kind in ("nak", "write_error"):
            raise DeviceRejectedError("nanoPAD rejected the operation: %s (%s)" % (what, m.kind))
        return m

    # -- discovery --------------------------------------------------------- #

    def discover(self, timeout: float = 1.0) -> DeviceInfo:
        """Identity Request + Search Device Request; detect the device global channel."""
        self._drain()
        self.t.send(p.identity_request())
        ident = self._wait({"identity_reply"}, timeout)
        self._drain()
        self.t.send(p.search_device_request(1))
        search = self._wait({"search_reply"}, timeout)
        if ident is None and search is None:
            raise NoResponseError(
                "nanoPAD is not responding. Check the ports (PAD = input, CTRL = output), the cable, and "
                "that KORG Kontrol Editor is not holding the device.")
        if search is not None and search.ch is not None:
            self.channel = search.ch & 0x0F
        version = b""
        if search is not None:
            version = search.extra.get("version") or b""
        elif ident is not None:
            version = ident.extra.get("version") or b""
        self.info = DeviceInfo(channel=self.channel, version=version, identity=ident, search=search)
        return self.info

    # -- reading ----------------------------------------------------------- #

    def read_scene(self, timeout: float = 2.0) -> Scene:
        """Read the current scene from the device (without changing scenes)."""
        m = self._expect(p.scene_dump_request(self.channel), {"scene_dump", "nak"}, timeout,
                         "Current Scene Data Dump Request")
        if len(m.data) != p.SCENE_SIZE:
            raise DeviceError("unexpected scene size: %d" % len(m.data))
        return Scene.from_bytes(m.data)

    def read_global(self, timeout: float = 2.0) -> Global:
        m = self._expect(p.global_dump_request(self.channel), {"global_dump", "nak"}, timeout,
                         "Global Data Dump Request")
        if len(m.data) != p.GLOBAL_SIZE:
            raise DeviceError("unexpected global size: %d" % len(m.data))
        return Global.from_bytes(m.data)

    def read_scene_set(self, restore: Optional[int] = None, timeout: float = 2.0,
                       progress: Optional[Callable[[int, int], None]] = None) -> list[Scene]:
        """Read all 4 scenes (switching scenes before each dump).

        Note: this switches the device's current scene. restore is the scene number
        to return to after reading (None leaves the last read scene active).
        """
        scenes: list[Scene] = []
        for i in range(p.SCENE_COUNT):
            if progress:
                progress(i, p.SCENE_COUNT)
            self.change_scene(i)
            scenes.append(self.read_scene(timeout))
        if restore is not None:
            try:
                self.change_scene(restore)
            except DeviceError:
                pass
        return scenes

    # -- writing ----------------------------------------------------------- #

    def write_scene(self, scene) -> None:
        """Scene Data Dump -> current scene (RAM). Waits for ACK/NAK."""
        data = scene.to_bytes() if isinstance(scene, Scene) else bytes(scene)
        self._expect(p.scene_dump_message(self.channel, data), {"ack", "nak"}, 2.0,
                     "Current Scene Data Dump (write)")

    def write_global(self, g) -> None:
        """Global Data Dump -> internal memory. Waits for ACK/NAK."""
        data = g.to_bytes() if isinstance(g, Global) else bytes(g)
        self._expect(p.global_dump_message(self.channel, data), {"ack", "nak"}, 2.0,
                     "Global Data Dump (write)")

    def change_scene(self, scene: int) -> None:
        """Scene Change Request: load a scene memory->RAM (0..3). Waits for ACK/NAK."""
        if not 0 <= scene <= 3:
            raise ValueError("scene number must be 0..3")
        self._expect(p.scene_change_request(self.channel, scene), {"ack", "nak"}, 2.0,
                     "Scene Change Request %d" % scene)

    def write_scene_to_memory(self, scene: int) -> None:
        """Scene Write Request: save the current scene (RAM) to a memory slot (0..3)."""
        if not 0 <= scene <= 3:
            raise ValueError("scene number must be 0..3")
        m = self._wait_after_send(p.scene_write_request(self.channel, scene),
                                  {"write_complete", "write_error", "nak"}, 2.5,
                                  "Scene Write Request %d" % scene)
        if m.kind != "write_complete":
            raise DeviceRejectedError("nanoPAD did not confirm writing scene %d (%s)" % (scene, m.kind))

    def _wait_after_send(self, frame: bytes, kinds, timeout: float, what: str) -> Message:
        self._drain()
        self.t.send(frame)
        m = self._wait(kinds, timeout)
        if m is None:
            raise NoResponseError("no response from nanoPAD: %s" % what)
        return m

    def write_scene_to_slot(self, scene, slot: int) -> None:
        """Write a scene to memory slot slot: change_scene(slot) + dump + scene write."""
        if not 0 <= slot <= 3:
            raise ValueError("slot number must be 0..3")
        self.change_scene(slot)
        self.write_scene(scene)
        self.write_scene_to_memory(slot)

    def write_scene_set(self, scenes: list[Scene], restore: Optional[int] = None) -> None:
        """Write a set of 4 scenes to memory slots 0..3."""
        if len(scenes) != p.SCENE_COUNT:
            raise ValueError("exactly %d scenes required" % p.SCENE_COUNT)
        for i, sc in enumerate(scenes):
            self.write_scene_to_slot(sc, i)
        if restore is not None:
            self.change_scene(restore)

    # -- convenient composite operations ----------------------------------- #

    def poll_raw(self, duration: float = 0.5) -> list[bytes]:
        """Collect all incoming MIDI messages for duration seconds (for the monitor)."""
        end = time.time() + duration
        out = []
        while True:
            out.extend(self.t.poll(0.05))
            if time.time() >= end:
                break
        return out
