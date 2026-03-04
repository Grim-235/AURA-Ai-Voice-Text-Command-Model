# AURA Implementation Guide

## Project Overview

This document provides a comprehensive guide to understanding and extending the AURA AI Voice Assistant implementation.

## Technology Stack Justification

### Language: Python 3.9+

**Why Python?**
- Rich ecosystem for AI/ML libraries
- Cross-platform compatibility
- Rapid development cycle
- Excellent audio processing libraries
- Strong community support

**Why 3.9+?**
- Type hinting improvements
- Performance optimizations
- Modern syntax features
- Long-term support

### Speech-to-Text: faster-whisper

**Why faster-whisper?**
- 4x faster than OpenAI's official implementation
- Runs locally (privacy)
- Supports GPU acceleration
- Multiple model sizes (tiny to large)
- Excellent accuracy

**Alternatives considered:**
- OpenAI Whisper API (requires internet, costs money)
- Vosk (lighter but less accurate)
- Google Speech Recognition (requires internet)

### Text-to-Speech: Coqui TTS

**Why Coqui TTS?**
- High-quality neural voices
- Runs locally
- Multiple voice models
- Active development
- Free and open source

**Fallback options:**
- Edge TTS (free, online)
- pyttsx3 (offline, lower quality)
- ElevenLabs (premium quality, paid)

### Wake Word: Porcupine

**Why Porcupine?**
- Highly accurate
- Low CPU usage
- Custom wake word support
- Works offline

**Alternative:**
- OpenWakeWord (open source, slightly less accurate)

### LLM: Ollama

**Why Ollama?**
- Run LLMs locally (privacy)
- No API costs
- Multiple model support
- Easy setup
- Fast inference with quantization

**Cloud alternatives:**
- OpenAI GPT-4 (best quality, costs money)
- Anthropic Claude (good quality, costs money)

### UI: PyQt6

**Why PyQt6?**
- Native performance
- Rich widget set
- Cross-platform
- Good Python integration
- Modern styling options

**Alternatives considered:**
- Electron (heavier, more complex)
- Tkinter (dated appearance)
- Tauri (newer, less mature)

### Database: SQLite

**Why SQLite?**
- Zero configuration
- Single file storage
- Python built-in support
- Sufficient for local use
- Easy backup

**Alternative for semantic search:**
- ChromaDB (vector database for embeddings)

## How Voice Commands Become Actions

### Step-by-Step Flow

```
1. USER SPEAKS
   "Hey AURA, open Chrome"
   
2. WAKE WORD DETECTION
   VoiceListener._process_audio_chunk()
   → Porcupine detects "Hey AURA"
   → State changes to LISTENING
   
3. SPEECH CAPTURE
   VoiceListener._capture_speech()
   → Records audio until silence
   → Returns audio bytes
   
4. SPEECH-TO-TEXT
   SpeechToText.transcribe()
   → faster-whisper transcribes audio
   → Returns: "open Chrome"
   
5. LLM PROCESSING
   LLMAgent.process()
   → Sends to Ollama with system prompt
   → LLM returns structured response:
      {
        "type": "action",
        "action": "open_application",
        "parameters": {"target": "chrome"},
        "explanation": "Opening Chrome browser"
      }
   
6. COMMAND PARSING
   CommandParser.parse()
   → Extracts JSON from response
   → Creates ParsedCommand object
   
7. ACTION VALIDATION
   ActionExecutor.execute()
   → Validates action is allowed
   → Checks parameters
   → Confirms if needed
   
8. ACTION EXECUTION
   SystemActionHandler.open_application()
   → Maps "chrome" to platform-specific command
   → Executes: start chrome (Windows)
   → Returns success
   
9. RESPONSE GENERATION
   TTS.speak()
   → Coqui TTS synthesizes:
     "I've opened Chrome for you"
   → Plays audio
   
10. MEMORY STORAGE
    ConversationMemory.add_exchange()
    → Stores in SQLite
    → Updates context buffer
```

## Code Walkthrough

### Main Entry Point (main.py)

```python
class AURACore:
    def __init__(self, config_path, no_wake_word, text_mode):
        # 1. Load configuration
        self.config = Config(config_path)
        
        # 2. Initialize components (lazy loading)
        self._voice_listener = None
        self._stt = None
        self._tts = None
        self._llm = None
        
    def start(self):
        # 1. Print banner
        # 2. Initialize memory
        # 3. Start UI
        # 4. Begin listening loop
        
    def _process_voice_command(self, audio_data):
        # 1. Transcribe audio
        # 2. Process through LLM
        # 3. Parse command
        # 4. Execute action
        # 5. Speak response
        # 6. Store in memory
```

### Voice Listener (core/voice_listener.py)

```python
class VoiceListener:
    def __init__(self, config):
        # Initialize PyAudio
        # Setup VAD (Voice Activity Detection)
        # Load wake word detector
        
    def _listen_loop(self):
        while self._running:
            # Read audio chunk
            audio_chunk = self._stream.read(...)
            
            if state == IDLE:
                # Check for wake word
                if self._process_audio_chunk(audio_chunk):
                    self._wake_word_callback()
                    audio = self._capture_speech()
                    self._audio_callback(audio)
```

### LLM Agent (brain/llm_agent.py)

```python
class LLMAgent:
    SYSTEM_PROMPT = """You are AURA..."""
    
    def process(self, user_input, context):
        # Build messages with context
        messages = context + [{"role": "user", "content": user_input}]
        
        # Call LLM provider
        response = self.provider.chat(messages)
        
        # Store in history
        self.conversation_history.append(...)
        
        return response.text
```

### Action Executor (actions/action_executor.py)

```python
class ActionExecutor:
    def __init__(self, config):
        # Initialize handlers
        self._handlers = {
            "system": SystemActionHandler(),
            "file": FileActionHandler(),
            "web": WebActionHandler()
        }
        
        # Build action registry
        self._action_registry = {
            "open_application": self._handlers["system"].open_application,
            "create_file": self._handlers["file"].create_file,
            ...
        }
    
    def execute(self, action_name, parameters):
        # Validate action
        if action_name not in self._action_registry:
            return ActionResult(success=False, ...)
        
        # Check confirmation
        if self._requires_confirmation(action_name):
            return ActionResult(requires_confirmation=True, ...)
        
        # Execute
        handler = self._action_registry[action_name]
        result = handler(**parameters)
        
        return result
```

## Extending AURA

### Adding a New Action

1. **Create handler method** in appropriate handler class:

```python
# actions/system_actions.py
class SystemActionHandler:
    def lock_screen(self, **kwargs) -> ActionResult:
        """Lock the computer screen."""
        try:
            if self.platform == "windows":
                subprocess.run("rundll32.exe user32.dll,LockWorkStation")
            elif self.platform == "darwin":
                subprocess.run(["pmset", "displaysleepnow"])
            else:
                subprocess.run(["gnome-screensaver-command", "-l"])
            
            return ActionResult(
                success=True,
                message="Screen locked"
            )
        except Exception as e:
            return ActionResult(
                success=False,
                message=str(e)
            )
```

2. **Register in ActionExecutor**:

```python
# actions/action_executor.py
def _build_action_registry(self):
    self._action_registry.update({
        "lock_screen": system.lock_screen,
        ...
    })
```

3. **Add command pattern** in CommandParser:

```python
# brain/command_parser.py
ACTION_MAPPINGS = {
    "lock": "lock_screen",
    "lock screen": "lock_screen",
    ...
}
```

4. **Update LLM system prompt** to include new action:

```python
# brain/llm_agent.py
SYSTEM_PROMPT = """
Available actions:
- lock_screen: Lock the computer screen
...
"""
```

### Adding a New LLM Provider

1. **Create provider class**:

```python
# brain/llm_agent.py
class MyProvider(BaseLLMProvider):
    def __init__(self, config):
        self.config = config
        # Initialize client
    
    def generate(self, prompt, system_prompt=None):
        # Call your LLM API
        return LLMResponse(text=..., usage=..., latency=...)
    
    def chat(self, messages):
        # Implement chat completion
        pass
    
    def is_available(self):
        return True
```

2. **Register in LLMAgent**:

```python
def _init_provider(self):
    if self.config.provider == "myprovider":
        self.provider = MyProvider(self.config)
```

## Performance Optimization

### Current Optimizations

1. **Lazy Loading**: Heavy models loaded on first use
2. **Context Buffer**: In-memory conversation cache
3. **Audio Caching**: TTS results cached for repeated phrases
4. **Threading**: Non-blocking audio capture and playback

### Potential Improvements

1. **Model Quantization**: Use 4-bit models for faster inference
2. **Batch Processing**: Batch STT for multiple audio segments
3. **GPU Acceleration**: Enable CUDA for STT and TTS
4. **Streaming**: Stream LLM responses for faster TTS start

## Debugging Tips

### Enable Verbose Logging

```python
# In main.py or config
logging.getLogger().setLevel(logging.DEBUG)
```

### Test Individual Components

```python
# Test STT
from core.speech_to_text import SpeechToText
from core.config import STTConfig

stt = SpeechToText(STTConfig())
text = stt.transcribe_file("test.wav")
print(text)

# Test TTS
from core.text_to_speech import TextToSpeech
from core.config import TTSConfig

tts = TextToSpeech(TTSConfig())
audio = tts.synthesize("Hello world")

# Test Actions
from actions.system_actions import SystemActionHandler

handler = SystemActionHandler(None)
result = handler.get_system_info()
print(result)
```

### Profile Performance

```python
from utils.metrics import PerformanceMonitor

monitor = PerformanceMonitor()

with monitor.track("my_operation"):
    # Your code here
    pass

monitor.print_summary()
```

## Common Issues

### Issue: Microphone not detected

**Solution:**
```python
from core.voice_listener import VoiceListener
print(VoiceListener.list_audio_devices())
```

### Issue: Ollama connection failed

**Solution:**
```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama
ollama serve

# Pull model
ollama pull llama3.2:3b
```

### Issue: High CPU usage

**Solutions:**
1. Use smaller whisper model (tiny/base)
2. Reduce LLM context window
3. Disable visualizer
4. Enable GPU acceleration

## Testing

### Run Tests

```bash
# All tests
pytest tests/

# Specific test
pytest tests/test_command_parser.py

# With coverage
pytest --cov=. tests/
```

### Write New Tests

```python
# tests/test_my_feature.py
def test_my_feature():
    # Arrange
    component = MyComponent()
    
    # Act
    result = component.do_something()
    
    # Assert
    assert result.success
    assert result.message == "Expected"
```

## Deployment

### Create Executable

```bash
# Install PyInstaller
pip install pyinstaller

# Create executable
pyinstaller --onefile --windowed main.py
```

### Docker (Future)

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

CMD ["python", "main.py"]
```

## Resources

- [OpenAI Whisper](https://github.com/openai/whisper)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [Coqui TTS](https://github.com/coqui-ai/TTS)
- [Ollama](https://ollama.com)
- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/)
- [Porcupine](https://picovoice.ai/platform/porcupine/)

---

*This guide is a living document. Update it as the project evolves.*