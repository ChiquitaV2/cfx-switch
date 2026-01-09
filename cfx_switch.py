import time
import mido

# Configuration
REAL_PORT_NAME = "DDJ-FLX4"
VIRTUAL_PORT_NAME = "CFX-SWITCH"

# Zones
ZONES = 8
last_zone = -1

# MIDI Codes (Control Change on Channel 15)
# Channel 15 (0-15 index) is the last channel.
CHANNEL = 15
CC_NEXT = 0  # BF00
CC_PREV = 1  # BF01


def run_cfx_switch():
    global last_zone

    try:
        inputs = mido.get_input_names()
        flx4_in_name = next((p for p in inputs if REAL_PORT_NAME in p), None)
        if not flx4_in_name:
            print(f"Waiting for {REAL_PORT_NAME}...")
            return
        real_in = mido.open_input(flx4_in_name)
        print(f"Connected to {flx4_in_name}")
    except Exception as e:
        print(f"Error: {e}")
        return

    try:
        virt_out = mido.open_output(VIRTUAL_PORT_NAME, virtual=True)
    except Exception as e:
        print(f"Error: {e}")
        return

    print("--> CFX Select Switch running.")

    try:
        while True:
            for msg in real_in.iter_pending():
                if msg.type == 'control_change' and msg.channel == 6 and msg.control == 5:

                    # Calculate Zone
                    zone = int((msg.value / 128.0) * ZONES)

                    if last_zone == -1:
                        last_zone = zone
                        continue

                    diff = zone - last_zone

                    if diff == 0:
                        continue

                    steps = abs(diff)
                    for _ in range(steps):
                        if diff > 0:
                            # Moved Right -> Trigger CFXNext (CC 0)
                            virt_out.send(mido.Message('control_change', channel=CHANNEL, control=CC_NEXT, value=127))
                            virt_out.send(mido.Message('control_change', channel=CHANNEL, control=CC_NEXT, value=0))
                            print("Next >> ", end="", flush=True)

                        elif diff < 0:
                            # Moved Left -> Trigger CFXPrev (CC 1)
                            virt_out.send(mido.Message('control_change', channel=CHANNEL, control=CC_PREV, value=127))
                            virt_out.send(mido.Message('control_change', channel=CHANNEL, control=CC_PREV, value=0))
                            print("<< Prev ", end="", flush=True)

                    print(f" [Zone {zone}]")
                    last_zone = zone

            time.sleep(0.001)

    except KeyboardInterrupt:
        print("\nStopping...")


if __name__ == "__main__":
    run_cfx_switch()
