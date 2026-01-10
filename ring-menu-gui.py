#!/usr/bin/env python3
"""
MX Master 4 Ring Menu GUI
Displays a circular radial menu when triggered
"""

import gi
import sys
import math
import subprocess
import logging

gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gtk, Gdk, GLib, Gio

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - RingMenu - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/tmp/ring-menu-gui.log')
    ]
)
logger = logging.getLogger("RingMenu")

class RingMenuItem:
    """Represents a single item in the ring menu"""
    def __init__(self, label, icon_name, action_callback, angle):
        self.label = label
        self.icon_name = icon_name
        self.action_callback = action_callback
        self.angle = angle  # Position angle in radians
        self.is_hovered = False

class RingMenuOverlay(Gtk.ApplicationWindow):
    """Main ring menu overlay window"""

    def __init__(self, app):
        super().__init__(application=app)
        logger.info("Initializing RingMenuOverlay")

        # Window setup - fullscreen transparent overlay
        self.set_decorated(False)
        self.set_default_size(400, 400)

        # Make window transparent and appear above everything
        self.set_opacity(0.95)
        logger.info("Window configured: 400x400, opacity=0.95")

        # Create drawing area for the ring
        self.drawing_area = Gtk.DrawingArea()
        self.drawing_area.set_size_request(400, 400)
        self.drawing_area.set_draw_func(self.on_draw)

        # Add gesture controllers
        self.setup_gestures()

        self.set_child(self.drawing_area)

        # Menu items (matching Logitech design)
        self.items = []
        self.setup_menu_items()

        # State
        self.center_x = 200
        self.center_y = 200
        self.ring_radius = 120
        self.item_radius = 40
        self.hovered_item = None

        # Auto-hide timeout
        self.timeout_id = None
        self.auto_hide_delay = 3000  # 3 seconds

    def setup_menu_items(self):
        """Setup the menu items in a circle"""
        # Calculate positions around circle (8 items like Logitech)
        num_items = 6

        items_config = [
            ("Volume Up", "audio-volume-high-symbolic", self.volume_up, 0),
            ("Mute/Unmute", "audio-volume-muted-symbolic", self.toggle_mute, math.pi / 3),
            ("Volume Down", "audio-volume-low-symbolic", self.volume_down, 2 * math.pi / 3),
            ("Next Desktop", "go-next-symbolic", self.next_desktop, math.pi),
            ("Prev Desktop", "go-previous-symbolic", self.prev_desktop, 4 * math.pi / 3),
            ("Settings", "emblem-system-symbolic", self.open_settings, 5 * math.pi / 3),
        ]

        for label, icon, callback, angle in items_config:
            self.items.append(RingMenuItem(label, icon, callback, angle))

    def setup_gestures(self):
        """Setup mouse/touch gesture handlers"""
        # Motion controller
        motion_ctrl = Gtk.EventControllerMotion()
        motion_ctrl.connect('motion', self.on_motion)
        self.drawing_area.add_controller(motion_ctrl)

        # Click controller
        click_ctrl = Gtk.GestureClick()
        click_ctrl.connect('released', self.on_click)
        self.drawing_area.add_controller(click_ctrl)

        # Key controller (for ESC to close)
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect('key-pressed', self.on_key_pressed)
        self.add_controller(key_ctrl)

    def on_motion(self, controller, x, y):
        """Handle mouse motion to highlight items"""
        # Calculate which item is hovered
        dx = x - self.center_x
        dy = y - self.center_y
        distance = math.sqrt(dx*dx + dy*dy)

        # Check if cursor is in ring area
        if 60 < distance < 180:
            angle = math.atan2(dy, dx)
            if angle < 0:
                angle += 2 * math.pi

            # Find closest item
            min_diff = float('inf')
            closest_item = None

            for item in self.items:
                diff = abs(angle - item.angle)
                if diff > math.pi:
                    diff = 2 * math.pi - diff

                if diff < min_diff and diff < math.pi / 6:  # 30 degree tolerance
                    min_diff = diff
                    closest_item = item

            # Update hover state
            for item in self.items:
                item.is_hovered = (item == closest_item)

            self.hovered_item = closest_item
        else:
            self.hovered_item = None
            for item in self.items:
                item.is_hovered = False

        self.drawing_area.queue_draw()

        # Reset auto-hide timer
        self.reset_auto_hide()

    def on_click(self, gesture, n_press, x, y):
        """Handle click on menu item"""
        logger.info(f"Click detected at ({x}, {y})")
        if self.hovered_item:
            logger.info(f"Executing action: {self.hovered_item.label}")
            self.hovered_item.action_callback()
            self.hide_menu()
        else:
            # Click outside - close menu
            logger.info("Click outside menu - closing")
            self.hide_menu()

    def on_key_pressed(self, controller, keyval, keycode, state):
        """Handle key press (ESC to close)"""
        if keyval == Gdk.KEY_Escape:
            self.hide_menu()
            return True
        return False

    def on_draw(self, area, cr, width, height):
        """Draw the ring menu"""
        # Semi-transparent background
        cr.set_source_rgba(0, 0, 0, 0.3)
        cr.paint()

        # Draw center circle (dark)
        cr.arc(self.center_x, self.center_y, 50, 0, 2 * math.pi)
        cr.set_source_rgba(0.2, 0.2, 0.2, 0.9)
        cr.fill()

        # Draw ring
        cr.arc(self.center_x, self.center_y, self.ring_radius + 20, 0, 2 * math.pi)
        cr.arc_negative(self.center_x, self.center_y, self.ring_radius - 60, 0, -2 * math.pi)
        cr.set_source_rgba(0.15, 0.15, 0.15, 0.85)
        cr.fill()

        # Draw menu items
        for item in self.items:
            self.draw_menu_item(cr, item)

        # Draw center icon
        cr.set_source_rgba(0.9, 0.9, 0.9, 1.0)
        cr.set_font_size(14)
        cr.select_font_face("Sans", 0, 1)

        text = "MX Master"
        extents = cr.text_extents(text)
        cr.move_to(self.center_x - extents.width / 2, self.center_y + 5)
        cr.show_text(text)

    def draw_menu_item(self, cr, item):
        """Draw a single menu item"""
        # Calculate position
        x = self.center_x + math.cos(item.angle) * self.ring_radius
        y = self.center_y + math.sin(item.angle) * self.ring_radius

        # Draw item circle
        if item.is_hovered:
            cr.arc(x, y, self.item_radius + 5, 0, 2 * math.pi)
            cr.set_source_rgba(0.3, 0.5, 0.8, 0.9)  # Blue highlight
        else:
            cr.arc(x, y, self.item_radius, 0, 2 * math.pi)
            cr.set_source_rgba(0.25, 0.25, 0.25, 0.85)
        cr.fill()

        # Draw item label
        cr.set_source_rgba(1.0, 1.0, 1.0, 1.0)
        cr.set_font_size(11)
        cr.select_font_face("Sans", 0, 0)

        extents = cr.text_extents(item.label)
        cr.move_to(x - extents.width / 2, y + 4)
        cr.show_text(item.label)

    def show_menu(self):
        """Show the ring menu"""
        logger.info("Showing ring menu")
        # Position at screen center
        display = Gdk.Display.get_default()
        if display:
            monitor = display.get_monitors()[0]
            geometry = monitor.get_geometry()
            logger.info(f"Monitor geometry: {geometry.width}x{geometry.height}")

            # Center on screen
            self.set_default_size(400, 400)
            # Note: GTK4 positioning is more complex, may need layer-shell

        self.present()
        logger.info("Ring menu presented")
        self.reset_auto_hide()

    def hide_menu(self):
        """Hide the ring menu"""
        logger.info("Hiding ring menu")
        if self.timeout_id:
            GLib.source_remove(self.timeout_id)
            self.timeout_id = None
        self.close()

    def reset_auto_hide(self):
        """Reset the auto-hide timeout"""
        if self.timeout_id:
            GLib.source_remove(self.timeout_id)
        self.timeout_id = GLib.timeout_add(self.auto_hide_delay, self.hide_menu)

    # Action callbacks
    def volume_up(self):
        """Increase volume"""
        logger.info("ACTION: Volume up")
        try:
            result = subprocess.run(['pactl', 'set-sink-volume', '@DEFAULT_SINK@', '+5%'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✓ Volume increased")
            else:
                logger.error(f"Failed to increase volume: {result.stderr}")
        except Exception as e:
            logger.error(f"Error increasing volume: {e}")

    def volume_down(self):
        """Decrease volume"""
        logger.info("ACTION: Volume down")
        try:
            result = subprocess.run(['pactl', 'set-sink-volume', '@DEFAULT_SINK@', '-5%'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✓ Volume decreased")
            else:
                logger.error(f"Failed to decrease volume: {result.stderr}")
        except Exception as e:
            logger.error(f"Error decreasing volume: {e}")

    def toggle_mute(self):
        """Toggle mute"""
        logger.info("ACTION: Toggle mute")
        try:
            result = subprocess.run(['pactl', 'set-sink-mute', '@DEFAULT_SINK@', 'toggle'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✓ Mute toggled")
            else:
                logger.error(f"Failed to toggle mute: {result.stderr}")
        except Exception as e:
            logger.error(f"Error toggling mute: {e}")

    def next_desktop(self):
        """Switch to next virtual desktop"""
        logger.info("ACTION: Next desktop")
        try:
            result = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Shell',
                       '--object-path', '/org/gnome/Shell',
                       '--method', 'org.gnome.Shell.Eval',
                       'global.workspace_manager.get_active_workspace().get_neighbor(Meta.MotionDirection.DOWN).activate(global.get_current_time());'],
                       capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✓ Switched to next desktop")
            else:
                logger.error(f"Failed to switch desktop: {result.stderr}")
        except Exception as e:
            logger.error(f"Error switching desktop: {e}")

    def prev_desktop(self):
        """Switch to previous virtual desktop"""
        logger.info("ACTION: Previous desktop")
        try:
            result = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Shell',
                       '--object-path', '/org/gnome/Shell',
                       '--method', 'org.gnome.Shell.Eval',
                       'global.workspace_manager.get_active_workspace().get_neighbor(Meta.MotionDirection.UP).activate(global.get_current_time());'],
                       capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✓ Switched to previous desktop")
            else:
                logger.error(f"Failed to switch desktop: {result.stderr}")
        except Exception as e:
            logger.error(f"Error switching desktop: {e}")

    def open_settings(self):
        """Open settings"""
        logger.info("ACTION: Open settings")
        try:
            subprocess.Popen(['gnome-control-center'])
            logger.info("✓ Launched settings")
        except Exception as e:
            logger.error(f"Error opening settings: {e}")


class RingMenuApp(Gtk.Application):
    """Ring menu application"""

    def __init__(self):
        super().__init__(application_id='com.github.mx_action_ring.menu',
                        flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.window = None

    def do_activate(self):
        """Application activation"""
        logger.info("Application activated")
        if not self.window:
            logger.info("Creating new RingMenuOverlay window")
            self.window = RingMenuOverlay(self)
        else:
            logger.info("Reusing existing window")
        self.window.show_menu()

def main():
    """Main entry point"""
    app = RingMenuApp()
    return app.run(sys.argv)

if __name__ == '__main__':
    sys.exit(main())
