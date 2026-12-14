$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $ProjectRoot

if (-not (Test-Path ".venv")) {
    Write-Host "[1/5] Criando ambiente virtual..."
    python -m venv .venv
}

$VenvPy = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$VenvPip = Join-Path $ProjectRoot ".venv\Scripts\pip.exe"
$VenvPyInstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"

Write-Host "[2/5] Instalando PyTorch CPU e dependencias..."
& $VenvPy -m pip install --upgrade pip
& $VenvPip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
& $VenvPip install -r requirements-dev.txt

Write-Host "[3/5] Gerando icones e alertas sonoros..."
& $VenvPy scripts\generate_assets.py

Write-Host "[4/5] Verificando e baixando modelos de IA..."
& $VenvPy scripts\download_models.py

Write-Host "[5/5] Empacotando CalvoFocus.exe com PyInstaller..."
& $VenvPyInstaller --clean --noconfirm packaging\calvofocus.spec

if ($env:CALVOFOCUS_ONEFILE -eq "1") {
    Write-Host "Build concluido! Executavel: dist\CalvoFocus.exe"
} else {
    Write-Host "Build concluido! Pacote: dist\CalvoFocus\CalvoFocus.exe"
}
