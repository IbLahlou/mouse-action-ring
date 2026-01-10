#!/usr/bin/env python3
"""
Test script to monitor MX Master 4 events
Use this to see what events the action ring generates
"""

import sys
import select
import evdev
from evdev import InputDevice, ecodes, categorize

def main():
    # Find all Logitech devices
    devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
    logitech_devices = [d for d in devices if 'logitech' in d.name.lower()]

    if not logitech_devices:
        print("No Logitech devices found!")
        print("\nAll available devices:")
        for d in devices:
            print(f"  {d.path}: {d.name}")
        sys.exit(1)

    print("Found Logitech devices:")
    for i, d in enumerate(logitech_devices):
        print(f"  [{i}] {d.path}: {d.name}")
        caps = d.capabilities(verbose=True)
        if ('EV_REL', ecodes.EV_REL) in caps:
            print(f"      Has relative axes: {[name for (code, name) in caps[('EV_REL', ecodes.EV_REL)]]}")
        if ('EV_KEY', ecodes.EV_KEY) in caps:
            key_count = len(caps[('EV_KEY', ecodes.EV_KEY)])
            print(f"      Has {key_count} keys/buttons")

    print("\nMonitoring ALL Logitech devices for events...")
    print("Rotate the action ring, press it, and see what happens!")
    print("Press Ctrl+C to exit\n")

    try:
        # Monitor all Logitech devices
        device_dict = {dev.fd: dev for dev in logitech_devices}

        while True:
            r, w, x = select.select(logitech_devices, [], [])
            for dev in r:
                for event in dev.read():
                    if event.type == ecodes.EV_SYN:
                        continue  # Skip sync events

                    device_name = dev.name
                    event_type = ecodes.EV[event.type]

                    # Decode event code
                    if event.type == ecodes.EV_KEY:
                        code_name = ecodes.BTN[event.code] if event.code in ecodes.BTN else ecodes.KEY.get(event.code, f"UNKNOWN_{event.code}")
                        value_name = {0: "RELEASE", 1: "PRESS", 2: "HOLD"}[event.value]
                        print(f"[{device_name}] KEY: {code_name:20s} = {value_name}")

                    elif event.type == ecodes.EV_REL:
                        code_name = ecodes.REL[event.code]
                        print(f"[{device_name}] REL: {code_name:20s} = {event.value:+4d}")

                    elif event.type == ecodes.EV_ABS:
                        code_name = ecodes.ABS[event.code]
                        print(f"[{device_name}] ABS: {code_name:20s} = {event.value:4d}")

                    elif event.type == ecodes.EV_MSC:
                        code_name = ecodes.MSC.get(event.code, f"MSC_{event.code}")
                        print(f"[{device_name}] MSC: {code_name:20s} = {event.value}")

                    else:
                        print(f"[{device_name}] {event_type}: code={event.code} value={event.value}")

    except KeyboardInterrupt:
        print("\n\nStopped monitoring.")
        print("\nSummary:")
        print("- If you saw REL_WHEEL or REL_DIAL events, the action ring is working!")
        print("- If you saw KEY/BTN events, note which button codes were generated")
        print("- Update mx-action-ring.py to handle these specific events")

if __name__ == "__main__":
    main()
