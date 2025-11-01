import sys
import threading
import queue
import json
import time
import os
import subprocess
import sounddevice as sd
import pyttsx3
from vosk import Model, KaldiRecognizer
from rapidfuzz import process
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QGridLayout, QFrame,
    QMessageBox, QVBoxLayout, QSpacerItem, QSizePolicy, QDialog, QPushButton, QHBoxLayout,
    QTextEdit 
)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QThread, pyqtSignal, QMetaObject


# --- Helper function to run external scripts (No change) ---
def run_external_script(script_name):
    """Attempts to execute the external Python script."""
    
    if not os.path.exists(script_name):
        QMessageBox.warning(None, "File Error", f"Cannot find '{script_name}'. Ensure it is in the same directory.")
        return

    if sys.platform.startswith('win'):
        try:
            os.startfile(script_name)
        except Exception as e:
            QMessageBox.critical(None, "Execution Error", f"Failed to open {script_name}: {e}")
    else:
        try:
            # Prefer python3 on Unix-like systems
            subprocess.Popen(['python3', script_name], close_fds=True)
        except FileNotFoundError:
             try:
                subprocess.Popen(['python', script_name], close_fds=True)
             except Exception as e:
                 QMessageBox.critical(None, "Execution Error", f"Failed to execute {script_name}. Check if 'python' is in PATH. Error: {e}")
        except Exception as e:
            QMessageBox.critical(None, "Execution Error", f"Failed to execute {script_name}: {e}")


# -----------------------------
#  Offline Voice Assistant (No change)
# -----------------------------
class OfflineAssistant:
    def __init__(self):
        self.engine = pyttsx3.init()
        self.engine.setProperty("rate", 180)

        import os
        home = os.path.expanduser("~")
        self.MODEL_PATH = os.path.join(home, "vosk-models", "vosk-model-small-en-us-0.15")

        self.model = None
        if os.path.isdir(self.MODEL_PATH):
            self.model = Model(self.MODEL_PATH)
            self.recognizer = KaldiRecognizer(self.model, 16000)
        else:
            print(f"ERROR: Vosk model not found at: {self.MODEL_PATH}")

        self.q = queue.Queue()

        self.QA_MAP = {
            "school timings": "School starts at 7:30am.",
            "who is the principal": "Ms. Rakhi Mukherjee.",
            "location of innovation hub": "It is on the 4th floor.",
            "how are you": "I am an AI assistant, ready to help you with your queries.",
        }

    def _lookup(self, text):
        match, score, _ = process.extractOne(text.lower(), self.QA_MAP.keys())
        return self.QA_MAP[match] if score >= 75 else None

    def _callback(self, indata, frames, time, status):
        if status:
            pass
        self.q.put(bytes(indata))

    def speak(self, text):
        print(f"[Assistant]: {text}")
        # Always reinitialize engine fresh each time
        engine = pyttsx3.init()
        engine.setProperty("rate", 180)
        engine.say(text)
        engine.runAndWait()
        engine.stop()

    def listen_once(self):
        if not self.model:
            return ""

        with sd.RawInputStream(samplerate=16000, blocksize=16000, dtype='int16',
                               channels=1, callback=self._callback):
            while True:
                data = self.q.get()
                if self.recognizer.AcceptWaveform(data):
                    result = json.loads(self.recognizer.Result())
                    text = result.get("text", "").strip()
                    return text


# -----------------------------
#  Dashboard Card (No change)
# -----------------------------
class ClickableFrame(QFrame):
    def __init__(self, title, action=None):
        super().__init__()
        self.title = title
        self.action = action
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        label = QLabel(self.title)
        label.setAlignment(Qt.AlignCenter)
        label.setFont(QFont("Segoe UI", 20, QFont.Bold))
        label.setStyleSheet("color: #00FFFF; letter-spacing: 1px;")
        layout.addWidget(label)

        self.setStyleSheet("""
            QFrame {
                background-color: #0c0c18;
                border: 1px solid #1a1a3a;
                border-radius: 8px;
            }
            QFrame:hover {
                background-color: #1a1a4a;
                border: 2px solid #5daeff;
            }
        """)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if self.action:
            self.action()


# -----------------------------
#  Speak Thread (No change)
# -----------------------------
class SpeakThread(QThread):
    def __init__(self, assistant, text):
        super().__init__()
        self.assistant = assistant
        self.text = text

    def run(self):
        self.assistant.speak(self.text)


# -----------------------------
#  Voice Worker Thread (No change)
# -----------------------------
class VoiceWorkerThread(QThread):
    status_update = pyqtSignal(str)
    query_finished = pyqtSignal(str)
    speak_signal = pyqtSignal(str)

    def __init__(self, assistant):
        super().__init__()
        self.assistant = assistant

    def run(self):
        if not self.assistant.model:
            self.status_update.emit("Model Error. Check console.")
            self.query_finished.emit("")
            return

        self.status_update.emit("🎙️ Listening...")
        text = self.assistant.listen_once()
        print(f"You said: {text}")

        if not text:
            self.status_update.emit("Failed to capture audio.")
            self.speak_signal.emit("Sorry, I didn’t hear you clearly.")
        
        self.query_finished.emit(text)


# -----------------------------
#  Query Selector Dialog (MODIFIED SIZE)
# -----------------------------
class QuerySelectorDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Input Mode")
        self.setModal(True)
        # Increased size
        self.setFixedSize(500, 300)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        main_layout = QVBoxLayout(self)
        main_layout.setAlignment(Qt.AlignCenter)
        
        card = QWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card.setStyleSheet("""
            background-color: #0d0d1a;
            border-radius: 12px;
            border: 2px solid #5daeff;
        """)

        title = QLabel("Choose Query Input Mode")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #00FFFF; margin-bottom: 25px;")
        card_layout.addWidget(title)

        button_style = """
            QPushButton {
                background-color: #1a1a3a;
                color: #00FFFF;
                border: 1px solid #5daeff;
                border-radius: 8px;
                padding: 12px;
                font-size: 16px;
                margin: 5px 0;
            }
            QPushButton:hover {
                background-color: #5daeff;
                color: #0d0d1a;
            }
        """

        self.voice_btn = QPushButton("🎙️ Voice Query")
        self.voice_btn.setStyleSheet(button_style)
        self.voice_btn.clicked.connect(lambda: self.done(1))

        self.text_btn = QPushButton("📝 Text Input")
        self.text_btn.setStyleSheet(button_style)
        self.text_btn.clicked.connect(lambda: self.done(2))

        card_layout.addWidget(self.voice_btn)
        card_layout.addWidget(self.text_btn)
        
        main_layout.addWidget(card)


# -----------------------------
#  Text Input Dialog (MODIFIED BACK BUTTON)
# -----------------------------
class TextInputDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Text Query")
        self.setModal(True)
        self.setFixedSize(600, 450)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.query_text = ""
        
        main_layout = QVBoxLayout(self)
        main_layout.setAlignment(Qt.AlignCenter)
        
        card = QWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 20, 20, 20)
        card.setStyleSheet("""
            background-color: #0d0d1a;
            border-radius: 12px;
            border: 2px solid #5daeff;
        """)

        title = QLabel("Enter your Query:")
        title.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title.setStyleSheet("color: white; margin-bottom: 10px;")
        card_layout.addWidget(title)

        self.text_input = QTextEdit()
        self.text_input.setFont(QFont("Segoe UI", 14))
        self.text_input.setStyleSheet("""
            QTextEdit {
                background-color: #1a1a3a;
                color: #00FFFF;
                border: 1px solid #5daeff;
                padding: 8px;
                border-radius: 5px;
            }
        """)
        card_layout.addWidget(self.text_input)
        
        # Button layout
        btn_h_layout = QHBoxLayout()

        # Modified Back button to use only arrow
        self.back_btn = QPushButton("◀️")
        self.back_btn.clicked.connect(lambda: self.done(0)) 
        
        self.submit_btn = QPushButton("Send Query")
        self.submit_btn.clicked.connect(self.accept_query)
        
        self.close_btn = QPushButton("❌ Close")
        self.close_btn.clicked.connect(self.reject) 

        button_style = """
            QPushButton {
                background-color: #1a1a3a;
                color: #00FFFF;
                border: 1px solid #5daeff;
                border-radius: 6px;
                padding: 10px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #5daeff;
                color: #0d0d1a;
            }
        """
        
        self.submit_btn.setStyleSheet("""
            QPushButton {
                background-color: #00FFFF;
                color: #0d0d1a;
                border-radius: 6px;
                padding: 10px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #5daeff;
                color: white;
            }
        """)
        self.back_btn.setStyleSheet(button_style)
        self.close_btn.setStyleSheet(button_style)
        self.back_btn.setFixedWidth(50) # Make arrow button small

        btn_h_layout.addWidget(self.back_btn)
        btn_h_layout.addWidget(self.submit_btn)
        btn_h_layout.addWidget(self.close_btn)
        
        card_layout.addLayout(btn_h_layout)
        main_layout.addWidget(card)

    def accept_query(self):
        self.query_text = self.text_input.toPlainText().strip()
        self.accept()


# -----------------------------
#  Result Dialog (MODIFIED BACK BUTTON)
# -----------------------------
class ResultDialog(QDialog):
    def __init__(self, assistant, parent=None):
        super().__init__(parent)
        self.assistant = assistant
        self.setWindowTitle("Query Result")
        self.setModal(True)
        self.setFixedSize(600, 500)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignCenter)

        card = QWidget(self)
        card_layout = QVBoxLayout(card)
        card_layout.setAlignment(Qt.AlignCenter)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card.setStyleSheet("""
            background-color: #0d0d1a;
            border-radius: 12px;
            border: 2px solid #5daeff;
        """)

        self.mic = QLabel("💬") 
        self.mic.setFont(QFont("Segoe UI Symbol", 70))
        self.mic.setAlignment(Qt.AlignCenter)
        self.mic.setStyleSheet("color: #00FFFF;")

        self.label = QLabel("Processing...")
        self.label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("color: white; letter-spacing: 1px;")
        self.label.setWordWrap(True)
        card_layout.addWidget(self.mic)
        card_layout.addWidget(self.label)
        
        # Button layout
        btn_h_layout = QHBoxLayout()
        
        # Modified Back button to use only arrow
        self.back_btn = QPushButton("◀️")
        self.back_btn.clicked.connect(lambda: self.done(2)) 
        
        self.close_btn = QPushButton("❌ Close")
        self.close_btn.clicked.connect(self.reject) 

        button_style = """
            QPushButton {
                background-color: #1a1a3a;
                color: #00FFFF;
                border: 1px solid #5daeff;
                border-radius: 6px;
                padding: 10px;
                font-size: 14px;
                margin-top: 15px;
            }
            QPushButton:hover {
                background-color: #5daeff;
                color: #0d0d1a;
            }
        """
        self.back_btn.setStyleSheet(button_style)
        self.close_btn.setStyleSheet(button_style)
        self.back_btn.setFixedWidth(50) # Make arrow button small
        
        btn_h_layout.addWidget(self.back_btn)
        btn_h_layout.addWidget(self.close_btn)
        
        card_layout.addLayout(btn_h_layout)
        self.layout.addWidget(card)
        
        self.speak_thread = None
        self.back_btn.setEnabled(False)
        self.close_btn.setEnabled(False)


    def start_processing(self, query_text):
        self.label.setText(f"Query: '{query_text}'\n\nProcessing...")
        
        if not query_text:
            response = "Query failed or was empty. Please retry."
            self.label.setText(response)
        else:
            answer = self.assistant._lookup(query_text)
            
            if answer:
                self.label.setText(f"RESULT:\n{answer}")
                response = answer
            elif "bye" in query_text.lower() or "exit" in query_text.lower():
                self.label.setText("SESSION ENDED 👋")
                response = "Goodbye!"
            else:
                response = "I don’t have a database entry for that query."
                self.label.setText(response)
        
        self.start_speak_thread(response)
        self.enable_buttons_after_pause()

    def start_speak_thread(self, text):
        self.speak_thread = SpeakThread(self.assistant, text)
        self.speak_thread.start()

    def enable_buttons_after_pause(self):
        QTimer.singleShot(2000, self._finally_enable_buttons)

    def _finally_enable_buttons(self):
        self.back_btn.setEnabled(True)
        self.close_btn.setEnabled(True)


# -----------------------------
#  Voice Query Flow Dialog (MODIFIED BACK BUTTON)
# -----------------------------
class VoiceQueryFlowDialog(QDialog):
    def __init__(self, assistant, parent=None):
        super().__init__(parent)
        self.assistant = assistant
        self.setWindowTitle("Voice Query")
        self.setModal(True)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(550, 450)
        
        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignCenter)
        
        # --- UI for Listening Status ---
        self.card = QWidget(self)
        card_layout = QVBoxLayout(self.card)
        card_layout.setAlignment(Qt.AlignCenter)
        card_layout.setContentsMargins(30, 30, 30, 30)
        self.card.setStyleSheet("""
            background-color: #0d0d1a;
            border-radius: 12px;
            border: 2px solid #5daeff;
        """)

        self.mic = QLabel("🔊")
        self.mic.setFont(QFont("Segoe UI Symbol", 70))
        self.mic.setAlignment(Qt.AlignCenter)
        self.mic.setStyleSheet("color: #00FFFF;")

        self.label = QLabel("Initializing system...")
        self.label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("color: white; letter-spacing: 1px;")
        self.label.setWordWrap(True)
        
        card_layout.addWidget(self.mic)
        card_layout.addWidget(self.label)
        
        # Button layout
        btn_h_layout = QHBoxLayout()
        # Modified Back button to use only arrow
        self.back_btn = QPushButton("◀️")
        self.retry_btn = QPushButton("🔁 Retry")
        self.close_btn = QPushButton("❌ Close")
        
        button_style = """
            QPushButton {
                background-color: #1a1a3a;
                color: #00FFFF;
                border: 1px solid #5daeff;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #00FFFF;
                color: #0d0d1a;
            }
        """
        self.back_btn.setStyleSheet(button_style)
        self.retry_btn.setStyleSheet(button_style)
        self.close_btn.setStyleSheet(button_style)
        self.back_btn.setFixedWidth(50) # Make arrow button small
        
        btn_h_layout.addWidget(self.back_btn)
        btn_h_layout.addWidget(self.retry_btn)
        btn_h_layout.addWidget(self.close_btn)
        
        card_layout.addLayout(btn_h_layout)
        self.layout.addWidget(self.card)


        self.back_btn.clicked.connect(lambda: self.done(2)) 
        self.retry_btn.clicked.connect(self.retry_query)
        self.close_btn.clicked.connect(self.reject)

        self.back_btn.setEnabled(False)
        self.retry_btn.setEnabled(False)
        self.close_btn.setEnabled(False)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate_mic)
        self.timer.start(500)
        self.glow_state = False

        self.start_worker()

    def start_worker(self):
        self.worker_thread = VoiceWorkerThread(self.assistant)
        self.worker_thread.status_update.connect(self.update_status)
        self.worker_thread.speak_signal.connect(self.start_speak_thread, Qt.QueuedConnection)
        self.worker_thread.query_finished.connect(self.handle_query_result)
        self.worker_thread.start()

    def handle_query_result(self, text):
        if not text:
            self.label.setText("🎙️ Ready to retry.")
        else:
            self.label.setText(f"Query: '{text}'\n\nProcessing...")
            
            answer = self.assistant._lookup(text)
            
            if answer:
                self.label.setText(f"RESULT:\n{answer}")
                response = answer
            elif "bye" in text.lower() or "exit" in text.lower():
                self.label.setText("SESSION ENDED 👋")
                response = "Goodbye!"
            else:
                response = "I don’t have a database entry for that query."
                self.label.setText(response)
                
            if text:
                self.start_speak_thread(response)

        self.enable_buttons_after_pause()

    def start_speak_thread(self, text):
        self.speak_thread = SpeakThread(self.assistant, text)
        self.speak_thread.start()
        
    def animate_mic(self):
        self.glow_state = not self.glow_state
        color = "#00FFFF" if self.glow_state else "#5daeff"
        self.mic.setStyleSheet(f"color: {color};")

    def update_status(self, text):
        self.label.setText(text)

    def enable_buttons_after_pause(self):
        QTimer.singleShot(2000, self._finally_enable_buttons)

    def _finally_enable_buttons(self):
        self.back_btn.setEnabled(True)
        self.retry_btn.setEnabled(True)
        self.close_btn.setEnabled(True)

    def retry_query(self):
        self.label.setText("🎙️ Listening again...")
        self.back_btn.setEnabled(False)
        self.retry_btn.setEnabled(False)
        self.close_btn.setEnabled(False)
        self.start_worker()


# -----------------------------
#  Main Dashboard Window (No change)
# -----------------------------
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AURA — USGS AI Assistant")
        self.resize(1200, 750)
        self.setStyleSheet("background-color: #050510; color: white;")
        self.assistant = OfflineAssistant()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)

        header = QLabel("A U R A")
        header.setFont(QFont("Segoe UI", 50, QFont.ExtraBold))
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet("color: #00FFFF; margin-top: 30px; letter-spacing: 6px;")

        subheader = QLabel("USGS AI TERMINAL")
        subheader.setFont(QFont("Segoe UI", 16))
        subheader.setAlignment(Qt.AlignCenter)
        subheader.setStyleSheet("color: #5daeff; margin-bottom: 40px; letter-spacing: 2px;")

        layout.addWidget(header)
        layout.addWidget(subheader)

        grid = QGridLayout()
        grid.setSpacing(30)

        sections = [
            ("INITIATE FACE RECOGNITION", lambda: run_external_script("recognise.py")),
            ("ENROLL NEW USER", lambda: run_external_script("train.py")),
            ("QUERY ", self.show_query_mode_selector),
            ("SYSTEM SHUTDOWN", self.close_app)
        ]

        positions = [(0, 0), (0, 1), (1, 0), (1, 1)]
        for (title, action), (row, col) in zip(sections, positions):
            frame = ClickableFrame(title, action)
            frame.setMinimumHeight(180)
            grid.addWidget(frame, row, col)

        central_widget = QWidget()
        central_widget.setLayout(grid)

        main_h_layout = QVBoxLayout()
        main_h_layout.addWidget(central_widget, alignment=Qt.AlignCenter)

        layout.addLayout(main_h_layout)
        layout.addSpacerItem(QSpacerItem(20, 60, QSizePolicy.Minimum, QSizePolicy.Expanding))
        self.setLayout(layout)

    def show_query_mode_selector(self):
        """Shows the dialog to select Voice or Text input, handling subsequent navigation."""
        while True:
            selector = QuerySelectorDialog(self)
            result = selector.exec_()

            if result == 1: # Voice Query selected
                voice_dialog = VoiceQueryFlowDialog(self.assistant, self)
                # Voice dialog custom exit code 2 means 'Back' button was pressed
                if voice_dialog.exec_() == 2:
                    continue # Loop back to selector
                else:
                    break # Close or finished

            elif result == 2: # Text Input selected
                # Text input flow handles its own looping for 'Back' and 'Retry'
                self.start_text_query_flow()
                break # Exit the while loop after text flow is complete
            
            else: # Closed the selector dialog
                break

    def start_text_query_flow(self):
        """Starts the text input flow with looping for 'Back' and 'Retry'."""
        while True:
            input_dialog = TextInputDialog(self)
            input_result = input_dialog.exec_()
            
            if input_result == 0: # Back button pressed in TextInputDialog (Go back to selector)
                break 
            
            elif input_result == QDialog.Rejected: # Close button pressed
                break
                
            elif input_result == QDialog.Accepted:
                query_text = input_dialog.query_text
                
                if not query_text:
                    QMessageBox.warning(self, "Empty Query", "Please enter a question.")
                    continue
                
                result_dialog = ResultDialog(self.assistant, self)
                result_dialog.start_processing(query_text)
                
                # Result dialog custom exit code 2 means 'Back' button was pressed
                if result_dialog.exec_() == 2:
                    continue # Loop back to TextInputDialog
                else:
                    break # Close or finished

    def close_app(self):
        QMessageBox.information(self, "Exit", "AURA System Shutdown Complete.")
        self.close()


# -----------------------------
#  Run Application
# -----------------------------
if __name__ == "__main__":
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())