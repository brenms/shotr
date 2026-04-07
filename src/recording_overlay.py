from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtCore import Qt, QRect


class RecordingOverlay(QWidget):
    """A thin, transparent window that draws a red border around the recording region."""
    
    def __init__(self, region_rect: QRect):
        super().__init__()
        self.region_rect = region_rect
        
        # Make this window frameless, always on top, and transparent to mouse events
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        
        # Position: slightly larger than the region to draw the border outside
        border = 3
        self.setGeometry(
            region_rect.x() - border,
            region_rect.y() - border,
            region_rect.width() + border * 2,
            region_rect.height() + border * 2
        )
        
        self._border = border

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        pen = QPen(QColor(239, 68, 68), 2)  # Red-500
        pen.setStyle(Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        # Draw the border rect inset by 1px so the line is fully visible
        painter.drawRect(
            self._border - 1,
            self._border - 1,
            self.region_rect.width() + 2,
            self.region_rect.height() + 2
        )
        
        # Draw corner markers for a professional look
        corner_len = min(20, self.region_rect.width() // 4, self.region_rect.height() // 4)
        pen.setWidth(3)
        pen.setColor(QColor(239, 68, 68))
        painter.setPen(pen)
        
        b = self._border - 1
        w = self.region_rect.width() + 2
        h = self.region_rect.height() + 2
        
        # Top-left
        painter.drawLine(b, b, b + corner_len, b)
        painter.drawLine(b, b, b, b + corner_len)
        # Top-right
        painter.drawLine(b + w, b, b + w - corner_len, b)
        painter.drawLine(b + w, b, b + w, b + corner_len)
        # Bottom-left
        painter.drawLine(b, b + h, b + corner_len, b + h)
        painter.drawLine(b, b + h, b, b + h - corner_len)
        # Bottom-right
        painter.drawLine(b + w, b + h, b + w - corner_len, b + h)
        painter.drawLine(b + w, b + h, b + w, b + h - corner_len)
