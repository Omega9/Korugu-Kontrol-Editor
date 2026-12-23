"""korugu — library and CLI for Korg nanoPAD (original, X07840)."""
from .protocol import (
    Scene, Global, XYPad, TriggerPad, Message, parse_sysex,
    pack78, unpack78, note_name, NO_VALUE,
    identity_request, search_device_request, scene_dump_request, global_dump_request,
    scene_change_request, scene_write_request, scene_dump_message, global_dump_message,
    SCENE_SIZE, GLOBAL_SIZE, NUM_PADS, SCENE_COUNT,
)
from .device import NanoPadSession, DeviceInfo, DeviceError, NoResponseError, DeviceRejectedError
from .containers import (load_editor_file, load_global_file, save_global_file,
                         load_scene_file, save_scene_file, load_scene_set_file,
                         save_scene_set_file, ContainerError)
from . import ops

__version__ = "0.1.0"

__all__ = [
    "Scene", "Global", "XYPad", "TriggerPad", "Message", "parse_sysex", "pack78", "unpack78",
    "note_name", "NO_VALUE", "identity_request", "search_device_request", "scene_dump_request",
    "global_dump_request", "scene_change_request", "scene_write_request", "scene_dump_message",
    "global_dump_message", "SCENE_SIZE", "GLOBAL_SIZE", "NUM_PADS", "SCENE_COUNT",
    "NanoPadSession", "DeviceInfo", "DeviceError", "NoResponseError", "DeviceRejectedError",
    "load_editor_file", "load_global_file", "save_global_file", "load_scene_file",
    "save_scene_file", "load_scene_set_file", "save_scene_set_file", "ContainerError", "ops",
]
