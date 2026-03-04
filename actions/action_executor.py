"""
Action Executor Module

Central dispatcher for all system actions. Routes commands to appropriate
handlers and manages execution with safety checks and error handling.
"""

import platform
import time
from typing import Any, Callable, Dict, List, Optional

from core.config import ActionsConfig
from utils.logger import get_logger

from .models import ActionResult
from .file_actions import FileActionHandler
from .system_actions import SystemActionHandler
from .web_actions import WebActionHandler
from .window_actions import WindowActionHandler
from .media_actions import MediaActionHandler
from .clipboard_actions import ClipboardActionHandler
from .network_actions import NetworkActionHandler
from .automation_actions import AutomationActionHandler

logger = get_logger(__name__)


class ActionExecutor:
    """
    Central action executor for AURA.
    
    Routes action commands to appropriate handlers with:
    - Safety validation
    - Execution tracking
    - Error handling
    - Result formatting
    
    Usage:
        executor = ActionExecutor(config)
        result = executor.execute("open_application", {"target": "chrome"})
    """
    
    def __init__(self, config: ActionsConfig):
        """
        Initialize action executor.
        
        Args:
            config: Actions configuration
        """
        self.config = config
        self.platform = platform.system().lower()
        
        # Initialize action handlers
        self._handlers = {
            "system": SystemActionHandler(config),
            "file": FileActionHandler(config),
            "web": WebActionHandler(config),
            "window": WindowActionHandler(config),
            "media": MediaActionHandler(config),
            "clipboard": ClipboardActionHandler(config),
            "network": NetworkActionHandler(config),
            "automation": AutomationActionHandler(config),
        }
        
        # Action registry
        self._action_registry: Dict[str, Callable] = {}
        self._build_action_registry()
        
        # Execution history
        self._history: List[Dict] = []
        self._max_history = 100
        
        logger.info(f"ActionExecutor initialized on {self.platform} with {len(self._action_registry)} actions")
    
    def _build_action_registry(self):
        """Build registry mapping action names to handler methods."""
        # System actions
        system = self._handlers["system"]
        self._action_registry.update({
            "open_application": system.open_application,
            "close_application": system.close_application,
            "list_applications": system.list_applications,
            "set_volume": system.set_volume,
            "set_brightness": system.set_brightness,
            "system_shutdown": system.system_shutdown,
            "system_restart": system.system_restart,
            "system_sleep": system.system_sleep,
            "take_screenshot": system.take_screenshot,
            "execute_shell": system.execute_shell,
            "get_system_info": system.get_system_info,
            "detect_installed_apps": system.detect_installed_apps,
            "empty_recycle_bin": system.empty_recycle_bin,
            "get_battery_status": system.get_battery_status,
            "get_disk_info": system.get_disk_info,
        })
        
        # File actions
        file_handler = self._handlers["file"]
        self._action_registry.update({
            "create_file": file_handler.create_file,
            "delete_file": file_handler.delete_file,
            "read_file": file_handler.read_file,
            "write_file": file_handler.write_file,
            "search_files": file_handler.search_files,
            "open_directory": file_handler.open_directory,
            "create_directory": file_handler.create_directory,
            "move_file": file_handler.move_file,
            "copy_file": file_handler.copy_file,
            "list_directory": file_handler.list_directory,
        })
        
        # Web actions
        web = self._handlers["web"]
        self._action_registry.update({
            "web_search": web.web_search,
            "open_url": web.open_url,
            "download_file": web.download_file,
            "get_weather": web.get_weather,
            "get_news": web.get_news,
        })
        
        # Window management actions
        window = self._handlers["window"]
        self._action_registry.update({
            "list_windows": window.list_windows,
            "minimize_window": window.minimize_window,
            "maximize_window": window.maximize_window,
            "restore_window": window.restore_window,
            "close_window": window.close_window,
            "switch_window": window.switch_window,
            "focus_window": window.focus_window,
            "snap_window": window.snap_window,
            "resize_window": window.resize_window,
            "move_window": window.move_window,
        })
        
        # Media & keyboard actions
        media = self._handlers["media"]
        self._action_registry.update({
            "media_play_pause": media.media_play_pause,
            "media_next": media.media_next,
            "media_previous": media.media_previous,
            "media_stop": media.media_stop,
            "media_mute": media.media_mute,
            "volume_up": media.volume_up,
            "volume_down": media.volume_down,
            "type_text": media.type_text,
            "hotkey": media.hotkey,
            "press_key": media.press_key,
            "lock_screen": media.lock_screen,
            "show_desktop": media.show_desktop,
            "open_task_manager": media.open_task_manager,
            "open_settings": media.open_settings,
            "open_run_dialog": media.open_run_dialog,
            "open_start_menu": media.open_start_menu,
            "open_file_explorer": media.open_file_explorer,
            "open_control_panel": media.open_control_panel,
            "take_snip": media.take_snip,
        })
        
        # Clipboard actions
        clipboard = self._handlers["clipboard"]
        self._action_registry.update({
            "copy_to_clipboard": clipboard.copy_to_clipboard,
            "get_clipboard": clipboard.get_clipboard,
            "clear_clipboard": clipboard.clear_clipboard,
        })
        
        # Network actions
        network = self._handlers["network"]
        self._action_registry.update({
            "get_ip_address": network.get_ip_address,
            "check_internet": network.check_internet,
            "wifi_status": network.wifi_status,
            "toggle_wifi": network.toggle_wifi,
            "list_wifi_networks": network.list_wifi_networks,
            "ping": network.ping,
            "speedtest": network.speedtest,
        })
        
        # Automation actions
        automation = self._handlers["automation"]
        self._action_registry.update({
            "click_at": automation.click_at,
            "move_mouse": automation.move_mouse,
            "get_mouse_position": automation.get_mouse_position,
            "scroll": automation.scroll,
            "drag_to": automation.drag_to,
            "right_click": automation.right_click,
            "double_click": automation.double_click,
            "get_screen_size": automation.get_screen_size,
            "get_pixel_color": automation.get_pixel_color,
            "set_timer": automation.set_timer,
            "set_reminder": automation.set_reminder,
            "cancel_timer": automation.cancel_timer,
            "screen_ocr": automation.screen_ocr,
            "notify": automation.notify,
        })
    
    def execute(self, action_name: str, parameters: Dict[str, Any]) -> ActionResult:
        """
        Execute an action with given parameters.
        
        Args:
            action_name: Name of the action to execute
            parameters: Action parameters
            
        Returns:
            ActionResult with success status and message
        """
        start_time = time.time()
        
        logger.info(f"Executing action: {action_name} with params: {parameters}")
        
        # Validate action
        if action_name not in self._action_registry:
            return ActionResult(
                success=False,
                message=f"Unknown action: {action_name}",
                execution_time=time.time() - start_time,
                action_type=action_name
            )
        
        # Check if action requires confirmation
        if self._requires_confirmation(action_name):
            # Return pending result - confirmation handled by caller
            return ActionResult(
                success=False,
                message=f"Action '{action_name}' requires user confirmation",
                data={"requires_confirmation": True},
                execution_time=0,
                action_type=action_name
            )
        
        # Execute action
        try:
            handler = self._action_registry[action_name]
            result = handler(**parameters)
            
            execution_time = time.time() - start_time
            
            # Format result
            if isinstance(result, ActionResult):
                action_result = result
            elif isinstance(result, dict):
                action_result = ActionResult(
                    success=result.get("success", True),
                    message=result.get("message", "Action completed"),
                    data=result.get("data", {}),
                    execution_time=execution_time,
                    action_type=action_name
                )
            elif isinstance(result, bool):
                action_result = ActionResult(
                    success=result,
                    message="Success" if result else "Failed",
                    execution_time=execution_time,
                    action_type=action_name
                )
            else:
                action_result = ActionResult(
                    success=True,
                    message=str(result),
                    execution_time=execution_time,
                    action_type=action_name
                )
            
            # Record in history
            self._record_execution(action_name, parameters, action_result)
            
            return action_result
            
        except Exception as e:
            logger.exception(f"Action execution failed: {action_name}")
            execution_time = time.time() - start_time
            
            return ActionResult(
                success=False,
                message=f"Error executing {action_name}: {str(e)}",
                execution_time=execution_time,
                action_type=action_name
            )
    
    def _requires_confirmation(self, action_name: str) -> bool:
        """Check if action requires user confirmation."""
        dangerous_actions = self.config.blocked_commands or [
            "delete_file", "system_shutdown", "system_restart",
            "execute_shell", "format"
        ]
        return action_name in dangerous_actions
    
    def _record_execution(self, action_name: str, parameters: Dict, result: ActionResult):
        """Record action execution in history."""
        self._history.append({
            "timestamp": time.time(),
            "action": action_name,
            "parameters": parameters,
            "result": result.to_dict()
        })
        
        # Trim history if needed
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
    
    def get_history(self, limit: int = 10) -> List[Dict]:
        """
        Get recent action execution history.
        
        Args:
            limit: Maximum number of entries to return
            
        Returns:
            List of execution records
        """
        return self._history[-limit:]
    
    def clear_history(self):
        """Clear execution history."""
        self._history.clear()
        logger.info("Action history cleared")
    
    def list_actions(self) -> List[Dict[str, str]]:
        """
        List all available actions.
        
        Returns:
            List of action info dictionaries
        """
        actions = []
        for name, handler in self._action_registry.items():
            actions.append({
                "name": name,
                "description": handler.__doc__ or "No description",
                "category": self._get_action_category(name)
            })
        return sorted(actions, key=lambda x: x["name"])
    
    def _get_action_category(self, action_name: str) -> str:
        """Get category for an action."""
        system_actions = ["open_application", "close_application", "set_volume", 
                         "set_brightness", "system_shutdown", "system_restart", 
                         "system_sleep", "take_screenshot", "execute_shell"]
        file_actions = ["create_file", "delete_file", "read_file", "write_file",
                       "search_files", "open_directory", "create_directory",
                       "move_file", "copy_file"]
        web_actions = ["web_search", "open_url", "download_file", "get_weather", "get_news"]
        
        if action_name in system_actions:
            return "system"
        elif action_name in file_actions:
            return "file"
        elif action_name in web_actions:
            return "web"
        return "other"
    
    def register_custom_action(self, name: str, handler: Callable):
        """
        Register a custom action handler.
        
        Args:
            name: Action name
            handler: Callable that executes the action
        """
        self._action_registry[name] = handler
        logger.info(f"Custom action registered: {name}")
    
    def execute_plan(self, steps: List[Dict[str, Any]]) -> List[ActionResult]:
        """
        Execute a multi-step action plan.
        
        Args:
            steps: List of step dictionaries with 'action' and 'parameters'
            
        Returns:
            List of action results
        """
        results = []
        
        for i, step in enumerate(steps):
            logger.info(f"Executing plan step {i+1}/{len(steps)}")
            
            action_name = step.get("action")
            parameters = step.get("parameters", {})
            
            result = self.execute(action_name, parameters)
            results.append(result)
            
            # Stop on failure if specified
            if not result.success and step.get("stop_on_failure", True):
                logger.warning(f"Plan step {i+1} failed, stopping plan execution")
                break
        
        return results