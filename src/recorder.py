import sys
import subprocess
import threading
import time
import os
import shutil
from pathlib import Path
import config
from datetime import datetime


def _find_ffmpeg() -> str:
    """Locate the ffmpeg binary."""
    path = shutil.which('ffmpeg')
    if path:
        return path
    # Fallback: try imageio_ffmpeg if installed
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    return 'ffmpeg'  # Hope it's on PATH


_FFMPEG = _find_ffmpeg()
# Hide console windows on Windows
_CREATION_FLAGS = (subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == 'win32' else 0


class VideoRecorder:
    def __init__(self):
        self.is_recording = False
        self.is_paused = False
        self._process: subprocess.Popen | None = None
        self._start_time = None
        self._paused_duration = 0
        self._pause_start = None
        self.save_path = None
        self._bbox = None
        self._segments: list[Path] = []
        self._current_segment: Path | None = None
        self._finalized = threading.Event()
        self._stderr_log = None

    # ── public API ──────────────────────────────────────────────────

    def start_recording(self, bbox: dict) -> Path:
        """Starts recording a screen region to an MP4 file."""
        self.is_recording = True
        self.is_paused = False
        self._paused_duration = 0
        self._pause_start = None
        self._bbox = bbox
        self._segments = []
        self._finalized.clear()

        filename = f"Shotr_Record_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        self.save_path = config.DEFAULT_SCREENSHOT_DIR / filename
        self._start_time = time.time()

        self._start_segment()
        return self.save_path

    def pause_recording(self):
        """Pauses the recording (ends current segment)."""
        if self.is_recording and not self.is_paused:
            self.is_paused = True
            self._pause_start = time.time()
            self._stop_segment()

    def resume_recording(self):
        """Resumes the recording (starts a new segment)."""
        if self.is_recording and self.is_paused:
            if self._pause_start:
                self._paused_duration += time.time() - self._pause_start
                self._pause_start = None
            self.is_paused = False
            self._start_segment()

    def stop_recording(self):
        """Stops the recording and finalises the video file."""
        if not self.is_recording and self._finalized.is_set():
            return
        self.is_recording = False
        if self.is_paused:
            self.is_paused = False
        else:
            self._stop_segment()

        # Concatenate segments → final file (runs in a thread so the UI
        # doesn't freeze while ffmpeg concatenates)
        t = threading.Thread(target=self._finalize, daemon=True)
        t.start()
        # Block until done (up to 60 s for very long recordings)
        self._finalized.wait(timeout=60)

    def cancel_recording(self):
        """Stops recording and deletes all files."""
        segments = list(self._segments)
        save = self.save_path

        self.is_recording = False
        self.is_paused = False
        self._stop_segment()
        self._finalized.set()

        for seg in segments:
            _safe_delete(seg)
        _safe_delete(save)

    def restart_recording(self, bbox: dict = None) -> Path:
        """Stops current recording, deletes the files, and starts fresh."""
        old_save = self.save_path
        old_segments = list(self._segments)
        old_bbox = self._bbox

        self.is_recording = False
        self.is_paused = False
        self._stop_segment()

        for seg in old_segments:
            _safe_delete(seg)
        _safe_delete(old_save)

        return self.start_recording(bbox or old_bbox)

    def get_elapsed_seconds(self) -> float:
        """Returns elapsed recording time (excluding paused time)."""
        if not self._start_time:
            return 0.0
        elapsed = time.time() - self._start_time - self._paused_duration
        if self.is_paused and self._pause_start:
            elapsed -= (time.time() - self._pause_start)
        return max(0, elapsed)

    # ── internals ───────────────────────────────────────────────────

    def _start_segment(self):
        """Launch a native ffmpeg gdigrab capture for the selected region."""
        seg_name = f"_shotr_seg_{len(self._segments)}_{int(time.time())}.mp4"
        seg_path = config.DEFAULT_SCREENSHOT_DIR / seg_name
        self._current_segment = seg_path
        self._segments.append(seg_path)

        x = self._bbox['left']
        y = self._bbox['top']
        w = self._bbox['width']
        h = self._bbox['height']

        # libx264 requires even dimensions
        if w % 2 != 0:
            w -= 1
        if h % 2 != 0:
            h -= 1

        cmd = [
            _FFMPEG,
            '-f', 'gdigrab',
            '-framerate', '30',
            '-offset_x', str(x),
            '-offset_y', str(y),
            '-video_size', f'{w}x{h}',
            '-draw_mouse', '1',
            '-i', 'desktop',
            '-c:v', 'libx264',
            '-preset', 'ultrafast',
            '-tune', 'zerolatency',
            '-pix_fmt', 'yuv420p',
            '-movflags', '+faststart',
            '-y',
            str(seg_path),
        ]

        # Log stderr to a file for debugging
        log_path = config.DEFAULT_SCREENSHOT_DIR / f"_shotr_ffmpeg_{len(self._segments)-1}.log"
        try:
            self._stderr_log = open(log_path, 'w')
        except OSError:
            self._stderr_log = None

        try:
            self._process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=self._stderr_log or subprocess.DEVNULL,
                creationflags=_CREATION_FLAGS,
            )
            print(f"[Shotr] ffmpeg started: PID={self._process.pid}, segment={seg_path.name}", file=sys.stderr)
        except Exception as e:
            print(f"[Shotr] Failed to start ffmpeg: {e}", file=sys.stderr)
            self._process = None

    def _stop_segment(self):
        """Gracefully quit the running ffmpeg process."""
        proc = self._process
        self._process = None
        if proc is None or proc.poll() is not None:
            return

        # Step 1: Send 'q' + newline to stdin — ffmpeg's standard graceful quit.
        try:
            proc.stdin.write(b'q\n')
            proc.stdin.flush()
        except OSError:
            pass

        try:
            proc.wait(timeout=10)
            print(f"[Shotr] ffmpeg exited cleanly (code={proc.returncode})", file=sys.stderr)
            self._close_stderr_log()
            return  # Clean exit
        except subprocess.TimeoutExpired:
            print("[Shotr] ffmpeg did not respond to 'q', trying stdin close...", file=sys.stderr)

        # Step 2: Close stdin — ffmpeg treats EOF as a stop signal.
        try:
            proc.stdin.close()
        except OSError:
            pass

        try:
            proc.wait(timeout=5)
            print(f"[Shotr] ffmpeg exited after stdin close (code={proc.returncode})", file=sys.stderr)
            self._close_stderr_log()
            return
        except subprocess.TimeoutExpired:
            pass

        # Step 3: CTRL_BREAK (Windows) — ffmpeg handles this like Ctrl+C.
        if sys.platform == 'win32':
            try:
                import signal
                proc.send_signal(signal.CTRL_BREAK_EVENT)
                proc.wait(timeout=5)
                print(f"[Shotr] ffmpeg exited after CTRL_BREAK (code={proc.returncode})", file=sys.stderr)
                self._close_stderr_log()
                return
            except (subprocess.TimeoutExpired, OSError):
                pass

        # Step 4: Hard kill as last resort.
        print("[Shotr] ffmpeg did not exit gracefully, killing", file=sys.stderr)
        proc.kill()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        self._close_stderr_log()

    def _close_stderr_log(self):
        """Close the stderr log file handle if open."""
        log = self._stderr_log
        self._stderr_log = None
        if log and not log.closed:
            try:
                log.close()
            except OSError:
                pass

    def _finalize(self):
        """Merge segments into the final output file."""
        try:
            valid = [s for s in self._segments if s.exists() and s.stat().st_size > 0]

            if not valid:
                print("[Shotr] No valid segments recorded.", file=sys.stderr)
                return

            if len(valid) == 1:
                # Single segment → just rename it
                _safe_move(valid[0], self.save_path)
                return

            # Multiple segments → ffmpeg concat demuxer
            list_file = config.DEFAULT_SCREENSHOT_DIR / '_shotr_concat.txt'
            try:
                with open(list_file, 'w', encoding='utf-8') as f:
                    for seg in valid:
                        # ffmpeg concat needs forward slashes or escaped backslashes
                        safe = str(seg).replace('\\', '/')
                        f.write(f"file '{safe}'\n")

                cmd = [
                    _FFMPEG,
                    '-y',
                    '-f', 'concat',
                    '-safe', '0',
                    '-i', str(list_file),
                    '-c', 'copy',
                    '-movflags', '+faststart',
                    str(self.save_path),
                ]
                subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=120,
                    creationflags=_CREATION_FLAGS,
                )
            finally:
                _safe_delete(list_file)
                for seg in self._segments:
                    _safe_delete(seg)

        except Exception as e:
            print(f"[Shotr] Finalize error: {e}", file=sys.stderr)
            # Last-ditch: try to keep at least the last segment
            valid = [s for s in self._segments if s.exists() and s.stat().st_size > 0]
            if valid:
                _safe_move(valid[-1], self.save_path)
        finally:
            self._finalized.set()


# ── helpers ─────────────────────────────────────────────────────────

def _safe_delete(path: Path | None):
    if path is None:
        return
    try:
        if path.exists():
            os.remove(path)
    except OSError:
        pass


def _safe_move(src: Path, dst: Path):
    try:
        src.rename(dst)
    except OSError:
        shutil.move(str(src), str(dst))
