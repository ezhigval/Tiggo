# Исправление cmdline на реальный из устройства

## Дата: 2025-11-30

### Проблема:

Использовался неправильный cmdline:
- `root=/dev/vda` - неправильно (это сам диск, а не раздел)
- Не хватало параметров из реального устройства

### Решение:

Использован **реальный cmdline из T18FL3 устройства**:
- `root=/dev/vda25` - правильный root (system_b раздел)
- Все параметры из реального устройства
- `console=ttyAMA0` - правильный
- `quiet` - присутствует (но переопределяется `loglevel=8` и `ignore_loglevel`)

### Реальный cmdline из устройства:

```
console=ttyAMA0,115200
androidboot.selinux=permissive
androidboot.hardware=g6sh
init=/init
loop.max_part=7
androidboot.revision=1.1
androidboot.board_id=0x0779611
init_time=1577808000
androidboot.serialno=00002260
skip_initramfs
androidboot.slot_suffix_bootloader=_b
androidboot.slot_suffix_qnx=_b
androidboot.slot_suffix=_b
androidboot.veritymode=eio
rootwait
root=/dev/vda25
rootfstype=ext4
ro
lpj=33333
cma=64M
clk_ignore_unused
loglevel=8
printk.time=1
printk.always_kmsg_dump=1
ignore_loglevel
earlyprintk=pl011,0x1c090000,115200
keep_bootcon
no_console_suspend=1
```

### Ключевые изменения:

1. **root=/dev/vda25** - правильный root раздел (system_b)
2. **ro** - реальное устройство использует read-only
3. **Все параметры из реального устройства** - для совместимости
4. **loglevel=8 и ignore_loglevel** - для отладки, переопределяют quiet

### Важные детали из реального устройства:

- **Разделы на одном диске vda:**
  - `vda25` - system_b (root)
  - `vda26` - vendor_b
  - `vda27` - vendor_b (mount показывает vda27)
  - `vda29` - product_b

- **UART:**
  - `ttyAMA0` на адресе `0x1c090000`
  - PL011 через virtio
  - Правильно настроен в QEMU

### Следующие шаги:

1. ⏳ Проверить, появился ли вывод в консоли
2. ⏳ Проверить, может ли kernel найти root устройство
3. ⏳ Если проблема остается - проверить создание разделов vda

---

**Статус:** ✅ Cmdline исправлен на реальный из устройства

