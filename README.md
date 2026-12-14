# CalvoFocus

Monitor de foco nos estudos **100% local** com Visão Computacional (MediaPipe Face Landmarker + YOLOv8n), cálculo automático de **Horas Líquidas de Foco**, histórico persistente em **SQLite** e empacotamento pronto para **Windows (`.exe`)** e **Linux (`.deb`)**.

## Funcionalidades

- **Detecção de Desvio de Olhar e Ausência:** estima a orientação 3D da cabeça (`Yaw` / `Pitch` via `solvePnP`) e presença facial em tempo real usando MediaPipe Face Landmarker.
- **Detecção de Sonolência:** calcula o **EAR (Eye Aspect Ratio)** bilateral (olho esquerdo e direito) e dispara alerta se permanecer fechado além do tempo de tolerância configurado.
- **Detecção de Celular:** utiliza **YOLOv8n** (classe COCO `cell phone`) com intervalo de frames configurável para manter baixo uso de CPU.
- **Horas Líquidas vs Tempo Bruto:**
  - **Tempo Bruto:** avança durante toda a sessão ativa.
  - **Tempo Líquido (Foco Real):** avança apenas quando o estudante está olhando para a tela, acordado e sem celular; pausa automaticamente ao detectar qualquer distração e retoma ao recuperar o foco.
- **Histórico & Relatórios (SQLite):** registra data, início/fim, tempo bruto, tempo líquido, percentual de foco e contagem de distrações por tipo, com resumo do dia, últimos 7 dias e exportação para CSV.
- **Interface PySide6 Multilíngue:** suporte completo a **Português, English, Español, 中文 (Mandarin) e हिन्दी (Hindi)** com troca instantânea, preview opcional da webcam (pode ser ocultado mantendo a IA ativa), indicador de status colorido, controle de áudio/silenciamento e aba completa de configurações.
- **Mixer Musical de Foco (3 Camadas Simultâneas):** reproduz **Lo-fi**, **Ruído Marrom** e **Áudio Binaural (14 Hz)** de forma independente ou **todos os 3 ao mesmo tempo**, com sliders individuais de volume e sem interromper os alertas sonoros.

## Estrutura do Projeto

```text
CalvoFocus/
├── main.py
├── requirements.txt
├── requirements-dev.txt
├── assets/
│   ├── icons/          # app_icon.png e app_icon.ico
│   ├── models/         # face_landmarker.task e yolov8n.pt
│   └── sounds/         # alert_*.wav e music_{lofi,brown_noise,binaural}.wav
├── scripts/
│   ├── generate_assets.py
│   └── download_models.py
├── src/
│   ├── app_info.py
│   ├── core/           # paths, models, config, session_tracker, audio_manager
│   ├── database/       # repository.py (SQLite)
│   ├── vision/         # geometry.py, face_analyzer.py, phone_detector.py, monitor_engine.py
│   └── ui/             # main_window.py, monitor_tab.py, history_tab.py, settings_tab.py, worker.py
├── packaging/
│   ├── calvofocus.spec
│   ├── windows/        # build_exe.bat e build_exe.ps1
│   └── linux/          # build_deb.sh e calvofocus.desktop
└── tests/
```

## Execução a partir do Código-Fonte

```bash
python3 -m venv .venv
source .venv/bin/activate  # No Windows: .venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
python scripts/generate_assets.py
python scripts/download_models.py
python main.py
```

## Gerar Executável para Windows (`.exe`)

No Windows (PowerShell ou CMD):

```bat
packaging\windows\build_exe.bat
```

Ou via PowerShell:

```powershell
.\packaging\windows\build_exe.ps1
```

Por padrão, gera um pacote rápido em `dist\CalvoFocus\CalvoFocus.exe`. Para gerar um executável único (`dist\CalvoFocus.exe`), defina `CALVOFOCUS_ONEFILE=1` antes de rodar o script.

## Gerar Pacote Debian / Ubuntu (`.deb`)

No Ubuntu/Debian:

```bash
chmod +x packaging/linux/build_deb.sh
./packaging/linux/build_deb.sh
```

Para instalar o `.deb` gerado:

```bash
sudo apt install ./dist/calvofocus_1.0.0_amd64.deb
```

Depois de instalado, o **CalvoFocus** aparecerá no menu de aplicativos ou poderá ser aberto pelo comando `calvofocus`.

## Testes

```bash
QT_QPA_PLATFORM=offscreen SDL_AUDIODRIVER=dummy python -m unittest discover -s tests -v
```
