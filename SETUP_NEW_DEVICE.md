# Настройка проекта на новом устройстве

**Важно:** Эта инструкция описывает все необходимые шаги для подготовки окружения перед началом работы с проектом эмуляции головы Chery (T18FL3).

---

## Системные требования

- **ОС:** macOS (рекомендуется) или Linux
- **Процессор:** Apple Silicon (M1/M2) или x86_64
- **RAM:** минимум 8GB (рекомендуется 16GB+)
- **Диск:** минимум 50GB свободного места (для payload образов потребуется ~67GB)

---

## Шаг 1: Установка базовых зависимостей

### macOS

```bash
# Homebrew (если не установлен)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Python 3.9+
brew install python@3.11

# Docker Desktop
brew install --cask docker

# Дополнительные инструменты
brew install git qemu
```

### Linux (Ubuntu/Debian)

```bash
sudo apt-get update
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    docker.io docker-compose \
    git qemu-system-aarch64 \
    build-essential
```

---

## Шаг 2: Клонирование репозитория

```bash
git clone https://github.com/ezhigval/chery_tiggo_8PMN_Renesas.git
cd chery_tiggo_8PMN_Renesas
git checkout project/tiggo_launcher  # или нужная ветка
```

---

## Шаг 3: Настройка Python окружения

```bash
cd Development/Chery_Emulator

# Создать виртуальное окружение
python3 -m venv venv

# Активировать окружение
source venv/bin/activate  # macOS/Linux
# или
# venv\Scripts\activate  # Windows (если поддерживается)

# Установить зависимости
pip install -r requirements.txt
```

---

## Шаг 4: Настройка Docker

### Запуск Docker Desktop

Убедитесь, что Docker Desktop запущен и работает:

```bash
docker --version
docker ps
```

### Создание контейнера для анализа IFS

```bash
cd Development/Chery_Emulator/analysis/qnx_ifs

# Создать контейнер для анализа QNX IFS
docker run -dit --name qnx-ifs-env \
  -v "$(pwd)/../../..":/workspace \
  -w /workspace/Development/Chery_Emulator \
  ubuntu:22.04 bash

# Установить базовые инструменты в контейнер
docker exec qnx-ifs-env bash -c '
  apt-get update -y && \
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    binwalk xxd binutils-aarch64-linux-gnu \
    xz-utils gzip bzip2 p7zip-full python3
'
```

**Опционально:** Если у вас есть QNX SDK, смонтируйте его:

```bash
docker stop qnx-ifs-env
docker rm qnx-ifs-env
docker run -dit --name qnx-ifs-env \
  -v "$(pwd)/../../..":/workspace \
  -v /opt/qnx710:/opt/qnx710:ro \
  -w /workspace/Development/Chery_Emulator \
  ubuntu:22.04 bash
```

---

## Шаг 5: Подготовка payload образов

**Важно:** Payload образы (~67GB) не включены в репозиторий из-за размера.

### Проверка наличия образов

```bash
ls -lh Development/Chery_Emulator/payload/
```

Должны быть файлы:
- `vda_full_g6sh.img` (или отдельные образы: `qnx_system.img`, `system.img`, `vendor.img`, `product.img`)

### Если образов нет - распаковка из архивов

1. **Найти архивы обновлений:**
   ```bash
   ls -lh firmware/T18FL3_*/
   ```

2. **Распаковать образы:**
   ```bash
   # Используйте скрипты из Scripts/emulator/ для распаковки
   # Или следуйте инструкциям в Documentation/09_ЭМУЛЯТОР/
   ```

3. **Проверить результат:**
   ```bash
   ls -lh Development/Chery_Emulator/payload/
   ```

---

## Шаг 6: Проверка QEMU бинарника

### Проверка наличия

```bash
ls -lh Development/Chery_Emulator/qemu_scif_fork/qemu-system-aarch64
```

Если бинарник есть и это симлинк - проверить, что он указывает на рабочую версию.

### Если бинарника нет - пересборка QEMU

```bash
cd Development/Chery_Emulator/qemu_scif_fork/qemu-src

# Следовать инструкциям сборки форка
# Обычно:
./configure --target-list=aarch64-softmmu
make -j$(nproc)  # или make -j8

# Создать симлинк
cd ..
ln -sf qemu-src/build/qemu-system-aarch64 qemu-system-aarch64
```

**Примечание:** Сборка QEMU может занять 30-60 минут.

---

## Шаг 7: Проверка IFS бинарника

```bash
ls -lh Development/Chery_Emulator/qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin
```

Должен быть файл размером ~62MB. Если его нет - он должен быть в git, проверьте:

```bash
git ls-files | grep hypervisor-ifs
```

---

## Шаг 8: Настройка логов

Логи уже созданы как пустые файлы в git. Убедитесь, что они существуют:

```bash
ls -la Development/Chery_Emulator/logs/*.log
```

Если каких-то файлов нет, создайте их:

```bash
touch Development/Chery_Emulator/logs/qnx_qemu_debug.log
touch Development/Chery_Emulator/logs/qnx_qemu_stdout.log
# и т.д.
```

---

## Шаг 9: Проверка конфигурации

### Проверить конфигурационный файл

```bash
cat Development/Chery_Emulator/emulator_config.yaml
```

Убедитесь, что пути к образам корректны для вашей системы.

### Проверить переменные окружения (если используются)

```bash
# Если есть .env файл
cat Development/Chery_Emulator/.env 2>/dev/null || echo "No .env file"
```

---

## Шаг 10: Первый запуск и проверка

### Запуск QNX VM

```bash
cd Development/Chery_Emulator

# Активировать виртуальное окружение (если ещё не активировано)
source venv/bin/activate

# Запустить QNX VM
python3 -c "from core.qnx_vm import qnx_vm_manager; qnx_vm_manager.start()"
```

### Проверка работоспособности

1. **Проверить логи:**
   ```bash
   tail -f logs/qnx_qemu_stdout.log
   tail -f logs/qnx_qemu_debug.log
   ```

2. **Проверить QEMU monitor:**
   ```bash
   telnet localhost 5559
   # В monitor:
   # (qemu) info registers
   # (qemu) info qtree
   ```

3. **Проверить VNC (если настроен):**
   ```bash
   open vnc://localhost:5901  # macOS
   # или
   vncviewer localhost:5901   # Linux
   ```

---

## Шаг 11: Опциональные настройки

### QNX SDK (для точного анализа IFS)

Если планируете работать с анализом IFS через `dumpifs`:

1. Скачать QNX SDP с https://www.qnx.com/download/
2. Распаковать в `/opt/qnx710` (или другой путь)
3. Смонтировать в Docker контейнер (см. Шаг 4)

### Настройка IDE (Cursor/VS Code)

1. Открыть проект в Cursor:
   ```bash
   cursor /path/to/chery_tiggo_8PMN_Renesas
   ```

2. Установить расширения (если нужно):
   - Python
   - Docker
   - YAML

3. Настроить Python интерпретатор на `venv/bin/python`

---

## Проверочный чеклист

Перед началом работы убедитесь, что:

- [ ] Python 3.9+ установлен и работает
- [ ] Виртуальное окружение создано и активировано
- [ ] Зависимости установлены (`pip install -r requirements.txt`)
- [ ] Docker установлен и запущен
- [ ] Контейнер `qnx-ifs-env` создан
- [ ] Payload образы распакованы (или есть в `payload/`)
- [ ] QEMU бинарник существует и работает
- [ ] IFS бинарник присутствует (`hypervisor-ifs-rcar_h3-graphics.bin`)
- [ ] Логи созданы (пустые файлы)
- [ ] Конфигурация проверена (`emulator_config.yaml`)
- [ ] Первый запуск QNX VM выполнен успешно

---

## Решение проблем

### Проблема: "qemu-system-aarch64: command not found"

**Решение:** Пересобрать QEMU (см. Шаг 6) или проверить путь в конфигурации.

### Проблема: "Payload images not found"

**Решение:** Распаковать образы из архивов (см. Шаг 5).

### Проблема: "Docker container not found"

**Решение:** Создать контейнер заново (см. Шаг 4).

### Проблема: "Permission denied" при запуске QEMU

**Решение:**
```bash
chmod +x Development/Chery_Emulator/qemu_scif_fork/qemu-system-aarch64
```

### Проблема: Python зависимости не устанавливаются

**Решение:**
```bash
pip install --upgrade pip
pip install -r requirements.txt --no-cache-dir
```

---

## Дополнительная документация

- **Быстрый старт:** `Documentation/01_КОНТЕКСТ_ПРОЕКТА/БЫСТРЫЙ_СТАРТ.md`
- **Контекст проекта:** `Documentation/01_КОНТЕКСТ_ПРОЕКТА/КОНТЕКСТ_ПРОЕКТА.md`
- **QNX IFS Loader:** `Documentation/11_QNX/QNX_IFS_LOADER_2025-12-01.md`
- **Статус эмулятора:** `Documentation/09_ЭМУЛЯТОР/QNX_Android_Emulation_STATUS_2025-11-29.md`

---

## Поддержка

Если возникли проблемы, проверьте:
1. Логи в `Development/Chery_Emulator/logs/`
2. Документацию в `Documentation/`
3. Issues в репозитории

---

**После выполнения всех шагов проект готов к работе!** 🚀

