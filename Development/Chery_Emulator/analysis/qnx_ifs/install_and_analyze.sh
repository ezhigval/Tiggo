#!/usr/bin/env bash
set -euo pipefail

# Полный автоматизированный скрипт для установки QNX SDK и анализа IFS
# Если QNX SDK уже установлен/смонтирован, сразу переходит к анализу

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Скрипт в: Development/Chery_Emulator/analysis/qnx_ifs/
# REPO_ROOT должен быть корнем репозитория (Tiggo)
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
CONTAINER_NAME="${CONTAINER_NAME:-qnx-ifs-env}"
IFS_FILE="qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin"
OUT_DIR="Development/Chery_Emulator/analysis/qnx_ifs"
EXTRACT_SCRIPT="${SCRIPT_DIR}/extract_ifs_structure.py"

cd "${REPO_ROOT}"

echo "=========================================="
echo "QNX SDK Setup and IFS Analysis"
echo "=========================================="
echo ""

# Функция для проверки наличия dumpifs
check_dumpifs() {
    docker exec "${CONTAINER_NAME}" bash -lc "
        if [ -n \"\${QNX_SDK_MOUNT:-}\" ] && [ -d \"\${QNX_SDK_MOUNT}\" ]; then
            export QNX_HOST=\"\${QNX_SDK_MOUNT}/host/linux/x86_64\"
            export PATH=\"\$QNX_HOST/usr/bin:\$PATH\"
        elif [ -n \"\${QNX_SDK_PATH:-}\" ] && [ -d \"\${QNX_SDK_PATH}\" ]; then
            export QNX_HOST=\"\${QNX_SDK_PATH}/host/linux/x86_64\"
            export PATH=\"\$QNX_HOST/usr/bin:\$PATH\"
        fi
        command -v dumpifs >/dev/null 2>&1
    " 2>/dev/null
}

# Проверяем контейнер
if ! docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}\$"; then
    echo "[ERROR] Container '${CONTAINER_NAME}' not found"
    echo "Creating container..."
    docker run -dit --name "${CONTAINER_NAME}" \
        -v "${REPO_ROOT}":/workspace \
        -w /workspace \
        ubuntu:22.04 bash
    echo "✓ Container created"
fi

# Проверяем базовые инструменты
echo "[1/5] Ensuring base tools..."
docker exec "${CONTAINER_NAME}" bash -lc '
    apt-get update -y >/dev/null 2>&1 && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
        binwalk xxd binutils-aarch64-linux-gnu xz-utils gzip bzip2 p7zip-full python3 >/dev/null 2>&1 || true
' >/dev/null 2>&1
echo "✓ Base tools ready"

# Проверяем QNX SDK
echo "[2/5] Checking for QNX SDK..."

# Вариант 1: Проверяем переменные окружения
if [ -n "${QNX_SDK_MOUNT:-}" ] && [ -d "${QNX_SDK_MOUNT}" ]; then
    echo "  Found QNX SDK at: ${QNX_SDK_MOUNT}"
    if check_dumpifs; then
        echo "✓ dumpifs available via QNX_SDK_MOUNT"
        SDK_AVAILABLE=1
    else
        echo "⚠ dumpifs not found in mounted SDK"
        SDK_AVAILABLE=0
    fi
elif [ -n "${QNX_SDK_PATH:-}" ] && [ -d "${QNX_SDK_PATH}" ]; then
    echo "  Found QNX SDK at: ${QNX_SDK_PATH}"
    if check_dumpifs; then
        echo "✓ dumpifs available via QNX_SDK_PATH"
        SDK_AVAILABLE=1
    else
        echo "⚠ dumpifs not found in SDK path"
        SDK_AVAILABLE=0
    fi
else
    # Проверяем стандартные пути
    for sdk_path in /opt/qnx710 /opt/qnx700 /usr/local/qnx710; do
        if docker exec "${CONTAINER_NAME}" bash -lc "test -d ${sdk_path} && test -f ${sdk_path}/host/linux/x86_64/usr/bin/dumpifs" 2>/dev/null; then
            echo "  Found QNX SDK at: ${sdk_path} (inside container)"
            SDK_AVAILABLE=1
            export QNX_SDK_PATH="${sdk_path}"
            break
        fi
    done

    if [ "${SDK_AVAILABLE:-0}" = "0" ]; then
        echo "⚠ QNX SDK not found"
        echo ""
        echo "To install QNX SDK:"
        echo "  1. Download QNX SDP from https://www.qnx.com/download/"
        echo "  2. Extract to /opt/qnx710 (or another path)"
        echo "  3. Mount it:"
        echo "     docker stop ${CONTAINER_NAME}"
        echo "     docker rm ${CONTAINER_NAME}"
        echo "     docker run -dit --name ${CONTAINER_NAME} \\"
        echo "       -v \"${REPO_ROOT}\":/workspace \\"
        echo "       -v /opt/qnx710:/opt/qnx710:ro \\"
        echo "       -w /workspace ubuntu:22.04 bash"
        echo "  4. Run this script again with: QNX_SDK_MOUNT=/opt/qnx710 $0"
        echo ""
        SDK_AVAILABLE=0
    fi
fi

# Если SDK не найден, используем альтернативный метод
if [ "${SDK_AVAILABLE:-0}" = "0" ]; then
    echo "[3/5] Using alternative IFS extraction (without dumpifs)..."
    cd "${REPO_ROOT}"
    if [ -f "${EXTRACT_SCRIPT}" ]; then
        python3 "${EXTRACT_SCRIPT}"
    else
        echo "✗ Extract script not found: ${EXTRACT_SCRIPT}"
        exit 1
    fi
    if [ -f "${REPO_ROOT}/${OUT_DIR}/ifs_layout.json" ]; then
        echo "✓ Layout extracted (minimal, without dumpifs)"
        echo "⚠ Note: For full analysis, install QNX SDK and run again"
        exit 0
    else
        echo "✗ Failed to extract layout"
        exit 1
    fi
fi

# Запускаем анализ с dumpifs
echo "[3/5] Running binwalk analysis..."
docker exec "${CONTAINER_NAME}" bash -lc "
    cd /workspace && \
    binwalk ${IFS_FILE} > ${OUT_DIR}/ifs_binwalk.txt 2>&1
" >/dev/null 2>&1
echo "✓ Binwalk completed"

echo "[4/5] Running dumpifs analysis..."
docker exec "${CONTAINER_NAME}" bash -lc "
    cd /workspace && \
    if [ -n \"\${QNX_SDK_MOUNT:-}\" ] && [ -d \"\${QNX_SDK_MOUNT}\" ]; then
        export QNX_HOST=\"\${QNX_SDK_MOUNT}/host/linux/x86_64\"
        export QNX_TARGET=\"\${QNX_SDK_MOUNT}/target/qnx7\"
        export PATH=\"\$QNX_HOST/usr/bin:\$PATH\"
    elif [ -n \"\${QNX_SDK_PATH:-}\" ] && [ -d \"\${QNX_SDK_PATH}\" ]; then
        export QNX_HOST=\"\${QNX_SDK_PATH}/host/linux/x86_64\"
        export QNX_TARGET=\"\${QNX_SDK_PATH}/target/qnx7\"
        export PATH=\"\$QNX_HOST/usr/bin:\$PATH\"
    fi && \
    dumpifs -h ${IFS_FILE} > ${OUT_DIR}/ifs_dump_header.txt 2>&1 && \
    dumpifs ${IFS_FILE} > ${OUT_DIR}/ifs_dump_full.txt 2>&1
"
if [ $? -eq 0 ]; then
    echo "✓ dumpifs completed"
else
    echo "✗ dumpifs failed"
    exit 1
fi

echo "[5/5] Parsing dumpifs output..."
if [ "${SDK_AVAILABLE:-0}" = "1" ]; then
    python3 "${REPO_ROOT}/${OUT_DIR}/parse_ifs_map.py"
fi

LAYOUT_FILE="${REPO_ROOT}/${OUT_DIR}/ifs_layout.json"
if [ -f "${LAYOUT_FILE}" ]; then
    echo "✓ Layout parsed and saved to ifs_layout.json"
    echo ""
    echo "=========================================="
    echo "Analysis complete!"
    echo "=========================================="
    echo "Results:"
    echo "  - ${OUT_DIR}/ifs_binwalk.txt"
    echo "  - ${OUT_DIR}/ifs_dump_header.txt"
    echo "  - ${OUT_DIR}/ifs_dump_full.txt"
    echo "  - ${OUT_DIR}/ifs_layout.json"
    echo ""
    echo "Next step: Fill qnx_ifs_loader.c with segments from ifs_layout.json"
else
    echo "✗ Parsing failed"
    exit 1
fi

