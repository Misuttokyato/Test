# import asyncio
# from aiogram import Bot, Dispatcher
# from app.config import BOT_TOKEN
# from app.database.data import async_session_maker, engine
# from app.database.models import Base
# from app.user.handlers import router as user_router
# from app.admin.handlers import router as admin_router
# from app.payment.handlers import router as payment_router
# from app.middleware.database import DatabaseMiddleware

# async def main():
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.create_all)

#     bot = Bot(token=BOT_TOKEN)
#     dp = Dispatcher()

#     dp.message.middleware(DatabaseMiddleware(async_session_maker))
#     dp.callback_query.middleware(DatabaseMiddleware(async_session_maker))

#     dp.include_router(user_router)
#     dp.include_router(admin_router)
#     dp.include_router(payment_router)

#     print("Бот запущен...")
#     await dp.start_polling(bot)

# if __name__ == "__main__":
#     asyncio.run(main())








# # run.py
# import uvicorn
# import asyncio
# from fastapi import FastAPI
# from contextlib import asynccontextmanager
# from aiogram import Bot, Dispatcher
# from aiogram.webhook.fastapi import SimpleRequestHandler
# from app.database.data import async_session_maker, engine
# from app.database.models import Base
# from app.user.handlers import router as user_router
# from app.admin.handlers import router as admin_router
# from app.payment.handlers import router as payment_router
# from app.payment.webhook import router as webhook_router
# from app.payment.newsletter import schedule_paid_newsletters
# from app.middleware.database import DatabaseMiddleware

# import os

# # Загружаем переменные из .env
# BOT_TOKEN = os.getenv("BOT_TOKEN")
# WEBHOOK_URL = os.getenv("WEBHOOK_URL")  # Например: https://19a60a9d93db.ngrok-free.app
# PORT = int(os.getenv("PORT", 8000))

# # Глобальные переменные
# bot: Bot
# dp: Dispatcher


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     # Создаём таблицы
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.create_all)

#     # Инициализируем бота и диспетчера
#     global bot, dp
#     bot = Bot(token=BOT_TOKEN)
#     dp = Dispatcher()

#     # Подключаем middleware
#     dp.update.outer_middleware(DatabaseMiddleware(async_session_maker))

#     # Подключаем роутеры
#     dp.include_router(user_router)
#     dp.include_router(admin_router)
#     dp.include_router(payment_router)

#     # Запускаем фоновую задачу
#     asyncio.create_task(schedule_paid_newsletters(bot))

#     # Устанавливаем вебхук
#     webhook_url = f"{WEBHOOK_URL}/{BOT_TOKEN}"
#     await bot.set_webhook(webhook_url)
#     print(f"✅ Webhook установлен: {webhook_url}")

#     # Регистрируем обработчик вебхука
#     handler = SimpleRequestHandler(dispatcher=dp, handle_in_background=False)
#     handler.register(app, path=f"/{BOT_TOKEN}")

#     yield

#     # Очистка при завершении
#     await bot.session.close()
#     await dp.storage.close()
#     print("❌ Бот остановлен")


# # Создаём FastAPI-приложение
# app = FastAPI(lifespan=lifespan)

# # Подключаем вебхук-роутер для Robokassa
# app.include_router(webhook_router, prefix="")







# # run.py
# import uvicorn
# import asyncio
# from fastapi import FastAPI
# from contextlib import asynccontextmanager
# from aiogram import Bot, Dispatcher
# from aiogram.webhook.fastapi import SimpleRequestHandler  
# from app.database.data import async_session_maker, engine
# from app.database.models import Base
# from app.user.handlers import router as user_router
# from app.admin.handlers import router as admin_router
# from app.payment.handlers import router as payment_router
# from app.payment.webhook import router as webhook_router
# from app.payment.newsletter import schedule_paid_newsletters
# from app.middleware.database import DatabaseMiddleware

# import os

# BOT_TOKEN = os.getenv("BOT_TOKEN")
# WEBHOOK_URL = os.getenv("WEBHOOK_URL")
# PORT = int(os.getenv("PORT", 8000))

# bot: Bot
# dp: Dispatcher


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     # Создаём таблицы
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.create_all)

#     global bot, dp
#     bot = Bot(token=BOT_TOKEN)
#     dp = Dispatcher()

#     dp.update.outer_middleware(DatabaseMiddleware(async_session_maker))

#     dp.include_router(user_router)
#     dp.include_router(admin_router)
#     dp.include_router(payment_router)

#     asyncio.create_task(schedule_paid_newsletters(bot))

#     webhook_url = f"{WEBHOOK_URL}/{BOT_TOKEN}"
#     await bot.set_webhook(webhook_url)
#     print(f"✅ Webhook установлен: {webhook_url}")

#     # Регистрируем обработчик
#     handler = SimpleRequestHandler(dispatcher=dp)
#     handler.register(app, path=f"/{BOT_TOKEN}")

#     yield

#     await bot.session.close()
#     await dp.storage.close()


# app = FastAPI(lifespan=lifespan)
# app.include_router(webhook_router, prefix="")














# run.py
import uvicorn
import asyncio
import uvloop
from fastapi import FastAPI, Request
from contextlib import asynccontextmanager
from aiogram import Bot, Dispatcher
from aiogram.types import Update
from app.database.data import async_session_maker, engine
from app.database.models import Base
from app.user.handlers import router as user_router
from app.user.help import router as help_router
from app.admin.handlers import router as admin_router
from app.payment.handlers import router as payment_router
from app.payment.webhook import router as robokassa_router
from app.userbot.handlers import router as userbot_router
from app.userbot.monitoring import VacancyMonitor
from app.userbot.manager import UserbotManager
from app.payment.newsletter import schedule_paid_newsletters
from app.middleware.database import DatabaseMiddleware

import os

# Переменные
BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBHOOK_URL = os.getenv("WEBHOOK_URL")
PORT = int(os.getenv("PORT", 8000))

# Инициализация менеджера юзерботов
userbot_manager = UserbotManager(
    api_id=int(os.getenv("API_ID")),
    api_hash=os.getenv("API_HASH"),
    workdir=os.getenv("USERBOT_WORKDIR", "./sessions")
)

# Глобальные
dp: Dispatcher


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Создаём таблицы
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Инициализируем бота
    global bot, dp
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Подключаем middleware
    dp.update.outer_middleware(DatabaseMiddleware(async_session_maker))

    # Подключаем роутеры
    dp.include_router(admin_router)
    dp.include_router(payment_router)
    dp.include_router(user_router)
    dp.include_router(help_router)
    dp.include_router(userbot_router)
    
    # Загрузка юзерботов
    await userbot_manager.load_accounts()
    
    # Запуск мониторинга
    monitor = VacancyMonitor()
    asyncio.create_task(monitor.start())

    # Запускаем фоновую задачу
    asyncio.create_task(schedule_paid_newsletters(bot))

    print("Бот запущен...")

    # Устанавливаем вебхук Telegram
    webhook_set_url = f"{WEBHOOK_URL}/{BOT_TOKEN}"
    await bot.set_webhook(webhook_set_url)
    print(f"✅ Webhook установлен: {webhook_set_url}")

    yield

    # Очистка
    await bot.session.close()
    await dp.storage.close()
    print("❌ Бот остановлен")


# Создаём FastAPI-приложение
app = FastAPI(lifespan=lifespan)

# Подключаем вебхук Robokassa
app.include_router(robokassa_router, prefix="")


# Обработчик обновлений от Telegram
@app.post("/{token}")
async def bot_webhook(request: Request, token: str):
    if token != BOT_TOKEN:
        return {"error": "Invalid token"}, 403

    try:
        # Получаем JSON и преобразуем в объект Update
        body = await request.json()
        update = Update.model_validate(body, from_attributes=True)

        # Передаём в диспетчер
        await dp.feed_update(bot, update)
        return {"ok": True}
    except Exception as e:
        print(f"❌ Ошибка обработки вебхука: {e}")
        return {"error": "Bad Request"}, 400


if __name__ == "__main__":
    print("✅ Запускаем uvicorn")
    uvloop.install()
    uvicorn.run("run:app", host="0.0.0.0", port=PORT, reload=True)