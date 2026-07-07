from PyQt6.QtWidgets import (QWidget, QApplication, QLabel, QPushButton, 
                             QHBoxLayout, QGraphicsDropShadowEffect)
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QPixmap, QCursor
from PyQt6.QtCore import Qt, QRect, QPoint
from capture_engine import capture_all_screens, capture_region
from recorder import VideoRecorder
from recording_bar import RecordingControlBar
from preview_window import PreviewWindow
import config
from datetime import datetime

class ToolbarWidget(QWidget):
    def __init__(self, parent, on_screenshot, on_record, on_cancel):
        super().__init__(parent)
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(30, 41, 59, 150);
                border-radius: 12px;
                border: 1px solid rgba(255, 255, 255, 40);
            }
            QPushButton {
                background-color: transparent;
                color: #F8FAFC;
                border: none;
                padding: 10px 16px;
                border-radius: 8px;
                font-family: "Inter", "Segoe UI", sans-serif;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 30);
                color: #ffffff;
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 10);
            }
        """)
        
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(25)
        shadow.setColor(QColor(0, 0, 0, 80))
        shadow.setOffset(0, 5)
        self.setGraphicsEffect(shadow)
        
        layout = QHBoxLayout()
        layout.setContentsMargins(4, 4, 4, 4)
        
        self.btn_screenshot = QPushButton("📸 Screenshot")
        self.btn_screenshot.clicked.connect(on_screenshot)
        
        self.btn_record = QPushButton("⏺ Record")
        self.btn_record.clicked.connect(on_record)
        
        self.btn_cancel = QPushButton("❌ Cancel")
        self.btn_cancel.clicked.connect(on_cancel)
        
        layout.addWidget(self.btn_screenshot)
        layout.addWidget(self.btn_record)
        layout.addWidget(self.btn_cancel)
        
        self.setLayout(layout)

class ScreenOverlay(QWidget):
    def __init__(self):
        super().__init__()
        
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | 
                            Qt.WindowType.WindowStaysOnTopHint | 
                            Qt.WindowType.Tool)
        
        qimg, monitor_info = capture_all_screens()
        self.background_pixmap = QPixmap.fromImage(qimg)
        self.monitor_info = monitor_info
        
        self.setGeometry(monitor_info["left"], monitor_info["top"], 
                         monitor_info["width"], monitor_info["height"])
        
        self.setCursor(Qt.CursorShape.CrossCursor)

        self.start_pos = QPoint()
        self.end_pos = QPoint()
        self.is_drawing = False
        self.selection_done = False
        
        self.toolbar = None
        self.recorder = VideoRecorder()

    def showEvent(self, event):
        super().showEvent(event)
        # Tool windows don't take keyboard focus on show(); grab it so Esc works
        self.activateWindow()
        self.setFocus()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self.background_pixmap)
        
        # Dim the screen
        overlay_color = QColor(0, 0, 0, 100)
        painter.fillRect(self.rect(), overlay_color)
        
        if (self.is_drawing or self.selection_done) and not self.start_pos.isNull() and not self.end_pos.isNull():
            draw_rect = QRect(self.start_pos, self.end_pos).normalized()
            
            # Cutout the bright original screenshot
            painter.drawPixmap(draw_rect, self.background_pixmap, draw_rect)
            
            # White border
            painter.setPen(QPen(QColor(255, 255, 255), 1))
            painter.drawRect(draw_rect.adjusted(-1, -1, 0, 0))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if self.selection_done: return

        if event.button() == Qt.MouseButton.LeftButton:
            self.start_pos = event.pos()
            self.end_pos = self.start_pos
            self.is_drawing = True
            self.update()
        elif event.button() == Qt.MouseButton.RightButton:
            self.close()

    def mouseMoveEvent(self, event):
        if self.is_drawing:
            self.end_pos = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.is_drawing:
            self.end_pos = event.pos()
            self.is_drawing = False
            self.selection_done = True
            self.show_toolbar()

    def show_toolbar(self):
        draw_rect = QRect(self.start_pos, self.end_pos).normalized()
        if draw_rect.width() < 10 or draw_rect.height() < 10:
            self.close()
            return
            
        self.setCursor(Qt.CursorShape.ArrowCursor)
        
        self.toolbar = ToolbarWidget(
            self, 
            on_screenshot=self.do_screenshot, 
            on_record=self.toggle_record,
            on_cancel=self.close
        )
        
        # Position toolbar near the bottom right of the selection
        tb_x = draw_rect.right() - 250
        tb_y = draw_rect.bottom() + 10
        if tb_x < 0: tb_x = draw_rect.left()
        if tb_y > self.height() - 50: tb_y = draw_rect.top() - 50
        
        self.toolbar.move(tb_x, tb_y)
        self.toolbar.show()
        self.update()

    def get_bbox(self):
        draw_rect = QRect(self.start_pos, self.end_pos).normalized()
        return {
            "top": draw_rect.y() + self.monitor_info["top"],
            "left": draw_rect.x() + self.monitor_info["left"],
            "width": draw_rect.width(),
            "height": draw_rect.height()
        }

    def do_screenshot(self):
        self.toolbar.hide()
        save_path = config.DEFAULT_SCREENSHOT_DIR / f"Shotr_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        
        # Crop from the pristine background image
        draw_rect = QRect(self.start_pos, self.end_pos).normalized()
        cropped_pixmap = self.background_pixmap.copy(draw_rect)
        
        # Open preview window
        clipboard = QApplication.clipboard()
        clipboard.setPixmap(cropped_pixmap)
        
        self.preview_window = PreviewWindow(cropped_pixmap, save_path)
        self.preview_window.show()
        
        self.close()

    def toggle_record(self):
        # Calculate the absolute screen-space rectangle for the overlay border
        draw_rect = QRect(self.start_pos, self.end_pos).normalized()
        abs_rect = QRect(
            draw_rect.x() + self.monitor_info["left"],
            draw_rect.y() + self.monitor_info["top"],
            draw_rect.width(),
            draw_rect.height()
        )
        bbox = self.get_bbox()
        
        # Start recording
        self.recorder.start_recording(bbox)
        
        # Spawn the control bar + border overlay (they are independent top-level windows)
        self._recording_bar = RecordingControlBar(self.recorder, bbox, abs_rect)
        self._recording_bar.show_with_overlay()
        
        # Close the full-screen overlay so the user can use their desktop
        self.close()
