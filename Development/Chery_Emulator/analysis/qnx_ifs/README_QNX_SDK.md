# Установка QNX SDK для анализа IFS

## Вариант 1: Монтирование QNX SDK в контейнер (рекомендуется)

1. **Скачайте QNX SDP (Software Development Platform)**
   - Зарегистрируйтесь на сайте QNX (https://www.qnx.com/)
   - Скачайте QNX SDP 7.1 или новее для Linux x86_64
   - Распакуйте в директорию, например: `/opt/qnx710`

2. **Создайте/обновите контейнер с монтированием SDK:**
   ```bash
   docker stop qnx-ifs-env 2>/dev/null || true
   docker rm qnx-ifs-env 2>/dev/null || true
   docker run -dit --name qnx-ifs-env \
     -v "$(pwd)/Development/Chery_Emulator":/workspace \
     -v /opt/qnx710:/opt/qnx710:ro \
     -w /workspace \
     ubuntu:22.04 bash
   ```

3. **Запустите анализ с указанием пути к SDK:**
   ```bash
   cd Development/Chery_Emulator/analysis/qnx_ifs
   QNX_SDK_MOUNT=/opt/qnx710 ./analyze_ifs_docker.sh
   ```

## Вариант 2: Установка QNX SDK внутри контейнера

1. **Войдите в контейнер:**
   ```bash
   docker exec -it qnx-ifs-env bash
   ```

2. **Скопируйте QNX SDK в контейнер** (или смонтируйте как в варианте 1)

3. **Установите переменные окружения:**
   ```bash
   export QNX_HOST=/opt/qnx710/host/linux/x86_64
   export QNX_TARGET=/opt/qnx710/target/qnx7
   export PATH=$QNX_HOST/usr/bin:$PATH
   ```

4. **Проверьте доступность dumpifs:**
   ```bash
   dumpifs --version
   ```

5. **Запустите анализ:**
   ```bash
   cd /workspace
   QNX_SDK_PATH=/opt/qnx710 ./Development/Chery_Emulator/analysis/qnx_ifs/analyze_ifs_docker.sh
   ```

## Структура QNX SDK

После установки QNX SDK должна иметь следующую структуру:
```
/opt/qnx710/
├── host/
│   └── linux/
│       └── x86_64/
│           └── usr/
│               └── bin/
│                   └── dumpifs  <-- нужная утилита
└── target/
    └── qnx7/
        └── ...
```

## Проверка работы

После успешного запуска `analyze_ifs_docker.sh` должны появиться файлы:
- `analysis/qnx_ifs/ifs_dump_header.txt` - краткий заголовок IFS
- `analysis/qnx_ifs/ifs_dump_full.txt` - полная раскладка сегментов

Если `dumpifs` недоступен, в `ifs_dump_header.txt` будет инструкция по установке.

