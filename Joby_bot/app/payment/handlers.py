import os
import time
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message, InputMediaPhoto
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest

from app.database.crud import create_subscription, get_user
from app.database.data import async_session_maker
from app.payment.utils import generate_payment_link, get_day_word
from app.keyboards.InlineKb import get_payment_keyboard, get_renew_subscription_keyboard, get_main_menu_keyboard
from app.states import PaymentForm

router = Router()


TARIFFS = {
    "week": {"days": 7, "price": 299, "name": "на неделю"},
    "month": {"days": 30, "price": 999, "name": "на месяц"},
    "3month": {"days": 90, "price": 2499, "name": "на 3 месяца"}
}


@router.callback_query(F.data.startswith("sub_") & F.data.endswith("_payment"))
async def start_payment(callback: CallbackQuery, state: FSMContext):
    period = callback.data.split("_")[1]
    tariff = TARIFFS.get(period)
    if not tariff:
        return await callback.answer("❌ Неизвестный тариф")

    user_id = callback.from_user.id
    inv_id = abs(hash(f"{user_id}_{period}_{int(time.time())}")) % 10**10
    description = f"Подписка {tariff['name']}"

    url = generate_payment_link(
        merchant_login=os.getenv("MERCHANT_LOGIN"),
        merchant_password_1=os.getenv("PASSWORD1"),
        cost=tariff["price"],
        number=inv_id,
        description=description,
        period=period,
        user_id=user_id,
        is_test=int(os.getenv("IS_TEST_MODE", "1"))
    )

    await state.update_data(inv_id=inv_id, period=period)

    try:
        await callback.message.edit_text(
            f"💳 Оплата подписки {tariff['name']}\n"
            f"Сумма: {tariff['price']}₽\n\n"
            f"Нажмите кнопку ниже для перехода к оплате.",
            reply_markup=get_payment_keyboard(url, period)
        )
    except Exception:
        await callback.message.answer(
            f"💳 Оплата подписки {tariff['name']}\n"
            f"Сумма: {tariff['price']}₽\n\n"
            f"Нажмите кнопку ниже для перехода к оплате.",
            reply_markup=get_payment_keyboard(url, period)
        )
        await callback.message.delete()

    await state.set_state(PaymentForm.select_period)
    await callback.answer()


@router.callback_query(F.data.startswith("back_to_") & F.data.endswith("_payment"))
async def back_to_tariffs(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_media(
            media=InputMediaPhoto(
                media="AgACAgIAAxkBAAIcm2ifAAF61HDHedb4gODeHVvSxj1G3gACSvgxG4OT8UiZRkO_erpIAQEAAwIAA3kAAzYE",
                caption="Выберите тариф:",
                parse_mode="HTML"
            ),
            reply_markup=get_renew_subscription_keyboard()
        )
    await callback.answer()


@router.message(F.text == "/success")
async def manual_payment_success(message: Message):
    user_id = message.from_user.id
    async with async_session_maker() as db:
        user = await get_user(db, user_id)
        if not user:
            return await message.answer("❌ Пользователь не найден")

        # Активируем подписку на месяц (для теста)
        await create_subscription(db, user_id, is_trial=False, days=30)
        await db.commit()

    days = 30
    day_word = get_day_word(days)

    await message.answer(
        f"🎉 Оплата прошла успешно! Подписка активирована на {days} {day_word} 🚀🔥\n\n"
        "🔥 Теперь Джоби будет искать лучшие вакансии специально для вас.\n\n"
        "Чтобы сделать этот период максимально полезным:\n\n"
        "📌 Прочитайте наш гайд\n"
        "<a href='https://t.me/anastasiaadss/174'> Какие ошибки допускает 99% директологов при откликах</a>\n"
        "💡 <a href='https://t.me/anastasiaadss/176'> Та самая структура отклика, которая продает</a>\n\n"
        "💡 От директолога для директолога: только проверенные фишки, которые работают.\n\n"
        "А пока — Джоби уже начал поиск. Первые вакансии появятся у вас совсем скоро!",
        parse_mode="HTML",
        reply_markup=get_main_menu_keyboard()
    )


async def send_payment_success_message(bot: Bot, user_id: int, days: int):
    """
    Отправляет пользователю сообщение после успешной оплаты
    """
    day_word = get_day_word(days)
    text = (
        f"🎉 Оплата прошла успешно! Подписка активирована на {days} {day_word} 🚀🔥\n\n"
        "🔥 Теперь Джоби будет искать лучшие вакансии специально для вас.\n\n"
        "Чтобы сделать этот период максимально полезным:\n\n"
        "📌 Прочитайте наш гайд\n"
        "<a href='https://t.me/anastasiaadss/174'> Какие ошибки допускает 99% директологов при откликах</a>\n"
        "💡 <a href='https://t.me/anastasiaadss/176'> Та самая структура отклика, которая продает</a>\n\n"
        "💡 От директолога для директолога: только проверенные фишки, которые работают.\n\n"
        "А пока — Джоби уже начал поиск. Первые вакансии появятся у вас совсем скоро!",
    )
    try:
        await bot.send_message(user_id, text, parse_mode="HTML", reply_markup=get_main_menu_keyboard())
    except Exception as e:
        print(f"❌ Не удалось отправить сообщение пользователю {user_id}: {e}")