import base64
import json
import time
import requests
import threading
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
                             QLineEdit, QPushButton, QLabel, QFileDialog, 
                             QApplication, QScrollArea, QSizePolicy, QFrame,
                             QSpacerItem)
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtCore import Qt, QObject, pyqtSignal, QBuffer, QIODevice, QEvent
import config

# KIE.ai API endpoints
KIE_UPLOAD_URL = "https://kieai.redpandaai.co/api/file-base64-upload"
KIE_CREATE_TASK_URL = "https://api.kie.ai/api/v1/jobs/createTask"
KIE_TASK_STATUS_URL = "https://api.kie.ai/api/v1/jobs/recordInfo"

# ── Tokens (matched to preview_window.py) ──
BG_BASE    = "#111111"
BG_SURFACE = "#1B1B1B"
BG_RAISED  = "#252525"
BORDER     = "#2E2E2E"
TEXT_PRI   = "#DEDEDE"
TEXT_SEC   = "#7A7A7A"
ACCENT     = "#3B82F6"
ACCENT_BG  = "rgba(59,130,246,0.14)"
GOLD       = "#F59E0B"
RED        = "#EF4444"


class AiWorker:
    """Runs KIE.ai API calls off the main thread."""
    
    def __init__(self, api_key, prompt, image_base64, callback):
        self.api_key = api_key
        self.prompt = prompt
        self.image_base64 = image_base64
        self.callback = callback

    def run(self):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        try:
            # ── Step 1: Upload image ──
            upload_payload = {
                "base64Data": f"data:image/png;base64,{self.image_base64}",
                "uploadPath": "images/base64",
                "fileName": f"shotr_{int(time.time())}.png"
            }
            upload_res = requests.post(KIE_UPLOAD_URL, json=upload_payload, headers=headers, timeout=30)
            upload_data = upload_res.json()
            if upload_res.status_code != 200 or not upload_data.get("data", {}).get("downloadUrl"):
                self.callback(("error", "upload_failed", str(upload_data)))
                return
            image_url = upload_data["data"]["downloadUrl"]

            # ── Step 2: Create task ──
            task_payload = {
                "model": "nano-banana-2",
                "input": {
                    "prompt": self.prompt,
                    "image_input": [image_url],
                    "aspect_ratio": "auto",
                    "resolution": "1K",
                    "output_format": "png"
                }
            }
            task_res = requests.post(KIE_CREATE_TASK_URL, json=task_payload, headers=headers, timeout=30)
            task_data = task_res.json()
            if task_res.status_code == 401:
                self.callback(("error", "auth_failed", ""))
                return
            if task_res.status_code == 429:
                self.callback(("error", "rate_limited", ""))
                return
            if task_res.status_code != 200:
                self.callback(("error", "task_failed", f"HTTP {task_res.status_code}"))
                return
            task_id = task_data.get("data", {}).get("task_id") or task_data.get("data", {}).get("taskId")
            if not task_id:
                self.callback(("error", "no_task_id", str(task_data)))
                return

            # ── Step 3: Poll for result ──
            for i in range(60):
                time.sleep(2)
                status_res = requests.get(f"{KIE_TASK_STATUS_URL}?taskId={task_id}", headers=headers, timeout=15)
                status_data = status_res.json()
                state = status_data.get("data", {}).get("state", "")
                
                if state == "success":
                    result_json_str = status_data.get("data", {}).get("resultJson", "")
                    try:
                        result_json = json.loads(result_json_str)
                    except Exception:
                        result_json = {}
                    result_urls = result_json.get("resultUrls", [])
                    if not result_urls:
                        self.callback(("error", "no_output", ""))
                        return
                    img_response = requests.get(result_urls[0], timeout=30)
                    qimg = QImage.fromData(img_response.content)
                    if qimg.isNull():
                        self.callback(("error", "decode_failed", ""))
                        return
                    pixmap = QPixmap.fromImage(qimg)
                    self.callback(("success", pixmap))
                    return
                elif state == "failed":
                    fail_msg = status_data.get("data", {}).get("message", "")
                    if not fail_msg:
                        fail_msg = status_data.get("data", {}).get("failReason", "")
                    self.callback(("error", "task_rejected", fail_msg))
                    return
                    
                # Send progress updates every 10 seconds
                if (i + 1) % 5 == 0:
                    self.callback(("progress", f"Still working... ({(i+1)*2}s)"))
                    
            self.callback(("error", "timeout", ""))
        except requests.exceptions.ConnectionError:
            self.callback(("error", "connection", ""))
        except requests.exceptions.Timeout:
            self.callback(("error", "timeout", ""))
        except Exception as e:
            self.callback(("error", "unknown", str(e)))


class ChatBubble(QWidget):
    def __init__(self, text, is_user=True, pixmap=None, is_error=False, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 8)
        outer.setSpacing(0)
        
        if is_user:
            outer.addStretch()

        bubble = QWidget()
        bubble.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)
        bubble.setMaximumWidth(280)
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(14, 10, 14, 10)
        bl.setSpacing(6)

        if is_user:
            bubble.setStyleSheet(f"""
                QWidget {{
                    background-color: {ACCENT_BG};
                    border: 1px solid rgba(59,130,246,0.22);
                    border-radius: 12px; border-bottom-right-radius: 4px;
                }}
            """)
            txt_color = "#93C5FD"
        elif is_error:
            bubble.setStyleSheet(f"""
                QWidget {{
                    background-color: rgba(239,68,68,0.1);
                    border: 1px solid rgba(239,68,68,0.25);
                    border-radius: 12px; border-bottom-left-radius: 4px;
                }}
            """)
            txt_color = "#FCA5A5"
        else:
            bubble.setStyleSheet(f"""
                QWidget {{
                    background-color: {BG_RAISED};
                    border: 1px solid {BORDER};
                    border-radius: 12px; border-bottom-left-radius: 4px;
                }}
            """)
            txt_color = TEXT_PRI

        if text:
            label = QLabel(text)
            label.setWordWrap(True)
            label.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {txt_color};
                    font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
                    font-size: 13px;
                }}
            """)
            bl.addWidget(label)

        if pixmap:
            img_label = QLabel()
            scaled = pixmap.scaled(250, 180, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            img_label.setPixmap(scaled)
            img_label.setStyleSheet("background:transparent; border:none;")
            bl.addWidget(img_label)

        outer.addWidget(bubble)
        if not is_user:
            outer.addStretch()


class AiChatPanel(QWidget):
    image_updated = pyqtSignal(object)
    
    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.canvas = canvas
        self.ref_image_base64 = None
        self._thread = None
        self._processing_bubble = None
        self._bottom_stretch = None
        self._cancelled = False
        self._last_prompt = ""
        self._mask_active = False
        
        self.setMinimumWidth(340)
        self.setMaximumWidth(400)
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
        hl.setContentsMargins(16, 12, 16, 12)
        title = QLabel("✦ AI Edit")
        title.setStyleSheet(f"""
            QLabel {{ background:transparent; border:none; color:{GOLD};
                      font-family:"Segoe UI Variable","Segoe UI",sans-serif;
                      font-size:14px; font-weight:700; }}
        """)
        hl.addWidget(title)
        hl.addStretch()
        model_label = QLabel("nano-banana-2")
        model_label.setStyleSheet(f"""
            QLabel {{ background:transparent; border:none; color:{TEXT_SEC};
                      font-family:"Consolas",monospace; font-size:11px; }}
        """)
        hl.addWidget(model_label)
        layout.addWidget(header)
        
        # ── Chat scroll ──
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(f"""
            QScrollArea {{ border:none; background-color:{BG_BASE}; }}
            QScrollBar:vertical {{ border:none; background:transparent; width:6px; }}
            QScrollBar::handle:vertical {{ background:rgba(255,255,255,0.10); border-radius:3px; min-height:30px; }}
            QScrollBar::handle:vertical:hover {{ background:rgba(255,255,255,0.20); }}
            QScrollBar::add-line,QScrollBar::sub-line {{ border:none; background:none; }}
        """)
        self.chat_container = QWidget()
        self.chat_container.setStyleSheet("background:transparent;")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setSpacing(8)
        self.chat_layout.setContentsMargins(0, 12, 0, 12)
        self._bottom_stretch = None
        self.scroll_area.setWidget(self.chat_container)
        layout.addWidget(self.scroll_area, 1)
        
        # ── Bottom input ──
        bottom = QWidget()
        bottom.setStyleSheet(f"QWidget {{ background-color:{BG_SURFACE}; border-top:1px solid {BORDER}; }}")
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(12, 10, 12, 12)
        bottom_layout.setSpacing(8)
        
        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        
        SMALL_BTN = f"""
            QPushButton {{ background:transparent; color:{TEXT_SEC}; border:1px dashed {BORDER};
                           padding:5px 10px; border-radius:6px;
                           font-family:"Segoe UI Variable","Segoe UI",sans-serif; font-size:12px; }}
            QPushButton:hover {{ background:{BG_RAISED}; color:{TEXT_PRI}; border-color:{TEXT_SEC}; }}
        """
        
        btn_upload = QPushButton("📎 Attach reference")
        btn_upload.clicked.connect(self.upload_ref_image)
        btn_upload.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_upload.setStyleSheet(SMALL_BTN)
        preset_row.addWidget(btn_upload)

        btn_cleanup = QPushButton("✨ Clean Up")
        btn_cleanup.clicked.connect(self._preset_cleanup)
        btn_cleanup.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cleanup.setStyleSheet(SMALL_BTN)
        preset_row.addWidget(btn_cleanup)

        MARK_BTN_ON = f"""
            QPushButton {{ background:{RED}; color:white; border:none;
                           padding:5px 10px; border-radius:6px;
                           font-family:"Segoe UI Variable","Segoe UI",sans-serif; font-size:12px; font-weight:600; }}
            QPushButton:hover {{ background:#DC2626; }}
        """
        self._mark_btn_off_qss = SMALL_BTN
        self._mark_btn_on_qss = MARK_BTN_ON

        self.btn_mark = QPushButton("✏️ Mark")
        self.btn_mark.clicked.connect(self._toggle_mask)
        self.btn_mark.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mark.setStyleSheet(SMALL_BTN)
        preset_row.addWidget(self.btn_mark)

        self.btn_clear_mask = QPushButton("✕ Clear")
        self.btn_clear_mask.clicked.connect(self._clear_mask)
        self.btn_clear_mask.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_mask.setStyleSheet(SMALL_BTN)
        self.btn_clear_mask.setVisible(False)
        preset_row.addWidget(self.btn_clear_mask)

        preset_row.addStretch()
        bottom_layout.addLayout(preset_row)
        
        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Describe your edit...")
        self.input_field.returnPressed.connect(self.send_message)
        self.input_field.setStyleSheet(f"""
            QLineEdit {{ background-color:{BG_RAISED}; color:{TEXT_PRI}; border:1px solid {BORDER};
                         border-radius:8px; padding:9px 14px;
                         font-family:"Segoe UI Variable","Segoe UI",sans-serif; font-size:13px;
                         selection-background-color:{ACCENT}; }}
            QLineEdit:focus {{ border:1px solid {ACCENT}; }}
            QLineEdit::placeholder {{ color:{TEXT_SEC}; }}
        """)
        input_row.addWidget(self.input_field)
        
        self.btn_send = QPushButton("Send")
        self.btn_send.clicked.connect(self.send_message)
        self.btn_send.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_send.setStyleSheet(f"""
            QPushButton {{ background-color:{ACCENT}; color:white; border:none;
                           border-radius:8px; padding:9px 16px;
                           font-family:"Segoe UI Variable","Segoe UI",sans-serif;
                           font-size:13px; font-weight:600; }}
            QPushButton:hover {{ background-color:#2563EB; }}
            QPushButton:pressed {{ background-color:#1D4ED8; }}
        """)
        input_row.addWidget(self.btn_send)
        
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.cancel_request)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{ background-color:{RED}; color:white; border:none;
                           border-radius:8px; padding:9px 12px;
                           font-family:"Segoe UI Variable","Segoe UI",sans-serif;
                           font-size:13px; font-weight:600; }}
            QPushButton:hover {{ background-color:#DC2626; }}
        """)
        self.btn_cancel.setVisible(False)
        input_row.addWidget(self.btn_cancel)
        
        bottom_layout.addLayout(input_row)
        layout.addWidget(bottom)
        
        # Welcome
        self.add_bubble(
            "Send a prompt to edit your screenshot.\n\n"
            "Try:\n• \"Remove the background\"\n"
            "• \"Erase the watermark\"\n"
            "• \"Make it look vintage\"",
            is_user=False
        )

    # ── Helpers ──────────────────────────────────────────────────────

    def pixmap_to_base64(self, pixmap):
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.ReadWrite)
        pixmap.save(buffer, "PNG")
        return base64.b64encode(buffer.data()).decode("utf-8")
    
    def add_bubble(self, text, is_user=True, pixmap=None, is_error=False):
        if self._bottom_stretch is not None:
            self.chat_layout.removeItem(self._bottom_stretch)
        bubble = ChatBubble(text, is_user, pixmap, is_error=is_error)
        self.chat_layout.addWidget(bubble)
        self._bottom_stretch = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self.chat_layout.addItem(self._bottom_stretch)
        QApplication.processEvents()
        self.scroll_area.verticalScrollBar().setValue(self.scroll_area.verticalScrollBar().maximum())
        return bubble

    # ── Presets ───────────────────────────────────────────────────────

    def _preset_cleanup(self):
        self.input_field.setText("Clean up this screenshot by removing all UI elements, overlays, text drops, and captions. Do not change anything else about the underlying picture.")
        self.send_message()

    def upload_ref_image(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Upload Reference Image", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if file_path:
            pixmap = QPixmap(file_path)
            self.ref_image_base64 = self.pixmap_to_base64(pixmap)
            self.add_bubble("📎 Reference attached", is_user=True, pixmap=pixmap)

    def _toggle_mask(self):
        self._mask_active = not self._mask_active
        if self._mask_active:
            self.canvas.enable_mask_mode()
            self.btn_mark.setText("✏️ Stop")
            self.btn_mark.setStyleSheet(self._mark_btn_on_qss)
            self.btn_clear_mask.setVisible(True)
        else:
            self.canvas.disable_mask_mode()
            self.btn_mark.setText("✏️ Mark")
            self.btn_mark.setStyleSheet(self._mark_btn_off_qss)
            self.btn_clear_mask.setVisible(False)

    def _clear_mask(self):
        self.canvas.clear_mask()
        # Also exit mask mode
        self._mask_active = False
        self.canvas.disable_mask_mode()
        self.btn_mark.setText("✏️ Mark")
        self.btn_mark.setStyleSheet(self._mark_btn_off_qss)
        self.btn_clear_mask.setVisible(False)

    # ── Send / Cancel / Retry ────────────────────────────────────────

    def send_message(self):
        prompt = self.input_field.text().strip()
        if not prompt:
            return
        if not config.KIE_API_KEY:
            self.add_bubble("⚠️ API key not configured.\n\nAdd KIE_API_KEY to your .env file.", is_user=False, is_error=True)
            return
        
        self._last_prompt = prompt
        self.input_field.clear()
        self._set_processing(True)
        self.add_bubble(prompt, is_user=True)
        self._processing_bubble = self.add_bubble("⏳ Processing your edit...", is_user=False)
        
        # If mask is active, use the masked composite and prepend instructions
        has_mask = self.canvas.has_mask() and self._mask_active
        if has_mask:
            image_pixmap = self.canvas.get_masked_pixmap()
            prompt = f"Only modify the areas that are highlighted/marked with bright red overlays in this image. Keep everything else exactly the same. Edit instruction: {prompt}"
            # Turn off mask mode and clear after sending
            self._mask_active = False
            self.canvas.disable_mask_mode()
            self.canvas.clear_mask()
            self.btn_mark.setText("✏️ Mark")
            self.btn_mark.setStyleSheet(self._mark_btn_off_qss)
            self.btn_clear_mask.setVisible(False)
        else:
            image_pixmap = self.canvas.current_pixmap
        
        image_b64 = self.pixmap_to_base64(image_pixmap)
        self._cancelled = False
        worker = AiWorker(config.KIE_API_KEY, prompt, image_b64, self._handle_result)
        self._thread = threading.Thread(target=worker.run, daemon=True)
        self._thread.start()
        self.ref_image_base64 = None
    
    def _set_processing(self, active):
        self.input_field.setEnabled(not active)
        self.btn_send.setVisible(not active)
        self.btn_cancel.setVisible(active)
        if active:
            self.input_field.setPlaceholderText("Working on it...")
        else:
            self.input_field.setPlaceholderText("Describe your edit...")
            self.input_field.setFocus()

    def _remove_processing_bubble(self):
        if self._processing_bubble:
            self._processing_bubble.setParent(None)
            self._processing_bubble.deleteLater()
            self._processing_bubble = None

    def cancel_request(self):
        self._cancelled = True
        self._remove_processing_bubble()
        self.add_bubble("Cancelled.", is_user=False)
        self._set_processing(False)

    def retry_last(self):
        if self._last_prompt:
            self.input_field.setText(self._last_prompt)
            self.send_message()

    # ── Result handling ──────────────────────────────────────────────

    def _handle_result(self, result):
        QApplication.instance().postEvent(self, _AiResultEvent(result))

    def customEvent(self, event):
        if isinstance(event, _AiResultEvent):
            self._on_result(event.result)

    def _on_result(self, result):
        if not isinstance(result, tuple):
            return
        
        kind = result[0]
        
        # Progress update — just update the processing bubble text
        if kind == "progress":
            if self._processing_bubble and not self._cancelled:
                # Find the QLabel inside the bubble and update text
                for child in self._processing_bubble.findChildren(QLabel):
                    child.setText(f"⏳ {result[1]}")
                    break
            return
        
        # Final result — always clean up processing state
        self._set_processing(False)
        self._remove_processing_bubble()
        
        if self._cancelled:
            return
        
        if kind == "success":
            pixmap = result[1]
            self.add_bubble("✅ Done! Image updated.", is_user=False, pixmap=pixmap)
            self.image_updated.emit(pixmap)
        elif kind == "error":
            error_type = result[1]
            detail = result[2] if len(result) > 2 else ""
            msg = self._friendly_error(error_type, detail)
            self.add_bubble(msg, is_user=False, is_error=True)

    def _friendly_error(self, error_type, detail=""):
        messages = {
            "upload_failed":  "📤 Upload failed\n\nCouldn't upload the image to the server. Check your connection.",
            "auth_failed":    "🔑 Authentication failed\n\nYour API key is invalid or expired. Check .env.",
            "rate_limited":   "🚦 Rate limited\n\nToo many requests. Wait a moment and try again.",
            "task_failed":    f"⚠️ Server error ({detail})\n\nThe API returned an error. Try again later.",
            "no_task_id":     "⚠️ Unexpected response\n\nThe server didn't return a task ID.",
            "no_output":      "🤷 No output generated\n\nThe model didn't produce a result. Try a different prompt.",
            "decode_failed":  "🖼️ Image decode error\n\nThe output image was corrupted. Try again.",
            "task_rejected":  f"🚫 Edit rejected\n\n{detail or 'The model could not process this edit. Try a different prompt.'}",
            "timeout":        "⏱️ Timed out\n\nThe request took too long (2 min). Try a simpler edit.",
            "connection":     "🌐 Connection error\n\nCheck your internet connection and try again.",
        }
        msg = messages.get(error_type, f"❌ Unexpected error: {detail}")
        return msg


class _AiResultEvent(QEvent):
    EVENT_TYPE = QEvent.Type(QEvent.registerEventType())
    def __init__(self, result):
        super().__init__(self.EVENT_TYPE)
        self.result = result
