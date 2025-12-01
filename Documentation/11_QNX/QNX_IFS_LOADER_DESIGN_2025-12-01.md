## Проектирование IFS-лоадера для QEMU

### Цель

Реализовать минимальный IFS-лоадер внутри форка QEMU, который:
1. Разбирает заголовок QNX IFS из RAM (по адресу 0x40000000)
2. Копирует/распаковывает сегменты в их целевые адреса памяти
3. Выставляет корректный entry point для гипервизора
4. Устраняет петлю `Undefined Instruction` и позволяет QNX перейти к нормальному бут-логу

### Архитектура

#### 1. Источник данных: `ifs_layout.json`

IFS-лоадер опирается на структурированные данные из `parse_ifs_map.py`:
- Список сегментов с `file_offset`, `size`, `vaddr`
- Entry point гипервизора
- Типы сегментов (code/data/startup)

**Важно:** На первом этапе структура сегментов может быть зашита в код как константа (вручную переписана из JSON). В дальнейшем можно автоматизировать генерацию C-кода из JSON.

#### 2. Размещение кода

**Вариант A (рекомендуется):** Отдельный модуль `hw/arm/qnx_ifs_loader.c`

Преимущества:
- Чистое разделение ответственности
- Легко тестировать и отлаживать
- Не засоряет `virt.c`

API:
```c
typedef struct {
    uint64_t file_offset;  // Смещение в IFS-файле
    uint64_t size;         // Размер сегмента
    uint64_t vaddr;        // Целевой виртуальный адрес
    const char *type;      // Тип: "code", "data", "startup"
    const char *name;      // Имя сегмента (для отладки)
} IFSegment;

typedef struct {
    uint64_t entry_point;
    IFSegment *segments;
    size_t num_segments;
} IFSLayout;

/**
 * Загружает сегменты IFS из RAM-копии в их целевые адреса.
 *
 * @param ifs_ram_base Адрес начала IFS в RAM (обычно 0x40000000)
 * @param layout Структура с сегментами и entry point
 * @param as AddressSpace для записи в гостевую память
 * @param errp Ошибка при неудаче
 * @return true если успешно, false при ошибке
 */
bool qnx_ifs_load_segments(hwaddr ifs_ram_base,
                           const IFSLayout *layout,
                           AddressSpace *as,
                           Error **errp);
```

**Вариант B:** Встроить в `hw/arm/virt.c` в `virt_firmware_init()`

Недостатки:
- Усложняет `virt.c`
- Сложнее поддерживать

#### 3. Алгоритм работы

1. **Проверка наличия IFS в RAM:**
   - Проверяем магию IFS по адресу `ifs_ram_base + 0xFA0`: `0xEDFE0DD0`
   - Если магия не совпадает → ошибка

2. **Копирование сегментов:**
   - Для каждого сегмента из `layout->segments`:
     - Читаем данные из `ifs_ram_base + segment.file_offset`
     - Записываем в гостевую память по адресу `segment.vaddr`
     - Размер: `segment.size`
   - Используем `address_space_write()` для записи в гостевую память

3. **Обработка типов сегментов:**
   - `code` / `startup`: просто копируем
   - `data`: копируем (возможно, требуется инициализация нулями для BSS, но это на втором этапе)
   - Если сегмент сжат (определяется по сигнатурам) → распаковка (пока не реализуем)

4. **Обновление entry point:**
   - После загрузки всех сегментов возвращаем `layout->entry_point`
   - Этот адрес будет использован для `info->entry` в `arm_setup_firmware_boot()`

#### 4. Интеграция в QEMU

**Место вызова:** В `hw/arm/virt.c`, функция `virt_firmware_init()`, после копирования IFS в RAM:

```c
if (strstr(bios_name, "hypervisor-ifs-rcar_h3-graphics.bin") != NULL) {
    // ... существующий код копирования IFS в RAM ...

    // НОВОЕ: Загружаем сегменты IFS
    AddressSpace *as = arm_boot_address_space(first_cpu, NULL);
    IFSLayout layout = qnx_ifs_get_layout(); // Получаем layout (пока константа)

    Error *err = NULL;
    if (!qnx_ifs_load_segments(ram_base, &layout, as, &err)) {
        error_report("Failed to load QNX IFS segments: %s", error_get_pretty(err));
        error_free(err);
        // Не падаем, но логируем ошибку
    }

    // Entry point будет обновлён через arm_setup_firmware_boot()
    // после вызова qnx_ifs_load_segments()
}
```

**Обновление entry point:** В `hw/arm/boot.c`, функция `arm_setup_firmware_boot()`:

```c
// После определения info->entry = info->loader_start для firmware-boot:
if (!info->is_linux && strstr(bios_name, "hypervisor-ifs") != NULL) {
    // Пытаемся получить реальный entry из IFS-лоадера
    uint64_t ifs_entry = qnx_ifs_get_entry_point();
    if (ifs_entry != 0) {
        info->entry = ifs_entry;
    }
}
```

**Альтернативный подход:** IFS-лоадер может напрямую обновлять `info->entry` через глобальную переменную или callback. Но лучше через явный API.

#### 5. Ограничения и допущения

- **На первом этапе:** Layout сегментов зашит в код как константа (из `ifs_layout.json`)
- **Распаковка:** Не реализуем на первом этапе (предполагаем, что сегменты не сжаты)
- **BSS инициализация:** Не реализуем на первом этапе (предполагаем, что data-сегменты уже инициализированы)
- **Валидация:** Минимальная (проверка магии IFS, проверка границ памяти)

#### 6. Отладка

- Логирование через `error_report()` / `warn_report()` для ключевых шагов
- В QEMU monitor можно проверить содержимое памяти по целевым адресам:
  - `xp /16xw 0x40101800` - проверить, что код скопирован
  - `info registers` - проверить PC после загрузки

#### 7. Тестирование

1. Запустить QNX VM через `core/qnx_vm.py`
2. Проверить логи: нет ли ошибок загрузки сегментов
3. Проверить QEMU monitor: CPU должен уйти на новый entry point (не 0x40101800, а реальный entry из layout)
4. Проверить, что петля `Undefined Instruction` исчезла
5. Проверить VNC 5901: появляется ли кластер QNX

---

### Следующие шаги после реализации

1. Автоматизировать генерацию C-кода из `ifs_layout.json`
2. Добавить поддержку сжатых сегментов (если обнаружатся)
3. Добавить инициализацию BSS-секций
4. Оптимизировать: копировать только необходимые сегменты (не все подряд)

