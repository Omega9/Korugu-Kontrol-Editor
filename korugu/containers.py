"""KORG Kontrol Editor file containers for nanoPAD (X07840).

Format (verified against reference files in Products\\nanoPAD):
    Global       7840GlbD + 32-byte header + 64 bytes  = 96 bytes
    Scene Data   7840ScnD + 32-byte header + 240 bytes = 272 bytes
    Scene Set    7840ScnS + 32-byte header + 4 x (7840ScnD + 240) = 1120 bytes

Header (little-endian):
    0x00 char[8] magic (4 ID chars + 4 type chars)
    0x08 uint16  header size = 32
    0x0A uint16  declared nested data size (scene: 240; set: 4*(32+240)=1088; global: 64)
    0x0C uint32  0
    0x10 uint16  0
    0x12 uint16  0xFFFF
    0x14 uint32  object count (1 for scene/global, 4 for set)
    0x18 uint32  payload size of one object (240/64)
    0x1C uint32  0xFFFFFFFF
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Union

from .protocol import (Global, Scene, SCENE_SIZE, GLOBAL_SIZE, SCENE_COUNT,
                       NUM_PADS)

MAGIC_GLOBAL = b"7840GlbD"
MAGIC_SCENE = b"7840ScnD"
MAGIC_SCENE_SET = b"7840ScnS"
HEADER_SIZE = 32


class ContainerError(ValueError):
    """The file is not a Kontrol Editor container for nanoPAD."""


def _make_header(magic: bytes, total_payload: int, count: int, item_size: int) -> bytes:
    return (magic
            + struct.pack("<H", HEADER_SIZE)
            + struct.pack("<H", total_payload & 0xFFFF)
            + struct.pack("<I", 0)
            + struct.pack("<H", 0)
            + struct.pack("<H", 0xFFFF)
            + struct.pack("<I", count)
            + struct.pack("<I", item_size)
            + struct.pack("<I", 0xFFFFFFFF))


def _read_header(blob: bytes):
    if len(blob) < HEADER_SIZE:
        raise ContainerError("file is too short: %d bytes" % len(blob))
    magic = bytes(blob[0:8])
    (hdr_size,) = struct.unpack_from("<H", blob, 0x08)
    (payload_size,) = struct.unpack_from("<H", blob, 0x0A)
    (count,) = struct.unpack_from("<I", blob, 0x14)
    (item_size,) = struct.unpack_from("<I", blob, 0x18)
    if hdr_size != HEADER_SIZE:
        raise ContainerError("unexpected header size: %d" % hdr_size)
    return magic, payload_size, count, item_size


def _check_magic(magic: bytes, expected: bytes):
    if magic != expected:
        raise ContainerError("unexpected signature %r (expected %r)" % (magic, expected))


def _parse_scene_block(blob: bytes, offset: int, item_size: int = SCENE_SIZE) -> tuple[Scene, int]:
    magic, payload_size, count, isize = _read_header(blob[offset:offset + HEADER_SIZE])
    _check_magic(magic, MAGIC_SCENE)
    if isize != SCENE_SIZE:
        raise ContainerError("unexpected scene size: %d" % isize)
    start = offset + HEADER_SIZE
    end = start + item_size
    if end > len(blob):
        raise ContainerError("file is truncated (scene does not fit)")
    return Scene.from_bytes(blob[start:end]), end


def load_global_file(path: Union[str, Path]) -> Global:
    blob = Path(path).read_bytes()
    magic, payload_size, count, item_size = _read_header(blob)
    _check_magic(magic, MAGIC_GLOBAL)
    if len(blob) != HEADER_SIZE + GLOBAL_SIZE:
        raise ContainerError("unexpected global file size: %d" % len(blob))
    return Global.from_bytes(blob[HEADER_SIZE:HEADER_SIZE + GLOBAL_SIZE])


def save_global_file(path: Union[str, Path], g: Global) -> None:
    data = g.to_bytes()
    header = _make_header(MAGIC_GLOBAL, GLOBAL_SIZE, 1, GLOBAL_SIZE)
    Path(path).write_bytes(header + data)


def load_scene_file(path: Union[str, Path]) -> Scene:
    blob = Path(path).read_bytes()
    scene, end = _parse_scene_block(blob, 0)
    if end != len(blob):
        raise ContainerError("trailing data after scene: %d bytes" % (len(blob) - end))
    return scene


def save_scene_file(path: Union[str, Path], scene: Scene) -> None:
    data = scene.to_bytes()
    header = _make_header(MAGIC_SCENE, SCENE_SIZE, 1, SCENE_SIZE)
    Path(path).write_bytes(header + data)


def load_scene_set_file(path: Union[str, Path]) -> list[Scene]:
    blob = Path(path).read_bytes()
    magic, payload_size, count, item_size = _read_header(blob)
    _check_magic(magic, MAGIC_SCENE_SET)
    if item_size != SCENE_SIZE:
        raise ContainerError("unexpected scene size in set: %d" % item_size)
    if count != SCENE_COUNT:
        raise ContainerError("unexpected scene count: %d" % count)
    scenes = []
    pos = HEADER_SIZE
    for _ in range(count):
        scene, pos = _parse_scene_block(blob, pos)
        scenes.append(scene)
    if pos != len(blob):
        raise ContainerError("trailing data after set: %d bytes" % (len(blob) - pos))
    return scenes


def save_scene_set_file(path: Union[str, Path], scenes: list[Scene]) -> None:
    if len(scenes) != SCENE_COUNT:
        raise ValueError("exactly %d scenes required" % SCENE_COUNT)
    body = bytearray()
    for sc in scenes:
        data = sc.to_bytes()
        body += _make_header(MAGIC_SCENE, SCENE_SIZE, 1, SCENE_SIZE)
        body += data
    total_payload = len(body)  # 4 * (32 + 240) = 1088
    header = _make_header(MAGIC_SCENE_SET, total_payload, SCENE_COUNT, SCENE_SIZE)
    Path(path).write_bytes(header + bytes(body))


def load_editor_file(path: Union[str, Path]):
    """Universal loader for .nanopad_set / .nanopad_glob / .nanopad_data.

    Returns ("global", Global) | ("scenes", [Scene,...]) | ("scene", Scene).
    """
    blob = Path(path).read_bytes()
    magic, _, _, _ = _read_header(blob)
    if magic == MAGIC_GLOBAL:
        return "global", load_global_file(path)
    if magic == MAGIC_SCENE_SET:
        return "scenes", load_scene_set_file(path)
    if magic == MAGIC_SCENE:
        return "scene", load_scene_file(path)
    raise ContainerError("unknown signature %r" % magic)
