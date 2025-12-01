#!/bin/bash
# Скрипт для регулярной очистки git репозитория

set -e

echo "🧹 Очистка git репозитория..."

# Очистить reflog старше 90 дней
echo "📅 Очистка reflog старше 90 дней..."
git reflog expire --expire=90.days.ago --expire-unreachable=90.days.ago --all

# Собрать мусор
echo "🗑️  Сборка мусора..."
git gc --prune=now --aggressive

# Проверить размер
echo ""
echo "📊 Статистика:"
git count-objects -vH
echo ""
du -sh .git

echo ""
echo "✅ Очистка завершена"

