import html

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTextEdit,
    QLineEdit,
    QPushButton,
    QFrame,
    QComboBox
)

from PySide6.QtCore import QThread, Signal

from ai.ollama_client import OllamaClient
from ai.kilo_client import KiloClient
from browser.browsing_client import BrowsingClient
from voice.speech_to_text import SpeechToText
from interface.jarvis_orb import JarvisOrb


class AIWorker(QThread):

    response_received = Signal(str)

    def __init__(self, ai_client, question):
        super().__init__()

        self.ai_client = ai_client
        self.question = question

    def run(self):

        try:
            response = self.ai_client.ask(self.question)

        except Exception as error:
            response = f"NOX error: {error}"

        self.response_received.emit(response)


class VoiceWorker(QThread):

    transcription_ready = Signal(object, str)
    error_occurred = Signal(str)

    def __init__(self, speech_recognizer=None):
        super().__init__()

        self.speech_recognizer = speech_recognizer

    def run(self):

        try:

            if self.speech_recognizer is None:
                self.speech_recognizer = SpeechToText()

            text = self.speech_recognizer.listen()

            self.transcription_ready.emit(
                self.speech_recognizer,
                text
            )

        except Exception as error:

            self.error_occurred.emit(str(error))


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("NOX | AI Assistant")
        self.setMinimumSize(900, 600)
        self.resize(1100, 700)

        # AI CLIENTS

        self.ai_client = OllamaClient()
        self.kilo_client = KiloClient()
        self.browsing_client = BrowsingClient()

        # WORKERS

        self.worker = None
        self.voice_worker = None

        # SPEECH RECOGNITION

        self.speech_recognizer = None

        self.create_interface()
        self.apply_styles()

    def apply_styles(self):

        self.setStyleSheet("""

            QMainWindow {
                background-color: #03050a;
            }

            QWidget {
                color: #fff3d6;
                font-family: Segoe UI;
            }

            QFrame#Header {
                background-color: transparent;
                border-bottom: 1px solid #4a3416;
            }

            QTextEdit#ChatArea {
                background-color: transparent;
                border: none;
                padding: 20px;
                font-size: 14px;
                selection-background-color: #6b4a14;
            }

            QLineEdit#MessageInput {
                background-color: rgba(10, 10, 16, 215);
                border: 1px solid #6b4a14;
                border-radius: 12px;
                padding: 14px;
                font-size: 14px;
                color: #fff6e0;
            }

            QLineEdit#MessageInput:focus {
                border: 1px solid #ffba38;
            }

            QPushButton {
                background-color: #1a1206;
                color: #ffba38;
                border: 1px solid #6b4a14;
                border-radius: 10px;
                padding: 12px 20px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #2a1c08;
            }

            QPushButton:disabled {
                color: #8a7450;
                background-color: #120d05;
                border-color: #3a2a10;
            }

            QPushButton#SendButton {
                background-color: #d9961f;
                color: #0a0700;
                border: none;
            }

            QPushButton#SendButton:hover {
                background-color: #ffba38;
            }

            QPushButton#MicButton {
                font-size: 18px;
                padding: 8px;
            }

            QComboBox#ProviderSelector {
                background-color: rgba(10, 10, 16, 215);
                color: #ffba38;
                border: 1px solid #6b4a14;
                border-radius: 8px;
                padding: 9px 12px;
                min-width: 150px;
                font-size: 11px;
                font-weight: bold;
            }

            QComboBox#ProviderSelector QAbstractItemView {
                background-color: #0a0a0f;
                color: #fff3d6;
                selection-background-color: #2a1c08;
                border: 1px solid #6b4a14;
            }

        """)

    def create_interface(self):

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # MAIN CONTENT

        content = QWidget()
        content_layout = QVBoxLayout(content)

        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # HEADER

        header = QFrame()
        header.setObjectName("Header")
        header.setFixedHeight(75)

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(25, 10, 25, 10)

        # PROVIDER SELECTOR

        self.provider_selector = QComboBox()
        self.provider_selector.setObjectName("ProviderSelector")

        self.provider_selector.addItem(
            "OLLAMA • LOCAL",
            "ollama"
        )

        self.provider_selector.addItem(
            "KILO • ONLINE",
            "kilo"
        )

        self.provider_selector.addItem(
            "KILO + GOOGLE",
            "google"
        )

        self.provider_selector.setCurrentIndex(0)

        header_layout.addStretch()
        header_layout.addWidget(self.provider_selector)

        # CHAT AREA

        self.chat_area = QTextEdit()
        self.chat_area.setObjectName("ChatArea")
        self.chat_area.setReadOnly(True)

        # Keep the viewport transparent so the orb shows through the chat
        self.chat_area.viewport().setAutoFillBackground(False)

        self.chat_area.setHtml("""
            <div style="margin-top: 35px;">

                <p style="color: #ffba38; font-weight: bold;">
                    NOX
                </p>

                <p style="color: #ffe9bf;">
                    Hello! I am NOX, your personal AI assistant.
                    You can type or use the microphone to communicate with me.
                </p>

            </div>
        """)

        # INPUT AREA

        input_container = QWidget()

        input_layout = QHBoxLayout(input_container)
        input_layout.setContentsMargins(20, 15, 20, 20)
        input_layout.setSpacing(10)

        self.message_input = QLineEdit()
        self.message_input.setObjectName("MessageInput")

        self.message_input.setPlaceholderText(
            "Ask NOX anything..."
        )

        self.mic_button = QPushButton("🎙")
        self.mic_button.setObjectName("MicButton")
        self.mic_button.setFixedWidth(55)
        self.mic_button.setToolTip("Click to speak")

        self.send_button = QPushButton("SEND")
        self.send_button.setObjectName("SendButton")

        input_layout.addWidget(self.message_input)
        input_layout.addWidget(self.mic_button)
        input_layout.addWidget(self.send_button)

        # BUTTON CONNECTIONS

        self.send_button.clicked.connect(
            self.send_message
        )

        self.message_input.returnPressed.connect(
            self.send_message
        )

        self.mic_button.clicked.connect(
            self.start_voice_input
        )

        # ASSEMBLE WINDOW

        content_layout.addWidget(header)
        content_layout.addWidget(self.chat_area, 1)
        content_layout.addWidget(input_container)

        main_layout.addWidget(content)

        # JARVIS ORB
        # Sits behind the chat, fills the window, and ignores the mouse.

        self.orb = JarvisOrb(content)
        self.orb.setGeometry(content.rect())
        self.orb.lower()
        self.orb.show()

    def send_message(self):

        question = self.message_input.text().strip()

        if not question:
            return

        if self.worker is not None:
            return

        safe_question = html.escape(question)

        self.chat_area.append(
            f"""
            <p style="color: #ff9f3a; font-weight: bold;">YOU</p>
            <p style="color: #fff6e0;">{safe_question}</p>
            """
        )

        self.message_input.clear()
        self.orb.set_state("thinking")

        self.send_button.setEnabled(False)
        self.message_input.setEnabled(False)
        self.mic_button.setEnabled(False)

        selected_provider = self.provider_selector.currentData()

        if selected_provider == "google":

            selected_client = self.browsing_client

        elif selected_provider == "kilo":

            selected_client = self.kilo_client

        else:

            selected_client = self.ai_client

        self.chat_area.append(
            '<p style="color: #b89a60;">NOX is thinking...</p>'
        )

        self.worker = AIWorker(
            selected_client,
            question
        )

        self.worker.response_received.connect(
            self.display_response
        )

        self.worker.finished.connect(
            self.request_finished
        )

        self.worker.start()

    def display_response(self, response):

        safe_response = html.escape(str(response)).replace(
            "\n", "<br>"
        )

        self.chat_area.append(
            f"""
            <p style="color: #ffba38; font-weight: bold;">NOX</p>
            <p style="color: #ffe9bf;">{safe_response}</p>
            """
        )

        duration = min(max(len(str(response)) * 45, 2000), 15000)
        self.orb.speak_for(duration)

    def request_finished(self):

        self.worker = None

        self.send_button.setEnabled(True)
        self.message_input.setEnabled(True)
        self.mic_button.setEnabled(True)

        self.message_input.setFocus()

    def start_voice_input(self):

        if self.voice_worker is not None:
            return

        if self.worker is not None:
            return

        self.mic_button.setEnabled(False)
        self.send_button.setEnabled(False)
        self.message_input.setEnabled(False)

        self.orb.set_state("listening")

        self.chat_area.append(
            '<p style="color: #fff0be;">'
            'NOX: Listening... Speak now.'
            '</p>'
        )

        self.voice_worker = VoiceWorker(
            self.speech_recognizer
        )

        self.voice_worker.transcription_ready.connect(
            self.voice_transcription_received
        )

        self.voice_worker.error_occurred.connect(
            self.voice_error
        )

        self.voice_worker.finished.connect(
            self.voice_finished
        )

        self.voice_worker.start()

    def voice_transcription_received(self, recognizer, text):

        self.speech_recognizer = recognizer

        if text.strip():

            self.message_input.setText(text)

            self.send_message()

        else:

            self.orb.set_state("idle")

            self.chat_area.append(
                '<p style="color: #f0b44d;">'
                'NOX: I could not recognize your speech. Try again.'
                '</p>'
            )

    def voice_error(self, error):

        self.orb.set_state("idle")

        self.chat_area.append(
            f'<p style="color: #ff6464;">'
            f'Voice error: {html.escape(error)}'
            f'</p>'
        )

    def voice_finished(self):

        self.voice_worker = None

        self.mic_button.setEnabled(True)

        if self.worker is None:

            self.send_button.setEnabled(True)
            self.message_input.setEnabled(True)