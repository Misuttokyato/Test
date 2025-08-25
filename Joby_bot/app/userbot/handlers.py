# app/userbot/handlers.py
import asyncio
import logging
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from sqlalchemy import select
from pyrogram import Client
from pyrogram.errors import SessionPasswordNeeded, PhoneCodeInvalid, PhoneCodeExpired

from app.keyboards.InlineKb import (
    get_userbot_menu_keyboard,
    get_back_userbot_menu_keyboard,
    get_cancel_userbot_keyboard
)
from app.states import UserBotAdd
from app.userbot.manager import UserbotManager
from app.config import API_ID, API_HASH, USERBOT_WORKDIR
from app.database.data import async_session_maker
from app.database.models import UserBot

router = Router()
logger = logging.getLogger(__name__)

# Инициализация менеджера юзерботов
userbot_manager = UserbotManager(
    api_id=API_ID,
    api_hash=API_HASH,
    workdir=USERBOT_WORKDIR
)

# Загрузка аккаунтов при старте
async def load_userbot_accounts():
    await userbot_manager.load_accounts()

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
        "📛 Введите имя для юзербота (например, <b>userbot_1</b>):",
        reply_markup=get_back_userbot_menu_keyboard(),
        parse_mode='HTML'
    )
    await callback.answer()


# ... остальной код ...

@router.message(UserBotAdd.waiting_for_name)
async def userbot_enter_name(message: Message, state: FSMContext):
    name = message.text.strip()
    async with async_session_maker() as db:
        exists = await db.execute(select(UserBot).where(UserBot.session_name == name))
        if exists.scalars().first():
            await message.answer("❌ Юзербот с таким именем уже существует. Выберите другое имя:")
            return
    if not name:
        await message.answer("❌ Имя не может быть пустым. Попробуйте снова:")
        return
    
    await state.update_data(name=name)
    await state.set_state(UserBotAdd.waiting_for_phone)
    await message.answer(
        "📞 Введите номер телефона в формате +7XXXXXXXXXX:",
        reply_markup=get_cancel_userbot_keyboard()
    )

@router.message(UserBotAdd.waiting_for_code)
async def userbot_enter_code(message: Message, state: FSMContext):
    code = message.text.strip()
    if not code.isdigit():
        await message.answer("❌ Код должен содержать только цифры. Введите код:")
        return
    
    data = await state.get_data()
    login_info = data["login_info"]
    
    try:
        result = await userbot_manager.sign_in_code(login_info, code)
        
        if result == "password_required":
            await state.set_state(UserBotAdd.waiting_for_password)
            await message.answer(
                "🔐 Требуется двухфакторная аутентификация. Введите пароль:",
                reply_markup=get_cancel_userbot_keyboard()
            )
        else:
            # Успешная авторизация
            session_string = await result.export_session_string()
            await userbot_manager.save_userbot_to_db(
                data["name"],
                login_info["phone"],
                session_string
            )
            
            await message.answer(
                f"✅ Юзербот '{data['name']}' успешно добавлен и активирован!",
                reply_markup=get_back_userbot_menu_keyboard()
            )
            await state.clear()
            
    except (PhoneCodeInvalid, PhoneCodeExpired) as e:
        await message.answer(
            "❌ Неверный или просроченный код. Введите код снова:",
            reply_markup=get_cancel_userbot_keyboard()
        )
    except Exception as e:
        logger.error(f"Ошибка при авторизации: {e}")
        await message.answer(
            "❌ Ошибка при авторизации. Попробуйте снова:",
            reply_markup=get_cancel_userbot_keyboard()
        )


@router.message(UserBotAdd.waiting_for_code)
async def userbot_enter_code(message: Message, state: FSMContext):
    code = message.text.strip()
    if not code.isdigit():
        await message.answer("❌ Код должен содержать только цифры. Введите код:")
        return
    
    data = await state.get_data()
    login_info = data["login_info"]
    
    try:
        result = await userbot_manager.sign_in_code(login_info, code)
        
        if result == "password_required":
            await state.set_state(UserBotAdd.waiting_for_password)
            await message.answer(
                "🔐 Требуется двухфакторная аутентификация. Введите пароль:",
                reply_markup=get_cancel_userbot_keyboard()
            )
        else:
            # Успешная авторизация
            async with async_session_maker() as db:
                userbot = UserBot(
                    name=data["name"],
                    phone=login_info["phone"],
                    session_data=await result.export_session_string(),
                    is_active=True
                )
                db.add(userbot)
                await db.commit()
            
            await message.answer(
                f"✅ Юзербот '{data['name']}' успешно добавлен и активирован!",
                reply_markup=get_back_userbot_menu_keyboard()
            )
            await state.clear()
            
    except (PhoneCodeInvalid, PhoneCodeExpired) as e:
        await message.answer(
            "❌ Неверный или просроченный код. Введите код снова:",
            reply_markup=get_cancel_userbot_keyboard()
        )
    except Exception as e:
        logger.error(f"Ошибка при авторизации: {e}")
        await message.answer(
            "❌ Ошибка при авторизации. Попробуйте снова:",
            reply_markup=get_cancel_userbot_keyboard()
        )


@router.message(UserBotAdd.waiting_for_password)
async def userbot_enter_password(message: Message, state: FSMContext):
    password = message.text.strip()
    data = await state.get_data()
    login_info = data["login_info"]
    
    try:
        session_string = await userbot_manager.complete_login(login_info, password)
        
        # Сохраняем в базу данных
        await userbot_manager.save_userbot_to_db(
            data["name"],
            login_info["phone"],
            session_string
        )
        
        await message.answer(
            f"✅ Юзербот '{data['name']}' успешно добавлен и активирован!",
            reply_markup=get_back_userbot_menu_keyboard()
        )
        await state.clear()
        
    except Exception as e:
        logger.error(f"Ошибка при проверке пароля: {e}")
        await message.answer(
            "❌ Неверный пароль. Введите пароль снова:",
            reply_markup=get_cancel_userbot_keyboard()
        )


@router.callback_query(F.data == "userbot_join_chats")
async def join_chats(callback: CallbackQuery):
    try:
        # Получаем следующего доступного юзербота
        userbot = userbot_manager.get_next_userbot()
        
        # Импортируем здесь чтобы избежать циклических импортов
        from app.userbot.services import search_and_join_chats
        
        await callback.message.edit_text(
            "🔄 Подключение к чатам...",
            reply_markup=get_back_userbot_menu_keyboard()
        )
        
        # Запускаем процесс присоединения к чатам
        await search_and_join_chats(userbot)
        
        await callback.message.edit_text(
            "✅ Юзербот успешно присоединился к релевантным чатам!",
            reply_markup=get_back_userbot_menu_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Ошибка при присоединении к чатам: {e}")
        await callback.message.edit_text(
            f"❌ Ошибка при присоединении к чатам: {str(e)[:100]}",
            reply_markup=get_back_userbot_menu_keyboard()
        )
    
    await callback.answer()

@router.callback_query(F.data == "cancel_userbot")
async def cancel_userbot(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "❌ Добавление юзербота отменено.",
        reply_markup=get_back_userbot_menu_keyboard()
    )
    await callback.answer()