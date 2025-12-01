#!/usr/bin/env bash
set -euo pipefail

# Мини-обёртка для анализа QNX IFS в Docker-контейнере qnx-ifs-env.
# Предполагается, что:
# - repo_root/Development/Chery_Emulator примонтирован в /workspace
# - контейнер создан как:
#   docker run -dit --name qnx-ifs-env -v "$PWD":/workspace -w /workspace ubuntu:22.04 bash

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONTAINER_NAME="${CONTAINER_NAME:-qnx-ifs-env}"
IFS_FILE="qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin"
OUT_DIR="Development/Chery_Emulator/analysis/qnx_ifs"

cd "${REPO_ROOT}"
mkdir -p "${OUT_DIR}"

echo "[analyze_ifs_docker] repo_root: ${REPO_ROOT}"
echo "[analyze_ifs_docker] container: ${CONTAINER_NAME}"

echo "[analyze_ifs_docker] checking container..."
if ! docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}\$"; then
  echo "[analyze_ifs_docker] ERROR: container '${CONTAINER_NAME}' not found. Create it first:"
  echo "  docker run -dit --name ${CONTAINER_NAME} -v \"${REPO_ROOT}\":/workspace -w /workspace ubuntu:22.04 bash"
  exit 1
fi

echo "[analyze_ifs_docker] ensuring base tools inside container..."
docker exec "${CONTAINER_NAME}" bash -lc '\
  apt-get update -y >/dev/null 2>&1 && \
  DEBIAN_FRONTEND=noninteractive apt-get install -y binwalk xxd binutils-aarch64-linux-gnu xz-utils gzip bzip2 p7zip-full python3 >/dev/null 2>&1 || true'

echo "[analyze_ifs_docker] running binwalk..."
docker exec "${CONTAINER_NAME}" bash -lc "\
  cd /workspace && \
  binwalk ${IFS_FILE} \
  " > "${OUT_DIR}/ifs_binwalk.txt"

echo "[analyze_ifs_docker] dumping IFS header and key offsets..."
docker exec "${CONTAINER_NAME}" bash -lc "\
  cd /workspace && \
  xxd -g4 -l 64 ${IFS_FILE} && echo '---' && \
  xxd -g4 -s 0xFA0 -l 64 ${IFS_FILE} && echo '---' && \
  xxd -g4 -s 0x101800 -l 64 ${IFS_FILE} \
  " > "${OUT_DIR}/ifs_hexdump.txt"

echo "[analyze_ifs_docker] checking for QNX SDK (dumpifs)..."
# Check if QNX SDK is mounted or available in PATH
QNX_SDK_MOUNT="${QNX_SDK_MOUNT:-}"
QNX_SDK_PATH="${QNX_SDK_PATH:-}"

docker exec "${CONTAINER_NAME}" bash -lc "\
  cd /workspace && \
  if [ -n \"${QNX_SDK_MOUNT}\" ] && [ -d \"${QNX_SDK_MOUNT}\" ]; then \
    export QNX_HOST=\"${QNX_SDK_MOUNT}/host/linux/x86_64\" && \
    export QNX_TARGET=\"${QNX_SDK_MOUNT}/target/qnx7\" && \
    export PATH=\"\$QNX_HOST/usr/bin:\$PATH\" && \
    if command -v dumpifs >/dev/null 2>&1; then \
      echo 'Using QNX SDK from mount: ${QNX_SDK_MOUNT}' && \
      dumpifs -h ${IFS_FILE} > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
      dumpifs ${IFS_FILE} > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_full.txt && \
      echo 'dumpifs completed successfully'; \
    else \
      echo 'ERROR: QNX SDK mount specified but dumpifs not found at \$QNX_HOST/usr/bin/dumpifs' \
        > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt; \
    fi \
  elif [ -n \"${QNX_SDK_PATH}\" ] && [ -d \"${QNX_SDK_PATH}\" ]; then \
    export QNX_HOST=\"${QNX_SDK_PATH}/host/linux/x86_64\" && \
    export QNX_TARGET=\"${QNX_SDK_PATH}/target/qnx7\" && \
    export PATH=\"\$QNX_HOST/usr/bin:\$PATH\" && \
    if command -v dumpifs >/dev/null 2>&1; then \
      echo 'Using QNX SDK from path: ${QNX_SDK_PATH}' && \
      dumpifs -h ${IFS_FILE} > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
      dumpifs ${IFS_FILE} > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_full.txt && \
      echo 'dumpifs completed successfully'; \
    else \
      echo 'ERROR: QNX SDK path specified but dumpifs not found' \
        > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt; \
    fi \
  elif command -v dumpifs >/dev/null 2>&1; then \
    echo 'Using dumpifs from container PATH' && \
    dumpifs -h ${IFS_FILE} > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    dumpifs ${IFS_FILE} > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_full.txt && \
    echo 'dumpifs completed successfully'; \
  else \
    echo 'dumpifs not found in container PATH.' > Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo 'To install QNX SDK:' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '  1. Download QNX SDP (Software Development Platform) from QNX website' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '  2. Extract it to a directory (e.g., /opt/qnx710)' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '  3. Mount it into container:' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '     docker run -dit --name qnx-ifs-env -v \"\$PWD\":/workspace -v /opt/qnx710:/opt/qnx710:ro -w /workspace ubuntu:22.04 bash' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '  4. Run this script with: QNX_SDK_MOUNT=/opt/qnx710 ./analyze_ifs_docker.sh' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt && \
    echo '     OR set QNX_SDK_PATH=/opt/qnx710 if SDK is already inside container' >> Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt; \
  fi \
  "

echo "[analyze_ifs_docker] done. Results:"
echo "  - ${OUT_DIR}/ifs_binwalk.txt"
echo "  - ${OUT_DIR}/ifs_hexdump.txt"
echo "  - ${OUT_DIR}/ifs_dump_header.txt"
echo "  - ${OUT_DIR}/ifs_dump_full.txt (если dumpifs доступен)"


