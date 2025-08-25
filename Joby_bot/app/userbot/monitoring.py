# app/userbot/monitoring.py
import os
import asyncio
import logging
from datetime import datetime, timedelta
from typing import List

from pyrogram import Client
from pyrogram.types import Message
from sqlalchemy import select

from app.userbot.manager import UserbotManager
from app.userbot.vacancy_finder import find_vacancies
from app.database.data import async_session_maker
from app.database.models import Vacancy, Chat
from app.config import ADMIN_GROUP_ID

logger = logging.getLogger(__name__)
# Инициализация менеджера юзерботов
userbot_manager = UserbotManager(
    api_id=int(os.getenv("API_ID")),
    api_hash=os.getenv("API_HASH"),
    workdir=os.getenv("USERBOT_WORKDIR", "./sessions")
)

class VacancyMonitor:
    def __init__(self):
        self.polling_interval = 300  # Каждые 5 минут
        self.look_back_hours = 24     # Искать вакансии за последние 24 часа
        self.processed_messages = set()

    async def start(self):
        """Запуск мониторинга"""
        logger.info("✅ Мониторинг чатов запущен")
        while True:
            try:
                await self.poll_chats()
                await asyncio.sleep(self.polling_interval)
            except Exception as e:
                logger.error(f"❌ Ошибка в мониторинге: {e}")
                await asyncio.sleep(60)

    async def poll_chats(self):
        """Опрос всех активных чатов через доступные юзерботы"""
        async with async_session_maker() as db:
            # Получаем все активные чаты
            result = await db.execute(select(Chat).where(Chat.is_active == True))
            chats = result.scalars().all()

            if not chats:
                logger.info("⚠️ Нет активных чатов для мониторинга")
                return

            # Получаем юзербота
            try:
                userbot = userbot_manager.get_next_userbot()
            except RuntimeError as e:
                logger.error(f"❌ Нет доступных юзерботов: {e}")
                return

            for chat in chats:
                try:
                    await self.check_chat_for_vacancies(userbot, db, chat)
                    await asyncio.sleep(2)  # Задержка между чатами
                except Exception as e:
                    logger.error(f"❌ Ошибка при проверке чата {chat.title} ({chat.chat_id}): {e}")

    async def check_chat_for_vacancies(self, userbot: Client, db, chat: Chat):
        """Проверка чата на наличие новых вакансий"""
        cutoff_time = datetime.now() - timedelta(hours=self.look_back_hours)

        try:
            async for message in userbot.get_chat_history(chat.chat_id, limit=50):
                if message.date.replace(tzinfo=None) < cutoff_time:
                    break  # Старые сообщения — выходим

                if message.id in self.processed_messages:
                    continue

                text = (message.text or message.caption or "").strip()
                if not text:
                    continue

                if find_vacancies(text):
                    # Проверяем дубликат
                    is_duplicate = await self.is_duplicate_vacancy(db, text, message.from_user.id if message.from_user else None)
                    if is_duplicate:
                        self.processed_messages.add(message.id)
                        continue

                    # Сохраняем вакансию
                    media_info = self.extract_media_info(message)
                    vacancy = Vacancy(
                        user_id=message.from_user.id if message.from_user else 0,
                        username=message.from_user.username if message.from_user else None,
                        text=text,
                        media=media_info["file_id"] if media_info else None,
                        media_type=media_info["type"] if media_info else None,
                        source_chat_id=chat.chat_id,
                        source_message_id=message.id,
                        is_approved=True,
                        created_at=message.date
                    )
                    db.add(vacancy)
                    self.processed_messages.add(message.id)
                    await db.commit()

                    # Оповещаем админов
                    await self.notify_admins(vacancy)

                    logger.info(f"✅ Найдена вакансия в чате {chat.title}: {text[:100]}...")
        except Exception as e:
            logger.error(f"❌ Ошибка при чтении истории чата {chat.chat_id}: {e}")

    async def is_duplicate_vacancy(self, db, text: str, user_id: int) -> bool:
        from app.database.data import is_duplicate_vacancy
        return await is_duplicate_vacancy(db, text, user_id)

    def extract_media_info(self, message: Message):
        if message.photo:
            return {"file_id": message.photo[-1].file_id, "type": "photo"}
        elif message.video:
            return {"file_id": message.video.file_id, "type": "video"}
        elif message.document:
            return {"file_id": message.document.file_id, "type": "document"}
        elif message.animation:
            return {"file_id": message.animation.file_id, "type": "animation"}
        return None

    async def notify_admins(self, vacancy: Vacancy):
        """Отправка уведомления в админ-группу"""
        try:
            text = (
                f"🔍 <b>Найдена вакансия</b>\n"
                f"👤 От: {vacancy.username or 'Аноним'}\n"
                f"💬 Текст: {vacancy.text[:200]}...\n"
                f"📌 Из чата: {vacancy.source_chat_id}"
            )
            if vacancy.media and vacancy.media_type == "photo":
                await userbot_manager.clients[0].send_photo(ADMIN_GROUP_ID, vacancy.media, caption=text, parse_mode="HTML")
            else:
                await userbot_manager.clients[0].send_message(ADMIN_GROUP_ID, text, parse_mode="HTML")
        except Exception as e:
            logger.error(f"❌ Не удалось уведомить админов: {e}")