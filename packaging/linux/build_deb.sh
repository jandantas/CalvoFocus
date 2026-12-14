#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${ROOT_DIR}"

APP_SLUG="calvofocus"
APP_VERSION="${APP_VERSION:-1.0.0}"
ARCH="${DEB_ARCH:-amd64}"
PKG_NAME="${APP_SLUG}_${APP_VERSION}_${ARCH}"

PYTHON_BIN="${PYTHON_BIN:-${ROOT_DIR}/.venv/bin/python}"
PYINSTALLER_BIN="${PYINSTALLER_BIN:-${ROOT_DIR}/.venv/bin/pyinstaller}"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi
if [[ ! -x "${PYINSTALLER_BIN}" ]]; then
  PYINSTALLER_BIN="$(command -v pyinstaller || true)"
fi

if [[ -z "${PYINSTALLER_BIN}" || ! -x "${PYINSTALLER_BIN}" ]]; then
  echo "Erro: pyinstaller nao encontrado. Instale via requirements-dev.txt no .venv." >&2
  exit 1
fi

echo "[1/5] Gerando assets (sons e icones)..."
"${PYTHON_BIN}" "${ROOT_DIR}/scripts/generate_assets.py"

echo "[2/5] Garantindo modelos MediaPipe e YOLOv8n..."
"${PYTHON_BIN}" "${ROOT_DIR}/scripts/download_models.py"

echo "[3/5] Compilando binario com PyInstaller..."
export CALVOFOCUS_ONEFILE=0
"${PYINSTALLER_BIN}" --clean --noconfirm "${ROOT_DIR}/packaging/calvofocus.spec"

BUNDLE_DIR="${ROOT_DIR}/dist/CalvoFocus"
if [[ ! -x "${BUNDLE_DIR}/CalvoFocus" ]]; then
  echo "Erro: binario ${BUNDLE_DIR}/CalvoFocus nao foi gerado." >&2
  exit 1
fi

echo "[4/5] Montando estrutura do pacote Debian (${PKG_NAME})..."
STAGE_DIR="${ROOT_DIR}/build/deb/${PKG_NAME}"
rm -rf "${STAGE_DIR}"

mkdir -p \
  "${STAGE_DIR}/DEBIAN" \
  "${STAGE_DIR}/opt/${APP_SLUG}" \
  "${STAGE_DIR}/usr/local/bin" \
  "${STAGE_DIR}/usr/share/applications" \
  "${STAGE_DIR}/usr/share/icons/hicolor/256x256/apps"

cp -a "${BUNDLE_DIR}/." "${STAGE_DIR}/opt/${APP_SLUG}/"

cat > "${STAGE_DIR}/usr/local/bin/${APP_SLUG}" <<'EOF'
#!/usr/bin/env bash
exec /opt/calvofocus/CalvoFocus "$@"
EOF
chmod 0755 "${STAGE_DIR}/usr/local/bin/${APP_SLUG}"

install -m 0644 \
  "${ROOT_DIR}/packaging/linux/calvofocus.desktop" \
  "${STAGE_DIR}/usr/share/applications/calvofocus.desktop"

install -m 0644 \
  "${ROOT_DIR}/assets/icons/app_icon.png" \
  "${STAGE_DIR}/usr/share/icons/hicolor/256x256/apps/calvofocus.png"

INSTALLED_SIZE_KB="$(du -sk "${STAGE_DIR}/opt" | awk '{print $1}')"

cat > "${STAGE_DIR}/DEBIAN/control" <<EOF
Package: ${APP_SLUG}
Version: ${APP_VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_SIZE_KB}
Maintainer: Janderson Dantas <dev@calvofocus.local>
Depends: libc6, libgl1, libegl1, libglib2.0-0, libxkbcommon-x11-0, libxcb-cursor0 | libxcb-icccm4, libpulse0
Description: CalvoFocus - Monitor de foco nos estudos com IA local
 Aplicativo desktop multiplataforma para monitoramento de estudos 100% local
 usando MediaPipe Face Landmarker e YOLOv8n. Calcula horas liquidas reais de
 foco, detecta sonolencia, desvio de olhar, ausencia e uso de celular, com
 alertas sonoros configuraveis e historico persistido em SQLite.
EOF
chmod 0644 "${STAGE_DIR}/DEBIAN/control"

echo "[5/5] Gerando arquivo .deb..."
mkdir -p "${ROOT_DIR}/dist"
DEB_OUT="${ROOT_DIR}/dist/${PKG_NAME}.deb"
if dpkg-deb -Zzstd -z1 --build --root-owner-group "${STAGE_DIR}" "${DEB_OUT}"; then
  true
else
  dpkg-deb -Zgzip --build --root-owner-group "${STAGE_DIR}" "${DEB_OUT}"
fi

echo "Pacote .deb criado com sucesso: ${DEB_OUT}"
