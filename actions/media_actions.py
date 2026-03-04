"""
Media & Keyboard Action Handler

Controls media playback and keyboard shortcuts:
- Media play/pause, next, previous, stop
- Volume up/down, mute
- Keyboard shortcuts and hotkeys
- Lock screen, show desktop, Task Manager
- Type arbitrary text
- Open Windows Settings, Run dialog, Start Menu
"""

import platform
import subprocess
import time
from typing import Optional

import pyautogui

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class MediaActionHandler:
    """
    Handler for media controls and keyboard automation.
    
    Uses virtual key presses to control system-wide media and shortcuts.
    """
    
    def __init__(self, config):
        self.config = config
        self.platform = platform.system().lower()
    
    # =========================================================================
    # Media Controls
    # =========================================================================
    
    def media_play_pause(self, **kwargs) -> ActionResult:
        """Toggle media play/pause."""
        try:
            pyautogui.press('playpause')
            return ActionResult(success=True, message="Toggled play/pause")
        except Exception as e:
            return ActionResult(success=False, message=f"Media control failed: {e}")

    def media_next(self, **kwargs) -> ActionResult:
        """Skip to next track."""
        try:
            pyautogui.press('nexttrack')
            return ActionResult(success=True, message="Skipped to next track")
        except Exception as e:
            return ActionResult(success=False, message=f"Media control failed: {e}")

    def media_previous(self, **kwargs) -> ActionResult:
        """Skip to previous track."""
        try:
            pyautogui.press('prevtrack')
            return ActionResult(success=True, message="Skipped to previous track")
        except Exception as e:
            return ActionResult(success=False, message=f"Media control failed: {e}")

    def media_stop(self, **kwargs) -> ActionResult:
        """Stop media playback."""
        try:
            pyautogui.press('stop')
            return ActionResult(success=True, message="Stopped media playback")
        except Exception as e:
            return ActionResult(success=False, message=f"Media control failed: {e}")

    def media_mute(self, **kwargs) -> ActionResult:
        """Toggle mute."""
        try:
            pyautogui.press('volumemute')
            return ActionResult(success=True, message="Toggled mute")
        except Exception as e:
            return ActionResult(success=False, message=f"Mute failed: {e}")

    def volume_up(self, steps: int = 5, **kwargs) -> ActionResult:
        """
        Increase volume.
        
        Args:
            steps: Number of volume increments (each ~2%)
        """
        try:
            for _ in range(steps):
                pyautogui.press('volumeup')
            return ActionResult(success=True, message=f"Volume increased by {steps} steps")
        except Exception as e:
            return ActionResult(success=False, message=f"Volume control failed: {e}")

    def volume_down(self, steps: int = 5, **kwargs) -> ActionResult:
        """
        Decrease volume.
        
        Args:
            steps: Number of volume decrements (each ~2%)
        """
        try:
            for _ in range(steps):
                pyautogui.press('volumedown')
            return ActionResult(success=True, message=f"Volume decreased by {steps} steps")
        except Exception as e:
            return ActionResult(success=False, message=f"Volume control failed: {e}")

    # =========================================================================
    # Keyboard Automation
    # =========================================================================
    
    def type_text(self, text: str, interval: float = 0.02, **kwargs) -> ActionResult:
        """
        Type arbitrary text using keyboard simulation.
        
        Args:
            text: Text to type
            interval: Delay between keystrokes in seconds
        """
        try:
            pyautogui.typewrite(text, interval=interval)
            return ActionResult(
                success=True,
                message=f"Typed {len(text)} characters",
                data={"text": text[:100]}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Typing failed: {e}")

    def hotkey(self, keys: str, **kwargs) -> ActionResult:
        """
        Send a keyboard shortcut.
        
        Args:
            keys: Keys separated by '+', e.g. 'ctrl+c', 'alt+f4', 'win+d'
        """
        try:
            key_list = [k.strip().lower() for k in keys.split('+')]
            # Normalize key names
            key_map = {
                'ctrl': 'ctrl', 'control': 'ctrl',
                'alt': 'alt', 'option': 'alt',
                'shift': 'shift',
                'win': 'win', 'windows': 'win', 'super': 'win', 'cmd': 'command',
                'enter': 'enter', 'return': 'enter',
                'esc': 'escape', 'escape': 'escape',
                'tab': 'tab',
                'delete': 'delete', 'del': 'delete',
                'backspace': 'backspace',
                'space': 'space',
                'up': 'up', 'down': 'down', 'left': 'left', 'right': 'right',
            }
            normalized = [key_map.get(k, k) for k in key_list]
            
            pyautogui.hotkey(*normalized)
            return ActionResult(
                success=True,
                message=f"Pressed: {keys}",
                data={"keys": normalized}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Hotkey failed: {e}")

    def press_key(self, key: str, times: int = 1, **kwargs) -> ActionResult:
        """
        Press a single key one or more times.
        
        Args:
            key: Key to press (e.g. 'enter', 'space', 'a', 'f5')
            times: Number of times to press
        """
        try:
            for _ in range(times):
                pyautogui.press(key)
            return ActionResult(
                success=True,
                message=f"Pressed '{key}' {times} time(s)"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Key press failed: {e}")

    # =========================================================================
    # System Shortcuts
    # =========================================================================

    def lock_screen(self, **kwargs) -> ActionResult:
        """Lock the screen (Win+L)."""
        try:
            if self.platform == "windows":
                import ctypes
                ctypes.windll.user32.LockWorkStation()
            elif self.platform == "darwin":
                subprocess.Popen(["pmset", "displaysleepnow"])
            else:
                subprocess.Popen(["loginctl", "lock-session"])
            return ActionResult(success=True, message="Screen locked")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not lock screen: {e}")

    def show_desktop(self, **kwargs) -> ActionResult:
        """Show desktop (minimize all windows)."""
        try:
            if self.platform == "windows":
                pyautogui.hotkey('win', 'd')
            elif self.platform == "darwin":
                pyautogui.hotkey('command', 'F3')
            else:
                pyautogui.hotkey('super', 'd')
            return ActionResult(success=True, message="Showing desktop")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not show desktop: {e}")

    def open_task_manager(self, **kwargs) -> ActionResult:
        """Open Task Manager."""
        try:
            if self.platform == "windows":
                subprocess.Popen("taskmgr.exe")
            elif self.platform == "darwin":
                subprocess.Popen(["open", "-a", "Activity Monitor"])
            else:
                subprocess.Popen(["gnome-system-monitor"])
            return ActionResult(success=True, message="Opened Task Manager")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open Task Manager: {e}")

    def open_settings(self, page: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Open Windows Settings.
        
        Args:
            page: Optional settings page (e.g. 'display', 'bluetooth', 'wifi', 
                  'sound', 'notifications', 'power', 'storage', 'apps'). 
                  If None, opens main settings.
        """
        try:
            if self.platform == "windows":
                page_map = {
                    "display": "ms-settings:display",
                    "bluetooth": "ms-settings:bluetooth",
                    "wifi": "ms-settings:network-wifi",
                    "network": "ms-settings:network",
                    "sound": "ms-settings:sound",
                    "notifications": "ms-settings:notifications",
                    "power": "ms-settings:powersleep",
                    "battery": "ms-settings:batterysaver",
                    "storage": "ms-settings:storagesense",
                    "apps": "ms-settings:appsfeatures",
                    "personalization": "ms-settings:personalization",
                    "background": "ms-settings:personalization-background",
                    "colors": "ms-settings:colors",
                    "lockscreen": "ms-settings:lockscreen",
                    "taskbar": "ms-settings:taskbar",
                    "mouse": "ms-settings:mousetouchpad",
                    "keyboard": "ms-settings:keyboard",
                    "time": "ms-settings:dateandtime",
                    "language": "ms-settings:regionlanguage",
                    "about": "ms-settings:about",
                    "update": "ms-settings:windowsupdate",
                    "privacy": "ms-settings:privacy",
                    "accounts": "ms-settings:yourinfo",
                }
                uri = page_map.get(page.lower() if page else "", "ms-settings:")
                subprocess.Popen(f'start {uri}', shell=True)
            elif self.platform == "darwin":
                subprocess.Popen(["open", "-a", "System Preferences"])
            else:
                subprocess.Popen(["gnome-control-center"])
            
            page_msg = f" ({page})" if page else ""
            return ActionResult(success=True, message=f"Opened Settings{page_msg}")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open Settings: {e}")

    def open_run_dialog(self, **kwargs) -> ActionResult:
        """Open the Run dialog (Win+R)."""
        try:
            if self.platform == "windows":
                pyautogui.hotkey('win', 'r')
            return ActionResult(success=True, message="Opened Run dialog")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open Run dialog: {e}")

    def open_start_menu(self, **kwargs) -> ActionResult:
        """Open the Start Menu."""
        try:
            pyautogui.press('win')
            return ActionResult(success=True, message="Opened Start Menu")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open Start Menu: {e}")

    def open_file_explorer(self, path: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Open File Explorer.
        
        Args:
            path: Optional path to open. If None, opens default.
        """
        try:
            if self.platform == "windows":
                if path:
                    subprocess.Popen(f'explorer "{path}"', shell=True)
                else:
                    subprocess.Popen("explorer.exe")
            elif self.platform == "darwin":
                subprocess.Popen(["open", path or "."])
            else:
                subprocess.Popen(["xdg-open", path or "."])
            
            return ActionResult(success=True, message=f"Opened File Explorer{f' at {path}' if path else ''}")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open File Explorer: {e}")

    def open_control_panel(self, **kwargs) -> ActionResult:
        """Open Control Panel (Windows)."""
        try:
            if self.platform == "windows":
                subprocess.Popen("control", shell=True)
            return ActionResult(success=True, message="Opened Control Panel")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open Control Panel: {e}")

    def take_snip(self, **kwargs) -> ActionResult:
        """Open the Snipping Tool / screenshot tool."""
        try:
            if self.platform == "windows":
                pyautogui.hotkey('win', 'shift', 's')
            elif self.platform == "darwin":
                pyautogui.hotkey('command', 'shift', '4')
            else:
                subprocess.Popen(["gnome-screenshot", "-i"])
            return ActionResult(success=True, message="Opened snipping tool")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not open snipping tool: {e}")
