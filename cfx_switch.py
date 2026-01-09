import logging
import time
from dataclasses import dataclass
from typing import Optional

import mido

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger("CFXSwitch")


@dataclass
class Config:
    """Application Configuration & MIDI Mappings"""
    INPUT_DEVICE_NAME: str = "DDJ-FLX4"
    OUTPUT_DEVICE_NAME: str = "CFX-SWITCH"

    # Input Configuration (FLX4 Mic Knob)
    INPUT_CHANNEL: int = 6  # 0-indexed (Channel 7 in manuals)
    INPUT_CC: int = 5  # Control Change 5 (Coarse/MSB)

    # Output Configuration (Virtual Port -> Rekordbox)
    OUTPUT_CHANNEL: int = 15  # 0-indexed (Channel 16)
    CC_NEXT: int = 0  # Rekordbox mapped to "CFX Select Next"
    CC_PREV: int = 1  # Rekordbox mapped to "CFX Select Prev"

    # Logic Settings
    TOTAL_ZONES: int = 8  # Number of effects
    POLL_INTERVAL: float = 0.001


class CFXSwitcher:
    def __init__(self, config: Config):
        self.cfg = config
        self.last_zone: int = -1
        self.output_port: Optional[mido.ports.BaseOutput] = None

    def send_command(self, control: int):
        """Triggers a momentary button press on the virtual MIDI port."""
        if not self.output_port:
            return
        self.output_port.send(
            mido.Message('control_change', channel=self.cfg.OUTPUT_CHANNEL, control=control, value=127))
        self.output_port.send(mido.Message('control_change', channel=self.cfg.OUTPUT_CHANNEL, control=control, value=0))

    def handle_knob_change(self, current_val: int):
        """Maps MIDI value (0-127) to a CFX zone and triggers relative steps."""
        current_zone = int((current_val / 128.0) * self.cfg.TOTAL_ZONES)

        if self.last_zone == -1:
            self.last_zone = current_zone
            logger.info(f"Syncing... Started at Zone {current_zone}")
            return

        diff = current_zone - self.last_zone
        if diff == 0:
            return

        # Execute relative moves to catch up with the knob position
        steps = abs(diff)
        direction = "Next >>" if diff > 0 else "<< Prev"

        for _ in range(steps):
            cmd = self.cfg.CC_NEXT if diff > 0 else self.cfg.CC_PREV
            self.send_command(cmd)

        logger.info(f"{direction} (x{steps}) -> [Zone {current_zone}]")
        self.last_zone = current_zone

    def run(self):
        """Main listener loop."""
        inputs = mido.get_input_names()
        in_name = next((p for p in inputs if self.cfg.INPUT_DEVICE_NAME in p), None)

        if not in_name:
            logger.error(f"'{self.cfg.INPUT_DEVICE_NAME}' not found. Check connection.")
            return

        try:
            with mido.open_input(in_name) as in_port, \
                    mido.open_output(self.cfg.OUTPUT_DEVICE_NAME, virtual=True) as out_port:

                self.output_port = out_port
                logger.info(f"Connected to {in_name}. Ready.")
                logger.info(f"Virtual Port '{self.cfg.OUTPUT_DEVICE_NAME}' created.")
                logger.info("--> System Running. Ctrl+C to stop.")

                while True:
                    for msg in in_port.iter_pending():
                        if (msg.type == 'control_change' and
                                msg.channel == self.cfg.INPUT_CHANNEL and
                                msg.control == self.cfg.INPUT_CC):
                            self.handle_knob_change(msg.value)

                    time.sleep(self.cfg.POLL_INTERVAL)

        except KeyboardInterrupt:
            logger.info("Exiting...")
        except Exception as e:
            logger.exception(f"Fatal Error: {e}")


if __name__ == "__main__":
    app = CFXSwitcher(Config())
    app.run()
