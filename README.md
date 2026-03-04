# AURA - AI Voice Assistant

A powerful, modular AI voice assistant for desktop computers that can control your system, answer questions, and automate tasks through natural voice commands.

![AURA Banner](docs/images/banner.png)

## Features

### Voice Interaction
- **Wake Word Detection** - Activate with "Hey AURA" or custom phrases
- **Real-time Speech-to-Text** - Powered by faster-whisper (local) or OpenAI API
- **Natural Text-to-Speech** - High-quality voices via Coqui TTS or ElevenLabs
- **Continuous Listening Mode** - Optional always-listening mode

### AI Brain
- **Local LLM Support** - Run entirely offline with Ollama (Llama, Mistral, etc.)
- **Cloud LLM Fallback** - Optional OpenAI or Anthropic integration
- **Context Awareness** - Maintains conversation history and context
- **Command Understanding** - Converts natural language to structured actions

### System Control
- **Application Management** - Open, close, and list running applications
- **File Operations** - Create, search, move, and manage files
- **System Settings** - Control volume, brightness, power options
- **Shell Commands** - Execute commands with safety validation
- **Screenshots** - Capture and save screenshots

### Web Integration
- **Web Search** - Search Google, Bing, or DuckDuckGo
- **URL Opening** - Open websites directly
- **File Downloads** - Download files from URLs
- **Weather & News** - Get current weather and news headlines

### Memory System
- **Conversation History** - Persistent SQLite storage
- **User Preferences** - Remember user settings and preferences
- **Task Logging** - Track completed tasks and actions
- **Semantic Search** - Find past conversations (optional ChromaDB)

### Modern UI
- **Animated Avatar** - Visual feedback for assistant state
- **Audio Visualizer** - Real-time waveform display
- **Conversation Panel** - View message history
- **Settings Panel** - Configure voice, LLM, and system preferences
- **System Tray** - Minimize to tray for background operation

## Quick Start

### Prerequisites

- Python 3.9+
- Microphone (for voice mode)
- Speaker (for voice responses)

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/aura-voice-assistant.git
cd aura-voice-assistant
```

2. **Create virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate  # Windows
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Install Ollama (for local LLM)**
```bash
# macOS/Linux
curl -fsSL https://ollama.com/install.sh | sh

# Windows - download from https://ollama.com/download

# Pull a model
ollama pull llama3.2:3b
```

### Running AURA

**Start normally (with wake word detection):**
```bash
python main.py
```

**Start without wake word (always listening):**
```bash
python main.py --no-wake-word
```

**Text-only mode:**
```bash
python main.py --text-mode
```

**With custom configuration:**
```bash
python main.py --config my_config.yaml
```

## Usage Examples

### Voice Commands

```
"Hey AURA, open Chrome"
"Hey AURA, what's the weather like?"
"Hey AURA, search for Python tutorials"
"Hey AURA, take a screenshot"
"Hey AURA, set volume to 50%"
"Hey AURA, create a file called notes.txt"
```

### Text Commands

When in text mode or UI, type commands directly:

```
open firefox
search for latest AI news
download https://example.com/file.pdf
take a screenshot
system info
```

## Configuration

Edit `config.yaml` to customize AURA:

```yaml
assistant:
  name: "AURA"
  wake_words:
    - "hey aura"
    - "okay aura"

voice:
  stt:
    engine: "faster-whisper"
    model_size: "base"
  
  tts:
    engine: "coqui"
    
  wake_word:
    engine: "porcupine"
    sensitivity: 0.7

llm:
  provider: "ollama"
  ollama:
    model: "llama3.2:3b"
    temperature: 0.7

memory:
  database_type: "sqlite"
  max_conversation_history: 50
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         AURA Assistant                          │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   Voice      │  │     LLM      │  │   Actions    │          │
│  │  Processing  │  │    Agent     │  │  Executor    │          │
│  │              │  │              │  │              │          │
│  │ • Wake Word  │  │ • Ollama     │  │ • System     │          │
│  │ • STT        │  │ • OpenAI     │  │ • File       │          │
│  │ • TTS        │  │ • Claude     │  │ • Web        │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │    Memory    │  │     UI       │  │   Config     │          │
│  │              │  │              │  │              │          │
│  │ • SQLite     │  │ • PyQt6      │  │ • YAML       │          │
│  │ • ChromaDB   │  │ • Visualizer │  │ • Env vars   │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└─────────────────────────────────────────────────────────────────┘
```

## Project Structure

```
ai-voice-assistant/
├── core/                       # Core voice processing
│   ├── config.py              # Configuration management
│   ├── voice_listener.py      # Wake word & audio capture
│   ├── speech_to_text.py      # STT engines
│   └── text_to_speech.py      # TTS engines
├── brain/                      # AI reasoning
│   ├── llm_agent.py           # LLM integration
│   └── command_parser.py      # Command extraction
├── actions/                    # Action execution
│   ├── action_executor.py     # Action dispatcher
│   ├── system_actions.py      # System control
│   ├── file_actions.py        # File operations
│   └── web_actions.py         # Web browsing
├── memory/                     # Persistence
│   └── conversation_memory.py # Conversation storage
├── ui/                         # User interface
│   └── assistant_ui.py        # PyQt6 interface
├── utils/                      # Utilities
│   ├── logger.py              # Logging
│   └── metrics.py             # Performance monitoring
├── main.py                     # Entry point
├── config.yaml                 # Configuration
├── requirements.txt            # Dependencies
└── README.md                   # This file
```

## Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Language | Python 3.9+ | Core implementation |
| STT | faster-whisper | Speech recognition |
| TTS | Coqui TTS | Speech synthesis |
| Wake Word | Porcupine | Activation detection |
| LLM | Ollama | Local AI reasoning |
| UI | PyQt6 | Desktop interface |
| Database | SQLite | Conversation storage |
| Audio | PyAudio | Microphone input |

## Development

### Running Tests

```bash
pytest tests/
```

### Code Formatting

```bash
black .
flake8
```

### Adding Custom Actions

1. Create a new handler in `actions/`
2. Register in `ActionExecutor._build_action_registry()`
3. Add command patterns to `CommandParser`

Example:
```python
def my_custom_action(self, parameter: str) -> ActionResult:
    # Your implementation
    return ActionResult(success=True, message="Done!")
```

## Performance Considerations

- **STT**: First transcription may be slow due to model loading
- **LLM**: Local models require significant RAM (4GB+ recommended)
- **TTS**: Coqui TTS first run downloads models (~100MB)
- **GPU**: CUDA acceleration available for STT and TTS

## Security

- Dangerous commands require confirmation
- Shell commands are validated against blocklist
- API keys stored securely (keyring or env vars)
- File operations restricted to allowed directories
- No analytics collection by default

## Troubleshooting

### Microphone not detected
```bash
# List audio devices
python -c "from core.voice_listener import VoiceListener; print(VoiceListener.list_audio_devices())"
```

### Ollama connection failed
```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama
ollama serve
```

### High CPU usage
- Use smaller whisper model (tiny/base)
- Reduce LLM context window
- Disable visualizer in config

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

MIT License - See LICENSE file

## Acknowledgments

- [OpenAI Whisper](https://github.com/openai/whisper) - Speech recognition
- [Coqui TTS](https://github.com/coqui-ai/TTS) - Text-to-speech
- [Ollama](https://ollama.com) - Local LLM hosting
- [Porcupine](https://picovoice.ai) - Wake word detection