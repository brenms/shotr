"""Edit history sidebar — shows thumbnails + prompts for each AI edit."""
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QScrollArea, QSizePolicy, QFrame, QSpacerItem)
from PyQt6.QtGui import QPixmap, QCursor
from PyQt6.QtCore import Qt, pyqtSignal

# ── Tokens ──
BG_BASE    = "#111111"
BG_SURFACE = "#1B1B1B"
BG_RAISED  = "#252525"
BORDER     = "#2E2E2E"
TEXT_PRI   = "#DEDEDE"
TEXT_SEC   = "#7A7A7A"
ACCENT     = "#3B82F6"
ACCENT_BG  = "rgba(59,130,246,0.14)"
GOLD       = "#F59E0B"


class HistoryEntry(QWidget):
    """Single clickable history row: number + thumbnail + prompt."""
    clicked = pyqtSignal(int)  # emits the entry index
    
    def __init__(self, index, prompt, pixmap, parent=None):
        super().__init__(parent)
        self.index = index
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(72)
        self._selected = False
        self._apply_style(False)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)
        
        # Thumbnail
        thumb_label = QLabel()
        thumb = pixmap.scaled(52, 52, Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        thumb_label.setPixmap(thumb)
        thumb_label.setFixedSize(52, 52)
        thumb_label.setStyleSheet(f"""
            QLabel {{ background:transparent; border:1px solid {BORDER}; border-radius:6px; }}
        """)
        thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(thumb_label)
        
        # Text column
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.setContentsMargins(0, 0, 0, 0)
        
        # Version number
        ver = QLabel(f"v{index}")
        ver.setStyleSheet(f"""
            QLabel {{ background:transparent; border:none; color:{ACCENT};
                      font-family:"Segoe UI Variable","Segoe UI",sans-serif;
                      font-size:11px; font-weight:700; }}
        """)
        text_col.addWidget(ver)
        
        # Prompt text (truncated)
        display_prompt = prompt if len(prompt) <= 50 else prompt[:47] + "..."
        prompt_label = QLabel(display_prompt)
        prompt_label.setWordWrap(True)
        prompt_label.setStyleSheet(f"""
            QLabel {{ background:transparent; border:none; color:{TEXT_SEC};
                      font-family:"Segoe UI Variable","Segoe UI",sans-serif;
                      font-size:11px; }}
        """)
        text_col.addWidget(prompt_label)
        text_col.addStretch()
        layout.addLayout(text_col, 1)

    def _apply_style(self, selected):
        self._selected = selected
        if selected:
            self.setStyleSheet(f"""
                HistoryEntry {{
                    background-color: {ACCENT_BG};
                    border: 1px solid rgba(59,130,246,0.30);
                    border-radius: 8px;
                }}
                HistoryEntry:hover {{ background-color: rgba(59,130,246,0.18); }}
            """)
        else:
            self.setStyleSheet(f"""
                HistoryEntry {{
                    background-color: transparent;
                    border: 1px solid transparent;
                    border-radius: 8px;
                }}
                HistoryEntry:hover {{ background-color: {BG_RAISED}; border-color:{BORDER}; }}
            """)

    def set_selected(self, sel):
        self._apply_style(sel)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.index)


class EditHistoryPanel(QWidget):
    """Left sidebar showing the edit history as a list of entries."""
    restore_requested = pyqtSignal(int)  # index to restore
    
    def __init__(self, original_pixmap, parent=None):
        super().__init__(parent)
        self.entries = []        # list of (prompt, pixmap)
        self._entry_widgets = []
        self._selected_idx = 0
        
        self.setMinimumWidth(200)
        self.setMaximumWidth(260)
        self.setStyleSheet(f"QWidget {{ background-color: {BG_BASE}; }}")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # ── Header ──
        header = QWidget()
        header.setStyleSheet(f"""
            QWidget {{ background-color: {BG_SURFACE}; border-bottom: 1px solid {BORDER}; }}
        """)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(14, 12, 14, 12)
        title = QLabel("History")
        title.setStyleSheet(f"""
            QLabel {{ background:transparent; border:none; color:{TEXT_PRI};
                      font-family:"Segoe UI Variable","Segoe UI",sans-serif;
                      font-size:13px; font-weight:700; }}
        """)
        hl.addWidget(title)
        hl.addStretch()
        layout.addWidget(header)
        
        # ── Scroll ──
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(f"""
            QScrollArea {{ border:none; background-color:{BG_BASE}; }}
            QScrollBar:vertical {{ border:none; background:transparent; width:5px; }}
            QScrollBar::handle:vertical {{ background:rgba(255,255,255,0.10); border-radius:2px; min-height:20px; }}
            QScrollBar::handle:vertical:hover {{ background:rgba(255,255,255,0.20); }}
            QScrollBar::add-line,QScrollBar::sub-line {{ border:none; background:none; }}
        """)
        self.list_container = QWidget()
        self.list_container.setStyleSheet("background:transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setSpacing(4)
        self.list_layout.setContentsMargins(8, 8, 8, 8)
        self.list_layout.addStretch()
        self.scroll.setWidget(self.list_container)
        layout.addWidget(self.scroll, 1)
        
        # Add original as v0
        self.add_entry("Original", original_pixmap)
    
    def add_entry(self, prompt, pixmap):
        idx = len(self.entries)
        self.entries.append((prompt, pixmap.copy()))
        
        entry_widget = HistoryEntry(idx, prompt, pixmap)
        entry_widget.clicked.connect(self._on_entry_clicked)
        
        # Insert before the stretch
        self.list_layout.insertWidget(self.list_layout.count() - 1, entry_widget)
        self._entry_widgets.append(entry_widget)
        
        # Auto-select the new one
        self._select(idx)
        
        # Scroll to bottom
        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())
    
    def _on_entry_clicked(self, idx):
        self._select(idx)
        self.restore_requested.emit(idx)
    
    def _select(self, idx):
        self._selected_idx = idx
        for i, w in enumerate(self._entry_widgets):
            w.set_selected(i == idx)
    
    def get_pixmap(self, idx):
        if 0 <= idx < len(self.entries):
            return self.entries[idx][1].copy()
        return None
