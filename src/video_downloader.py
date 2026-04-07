import re
import yt_dlp
import threading
from PyQt6.QtCore import QObject, pyqtSignal, QTimer, Qt
from PyQt6.QtWidgets import QApplication, QMessageBox
import config
from datetime import datetime

# Regex for supported domains
SUPPORTED_URL_PATTERN = re.compile(
    r'(https?://(?:www\.)?(?:youtube\.com|youtu\.be|tiktok\.com|instagram\.com|facebook\.com)/.+)',
    re.IGNORECASE
)

class VideoDownloader(QObject):
    download_started = pyqtSignal(str)
    download_finished = pyqtSignal(str, bool, str)  # url, success, message

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.clipboard = QApplication.clipboard()
        self.last_clipboard_text = self.clipboard.text()
        
        # We poll clipboard changes every second just to be safe, 
        # or we could use QClipboard signal `dataChanged`, which is better.
        self.clipboard.dataChanged.connect(self.on_clipboard_change)
        
        # Keep track of recently prompted URLs to avoid spamming
        self.prompted_urls = set()

        self.download_finished.connect(self.on_download_result)

    def on_clipboard_change(self):
        text = self.clipboard.text().strip()
        if text != self.last_clipboard_text and text not in self.prompted_urls:
            self.last_clipboard_text = text
            match = SUPPORTED_URL_PATTERN.search(text)
            if match:
                url = match.group(1)
                self.prompt_download(url)

    def prompt_download(self, url: str):
        self.prompted_urls.add(url)
        
        # Determine platform to make text nicer
        platform = "Video"
        if "youtube.com" in url or "youtu.be" in url: platform = "YouTube"
        elif "tiktok.com" in url: platform = "TikTok"
        elif "instagram.com" in url: platform = "Instagram"
        elif "facebook.com" in url: platform = "Facebook"
        
        # Show prompt
        reply = QMessageBox.question(
            None, 
            'Download Detected',
            f'You copied a {platform} link. Do you want to download this video?\n\n{url}',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
            QMessageBox.StandardButton.Yes
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.start_download(url)

    def start_download(self, url: str):
        self.download_started.emit(url)
        thread = threading.Thread(target=self._download_worker, args=(url,))
        thread.daemon = True
        thread.start()

    def _download_worker(self, url: str):
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            ydl_opts = {
                'outtmpl': str(config.DEFAULT_VIDEO_DIR / f'%(title)s_{timestamp}.%(ext)s'),
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                'quiet': True,
                'no_warnings': True,
                # TikTok requires this sometimes
                'referer': 'https://www.tiktok.com/',
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
                
            self.download_finished.emit(url, True, "Download completed successfully.")
        except Exception as e:
            self.download_finished.emit(url, False, str(e))

    def on_download_result(self, url: str, success: bool, message: str):
        if success:
            QMessageBox.information(None, "Download Complete", f"Saved video from {url}\nTo: {config.DEFAULT_VIDEO_DIR}")
        else:
            QMessageBox.warning(None, "Download Failed", f"Failed to download from {url}\nError: {message}")
