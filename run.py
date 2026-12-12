"""Запуск проекта одной командой.

    python run.py            бот + пайплайн (обработка новых данных и графики)
    python run.py --check    проверить окружение и токен, ничего не запуская
    python run.py --bot-only только бот, без пайплайна

Токен бота берется из файла .env (BOT_TOKEN=...), см. README.
"""
import argparse
import os
import sys
import time
import warnings
from pathlib import Path

# pubchempy при импорте печатает SyntaxWarning, он безвреден
warnings.filterwarnings('ignore', category=SyntaxWarning)

ROOT = Path(__file__).resolve().parent
CODE_DIR = ROOT / 'код на питон'

# Все пути в исходном коде относительные ('data', 'graphs', 'dist'),
# поэтому работаем из корня проекта, откуда бы ни запустили скрипт.
os.chdir(ROOT)

# Prefect работает локально: без отправки статистики и логов на свой сервер
# (иначе в терминале появляются лишние ошибки логирования).
os.environ.setdefault('PREFECT_SERVER_ANALYTICS_ENABLED', 'false')
os.environ.setdefault('PREFECT_LOGGING_TO_API_ENABLED', 'false')
sys.path.insert(0, str(CODE_DIR))

REQUIRED_MODULES = ['aiogram', 'pandas', 'numpy', 'rdkit', 'pubchempy',
                    'prefect', 'matplotlib', 'seaborn', 'scipy', 'watchdog']
REQUIRED_FILES = ['data/Chem.db', 'data/new', 'data/Screenshot 2025-01-14 at 02.11.09.png',
                  'graphs/alpha_histogram.png', 'graphs/corr.png',
                  'graphs/heatmap.png', 'graphs/mu_histogram.png']


def load_env():
    """Читает .env без сторонних библиотек."""
    env_file = ROOT / '.env'
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def ok(msg):
    print(f'  [OK]   {msg}')


def fail(msg):
    print(f'  [FAIL] {msg}')


def check_token():
    token = os.getenv('BOT_TOKEN', '')
    if not token or token == 'YourAPI' or token.startswith('вставьте'):
        fail('BOT_TOKEN не задан. Скопируйте .env.example в .env и вставьте токен от @BotFather')
        return False
    from aiogram.utils.token import validate_token, TokenValidationError
    try:
        validate_token(token)
    except TokenValidationError:
        fail('BOT_TOKEN имеет неверный формат (должно быть похоже на 123456789:AAE...)')
        return False
    ok('BOT_TOKEN задан')
    return True


def check_token_online():
    """Спрашивает у Telegram, кому принадлежит токен."""
    import asyncio
    from aiogram import Bot

    async def get_me():
        bot = Bot(token=os.environ['BOT_TOKEN'])
        try:
            return await bot.get_me()
        finally:
            await bot.session.close()

    try:
        me = asyncio.run(get_me())
        ok(f'Telegram принял токен: бот @{me.username} ({me.first_name})')
        return True
    except Exception as e:
        fail(f'Telegram не принял токен или нет связи: {e}')
        return False


def run_check():
    print('Проверка окружения:')
    good = True
    v = sys.version_info
    if (3, 10) <= v[:2] <= (3, 12):
        ok(f'Python {v.major}.{v.minor}')
    else:
        fail(f'Python {v.major}.{v.minor}: нужен 3.10–3.12 (под него собраны rdkit и numpy)')
        good = False
    import importlib
    missing = []
    for m in REQUIRED_MODULES:
        try:
            importlib.import_module(m)
        except ImportError:
            missing.append(m)
    if missing:
        fail('Не установлены: ' + ', '.join(missing) + '. Выполните: pip install -r requirements-bot.txt')
        return False
    ok('Все библиотеки установлены')
    lost = [f for f in REQUIRED_FILES if not (ROOT / f).exists()]
    if lost:
        fail('Нет файлов: ' + ', '.join(lost))
        good = False
    else:
        ok('Данные и графики на месте')
    if check_token():
        good = check_token_online() and good
    else:
        good = False
    print('Все готово, запускайте: python run.py' if good else 'Есть проблемы, см. выше.')
    return good


def start_pipeline_watcher():
    """То же, что main.py, но в фоне, чтобы работать вместе с ботом."""
    from watchdog.observers import Observer
    from main import FileChangeHandler

    new_file = ROOT / 'data' / 'new'
    last_seen = {'mtime': new_file.stat().st_mtime if new_file.exists() else None}

    class SafeHandler(FileChangeHandler):
        # Одно сохранение файла дает несколько событий подряд, и watchdog
        # отдает их по очереди уже после работы пайплайна. Поэтому запускаем
        # пайплайн только если файл действительно изменился с прошлого раза,
        # а ошибки печатаем, не останавливая слежение.
        def on_modified(self, event):
            if not event.src_path.endswith(self.file_to_watch):
                return
            time.sleep(0.5)  # дождаться, пока бот допишет файл
            try:
                mtime = new_file.stat().st_mtime
            except FileNotFoundError:
                return
            if mtime == last_seen['mtime']:
                return
            last_seen['mtime'] = mtime
            try:
                super().on_modified(event)
                print('Графики обновлены. Нажмите в боте «Посмотреть графики».')
            except Exception as e:
                print(f'Ошибка пайплайна: {e!r}')

    observer = Observer()
    observer.schedule(SafeHandler('new'), str(ROOT / 'data'), recursive=False)
    observer.daemon = True
    observer.start()
    print('Пайплайн запущен: ждет новые данные от бота (data/new).')
    return observer


def main():
    parser = argparse.ArgumentParser(description='Запуск Telegram-бота и пайплайна')
    parser.add_argument('--check', action='store_true', help='только проверить окружение и токен')
    parser.add_argument('--bot-only', action='store_true', help='запустить бота без пайплайна')
    args = parser.parse_args()

    load_env()
    if args.check:
        sys.exit(0 if run_check() else 1)

    if not check_token():
        sys.exit(1)
    if not args.bot_only:
        start_pipeline_watcher()

    import Telegram
    print('Бот запущен. Откройте его в Telegram и отправьте /start. Остановка: Ctrl+C')
    Telegram.start_bot()


if __name__ == '__main__':
    main()
