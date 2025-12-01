## Реализация IFS-лоадера для QNX в QEMU

### Статус: Реализовано (2025-12-01)

Реализован минимальный IFS-лоадер для QNX hypervisor IFS в форке QEMU. Лоадер разбирает структуру IFS и копирует сегменты в их целевые адреса памяти.

---

### Реализованные компоненты

#### 1. Docker-скрипт для анализа IFS (`analyze_ifs_docker.sh`)

**Расположение:** `Development/Chery_Emulator/analysis/qnx_ifs/analyze_ifs_docker.sh`

**Изменения:**
- Добавлена поддержка монтирования QNX SDK в контейнер через переменные окружения:
  - `QNX_SDK_MOUNT` - путь к SDK, смонтированному в контейнер
  - `QNX_SDK_PATH` - путь к SDK внутри контейнера
- Улучшена обработка ошибок и инструкции по установке QNX SDK

**Использование:**
```bash
# С монтированием SDK
QNX_SDK_MOUNT=/opt/qnx710 ./analyze_ifs_docker.sh

# Или если SDK уже внутри контейнера
QNX_SDK_PATH=/opt/qnx710 ./analyze_ifs_docker.sh
```

**Инструкции:** См. `Development/Chery_Emulator/analysis/qnx_ifs/README_QNX_SDK.md`

---

#### 2. Парсер результатов dumpifs (`parse_ifs_map.py`)

**Расположение:** `Development/Chery_Emulator/analysis/qnx_ifs/parse_ifs_map.py`

**Функциональность:**
- Парсит `ifs_dump_header.txt` и `ifs_dump_full.txt` (вывод `dumpifs`)
- Извлекает:
  - Версию QNX, machine type, endianness
  - Entry point гипервизора
  - Список сегментов с `file_offset`, `size`, `vaddr`, `type`, `name`
- Находит сегменты в области `0x40100000-0x40200000` (включая `0x40101800`)
- Сохраняет результат в JSON: `analysis/qnx_ifs/ifs_layout.json`

**Использование:**
```bash
cd Development/Chery_Emulator/analysis/qnx_ifs
python3 parse_ifs_map.py
```

**Формат выходного JSON:**
```json
{
  "qnx_version": 1,
  "machine_type": 183,
  "endianness": "little",
  "entry_point": 0x40101800,
  "segments": [
    {
      "file_offset": 0xFA0,
      "size": 0x1000,
      "vaddr": 0x40000000,
      "type": "startup",
      "name": "startup"
    },
    ...
  ],
  "target_range_segments": [...]
}
```

---

#### 3. IFS-лоадер в QEMU

**Файлы:**
- `hw/arm/qnx_ifs_loader.h` - заголовочный файл с API
- `hw/arm/qnx_ifs_loader.c` - реализация лоадера
- Интеграция в `hw/arm/boot.c` и `hw/arm/meson.build`

**API:**
```c
// Получить layout IFS (пока зашит в код, позже из JSON)
const IFSLayout *qnx_ifs_get_layout(void);

// Загрузить сегменты из RAM-копии IFS в целевые адреса
bool qnx_ifs_load_segments(hwaddr ifs_ram_base,
                           const IFSLayout *layout,
                           AddressSpace *as,
                           Error **errp);

// Получить entry point
uint64_t qnx_ifs_get_entry_point(void);
```

**Алгоритм работы:**
1. Проверяет магию IFS (`0xEDFE0DD0`) по адресу `ifs_ram_base + 0xFA0`
2. Для каждого сегмента из layout:
   - Читает данные из `ifs_ram_base + segment.file_offset`
   - Записывает в гостевую память по адресу `segment.vaddr`
3. Обновляет `info->entry` на реальный entry point из layout

**Интеграция:**
- Вызывается в `arm_setup_firmware_boot()` для firmware-boot режима
- Работает после того, как IFS уже скопирован в RAM через `virt_firmware_init()`
- Обновляет entry point перед первым ресетом CPU

---

### Текущее состояние

#### ✅ Реализовано:
- Docker-скрипт с поддержкой QNX SDK
- Парсер результатов dumpifs
- Структура IFS-лоадера в QEMU
- Интеграция в boot.c

#### ⚠️ Требует заполнения:
- **Layout сегментов в `qnx_ifs_loader.c`** - сейчас пустой массив
- После получения `ifs_layout.json` через `dumpifs` и `parse_ifs_map.py`, нужно вручную скопировать структуру сегментов в `qnx_ifs_loader.c`

#### 📋 Следующие шаги:

1. **Установить QNX SDK и получить dumpifs:**
   ```bash
   # См. README_QNX_SDK.md для инструкций
   QNX_SDK_MOUNT=/opt/qnx710 ./analyze_ifs_docker.sh
   ```

2. **Запустить парсер:**
   ```bash
   python3 parse_ifs_map.py
   ```

3. **Заполнить layout в `qnx_ifs_loader.c`:**
   - Открыть `analysis/qnx_ifs/ifs_layout.json`
   - Скопировать сегменты в массив `qnx_ifs_segments[]`
   - Установить `entry_point` и `num_segments` в `qnx_ifs_layout`

4. **Пересобрать QEMU:**
   ```bash
   cd Development/Chery_Emulator/qemu_scif_fork/qemu-src
   # Следовать инструкциям сборки форка
   ```

5. **Протестировать:**
   ```bash
   # Запустить QNX VM
   python3 core/qnx_vm.py

   # Проверить логи:
   # - logs/qnx_qemu_debug.log - нет ли ошибок загрузки
   # - logs/qnx_qemu_stdout.log - сообщения IFS-лоадера

   # Проверить QEMU monitor:
   # (qemu) info registers  # PC должен быть на новом entry point
   # (qemu) xp /16xw 0x40101800  # Проверить, что код скопирован
   ```

---

### Ограничения текущей реализации

1. **Layout зашит в код:** На первом этапе структура сегментов должна быть вручную скопирована из JSON в C-код. В будущем можно автоматизировать генерацию C-кода из JSON.

2. **Нет распаковки:** Предполагается, что сегменты не сжаты. Если обнаружатся сжатые сегменты, потребуется добавить поддержку распаковки.

3. **Нет BSS инициализации:** Data-сегменты предполагаются уже инициализированными. Если потребуется инициализация нулями, нужно добавить.

4. **Минимальная валидация:** Проверяется только магия IFS. Можно добавить больше проверок (границы памяти, перекрытия сегментов).

---

### Документация

- **Проектирование:** `Documentation/11_QNX/QNX_IFS_LOADER_DESIGN_2025-12-01.md`
- **Текущий статус QNX boot:** `Documentation/11_QNX/QNX_IFS_QEMU_BOOT_2025-12-01.md`
- **Инструкции по QNX SDK:** `Development/Chery_Emulator/analysis/qnx_ifs/README_QNX_SDK.md`

---

### Отладка

**Логирование:**
- IFS-лоадер использует `error_report()` для вывода сообщений
- Успешная загрузка сегментов логируется с адресами и размерами
- Ошибки логируются с описанием проблемы

**Проверка через QEMU monitor:**
```bash
# Подключиться к monitor
telnet localhost 5559

# Проверить регистры CPU
(qemu) info registers

# Проверить содержимое памяти по целевым адресам
(qemu) xp /16xw 0x40101800
(qemu) xp /16xw 0x40000000

# Проверить магию IFS
(qemu) xp /1xw 0x40000FA0  # Должно быть 0xEDFE0DD0
```

---

### Известные проблемы

- **Layout пустой:** До получения реальных данных из `dumpifs` лоадер не будет работать (массив сегментов пуст)
- **Entry point = 0:** До заполнения layout entry point остаётся 0, что приведёт к использованию дефолтного `loader_start`

---

**Следующий этап:** После получения `ifs_layout.json` заполнить структуру сегментов в `qnx_ifs_loader.c` и протестировать загрузку QNX.

