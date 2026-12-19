"""Janela overlay click-through e sempre no topo para exibição das métricas."""

from __future__ import annotations

import ctypes
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

try:
    from .config import AppConfig, format_gb
    from .fps_reader import FpsSnapshot
    from .metrics import HardwareSnapshot
except ImportError:
    from config import AppConfig, format_gb
    from fps_reader import FpsSnapshot
    from metrics import HardwareSnapshot


# Constantes Win32 para janela sem bordas, click-through, topmost e oculta do Alt+Tab
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_APPWINDOW = 0x00040000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
GA_ROOT = 2

# Cor sentinela para fundo 100% transparente (quando bg_opacity == 0)
TRANSPARENT_KEY_DARK = "#010101"
TRANSPARENT_KEY_LIGHT = "#FEFEFE"


def _hex_brightness(hex_color: str) -> float:
    """Calcula luminosidade aproximada (0..255) de uma cor hexadecimal."""
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return 255.0
    try:
        r = int(cleaned[0:2], 16)
        g = int(cleaned[2:4], 16)
        b = int(cleaned[4:6], 16)
        return 0.299 * r + 0.587 * g + 0.114 * b
    except ValueError:
        return 255.0


def _format_clock_mhz(clock_mhz: float | None, compact: bool = False) -> str:
    """Formata clock de CPU (GHz se >= 1000 MHz) ou GPU (MHz)."""
    if clock_mhz is None:
        return "--"
    if clock_mhz >= 1000.0:
        ghz = clock_mhz / 1000.0
        return f"{ghz:.1f}G" if compact else f"{ghz:.2f} GHz"
    return f"{clock_mhz:.0f}M" if compact else f"{clock_mhz:.0f} MHz"


def _format_gpu_clock(clock_mhz: float | None, compact: bool = False) -> str:
    if clock_mhz is None:
        return "--"
    return f"{clock_mhz:.0f}M" if compact else f"{clock_mhz:.0f} MHz"


class OverlayWindow:
    """Overlay minimalista em tkinter com dois layouts (list e compact_bar)."""

    def __init__(
        self,
        config: AppConfig,
        master: tk.Misc | None = None,
        on_visibility_changed: Callable[[bool], None] | None = None,
    ) -> None:
        self._config = config
        self._on_visibility_changed = on_visibility_changed
        self._owns_root = master is None

        if master is None:
            self._window: tk.Tk | tk.Toplevel = tk.Tk()
        else:
            self._window = tk.Toplevel(master)

        self._window.title("N29 FPS Monitor Overlay")
        self._window.overrideredirect(True)
        self._window.attributes("-topmost", True)
        self._window.resizable(False, False)

        self._canvas = tk.Canvas(
            self._window,
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        self._canvas.pack(fill="both", expand=True)

        self._visible = False
        self._destroyed = False
        self._last_hw = HardwareSnapshot()
        self._last_fps = FpsSnapshot()
        self._topmost_job: str | None = None
        self._font = tkfont.Font(family="Consolas", size=14, weight="bold")
        self._compact_font = tkfont.Font(family="Segoe UI", size=12, weight="bold")

        # Garante HWND criado antes de aplicar estilos Win32
        self._window.update_idletasks()
        self._apply_win32_styles()
        self.apply_config(self._config)

        if self._config.start_visible:
            self.show()
        else:
            self._window.withdraw()

        self._schedule_topmost_reinforcement()

    @property
    def window(self) -> tk.Tk | tk.Toplevel:
        return self._window

    @property
    def is_visible(self) -> bool:
        return self._visible

    def _get_hwnd(self) -> int:
        raw_id = self._window.winfo_id()
        try:
            root_hwnd = ctypes.windll.user32.GetAncestor(raw_id, GA_ROOT)
            return int(root_hwnd) if root_hwnd else int(raw_id)
        except Exception:
            return int(raw_id)

    def _apply_win32_styles(self) -> None:
        """Aplica WS_EX_TOPMOST | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW."""
        if self._destroyed:
            return
        try:
            user32 = ctypes.windll.user32
            hwnd = self._get_hwnd()
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            new_style = (
                (style & ~WS_EX_APPWINDOW)
                | WS_EX_TOPMOST
                | WS_EX_LAYERED
                | WS_EX_TRANSPARENT
                | WS_EX_TOOLWINDOW
                | WS_EX_NOACTIVATE
            )
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
            user32.SetWindowPos(
                hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
            )
        except Exception:
            pass

    def _reinforce_topmost(self) -> None:
        if self._destroyed:
            return
        if self._visible:
            try:
                self._window.attributes("-topmost", True)
                hwnd = self._get_hwnd()
                ctypes.windll.user32.SetWindowPos(
                    hwnd,
                    HWND_TOPMOST,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )
            except Exception:
                pass
        self._schedule_topmost_reinforcement()

    def _schedule_topmost_reinforcement(self) -> None:
        if self._destroyed:
            return
        try:
            self._topmost_job = self._window.after(1500, self._reinforce_topmost)
        except Exception:
            self._topmost_job = None

    def show(self) -> None:
        """Exibe o overlay instantaneamente."""
        if self._destroyed:
            return
        self._visible = True
        self._window.deiconify()
        self._apply_win32_styles()
        self.render()
        if self._on_visibility_changed is not None:
            self._on_visibility_changed(True)

    def hide(self) -> None:
        """Oculta o overlay instantaneamente."""
        if self._destroyed:
            return
        self._visible = False
        self._window.withdraw()
        if self._on_visibility_changed is not None:
            self._on_visibility_changed(False)

    def toggle(self) -> bool:
        """Alterna visibilidade do overlay e retorna o novo estado."""
        if self._visible:
            self.hide()
        else:
            self.show()
        return self._visible

    def apply_config(self, config: AppConfig) -> None:
        """Aplica configurações visuais ao vivo sem reiniciar."""
        self._config = config
        if self._destroyed:
            return

        effective_size = max(8, int(round(config.font_size * config.overlay_scale)))
        self._font.configure(size=effective_size)
        self._compact_font.configure(size=max(8, effective_size - 1))

        # Transparência de 0% (fundo totalmente invisível só com texto) até 100%
        if config.bg_opacity <= 0.02:
            key_bg = (
                TRANSPARENT_KEY_DARK
                if _hex_brightness(config.text_color) >= 80
                else TRANSPARENT_KEY_LIGHT
            )
            self._bg_draw_color = key_bg
            self._window.configure(bg=key_bg)
            self._canvas.configure(bg=key_bg)
            try:
                self._window.attributes("-alpha", 1.0)
                self._window.attributes("-transparentcolor", key_bg)
            except tk.TclError:
                pass
        else:
            self._bg_draw_color = config.bg_color
            self._window.configure(bg=config.bg_color)
            self._canvas.configure(bg=config.bg_color)
            try:
                self._window.attributes("-transparentcolor", "")
                self._window.attributes("-alpha", max(0.05, min(1.0, config.bg_opacity)))
            except tk.TclError:
                pass

        self.render()
        if self._visible:
            self._apply_win32_styles()

    def update_metrics(self, hw: HardwareSnapshot, fps: FpsSnapshot) -> None:
        """Atualiza leituras atuais e redesenha o overlay."""
        self._last_hw = hw
        self._last_fps = fps
        if not self._destroyed and self._visible:
            self.render()

    def render(self) -> None:
        """Redesenha o conteúdo conforme layout_mode e reposiciona automaticamente."""
        if self._destroyed:
            return
        self._canvas.delete("all")

        if self._config.layout_mode == "compact_bar":
            width, height = self._render_compact_bar()
        else:
            width, height = self._render_list()

        self._reposition(width, height)

    def _build_list_rows(self) -> list[tuple[str, str]]:
        """Monta pares (rótulo, valor) alinhados para o modo lista."""
        cfg = self._config
        hw = self._last_hw
        fps = self._last_fps
        rows: list[tuple[str, str]] = []

        if cfg.show_fps:
            fps_str = f"{fps.fps:.0f}" if fps.fps is not None else "--"
            rows.append(("FPS", fps_str))

        if cfg.show_frametime:
            ft_str = f"{fps.frametime_ms:.1f} ms" if fps.frametime_ms is not None else "--"
            rows.append(("FT", ft_str))

        if cfg.show_1pct_low:
            low_str = f"{fps.one_percent_low:.0f}" if fps.one_percent_low is not None else "--"
            rows.append(("1% LOW", low_str))

        cpu_parts: list[str] = []
        if cfg.show_cpu_usage:
            cpu_parts.append(f"{hw.cpu_usage_pct:.0f}%" if hw.cpu_usage_pct is not None else "--")
        if cfg.show_cpu_temp:
            cpu_parts.append(f"{hw.cpu_temp_c:.0f}°C" if hw.cpu_temp_c is not None else "--")
        if cfg.show_cpu_clock:
            cpu_parts.append(_format_clock_mhz(hw.cpu_clock_mhz, compact=False))
        if cpu_parts:
            rows.append(("CPU", "  ".join(cpu_parts)))

        gpu_parts: list[str] = []
        if cfg.show_gpu_usage:
            gpu_parts.append(f"{hw.gpu_usage_pct:.0f}%" if hw.gpu_usage_pct is not None else "--")
        if cfg.show_gpu_temp:
            gpu_parts.append(f"{hw.gpu_temp_c:.0f}°C" if hw.gpu_temp_c is not None else "--")
        if cfg.show_gpu_clock:
            gpu_parts.append(_format_gpu_clock(hw.gpu_clock_mhz, compact=False))
        if gpu_parts:
            rows.append(("GPU", "  ".join(gpu_parts)))

        if cfg.show_vram_usage:
            rows.append(("VRAM", format_gb(hw.vram_used_gb, compact=False)))

        if cfg.show_ram_usage:
            rows.append(("RAM", format_gb(hw.ram_used_gb, compact=False)))

        if not rows:
            rows.append(("N29", "Sem métricas"))

        return rows

    def _render_list(self) -> tuple[int, int]:
        rows = self._build_list_rows()
        scale = self._config.overlay_scale
        pad_x = max(8, int(round(10 * scale)))
        pad_y = max(6, int(round(8 * scale)))
        line_h = self._font.metrics("linespace") + max(2, int(round(3 * scale)))

        lines = [f"{label:<6} {val}" for label, val in rows]
        max_text_w = max(self._font.measure(line) for line in lines)
        win_w = max_text_w + pad_x * 2
        win_h = len(lines) * line_h + pad_y * 2

        self._canvas.config(width=win_w, height=win_h)
        color = self._config.text_color
        for idx, line in enumerate(lines):
            y = pad_y + idx * line_h
            self._canvas.create_text(
                pad_x,
                y,
                text=line,
                font=self._font,
                fill=color,
                anchor="nw",
            )

        return win_w, win_h

    def _build_compact_segments(self) -> list[tuple[str | None, str]]:
        """Monta segmentos (tipo_icone, texto) para a barra compacta centralizada."""
        cfg = self._config
        hw = self._last_hw
        fps = self._last_fps
        segments: list[tuple[str | None, str]] = []

        fps_items: list[str] = []
        if cfg.show_fps:
            fps_items.append(f"{fps.fps:.0f} FPS" if fps.fps is not None else "-- FPS")
        if cfg.show_frametime:
            fps_items.append(f"{fps.frametime_ms:.1f}ms" if fps.frametime_ms is not None else "--ms")
        if cfg.show_1pct_low:
            fps_items.append(f"1% {fps.one_percent_low:.0f}" if fps.one_percent_low is not None else "1% --")
        if fps_items:
            segments.append((None, " ".join(fps_items)))

        cpu_items: list[str] = []
        if cfg.show_cpu_usage:
            cpu_items.append(f"{hw.cpu_usage_pct:.0f}%" if hw.cpu_usage_pct is not None else "--%")
        if cfg.show_cpu_temp:
            cpu_items.append(f"{hw.cpu_temp_c:.0f}°" if hw.cpu_temp_c is not None else "--°")
        if cfg.show_cpu_clock:
            cpu_items.append(_format_clock_mhz(hw.cpu_clock_mhz, compact=True))
        if cpu_items:
            segments.append(("cpu", " ".join(cpu_items)))

        gpu_items: list[str] = []
        if cfg.show_gpu_usage:
            gpu_items.append(f"{hw.gpu_usage_pct:.0f}%" if hw.gpu_usage_pct is not None else "--%")
        if cfg.show_gpu_temp:
            gpu_items.append(f"{hw.gpu_temp_c:.0f}°" if hw.gpu_temp_c is not None else "--°")
        if cfg.show_gpu_clock:
            gpu_items.append(_format_gpu_clock(hw.gpu_clock_mhz, compact=True))
        if gpu_items:
            segments.append(("gpu", " ".join(gpu_items)))

        if cfg.show_vram_usage:
            segments.append(("vram", format_gb(hw.vram_used_gb, compact=True)))

        if cfg.show_ram_usage:
            segments.append(("ram", format_gb(hw.ram_used_gb, compact=True)))

        if not segments:
            segments.append((None, "N29"))

        return segments

    def _draw_vector_icon(self, kind: str, x: int, y_center: int, size: int, color: str) -> None:
        """Desenha ícones vetoriais minimalistas no Canvas (100% livres de glifos quebrados)."""
        s = max(10, size)
        top = y_center - s // 2
        bot = top + s
        right = x + s
        lw = max(1, s // 8)

        if kind == "cpu":
            # Microchip: quadrado interno + pinos curtos
            inset = max(2, s // 5)
            self._canvas.create_rectangle(
                x + inset, top + inset, right - inset, bot - inset,
                outline=color, width=lw,
            )
            mid_y = (top + bot) // 2
            mid_x = (x + right) // 2
            for p in (mid_x - s // 5, mid_x + s // 5):
                self._canvas.create_line(p, top, p, top + inset, fill=color, width=lw)
                self._canvas.create_line(p, bot - inset, p, bot, fill=color, width=lw)
            for p in (mid_y - s // 5, mid_y + s // 5):
                self._canvas.create_line(x, p, x + inset, p, fill=color, width=lw)
                self._canvas.create_line(right - inset, p, right, p, fill=color, width=lw)
        elif kind == "gpu":
            # Placa de vídeo minimalista: retângulo com cooler circular
            pad_v = max(1, s // 7)
            self._canvas.create_rectangle(
                x, top + pad_v, right, bot - pad_v,
                outline=color, width=lw,
            )
            cx = x + s // 3 + 1
            cy = y_center
            r = max(2, s // 5)
            self._canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=lw)
            self._canvas.create_line(right - s // 4, top + pad_v + 2, right - s // 4, bot - pad_v - 2, fill=color, width=lw)
        elif kind == "vram":
            # Chip de memória empilhado
            pad_h = max(1, s // 8)
            self._canvas.create_rectangle(
                x + pad_h, top + 1, right - pad_h, bot - 1,
                outline=color, width=lw,
            )
            self._canvas.create_line(
                x + pad_h + 2, y_center, right - pad_h - 2, y_center,
                fill=color, width=lw,
            )
        elif kind == "ram":
            # Módulo de RAM horizontal com entalhes inferiores
            pad_v = max(2, s // 5)
            self._canvas.create_rectangle(
                x, top + pad_v, right, bot - pad_v,
                outline=color, width=lw,
            )
            notch_y = bot - pad_v
            for frac in (0.3, 0.55, 0.8):
                nx = int(x + s * frac)
                self._canvas.create_line(nx, notch_y, nx, notch_y + max(2, s // 6), fill=color, width=lw)

    def _render_compact_bar(self) -> tuple[int, int]:
        segments = self._build_compact_segments()
        scale = self._config.overlay_scale
        pad_x = max(8, int(round(12 * scale)))
        pad_y = max(4, int(round(5 * scale)))
        sep_gap = max(8, int(round(10 * scale)))
        icon_size = max(10, int(round(self._compact_font.metrics("ascent") * 0.95)))
        icon_gap = max(4, int(round(5 * scale)))
        line_h = self._compact_font.metrics("linespace")

        win_h = max(line_h, icon_size) + pad_y * 2
        y_center = win_h // 2

        total_w = pad_x
        positions: list[tuple[str | None, str, int]] = []
        for idx, (icon_kind, text) in enumerate(segments):
            if idx > 0:
                total_w += sep_gap * 2 + 1
            seg_x = total_w
            if icon_kind is not None:
                total_w += icon_size + icon_gap
            total_w += self._compact_font.measure(text)
            positions.append((icon_kind, text, seg_x))
        total_w += pad_x

        self._canvas.config(width=total_w, height=win_h)
        color = self._config.text_color

        for idx, (icon_kind, text, seg_x) in enumerate(positions):
            if idx > 0:
                div_x = seg_x - sep_gap
                self._canvas.create_line(
                    div_x,
                    pad_y + 1,
                    div_x,
                    win_h - pad_y - 1,
                    fill=color,
                    width=1,
                )

            text_x = seg_x
            if icon_kind is not None:
                self._draw_vector_icon(icon_kind, seg_x, y_center, icon_size, color)
                text_x += icon_size + icon_gap

            self._canvas.create_text(
                text_x,
                y_center,
                text=text,
                font=self._compact_font,
                fill=color,
                anchor="w",
            )

        return total_w, win_h

    def _reposition(self, width: int, height: int) -> None:
        screen_w = self._window.winfo_screenwidth()
        screen_h = self._window.winfo_screenheight()
        mx = self._config.margin_x
        my = self._config.margin_y

        if self._config.layout_mode == "compact_bar":
            x = max(0, (screen_w - width) // 2)
            y = my
        else:
            pos = self._config.position
            if pos == "top-right":
                x = max(0, screen_w - width - mx)
                y = my
            elif pos == "bottom-left":
                x = mx
                y = max(0, screen_h - height - my)
            elif pos == "bottom-right":
                x = max(0, screen_w - width - mx)
                y = max(0, screen_h - height - my)
            else:  # top-left
                x = mx
                y = my

        self._window.geometry(f"{width}x{height}+{x}+{y}")

    def destroy(self) -> None:
        """Cancela callbacks pendentes e destrói a janela do overlay."""
        if self._destroyed:
            return
        self._destroyed = True
        self._visible = False
        if self._topmost_job is not None:
            try:
                self._window.after_cancel(self._topmost_job)
            except Exception:
                pass
            self._topmost_job = None
        try:
            self._window.destroy()
        except Exception:
            pass
