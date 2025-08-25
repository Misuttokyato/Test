# Импортируем библиотеки
import os
from dotenv import load_dotenv

# --- Загрузка переменных окружения из .env ---
# Загружаем данные из файла .env (например, токен бота, настройки БД)
load_dotenv()

# --- Переменные окружения ---
# Получаем значения из .env и формируем конфигурацию подключения к БД

# Токен Telegram-бота
BOT_TOKEN = os.getenv("BOT_TOKEN")

# ID суперадминистратора (для команды /admin)
YOUR_SUPERADMIN_ID = os.getenv("SUPERADMIN_ID")

ADMIN_GROUP_ID = int(os.getenv("ADMIN_GROUP_ID"))

FEEDBACK_CHANNEL_ID = int(os.getenv("FEEDBACK_CHANNEL_ID"))

# Конфигурация подключения к базе данных
DATABASE_URL = f"postgresql+asyncpg://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{
    os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"


MERCHANT_LOGIN = os.getenv("MERCHANT_LOGIN")
PASSWORD1 = os.getenv("PASSWORD1")
PASSWORD2 = os.getenv("PASSWORD2")
IS_TEST_MODE = os.getenv("IS_TEST_MODE", "1").lower() in ("1", "true", "on", "yes")

WEBHOOK_URL = os.getenv("WEBHOOK_URL")
PORT = int(os.getenv("PORT"))


API_ID=int(os.getenv("API_ID"))
API_HASH=os.getenv("API_HASH")
USERBOT_WORKDIR = os.getenv("USERBOT_WORKDIR")  # Папка для хранения сессий


GOOGLE_SHEETS_CREDENTIALS=(os.getenv("GOOGLE_SHEETS_CREDENTIALS"))
GOOGLE_SHEETS_URL=os.getenv("GOOGLE_SHEETS_URL")