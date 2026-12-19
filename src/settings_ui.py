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
    """Janela principal simples e intuitiva com aplicação ao vivo no overlay (sem flicker)."""

    def __init__(
        self,
        root: ctk.CTk,
        config: AppConfig,
        presentmon_available: bool,
        admin_active: bool,
        pawnio_active: bool,
        on_config_changed: Callable[[AppConfig], None],
        on_toggle_overlay: Callable[[], bool],
        on_hotkey_changed: Callable[[str], tuple[bool, str]],
        on_save_config: Callable[[AppConfig], None],
    ) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        self._app_root = root
        self._root = ctk.CTkToplevel(root)
        self._root.withdraw()
        self._config = config
        self._presentmon_available = presentmon_available
        self._admin_active = admin_active
        self._pawnio_active = pawnio_active
        self._on_config_changed = on_config_changed
        self._on_toggle_overlay = on_toggle_overlay
        self._on_hotkey_changed = on_hotkey_changed
        self._on_save_config = on_save_config

        self._capturing_hotkey = False
        self._overlay_visible = config.start_visible
        self._metric_vars: dict[str, tk.BooleanVar] = {}
        self._emit_job: str | None = None
        self._save_reset_job: str | None = None

        self._scale_text_var = tk.StringVar(value="1.0x")
        self._opacity_text_var = tk.StringVar(value="65%")
        self._margin_y_text_var = tk.StringVar(value="12 px")
        self._hotkey_status_var = tk.StringVar(value="")

        self._configure_window()
        self._build_ui()
        self.refresh_from_config()
        self._fit_window_to_content()

    def _configure_window(self) -> None:
        self._root.title("N29 FPS Monitor")
        self._root.protocol("WM_DELETE_WINDOW", self.hide)

        icon_path = get_resource_path("assets/icon.ico")
        if icon_path.is_file():
            def _apply_icon() -> None:
                try:
                    self._root.iconbitmap(str(icon_path))
                except Exception:
                    pass

            _apply_icon()
            self._root.after(250, _apply_icon)

    def _fit_window_to_content(self) -> None:
        """Ajusta exatamente a altura/largura mínima para que nada fique oculto."""
        self._root.update_idletasks()
        req_w = max(700, self._root.winfo_reqwidth())
        req_h = max(690, self._root.winfo_reqheight() + 8)
        self._root.geometry(f"{req_w}x{req_h}")
        self._root.minsize(req_w, req_h)

    def _build_ui(self) -> None:
        self._root.grid_columnconfigure(0, weight=1)
        self._root.grid_rowconfigure(1, weight=1)

        # Cabeçalho
        header = ctk.CTkFrame(self._root, corner_radius=0, fg_color="#161A20")
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="N29 FPS Monitor",
            font=ctk.CTkFont(size=19, weight="bold"),
        ).grid(row=0, column=0, padx=18, pady=(10, 1), sticky="w")

        pm_status = "FPS (PresentMon): Ativo" if (self._presentmon_available and self._admin_active) else (
            "FPS: Requer Admin" if self._presentmon_available else "FPS: Sem PresentMon"
        )
        cpu_status = "Temp CPU: Ativa" if (self._admin_active and self._pawnio_active) else "Temp CPU: Requer Admin/PawnIO"
        ctk.CTkLabel(
            header,
            text=f"Overlay portátil  •  {pm_status}  •  {cpu_status}",
            font=ctk.CTkFont(size=12),
            text_color="#9AA4B2",
        ).grid(row=1, column=0, padx=18, pady=(0, 10), sticky="w")

        # Container principal com cor explícita (evita repintura transparente do Windows)
        main_body = ctk.CTkFrame(self._root, corner_radius=0, fg_color="#1E222A")
        main_body.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        main_body.grid_columnconfigure(0, weight=1)
        main_body.grid_columnconfigure(1, weight=1)

        inner = ctk.CTkFrame(main_body, corner_radius=0, fg_color="#1E222A")
        inner.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=14, pady=10)
        inner.grid_columnconfigure(0, weight=1)
        inner.grid_columnconfigure(1, weight=1)

        self._build_layout_section(inner)
        self._build_basic_metrics_section(inner)

        right_col = ctk.CTkFrame(inner, corner_radius=0, fg_color="#1E222A")
        right_col.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 10))
        right_col.grid_columnconfigure(0, weight=1)
        self._build_extra_metrics_section(right_col)
        self._build_hotkey_section(right_col)

        self._build_appearance_section(inner)

        # Rodapé limpo apenas com os botões principais
        footer = ctk.CTkFrame(self._root, corner_radius=0, fg_color="#161A20")
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        footer.grid_columnconfigure(1, weight=1)

        self._toggle_btn = ctk.CTkButton(
            footer,
            text="Mostrar Overlay",
            height=36,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=self._handle_toggle_overlay,
        )
        self._toggle_btn.grid(row=0, column=0, padx=(16, 6), pady=12, sticky="ew")

        self._save_btn = ctk.CTkButton(
            footer,
            text="Salvar",
            height=36,
            fg_color="#10B981",
            hover_color="#059669",
            command=self._handle_save,
        )
        self._save_btn.grid(row=0, column=1, padx=(6, 16), pady=12, sticky="ew")

    @staticmethod
    def _create_card(parent: tk.Misc, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, corner_radius=10, fg_color="#262B35")
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=0, column=0, padx=12, pady=(8, 4), sticky="w")
        return card

    def _build_layout_section(self, parent: ctk.CTkFrame) -> None:
        card = self._create_card(parent, "Layout do Overlay")
        card.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self._layout_seg = ctk.CTkSegmentedButton(
            card,
            values=list(LAYOUT_LABELS.values()),
            command=self._on_layout_selected,
        )
        self._layout_seg.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="ew")

    def _build_basic_metrics_section(self, parent: ctk.CTkFrame) -> None:
        card = self._create_card(parent, "Métricas Básicas")
        card.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 10))
        grid = ctk.CTkFrame(card, fg_color="#262B35")
        grid.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="nsew")
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        items = [
            ("show_fps", "FPS"),
            ("show_cpu_usage", "Uso CPU (%)"),
            ("show_gpu_usage", "Uso GPU (%)"),
            ("show_ram_usage", "Uso RAM (GB)"),
            ("show_vram_usage", "Uso VRAM (GB)"),
            ("show_cpu_temp", "Temp CPU (°C)"),
            ("show_gpu_temp", "Temp GPU (°C)"),
        ]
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

    def _build_extra_metrics_section(self, parent: ctk.CTkFrame) -> None:
        card = self._create_card(parent, "Métricas Extras")
        card.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        grid = ctk.CTkFrame(card, fg_color="#262B35")
        grid.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        items = [
            ("show_frametime", "Frame Time (ms)"),
            ("show_1pct_low", "1% Low (FPS)"),
            ("show_cpu_clock", "Clock CPU"),
            ("show_gpu_clock", "Clock GPU"),
        ]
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

    def _build_hotkey_section(self, parent: ctk.CTkFrame) -> None:
        card = self._create_card(parent, "Atalho Global")
        card.grid(row=1, column=0, sticky="nsew")
        body = ctk.CTkFrame(card, fg_color="#262B35")
        body.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")
        body.grid_columnconfigure(0, weight=1)

        self._hotkey_entry = ctk.CTkEntry(body, placeholder_text="ctrl+shift+o", height=28)
        self._hotkey_entry.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self._capture_btn = ctk.CTkButton(
            body,
            text="Gravar",
            width=66,
            height=28,
            command=self._start_hotkey_capture,
        )
        self._capture_btn.grid(row=0, column=1, padx=(0, 4))

        ctk.CTkButton(
            body,
            text="Aplicar",
            width=66,
            height=28,
            command=self._apply_hotkey_from_entry,
        ).grid(row=0, column=2)

        self._hotkey_status_lbl = ctk.CTkLabel(
            body,
            textvariable=self._hotkey_status_var,
            font=ctk.CTkFont(size=11),
            text_color="#9AA4B2",
        )
        self._hotkey_status_lbl.grid(row=1, column=0, columnspan=3, pady=(4, 0), sticky="w")

    def _build_appearance_section(self, parent: ctk.CTkFrame) -> None:
        card = self._create_card(parent, "Aparência")
        card.grid(row=2, column=0, columnspan=2, sticky="ew")
        body = ctk.CTkFrame(card, fg_color="#262B35")
        body.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="ew")
        body.grid_columnconfigure(1, weight=1)

        # Tamanho (escala) — steps de 0.1x e debounce trailing para zero flicker
        ctk.CTkLabel(body, text="Tamanho do overlay").grid(row=0, column=0, pady=4, sticky="w")
        self._scale_slider = ctk.CTkSlider(
            body,
            from_=0.7,
            to=2.0,
            number_of_steps=13,
            command=self._on_scale_changed,
        )
        self._scale_slider.grid(row=0, column=1, padx=10, pady=4, sticky="ew")
        self._scale_slider.bind("<ButtonRelease-1>", lambda _e: self._flush_pending_emit())
        ctk.CTkLabel(body, textvariable=self._scale_text_var, width=90, anchor="e").grid(
            row=0, column=2, pady=4, sticky="e"
        )

        # Transparência do fundo
        ctk.CTkLabel(body, text="Transparência do fundo").grid(row=1, column=0, pady=4, sticky="w")
        self._opacity_slider = ctk.CTkSlider(
            body,
            from_=0.0,
            to=1.0,
            number_of_steps=20,
            command=self._on_opacity_changed,
        )
        self._opacity_slider.grid(row=1, column=1, padx=10, pady=4, sticky="ew")
        self._opacity_slider.bind("<ButtonRelease-1>", lambda _e: self._flush_pending_emit())
        ctk.CTkLabel(body, textvariable=self._opacity_text_var, width=90, anchor="e").grid(
            row=1, column=2, pady=4, sticky="e"
        )

        # Margem Y
        ctk.CTkLabel(body, text="Margem vertical (Y)").grid(row=2, column=0, pady=4, sticky="w")
        self._margin_y_slider = ctk.CTkSlider(
            body,
            from_=0,
            to=80,
            number_of_steps=40,
            command=self._on_margin_y_changed,
        )
        self._margin_y_slider.grid(row=2, column=1, padx=10, pady=4, sticky="ew")
        self._margin_y_slider.bind("<ButtonRelease-1>", lambda _e: self._flush_pending_emit())
        ctk.CTkLabel(body, textvariable=self._margin_y_text_var, width=90, anchor="e").grid(
            row=2, column=2, pady=4, sticky="e"
        )

        # Cor do texto
        ctk.CTkLabel(body, text="Cor do texto").grid(row=3, column=0, pady=(6, 4), sticky="w")
        color_row = ctk.CTkFrame(body, fg_color="#262B35")
        color_row.grid(row=3, column=1, columnspan=2, padx=(10, 0), pady=(6, 4), sticky="ew")

        self._color_preview = ctk.CTkFrame(
            color_row,
            width=24,
            height=24,
            corner_radius=6,
            border_width=1,
            border_color="#4B5563",
        )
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
            width=115,
            height=26,
            command=self._open_color_picker,
        ).pack(side="right")

        # Posição (Modo Lista)
        ctk.CTkLabel(body, text="Posição (Modo Lista)").grid(row=4, column=0, pady=(6, 2), sticky="w")
        self._pos_menu = ctk.CTkOptionMenu(
            body,
            values=list(POSITION_LABELS.values()),
            command=self._on_position_selected,
        )
        self._pos_menu.grid(row=4, column=1, columnspan=2, padx=(10, 0), pady=(6, 2), sticky="ew")

    def refresh_from_config(self) -> None:
        """Sincroniza os controles visuais com o objeto AppConfig atual."""
        self._layout_seg.set(LAYOUT_LABELS.get(self._config.layout_mode, LAYOUT_LABELS["list"]))

        for attr, var in self._metric_vars.items():
            var.set(bool(getattr(self._config, attr)))

        self._scale_slider.set(self._config.overlay_scale)
        self._scale_text_var.set(f"{self._config.overlay_scale:.1f}x")

        self._opacity_slider.set(self._config.bg_opacity)
        pct = int(round(self._config.bg_opacity * 100))
        self._opacity_text_var.set("0% (Só texto)" if pct <= 2 else f"{pct}%")

        self._margin_y_slider.set(self._config.margin_y)
        self._margin_y_text_var.set(f"{self._config.margin_y} px")

        self._color_preview.configure(fg_color=self._config.text_color)
        self._pos_menu.set(POSITION_LABELS.get(self._config.position, POSITION_LABELS["top-left"]))

        self._hotkey_entry.delete(0, tk.END)
        self._hotkey_entry.insert(0, self._config.hotkey)
        self._hotkey_status_lbl.configure(text_color="#9AA4B2")
        self._hotkey_status_var.set(f"Atalho ativo: {self._config.hotkey.upper()}")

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
        self._fit_window_to_content()
        self._root.deiconify()
        self._root.lift()
        self._root.focus_force()

    def hide(self) -> None:
        """Oculta a janela para a bandeja do sistema sem encerrar o app."""
        self._stop_hotkey_capture()
        self._root.withdraw()

    def _emit_config_changed(self, debounce_ms: int = 0) -> None:
        self._config.validate()
        if self._emit_job is not None:
            try:
                self._root.after_cancel(self._emit_job)
            except Exception:
                pass
            self._emit_job = None

        if debounce_ms <= 0:
            self._on_config_changed(self._config)
        else:
            # Debounce trailing: enquanto arrasta o slider, aplica sem flickar a janela
            self._emit_job = self._root.after(debounce_ms, self._flush_pending_emit)

    def _flush_pending_emit(self) -> None:
        if self._emit_job is not None:
            try:
                self._root.after_cancel(self._emit_job)
            except Exception:
                pass
            self._emit_job = None
        self._on_config_changed(self._config)

    def _on_layout_selected(self, label: str) -> None:
        new_mode = LABEL_TO_LAYOUT.get(label, "list")
        if new_mode == self._config.layout_mode:
            return
        self._config.layout_mode = new_mode
        self._emit_config_changed()

    def _on_metric_toggled(self, attr: str, var: tk.BooleanVar) -> None:
        setattr(self._config, attr, bool(var.get()))
        self._emit_config_changed()

    def _on_scale_changed(self, value: float) -> None:
        new_scale = round(float(value), 1)
        if new_scale == self._config.overlay_scale:
            return
        self._config.overlay_scale = new_scale
        self._scale_text_var.set(f"{new_scale:.1f}x")
        self._emit_config_changed(debounce_ms=220)

    def _on_opacity_changed(self, value: float) -> None:
        new_opacity = round(float(value), 2)
        if new_opacity == self._config.bg_opacity:
            return
        self._config.bg_opacity = new_opacity
        pct = int(round(new_opacity * 100))
        self._opacity_text_var.set("0% (Só texto)" if pct <= 2 else f"{pct}%")
        self._emit_config_changed(debounce_ms=60)

    def _on_margin_y_changed(self, value: float) -> None:
        new_margin = int(round(float(value)))
        if new_margin == self._config.margin_y:
            return
        self._config.margin_y = new_margin
        self._margin_y_text_var.set(f"{new_margin} px")
        self._emit_config_changed(debounce_ms=60)

    def _set_text_color(self, hex_color: str) -> None:
        normalized = hex_color.upper()
        if normalized == self._config.text_color:
            return
        self._config.text_color = normalized
        self._color_preview.configure(fg_color=normalized)
        self._emit_config_changed()

    def _open_color_picker(self) -> None:
        _, chosen = colorchooser.askcolor(color=self._config.text_color, title="Cor do texto do Overlay")
        if chosen:
            self._set_text_color(chosen)

    def _on_position_selected(self, label: str) -> None:
        new_pos = LABEL_TO_POSITION.get(label, "top-left")
        if new_pos == self._config.position:
            return
        self._config.position = new_pos
        self._emit_config_changed()

    def _start_hotkey_capture(self) -> None:
        if self._capturing_hotkey:
            self._stop_hotkey_capture()
            return
        self._capturing_hotkey = True
        self._capture_btn.configure(text="Cancelar")
        self._hotkey_status_lbl.configure(text_color="#FBBF24")
        self._hotkey_status_var.set("Pressione a combinação desejada...")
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
        if len(key_name) == 1 or (key_name.startswith("f") and key_name[1:].isdigit()):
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
            self._hotkey_status_lbl.configure(text_color="#F87171")
            self._hotkey_status_var.set("Atalho inválido.")
            return
        ok, msg = self._on_hotkey_changed(raw)
        if ok:
            self._config.hotkey = raw
            self._hotkey_status_lbl.configure(text_color="#34D399")
            self._hotkey_status_var.set(msg)
        else:
            self._hotkey_status_lbl.configure(text_color="#F87171")
            self._hotkey_status_var.set(msg)

    def _handle_toggle_overlay(self) -> None:
        visible = self._on_toggle_overlay()
        self.set_overlay_visible(visible)

    def _handle_save(self) -> None:
        self._flush_pending_emit()
        self._on_save_config(self._config)
        self._save_btn.configure(text="Salvo!")
        if self._save_reset_job is not None:
            try:
                self._root.after_cancel(self._save_reset_job)
            except Exception:
                pass
        self._save_reset_job = self._root.after(2000, self._reset_save_button)

    def _reset_save_button(self) -> None:
        self._save_reset_job = None
        self._save_btn.configure(text="Salvar")
