# app/payment/newsletter.py
import asyncio
from datetime import datetime, timedelta
from sqlalchemy import select
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest

from app.database.crud import get_active_paid_subscribers, save_post_sent
from app.database.data import async_session_maker
from app.database.models import PaidPostLog, User

# Список полезных постов
PAID_POSTS = [
    ("Как клиент выбирает подрядчика: взгляд из закулис", "https://teletype.in/@anastasia_adss/F_AeLDrQtVP"),
    ("Как директологу выстроить долгосрочные отношения с клиентом", "https://teletype.in/@anastasia_adss/ZscYTA9oK-3"),
    ("Чек-лист продающего аудита сайта для клиента", "https://teletype.in/@anastasia_adss/8VWJhFV1fWe"),
    ("Мышление директолога: почему клиенты чувствуют твою неуверенность", "https://teletype.in/@anastasia_adss/lILds3_DRZK"),
    ("Шаблоны продающих созвонов для директолога", "https://teletype.in/@anastasia_adss/OeGnTG-z1jl"),
    ("Ты застрял: почему клиенты уходят, а реклама перестала работать", "https://teletype.in/@anastasia_adss/BT3UMGEiEz2"),
    ("Тайм-менеджмент для директолога: как успевать больше и не гореть", "https://teletype.in/@anastasia_adss/DElbK4Y2fA1"),
    ("Чек-лист продающего аудита рекламной кампании", "https://teletype.in/@anastasia_adss/tjLdOE-UHuz"),
    ("Почему клиенты читают ваш отклик, но не отвечают?", "https://teletype.in/@anastasia_adss/yzcLb9W7Oi9"),
    ("Как делать продающие отчёты, чтобы клиенты продлевали сотрудничество", "https://teletype.in/@anastasia_adss/tBgZ_sZsMpx"),
    ("Несезон у директолога: что делать, когда клиенты пропадают?", "https://teletype.in/@anastasia_adss/j3CRvGExBAu"),
]

async def schedule_paid_newsletters(bot: Bot):
    """Раз в 2 недели отправляет полезный пост ТОЛЬКО платным подписчикам"""
    while True:
        now = datetime.now()

        # Ждём субботы или воскресенья
        if now.weekday() not in (5, 6):
            await asyncio.sleep(3600)  # Проверяем каждый час
            continue

        # Проверяем, был ли уже пост на этой неделе
        week_start = now - timedelta(days=now.weekday())  # Понедельник этой недели
        async with async_session_maker() as db:
            # Получаем всех платных подписчиков
            users = await get_active_paid_subscribers(db)

            for user in users:
                # Проверяем, был ли уже пост на этой неделе
                result = await db.execute(
                    select(PaidPostLog.sent_at)
                    .join(User)
                    .where(
                        User.telegram_id == user.telegram_id,
                        PaidPostLog.sent_at >= week_start
                    )
                    .order_by(PaidPostLog.sent_at.desc())
                    .limit(1)
                )
                last_sent = result.scalar()

                if last_sent and last_sent >= week_start:
                    continue  # Уже отправляли на этой неделе

                # Определяем следующий пост
                result = await db.execute(
                    select(PaidPostLog.post_index)
                    .join(User)
                    .where(User.telegram_id == user.telegram_id)
                    .order_by(PaidPostLog.sent_at.desc())
                    .limit(1)
                )
                last_index = result.scalar()
                next_index = 0 if last_index is None else (last_index + 1) % len(PAID_POSTS)
                title, url = PAID_POSTS[next_index]

                text = (
                    f"<b>Полезный пост №{next_index + 1}</b>\n"
                    "Эти полезняшки выходят раз в 2 недели.\n\n"
                    f"<b>{title}</b>\n"
                    f"🔗 <a href='{url}'>Читать полностью</a>"
                )

                try:
                    sent_message = await bot.send_message(
                        chat_id=user.telegram_id,
                        text=text,
                        parse_mode='HTML',
                        disable_web_page_preview=False
                    )
                    # Закрепляем сообщение
                    await bot.pin_chat_message(
                        chat_id=user.telegram_id,
                        message_id=sent_message.message_id,
                        disable_notification=True
                    )
                    # Сохраняем факт отправки
                    await save_post_sent(db, user.telegram_id, next_index)
                except TelegramForbiddenError:
                    print(f"❌ Пользователь {user.telegram_id} заблокировал бота")
                except Exception as e:
                    print(f"❌ Ошибка при отправке поста {user.telegram_id}: {e}")

        # Ждём до следующего дня
        await asyncio.sleep(86400)