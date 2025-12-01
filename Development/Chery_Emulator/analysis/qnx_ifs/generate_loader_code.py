#!/usr/bin/env python3
"""
Генератор C-кода для qnx_ifs_loader.c из ifs_layout.json
"""

import json
import sys
from pathlib import Path

def generate_c_code(layout_path, output_path):
    """Генерирует C-код для qnx_ifs_loader.c из JSON layout."""

    with open(layout_path, 'r') as f:
        layout = json.load(f)

    segments = layout.get('segments', [])
    entry_point = layout.get('entry_point', 0)

    # Генерируем массив сегментов
    segments_code = []
    for seg in segments:
        file_offset = seg.get('file_offset', 0)
        size = seg.get('size', 0)
        vaddr = seg.get('vaddr', 0)
        seg_type = seg.get('type', 'code')
        name = seg.get('name', 'unknown')

        segments_code.append(f"""    {{
        .file_offset = 0x{file_offset:X},
        .size = 0x{size:X},
        .vaddr = 0x{vaddr:X},
        .type = "{seg_type}",
        .name = "{name}"
    }}""")

    segments_array = ',\n'.join(segments_code)

    # Генерируем полный код
    c_code = f"""/*
 * QNX IFS Loader implementation
 *
 * AUTO-GENERATED from ifs_layout.json
 * DO NOT EDIT MANUALLY - regenerate with generate_loader_code.py
 */

#include "qemu/osdep.h"
#include "qemu/error-report.h"
#include "exec/memory.h"
#include "exec/address-spaces.h"
#include "hw/arm/qnx_ifs_loader.h"

/*
 * IFS Layout - auto-generated from dumpifs analysis
 * Entry point: 0x{entry_point:X}
 * Segments: {len(segments)}
 */
static const IFSegment qnx_ifs_segments[] = {{
{segments_array}
}};

static const IFSLayout qnx_ifs_layout = {{
    .entry_point = 0x{entry_point:X},
    .segments = qnx_ifs_segments,
    .num_segments = {len(segments)},
}};

/**
 * Verify IFS magic at the expected offset
 */
static bool qnx_ifs_verify_magic(hwaddr ifs_ram_base, AddressSpace *as)
{{
    uint32_t magic;
    hwaddr magic_addr = ifs_ram_base + QNX_IFS_HEADER_OFFSET;

    if (address_space_read(as, magic_addr, MEMTXATTRS_UNSPECIFIED,
                          &magic, sizeof(magic)) != MEMTX_OK) {{
        return false;
    }}

    /* QNX IFS magic is little-endian */
    if (magic != QNX_IFS_MAGIC) {{
        error_report("QNX IFS: Invalid magic at 0x%" HWADDR_PRIx
                     " (expected 0x%08x, got 0x%08x)",
                     magic_addr, QNX_IFS_MAGIC, magic);
        return false;
    }}

    return true;
}}

/**
 * Load a single IFS segment from RAM copy to target address
 */
static bool qnx_ifs_load_segment(hwaddr ifs_ram_base,
                                  const IFSegment *seg,
                                  AddressSpace *as,
                                  Error **errp)
{{
    hwaddr src_addr = ifs_ram_base + seg->file_offset;
    hwaddr dst_addr = seg->vaddr;
    uint8_t *buffer;
    MemTxResult res;

    if (seg->size == 0) {{
        return true;  /* Empty segment, skip */
    }}

    /* Allocate buffer for segment data */
    buffer = g_malloc(seg->size);
    if (!buffer) {{
        error_setg(errp, "QNX IFS: Failed to allocate buffer for segment '%s'",
                   seg->name ? seg->name : "unknown");
        return false;
    }}

    /* Read segment from IFS RAM copy */
    res = address_space_read(as, src_addr, MEMTXATTRS_UNSPECIFIED,
                             buffer, seg->size);
    if (res != MEMTX_OK) {{
        error_setg(errp, "QNX IFS: Failed to read segment '%s' from 0x%" HWADDR_PRIx,
                   seg->name ? seg->name : "unknown", src_addr);
        g_free(buffer);
        return false;
    }}

    /* Write segment to target address */
    res = address_space_write(as, dst_addr, MEMTXATTRS_UNSPECIFIED,
                              buffer, seg->size);
    if (res != MEMTX_OK) {{
        error_setg(errp, "QNX IFS: Failed to write segment '%s' to 0x%" HWADDR_PRIx,
                   seg->name ? seg->name : "unknown", dst_addr);
        g_free(buffer);
        return false;
    }}

    g_free(buffer);

    /* Log successful load for debugging */
    if (seg->name) {{
        error_report("QNX IFS: Loaded segment '%s' (0x%" HWADDR_PRIx
                     " -> 0x%" HWADDR_PRIx ", size 0x%" PRIx64 ")",
                     seg->name, src_addr, dst_addr, seg->size);
    }}

    return true;
}}

bool qnx_ifs_load_segments(hwaddr ifs_ram_base,
                           const IFSLayout *layout,
                           AddressSpace *as,
                           Error **errp)
{{
    size_t i;

    if (!layout) {{
        error_setg(errp, "QNX IFS: Layout is NULL");
        return false;
    }}

    if (!as) {{
        error_setg(errp, "QNX IFS: AddressSpace is NULL");
        return false;
    }}

    /* Verify IFS magic */
    if (!qnx_ifs_verify_magic(ifs_ram_base, as)) {{
        error_setg(errp, "QNX IFS: Magic verification failed");
        return false;
    }}

    error_report("QNX IFS: Loading %zu segments (entry: 0x%" PRIx64 ")",
                 layout->num_segments, layout->entry_point);

    /* Load each segment */
    for (i = 0; i < layout->num_segments; i++) {{
        const IFSegment *seg = &layout->segments[i];

        if (!qnx_ifs_load_segment(ifs_ram_base, seg, as, errp)) {{
            error_report("QNX IFS: Failed to load segment %zu", i);
            return false;
        }}
    }}

    error_report("QNX IFS: Successfully loaded all segments");
    return true;
}}

const IFSLayout *qnx_ifs_get_layout(void)
{{
    return &qnx_ifs_layout;
}}

uint64_t qnx_ifs_get_entry_point(void)
{{
    return qnx_ifs_layout.entry_point;
}}
"""

    # Сохраняем
    with open(output_path, 'w') as f:
        f.write(c_code)

    print(f"Generated: {output_path}")
    print(f"  Entry point: 0x{entry_point:X}")
    print(f"  Segments: {len(segments)}")
    return 0

def main():
    # Скрипт в: Development/Chery_Emulator/analysis/qnx_ifs/
    script_dir = Path(__file__).parent
    chery_emulator_dir = script_dir.parent.parent  # Development/Chery_Emulator

    layout_path = chery_emulator_dir / "analysis" / "qnx_ifs" / "ifs_layout.json"
    output_path = chery_emulator_dir / "qemu_scif_fork" / "qemu-src" / "hw" / "arm" / "qnx_ifs_loader.c"

    if not layout_path.exists():
        print(f"Error: Layout file not found: {layout_path}")
        return 1

    return generate_c_code(layout_path, output_path)

if __name__ == "__main__":
    sys.exit(main())

