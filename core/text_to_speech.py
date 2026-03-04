"""
Text-to-Speech Module

Converts text to speech using various TTS engines:
- Coqui TTS (local, high quality)
- ElevenLabs (cloud, premium quality)
- Edge TTS (free, online)
- pyttsx3 (offline, system voices)
"""

import io
import queue
import subprocess
import tempfile
import threading
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import numpy as np
import sounddevice as sd
import soundfile as sf
from rich.console import Console

from core.config import TTSConfig
from utils.logger import get_logger

console = Console()
logger = get_logger(__name__)


class BaseTTSEngine(ABC):
    """Abstract base class for TTS engines."""
    
    @abstractmethod
    def synthesize(self, text: str) -> bytes:
        """
        Synthesize text to audio bytes.
        
        Args:
            text: Text to speak
            
        Returns:
            Audio data as bytes
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if engine is available."""
        pass


class CoquiTTSEngine(BaseTTSEngine):
    """
    Coqui TTS Engine (Local)
    
    High-quality open-source TTS with many voice models.
    """
    
    def __init__(self, config: TTSConfig):
        self.config = config
        self.model = None
        self.synthesizer = None
        self._load_model()
    
    def _load_model(self):
        """Load Coqui TTS model."""
        try:
            from TTS.api import TTS
            
            logger.info(f"Loading Coqui TTS model: {self.config.coqui_model}")
            
            # Determine device
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            
            self.model = TTS(self.config.coqui_model).to(device)
            
            logger.info(f"Coqui TTS loaded on {device}")
            
        except ImportError:
            logger.error("TTS not installed. Install with: pip install TTS")
            raise
    
    def synthesize(self, text: str) -> bytes:
        """
        Synthesize text to speech using Coqui TTS.
        
        Args:
            text: Text to speak
            
        Returns:
            Audio data as WAV bytes
        """
        try:
            # Create temp file for output
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                output_path = tmp.name
            
            # Synthesize
            self.model.tts_to_file(
                text=text,
                file_path=output_path,
                speaker=self.config.voice if self.config.voice != "default" else None
            )
            
            # Read back the audio
            with open(output_path, "rb") as f:
                audio_data = f.read()
            
            # Cleanup
            Path(output_path).unlink()
            
            return audio_data
            
        except Exception as e:
            logger.error(f"Coqui TTS synthesis error: {e}")
            return b""
    
    def is_available(self) -> bool:
        """Check if Coqui TTS is available."""
        try:
            from TTS.api import TTS
            return True
        except ImportError:
            return False


class ElevenLabsEngine(BaseTTSEngine):
    """
    ElevenLabs TTS Engine (Cloud)
    
    Premium quality voices, requires API key.
    """
    
    def __init__(self, config: TTSConfig):
        self.config = config
        self.client = None
        
        if config.elevenlabs_api_key:
            self._init_client()
    
    def _init_client(self):
        """Initialize ElevenLabs client."""
        try:
            from elevenlabs import ElevenLabs
            self.client = ElevenLabs(api_key=self.config.elevenlabs_api_key)
            logger.info("ElevenLabs client initialized")
        except ImportError:
            logger.error("elevenlabs not installed. Install with: pip install elevenlabs")
            raise
    
    def synthesize(self, text: str) -> bytes:
        """Synthesize using ElevenLabs API."""
        if not self.client:
            raise RuntimeError("ElevenLabs client not initialized")
        
        try:
            audio_iterator = self.client.generate(
                text=text,
                voice=self.config.elevenlabs_voice_id,
                model="eleven_monolingual_v1",
                stream=False
            )
            
            # Collect audio chunks
            audio_bytes = b"".join(audio_iterator)
            return audio_bytes
            
        except Exception as e:
            logger.error(f"ElevenLabs synthesis error: {e}")
            return b""
    
    def is_available(self) -> bool:
        """Check if ElevenLabs is available."""
        return self.client is not None


class EdgeTTSEngine(BaseTTSEngine):
    """
    Microsoft Edge TTS Engine (Free, Online)
    
    Uses Edge's online TTS service. Free but requires internet.
    """
    
    def __init__(self, config: TTSConfig):
        self.config = config
        self.voice = "en-US-AriaNeural"  # Default voice
    
    def synthesize(self, text: str) -> bytes:
        """Synthesize using Edge TTS."""
        try:
            import edge_tts
            import asyncio
            
            async def _synthesize():
                communicate = edge_tts.Communicate(text, self.voice)
                
                # Collect audio chunks
                audio_chunks = []
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_chunks.append(chunk["data"])
                
                return b"".join(audio_chunks)
            
            # Run async function
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            audio_data = loop.run_until_complete(_synthesize())
            loop.close()
            
            return audio_data
            
        except ImportError:
            logger.error("edge-tts not installed. Install with: pip install edge-tts")
            raise
        except Exception as e:
            logger.error(f"Edge TTS synthesis error: {e}")
            return b""
    
    def is_available(self) -> bool:
        """Check if Edge TTS is available."""
        try:
            import edge_tts
            return True
        except ImportError:
            return False


class Pyttsx3Engine(BaseTTSEngine):
    """
    pyttsx3 TTS Engine (Offline, System Voices)
    
    Uses system TTS engines (SAPI5 on Windows, NSSpeechSynthesizer on macOS,
    espeak on Linux). Completely offline but lower quality.
    """
    
    def __init__(self, config: TTSConfig):
        self.config = config
        self.engine = None
        self._init_engine()
    
    def _init_engine(self):
        """Initialize pyttsx3 engine."""
        try:
            import pyttsx3
            self.engine = pyttsx3.init()
            
            # Set properties
            self.engine.setProperty('rate', 150 * self.config.speed)
            self.engine.setProperty('volume', self.config.volume)
            
            logger.info("pyttsx3 engine initialized")
            
        except ImportError:
            logger.error("pyttsx3 not installed. Install with: pip install pyttsx3")
            raise
    
    def synthesize(self, text: str) -> bytes:
        """
        Synthesize using pyttsx3.
        
        Note: pyttsx3 plays directly to speakers, so we save to file first.
        """
        try:
            # Save to file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                output_path = tmp.name
            
            self.engine.save_to_file(text, output_path)
            self.engine.runAndWait()
            
            # Read back
            with open(output_path, "rb") as f:
                audio_data = f.read()
            
            # Cleanup
            Path(output_path).unlink()
            
            return audio_data
            
        except Exception as e:
            logger.error(f"pyttsx3 synthesis error: {e}")
            return b""
    
    def is_available(self) -> bool:
        """Check if pyttsx3 is available."""
        try:
            import pyttsx3
            return True
        except ImportError:
            return False


class TextToSpeech:
    """
    Text-to-Speech manager.
    
    Handles multiple TTS engines with automatic fallback and audio playback.
    
    Usage:
        tts = TextToSpeech(config)
        tts.speak("Hello, world!")
    """
    
    # Audio playback settings
    SAMPLE_RATE = 22050
    
    def __init__(self, config: TTSConfig):
        """
        Initialize TTS with specified engine.
        
        Args:
            config: TTS configuration
        """
        self.config = config
        self.engine: Optional[BaseTTSEngine] = None
        self._playback_queue = queue.Queue()
        self._playback_thread: Optional[threading.Thread] = None
        self._stop_playback = threading.Event()
        
        self._init_engine()
        self._start_playback_thread()
    
    def _init_engine(self):
        """Initialize the selected TTS engine with fallback."""
        engine_priority = [
            (self.config.engine, None),
            ("edge-tts", None),  # Free fallback
            ("pyttsx3", None),   # Offline fallback
        ]
        
        for engine_name, _ in engine_priority:
            try:
                if engine_name == "coqui":
                    self.engine = CoquiTTSEngine(self.config)
                elif engine_name == "elevenlabs":
                    self.engine = ElevenLabsEngine(self.config)
                elif engine_name == "edge-tts":
                    self.engine = EdgeTTSEngine(self.config)
                elif engine_name == "pyttsx3":
                    self.engine = Pyttsx3Engine(self.config)
                else:
                    continue
                
                if self.engine.is_available():
                    logger.info(f"TTS engine initialized: {engine_name}")
                    return
                    
            except Exception as e:
                logger.warning(f"Failed to initialize {engine_name}: {e}")
                continue
        
        raise RuntimeError("No TTS engine could be initialized")
    
    def _start_playback_thread(self):
        """Start the audio playback thread."""
        self._stop_playback.clear()
        self._playback_thread = threading.Thread(target=self._playback_loop, daemon=True)
        self._playback_thread.start()
    
    def _playback_loop(self):
        """Background thread for audio playback."""
        while not self._stop_playback.is_set():
            try:
                # Get audio from queue with timeout
                audio_data = self._playback_queue.get(timeout=0.1)
                
                if audio_data:
                    self._play_audio(audio_data)
                    
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Playback error: {e}")
    
    def _play_audio(self, audio_data: bytes):
        """
        Play audio data through speakers.
        
        Args:
            audio_data: Audio bytes (WAV format expected)
        """
        try:
            # Read audio file
            with io.BytesIO(audio_data) as buf:
                audio_np, sample_rate = sf.read(buf, dtype=np.float32)
            
            # Convert to mono if stereo
            if len(audio_np.shape) > 1:
                audio_np = audio_np.mean(axis=1)
            
            # Apply volume
            audio_np = audio_np * self.config.volume
            
            # Play audio
            sd.play(audio_np, sample_rate)
            sd.wait()  # Wait for playback to finish
            
        except Exception as e:
            logger.error(f"Audio playback error: {e}")
    
    def synthesize(self, text: str) -> bytes:
        """
        Synthesize text to audio bytes.
        
        Args:
            text: Text to synthesize
            
        Returns:
            Audio data as bytes
        """
        if self.engine is None:
            raise RuntimeError("TTS engine not initialized")
        
        start_time = time.time()
        
        try:
            audio_data = self.engine.synthesize(text)
            
            elapsed = time.time() - start_time
            logger.info(f"TTS synthesis completed in {elapsed:.2f}s")
            
            return audio_data
            
        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            return b""
    
    def speak(self, text: str, block: bool = False):
        """
        Synthesize and play text.
        
        Args:
            text: Text to speak
            block: If True, block until playback completes
        """
        # Skip empty text
        if not text or not text.strip():
            return
        
        # Synthesize
        audio_data = self.synthesize(text)
        
        if audio_data:
            if block:
                # Play immediately and block
                self._play_audio(audio_data)
            else:
                # Queue for playback
                self._playback_queue.put(audio_data)
    
    def play_acknowledgment(self):
        """Play a short acknowledgment sound."""
        # Generate a simple beep tone
        duration = 0.1  # seconds
        frequency = 800  # Hz
        
        t = np.linspace(0, duration, int(self.SAMPLE_RATE * duration), False)
        tone = np.sin(frequency * t * 2 * np.pi) * 0.3
        
        # Fade in/out
        fade_samples = int(0.01 * self.SAMPLE_RATE)
        tone[:fade_samples] *= np.linspace(0, 1, fade_samples)
        tone[-fade_samples:] *= np.linspace(1, 0, fade_samples)
        
        sd.play(tone, self.SAMPLE_RATE)
        sd.wait()
    
    def stop(self):
        """Stop playback and cleanup."""
        self._stop_playback.set()
        
        if self._playback_thread:
            self._playback_thread.join(timeout=2.0)
        
        # Clear queue
        while not self._playback_queue.empty():
            try:
                self._playback_queue.get_nowait()
            except queue.Empty:
                break
        
        # Stop any playing audio
        sd.stop()
        
        logger.info("TTS stopped")
    
    def switch_engine(self, engine_name: str, **kwargs):
        """
        Switch to a different TTS engine.
        
        Args:
            engine_name: Name of engine to switch to
            **kwargs: Additional engine-specific parameters
        """
        self.config.engine = engine_name
        
        for key, value in kwargs.items():
            setattr(self.config, key, value)
        
        old_engine = self.engine
        self._init_engine()
        del old_engine
        
        logger.info(f"Switched to TTS engine: {engine_name}")