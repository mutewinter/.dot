#!/usr/bin/env python3
"""Mutes every sound output overnight and unmutes them in the morning.

Runs every half hour. From NIGHT_START to NIGHT_END each run mutes every output,
not just the current one, so sound that moves to another speaker stays silent.
Outside those hours it unmutes only what it muted itself.

  mute.py            act on the time of day
  mute.py mute       mute as if it were night
  mute.py restore    unmute as if it were morning
"""

import ctypes
import json
import os
import sys
import time

NIGHT_START = 20
NIGHT_END = 8
STATE = os.path.expanduser("~/.local/state/night-mute.json")

SYSTEM_OBJECT = 1

audio = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
cf.CFRelease.argtypes = [ctypes.c_void_p]


class Address(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in ("selector", "scope", "element")]


def address(selector, scope="glob"):
    return ctypes.byref(Address(*(int.from_bytes(code.encode(), "big") for code in (selector, scope)), 0))


def check(status, action):
    if status:
        raise OSError(f"{action}: CoreAudio error {status}")


def output_devices():
    size = ctypes.c_uint32()
    check(audio.AudioObjectGetPropertyDataSize(SYSTEM_OBJECT, address("dev#"), 0, None, ctypes.byref(size)), "list devices")
    devices = (ctypes.c_uint32 * (size.value // 4))()
    check(audio.AudioObjectGetPropertyData(SYSTEM_OBJECT, address("dev#"), 0, None, ctypes.byref(size), devices), "list devices")
    for device in devices[: size.value // 4]:
        streams = ctypes.c_uint32()
        audio.AudioObjectGetPropertyDataSize(device, address("stm#", "outp"), 0, None, ctypes.byref(streams))
        if streams.value:
            yield device


def text(device, selector):
    ref, size = ctypes.c_void_p(), ctypes.c_uint32(8)
    check(audio.AudioObjectGetPropertyData(device, address(selector), 0, None, ctypes.byref(size), ctypes.byref(ref)), "read name")
    buffer = ctypes.create_string_buffer(1024)
    cf.CFStringGetCString(ref, buffer, len(buffer), 0x08000100)
    cf.CFRelease(ref)
    return buffer.value.decode()


def is_muted(device):
    value, size = ctypes.c_uint32(), ctypes.c_uint32(4)
    check(audio.AudioObjectGetPropertyData(device, address("mute", "outp"), 0, None, ctypes.byref(size), ctypes.byref(value)), "read mute")
    return bool(value.value)


def set_muted(device, muted):
    value = ctypes.c_uint32(muted)
    check(audio.AudioObjectSetPropertyData(device, address("mute", "outp"), 0, None, 4, ctypes.byref(value)), "set mute")


def load():
    try:
        with open(STATE) as file:
            return set(json.load(file))
    except FileNotFoundError:
        return set()


def save(uids):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as file:
        json.dump(sorted(uids), file)


def main():
    hour = time.localtime().tm_hour
    action = sys.argv[1] if len(sys.argv) > 1 else "mute" if hour >= NIGHT_START or hour < NIGHT_END else "restore"
    if action not in ("mute", "restore"):
        sys.exit(__doc__)

    muted_here = load()
    failed = False
    for device in output_devices():
        name = f"device {device}"
        try:
            name, uid = text(device, "lnam"), text(device, "uid ")
            if action == "mute" and not is_muted(device):
                save(muted_here | {uid})
                set_muted(device, True)
                muted_here.add(uid)
            elif action == "restore" and uid in muted_here:
                set_muted(device, False)
                muted_here.remove(uid)
                save(muted_here)
            else:
                continue
            print(f"{time.strftime('%F %T')} {action}: {name}")
        except OSError as error:
            failed = True
            print(f"{time.strftime('%F %T')} {action} failed: {name}: {error}", file=sys.stderr)
    sys.exit(failed)


main()
