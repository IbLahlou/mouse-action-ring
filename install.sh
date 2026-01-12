#!/bin/bash
# Installation script for MX Master 4 Action Ring Daemon

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: Please run as root (sudo ./install.sh)${NC}"
    exit 1
fi

echo -e "${GREEN}Installing MX Master 4 Action Ring Daemon...${NC}"

# Install system dependencies
echo -e "${YELLOW}Installing system dependencies...${NC}"
apt-get update
apt-get install -y python3-evdev python3-yaml python3-gi python3-gi-cairo gir1.2-gtk-4.0

# Copy daemon script to /usr/local/bin
echo -e "${YELLOW}Installing daemon script...${NC}"
install -m 755 bin/mx-action-ring.py /usr/local/bin/mx-action-ring.py

# Copy ring menu GUI to /usr/local/bin
echo -e "${YELLOW}Installing ring menu GUI...${NC}"
install -m 755 bin/ring-menu-gui.py /usr/local/bin/ring-menu-gui.py

# Copy configuration file if it doesn't exist
if [ ! -f /etc/mx-action-ring.yaml ]; then
    echo -e "${YELLOW}Installing default configuration...${NC}"
    install -m 644 config/mx-action-ring.yaml /etc/mx-action-ring.yaml
else
    echo -e "${YELLOW}Configuration file already exists at /etc/mx-action-ring.yaml${NC}"
    echo -e "${YELLOW}Keeping existing configuration. New version saved as mx-action-ring.yaml.example${NC}"
    install -m 644 config/mx-action-ring.yaml /etc/mx-action-ring.yaml.example
fi

# Install udev rules
echo -e "${YELLOW}Installing udev rules...${NC}"
install -m 644 udev/99-mx-action-ring.rules /etc/udev/rules.d/99-mx-action-ring.rules
udevadm control --reload-rules
udevadm trigger

# Add current user to input group
if [ -n "$SUDO_USER" ]; then
    echo -e "${YELLOW}Adding user $SUDO_USER to input group...${NC}"
    usermod -aG input "$SUDO_USER"
    echo -e "${YELLOW}Note: User needs to log out and back in for group changes to take effect${NC}"
fi

# Install systemd service
echo -e "${YELLOW}Installing systemd service...${NC}"
install -m 644 systemd/mx-action-ring.service /etc/systemd/system/mx-action-ring.service
systemctl daemon-reload

echo ""
echo -e "${GREEN}Installation complete!${NC}"
echo ""

# Check if mouse is connected
echo -e "${YELLOW}Checking for Logitech mouse...${NC}"
MOUSE_FOUND=$(python3 -c "
import evdev
devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
logitech_devices = [d for d in devices if 'Logitech' in d.name]
if logitech_devices:
    for d in logitech_devices:
        print(f'Found: {d.name}')
    print('FOUND')
else:
    print('NOT_FOUND')
" 2>/dev/null | tail -1)

if [ "$MOUSE_FOUND" = "FOUND" ]; then
    echo -e "${GREEN}Logitech mouse detected!${NC}"
    echo ""

    # Ask user if they want to enable the service now
    read -p "Do you want to enable and start the service now? (y/n): " -n 1 -r
    echo ""

    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${YELLOW}Enabling and starting service...${NC}"
        systemctl enable mx-action-ring
        systemctl start mx-action-ring

        # Wait a moment for the service to start
        sleep 2

        echo ""
        echo -e "${GREEN}Service is now running!${NC}"
        systemctl status mx-action-ring --no-pager
        echo ""
        echo "To view logs: sudo journalctl -u mx-action-ring -f"
    else
        echo ""
        echo "Service not started. To start it later:"
        echo "  sudo systemctl enable mx-action-ring"
        echo "  sudo systemctl start mx-action-ring"
    fi
else
    echo -e "${YELLOW}Logitech mouse not detected.${NC}"
    echo ""
    echo "Available input devices:"
    python3 -c "
import evdev
devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
for i, d in enumerate(devices, 1):
    print(f'  {i}. {d.name}')
" 2>/dev/null || echo "  Unable to list devices"

    echo ""
    echo -e "${YELLOW}Please connect your Logitech MX Master 4 mouse and then:${NC}"
    echo "1. Edit /etc/mx-action-ring.yaml if needed to match your device name"
    echo "2. Enable the service: sudo systemctl enable mx-action-ring"
    echo "3. Start the service: sudo systemctl start mx-action-ring"
fi

echo ""
echo "Additional commands:"
echo "  Check status: sudo systemctl status mx-action-ring"
echo "  View logs: sudo journalctl -u mx-action-ring -f"
echo "  Edit config: sudo nano /etc/mx-action-ring.yaml"
echo "  Test manually: sudo /usr/local/bin/mx-action-ring.py /etc/mx-action-ring.yaml"
