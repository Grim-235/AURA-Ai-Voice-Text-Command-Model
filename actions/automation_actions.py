"""
Automation Action Handler

Handles mouse/keyboard automation and scheduled tasks:
- Mouse click, move, scroll
- Timer and reminder
- Scheduled commands
- Screen OCR (if available)
"""

import platform
import subprocess
import threading
import time
from typing import Optional

import pyautogui

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class AutomationActionHandler:
    """
    Handler for automation, mouse control, and scheduling.
    """
    
    def __init__(self, config):
        self.config = config
        self.platform = platform.system().lower()
        self._timers = {}
        self._reminders = {}

    # =========================================================================
    # Mouse Automation
    # =========================================================================

    def click_at(self, x: int, y: int, button: str = "left",
                 clicks: int = 1, **kwargs) -> ActionResult:
        """
        Click at screen coordinates.
        
        Args:
            x: X coordinate
            y: Y coordinate
            button: 'left', 'right', or 'middle'
            clicks: Number of clicks (2 for double-click)
        """
        try:
            pyautogui.click(x, y, clicks=clicks, button=button)
            return ActionResult(
                success=True,
                message=f"Clicked at ({x}, {y}) [{button}, {clicks}x]"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Click failed: {e}")

    def move_mouse(self, x: int, y: int, duration: float = 0.3, **kwargs) -> ActionResult:
        """
        Move mouse to position.
        
        Args:
            x: X coordinate
            y: Y coordinate
            duration: Movement duration in seconds
        """
        try:
            pyautogui.moveTo(x, y, duration=duration)
            return ActionResult(success=True, message=f"Moved mouse to ({x}, {y})")
        except Exception as e:
            return ActionResult(success=False, message=f"Mouse move failed: {e}")

    def get_mouse_position(self, **kwargs) -> ActionResult:
        """Get current mouse position."""
        try:
            pos = pyautogui.position()
            return ActionResult(
                success=True,
                message=f"Mouse at ({pos.x}, {pos.y})",
                data={"x": pos.x, "y": pos.y}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get position: {e}")

    def scroll(self, direction: str = "down", amount: int = 3, **kwargs) -> ActionResult:
        """
        Scroll the mouse wheel.
        
        Args:
            direction: 'up' or 'down'
            amount: Number of scroll increments
        """
        try:
            scroll_amount = amount if direction.lower() == "up" else -amount
            pyautogui.scroll(scroll_amount)
            return ActionResult(
                success=True,
                message=f"Scrolled {direction} by {amount}"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Scroll failed: {e}")

    def drag_to(self, x: int, y: int, duration: float = 0.5,
                button: str = "left", **kwargs) -> ActionResult:
        """
        Drag from current position to target.
        
        Args:
            x: Target X coordinate
            y: Target Y coordinate
            duration: Drag duration in seconds
            button: Mouse button to hold
        """
        try:
            pyautogui.dragTo(x, y, duration=duration, button=button)
            return ActionResult(success=True, message=f"Dragged to ({x}, {y})")
        except Exception as e:
            return ActionResult(success=False, message=f"Drag failed: {e}")

    def right_click(self, x: Optional[int] = None, y: Optional[int] = None,
                    **kwargs) -> ActionResult:
        """
        Right-click at position or current location.
        
        Args:
            x: X coordinate (optional, uses current position if not set)
            y: Y coordinate (optional)
        """
        try:
            if x is not None and y is not None:
                pyautogui.rightClick(x, y)
                return ActionResult(success=True, message=f"Right-clicked at ({x}, {y})")
            else:
                pyautogui.rightClick()
                return ActionResult(success=True, message="Right-clicked at current position")
        except Exception as e:
            return ActionResult(success=False, message=f"Right-click failed: {e}")

    def double_click(self, x: Optional[int] = None, y: Optional[int] = None,
                     **kwargs) -> ActionResult:
        """
        Double-click at position or current location.
        
        Args:
            x: X coordinate (optional)
            y: Y coordinate (optional)
        """
        try:
            if x is not None and y is not None:
                pyautogui.doubleClick(x, y)
                return ActionResult(success=True, message=f"Double-clicked at ({x}, {y})")
            else:
                pyautogui.doubleClick()
                return ActionResult(success=True, message="Double-clicked at current position")
        except Exception as e:
            return ActionResult(success=False, message=f"Double-click failed: {e}")

    # =========================================================================
    # Screen Info
    # =========================================================================

    def get_screen_size(self, **kwargs) -> ActionResult:
        """Get screen resolution."""
        try:
            size = pyautogui.size()
            return ActionResult(
                success=True,
                message=f"Screen resolution: {size.width}x{size.height}",
                data={"width": size.width, "height": size.height}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get screen size: {e}")

    def get_pixel_color(self, x: int, y: int, **kwargs) -> ActionResult:
        """
        Get the color of a pixel at coordinates.
        
        Args:
            x: X coordinate
            y: Y coordinate
        """
        try:
            color = pyautogui.pixel(x, y)
            hex_color = '#{:02x}{:02x}{:02x}'.format(*color)
            return ActionResult(
                success=True,
                message=f"Pixel at ({x},{y}): RGB{color} ({hex_color})",
                data={"r": color[0], "g": color[1], "b": color[2], "hex": hex_color}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get pixel color: {e}")

    # =========================================================================
    # Timers & Reminders
    # =========================================================================

    def set_timer(self, seconds: int, message: str = "Timer finished!",
                  **kwargs) -> ActionResult:
        """
        Set a countdown timer.
        
        Args:
            seconds: Duration in seconds
            message: Message to show when timer finishes
        """
        try:
            timer_id = f"timer_{int(time.time())}"
            
            def _timer_callback():
                logger.info(f"Timer finished: {message}")
                # Show notification
                self._show_notification("AURA Timer", message)
                if timer_id in self._timers:
                    del self._timers[timer_id]
            
            timer = threading.Timer(seconds, _timer_callback)
            timer.daemon = True
            timer.start()
            
            self._timers[timer_id] = {
                "timer": timer,
                "seconds": seconds,
                "message": message,
                "start_time": time.time()
            }
            
            mins, secs = divmod(seconds, 60)
            hours, mins = divmod(mins, 60)
            time_str = f"{hours}h {mins}m {secs}s" if hours else f"{mins}m {secs}s" if mins else f"{secs}s"
            
            return ActionResult(
                success=True,
                message=f"Timer set for {time_str}: {message}",
                data={"timer_id": timer_id, "seconds": seconds}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not set timer: {e}")

    def set_reminder(self, seconds: int, message: str, **kwargs) -> ActionResult:
        """
        Set a reminder that shows a notification after a delay.
        
        Args:
            seconds: Delay in seconds
            message: Reminder message
        """
        try:
            reminder_id = f"reminder_{int(time.time())}"
            
            def _reminder_callback():
                self._show_notification("AURA Reminder", message)
                if reminder_id in self._reminders:
                    del self._reminders[reminder_id]
            
            timer = threading.Timer(seconds, _reminder_callback)
            timer.daemon = True
            timer.start()
            
            self._reminders[reminder_id] = {
                "timer": timer,
                "seconds": seconds,
                "message": message
            }
            
            mins, secs = divmod(seconds, 60)
            time_str = f"{mins}m {secs}s" if mins else f"{secs}s"
            
            return ActionResult(
                success=True,
                message=f"Reminder set for {time_str}: {message}",
                data={"reminder_id": reminder_id}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not set reminder: {e}")

    def cancel_timer(self, timer_id: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Cancel a timer or all timers.
        
        Args:
            timer_id: Specific timer ID, or None to cancel all
        """
        try:
            if timer_id:
                if timer_id in self._timers:
                    self._timers[timer_id]["timer"].cancel()
                    del self._timers[timer_id]
                    return ActionResult(success=True, message=f"Timer {timer_id} cancelled")
                return ActionResult(success=False, message=f"Timer not found: {timer_id}")
            else:
                count = len(self._timers)
                for tid, tdata in self._timers.items():
                    tdata["timer"].cancel()
                self._timers.clear()
                return ActionResult(success=True, message=f"Cancelled {count} timer(s)")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not cancel timer: {e}")

    def _show_notification(self, title: str, message: str):
        """Show a system notification."""
        try:
            if self.platform == "windows":
                try:
                    from win10toast import ToastNotifier
                    toaster = ToastNotifier()
                    toaster.show_toast(title, message, duration=5, threaded=True)
                except ImportError:
                    # Fallback: PowerShell notification
                    ps_script = f"""
                    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
                    $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
                    $text = $template.GetElementsByTagName('text')
                    $text.Item(0).AppendChild($template.CreateTextNode('{title}')) > $null
                    $text.Item(1).AppendChild($template.CreateTextNode('{message}')) > $null
                    $toast = [Windows.UI.Notifications.ToastNotification]::new($template)
                    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('AURA').Show($toast)
                    """
                    subprocess.Popen(
                        ['powershell', '-command', ps_script],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
            elif self.platform == "darwin":
                subprocess.Popen([
                    'osascript', '-e',
                    f'display notification "{message}" with title "{title}"'
                ])
            else:
                subprocess.Popen(['notify-send', title, message])
        except Exception as e:
            logger.error(f"Notification failed: {e}")

    # =========================================================================
    # Screen OCR (optional)
    # =========================================================================

    def screen_ocr(self, x: Optional[int] = None, y: Optional[int] = None,
                   width: Optional[int] = None, height: Optional[int] = None,
                   **kwargs) -> ActionResult:
        """
        Read text from screen using OCR (requires Tesseract).
        
        Args:
            x: Region X (optional, full screen if not set)
            y: Region Y
            width: Region width
            height: Region height
        """
        try:
            import pytesseract
            from PIL import Image
            
            if x is not None and y is not None and width and height:
                screenshot = pyautogui.screenshot(region=(x, y, width, height))
            else:
                screenshot = pyautogui.screenshot()
            
            text = pytesseract.image_to_string(screenshot)
            
            return ActionResult(
                success=True,
                message=f"OCR result ({len(text)} chars): {text[:200]}...",
                data={"text": text}
            )
        except ImportError:
            return ActionResult(
                success=False,
                message="OCR requires 'pytesseract' and Tesseract OCR installed"
            )
        except Exception as e:
            return ActionResult(success=False, message=f"OCR failed: {e}")

    def notify(self, title: str = "AURA", message: str = "", **kwargs) -> ActionResult:
        """
        Show a system notification.
        
        Args:
            title: Notification title
            message: Notification message
        """
        try:
            self._show_notification(title, message)
            return ActionResult(success=True, message=f"Notification sent: {message[:80]}")
        except Exception as e:
            return ActionResult(success=False, message=f"Notification failed: {e}")
