# N29 FPS Monitor

Monitor de desempenho portátil, leve e universal para Windows (**Intel, AMD e NVIDIA**), com overlay *click-through* sempre no topo e configuração salva em `config.json` na mesma pasta do executável.

---

## Como abrir e usar

1. Execute **`N29 FPS Monitor.exe`** (o executável solicita elevação no UAC para liberar **FPS** via ETW e **TEMP CPU**).
2. Em um computador novo que ainda não possua o driver **PawnIO** (necessário para temperatura da CPU), o próprio aplicativo instala o driver silenciosamente na primeira execução — sem precisar instalar o N29 FPS Monitor no sistema.
3. Ao iniciar, o aplicativo fica **minimizado na bandeja do sistema (System Tray)**, próximo ao relógio do Windows.
4. Clique com o botão direito no ícone **N29** na bandeja para acessar:
   - **Mostrar / Ocultar Overlay** (ou use o atalho global padrão **`Ctrl+Shift+O`**)
   - **Alternar Layout (Lista / Barra Compacta)**
   - **Abrir N29 FPS Monitor** (também abre com duplo clique no ícone)
   - **Abrir pasta do app**
   - **Sair**
5. Ao fechar a janela de configurações no `X`, o app continua rodando minimizado na bandeja. Para encerrar completamente, clique em **Sair** na bandeja.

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

## FPS, Frame Time, 1% Low e Temperatura da CPU

- **FPS / Frame Time / 1% Low:** o `N29 FPS Monitor.exe` já embute o **Intel PresentMon** (leitura via eventos ETW do Windows, **sem injeção de DLL**, seguro para jogos com anti-cheat e compatível com GPUs NVIDIA, AMD e Intel).
- **TEMP CPU (°C):** coletada via `LibreHardwareMonitorLib` + `PawnIO` (driver assinado instalado automaticamente apenas se o PC ainda não tiver). Caso você rode diretamente via código-fonte (`python src/main.py`) sem Administrador, o app exibe `--` de forma segura.

---

## Personalização na interface

Abra **Abrir N29 FPS Monitor** na bandeja para ajustar tudo **ao vivo**:
- **Layout:** `Lista (Topo Esquerdo)` ou `Barra Compacta (Topo Central)`.
- **Métricas Básicas (ligadas por padrão):** FPS, Uso CPU (%), Uso GPU (%), Uso RAM (GB), Uso VRAM (GB), Temp CPU (°C), Temp GPU (°C).
- **Métricas Extras (desmarcadas por padrão):** Frame Time (ms), 1% Low (FPS), Clock CPU, Clock GPU.
- **Aparência:**
  - **Tamanho do overlay** (`0.7x` a `2.0x`)
  - **Transparência do fundo** (`0% (Só texto)` com fundo totalmente invisível até `100%`)
  - **Margem vertical (Y)** (`0` a `80 px`)
  - **Cor do texto** (cores rápidas ou seletor visual completo)
  - **Posição na tela** (4 cantos para modo Lista)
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

O `build.bat` baixa automaticamente `bin/PresentMon.exe` e `bin/PawnIO_setup.exe` caso não estejam na pasta `bin/` e gera o executável único em `dist/N29 FPS Monitor.exe`.
