import asyncio
from asyncio import Lock
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message, InputMediaPhoto, InputMediaDocument, InputMediaVideo, InputMediaAnimation
from aiogram.fsm.context import FSMContext
from app.keyboards.InlineKb import (
    get_help_menu_keyboard,
    get_back_to_help_keyboard,
    get_send_cancel_keyboard,
    get_support_reply_keyboard
)
from app.states import HelpSupport
from app.config import ADMIN_GROUP_ID
from typing import Dict, List

router = Router()

# Глобальные переменные для обработки медиа-групп
media_group_lock = Lock()
pending_albums: Dict[str, List[Message]] = {}
user_support_data: Dict[int, Dict] = {}  # user_id -> {media_group_id, messages, etc}

# Константа: фоновое изображение для всего раздела помощи
HELP_MEDIA = InputMediaPhoto(
    media="AgACAgIAAxkBAAInBGilxKdG3naMhvI8yoh8UNXleyISAAJ-_DEbDtgwSS6JMeNE4FHbAQADAgADeAADNgQ",
    caption="",
    parse_mode="HTML"
)

FAQ = {
    "help_vacancies": (
        "<b>Какие вакансии ищет Джоби?</b>\n\n"
        "🔍 <b>Бот собирает эксклюзивные офферы для директологов:</b>\n\n"
        "• Настройка и ведение рекламы (Яндекс.Директ, Google Ads)\n"
        "• PPC-специалисты — Руководители рекламных направлений\n"
        "• Удалённые и гибридные позиции\n\n"
        "🔄 Источники в реальном времени:\n\n"
        "• Закрытые чаты HR и студий\n"
        "• Telegram-каналы с проверенными вакансиями\n"
        "• Прямые запросы от работодателей\n\n"
        "💬 <b>Остались вопросы?</b> Обратитесь в поддержку — всегда поможем!"
    ),
    "help_contacts": (
        "📞 <b>Как связаться с работодателями?</b>\n\n"
        "Каждая вакансия содержит кнопки контактов (Telegram или ссылка на форму).\n"
        "Нажми на них, чтобы связаться с работодателем напрямую. Убедись, что настройки приватности в Telegram разрешают сообщения!\n\n"
        "💬 <b>Остались вопросы?</b> Обратитесь в поддержку — всегда поможем!"
    ),
    "help_trial": (
        "🧪 <b>Как работает пробный период?</b>\n\n"
        "Вы получаете 7 дней полного доступа бесплатно.\n"
        "В этот период:\n"
        "• Получаете полный доступ к вакансиям, включая недавние и самые популярные\n"
        "• Можете откликаться\n"
        "• Видите контакты\n"
        "• Получаете рекомендации\n\n"
        "По окончании — доступ закрывается. "
        "Подписку можно продлить в любой момент.\n\n"
        "💬 <b>Остались вопросы?</b> Обратитесь в поддержку — всегда поможем!"
    ),
    "help_renew": (
        "🔁 <b>Как продлить подписку?</b>\n\n"
        "1. Вернитель в <b>Главное меню</b>, перейдите в <b>Профиль</b> → <b>Продлить подписку</b>\n"
        "2. Выберите тариф: неделя, месяц или 3 месяца\n"
        "3. Оплатите по ссылке\n"
        "4. Подписка активируется автоматически\n\n"
        "💬 <b>Остались вопросы?</b> Обратитесь в поддержку — всегда поможем!"
    )
}

@router.message(Command("help"))
async def help_command(message: Message):
    """Обработчик команды /help"""
    media = InputMediaPhoto(
        media=HELP_MEDIA.media,
        caption="📘 <b>Раздел помощи</b>\n\n"
                "Выберите интересующий вопрос:",
        parse_mode="HTML"
    )
    await message.answer_photo(
        photo=media.media,
        caption=media.caption,
        reply_markup=get_help_menu_keyboard(),
        parse_mode=media.parse_mode
    )

@router.callback_query(F.data == "help")
async def show_help_menu(callback: CallbackQuery):
    media = InputMediaPhoto(
        media=HELP_MEDIA.media,
        caption="📘 <b>Раздел помощи</b>\n\n"
                "Выберите интересующий вопрос:",
        parse_mode="HTML"
    )
    await callback.message.edit_media(
        media=media,
        reply_markup=get_help_menu_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "help_support")
async def start_support_request(callback: CallbackQuery, state: FSMContext):
    await state.set_state(HelpSupport.waiting_for_message)

    media = InputMediaPhoto(
        media=HELP_MEDIA.media,
        caption="📬 <b>Связаться с поддержкой</b>\n\n"
                "Напишите ваше сообщение. Вы можете отправить текст, фото, видео, файлы или альбом.",
        parse_mode="HTML"
    )

    await callback.message.edit_media(
        media=media,
        reply_markup=get_back_to_help_keyboard()
    )
    await callback.answer()


@router.message(HelpSupport.waiting_for_message, F.media_group_id)
async def handle_album_part(message: Message, state: FSMContext):
    """Обработка части медиа-альбома"""
    media_group_id = message.media_group_id
    user_id = message.from_user.id
    
    async with media_group_lock:
        if media_group_id not in pending_albums:
            pending_albums[media_group_id] = []
            # Запускаем таймер для обработки альбома
            asyncio.create_task(process_album(media_group_id, user_id, state))
        
        pending_albums[media_group_id].append(message)


async def process_album(media_group_id: str, user_id: int, state: FSMContext):
    """Обработка полного альбома"""
    await asyncio.sleep(2)  # Ждем все части альбома

    async with media_group_lock:
        if media_group_id not in pending_albums:
            return
        album_messages = pending_albums.pop(media_group_id)
        if not album_messages:
            return

    # Собираем ВЕСЬ текст из всех сообщений альбома
    all_text_parts = []
    for msg in album_messages:
        if msg.caption:
            all_text_parts.append(msg.caption)
        elif msg.text:
            all_text_parts.append(msg.text)

    full_text = "\n".join(all_text_parts).strip()

    # Сохраняем данные альбома для пользователя
    user_support_data[user_id] = {
        'media_group_id': media_group_id,
        'messages': album_messages,
        'is_album': True,
        'caption': full_text  # Сохраняем полный текст
    }

    # Показываем предпросмотр альбома пользователю
    first_message = album_messages[0]

    # Формируем отображаемый текст
    display_caption = full_text or "📎 Альбом из медиафайлов"

    # Создаем медиа-группу для предпросмотра
    media_group = []
    for i, msg in enumerate(album_messages):
        if msg.photo:
            media = InputMediaPhoto(
                media=msg.photo[-1].file_id,
                caption=display_caption if i == 0 else None,
                parse_mode="HTML"
            )
        elif msg.video:
            media = InputMediaVideo(
                media=msg.video.file_id,
                caption=display_caption if i == 0 else None,
                parse_mode="HTML"
            )
        elif msg.document:
            media = InputMediaDocument(
                media=msg.document.file_id,
                caption=display_caption if i == 0 else None,
                parse_mode="HTML"
            )
        elif msg.animation:
            media = InputMediaAnimation(
                media=msg.animation.file_id,
                caption=display_caption if i == 0 else None,
                parse_mode="HTML"
            )
        else:
            continue
        media_group.append(media)

    try:
        # Отправляем альбом для предпросмотра
        sent_messages = await first_message.bot.send_media_group(
            chat_id=user_id,
            media=media_group
        )

        # Сохраняем ID отправленных сообщений
        user_support_data[user_id]['preview_message_ids'] = [m.message_id for m in sent_messages]

        # Отправляем кнопки подтверждения
        confirm_message = await first_message.bot.send_message(
            chat_id=user_id,
            text="📤 Готово! Отправить это сообщение в поддержку?",
            reply_to_message_id=sent_messages[-1].message_id,
            reply_markup=get_send_cancel_keyboard(media_group_id, is_album=True)
        )
        user_support_data[user_id]['confirm_message_id'] = confirm_message.message_id

    except Exception as e:
        await first_message.bot.send_message(
            chat_id=user_id,
            text=f"❌ Ошибка при обработке альбома: {str(e)}"
        )
        

@router.message(HelpSupport.waiting_for_message)
async def handle_single_message(message: Message, state: FSMContext):
    """Обработка одиночного сообщения"""
    user_id = message.from_user.id
    
    # Сохраняем данные сообщения
    user_support_data[user_id] = {
        'message': message,
        'is_album': False
    }
    
    try:
        # Копируем сообщение для предпросмотра
        if message.photo:
            sent_message = await message.bot.send_photo(
                chat_id=user_id,
                photo=message.photo[-1].file_id,
                caption=message.caption,
                parse_mode="HTML"
            )
        elif message.video:
            sent_message = await message.bot.send_video(
                chat_id=user_id,
                video=message.video.file_id,
                caption=message.caption,
                parse_mode="HTML"
            )
        elif message.document:
            sent_message = await message.bot.send_document(
                chat_id=user_id,
                document=message.document.file_id,
                caption=message.caption,
                parse_mode="HTML"
            )
        elif message.animation:
            sent_message = await message.bot.send_animation(
                chat_id=user_id,
                animation=message.animation.file_id,
                caption=message.caption,
                parse_mode="HTML"
            )
        elif message.text:
            sent_message = await message.bot.send_message(
                chat_id=user_id,
                text=message.text,
                parse_mode="HTML"
            )
        else:
            await message.answer("❌ Неподдерживаемый тип сообщения")
            return
        
        # Сохраняем ID предпросмотра
        user_support_data[user_id]['preview_message_id'] = sent_message.message_id
        
        # Отправляем кнопки подтверждения
        confirm_message = await message.bot.send_message(
            chat_id=user_id,
            text="📤 Готово! Отправить это сообщение в поддержку?",
            reply_to_message_id=sent_message.message_id,
            reply_markup=get_send_cancel_keyboard(f"single_{user_id}")
        )
        
        user_support_data[user_id]['confirm_message_id'] = confirm_message.message_id
        
    except Exception as e:
        await message.answer(f"❌ Ошибка при обработке сообщения: {str(e)}")
        await message.answer_photo(
            photo=HELP_MEDIA.media,
            caption="📘 <b>Раздел помощи</b>\n\nВыберите интересующий вопрос:",
            reply_markup=get_help_menu_keyboard(),
            parse_mode="HTML"
        )


@router.callback_query(F.data.startswith("send_to_support_"))
async def send_to_support(callback: CallbackQuery, state: FSMContext):
    """Отправка сообщения в поддержку"""
    data_parts = callback.data.split('_')
    media_id = '_'.join(data_parts[3:])  # Получаем media_group_id или single_id
    user_id = callback.from_user.id
    user = callback.from_user

    if user_id not in user_support_data:
        await callback.answer("❌ Данные не найдены. Попробуйте снова.")
        return

    user_data = user_support_data[user_id]

    try:
        # Формируем заголовок для админов
        caption = (
            f"📩 <b>Новое обращение в поддержку</b>\n"
            f"👤 <b>Пользователь:</b> {user.full_name}\n"
            f"🆔 <b>ID:</b> <code>{user_id}</code>\n"
            f"🔗 <b>Юзернейм:</b> @{user.username or 'Нет'}\n\n"
        )

        last_message_id = None

        # app/user/help.py - ОБНОВЛЕННАЯ ФУНКЦИЯ send_to_support (часть для альбомов)

        if user_data['is_album']:
            # Отправка альбома
            media_group = []
            
            # Собираем весь текст из всех сообщений альбома
            all_text_parts = []
            for msg in user_data['messages']:
                if msg.caption:
                    all_text_parts.append(msg.caption)
                elif msg.text:
                    all_text_parts.append(msg.text)
            
            full_text = "\n".join(all_text_parts) if all_text_parts else ""
            
            for i, msg in enumerate(user_data['messages']):
                if msg.photo:
                    # Для первого медиа добавляем заголовок и весь текст
                    if i == 0:
                        media = InputMediaPhoto(
                            media=msg.photo[-1].file_id,
                            caption=caption + full_text,
                            parse_mode="HTML"
                        )
                    else:
                        # Для остальных медиа не добавляем текст
                        media = InputMediaPhoto(
                            media=msg.photo[-1].file_id
                        )
                elif msg.video:
                    if i == 0:
                        media = InputMediaVideo(
                            media=msg.video.file_id,
                            caption=caption + full_text,
                            parse_mode="HTML"
                        )
                    else:
                        media = InputMediaVideo(
                            media=msg.video.file_id
                        )
                elif msg.document:
                    if i == 0:
                        media = InputMediaDocument(
                            media=msg.document.file_id,
                            caption=caption + full_text,
                            parse_mode="HTML"
                        )
                    else:
                        media = InputMediaDocument(
                            media=msg.document.file_id
                        )
                elif msg.animation:
                    if i == 0:
                        media = InputMediaAnimation(
                            media=msg.animation.file_id,
                            caption=caption + full_text,
                            parse_mode="HTML"
                        )
                    else:
                        media = InputMediaAnimation(
                            media=msg.animation.file_id
                        )
                else:
                    # Текстовые сообщения отправляем отдельно
                    if msg.text:
                        await callback.bot.send_message(
                            chat_id=ADMIN_GROUP_ID,
                            text=caption + msg.text,
                            parse_mode="HTML"
                        )
                    continue
                    
                media_group.append(media)
            
            if media_group:
                sent_messages = await callback.bot.send_media_group(
                    chat_id=ADMIN_GROUP_ID,
                    media=media_group
                )
                last_message_id = sent_messages[-1].message_id

        else:
            # Отправка одиночного сообщения
            message_obj = user_data['message']

            if message_obj.photo:
                sent_message = await callback.bot.send_photo(
                    chat_id=ADMIN_GROUP_ID,
                    photo=message_obj.photo[-1].file_id,
                    caption=caption + (message_obj.caption or ""),
                    parse_mode="HTML"
                )
                last_message_id = sent_message.message_id

            elif message_obj.video:
                sent_message = await callback.bot.send_video(
                    chat_id=ADMIN_GROUP_ID,
                    video=message_obj.video.file_id,
                    caption=caption + (message_obj.caption or ""),
                    parse_mode="HTML"
                )
                last_message_id = sent_message.message_id

            elif message_obj.document:
                sent_message = await callback.bot.send_document(
                    chat_id=ADMIN_GROUP_ID,
                    document=message_obj.document.file_id,
                    caption=caption + (message_obj.caption or ""),
                    parse_mode="HTML"
                )
                last_message_id = sent_message.message_id

            elif message_obj.animation:
                sent_message = await callback.bot.send_animation(
                    chat_id=ADMIN_GROUP_ID,
                    animation=message_obj.animation.file_id,
                    caption=caption + (message_obj.caption or ""),
                    parse_mode="HTML"
                )
                last_message_id = sent_message.message_id

            elif message_obj.text:
                sent_message = await callback.bot.send_message(
                    chat_id=ADMIN_GROUP_ID,
                    text=caption + message_obj.text,
                    parse_mode="HTML"
                )
                last_message_id = sent_message.message_id

        # ✅ Отправляем ОДНО сообщение с кнопкой "💬 Ответить" под оригинальным сообщением
        if last_message_id:
            await callback.bot.send_message(
                chat_id=ADMIN_GROUP_ID,
                text="✉️ Напишите ответ для пользователя:",
                reply_to_message_id=last_message_id,
                reply_markup=get_support_reply_keyboard(user_id)
            )

        # Удаляем предпросмотр у пользователя
        try:
            if user_data['is_album']:
                for msg_id in user_data.get('preview_message_ids', []):
                    try:
                        await callback.bot.delete_message(chat_id=user_id, message_id=msg_id)
                    except Exception:
                        pass
            else:
                try:
                    await callback.bot.delete_message(chat_id=user_id, message_id=user_data.get('preview_message_id'))
                except Exception:
                    pass

            try:
                await callback.bot.delete_message(chat_id=user_id, message_id=user_data.get('confirm_message_id'))
            except Exception:
                pass
        except Exception as e:
            print(f"Ошибка при удалении предпросмотра: {e}")

        # Отправляем подтверждение пользователю
        try:
            await callback.message.edit_text(
                "✅ Ваше сообщение отправлено в поддержку. Ожидайте ответа."
            )
        except Exception:
            await callback.message.answer(
                "✅ Ваше сообщение отправлено в поддержку. Ожидайте ответа."
            )

        # Возвращаем в меню помощи
        await callback.message.answer_photo(
            photo=HELP_MEDIA.media,
            caption="📘 <b>Раздел помощи</b>\n\nВыберите интересующий вопрос:",
            reply_markup=get_help_menu_keyboard(),
            parse_mode="HTML"
        )

    except Exception as e:
        print(f"Ошибка отправки в поддержку: {e}")
        try:
            await callback.message.edit_text(
                f"❌ Ошибка отправки: {str(e)[:100]}",
                reply_markup=get_back_to_help_keyboard()
            )
        except Exception:
            await callback.message.answer(
                f"❌ Ошибка отправки: {str(e)[:100]}",
                reply_markup=get_back_to_help_keyboard()
            )

    await state.clear()
    # Очищаем данные пользователя
    if user_id in user_support_data:
        del user_support_data[user_id]

    await callback.answer()


@router.callback_query(F.data.startswith("cancel_support_"))
async def cancel_support(callback: CallbackQuery, state: FSMContext):
    """Отмена отправки сообщения в поддержку"""
    user_id = callback.from_user.id
    
    if user_id in user_support_data:
        user_data = user_support_data[user_id]
        
        # Удаляем предпросмотр
        try:
            if user_data['is_album']:
                for msg_id in user_data.get('preview_message_ids', []):
                    try:
                        await callback.bot.delete_message(chat_id=user_id, message_id=msg_id)
                    except:
                        pass  # Игнорируем ошибки удаления
            else:
                try:
                    await callback.bot.delete_message(
                        chat_id=user_id, 
                        message_id=user_data.get('preview_message_id')
                    )
                except:
                    pass
            
            try:
                await callback.bot.delete_message(
                    chat_id=user_id, 
                    message_id=user_data.get('confirm_message_id')
                )
            except:
                pass
        except Exception as e:
            print(f"Ошибка при удалении предпросмотра: {e}")
        
        # Очищаем данные
        del user_support_data[user_id]
    
    try:
        # Возвращаем к меню помощи - используем answer вместо edit_media
        await callback.message.answer("❌ Отправка отменена.")
        await callback.message.answer_photo(
            photo=HELP_MEDIA.media,
            caption="📘 <b>Раздел помощи</b>\n\nВыберите интересующий вопрос:",
            reply_markup=get_help_menu_keyboard(),
            parse_mode="HTML"
        )
        
        # Пытаемся удалить оригинальное сообщение с кнопками, если оно еще существует
        try:
            await callback.message.delete()
        except:
            pass
            
    except Exception as e:
        print(f"Ошибка при отмене: {e}")
        # Если не получается отредактировать, просто отправляем новое сообщение
        await callback.message.answer("❌ Отправка отменена.")
        await callback.message.answer_photo(
            photo=HELP_MEDIA.media,
            caption="📘 <b>Раздел помощи</b>\n\nВыберите интересующий вопрос:",
            reply_markup=get_help_menu_keyboard(),
            parse_mode="HTML"
        )
    await state.clear()
    await callback.answer()


# app/user/help.py - ОБНОВЛЕННАЯ ОБРАБОТКА КНОПКИ "НАЗАД"
@router.callback_query(F.data == "back_to_help")
async def back_to_help(callback: CallbackQuery, state: FSMContext):
    """Возврат к меню помощи"""
    await state.clear()
    
    # Очищаем временные данные пользователя
    user_id = callback.from_user.id
    if user_id in user_support_data:
        del user_support_data[user_id]
    
    try:
        media = InputMediaPhoto(
            media=HELP_MEDIA.media,
            caption="📘 <b>Раздел помощи</b>\n\nВыберите интересующий вопрос:",
            parse_mode="HTML"
        )
        await callback.message.edit_media(
            media=media,
            reply_markup=get_help_menu_keyboard()
        )
    except:
        # Если не получается отредактировать, отправляем новое сообщение
        await callback.message.answer_photo(
            photo=HELP_MEDIA.media,
            caption="📘 <b>Раздел помощи</b>\n\nВыберите интересующий вопрос:",
            reply_markup=get_help_menu_keyboard(),
            parse_mode="HTML"
        )
    
    await callback.answer()


@router.callback_query(F.data.startswith("help_"))
async def show_faq_answer(callback: CallbackQuery):
    answer = FAQ.get(callback.data)
    if not answer:
        return await callback.answer("❓ Вопрос не найден")

    media = InputMediaPhoto(
        media=HELP_MEDIA.media,
        caption=answer,
        parse_mode="HTML"
    )

    await callback.message.edit_media(
        media=media,
        reply_markup=get_back_to_help_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()


