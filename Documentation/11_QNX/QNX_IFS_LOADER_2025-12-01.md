## QNX IFS Loader: Полная документация (2025-12-01)

### Статус: ✅ Реализовано и готово к тестированию

Реализован и интегрирован IFS-лоадер для QNX hypervisor в форке QEMU. Лоадер разбирает структуру IFS и копирует сегменты в их целевые адреса памяти.

---

## Архитектура и реализация

### Компоненты

1. **IFS-лоадер в QEMU** (`qnx_ifs_loader.c/h`)
   - Парсит заголовок IFS из RAM (по адресу 0x40000000)
   - Копирует сегменты в целевые адреса памяти
   - Обновляет entry point для гипервизора
   - Интегрирован в `hw/arm/boot.c`

2. **Инструменты анализа**
   - `extract_ifs_structure.py` - извлечение структуры без dumpifs
   - `parse_ifs_map.py` - парсер результатов dumpifs
   - `generate_loader_code.py` - автогенератор C-кода из JSON
   - `install_and_analyze.sh` - автоматизированный скрипт

3. **Структура сегментов**
   - Entry point: `0x40101800`
   - 7 сегментов (заголовок + entry область + 5 ELF файлов)
   - Сохранено в `ifs_layout.json`

### Интеграция

- `hw/arm/boot.c` - вызов лоадера при firmware-boot
- `hw/arm/meson.build` - добавлен в сборку
- Entry point обновляется автоматически

---

## Использование

### Текущий layout (без dumpifs)

Структура извлечена альтернативным методом. Для точного анализа рекомендуется установить QNX SDK и перегенерировать через `dumpifs`.

### Установка QNX SDK (опционально)

1. Скачать QNX SDP с https://www.qnx.com/download/
2. Распаковать в `/opt/qnx710`
3. Смонтировать в контейнер:
   ```bash
   docker stop qnx-ifs-env && docker rm qnx-ifs-env
   docker run -dit --name qnx-ifs-env \
     -v "$(pwd)/Development/Chery_Emulator":/workspace \
     -v /opt/qnx710:/opt/qnx710:ro \
     -w /workspace ubuntu:22.04 bash
   ```
4. Запустить анализ:
   ```bash
   QNX_SDK_MOUNT=/opt/qnx710 Development/Chery_Emulator/analysis/qnx_ifs/install_and_analyze.sh
   ```
5. Перегенерировать код:
   ```bash
   python3 Development/Chery_Emulator/analysis/qnx_ifs/generate_loader_code.py
   ```

### Тестирование

1. Пересобрать QEMU
2. Запустить QNX VM через `core/qnx_vm.py`
3. Проверить логи: нет ли петли `Undefined Instruction`
4. Проверить QEMU monitor: PC должен быть на entry point `0x40101800`

---

## Payload образы

**Важно:** Payload образы (`Development/Chery_Emulator/payload/`) не включены в репозиторий из-за размера (~67GB).

**Если образов нет в нужном пути**, их необходимо распаковать из архивов обновлений:
- Архивы находятся в `firmware/T18FL3_*/` (не трогаем архивы - они остаются как есть)
- Используйте скрипты из `Scripts/emulator/` для распаковки образов
- После распаковки образы должны появиться в `Development/Chery_Emulator/payload/`

---

## Ожидаемый результат

После успешной загрузки:
- ✅ Нет петли `Undefined Instruction` в логах
- ✅ CPU переходит на entry point `0x40101800`
- ✅ Сегменты скопированы в целевые адреса
- ✅ QNX начинает нормальный бут-лог
- ✅ На VNC (порт 5901) появляется кластер QNX (если есть графика)

---

## Отладка

**Если лоадер не вызывается:**
- Проверьте логи на наличие "QNX IFS: Loading segments..."
- Убедитесь, что `ifs_layout->num_segments > 0` и `entry_point != 0`

**Если сегменты не копируются:**
- Проверьте магию IFS: `xp /1xw 0x40000FA0` (должно быть `0xEDFE0DD0`)
- Проверьте содержимое памяти по целевым адресам

**Если entry point не обновляется:**
- Проверьте, что `qnx_ifs_load_segments()` возвращает `true`
- Проверьте значение `info->entry` в логах

---

## Файлы

**Анализ:**
- `analysis/qnx_ifs/extract_ifs_structure.py` - альтернативный экстрактор
- `analysis/qnx_ifs/parse_ifs_map.py` - парсер dumpifs
- `analysis/qnx_ifs/generate_loader_code.py` - генератор C-кода
- `analysis/qnx_ifs/install_and_analyze.sh` - автоматизированный скрипт
- `analysis/qnx_ifs/ifs_layout.json` - структура сегментов

**QEMU:**
- `qemu_scif_fork/qemu-src/hw/arm/qnx_ifs_loader.c` - реализация (автогенерированный)
- `qemu_scif_fork/qemu-src/hw/arm/qnx_ifs_loader.h` - заголовочный файл
- `qemu_scif_fork/qemu-src/hw/arm/boot.c` - интеграция
- `qemu_scif_fork/qemu-src/hw/arm/meson.build` - сборка

---

## История изменений

- **2025-12-01**: Реализован IFS-лоадер, интеграция в QEMU, автогенерация кода

