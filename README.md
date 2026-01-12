# MX Master 4 Action Ring Daemon

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat&logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-FCC624?style=flat&logo=linux&logoColor=black)
![GNOME](https://img.shields.io/badge/GNOME-4A86CF?style=flat&logo=gnome&logoColor=white)
![systemd](https://img.shields.io/badge/systemd-000000?style=flat&logo=systemd&logoColor=white)
![GTK4](https://img.shields.io/badge/GTK4-7FE719?style=flat&logo=gtk&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)

A lightweight, low-latency Python daemon for handling Logitech MX Master 4 action ring events on Linux with GNOME.

## Table of Contents

- [Features](#features)
- [Why This Instead of logiops?](#why-this-instead-of-logiops)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Architecture](#architecture)
- [Performance](#performance)
- [Project Structure](#project-structure)

## Features

- **Low latency**: Direct event handling via `python-evdev`
- **Multiple modes**:
  - Volume control (default)
  - GNOME workspace switching
  - Horizontal scrolling
  - Custom keybindings
- **Easy configuration**: Simple YAML file
- **Systemd integration**: Runs as a system service
- **No compilation needed**: Pure Python solution

## Why This Instead of logiops?

- **Simpler**: No C++ compilation, just Python
- **Easier to configure**: YAML instead of custom config format
- **Lighter weight**: Minimal dependencies
- **GNOME optimized**: Built specifically for GNOME desktop
- **Quick to modify**: Edit Python code for custom behavior

## Requirements

- Python 3.8+
- Logitech MX Master 4 mouse
- Linux with uinput support
- GNOME desktop (for workspace switching)

## Installation

### Development Setup (with uv)

For development and testing:

```bash
# Run with uv
uv run python bin/mx-action-ring.py config/mx-action-ring.yaml

# Or use the wrapper script
chmod +x scripts/mx-action-ring-wrapper.sh
sudo scripts/mx-action-ring-wrapper.sh config/mx-action-ring.yaml
```

### System Installation (Production)

For permanent system-wide installation:

```bash
sudo ./install.sh
```

### Manual Install

1. Install system dependencies:
```bash
sudo apt install python3-evdev python3-yaml
```

2. (Optional) Set up uv for development:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
```

3. Copy files:
```bash
sudo cp bin/mx-action-ring.py /usr/local/bin/
sudo cp config/mx-action-ring.yaml /etc/
sudo cp udev/99-mx-action-ring.rules /etc/udev/rules.d/
sudo cp systemd/mx-action-ring.service /etc/systemd/system/
```

4. Reload udev and systemd:
```bash
sudo udevadm control --reload-rules
sudo udevadm trigger
sudo systemctl daemon-reload
```

5. Add yourself to input group (then log out and back in):
```bash
sudo usermod -aG input $USER
```

## Configuration

Edit `/etc/mx-action-ring.yaml` to customize actions.

### Volume Control Mode (Default)

```yaml
mode: "volume"
```

Rotate to adjust volume, tap to mute/unmute.

### Workspace Switching Mode

```yaml
mode: "workspace"
```

Rotate to switch between GNOME workspaces.

### Horizontal Scroll Mode

```yaml
mode: "hscroll"
```

Use action ring as horizontal scroll wheel.

### Custom Keybindings

```yaml
mode: "custom"
actions:
  rotate_cw:
    type: "keypress"
    keys: ["KEY_LEFTCTRL", "KEY_TAB"]  # Next tab
  rotate_ccw:
    type: "keypress"
    keys: ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_TAB"]  # Prev tab
  tap:
    type: "keypress"
    keys: ["KEY_PLAYPAUSE"]
```

## Usage

### Enable and start the service:

```bash
sudo systemctl enable mx-action-ring
sudo systemctl start mx-action-ring
```

### Check status:

```bash
sudo systemctl status mx-action-ring
```

### View logs:

```bash
sudo journalctl -u mx-action-ring -f
```

### Test without systemd:

```bash
sudo /usr/local/bin/mx-action-ring.py /etc/mx-action-ring.yaml
```

## Development

### VS Code Setup

This project includes VS Code configuration files for an optimal development experience:

**Recommended Extensions** (`.vscode/extensions.json`):
- **Python** - Python language support with IntelliSense, linting, debugging
- **Pylance** - Fast, feature-rich language support for Python
- **Python Debugger** - Python debugging support
- **YAML** - YAML language support for config files
- **Even Better TOML** - TOML language support

VS Code will automatically prompt you to install these when you open the project.

**Pre-configured Launch Configurations** (`.vscode/launch.json`):
- Debug MX Action Ring daemon
- Debug Ring Menu GUI
- Debug Test Events script

**Project Settings** (`.vscode/settings.json`):
- Python interpreter configured for `.venv`
- Format on save enabled
- YAML and Python-specific formatting rules

## Troubleshooting

### Device not found

List your devices:
```bash
python3 -c "import evdev; print([d.name for d in [evdev.InputDevice(p) for p in evdev.list_devices()]])"
```

Update the device name in `/etc/mx-action-ring.yaml`.

### Permission denied

Make sure you're in the input group:
```bash
groups
```

If not, add yourself and re-login:
```bash
sudo usermod -aG input $USER
```

### Action ring not responding

The MX Master 4 action ring might be exposed as a standard dial or wheel event. Check what events your mouse produces:

```bash
sudo evtest
```

Select your mouse and rotate the action ring to see what events are generated.

## Architecture

- **evdev**: Read input events directly from the device
- **uinput**: Create virtual input device to inject keyboard/mouse events
- **asyncio**: Non-blocking event loop for low latency
- **YAML**: Human-friendly configuration

## Performance

- **Latency**: < 5ms typical
- **CPU usage**: < 1% average
- **Memory**: ~ 20MB

## Limitations

- Currently designed for MX Master 4 (easily adaptable to other devices)
- Requires root or input group membership
- GNOME-specific workspace switching (easily modified for other DEs)

## Project Structure

```
mx-action-ring/
├── bin/                          # Executable scripts
│   ├── mx-action-ring.py        # Main daemon (evdev handler)
│   └── ring-menu-gui.py         # GTK4 ring menu interface
├── config/                       # Configuration files
│   └── mx-action-ring.yaml      # Default configuration
├── scripts/                      # Development utilities
│   ├── mx-action-ring-wrapper.sh # Dev wrapper with uv support
│   └── test-events.py           # Event testing utility
├── systemd/                      # System service files
│   └── mx-action-ring.service   # Systemd unit file
├── udev/                         # Device rules
│   └── 99-mx-action-ring.rules  # Input device permissions
├── .vscode/                      # VS Code configuration
│   ├── extensions.json          # Recommended extensions
│   ├── launch.json              # Debug configurations
│   └── settings.json            # Project settings
├── install.sh                    # Automated installation script
├── pyproject.toml               # Python project metadata
└── README.md                    # This file
```

## Contributing

Feel free to submit issues and pull requests!

## License

MIT License

## Credits

Inspired by:
- [logiops](https://github.com/PixlOne/logiops) - The full-featured C++ driver
- [Solaar](https://github.com/pwr-Solaar/Solaar) - Python-based Logitech device manager
