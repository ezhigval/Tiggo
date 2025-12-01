#!/usr/bin/env bash
set -euo pipefail

# Скрипт для установки QNX SDK в Docker контейнер
# Требуется: QNX SDP установочный пакет или архив

CONTAINER_NAME="${CONTAINER_NAME:-qnx-ifs-env}"
QNX_SDK_PATH="${QNX_SDK_PATH:-/opt/qnx710}"

echo "[setup_qnx_sdk] Setting up QNX SDK in container: ${CONTAINER_NAME}"

# Проверяем, существует ли контейнер
if ! docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}\$"; then
    echo "[setup_qnx_sdk] ERROR: Container '${CONTAINER_NAME}' not found"
    echo "  Create it first: docker run -dit --name ${CONTAINER_NAME} -v \"\$PWD\":/workspace -w /workspace ubuntu:22.04 bash"
    exit 1
fi

# Вариант 1: Если QNX SDK уже смонтирован с хоста
if [ -d "${QNX_SDK_PATH}" ] && [ -f "${QNX_SDK_PATH}/host/linux/x86_64/usr/bin/dumpifs" ]; then
    echo "[setup_qnx_sdk] QNX SDK found at ${QNX_SDK_PATH} on host"
    echo "[setup_qnx_sdk] Mount it into container:"
    echo "  docker stop ${CONTAINER_NAME}"
    echo "  docker rm ${CONTAINER_NAME}"
    echo "  docker run -dit --name ${CONTAINER_NAME} \\"
    echo "    -v \"\$(pwd)/Development/Chery_Emulator\":/workspace \\"
    echo "    -v ${QNX_SDK_PATH}:${QNX_SDK_PATH}:ro \\"
    echo "    -w /workspace ubuntu:22.04 bash"
    exit 0
fi

# Вариант 2: Если QNX SDK нужно скачать и установить
echo "[setup_qnx_sdk] QNX SDK not found. Installation options:"
echo ""
echo "Option 1: Download QNX SDP from https://www.qnx.com/download/"
echo "  - Register at https://www.qnx.com/download/"
echo "  - Download QNX SDP 7.1 or 8.0 for Linux x86_64"
echo "  - Extract to /opt/qnx710 (or another path)"
echo "  - Then run this script again"
echo ""
echo "Option 2: If you have QNX SDK archive, extract it:"
echo "  mkdir -p /opt/qnx710"
echo "  tar -xzf qnx710-*.tar.gz -C /opt/"
echo "  Then run this script again"
echo ""
echo "Option 3: Install QNX SDK inside container (if you have installer):"
echo "  docker cp qnx-sdp-installer.bin ${CONTAINER_NAME}:/tmp/"
echo "  docker exec -it ${CONTAINER_NAME} bash -c 'chmod +x /tmp/qnx-sdp-installer.bin && /tmp/qnx-sdp-installer.bin'"

# Проверяем, может быть SDK уже внутри контейнера
if docker exec "${CONTAINER_NAME}" bash -lc "test -d ${QNX_SDK_PATH} && test -f ${QNX_SDK_PATH}/host/linux/x86_64/usr/bin/dumpifs" 2>/dev/null; then
    echo ""
    echo "[setup_qnx_sdk] ✓ QNX SDK found inside container at ${QNX_SDK_PATH}"
    echo "[setup_qnx_sdk] Setting up environment variables..."

    docker exec "${CONTAINER_NAME}" bash -lc "
        echo 'export QNX_HOST=${QNX_SDK_PATH}/host/linux/x86_64' >> ~/.bashrc
        echo 'export QNX_TARGET=${QNX_SDK_PATH}/target/qnx7' >> ~/.bashrc
        echo 'export PATH=\$QNX_HOST/usr/bin:\$PATH' >> ~/.bashrc
    "

    echo "[setup_qnx_sdk] ✓ Environment configured"
    echo "[setup_qnx_sdk] Test: docker exec ${CONTAINER_NAME} bash -lc 'source ~/.bashrc && dumpifs --version'"
    exit 0
fi

echo ""
echo "[setup_qnx_sdk] QNX SDK not found. Please install it first."
exit 1

