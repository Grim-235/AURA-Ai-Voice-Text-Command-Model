# AURA Architecture Documentation

## System Overview

AURA is a modular AI voice assistant designed with a layered architecture that separates concerns into distinct components. This document describes the architecture, design decisions, and component interactions.

## Architectural Principles

1. **Modularity** - Each component can be replaced or extended independently
2. **Configurability** - All behavior controlled via configuration files
3. **Extensibility** - Plugin system for custom actions
4. **Safety** - Multiple layers of validation for dangerous operations
5. **Performance** - Lazy loading, caching, and async operations where possible

## Layered Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                           UI Layer                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  Main Window │  │  Visualizer  │  │   Settings   │              │
│  │              │  │              │  │    Panel     │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
├─────────────────────────────────────────────────────────────────────┤
│                        Core Orchestrator                             │
│                    (AURACore - main.py)                              │
├─────────────────────────────────────────────────────────────────────┤
│                         Service Layer                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │    Voice     │  │     LLM      │  │   Actions    │              │
│  │  Processing  │  │   Reasoning  │  │  Execution   │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
├─────────────────────────────────────────────────────────────────────┤
│                        Data Layer                                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │   Memory     │  │   Config     │  │    Logs      │              │
│  │   (SQLite)   │  │    (YAML)    │  │   (File)     │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
└─────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Voice Processing Layer

**Purpose**: Handle all audio input/output operations

**Components**:
- `VoiceListener`: Wake word detection and audio capture
- `SpeechToText`: Audio-to-text conversion
- `TextToSpeech`: Text-to-speech synthesis

**Design Patterns**:
- Strategy Pattern: Multiple engine implementations (faster-whisper, OpenAI, etc.)
- Observer Pattern: Callbacks for audio events
- State Machine: Listening states (idle, listening, processing)

**Data Flow**:
```
Microphone → VoiceListener → STT Engine → Text Output
                                    ↓
TTS Engine ← TextToSpeech ← LLM Response
      ↓
Speaker
```

### 2. Intelligence Layer

**Purpose**: AI reasoning and command interpretation

**Components**:
- `LLMAgent`: LLM communication and response generation
- `CommandParser`: Extract structured commands from LLM output

**Design Patterns**:
- Strategy Pattern: Multiple LLM providers (Ollama, OpenAI, Anthropic)
- Template Method: Common LLM interaction flow
- Factory Pattern: Provider instantiation

**Prompt Engineering**:
```
System Prompt:
"You are AURA, an AI voice assistant for desktop computers...

RESPONSE FORMAT:
When the user wants you to perform an action, respond with JSON:
{
    "type": "action",
    "action": "action_name",
    "parameters": {...},
    "explanation": "..."
}"
```

### 3. Action Execution Layer

**Purpose**: Execute system commands safely

**Components**:
- `ActionExecutor`: Central dispatcher
- `SystemActionHandler`: OS-level operations
- `FileActionHandler`: File system operations
- `WebActionHandler`: Web-related operations

**Design Patterns**:
- Command Pattern: Each action is a command object
- Chain of Responsibility: Validation chain
- Registry Pattern: Action registration system

**Safety Mechanisms**:
1. Command blocklist validation
2. Path restrictions for file operations
3. User confirmation for dangerous actions
4. Execution timeout limits

### 4. Memory Layer

**Purpose**: Persist conversations and preferences

**Components**:
- `ConversationMemory`: SQLite storage
- Optional ChromaDB for semantic search

**Schema**:
```sql
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY,
    timestamp REAL,
    session_id TEXT,
    role TEXT,
    content TEXT,
    metadata TEXT
);

CREATE TABLE user_preferences (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP
);
```

### 5. UI Layer

**Purpose**: Visual interface and user interaction

**Components**:
- `AssistantUI`: Main window
- `AnimatedAvatar`: State visualization
- `AudioVisualizer`: Real-time audio display
- `ConversationPanel`: Message history

**Design Patterns**:
- Observer Pattern: Signal/slot connections
- MVC: Model-View separation
- State Pattern: UI states match assistant states

## Data Flow

### Complete Request Flow

```
1. User speaks wake word
   ↓
2. VoiceListener detects wake word
   ↓
3. Audio captured until silence
   ↓
4. STT converts audio to text
   ↓
5. Text sent to LLMAgent
   ↓
6. LLM generates response
   ↓
7. CommandParser extracts action
   ↓
8. ActionExecutor validates & executes
   ↓
9. Result returned to LLM for response
   ↓
10. TTS speaks response
   ↓
11. UI updates with conversation
   ↓
12. Memory stores exchange
```

### Error Handling Flow

```
Action Execution Error
   ↓
Catch Exception
   ↓
Log Error
   ↓
Return Error ActionResult
   ↓
LLM generates error response
   ↓
TTS speaks error message
   ↓
UI shows error notification
```

## Threading Model

```
Main Thread:
  - UI updates
  - Event handling
  - Coordination

Voice Thread:
  - Continuous audio capture
  - Wake word detection
  - VAD processing

Processing Thread (per request):
  - STT transcription
  - LLM inference
  - Action execution

TTS Thread:
  - Audio synthesis
  - Playback queue management
```

## Configuration System

**Hierarchy** (highest priority first):
1. Environment variables
2. User config file (`~/.aura/config.yaml`)
3. Project config file (`config.yaml`)
4. Default values

**Validation**:
- Pydantic models for type checking
- Runtime validation for paths and values

## Security Architecture

### Threat Model

| Threat | Mitigation |
|--------|------------|
| Malicious shell commands | Blocklist validation, confirmation prompts |
| Unauthorized file access | Allowed directory whitelist |
| API key exposure | Keyring storage, env var substitution |
| Privilege escalation | No sudo commands allowed |
| Data exfiltration | Local processing by default |

### Security Layers

1. **Input Validation**: Command parser validates all inputs
2. **Action Validation**: Executor checks against blocklist
3. **Path Validation**: File operations restricted to allowed dirs
4. **User Confirmation**: Dangerous actions require explicit approval
5. **Sandboxing**: Optional command sandboxing (future)

## Performance Optimizations

### Lazy Loading
- STT model loaded on first transcription
- TTS model loaded on first synthesis
- LLM client initialized on first use

### Caching
- TTS audio cache for repeated phrases
- LLM response cache for common queries
- File metadata cache

### Async Operations
- Audio playback in background thread
- Web requests with timeouts
- File I/O with async where possible

## Extension Points

### Custom Actions

```python
# 1. Create handler method
def my_action(self, param: str) -> ActionResult:
    return ActionResult(success=True, message="Done")

# 2. Register in ActionExecutor
executor.register_custom_action("my_action", my_action)

# 3. Add to CommandParser patterns
parser.ACTION_MAPPINGS["my trigger"] = "my_action"
```

### Custom LLM Provider

```python
class MyProvider(BaseLLMProvider):
    def generate(self, prompt: str) -> LLMResponse:
        # Implementation
        pass
    
    def is_available(self) -> bool:
        return True
```

### Custom STT Engine

```python
class MySTTEngine(BaseSTTEngine):
    def transcribe(self, audio_data: bytes) -> str:
        # Implementation
        pass
```

## Monitoring & Observability

### Metrics Tracked
- STT latency
- LLM response time
- TTS synthesis time
- Action execution time
- End-to-end request latency

### Logging Levels
- DEBUG: Detailed operation logs
- INFO: High-level operation logs
- WARNING: Recoverable issues
- ERROR: Operation failures
- CRITICAL: System failures

## Deployment Considerations

### System Requirements
- Python 3.9+
- 4GB RAM minimum (8GB recommended)
- Microphone and speakers
- Internet (optional, for cloud features)

### Platform Support
- Windows 10/11
- macOS 11+
- Linux (Ubuntu 20.04+, Fedora 34+)

### Installation Methods
1. pip install from source
2. PyInstaller executable (future)
3. Docker container (future)

## Future Enhancements

### Planned Features
1. Plugin system with hot-reload
2. Multi-language support
3. Voice cloning for TTS
4. Vision capabilities (screen understanding)
5. Workflow automation
6. Calendar integration
7. Email management

### Architecture Evolution
- Microservices split for cloud deployment
- gRPC for inter-service communication
- Kubernetes deployment manifests
- Web-based configuration UI