"""
Configuration management for AURA.

Loads and validates configuration from YAML files with environment variable
substitution and default value handling.
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml
from pydantic import BaseModel, Field, validator


# =============================================================================
# Pydantic Models for Configuration Validation
# =============================================================================

class AssistantConfig(BaseModel):
    """Assistant identity and behavior configuration."""
    name: str = "AURA"
    version: str = "1.0.0"
    wake_words: List[str] = Field(default_factory=lambda: ["hey aura", "okay aura"])
    language: str = "en"
    response_style: str = "concise"
    confirmation_required: bool = True
    dangerous_commands_confirm: bool = True


class MicrophoneConfig(BaseModel):
    """Microphone hardware configuration."""
    device_index: Optional[int] = None
    sample_rate: int = 16000
    chunk_size: int = 1024
    channels: int = 1


class VADParameters(BaseModel):
    """Voice Activity Detection parameters."""
    threshold: float = 0.5
    min_speech_duration_ms: int = 250
    max_speech_duration_s: float = 30.0
    min_silence_duration_ms: int = 500


class STTConfig(BaseModel):
    """Speech-to-Text engine configuration."""
    engine: str = "faster-whisper"
    model_size: str = "base"
    language: str = "en"
    device: str = "auto"
    compute_type: str = "int8"
    beam_size: int = 5
    vad_filter: bool = True
    vad_parameters: VADParameters = Field(default_factory=VADParameters)


class TTSConfig(BaseModel):
    """Text-to-Speech engine configuration."""
    engine: str = "coqui"
    voice: str = "default"
    speed: float = 1.0
    volume: float = 0.9
    coqui_model: str = "tts_models/en/vctk/vits"
    elevenlabs_api_key: Optional[str] = None
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"


class WakeWordConfig(BaseModel):
    """Wake word detection configuration."""
    engine: str = "porcupine"
    sensitivity: float = 0.7
    porcupine_access_key: Optional[str] = None
    custom_wake_word_path: Optional[str] = None


class VoiceConfig(BaseModel):
    """Voice processing configuration container."""
    microphone: MicrophoneConfig = Field(default_factory=MicrophoneConfig)
    stt: STTConfig = Field(default_factory=STTConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    wake_word: WakeWordConfig = Field(default_factory=WakeWordConfig)


class OllamaConfig(BaseModel):
    """Ollama local LLM configuration."""
    base_url: str = "http://localhost:11434"
    model: str = "llama3.2:3b"
    temperature: float = 0.7
    max_tokens: int = 2048
    context_window: int = 8192
    timeout: int = 30


class OpenAIConfig(BaseModel):
    """OpenAI API configuration."""
    api_key: Optional[str] = None
    model: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 2048


class AnthropicConfig(BaseModel):
    """Anthropic Claude API configuration."""
    api_key: Optional[str] = None
    model: str = "claude-3-haiku-20240307"
    temperature: float = 0.7
    max_tokens: int = 2048


class LLMConfig(BaseModel):
    """LLM provider configuration."""
    provider: str = "ollama"
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    openai: OpenAIConfig = Field(default_factory=OpenAIConfig)
    anthropic: AnthropicConfig = Field(default_factory=AnthropicConfig)


class MemoryConfig(BaseModel):
    """Memory and database configuration."""
    database_type: str = "sqlite"
    sqlite_path: str = "data/aura_memory.db"
    chromadb_path: str = "data/chromadb"
    max_conversation_history: int = 50
    conversation_ttl_days: int = 30
    context_window_size: int = 10
    summarize_after: int = 20


class WebConfig(BaseModel):
    """Web browsing configuration."""
    default_browser: str = "default"
    download_directory: str = "~/Downloads"
    headless: bool = False


class ActionsConfig(BaseModel):
    """Action execution configuration."""
    allowed_system_commands: List[str] = Field(default_factory=list)
    blocked_commands: List[str] = Field(default_factory=list)
    allowed_directories: List[str] = Field(default_factory=list)
    web: WebConfig = Field(default_factory=WebConfig)
    applications: Dict[str, Any] = Field(default_factory=dict)


class WindowConfig(BaseModel):
    """UI window configuration."""
    width: int = 1200
    height: int = 800
    min_width: int = 800
    min_height: int = 600
    always_on_top: bool = False
    start_minimized: bool = False
    show_in_tray: bool = True


class VisualizerConfig(BaseModel):
    """Audio visualizer configuration."""
    enabled: bool = True
    type: str = "waveform"
    color: str = "#6366f1"
    sensitivity: float = 1.0


class AvatarConfig(BaseModel):
    """Assistant avatar configuration."""
    enabled: bool = True
    type: str = "animated"
    style: str = "modern"


class UIConfig(BaseModel):
    """User interface configuration."""
    enabled: bool = True
    theme: str = "dark"
    accent_color: str = "#6366f1"
    window: WindowConfig = Field(default_factory=WindowConfig)
    visualizer: VisualizerConfig = Field(default_factory=VisualizerConfig)
    avatar: AvatarConfig = Field(default_factory=AvatarConfig)


class PluginsConfig(BaseModel):
    """Plugin system configuration."""
    enabled: bool = True
    directory: str = "plugins"
    auto_load: bool = True
    allowed_plugins: List[str] = Field(default_factory=list)
    blocked_plugins: List[str] = Field(default_factory=list)


class LoggingConfig(BaseModel):
    """Logging configuration."""
    level: str = "INFO"
    file: str = "logs/aura.log"
    max_size_mb: int = 10
    backup_count: int = 5
    console_output: bool = True


class PerformanceConfig(BaseModel):
    """Performance tuning configuration."""
    use_gpu: bool = True
    gpu_device: int = 0
    cpu_threads: int = 4
    enable_cache: bool = True
    cache_directory: str = "cache"
    max_cache_size_mb: int = 500
    stt_timeout: int = 10
    llm_timeout: int = 30
    tts_timeout: int = 10
    action_timeout: int = 60


class SecurityConfig(BaseModel):
    """Security and privacy configuration."""
    sandbox_enabled: bool = True
    max_command_length: int = 1000
    require_confirmation_for: List[str] = Field(default_factory=list)
    encrypt_api_keys: bool = True
    key_storage: str = "keyring"
    collect_analytics: bool = False
    local_processing_only: bool = True
    cloud_fallback: bool = False


class RootConfig(BaseModel):
    """Root configuration container."""
    assistant: AssistantConfig = Field(default_factory=AssistantConfig)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    actions: ActionsConfig = Field(default_factory=ActionsConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    plugins: PluginsConfig = Field(default_factory=PluginsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)


# =============================================================================
# Configuration Manager
# =============================================================================

class Config:
    """
    Configuration manager for AURA.
    
    Loads configuration from YAML files with environment variable substitution,
    validates the configuration using Pydantic models, and provides easy access
    to all configuration values.
    
    Usage:
        config = Config("path/to/config.yaml")
        print(config.assistant.name)
        print(config.voice.stt.model_size)
    """
    
    # Default config locations
    DEFAULT_CONFIG_PATHS = [
        "config.yaml",
        "config.yml",
        "~/.aura/config.yaml",
        "/etc/aura/config.yaml",
    ]
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration.
        
        Args:
            config_path: Path to custom configuration file. If None, searches
                        default locations.
        """
        self._config_path = config_path or self._find_config_file()
        self._raw_config = self._load_yaml(self._config_path)
        self._config = RootConfig(**self._raw_config)
    
    def _find_config_file(self) -> str:
        """Find configuration file in default locations."""
        for path in self.DEFAULT_CONFIG_PATHS:
            expanded_path = Path(path).expanduser()
            if expanded_path.exists():
                return str(expanded_path)
        
        # Return default if no file found
        return "config.yaml"
    
    def _load_yaml(self, path: str) -> Dict[str, Any]:
        """
        Load YAML file with environment variable substitution.
        
        Supports ${ENV_VAR} and ${ENV_VAR:default} syntax.
        """
        path = Path(path).expanduser()
        
        if not path.exists():
            return {}
        
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Substitute environment variables
        content = self._substitute_env_vars(content)
        
        return yaml.safe_load(content) or {}
    
    def _substitute_env_vars(self, content: str) -> str:
        """Substitute environment variables in YAML content."""
        pattern = r'\$\{([^}:]+)(?::([^}]*))?\}'
        
        def replacer(match):
            var_name = match.group(1)
            default_value = match.group(2)
            
            value = os.environ.get(var_name)
            if value is None:
                if default_value is not None:
                    return default_value
                raise ValueError(f"Environment variable {var_name} not set")
            return value
        
        return re.sub(pattern, replacer, content)
    
    # =============================================================================
    # Property Accessors
    # =============================================================================
    
    @property
    def assistant(self) -> AssistantConfig:
        """Assistant configuration."""
        return self._config.assistant
    
    @property
    def voice(self) -> VoiceConfig:
        """Voice processing configuration."""
        return self._config.voice
    
    @property
    def llm(self) -> LLMConfig:
        """LLM configuration."""
        return self._config.llm
    
    @property
    def memory(self) -> MemoryConfig:
        """Memory configuration."""
        return self._config.memory
    
    @property
    def actions(self) -> ActionsConfig:
        """Actions configuration."""
        return self._config.actions
    
    @property
    def ui(self) -> UIConfig:
        """UI configuration."""
        return self._config.ui
    
    @property
    def plugins(self) -> PluginsConfig:
        """Plugins configuration."""
        return self._config.plugins
    
    @property
    def logging(self) -> LoggingConfig:
        """Logging configuration."""
        return self._config.logging
    
    @property
    def performance(self) -> PerformanceConfig:
        """Performance configuration."""
        return self._config.performance
    
    @property
    def security(self) -> SecurityConfig:
        """Security configuration."""
        return self._config.security
    
    # =============================================================================
    # Utility Methods
    # =============================================================================
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by dot-notation key.
        
        Args:
            key: Dot-notation key (e.g., "voice.stt.model_size")
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        keys = key.split('.')
        value = self._raw_config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def to_dict(self) -> Dict[str, Any]:
        """Export configuration as dictionary."""
        return self._config.dict()
    
    def save(self, path: Optional[str] = None):
        """
        Save current configuration to YAML file.
        
        Args:
            path: Path to save configuration. If None, uses loaded path.
        """
        save_path = Path(path or self._config_path).expanduser()
        save_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(save_path, 'w', encoding='utf-8') as f:
            yaml.dump(self._raw_config, f, default_flow_style=False, 
                     allow_unicode=True, sort_keys=False)