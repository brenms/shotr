import sys
import keyboard
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QObject, pyqtSignal
from tray import SystemTrayApp
from screenshot import ScreenOverlay
from video_downloader import VideoDownloader
import config

class HotkeyListener(QObject):
    capture_signal = pyqtSignal()

    def __init__(self):
        super().__init__()
        # add_hotkey runs in a background thread, so we emit a signal
        # to safely trigger UI stuff on the main thread.
        keyboard.add_hotkey(config.HOTKEY_SCREENSHOT, self.trigger_capture)

    def trigger_capture(self):
        self.capture_signal.emit()

import os

def main():
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "0"
    os.environ["QT_SCALE_FACTOR"] = "1"
    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
    
    # Tell Windows this is "Shotr", not "python.exe" — fixes taskbar icon
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("shotr.app")
    
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    
    # Set app-wide icon (taskbar + all windows)
    icon_path = Path(__file__).parent / "icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    else:
        app.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.png")))
    
    # Init tray
    tray = SystemTrayApp(app)
    
    # Init video downloader
    downloader = VideoDownloader(app)
    
    # Init Hotkey -> Overlay system
    hotkey_listener = HotkeyListener()
    
    # We must keep a reference to the overlay so it doesn't get garbage collected
    current_overlay = None
    
    def show_overlay():
        nonlocal current_overlay
        if current_overlay is None or not current_overlay.isVisible():
            current_overlay = ScreenOverlay()
            current_overlay.show()
    
    hotkey_listener.capture_signal.connect(show_overlay)
    tray.action_capture.triggered.connect(show_overlay)
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
