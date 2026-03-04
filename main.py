#!/usr/bin/env python3
"""
AURA - AI Voice Assistant
Main entry point for the desktop AI assistant system.

This module initializes all components and orchestrates the voice assistant
workflow: wake word detection → speech recognition → LLM processing → 
action execution → text-to-speech response.

Usage:
    python main.py                    # Start normally
    python main.py --no-wake-word     # Start without wake word (always listening)
    python main.py --text-mode        # Text-only mode (no voice)
    python main.py --config custom.yaml
"""

import asyncio
import signal
import sys
import threading
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.config import Config
# Voice modules are imported lazily in properties to support text-mode
# on systems without audio dependencies (e.g. Python 3.13+ removed audioop)
from brain.llm_agent import LLMAgent
from brain.command_parser import CommandParser, CommandType
from actions.action_executor import ActionExecutor
from memory.conversation_memory import ConversationMemory
from utils.logger import get_logger
from utils.metrics import PerformanceMonitor

console = Console()
logger = get_logger(__name__)


class AURACore:
    """
    Core orchestrator for the AURA voice assistant.
    
    Manages the complete pipeline:
    1. Voice input capture
    2. Speech-to-text conversion
    3. LLM reasoning and command parsing
    4. Action execution
    5. Text-to-speech response
    6. Memory storage
    """
    
    def __init__(self, config_path: Optional[str] = None, 
                 no_wake_word: bool = False,
                 text_mode: bool = False):
        """
        Initialize AURA core components.
        
        Args:
            config_path: Path to custom configuration file
            no_wake_word: If True, skip wake word detection (always listening)
            text_mode: If True, run in text-only mode without voice
        """
        self.config = Config(config_path)
        self.no_wake_word = no_wake_word
        self.text_mode = text_mode
        self.running = False
        self.current_state = "idle"  # idle, listening, processing, speaking
        
        # Performance monitoring
        self.monitor = PerformanceMonitor()
        
        # Initialize components (lazy loading for heavy models)
        self._voice_listener = None
        self._stt = None
        self._tts = None
        self._llm: Optional[LLMAgent] = None
        self._command_parser: Optional[CommandParser] = None
        self._action_executor: Optional[ActionExecutor] = None
        self._memory: Optional[ConversationMemory] = None
        self._ui = None
        
        # Threading
        self._lock = threading.RLock()
        self._processing_thread: Optional[threading.Thread] = None
        
        logger.info("AURA Core initialized")
    
    @property
    def voice_listener(self):
        """Lazy initialization of voice listener."""
        if self._voice_listener is None:
            from core.voice_listener import VoiceListener
            self._voice_listener = VoiceListener(self.config.voice)
        return self._voice_listener
    
    @property
    def stt(self):
        """Lazy initialization of speech-to-text."""
        if self._stt is None:
            from core.speech_to_text import SpeechToText
            self._stt = SpeechToText(self.config.voice.stt)
        return self._stt
    
    @property
    def tts(self):
        """Lazy initialization of text-to-speech."""
        if self._tts is None:
            from core.text_to_speech import TextToSpeech
            self._tts = TextToSpeech(self.config.voice.tts)
        return self._tts
    
    @property
    def llm(self) -> LLMAgent:
        """Lazy initialization of LLM agent."""
        if self._llm is None:
            self._llm = LLMAgent(self.config.llm)
        return self._llm
    
    @property
    def command_parser(self) -> CommandParser:
        """Lazy initialization of command parser."""
        if self._command_parser is None:
            self._command_parser = CommandParser()
        return self._command_parser
    
    @property
    def action_executor(self) -> ActionExecutor:
        """Lazy initialization of action executor."""
        if self._action_executor is None:
            self._action_executor = ActionExecutor(self.config.actions)
        return self._action_executor
    
    @property
    def memory(self) -> ConversationMemory:
        """Lazy initialization of conversation memory."""
        if self._memory is None:
            self._memory = ConversationMemory(self.config.memory)
        return self._memory
    
    @property
    def ui(self):
        """Lazy initialization of UI."""
        if self._ui is None:
            from ui.assistant_ui import AssistantUI
            self._ui = AssistantUI(self.config.ui, self)
        return self._ui
    
    def _print_banner(self):
        """Display startup banner."""
        banner = Text()
        banner.append("╔══════════════════════════════════════════════════════════╗\n", style="bold cyan")
        banner.append("║                                                          ║\n", style="bold cyan")
        banner.append("║   ", style="bold cyan")
        banner.append("    █████╗ ██╗   ██╗██████╗  █████╗   ", style="bold magenta")
        banner.append("                          ║\n", style="bold cyan")
        banner.append("║   ", style="bold cyan")
        banner.append("   ██╔══██╗██║   ██║██╔══██╗██╔══██╗  ", style="bold magenta")
        banner.append("                          ║\n", style="bold cyan")
        banner.append("║   ", style="bold cyan")
        banner.append("   ███████║██║   ██║██████╔╝███████║  ", style="bold magenta")
        banner.append("                          ║\n", style="bold cyan")
        banner.append("║   ", style="bold cyan")
        banner.append("   ██╔══██║██║   ██║██╔══██╗██╔══██║  ", style="bold magenta")
        banner.append("                          ║\n", style="bold cyan")
        banner.append("║   ", style="bold cyan")
        banner.append("   ██║  ██║╚██████╔╝██║  ██║██║  ██║  ", style="bold magenta")
        banner.append("                          ║\n", style="bold cyan")
        banner.append("║   ", style="bold cyan")
        banner.append("   ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ", style="bold magenta")
        banner.append("                          ║\n", style="bold cyan")
        banner.append("║                                                          ║\n", style="bold cyan")
        banner.append("║          ", style="bold cyan")
        banner.append("AI Voice Assistant for Desktop", style="bold white")
        banner.append("              ║\n", style="bold cyan")
        banner.append("║                                                          ║\n", style="bold cyan")
        banner.append("╚══════════════════════════════════════════════════════════╝", style="bold cyan")
        
        console.print(banner)
        console.print()
        
        # Status panel
        status_info = f"""
[bold]Version:[/bold] {self.config.assistant.version}
[bold]Mode:[/bold] {'Text-only' if self.text_mode else 'Voice + Text'}
[bold]Wake Word:[/bold] {'Disabled' if self.no_wake_word else ', '.join(self.config.assistant.wake_words)}
[bold]LLM Provider:[/bold] {self.config.llm.provider}
[bold]STT Engine:[/bold] {self.config.voice.stt.engine}
[bold]TTS Engine:[/bold] {self.config.voice.tts.engine}
        """.strip()
        
        console.print(Panel(status_info, title="[bold green]System Status", border_style="green"))
        console.print()
    
    def _set_state(self, state: str):
        """Update assistant state and notify UI."""
        with self._lock:
            self.current_state = state
        if self._ui:
            self._ui.update_state(state)
        logger.debug(f"State changed to: {state}")
    
    def _process_voice_command(self, audio_data: bytes):
        """
        Process a captured voice command through the complete pipeline.
        
        Pipeline:
        1. Speech-to-text conversion
        2. LLM reasoning and command extraction
        3. Action execution
        4. Text-to-speech response
        5. Memory storage
        """
        try:
            self._set_state("processing")
            
            with self.monitor.track("stt"):
                # Step 1: Speech-to-Text
                console.print("[dim]🎤 Transcribing...[/dim]")
                transcription = self.stt.transcribe(audio_data)
                
            if not transcription or not transcription.strip():
                logger.warning("Empty transcription received")
                return
            
            user_text = transcription.strip()
            console.print(f"[bold blue]You:[/bold blue] {user_text}")
            
            # Process the command
            self._process_command(user_text)
            
        except Exception as e:
            logger.exception("Error processing voice command")
            error_msg = f"I encountered an error: {str(e)}"
            console.print(f"[bold red]Error:[/bold red] {error_msg}")
            if not self.text_mode:
                self.tts.speak("I'm sorry, I encountered an error processing your request.")
    
    def _process_command(self, user_text: str):
        """
        Process a text command through LLM and action execution.
        
        Args:
            user_text: The user's input text
        """
        try:
            # Get conversation context
            context = self.memory.get_recent_context()
            
            with self.monitor.track("llm"):
                # Step 2: LLM Processing
                console.print("[dim]🧠 Thinking...[/dim]")
                llm_response = self.llm.process(user_text, context)
            
            # Step 3: Command Parsing
            parsed_command = self.command_parser.parse(llm_response)
            
            # Handle different response types
            if parsed_command.type == CommandType.ACTION:
                # Execute action
                self._execute_action(parsed_command, user_text)
            
            elif parsed_command.type == CommandType.QUERY:
                # Direct response (knowledge question, etc.)
                response_text = parsed_command.response
                console.print(f"[bold green]AURA:[/bold green] {response_text}")
                
                # Store in memory
                self.memory.add_exchange(user_text, response_text)
                
                # Speak response
                if not self.text_mode:
                    self._set_state("speaking")
                    with self.monitor.track("tts"):
                        self.tts.speak(response_text)
            
            elif parsed_command.type == CommandType.CONVERSATION:
                # Casual conversation
                response_text = parsed_command.response
                console.print(f"[bold green]AURA:[/bold green] {response_text}")
                self.memory.add_exchange(user_text, response_text)
                
                if not self.text_mode:
                    self._set_state("speaking")
                    with self.monitor.track("tts"):
                        self.tts.speak(response_text)
            
            elif parsed_command.type == CommandType.CLARIFICATION:
                # Need more information
                response_text = parsed_command.response
                console.print(f"[bold yellow]AURA:[/bold yellow] {response_text}")
                
                if not self.text_mode:
                    self._set_state("speaking")
                    with self.monitor.track("tts"):
                        self.tts.speak(response_text)
            
        except Exception as e:
            logger.exception("Error in command processing")
            raise
    
    def _execute_action(self, parsed_command, user_text: str):
        """
        Execute a parsed action command.
        
        Args:
            parsed_command: The parsed command object
            user_text: Original user text for memory
        """
        action = parsed_command.action
        params = parsed_command.parameters
        
        # Check if confirmation is needed
        if action in self.config.security.require_confirmation_for:
            if not self._confirm_action(action, params):
                console.print("[dim]Action cancelled by user.[/dim]")
                return
        
        console.print(f"[dim]⚡ Executing: {action}[/dim]")
        
        with self.monitor.track("action"):
            result = self.action_executor.execute(action, params)
        
        # Generate response based on result
        if result.success:
            response = result.message or f"I've completed the {action} task."
        else:
            response = f"I couldn't complete the task: {result.message}"
        
        console.print(f"[bold green]AURA:[/bold green] {response}")
        
        # Store in memory
        self.memory.add_exchange(user_text, response, {
            "action": action,
            "params": params,
            "result": result.to_dict()
        })
        
        # Speak response
        if not self.text_mode:
            self._set_state("speaking")
            with self.monitor.track("tts"):
                self.tts.speak(response)
    
    def _confirm_action(self, action: str, params: dict) -> bool:
        """
        Ask user for confirmation before executing sensitive actions.
        
        Args:
            action: The action to confirm
            params: Action parameters
            
        Returns:
            True if user confirms, False otherwise
        """
        param_str = ", ".join([f"{k}={v}" for k, v in params.items()])
        confirm_text = f"This will {action} with parameters: {param_str}. Proceed?"
        
        console.print(f"[bold yellow]⚠️  Confirmation Required:[/bold yellow] {confirm_text}")
        
        if self.text_mode:
            response = input("(yes/no): ").lower().strip()
            return response in ("yes", "y", "yeah", "sure")
        else:
            # Voice confirmation
            self.tts.speak(confirm_text)
            # TODO: Implement voice confirmation
            return True
    
    def _on_wake_word_detected(self):
        """Callback when wake word is detected."""
        console.print("[bold cyan]🔔 Wake word detected![/bold cyan]")
        self._set_state("listening")
        
        # Play acknowledgment sound (optional)
        if not self.text_mode:
            self.tts.play_acknowledgment()
    
    def _on_audio_captured(self, audio_data: bytes):
        """Callback when audio is captured after wake word."""
        # Process in separate thread to not block audio capture
        if self._processing_thread and self._processing_thread.is_alive():
            logger.warning("Previous command still processing, ignoring new audio")
            return
        
        self._processing_thread = threading.Thread(
            target=self._process_voice_command,
            args=(audio_data,)
        )
        self._processing_thread.start()
    
    def start(self):
        """Start the AURA assistant."""
        self.running = True
        self._print_banner()
        
        # Initialize memory
        self.memory.initialize()
        
        # Start UI (skip in text mode)
        if not self.text_mode:
            try:
                if hasattr(self.config, 'ui') and getattr(self.config.ui, 'enabled', True):
                    # QApplication must be created BEFORE any QWidget
                    try:
                        from PyQt6.QtWidgets import QApplication
                        app = QApplication.instance()
                        if app is None:
                            app = QApplication(sys.argv)
                    except ImportError:
                        logger.warning("PyQt6 not installed, running without GUI")
                        app = None
                    
                    if app is not None:
                        self.ui.start()
            except Exception as e:
                logger.warning(f"Could not start UI: {e}")
        
        if self.text_mode:
            self._run_text_mode()
        else:
            self._run_voice_mode()
    
    def _run_voice_mode(self):
        """Run in voice interaction mode."""
        console.print("[bold green]🎙️  Voice mode active. Say the wake word to begin.[/bold green]")
        console.print(f"[dim]Wake words: {', '.join(self.config.assistant.wake_words)}[/dim]")
        console.print("[dim]Press Ctrl+C to exit[/dim]\n")
        
        try:
            if self.no_wake_word:
                # Continuous listening mode
                self.voice_listener.start_continuous_listening(
                    callback=self._on_audio_captured
                )
            else:
                # Wake word detection mode
                self.voice_listener.start_wake_word_detection(
                    wake_word_callback=self._on_wake_word_detected,
                    audio_callback=self._on_audio_captured
                )
            
            # Keep main thread alive
            while self.running:
                import time
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            console.print("\n[dim]Shutting down...[/dim]")
        finally:
            self.stop()
    
    def _run_text_mode(self):
        """Run in text-only interaction mode."""
        console.print("[bold green]⌨️  Text mode active. Type your commands.[/bold green]")
        console.print("[dim]Type 'exit' or 'quit' to close[/dim]\n")
        
        try:
            while self.running:
                user_input = console.input("[bold blue]You:[/bold blue] ").strip()
                
                if user_input.lower() in ("exit", "quit", "bye"):
                    console.print("[dim]Goodbye![/dim]")
                    break
                
                if not user_input:
                    continue
                
                self._process_command(user_input)
                console.print()
                
        except KeyboardInterrupt:
            console.print("\n[dim]Shutting down...[/dim]")
        finally:
            self.stop()
    
    def stop(self):
        """Stop the AURA assistant and cleanup resources."""
        logger.info("Stopping AURA...")
        self.running = False
        
        # Stop voice listener
        if self._voice_listener:
            self._voice_listener.stop()
        
        # Stop UI
        if self._ui:
            self._ui.stop()
        
        # Print performance summary
        self.monitor.print_summary()
        
        console.print("[bold green]✓ AURA stopped. Goodbye![/bold green]")


@click.command()
@click.option("--config", "-c", type=click.Path(exists=True), 
              help="Path to custom configuration file")
@click.option("--no-wake-word", "-n", is_flag=True,
              help="Disable wake word detection (always listening)")
@click.option("--text-mode", "-t", is_flag=True,
              help="Run in text-only mode (no voice)")
@click.option("--verbose", "-v", is_flag=True,
              help="Enable verbose logging")
def main(config: Optional[str], no_wake_word: bool, text_mode: bool, verbose: bool):
    """
    AURA - AI Voice Assistant for Desktop
    
    A powerful, modular AI assistant that can control your computer
    through voice commands, automate tasks, and provide intelligent responses.
    """
    # Setup logging level
    if verbose:
        import logging
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Create and start AURA
    aura = AURACore(
        config_path=config,
        no_wake_word=no_wake_word,
        text_mode=text_mode
    )
    
    # Setup signal handlers for graceful shutdown
    def signal_handler(sig, frame):
        console.print("\n[dim]Received interrupt signal...[/dim]")
        aura.stop()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start AURA
    aura.start()


if __name__ == "__main__":
    main()