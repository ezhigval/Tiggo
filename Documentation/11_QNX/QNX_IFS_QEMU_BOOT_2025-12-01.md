## QNX IFS → QEMU: текущее состояние (2025‑12‑01)

### 1. Что мы сейчас эмулируем

- **Гость**: `hypervisor-ifs-rcar_h3-graphics.bin` (QNX Hypervisor IFS для R‑Car H3).
- **Машина QEMU**: `virt` из форка `qemu_scif_fork`:
  - бинарь: `Development/Chery_Emulator/qemu_scif_fork/qemu-system-aarch64`;
  - `-M virt -cpu cortex-a57 -smp 2 -m 2048`;
  - `-bios qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin`;
  - диск: `payload/vda_full_g6sh.img` (полный макет vda: QNX + Android).
- **Логи**:
  - `logs/qnx_qemu_debug.log` — `-d guest_errors,unimp,mmu,int,exec`;
  - `logs/qnx_qemu_stdout.log` — stdout/stderr QEMU.

### 2. Изменения в форке QEMU (ARM boot/virt)

#### 2.1. `hw/arm/boot.c`

- Ветка **firmware‑boot** (`-bios` или `fw_cfg`), функция `arm_setup_firmware_boot()`:
  - Если нет `kernel_filename` (чистый firmware‑boot):
    - считаем это **non‑Linux boot**;
    - устанавливаем:
      - `info->entry = info->loader_start` (для `virt` это базовый адрес RAM из `VIRT_MEM`);
      - `info->is_linux = false`;
      - `info->endianness = ARM_ENDIANNESS_LE` для AArch64.
    - для всех CPU:
      - `ARM_CPU(cs)->env.boot_info = info;`.
- В `do_cpu_reset()`:
  - для `!info->is_linux`:
    - вызываем `arm_emulate_firmware_reset(cs, target_el)` для установки корректного Exception Level (EL1/EL2);
    - затем настраиваем endian‑флаги и делаем `cpu_set_pc(cs, entry)`.

**Итог:** при QNX‑boot через `-bios` CPU стартует в AArch64, в правильном EL, и просто прыгает на указанный `info->entry` **без Linux‑специфического пути**.

#### 2.2. `hw/arm/virt.c`

- В `virt_firmware_init()`:
  - по `MACHINE(vms)->firmware` (наш `-bios`) образ загружается в `pflash` (область `VIRT_FLASH`).
  - добавлено QNX‑специфичное поведение:
    - если имя прошивки содержит `hypervisor-ifs-rcar_h3-graphics.bin`:
      - дополнительно копируем этот файл в **RAM** по адресу `VIRT_MEM.base` (0x40000000) через `load_image_targphys()`;
      - проверяем, что размер прошивки ≤ объём RAM (`ms->ram_size`).

**Итог:** мы эмулируем поведение Boot ROM:

- прошивка доступна и как flash по адресу 0x0;
- и как RAM‑копия, начиная с 0x40000000 (куда на реальном железе Boot ROM вычитывает IFS перед запуском).

### 3. Фактическое поведение при QNX‑старте

#### 3.1. Состояние CPU и памяти (по QEMU monitor)

- При остановке через `info registers`:
  - `PC = 0x0000000000000FA0` или `0x0000000000000200`;
  - `PSTATE = 0x3c5` → `EL1h`, AArch64.
- Дизассемблер QEMU (`xp /8i 0x0`, `xp /8i 0x200`, `xp /8i 0xFA0`):
  - по `0x0`:
    - трамплин:
      - `adr x19, #0xfa0`;
      - `ldr w19, [x19, #0xc]`;
      - `br x19`;
  - по `0x200`:
    - векторная таблица: NOP’ы (`d503201f`), QEMU трактует как `Undefined Instruction` цель;
  - по `0xFA0`:
    - данные, среди которых по смещению `+0xC` хранится значение `0x40101800` — адрес, куда прыгает трамплин.
- В RAM по `0x40000000`:
  - виден заголовок IFS:
    - первые слова: `0xedfe0dd0 0x00001000 0x40000000 ...`;
    - это подтверждает, что **копия IFS действительно лежит в RAM**, а не только во flash.
- В RAM по `0x40101800`:
  - на текущем старте — нули (`udf #0`), то есть туда ещё **ничего не разложено/не распаковано**.

#### 3.2. Binwalk‑анализ `hypervisor-ifs-rcar_h3-graphics.bin` (через Docker)

В Docker‑контейнере `qnx-ifs-env` (Ubuntu 22.04, монтирован `/workspace` → `Development/Chery_Emulator`) установлены утилиты:

- `binwalk`, `xxd`, `binutils-aarch64-linux-gnu`, `xz-utils`, `gzip`, `bzip2`, `p7zip-full`, `python3`.

Запуск:

```bash
cd /workspace
binwalk qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin
```

Ключевой вывод:

- на смещении `0xFA0`:
  - `QNX IFS, size: 64634508 bytes, machine-type: 0xb7, little endian, plain text, version: 1`.

Это ровно совпадает с тем, что делает трамплин:

- код по адресу 0x0 (`adr x19,#0xFA0`) указывает на **IFS‑заголовок**;
- дальше IFS‑код должен сам разложить содержимое (ELFs, библиотеки, скрипты) по памяти и выставить реальный entry.

Отдельно просмотрены байты IFS:

- начало файла (`0x0`) — трамплин AArch64 (`adr/ldr/br`);
- смещение `0x101800` (блок, который согласно таблице должен уйти в RAM по `0x40101800`) — это не инструкции, а плотный бинарный блок (`f3 f3 f3 ...`), который, видимо, **требует декодирования/раскладки со стороны IFS‑лоадера QNX**.

### 4. Что сейчас точно работает / не работает

**Работает:**

- QEMU‑форк корректно:
  - загружает IFS в flash + RAM;
  - стартует CPU в AArch64 EL1 в non‑Linux режиме;
  - выполняет трамплин IFS из 0x0, который:
    - считывает указатель из области IFS по 0xFA0;
    - пытается перейти на адрес 0x40101800.
- В логах QEMU:
  - `logs/qnx_qemu_debug.log` фиксирует:
    - многократные `Taking exception 1 [Undefined Instruction] ... ELR 0xFA0 → PC 0x200`,
    - это означает, что после перехода на 0x40101800 управление уходит в вектор `0x200` из‑за `udf` / нулей.

**Не работает (пока):**

- Внутренний IFS‑лоадер QNX **ещё не эмулирован**:
  - в оригинальной цепочке:
    - Boot ROM + код startup в IFS:
      - читают заголовок по `0xFA0`;
      - разбирают таблицу сегментов;
      - копируют/распаковывают блоки (в т.ч. код/таблицы) по нужным адресам (включая 0x40101800);
      - выставляют реальный entry гипервизора.
  - в нашем QEMU:
    - мы уже делаем “Boot ROM → IFS в RAM → трамплин”;
    - **но не выполняем фазу “разложить IFS по памяти”**;
    - поэтому по адресу, куда трамплин прыгает (0x40101800), лежит мусор/нули → `Undefined Instruction`.

### 5. Docker‑окружение для дальнейшего анализа IFS

Создан контейнер `qnx-ifs-env`:

- образ: `ubuntu:22.04`;
- монтирование: `-v <repo_root>/Development/Chery_Emulator:/workspace`;
- рабочая директория: `/workspace`.

В контейнере уже установлено:

- `xxd`, `binutils`, `binutils-aarch64-linux-gnu`;
- `binwalk`, `xz-utils`, `gzip`, `bzip2`, `p7zip-full`, `python3`.

Примеры команд внутри контейнера:

```bash
docker exec -it qnx-ifs-env bash
cd /workspace

# Проверка IFS‑сигнатуры и содержимого
binwalk qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin
xxd -g4 -l 64 qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin
xxd -g4 -s 0x101800 -l 64 qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin
```

### 6. План следующих шагов по QNX IFS

1. **Получить список сегментов IFS штатными средствами QNX:**

   - установить QNX SDP / утилиты (`dumpifs`, `mkifs`) **внутри Docker‑образа** или на отдельной машине;
   - выполнить:
     - `dumpifs -h hypervisor-ifs-rcar_h3-graphics.bin` — краткий заголовок и таблица;
     - `dumpifs hypervisor-ifs-rcar_h3-graphics.bin` — полная раскладка содержимого;
   - сохранить вывод в `Development/Chery_Emulator/analysis/qnx_ifs/ifs_dump_header.txt` и `ifs_dump_full.txt`.

2. **На основе `dumpifs` восстановить карту памяти:**

   - какие сегменты из IFS должны оказываться:
     - в области вокруг `0x40100000` (включая 0x40101800);
     - какие ELF‑модули и data‑секции туда мапятся;
   - где находится **реальный entry‑адрес гипервизора**, куда должен уйти CPU после трамплина.

3. **Реализовать минимальный IFS‑лоадер в QEMU (в форке):**

   - в `virt.c`/`boot.c`:
     - поверх уже существующей RAM‑копии IFS по `0x40000000`:
       - распарсить заголовок;
       - разложить нужные сегменты по их целевым адресам (копирование/распаковка, если требуется);
     - выставить `info->entry` не в “сырое” значение из таблицы (0x40101800), а в **реальный entry**, полученный из вывода `dumpifs`/анализов;
   - убедиться по логам QEMU, что петля `Undefined Instruction` исчезла и QNX переходит к обычному бут‑логy (консоль/кластер).

4. **После успешного бут‑лога:**
   - стабилизировать консоль (по PL011 / virtio‑console);
   - разобраться, где QNX триггерит старт Android HU (CAN, vdev‑механизмы, shared memory, shmem‑файлы вроде `/dev/shmem/boot_slot*` и т.п.).

---

### 7. Реализация IFS-лоадера (2025-12-01)

**Статус:** Реализована структура IFS-лоадера в форке QEMU.

**Компоненты:**
- Docker-скрипт для анализа IFS с поддержкой QNX SDK (`analyze_ifs_docker.sh`)
- Парсер результатов dumpifs (`parse_ifs_map.py`) → `ifs_layout.json`
- IFS-лоадер в QEMU (`hw/arm/qnx_ifs_loader.c/h`)
- Интеграция в `hw/arm/boot.c` для загрузки сегментов и обновления entry point

**Текущее состояние:**
- ✅ Структура лоадера реализована
- ⚠️ Layout сегментов требует заполнения из `ifs_layout.json` (после получения через `dumpifs`)

**Следующие шаги:**
1. Установить QNX SDK и получить `ifs_layout.json` через `dumpifs` + `parse_ifs_map.py`
2. Заполнить структуру сегментов в `qnx_ifs_loader.c`
3. Пересобрать QEMU и протестировать

**Подробности:** См. `Documentation/11_QNX/QNX_IFS_LOADER_IMPLEMENTATION_2025-12-01.md`

---

Кратко: на сегодня QEMU‑форк **корректно эмулирует стадию "BootROM → IFS → трамплин"**, и **реализована структура IFS‑лоадера**. Для завершения требуется получить структуру сегментов через `dumpifs` и заполнить layout в коде. После этого QNX должен перейти к нормальному бут‑логу.
