from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QPushButton, QLabel,
                             QGraphicsDropShadowEffect, QApplication)
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtCore import Qt, QTimer, QRect
from recorder import VideoRecorder
from recording_overlay import RecordingOverlay


GLASS_STYLE = """
    QWidget#RecordingBar {
        background-color: rgba(15, 23, 42, 210);
        border-radius: 14px;
        border: 1px solid rgba(255, 255, 255, 30);
    }
    QPushButton {
        background-color: transparent;
        color: #F8FAFC;
        border: none;
        padding: 6px 10px;
        border-radius: 8px;
        font-family: "Inter", "Segoe UI", sans-serif;
        font-size: 16px;
    }
    QPushButton:hover {
        background-color: rgba(255, 255, 255, 25);
    }
    QPushButton:pressed {
        background-color: rgba(255, 255, 255, 10);
    }
    QLabel {
        color: #F8FAFC;
        font-family: "JetBrains Mono", "Consolas", monospace;
        font-size: 14px;
        font-weight: 600;
        padding: 0 6px;
    }
"""


# Bars are parentless top-level windows: if the only reference lives on the
# ScreenOverlay that spawned them, the next capture drops it, Qt destroys the
# bar, and the ffmpeg recording is orphaned with no way to stop it.
_active_bars = []


def stop_all_recordings():
    """Finalize any in-progress recordings (called when the app quits)."""
    for bar in list(_active_bars):
        bar.confirm()


class RecordingControlBar(QWidget):
    """A floating, always-on-top control bar for screen recording."""
    
    def __init__(self, recorder: VideoRecorder, bbox: dict, region_rect: QRect):
        super().__init__()
        self.recorder = recorder
        self.bbox = bbox
        self.region_rect = region_rect
        self._overlay = None
        
        self.setObjectName("RecordingBar")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Main container
        container = QWidget()
        container.setObjectName("RecordingBar")
        container.setStyleSheet(GLASS_STYLE)
        
        layout = QHBoxLayout(container)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(4)
        
        # Recording indicator (pulsing red dot)
        self.rec_dot = QLabel("🔴")
        self.rec_dot.setStyleSheet("font-size: 10px; padding: 0;")
        layout.addWidget(self.rec_dot)
        
        # Timer
        self.timer_label = QLabel("00:00")
        layout.addWidget(self.timer_label)
        
        # Separator
        sep1 = QLabel("│")
        sep1.setStyleSheet("color: rgba(255,255,255,20); padding: 0 2px;")
        layout.addWidget(sep1)
        
        # Pause/Resume
        self.btn_pause = QPushButton("⏸")
        self.btn_pause.setToolTip("Pause")
        self.btn_pause.clicked.connect(self.toggle_pause)
        layout.addWidget(self.btn_pause)
        
        # Restart
        self.btn_restart = QPushButton("🔄")
        self.btn_restart.setToolTip("Restart")
        self.btn_restart.clicked.connect(self.restart)
        layout.addWidget(self.btn_restart)
        
        # Separator
        sep2 = QLabel("│")
        sep2.setStyleSheet("color: rgba(255,255,255,20); padding: 0 2px;")
        layout.addWidget(sep2)

        # Confirm (save)
        self.btn_confirm = QPushButton("✅")
        self.btn_confirm.setToolTip("Save Recording")
        self.btn_confirm.setStyleSheet("""
            QPushButton { font-size: 16px; }
            QPushButton:hover { background-color: rgba(34, 197, 94, 80); }
        """)
        self.btn_confirm.clicked.connect(self.confirm)
        layout.addWidget(self.btn_confirm)
        
        # Cancel (discard)
        self.btn_cancel = QPushButton("❌")
        self.btn_cancel.setToolTip("Discard Recording")
        self.btn_cancel.setStyleSheet("""
            QPushButton { font-size: 16px; }
            QPushButton:hover { background-color: rgba(239, 68, 68, 80); }
        """)
        self.btn_cancel.clicked.connect(self.cancel)
        layout.addWidget(self.btn_cancel)
        
        # Drop shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(30)
        shadow.setColor(QColor(0, 0, 0, 100))
        shadow.setOffset(0, 4)
        container.setGraphicsEffect(shadow)
        
        # Outer layout
        outer = QHBoxLayout(self)
        outer.setContentsMargins(15, 10, 15, 10)
        outer.addWidget(container)
        
        # Timer update
        self._timer = QTimer()
        self._timer.timeout.connect(self._update_timer)
        self._timer.start(500)
        
        # Dot blink
        self._dot_visible = True
        self._dot_timer = QTimer()
        self._dot_timer.timeout.connect(self._blink_dot)
        self._dot_timer.start(800)
        
        # Dragging support
        self._drag_pos = None
        
        # Position at bottom-center of screen
        self.adjustSize()
        screen = QApplication.primaryScreen().geometry()
        self.move(
            screen.center().x() - self.width() // 2,
            screen.bottom() - self.height() - 30
        )
        
    def show_with_overlay(self):
        """Show both the control bar and the recording border overlay."""
        _active_bars.append(self)
        self._overlay = RecordingOverlay(self.region_rect)
        self._overlay.show()
        self.show()

    def _update_timer(self):
        elapsed = self.recorder.get_elapsed_seconds()
        mins = int(elapsed // 60)
        secs = int(elapsed % 60)
        self.timer_label.setText(f"{mins:02d}:{secs:02d}")
    
    def _blink_dot(self):
        if self.recorder.is_paused:
            self._dot_visible = not self._dot_visible
            self.rec_dot.setText("🔴" if self._dot_visible else "  ")
        else:
            self.rec_dot.setText("🔴")
    
    def toggle_pause(self):
        if self.recorder.is_paused:
            self.recorder.resume_recording()
            self.btn_pause.setText("⏸")
            self.btn_pause.setToolTip("Pause")
        else:
            self.recorder.pause_recording()
            self.btn_pause.setText("▶")
            self.btn_pause.setToolTip("Resume")
    
    def restart(self):
        self.recorder.restart_recording(self.bbox)
    
    def confirm(self):
        self._timer.stop()
        self._dot_timer.stop()
        self.recorder.stop_recording()
        self._cleanup()
    
    def cancel(self):
        self._timer.stop()
        self._dot_timer.stop()
        self.recorder.cancel_recording()
        self._cleanup()
    
    def _cleanup(self):
        if self in _active_bars:
            _active_bars.remove(self)
        if self._overlay:
            self._overlay.close()
        self.close()
    
    # --- Dragging support ---
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
    
    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
    
    def mouseReleaseEvent(self, event):
        self._drag_pos = None
