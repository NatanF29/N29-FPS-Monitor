"""Interface gráfica principal de configurações do N29 FPS Monitor."""

from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser
from typing import Callable

import customtkinter as ctk

try:
    from .config import AppConfig, get_resource_path
except ImportError:
    from config import AppConfig, get_resource_path


LAYOUT_LABELS = {
    "list": "Lista (Topo Esquerdo)",
    "compact_bar": "Barra Compacta (Topo Central)",
}
LABEL_TO_LAYOUT = {v: k for k, v in LAYOUT_LABELS.items()}

POSITION_LABELS = {
    "top-left": "Topo Esquerdo",
    "top-right": "Topo Direito",
    "bottom-left": "Inferior Esquerdo",
    "bottom-right": "Inferior Direito",
}
LABEL_TO_POSITION = {v: k for k, v in POSITION_LABELS.items()}

QUICK_COLORS = ("#FFFFFF", "#00FF88", "#00D4FF", "#FFD166", "#FF5C8A")


class SettingsWindow:
    """Janela principal simples e intuitiva com aplicação ao vivo no overlay."""

    def __init__(
        self,
        root: ctk.CTk,
        config: AppConfig,
        presentmon_available: bool,
        on_config_changed: Callable[[AppConfig], None],
        on_toggle_overlay: Callable[[], bool],
        on_hotkey_changed: Callable[[str], tuple[bool, str]],
        on_save_config: Callable[[AppConfig], None],
    ) -> None:
        self._root = root
        self._config = config
        self._presentmon_available = presentmon_available
        self._on_config_changed = on_config_changed
        self._on_toggle_overlay = on_toggle_overlay
        self._on_hotkey_changed = on_hotkey_changed
        self._on_save_config = on_save_config

        self._capturing_hotkey = False
        self._overlay_visible = config.start_visible
        self._metric_vars: dict[str, tk.BooleanVar] = {}

        self._configure_window()
        self._build_ui()
        self.refresh_from_config()

    def _configure_window(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")

        self._root.title("N29 FPS Monitor")
        self._root.geometry("560x680")
        self._root.minsize(500, 560)
        self._root.protocol("WM_DELETE_WINDOW", self.hide)

        icon_path = get_resource_path("assets/icon.ico")
        if icon_path.is_file():
            try:
                self._root.iconbitmap(str(icon_path))
            except Exception:
                pass

    def _build_ui(self) -> None:
        self._root.grid_columnconfigure(0, weight=1)
        self._root.grid_rowconfigure(1, weight=1)

        # Cabeçalho
        header = ctk.CTkFrame(self._root, corner_radius=0, fg_color=("gray90", "#161A20"))
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="N29 FPS Monitor",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, padx=18, pady=(12, 2), sticky="w")

        pm_status = "PresentMon: Ativo (bin/PresentMon.exe)" if self._presentmon_available else "PresentMon: Opcional (coloque em bin/)"
        ctk.CTkLabel(
            header,
            text=f"Overlay universal portátil  •  {pm_status}",
            font=ctk.CTkFont(size=12),
            text_color="#9AA4B2",
        ).grid(row=1, column=0, padx=18, pady=(0, 12), sticky="w")

        # Corpo rolável
        self._scroll = ctk.CTkScrollableFrame(self._root, fg_color="transparent")
        self._scroll.grid(row=1, column=0, sticky="nsew", padx=12, pady=(8, 4))
        self._scroll.grid_columnconfigure(0, weight=1)

        row_idx = 0
        row_idx = self._build_layout_section(row_idx)
        row_idx = self._build_metrics_section(
            row_idx,
            title="Métricas Básicas",
            items=[
                ("show_fps", "FPS"),
                ("show_cpu_usage", "Uso CPU (%)"),
                ("show_gpu_usage", "Uso GPU (%)"),
                ("show_ram_usage", "Uso RAM (GB)"),
                ("show_vram_usage", "Uso VRAM (GB)"),
                ("show_cpu_temp", "Temp CPU (°C)"),
                ("show_gpu_temp", "Temp GPU (°C)"),
            ],
        )
        row_idx = self._build_metrics_section(
            row_idx,
            title="Métricas Extras",
            items=[
                ("show_frametime", "Frame Time (ms)"),
                ("show_1pct_low", "1% Low (FPS)"),
                ("show_cpu_clock", "Clock CPU (GHz/MHz)"),
                ("show_gpu_clock", "Clock GPU (MHz)"),
            ],
        )
        row_idx = self._build_appearance_section(row_idx)
        self._build_hotkey_section(row_idx)

        # Rodapé fixo
        footer = ctk.CTkFrame(self._root, corner_radius=0, fg_color=("gray90", "#161A20"))
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)

        self._status_label = ctk.CTkLabel(
            footer,
            text="Alterações aplicadas ao vivo • Fechar minimiza para a bandeja",
            font=ctk.CTkFont(size=11),
            text_color="#9AA4B2",
        )
        self._status_label.grid(row=0, column=0, padx=16, pady=(10, 4), sticky="w")

        btn_row = ctk.CTkFrame(footer, fg_color="transparent")
        btn_row.grid(row=1, column=0, padx=16, pady=(0, 12), sticky="ew")
        btn_row.grid_columnconfigure(0, weight=1)
        btn_row.grid_columnconfigure(1, weight=1)

        self._toggle_btn = ctk.CTkButton(
            btn_row,
            text="Mostrar Overlay",
            height=36,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=self._handle_toggle_overlay,
        )
        self._toggle_btn.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self._save_btn = ctk.CTkButton(
            btn_row,
            text="Salvar",
            height=36,
            fg_color="#10B981",
            hover_color="#059669",
            command=self._handle_save,
        )
        self._save_btn.grid(row=0, column=1, padx=(6, 0), sticky="ew")

    def _create_card(self, row: int, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(self._scroll, corner_radius=10)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=14, pady=(10, 6), sticky="w")
        return card

    def _build_layout_section(self, row: int) -> int:
        card = self._create_card(row, "Layout do Overlay")
        self._layout_seg = ctk.CTkSegmentedButton(
            card,
            values=list(LAYOUT_LABELS.values()),
            command=self._on_layout_selected,
        )
        self._layout_seg.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="ew")
        return row + 1

    def _build_metrics_section(self, row: int, title: str, items: list[tuple[str, str]]) -> int:
        card = self._create_card(row, title)
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="ew")
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        for idx, (attr, label) in enumerate(items):
            var = tk.BooleanVar(value=bool(getattr(self._config, attr)))
            self._metric_vars[attr] = var
            cb = ctk.CTkCheckBox(
                grid,
                text=label,
                variable=var,
                command=lambda a=attr, v=var: self._on_metric_toggled(a, v),
            )
            cb.grid(row=idx // 2, column=idx % 2, padx=4, pady=4, sticky="w")

        return row + 1

    def _build_appearance_section(self, row: int) -> int:
        card = self._create_card(row, "Aparência")
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="ew")
        body.grid_columnconfigure(1, weight=1)

        # Tamanho (escala)
        ctk.CTkLabel(body, text="Tamanho do overlay").grid(row=0, column=0, pady=4, sticky="w")
        self._scale_value_lbl = ctk.CTkLabel(body, text="1.0x", width=80, anchor="e")
        self._scale_value_lbl.grid(row=0, column=2, pady=4, sticky="e")
        self._scale_slider = ctk.CTkSlider(
            body,
            from_=0.7,
            to=2.0,
            number_of_steps=26,
            command=self._on_scale_changed,
        )
        self._scale_slider.grid(row=0, column=1, padx=10, pady=4, sticky="ew")

        # Transparência do fundo
        ctk.CTkLabel(body, text="Transparência do fundo").grid(row=1, column=0, pady=4, sticky="w")
        self._opacity_value_lbl = ctk.CTkLabel(body, text="65%", width=80, anchor="e")
        self._opacity_value_lbl.grid(row=1, column=2, pady=4, sticky="e")
        self._opacity_slider = ctk.CTkSlider(
            body,
            from_=0.0,
            to=1.0,
            number_of_steps=20,
            command=self._on_opacity_changed,
        )
        self._opacity_slider.grid(row=1, column=1, padx=10, pady=4, sticky="ew")

        # Margem Y
        ctk.CTkLabel(body, text="Margem vertical (Y)").grid(row=2, column=0, pady=4, sticky="w")
        self._margin_y_lbl = ctk.CTkLabel(body, text="12 px", width=80, anchor="e")
        self._margin_y_lbl.grid(row=2, column=2, pady=4, sticky="e")
        self._margin_y_slider = ctk.CTkSlider(
            body,
            from_=0,
            to=80,
            number_of_steps=40,
            command=self._on_margin_y_changed,
        )
        self._margin_y_slider.grid(row=2, column=1, padx=10, pady=4, sticky="ew")

        # Cor do texto
        ctk.CTkLabel(body, text="Cor do texto").grid(row=3, column=0, pady=(8, 4), sticky="w")
        color_row = ctk.CTkFrame(body, fg_color="transparent")
        color_row.grid(row=3, column=1, columnspan=2, padx=(10, 0), pady=(8, 4), sticky="ew")

        self._color_preview = ctk.CTkFrame(color_row, width=26, height=26, corner_radius=6, border_width=1, border_color="#4B5563")
        self._color_preview.pack(side="left", padx=(0, 8))

        for hex_col in QUICK_COLORS:
            ctk.CTkButton(
                color_row,
                text="",
                width=24,
                height=24,
                corner_radius=6,
                fg_color=hex_col,
                hover_color=hex_col,
                border_width=1,
                border_color="#4B5563",
                command=lambda c=hex_col: self._set_text_color(c),
            ).pack(side="left", padx=2)

        ctk.CTkButton(
            color_row,
            text="Escolher cor...",
            width=105,
            height=26,
            command=self._open_color_picker,
        ).pack(side="right")

        # Posição (modo Lista)
        ctk.CTkLabel(body, text="Posição (Modo Lista)").grid(row=4, column=0, pady=(8, 2), sticky="w")
        self._pos_menu = ctk.CTkOptionMenu(
            body,
            values=list(POSITION_LABELS.values()),
            command=self._on_position_selected,
        )
        self._pos_menu.grid(row=4, column=1, columnspan=2, padx=(10, 0), pady=(8, 2), sticky="ew")

        return row + 1

    def _build_hotkey_section(self, row: int) -> int:
        card = self._create_card(row, "Atalho Global (Mostrar / Ocultar Overlay)")
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="ew")
        body.grid_columnconfigure(0, weight=1)

        self._hotkey_entry = ctk.CTkEntry(body, placeholder_text="ex: ctrl+shift+o")
        self._hotkey_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        self._capture_btn = ctk.CTkButton(
            body,
            text="Gravar",
            width=82,
            command=self._start_hotkey_capture,
        )
        self._capture_btn.grid(row=0, column=1, padx=(0, 6))

        ctk.CTkButton(
            body,
            text="Aplicar",
            width=82,
            command=self._apply_hotkey_from_entry,
        ).grid(row=0, column=2)

        self._hotkey_status_lbl = ctk.CTkLabel(
            body,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="#9AA4B2",
        )
        self._hotkey_status_lbl.grid(row=1, column=0, columnspan=3, pady=(6, 0), sticky="w")

        return row + 1

    def refresh_from_config(self) -> None:
        """Sincroniza os controles visuais com o objeto AppConfig atual."""
        self._layout_seg.set(LAYOUT_LABELS.get(self._config.layout_mode, LAYOUT_LABELS["list"]))

        for attr, var in self._metric_vars.items():
            var.set(bool(getattr(self._config, attr)))

        self._scale_slider.set(self._config.overlay_scale)
        self._scale_value_lbl.configure(text=f"{self._config.overlay_scale:.1f}x")

        self._opacity_slider.set(self._config.bg_opacity)
        pct = int(round(self._config.bg_opacity * 100))
        self._opacity_value_lbl.configure(text="0% (Só texto)" if pct <= 2 else f"{pct}%")

        self._margin_y_slider.set(self._config.margin_y)
        self._margin_y_lbl.configure(text=f"{self._config.margin_y} px")

        self._color_preview.configure(fg_color=self._config.text_color)
        self._pos_menu.set(POSITION_LABELS.get(self._config.position, POSITION_LABELS["top-left"]))

        self._hotkey_entry.delete(0, tk.END)
        self._hotkey_entry.insert(0, self._config.hotkey)
        self._hotkey_status_lbl.configure(
            text=f"Atalho ativo: {self._config.hotkey.upper()}",
            text_color="#9AA4B2",
        )

    def set_overlay_visible(self, visible: bool) -> None:
        """Atualiza o texto do botão Mostrar/Ocultar Overlay."""
        self._overlay_visible = visible
        if visible:
            self._toggle_btn.configure(text="Ocultar Overlay", fg_color="#D97706", hover_color="#B45309")
        else:
            self._toggle_btn.configure(text="Mostrar Overlay", fg_color="#2563EB", hover_color="#1D4ED8")

    def show(self) -> None:
        """Exibe e traz a janela de configurações para frente."""
        self.refresh_from_config()
        self._root.deiconify()
        self._root.lift()
        self._root.focus_force()

    def hide(self) -> None:
        """Oculta a janela para a bandeja do sistema sem encerrar o app."""
        self._stop_hotkey_capture()
        self._root.withdraw()

    def _emit_config_changed(self) -> None:
        self._config.validate()
        self._on_config_changed(self._config)

    def _on_layout_selected(self, label: str) -> None:
        self._config.layout_mode = LABEL_TO_LAYOUT.get(label, "list")
        self._emit_config_changed()

    def _on_metric_toggled(self, attr: str, var: tk.BooleanVar) -> None:
        setattr(self._config, attr, bool(var.get()))
        self._emit_config_changed()

    def _on_scale_changed(self, value: float) -> None:
        self._config.overlay_scale = round(float(value), 2)
        self._scale_value_lbl.configure(text=f"{self._config.overlay_scale:.1f}x")
        self._emit_config_changed()

    def _on_opacity_changed(self, value: float) -> None:
        self._config.bg_opacity = round(float(value), 2)
        pct = int(round(self._config.bg_opacity * 100))
        self._opacity_value_lbl.configure(text="0% (Só texto)" if pct <= 2 else f"{pct}%")
        self._emit_config_changed()

    def _on_margin_y_changed(self, value: float) -> None:
        self._config.margin_y = int(round(float(value)))
        self._margin_y_lbl.configure(text=f"{self._config.margin_y} px")
        self._emit_config_changed()

    def _set_text_color(self, hex_color: str) -> None:
        self._config.text_color = hex_color.upper()
        self._color_preview.configure(fg_color=self._config.text_color)
        self._emit_config_changed()

    def _open_color_picker(self) -> None:
        _, chosen = colorchooser.askcolor(color=self._config.text_color, title="Cor do texto do Overlay")
        if chosen:
            self._set_text_color(chosen)

    def _on_position_selected(self, label: str) -> None:
        self._config.position = LABEL_TO_POSITION.get(label, "top-left")
        self._emit_config_changed()

    def _start_hotkey_capture(self) -> None:
        if self._capturing_hotkey:
            self._stop_hotkey_capture()
            return
        self._capturing_hotkey = True
        self._capture_btn.configure(text="Cancelar")
        self._hotkey_status_lbl.configure(
            text="Pressione a combinação desejada (ex: Ctrl+Shift+O)...",
            text_color="#FBBF24",
        )
        self._root.bind("<KeyPress>", self._on_capture_keypress)

    def _stop_hotkey_capture(self) -> None:
        if not self._capturing_hotkey:
            return
        self._capturing_hotkey = False
        self._capture_btn.configure(text="Gravar")
        try:
            self._root.unbind("<KeyPress>")
        except Exception:
            pass

    def _on_capture_keypress(self, event: tk.Event) -> str:
        if not self._capturing_hotkey:
            return ""
        keysym = event.keysym
        # Ignora pressionamento isolado de modificadores
        if keysym in {
            "Control_L", "Control_R", "Shift_L", "Shift_R",
            "Alt_L", "Alt_R", "Super_L", "Super_R", "Win_L", "Win_R",
        }:
            return "break"

        parts: list[str] = []
        state = int(event.state) if isinstance(event.state, int) else 0
        if state & 0x0004:
            parts.append("ctrl")
        if state & 0x0001:
            parts.append("shift")
        if state & 0x0008 or state & 0x20000:
            parts.append("alt")

        key_name = keysym.lower()
        if len(key_name) == 1 or key_name.startswith("f") and key_name[1:].isdigit():
            parts.append(key_name)
        else:
            key_aliases = {
                "space": "space",
                "return": "enter",
                "escape": "esc",
                "tab": "tab",
                "insert": "insert",
                "delete": "delete",
                "home": "home",
                "end": "end",
            }
            parts.append(key_aliases.get(key_name, key_name))

        combo = "+".join(parts)
        self._stop_hotkey_capture()
        self._hotkey_entry.delete(0, tk.END)
        self._hotkey_entry.insert(0, combo)
        self._apply_hotkey_from_entry()
        return "break"

    def _apply_hotkey_from_entry(self) -> None:
        raw = self._hotkey_entry.get().strip().lower()
        if not raw:
            self._hotkey_status_lbl.configure(text="Atalho inválido.", text_color="#F87171")
            return
        ok, msg = self._on_hotkey_changed(raw)
        if ok:
            self._config.hotkey = raw
            self._hotkey_status_lbl.configure(text=msg, text_color="#34D399")
        else:
            self._hotkey_status_lbl.configure(text=msg, text_color="#F87171")

    def _handle_toggle_overlay(self) -> None:
        visible = self._on_toggle_overlay()
        self.set_overlay_visible(visible)

    def _handle_save(self) -> None:
        self._on_save_config(self._config)
        self._status_label.configure(text="Configuração salva em config.json!", text_color="#34D399")
        self._root.after(
            2500,
            lambda: self._status_label.configure(
                text="Alterações aplicadas ao vivo • Fechar minimiza para a bandeja",
                text_color="#9AA4B2",
            ),
        )
