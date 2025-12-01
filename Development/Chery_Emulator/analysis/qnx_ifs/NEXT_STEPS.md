# Следующие шаги для завершения IFS-лоадера

## Текущий статус

✅ Реализовано:
- Docker-скрипт для анализа IFS с поддержкой QNX SDK
- Парсер результатов dumpifs (`parse_ifs_map.py`)
- Структура IFS-лоадера в QEMU (`qnx_ifs_loader.c/h`)
- Интеграция в `boot.c` и `meson.build`

⚠️ Требуется:
- Получить структуру сегментов через `dumpifs`
- Заполнить layout в `qnx_ifs_loader.c`

---

## Пошаговая инструкция

### Шаг 1: Установить QNX SDK

См. подробные инструкции в `README_QNX_SDK.md`.

**Кратко:**
1. Скачайте QNX SDP 7.1+ с сайта QNX
2. Распакуйте в `/opt/qnx710` (или другой путь)
3. Создайте/обновите контейнер с монтированием SDK:
   ```bash
   docker stop qnx-ifs-env 2>/dev/null || true
   docker rm qnx-ifs-env 2>/dev/null || true
   docker run -dit --name qnx-ifs-env \
     -v "$(pwd)/Development/Chery_Emulator":/workspace \
     -v /opt/qnx710:/opt/qnx710:ro \
     -w /workspace \
     ubuntu:22.04 bash
   ```

### Шаг 2: Запустить анализ IFS

```bash
cd Development/Chery_Emulator/analysis/qnx_ifs
QNX_SDK_MOUNT=/opt/qnx710 ./analyze_ifs_docker.sh
```

Это создаст:
- `ifs_dump_header.txt` - краткий заголовок
- `ifs_dump_full.txt` - полная раскладка сегментов

### Шаг 3: Запустить парсер

```bash
python3 parse_ifs_map.py
```

Это создаст `ifs_layout.json` с структурой сегментов.

### Шаг 4: Заполнить layout в коде

Откройте `ifs_layout.json` и скопируйте структуру сегментов в `qnx_ifs_loader.c`:

1. **Откройте файл:**
   ```
   Development/Chery_Emulator/qemu_scif_fork/qemu-src/hw/arm/qnx_ifs_loader.c
   ```

2. **Найдите массив `qnx_ifs_segments[]`** (строка ~20)

3. **Скопируйте сегменты из JSON:**
   ```c
   static const IFSegment qnx_ifs_segments[] = {
       {
           .file_offset = 0xFA0,        // из JSON: "file_offset"
           .size = 0x1000,               // из JSON: "size"
           .vaddr = 0x40000000,          // из JSON: "vaddr"
           .type = "startup",            // из JSON: "type"
           .name = "startup"             // из JSON: "name"
       },
       // ... остальные сегменты
   };
   ```

4. **Обновите `qnx_ifs_layout`:**
   ```c
   static const IFSLayout qnx_ifs_layout = {
       .entry_point = 0x40101800,        // из JSON: "entry_point"
       .segments = qnx_ifs_segments,
       .num_segments = 42,                // количество сегментов в массиве
   };
   ```

### Шаг 5: Пересобрать QEMU

```bash
cd Development/Chery_Emulator/qemu_scif_fork/qemu-src
# Следуйте инструкциям сборки форка
# Обычно:
#   ./configure --target-list=aarch64-softmmu
#   make -j$(nproc)
```

### Шаг 6: Протестировать

```bash
# Запустить QNX VM
cd Development/Chery_Emulator
python3 -c "from core.qnx_vm import qnx_vm_manager; qnx_vm_manager.start()"

# Или через основной скрипт
python3 main.py  # если есть поддержка QNX режима
```

**Проверка:**
1. **Логи:**
   ```bash
   tail -f logs/qnx_qemu_stdout.log | grep "QNX IFS"
   tail -f logs/qnx_qemu_debug.log
   ```

2. **QEMU monitor:**
   ```bash
   telnet localhost 5559
   (qemu) info registers  # PC должен быть на entry_point из layout
   (qemu) xp /16xw 0x40101800  # Проверить, что код скопирован
   ```

3. **VNC (кластер QNX):**
   ```bash
   open vnc://localhost:5901
   # или
   vncviewer localhost:5901
   ```

---

## Ожидаемый результат

После успешной загрузки:
- ✅ Нет петли `Undefined Instruction` в логах
- ✅ CPU переходит на реальный entry point (не `0x40101800`, а из layout)
- ✅ QNX начинает нормальный бут-лог
- ✅ На VNC появляется кластер QNX (если есть графика)

---

## Отладка

**Если лоадер не вызывается:**
- Проверьте, что `ifs_layout->num_segments > 0` и `entry_point != 0`
- Проверьте логи на наличие сообщений "QNX IFS: Loading ..."

**Если сегменты не копируются:**
- Проверьте магию IFS: `xp /1xw 0x40000FA0` должно быть `0xEDFE0DD0`
- Проверьте, что IFS скопирован в RAM: `xp /16xw 0x40000000`

**Если entry point не обновляется:**
- Проверьте, что `qnx_ifs_load_segments()` возвращает `true`
- Проверьте значение `info->entry` в логах

---

## Автоматизация (будущее)

В будущем можно автоматизировать генерацию C-кода из JSON:
- Скрипт `generate_ifs_loader_code.py`, который читает `ifs_layout.json`
- Генерирует `qnx_ifs_loader.c` с заполненным layout
- Интегрируется в процесс сборки QEMU

Пока что достаточно ручного копирования структуры.

