import json
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QComboBox, QFormLayout, 
                             QSpacerItem, QSizePolicy, QApplication)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
import config

# Color scheme from ai_chat.py
BG_BASE    = "#111111"
BG_SURFACE = "#1B1B1B"
BG_RAISED  = "#252525"
BORDER     = "#2E2E2E"
TEXT_PRI   = "#DEDEDE"
TEXT_SEC   = "#7A7A7A"
ACCENT     = "#3B82F6"

class SettingsWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Shotr Settings")
        self.setMinimumWidth(400)
        self.setStyleSheet(f"background-color: {BG_BASE}; color: {TEXT_PRI};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # Title
        title = QLabel("AI Configuration")
        title.setStyleSheet(f"font-family: 'Segoe UI Variable', sans-serif; font-size: 18px; font-weight: bold; color: {TEXT_PRI};")
        layout.addWidget(title)

        form_layout = QFormLayout()
        form_layout.setSpacing(12)

        # Active Provider
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["Google Gemini"])
        self.provider_combo.setCurrentText(config.ACTIVE_PROVIDER)
        self.style_input(self.provider_combo)
        form_layout.addRow("Active Provider:", self.provider_combo)

        # Gemini Model
        self.gemini_model_combo = QComboBox()
        self.gemini_model_combo.addItems(["gemini-3.1-flash-image"])
        self.gemini_model_combo.setCurrentText(config.GEMINI_MODEL)
        self.style_input(self.gemini_model_combo)
        form_layout.addRow("Gemini Model:", self.gemini_model_combo)

        # Gemini API Key
        self.gemini_api_input = QLineEdit()
        self.gemini_api_input.setText(config.GEMINI_API_KEY)
        self.gemini_api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.style_input(self.gemini_api_input)
        form_layout.addRow("Gemini API Key:", self.gemini_api_input)

        layout.addLayout(form_layout)

        layout.addItem(QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        # Bottom buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.btn_cancel = QPushButton("Cancel")
        self.style_button(self.btn_cancel, is_primary=False)
        self.btn_cancel.clicked.connect(self.close)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_save = QPushButton("Save")
        self.style_button(self.btn_save, is_primary=True)
        self.btn_save.clicked.connect(self.save_settings)
        btn_layout.addWidget(self.btn_save)

        layout.addLayout(btn_layout)

    def style_input(self, widget):
        widget.setStyleSheet(f"""
            QWidget {{
                background-color: {BG_RAISED};
                color: {TEXT_PRI};
                border: 1px solid {BORDER};
                border-radius: 6px;
                padding: 6px;
                font-family: "Segoe UI Variable", sans-serif;
            }}
            QWidget:focus {{
                border: 1px solid {ACCENT};
            }}
        """)

    def style_button(self, widget, is_primary=False):
        bg_color = ACCENT if is_primary else BG_RAISED
        hover_color = "#2563EB" if is_primary else BORDER
        text_color = "white" if is_primary else TEXT_SEC

        widget.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg_color};
                color: {text_color};
                border: 1px solid {BORDER if not is_primary else 'transparent'};
                border-radius: 6px;
                padding: 8px 16px;
                font-family: "Segoe UI Variable", sans-serif;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
        """)
        widget.setCursor(Qt.CursorShape.PointingHandCursor)

    def save_settings(self):
        new_settings = {
            "provider": self.provider_combo.currentText(),
            "gemini_api_key": self.gemini_api_input.text(),
            "gemini_model": self.gemini_model_combo.currentText(),
        }
        config.save_settings(new_settings)
        config.reload_keys()
        self.close()
