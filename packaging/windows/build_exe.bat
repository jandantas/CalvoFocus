@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0..\.."

if not exist ".venv" (
    echo [1/5] Criando ambiente virtual...
    python -m venv .venv
)

call ".venv\Scripts\activate.bat"

echo [2/5] Instalando PyTorch CPU e dependencias...
python -m pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt

echo [3/5] Gerando icones e alertas sonoros...
python scripts\generate_assets.py

echo [4/5] Verificando e baixando modelos de IA...
python scripts\download_models.py

echo [5/5] Empacotando CalvoFocus.exe com PyInstaller...
pyinstaller --clean --noconfirm packaging\calvofocus.spec

echo.
echo Build concluido!
if "%CALVOFOCUS_ONEFILE%"=="1" (
    echo Executavel unico gerado em: dist\CalvoFocus.exe
) else (
    echo Pacote portatil gerado em: dist\CalvoFocus\CalvoFocus.exe
)
endlocal
