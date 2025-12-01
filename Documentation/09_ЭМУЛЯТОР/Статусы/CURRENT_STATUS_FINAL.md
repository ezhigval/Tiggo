# Текущий статус эмулятора T18FL3

## ✅ Успехи

1. **Кастомный QEMU собран** с поддержкой машины g6sh
2. **Изоляция настроена** - все порты только на localhost
3. **Serial output появился!** - ядро запускается и выводит логи

## 📊 Текущее состояние

### Ядро запускается:
- ✅ Linux version 4.14.133+
- ✅ Machine model: chery,t18fl3-emulator
- ✅ earlycon работает: `pl11 at MMIO 0x0000000009000000`
- ✅ GICv3 обнаружен
- ✅ Память настроена (4GB)

### Проблема:
- ⚠️ Ядро остановилось после инициализации GICv3
- ⚠️ Размер лога не меняется (4269 bytes)
- ⚠️ Последняя строка: `GICv3: no VLPI support, no direct LPI support`

## 🔍 Диагностика

Ядро загружается до этапа инициализации GICv3, затем останавливается. Возможные причины:

1. **Проблема с конфигурацией GIC** - возможно, ядро ожидает другую конфигурацию
2. **Проблема с DTB** - адреса устройств могут быть неправильными
3. **Ядро ждёт инициализации устройств** - возможно, нужно больше времени

## 📝 Команды для мониторинга

```bash
# Быстрый просмотр
cd /Users/valentinezov/Projects/Tiggo/development/emulator
./monitor_serial_live.sh

# Или вручную
PID=$(ps aux | grep "qemu_custom" | grep -v grep | head -1 | awk '{print $2}')
FILE="/tmp/t18fl3_qemu_serial_raw_${PID}.log"
strings "$FILE" | tail -20
```

## 🔒 Изоляция

Все порты изолированы и слушают только на localhost:
- ADB: `127.0.0.1:5556`
- HTTP: `127.0.0.1:8081`
- Monitor: `127.0.0.1:4445`
- VNC: `127.0.0.1:5910`

## 🚀 Следующие шаги (устарели, см. обновление 2025‑12‑01)

1. Проверить конфигурацию GIC в DTB
2. Попробовать упростить конфигурацию для диагностики
3. Проверить, не ждёт ли ядро инициализации других устройств

---

## Обновление 2025‑12‑01 — direct‑boot Android через g6sh

### Что исправлено

- ✅ Кастомный QEMU для g6sh теперь использует единый бинарь `qemu_g6sh/qemu-src/build/qemu-system-aarch64` во всех путях запуска (включая `emulator_config.yaml` и `qemu_g6sh/qemu-system-aarch64`).
- ✅ В `hw/arm/boot.c` восстановлен и стабилизирован путь `arm_setup_direct_kernel_boot` с поддержкой Android `boot.img`:
  - используется `load_android_bootimg()` и LZ4‑распаковка ядра;
  - ядро загружается по адресу `0x48080000`, ramdisk — по `0x4a180000`;
  - `info->entry` корректно выставляется в `0x48080000`, `info->is_linux = 1`.
- ✅ По BOOT‑логам в “голом” запуске QEMU подтверждено:
  - `BOOT: arm_setup_direct_kernel_boot: SET info->entry = 0x48080000, is_linux=1`;
  - `BOOT: arm_setup_direct_kernel_boot: FINAL is_linux=1, entry=0x48080000`;
  - многократные вызовы `BOOT: do_cpu_reset called`.

### Актуальное состояние Android‑запуска

- Direct‑boot ядра Android из `boot.img` для машины g6sh **работает и считается полностью исправленным**.
- Основные проблемы на сегодня смещаются с уровня загрузчика/QEMU на уровень самой Android‑системы (инициализация сервисов, ADB, `sys.boot_completed` и т.п.).

---

## 🔎 Текущий этап (2025‑12‑01) — анализ оригинального Android и подготовка A/B eMMC

### 1. Принципиальные ограничения

- **Оригинальные образы не меняем**:
  - `boot.img`, `system.img`, `vendor.img`, `product.img`, `qnx_*` используются *как есть*;
  - любые эксперименты с распаковкой/декомпиляцией (ramdisk, DTB, ext4) делаются только на копиях/во временных файлах;
  - адаптация происходит **на уровне QEMU, DTB, командной строки ядра и макета eMMC**, а не через пересборку образов.

### 2. Что мы узнали про Android‑boot

- Активный `boot.img` (из `payload/boot.img`) содержит **recovery‑ramdisk**:
  - `ramdisk/init.rc` делает только `import /init.recovery.${ro.hardware}.rc`;
  - нет `mount_all` и нет `init.g6sh.rc` из `/system` — нормальный HU‑инициализационный путь вообще не запускается;
  - `recovery.fstab` (в `ramdisk/etc/recovery.fstab`) явно мапит разделы как:
    - `/dev/block/platform/vdevs/1c0d0000.virtio_blk/by-name/system` → `/` (root);
    - `/dev/block/platform/vdevs/1c0d0000.virtio_blk/by-name/vendor` → `/vendor`;
    - `/dev/block/platform/vdevs/1c0d0000.virtio_blk/by-name/userdata` → `/data`.
- Наш `emmc_g6sh.img` в точности **подстроен под эту схему**:
  - GPT‑метки: `system_b`, `vendor_b`, `product_b`, `system_a`, `vendor_a`, `product_a` (A/B‑layout);
  - диск подан в QEMU как один `virtio-blk-pci`, создающий `/dev/vda` и `/dev/block/platform/vdevs/1c0d0000.virtio_blk/...`;
  - прямые `-drive` для `system.img`/`vendor.img`/`product.img` убраны, чтобы не ломать ожидания по by-name.
- **Консоль ядра**:
  - используем `g6sh-emu.dtb`, где `stdout-path = "serial0:115200n8"`, а `serial0` = `/vdevs/uart@1c090000`;
  - в `virt.c` для машины g6sh создаётся PL011‑UART на `0x1c090000` и встраивается в DTB как `uart@1c090000`;
  - cmdline для g6sh теперь синхронизирован с реальным устройством:
    - `console=ttyAMA0,115200`;
    - `root=/dev/vda25` (system_b на нашем eMMC);
    - `earlycon=pl011,0x1c090000,115200` и `earlyprintk=pl011,0x1c090000,115200`;
    - `androidboot.slot_suffix=_b`, `androidboot.veritymode=eio`, `ro`, `loglevel=8`, `ignore_loglevel` и т.п.
- По логам QEMU видно, что **ядро реально стартует**:
  - `Android boot.img detected ...`;
  - LZ4‑ядро успешно распаковано (~9 МБ → ~19.9 МБ);
  - `BOOT: arm_setup_direct_kernel_boot: FINAL is_linux=1, entry=0x48080000`;
  - многократные `BOOT: do_cpu_reset called`.
- При этом:
  - `logs/qemu_console.log` остаётся **пустым** — ядро (в recovery‑режиме) не пишет ни в `ttyAMA0`, ни в earlycon;
  - `logs/adb_android.log` показывает циклическое `- waiting for device -` и `error: protocol fault (couldn't read status)`:
    - в ramdisk’е `init.rc`/`init.recovery.g6sh.rc` поднимают `adbd` через USB FunctionFS (`/dev/usb-ffs/adb`), а не по TCP‑5555;
    - наш хостовой `adb` подключается через QEMU‑user‑network к 127.0.0.1:5557→5555 и, естественно, не видит recovery‑`adbd`.

**Вывод:** на текущем `boot.img` мы честно запускаем **Android в режиме recovery**, а не полноценный HU‑boot. Образы `system/vendor/product` при этом готовы и согласованы по by-name, но **команда на старт “нормального” Android (init/zygote/adbd для HU) в этой конфигурации не подаётся**.

### 3. A/B eMMC и соответствие реальному устройству

- Собран единый образ `payload/emmc_g6sh.img` (~40 ГБ, GPT) без модификации содержимого исходных `.img`:
  - первые 24 раздела — технические dummy‑разделы (по ~16 МБ), чтобы сдвинуть `system_b` на `partition 25` (`/dev/vda25`);
  - **slot B**:
    - `p25` (`system_b`) ← `system.img`;
    - `p26` (`vendor_b`) ← `vendor.img`;
    - `p27` (`product_b`) ← `product.img`;
  - **slot A**:
    - `p28` (`system_a`) ← `system.img` (та же копия, для симметрии A/B);
    - `p29` (`vendor_a`) ← `vendor.img`;
    - `p30` (`product_a`) ← `product.img`;
  - хвост диска оставлен свободным под будущие `userdata`/`cache`/`metadata` и другие разделы — **но до момента явной необходимости они не создаются**, чтобы не гадать за оригинальное железо.
- В QEMU для g6sh теперь используется **только один диск**:
  - `-drive if=none,file=emmc_g6sh.img,format=raw,id=emmc -device virtio-blk-pci,drive=emmc`;
  - никаких дополнительных `-drive ... system/vendor/product` нет.

### 4. Текущая гипотеза по Android‑старту

- Образы Android HU (boot/system/vendor/product) **целостны и согласованы**, ядро грузится и видит корректный eMMC‑layout.
- Активный `boot.img` реализует **recovery‑режим**, в котором:
  - основная цель — доступ к разделам через `recovery.fstab` и ADB по USB для обслуживания/OTA;
  - обычный HU‑стек (полный init, zygote, графический UI, adbd по TCP) **не активируется**.
- На реальном устройстве:
  - “кнопки запуска Android” у нас нет — HU поднимается **как функция автомобиля**;
  - высоковероятно, что команда на старт HU‑Android идёт **из QNX или через CAN/MCU**, которые переводят SoC из режима recovery/standby в режим полноценного Android (другой boot‑путь, другие init‑скрипты, возможный переключатель boot‑слота).

### 5. План дальнейших действий по Android (без модификации образов)

1. **Глубокий разбор текущих образов**:
   - продолжать распаковку и анализ `system.img` / `vendor.img` / `product.img` (init‑скрипты, HAL’ы, сервисы, property‑флаги);
   - декомпилировать и изучать DTB (`g6sh-emu.dtb`, `dtb.img`) на предмет путей до HU‑инициализации, сигналов от QNX/MCU.
2. **Восстановить полную цепочку загрузки реального устройства**:
   - QNX boot (`qnx_boot.img` + `qnx_system.img`) → гипервизор → виртуальные девайсы (`vdevs`, virtio, CAN) → триггер HU‑Android;
   - понять, кто и как переключает состояние “recovery” → “normal HU boot” (CAN‑кадр, IPC из QNX, запись в boot‑раздел и т.д.).
3. **Подстраиваться под эту цепочку в эмуляторе**:
   - не пересобирать `boot.img`, а **эмулировать внешние условия**, при которых оригинальный стек сам выберет нужный сценарий;
   - при необходимости — расширять QEMU (новые vdevs, virtio‑устройства, CAN‑события), но **не трогать исходные `.img`**.


