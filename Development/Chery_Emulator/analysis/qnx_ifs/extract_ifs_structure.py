#!/usr/bin/env python3
"""
Альтернативный экстрактор структуры IFS без dumpifs.

Читает IFS файл напрямую и пытается извлечь базовую структуру сегментов
на основе известных смещений и паттернов.
"""

import struct
import sys
import json
from pathlib import Path

QNX_IFS_MAGIC = 0xEDFE0DD0
IFS_HEADER_OFFSET = 0xFA0

def read_ifs_file(ifs_path):
    """Читает IFS файл и возвращает данные."""
    with open(ifs_path, 'rb') as f:
        return f.read()

def parse_ifs_header(data):
    """Парсит заголовок IFS по смещению 0xFA0."""
    if len(data) < IFS_HEADER_OFFSET + 16:
        return None
    
    offset = IFS_HEADER_OFFSET
    # Читаем данные (магия может появиться только после обработки загрузчиком)
    # +0x0: какие-то данные
    # +0x4: возможно размер или версия
    # +0x8: возможно базовый адрес
    # +0xC: адрес перехода (entry point) - это точно известно из документации
    field0 = struct.unpack('<I', data[offset:offset+4])[0]
    field1 = struct.unpack('<I', data[offset+4:offset+8])[0]
    field2 = struct.unpack('<I', data[offset+8:offset+12])[0]
    entry_candidate = struct.unpack('<I', data[offset+12:offset+16])[0]
    
    print(f"IFS Header at 0x{offset:X}:")
    print(f"  Field +0x0: 0x{field0:08X}")
    print(f"  Field +0x4: 0x{field1:08X}")
    print(f"  Field +0x8: 0x{field2:08X}")
    print(f"  Field +0xC (entry point): 0x{entry_candidate:08X}")
    
    # Проверяем, что entry point разумный (в области 0x40100000+)
    if entry_candidate < 0x40100000 or entry_candidate > 0x50000000:
        print(f"Warning: Entry point 0x{entry_candidate:08X} seems unusual, using default 0x40101800")
        entry_candidate = 0x40101800
    
    return {
        'header_offset': offset,
        'entry_candidate': entry_candidate,
    }

def find_elf_files(data):
    """Находит ELF файлы в данных по магическому числу."""
    elf_magic = b'\x7fELF'
    elf_files = []
    
    offset = 0
    while True:
        offset = data.find(elf_magic, offset)
        if offset == -1:
            break
        
        # Проверяем, что это действительно ELF (читаем заголовок)
        if offset + 16 < len(data):
            ei_class = data[offset + 4]  # EI_CLASS
            ei_data = data[offset + 5]   # EI_DATA
            e_type = struct.unpack('<H', data[offset + 16:offset + 18])[0] if ei_data == 1 else struct.unpack('>H', data[offset + 16:offset + 18])[0]
            
            # ELF64 = 2, ELF32 = 1
            if ei_class in (1, 2):
                elf_files.append({
                    'file_offset': offset,
                    'type': 'ELF64' if ei_class == 2 else 'ELF32',
                    'endian': 'little' if ei_data == 1 else 'big',
                })
        
        offset += 1
    
    return elf_files

def estimate_segment_size(data, start_offset, max_size=1024*1024):
    """Оценивает размер сегмента до следующего известного блока."""
    # Ищем следующие паттерны:
    # - ELF magic
    # - Конец данных (нули)
    # - Известные смещения
    
    end = min(start_offset + max_size, len(data))
    
    # Ищем следующий ELF
    next_elf = data.find(b'\x7fELF', start_offset + 1)
    if next_elf != -1 and next_elf < end:
        end = next_elf
    
    # Ищем конец данных (большой блок нулей)
    for i in range(start_offset + 1, min(start_offset + max_size, len(data) - 16)):
        if data[i:i+16] == b'\x00' * 16:
            # Проверяем, что это действительно конец (следующие 1KB тоже нули)
            if i + 1024 < len(data) and data[i:i+1024] == b'\x00' * 1024:
                end = min(end, i)
                break
    
    return end - start_offset

def create_minimal_layout(data, header_info):
    """Создаёт минимальный layout на основе доступных данных."""
    segments = []
    
    # Сегмент 1: Заголовок IFS (0xFA0 - начало данных)
    # Копируем заголовок в RAM по базовому адресу
    segments.append({
        'file_offset': 0xFA0,
        'size': 0x1000,  # Первый килобайт заголовка
        'vaddr': 0x40000000,  # Базовый адрес RAM
        'type': 'header',
        'name': 'ifs_header'
    })
    
    # Сегмент 2: Область вокруг entry point (0x40101800)
    # Из документации известно, что трамплин прыгает на 0x40101800
    entry_addr = header_info.get('entry_candidate', 0x40101800)
    
    # Ищем данные, которые должны быть по этому адресу
    # Из hexdump видно, что по 0x101800 в файле есть данные (f3f3f3f3...)
    entry_file_offset = 0x101800
    
    if entry_file_offset < len(data):
        # Оцениваем размер сегмента
        seg_size = estimate_segment_size(data, entry_file_offset, 1024*1024)
        
        segments.append({
            'file_offset': entry_file_offset,
            'size': seg_size,
            'vaddr': entry_addr,
            'type': 'code',
            'name': 'hypervisor_entry'
        })
    
    # Сегмент 3: Первые ELF файлы (если они есть)
    elf_files = find_elf_files(data)
    for i, elf in enumerate(elf_files[:5]):  # Первые 5 ELF
        if elf['file_offset'] < IFS_HEADER_OFFSET:
            continue  # Пропускаем трамплин
        
        # Оцениваем размер ELF (читаем заголовок)
        elf_size = estimate_segment_size(data, elf['file_offset'], 10*1024*1024)
        
        # Пытаемся определить целевой адрес
        # Для простоты размещаем их последовательно после entry
        vaddr = entry_addr + (i + 1) * 0x100000  # Каждый следующий на +1MB
        
        segments.append({
            'file_offset': elf['file_offset'],
            'size': elf_size,
            'vaddr': vaddr,
            'type': 'code',
            'name': f'elf_{i+1}'
        })
    
    return segments

def main():
    # Скрипт находится в Development/Chery_Emulator/analysis/qnx_ifs/
    # Структура: Development/Chery_Emulator/analysis/qnx_ifs/extract_ifs_structure.py
    # Нужно подняться на 3 уровня: qnx_ifs -> analysis -> Chery_Emulator
    script_dir = Path(__file__).parent
    chery_emulator_dir = script_dir.parent.parent  # Development/Chery_Emulator
    ifs_file = chery_emulator_dir / "qemu_g6sh" / "hypervisor-ifs-rcar_h3-graphics.bin"
    
    if not ifs_file.exists():
        print(f"Error: IFS file not found: {ifs_file}")
        return 1
    
    print(f"Reading IFS file: {ifs_file}")
    data = read_ifs_file(ifs_file)
    print(f"File size: {len(data)} bytes ({len(data) / 1024 / 1024:.2f} MB)")
    
    # Парсим заголовок
    header_info = parse_ifs_header(data)
    if not header_info:
        print("Error: Failed to parse IFS header")
        return 1
    
    # Создаём минимальный layout
    segments = create_minimal_layout(data, header_info)
    
    # Entry point
    entry_point = header_info.get('entry_candidate', 0x40101800)
    
    # Формируем layout
    layout = {
        'qnx_version': 1,
        'machine_type': 0xb7,  # Из binwalk
        'endianness': 'little',
        'entry_point': entry_point,
        'segments': segments,
        'note': 'Minimal layout extracted without dumpifs. May need refinement with actual dumpifs output.',
    }
    
    # Сохраняем
    output_path = chery_emulator_dir / "analysis" / "qnx_ifs" / "ifs_layout.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with output_path.open('w') as f:
        json.dump(layout, f, indent=2)
    
    print(f"\nLayout saved to: {output_path}")
    print(f"Entry point: 0x{entry_point:08X}")
    print(f"Segments: {len(segments)}")
    for seg in segments:
        print(f"  - {seg['name']}: 0x{seg['file_offset']:08X} -> 0x{seg['vaddr']:08X} (size: 0x{seg['size']:X})")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

