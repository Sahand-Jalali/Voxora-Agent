"""Local desktop audio playback controller using ffplay and ffprobe."""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path


def format_duration(seconds: float) -> str:
    """Format seconds into MM:SS."""
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    return f"{minutes:02d}:{secs:02d}"


class LocalAudioPlayer:
    """Lightweight audio player supporting play, pause, resume, and progress tracking."""

    def __init__(self) -> None:
        self._ffplay = shutil.which("ffplay")
        self._ffprobe = shutil.which("ffprobe")
        self._gst = shutil.which("gst-play-1.0")
        self._process: subprocess.Popen[bytes] | None = None
        self._file_path: Path | None = None
        self._duration: float = 0.0
        self._offset: float = 0.0
        self._started_at: float | None = None
        self._is_playing: bool = False

    @property
    def is_playing(self) -> bool:
        if self._is_playing and self._process is not None:
            if self._process.poll() is not None:
                self._is_playing = False
                self._started_at = None
                self._offset = 0.0
                self._process = None
        return self._is_playing

    @property
    def duration(self) -> float:
        return self._duration

    @property
    def position(self) -> float:
        if self.is_playing and self._started_at is not None:
            elapsed = self._offset + (time.monotonic() - self._started_at)
            if self._duration > 0:
                return min(self._duration, elapsed)
            return elapsed
        return self._offset

    def load(self, file_path: Path) -> float:
        """Stop current audio, load a new file, and return its duration in seconds."""
        self.stop()
        self._file_path = file_path
        self._offset = 0.0
        self._duration = self._probe_duration(file_path)
        return self._duration

    def _probe_duration(self, file_path: Path) -> float:
        if not self._ffprobe or not file_path.exists():
            return 0.0
        try:
            out = subprocess.check_output(
                [
                    self._ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(file_path),
                ],
                text=True,
                timeout=5,
            ).strip()
            return max(0.0, float(out))
        except Exception:
            return 0.0

    def play(self) -> None:
        """Start or resume playback from current offset."""
        if self._file_path is None or not self._file_path.exists():
            raise FileNotFoundError("No generated audio file is loaded.")

        if self.is_playing:
            return

        if self._duration > 0 and self._offset >= self._duration - 0.1:
            self._offset = 0.0

        self._terminate_process()

        if self._ffplay:
            cmd = [
                self._ffplay,
                "-nodisp",
                "-autoexit",
                "-loglevel",
                "quiet",
                "-ss",
                f"{self._offset:.2f}",
                str(self._file_path),
            ]
        elif self._gst:
            cmd = [self._gst, "--quiet", str(self._file_path)]
        else:
            raise RuntimeError(
                "No supported audio player found (ffplay or gst-play-1.0)."
            )

        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._started_at = time.monotonic()
        self._is_playing = True

    def pause(self) -> None:
        """Pause playback and preserve current playback position."""
        if not self.is_playing:
            return
        self._offset = self.position
        self._started_at = None
        self._is_playing = False
        self._terminate_process()

    def stop(self) -> None:
        """Stop playback and reset offset to the start."""
        self._is_playing = False
        self._started_at = None
        self._offset = 0.0
        self._terminate_process()

    def _terminate_process(self) -> None:
        if self._process is None:
            return
        try:
            if self._process.poll() is None:
                self._process.terminate()
                try:
                    self._process.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait(timeout=1.5)
        except Exception:
            pass
        finally:
            self._process = None
