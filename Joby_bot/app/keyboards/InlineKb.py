from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_start_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔥ТОП-3 вакансии", callback_data="top_vacancies")
    return builder.as_markup()

def get_begin_trial_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Начать бесплатно", callback_data="begin_trial")
    builder.adjust(1)
    return builder.as_markup()

def get_subscription_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="➡️Активировать бесплатно", callback_data="activate_trial")
    builder.adjust(1)
    return builder.as_markup()

def get_main_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🐶 Мой профиль", callback_data="my_profile")
    builder.button(text="❓ Помощь", callback_data="help")
    builder.button(text="📥 Выложить вакансию", callback_data="post_vacancy")
    builder.adjust(1)
    return builder.as_markup()

def get_profile_keyboard(has_active_sub: bool):
    builder = InlineKeyboardBuilder()
    if has_active_sub:
        builder.button(text="✅ Подписка активна", callback_data="active_sub")
    else:
        builder.button(text="Продлить подписку ❤️", callback_data="renew_sub")
    builder.button(text="📢 Сомневаешься? - Отзывы!", url="https://t.me/+JTISfloapX1kZDRi")
    builder.button(text="⬅️ Вернуться", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()

def get_renew_subscription_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="1 неделя - 299₽", callback_data="sub_week_payment")
    builder.button(text="1 месяц - 999₽", callback_data="sub_month_payment")
    builder.button(text="3 месяца - 2499₽", callback_data="sub_3month_payment")
    builder.button(text="📢 Отзывы", url="https://t.me/+JTISfloapX1kZDRi")
    builder.button(text="⬅️ Назад", callback_data="back_to_profile")
    builder.adjust(2, 2, 1)
    return builder.as_markup()

def end_subscription_renew_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="1 неделя - 299₽", callback_data="sub_week_payment")
    builder.button(text="1 месяц - 999₽", callback_data="sub_month_payment")
    builder.button(text="3 месяца - 2499₽", callback_data="sub_3month_payment")
    builder.button(text="📢 Отзывы", url="https://t.me/+JTISfloapX1kZDRi")
    builder.adjust(2)
    return builder.as_markup()

def get_admin_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data="admin_stats")
    builder.button(text="✉️ Рассылка", callback_data="admin_broadcast")
    builder.button(text="🔐 Подписка", callback_data="admin_subscriptions")
    builder.button(text="💼 Вакансии", callback_data="admin_vacancies")
    builder.button(text="📝 Тексты и файлы", callback_data="admin_texts_files")
    builder.button(text="📝 Список админов", callback_data="admin_list")
    builder.adjust(2, 2, 2)
    return builder.as_markup()

def get_vacancy_management_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 Модерация", callback_data="vacancy_moderate")
    builder.button(text="✅ Одобренные", callback_data="approved_vacancies")
    builder.button(text="❌ Отклоненные", callback_data="rejected_vacancies")
    builder.button(text="📊 Статистика", callback_data="vacancy_stats")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2, 2, 1)
    return builder.as_markup()

def get_vacancy_moderation_keyboard(message_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Одобрить", callback_data=f"approve_{message_id}")
    builder.button(text="❌ Отклонить", callback_data=f"reject_{message_id}")
    builder.adjust(1)
    return builder.as_markup()


def get_dislike_reasons_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🚫 Спам", callback_data="reason_spam")
    builder.button(text="📅 Неактуально", callback_data="reason_not_relevant")
    builder.button(text="💢 Оскорбительно", callback_data="reason_offensive")
    builder.button(text="⬅️ Отмена", callback_data="cancel_report")
    builder.adjust(1)
    return builder.as_markup()

def get_texts_files_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📌 Дожимные тексты", callback_data="texts_push")
    builder.button(text="📚 Полезные материалы", callback_data="texts_helpful")
    builder.button(text="💪 Мотивация", callback_data="texts_motivation")
    builder.button(text="🔄 Обновить шаблоны", callback_data="texts_refresh")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2, 2, 1)
    return builder.as_markup()

def get_broadcast_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить рассылку", callback_data="confirm_broadcast")
    builder.button(text="✏️ Редактировать", callback_data="edit_broadcast")
    builder.button(text="⬅️ Назад", callback_data="admin_broadcast")
    builder.adjust(2, 1)
    return builder.as_markup()

def get_back_main_menu():
    """Клавиатура для возврата к черному списку"""
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()

def get_vacancy_confirmation_keyboard():
    """
    Клавиатура: "Отправить" / "Отмена"
    """
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data="confirm_vacancy")
    builder.button(text="❌ Отмена", callback_data="cancel_vacancy")
    builder.adjust(2)
    return builder.as_markup()

def get_feedback_moderation_keyboard(user_id: int, username: str = "user"):
    """
    Клавиатура для модерации отзыва (отправляется админу)
    """
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ Выложить в канал",
        callback_data=f"publish_feedback_{user_id}"
    )
    builder.button(
        text="🗑 Удалить",
        callback_data=f"delete_feedback_{user_id}"
    )
    builder.adjust(2)
    return builder.as_markup()


# --- Периоды ---
def get_stats_period_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📆 День", callback_data="stats_day")
    builder.button(text="📆 Неделя", callback_data="stats_week")
    builder.button(text="📆 Месяц", callback_data="stats_month")
    builder.button(text="📆 Год", callback_data="stats_year")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2, 2, 1)
    return builder.as_markup()


# --- Аудитория для рассылки ---
def get_broadcast_audience_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="👥 Все пользователи", callback_data="audience_all")
    builder.button(text="🧪 Пробный период", callback_data="audience_trial")
    builder.button(text="💳 Оплатившие", callback_data="audience_paid")
    builder.button(text="🔚 Завершившие", callback_data="audience_expired")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2, 2, 1)
    return builder.as_markup()


# --- Вакансии: действия ---
def get_vacancy_actions_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 Поиск", callback_data="vac_search")
    builder.button(text="➕ Добавить", callback_data="vac_add")
    builder.button(text="🗑 Удалить", callback_data="vac_delete")
    builder.button(text="🚫 Черный список", callback_data="vac_blacklist")
    builder.button(text="🤖 Юзербот", callback_data="vac_userbot")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2, 2, 1)
    return builder.as_markup()


# --- Контент: выбор раздела ---
def get_content_section_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📌 Дожим", callback_data="content_push")
    builder.button(text="📚 Полезное", callback_data="content_helpful")
    builder.button(text="💪 Мотивация", callback_data="content_motivation")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2)
    return builder.as_markup()


# --- Мотивация: время ---
def get_motivation_time_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🌅 Утро", callback_data="motivation_morning")
    builder.button(text="☀️ День", callback_data="motivation_day")
    builder.button(text="🌙 Вечер", callback_data="motivation_evening")
    builder.button(text="🎉 Выходные", callback_data="motivation_weekend")
    builder.button(text="⬅️ Назад", callback_data="admin_texts_files")
    builder.adjust(2, 2)
    return builder.as_markup()


def get_back_to_admin_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    return builder.as_markup()


def back_to_admin_stats_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="admin_stats")
    return builder.as_markup()


def get_broadcast_retry_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Редактировать", callback_data="edit_broadcast")
    builder.button(text="❌ Отменить", callback_data="back_to_admin")
    builder.adjust(2)
    return builder.as_markup()


# --- Подписка: действия ---
def get_subscription_actions_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Продлить", callback_data="sub_extend")
    builder.button(text="⏹ Завершить", callback_data="sub_end")
    builder.button(text="🔗 Изменить ссылку на оплату", callback_data="sub_change_link")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(2, 1, 1)
    return builder.as_markup()


# --- Период для ссылки ---
def get_payment_link_period_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="1 неделя", callback_data="link_week")
    builder.button(text="1 месяц", callback_data="link_month")
    builder.button(text="3 месяца", callback_data="link_3month")
    builder.button(text="⬅️ Назад", callback_data="admin_subscriptions")
    builder.adjust(2)
    return builder.as_markup()


# --- Подтверждение ---
def get_confirm_end_subscription_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да, завершить", callback_data="confirm_end_sub")
    builder.button(text="❌ Нет, отмена", callback_data="sub_end")
    builder.adjust(1)
    return builder.as_markup()

def back_to_admin_subscription_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="admin_subscriptions")
    return builder.as_markup()

def back_admin_subscription_id_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="sub_extend")
    return builder.as_markup()

def back_to_admin_link_period_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="sub_change_link")
    return builder.as_markup()

def get_feedback_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Оставить отзыв", callback_data="leave_feedback")
    builder.adjust(1)
    return builder.as_markup()

def end_subscription_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Продлить подписку ❤️", callback_data="renew_subsc")
    return builder.as_markup()


def get_payment_keyboard(url: str, period: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💳 Оплатить", url=url)
    builder.button(text="⬅️ Назад", callback_data=f"back_to_{period}_payment")
    builder.adjust(1)
    return builder.as_markup()


# --- Поиск вакансии ---
def get_vacancy_search_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_vacancies_menu")
    builder.adjust(1)
    return builder.as_markup()


# --- Черный список ---
def get_blacklist_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Забанить", callback_data="blacklist_ban")
    builder.button(text="◀️", callback_data="blacklist_prev")
    builder.button(text="1/1", callback_data="blacklist_page")
    builder.button(text="▶️", callback_data="blacklist_next")
    builder.button(text="⬅️ Назад", callback_data="back_vacancies_menu")
    builder.adjust(1, 3, 1)
    return builder.as_markup()


def get_blacklisted_user_keyboard(user_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="🔓 Разбанить", callback_data=f"unban_{user_id}")
    builder.button(text="⬅️ Назад", callback_data="vac_blacklist")
    builder.adjust(1)
    return builder.as_markup()


def get_confirm_unban_keyboard(user_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Разбанить", callback_data=f"confirm_unban_{user_id}")
    builder.button(text="❌ Отмена", callback_data="vac_blacklist")
    builder.adjust(1)
    return builder.as_markup()


def get_vacancy_view_keyboard(vacancy_id: int):
    """Клавиатура для просмотра вакансии"""
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="vac_search")
    builder.adjust(1)
    return builder.as_markup()

def get_vacancy_add_keyboard():
    """Клавиатура для добавления вакансии"""
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_vacancies_menu")
    builder.adjust(1)
    return builder.as_markup()

def get_vacancy_delete_keyboard():
    """Клавиатура для удаления вакансии"""
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_vacancies_menu")
    builder.adjust(1)
    return builder.as_markup()

def get_blacklist_page_keyboard(offset: int, total: int, page_size: int = 10) -> InlineKeyboardBuilder:
    """
    Возвращает InlineKeyboardBuilder с пагинацией и кнопкой 'Забанить'.
    Пользователи: 2 в ряду, навигация: ◀️ 1/5 ▶️
    """
    builder = InlineKeyboardBuilder()

    # Кнопка "Забанить"
    builder.button(text="➕ Забанить", callback_data="blacklist_ban")

    # Пагинация
    pages = (total + page_size - 1) // page_size
    current_page = (offset // page_size) + 1

    if offset > 0:
        builder.button(text="◀️", callback_data=f"blacklist_prev_{offset}")
    else:
        builder.button(text="◀️", callback_data="blacklist_page")  # неактивная

    builder.button(text=f"{current_page}/{pages}", callback_data="blacklist_page")

    if offset + page_size < total:
        builder.button(text="▶️", callback_data=f"blacklist_next_{offset}")
    else:
        builder.button(text="▶️", callback_data="blacklist_page")  # неактивная

    # Кнопка "Назад"
    builder.button(text="⬅️ Назад", callback_data="back_to_vacancies")

    # Расположение: 1, потом 3, потом 1
    builder.adjust(1, 3, 1)
    return builder

def get_back_to_vacancies_keyboard():
    """Клавиатура для возврата к управлению вакансиями"""
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="admin_vacancies")
    builder.adjust(1)
    return builder.as_markup()

def get_back_to_blacklist_keyboard():
    """Клавиатура для возврата к черному списку"""
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="vac_blacklist")
    builder.adjust(1)
    return builder.as_markup()


def get_rejection_reason_keyboard(message_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text="📝 Написать причину",
        callback_data=f"comment_reject_{message_id}"
    )
    builder.button(
        text="❌ Просто отклонить",
        callback_data=f"silent_reject_{message_id}"
    )
    builder.button(
        text="⬅️ Назад",
        callback_data=f"back_to_vacancy_{message_id}"
    )
    builder.adjust(1)
    return builder.as_markup()

def get_vacancy_response_keyboard(
    vac_id: int,
    first_name: str = None,
    last_name: str = None,
    username: str = None
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    # Явно обрабатываем None
    first_name = first_name or ""
    last_name = last_name or ""

    # Формируем имя
    if first_name and last_name:
        contact_name = f"{first_name} {last_name}"
    elif first_name:
        contact_name = first_name
    elif username:
        contact_name = username
    else:
        contact_name = "Контакт"

    # Кнопка контакта
    if username:
        builder.button(
            text=f"👤 {contact_name}",
            url=f"https://t.me/{username}"
        )
    elif first_name:
        builder.button(
            text=f"👤 {contact_name}",
            callback_data="contact_no_username"
        )

    builder.button(text="❤️ Нравится", callback_data=f"like_{vac_id}")
    builder.button(text="👎 Не хочу видеть", callback_data=f"dislike_{vac_id}")
    builder.adjust(1, 2)

    return builder.as_markup()

def get_back_userbot_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="vac_userbot")
    builder.adjust(1)
    return builder.as_markup()


def get_help_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="❓ Какие вакансии ищет Джоби?", callback_data="help_vacancies")
    builder.button(text="📞 Как связаться с работодателями?", callback_data="help_contacts")
    builder.button(text="🧪 Как работает пробный период?", callback_data="help_trial")
    builder.button(text="🔁 Как продлить подписку?", callback_data="help_renew")
    builder.button(text="📬 Связаться с поддержкой", callback_data="help_support")
    builder.button(text="⬅️ Назад", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()


def get_back_to_help_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="help")
    builder.adjust(1)
    return builder.as_markup()


def back_to_help_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_to_help")
    builder.adjust(1)
    return builder.as_markup()


def get_send_cancel_keyboard(media_id: str, is_album: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data=f"send_to_support_{media_id}")
    builder.button(text="❌ Отмена", callback_data=f"cancel_support_{media_id}")
    builder.adjust(2)
    return builder.as_markup()

def get_support_reply_keyboard(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💬 Ответить", callback_data=f"reply_to_user_{user_id}")
    builder.adjust(1)
    return builder.as_markup()


def get_cancel_reply_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data="cancel_reply")
    builder.adjust(1)
    return builder.as_markup()


# app/keyboards/InlineKb.py
def get_userbot_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить", callback_data="userbot_add")
    builder.button(text="🔗 Присоединиться к чатам", callback_data="userbot_join_chats")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin")
    builder.adjust(1)
    return builder.as_markup()

def get_back_userbot_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="vac_userbot")
    builder.adjust(1)
    return builder.as_markup()

def get_cancel_userbot_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data="cancel_userbot")
    builder.adjust(1)
    return builder.as_markup()