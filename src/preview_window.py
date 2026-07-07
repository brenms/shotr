import requests
import math
from PyQt6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QFont, QCursor, QShortcut, QKeySequence, QIcon
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLabel, QFileDialog, QApplication, 
                             QInputDialog, QScrollArea,
                             QSplitter, QGraphicsDropShadowEffect, QFrame)
from PyQt6.QtCore import Qt, QPoint, QRect, QBuffer, QIODevice, QTimer, QPropertyAnimation, QEasingCurve, pyqtSignal

from ai_chat import AiChatPanel
from edit_history import EditHistoryPanel
import config

IMGUR_CLIENT_ID = "546c25a59c58ad7"
_open_windows = []


class Toast(QLabel):
    """Lightweight auto-dismissing notification toast."""
    def __init__(self, text, parent, duration=1500, error=False):
        super().__init__(text, parent)
        bg = "#DC2626" if error else "#16A34A"
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg};
                color: white;
                padding: 10px 20px;
                border-radius: 8px;
                font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
                font-size: 13px;
                font-weight: 600;
            }}
        """)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.adjustSize()
        # Center at top of parent
        self.move((parent.width() - self.width()) // 2, 12)
        self.show()
        self.raise_()
        QTimer.singleShot(duration, self._fade_out)

    def _fade_out(self):
        self.deleteLater()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Design System — VS Code / Figma inspired dark UI
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

BG_BASE    = "#111111"
BG_SURFACE = "#1B1B1B"
BG_HOVER   = "#2A2A2A"
BORDER     = "#2E2E2E"
TEXT_PRI   = "#DEDEDE"
TEXT_SEC   = "#7A7A7A"
ACCENT     = "#3B82F6"
ACCENT_BG  = "rgba(59,130,246,0.14)"
GOLD       = "#F59E0B"
GOLD_BG    = "rgba(245,158,11,0.12)"
RADIUS     = "6px"

WINDOW_QSS = f"""
QMainWindow {{
    background-color: {BG_BASE};
}}
"""

TOOLBAR_QSS = f"""
QWidget#Toolbar {{
    background-color: {BG_SURFACE};
    border-bottom: 1px solid {BORDER};
}}
"""

BTN_BASE = f"""
    background-color: transparent;
    border: none;
    border-radius: {RADIUS};
    font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
    font-size: 13px;
    font-weight: 500;
    padding: 6px 14px;
"""

TOOL_BTN_QSS = f"""
QPushButton {{
    {BTN_BASE}
    color: {TEXT_SEC};
}}
QPushButton:hover {{
    background-color: {BG_HOVER};
    color: {TEXT_PRI};
}}
QPushButton:checked {{
    background-color: {ACCENT_BG};
    color: {ACCENT};
    font-weight: 600;
}}
"""

ACTION_BTN_QSS = f"""
QPushButton {{
    {BTN_BASE}
    color: {TEXT_SEC};
    padding: 6px 10px;
}}
QPushButton:hover {{
    background-color: {BG_HOVER};
    color: {TEXT_PRI};
}}
"""

AI_BTN_QSS = f"""
QPushButton {{
    {BTN_BASE}
    color: {GOLD};
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {GOLD_BG};
    color: #FBBF24;
}}
"""

SCROLL_QSS = f"""
QScrollArea {{
    border: none;
    background-color: {BG_BASE};
}}
QScrollBar:horizontal, QScrollBar:vertical {{
    border: none; background: {BG_BASE}; width: 8px; height: 8px;
}}
QScrollBar::handle:horizontal, QScrollBar::handle:vertical {{
    background: rgba(255,255,255,0.12); border-radius: 4px; min-height: 40px; min-width: 40px;
}}
QScrollBar::handle:hover {{
    background: rgba(255,255,255,0.22);
}}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    border: none; background: none;
}}
"""


class DrawableLabel(QWidget):
    zoom_changed = pyqtSignal(int)  # emits zoom percentage

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.history = []
        self.mode = "rect"
        self.color = QColor(255, 69, 58)
        self.thickness = 3
        self.is_drawing = False
        self.start_pos = QPoint()
        self.end_pos = QPoint()
        self.zoom_factor = 1.0
        # AI mask overlay
        self._mask_mode = False
        self._mask_pixmap = None
        self._mask_points = []  # for freehand stroke
        self._mask_drawn = False
        self.set_base_pixmap(pixmap, save_history=False)

    def set_base_pixmap(self, pixmap, save_history=True):
        if save_history and hasattr(self, 'current_pixmap'):
            self.history.append(self.current_pixmap.copy())
        self.current_pixmap = pixmap.copy()
        self._update_size()

    def _update_size(self):
        w = int(self.current_pixmap.width() * self.zoom_factor)
        h = int(self.current_pixmap.height() * self.zoom_factor)
        self.setFixedSize(w, h)
        self.update()

    def fit_to_size(self, available_w, available_h):
        pw, ph = self.current_pixmap.width(), self.current_pixmap.height()
        if pw == 0 or ph == 0:
            return
        margin = 60
        scale_w = (available_w - margin) / pw
        scale_h = (available_h - margin) / ph
        self.zoom_factor = max(0.1, min(scale_w, scale_h, 1.0))
        self._update_size()

    def set_zoom(self, factor):
        self.zoom_factor = max(0.1, min(factor, 5.0))
        self._update_size()
        self.zoom_changed.emit(int(self.zoom_factor * 100))

    def undo(self):
        if self.history:
            self.current_pixmap = self.history.pop()
            self._update_size()

    def _to_pixmap_pos(self, pos):
        x = int(pos.x() / self.zoom_factor)
        y = int(pos.y() / self.zoom_factor)
        return QPoint(x, y)

    def wheelEvent(self, ev):
        if ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            # Ctrl+wheel = zoom
            delta = ev.angleDelta().y()
            if delta > 0:
                self.set_zoom(self.zoom_factor * 1.15)
            else:
                self.set_zoom(self.zoom_factor / 1.15)
            ev.accept()
        elif self.mode in ("rect", "circle", "arrow") and not self._mask_mode:
            # Plain wheel = adjust thickness
            delta = ev.angleDelta().y()
            if delta > 0:
                self.thickness = min(self.thickness + 1, 20)
            else:
                self.thickness = max(self.thickness - 1, 1)
            ev.accept()
        else:
            super().wheelEvent(ev)

    # ── AI Mask methods ──
    def enable_mask_mode(self):
        self._mask_mode = True
        pw, ph = self.current_pixmap.width(), self.current_pixmap.height()
        if self._mask_pixmap is None or self._mask_pixmap.size() != self.current_pixmap.size():
            self._mask_pixmap = QPixmap(pw, ph)
            self._mask_pixmap.fill(Qt.GlobalColor.transparent)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.update()

    def disable_mask_mode(self):
        self._mask_mode = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def clear_mask(self):
        if self._mask_pixmap:
            self._mask_pixmap.fill(Qt.GlobalColor.transparent)
        self._mask_points = []
        self._mask_drawn = False
        self.update()

    def has_mask(self):
        # The pixmap persists (transparent) after clearing, so track whether
        # anything was actually painted onto it.
        return self._mask_pixmap is not None and self._mask_drawn

    def get_masked_pixmap(self):
        """Return composite of image + mask highlights for sending to AI."""
        composite = self.current_pixmap.copy()
        if self._mask_pixmap:
            p = QPainter(composite)
            p.drawPixmap(0, 0, self._mask_pixmap)
            p.end()
        return composite

    def _paint_mask_at(self, pos):
        if not self._mask_pixmap:
            return
        p = QPainter(self._mask_pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(255, 50, 50, 140), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        if self._mask_points:
            p.drawLine(self._mask_points[-1], pos)
        else:
            p.drawPoint(pos)
        p.end()
        self._mask_points.append(pos)
        self._mask_drawn = True

    # ── Mouse events ──
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            if self._mask_mode:
                self._mask_points = []
                ppos = self._to_pixmap_pos(ev.pos())
                self._paint_mask_at(ppos)
                self.is_drawing = True
                self.update()
                return
            self.start_pos = self._to_pixmap_pos(ev.pos())
            self.end_pos = self.start_pos
            self.is_drawing = True
            if self.mode == "text":
                text, ok = QInputDialog.getText(self, "Add Text", "Enter text:")
                self.is_drawing = False
                if ok and text:
                    self.save_state()
                    self._commit_text(text, self.start_pos)
                    self.update()

    def mouseMoveEvent(self, ev):
        if self.is_drawing:
            if self._mask_mode:
                ppos = self._to_pixmap_pos(ev.pos())
                self._paint_mask_at(ppos)
                self.update()
                return
            self.end_pos = self._to_pixmap_pos(ev.pos())
            self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and self.is_drawing:
            if self._mask_mode:
                self.is_drawing = False
                self._mask_points = []
                self.update()
                return
            self.end_pos = self._to_pixmap_pos(ev.pos())
            self.is_drawing = False
            if self.mode == "crop":
                r = QRect(self.start_pos, self.end_pos).normalized()
                if r.width() > 10 and r.height() > 10:
                    self.save_state()
                    self.set_base_pixmap(self.current_pixmap.copy(r), save_history=False)
                else:
                    self.update()
            else:
                self.save_state()
                self._commit()
                self.update()

    def save_state(self):
        self.history.append(self.current_pixmap.copy())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(self.rect(), self.current_pixmap)
        # Draw mask overlay
        if self._mask_pixmap and not self._mask_pixmap.isNull():
            p.drawPixmap(self.rect(), self._mask_pixmap)
        # Draw live preview for normal tools
        if self.is_drawing and not self._mask_mode:
            p.scale(self.zoom_factor, self.zoom_factor)
            r = QRect(self.start_pos, self.end_pos).normalized()
            if self.mode == "crop":
                pen = QPen(QColor(255,255,255), max(1, int(2 / self.zoom_factor)), Qt.PenStyle.DashLine)
            elif self.mode == "mosaic":
                pen = QPen(QColor(255,255,255,120), max(1, int(1 / self.zoom_factor)), Qt.PenStyle.DashLine)
            else:
                pen = QPen(self.color, self.thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            if self.mode in ("rect", "crop"):
                p.drawRect(r)
            elif self.mode == "circle":
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(r)
            elif self.mode == "arrow":
                self._draw_arrow(p, self.start_pos, self.end_pos)
            elif self.mode == "mosaic":
                self._apply_mosaic(p, self.current_pixmap, r, True)
        p.end()

    def _commit(self):
        p = QPainter(self.current_pixmap)
        pen = QPen(self.color, self.thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        r = QRect(self.start_pos, self.end_pos).normalized()
        if self.mode == "rect":
            p.drawRect(r)
        elif self.mode == "circle":
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(r)
        elif self.mode == "arrow":
            self._draw_arrow(p, self.start_pos, self.end_pos)
        elif self.mode == "mosaic":
            self._apply_mosaic(p, self.current_pixmap, r, False)
        p.end()

    def _apply_mosaic(self, painter, pixmap, rect, preview):
        if rect.width() < 2 or rect.height() < 2:
            return
        rect = rect.intersected(pixmap.rect())
        if rect.isEmpty():
            return
        bs = max(8, min(rect.width(), rect.height()) // 8)
        region = pixmap.copy(rect)
        small = region.scaled(max(1, rect.width()//bs), max(1, rect.height()//bs),
                              Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        mosaic = small.scaled(rect.width(), rect.height(),
                              Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        painter.drawPixmap(rect, mosaic)
        if preview:
            painter.setPen(QPen(QColor(255,255,255,120), max(1, int(1 / self.zoom_factor)), Qt.PenStyle.DashLine))
            painter.drawRect(rect)

    def _commit_text(self, text, pos):
        p = QPainter(self.current_pixmap)
        p.setPen(QColor(self.color))
        p.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        p.drawText(pos, text)
        p.end()

    def _draw_arrow(self, painter, s, e):
        painter.drawLine(s, e)
        a = math.atan2(e.y()-s.y(), e.x()-s.x())
        L, A = 15, math.pi/6
        painter.drawLine(e, QPoint(int(e.x()-L*math.cos(a-A)), int(e.y()-L*math.sin(a-A))))
        painter.drawLine(e, QPoint(int(e.x()-L*math.cos(a+A)), int(e.y()-L*math.sin(a+A))))


class PreviewWindow(QMainWindow):
    def __init__(self, pixmap: QPixmap, default_save_path):
        super().__init__()
        _open_windows.append(self)
        self.default_save_path = default_save_path
        self.setWindowTitle("Shotr")
        
        # Set window icon explicitly
        from pathlib import Path
        ico = Path(__file__).parent / "icon.ico"
        if ico.exists():
            self.setWindowIcon(QIcon(str(ico)))
        else:
            self.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.png")))
        
        self.setStyleSheet(WINDOW_QSS)
        
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        
        # ─── Toolbar ─────────────────────────────────────────────────
        toolbar = QWidget()
        toolbar.setObjectName("Toolbar")
        toolbar.setStyleSheet(TOOLBAR_QSS)
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(14, 6, 14, 6)
        tb.setSpacing(3)
        
        self._tool_btns = []
        tools = [
            ("▭ Rect",   "rect"),
            ("○ Circle", "circle"),
            ("↗ Arrow",  "arrow"),
            ("A Text",   "text"),
            ("⊡ Crop",   "crop"),
            ("▦ Mosaic", "mosaic"),
        ]
        for label, mode in tools:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setStyleSheet(TOOL_BTN_QSS)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, m=mode, b=btn: self._set_tool(m, b))
            tb.addWidget(btn)
            self._tool_btns.append(btn)
        self._tool_btns[0].setChecked(True)
        
        # Separator
        tb.addSpacing(6)
        sep1 = QFrame(); sep1.setFixedSize(1, 20); sep1.setStyleSheet(f"background:{BORDER};")
        tb.addWidget(sep1)
        tb.addSpacing(6)
        
        # Spacer pushes utilities right
        tb.addStretch()
        
        # Utility buttons (icon-only style)
        for label, handler in [
            ("⎘ Copy",  self.copy_to_clipboard),
            ("⤓ Save",  self.save_as),
            ("☁ Upload", self.upload_img),
            ("↺ Undo",  lambda: self.canvas.undo()),
        ]:
            btn = QPushButton(label)
            btn.setStyleSheet(ACTION_BTN_QSS)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(handler)
            tb.addWidget(btn)
        
        # Separator
        tb.addSpacing(6)
        sep2 = QFrame(); sep2.setFixedSize(1, 20); sep2.setStyleSheet(f"background:{BORDER};")
        tb.addWidget(sep2)
        tb.addSpacing(4)
        
        # AI button (gold)
        btn_ai = QPushButton("✦ AI Edit")
        btn_ai.setStyleSheet(AI_BTN_QSS)
        btn_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ai.clicked.connect(self.toggle_ai_panel)
        tb.addWidget(btn_ai)
        
        root.addWidget(toolbar)
        
        # ─── Canvas ──────────────────────────────────────────────────────────
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(SCROLL_QSS)
        
        # Floating zoom pill (bottom-left of scroll area)
        self._zoom_pill = QWidget(self.scroll_area)
        self._zoom_pill.setStyleSheet(f"""
            QWidget {{ background-color: rgba(27,27,27,0.92); border: 1px solid {BORDER};
                       border-radius: 8px; }}
        """)
        zl = QHBoxLayout(self._zoom_pill)
        zl.setContentsMargins(4, 2, 4, 2)
        zl.setSpacing(2)
        
        ZOOM_BTN = f"""
            QPushButton {{ background:transparent; color:{TEXT_SEC}; border:none;
                           font-size:14px; font-weight:700; padding:2px 6px; border-radius:4px; }}
            QPushButton:hover {{ background:{BG_HOVER}; color:{TEXT_PRI}; }}
        """
        btn_zoom_out = QPushButton("−")
        btn_zoom_out.setStyleSheet(ZOOM_BTN)
        btn_zoom_out.setFixedSize(24, 24)
        btn_zoom_out.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_zoom_out.clicked.connect(lambda: self.canvas.set_zoom(self.canvas.zoom_factor / 1.25))
        zl.addWidget(btn_zoom_out)
        
        self.zoom_label = QLabel("100%")
        self.zoom_label.setFixedWidth(40)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom_label.setStyleSheet(f"""
            QLabel {{ color:{TEXT_SEC}; font-family:"Consolas",monospace; font-size:11px;
                      background:transparent; border:none; }}
        """)
        zl.addWidget(self.zoom_label)
        
        btn_zoom_in = QPushButton("+")
        btn_zoom_in.setStyleSheet(ZOOM_BTN)
        btn_zoom_in.setFixedSize(24, 24)
        btn_zoom_in.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_zoom_in.clicked.connect(lambda: self.canvas.set_zoom(self.canvas.zoom_factor * 1.25))
        zl.addWidget(btn_zoom_in)
        
        self._zoom_pill.setFixedSize(110, 30)
        self._zoom_pill.raise_()
        
        canvas_bg = QWidget()
        canvas_bg.setStyleSheet(f"background-color: {BG_BASE};")
        cl = QVBoxLayout(canvas_bg)
        cl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.setContentsMargins(50, 50, 50, 50)
        
        self.canvas = DrawableLabel(pixmap)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(50)
        shadow.setColor(QColor(0, 0, 0, 200))
        shadow.setOffset(0, 12)
        self.canvas.setGraphicsEffect(shadow)
        cl.addWidget(self.canvas)
        self.scroll_area.setWidget(canvas_bg)
        
        # ─── Splitter (3-pane: History | Canvas | Chat) ─────────────
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {BORDER}; width: 1px; }}")
        
        # Left: History panel
        self.history_panel = EditHistoryPanel(pixmap)
        self.history_panel.restore_requested.connect(self._restore_from_history)
        self.history_panel.setVisible(False)
        self.splitter.addWidget(self.history_panel)
        
        # Center: Canvas
        self.splitter.addWidget(self.scroll_area)
        
        # Right: AI Chat
        self.ai_panel = AiChatPanel(self.canvas)
        self.ai_panel.image_updated.connect(self.on_ai_image)
        self.ai_panel.setVisible(False)
        self.splitter.addWidget(self.ai_panel)
        
        root.addWidget(self.splitter, 1)
        
        # ─── Shortcuts ───────────────────────────────────────────────
        QShortcut(QKeySequence("Ctrl+Z"), self).activated.connect(self.canvas.undo)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self.save_as)
        QShortcut(QKeySequence("Ctrl+C"), self).activated.connect(self.copy_to_clipboard)
        
        # Connect zoom label
        self.canvas.zoom_changed.connect(lambda pct: self.zoom_label.setText(f"{pct}%"))
        
        # ─── Window Size ─────────────────────────────────────────────
        self.setMinimumSize(850, 500)
        w = min(max(pixmap.width() + 140, 900), 1600)
        h = min(max(pixmap.height() + 180, 600), 950)
        self.resize(w, h)
        
        # Fit image within window on open
        toolbar_h = 50
        self.canvas.fit_to_size(w - 100, h - toolbar_h - 100)
        self.zoom_label.setText(f"{int(self.canvas.zoom_factor * 100)}%")

    def _set_tool(self, mode, active_btn):
        self.canvas.mode = mode
        for b in self._tool_btns:
            b.setChecked(b is active_btn)

    def copy_to_clipboard(self):
        QApplication.clipboard().setPixmap(self.canvas.current_pixmap)
        Toast("✓ Copied to clipboard", self)

    def save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Image", str(self.default_save_path), "PNG (*.png);;JPEG (*.jpg)")
        if path:
            if self.canvas.current_pixmap.save(path):
                Toast("✓ Saved", self)
            else:
                Toast("✗ Save failed — check the file extension", self, error=True)

    def upload_img(self):
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.ReadWrite)
        self.canvas.current_pixmap.save(buf, "PNG")
        headers = {"Authorization": f"Client-ID {IMGUR_CLIENT_ID}"}
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            res = requests.post("https://api.imgur.com/3/image", headers=headers,
                                files={"image": ("shotr.png", buf.data(), "image/png")})
            data = res.json()
            QApplication.restoreOverrideCursor()
            if data.get("success"):
                link = data["data"]["link"]
                QApplication.clipboard().setText(link)
                Toast(f"✓ Uploaded — {link}", self, duration=5000)
            else:
                Toast("✗ Upload failed", self, error=True)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            Toast(f"✗ {e}", self, error=True)
            
    def toggle_ai_panel(self):
        showing = not self.ai_panel.isVisible()
        self.ai_panel.setVisible(showing)
        self.history_panel.setVisible(showing)
        if showing:
            self.resize(self.width() + 550, self.height())
        else:
            self.resize(self.width() - 550, self.height())
    
    def on_ai_image(self, pixmap):
        self.canvas.set_base_pixmap(pixmap)
        # Log to history with the last prompt
        prompt = getattr(self.ai_panel, '_last_prompt', 'Edit')
        self.history_panel.add_entry(prompt, pixmap)

    def _restore_from_history(self, idx):
        pixmap = self.history_panel.get_pixmap(idx)
        if pixmap:
            self.canvas.set_base_pixmap(pixmap, save_history=False)
            
    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Reposition zoom pill in bottom-left of scroll area
        if hasattr(self, '_zoom_pill'):
            sa = self.scroll_area
            self._zoom_pill.move(8, sa.height() - self._zoom_pill.height() - 8)

    def closeEvent(self, event):
        if self in _open_windows:
            _open_windows.remove(self)
        super().closeEvent(event)
