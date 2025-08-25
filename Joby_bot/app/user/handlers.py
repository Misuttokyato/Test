import os
import asyncio
from aiogram import Router, F, Bot
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, InputMediaPhoto
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, delete, func
from app.database.data import async_session_maker
from app.database.models import Vacancy, User, Subscription, SubscriptionReminder
from app.middleware.text import message_to_dict
from datetime import datetime, timedelta

from app.database.crud import (
    get_user,
    create_user,
    get_active_subscription,
    create_subscription,
    create_feedback,
    get_feedback_by_user,
    get_recent_vacancies,
    get_vacancies_count_last_24h,
    get_current_subscription_status,
    is_duplicate_vacancy
)
from app.keyboards.InlineKb import (
    get_start_keyboard,
    get_subscription_keyboard,
    get_main_menu_keyboard,
    get_profile_keyboard,
    get_renew_subscription_keyboard,
    get_dislike_reasons_keyboard,
    get_feedback_moderation_keyboard,
    get_begin_trial_keyboard,
    get_subscription_actions_keyboard,
    get_feedback_keyboard,
    end_subscription_renew_keyboard,
    end_subscription_keyboard,
    get_vacancy_confirmation_keyboard,
    get_vacancy_moderation_keyboard,
    get_back_main_menu
)
from app.states import VacancyForm, FeedbackForm, AdminSubscription
from typing import Dict, Any

# Временное хранилище (в реальном проекте — лучше Redis)
pending_vacancies: Dict[int, Dict[str, Any]] = {}
# Ключ: message_id в группе
# Значение: {content, user_id, username, first_name}

# Хранит задачу напоминания
pending_reminder_tasks: dict[int, asyncio.Task] = {}

# Хранит ID сообщения, чтобы можно было редактировать
pending_reminder_messages: dict[int, tuple[int, int]] = {}

YOUR_SUPERADMIN_ID = int(os.getenv("SUPERADMIN_ID"))
ADMIN_GROUP_ID = os.getenv("ADMIN_GROUP_ID")

router = Router()


# Приветствует пользователя, показывает количество вакансий, если нет подписки
@router.message(CommandStart())
async def start_command(message: Message, state: FSMContext, db):
    await state.clear()
    user = await get_user(db, message.from_user.id)

    if not user:
        user = await create_user(
            db,
            user_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name
        )
    if user.telegram_id == YOUR_SUPERADMIN_ID and not user.is_admin:
        user.is_admin = True
        await db.commit()

    sub_status = await get_current_subscription_status(db, user.telegram_id)

    # Получаем количество вакансий за последние 24 часа
    count = await get_vacancies_count_last_24h(db)

    # Функция склонения
    def plural_vacancies(n):
        n = n % 100
        if 10 < n < 20:
            return f"{n} вакансий"
        n = n % 10
        if n == 1:
            return f"{n} вакансия"
        if 2 <= n <= 4:
            return f"{n} вакансии"
        return f"{n} вакансий"

    count_text = plural_vacancies(count)

    if sub_status in ["active", "expired", "cancelled"]:
        await message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())
    else:
        await message.answer_photo(
            photo='AgACAgIAAxkBAAIclWifAAEJoWmwRWVGWFpiZycJ_4CO4gAC9PIxG4OT-Ujv96HCJLva_QEAAwIAA3kAAzYE',
            caption=f"Привет! 😊 Я — Джоби, экономлю время директологов и нахожу им крутые вакансии!\n"
                    f"За последние сутки найдено {count_text}. Хочешь, поделюсь с тобой парочкой?",
            reply_markup=get_start_keyboard(),
            message_effect_id="5159385139981059251"  # ❤️
        )


@router.callback_query(F.data == "top_vacancies")
async def show_top_vacancies(callback: CallbackQuery):
    async with async_session_maker() as db:
        vacancies = await get_recent_vacancies(db, limit=3)

    if not vacancies:
        await callback.message.answer("📭 Нет доступных вакансий.")
        await callback.answer()

    for vac in vacancies:
        try:
            if vac.media and vac.text:
                if vac.media_type == "photo":
                    await callback.message.answer_photo(photo=vac.media, caption=vac.text, parse_mode="HTML")
                elif vac.media_type == "video":
                    await callback.message.answer_video(video=vac.media, caption=vac.text, parse_mode="HTML")
                elif vac.media_type == "document":
                    await callback.message.answer_document(document=vac.media, caption=vac.text, parse_mode="HTML")
                elif vac.media_type == "animation":
                    await callback.message.answer_animation(animation=vac.media, caption=vac.text, parse_mode="HTML")
                else:
                    await callback.message.answer(vac.text, parse_mode="HTML")
            elif vac.text:
                await callback.message.answer(vac.text, parse_mode="HTML")
            elif vac.media:
                if vac.media_type == "photo":
                    await callback.message.answer_photo(photo=vac.media)
                elif vac.media_type == "video":
                    await callback.message.answer_video(video=vac.media)
                elif vac.media_type == "document":
                    await callback.message.answer_document(document=vac.media)
                elif vac.media_type == "animation":
                    await callback.message.answer_animation(animation=vac.media)
        except Exception as e:
            print(f"❌ Ошибка отправки вакансии {vac.id}: {e}")
            await callback.message.answer("Ошибка при отправке вакансии", parse_mode="HTML")

    await callback.message.answer_sticker("CAACAgEAAxkBAAIbt2ieHX_yrc07Bz55yNT-t0XBDAvzAAI4AwAC4E_pRzXAgbpujLghNgQ")
    await callback.message.answer(
        "Выше примеры вакансий — так выглядят заказы в боте. "
        "Чтобы получать реальные вакансии с контактами и возможностью откликаться, "
        "активируйте подписку ниже по кнопке <b>Начать бесплатно</b>",
        parse_mode="HTML",
        reply_markup=get_begin_trial_keyboard()
    )

    await callback.answer()


# Показывает подробное описание тарифов и приглашает активировать подписку
@router.callback_query(F.data == "begin_trial")
async def begin_trial(callback: CallbackQuery, db):
    caption = (
        f"🐶 Джоби — твой персональный HR-агент в мире контекстной рекламы\n\n"
        f"3 тарифа для твоего комфорта:\n"
        f"1️⃣ Подписка на неделю — тестовый доступ ко всем возможностям\n"
        f"2️⃣ Подписка на месяц — полный доступ к эксклюзивным вакансиям\n"
        f"3️⃣ Подписка на 3 месяца — максимальная выгода\n\n"
        f"Основные возможности:\n"
        f"✔️ Мгновенный доступ к закрытым вакансиям\n"
        f"✔️ Умные уведомления о новых офферах\n"
        f"✔️ Рекомендации для успешных откликов и собеседований\n"
        f"✔️ Мотивация и советы от Джоби\n\n"
        f"Хорошие новости! Ты можешь попробовать 7 дней подписки бесплатно и открыть все фишки! 🎯\n\n"
        f"Погнали!"
        )
    
    await callback.message.answer_photo(
            photo="AgACAgIAAxkBAAIcm2ifAAF61HDHedb4gODeHVvSxj1G3gACSvgxG4OT8UiZRkO_erpIAQEAAwIAA3kAAzYE",
            caption=caption,
            parse_mode="HTML",
            reply_markup=get_subscription_keyboard()
        )


# Активирует пробную подписку, отправляет приветствие и стикер
@router.callback_query(F.data == "activate_trial")
async def activate_trial(callback: CallbackQuery, db):
    user = await get_user(db, callback.from_user.id)
    if not user:
        return await callback.message.answer("❌ Ошибка: пользователь не найден.")

    sub = await get_active_subscription(db, user.telegram_id)
    if sub and sub.is_active:
        return await callback.answer("У вас уже есть активная подписка", show_alert=True)

    if user.has_used_trial:
        return await callback.answer("Пробная подписка уже была использована", show_alert=True)

    await create_subscription(db, user.telegram_id, is_trial=True)
    user.has_used_trial = True
    await db.commit()

    await callback.message.answer("🎉 Поздравляем! Ты активировал пробную подписку на 7 дней!\n\n"
                                "Теперь у тебя есть полный доступ ко всем вакансиям Джоби. "
                                "А чтобы было еще приятнее — лови эксклюзивные стикеры с твоим новым помощником!\n\n"
                                "Что дальше?\n"
                                "1. Проверь первые вакансии (приходят в режиме реального времени)\n"
                                "2. Сохрани стикеры — пусть Джоби поддерживает тебя каждый день!",
                                message_effect_id="5046509860389126442"  # 🎉
                                )

    await callback.message.answer_sticker("CAACAgIAAxkBAAIco2ifAWiY4Fdm81lY6YtpSNuTzA4wAAI3fwACfkBBS-3rAAGzi8otfjYE")
    await callback.message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())
    await callback.answer()


async def schedule_paid_newsletters(bot: Bot):
    while True:
        try:
            now = datetime.now()
            # Проверяем каждые 5 минут
            if now.minute % 5 == 0:
                await send_expiry_notifications(bot)
                await send_followup_reminders(bot)
                await asyncio.sleep(60)
            else:
                await asyncio.sleep(30)
        except Exception as e:
            print(f"Ошибка в newsletter: {e}")
            await asyncio.sleep(60)


# 1. Уведомление при истечении подписки
async def send_expiry_notifications(bot: Bot):
    async with async_session_maker() as db:
        # Все, у кого подписка закончилась сегодня
        result = await db.execute(
            select(User.telegram_id).join(Subscription)
            .where(
                Subscription.is_active == False,
                func.date(Subscription.end_date) == func.date(datetime.now())
            )
        )
        user_ids = [row[0] for row in result.fetchall()]

    for user_id in user_ids:
        try:
            # Проверяем, было ли уже уведомление
            async with async_session_maker() as db_check:
                result = await db_check.execute(
                    select(SubscriptionReminder).where(SubscriptionReminder.user_id == user_id)
                )
                if result.scalars().first():
                    continue  # Уже есть напоминание

            # Отправляем уведомление
            await bot.send_message(
                chat_id=user_id,
                text="Ой-ой! Твоя подписка закончилась 👀 Давай исправим это за 2 клика? "
                     "Жми <b>Продлить подписку ❤️</b> — впереди ещё больше крутых проектов! 🐶",
                reply_markup=end_subscription_keyboard(),
                parse_mode="HTML"
            )

            feedback = await get_feedback_by_user(async_session_maker(), user_id)
            if not feedback:
                await bot.send_message(
                    user_id,
                    "А ещё ты можешь оставить отзыв о боте — это поможет сделать Джоби лучше!",
                    reply_markup=get_feedback_keyboard()
                )

            # Создаём напоминание
            async with async_session_maker() as db:
                reminder = SubscriptionReminder(
                    user_id=user_id,
                    first_notification_sent=True,
                    second_notification_sent=False,
                    last_subscription_end=datetime.now()
                )
                db.add(reminder)
                await db.commit()

        except Exception as e:
            print(f"❌ Не удалось уведомить {user_id}: {e}")


# 2. Повторное напоминание через 24 часа
async def send_followup_reminders(bot: Bot):
    cutoff = datetime.now() - timedelta(hours=24)
    async with async_session_maker() as db:
        result = await db.execute(
            select(SubscriptionReminder).where(
                SubscriptionReminder.first_notification_sent == True,
                SubscriptionReminder.second_notification_sent == False,
                SubscriptionReminder.reminder_date <= cutoff
            )
        )
        reminders = result.scalars().all()

    for reminder in reminders:
        try:
            # Проверяем, прошло ли 24 часа с момента окончания подписки
            if datetime.now() - reminder.last_subscription_end < timedelta(hours=24):
                continue

            await bot.send_message(
                chat_id=reminder.user_id,
                text="⏰ Напоминаем: твоя подписка закончилась! Без неё ты теряешь доступ к вакансиям. "
                     "Продли подписку, чтобы не упустить новые офферы!",
                reply_markup=end_subscription_renew_keyboard(),
                parse_mode="HTML"
            )

            feedback = await get_feedback_by_user(async_session_maker(), reminder.user_id)
            if not feedback:
                await bot.send_message(
                    reminder.user_id,
                    "А ещё ты можешь оставить отзыв о боте — это поможет сделать Джоби лучше!",
                    reply_markup=get_feedback_keyboard()
                )

            reminder.second_notification_sent = True
            await db.commit()

        except Exception as e:
            print(f"❌ Не удалось отправить напоминание {reminder.user_id}: {e}")


@router.callback_query(F.data == "confirm_end_sub", AdminSubscription.confirming_end)
async def sub_end_confirm(callback: CallbackQuery, state: FSMContext, db):
    data = await state.get_data()
    user_id = data["user_id"]

    # Деактивируем подписку
    sub = await get_active_subscription(db, user_id)
    if sub:
        end_date = sub.end_date
        sub.is_active = False
        await db.commit()
    else:
        end_date = datetime.now()

    # Удаляем старые напоминания для этого пользователя
    await db.execute(
        delete(SubscriptionReminder).where(SubscriptionReminder.user_id == user_id)
    )

    # Создаём новое напоминание
    reminder = SubscriptionReminder(
        user_id=user_id,
        first_notification_sent=True,
        second_notification_sent=False,
        last_subscription_end=end_date
    )
    db.add(reminder)
    await db.commit()

    # ✅ Отправляем уведомление сразу
    try:
        await callback.bot.send_message(
            chat_id=user_id,
            text="Ой-ой! Твоя подписка закончилась 👀 Давай исправим это за 2 клика? "
                 "Жми <b>Продлить подписку ❤️</b> — впереди ещё больше крутых проектов! 🐶",
            reply_markup=end_subscription_keyboard(),
            parse_mode="HTML"
        )

        # Проверяем, был ли отзыв
        feedback = await get_feedback_by_user(db, user_id)
        if not feedback:
            await callback.bot.send_message(
                user_id,
                "А ещё ты можешь оставить отзыв о боте — это поможет сделать Джоби лучше!",
                reply_markup=get_feedback_keyboard()
            )
    except Exception as e:
        print(f"❌ Не удалось уведомить пользователя {user_id}: {e}")

    # Редактируем сообщение админа
    try:
        await callback.message.edit_text(
            f"✅ Подписка пользователя {user_id} завершена.\n\n🔐 Управление подписками",
            reply_markup=get_subscription_actions_keyboard()
        )
    except Exception:
        await callback.message.answer(
            f"✅ Подписка пользователя {user_id} завершена.\n\n🔐 Управление подписками",
            reply_markup=get_subscription_actions_keyboard()
        )

    await state.clear()
    await callback.answer()

@router.callback_query(F.data == "renew_subsc")
async def renew_subscription_handler(callback: CallbackQuery):
    try:
        # Редактируем сообщение: заменяем текст и клавиатуру на тарифы
        await callback.message.edit_media(
            media=InputMediaPhoto(
                media="AgACAgIAAxkBAAIcm2ifAAF61HDHedb4gODeHVvSxj1G3gACSvgxG4OT8UiZRkO_erpIAQEAAwIAA3kAAzYE",
                caption="Выберите тариф:",
                parse_mode="HTML"
            ),
            reply_markup=end_subscription_renew_keyboard()
        )
    except Exception as e:
        # Если редактирование не удалось (например, слишком старое сообщение)
        try:
            await callback.message.delete()
        except:
            pass
        await callback.message.answer_photo(
            photo="AgACAgIAAxkBAAIcm2ifAAF61HDHedb4gODeHVvSxj1G3gACSvgxG4OT8UiZRkO_erpIAQEAAwIAA3kAAzYE",
            caption="Выберите тариф:",
            reply_markup=end_subscription_renew_keyboard(),
            parse_mode="HTML"
        )
    await callback.answer()

# Профиль пользователя
@router.callback_query(F.data == "my_profile")
async def show_profile(callback: CallbackQuery, db):
    user = await get_user(db, callback.from_user.id)
    if not user:
        return await callback.answer("❌ Ошибка: пользователь не найден.")

    sub = await get_active_subscription(db, user.telegram_id)

    if sub and sub.is_active:
        status_text = f"🔐 {user.first_name}, твоя подписка активна до {sub.end_date.strftime('%d.%m.%Y %H:%M:%S')}"
        has_active = True
    else:
        status_text = f"👋 {user.first_name}, у тебя нет активной подписки"
        has_active = False

    media = InputMediaPhoto(
        media="AgACAgIAAxkBAAIctmifC3bLDAEDlPt8QD57PlFnZrmDAAJb8zEbg5P5SAaCzB8D_yQMAQADAgADeAADNgQ",
        caption=status_text,
        parse_mode="HTML"
    )

    try:
        await callback.message.edit_media(
            media=media,
            reply_markup=get_profile_keyboard(has_active)
        )
    except Exception:
        # Если не получилось (например, было не медиа), удаляем и отправляем заново
        await callback.message.delete()
        await callback.message.answer_photo(
            photo=media.media,
            caption=media.caption,
            parse_mode=media.parse_mode,
            reply_markup=get_profile_keyboard(has_active)
        )

    await callback.answer()

@router.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery):
    try:
        await callback.message.edit_text(
            "Главное меню:",
            reply_markup=get_main_menu_keyboard()
        )
    except Exception:
        await callback.message.delete()
        await callback.message.answer(
            "Главное меню:",
            reply_markup=get_main_menu_keyboard()
        )
    await callback.answer()

# Показывает доступные тарифы для продления подписки
@router.callback_query(F.data == "renew_sub")
async def renew_subscription(callback: CallbackQuery):
    media = InputMediaPhoto(
        media="AgACAgIAAxkBAAIcm2ifAAF61HDHedb4gODeHVvSxj1G3gACSvgxG4OT8UiZRkO_erpIAQEAAwIAA3kAAzYE",
        caption="Выберите тариф:",
        parse_mode="HTML"
    )

    try:
        await callback.message.edit_media(
            media=media,
            reply_markup=get_renew_subscription_keyboard()
        )
    except Exception:
        await callback.message.delete()
        await callback.message.answer_photo(
            photo=media.media,
            caption=media.caption,
            parse_mode=media.parse_mode,
            reply_markup=get_renew_subscription_keyboard()
        )

    await callback.answer()


@router.callback_query(F.data == "back_to_profile")
async def back_to_profile(callback: CallbackQuery, db):
    user = await get_user(db, callback.from_user.id)
    if not user:
        return await callback.answer("❌ Ошибка: пользователь не найден.")

    sub = await get_active_subscription(db, user.telegram_id)
    has_active = sub and sub.is_active

    media = InputMediaPhoto(
        media="AgACAgIAAxkBAAIctmifC3bLDAEDlPt8QD57PlFnZrmDAAJb8zEbg5P5SAaCzB8D_yQMAQADAgADeAADNgQ",
        caption=f"{'🔐' if has_active else '👋'} {user.first_name}, {'подписка активна' if has_active else 'нет активной подписки'}",
        parse_mode="HTML"
    )

    try:
        await callback.message.edit_media(
            media=media,
            reply_markup=get_profile_keyboard(has_active)
        )
    except Exception:
        await callback.message.delete()
        await callback.message.answer_photo(
            photo=media.media,
            caption=media.caption,
            parse_mode=media.parse_mode,
            reply_markup=get_profile_keyboard(has_active)
        )

    await callback.answer()

# Запрашивает отзыв у пользователя, если он ещё не оставлял
@router.callback_query(F.data == "leave_feedback")
async def ask_for_feedback(callback: CallbackQuery, state: FSMContext, db):
    user = await get_user(db, callback.from_user.id)
    feedback = await get_feedback_by_user(db, user.telegram_id)
    if feedback:
        await callback.answer("Вы уже оставляли отзыв", show_alert=True)
        return

    await callback.message.answer(f"{user.first_name}, напишите ваш отзыв о боте:")
    await state.set_state(FeedbackForm.text)
    await callback.answer()


# Обрабатывает текст отзыва, отправляет его админу на модерацию
@router.message(FeedbackForm.text)
async def process_feedback(message: Message, state: FSMContext, db):
    user = await get_user(db, message.from_user.id)
    await create_feedback(db, user.telegram_id, message.text)
    await db.commit()

    # Отправляем в группу админов
    username = user.username or "аноним"
    text = f"📩 Новый отзыв от @{username} (ID: {user.telegram_id}):\n\n{message.text}"

    try:
        await message.bot.send_message(
            chat_id=ADMIN_GROUP_ID,
            text=text,
            reply_markup=get_feedback_moderation_keyboard(user.telegram_id, username)
        )
        await message.answer(f"Спасибо за отзыв, {user.first_name}! 🙌")
    except Exception as e:
        await message.answer("❌ Не удалось отправить отзыв. Попробуйте позже.")
        print(f"Ошибка отправки отзыва в группу: {e}")

    await state.clear()


# --- Выложить вакансию ---

@router.callback_query(F.data == "post_vacancy")
async def start_post_vacancy(callback: CallbackQuery, state: FSMContext):
    """
    Начало процесса публикации вакансии
    """
    await state.set_state(VacancyForm.waiting_for_content)
    media = InputMediaPhoto(
        media="AgACAgIAAxkBAAInBmilxPq8SmH88EOqFnD-j-9U2f65AAKA_DEbDtgwSWzwJKr0oRYCAQADAgADeAADNgQ",
        caption="Отправьте текст вакансии. Можно добавить фото, видео или документ.",
        parse_mode="HTML"
    )
    await callback.message.edit_media(
        media=media,
        reply_markup=get_back_main_menu()
    )
    await callback.answer()


@router.message(VacancyForm.waiting_for_content, F.text | F.photo | F.video | F.document)
async def vacancy_content_received(message: Message, state: FSMContext):
    """
    Пользователь отправил контент
    """
    # Нормализуем текст
    text = message.text or message.caption or ""
    text = text.strip()

    content = {
        "text": text,
        "photo": message.photo[-1].file_id if message.photo else None,
        "video": message.video.file_id if message.video else None,
        "document": message.document.file_id if message.document else None,
        "animation": message.animation.file_id if message.animation else None,
    }

    # ✅ Проверка дубликата: только по тексту и user_id
    async with async_session_maker() as db:
        if await is_duplicate_vacancy(db, text=text, user_id=message.from_user.id):
            await message.answer(
                "❌ Вы уже отправляли такую вакансию ранее."
            )
            await state.clear()
            await message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())
            return

    await state.update_data(content=content)
    await state.set_state(VacancyForm.confirming)

    # Показываем предварительный просмотр
    if content["photo"]:
        await message.answer_photo(
            photo=content["photo"],
            caption=f"📄 Вакансия:\n{text}"
        )
    elif content["video"]:
        await message.answer_video(
            video=content["video"],
            caption=f"📄 Вакансия:\n{text}"
        )
    elif content["document"]:
        await message.answer_document(
            document=content["document"],
            caption=f"📄 Вакансия:\n{text}"
        )
    elif content["animation"]:
        await message.answer_animation(
            animation=content["animation"],
            caption=f"📄 Вакансия:\n{text}"
        )
    else:
        await message.answer(f"📄 Вакансия:\n{text}")

    await message.answer(
        "Готово! Отправить вакансию на модерацию?",
        reply_markup=get_vacancy_confirmation_keyboard()
    )


@router.message(VacancyForm.waiting_for_content)
async def vacancy_invalid_content(message: Message):
    await message.answer("❌ Отправьте текст, фото, видео или документ.")


@router.callback_query(F.data == "cancel_vacancy", VacancyForm.confirming)
async def cancel_vacancy(callback: CallbackQuery, state: FSMContext):
    """
    Отмена публикации
    """
    await state.clear()
    await callback.message.edit_text("❌ Отправка вакансии отменена.")
    await callback.message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "confirm_vacancy", VacancyForm.confirming)
async def confirm_and_send_to_admins(callback: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    content = data["content"]
    user = callback.from_user

    # Определяем тип медиа
    media_type = None
    if content["photo"]:
        media_type = "photo"
    elif content["video"]:
        media_type = "video"
    elif content["document"]:
        media_type = "document"
    elif content["animation"]:
        media_type = "animation"

    # Формируем сообщение для админов
    header = (
        f"📩 Новая вакансия от:\n"
        f"👤 {user.full_name}\n"
        f"🆔 {user.id}\n"
        f"🔗 @{user.username or 'Нет'}\n"
    )
    full_text = f"{header}\n{content['text']}"

    try:
        if content["photo"]:
            sent_message = await bot.send_photo(
                chat_id=ADMIN_GROUP_ID,
                photo=content["photo"],
                caption=full_text
            )
        elif content["video"]:
            sent_message = await bot.send_video(
                chat_id=ADMIN_GROUP_ID,
                video=content["video"],
                caption=full_text
            )
        elif content["document"]:
            sent_message = await bot.send_document(
                chat_id=ADMIN_GROUP_ID,
                document=content["document"],
                caption=full_text
            )
        elif content["animation"]:
            sent_message = await bot.send_animation(
                chat_id=ADMIN_GROUP_ID,
                animation=content["animation"],
                caption=full_text
            )
        else:
            sent_message = await bot.send_message(
                chat_id=ADMIN_GROUP_ID,
                text=full_text
            )

        # ✅ Сохраняем все данные
        pending_vacancies[sent_message.message_id] = {
            "content": content,
            "user_id": user.id,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "media_type": media_type
        }

        await bot.edit_message_reply_markup(
            chat_id=ADMIN_GROUP_ID,
            message_id=sent_message.message_id,
            reply_markup=get_vacancy_moderation_keyboard(message_id=sent_message.message_id)
        )

        await callback.message.edit_text("✅ Вакансия отправлена на модерацию!")
        await callback.message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())

    except Exception as e:
        await callback.message.edit_text(f"❌ Не удалось отправить вакансию: {e}")
        print(f"Ошибка отправки вакансии в группу: {e}")

    await state.clear()


# --- Реакции на вакансию от пользователей ---

@router.callback_query(F.data.startswith("like_"))
async def like_vacancy(callback_query: CallbackQuery):
    """
    Пользователь нажал "Нравится"
    """
    try:
        await callback_query.message.pin(both_sides=True, disable_notification=True)
        await callback_query.answer("Вакансия закреплена. Вы помогли ей выйти в топ! ❤️🐶")
        await asyncio.sleep(3)
        await callback_query.message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())
    except Exception as e:
        await callback_query.answer(f"❌ Не удалось закрепить: {e}", show_alert=True)


@router.callback_query(F.data.startswith("dislike_"))
async def dislike_vacancy(callback: CallbackQuery, state: FSMContext):
    vac_id = int(callback.data.split("_")[1])

    # Здесь нужно получить данные об авторе вакансии
    async with async_session_maker() as db:
        result = await db.execute(select(Vacancy).where(Vacancy.id == vac_id))
        vac = result.scalars().first()

        if not vac:
            return await callback.answer("❌ Вакансия не найдена.")

        # Находим пользователя — автора вакансии
        user = await get_user(db, vac.user_id)

    # Сохраняем данные об авторе
    await state.update_data(
        reported_vacancy_text=callback.message.text or callback.message.caption,
        reported_vacancy_media=message_to_dict(callback.message),
        reported_vacancy_creator_id=vac.user_id,
        reported_vacancy_creator_username=user.username,
        reported_vacancy_creator_first_name=user.first_name or "Без имени",
        reported_vacancy_creator_last_name=user.last_name
    )

    await callback.message.reply(
        "Пожалуйста, укажи причину, почему вакансия не понравилась:",
        reply_markup=get_dislike_reasons_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "cancel_report")
async def cancel_report(callback_query: CallbackQuery):
    """
    Отмена жалобы
    """
    await callback_query.message.delete()
    await callback_query.answer("❌ Жалоба отменена.")
    await asyncio.sleep(3)
    await callback_query.message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())
    await callback_query.answer()


@router.callback_query(F.data.startswith("reason_"))
async def report_reason(callback: CallbackQuery, bot: Bot, state: FSMContext):
    """
    Обрабатывает жалобу: удаляет/открепляет вакансию, отправляет репорт админам
    """
    # Получаем сохранённые данные
    data = await state.get_data()
    vacancy_text = data.get("reported_vacancy_text", "Без текста")
    vacancy_media = data.get("reported_vacancy_media")
    creator_id = data.get("reported_vacancy_creator_id")
    creator_username = data.get("reported_vacancy_creator_username")
    creator_first_name = data.get("reported_vacancy_creator_first_name", "Неизвестно")
    creator_last_name = data.get("reported_vacancy_creator_last_name")

    # Формируем полное имя
    if creator_last_name:
        creator_full_name = f"{creator_first_name} {creator_last_name}"
    else:
        creator_full_name = creator_first_name

    # Определяем причину
    reason_map = {
        "reason_spam": "Спам",
        "reason_not_relevant": "Неактуально",
        "reason_offensive": "Оскорбительно"
    }
    reason = reason_map.get(callback.data, "Неизвестно")

    # Формируем текст жалобы
    report_text = (
        f"🚨 <b>Жалоба на вакансию</b>\n"
        f"<b>От пользователя:</b> {callback.from_user.full_name} (@{callback.from_user.username or 'N/A'})\n"
        f"<b>Причина:</b> {reason}\n\n"
        f"<b>Автор вакансии:</b> {creator_full_name} (@{creator_username or 'Нет'})\n"
        f"<b>Для связи:</b> <a href='tg://user?id={creator_id}'>Написать автору</a>\n\n"
        f"<b>Контент вакансии:</b>\n"
        f"{vacancy_text}"
    )

    try:
        # Отправляем жалобу в админ-чат
        if vacancy_media:
            if vacancy_media["type"] == "photo":
                await bot.send_photo(
                    chat_id=ADMIN_GROUP_ID,
                    photo=vacancy_media["file_id"],
                    caption=report_text,
                    parse_mode="HTML"
                )
            elif vacancy_media["type"] == "video":
                await bot.send_video(
                    chat_id=ADMIN_GROUP_ID,
                    video=vacancy_media["file_id"],
                    caption=report_text,
                    parse_mode="HTML"
                )
            elif vacancy_media["type"] == "document":
                await bot.send_document(
                    chat_id=ADMIN_GROUP_ID,
                    document=vacancy_media["file_id"],
                    caption=report_text,
                    parse_mode="HTML"
                )
            elif vacancy_media["type"] == "animation":
                await bot.send_animation(
                    chat_id=ADMIN_GROUP_ID,
                    animation=vacancy_media["file_id"],
                    caption=report_text,
                    parse_mode="HTML"
                )
        else:
            await bot.send_message(
                chat_id=ADMIN_GROUP_ID,
                text=report_text,
                parse_mode="HTML"
            )

        # ✅ Открепляем сообщение
        try:
            await callback.message.unpin()
        except Exception as e:
            print(f"Не удалось открепить сообщение: {e}")

        # ✅ Удаляем сообщение с вакансией
        await callback.message.delete()

        # ✅ Удаляем сообщение с кнопками ("Пожалуйста, укажите причину...")
        try:
            await callback.message.reply_to_message.delete()
        except Exception:
            pass

        # ✅ Отправляем финальное сообщение
        await callback.message.answer("Эта вакансия скрыта для вас. Спасибо за обратную связь!")
        await asyncio.sleep(3)
        await callback.message.answer("Главное меню:", reply_markup=get_main_menu_keyboard())

    except Exception as e:
        print(f"❌ Ошибка при обработке жалобы: {e}")
        await callback.message.answer("Произошла ошибка при отправке жалобы.")
    finally:
        await state.clear()
        await callback.answer()



# # Функция для получения id стикера
# @router.message(F.sticker)
# async def get_sticker_id(message: Message):
#     await message.answer(f"file_id стикера:\n\n<code>{message.sticker.file_id}</code>")

# # Функция для получения id фото
# @router.message(F.photo)
# async def get_photo_id(message: Message):
#     file_id = message.photo[-1].file_id
#     await message.answer(f"<code>{file_id}</code>")

# # Функция для получения id эффекта
# @router.message()
# async def log_message(message: Message):
#     if message.effect_id:
#         print(f"🎯 Эффект: {message.effect_id}")