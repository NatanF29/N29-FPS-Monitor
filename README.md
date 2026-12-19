# N29 FPS Monitor

Monitor de desempenho portátil, leve e universal para Windows (Intel, AMD e NVIDIA), com overlay *click-through* personalizável e interface simples na bandeja do sistema.

## Recursos Planejados
- **Métricas padrão:** FPS, Uso CPU (%), Uso GPU (%), Uso RAM (GB), Uso VRAM (GB), Temp CPU (°C), Temp GPU (°C).
- **Métricas extras:** Frame Time (ms), 1% Low (FPS), Clock CPU, Clock GPU.
- **Layouts do Overlay:** Lista (canto configurável) e Barra Compacta (centralizada no topo).
- **Personalização completa:** escala/tamanho, transparência do fundo, cor do texto, posição, atalho global (`Ctrl+Shift+O` padrão) e configuração portátil em `config.json`.
- **System Tray:** inicia minimizado na bandeja do Windows.

## Estrutura do Projeto
- `src/` — Código-fonte principal (`main.py`, `config.py`, `metrics.py`, `fps_reader.py`, `overlay.py`, `settings_ui.py`, `tray.py`)
- `bin/` — Local para adicionar o `PresentMon.exe` (leitura de FPS / Frame Time / 1% Low)
- `assets/` — Ícone e recursos visuais

## Desenvolvimento
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
