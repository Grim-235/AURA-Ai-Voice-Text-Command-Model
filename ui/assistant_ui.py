"""
Assistant UI Module

Modern desktop interface for AURA using PyQt6.
Features:
- Animated microphone indicator
- Conversation panel
- Assistant avatar with animations
- Command history
- Settings panel
- Audio visualizer
"""

import sys
import threading
from typing import Optional, TYPE_CHECKING

import numpy as np
from PyQt6.QtCore import (QThread, QTimer, Qt, pyqtSignal, 
                          QPropertyAnimation, QEasingCurve, QPoint, QSize)
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QBrush, QLinearGradient
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QTextEdit, QLineEdit, QPushButton,
                             QLabel, QFrame, QSplitter, QListWidget, QListWidgetItem,
                             QTabWidget, QSlider, QComboBox, QCheckBox, QSystemTrayIcon,
                             QMenu, QGraphicsDropShadowEffect)

from core.config import UIConfig
from utils.logger import get_logger

if TYPE_CHECKING:
    from main import AURACore

logger = get_logger(__name__)


class AudioVisualizer(QWidget):
    """
    Real-time audio visualizer widget.
    
    Displays audio waveform with smooth animations.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(100)
        self.setMaximumHeight(150)
        
        # Audio data buffer
        self.audio_data = np.zeros(64)
        self.smoothed_data = np.zeros(64)
        
        # Animation
        self._animation_timer = QTimer(self)
        self._animation_timer.timeout.connect(self._animate)
        self._animation_timer.start(30)  # ~33 FPS
        
        # Color
        self.color = QColor("#6366f1")
        self.bg_color = QColor("#1e1e2e")
        
        self.setStyleSheet("background-color: transparent;")
    
    def update_audio(self, data: np.ndarray):
        """Update audio data for visualization."""
        # Resample to fixed size
        if len(data) != len(self.audio_data):
            indices = np.linspace(0, len(data) - 1, len(self.audio_data))
            self.audio_data = np.interp(indices, range(len(data)), data)
        else:
            self.audio_data = data
    
    def _animate(self):
        """Animation frame update."""
        # Smooth the data
        alpha = 0.3
        self.smoothed_data = alpha * self.audio_data + (1 - alpha) * self.smoothed_data
        self.update()
    
    def paintEvent(self, event):
        """Paint the visualizer."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        width = self.width()
        height = self.height()
        center_y = height // 2
        
        # Background
        painter.fillRect(self.rect(), self.bg_color)
        
        # Draw waveform
        pen = QPen(self.color)
        pen.setWidth(2)
        painter.setPen(pen)
        
        bar_width = width / len(self.smoothed_data)
        
        for i, value in enumerate(self.smoothed_data):
            x = i * bar_width
            bar_height = abs(value) * (height * 0.8)
            
            # Draw bar
            painter.drawLine(
                int(x + bar_width / 2),
                int(center_y - bar_height / 2),
                int(x + bar_width / 2),
                int(center_y + bar_height / 2)
            )


class AnimatedAvatar(QWidget):
    """
    Animated assistant avatar.
    
    Displays a pulsing circle that animates based on assistant state.
    """
    
    state_changed = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(120, 120)
        self.setMaximumSize(200, 200)
        
        self._state = "idle"  # idle, listening, processing, speaking
        self._pulse_size = 0
        self._pulse_opacity = 1.0
        
        # Animation timer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_animation)
        self._timer.start(50)
        
        # Colors for different states
        self._colors = {
            "idle": QColor("#6366f1"),
            "listening": QColor("#22c55e"),
            "processing": QColor("#f59e0b"),
            "speaking": QColor("#3b82f6")
        }
    
    def set_state(self, state: str):
        """Set avatar state."""
        self._state = state
        self.state_changed.emit(state)
        self.update()
    
    def _update_animation(self):
        """Update animation frame."""
        self._pulse_size = (self._pulse_size + 2) % 40
        self._pulse_opacity = 1.0 - (self._pulse_size / 40)
        self.update()
    
    def paintEvent(self, event):
        """Paint the avatar."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        width = self.width()
        height = self.height()
        center_x = width // 2
        center_y = height // 2
        
        color = self._colors.get(self._state, self._colors["idle"])
        
        # Draw pulse effect
        pulse_color = QColor(color)
        pulse_color.setAlphaF(self._pulse_opacity * 0.3)
        pulse_radius = min(width, height) // 2 - 10 + self._pulse_size
        
        painter.setBrush(QBrush(pulse_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(
            center_x - pulse_radius,
            center_y - pulse_radius,
            pulse_radius * 2,
            pulse_radius * 2
        )
        
        # Draw main circle
        main_radius = min(width, height) // 2 - 15
        
        # Gradient
        gradient = QLinearGradient(0, 0, 0, height)
        gradient.setColorAt(0, color.lighter(120))
        gradient.setColorAt(1, color)
        
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(
            center_x - main_radius,
            center_y - main_radius,
            main_radius * 2,
            main_radius * 2
        )
        
        # Draw state icon
        painter.setPen(QPen(QColor("white"), 3))
        
        if self._state == "idle":
            # Draw simple face
            eye_y = center_y - main_radius // 4
            painter.drawEllipse(center_x - main_radius // 3, eye_y, 8, 8)
            painter.drawEllipse(center_x + main_radius // 3 - 8, eye_y, 8, 8)
            painter.drawArc(
                center_x - main_radius // 3,
                center_y,
                main_radius * 2 // 3,
                main_radius // 2,
                0 * 16,
                -180 * 16
            )
        elif self._state == "listening":
            # Draw microphone icon
            painter.drawEllipse(center_x - 5, center_y - 15, 10, 15)
            painter.drawLine(center_x, center_y, center_x, center_y + 10)
            painter.drawArc(center_x - 12, center_y - 5, 24, 20, 0, -180 * 16)


class ConversationPanel(QTextEdit):
    """
    Conversation display panel.
    
    Shows conversation history with styled messages.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e2e;
                color: #cdd6f4;
                border: none;
                border-radius: 10px;
                padding: 15px;
                font-size: 14px;
                line-height: 1.5;
            }
        """)
        
        # Message styles
        self._user_style = "color: #89b4fa; font-weight: bold;"
        self._assistant_style = "color: #a6e3a1; font-weight: bold;"
        self._system_style = "color: #6c7086; font-style: italic;"
    
    def add_user_message(self, text: str):
        """Add user message to conversation."""
        self.append(f'<span style="{self._user_style}">You:</span> {text}')
        self._scroll_to_bottom()
    
    def add_assistant_message(self, text: str):
        """Add assistant message to conversation."""
        self.append(f'<span style="{self._assistant_style}">AURA:</span> {text}')
        self._scroll_to_bottom()
    
    def add_system_message(self, text: str):
        """Add system message to conversation."""
        self.append(f'<span style="{self._system_style}">• {text}</span>')
        self._scroll_to_bottom()
    
    def _scroll_to_bottom(self):
        """Scroll to the bottom of the conversation."""
        scrollbar = self.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def clear_conversation(self):
        """Clear all conversation."""
        self.clear()


class SettingsPanel(QWidget):
    """
    Settings configuration panel.
    """
    
    settings_changed = pyqtSignal(str, object)
    
    def __init__(self, config: UIConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup settings UI."""
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        
        # Theme settings
        theme_group = QFrame()
        theme_group.setStyleSheet("""
            QFrame {
                background-color: #313244;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        theme_layout = QVBoxLayout(theme_group)
        
        theme_label = QLabel("Theme")
        theme_label.setStyleSheet("color: #cdd6f4; font-weight: bold; font-size: 14px;")
        theme_layout.addWidget(theme_label)
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light", "Auto"])
        self.theme_combo.setCurrentText(self.config.theme.capitalize())
        self.theme_combo.currentTextChanged.connect(
            lambda t: self.settings_changed.emit("theme", t.lower())
        )
        theme_layout.addWidget(self.theme_combo)
        
        layout.addWidget(theme_group)
        
        # Voice settings
        voice_group = QFrame()
        voice_group.setStyleSheet("""
            QFrame {
                background-color: #313244;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        voice_layout = QVBoxLayout(voice_group)
        
        voice_label = QLabel("Voice Settings")
        voice_label.setStyleSheet("color: #cdd6f4; font-weight: bold; font-size: 14px;")
        voice_layout.addWidget(voice_label)
        
        # TTS Engine
        tts_label = QLabel("TTS Engine")
        tts_label.setStyleSheet("color: #a6adc8;")
        voice_layout.addWidget(tts_label)
        
        self.tts_combo = QComboBox()
        self.tts_combo.addItems(["Coqui", "Edge TTS", "System"])
        voice_layout.addWidget(self.tts_combo)
        
        # Volume slider
        volume_layout = QHBoxLayout()
        volume_label = QLabel("Volume")
        volume_label.setStyleSheet("color: #a6adc8;")
        volume_layout.addWidget(volume_label)
        
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(90)
        volume_layout.addWidget(self.volume_slider)
        
        voice_layout.addLayout(volume_layout)
        layout.addWidget(voice_group)
        
        # LLM settings
        llm_group = QFrame()
        llm_group.setStyleSheet("""
            QFrame {
                background-color: #313244;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        llm_layout = QVBoxLayout(llm_group)
        
        llm_label = QLabel("LLM Provider")
        llm_label.setStyleSheet("color: #cdd6f4; font-weight: bold; font-size: 14px;")
        llm_layout.addWidget(llm_label)
        
        self.llm_combo = QComboBox()
        self.llm_combo.addItems(["Ollama (Local)", "OpenAI", "Anthropic"])
        llm_layout.addWidget(self.llm_combo)
        
        layout.addWidget(llm_group)
        
        # Spacer
        layout.addStretch()


class AssistantUI(QMainWindow):
    """
    Main AURA Assistant UI window.
    
    Provides a modern, minimal interface for interacting with the assistant.
    """
    
    text_submitted = pyqtSignal(str)
    settings_requested = pyqtSignal()
    
    def __init__(self, config: UIConfig, core: Optional["AURACore"] = None):
        super().__init__()
        self.config = config
        self.core = core
        
        self.setWindowTitle(f"{config.window.get('title', 'AURA')} - AI Voice Assistant")
        self.setMinimumSize(
            config.window.get('min_width', 800),
            config.window.get('min_height', 600)
        )
        self.resize(
            config.window.get('width', 1200),
            config.window.get('height', 800)
        )
        
        # Setup UI
        self._setup_ui()
        self._setup_tray()
        self._apply_theme()
    
    def _setup_ui(self):
        """Setup the main UI."""
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        
        # Main layout
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Left panel - Avatar and visualizer
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setSpacing(20)
        
        # Avatar
        self.avatar = AnimatedAvatar()
        left_layout.addWidget(self.avatar, alignment=Qt.AlignmentFlag.AlignCenter)
        
        # Visualizer
        self.visualizer = AudioVisualizer()
        left_layout.addWidget(self.visualizer)
        
        # Status label
        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("""
            QLabel {
                color: #6c7086;
                font-size: 12px;
                padding: 10px;
            }
        """)
        left_layout.addWidget(self.status_label)
        
        left_layout.addStretch()
        
        # Right panel - Conversation and input
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(15)
        
        # Conversation panel
        self.conversation = ConversationPanel()
        right_layout.addWidget(self.conversation, stretch=1)
        
        # Input area
        input_frame = QFrame()
        input_frame.setStyleSheet("""
            QFrame {
                background-color: #313244;
                border-radius: 10px;
                padding: 5px;
            }
        """)
        input_layout = QHBoxLayout(input_frame)
        input_layout.setSpacing(10)
        input_layout.setContentsMargins(10, 5, 10, 5)
        
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Type a command or message...")
        self.input_field.setStyleSheet("""
            QLineEdit {
                background-color: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 8px;
                padding: 12px 15px;
                font-size: 14px;
            }
            QLineEdit:focus {
                background-color: #585b70;
            }
        """)
        self.input_field.returnPressed.connect(self._on_submit)
        input_layout.addWidget(self.input_field, stretch=1)
        
        self.send_button = QPushButton("Send")
        self.send_button.setStyleSheet("""
            QPushButton {
                background-color: #6366f1;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 25px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #818cf8;
            }
            QPushButton:pressed {
                background-color: #4f46e5;
            }
        """)
        self.send_button.clicked.connect(self._on_submit)
        input_layout.addWidget(self.send_button)
        
        # Mic button
        self.mic_button = QPushButton("🎤")
        self.mic_button.setStyleSheet("""
            QPushButton {
                background-color: #45475a;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 15px;
                font-size: 16px;
            }
            QPushButton:hover {
                background-color: #585b70;
            }
            QPushButton:checked {
                background-color: #22c55e;
            }
        """)
        self.mic_button.setCheckable(True)
        self.mic_button.clicked.connect(self._on_mic_toggle)
        input_layout.addWidget(self.mic_button)
        
        right_layout.addWidget(input_frame)
        
        # Add panels to splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([350, 850])
        splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #45475a;
                width: 2px;
            }
        """)
        
        main_layout.addWidget(splitter)
        
        # Add welcome message
        self.conversation.add_system_message("Welcome to AURA - AI Voice Assistant")
        self.conversation.add_system_message("Say 'Hey AURA' or type a command to begin")
    
    def _setup_tray(self):
        """Setup system tray icon."""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        
        self.tray_icon = QSystemTrayIcon(self)
        # Use default icon (would be replaced with custom icon)
        self.tray_icon.setToolTip("AURA - AI Voice Assistant")
        
        # Tray menu
        tray_menu = QMenu()
        
        show_action = tray_menu.addAction("Show")
        show_action.triggered.connect(self.show)
        
        hide_action = tray_menu.addAction("Hide")
        hide_action.triggered.connect(self.hide)
        
        tray_menu.addSeparator()
        
        quit_action = tray_menu.addAction("Quit")
        quit_action.triggered.connect(self._on_quit)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        
        if self.config.window.get('show_in_tray', True):
            self.tray_icon.show()
    
    def _apply_theme(self):
        """Apply theme styling."""
        theme = self.config.theme
        
        if theme == "dark":
            self.setStyleSheet("""
                QMainWindow {
                    background-color: #1e1e2e;
                }
                QWidget {
                    background-color: #1e1e2e;
                }
            """)
        else:
            self.setStyleSheet("""
                QMainWindow {
                    background-color: #eff1f5;
                }
                QWidget {
                    background-color: #eff1f5;
                }
            """)
    
    def _on_submit(self):
        """Handle text submission."""
        text = self.input_field.text().strip()
        if text:
            self.conversation.add_user_message(text)
            self.input_field.clear()
            self.text_submitted.emit(text)
    
    def _on_mic_toggle(self):
        """Handle microphone button toggle."""
        if self.mic_button.isChecked():
            self.status_label.setText("Listening...")
            self.avatar.set_state("listening")
        else:
            self.status_label.setText("Ready")
            self.avatar.set_state("idle")
    
    def _on_tray_activated(self, reason):
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.raise_()
                self.activateWindow()
    
    def _on_quit(self):
        """Handle quit action."""
        self.tray_icon.hide()
        QApplication.quit()
    
    def update_state(self, state: str):
        """Update UI based on assistant state."""
        self.avatar.set_state(state)
        
        state_messages = {
            "idle": "Ready",
            "listening": "Listening...",
            "processing": "Thinking...",
            "speaking": "Speaking..."
        }
        
        self.status_label.setText(state_messages.get(state, state))
    
    def add_user_message(self, text: str):
        """Add user message to conversation."""
        self.conversation.add_user_message(text)
    
    def add_assistant_message(self, text: str):
        """Add assistant message to conversation."""
        self.conversation.add_assistant_message(text)
    
    def add_system_message(self, text: str):
        """Add system message to conversation."""
        self.conversation.add_system_message(text)
    
    def start(self):
        """Start the UI."""
        if not self.config.window.get('start_minimized', False):
            self.show()
    
    def stop(self):
        """Stop the UI."""
        if hasattr(self, 'tray_icon'):
            self.tray_icon.hide()
        self.close()
    
    def closeEvent(self, event):
        """Handle window close event."""
        if self.config.window.get('show_in_tray', True) and hasattr(self, 'tray_icon'):
            self.hide()
            event.ignore()
        else:
            event.accept()


def run_ui(core: "AURACore", config: UIConfig):
    """
    Run the UI application.
    
    Args:
        core: AURA core instance
        config: UI configuration
    """
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # Set application font
    font = QFont("Inter", 10)
    app.setFont(font)
    
    window = AssistantUI(config, core)
    
    # Connect signals
    window.text_submitted.connect(lambda t: core._process_command(t))
    
    window.show()
    
    sys.exit(app.exec())