# Проблема распаковки LZ4 ядра

## Проблема

Ядро Android сжато в формате LZ4 (legacy format, используемый Linux kernel). QEMU загружает сжатое ядро в память, и CPU пытается выполнить сжатые данные, что приводит к ошибке "Undefined Instruction" на адресе 0x200.

## Текущее состояние

### Что работает:
- ✅ QEMU успешно парсит boot.img
- ✅ Kernel загружается на правильный адрес (0x48080000)
- ✅ Ramdisk загружается на правильный адрес (0x4a180000)
- ✅ Проверка LZ4 magic работает (04 22 4D 18)

### Что не работает:
- ❌ Распаковка LZ4 не работает
- ❌ Ядро загружается в сжатом виде
- ❌ CPU пытается выполнить сжатые данные → "Undefined Instruction"

## Анализ проблемы

### Формат сжатия:
- Ядро использует **legacy LZ4 format** (Linux kernel compression)
- Magic bytes: `04 22 4D 18` (0x184D2204 little-endian)
- Размер сжатого ядра: 9098310 bytes
- Размер распакованного ядра: ~19MB (19916808 bytes)

### Попытки решения:

1. **Команда lz4 -d -l** - не работает с legacy форматом
2. **Python lz4.frame.decompress** - работает, но только для LZ4F frame format
3. **Python boot_extractor.decompress_lz4** - работает! (успешно распаковывает kernel)

### Текущий код в QEMU:

Код пытается использовать Python boot_extractor, но:
- Путь к модулю может быть неправильным
- Проверка `is_lz4_compressed` может не срабатывать
- Код может не доходить до распаковки

## Решение

### Вариант 1: Исправить Python скрипт в QEMU

Использовать правильный путь к boot_extractor и убедиться, что проверка LZ4 срабатывает.

### Вариант 2: Использовать встроенную библиотеку LZ4

Если возможно, добавить встроенную поддержку legacy LZ4 формата в QEMU.

### Вариант 3: Предварительная распаковка

Распаковать kernel заранее и использовать распакованный kernel вместо boot.img.

## Следующие шаги

1. ✅ Исправить проверку `is_lz4_compressed` - должна срабатывать для magic `04 22 4D 18`
2. ✅ Исправить Python скрипт - использовать правильный путь к boot_extractor
3. ✅ Пересобрать QEMU и проверить работу
4. ⏳ Если не работает - использовать предварительную распаковку

## Команды для проверки

```bash
# Проверить, что kernel сжат LZ4
hexdump -C payload/boot_extracted/kernel | head -1
# Должно быть: 04 22 4d 18

# Распаковать kernel вручную
python3 -c "from core.boot_extractor import decompress_lz4; import pathlib; decompress_lz4(pathlib.Path('payload/boot_extracted/kernel'), pathlib.Path('/tmp/kernel_decompressed')); print('OK')"

# Проверить размер распакованного kernel
ls -lh /tmp/kernel_decompressed
# Должно быть ~19MB
```

## Связанные файлы

- `qemu_g6sh/qemu-src/hw/arm/android_bootimg.c` - код распаковки LZ4
- `core/boot_extractor.py` - Python функция распаковки (работает!)
- `payload/boot_extracted/kernel` - сжатый kernel

---

**Дата:** 2025-11-30
**Статус:** В процессе исправления

