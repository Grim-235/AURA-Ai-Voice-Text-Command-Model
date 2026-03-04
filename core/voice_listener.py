"""
Voice Listener Module

Handles wake word detection and continuous audio capture for the AURA assistant.
Supports multiple wake word engines and voice activity detection.
Uses sounddevice for cross-platform audio capture (no C compilation required).
"""

import queue
import struct
import threading
import time
from collections import deque
from enum import Enum, auto
from typing import Callable, Optional

import numpy as np
import sounddevice as sd
from rich.console import Console

from core.config import VoiceConfig
from utils.logger import get_logger

console = Console()
logger = get_logger(__name__)


class ListeningState(Enum):
    """States for the voice listener state machine."""
    IDLE = auto()           # Waiting for wake word
    LISTENING = auto()      # Actively capturing speech
    PROCESSING = auto()     # Processing captured audio


class VoiceListener:
    """
    Voice listener with wake word detection and speech capture.
    
    Features:
    - Wake word detection using Porcupine or OpenWakeWord
    - Voice Activity Detection (VAD) for speech segmentation
    - Continuous or triggered listening modes
    - Configurable audio parameters
    - Uses sounddevice (PortAudio) — no pyaudio dependency
    
    Usage:
        listener = VoiceListener(config)
        listener.start_wake_word_detection(
            wake_word_callback=on_wake,
            audio_callback=on_audio
        )
    """
    
    def __init__(self, config: VoiceConfig):
        """
        Initialize voice listener.
        
        Args:
            config: Voice configuration object
        """
        self.config = config
        self.state = ListeningState.IDLE
        self._running = False
        
        # Audio settings
        self.sample_rate = config.microphone.sample_rate
        self.chunk_size = config.microphone.chunk_size
        self.channels = config.microphone.channels
        self.device_index = config.microphone.device_index
        
        # Audio queue (sounddevice callback feeds this)
        self._audio_queue: queue.Queue = queue.Queue()
        self._stream: Optional[sd.InputStream] = None
        
        # VAD (Voice Activity Detection) — use energy-based if webrtcvad not available
        self._vad = None
        self._use_energy_vad = False
        try:
            import webrtcvad
            self._vad = webrtcvad.Vad(2)  # Aggressiveness 0-3
        except ImportError:
            logger.warning("webrtcvad not available, using energy-based VAD")
            self._use_energy_vad = True
        
        self._vad_buffer = deque(maxlen=30)  # ~300ms buffer
        
        # Energy-based VAD parameters
        self._energy_threshold = 500  # Adjustable
        self._silence_threshold = 200
        
        # Wake word detector
        self._wake_word_detector = None
        self._wake_word_engine = config.wake_word.engine
        
        # Audio capture buffer
        self._audio_buffer = bytearray()
        self._capture_start_time: Optional[float] = None
        
        # Callbacks
        self._wake_word_callback: Optional[Callable] = None
        self._audio_callback: Optional[Callable[[bytes], None]] = None
        
        # Threading
        self._listen_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        logger.info(f"VoiceListener initialized with {self._wake_word_engine} engine")
    
    def _audio_callback_fn(self, indata, frames, time_info, status):
        """Sounddevice callback — puts audio chunks into the queue."""
        if status:
            logger.warning(f"Audio stream status: {status}")
        # Convert float32 to int16 bytes
        audio_int16 = (indata[:, 0] * 32767).astype(np.int16)
        self._audio_queue.put(audio_int16.tobytes())
    
    def _init_audio(self):
        """Initialize sounddevice audio stream."""
        device = self.device_index
        
        # List available devices if needed
        if device is None:
            device = sd.default.device[0]  # Default input device
        
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            blocksize=self.chunk_size,
            device=device,
            channels=self.channels,
            dtype='float32',
            callback=self._audio_callback_fn,
        )
        self._stream.start()
        
        logger.info(f"Audio stream opened: {self.sample_rate}Hz, {self.channels}ch")
    
    def _read_chunk(self, timeout: float = 1.0) -> Optional[bytes]:
        """Read a single audio chunk from the queue."""
        try:
            return self._audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def _init_wake_word_detector(self):
        """Initialize wake word detection engine."""
        if self._wake_word_engine == "porcupine":
            self._init_porcupine()
        elif self._wake_word_engine == "openwakeword":
            self._init_openwakeword()
        else:
            logger.warning(f"Unknown wake word engine: {self._wake_word_engine}, using no-wake-word mode")
    
    def _init_porcupine(self):
        """Initialize Porcupine wake word engine."""
        try:
            import pvporcupine
            
            access_key = self.config.wake_word.porcupine_access_key
            if not access_key:
                logger.warning("Porcupine access key not set, using keyword file only")
            
            # Use built-in keywords or custom wake word file
            keyword_paths = None
            if self.config.wake_word.custom_wake_word_path:
                keyword_paths = [self.config.wake_word.custom_wake_word_path]
                keywords = None
            else:
                keywords = ["jarvis", "computer", "hey google"]
            
            self._wake_word_detector = pvporcupine.create(
                access_key=access_key,
                keywords=keywords,
                keyword_paths=keyword_paths,
                sensitivities=[self.config.wake_word.sensitivity] * (len(keywords) if keywords else len(keyword_paths))
            )
            
            # Porcupine requires 16kHz sample rate
            if self.sample_rate != 16000:
                logger.info(f"Adjusting sample rate from {self.sample_rate} to 16000 for Porcupine")
                self.sample_rate = 16000
            
            logger.info("Porcupine wake word detector initialized")
            
        except ImportError:
            logger.error("pvporcupine not installed. Install with: pip install pvporcupine")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize Porcupine: {e}")
            raise
    
    def _init_openwakeword(self):
        """Initialize OpenWakeWord engine."""
        try:
            from openwakeword.model import Model
            
            self._wake_word_detector = Model(
                wakeword_models=["hey_jarvis"],  # Can use custom models
                inference_framework="onnx"
            )
            logger.info("OpenWakeWord detector initialized")
            
        except ImportError:
            logger.error("openwakeword not installed. Install with: pip install openwakeword")
            raise
    
    def _process_audio_chunk(self, audio_chunk: bytes) -> bool:
        """
        Process a single audio chunk for wake word detection.
        
        Args:
            audio_chunk: Raw audio data (int16 bytes)
            
        Returns:
            True if wake word detected
        """
        if self._wake_word_detector is None:
            return False
        
        try:
            if self._wake_word_engine == "porcupine":
                # Convert to Porcupine format (int16 array)
                pcm = np.frombuffer(audio_chunk, dtype=np.int16)
                result = self._wake_word_detector.process(pcm)
                return result >= 0
            
            elif self._wake_word_engine == "openwakeword":
                # OpenWakeWord expects specific format
                prediction = self._wake_word_detector.predict(audio_chunk)
                return any(score > 0.5 for score in prediction.values())
            
        except Exception as e:
            logger.error(f"Wake word detection error: {e}")
        
        return False
    
    def _is_speech(self, audio_chunk: bytes) -> bool:
        """
        Check if audio chunk contains speech using VAD.
        
        Args:
            audio_chunk: Raw int16 audio data
            
        Returns:
            True if speech detected
        """
        if self._use_energy_vad:
            # Energy-based VAD fallback
            pcm = np.frombuffer(audio_chunk, dtype=np.int16)
            energy = np.sqrt(np.mean(pcm.astype(np.float64) ** 2))
            return energy > self._energy_threshold
        
        # WebRTC VAD
        frame_duration = 30  # ms
        frame_size = int(self.sample_rate * frame_duration / 1000) * 2  # 16-bit
        
        if len(audio_chunk) < frame_size:
            return False
        
        frame = audio_chunk[:frame_size]
        
        try:
            return self._vad.is_speech(frame, self.sample_rate)
        except Exception:
            return False
    
    def _capture_speech(self, timeout: float = 30.0) -> Optional[bytes]:
        """
        Capture speech until silence detected or timeout.
        
        Args:
            timeout: Maximum capture time in seconds
            
        Returns:
            Captured audio data or None
        """
        logger.info("Starting speech capture")
        audio_buffer = bytearray()
        silence_frames = 0
        max_silence_frames = int(1.0 * self.sample_rate / self.chunk_size)  # 1 second silence
        min_speech_frames = int(0.5 * self.sample_rate / self.chunk_size)   # 0.5 second minimum
        speech_frames = 0
        
        start_time = time.time()
        
        while self._running and (time.time() - start_time) < timeout:
            chunk = self._read_chunk(timeout=0.5)
            if chunk is None:
                continue
                
            if self._is_speech(chunk):
                speech_frames += 1
                silence_frames = 0
                audio_buffer.extend(chunk)
            else:
                silence_frames += 1
                if speech_frames > min_speech_frames:
                    audio_buffer.extend(chunk)
            
            # Stop on silence after speech
            if speech_frames > min_speech_frames and silence_frames > max_silence_frames:
                break
            
            # Stop on max duration
            if speech_frames > int(timeout * self.sample_rate / self.chunk_size):
                break
        
        if speech_frames > min_speech_frames:
            logger.info(f"Captured {len(audio_buffer)} bytes of audio")
            return bytes(audio_buffer)
        else:
            logger.info("No speech detected")
            return None
    
    def _listen_loop(self):
        """Main listening loop."""
        logger.info("Listening loop started")
        
        while self._running:
            chunk = self._read_chunk(timeout=0.5)
            if chunk is None:
                continue
            
            with self._lock:
                current_state = self.state
            
            if current_state == ListeningState.IDLE:
                # Check for wake word
                if self._process_audio_chunk(chunk):
                    logger.info("Wake word detected!")
                    
                    with self._lock:
                        self.state = ListeningState.LISTENING
                    
                    if self._wake_word_callback:
                        self._wake_word_callback()
                    
                    # Capture speech
                    captured_audio = self._capture_speech()
                    
                    if captured_audio and self._audio_callback:
                        with self._lock:
                            self.state = ListeningState.PROCESSING
                        self._audio_callback(captured_audio)
                    
                    with self._lock:
                        self.state = ListeningState.IDLE
    
    def start_wake_word_detection(self, 
                                   wake_word_callback: Callable,
                                   audio_callback: Callable[[bytes], None]):
        """
        Start wake word detection mode.
        
        Args:
            wake_word_callback: Called when wake word detected
            audio_callback: Called with captured audio after wake word
        """
        self._wake_word_callback = wake_word_callback
        self._audio_callback = audio_callback
        
        self._init_audio()
        self._init_wake_word_detector()
        
        self._running = True
        self.state = ListeningState.IDLE
        
        self._listen_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._listen_thread.start()
        
        logger.info("Wake word detection started")
    
    def start_continuous_listening(self, callback: Callable[[bytes], None]):
        """
        Start continuous listening mode (no wake word).
        
        Args:
            callback: Called with captured audio segments
        """
        self._audio_callback = callback
        self._init_audio()
        
        self._running = True
        self.state = ListeningState.LISTENING
        
        def continuous_loop():
            """Continuous listening loop with VAD."""
            logger.info("Continuous listening started")
            
            while self._running:
                audio_data = self._capture_speech(timeout=10.0)
                if audio_data:
                    callback(audio_data)
        
        self._listen_thread = threading.Thread(target=continuous_loop, daemon=True)
        self._listen_thread.start()
    
    def stop(self):
        """Stop listening and cleanup resources."""
        logger.info("Stopping voice listener...")
        self._running = False
        
        if self._listen_thread:
            self._listen_thread.join(timeout=2.0)
        
        if self._stream:
            self._stream.stop()
            self._stream.close()
        
        if self._wake_word_detector:
            if self._wake_word_engine == "porcupine":
                self._wake_word_detector.delete()
        
        logger.info("Voice listener stopped")
    
    def get_state(self) -> ListeningState:
        """Get current listening state."""
        with self._lock:
            return self.state
    
    @staticmethod
    def list_audio_devices():
        """List available audio input devices."""
        devices = []
        
        for i, dev in enumerate(sd.query_devices()):
            if dev['max_input_channels'] > 0:
                devices.append({
                    "index": i,
                    "name": dev['name'],
                    "channels": dev['max_input_channels'],
                    "sample_rate": dev['default_samplerate']
                })
        
        return devices