"""korugu — command line and library for Korg nanoPAD (original, X07840).

Usage:  python -m korugu <command> [options]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import protocol as p
from . import ops
from .containers import (load_editor_file, load_global_file, load_scene_file,
                         load_scene_set_file, save_global_file, save_scene_file,
                         save_scene_set_file, ContainerError)
from .device import NanoPadSession, DeviceError, NoResponseError, DeviceRejectedError
from .profiles import get_profile
from .transport import (TransportError, BACKEND_CHOICES, list_ports, open_transport,
                        suggest_nanopad_ports)

__version__ = "0.1.1"


def _print_err(msg: str) -> None:
    print(msg, file=sys.stderr)


def _open_session(args) -> NanoPadSession:
    t = open_transport(args.in_port, args.out_port, backend=args.backend)
    s = NanoPadSession(t)
    try:
        s.discover()
    except Exception:
        s.close()
        raise
    return s


def _print_scene(scene: p.Scene, title: str = "Scene") -> None:
    print("%s: %r" % (title, scene.name))
    xy = scene.xy
    print("  X-Y: MIDI ch=%s, X=%s %s, Y=%s %s, Pad-Touch=%s, CC#=%d, off=%d, on=%d, attack=%d, release=%d" % (
        "Global" if xy.midi_channel == 16 else xy.midi_channel + 1,
        {0: "No Assign", 1: "CC", 2: "Pitch Bend"}.get(xy.x_assign, xy.x_assign),
        xy.x_cc, {0: "No Assign", 1: "CC", 2: "Pitch Bend"}.get(xy.y_assign, xy.y_assign),
        xy.y_cc, {0: "No Assign", 1: "CC"}.get(xy.touch_assign, xy.touch_assign),
        xy.touch_cc, xy.touch_off, xy.touch_on, xy.touch_attack, xy.touch_release))
    for i, pad in enumerate(scene.pads, 1):
        nums = pad.numbers
        if pad.assign_type == p.ASSIGN_NOTE:
            a = ", ".join("%d(%s)" % (n, p.note_name(n)) for n in nums if n != p.NO_VALUE) or "—"
        elif pad.assign_type == p.ASSIGN_CC:
            a = ", ".join(str(n) for n in nums if n != p.NO_VALUE) or "—"
        else:
            a = "— (No Assign)"

        print("  Pad %2d: ch=%-6s type=%-10s numbers=%s switch=%s off=%d on=%d roll=%d" % (
            i, "Global" if pad.midi_channel == 16 else str(pad.midi_channel + 1),
            {0: "No Assign", 1: "CC", 2: "Note"}.get(pad.assign_type, pad.assign_type),
            a, "Toggle" if pad.switch_type else "Momentary", pad.cc_off, pad.cc_on, pad.roll_flam))


def _print_global(g: p.Global) -> None:
    print("Global: MIDI ch=%d, Velocity Curve=%d (%s), Const Velocity=%d" % (
        g.midi_channel + 1, g.velocity_curve,
        ["Curve 1", "Curve 2", "Curve 3", "Const"][g.velocity_curve & 3] if g.velocity_curve <= 3 else "?",
        g.const_velocity))
    print("  hex:", g.to_bytes().hex(" "))


def _save_scene_json(path: str, scene: p.Scene) -> None:
    import json
    obj = {"format": "nanopad-scene", "version": 1, "device": "korg-nanopad", "scene": scene.to_dict()}
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _save_global_json(path: str, g: p.Global) -> None:
    import json
    obj = {"format": "nanopad-global", "version": 1, "device": "korg-nanopad", "global": g.to_dict()}
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_scene_arg(path: str, index: int | None = None) -> p.Scene:
    import json
    if str(path).lower().endswith((".nanopad_set", ".nanopad_data", ".nanopad_glob")):
        kind, data = load_editor_file(path)
        if kind == "scenes":
            if index is None:
                raise ValueError("file contains 4 scenes — specify --scene-index 0..3")
            return data[index]
        if kind == "scene":
            return data
        raise ValueError("this is a global file, not a scene")
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if "scenes" in obj:
        scenes = [p.Scene.from_dict(d) for d in obj["scenes"]]
        idx = index if index is not None else 0
        return scenes[idx]
    if "scene" in obj:
        return p.Scene.from_dict(obj["scene"])
    return p.Scene.from_dict(obj)


def _load_global_arg(path: str) -> p.Global:
    import json
    if str(path).lower().endswith((".nanopad_glob",)):
        return load_global_file(path)
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if "global" in obj:
        return p.Global.from_dict(obj["global"])
    return p.Global.from_dict(obj)


# --------------------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------------------

def cmd_list(args) -> int:
    try:
        ins, outs = list_ports(args.backend)
    except TransportError as e:
        _print_err("Error: %s" % e)
        return 1
    print("MIDI IN:")
    for n in ins:
        print("  %s" % n)
    print("MIDI OUT:")
    for n in outs:
        print("  %s" % n)
    si, so = suggest_nanopad_ports(ins, outs)
    if si or so:
        print("\nnanoPAD: IN=%r OUT=%r" % (si, so))
    return 0


def cmd_info(args) -> int:
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        info = s.info
        print("Ports: IN=%r OUT=%r (%s)" % (s.t.in_name, s.t.out_name, getattr(s.t, "backend", "?")))
        print("Global channel: %d (MIDI channel %d)" % (s.channel, s.channel + 1))
        print("Version: %s" % info.version_hex)
        print("identity_reply: %s" % (info.identity.raw.hex(" ") if info.identity else "—"))
        print("search_reply:   %s" % (info.search.raw.hex(" ") if info.search else "—"))
        return 0
    finally:
        s.close()


def cmd_dump_scene(args) -> int:
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        sc = s.read_scene()
        _print_scene(sc, "Current scene")
        if args.json:
            _save_scene_json(args.json, sc)
            print("JSON saved:", args.json)
        if args.syx:
            Path(args.syx).write_bytes(p.scene_dump_message(s.channel, sc.to_bytes()))
            print("SYX saved:", args.syx)
        return 0
    except DeviceError as e:
        _print_err("Error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_dump_global(args) -> int:
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        g = s.read_global()
        _print_global(g)
        if args.json:
            _save_global_json(args.json, g)
            print("JSON saved:", args.json)
        return 0
    except DeviceError as e:
        _print_err("Error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_backup(args) -> int:
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        g = s.read_global()
        scenes = s.read_scene_set(restore=args.restore_scene)
        ops.save_backup(args.out, scenes, g)
        print("Backup saved: %s" % args.out)
        for i, sc in enumerate(scenes):
            print("  Scene %d: %r" % (i + 1, sc.name))
        _print_global(g)
        return 0
    except DeviceError as e:
        _print_err("Error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_restore(args) -> int:
    try:
        scenes, g = ops.load_backup(args.file)
    except Exception as e:
        _print_err("Error reading backup: %s" % e)
        return 1
    if not args.yes:
        print("Will write to nanoPAD: global + %d scenes from %s" % (len(scenes), args.file))
        for i, sc in enumerate(scenes):
            print("  slot %d: %r" % (i, sc.name))
        print("Re-run the command with --yes to allow writing.")
        return 2
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        s.write_global(g)
        s.write_scene_set(scenes, restore=args.restore_scene)
        print("Written: global and scenes 0..3.")
        return 0
    except DeviceError as e:
        _print_err("Write error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_write_scene(args) -> int:
    try:
        sc = _load_scene_arg(args.file, args.scene_index)
    except Exception as e:
        _print_err("Error reading scene: %s" % e)
        return 1
    slot = args.slot if args.slot is not None else args.scene_index
    if not args.yes:
        print("Will write scene %r" % sc.name)
        print("  mode: %s" % ("RAM (current scene)" if args.ram_only else "memory slot %s + switch to it" % (slot if slot is not None else 0)))
        print("Re-run the command with --yes to allow writing.")
        return 2
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        if args.ram_only:
            s.write_scene(sc)
            print("Scene sent to the current scene (RAM) — ACK.")
        else:
            s.write_scene_to_slot(sc, slot if slot is not None else 0)
            print("Scene written to slot %d." % (slot if slot is not None else 0))
        if args.verify:
            back = s.read_scene()
            print("Read-back check: %s" % ("matches" if back.to_bytes() == sc.to_bytes() else "DOES NOT match"))
        return 0
    except DeviceError as e:
        _print_err("Write error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_write_global(args) -> int:
    try:
        g = _load_global_arg(args.file)
    except Exception as e:
        _print_err("Error reading global: %s" % e)
        return 1
    if not args.yes:
        print("Will write global: ch=%d velcurve=%d constvel=%d" % (g.midi_channel + 1, g.velocity_curve, g.const_velocity))
        print("Re-run the command with --yes to allow writing.")
        return 2
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        s.write_global(g)
        print("Global written — ACK.")
        return 0
    except DeviceError as e:
        _print_err("Write error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_scene(args) -> int:
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        s.change_scene(args.number)
        sc = s.read_scene()
        print("Current scene: %d — %r" % (args.number, sc.name))
        return 0
    except DeviceError as e:
        _print_err("Error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_scene_write(args) -> int:
    try:
        s = _open_session(args)
    except (TransportError, DeviceError) as e:
        _print_err("Error: %s" % e)
        return 1
    try:
        s.write_scene_to_memory(args.number)
        print("Current scene saved to slot %d." % args.number)
        return 0
    except DeviceError as e:
        _print_err("Error: %s" % e)
        return 1
    finally:
        s.close()


def cmd_diff(args) -> int:
    try:
        sa, ga = ops.load_backup(args.a)
        sb, gb = ops.load_backup(args.b)
    except Exception as e:
        _print_err("Error reading: %s" % e)
        return 1
    diffs = ops.diff_models(sa, ga, sb, gb)
    if not diffs:
        print("No differences.")
        return 0
    for d in diffs:
        print(d)
    return 1


def cmd_inspect(args) -> int:
    try:
        kind, data = load_editor_file(args.file)
    except (ContainerError, OSError, ValueError) as e:
        _print_err("Error: %s" % e)
        return 1
    print("File: %s — type %s" % (args.file, kind))
    if kind == "global":
        _print_global(data)
    elif kind == "scenes":
        for i, sc in enumerate(data):
            _print_scene(sc, "Scene %d" % i)
    else:
        _print_scene(data)
    return 0


def cmd_monitor(args) -> int:
    try:
        t = open_transport(args.in_port, args.out_port, backend=args.backend)
    except TransportError as e:
        _print_err("Error: %s" % e)
        return 1
    print("Listening on %r ... (Ctrl+C to exit)" % getattr(t, "in_name", "?"))
    start = time.time()
    try:
        while True:
            for raw in t.poll(0.05):
                m = p.parse_sysex(raw)
                kind = m.kind if m is not None else ("short" if raw[:1] and raw[0] < 0xF0 else "raw")
                print("%8.3f  %-14s  %s" % (time.time() - start, kind, raw.hex(" ")))
            if args.duration and time.time() - start >= args.duration:
                break
    except KeyboardInterrupt:
        pass
    finally:
        t.close()
    return 0


# --------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--in-port", default=None, help="input port (default: nanoPAD PAD)")
    common.add_argument("--out-port", default=None, help="output port (default: nanoPAD CTRL)")
    common.add_argument("--backend", choices=list(BACKEND_CHOICES), default="auto",
                        help="transport backend (default: auto)")

    ap = argparse.ArgumentParser(prog="korugu-ctl", description="Korg nanoPAD (original) control tool")
    ap.add_argument("--version", action="version", version="korugu " + __version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("list", help="list MIDI ports")
    s.add_argument("--backend", choices=list(BACKEND_CHOICES), default="auto",
                   help="transport backend (default: auto)")

    sub.add_parser("info", parents=[common], help="identity + search device")
    s = sub.add_parser("dump-scene", parents=[common], help="read the current scene")
    s.add_argument("--json", help="save JSON")
    s.add_argument("--syx", help="save the .syx dump")
    s = sub.add_parser("dump-global", parents=[common], help="read the global settings")
    s.add_argument("--json", help="save JSON")
    s = sub.add_parser("backup", parents=[common], help="read global and all 4 scenes → JSON")
    s.add_argument("-o", "--out", required=True)
    s.add_argument("--restore-scene", type=int, default=0, choices=[0, 1, 2, 3],
                   help="which device scene to return to after reading (default 0)")
    s = sub.add_parser("restore", parents=[common], help="write a backup JSON (global + 4 scenes) to the device")
    s.add_argument("file")
    s.add_argument("--yes", action="store_true")
    s.add_argument("--restore-scene", type=int, default=0, choices=[0, 1, 2, 3])
    s = sub.add_parser("write-scene", parents=[common], help="write a scene from JSON/.nanopad_* to the device")
    s.add_argument("file")
    s.add_argument("--scene-index", type=int, default=None, help="scene number in the backup JSON (0..3)")
    s.add_argument("--slot", type=int, default=None, choices=[0, 1, 2, 3], help="memory slot (default = --scene-index or 0)")
    s.add_argument("--ram-only", action="store_true", help="current RAM scene only, do not save to memory")
    s.add_argument("--verify", action="store_true", help="read the scene back and compare")
    s.add_argument("--yes", action="store_true")
    s = sub.add_parser("write-global", parents=[common], help="write global from JSON/.nanopad_glob")
    s.add_argument("file")
    s.add_argument("--yes", action="store_true")
    s = sub.add_parser("scene", parents=[common], help="switch scene (0..3)")
    s.add_argument("number", type=int, choices=[0, 1, 2, 3])
    s = sub.add_parser("scene-write", parents=[common], help="save the current RAM scene to a memory slot")
    s.add_argument("number", type=int, choices=[0, 1, 2, 3])
    s = sub.add_parser("diff", help="compare two backup JSON files")
    s.add_argument("a")
    s.add_argument("b")
    s = sub.add_parser("inspect", help="show the contents of a Kontrol Editor file (.nanopad_set/.nanopad_glob/.nanopad_data)")
    s.add_argument("file")
    s = sub.add_parser("monitor", parents=[common], help="print incoming MIDI messages")
    s.add_argument("--duration", type=float, default=0.0, help="how many seconds to listen (0 = indefinitely)")
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    fn = {
        "list": cmd_list, "info": cmd_info, "dump-scene": cmd_dump_scene,
        "dump-global": cmd_dump_global, "backup": cmd_backup, "restore": cmd_restore,
        "write-scene": cmd_write_scene, "write-global": cmd_write_global,
        "scene": cmd_scene, "scene-write": cmd_scene_write, "diff": cmd_diff,
        "inspect": cmd_inspect, "monitor": cmd_monitor,
    }[args.cmd]
    try:
        return fn(args)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
