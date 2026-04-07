import sys
import threading
import time
import os
from pathlib import Path
import mss
import imageio
import numpy as np
import config
from datetime import datetime


class VideoRecorder:
    def __init__(self):
        self.is_recording = False
        self.is_paused = False
        self._thread = None
        self._writer = None
        self._start_time = None
        self._paused_duration = 0
        self._pause_start = None
        self.save_path = None
        self._bbox = None
        
    def start_recording(self, bbox: dict) -> Path:
        """Starts recording a screen region to an MP4 file."""
        self.is_recording = True
        self.is_paused = False
        self._paused_duration = 0
        self._pause_start = None
        self._bbox = bbox
        
        filename = f"Shotr_Record_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        self.save_path = config.DEFAULT_SCREENSHOT_DIR / filename
        self._start_time = time.time()
        
        # Start a background thread to grab frames
        self._thread = threading.Thread(target=self._record_loop, args=(bbox,), daemon=True)
        self._thread.start()
        
        return self.save_path
    
    def pause_recording(self):
        """Pauses the recording."""
        if self.is_recording and not self.is_paused:
            self.is_paused = True
            self._pause_start = time.time()
    
    def resume_recording(self):
        """Resumes the recording."""
        if self.is_recording and self.is_paused:
            if self._pause_start:
                self._paused_duration += time.time() - self._pause_start
                self._pause_start = None
            self.is_paused = False
        
    def stop_recording(self):
        """Stops the recording loop and finalizes the video."""
        self.is_recording = False
        self.is_paused = False
        if self._thread:
            self._thread.join(timeout=5)
    
    def cancel_recording(self):
        """Stops recording and deletes the file."""
        path = self.save_path
        self.stop_recording()
        if path and path.exists():
            try:
                os.remove(path)
            except:
                pass
    
    def restart_recording(self, bbox: dict = None) -> Path:
        """Stops current recording, deletes the file, and starts fresh."""
        old_path = self.save_path
        old_bbox = self._bbox
        self.stop_recording()
        if old_path and old_path.exists():
            try:
                os.remove(old_path)
            except:
                pass
        return self.start_recording(bbox or old_bbox)
    
    def get_elapsed_seconds(self) -> float:
        """Returns elapsed recording time (excluding paused time)."""
        if not self._start_time:
            return 0.0
        elapsed = time.time() - self._start_time - self._paused_duration
        if self.is_paused and self._pause_start:
            elapsed -= (time.time() - self._pause_start)
        return max(0, elapsed)
            
    def _record_loop(self, bbox: dict):
        # We aim for ~30 FPS
        target_fps = 30
        frame_time = 1.0 / target_fps
        
        self._writer = imageio.get_writer(
            str(self.save_path), 
            fps=target_fps, 
            macro_block_size=None,
            format='FFMPEG', 
            mode='I', 
            codec='libx264'
        )
        
        with mss.mss() as sct:
            while self.is_recording:
                start_time = time.time()
                
                if self.is_paused:
                    time.sleep(0.05)
                    continue
                
                # Grab screenshot
                sct_img = sct.grab(bbox)
                
                # Convert mss dict (BGRA) to a numpy array, then to RGB
                img = np.array(sct_img)
                rgb = img[:, :, [2, 1, 0]]
                
                self._writer.append_data(rgb)
                
                # Sleep to maintain FPS
                elapsed = time.time() - start_time
                sleep_time = frame_time - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)
                    
            self._writer.close()
