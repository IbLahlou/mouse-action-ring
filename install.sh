#!/bin/bash
# Installation script for MX Master 4 Action Ring Daemon

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Parse arguments
DEV_MODE=false
if [[ "$1" == "--dev" ]]; then
    DEV_MODE=true
    echo -e "${GREEN}Installing in development mode with uv...${NC}"
else
    # Check if running as root for system install
    if [ "$EUID" -ne 0 ]; then
        echo -e "${RED}Error: Please run as root (sudo ./install.sh) for system installation${NC}"
        echo -e "${YELLOW}Or use: ./install.sh --dev for development mode${NC}"
        exit 1
    fi
    echo -e "${GREEN}Installing MX Master 4 Action Ring Daemon (system mode)...${NC}"
fi

# Install system dependencies
echo -e "${YELLOW}Installing system dependencies...${NC}"
if [ "$DEV_MODE" = false ]; then
    apt-get update && apt-get install -y python3-evdev python3-yaml python3-gi python3-gi-cairo gir1.2-gtk-4.0
else
    # Development mode - check for system evdev
    if ! dpkg -l | grep -q python3-evdev; then
        echo -e "${YELLOW}python3-evdev not found. Installing...${NC}"
        sudo apt-get update && sudo apt-get install -y python3-evdev
    fi

    # Install/check uv
    if ! command -v uv &> /dev/null; then
        echo -e "${YELLOW}Installing uv...${NC}"
        curl -LsSf https://astral.sh/uv/install.sh | sh
        export PATH="$HOME/.local/bin:$PATH"
    fi

    # Sync uv dependencies
    echo -e "${YELLOW}Syncing uv dependencies...${NC}"
    uv sync

    echo -e "${GREEN}Development setup complete!${NC}"
    echo "Run with: uv run python mx-action-ring.py mx-action-ring.yaml"
    echo "Or use the wrapper: chmod +x mx-action-ring-wrapper.sh && sudo ./mx-action-ring-wrapper.sh mx-action-ring.yaml"
    exit 0
fi

# Copy daemon script
echo -e "${YELLOW}Installing daemon script...${NC}"
install -m 755 mx-action-ring.py /usr/local/bin/mx-action-ring.py

# Copy ring menu GUI
echo -e "${YELLOW}Installing ring menu GUI...${NC}"
install -m 755 ring-menu-gui.py /usr/local/bin/ring-menu-gui.py

# Copy configuration file if it doesn't exist
if [ ! -f /etc/mx-action-ring.yaml ]; then
    echo -e "${YELLOW}Installing default configuration...${NC}"
    install -m 644 mx-action-ring.yaml /etc/mx-action-ring.yaml
else
    echo -e "${YELLOW}Configuration file already exists at /etc/mx-action-ring.yaml${NC}"
    echo -e "${YELLOW}Keeping existing configuration. Backup provided as mx-action-ring.yaml.example${NC}"
    install -m 644 mx-action-ring.yaml /etc/mx-action-ring.yaml.example
fi

# Install udev rules
echo -e "${YELLOW}Installing udev rules...${NC}"
install -m 644 99-mx-action-ring.rules /etc/udev/rules.d/99-mx-action-ring.rules
udevadm control --reload-rules
udevadm trigger

# Add current user to input group if not root
if [ -n "$SUDO_USER" ]; then
    echo -e "${YELLOW}Adding user $SUDO_USER to input group...${NC}"
    usermod -aG input "$SUDO_USER"
    echo -e "${YELLOW}Note: User needs to log out and back in for group changes to take effect${NC}"
fi

# Install systemd service
echo -e "${YELLOW}Installing systemd service...${NC}"
install -m 644 mx-action-ring.service /etc/systemd/system/mx-action-ring.service
systemctl daemon-reload

echo ""
echo -e "${GREEN}Installation complete!${NC}"
echo ""
echo "Next steps:"
echo "1. Edit /etc/mx-action-ring.yaml to configure your actions"
echo "2. Enable the service: sudo systemctl enable mx-action-ring"
echo "3. Start the service: sudo systemctl start mx-action-ring"
echo "4. Check status: sudo systemctl status mx-action-ring"
echo "5. View logs: sudo journalctl -u mx-action-ring -f"
echo ""
echo "To test without systemd:"
echo "  sudo /usr/local/bin/mx-action-ring.py /etc/mx-action-ring.yaml"
