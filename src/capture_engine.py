import mss
import mss.tools
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QImage, QPixmap
import io
from PIL import Image

def capture_region(bbox: dict, save_path: Path):
    """
    Captures a specific region of the screen.
    bbox dict format: {"top": int, "left": int, "width": int, "height": int}
    """
    with mss.mss() as sct:
        # Grab the screen region
        sct_img = sct.grab(bbox)
        
        # Save to disk
        mss.tools.to_png(sct_img.rgb, sct_img.size, output=str(save_path))
        
        # Get raw bytes to convert to QImage
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        
        # Save image to byte stream to load into Qt
        byte_stream = io.BytesIO()
        img.save(byte_stream, format='PNG')
        
        # Copy to clipboard
        clipboard = QApplication.clipboard()
        qimg = QImage.fromData(byte_stream.getvalue())
        clipboard.setImage(qimg)
        print(f"Captured {bbox} and saved to {save_path} + clipboard.")
        return save_path

def capture_all_screens():
    """Returns a full capture of all screens to be used as a stable background."""
    with mss.mss() as sct:
        # monitor 0 is all monitors combined
        monitor = sct.monitors[0]
        sct_img = sct.grab(monitor)
        
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        byte_stream = io.BytesIO()
        img.save(byte_stream, format='PNG')
        
        qimg = QImage.fromData(byte_stream.getvalue())
        return qimg, monitor
