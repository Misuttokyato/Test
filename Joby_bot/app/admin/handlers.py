import os
import json
import random
import asyncio
from typing import Union
from aiogram import Router, F, Bot
from aiogram.filters import Command, StateFilter
from aiogram.types import Message, CallbackQuery, InputMediaPhoto, InputMediaDocument, InputMediaVideo, InputMediaAnimation
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from datetime import datetime, timedelta
from collections import defaultdict

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import NoResultFound


from app.database.models import User, Subscription, Vacancy, BlacklistedUser, UserBot
from app.database.data import async_session_maker
from app.config import ADMIN_GROUP_ID
from app.keyboards.InlineKb import (
    get_admin_keyboard,
    get_stats_period_keyboard,
    get_broadcast_audience_keyboard,
    get_broadcast_confirm_keyboard,
    get_subscription_actions_keyboard,
    get_payment_link_period_keyboard,
    get_vacancy_actions_keyboard,
    back_to_admin_stats_keyboard,
    get_back_to_admin_keyboard,
    get_confirm_end_subscription_keyboard,
    back_to_admin_subscription_keyboard,
    back_admin_subscription_id_keyboard,
    back_to_admin_link_period_keyboard,
    get_vacancy_response_keyboard,
    get_vacancy_search_keyboard,
    get_blacklisted_user_keyboard,
    get_confirm_unban_keyboard,
    get_vacancy_view_keyboard,
    get_vacancy_add_keyboard,
    get_vacancy_delete_keyboard,
    get_blacklist_page_keyboard,
    get_back_to_blacklist_keyboard,
    get_rejection_reason_keyboard,
    get_vacancy_moderation_keyboard,
    get_userbot_menu_keyboard,
    get_back_userbot_menu_keyboard,
    get_cancel_reply_keyboard,
    get_support_reply_keyboard
)
from app.database.crud import (
    create_user,
    get_user, 
    get_active_subscription, 
    create_subscription, 
    get_feedback_by_user, 
    is_duplicate_vacancy, 
    get_active_subscribers)

from app.user.handlers import pending_reminder_tasks, pending_reminder_messages, pending_vacancies, sub_end_confirm
from app.user.help import media_group_lock, pending_albums
from app.states import (
    AdminStats,
    AdminBroadcast,
    AdminSubscription,
    AdminVacancy,
    VacancySearch,
    VacancyAdd,
    VacancyDelete,
    BlacklistAdd,
    UserBotAdd,
    HelpSupport
)

YOUR_SUPERADMIN_ID = int(os.getenv("SUPERADMIN_ID"))
FEEDBACK_CHANNEL_ID = int(os.getenv("FEEDBACK_CHANNEL_ID"))

BLACKLIST_PAGE_SIZE = 10

# Префиксы и эмодзи
PREFIXES = [
    "Нашёл", "Нарыл", "Откопал", "Принёс", "Достал", "Раздобыл", "Принюхался и нашёл",
    "Урвал", "Поймал", "Выцепил", "Тащу", "Схватил", "Выследил", "Засёк"
]

EMOJIS = ["🐶", "❤️‍🔥", "🔥", "👇", "💘", "❤️", "😉", "🙂", "🙌", "👋"]

# Хранит сообщения из одного альбома
media_group_storage = defaultdict(list)
# Хранит таймеры для очистки
cleanup_tasks = {}

router = Router()


# --- Проверка прав администратора ---
async def is_admin(db: AsyncSession, user_id: int) -> bool:
    if user_id == YOUR_SUPERADMIN_ID:
        return True
    result = await db.execute(
        select(User).where(User.telegram_id == user_id, User.is_admin == True)
    )
    return result.scalars().first() is not None


# --- Основная админ-панель ---
@router.message(Command("admin"))
async def admin_panel(message: Message, db: AsyncSession):
    if not await is_admin(db, message.from_user.id):
        return await message.answer("🚫 Доступ запрещен")

    await message.answer("👨‍💻 Админ-панель Joby Bot", reply_markup=get_admin_keyboard())


# --- Статистика ---
@router.callback_query(F.data == "admin_stats")
async def admin_stats_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStats.choosing_period)
    await callback.message.edit_text("Выберите период:", reply_markup=get_stats_period_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("stats_"))
async def admin_stats_show(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    period_map = {
        "day": 1,
        "week": 7,
        "month": 30,
        "year": 365
    }
    period_key = callback.data.split("_")[1]
    days = period_map.get(period_key, 1)
    ago = datetime.now() - timedelta(days=days)

    # Отображаемое название периода
    display_period = {
        "day": "день",
        "week": "неделю",
        "month": "месяц",
        "year": "год"
    }.get(period_key, "период")

    # Пользователи
    total_users = (await db.execute(select(func.count(User.id)))).scalar()
    new_users = (await db.execute(
        select(func.count(User.id)).where(User.created_at >= ago)
    )).scalar()

    # Подписки
    active_subs = (await db.execute(
        select(func.count(Subscription.id)).where(
            Subscription.is_active == True,
            Subscription.end_date > datetime.now()
        )
    )).scalar()

    trial_subs = (await db.execute(
        select(func.count(Subscription.id)).where(
            Subscription.is_trial == True,
            Subscription.is_active == True,
            Subscription.end_date > ago
        )
    )).scalar()

    paid_subs = (await db.execute(
        select(func.count(Subscription.id)).where(
            Subscription.is_trial == False,
            Subscription.is_active == True,
            Subscription.end_date > ago
        )
    )).scalar()

    # Все пользователи, у которых была подписка
    result = await db.execute(
        select(User.telegram_id).distinct().join(Subscription)
    )
    users_with_any_sub = [row[0] for row in result.fetchall()]

    if not users_with_any_sub:
        expired_subs = 0
    else:
        # Те, у кого активная подписка
        active_result = await db.execute(
            select(Subscription.user_id).where(
                Subscription.is_active == True,
                Subscription.end_date > datetime.now()
            )
        )
        active_users = [row[0] for row in active_result.fetchall()]

        # Завершившие = были, но не активны
        expired_subs = len([uid for uid in users_with_any_sub if uid not in active_users])
    

    # Вакансии
    total_vacancies = (await db.execute(select(func.count(Vacancy.id)))).scalar()
    approved_vacancies = (await db.execute(
        select(func.count(Vacancy.id)).where(Vacancy.is_approved == True)
    )).scalar()
    rejected_vacancies = total_vacancies - approved_vacancies

    avg_text_length = (await db.execute(
        select(func.avg(func.length(Vacancy.text)))
    )).scalar() or 0

    text = (
        f"📊 <b>Статистика за {display_period}</b>\n\n"
        f"👥 <b>Пользователи:</b>\n"
        f"• Всего: {total_users}\n"
        f"• Новых: {new_users}\n\n"
        f"🔐 <b>Подписки:</b>\n"
        f"• Пробных: {trial_subs}\n"
        f"• Платных: {paid_subs}\n"
        f"• Завершивших: {expired_subs}\n\n"
        f"💼 <b>Вакансии:</b>\n"
        f"• Всего: {total_vacancies}\n"
        f"• Дошедших: {approved_vacancies}\n"
        f"• Недошедших: {rejected_vacancies}\n"
        f"• Средний размер текста: {int(avg_text_length)} символов"
    )

    await callback.message.edit_text(text, reply_markup=back_to_admin_stats_keyboard(), parse_mode='HTML')
    await state.clear()
    await callback.answer()

# --- Возврат в админ-панель ---
@router.callback_query(F.data == "back_to_admin")
async def back_to_admin(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    # Сбрасываем состояние
    await state.clear()

    # Проверяем, что пользователь — админ
    if not await is_admin(db, callback.from_user.id):
        return await callback.answer("🚫 Доступ запрещен", show_alert=True)

    # Редактируем сообщение: возвращаем главное меню
    try:
        await callback.message.edit_text(
            "👨‍💻 Админ-панель Joby Bot",
            reply_markup=get_admin_keyboard()
        )
    except Exception:
        # Если не получается edit_text (например, текст не изменился)
        await callback.message.answer(
            "👨‍💻 Админ-панель Joby Bot",
            reply_markup=get_admin_keyboard()
        )

    await callback.answer()


# --- Рассылка ---
@router.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_start(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.bot, callback.from_user.id):
        return await callback.answer("🚫 Доступ запрещен", show_alert=True)

    await state.set_state(AdminBroadcast.choosing_audience)
    await callback.message.edit_text("Кому отправить?", reply_markup=get_broadcast_audience_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("audience_"))
async def admin_broadcast_choose_audience(callback: CallbackQuery, state: FSMContext):
    audience_map = {
        "all": "all",
        "trial": "trial",
        "paid": "paid",
        "expired": "expired"
    }
    audience_key = callback.data.split("_")[1]
    audience = audience_map.get(audience_key)
    if not audience:
        return await callback.answer("❌ Неизвестная аудитория")

    await state.update_data(audience=audience)
    await state.set_state(AdminBroadcast.waiting_for_message)
    await callback.message.edit_text(
        "📩 Пришлите сообщение для рассылки (текст, фото, видео, стикер и т.д.).\n"
        "Используйте <b>Ответ</b> на это сообщение.",
        parse_mode='HTML'
    )
    await callback.answer()


@router.message(AdminBroadcast.waiting_for_message, F.media_group_id)
async def handle_album_part(message: Message, state: FSMContext):
    media_group_id = message.media_group_id
    media_group_storage[media_group_id].append(message)

    if media_group_id in cleanup_tasks:
        cleanup_tasks[media_group_id].cancel()

    async def flush_album():
        try:
            await asyncio.sleep(1)
            messages = media_group_storage.pop(media_group_id, [])
            if not messages:
                return

            first_message = messages[0]
            photos = [msg.photo[-1].file_id for msg in messages if msg.photo]
            if not photos:
                await first_message.answer("❌ Не удалось извлечь фото из альбома.")
                return

            caption = first_message.caption
            content = {
                "text": caption,
                "photos": photos,
                "media_group_id": media_group_id,
                "has_media": True
            }
            await state.update_data(content=content)
            await state.set_state(AdminBroadcast.confirming_broadcast)

            await first_message.answer(f"📎 Альбом из {len(photos)} фото готов к отправке.")
            if caption:
                await first_message.answer(f"📝 Подпись: {caption}", parse_mode="HTML")
            await first_message.answer("Готово! Отправляем?", reply_markup=get_broadcast_confirm_keyboard())
        finally:
            cleanup_tasks.pop(media_group_id, None)

    cleanup_tasks[media_group_id] = asyncio.create_task(flush_album())


@router.message(AdminBroadcast.waiting_for_message, ~F.media_group_id)
async def admin_broadcast_get_message(message: Message, state: FSMContext):
    content = {
        "text": message.text or message.caption,
        "photos": [],
        "video": None,
        "animation": None,
        "document": None,
        "sticker": None,
        "has_media": False,
        "media_group_id": None
    }

    if message.photo:
        content["photos"] = [message.photo[-1].file_id]
    elif message.video:
        content["video"] = message.video.file_id
    elif message.animation:
        content["animation"] = message.animation.file_id
    elif message.document:
        content["document"] = message.document.file_id
    elif message.sticker:
        content["sticker"] = message.sticker.file_id

    content["has_media"] = bool(content["photos"] or content["video"] or content["animation"] or content["document"] or content["sticker"])
    await state.update_data(content=content)
    await state.set_state(AdminBroadcast.confirming_broadcast)

    if content["photos"]:
        await message.answer_photo(photo=content["photos"][0], caption=content["text"], parse_mode="HTML")
    elif content["video"]:
        await message.answer_video(video=content["video"], caption=content["text"], parse_mode="HTML")
    elif content["animation"]:
        await message.answer_animation(animation=content["animation"], caption=content["text"], parse_mode="HTML")
    elif content["document"]:
        await message.answer_document(document=content["document"], caption=content["text"], parse_mode="HTML")
    elif content["sticker"]:
        await message.answer_sticker(sticker=content["sticker"])
    else:
        await message.answer(content["text"], parse_mode="HTML")

    await message.answer("Готово! Отправляем?", reply_markup=get_broadcast_confirm_keyboard())


@router.callback_query(F.data == "edit_broadcast", StateFilter(AdminBroadcast.confirming_broadcast))
async def admin_broadcast_edit(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminBroadcast.waiting_for_message)
    await callback.message.answer("Отправьте новое сообщение.")
    await callback.answer()


@router.callback_query(F.data == "confirm_broadcast", StateFilter(AdminBroadcast.confirming_broadcast))
async def admin_broadcast_confirm(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    await callback.answer()

    data = await state.get_data()
    content = data["content"]
    audience = data["audience"]
    sender_id = callback.from_user.id

    user_ids = await get_user_ids_by_audience(db, audience)
    user_ids = [uid for uid in user_ids if uid != sender_id]

    sent = 0
    failed = 0

    for user_id in user_ids:
        try:
            if content["media_group_id"] and len(content["photos"]) > 1:
                media = [InputMediaPhoto(media=file_id) for file_id in content["photos"]]
                if content["text"]:
                    media[0].caption = content["text"]
                    media[0].parse_mode = "HTML"
                await callback.bot.send_media_group(chat_id=user_id, media=media)
            elif content["photos"]:
                await callback.bot.send_photo(
                    chat_id=user_id,
                    photo=content["photos"][0],
                    caption=content["text"],
                    parse_mode="HTML"
                )
            elif content["video"]:
                await callback.bot.send_video(
                    chat_id=user_id,
                    video=content["video"],
                    caption=content["text"],
                    parse_mode="HTML"
                )
            elif content["animation"]:
                await callback.bot.send_animation(
                    chat_id=user_id,
                    animation=content["animation"],
                    caption=content["text"],
                    parse_mode="HTML"
                )
            elif content["document"]:
                await callback.bot.send_document(
                    chat_id=user_id,
                    document=content["document"],
                    caption=content["text"],
                    parse_mode="HTML"
                )
            elif content["sticker"]:
                await callback.bot.send_sticker(
                    chat_id=user_id,
                    sticker=content["sticker"]
                )
            elif content["text"]:
                await callback.bot.send_message(
                    chat_id=user_id,
                    text=content["text"],
                    parse_mode="HTML"
                )
            sent += 1
        except Exception as e:
            failed += 1
            print(f"❌ Ошибка отправки пользователю {user_id}: {e}")

    try:
        await callback.message.edit_text(
        f"📬 Рассылка завершена!\n✅ Отправлено: {sent}\n❌ Не удалось: {failed}",
        reply_markup=get_admin_keyboard()
    )
    except Exception as e:
        if "message is not modified" in str(e):
            pass  # Можно проигнорировать
        else:
            print(f"Ошибка редактирования: {e}")
    await state.clear()


async def get_user_ids_by_audience(db: AsyncSession, audience: str) -> list[int]:
    if audience == "trial":
        result = await db.execute(
            select(User.telegram_id).join(Subscription).where(
                Subscription.is_trial == True,
                Subscription.is_active == True
            )
        )
        return [row[0] for row in result.fetchall()]

    elif audience == "paid":
        result = await db.execute(
            select(User.telegram_id).join(Subscription).where(
                Subscription.is_trial == False,
                Subscription.is_active == True
            )
        )
        return [row[0] for row in result.fetchall()]

    elif audience == "expired":
        result = await db.execute(
            select(User.telegram_id).distinct().join(Subscription)
        )
        users_with_any_sub = [row[0] for row in result.fetchall()]

        active_result = await db.execute(
            select(Subscription.user_id).where(
                Subscription.is_active == True,
                Subscription.end_date > datetime.now()
            )
        )
        active_users = [row[0] for row in active_result.fetchall()]
        return [uid for uid in users_with_any_sub if uid not in active_users]

    else:
        result = await db.execute(select(User.telegram_id))
        return [row[0] for row in result.fetchall()]



# --- Подписки ---
@router.callback_query(F.data == "admin_subscriptions")
async def admin_subscriptions_menu(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.bot, callback.from_user.id):
        return await callback.answer("🚫 Доступ запрещен", show_alert=True)

    await state.set_state(AdminSubscription.choosing_action)
    await callback.message.edit_text(
        "🔐 Управление подписками",
        reply_markup=get_subscription_actions_keyboard()
    )
    await callback.answer()


# --- Продлить подписку ---
@router.callback_query(F.data == "sub_extend", AdminSubscription.choosing_action)
async def sub_extend_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSubscription.entering_user_id)
    await callback.message.edit_text("🆔 Введите ID пользователя:", reply_markup=back_to_admin_subscription_keyboard())
    await callback.answer()


@router.message(AdminSubscription.entering_user_id)
async def sub_extend_enter_id(message: Message, state: FSMContext, db: AsyncSession):
    try:
        user_id = int(message.text)
    except ValueError:
        return await message.answer("❌ Ошибка: введите корректный числовой ID.")

    # Проверим, есть ли пользователь
    user = await get_user(db, user_id)
    if not user:
        return await message.answer("❌ Пользователь не найден в базе.")

    await state.update_data(user_id=user_id)
    await state.set_state(AdminSubscription.entering_days)
    await message.answer("📅 Введите количество дней для продления:", reply_markup=back_admin_subscription_id_keyboard())


@router.message(AdminSubscription.entering_days)
async def sub_extend_enter_days(message: Message, state: FSMContext, db: AsyncSession):
    try:
        days = int(message.text)
    except ValueError:
        return await message.answer("❌ Ошибка: введите число.")

    data = await state.get_data()
    user_id = data["user_id"]

    if user_id in pending_reminder_tasks:
        pending_reminder_tasks[user_id].cancel()
        pending_reminder_tasks.pop(user_id, None)

    if user_id in pending_reminder_messages:
        msg_id, chat_id = pending_reminder_messages[user_id]
        try:
            await message.bot.delete_message(chat_id, msg_id)
        except:
            pass
        pending_reminder_messages.pop(user_id, None)

    # Продлеваем подписку
    sub = await get_active_subscription(db, user_id)
    if not sub:
        await create_subscription(db, user_id, is_trial=False, days=days)
    else:
        sub.end_date = sub.end_date + timedelta(days=days)
        sub.is_active = True
        await db.commit()

    await message.answer(f"✅ Подписка пользователя {user_id} продлена на {days} дней.")
    await message.answer("🔐 Управление подписками", reply_markup=get_subscription_actions_keyboard())
    await state.clear()

# --- Завершить подписку ---
@router.callback_query(F.data == "sub_end", AdminSubscription.choosing_action)
async def sub_end_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSubscription.entering_user_id_sub_end)
    await callback.message.edit_text("🆔 Введите ID пользователя для завершения:", reply_markup=back_to_admin_subscription_keyboard())
    await callback.answer()


@router.message(AdminSubscription.entering_user_id_sub_end, AdminSubscription.entering_user_id_sub_end)
async def sub_end_enter_id(message: Message, state: FSMContext, db: AsyncSession):
    try:
        user_id = int(message.text)
    except ValueError:
        return await message.answer("❌ Ошибка: введите корректный числовой ID.")

    user = await get_user(db, user_id)
    if not user:
        return await message.answer("❌ Пользователь не найден.")

    sub = await get_active_subscription(db, user_id)
    if not sub:
        return await message.answer("❌ У пользователя нет активной подписки.")

    await state.update_data(user_id=user_id)
    await state.set_state(AdminSubscription.confirming_end)

    await message.answer(
        f"Вы уверены, что хотите завершить подписку у пользователя {user_id}?",
        reply_markup=get_confirm_end_subscription_keyboard()
    )


# --- Изменить ссылку на оплату ---
@router.callback_query(F.data == "sub_change_link", AdminSubscription.choosing_action)
async def sub_change_link_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSubscription.changing_payment_link_period)
    await callback.message.edit_text("Выберите период:", reply_markup=get_payment_link_period_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("link_"), AdminSubscription.changing_payment_link_period)
async def sub_change_link_choose_period(callback: CallbackQuery, state: FSMContext):
    period_map = {
        "week": "sub_week_link",
        "month": "sub_month_link",
        "3month": "sub_3month_link"
    }
    period_key = callback.data.split("_")[1]
    period_code = period_map.get(period_key)

    if not period_code:
        return await callback.answer("❌ Неизвестный период")
    
    display_period = {
        "week": "1 неделя",
        "month": "1 месяц",
        "3month": "3 месяца"
    }.get(period_key, "период")

    await state.update_data(link_period=period_code)
    await state.set_state(AdminSubscription.entering_payment_link)
    await callback.message.edit_text(f"🔗 Отправьте новую ссылку для тарифа <b>{display_period}</b>:", parse_mode='HTML', 
                                     reply_markup=back_to_admin_link_period_keyboard())
    await callback.answer()


@router.message(AdminSubscription.entering_payment_link)
async def sub_change_link_enter_url(message: Message, state: FSMContext):
    url = message.text.strip()
    if not url.startswith("http"):
        return await message.answer("❌ Ошибка: введите корректную ссылку (начинается с http или https)")

    data = await state.get_data()
    period_code = data["link_period"]

    # Здесь можно сохранить в базу или в .env (для простоты — в память или файл)
    # В реальном проекте — лучше в отдельную таблицу `PaymentLinks`
    # Пока просто логируем
    await message.answer(f"✅ Ссылка для '{period_code}' обновлена:\n{url}")
    await message.answer("🔐 Управление подписками", reply_markup=get_subscription_actions_keyboard())
    await state.clear()


# --- Кнопка "Назад" из ввода дней → к вводу ID ---
@router.callback_query(F.data == "sub_extend")
async def back_to_enter_user_id(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSubscription.entering_user_id)
    await callback.message.edit_text("🆔 Введите ID пользователя:", reply_markup=back_to_admin_subscription_keyboard())
    await callback.answer()


# --- Кнопка "Назад" из подтверждения завершения → к вводу ID ---
@router.callback_query(F.data == "sub_end")
async def back_to_enter_user_id_sub_end(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSubscription.entering_user_id_sub_end)
    await callback.message.edit_text("🆔 Введите ID пользователя для завершения:", reply_markup=back_to_admin_subscription_keyboard())
    await callback.answer()


# --- Кнопка "Назад" из ввода ссылки → к выбору периода ---
@router.callback_query(F.data == "sub_change_link")
async def back_to_choose_period(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSubscription.changing_payment_link_period)
    await callback.message.edit_text("Выберите период:", reply_markup=get_payment_link_period_keyboard())
    await callback.answer()


# --- Управление вакансиями ---
@router.callback_query(F.data == "admin_vacancies")
async def admin_vacancies(callback: CallbackQuery):
    await callback.message.edit_text("💼 Управление вакансиями", reply_markup=get_vacancy_actions_keyboard())
    await callback.answer()


# --- Назначение админа: /make_admin <id> ---
@router.message(Command("make_admin"))
async def make_admin(message: Message, db: AsyncSession):
    if not await is_admin(db, message.from_user.id):
        return await message.answer("🚫 Доступ запрещен")

    # Получаем ID из команды: /make_admin 123456789
    try:
        target_id = int(message.text.split()[1])
    except (IndexError, ValueError):
        return await message.answer("UsageId: /make_admin <user_id>")

    user = await get_user(db, target_id)
    if not user:
        return await message.answer("❌ Пользователь не найден в базе данных.")

    if user.is_admin:
        return await message.answer(f"✅ Пользователь {target_id} уже является админом.")

    # Делаем админом
    user.is_admin = True
    await db.commit()

    await message.answer(f"✅ Пользователь {target_id} успешно назначен администратором.")
    await message.bot.send_message(
        target_id,
        "🎉 Поздравляем! Вам выданы права администратора в боте Joby."
    )


# --- Список админов: /admin_list ---
@router.callback_query(F.data == "admin_list")
async def show_admin_list(callback: CallbackQuery, db: AsyncSession):
    if not await is_admin(db, callback.from_user.id):
        return await callback.answer("🚫 Доступ запрещен", show_alert=True)

    result = await db.execute(select(User).where(User.is_admin == True))
    admins = result.scalars().all()

    if not admins:
        return await callback.message.answer("📭 Список админов пуст.")

    lines = ["👨‍💻 <b>Список администраторов</b>:\n"]
    for admin in admins:
        name = admin.first_name
        username = f"@{admin.username}" if admin.username else "нет"
        # ✅ Теперь сравнение int с int — сработает
        is_super = "🟢 (Суперадмин)" if admin.telegram_id == YOUR_SUPERADMIN_ID else "⚪️"
        lines.append(f"• {name} ({admin.telegram_id}) | {username} {is_super}")

    await callback.message.edit_text("\n".join(lines), reply_markup=get_back_to_admin_keyboard(), parse_mode="HTML")
    await callback.answer()


# --- Модерация отзыва: опубликовать ---
@router.callback_query(F.data.startswith("publish_feedback_"))
async def publish_feedback(callback: CallbackQuery, db: AsyncSession):
    # Убираем проверку по ID — любой в группе может опубликовать
    user_id = int(callback.data.split("_")[-1])
    user = await get_user(db, user_id)
    if not user:
        return await callback.answer("❌ Пользователь не найден", show_alert=True)

    feedback = await get_feedback_by_user(db, user_id)
    if not feedback:
        return await callback.answer("❌ Отзыв не найден", show_alert=True)

    username = f"@{user.username}" if user.username else "аноним"
    text = f"🌟 Отзыв от {username}:\n\n{feedback.text}"

    try:
        await callback.bot.send_message(
            chat_id=FEEDBACK_CHANNEL_ID,
            text=text
        )
        await callback.answer("✅ Отзыв опубликован в канале!")
    except Exception as e:
        await callback.answer(f"❌ Не удалось опубликовать: {e}", show_alert=True)
        return

    # Удаляем сообщение с модерацией
    try:
        await callback.message.delete()
    except:
        pass


# --- Модерация отзыва: удалить ---
@router.callback_query(F.data.startswith("delete_feedback_"))
async def delete_feedback(callback: CallbackQuery):
    try:
        await callback.message.edit_text("🗑 Отзыв отклонён и удалён из модерации")
        await callback.answer("Отзыв удалён")
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}", show_alert=True)


# --- Добавить вакансию ---
@router.callback_query(F.data == "vac_add")
async def start_add_vacancy(callback: CallbackQuery, state: FSMContext):
    await state.set_state(VacancyAdd.waiting_for_content)
    await callback.message.edit_text("Отправьте текст и/или медиа для новой вакансии:", reply_markup=get_vacancy_add_keyboard())
    await callback.answer()


# @router.message(VacancyAdd.waiting_for_content, F.media_group_id)
# async def add_vacancy_album_part(message: Message, state: FSMContext):
#     media_group_id = message.media_group_id
#     media_group_storage[media_group_id].append(message)

#     if media_group_id in cleanup_tasks:
#         cleanup_tasks[media_group_id].cancel()

#     async def flush_album():
#         try:
#             await asyncio.sleep(1)
#             messages = media_group_storage.pop(media_group_id, [])
#             if not messages:
#                 return

#             first_message = messages[0]
#             text = (first_message.text or first_message.caption or "").strip()
#             photos = [msg.photo[-1].file_id for msg in messages if msg.photo]
#             videos = [msg.video.file_id for msg in messages if msg.video]
#             documents = [msg.document.file_id for msg in messages if msg.document]

#             if not text:
#                 await first_message.answer("❌ Нельзя добавить пустую вакансию.")
#                 return

#             db = async_session_maker()
#             if await is_duplicate_vacancy(db, text=text, user_id=first_message.from_user.id):
#                 await first_message.answer("❌ Вы уже добавляли вакансию с таким текстом.")
#                 return

#             user = await get_user(db, first_message.from_user.id)
#             if not user:
#                 user = await create_user(
#                     db,
#                     user_id=first_message.from_user.id,
#                     username=first_message.from_user.username,
#                     first_name=first_message.from_user.first_name,
#                     last_name=first_message.from_user.last_name
#                 )
#                 await db.commit()

#             vac = Vacancy(
#                 user_id=user.telegram_id,
#                 text=text,
#                 is_approved=True,
#                 created_at=datetime.now()
#             )
#             db.add(vac)
#             await db.commit()
#             await db.refresh(vac)

#             # Рассылка
#             subscribers = await get_active_subscribers(db)
#             sent_message_ids = []
#             sent_to_users = []
#             failed = 0
            
#             for sub in subscribers:
#                 try:
#                     # ✅ Исключаем отправителя
#                     # if sub.telegram_id == first_message.from_user.id:
#                     #     continue

#                     prefix = random.choice(PREFIXES)
#                     emoji = random.choice(EMOJIS)
#                     prefix_text = f"{prefix} новую вакансию! {emoji}"
#                     full_caption = f"{prefix_text}\n\n{text}"

#                     # Внутри цикла рассылки
#                     if photos:
#                         media = [InputMediaPhoto(media=file_id) for file_id in photos]
#                         media[0].caption = full_caption
#                         media[0].parse_mode = "HTML"
                        
#                         try:
#                             # Отправляем альбом
#                             sent_messages = await first_message.bot.send_media_group(
#                                 chat_id=sub.telegram_id,
#                                 media=media
#                             )
#                             # Сохраняем ID всех сообщений альбома
#                             album_message_ids = [msg.message_id for msg in sent_messages]
#                             sent_message_ids.extend(album_message_ids)
                            
#                             # Отправляем кнопки под альбомом
#                             last_msg_id = sent_messages[-1].message_id
#                             button_message = await first_message.bot.send_message(
#                                 chat_id=sub.telegram_id,
#                                 text="👇 Реагируй на вакансию:",
#                                 reply_markup=get_vacancy_response_keyboard(
#                                     vac.id,
#                                     first_name=first_message.from_user.first_name,
#                                     last_name=first_message.from_user.last_name,
#                                     username=first_message.from_user.username
#                                 ),
#                                 reply_to_message_id=last_msg_id
#                             )
#                             # Сохраняем ID сообщения с кнопками
#                             sent_message_ids.append(button_message.message_id)
                            
#                         except Exception as e:
#                             failed += 1
#                             print(f"Ошибка рассылки фото-альбома: {e}")
                            
#                     elif videos:
#                         sent = await first_message.bot.send_video(
#                             chat_id=sub.telegram_id,
#                             video=videos[0],
#                             caption=full_caption,
#                             reply_markup=get_vacancy_response_keyboard(
#                                 vac.id,
#                                 first_name=first_message.from_user.first_name,
#                                 last_name=first_message.from_user.last_name,
#                                 username=first_message.from_user.username
#                             ),
#                             parse_mode="HTML"
#                         )
#                         sent_message_ids.append(sent.message_id)
                        
#                     elif documents:
#                         sent = await first_message.bot.send_document(
#                             chat_id=sub.telegram_id,
#                             document=documents[0],
#                             caption=full_caption,
#                             reply_markup=get_vacancy_response_keyboard(
#                                 vac.id,
#                                 first_name=first_message.from_user.first_name,
#                                 last_name=first_message.from_user.last_name,
#                                 username=first_message.from_user.username
#                             ),
#                             parse_mode="HTML"
#                         )
#                         sent_message_ids.append(sent.message_id)
                        
#                     else:
#                         sent = await first_message.bot.send_message(
#                             chat_id=sub.telegram_id,
#                             text=full_caption,
#                             reply_markup=get_vacancy_response_keyboard(
#                                 vac.id,
#                                 first_name=first_message.from_user.first_name,
#                                 last_name=first_message.from_user.last_name,
#                                 username=first_message.from_user.username
#                             ),
#                             parse_mode="HTML"
#                         )
#                         sent_message_ids.append(sent.message_id)

#                     # Добавляем пользователя в список получателей
#                     sent_to_users.append(sub.telegram_id)
                        
#                 except Exception as e:
#                     failed += 1
#                     print(f"Ошибка рассылки: {e}")

#             # ✅ Сохраняем ID сообщений в базу данных
#             if sent_message_ids:
#                 vac.sent_message_ids = json.dumps(sent_message_ids)
#                 vac.sent_to_users = json.dumps(sent_to_users)
#                 await db.commit()

#             await first_message.answer("✅ Вакансия добавлена и отправлена подписчикам.")
#             await state.clear()

#         finally:
#             cleanup_tasks.pop(media_group_id, None)

#     cleanup_tasks[media_group_id] = asyncio.create_task(flush_album())


@router.message(VacancyAdd.waiting_for_content)
async def add_vacancy_single(message: Message, state: FSMContext, db: AsyncSession):
    text = (message.text or message.caption or "").strip()
    media = None
    media_type = None

    if message.photo:
        media = message.photo[-1].file_id
        media_type = "photo"
    elif message.video:
        media = message.video.file_id
        media_type = "video"
    elif message.document:
        media = message.document.file_id
        media_type = "document"
    elif message.animation:
        media = message.animation.file_id
        media_type = "animation"

    if not text:
        await message.answer("❌ Нельзя добавить пустую вакансию.")
        return

    if await is_duplicate_vacancy(db, text=text, user_id=message.from_user.id):
        await message.answer("❌ Вы уже добавляли вакансию с таким текстом.")
        return

    user = await get_user(db, message.from_user.id)
    if not user:
        user = await create_user(
            db,
            user_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name
        )
        await db.commit()

    vac = Vacancy(
        user_id=user.telegram_id,
        text=text,
        media=media,
        media_type=media_type,
        is_approved=True,
        created_at=datetime.now()
    )
    db.add(vac)
    await db.commit()
    await db.refresh(vac)

    # Рассылка
    subscribers = await get_active_subscribers(db)
    sent_message_ids = []
    sent_to_users = []
    failed = 0
    
    for sub in subscribers:
        try:
            # ✅ Исключаем отправителя
            # if sub.telegram_id == message.from_user.id:
            #     continue

            prefix = random.choice(PREFIXES)
            emoji = random.choice(EMOJIS)
            prefix_text = f"{prefix} новую вакансию! {emoji}"
            full_caption = f"{prefix_text}\n\n{text}"

            if media_type == "photo":
                sent = await message.bot.send_photo(
                    chat_id=sub.telegram_id,
                    photo=media,
                    caption=full_caption,
                    reply_markup=get_vacancy_response_keyboard(
                        vac.id,
                        first_name=message.from_user.first_name,
                        last_name=message.from_user.last_name,
                        username=message.from_user.username
                    ),
                    parse_mode="HTML"
                )
                sent_message_ids.append(sent.message_id)
                sent_to_users.append(sub.telegram_id)  # ✅ Добавляем пользователя
                
            elif media_type == "video":
                sent = await message.bot.send_video(
                    chat_id=sub.telegram_id,
                    video=media,
                    caption=full_caption,
                    reply_markup=get_vacancy_response_keyboard(
                        vac.id,
                        first_name=message.from_user.first_name,
                        last_name=message.from_user.last_name,
                        username=message.from_user.username
                    ),
                    parse_mode="HTML"
                )
                sent_message_ids.append(sent.message_id)
                sent_to_users.append(sub.telegram_id)  # ✅ Добавляем пользователя
                
            elif media_type == "document":
                sent = await message.bot.send_document(
                    chat_id=sub.telegram_id,
                    document=media,
                    caption=full_caption,
                    reply_markup=get_vacancy_response_keyboard(
                        vac.id,
                        first_name=message.from_user.first_name,
                        last_name=message.from_user.last_name,
                        username=message.from_user.username
                    ),
                    parse_mode="HTML"
                )
                sent_message_ids.append(sent.message_id)
                sent_to_users.append(sub.telegram_id)  # ✅ Добавляем пользователя
                
            elif media_type == "animation":
                sent = await message.bot.send_animation(
                    chat_id=sub.telegram_id,
                    animation=media,
                    caption=full_caption,
                    reply_markup=get_vacancy_response_keyboard(
                        vac.id,
                        first_name=message.from_user.first_name,
                        last_name=message.from_user.last_name,
                        username=message.from_user.username
                    ),
                    parse_mode="HTML"
                )
                sent_message_ids.append(sent.message_id)
                sent_to_users.append(sub.telegram_id)  # ✅ Добавляем пользователя
                
            else:
                sent = await message.bot.send_message(
                    chat_id=sub.telegram_id,
                    text=full_caption,
                    reply_markup=get_vacancy_response_keyboard(
                        vac.id,
                        first_name=message.from_user.first_name,
                        last_name=message.from_user.last_name,
                        username=message.from_user.username
                    ),
                    parse_mode="HTML"
                )
                sent_message_ids.append(sent.message_id)
                sent_to_users.append(sub.telegram_id)  # ✅ Добавляем пользователя

        except Exception as e:
            failed += 1
            print(f"Ошибка рассылки: {e}")
    
    # ✅ Сохраняем ID сообщений и пользователей
    if sent_message_ids and sent_to_users:
        vac.sent_message_ids = json.dumps(sent_message_ids)
        vac.sent_to_users = json.dumps(sent_to_users)
        await db.commit()

    await message.answer("✅ Вакансия добавлена в базу данных и отправлена пользователям.")
    await state.clear()


# --- Удалить вакансию ---
@router.callback_query(F.data == "vac_delete")
async def start_delete_vacancy(callback: CallbackQuery, state: FSMContext):
    await state.set_state(VacancyDelete.waiting_for_id)
    await callback.message.edit_text("🆔 Введите ID вакансии для удаления:", reply_markup=get_vacancy_delete_keyboard())
    await callback.answer()


@router.message(VacancyDelete.waiting_for_id)
async def delete_vacancy_by_id(message: Message, state: FSMContext, db: AsyncSession):
    try:
        vac_id = int(message.text)
    except ValueError:
        return await message.answer("❌ Ошибка: введите число.")

    result = await db.execute(select(Vacancy).where(Vacancy.id == vac_id))
    vac = result.scalars().first()
    if not vac:
        return await message.answer("❌ Вакансия не найдена.")

    deleted = 0

    # Удаляем сообщения
    if vac.sent_message_ids and vac.sent_to_users:
        try:
            msg_ids = json.loads(vac.sent_message_ids)
            user_ids = json.loads(vac.sent_to_users)

            # ✅ Убедимся, что это списки и они одинаковой длины
            if isinstance(msg_ids, list) and isinstance(user_ids, list) and len(msg_ids) == len(user_ids):
                for user_id, msg_id in zip(user_ids, msg_ids):
                    try:
                        await message.bot.delete_message(chat_id=user_id, message_id=msg_id)
                        deleted += 1
                    except Exception as e:
                        print(f"Ошибка удаления у {user_id}: {e}")
            else:
                print(f"❌ Несоответствие данных: msg_ids={msg_ids}, user_ids={user_ids}")
                
        except Exception as e:
            print(f"Ошибка парсинга message_ids: {e}")

    # Удаляем из БД
    await db.delete(vac)
    await db.commit()

    await message.answer(f"✅ Вакансия {vac_id} удалена из базы данных и чатов пользователей.")
    await state.clear()


@router.message(VacancySearch.waiting_for_id)
async def search_vacancy_by_id(message: Message, state: FSMContext, db: AsyncSession):
    try:
        vac_id = int(message.text)
    except ValueError:
        return await message.answer("❌ Введите корректный ID (число).")

    result = await db.execute(select(Vacancy).where(Vacancy.id == vac_id))
    vac = result.scalars().first()
    if not vac:
        return await message.answer("❌ Вакансия не найдена.")

    # Получаем информацию о пользователе
    user = await get_user(db, vac.user_id)
    username = f"@{user.username}" if user and user.username else "не указан"

    # Формируем информативный текст
    text = (
        f"💼 <b>Вакансия #{vac.id}</b>\n"
        f"👤 Автор: {username}\n"
        f"📅 {vac.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
        f"{vac.text}"
    )

    # Отправляем вакансию с медиа
    try:
        if vac.media and vac.media_type == "photo":
            await message.answer_photo(photo=vac.media, caption=text, parse_mode="HTML")
        elif vac.media and vac.media_type == "video":
            await message.answer_video(video=vac.media, caption=text, parse_mode="HTML")
        elif vac.media and vac.media_type == "document":
            await message.answer_document(document=vac.media, caption=text, parse_mode="HTML")
        elif vac.media and vac.media_type == "animation":
            await message.answer_animation(animation=vac.media, caption=text, parse_mode="HTML")
        else:
            await message.answer(text, parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Ошибка отправки медиа: {e}\n\n{text}", parse_mode="HTML")

    # Добавляем кнопки для управления вакансией
    await message.answer("📄 Вакансия загружена.", reply_markup=get_vacancy_view_keyboard(vac_id))

    await state.clear()


# --- Одобрение вакансии ---
@router.callback_query(F.data.startswith("approve_"))
async def approve_vacancy(callback: CallbackQuery, bot: Bot, db: AsyncSession):
    try:
        message_id = int(callback.data.split("_")[1])
        pending = pending_vacancies.get(message_id)
        if not pending:
            return await callback.answer("❌ Вакансия не найдена или уже обработана.")

        content = pending["content"]
        user_id = pending["user_id"]
        username = pending["username"]
        media_type = pending["media_type"]

        # Нормализуем текст
        text = (content["text"] or "").strip()
        if not text:
            text = "Без текста"

        # ✅ Проверка дубликата: только по тексту и user_id
        if await is_duplicate_vacancy(db, text=text, user_id=user_id):
            del pending_vacancies[message_id]
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.answer("⚠️ Отклонено — дубликат.", show_alert=True)

            try:
                await bot.send_message(
                    chat_id=user_id,
                    text="❌ Ваша вакансия была отклонена модератором.\n\n"
                         "📌 Причина: Вы уже отправляли такую вакансию ранее."
                )
            except Exception as e:
                print(f"Не удалось уведомить пользователя {user_id}: {e}")
            return

        # Получаем или создаём пользователя
        user = await get_user(db, user_id)
        if not user:
            user = await create_user(
                db,
                user_id=user_id,
                username=username,
                first_name=pending["first_name"],
                last_name=pending.get("last_name")
            )
            await db.commit()

        # Определяем media и media_type
        media = None
        media_type = None

        if content["photo"]:
            media = content["photo"]
            media_type = "photo"
        elif content["video"]:
            media = content["video"]
            media_type = "video"
        elif content["document"]:
            media = content["document"]
            media_type = "document"
        elif content["animation"]:
            media = content["animation"]
            media_type = "animation"

        # Создаём вакансию
        vac = Vacancy(
            user_id=user.telegram_id,
            text=text,
            media=media,
            media_type=media_type,
            is_approved=True,
            created_at=datetime.now()
        )
        db.add(vac)
        await db.commit()
        await db.refresh(vac)

        # Рассылаем подписчикам
        subscribers = await get_active_subscribers(db)
        sent_message_ids = []
        sent_to_users = []
        failed = 0
        for sub in subscribers:
            try:
                # Убираем из рассылки автора вакансии
                # if sub.telegram_id == user_id:
                #     continue
                # Генерируем префикс
                prefix = random.choice(PREFIXES)
                emoji = random.choice(EMOJIS)
                prefix_text = f"{prefix} новую вакансию! {emoji}"

                first_name = pending["first_name"]
                last_name = pending.get("last_name")

                # Полный текст вакансии с префиксом
                full_caption = f"{prefix_text}\n\n{text}"
                if media_type == "photo":
                    sent = await bot.send_photo(
                        chat_id=sub.telegram_id,
                        photo=content["photo"],
                        caption=full_caption,
                        reply_markup=get_vacancy_response_keyboard(vac.id, first_name=first_name, last_name=last_name, username=username),
                        parse_mode="HTML"
                    )
                    sent_message_ids.append(sent.message_id)
                    sent_to_users.append(sub.telegram_id)
                elif media_type == "video":
                    sent = await bot.send_video(
                        chat_id=sub.telegram_id,
                        video=content["video"],
                        caption=full_caption,
                        reply_markup=get_vacancy_response_keyboard(vac.id, first_name=first_name, last_name=last_name, username=username),
                        parse_mode="HTML"
                    )
                    sent_message_ids.append(sent.message_id)
                    sent_to_users.append(sub.telegram_id)
                elif media_type == "document":
                    sent = await bot.send_document(
                        chat_id=sub.telegram_id,
                        document=content["document"],
                        caption=full_caption,
                        reply_markup=get_vacancy_response_keyboard(vac.id, first_name=first_name, last_name=last_name, username=username),
                        parse_mode="HTML"
                    )
                    sent_message_ids.append(sent.message_id)
                    sent_to_users.append(sub.telegram_id)
                elif media_type == "animation":
                    sent = await bot.send_animation(
                        chat_id=sub.telegram_id,
                        animation=content["animation"],
                        caption=full_caption,
                        reply_markup=get_vacancy_response_keyboard(vac.id, first_name=first_name, last_name=last_name, username=username),
                        parse_mode="HTML"
                    )
                    sent_message_ids.append(sent.message_id)
                    sent_to_users.append(sub.telegram_id)
                else:
                    sent = await bot.send_message(
                        chat_id=sub.telegram_id,
                        text=full_caption,
                        reply_markup=get_vacancy_response_keyboard(vac.id, first_name=first_name, last_name=last_name, username=username),
                        parse_mode="HTML"
                    )
                    sent_message_ids.append(sent.message_id)
                    sent_to_users.append(sub.telegram_id)
            except Exception as e:
                failed += 1
                print(f"Ошибка отправки вакансии {sub.telegram_id}: {e}")

        # ✅ Сохраняем ID сообщений и пользователей для возможности удаления
        if sent_message_ids and sent_to_users:
            vac.sent_message_ids = json.dumps(sent_message_ids)
            vac.sent_to_users = json.dumps(sent_to_users)
            await db.commit()

        # Удаляем из очереди
        del pending_vacancies[message_id]
        await callback.message.edit_reply_markup(reply_markup=None)

        # Отчёт админу
        report = f"✅ Одобрено, пользователь уведомлен"
        await callback.answer(report, show_alert=True)

        # Уведомляем автора
        try:
            await bot.send_message(
                chat_id=user_id,
                text="Вакансия принята и отправлена нашим директологам! 🚀"
            )
        except Exception as e:
            print(f"❌ Не удалось уведомить автора вакансии {user_id}: {e}")

    except (ValueError, IndexError):
        await callback.answer("❌ Ошибка: неверный ID вакансии.", show_alert=True)
    except Exception as e:
        error_msg = str(e)[:100]
        await callback.answer(f"❌ Ошибка: {error_msg}...", show_alert=True)
        print(f"Ошибка при одобрении вакансии: {e}")


# --- Отклонение вакансии ---
@router.callback_query(F.data.startswith("reject_"))
async def reject_vacancy(callback: CallbackQuery):
    try:
        message_id = int(callback.data.split("_")[1])
        if message_id not in pending_vacancies:
            return await callback.answer("❌ Вакансия не найдена.")

        await callback.message.edit_reply_markup(
            reply_markup=get_rejection_reason_keyboard(message_id)
        )
        await callback.answer()
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}")


@router.callback_query(F.data.startswith("silent_reject_"))
async def silent_reject_vacancy(callback: CallbackQuery, bot: Bot):
    try:
        message_id = int(callback.data.split("_")[2])
        pending = pending_vacancies.get(message_id)
        if not pending:
            return await callback.answer("❌ Вакансия не найдена.")

        user_id = pending["user_id"]

        # Уведомляем пользователя
        try:
            await bot.send_message(
                chat_id=user_id,
                text="❌ Ваша вакансия была отклонена модератором.",
            )
        except Exception as e:
            print(f"Не удалось уведомить пользователя {user_id}: {e}")

        # Удаляем из очереди
        del pending_vacancies[message_id]
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("❌ Вакансия отклонена (без комментария).")

    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}")

@router.callback_query(F.data.startswith("comment_reject_"))
async def comment_reject_start(callback: CallbackQuery, state: FSMContext):
    try:
        message_id = int(callback.data.split("_")[2])
        if message_id not in pending_vacancies:
            return await callback.answer("❌ Вакансия не найдена.")

        await state.update_data(message_id=message_id)
        await state.set_state(AdminVacancy.entering_rejection_comment)
        await callback.message.answer("Введите причину отклонения:")
        await callback.answer()
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}")

@router.message(AdminVacancy.entering_rejection_comment)
async def send_rejection_comment(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    message_id = data["message_id"]
    pending = pending_vacancies.get(message_id)
    if not pending:
        await state.clear()
        return await message.answer("❌ Вакансия не найдена.")

    user_id = pending["user_id"]
    reason = message.text.strip()

    # Отправляем пользователю
    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                "❌ Ваша вакансия была отклонена модератором.\n\n"
                f"📌 Причина: {reason}"
            )
        )
    except Exception as e:
        print(f"Не удалось уведомить пользователя {user_id}: {e}")

    # Удаляем из очереди
    del pending_vacancies[message_id]
    await message.answer("✅ Комментарий отправлен пользователю.")
    await state.clear()

@router.callback_query(F.data.startswith("back_to_vacancy_"))
async def back_to_vacancy_moderation(callback: CallbackQuery):
    try:
        message_id = int(callback.data.split("_")[-1])
    except (ValueError, IndexError):
        return await callback.answer("❌ Ошибка: неверный формат данных.")

    if message_id not in pending_vacancies:
        return await callback.answer("❌ Вакансия уже обработана.")

    try:
        await callback.message.edit_reply_markup(
            reply_markup=get_vacancy_moderation_keyboard(message_id=message_id)
        )
        await callback.answer()
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}")


async def show_blacklist_page(callback: CallbackQuery, offset: int):
    async with async_session_maker() as db:
        # Получаем пользователей с пагинацией
        result = await db.execute(
            select(BlacklistedUser)
            .offset(offset)
            .limit(BLACKLIST_PAGE_SIZE + 1)  # +1 чтобы понять, есть ли следующая страница
        )
        users = result.scalars().all()

        # Получаем общее количество
        total_result = await db.execute(select(BlacklistedUser))
        total = len(total_result.scalars().all())

        # Строим клавиатуру пользователей (2 в ряду)
        builder = InlineKeyboardBuilder()
        for user in users[:BLACKLIST_PAGE_SIZE]:
            name = user.first_name or "Пользователь"
            username = f"@{user.username}" if user.username else ""
            full_name = f"{name} {username}".strip()
            builder.button(
                text=full_name,
                callback_data=f"blacklisted_user_{user.telegram_id}"
            )
        builder.adjust(2)  

        # Добавляем пагинацию и другие кнопки
        nav_builder = get_blacklist_page_keyboard(offset, total, BLACKLIST_PAGE_SIZE)
        combined = builder.attach(nav_builder).as_markup()

        text = f"🚫 Черный список (страница {offset // BLACKLIST_PAGE_SIZE + 1}/{(total + BLACKLIST_PAGE_SIZE - 1) // BLACKLIST_PAGE_SIZE})"
        await callback.message.edit_text(text, reply_markup=combined)
        await callback.answer()


@router.callback_query(F.data.startswith("blacklist_prev_"))
async def prev_blacklist(callback: CallbackQuery):
    offset = int(callback.data.split("_")[-1]) - BLACKLIST_PAGE_SIZE
    await show_blacklist_page(callback, max(0, offset))

@router.callback_query(F.data.startswith("blacklist_next_"))
async def next_blacklist(callback: CallbackQuery):
    offset = int(callback.data.split("_")[-1]) + BLACKLIST_PAGE_SIZE
    await show_blacklist_page(callback, offset)

@router.callback_query(F.data.startswith("blacklisted_user_"))
async def view_blacklisted_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[-1])
    await callback.message.edit_text(
        f"Пользователь ID: {user_id}",
        reply_markup=get_blacklisted_user_keyboard(user_id)
    )
    await callback.answer()

@router.callback_query(F.data == "blacklist_page")
async def ignore_page_button(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data == "back_vacancies_menu")
async def back_to_menu(callback: CallbackQuery):
    await callback.message.edit_text("💼 Управление вакансиями", reply_markup=get_vacancy_actions_keyboard())
    await callback.answer()

@router.callback_query(F.data == "vac_search")
async def start_vacancy_search(callback: CallbackQuery, state: FSMContext):
    await state.set_state(VacancySearch.waiting_for_id)
    await callback.message.edit_text(
        "🆔 Введите ID вакансии:",
        reply_markup=get_vacancy_search_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "vac_blacklist")
async def show_blacklist(callback: CallbackQuery):
    await show_blacklist_page(callback, 0) 

async def show_blacklist_page(event: Union[CallbackQuery, Message], offset: int = 0):
    async with async_session_maker() as db:
        # Получаем пользователей
        result = await db.execute(
            select(BlacklistedUser)
            .offset(offset)
            .limit(BLACKLIST_PAGE_SIZE + 1)
        )
        users = result.scalars().all()

        # Общее количество
        total_result = await db.execute(select(BlacklistedUser))
        total = len(total_result.scalars().all())

        # Проверка на выход за пределы
        if not users and offset > 0:
            new_offset = max(0, total - BLACKLIST_PAGE_SIZE)
            return await show_blacklist_page(event, new_offset)

        # Строим клавиатуру пользователей (2 в ряду)
        builder = InlineKeyboardBuilder()
        for user in users[:BLACKLIST_PAGE_SIZE]:
            name = user.first_name or "Пользователь"
            username = f"@{user.username}" if user.username else ""
            full_name = f"{name} {username}".strip()
            builder.button(
                text=full_name,
                callback_data=f"blacklisted_user_{user.telegram_id}"
            )
        builder.adjust(2)

        # Добавляем пагинацию
        nav_builder = get_blacklist_page_keyboard(offset, total, BLACKLIST_PAGE_SIZE)
        combined = builder.attach(nav_builder).as_markup()
        text = f"🚫 Черный список"

        if isinstance(event, CallbackQuery):
            await event.message.edit_text(text, reply_markup=combined)
            await event.answer()
        else:
            await event.answer(text, reply_markup=combined)


@router.callback_query(F.data == "blacklist_ban")
async def start_ban_user(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BlacklistAdd.waiting_for_user)
    await state.update_data(
        original_message_id=callback.message.message_id,
        original_chat_id=callback.message.chat.id
    )
    await callback.message.edit_text(
        "🆔 Введите <b>ID</b> или <b>@юзернейм</b> пользователя для бана:",
        reply_markup=get_back_to_blacklist_keyboard(),
        parse_mode='HTML'
    )
    await callback.answer()

@router.message(BlacklistAdd.waiting_for_user)
async def ban_user(message: Message, state: FSMContext):
    identifier = message.text.strip()
    user_id = None

    if identifier.isdigit():
        user_id = int(identifier)
    elif identifier.startswith("@"):
        username = identifier[1:]
        async with async_session_maker() as db:
            result = await db.execute(select(User).where(User.username == username))
            try:
                user = result.scalars().one()
                user_id = user.telegram_id
            except NoResultFound:
                await message.answer("❌ Пользователь не найден.")
                await state.clear()
                return
    else:
        await message.answer("❌ Неверный формат. Введите ID или @юзернейм.")
        await state.clear()
        return

    if not user_id:
        await message.answer("❌ Неверный формат.")
        await state.clear()
        return

    async with async_session_maker() as db:
        result = await db.execute(select(BlacklistedUser).where(BlacklistedUser.telegram_id == user_id))
        existing = result.scalars().first()

        if existing:
            first_name = existing.first_name or "Пользователь"
            await message.answer(f"⚠️ Пользователь <b>{first_name}</b> уже в чёрном списке.", parse_mode='HTML')
        else:
            user = await get_user(db, user_id)
            first_name = user.first_name if user else "Пользователь"
            username = user.username if user else None

            blacklisted = BlacklistedUser(
                telegram_id=user_id,
                first_name=first_name,
                username=username
            )
            db.add(blacklisted)
            await db.commit()
            await db.refresh(blacklisted)
            await message.answer(f"✅ Пользователь <b>{first_name}</b> забанен.", parse_mode='HTML')

    # ✅ Всегда показываем актуальный список в новом сообщении
    await show_blacklist_page(message, 0)

    await state.clear()


@router.callback_query(F.data.startswith("blacklisted_user_"))
async def view_blacklisted_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[-1])
    async with async_session_maker() as db:
        result = await db.execute(select(BlacklistedUser).where(BlacklistedUser.telegram_id == user_id))
        user = result.scalars().first()
        if not user:
            await callback.answer("❌ Пользователь не найден.")
            return

        name = user.first_name or "Пользователь"
        username = f" (@{user.username})" if user.username else ""
        text = f"👤 {name}{username}\n🆔 {user.telegram_id}"

        await callback.message.edit_text(text, reply_markup=get_blacklisted_user_keyboard(user_id))
        await callback.answer()

@router.callback_query(F.data.startswith("unban_"))
async def confirm_unban_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    await callback.message.edit_text(
        f"Вы уверены, что хотите разбанить пользователя?",
        reply_markup=get_confirm_unban_keyboard(user_id)
    )
    await callback.answer()

@router.callback_query(F.data.startswith("confirm_unban_"))
async def unban_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[2])

    # Удаляем
    async with async_session_maker() as db:
        await db.execute(delete(BlacklistedUser).where(BlacklistedUser.telegram_id == user_id))
        await db.commit()

    await callback.message.edit_text("✅ Пользователь разбанен.")
    await callback.answer()

    # ✅ Показываем актуальный список в новом сообщении
    await show_blacklist_page(callback.message, 0)

@router.callback_query(F.data == "back_to_vacancies")
async def back_to_vacancies_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        "💼 Управление вакансиями",
        reply_markup=get_vacancy_actions_keyboard()
    )
    await callback.answer()

@router.callback_query(F.data == "vac_userbot")
async def userbot_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        "🤖 Управление юзерботами",
        reply_markup=get_userbot_menu_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "userbot_add")
async def start_add_userbot(callback: CallbackQuery, state: FSMContext):
    await state.set_state(UserBotAdd.waiting_for_name)
    await callback.message.edit_text(
        "📛 Введите имя юзербота (например, <b>userbot_1</b>):",
        reply_markup=get_back_userbot_menu_keyboard(),
        parse_mode='HTML'
    )
    await callback.answer()

@router.message(UserBotAdd.waiting_for_name)
async def userbot_enter_phone(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(UserBotAdd.waiting_for_phone)
    await message.answer("📞 Введите номер телефона (в формате +7...):")

@router.message(UserBotAdd.waiting_for_phone)
async def userbot_enter_code(message: Message, state: FSMContext):
    await state.update_data(phone=message.text)
    await state.set_state(UserBotAdd.waiting_for_code)
    await message.answer("🔢 Введите код, который пришлёт Telegram:")

@router.message(UserBotAdd.waiting_for_code)
async def save_userbot(message: Message, state: FSMContext):
    code = message.text
    data = await state.get_data()
    name = data["name"]
    phone = data["phone"]

    # Здесь можно запустить сессию Pyrogram, но пока просто сохраним в базу
    async with async_session_maker() as db:
        bot = UserBot(name=name, phone=phone, session_data=None, is_active=False)
        db.add(bot)
        await db.commit()

    await message.answer(
        f"✅ Юзербот '{name}' добавлен.\n"
        "⚠️ Сессия не активирована. Реализуй подключение через Pyrogram отдельно.",
        reply_markup=get_back_userbot_menu_keyboard()
    )
    await state.clear()


@router.callback_query(F.data == "userbot_join_chats")
async def join_chats(callback: CallbackQuery):
    # Здесь должна быть логика подключения всех юзерботов к чатам из Google Sheets
    # Пока — заглушка
    await callback.message.edit_text(
        "🔄 Подключение юзерботов к чатам...\n"
        "📌 Функция в разработке: подключение к чатам из Google Sheets.",
        reply_markup=get_back_userbot_menu_keyboard()
    )
    await callback.answer()


# --- Поддержка ---

@router.callback_query(F.data.startswith("reply_to_user_"))
async def ask_for_reply_message(callback: CallbackQuery, state: FSMContext):
    try:
        user_id = int(callback.data.split("_")[-1])
        
        # Сохраняем оригинальное содержимое сообщения (без текста "Админ пишет ответ...")
        original_content = None
        if callback.message.photo:
            original_content = callback.message.caption or ""
            # Удаляем уже добавленный текст, если он есть
            original_content = original_content.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
        elif callback.message.video:
            original_content = callback.message.caption or ""
            original_content = original_content.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
        elif callback.message.document:
            original_content = callback.message.caption or ""
            original_content = original_content.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
        elif callback.message.animation:
            original_content = callback.message.caption or ""
            original_content = original_content.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
        else:
            original_content = callback.message.text or ""
            original_content = original_content.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
        
        # Сохраняем информацию о сообщении, на которое отвечаем
        await state.update_data(
            reply_to_user_id=user_id,
            original_message_id=callback.message.message_id,
            original_chat_id=callback.message.chat.id,
            original_content=original_content  # Сохраняем очищенное оригинальное содержимое
        )
        
        await state.set_state(HelpSupport.waiting_for_admin_reply)

        # Редактируем сообщение с кнопкой "Ответить"
        try:
            new_content = original_content + "\n\n✉️ <b>Админ пишет ответ...</b>"
            
            if callback.message.photo:
                await callback.message.edit_caption(
                    caption=new_content,
                    parse_mode="HTML",
                    reply_markup=get_cancel_reply_keyboard()
                )
            elif callback.message.video:
                await callback.message.edit_caption(
                    caption=new_content,
                    parse_mode="HTML",
                    reply_markup=get_cancel_reply_keyboard()
                )
            elif callback.message.document:
                await callback.message.edit_caption(
                    caption=new_content,
                    parse_mode="HTML",
                    reply_markup=get_cancel_reply_keyboard()
                )
            elif callback.message.animation:
                await callback.message.edit_caption(
                    caption=new_content,
                    parse_mode="HTML",
                    reply_markup=get_cancel_reply_keyboard()
                )
            else:
                await callback.message.edit_text(
                    new_content,
                    parse_mode="HTML",
                    reply_markup=get_cancel_reply_keyboard()
                )
        except Exception as e:
            # Если не удалось отредактировать, отправляем новое сообщение
            await callback.message.answer(
                "✉️ Напишите ответ для пользователя:",
                reply_markup=get_cancel_reply_keyboard()
            )
            
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)
    
    await callback.answer()


@router.callback_query(F.data == "cancel_reply")
async def cancel_reply(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user_id = data.get("reply_to_user_id")
    original_content = data.get("original_content")  # Получаем сохраненное оригинальное содержимое
    
    try:
        # Восстанавливаем оригинальное содержимое из состояния
        if original_content is not None:
            if callback.message.photo:
                await callback.message.edit_caption(
                    caption=original_content,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            elif callback.message.video:
                await callback.message.edit_caption(
                    caption=original_content,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            elif callback.message.document:
                await callback.message.edit_caption(
                    caption=original_content,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            elif callback.message.animation:
                await callback.message.edit_caption(
                    caption=original_content,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            else:
                await callback.message.edit_text(
                    text=original_content,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
        else:
            # Если оригинальное содержимое не сохранилось, пытаемся очистить вручную
            if callback.message.photo:
                original_caption = callback.message.caption or ""
                original_caption = original_caption.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
                await callback.message.edit_caption(
                    caption=original_caption,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            elif callback.message.video:
                original_caption = callback.message.caption or ""
                original_caption = original_caption.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
                await callback.message.edit_caption(
                    caption=original_caption,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            elif callback.message.document:
                original_caption = callback.message.caption or ""
                original_caption = original_caption.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
                await callback.message.edit_caption(
                    caption=original_caption,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            elif callback.message.animation:
                original_caption = callback.message.caption or ""
                original_caption = original_caption.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
                await callback.message.edit_caption(
                    caption=original_caption,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            else:
                original_text = callback.message.text or ""
                original_text = original_text.replace("\n\n✉️ <b>Админ пишет ответ...</b>", "")
                await callback.message.edit_text(
                    text=original_text,
                    parse_mode="HTML",
                    reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                )
            
    except Exception as e:
        print(f"Ошибка при отмене ответа: {e}")
        # Если не удалось отредактировать, отправляем новое сообщение с оригинальным контентом
        try:
            # Пытаемся получить оригинальное сообщение из состояния
            original_message_id = data.get("original_message_id")
            original_chat_id = data.get("original_chat_id")
            
            if original_message_id and original_chat_id:
                original_msg = await callback.bot.get_message(original_chat_id, original_message_id)
                
                if original_msg.photo:
                    await callback.message.answer_photo(
                        photo=original_msg.photo[-1].file_id,
                        caption=original_msg.caption,
                        parse_mode="HTML",
                        reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                    )
                elif original_msg.video:
                    await callback.message.answer_video(
                        video=original_msg.video.file_id,
                        caption=original_msg.caption,
                        parse_mode="HTML",
                        reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                    )
                elif original_msg.document:
                    await callback.message.answer_document(
                        document=original_msg.document.file_id,
                        caption=original_msg.caption,
                        parse_mode="HTML",
                        reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                    )
                elif original_msg.animation:
                    await callback.message.answer_animation(
                        animation=original_msg.animation.file_id,
                        caption=original_msg.caption,
                        parse_mode="HTML",
                        reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                    )
                else:
                    await callback.message.answer(
                        text=original_msg.text,
                        parse_mode="HTML",
                        reply_markup=get_support_reply_keyboard(user_id) if user_id else None
                    )
        except Exception as e:
            # Если всё совсем плохо, просто отправляем уведомление
            await callback.message.answer("❌ Ответ отменён.")
    
    await state.clear()
    await callback.answer()


@router.message(HelpSupport.waiting_for_admin_reply, F.media_group_id)
async def handle_admin_album_reply(message: Message, state: FSMContext, bot: Bot):
    """Обработка альбома от админа"""
    media_group_id = message.media_group_id
    user_id = message.from_user.id
    
    # Сохраняем части альбома
    async with media_group_lock:
        if media_group_id not in pending_albums:
            pending_albums[media_group_id] = []
            # Запускаем обработку альбома
            asyncio.create_task(process_admin_album_reply(media_group_id, user_id, state, bot))
        
        pending_albums[media_group_id].append(message)


async def update_admin_message(bot: Bot, chat_id: int, message_id: int, original_content: str, reply_content: str = ""):
    """Обновляет сообщение в админ-группе с отметкой об отправке ответа"""
    if not all([chat_id, message_id, original_content]):
        return False

    try:
        # Формируем новое содержимое
        new_content = original_content + "\n\n✅ <b>Ответ отправлен пользователю</b>"

        # Сначала пробуем отредактировать как текст (универсальный fallback)
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=new_content,
                parse_mode="HTML",
                reply_markup=None
            )
            return True
        except Exception as e:
            if "message is not modified" in str(e).lower():
                return True  # Уже обновлено
            elif "Bad Request: message can't be edited" in str(e):
                return False
            else:
                pass  # Пробуем другие типы

        # Если не получилось как текст — пробуем как подпись (для фото, видео, документа)
        try:
            await bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=new_content,
                parse_mode="HTML",
                reply_markup=None
            )
            return True
        except Exception as e:
            if "message is not modified" in str(e).lower():
                return True
            elif "Bad Request: message can't be edited" in str(e):
                return False
            else:
                pass  # Пробуем отправить новое

        # Если ничего не помогло — отправляем новое сообщение
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=new_content,
                parse_mode="HTML"
            )
            return True
        except Exception as e:
            print(f"Не удалось отправить fallback-сообщение: {e}")
            return False

    except Exception as e:
        print(f"Критическая ошибка при обновлении сообщения админа: {e}")
        return False


# app/admin/handlers.py - ОБНОВЛЕННАЯ ФУНКЦИЯ process_admin_album_reply

async def process_admin_album_reply(media_group_id: str, user_id: int, state: FSMContext, bot: Bot):
    """Обработка полного альбома от админа"""
    await asyncio.sleep(2)  # Ждем все части альбома
    
    async with media_group_lock:
        if media_group_id not in pending_albums:
            return
            
        album_messages = pending_albums.pop(media_group_id)
        if not album_messages:
            return
    
    data = await state.get_data()
    reply_to_user_id = data.get("reply_to_user_id")
    original_message_id = data.get("original_message_id")
    original_chat_id = data.get("original_chat_id")
    original_content = data.get("original_content")

    if not reply_to_user_id:
        return

    try:
        # Формируем заголовок для пользователя
        header = "💬 <b>Ответ от поддержки на ваше обращение:</b>\n\n"
        
        # Собираем весь текст из всех сообщений альбома
        all_text_parts = []
        for msg in album_messages:
            if msg.caption:
                all_text_parts.append(msg.caption)
            elif msg.text:
                all_text_parts.append(msg.text)
        
        full_text = "\n".join(all_text_parts) if all_text_parts else ""
        
        # Создаем медиа-группу для отправки пользователю
        media_group = []
        first_message_caption = None
        
        for i, msg in enumerate(album_messages):
            if msg.photo:
                # Для первого медиа добавляем заголовок и весь текст
                if i == 0:
                    media = InputMediaPhoto(
                        media=msg.photo[-1].file_id,
                        caption=header + full_text,
                        parse_mode="HTML"
                    )
                    first_message_caption = full_text
                else:
                    # Для остальных медиа не добавляем текст (только медиа)
                    media = InputMediaPhoto(
                        media=msg.photo[-1].file_id
                    )
            elif msg.video:
                if i == 0:
                    media = InputMediaVideo(
                        media=msg.video.file_id,
                        caption=header + full_text,
                        parse_mode="HTML"
                    )
                    first_message_caption = full_text
                else:
                    media = InputMediaVideo(
                        media=msg.video.file_id
                    )
            elif msg.document:
                if i == 0:
                    media = InputMediaDocument(
                        media=msg.document.file_id,
                        caption=header + full_text,
                        parse_mode="HTML"
                    )
                    first_message_caption = full_text
                else:
                    media = InputMediaDocument(
                        media=msg.document.file_id
                    )
            elif msg.animation:
                if i == 0:
                    media = InputMediaAnimation(
                        media=msg.animation.file_id,
                        caption=header + full_text,
                        parse_mode="HTML"
                    )
                    first_message_caption = full_text
                else:
                    media = InputMediaAnimation(
                        media=msg.animation.file_id
                    )
            else:
                # Для текстовых сообщений отправляем отдельно
                if msg.text:
                    await bot.send_message(
                        chat_id=reply_to_user_id,
                        text=header + msg.text,
                        parse_mode="HTML"
                    )
                continue
                
            media_group.append(media)
        
        # Отправляем альбом пользователю
        if media_group:
            await bot.send_media_group(
                chat_id=reply_to_user_id,
                media=media_group
            )
        
        # Обновляем сообщение в админ-группе
        await update_admin_message(
            bot, original_chat_id, original_message_id, original_content,
            first_message_caption or "Альбом медиа"
        )
        
        # Отправляем уведомление админу
        # await bot.send_message(
        #     chat_id=user_id,
        #     text="✅ Ответ отправлен пользователю."
        # )
    
    except Exception as e:
        error_msg = str(e)
        # Отправляем ошибку админу
        if "bot was blocked by the user" in error_msg.lower():
            await bot.send_message(
                chat_id=user_id,
                text="❌ Не удалось отправить ответ: пользователь заблокировал бота."
            )
        elif "user is deactivated" in error_msg.lower():
            await bot.send_message(
                chat_id=user_id,
                text="❌ Не удалось отправить ответ: аккаунт пользователя удален."
            )
        else:
            await bot.send_message(
                chat_id=user_id,
                text=f"❌ Не удалось отправить ответ: {error_msg[:100]}"
            )
    
    finally:
        await state.clear()


# app/admin/handlers.py - ОБНОВЛЕННАЯ ФУНКЦИЯ send_reply_to_user

@router.message(HelpSupport.waiting_for_admin_reply)
async def send_reply_to_user(message: Message, state: FSMContext, bot: Bot):
    """Обработка одиночного сообщения от админа"""
    # Пропускаем части альбома (они обрабатываются отдельно)
    if message.media_group_id:
        return
        
    data = await state.get_data()
    reply_to_user_id = data.get("reply_to_user_id")  # ID пользователя
    original_message_id = data.get("original_message_id")
    original_chat_id = data.get("original_chat_id")
    original_content = data.get("original_content")

    if not reply_to_user_id:
        await message.answer("❌ Ошибка: не указан получатель.")
        await state.clear()
        return

    try:
        # Формируем заголовок для пользователя
        header = "💬 <b>Ответ от поддержки на ваше обращение:</b>\n\n"
        
        # Отправляем ответ пользователю
        if message.photo:
            await bot.send_photo(
                chat_id=reply_to_user_id,
                photo=message.photo[-1].file_id,
                caption=header + (message.caption or ""),
                parse_mode="HTML"
            )
        elif message.video:
            await bot.send_video(
                chat_id=reply_to_user_id,
                video=message.video.file_id,
                caption=header + (message.caption or ""),
                parse_mode="HTML"
            )
        elif message.document:
            await bot.send_document(
                chat_id=reply_to_user_id,
                document=message.document.file_id,
                caption=header + (message.caption or ""),
                parse_mode="HTML"
            )
        elif message.animation:
            await bot.send_animation(
                chat_id=reply_to_user_id,
                animation=message.animation.file_id,
                caption=header + (message.caption or ""),
                parse_mode="HTML"
            )
        elif message.text:
            await bot.send_message(
                chat_id=reply_to_user_id,
                text=header + message.text,
                parse_mode="HTML"
            )
        else:
            await message.answer("❌ Неподдерживаемый тип сообщения для ответа.")
            return

        # Обновляем сообщение в админ-группе
        await update_admin_message(
            bot, original_chat_id, original_message_id, original_content, 
            message.caption or message.text or ""
        )

        # Отправляем уведомление админу
        # await message.answer("✅ Ответ отправлен пользователю.")

    except Exception as e:
        error_msg = str(e)
        # Отправляем ошибку админу
        if "bot was blocked by the user" in error_msg.lower():
            await message.answer("❌ Не удалось отправить ответ: пользователь заблокировал бота.")
        elif "user is deactivated" in error_msg.lower():
            await message.answer("❌ Не удалось отправить ответ: аккаунт пользователя удален.")
        elif "message not found" in error_msg.lower():
            await message.answer("✅ Ответ отправлен пользователю (оригинальное сообщение не найдено для обновления).")
        else:
            await message.answer(f"❌ Не удалось отправить ответ: {error_msg[:100]}")

    finally:
        await state.clear()