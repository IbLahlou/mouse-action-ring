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

# Install Python dependencies
echo -e "${YELLOW}Installing Python dependencies...${NC}"
pip3 install -r requirements.txt

# Copy daemon script
echo -e "${YELLOW}Installing daemon script...${NC}"
install -m 755 mx-action-ring.py /usr/local/bin/mx-action-ring.py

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
