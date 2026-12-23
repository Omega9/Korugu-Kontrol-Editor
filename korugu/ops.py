"""nanoPAD data operations: templates, transposition, JSON backup/restore, diff."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Union

from .protocol import (Scene, Global, XYPad, TriggerPad, NO_VALUE, NUM_PADS,
                       SCENE_COUNT, ASSIGN_NOTE, ASSIGN_CC, ASSIGN_NONE)

BACKUP_FORMAT = "nanopad-backup"
BACKUP_VERSION = 1

# Reference scenes from "nanoPAD Scene Set.nanopad_set" (KORG Kontrol Editor).
DEFAULT_SCENE_NAMES = ["Drum Kit", "Chromatic 1", "Chromatic 2", "Chromatic 3"]
DEFAULT_SCENE_NOTES = [
    [39, 48, 45, 43, 51, 49, 36, 38, 40, 42, 44, 46],  # GM drum kit
    list(range(60, 72)),
    list(range(72, 84)),
    list(range(84, 96)),
]


def default_xy() -> XYPad:
    return XYPad(midi_channel=16, x_assign=2, x_cc=0, x_polarity=0, y_assign=1, y_cc=1,
                 y_polarity=0, touch_assign=0, touch_cc=16, touch_off=0, touch_on=127,
                 touch_attack=0, touch_release=0)


def make_pad(note: int) -> TriggerPad:
    return TriggerPad(midi_channel=16, assign_type=ASSIGN_NOTE,
                      numbers=[note] + [NO_VALUE] * 7, switch_type=0,
                      cc_off=0, cc_on=127, roll_flam=1)


def default_scenes() -> list[Scene]:
    scenes = []
    for name, notes in zip(DEFAULT_SCENE_NAMES, DEFAULT_SCENE_NOTES):
        scenes.append(Scene(name=name, xy=default_xy(), pads=[make_pad(n) for n in notes]))
    return scenes


def default_global() -> Global:
    return Global(midi_channel=0, velocity_curve=1, const_velocity=127)


def new_scene(name: str = "New Scene", start_note: int = 60) -> Scene:
    notes = [(start_note + i) if start_note + i <= 127 else NO_VALUE for i in range(NUM_PADS)]
    return Scene(name=name, xy=default_xy(), pads=[make_pad(n) for n in notes])


def copy_scene(scene: Scene) -> Scene:
    return Scene.from_dict(scene.to_dict())


def transpose_scene(scene: Scene, semitones: int) -> tuple[Scene, int]:
    """Transpose notes of all pads assigned to Note. Returns (new scene, notes changed)."""
    out = copy_scene(scene)
    changed = 0
    for pad in out.pads:
        if pad.assign_type != ASSIGN_NOTE:
            continue
        for i, n in enumerate(pad.numbers):
            if 0 <= n <= 127:
                new_n = n + semitones
                if 0 <= new_n <= 127:
                    pad.numbers[i] = new_n
                    changed += 1
    return out, changed


def chromatic_layout(scene: Scene, start_note: int) -> tuple[Scene, int]:
    """Lay out 12 pads chromatically from start_note (Assign = Note). Returns (scene, changed)."""
    out = copy_scene(scene)
    changed = 0
    for i, pad in enumerate(out.pads):
        n = start_note + i
        if n > 127:
            n = NO_VALUE
        if pad.assign_type != ASSIGN_NOTE or pad.numbers[0] != n:
            changed += 1
        pad.assign_type = ASSIGN_NOTE
        pad.numbers[0] = n
    return out, changed


def make_backup(scenes: list[Scene], g: Global) -> dict:
    if len(scenes) != SCENE_COUNT:
        raise ValueError("exactly %d scenes required" % SCENE_COUNT)
    return {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "device": "korg-nanopad",
        "global": g.to_dict(),
        "scenes": [s.to_dict() for s in scenes],
    }


def save_backup(path: Union[str, Path], scenes: list[Scene], g: Global) -> None:
    Path(path).write_text(json.dumps(make_backup(scenes, g), ensure_ascii=False, indent=2), encoding="utf-8")


def load_backup(path: Union[str, Path]) -> tuple[list[Scene], Global]:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if obj.get("format") != BACKUP_FORMAT:
        raise ValueError("not a nanoPAD backup format: %r" % obj.get("format"))
    if int(obj.get("version", 0)) != BACKUP_VERSION:
        raise ValueError("unsupported backup version: %r" % obj.get("version"))
    scenes = [Scene.from_dict(d) for d in obj.get("scenes", [])]
    if len(scenes) != SCENE_COUNT:
        raise ValueError("backup contains %d scenes, expected %d" % (len(scenes), SCENE_COUNT))
    g = Global.from_dict(obj.get("global", {}))
    return scenes, g


def diff_models(scenes_a: list[Scene], global_a: Global,
                scenes_b: list[Scene], global_b: Global) -> list[str]:
    """Compare two states (4 scenes + global); return a list of text differences."""
    diffs: list[str] = []

    for k in ("midi_channel", "velocity_curve", "const_velocity"):
        if getattr(global_a, k) != getattr(global_b, k):
            diffs.append("global.%s: %r -> %r" % (k, getattr(global_a, k), getattr(global_b, k)))
    if bytes(global_a.opaque) != bytes(global_b.opaque):
        diffs.append("global.opaque: differs")

    for si in range(min(len(scenes_a), len(scenes_b))):
        sa, sb = scenes_a[si], scenes_b[si]
        tag = "scene[%d]" % si
        if sa.name != sb.name:
            diffs.append("%s.name: %r -> %r" % (tag, sa.name, sb.name))
        for k in sa.xy.to_dict():
            va, vb = getattr(sa.xy, k), getattr(sb.xy, k)
            if va != vb:
                diffs.append("%s.xy.%s: %r -> %r" % (tag, k, va, vb))
        for pi in range(min(len(sa.pads), len(sb.pads))):
            pa, pb = sa.pads[pi], sb.pads[pi]
            pt = "%s.pad[%d]" % (tag, pi + 1)
            for k in ("midi_channel", "assign_type", "switch_type", "cc_off", "cc_on", "roll_flam"):
                va, vb = getattr(pa, k), getattr(pb, k)
                if va != vb:
                    diffs.append("%s.%s: %r -> %r" % (pt, k, va, vb))
            for ni, (na, nb) in enumerate(zip(pa.numbers, pb.numbers)):
                if na != nb:
                    diffs.append("%s.numbers[%d]: %r -> %r" % (pt, ni + 1, na, nb))
        if bytes(sa.tail) != bytes(sb.tail):
            diffs.append("%s.tail: differs" % tag)
    if len(scenes_a) != len(scenes_b):
        diffs.append("scene count: %d -> %d" % (len(scenes_a), len(scenes_b)))
    return diffs
