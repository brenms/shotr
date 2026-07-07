from pathlib import Path
from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication, QStyle
from PyQt6.QtGui import QIcon, QAction
from settings_window import SettingsWindow
from recording_bar import stop_all_recordings

class SystemTrayApp:
    def __init__(self, app: QApplication):
        self.app = app
        
        # Create the tray icon
        self.tray_icon = QSystemTrayIcon(self.app)
        
        icon_path = Path(__file__).parent / "icon.ico"
        if not icon_path.exists():
            icon_path = Path(__file__).parent / "icon.png"
        self.tray_icon.setIcon(QIcon(str(icon_path)))
        
        # Left-click on tray icon opens capture
        self.tray_icon.activated.connect(self._on_activated)
        
        # Create a menu (right-click)
        self.menu = QMenu()
        
        # Add actions
        self.action_capture = QAction("Capture Screen (Ctrl+Shift+S)")
        self.action_capture.triggered.connect(self.trigger_capture)
        self.menu.addAction(self.action_capture)
        
        self.menu.addSeparator()

        self.action_settings = QAction("Settings")
        self.action_settings.triggered.connect(self.open_settings)
        self.menu.addAction(self.action_settings)
        
        self.menu.addSeparator()
        
        self.action_quit = QAction("Quit")
        self.action_quit.triggered.connect(self.quit_app)
        self.menu.addAction(self.action_quit)
        
        # Set the menu to the tray icon
        self.tray_icon.setContextMenu(self.menu)
        self.tray_icon.setToolTip("Shotr - Click to capture")
        
        # Show the tray icon
        self.tray_icon.show()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            # Single left-click -> open capture overlay
            self.action_capture.trigger()

    def trigger_capture(self):
        print("Capture triggered manually.")

    def open_settings(self):
        if not hasattr(self, "settings_window") or self.settings_window is None:
            self.settings_window = SettingsWindow()
        self.settings_window.show()
        self.settings_window.activateWindow()

    def quit_app(self):
        # Finalize any active recording first — otherwise ffmpeg is left
        # running after the app exits, recording the desktop indefinitely.
        stop_all_recordings()
        self.app.quit()

