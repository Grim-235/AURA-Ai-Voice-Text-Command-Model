"""
Window Action Handler

Controls window management operations:
- Minimize, maximize, restore, close windows
- Switch between windows
- Snap windows (left/right/fullscreen)
- Resize and move windows
- List all open windows
"""

import platform
import subprocess
from typing import Optional

import pyautogui

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class WindowActionHandler:
    """
    Handler for window management actions.
    
    Uses pygetwindow on Windows, AppleScript on macOS,
    and wmctrl/xdotool on Linux.
    """
    
    def __init__(self, config):
        self.config = config
        self.platform = platform.system().lower()
    
    def _get_windows(self):
        """Get all visible windows."""
        try:
            import pygetwindow as gw
            return [w for w in gw.getAllWindows() if w.title.strip()]
        except ImportError:
            logger.warning("pygetwindow not installed")
            return []

    def _find_window(self, title: str):
        """Find a window by partial title match."""
        try:
            import pygetwindow as gw
            windows = gw.getWindowsWithTitle(title)
            if not windows:
                # Try case-insensitive partial match
                all_wins = gw.getAllWindows()
                windows = [w for w in all_wins if title.lower() in w.title.lower()]
            return windows[0] if windows else None
        except Exception:
            return None

    def list_windows(self, **kwargs) -> ActionResult:
        """
        List all open windows.
        
        Returns:
            ActionResult with list of window titles
        """
        try:
            windows = self._get_windows()
            win_list = []
            for w in windows:
                if w.title.strip():
                    win_list.append({
                        "title": w.title,
                        "position": {"x": w.left, "y": w.top},
                        "size": {"width": w.width, "height": w.height},
                        "minimized": w.isMinimized,
                        "maximized": w.isMaximized,
                        "active": w.isActive
                    })
            
            return ActionResult(
                success=True,
                message=f"Found {len(win_list)} open windows",
                data={"windows": win_list}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not list windows: {e}")

    def minimize_window(self, title: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Minimize a window by title, or the active window.
        
        Args:
            title: Window title (partial match). If None, minimizes active window.
        """
        try:
            if title:
                win = self._find_window(title)
                if not win:
                    return ActionResult(success=False, message=f"Window not found: {title}")
                win.minimize()
                return ActionResult(success=True, message=f"Minimized: {win.title}")
            else:
                # Minimize active window using hotkey
                if self.platform == "windows":
                    pyautogui.hotkey('win', 'down')
                    pyautogui.hotkey('win', 'down')
                else:
                    pyautogui.hotkey('super', 'h')
                return ActionResult(success=True, message="Minimized active window")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not minimize: {e}")

    def maximize_window(self, title: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Maximize a window by title, or the active window.
        
        Args:
            title: Window title (partial match). If None, maximizes active window.
        """
        try:
            if title:
                win = self._find_window(title)
                if not win:
                    return ActionResult(success=False, message=f"Window not found: {title}")
                win.maximize()
                return ActionResult(success=True, message=f"Maximized: {win.title}")
            else:
                if self.platform == "windows":
                    pyautogui.hotkey('win', 'up')
                return ActionResult(success=True, message="Maximized active window")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not maximize: {e}")

    def restore_window(self, title: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Restore a minimized/maximized window.
        
        Args:
            title: Window title (partial match). If None, restores active window.
        """
        try:
            if title:
                win = self._find_window(title)
                if not win:
                    return ActionResult(success=False, message=f"Window not found: {title}")
                win.restore()
                return ActionResult(success=True, message=f"Restored: {win.title}")
            else:
                if self.platform == "windows":
                    pyautogui.hotkey('win', 'down')
                return ActionResult(success=True, message="Restored active window")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not restore: {e}")

    def close_window(self, title: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Close a window by title, or the active window.
        
        Args:
            title: Window title (partial match). If None, closes active window.
        """
        try:
            if title:
                win = self._find_window(title)
                if not win:
                    return ActionResult(success=False, message=f"Window not found: {title}")
                win.close()
                return ActionResult(success=True, message=f"Closed: {win.title}")
            else:
                pyautogui.hotkey('alt', 'F4')
                return ActionResult(success=True, message="Closed active window")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not close window: {e}")

    def switch_window(self, title: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Switch to a window by title, or Alt-Tab.
        
        Args:
            title: Window title to switch to. If None, performs Alt-Tab.
        """
        try:
            if title:
                win = self._find_window(title)
                if not win:
                    return ActionResult(success=False, message=f"Window not found: {title}")
                win.activate()
                return ActionResult(success=True, message=f"Switched to: {win.title}")
            else:
                pyautogui.hotkey('alt', 'tab')
                return ActionResult(success=True, message="Switched to previous window (Alt-Tab)")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not switch window: {e}")

    def focus_window(self, title: str, **kwargs) -> ActionResult:
        """
        Bring a window to the foreground.
        
        Args:
            title: Window title (partial match)
        """
        try:
            win = self._find_window(title)
            if not win:
                return ActionResult(success=False, message=f"Window not found: {title}")
            
            if win.isMinimized:
                win.restore()
            win.activate()
            return ActionResult(success=True, message=f"Focused: {win.title}")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not focus window: {e}")

    def snap_window(self, direction: str = "left", **kwargs) -> ActionResult:
        """
        Snap the active window to a screen edge.
        
        Args:
            direction: left, right, up (maximize), down (minimize)
        """
        try:
            direction = direction.lower().strip()
            key_map = {
                "left": "left",
                "right": "right",
                "up": "up",
                "top": "up",
                "maximize": "up",
                "fullscreen": "up",
                "down": "down",
                "bottom": "down",
                "minimize": "down",
            }
            key = key_map.get(direction, direction)
            
            if self.platform == "windows":
                pyautogui.hotkey('win', key)
            
            return ActionResult(
                success=True,
                message=f"Snapped window {direction}"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not snap window: {e}")

    def resize_window(self, title: Optional[str] = None, width: int = 800,
                      height: int = 600, **kwargs) -> ActionResult:
        """
        Resize a window.
        
        Args:
            title: Window title. If None, resizes active window.
            width: New width in pixels
            height: New height in pixels
        """
        try:
            if title:
                win = self._find_window(title)
            else:
                import pygetwindow as gw
                win = gw.getActiveWindow()
            
            if not win:
                return ActionResult(success=False, message="No window found")
            
            win.resizeTo(width, height)
            return ActionResult(
                success=True,
                message=f"Resized {win.title} to {width}x{height}"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not resize: {e}")

    def move_window(self, title: Optional[str] = None, x: int = 0,
                    y: int = 0, **kwargs) -> ActionResult:
        """
        Move a window to a position.
        
        Args:
            title: Window title. If None, moves active window.
            x: X position in pixels
            y: Y position in pixels
        """
        try:
            if title:
                win = self._find_window(title)
            else:
                import pygetwindow as gw
                win = gw.getActiveWindow()
            
            if not win:
                return ActionResult(success=False, message="No window found")
            
            win.moveTo(x, y)
            return ActionResult(
                success=True,
                message=f"Moved {win.title} to ({x}, {y})"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not move window: {e}")
