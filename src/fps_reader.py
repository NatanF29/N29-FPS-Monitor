"""Leitor assíncrono de FPS, Frame Time e 1% Low via Intel PresentMon CLI."""

from __future__ import annotations

import csv
import ctypes
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

try:
    from .config import get_app_dir, get_resource_path
except ImportError:
    from config import get_app_dir, get_resource_path


@dataclass
class FpsSnapshot:
    """Métricas recentes de desempenho de quadros."""

    fps: float | None = None
    frametime_ms: float | None = None
    one_percent_low: float | None = None
    active_pid: int | None = None


def get_foreground_pid() -> int | None:
    """Obtém o PID da janela ativa em primeiro plano no Windows."""
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = ctypes.c_ulong(0)
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value) if pid.value > 0 else None
    except Exception:
        return None


def find_presentmon_exe() -> Path | None:
    """Localiza bin/PresentMon.exe na pasta do app ou nos recursos empacotados."""
    candidates = [
        get_app_dir() / "bin" / "PresentMon.exe",
        get_resource_path("bin/PresentMon.exe"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


class FrameWindow:
    """Janela móvel para cálculo de FPS médio, Frame Time e 1% Low."""

    def __init__(self, fps_window_sec: float = 1.0, low_window_sec: float = 3.0) -> None:
        self._fps_window_sec = fps_window_sec
        self._low_window_sec = low_window_sec
        self._samples: deque[tuple[float, float]] = deque(maxlen=2000)

    def clear(self) -> None:
        self._samples.clear()

    def add_frame(self, timestamp: float, frametime_ms: float) -> None:
        if frametime_ms <= 0.0 or frametime_ms > 10000.0:
            return
        self._samples.append((timestamp, frametime_ms))
        self._prune(timestamp)

    def _prune(self, now: float) -> None:
        cutoff = now - self._low_window_sec
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

    def compute(self, now: float | None = None, active_pid: int | None = None) -> FpsSnapshot:
        ts = now if now is not None else time.monotonic()
        self._prune(ts)
        if not self._samples:
            return FpsSnapshot(active_pid=active_pid)

        # Se nenhum quadro chegou nos últimos 1.5s, considera app ocioso
        if ts - self._samples[-1][0] > 1.5:
            return FpsSnapshot(active_pid=active_pid)

        fps_cutoff = ts - self._fps_window_sec
        recent_fts = [ft for t, ft in self._samples if t >= fps_cutoff]
        if not recent_fts:
            recent_fts = [self._samples[-1][1]]

        avg_ft = sum(recent_fts) / len(recent_fts)
        fps = 1000.0 / avg_ft if avg_ft > 0 else None

        all_fts = sorted((ft for _, ft in self._samples), reverse=True)
        one_pct_low: float | None = None
        if len(all_fts) >= 10:
            worst_count = max(1, int(len(all_fts) * 0.01))
            avg_worst_ft = sum(all_fts[:worst_count]) / worst_count
            if avg_worst_ft > 0:
                one_pct_low = 1000.0 / avg_worst_ft

        return FpsSnapshot(
            fps=fps,
            frametime_ms=avg_ft,
            one_percent_low=one_pct_low,
            active_pid=active_pid,
        )


class FpsReader:
    """Lê saída CSV do Intel PresentMon.exe em thread daemon filtrando pelo PID ativo."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._process: subprocess.Popen[str] | None = None
        self._window = FrameWindow()
        self._current_pid: int | None = None
        self._last_pid_check = 0.0
        self._exe_path: Path | None = find_presentmon_exe()
        self._access_denied = False

    @property
    def is_available(self) -> bool:
        """Indica se o executável PresentMon.exe está disponível."""
        return self._exe_path is not None and self._exe_path.is_file()

    @property
    def access_denied(self) -> bool:
        return self._access_denied

    def start(self) -> None:
        """Inicia leitura assíncrona caso PresentMon.exe exista."""
        self._exe_path = find_presentmon_exe()
        if not self.is_available:
            return
        if self._thread is not None and self._thread.is_alive():
            return

        self._access_denied = False
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._reader_loop,
            name="PresentMonReader",
            daemon=True,
        )
        self._thread.start()

    def _refresh_foreground_pid_locked(self, now: float) -> None:
        if now - self._last_pid_check < 0.1:
            return
        self._last_pid_check = now
        fg_pid = get_foreground_pid()
        if fg_pid != self._current_pid:
            self._current_pid = fg_pid
            self._window.clear()

    def get_snapshot(self) -> FpsSnapshot:
        """Retorna snapshot atual de FPS, Frame Time e 1% Low."""
        now = time.monotonic()
        with self._lock:
            self._last_pid_check = 0.0
            self._refresh_foreground_pid_locked(now)
            return self._window.compute(now=now, active_pid=self._current_pid)

    def _reader_loop(self) -> None:
        flag_profiles = [
            [
                "--output_stdout",
                "--no_console_stats",
                "--session_name",
                "N29PresentMon",
                "--stop_existing_session",
                "--v1_metrics",
                "--no_track_input",
                "--no_track_gpu",
            ],
            [
                "--output_stdout",
                "--no_console_stats",
                "--stop_existing_session",
            ],
            ["--output_stdout"],
        ]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        for flags in flag_profiles:
            if self._stop_event.is_set() or self._exe_path is None:
                return

            cmd = [str(self._exe_path), *flags]
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    stdin=subprocess.DEVNULL,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=creationflags,
                )
            except OSError:
                return

            with self._lock:
                self._process = proc

            received_header = self._consume_stdout(proc)
            stderr_text = ""
            if not received_header and proc.stderr is not None:
                try:
                    stderr_text = proc.stderr.read() or ""
                except Exception:
                    pass
            self._terminate_process(proc)

            if "access denied" in stderr_text.lower():
                self._access_denied = True
                break

            if received_header or self._stop_event.is_set():
                break

    def _consume_stdout(self, proc: subprocess.Popen[str]) -> bool:
        if proc.stdout is None:
            return False

        pid_idx: int | None = None
        ft_idx: int | None = None

        for raw_line in proc.stdout:
            if self._stop_event.is_set():
                break
            line = raw_line.strip()
            if not line:
                continue

            try:
                row = next(csv.reader([line]))
            except Exception:
                continue

            if pid_idx is None or ft_idx is None:
                lowered = [col.strip().lower() for col in row]
                if "processid" in lowered or "pid" in lowered:
                    pid_idx = lowered.index("processid") if "processid" in lowered else lowered.index("pid")
                    for ft_name in ("msbetweenpresents", "frametime", "msbetweenappstart"):
                        if ft_name in lowered:
                            ft_idx = lowered.index(ft_name)
                            break
                continue

            if len(row) <= max(pid_idx, ft_idx):
                continue

            try:
                row_pid = int(row[pid_idx])
                ft_ms = float(row[ft_idx])
            except ValueError:
                continue

            now = time.monotonic()
            with self._lock:
                self._refresh_foreground_pid_locked(now)
                if self._current_pid is not None and row_pid == self._current_pid:
                    self._window.add_frame(now, ft_ms)

        return pid_idx is not None and ft_idx is not None

    @staticmethod
    def _terminate_process(proc: subprocess.Popen[str]) -> None:
        if proc.poll() is not None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def stop(self) -> None:
        """Encerra a thread leitora e finaliza o subprocesso PresentMon.exe se ativo."""
        self._stop_event.set()
        with self._lock:
            proc = self._process
            self._process = None
        if proc is not None:
            self._terminate_process(proc)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None
