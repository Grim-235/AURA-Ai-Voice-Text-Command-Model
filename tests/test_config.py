"""
Tests for the configuration module.
"""

import os
import tempfile
from pathlib import Path

import pytest
import yaml

from core.config import Config


class TestConfig:
    """Test cases for Config class."""
    
    @pytest.fixture
    def temp_config(self):
        """Create a temporary config file."""
        config_data = {
            "assistant": {
                "name": "TestAssistant",
                "version": "1.0.0",
                "wake_words": ["hey test"]
            },
            "voice": {
                "stt": {
                    "engine": "test-stt",
                    "model_size": "tiny"
                }
            },
            "llm": {
                "provider": "test-provider"
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        yield temp_path
        
        # Cleanup
        os.unlink(temp_path)
    
    def test_load_config(self, temp_config):
        """Test loading configuration from file."""
        config = Config(temp_config)
        
        assert config.assistant.name == "TestAssistant"
        assert config.voice.stt.engine == "test-stt"
        assert config.llm.provider == "test-provider"
    
    def test_default_values(self):
        """Test default configuration values."""
        config = Config()
        
        assert config.assistant.name == "AURA"
        assert config.voice.stt.engine == "faster-whisper"
        assert config.llm.provider == "ollama"
    
    def test_get_method(self, temp_config):
        """Test get method with dot notation."""
        config = Config(temp_config)
        
        assert config.get("assistant.name") == "TestAssistant"
        assert config.get("voice.stt.engine") == "test-stt"
        assert config.get("nonexistent.key", "default") == "default"
    
    def test_environment_substitution(self):
        """Test environment variable substitution."""
        os.environ['TEST_API_KEY'] = 'test-key-123'
        
        config_data = {
            "llm": {
                "openai": {
                    "api_key": "${TEST_API_KEY}"
                }
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            config = Config(temp_path)
            assert config.llm.openai.api_key == "test-key-123"
        finally:
            os.unlink(temp_path)
            del os.environ['TEST_API_KEY']
    
    def test_to_dict(self, temp_config):
        """Test converting config to dictionary."""
        config = Config(temp_config)
        
        config_dict = config.to_dict()
        
        assert isinstance(config_dict, dict)
        assert config_dict["assistant"]["name"] == "TestAssistant"
    
    def test_save_config(self, temp_config):
        """Test saving configuration to file."""
        config = Config(temp_config)
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            save_path = f.name
        
        try:
            config.save(save_path)
            
            # Load and verify
            loaded_config = Config(save_path)
            assert loaded_config.assistant.name == "TestAssistant"
        finally:
            os.unlink(save_path)