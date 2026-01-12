#!/usr/bin/env python3
"""
MX Master 4 Action Ring Daemon
Low-latency Python daemon for handling Logitech MX Master 4 action ring events
"""

import asyncio
import signal
import sys
import yaml
import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Optional
import evdev
from evdev import InputDevice, ecodes, UInput


@dataclass
class ActionConfig:
    """Configuration for an action"""
    action_type: str
    value: any


class ActionRingDaemon:
    """Main daemon class for handling action ring events"""

    def __init__(self, config_path: str = "/etc/mx-action-ring.yaml"):
        self.config_path = config_path
        self.config = {}
        self.device: Optional[InputDevice] = None
        self.uinput: Optional[UInput] = None
        self.running = False
        self.rotation_accumulator = 0
        self.proximity_active = False

        # Track ring menu process for toggle behavior
        self.ring_menu_proc = None

        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger("MXActionRing")

    def load_config(self):
        """Load configuration from YAML file"""
        try:
            with open(self.config_path, 'r') as f:
                self.config = yaml.safe_load(f)
            self.logger.info(f"Loaded configuration from {self.config_path}")
        except FileNotFoundError:
            self.logger.error(f"Config file not found: {self.config_path}")
            sys.exit(1)
        except yaml.YAMLError as e:
            self.logger.error(f"Error parsing config: {e}")
            sys.exit(1)

    def find_device(self) -> Optional[InputDevice]:
        """Find the MX Master 4 device"""
        device_name = self.config.get('device', {}).get('name', 'MX Master 4')

        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
        for device in devices:
            if device_name.lower() in device.name.lower():
                self.logger.info(f"Found device: {device.name} at {device.path}")
                return device

        self.logger.warning(f"Device '{device_name}' not found")
        return None

    def setup_uinput(self):
        """Setup virtual input device for injecting events"""
        capabilities = {
            ecodes.EV_KEY: [
                ecodes.KEY_VOLUMEUP,
                ecodes.KEY_VOLUMEDOWN,
                ecodes.KEY_MUTE,
                ecodes.KEY_PLAYPAUSE,
                ecodes.KEY_NEXTSONG,
                ecodes.KEY_PREVIOUSSONG,
                ecodes.KEY_LEFTCTRL,
                ecodes.KEY_LEFTALT,
                ecodes.KEY_LEFTSHIFT,
                ecodes.KEY_UP,
                ecodes.KEY_DOWN,
                ecodes.KEY_LEFT,
                ecodes.KEY_RIGHT,
            ],
            ecodes.EV_REL: [
                ecodes.REL_WHEEL,
                ecodes.REL_HWHEEL,
            ]
        }

        self.uinput = UInput(capabilities, name='mx-action-ring-virtual')
        self.logger.info("Created virtual input device")

    def execute_action(self, action_config: Dict):
        """Execute an action based on configuration"""
        if not action_config:
            return

        action_type = action_config.get('type')

        if action_type == 'volume':
            direction = action_config.get('direction', 'up')
            key = ecodes.KEY_VOLUMEUP if direction == 'up' else ecodes.KEY_VOLUMEDOWN
            self.uinput.write(ecodes.EV_KEY, key, 1)
            self.uinput.write(ecodes.EV_KEY, key, 0)
            self.uinput.syn()

        elif action_type == 'workspace':
            direction = action_config.get('direction', 'next')
            # GNOME workspace switching: Ctrl+Alt+Up/Down
            ctrl = ecodes.KEY_LEFTCTRL
            alt = ecodes.KEY_LEFTALT
            arrow = ecodes.KEY_UP if direction == 'prev' else ecodes.KEY_DOWN

            self.uinput.write(ecodes.EV_KEY, ctrl, 1)
            self.uinput.write(ecodes.EV_KEY, alt, 1)
            self.uinput.write(ecodes.EV_KEY, arrow, 1)
            self.uinput.write(ecodes.EV_KEY, arrow, 0)
            self.uinput.write(ecodes.EV_KEY, alt, 0)
            self.uinput.write(ecodes.EV_KEY, ctrl, 0)
            self.uinput.syn()

        elif action_type == 'hscroll':
            direction = action_config.get('direction', 1)
            amount = action_config.get('amount', 1)
            self.uinput.write(ecodes.EV_REL, ecodes.REL_HWHEEL, direction * amount)
            self.uinput.syn()

        elif action_type == 'keypress':
            keys = action_config.get('keys', [])
            # Press all keys
            for key_name in keys:
                key_code = getattr(ecodes, key_name, None)
                if key_code:
                    self.uinput.write(ecodes.EV_KEY, key_code, 1)

            # Release all keys
            for key_name in keys:
                key_code = getattr(ecodes, key_name, None)
                if key_code:
                    self.uinput.write(ecodes.EV_KEY, key_code, 0)

            self.uinput.syn()

    def handle_rotation(self, value: int):
        """Handle rotation events with accumulation and threshold"""
        threshold = self.config.get('settings', {}).get('rotation_threshold', 15)
        mode = self.config.get('mode', 'volume')

        self.rotation_accumulator += value

        # Check if we've crossed the threshold
        if abs(self.rotation_accumulator) >= threshold:
            direction = 'up' if self.rotation_accumulator > 0 else 'down'

            if mode == 'volume':
                self.execute_action({'type': 'volume', 'direction': direction})
            elif mode == 'workspace':
                direction = 'next' if self.rotation_accumulator > 0 else 'prev'
                self.execute_action({'type': 'workspace', 'direction': direction})
            elif mode == 'hscroll':
                dir_val = 1 if self.rotation_accumulator > 0 else -1
                self.execute_action({'type': 'hscroll', 'direction': dir_val})
            elif mode == 'custom':
                action = self.config.get('actions', {}).get('rotate_cw' if direction == 'up' else 'rotate_ccw')
                self.execute_action(action)

            self.rotation_accumulator = 0

    def handle_tap(self):
        """Handle tap events - toggle ring menu GUI"""
        try:
            # Check if ring menu is already running
            if self.ring_menu_proc and self.ring_menu_proc.poll() is None:
                # Menu is running, close it
                self.logger.info("Ring menu already open, closing it")
                self.ring_menu_proc.terminate()
                try:
                    self.ring_menu_proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.ring_menu_proc.kill()
                self.ring_menu_proc = None
                return

            # Launch the ring menu GUI as the logged-in user with display access
            import subprocess
            import os
            import pwd

            self.logger.info("Opening ring menu")
            # Find the logged-in user and their display
            # Get user from SUDO_USER or find active session
            self.logger.info("Starting display detection...")
            username = os.environ.get('SUDO_USER')
            self.logger.info(f"SUDO_USER: {username}")

            # Also try to extract display from who output
            who_display = None
            if not username:
                # Try to find active graphical session
                self.logger.info("Trying to find active user with 'who' command...")
                try:
                    result = subprocess.run(['who'], capture_output=True, text=True)
                    self.logger.info(f"who output: {result.stdout}")
                    for line in result.stdout.split('\n'):
                        if line and '(:' in line:  # Has X display
                            username = line.split()[0]
                            # Extract display from (:<number>)
                            import re
                            match = re.search(r'\(:([\d]+)\)', line)
                            if match:
                                who_display = f':{match.group(1)}'
                                self.logger.info(f"Found user from who: {username}, display: {who_display}")
                            else:
                                self.logger.info(f"Found user from who: {username}")
                            break
                except Exception as e:
                    self.logger.warning(f"Failed to run who: {e}")

            if not username:
                username = 'ild01'  # Fallback to your username
                self.logger.info(f"Using fallback username: {username}")

            # Get user's info
            try:
                pw_record = pwd.getpwnam(username)
                user_uid = pw_record.pw_uid
                user_gid = pw_record.pw_gid
                user_home = pw_record.pw_dir
                self.logger.info(f"User info: uid={user_uid}, gid={user_gid}, home={user_home}")
            except Exception as e:
                self.logger.error(f"Could not find user {username}: {e}")
                return

            # Find the display by checking active sessions
            display = who_display  # Use display from who if found
            xauthority = None

            if display:
                self.logger.info(f"Using display from who: {display}")

            # Try to get display from loginctl (if not already found from who)
            if not display:
                self.logger.info("Trying to get display from loginctl...")
                try:
                    result = subprocess.run(
                        ['loginctl', 'list-sessions', '--no-legend'],
                        capture_output=True, text=True, timeout=2
                    )
                    self.logger.info(f"loginctl list-sessions output: {result.stdout}")

                    for line in result.stdout.split('\n'):
                        if username in line:
                            session_id = line.split()[0]
                            self.logger.info(f"Found session {session_id} for user {username}")

                            # Get session info
                            session_info = subprocess.run(
                                ['loginctl', 'show-session', session_id, '-p', 'Display', '-p', 'Type'],
                                capture_output=True, text=True, timeout=2
                            )
                            self.logger.info(f"Session info: {session_info.stdout}")

                            for info_line in session_info.stdout.split('\n'):
                                if info_line.startswith('Display='):
                                    display = info_line.split('=', 1)[1].strip()
                                    self.logger.info(f"Found display from loginctl: {display}")
                                    if display:
                                        break
                            if display:
                                break
                except Exception as e:
                    self.logger.warning(f"Could not get display from loginctl: {e}")

            # Fallback: check common X11 sockets
            if not display:
                self.logger.info("Display not found via loginctl, checking X11 sockets...")
                for candidate in [':1', ':0']:
                    socket_path = f'/tmp/.X11-unix/X{candidate[1:]}'
                    self.logger.info(f"Checking for {socket_path}...")
                    if os.path.exists(socket_path):
                        display = candidate
                        self.logger.info(f"Found X11 socket at {socket_path}, using DISPLAY={display}")
                        break

            if not display:
                self.logger.error("Could not find display - tried loginctl and X11 sockets")
                return

            # Find XAUTHORITY file - check multiple locations
            self.logger.info("Searching for XAUTHORITY file...")
            xauthority_locations = [
                f'/run/user/{user_uid}/gdm/Xauthority',  # GDM location
                f'{user_home}/.Xauthority',               # Traditional location
                f'/run/user/{user_uid}/.Xauthority',      # Runtime dir
            ]

            xauthority = None
            for location in xauthority_locations:
                self.logger.info(f"Checking {location}...")
                if os.path.exists(location):
                    xauthority = location
                    self.logger.info(f"✓ Found XAUTHORITY at {xauthority}")
                    break
                else:
                    self.logger.info(f"✗ Not found")

            if not xauthority:
                self.logger.warning("XAUTHORITY not found in any location, trying without it")
                xauthority = f'{user_home}/.Xauthority'  # Set it anyway

            # Prepare environment
            env = os.environ.copy()
            env['HOME'] = user_home
            env['USER'] = username
            env['LOGNAME'] = username
            env['DISPLAY'] = display
            env['XAUTHORITY'] = xauthority
            env['XDG_RUNTIME_DIR'] = f'/run/user/{user_uid}'
            env['DBUS_SESSION_BUS_ADDRESS'] = f'unix:path=/run/user/{user_uid}/bus'

            self.logger.info(f"Launching GUI with DISPLAY={display} XAUTHORITY={xauthority} as user {username} (uid={user_uid})")

            # Launch as user
            def demote(user_uid, user_gid):
                def result():
                    os.setgid(user_gid)
                    os.setuid(user_uid)
                return result

            self.logger.info("Launching ring menu GUI process...")
            self.ring_menu_proc = subprocess.Popen(
                ['python3', '/usr/local/bin/ring-menu-gui.py'],
                preexec_fn=demote(user_uid, user_gid),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            self.logger.info(f"✓ Launched ring menu GUI as {username} (PID: {self.ring_menu_proc.pid})")

            # Give it a moment to start and check if it's still running
            import time
            time.sleep(0.1)
            if self.ring_menu_proc.poll() is not None:
                # Process died
                stdout, stderr = self.ring_menu_proc.communicate()
                self.logger.error(f"Ring menu GUI exited immediately with code {self.ring_menu_proc.returncode}")
                if stdout:
                    self.logger.error(f"stdout: {stdout.decode()}")
                if stderr:
                    self.logger.error(f"stderr: {stderr.decode()}")
                self.ring_menu_proc = None

        except Exception as e:
            self.logger.error(f"Failed to launch ring menu: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            # Fallback to configured action
            action = self.config.get('actions', {}).get('tap')
            self.execute_action(action)

    async def process_events(self):
        """Main event processing loop"""
        if not self.device:
            self.logger.error("No device available")
            return

        self.logger.info("Starting event processing loop")

        try:
            async for event in self.device.async_read_loop():
                # Look for specific HID++ events or standard input events
                # Note: This is a simplified version. Real HID++ protocol handling
                # would require parsing raw HID reports

                if event.type == ecodes.EV_REL:
                    if event.code == ecodes.REL_DIAL or event.code == ecodes.REL_WHEEL:
                        self.handle_rotation(event.value)

                elif event.type == ecodes.EV_KEY:
                    # Check for action ring button press (BTN_BACK on MX Master 4)
                    if event.code in [ecodes.BTN_BACK, ecodes.BTN_EXTRA, ecodes.BTN_SIDE]:
                        if event.value == 1:  # Press
                            self.logger.debug(f"Action ring button pressed: {ecodes.BTN[event.code]}")
                            self.handle_tap()

        except asyncio.CancelledError:
            self.logger.info("Event processing cancelled")
        except Exception as e:
            self.logger.error(f"Error in event loop: {e}")

    async def run(self):
        """Main run loop"""
        self.load_config()
        self.device = self.find_device()

        if not self.device:
            self.logger.error("Could not find device. Exiting.")
            return

        # Don't grab device - we only want to monitor rotation events
        # The system can still handle normal mouse buttons

        self.setup_uinput()
        self.running = True

        # Setup signal handlers
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))

        await self.process_events()

    async def shutdown(self):
        """Graceful shutdown"""
        self.logger.info("Shutting down...")
        self.running = False

        if self.device:
            try:
                self.device.ungrab()
                self.logger.info("Released device grab")
            except Exception as e:
                self.logger.warning(f"Could not ungrab device: {e}")

        if self.uinput:
            self.uinput.close()

        # Cancel current task
        tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        for task in tasks:
            task.cancel()


def main():
    """Main entry point"""
    config_path = sys.argv[1] if len(sys.argv) > 1 else "/etc/mx-action-ring.yaml"

    daemon = ActionRingDaemon(config_path)

    try:
        asyncio.run(daemon.run())
    except KeyboardInterrupt:
        print("\nExiting...")
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
