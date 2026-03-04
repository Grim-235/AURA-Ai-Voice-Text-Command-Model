"""
LLM Agent Module

Handles communication with Large Language Models for reasoning,
command interpretation, and response generation.

Supports multiple providers:
- Ollama (local)
- OpenAI API
- Anthropic Claude
"""

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from rich.console import Console

from core.config import LLMConfig
from utils.logger import get_logger

console = Console()
logger = get_logger(__name__)


@dataclass
class LLMResponse:
    """Structured response from LLM."""
    text: str
    usage: Dict[str, int]
    latency: float
    model: str


class BaseLLMProvider(ABC):
    """Abstract base class for LLM providers."""
    
    @abstractmethod
    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> LLMResponse:
        """Generate response from LLM."""
        pass
    
    @abstractmethod
    def chat(self, messages: List[Dict[str, str]]) -> LLMResponse:
        """Generate response from chat messages."""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is available."""
        pass


class OllamaProvider(BaseLLMProvider):
    """
    Ollama Local LLM Provider
    
    Runs models locally via Ollama API.
    """
    
    SYSTEM_PROMPT = """You are AURA, a powerful AI desktop assistant with FULL system control.
You can control virtually every aspect of the user's computer through natural language commands.

AVAILABLE ACTIONS (use exact action names in JSON):

📱 APPLICATIONS:
  open_application(target) | close_application(target) | list_applications()
  detect_installed_apps(query?)

📁 FILES:
  create_file(path, content?) | delete_file(path) | read_file(path) | write_file(path, content, append?)
  search_files(pattern, directory?) | move_file(source, dest) | copy_file(source, dest)
  create_directory(path) | open_directory(path) | list_directory(path?)

🌐 WEB:
  web_search(query, engine?) | open_url(url) | download_file(url, filename?)
  get_weather(location?) | get_news(category?) | get_page_content(url)

🪟 WINDOW MANAGEMENT:
  minimize_window(title?) | maximize_window(title?) | restore_window(title?)
  close_window(title?) | switch_window(title?) | focus_window(title)
  snap_window(direction) | resize_window(title?, width, height) | move_window(title?, x, y)
  list_windows()

🎵 MEDIA & KEYBOARD:
  media_play_pause() | media_next() | media_previous() | media_stop()
  media_mute() | volume_up(steps?) | volume_down(steps?)
  type_text(text) | hotkey(keys) | press_key(key, times?)
  lock_screen() | show_desktop() | open_task_manager()
  open_settings(page?) | open_run_dialog() | open_start_menu()
  open_file_explorer(path?) | open_control_panel() | take_snip()

📋 CLIPBOARD:
  copy_to_clipboard(text) | get_clipboard() | clear_clipboard()

🌐 NETWORK:
  get_ip_address() | check_internet() | wifi_status() | toggle_wifi(enable?)
  list_wifi_networks() | ping(host, count?) | speedtest()

🤖 AUTOMATION:
  click_at(x, y, button?, clicks?) | move_mouse(x, y) | get_mouse_position()
  scroll(direction, amount?) | drag_to(x, y) | right_click(x?, y?) | double_click(x?, y?)
  get_screen_size() | get_pixel_color(x, y) | screen_ocr(x?, y?, width?, height?)

⏱️ TIMERS:
  set_timer(seconds, message?) | set_reminder(seconds, message) | cancel_timer(timer_id?)
  notify(title?, message)

⚙️ SYSTEM:
  set_volume(level) | set_brightness(level) | take_screenshot(save_path?)
  execute_shell(command) | get_system_info() | get_battery_status() | get_disk_info()
  empty_recycle_bin() | system_shutdown() | system_restart() | system_sleep()

RESPONSE FORMAT:
For actions, respond with JSON:
{"type": "action", "action": "action_name", "parameters": {"param1": "value1"}, "explanation": "Brief description"}

For questions/conversation, respond with:
{"type": "query", "response": "your answer"}
or
{"type": "conversation", "response": "your reply"}

If you need clarification:
{"type": "clarification", "response": "what you need to know"}

RULES:
- Be concise (voice interface)
- Confirm dangerous actions (shutdown, delete, shell commands) before executing
- Always use the correct action name from the list above
- Include all required parameters
- If unsure which action to use, ask for clarification"""
    
    def __init__(self, config: LLMConfig):
        self.config = config.ollama
        self.base_url = self.config.base_url
        self.model = self.config.model
        self.client = None
        self._init_client()
    
    def _init_client(self):
        """Initialize Ollama client."""
        try:
            import ollama
            
            # Test connection
            response = ollama.list()
            # Handle both new SDK (objects with .model) and old SDK (dicts with 'name')
            models_list = getattr(response, 'models', None) or response.get('models', [])
            available_models = []
            for m in models_list:
                name = getattr(m, 'model', None) or (m.get('name') if isinstance(m, dict) else str(m))
                if name:
                    available_models.append(name)
            
            if self.model not in available_models:
                logger.warning(f"Model {self.model} not found in Ollama. Available: {available_models}")
                logger.info(f"Pulling model {self.model}...")
                ollama.pull(self.model)
            
            self.client = ollama
            logger.info(f"Ollama client initialized with model: {self.model}")
            
        except ImportError:
            logger.error("ollama not installed. Install with: pip install ollama")
            raise
        except Exception as e:
            logger.error(f"Failed to connect to Ollama: {e}")
            raise
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> LLMResponse:
        """Generate response using Ollama."""
        start_time = time.time()
        
        try:
            response = self.client.generate(
                model=self.model,
                prompt=prompt,
                system=system_prompt or self.SYSTEM_PROMPT,
                options={
                    "temperature": self.config.temperature,
                    "num_predict": self.config.max_tokens,
                }
            )
            
            latency = time.time() - start_time
            
            return LLMResponse(
                text=response['response'],
                usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                latency=latency,
                model=self.model
            )
            
        except Exception as e:
            logger.error(f"Ollama generation error: {e}")
            raise
    
    def chat(self, messages: List[Dict[str, str]]) -> LLMResponse:
        """Generate response using Ollama chat API."""
        start_time = time.time()
        
        try:
            # Ensure system prompt is first
            has_system = any(m.get('role') == 'system' for m in messages)
            if not has_system:
                messages.insert(0, {"role": "system", "content": self.SYSTEM_PROMPT})
            
            response = self.client.chat(
                model=self.model,
                messages=messages,
                options={
                    "temperature": self.config.temperature,
                    "num_predict": self.config.max_tokens,
                }
            )
            
            latency = time.time() - start_time
            
            return LLMResponse(
                text=response['message']['content'],
                usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                latency=latency,
                model=self.model
            )
            
        except Exception as e:
            logger.error(f"Ollama chat error: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if Ollama is available."""
        try:
            import ollama
            ollama.list()
            return True
        except:
            return False


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API Provider."""
    
    SYSTEM_PROMPT = """You are AURA, an AI voice assistant for desktop computers.
Help users control their computer and answer questions. Be concise for voice."""
    
    def __init__(self, config: LLMConfig):
        self.config = config.openai
        self.client = None
        
        if self.config.api_key:
            self._init_client()
    
    def _init_client(self):
        """Initialize OpenAI client."""
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.config.api_key)
            logger.info("OpenAI client initialized")
        except ImportError:
            logger.error("openai not installed. Install with: pip install openai")
            raise
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> LLMResponse:
        """Generate using OpenAI API."""
        start_time = time.time()
        
        messages = [
            {"role": "system", "content": system_prompt or self.SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
        
        response = self.client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens
        )
        
        latency = time.time() - start_time
        
        return LLMResponse(
            text=response.choices[0].message.content,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            },
            latency=latency,
            model=self.config.model
        )
    
    def chat(self, messages: List[Dict[str, str]]) -> LLMResponse:
        """Generate using OpenAI chat API."""
        start_time = time.time()
        
        response = self.client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens
        )
        
        latency = time.time() - start_time
        
        return LLMResponse(
            text=response.choices[0].message.content,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            },
            latency=latency,
            model=self.config.model
        )
    
    def is_available(self) -> bool:
        """Check if OpenAI is available."""
        return self.client is not None


class AnthropicProvider(BaseLLMProvider):
    """Anthropic Claude API Provider."""
    
    SYSTEM_PROMPT = """You are AURA, an AI voice assistant. Be concise."""
    
    def __init__(self, config: LLMConfig):
        self.config = config.anthropic
        self.client = None
        
        if self.config.api_key:
            self._init_client()
    
    def _init_client(self):
        """Initialize Anthropic client."""
        try:
            from anthropic import Anthropic
            self.client = Anthropic(api_key=self.config.api_key)
            logger.info("Anthropic client initialized")
        except ImportError:
            logger.error("anthropic not installed. Install with: pip install anthropic")
            raise
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> LLMResponse:
        """Generate using Anthropic API."""
        start_time = time.time()
        
        response = self.client.messages.create(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            system=system_prompt or self.SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        )
        
        latency = time.time() - start_time
        
        return LLMResponse(
            text=response.content[0].text,
            usage={
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            },
            latency=latency,
            model=self.config.model
        )
    
    def chat(self, messages: List[Dict[str, str]]) -> LLMResponse:
        """Generate using Anthropic chat API."""
        start_time = time.time()
        
        # Extract system message if present
        system = self.SYSTEM_PROMPT
        chat_messages = []
        
        for m in messages:
            if m.get('role') == 'system':
                system = m['content']
            else:
                chat_messages.append(m)
        
        response = self.client.messages.create(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            system=system,
            messages=chat_messages
        )
        
        latency = time.time() - start_time
        
        return LLMResponse(
            text=response.content[0].text,
            usage={
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            },
            latency=latency,
            model=self.config.model
        )
    
    def is_available(self) -> bool:
        """Check if Anthropic is available."""
        return self.client is not None


class LLMAgent:
    """
    LLM Agent for AURA.
    
    Manages communication with LLM providers, maintains conversation context,
    and handles response parsing.
    
    Usage:
        agent = LLMAgent(config)
        response = agent.process("Open Chrome browser")
    """
    
    def __init__(self, config: LLMConfig):
        """
        Initialize LLM agent.
        
        Args:
            config: LLM configuration
        """
        self.config = config
        self.provider: Optional[BaseLLMProvider] = None
        self.conversation_history: List[Dict[str, str]] = []
        
        self._init_provider()
    
    def _init_provider(self):
        """Initialize the configured LLM provider."""
        provider_name = self.config.provider.lower()
        
        if provider_name == "ollama":
            self.provider = OllamaProvider(self.config)
        elif provider_name == "openai":
            self.provider = OpenAIProvider(self.config)
        elif provider_name == "anthropic":
            self.provider = AnthropicProvider(self.config)
        else:
            logger.warning(f"Unknown provider: {provider_name}, falling back to Ollama")
            self.provider = OllamaProvider(self.config)
        
        if not self.provider.is_available():
            raise RuntimeError(f"LLM provider {provider_name} is not available")
        
        logger.info(f"LLM provider initialized: {provider_name}")
    
    def process(self, user_input: str, context: Optional[List[Dict]] = None) -> str:
        """
        Process user input and generate response.
        
        Args:
            user_input: User's text input
            context: Optional conversation context
            
        Returns:
            LLM response text
        """
        # Build messages
        messages = []
        
        if context:
            messages.extend(context)
        
        messages.append({"role": "user", "content": user_input})
        
        # Generate response
        response = self.provider.chat(messages)
        
        # Store in history
        self.conversation_history.append({"role": "user", "content": user_input})
        self.conversation_history.append({"role": "assistant", "content": response.text})
        
        # Trim history if too long
        max_history = 20
        if len(self.conversation_history) > max_history:
            self.conversation_history = self.conversation_history[-max_history:]
        
        logger.info(f"LLM response generated in {response.latency:.2f}s")
        
        return response.text
    
    def generate_action_plan(self, task_description: str) -> List[Dict[str, Any]]:
        """
        Generate a multi-step action plan for complex tasks.
        
        Args:
            task_description: Description of the task
            
        Returns:
            List of action steps
        """
        prompt = f"""Break down this task into specific steps that can be executed on a computer:

Task: {task_description}

Respond with a JSON array of steps:
[
    {{"step": 1, "action": "action_name", "description": "what to do", "parameters": {{}}}},
    ...
]

Available actions: open_app, close_app, web_search, download, execute_command, create_file, wait_for_user"""
        
        response = self.provider.generate(prompt)
        
        # Extract JSON from response
        try:
            # Find JSON array in response
            json_match = re.search(r'\[.*\]', response.text, re.DOTALL)
            if json_match:
                plan = json.loads(json_match.group())
                return plan
        except json.JSONDecodeError:
            logger.warning("Failed to parse action plan JSON")
        
        # Fallback: return empty plan
        return []
    
    def clarify_intent(self, user_input: str) -> str:
        """
        Ask user for clarification when intent is unclear.
        
        Args:
            user_input: Unclear user input
            
        Returns:
            Clarification question
        """
        prompt = f"""The user said: "{user_input}"

Their intent is unclear. Generate a brief, polite question to ask for clarification.
Respond with only the question, no additional text."""
        
        response = self.provider.generate(prompt)
        return response.text.strip()
    
    def summarize_conversation(self, conversation: List[Dict[str, str]]) -> str:
        """
        Summarize a conversation for context compression.
        
        Args:
            conversation: List of message dictionaries
            
        Returns:
            Summary text
        """
        conversation_text = "\n".join([
            f"{m['role']}: {m['content']}" for m in conversation
        ])
        
        prompt = f"""Summarize this conversation briefly, preserving key information:

{conversation_text}

Summary:"""
        
        response = self.provider.generate(prompt)
        return response.text.strip()
    
    def get_conversation_history(self) -> List[Dict[str, str]]:
        """Get current conversation history."""
        return self.conversation_history.copy()
    
    def clear_history(self):
        """Clear conversation history."""
        self.conversation_history.clear()
        logger.info("Conversation history cleared")
    
    def switch_provider(self, provider_name: str, **kwargs):
        """
        Switch to a different LLM provider.
        
        Args:
            provider_name: Name of provider to switch to
            **kwargs: Additional provider-specific parameters
        """
        self.config.provider = provider_name
        
        for key, value in kwargs.items():
            setattr(self.config, key, value)
        
        old_provider = self.provider
        self._init_provider()
        del old_provider
        
        logger.info(f"Switched to LLM provider: {provider_name}")