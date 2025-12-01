# Рекомендации по оптимизации Git хранилища

## Текущее состояние

- **Размер .git**: 27MB (было 13GB)
- **Pack size**: 26.88MB
- **Файлов в истории**: 707

## Выполненные оптимизации

1. ✅ Удален `.git-backup/` из истории (освобождено ~12GB)
2. ✅ Обновлен `.gitignore` для исключения временных файлов
3. ✅ Выполнена агрессивная сборка мусора (`git gc --aggressive`)

## Рекомендации по дальнейшей оптимизации

### 1. Удалить физическую директорию .git-backup

```bash
# Если директория все еще существует на диске
rm -rf .git-backup/
```

**Экономия**: ~12GB на диске (не в git)

### 2. Исключить payload/ из git

**Проблема**: В git есть файлы из `Development/Chery_Emulator/payload/boot_extracted/` (kernel, ramdisk), которые уже должны быть в `.gitignore`, но попали в историю.

**Решение**:
```bash
# Удалить из индекса (но оставить на диске)
git rm --cached -r Development/Chery_Emulator/payload/

# Убедиться, что payload/ в .gitignore
# (уже есть: Development/Chery_Emulator/payload/)

# Закоммитить
git commit -m "chore: remove payload/ from git (should be in .gitignore)"
```

**Экономия**: ~20MB в git истории

### 3. Использовать Git LFS для больших файлов

**Проблема**: Файл `Documentation/16_СИСТЕМНАЯ_ИНФОРМАЦИЯ/Отладка/logcat_theme_change.txt` (54MB) превышает рекомендуемый размер GitHub (50MB).

**Решение**:
```bash
# Установить git-lfs (если не установлен)
# brew install git-lfs  # macOS
# apt install git-lfs   # Linux

# Инициализировать LFS
git lfs install

# Добавить большие текстовые файлы в LFS
git lfs track "*.txt"
git lfs track "Documentation/**/*.txt"

# Переместить существующий файл
git lfs migrate import --include="Documentation/16_СИСТЕМНАЯ_ИНФОРМАЦИЯ/Отладка/logcat_theme_change.txt"

# Или удалить из истории, если не нужен
git filter-branch --force --index-filter \
  'git rm --cached --ignore-unmatch "Documentation/16_СИСТЕМНАЯ_ИНФОРМАЦИЯ/Отладка/logcat_theme_change.txt"' \
  --prune-empty --tag-name-filter cat -- --all
```

**Экономия**: ~54MB в git истории

### 4. Очистить старые ветки

**Проверить**:
```bash
# Посмотреть все ветки
git branch -a

# Удалить локальные ветки, которые уже смержены
git branch --merged | grep -v "\*\|main\|project/tiggo_launcher" | xargs -n 1 git branch -d

# Удалить удаленные ветки, которые больше не существуют
git remote prune origin
```

**Экономия**: Небольшая, но улучшает читаемость

### 5. Настроить .gitattributes для оптимизации

Создать `.gitattributes`:
```
# Автоматически нормализовать концы строк
* text=auto

# Исключить бинарные файлы из diff
*.img binary
*.bin binary
*.so binary
*.dylib binary
*.dll binary

# Оптимизация для текстовых файлов
*.py text diff=python
*.md text
*.yaml text
*.yml text
*.json text
*.sh text eol=lf
```

**Экономия**: Улучшает производительность git операций

### 6. Использовать shallow clone для CI/CD

Для автоматизации можно использовать shallow clone:
```bash
git clone --depth 1 --branch project/tiggo_launcher <repo-url>
```

**Экономия**: Значительно уменьшает размер клона для CI/CD

### 7. Регулярная очистка

Добавить в скрипт очистки:
```bash
#!/bin/bash
# cleanup_git.sh

# Очистить reflog старше 90 дней
git reflog expire --expire=90.days.ago --expire-unreachable=90.days.ago --all

# Собрать мусор
git gc --prune=now --aggressive

# Проверить размер
du -sh .git
```

**Экономия**: Поддерживает размер .git в разумных пределах

### 8. Проверить дубликаты файлов

```bash
# Найти потенциальные дубликаты по размеру
git ls-files | xargs -I {} du -h {} | sort -rh | uniq -d -w 10
```

**Экономия**: Зависит от наличия дубликатов

## Приоритетные действия

1. **Высокий приоритет**:
   - Удалить физическую директорию `.git-backup/` (если существует)
   - Удалить `payload/` из git индекса
   - Обработать файл `logcat_theme_change.txt` (54MB)

2. **Средний приоритет**:
   - Настроить `.gitattributes`
   - Очистить старые ветки
   - Создать скрипт регулярной очистки

3. **Низкий приоритет**:
   - Проверить дубликаты
   - Настроить shallow clone для CI/CD

## Ожидаемый результат

После выполнения приоритетных действий:
- **Размер .git**: ~20-25MB (вместо 27MB)
- **Pack size**: ~20-25MB
- **Улучшенная производительность**: Быстрее клонирование и операции git

## Мониторинг

Регулярно проверять размер репозитория:
```bash
git count-objects -vH
du -sh .git
```

