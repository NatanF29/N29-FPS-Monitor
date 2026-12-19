"""Ícone e menu na bandeja do sistema (System Tray) do Windows."""

from __future__ import annotations

import os
import threading
from typing import Callable

import pystray
from PIL import Image, ImageDraw

try:
    from .config import get_app_dir, get_resource_path
except ImportError:
    from config import get_app_dir, get_resource_path


def _load_tray_image() -> Image.Image:
    """Carrega assets/icon.ico ou gera um ícone de fallback em memória."""
    icon_path = get_resource_path("assets/icon.ico")
    if icon_path.is_file():
        try:
            with Image.open(icon_path) as img:
                return img.convert("RGBA")
        except Exception:
            pass

    img = Image.new("RGBA", (64, 64), (18, 22, 28, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=12, outline=(0, 230, 130, 255), width=4)
    draw.rectangle([16, 26, 24, 46], fill=(0, 230, 130, 255))
    draw.rectangle([28, 18, 36, 46], fill=(0, 200, 255, 255))
    draw.rectangle([40, 22, 48, 46], fill=(0, 230, 130, 255))
    return img


class TrayManager:
    """Gerencia o ícone na bandeja do Windows em thread daemon."""

    def __init__(
        self,
        dispatch_ui: Callable[[Callable[[], None]], None],
        on_toggle_overlay: Callable[[], None],
        on_toggle_layout: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._dispatch_ui = dispatch_ui
        self._on_toggle_overlay = on_toggle_overlay
        self._on_toggle_layout = on_toggle_layout
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit

        self._icon: pystray.Icon | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Inicia o ícone na bandeja do sistema."""
        if self._icon is not None:
            return

        menu = pystray.Menu(
            pystray.MenuItem(
                "Mostrar / Ocultar Overlay",
                lambda icon, item: self._dispatch_ui(self._on_toggle_overlay),
            ),
            pystray.MenuItem(
                "Alternar Layout (Lista / Barra Compacta)",
                lambda icon, item: self._dispatch_ui(self._on_toggle_layout),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Abrir N29 FPS Monitor",
                lambda icon, item: self._dispatch_ui(self._on_open_settings),
                default=True,
            ),
            pystray.MenuItem(
                "Abrir pasta do app",
                lambda icon, item: self._open_app_folder(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Sair",
                lambda icon, item: self._dispatch_ui(self._on_quit),
            ),
        )

        self._icon = pystray.Icon(
            name="N29FPSMonitor",
            icon=_load_tray_image(),
            title="N29 FPS Monitor",
            menu=menu,
        )
        self._thread = threading.Thread(
            target=self._icon.run,
            name="TrayThread",
            daemon=True,
        )
        self._thread.start()

    @staticmethod
    def _open_app_folder() -> None:
        try:
            os.startfile(str(get_app_dir()))
        except Exception:
            pass

    def stop(self) -> None:
        """Remove o ícone da bandeja e encerra a thread."""
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._thread = None
