# N29 FPS Monitor

Monitor de desempenho portátil, leve e universal para Windows (**Intel, AMD e NVIDIA**), com overlay *click-through* sempre no topo e configuração salva em `config.json` na mesma pasta do executável.

---

## Como abrir e usar

1. Execute **`N29 FPS Monitor.exe`** (ou `python src/main.py` em desenvolvimento).
2. Ao iniciar, o aplicativo fica **minimizado na bandeja do sistema (System Tray)**, próximo ao relógio do Windows.
3. Clique com o botão direito no ícone **N29** na bandeja para acessar:
   - **Mostrar / Ocultar Overlay** (ou use o atalho global padrão **`Ctrl+Shift+O`**)
   - **Alternar Layout (Lista / Barra Compacta)**
   - **Abrir N29 FPS Monitor** (também abre com duplo clique no ícone)
   - **Abrir pasta do app**
   - **Sair**
4. Ao fechar a janela de configurações no `X`, o app continua rodando minimizado na bandeja. Para encerrar completamente, clique em **Sair** na bandeja.

---

## Modos de Layout do Overlay

Você pode alternar o layout ao vivo na interface principal ou pelo menu da bandeja:

1. **Lista (`list`) — padrão no topo esquerdo:**
   - Exibe as métricas alinhadas em coluna vertical (compatível com os 4 cantos da tela):
   ```text
   FPS   60
   CPU   42%  76°C
   GPU   68%  64°C
   VRAM  3.1 GB
   RAM   18.2 GB
   ```
2. **Barra Compacta (`compact_bar`) — centralizada no topo:**
   - Linha horizontal fina centralizada automaticamente no topo da tela, com ícones vetoriais limpos + valores essenciais (`FPS | CPU | GPU | VRAM | RAM`).

---

## Como ativar FPS, Frame Time e 1% Low (`PresentMon.exe`)

Para exibir **FPS**, **Frame Time (ms)** e **1% Low (FPS)** nos jogos e aplicativos em janela ou tela cheia sem bordas:

1. Baixe o CLI oficial do **Intel PresentMon** em:
   - https://github.com/GameTechDev/PresentMon/releases
2. Crie (ou use) a pasta **`bin/`** na **mesma pasta** do `N29 FPS Monitor.exe` e coloque o executável renomeado como **`PresentMon.exe`** (`bin/PresentMon.exe`).
3. Reinicie o `N29 FPS Monitor`. Sem o `PresentMon.exe`, o app funciona normalmente exibindo `--` nas métricas de FPS.

---

## `TEMP CPU` aparecendo como `--`?

No Windows, a leitura da **temperatura e clock em tempo real da CPU** via `LibreHardwareMonitorLib` pode exigir privilégios elevados.
- Caso `TEMP CPU` apareça como `--`, clique com o botão direito em `N29 FPS Monitor.exe` e escolha **Executar como administrador**.
- Uso de CPU (%), RAM (GB), VRAM (GB) e sensores de GPU funcionam normalmente mesmo sem elevação.

---

## Personalização na interface

Abra **Abrir N29 FPS Monitor** na bandeja para ajustar tudo **ao vivo**:
- **Layout:** `Lista (Topo Esquerdo)` ou `Barra Compacta (Topo Central)`.
- **Métricas Básicas (ligadas por padrão):** FPS, Uso CPU (%), Uso GPU (%), Uso RAM (GB), Uso VRAM (GB), Temp CPU (°C), Temp GPU (°C).
- **Métricas Extras (desmarcadas por padrão):** Frame Time (ms), 1% Low (FPS), Clock CPU, Clock GPU.
- **Aparência:**
  - **Tamanho do overlay** (`0.7x` a `2.0x`)
  - **Transparência do fundo** (`0% (Só texto)` com fundo totalmente invisível até `100%`)
  - **Cor do texto** (cores rápidas ou seletor visual completo)
  - **Posição na tela** (4 cantos para modo Lista + ajuste de **Margem Y**)
- **Atalho Global:** digite ou clique em **Gravar** para definir qualquer combinação (padrão `ctrl+shift+o`).
- Clique em **Salvar** para gravar as preferências no arquivo portátil `config.json`.

---

## Build portátil (Desenvolvimento)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\build.bat
```

O executável final será gerado em `dist/N29 FPS Monitor.exe`.
