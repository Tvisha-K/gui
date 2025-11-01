import sys
import subprocess
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QGridLayout, QFrame,
    QMessageBox, QVBoxLayout, QSpacerItem, QSizePolicy
)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt


class ClickableFrame(QFrame):
    """Minimal clickable dark-mode card"""
    def __init__(self, title, action=None):
        super().__init__()
        self.title = title
        self.action = action
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        # Label
        self.label = QLabel(self.title)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setFont(QFont("Helvetica Neue", 14, QFont.Medium))
        self.label.setStyleSheet("color: #f5f5f5; letter-spacing: 0.5px;")

        layout.addWidget(self.label)

        # Dark minimal style
        self.setStyleSheet("""
            QFrame {
                background-color: #1e1e1e;
                border: 1px solid #2a2a2a;
                border-radius: 12px;
                transition: all 0.3s ease;
            }
            QFrame:hover {
                background-color: #232833;
                border: 1px solid #5daeff;
            }
        """)

    def mousePressEvent(self, event):
        if self.action:
            try:
                if callable(self.action):
                    self.action()
                elif isinstance(self.action, str):
                    subprocess.Popen(["python3", self.action])
            except FileNotFoundError:
                QMessageBox.warning(self, "Error", f"Script not found: {self.action}")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to run {self.action}\n{e}")
        else:
            QMessageBox.information(self, "Clicked", f"You clicked: {self.title}")


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AURA — USGS AI Assistant")
        self.resize(900, 580)
        self.setStyleSheet("background-color: #121212; color: #ffffff;")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)

        # --- Header ---
        header = QLabel("AURA")
        header.setFont(QFont("Helvetica Neue", 36, QFont.Bold))
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet("color: #f0f0f0; margin-top: 20px; letter-spacing: 2px;")

        subheader = QLabel("USGS AI Assistant Dashboard")
        subheader.setFont(QFont("Helvetica Neue", 14))
        subheader.setAlignment(Qt.AlignCenter)
        subheader.setStyleSheet("color: #aaaaaa; margin-bottom: 25px; letter-spacing: 0.8px;")

        layout.addWidget(header)
        layout.addWidget(subheader)

        # --- Grid for sections ---
        grid = QGridLayout()
        grid.setSpacing(20)

        sections = [
            ("Recognize Face", "recognise.py"),
            ("Add new face", "train.py"),
            ("Queries", "speech.py"),
            ("Exit", self.close_app)
        ]

        positions = [(0, 0), (0, 1), (1, 0), (1, 1)]
        for (title, action), (row, col) in zip(sections, positions):
            frame = ClickableFrame(title, action)
            frame.setMinimumHeight(140)
            grid.addWidget(frame, row, col)

        layout.addLayout(grid)
        layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        self.setLayout(layout)

    def close_app(self):
        QMessageBox.information(self, "Exit", "Goodbye from AURA 👋")
        self.close()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
