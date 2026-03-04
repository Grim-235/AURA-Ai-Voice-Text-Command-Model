"""
Command Parser Module

Parses LLM responses to extract structured commands and actions.
Handles various response formats and provides fallback parsing.
"""

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from utils.logger import get_logger

logger = get_logger(__name__)


class CommandType(Enum):
    """Types of commands that can be parsed."""
    ACTION = "action"           # Execute a system action
    QUERY = "query"             # Answer a knowledge question
    CONVERSATION = "conversation"  # Casual conversation
    CLARIFICATION = "clarification"  # Need more info
    PLAN = "plan"               # Multi-step plan
    ERROR = "error"             # Error in parsing


@dataclass
class ParsedCommand:
    """Structured parsed command from LLM response."""
    type: CommandType
    action: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    response: str = ""
    explanation: str = ""
    confidence: float = 1.0
    raw_text: str = ""
    plan_steps: List[Dict] = field(default_factory=list)


class CommandParser:
    """
    Parser for LLM responses to extract actionable commands.
    
    Handles multiple formats:
    - JSON structured responses
    - Natural language with embedded commands
    - Markdown code blocks
    
    Usage:
        parser = CommandParser()
        command = parser.parse(llm_response_text)
    """
    
    # Known action mappings for common commands
    ACTION_MAPPINGS = {
        # ---- Application control ----
        "open": "open_application",
        "launch": "open_application",
        "start": "open_application",
        "run": "open_application",
        "close": "close_application",
        "quit": "close_application",
        "exit": "close_application",
        "kill": "close_application",
        "list apps": "list_applications",
        "running apps": "list_applications",
        "installed apps": "detect_installed_apps",
        "find apps": "detect_installed_apps",
        
        # ---- File operations ----
        "create file": "create_file",
        "new file": "create_file",
        "make file": "create_file",
        "delete file": "delete_file",
        "remove file": "delete_file",
        "read file": "read_file",
        "write file": "write_file",
        "search files": "search_files",
        "find file": "search_files",
        "open folder": "open_directory",
        "list directory": "list_directory",
        "list folder": "list_directory",
        "move file": "move_file",
        "copy file": "copy_file",
        "create folder": "create_directory",
        "create directory": "create_directory",
        
        # ---- Web actions ----
        "search": "web_search",
        "google": "web_search",
        "browse": "open_url",
        "visit": "open_url",
        "go to": "open_url",
        "download": "download_file",
        "weather": "get_weather",
        "news": "get_news",
        
        # ---- System control ----
        "volume": "set_volume",
        "brightness": "set_brightness",
        "shutdown": "system_shutdown",
        "restart": "system_restart",
        "sleep": "system_sleep",
        "screenshot": "take_screenshot",
        "system info": "get_system_info",
        "battery": "get_battery_status",
        "disk info": "get_disk_info",
        "disk space": "get_disk_info",
        "empty trash": "empty_recycle_bin",
        "empty recycle bin": "empty_recycle_bin",
        
        # ---- Shell commands ----
        "run command": "execute_shell",
        "execute": "execute_shell",
        "terminal": "execute_shell",
        "command": "execute_shell",
        
        # ---- Window management ----
        "minimize": "minimize_window",
        "minimize window": "minimize_window",
        "maximize": "maximize_window",
        "maximize window": "maximize_window",
        "restore window": "restore_window",
        "close window": "close_window",
        "switch window": "switch_window",
        "alt tab": "switch_window",
        "focus window": "focus_window",
        "snap left": "snap_window",
        "snap right": "snap_window",
        "snap window": "snap_window",
        "resize window": "resize_window",
        "move window": "move_window",
        "list windows": "list_windows",
        
        # ---- Media controls ----
        "play": "media_play_pause",
        "pause": "media_play_pause",
        "play pause": "media_play_pause",
        "next track": "media_next",
        "next song": "media_next",
        "skip": "media_next",
        "previous track": "media_previous",
        "previous song": "media_previous",
        "stop music": "media_stop",
        "stop media": "media_stop",
        "mute": "media_mute",
        "unmute": "media_mute",
        "volume up": "volume_up",
        "turn up volume": "volume_up",
        "louder": "volume_up",
        "volume down": "volume_down",
        "turn down volume": "volume_down",
        "quieter": "volume_down",
        
        # ---- Keyboard shortcuts ----
        "type": "type_text",
        "hotkey": "hotkey",
        "shortcut": "hotkey",
        "press": "press_key",
        "lock": "lock_screen",
        "lock screen": "lock_screen",
        "lock computer": "lock_screen",
        "show desktop": "show_desktop",
        "task manager": "open_task_manager",
        "settings": "open_settings",
        "open settings": "open_settings",
        "control panel": "open_control_panel",
        "open control panel": "open_control_panel",
        "run dialog": "open_run_dialog",
        "start menu": "open_start_menu",
        "file explorer": "open_file_explorer",
        "snip": "take_snip",
        "snipping tool": "take_snip",
        
        # ---- Clipboard ----
        "copy": "copy_to_clipboard",
        "copy to clipboard": "copy_to_clipboard",
        "paste": "get_clipboard",
        "get clipboard": "get_clipboard",
        "read clipboard": "get_clipboard",
        "clipboard": "get_clipboard",
        "clear clipboard": "clear_clipboard",
        
        # ---- Network ----
        "ip address": "get_ip_address",
        "my ip": "get_ip_address",
        "what's my ip": "get_ip_address",
        "check internet": "check_internet",
        "internet status": "check_internet",
        "wifi": "wifi_status",
        "wifi status": "wifi_status",
        "toggle wifi": "toggle_wifi",
        "turn on wifi": "toggle_wifi",
        "turn off wifi": "toggle_wifi",
        "wifi networks": "list_wifi_networks",
        "scan wifi": "list_wifi_networks",
        "ping": "ping",
        "speed test": "speedtest",
        "speedtest": "speedtest",
        "internet speed": "speedtest",
        
        # ---- Automation ----
        "click": "click_at",
        "move mouse": "move_mouse",
        "mouse position": "get_mouse_position",
        "scroll": "scroll",
        "scroll up": "scroll",
        "scroll down": "scroll",
        "drag": "drag_to",
        "right click": "right_click",
        "double click": "double_click",
        "screen size": "get_screen_size",
        "resolution": "get_screen_size",
        
        # ---- Timers & Reminders ----
        "remind": "set_reminder",
        "reminder": "set_reminder",
        "set reminder": "set_reminder",
        "timer": "set_timer",
        "set timer": "set_timer",
        "countdown": "set_timer",
        "cancel timer": "cancel_timer",
        "notification": "notify",
        "notify": "notify",
        
        # ---- Screen ----
        "screen text": "screen_ocr",
        "read screen": "screen_ocr",
        "ocr": "screen_ocr",
    }
    
    def __init__(self):
        """Initialize command parser."""
        self._code_block_pattern = re.compile(
            r'```(?:json)?\s*([\s\S]*?)```',
            re.DOTALL
        )
    
    def parse(self, llm_response: str) -> ParsedCommand:
        """
        Parse LLM response to extract structured command.
        
        Args:
            llm_response: Raw text response from LLM
            
        Returns:
            ParsedCommand object
        """
        raw_text = llm_response.strip()
        
        # Try JSON parsing first
        json_result = self._try_parse_json(raw_text)
        if json_result:
            return json_result
        
        # Try extracting JSON from code blocks
        code_block_result = self._try_parse_code_block(raw_text)
        if code_block_result:
            return code_block_result
        
        # Fall back to natural language parsing
        nl_result = self._parse_natural_language(raw_text)
        if nl_result:
            return nl_result
        
        # Default: treat as conversation
        return ParsedCommand(
            type=CommandType.CONVERSATION,
            response=raw_text,
            raw_text=raw_text
        )
    
    def _extract_json_string(self, text: str) -> Optional[str]:
        """
        Extract a complete JSON object from text by counting braces.
        Handles nested objects like {"parameters": {"target": "chrome"}}.
        """
        start = text.find('{')
        if start == -1:
            return None
        
        depth = 0
        in_string = False
        escape_next = False
        
        for i in range(start, len(text)):
            c = text[i]
            
            if escape_next:
                escape_next = False
                continue
            
            if c == '\\':
                escape_next = True
                continue
            
            if c == '"':
                in_string = not in_string
                continue
            
            if in_string:
                continue
            
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        
        return None
    
    def _try_parse_json(self, text: str) -> Optional[ParsedCommand]:
        """Try to parse response as JSON."""
        try:
            # First, try parsing the entire text as JSON
            data = json.loads(text)
            return self._create_parsed_command(data, text)
        except (json.JSONDecodeError, TypeError):
            pass
        
        # Extract JSON using brace-counting (handles nested objects)
        json_str = self._extract_json_string(text)
        if json_str:
            try:
                data = json.loads(json_str)
                if isinstance(data, dict) and "type" in data:
                    return self._create_parsed_command(data, text)
            except json.JSONDecodeError:
                pass
        
        return None
    
    def _try_parse_code_block(self, text: str) -> Optional[ParsedCommand]:
        """Try to extract JSON from markdown code blocks."""
        match = self._code_block_pattern.search(text)
        if match:
            code_content = match.group(1).strip()
            try:
                data = json.loads(code_content)
                return self._create_parsed_command(data, text)
            except json.JSONDecodeError:
                pass
        return None
    
    def _create_parsed_command(self, data: Dict, raw_text: str) -> ParsedCommand:
        """Create ParsedCommand from JSON data."""
        cmd_type = data.get("type", "conversation").lower()
        
        if cmd_type == "action":
            return ParsedCommand(
                type=CommandType.ACTION,
                action=data.get("action"),
                parameters=data.get("parameters", {}),
                explanation=data.get("explanation", ""),
                response=data.get("response", ""),
                confidence=data.get("confidence", 1.0),
                raw_text=raw_text
            )
        
        elif cmd_type == "query":
            return ParsedCommand(
                type=CommandType.QUERY,
                response=data.get("response", ""),
                explanation=data.get("explanation", ""),
                raw_text=raw_text
            )
        
        elif cmd_type == "clarification":
            return ParsedCommand(
                type=CommandType.CLARIFICATION,
                response=data.get("question", data.get("response", "")),
                raw_text=raw_text
            )
        
        elif cmd_type == "plan":
            return ParsedCommand(
                type=CommandType.PLAN,
                plan_steps=data.get("steps", []),
                explanation=data.get("explanation", ""),
                raw_text=raw_text
            )
        
        else:
            return ParsedCommand(
                type=CommandType.CONVERSATION,
                response=data.get("response", raw_text),
                raw_text=raw_text
            )
    
    def _parse_natural_language(self, text: str) -> Optional[ParsedCommand]:
        """
        Parse natural language for embedded commands.
        
        Uses pattern matching to detect action intents.
        """
        text_lower = text.lower()
        
        # Check for action patterns
        for pattern, action in self.ACTION_MAPPINGS.items():
            if pattern in text_lower:
                # Extract target (what to act on)
                target = self._extract_target(text, pattern)
                
                return ParsedCommand(
                    type=CommandType.ACTION,
                    action=action,
                    parameters={"target": target, "original_text": text},
                    response=text,
                    confidence=0.7,
                    raw_text=text
                )
        
        # Check for question patterns
        question_patterns = ["what is", "how do", "why is", "when", "where", "who", "can you explain"]
        if any(p in text_lower for p in question_patterns):
            return ParsedCommand(
                type=CommandType.QUERY,
                response=text,
                raw_text=text
            )
        
        return None
    
    def _extract_target(self, text: str, pattern: str) -> str:
        """
        Extract the target of an action from text.
        
        Args:
            text: Full user text
            pattern: Matched action pattern
            
        Returns:
            Extracted target
        """
        # Simple extraction: get text after the pattern
        pattern_idx = text.lower().find(pattern)
        if pattern_idx >= 0:
            after_pattern = text[pattern_idx + len(pattern):].strip()
            # Remove common stop words
            stop_words = ["the", "a", "an", "my", "please", "for me"]
            for word in stop_words:
                if after_pattern.lower().startswith(word + " "):
                    after_pattern = after_pattern[len(word):].strip()
            return after_pattern
        
        return ""
    
    def parse_shell_command(self, text: str) -> Optional[str]:
        """
        Extract shell command from natural language.
        
        Args:
            text: User input
            
        Returns:
            Shell command string or None
        """
        # Common command patterns
        patterns = [
            r'run\s+(?:the\s+)?(?:command\s+)?["\']?(.+?)["\']?$',
            r'execute\s+(?:the\s+)?(?:command\s+)?["\']?(.+?)["\']?$',
            r'type\s+["\']?(.+?)["\']?(?:\s+in\s+(?:the\s+)?terminal)?$',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def parse_application_name(self, text: str) -> Optional[str]:
        """
        Extract application name from text.
        
        Args:
            text: User input
            
        Returns:
            Application name or None
        """
        patterns = [
            r'open\s+(?:the\s+)?(.+?)(?:\s+app)?(?:\s+application)?$',
            r'launch\s+(?:the\s+)?(.+?)(?:\s+app)?(?:\s+application)?$',
            r'start\s+(?:the\s+)?(.+?)(?:\s+app)?(?:\s+application)?$',
            r'close\s+(?:the\s+)?(.+?)(?:\s+app)?(?:\s+application)?$',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def parse_file_path(self, text: str) -> Optional[str]:
        """
        Extract file path from text.
        
        Args:
            text: User input
            
        Returns:
            File path or None
        """
        # Match common path patterns
        patterns = [
            r'["\'](.+?\.[a-zA-Z0-9]+)["\']',
            r'(?:file|folder|directory)\s+(?:at\s+)?["\']?(.+?)["\']?(?:\s|$)',
            r'~/[^\s]+',
            r'/[^\s]+',
            r'[A-Za-z]:\\[^\s]+',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(0) if pattern.startswith('~') or pattern.startswith('/') or pattern.startswith('[A-Za-z]') else match.group(1)
        
        return None
    
    def parse_url(self, text: str) -> Optional[str]:
        """
        Extract URL from text.
        
        Args:
            text: User input
            
        Returns:
            URL or None
        """
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        match = re.search(url_pattern, text)
        if match:
            return match.group(0)
        
        # Also match domain names
        domain_pattern = r'(?:go to |visit |open |browse )?(?:www\.)?([a-zA-Z0-9-]+\.(?:com|org|net|io|edu|gov))'
        match = re.search(domain_pattern, text, re.IGNORECASE)
        if match:
            return f"https://{match.group(1)}"
        
        return None
    
    def validate_command(self, command: ParsedCommand) -> tuple[bool, str]:
        """
        Validate a parsed command for safety.
        
        Args:
            command: Parsed command to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if command.type == CommandType.ACTION:
            if not command.action:
                return False, "Action type not specified"
            
            # Check for dangerous actions
            dangerous_actions = ["delete_file", "execute_shell", "system_shutdown", "format"]
            if command.action in dangerous_actions:
                return False, f"Action '{command.action}' requires confirmation"
            
            # Validate parameters
            if command.action == "execute_shell":
                cmd = command.parameters.get("command", "")
                dangerous_patterns = ["rm -rf", "format", "del /f /s", "rd /s"]
                if any(p in cmd.lower() for p in dangerous_patterns):
                    return False, "Potentially dangerous command detected"
        
        return True, ""
    
    def format_for_display(self, command: ParsedCommand) -> str:
        """
        Format a parsed command for user display.
        
        Args:
            command: Parsed command
            
        Returns:
            Formatted string
        """
        if command.type == CommandType.ACTION:
            params_str = ", ".join([f"{k}={v}" for k, v in command.parameters.items()])
            return f"Action: {command.action}({params_str})"
        
        elif command.type == CommandType.PLAN:
            steps = "\n".join([f"  {i+1}. {step.get('description', step.get('action', 'Unknown'))}" 
                             for i, step in enumerate(command.plan_steps)])
            return f"Plan:\n{steps}"
        
        else:
            return command.response[:100] + "..." if len(command.response) > 100 else command.response