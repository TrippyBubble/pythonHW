#!/usr/bin/env bash
# Запуск одной командой (macOS / Linux):  ./start.sh
# Дополнительные параметры передаются в run.py, например: ./start.sh --check
set -e
cd "$(dirname "$0")"

# rdkit и numpy из requirements собраны под Python 3.10–3.12
PY=""
for c in python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; exit(not (3,10) <= sys.version_info[:2] <= (3,12))'; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Нужен Python 3.10–3.12. На macOS: brew install python@3.12"
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Создаю виртуальное окружение .venv ($PY)..."
  "$PY" -m venv .venv
fi
if ! cmp -s requirements-bot.txt .venv/.installed 2>/dev/null; then
  echo "Устанавливаю зависимости (первый раз займет пару минут)..."
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements-bot.txt
  cp requirements-bot.txt .venv/.installed
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Создан файл .env. Вставьте в него токен бота (BOT_TOKEN=...) и запустите ./start.sh еще раз."
  exit 1
fi

exec .venv/bin/python run.py "$@"
