#!/usr/bin/env python3
"""
Парсер результатов dumpifs для извлечения структуры сегментов QNX IFS.

Читает файлы ifs_dump_header.txt и ifs_dump_full.txt, созданные через dumpifs,
и извлекает информацию о сегментах: смещения, размеры, целевые адреса, типы.

Результат сохраняется в JSON: analysis/qnx_ifs/ifs_layout.json
"""

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def parse_hex_or_decimal(s: str) -> Optional[int]:
    """Парсит hex (0x...) или decimal число."""
    s = s.strip()
    if not s:
        return None
    try:
        if s.startswith("0x") or s.startswith("0X"):
            return int(s, 16)
        return int(s, 10)
    except ValueError:
        return None


def parse_dumpifs_header(header_path: Path) -> Dict[str, Any]:
    """Парсит краткий заголовок из dumpifs -h."""
    info: Dict[str, Any] = {}

    if not header_path.exists():
        return info

    content = header_path.read_text(encoding="utf-8", errors="ignore")

    # Ищем версию QNX, machine type, endianness
    # Типичный формат: "QNX IFS, version 1, machine-type 0xb7, little endian"
    version_match = re.search(r"version\s+(\d+)", content, re.IGNORECASE)
    if version_match:
        info["qnx_version"] = int(version_match.group(1))

    machine_match = re.search(r"machine-type\s+0x([0-9a-fA-F]+)", content, re.IGNORECASE)
    if machine_match:
        info["machine_type"] = int(machine_match.group(1), 16)

    if "little endian" in content.lower():
        info["endianness"] = "little"
    elif "big endian" in content.lower():
        info["endianness"] = "big"

    # Ищем entry point (может быть в разных форматах)
    entry_patterns = [
        r"entry\s+point[:\s]+0x([0-9a-fA-F]+)",
        r"entry[:\s]+0x([0-9a-fA-F]+)",
        r"start\s+address[:\s]+0x([0-9a-fA-F]+)",
    ]
    for pattern in entry_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            info["entry_point"] = int(match.group(1), 16)
            break

    return info


def parse_dumpifs_full(full_path: Path) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    """Парсит полный вывод dumpifs и извлекает список сегментов."""
    segments: List[Dict[str, Any]] = []
    entry_point: Optional[int] = None

    if not full_path.exists():
        return segments, entry_point

    content = full_path.read_text(encoding="utf-8", errors="ignore")
    lines = content.splitlines()

    # dumpifs обычно выводит таблицу сегментов в формате:
    # Offset     Size      Target    Type    Name
    # 0x0000FA0  0x001000  0x40000000  startup  startup
    # или
    # File offset: 0xFA0, Size: 0x1000, Virtual addr: 0x40000000, Type: code

    current_segment: Optional[Dict[str, Any]] = None

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("---"):
            continue

        # Пытаемся найти entry point в тексте
        entry_match = re.search(r"entry\s+(?:point|address)[:\s]+0x([0-9a-fA-F]+)", line, re.IGNORECASE)
        if entry_match:
            entry_point = int(entry_match.group(1), 16)
            continue

        # Парсим строки с сегментами
        # Вариант 1: табличный формат с колонками
        # Offset     Size      Target    Type    Name
        parts = line.split()
        if len(parts) >= 3:
            # Пытаемся распарсить как таблицу
            file_offset = parse_hex_or_decimal(parts[0])
            size = None
            vaddr = None
            seg_type = None
            name = None

            # Ищем размер (второй hex-число)
            for i, part in enumerate(parts[1:], 1):
                parsed = parse_hex_or_decimal(part)
                if parsed is not None and size is None:
                    size = parsed
                    # Следующий элемент может быть адресом
                    if i + 1 < len(parts):
                        vaddr = parse_hex_or_decimal(parts[i + 1])
                    break

            # Если не нашли в табличном формате, пробуем паттерны
            if file_offset is None:
                # Вариант 2: "File offset: 0xFA0, Size: 0x1000, Virtual addr: 0x40000000"
                offset_match = re.search(r"offset[:\s]+0x([0-9a-fA-F]+)", line, re.IGNORECASE)
                if offset_match:
                    file_offset = int(offset_match.group(1), 16)

                size_match = re.search(r"size[:\s]+0x([0-9a-fA-F]+)", line, re.IGNORECASE)
                if size_match:
                    size = int(size_match.group(1), 16)

                vaddr_match = re.search(r"(?:virtual\s+)?addr(?:ess)?[:\s]+0x([0-9a-fA-F]+)", line, re.IGNORECASE)
                if vaddr_match:
                    vaddr = int(vaddr_match.group(1), 16)

            # Ищем тип сегмента
            type_keywords = ["code", "data", "startup", "lib", "script", "image", "ram", "rom"]
            for keyword in type_keywords:
                if keyword in line.lower():
                    seg_type = keyword
                    break

            # Ищем имя (обычно последнее слово или в кавычках)
            name_match = re.search(r'"([^"]+)"', line)
            if name_match:
                name = name_match.group(1)
            elif len(parts) > 0:
                # Последнее слово может быть именем
                last_part = parts[-1]
                if not last_part.startswith("0x") and parse_hex_or_decimal(last_part) is None:
                    name = last_part

            if file_offset is not None and size is not None:
                segment = {
                    "file_offset": file_offset,
                    "size": size,
                }
                if vaddr is not None:
                    segment["vaddr"] = vaddr
                if seg_type:
                    segment["type"] = seg_type
                if name:
                    segment["name"] = name

                segments.append(segment)
                continue

        # Альтернативный формат: строки вида "Segment N: offset=0x..., size=0x..., vaddr=0x..."
        segment_match = re.search(
            r"segment\s+\d+[:\s].*?offset[=:\s]+0x([0-9a-fA-F]+).*?size[=:\s]+0x([0-9a-fA-F]+).*?(?:vaddr|target)[=:\s]+0x([0-9a-fA-F]+)",
            line,
            re.IGNORECASE,
        )
        if segment_match:
            file_offset = int(segment_match.group(1), 16)
            size = int(segment_match.group(2), 16)
            vaddr = int(segment_match.group(3), 16)

            seg_type = None
            for keyword in type_keywords:
                if keyword in line.lower():
                    seg_type = keyword
                    break

            segment = {
                "file_offset": file_offset,
                "size": size,
                "vaddr": vaddr,
            }
            if seg_type:
                segment["type"] = seg_type

            segments.append(segment)

    return segments, entry_point


def find_segments_in_range(
    segments: List[Dict[str, Any]], start_addr: int, end_addr: int
) -> List[Dict[str, Any]]:
    """Находит сегменты, которые попадают в указанный диапазон адресов."""
    result = []
    for seg in segments:
        vaddr = seg.get("vaddr")
        if vaddr is None:
            continue
        size = seg.get("size", 0)
        seg_end = vaddr + size
        # Проверяем пересечение
        if not (seg_end <= start_addr or vaddr >= end_addr):
            result.append(seg)
    return result


def main():
    """Основная функция парсера."""
    script_dir = Path(__file__).parent
    repo_root = script_dir.parent.parent.parent

    analysis_dir = repo_root / "Development" / "Chery_Emulator" / "analysis" / "qnx_ifs"

    header_path = analysis_dir / "ifs_dump_header.txt"
    full_path = analysis_dir / "ifs_dump_full.txt"
    output_path = analysis_dir / "ifs_layout.json"

    print(f"[parse_ifs_map] Reading dumpifs output from:")
    print(f"  Header: {header_path}")
    print(f"  Full:   {full_path}")

    # Парсим заголовок
    header_info = parse_dumpifs_header(header_path)
    print(f"[parse_ifs_map] Header info: {header_info}")

    # Парсим полный дамп
    segments, entry_from_full = parse_dumpifs_full(full_path)
    print(f"[parse_ifs_map] Found {len(segments)} segments")

    # Объединяем entry point (из заголовка или из полного дампа)
    entry_point = header_info.get("entry_point") or entry_from_full

    # Ищем сегменты в области 0x40100000 (включая 0x40101800)
    target_range_segments = find_segments_in_range(segments, 0x40100000, 0x40200000)
    print(f"[parse_ifs_map] Segments in range 0x40100000-0x40200000: {len(target_range_segments)}")

    # Формируем итоговую структуру
    layout = {
        "qnx_version": header_info.get("qnx_version"),
        "machine_type": header_info.get("machine_type"),
        "endianness": header_info.get("endianness"),
        "entry_point": entry_point,
        "segments": segments,
        "target_range_segments": target_range_segments,  # Сегменты в области 0x40100000+
    }

    # Сохраняем в JSON
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2, ensure_ascii=False)

    print(f"[parse_ifs_map] Layout saved to: {output_path}")
    print(f"[parse_ifs_map] Entry point: {hex(entry_point) if entry_point else 'not found'}")

    if target_range_segments:
        print(f"[parse_ifs_map] Segments covering 0x40101800:")
        for seg in target_range_segments:
            vaddr = seg.get("vaddr", 0)
            size = seg.get("size", 0)
            name = seg.get("name", "unknown")
            print(f"  {hex(vaddr)}-{hex(vaddr + size)} ({name})")

    return 0


if __name__ == "__main__":
    sys.exit(main())

