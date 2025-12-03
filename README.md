# Chery Tiggo 8PMN Renesas - Эмулятор и Модернизация ГУ

**Модернизация головного устройства автомобиля для достижения комфорта и идеала**

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9+-green.svg)](https://www.python.org/)
[![QEMU](https://img.shields.io/badge/QEMU-custom-orange.svg)](https://www.qemu.org/)

---

## 📋 О проекте

Проект включает:

1. **Эмулятор головного устройства** Chery Tiggo 8 Pro Max (T18FL3) на базе QEMU
   - Эмуляция QNX Hypervisor и Android системы
   - Полная виртуализация архитектуры Renesas R-Car H3
   - Поддержка VNC для отображения двух дисплеев (HU и Cluster)

2. **Bridge Service** - сервис-мост для интеграции навигационных приложений
   - Перехват данных из Яндекс Навигатора, 2ГИС, TurboDog
   - Отображение навигации на приборной панели
   - Аналогично штатной системе TurboDog

3. **Библиотека APK** - коллекция системных и сторонних приложений
4. **Документация** - полная база знаний по анализу, разработке и настройке

---

## 🚀 Быстрый старт

### Системные требования

- **ОС:** macOS (рекомендуется) или Linux
- **Процессор:** Apple Silicon (M1/M2) или x86_64
- **RAM:** минимум 8GB (рекомендуется 16GB+)
- **Диск:** минимум 50GB свободного места (для payload образов потребуется ~67GB)

### Установка

```bash
# 1. Клонирование репозитория
git clone git@github.com:ezhigval/chery_tiggo_8PMN_Renesas.git
cd chery_tiggo_8PMN_Renesas

# 2. Установка зависимостей (macOS)
brew install python@3.11 docker git qemu

# 3. Настройка Python окружения
cd Development/Chery_Emulator
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 4. Подготовка образов
# Убедитесь, что payload/vda_full_g6sh.img (50GB) скачан из iCloud
# Если нет - распакуйте из firmware/*.rar используя скрипты из Scripts/emulator/

# 5. Проверка QEMU
ls -lh qemu_g6sh/qemu-src/build/qemu-system-aarch64
# Должен быть бинарник ~30MB

# 6. Запуск эмулятора
python main.py
```

**Подробная инструкция:** [SETUP_NEW_DEVICE.md](SETUP_NEW_DEVICE.md)

---

## 📁 Структура проекта

```
Tiggo/
├── Documentation/              # 📚 База знаний проекта
│   ├── 01_КОНТЕКСТ_ПРОЕКТА/   # Контекст и история
│   ├── 02_АНАЛИЗЫ/             # Аналитические документы
│   ├── 03_ПЛАНЫ/               # Планы реализации
│   ├── 04_ИНСТРУКЦИИ/          # Руководства
│   ├── 05_СТАТУСЫ/             # Текущие статусы
│   ├── 09_ЭМУЛЯТОР/            # Документация эмулятора
│   ├── 11_QNX/                 # QNX специфика
│   └── 12_T18FL3/              # T18FL3 особенности
│
├── Development/                # 💻 Код разработки
│   └── Chery_Emulator/         # Эмулятор QNX/Android
│       ├── core/               # Основной код
│       ├── payload/            # Образы системы (vda_full_g6sh.img)
│       ├── qemu_g6sh/          # QEMU форк и IFS
│       └── main.py             # Точка входа
│
├── Scripts/                    # 🔧 Скрипты автоматизации
│   ├── qnx/                    # QNX утилиты
│   ├── android/                # Android инструменты
│   ├── emulator/               # Управление эмулятором
│   └── remote_tunnel/          # RemoteTunnel сборка
│
├── APK_Library/                # 📦 Библиотека APK
│   ├── 01_System_Apps_Chery/   # Системные приложения
│   ├── 02_Third_Party_Apps/    # Сторонние приложения
│   ├── 04_From_Update/         # Из обновлений
│   └── 05_Temporary/            # Временные
│
├── firmware/                   # 💾 Прошивки и OTA пакеты
│   └── T18FL3_*.rar            # Архивы обновлений
│
├── RULES.md                    # 📜 Правила проекта
├── SETUP_NEW_DEVICE.md         # 🛠️ Инструкция настройки
└── README.md                   # 👈 Этот файл
```

---

## 🎯 Основные компоненты

### Эмулятор

**Архитектура:**
- **QEMU форк** (`qemu_scif_fork`) - кастомная машина `g6sh` для Renesas R-Car H3
- **QNX Hypervisor IFS** - загрузчик QNX системы
- **Unified disk** (`vda_full_g6sh.img`) - GPT диск с 29 разделами (QNX + Android)

**Разделы диска:**
- QNX: `qnx_boot_b`, `qnx_system_b`, `qnx_appcfg`, `qnx_userdata`
- Android: `boot_b`, `system_b`, `vendor_b`, `product_b` (A/B layout)
- Dummy разделы для соответствия реальной структуре

**Запуск:**
```bash
cd Development/Chery_Emulator
source venv/bin/activate
python main.py
```

**VNC доступ:**
- HU Display: `vncviewer localhost:5900`
- Cluster Display: `vncviewer localhost:5901`

### Bridge Service

Сервис для перехвата навигационных данных и передачи в систему автомобиля.

**Методы перехвата:**
- BroadcastReceiver - перехват системных broadcast'ов
- Reflection - доступ к внутренним компонентам
- ContentProvider - чтение данных навигации
- File Monitoring - отслеживание файлов навигации

**Поддерживаемые навигаторы:**
- Яндекс Навигатор (`ru.yandex.yandexnavi`)
- 2ГИС
- TurboDog (штатная навигация)

---

## 📚 Документация

Полная документация находится в директории `Documentation/`:

- **[00_README.md](Documentation/00_README.md)** - главный индекс документации
- **[СТРУКТУРА.md](Documentation/СТРУКТУРА.md)** - визуальная структура всех документов
- **[БЫСТРЫЙ_СТАРТ.md](Documentation/01_КОНТЕКСТ_ПРОЕКТА/БЫСТРЫЙ_СТАРТ.md)** - быстрый старт для новых участников
- **[QNX_IFS_LOADER](Documentation/11_QNX/QNX_IFS_LOADER_2025-12-01.md)** - документация IFS лоадера
- **[Статус эмулятора](Documentation/09_ЭМУЛЯТОР/QNX_Android_Emulation_STATUS_2025-11-29.md)** - текущий статус разработки

---

## 🔧 Разработка

### Правила проекта

Все участники (включая AI-агентов) обязаны следовать правилам из [RULES.md](RULES.md):

1. **Структура директорий:**
   - Документация → только в `Documentation/`
   - Скрипты → только в `Scripts/`
   - APK → только в `APK_Library/`
   - Прошивки → в `firmware/`

2. **Перед действием:**
   - Читать релевантные разделы документации
   - Сверяться с планами и статусами

3. **Git процесс:**
   - Никаких автоматических push/merge без разрешения
   - Коммиты должны быть логически завершёнными

### Работа с эмулятором

```bash
# Активация окружения
cd Development/Chery_Emulator
source venv/bin/activate

# Запуск QNX VM
python -c "from core.qnx_vm import qnx_vm_manager; qnx_vm_manager.start()"

# Проверка логов
tail -f logs/qnx_qemu_stdout.log
tail -f logs/qnx_qemu_debug.log

# QEMU monitor
telnet localhost 5559
```

### Docker для анализа IFS

```bash
# Создание контейнера
docker run -dit --name qnx-ifs-env \
  -v "$(pwd)/../../..":/workspace \
  -w /workspace/Development/Chery_Emulator \
  ubuntu:22.04 bash

# Установка инструментов
docker exec qnx-ifs-env bash -c 'apt-get update && apt-get install -y binwalk xxd binutils-aarch64-linux-gnu'

# Анализ IFS
docker exec -it qnx-ifs-env bash
cd /workspace
binwalk qemu_g6sh/hypervisor-ifs-rcar_h3-graphics.bin
```

---

## 🐛 Troubleshooting

### Проблема: "vda_full_g6sh.img not found"

**Решение:** 
- Убедитесь, что файл скачан из iCloud (50GB)
- Если нет - распакуйте из `firmware/*.rar` используя скрипты из `Scripts/emulator/`

### Проблема: "qemu-system-aarch64: command not found"

**Решение:**
- Пересоберите QEMU (см. [SETUP_NEW_DEVICE.md](SETUP_NEW_DEVICE.md))
- Проверьте путь в `emulator_config.yaml`

### Проблема: "Permission denied" при запуске QEMU

**Решение:**
```bash
chmod +x Development/Chery_Emulator/qemu_g6sh/qemu-src/build/qemu-system-aarch64
```

### Проблема: Python зависимости не устанавливаются

**Решение:**
```bash
pip install --upgrade pip
pip install -r requirements.txt --no-cache-dir
```

**Больше решений:** [Documentation/14_TROUBLESHOOTING/](Documentation/14_TROUBLESHOOTING/)

---

## 📊 Статус проекта

### ✅ Готово

- [x] Структура проекта и документация
- [x] QEMU форк с поддержкой g6sh машины
- [x] IFS лоадер для QNX
- [x] Unified disk (vda_full_g6sh.img) с GPT разделами
- [x] Библиотека APK системных приложений
- [x] Скрипты автоматизации

### 🔄 В процессе

- [ ] Полная загрузка QNX системы в эмуляторе
- [ ] Стабилизация Android загрузки
- [ ] Bridge Service разработка
- [ ] Интеграция навигационных приложений

### 📋 Планируется

- [ ] Полная эмуляция CAN шины
- [ ] Интеграция с реальным железом
- [ ] Кастомизация лаунчера
- [ ] Установка модифицированных образов на устройство

---

## 🤝 Контрибьютинг

1. Изучите [RULES.md](RULES.md) перед началом работы
2. Прочитайте релевантные разделы документации
3. Следуйте структуре директорий
4. Коммитьте логически завершённые изменения

---

## 📝 Лицензия

MIT License - см. [LICENSE](LICENSE) файл

---

## 👤 Автор

**Валентин** - Developer & Entrepreneur

- Проекты: Jarvis (local AI assistant), QNX exploration, Go education track
- Стек: Go, Swift, JavaScript, QNX, Android, Reverse Engineering

---

## 🔗 Полезные ссылки

- [GitHub Repository](https://github.com/ezhigval/chery_tiggo_8PMN_Renesas)
- [QNX Documentation](https://www.qnx.com/developers/docs/)
- [QEMU Documentation](https://www.qemu.org/documentation/)
- [Renesas R-Car H3](https://www.renesas.com/products/microcontrollers-microprocessors/rz/rzg/rzg-series/rzg2h-rzg2m-rzg2n-rzg2l-rzg2lc)

---

**Последнее обновление:** Декабрь 2024  
**Версия:** 1.0.0

