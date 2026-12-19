"""Gerenciamento de configuração portátil (config.json) para o N29 FPS Monitor."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


VALID_LAYOUT_MODES = ("list", "compact_bar")
VALID_POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right")


def get_app_dir() -> Path:
    """Retorna a pasta base portátil do aplicativo (onde fica config.json e bin/)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_path(relative_path: str) -> Path:
    """Retorna caminho de recurso empacotado (PyInstaller _MEIPASS) ou da raiz do projeto."""
    base_dir = Path(getattr(sys, "_MEIPASS", get_app_dir()))
    candidate = base_dir / relative_path
    if candidate.exists():
        return candidate
    return get_app_dir() / relative_path


def get_config_path() -> Path:
    """Retorna o caminho completo do arquivo config.json portátil."""
    return get_app_dir() / "config.json"


def format_gb(value_gb: float | None, compact: bool = False) -> str:
    """Formata valores de memória RAM/VRAM em GB com 1 casa decimal."""
    if value_gb is None:
        return "--"
    suffix = "G" if compact else " GB"
    return f"{value_gb:.1f}{suffix}"


@dataclass
class AppConfig:
    """Configurações persistidas do N29 FPS Monitor."""

    # Métricas ativadas por padrão
    show_fps: bool = True
    show_cpu_usage: bool = True
    show_gpu_usage: bool = True
    show_ram_usage: bool = True
    show_vram_usage: bool = True
    show_cpu_temp: bool = True
    show_gpu_temp: bool = True

    # Métricas extras (desmarcadas por padrão)
    show_frametime: bool = False
    show_1pct_low: bool = False
    show_cpu_clock: bool = False
    show_gpu_clock: bool = False

    # Visual do overlay
    layout_mode: str = "list"
    overlay_scale: float = 1.0
    font_size: int = 14
    bg_opacity: float = 0.65
    text_color: str = "#FFFFFF"
    bg_color: str = "#111111"
    position: str = "top-left"
    margin_x: int = 16
    margin_y: int = 12

    # Controle geral
    hotkey: str = "ctrl+shift+o"
    update_interval_ms: int = 1000
    start_visible: bool = False

    def validate(self) -> None:
        """Normaliza e limita valores fora da faixa esperada."""
        if self.layout_mode not in VALID_LAYOUT_MODES:
            self.layout_mode = "list"
        if self.position not in VALID_POSITIONS:
            self.position = "top-left"

        self.overlay_scale = max(0.6, min(2.5, float(self.overlay_scale)))
        self.font_size = max(8, min(36, int(self.font_size)))
        self.bg_opacity = max(0.0, min(1.0, float(self.bg_opacity)))
        self.margin_x = max(0, min(500, int(self.margin_x)))
        self.margin_y = max(0, min(500, int(self.margin_y)))
        self.update_interval_ms = max(250, min(5000, int(self.update_interval_ms)))

        if not self.text_color or not isinstance(self.text_color, str) or not self.text_color.startswith("#"):
            self.text_color = "#FFFFFF"
        if not self.bg_color or not isinstance(self.bg_color, str) or not self.bg_color.startswith("#"):
            self.bg_color = "#111111"
        if not self.hotkey or not isinstance(self.hotkey, str):
            self.hotkey = "ctrl+shift+o"
        self.hotkey = self.hotkey.strip().lower()

    def to_dict(self) -> dict[str, Any]:
        """Converte configuração para dicionário serializável."""
        self.validate()
        return asdict(self)

    def save(self, path: Path | None = None) -> Path:
        """Salva config.json na pasta do aplicativo."""
        target = path or get_config_path()
        self.validate()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return target

    @classmethod
    def load(cls, path: Path | None = None) -> AppConfig:
        """Carrega config.json ou cria um arquivo padrão se não existir."""
        target = path or get_config_path()
        if not target.exists():
            cfg = cls()
            cfg.save(target)
            return cfg

        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("config.json inválido")
            defaults = asdict(cls())
            merged: dict[str, Any] = {}
            for key, default_val in defaults.items():
                val = raw.get(key, default_val)
                if isinstance(default_val, bool):
                    merged[key] = bool(val)
                elif isinstance(default_val, int):
                    merged[key] = int(val)
                elif isinstance(default_val, float):
                    merged[key] = float(val)
                else:
                    merged[key] = str(val) if val is not None else default_val
            cfg = cls(**merged)
            cfg.validate()
            return cfg
        except Exception:
            cfg = cls()
            cfg.save(target)
            return cfg
