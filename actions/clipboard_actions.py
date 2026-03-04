"""
Clipboard Action Handler

Manages clipboard operations:
- Copy text to clipboard
- Read clipboard contents
- Clear clipboard
"""

import platform
import subprocess
from typing import Optional

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class ClipboardActionHandler:
    """
    Handler for clipboard operations.
    
    Uses platform-native clipboard access.
    """
    
    def __init__(self, config):
        self.config = config
        self.platform = platform.system().lower()

    def copy_to_clipboard(self, text: str, **kwargs) -> ActionResult:
        """
        Copy text to the clipboard.
        
        Args:
            text: Text to copy
        """
        try:
            import pyperclip
            pyperclip.copy(text)
            preview = text[:80] + "..." if len(text) > 80 else text
            return ActionResult(
                success=True,
                message=f"Copied to clipboard: {preview}",
                data={"text": text, "length": len(text)}
            )
        except ImportError:
            # Fallback without pyperclip
            try:
                if self.platform == "windows":
                    process = subprocess.Popen(
                        ['clip'], stdin=subprocess.PIPE, shell=True
                    )
                    process.communicate(text.encode('utf-16le'))
                    return ActionResult(success=True, message=f"Copied to clipboard")
                elif self.platform == "darwin":
                    process = subprocess.Popen(
                        ['pbcopy'], stdin=subprocess.PIPE
                    )
                    process.communicate(text.encode('utf-8'))
                    return ActionResult(success=True, message=f"Copied to clipboard")
                else:
                    process = subprocess.Popen(
                        ['xclip', '-selection', 'clipboard'], stdin=subprocess.PIPE
                    )
                    process.communicate(text.encode('utf-8'))
                    return ActionResult(success=True, message=f"Copied to clipboard")
            except Exception as e:
                return ActionResult(success=False, message=f"Could not copy: {e}")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not copy to clipboard: {e}")

    def get_clipboard(self, **kwargs) -> ActionResult:
        """
        Read the current clipboard contents.
        
        Returns:
            ActionResult with clipboard text
        """
        try:
            import pyperclip
            text = pyperclip.paste()
            preview = text[:200] + "..." if len(text) > 200 else text
            return ActionResult(
                success=True,
                message=f"Clipboard contents: {preview}",
                data={"text": text, "length": len(text)}
            )
        except ImportError:
            try:
                if self.platform == "windows":
                    result = subprocess.run(
                        ['powershell', '-command', 'Get-Clipboard'],
                        capture_output=True, text=True
                    )
                    text = result.stdout.strip()
                elif self.platform == "darwin":
                    result = subprocess.run(['pbpaste'], capture_output=True, text=True)
                    text = result.stdout
                else:
                    result = subprocess.run(
                        ['xclip', '-selection', 'clipboard', '-o'],
                        capture_output=True, text=True
                    )
                    text = result.stdout
                
                return ActionResult(
                    success=True,
                    message=f"Clipboard: {text[:200]}",
                    data={"text": text}
                )
            except Exception as e:
                return ActionResult(success=False, message=f"Could not read clipboard: {e}")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not read clipboard: {e}")

    def clear_clipboard(self, **kwargs) -> ActionResult:
        """Clear the clipboard."""
        try:
            import pyperclip
            pyperclip.copy("")
            return ActionResult(success=True, message="Clipboard cleared")
        except ImportError:
            try:
                if self.platform == "windows":
                    subprocess.run(
                        ['powershell', '-command', 'Set-Clipboard -Value $null'],
                        capture_output=True
                    )
                elif self.platform == "darwin":
                    subprocess.run(['pbcopy'], input=b'', capture_output=True)
                else:
                    subprocess.run(
                        ['xclip', '-selection', 'clipboard'],
                        input=b'', capture_output=True
                    )
                return ActionResult(success=True, message="Clipboard cleared")
            except Exception as e:
                return ActionResult(success=False, message=f"Could not clear clipboard: {e}")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not clear clipboard: {e}")
