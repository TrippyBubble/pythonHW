@echo off
rem Запуск одной командой (Windows): start.bat
rem Дополнительные параметры передаются в run.py, например: start.bat --check
chcp 65001 >nul
cd /d "%~dp0"

if not exist .venv (
  echo Создаю виртуальное окружение .venv...
  py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || python -m venv .venv
)
fc /b requirements-bot.txt .venv\.installed >nul 2>&1
if errorlevel 1 (
  echo Устанавливаю зависимости, первый раз займет пару минут...
  .venv\Scripts\python -m pip install -q --upgrade pip
  .venv\Scripts\python -m pip install -q -r requirements-bot.txt || exit /b 1
  copy /y requirements-bot.txt .venv\.installed >nul
)

if not exist .env (
  copy .env.example .env >nul
  echo Создан файл .env. Вставьте в него токен бота BOT_TOKEN=... и запустите start.bat еще раз.
  exit /b 1
)

.venv\Scripts\python run.py %*
