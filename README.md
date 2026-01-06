# DDJ-FLX4 CFX Select Switch

This script allows you to use the **MIC LEVEL** knob on your DDJ-FLX4 to cycle through **Sound Color FX** (Filter, Jet,
Crush, etc.) in Rekordbox, emulating a more club style console.

## How it Works

1. **Direct Control:** Your DDJ-FLX4 continues to work natively with Rekordbox for all primary functions (Decks, Mixer,
   Stems).
2. **Sidecar Proxy:** A Python script (`cfx_switch.py`) listens to the Mic Knob movements.
3. **Virtual Selection:** The script translates knob "zones" into virtual button presses (Next/Prev) sent via a virtual
   MIDI port named `CFX-SWITCH`.
4. **Rekordbox Integration:** Rekordbox listens to this virtual port as a secondary controller to change the selected
   CFX.

## Installation

### 1. Install Dependencies

You need the `mido` and `python-rtmidi` libraries to handle MIDI routing.

```bash
pip install -r requirements.txt
```

### 2. Run the Hack

Start the proxy script. Keep this terminal window open while DJing.

```bash
python3 cfx_switch.py
```

### 3. Configure Rekordbox

1. Open Rekordbox and go to **Settings > MIDI**.
2. In the device list, you should see your **DDJ-FLX4** (keep it connected as normal).
3. You should also see a new device named **CFX-SWITCH**.
4. Select **CFX-SWITCH**
    - Import the mapping (`CFX-SWITCH.midi.csv`) for the CFX-SWITCH device.
5. If you don't see the device, click the **MIDI** button at the top right to refresh, or restart Rekordbox with the
   script running.

## Usage

* **Starting**: Turn the Mic Level knob all the way left and use the rekordbox ui to set the cfx to filter.
* **Rotation:** Turn the Mic Level knob.
    * **Clockwise:** Cycles to the **Next** CFX.
    * **Counter-Clockwise:** Cycles to the **Previous** CFX.
* **Microphone:** You can still use the microphone, but the CFX will change as you adjust the volume. It is recommended
  to "Silence" the Mic in the Rekordbox mixer panel if you only want to use the knob for FX.

## Troubleshooting

* **Not Selecting:** Ensure the script says "Connected to DDJ-FLX4" and you see "Next >>" or "<< Prev" in the terminal
  when you turn the knob.
* **Reserved Port:** If the script can't open the port, ensure no other MIDI utility (like the MIDI Sniffer) is actively
  using the FLX4 in exclusive mode.

## References

* [DDJ-FLX4 CFX Select DIY Hack](https://www.reddit.com/r/PioneerDJ/comments/1amuz7a/ddjflx4_cfx_select_diy_hack/)
* [Rekordbox MIDI Sniffer](https://github.com/icherniukh/rb-midi-sniffer)