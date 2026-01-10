# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "mido",
#   "python-rtmidi",
# ]
# ///
import argparse
import logging
import signal
import subprocess
import sys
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
    DAEMON_POLL_INTERVAL: float = 3.0  # Seconds between checks in daemon mode
    REKORDBOX_PROCESS_NAME: str = "rekordbox"


def is_rekordbox_running(process_name: str = "rekordbox") -> bool:
    """Check if Rekordbox is running using pgrep."""
    try:
        # -x matches exact process name
        # "rekordbox" is standard, but some versions might vary.
        # "pgrep -x rekordbox" returns 0 if found.
        result = subprocess.run(["pgrep", "-x", process_name], capture_output=True)
        return result.returncode == 0
    except Exception:
        return False


def is_flx4_connected(device_name: str = "DDJ-FLX4") -> bool:
    """Check if the specific MIDI device is available."""
    try:
        inputs = mido.get_input_names()
        return any(device_name in p for p in inputs)
    except Exception:
        return False


class CFXSwitcher:
    def __init__(self, config: Config):
        self.cfg = config
        self.last_zone: int = -1
        self.output_port: Optional[mido.ports.BaseOutput] = None
        self.running = True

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

    def run(self, daemon_mode: bool = False):
        """Main listener loop.
        
        Args:
            daemon_mode: If True, periodically checks if conditions (Rekordbox + Device) 
                         are still met, and returns if they are not.
        """
        inputs = mido.get_input_names()
        in_name = next((p for p in inputs if self.cfg.INPUT_DEVICE_NAME in p), None)

        if not in_name:
            if not daemon_mode:
                logger.error(f"'{self.cfg.INPUT_DEVICE_NAME}' not found. Check connection.")
            return

        try:
            with mido.open_input(in_name) as in_port, \
                    mido.open_output(self.cfg.OUTPUT_DEVICE_NAME, virtual=True) as out_port:

                self.output_port = out_port
                logger.info(f"Connected to {in_name}. Ready.")
                logger.info(f"Virtual Port '{self.cfg.OUTPUT_DEVICE_NAME}' created.")
                logger.info("--> System Running. Ctrl+C to stop.")

                last_check_time = time.time()
                check_interval = self.cfg.DAEMON_POLL_INTERVAL

                while self.running:
                    # 1. Process MIDI
                    for msg in in_port.iter_pending():
                        if (msg.type == 'control_change' and
                                msg.channel == self.cfg.INPUT_CHANNEL and
                                msg.control == self.cfg.INPUT_CC):
                            self.handle_knob_change(msg.value)

                    # 2. Daemon checks
                    if daemon_mode:
                        current_time = time.time()
                        if current_time - last_check_time > check_interval:
                            last_check_time = current_time
                            
                            # Check conditions
                            if not is_rekordbox_running(self.cfg.REKORDBOX_PROCESS_NAME):
                                logger.info("Rekordbox closed. Pausing...")
                                return
                            
                            # Check if device still present (mido input might raise error effectively only on read, 
                            # but we can check the system list too, or rely on read failure)
                            if not is_flx4_connected(self.cfg.INPUT_DEVICE_NAME):
                                logger.info("DDJ-FLX4 disconnected. Pausing...")
                                return

                    time.sleep(self.cfg.POLL_INTERVAL)

        except KeyboardInterrupt:
            logger.info("Exiting...")
        except Exception as e:
            logger.exception(f"Connection lost or error: {e}")
            # In daemon mode, we return to the wait loop. In manual mode, we crash/exit.
            if not daemon_mode:
                raise e


def daemon_loop():
    """Continuous loop that waits for conditions before starting the bridge."""
    config = Config()
    logger.info("Starting Daemon Mode... Waiting for Rekordbox & DDJ-FLX4.")
    
    # Graceful shutdown for daemon
    def handle_sigterm(signum, frame):
        logger.info("Daemon stopping...")
        sys.exit(0)
    
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    while True:
        rekordbox_ok = is_rekordbox_running(config.REKORDBOX_PROCESS_NAME)
        device_ok = is_flx4_connected(config.INPUT_DEVICE_NAME)

        if rekordbox_ok and device_ok:
            # Start the switcher bridge
            # It will return when conditions fail or error occurs
            app = CFXSwitcher(config)
            app.run(daemon_mode=True)
            
            # Reset state after run finishes
            logger.info("Returning to wait loop...")
        
        # Poll wait
        time.sleep(config.DAEMON_POLL_INTERVAL)


def main():
    parser = argparse.ArgumentParser(description="DDJ-FLX4 CFX Switcher")
    parser.add_argument("--daemon", action="store_true", help="Run in background daemon mode")
    args = parser.parse_args()

    if args.daemon:
        daemon_loop()
    else:
        # Manual mode
        app = CFXSwitcher(Config())
        app.run(daemon_mode=False)


if __name__ == "__main__":
    main()
