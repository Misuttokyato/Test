from aiogram.fsm.state import StatesGroup, State


class VacancyForm(StatesGroup):
    waiting_for_content = State()  # Ожидаем текст и/или медиа
    confirming = State()           # Подтверждение отправки


class FeedbackForm(StatesGroup):
    text = State()
    confirm = State()


class SupportForm(StatesGroup):
    message = State()
    confirm = State()


class PaymentForm(StatesGroup):
    select_period = State()
    confirm = State()


class AdminStats(StatesGroup):
    choosing_period = State()  # день, неделя, месяц, год


class AdminBroadcast(StatesGroup):
    choosing_audience = State()       # Выбор аудитории
    waiting_for_message = State()     # Ожидание текста и медиа
    confirming_broadcast = State()    # Подтверждение рассылки


# app/states/admin.py
class AdminSubscription(StatesGroup):
    choosing_action = State()             # Продлить / Завершить / Ссылка
    entering_user_id = State()            # Ввод ID пользователя для продления подписки
    entering_user_id_sub_end = State()    # Ввод ID пользователя для завершения подписки
    entering_days = State()               # Ввод количества дней
    confirming_end = State()              # Подтверждение завершения
    changing_payment_link_period = State() # Выбор периода для ссылки
    entering_payment_link = State()        # Ввод новой ссылки


class AdminVacancy(StatesGroup):
    choosing_action = State()
    entering_vacancy_id = State()
    waiting_for_vacancy_content = State()
    blacklisting_user = State()
    entering_rejection_comment = State()  # Ввод комментария при отклонении


class AdminVacancyApprove(StatesGroup):
    select_vacancy = State()
    confirm = State()


class AdminUserbot(StatesGroup):
    entering_name = State()
    entering_phone = State()
    entering_code = State()


class AdminContent(StatesGroup):
    choosing_section = State()
    choosing_post = State()
    waiting_for_new_post = State()
    swapping_posts = State()


# --- FSM для поиска вакансии ---
class VacancySearch(StatesGroup):
    waiting_for_id = State()

# --- FSM для добавления вакансии ---
class VacancyAdd(StatesGroup):
    waiting_for_content = State()

# --- FSM для удаления вакансии ---
class VacancyDelete(StatesGroup):
    waiting_for_id = State()

# --- FSM для черного списка ---
class BlacklistAdd(StatesGroup):
    waiting_for_user = State()
    waiting_for_user_ban = State()
    confirm_unban = State()

# --- FSM для юзербота ---
class UserBotAdd(StatesGroup):
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_code = State()
    waiting_for_password = State()

# --- FSM для помощи ---
class HelpSupport(StatesGroup):
    waiting_for_message = State()         # Пользователь пишет в поддержку
    waiting_for_admin_reply = State()     # Админ пишет ответ