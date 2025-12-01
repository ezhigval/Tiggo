# Глубокая диагностика boot процесса

## Дата: 2025-11-30

### Цель:

Найти, где именно зависает kernel после загрузки.

### Добавлено логирование:

1. **Загрузка Android kernel:**
   - `BOOT: Android kernel loaded, entry=0x...`

2. **Установка is_linux:**
   - `BOOT: Linux kernel detected, target_el=..., entry=0x...`

3. **Firmware reset:**
   - `BOOT: Calling arm_emulate_firmware_reset, target_el=...`
   - `BOOT: arm_emulate_firmware_reset completed`

4. **Установка CPU PC:**
   - `BOOT: Setting CPU PC to loader_start=0x...`
   - `BOOT: CPU PC set to loader_start`

5. **Entry point (для не-Linux):**
   - `BOOT: Setting CPU PC to entry=0x...`
   - `BOOT: CPU PC set, CPU should start executing`

### Ключевые моменты:

1. **is_linux флаг:**
   - Если `is_linux=1`, используется Linux boot путь
   - Если `is_linux=0`, используется не-Linux boot путь
   - Android kernel должен иметь `is_linux=1`

2. **target_el:**
   - Определяет уровень выполнения (EL1 или EL2)
   - Для AArch64 обычно EL1 или EL2

3. **loader_start vs entry:**
   - Для Linux: используется `loader_start` (обычно 0x40000000)
   - Для не-Linux: используется `entry` (0x48080000 для Android)

### Ожидаемая последовательность:

1. ✅ Android kernel загружен
2. ✅ `is_linux=1` установлен
3. ✅ `target_el` определен
4. ✅ `arm_emulate_firmware_reset` вызван
5. ✅ CPU PC установлен
6. ❓ CPU начинает выполнение?

### Следующие шаги:

1. ⏳ Проверить логи на наличие всех этапов
2. ⏳ Определить, на каком этапе зависает
3. ⏳ Проверить, правильно ли установлен `is_linux`
4. ⏳ Проверить, правильно ли работает `arm_emulate_firmware_reset`

---

**Статус:** 🔍 Глубокая диагностика boot процесса

