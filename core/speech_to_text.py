"""
Speech-to-Text Module

Converts audio data to text using various STT engines including:
- faster-whisper (default, local)
- OpenAI Whisper API
- Vosk (offline)
"""

import io
import tempfile
import time
from abc import ABC, abstractmethod
from typing import Optional

import numpy as np
import soundfile as sf
from rich.console import Console

from core.config import STTConfig
from utils.logger import get_logger

console = Console()
logger = get_logger(__name__)


class BaseSTTEngine(ABC):
    """Abstract base class for STT engines."""
    
    @abstractmethod
    def transcribe(self, audio_data: bytes) -> str:
        """
        Transcribe audio data to text.
        
        Args:
            audio_data: Raw audio bytes
            
        Returns:
            Transcribed text
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if engine is available."""
        pass


class FasterWhisperEngine(BaseSTTEngine):
    """
    Faster-Whisper STT Engine (Local)
    
    Uses CTranslate2 for efficient inference.
    Supports GPU acceleration with CUDA.
    """
    
    def __init__(self, config: STTConfig):
        self.config = config
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load the faster-whisper model."""
        try:
            from faster_whisper import WhisperModel
            
            logger.info(f"Loading faster-whisper model: {self.config.model_size}")
            
            # Determine device
            device = self.config.device
            if device == "auto":
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            
            compute_type = self.config.compute_type
            if device == "cpu" and compute_type == "float16":
                compute_type = "int8"  # float16 not supported on CPU
            
            self.model = WhisperModel(
                self.config.model_size,
                device=device,
                compute_type=compute_type,
                cpu_threads=4 if device == "cpu" else 0
            )
            
            logger.info(f"Model loaded on {device} with {compute_type}")
            
        except ImportError:
            logger.error("faster-whisper not installed. Install with: pip install faster-whisper")
            raise
    
    def transcribe(self, audio_data: bytes) -> str:
        """
        Transcribe audio using faster-whisper.
        
        Args:
            audio_data: Raw audio bytes (assumed to be WAV format or raw PCM)
            
        Returns:
            Transcribed text
        """
        try:
            # Convert bytes to numpy array if needed
            audio_np = self._bytes_to_numpy(audio_data)
            
            # Transcribe
            segments, info = self.model.transcribe(
                audio_np,
                language=self.config.language,
                beam_size=self.config.beam_size,
                vad_filter=self.config.vad_filter,
                vad_parameters=self.config.vad_parameters.dict() if self.config.vad_filter else None
            )
            
            # Collect all segments
            text_parts = []
            for segment in segments:
                text_parts.append(segment.text.strip())
            
            return " ".join(text_parts)
            
        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return ""
    
    def _bytes_to_numpy(self, audio_data: bytes) -> np.ndarray:
        """Convert audio bytes to numpy array."""
        try:
            # Try to read as WAV
            with io.BytesIO(audio_data) as buf:
                audio_np, sr = sf.read(buf, dtype=np.float32)
                
            # Convert to mono if stereo
            if len(audio_np.shape) > 1:
                audio_np = audio_np.mean(axis=1)
            
            return audio_np
            
        except Exception:
            # Assume raw PCM int16
            audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
            return audio_np
    
    def is_available(self) -> bool:
        """Check if faster-whisper is available."""
        try:
            import faster_whisper
            return True
        except ImportError:
            return False


class OpenAIWhisperEngine(BaseSTTEngine):
    """
    OpenAI Whisper API STT Engine (Cloud)
    
    Requires API key. Better accuracy but requires internet.
    """
    
    def __init__(self, config: STTConfig, api_key: Optional[str] = None):
        self.config = config
        self.api_key = api_key
        self.client = None
        
        if api_key:
            self._init_client()
    
    def _init_client(self):
        """Initialize OpenAI client."""
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
        except ImportError:
            logger.error("openai not installed. Install with: pip install openai")
            raise
    
    def transcribe(self, audio_data: bytes) -> str:
        """Transcribe using OpenAI Whisper API."""
        if not self.client:
            raise RuntimeError("OpenAI client not initialized")
        
        try:
            # Save to temp file (API requires file)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                # Convert to proper WAV format
                audio_np = self._bytes_to_numpy(audio_data)
                sf.write(tmp.name, audio_np, 16000, format="WAV")
                tmp_path = tmp.name
            
            # Call API
            with open(tmp_path, "rb") as audio_file:
                response = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language=self.config.language
                )
            
            # Cleanup
            import os
            os.unlink(tmp_path)
            
            return response.text
            
        except Exception as e:
            logger.error(f"OpenAI transcription error: {e}")
            return ""
    
    def _bytes_to_numpy(self, audio_data: bytes) -> np.ndarray:
        """Convert audio bytes to numpy array."""
        try:
            with io.BytesIO(audio_data) as buf:
                audio_np, sr = sf.read(buf, dtype=np.float32)
            if len(audio_np.shape) > 1:
                audio_np = audio_np.mean(axis=1)
            return audio_np
        except Exception:
            audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
            return audio_np
    
    def is_available(self) -> bool:
        """Check if OpenAI is available."""
        return self.client is not None


class VoskEngine(BaseSTTEngine):
    """
    Vosk STT Engine (Offline)
    
    Lightweight, works offline. Good for resource-constrained environments.
    """
    
    def __init__(self, config: STTConfig):
        self.config = config
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load Vosk model."""
        try:
            from vosk import Model
            import os
            
            # Try local model path first
            model_path = f"models/vosk-model-{self.config.model_size}"
            
            if os.path.exists(model_path):
                self.model = Model(model_path)
                logger.info(f"Vosk model loaded from {model_path}")
            else:
                # Auto-download: Vosk downloads model automatically
                # when Model() is called without a path or with model_name
                logger.info("Vosk model not found locally, auto-downloading...")
                console.print("[dim]📥 Downloading Vosk speech model (first-time only)...[/dim]")
                
                # Map config model_size to vosk model names
                model_map = {
                    "tiny": "vosk-model-small-en-us-0.15",
                    "base": "vosk-model-small-en-us-0.15",
                    "small": "vosk-model-small-en-us-0.15",
                    "medium": "vosk-model-en-us-0.22",
                    "large": "vosk-model-en-us-0.22",
                }
                model_name = model_map.get(self.config.model_size, "vosk-model-small-en-us-0.15")
                
                self.model = Model(model_name=model_name)
                logger.info(f"Vosk model '{model_name}' downloaded and loaded")
            
        except ImportError:
            logger.error("vosk not installed. Install with: pip install vosk")
            raise
    
    def transcribe(self, audio_data: bytes) -> str:
        """Transcribe using Vosk."""
        try:
            from vosk import KaldiRecognizer
            
            recognizer = KaldiRecognizer(self.model, 16000)
            
            # Process audio in chunks
            chunk_size = 4096
            offset = 0
            
            while offset < len(audio_data):
                chunk = audio_data[offset:offset + chunk_size]
                recognizer.AcceptWaveform(chunk)
                offset += chunk_size
            
            # Get final result
            import json
            result = json.loads(recognizer.FinalResult())
            return result.get("text", "")
            
        except Exception as e:
            logger.error(f"Vosk transcription error: {e}")
            return ""
    
    def is_available(self) -> bool:
        """Check if Vosk is available."""
        try:
            import vosk
            return True
        except ImportError:
            return False


class SpeechToText:
    """
    Speech-to-Text manager.
    
    Handles multiple STT engines and provides unified interface.
    
    Usage:
        stt = SpeechToText(config)
        text = stt.transcribe(audio_bytes)
    """
    
    def __init__(self, config: STTConfig):
        """
        Initialize STT with specified engine.
        
        Args:
            config: STT configuration
        """
        self.config = config
        self.engine: Optional[BaseSTTEngine] = None
        
        self._init_engine()
    
    def _init_engine(self):
        """Initialize the selected STT engine."""
        engine_name = self.config.engine.lower()
        
        if engine_name == "faster-whisper":
            self.engine = FasterWhisperEngine(self.config)
        elif engine_name == "whisper":
            self.engine = FasterWhisperEngine(self.config)  # Alias
        elif engine_name == "openai":
            # Try to get API key from environment
            import os
            api_key = os.environ.get("OPENAI_API_KEY")
            self.engine = OpenAIWhisperEngine(self.config, api_key)
        elif engine_name == "vosk":
            self.engine = VoskEngine(self.config)
        else:
            logger.warning(f"Unknown STT engine: {engine_name}, falling back to faster-whisper")
            self.engine = FasterWhisperEngine(self.config)
        
        if not self.engine.is_available():
            raise RuntimeError(f"STT engine {engine_name} is not available")
        
        logger.info(f"STT engine initialized: {engine_name}")
    
    def transcribe(self, audio_data: bytes) -> str:
        """
        Transcribe audio data to text.
        
        Args:
            audio_data: Raw audio bytes
            
        Returns:
            Transcribed text
        """
        if self.engine is None:
            raise RuntimeError("STT engine not initialized")
        
        start_time = time.time()
        
        try:
            text = self.engine.transcribe(audio_data)
            
            elapsed = time.time() - start_time
            logger.info(f"Transcription completed in {elapsed:.2f}s: {text[:50]}...")
            
            return text
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return ""
    
    def transcribe_file(self, file_path: str) -> str:
        """
        Transcribe audio from file.
        
        Args:
            file_path: Path to audio file
            
        Returns:
            Transcribed text
        """
        with open(file_path, "rb") as f:
            audio_data = f.read()
        return self.transcribe(audio_data)
    
    def switch_engine(self, engine_name: str, **kwargs):
        """
        Switch to a different STT engine.
        
        Args:
            engine_name: Name of engine to switch to
            **kwargs: Additional engine-specific parameters
        """
        self.config.engine = engine_name
        
        # Update config with new parameters
        for key, value in kwargs.items():
            setattr(self.config, key, value)
        
        # Reinitialize
        old_engine = self.engine
        self._init_engine()
        
        # Cleanup old engine if needed
        del old_engine
        
        logger.info(f"Switched to STT engine: {engine_name}")