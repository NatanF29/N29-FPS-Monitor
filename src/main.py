"""Ponto de entrada do N29 FPS Monitor."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys
import threading
import time
from typing import Any

import customtkinter as ctk
import keyboard

try:
    from .config import AppConfig
    from .fps_reader import FpsReader, FpsSnapshot
    from .metrics import HardwareSnapshot, MetricsCollector, ensure_pawnio_if_needed, is_admin, is_pawnio_installed
    from .overlay import OverlayWindow
    from .settings_ui import SettingsWindow
    from .tray import TrayManager
except ImportError:
    from config import AppConfig
    from fps_reader import FpsReader, FpsSnapshot
    from metrics import HardwareSnapshot, MetricsCollector, ensure_pawnio_if_needed, is_admin, is_pawnio_installed
    from overlay import OverlayWindow
    from settings_ui import SettingsWindow
    from tray import TrayManager


MUTEX_NAME = "Local\\N29_FPS_Monitor_SingleInstance_Mutex"
ERROR_ALREADY_EXISTS = 183


class SingleInstanceLock:
    """Garante instância única no Windows usando Mutex nomeado."""

    def __init__(self, name: str = MUTEX_NAME) -> None:
        self._name = name
        self._handle: int | None = None
        self.already_running = False
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        self._kernel32.CreateMutexW.restype = wintypes.HANDLE
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.restype = wintypes.BOOL

    def acquire(self) -> bool:
        try:
            handle = self._kernel32.CreateMutexW(None, False, self._name)
            last_error = ctypes.get_last_error()
            if handle:
                self._handle = int(handle)
            if last_error == ERROR_ALREADY_EXISTS:
                self.already_running = True
                return False
            return True
        except Exception:
            return True

    def release(self) -> None:
        if self._handle is not None:
            try:
                self._kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None


class N29Application:
    """Orquestra overlay, UI de configurações, coleta de métricas, tray e atalho global."""

    def __init__(self) -> None:
        self._config = AppConfig.load()
        self._root = ctk.CTk()
        self._root.withdraw()  # Inicia minimizado na bandeja do sistema

        self._stop_event = threading.Event()
        self._shutting_down = False
        self._registered_hotkey: Any = None

        ensure_pawnio_if_needed()
        self._collector = MetricsCollector()
        self._fps_reader = FpsReader()
        self._fps_reader.start()

        self._overlay = OverlayWindow(
            config=self._config,
            master=self._root,
            on_visibility_changed=self._on_overlay_visibility_changed,
        )

        self._settings_ui = SettingsWindow(
            root=self._root,
            config=self._config,
            presentmon_available=self._fps_reader.is_available,
            admin_active=is_admin(),
            pawnio_active=is_pawnio_installed(),
            on_config_changed=self._on_config_changed,
            on_toggle_overlay=self.toggle_overlay,
            on_hotkey_changed=self._register_hotkey,
            on_save_config=self._save_config,
        )

        self._tray = TrayManager(
            dispatch_ui=self._dispatch_ui,
            on_toggle_overlay=self.toggle_overlay,
            on_toggle_layout=self.toggle_layout,
            on_open_settings=self._settings_ui.show,
            on_quit=self.shutdown,
        )

        self._poll_thread: threading.Thread | None = None

    def _dispatch_ui(self, fn: Any) -> None:
        if self._shutting_down:
            return
        try:
            self._root.after(0, fn)
        except Exception:
            pass

    def _on_overlay_visibility_changed(self, visible: bool) -> None:
        self._settings_ui.set_overlay_visible(visible)

    def _on_config_changed(self, cfg: AppConfig) -> None:
        self._config = cfg
        self._overlay.apply_config(cfg)

    def _save_config(self, cfg: AppConfig) -> None:
        self._config = cfg
        self._config.save()

    def toggle_overlay(self) -> bool:
        visible = self._overlay.toggle()
        self._settings_ui.set_overlay_visible(visible)
        return visible

    def toggle_layout(self) -> None:
        self._config.layout_mode = "compact_bar" if self._config.layout_mode == "list" else "list"
        self._config.save()
        self._overlay.apply_config(self._config)
        self._settings_ui.refresh_from_config()

    def _register_hotkey(self, combo: str) -> tuple[bool, str]:
        if self._registered_hotkey is not None:
            try:
                keyboard.remove_hotkey(self._registered_hotkey)
            except Exception:
                pass
            self._registered_hotkey = None

        try:
            self._registered_hotkey = keyboard.add_hotkey(
                combo,
                lambda: self._dispatch_ui(self.toggle_overlay),
                suppress=False,
            )
            self._config.hotkey = combo
            return True, f"Atalho ativo: {combo.upper()}"
        except Exception as exc:
            return False, f"Erro ao registrar '{combo}': {exc}"

    def _polling_loop(self) -> None:
        while not self._stop_event.is_set():
            hw_snap: HardwareSnapshot = self._collector.collect()
            fps_snap: FpsSnapshot = self._fps_reader.get_snapshot()

            if not self._stop_event.is_set():
                self._dispatch_ui(
                    lambda h=hw_snap, f=fps_snap: self._overlay.update_metrics(h, f)
                )

            interval_sec = max(0.25, self._config.update_interval_ms / 1000.0)
            self._stop_event.wait(interval_sec)

    def start(self, open_settings: bool = False, show_overlay: bool = False) -> None:
        """Inicia tray, atalho global, coleta assíncrona e loop principal Tk."""
        self._register_hotkey(self._config.hotkey)
        self._tray.start()

        if show_overlay:
            self._overlay.show()
        if open_settings:
            self._root.after(100, self._settings_ui.show)

        self._poll_thread = threading.Thread(
            target=self._polling_loop,
            name="MetricsPollingThread",
            daemon=True,
        )
        self._poll_thread.start()

        try:
            self._root.mainloop()
        except KeyboardInterrupt:
            self.shutdown()

    def shutdown(self) -> None:
        """Encerra todos os subsistemas e processos filhos de forma limpa."""
        if self._shutting_down:
            return
        self._shutting_down = True
        self._stop_event.set()

        try:
            keyboard.unhook_all()
        except Exception:
            pass
        self._registered_hotkey = None

        self._tray.stop()
        self._fps_reader.stop()
        self._collector.close()

        if self._poll_thread is not None and self._poll_thread.is_alive():
            self._poll_thread.join(timeout=1.5)

        self._overlay.destroy()
        try:
            self._root.quit()
            self._root.destroy()
        except Exception:
            pass


def main() -> None:
    lock = SingleInstanceLock()
    if not lock.acquire():
        try:
            ctypes.windll.user32.MessageBoxW(
                None,
                "O N29 FPS Monitor já está em execução na bandeja do sistema.",
                "N29 FPS Monitor",
                0x40,
            )
        except Exception:
            pass
        sys.exit(0)

    show_on_start = "--show" in sys.argv
    app = N29Application()
    try:
        app.start(open_settings=show_on_start, show_overlay=show_on_start)
    finally:
        app.shutdown()
        lock.release()


if __name__ == "__main__":
    main()
