from sqlalchemy import select, func, update
from datetime import datetime, timedelta
from app.database.models import User, Subscription, Vacancy, Feedback, PaidPostLog, BlacklistedUser, UserBot, PaymentLink, Chat

async def get_user(db, telegram_id: int) -> User:
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalars().first()


async def create_user(db, user_id: int, username: str = None, first_name: str = None, last_name: str = None):
    user = User(
        telegram_id=user_id,
        username=username,
        first_name=first_name,
        last_name=last_name,
        is_admin=False,
        is_banned=False,
        created_at=datetime.now(),
        has_used_trial=False
    )
    db.add(user)
    await db.commit()
    return user
async def get_active_subscription(db, telegram_id: int):
    now = datetime.now()
    result = await db.execute(
        select(Subscription).where(
            Subscription.user_id == telegram_id,
            Subscription.is_active == True,
            Subscription.end_date > now
        )
    )
    return result.scalars().first()


async def create_subscription(db, telegram_id: int, is_trial: bool = False, days: int = 30):
    end_date = datetime.now() + timedelta(days=days if not is_trial else 7)
    sub = Subscription(
        user_id=telegram_id,
        start_date=datetime.now(),
        end_date=end_date,
        is_trial=is_trial,
        is_active=True
    )
    db.add(sub)
    await db.commit()
    return sub


async def create_vacancy(db, user_id: int, text: str, media: str = None, media_type: str = None):
    vac = Vacancy(
        user_id=user_id,
        text=text,
        media=media,
        media_type=media_type,
        is_approved=False,
        created_at=datetime.now()
    )
    db.add(vac)
    await db.commit()
    return vac

async def get_recent_vacancies(db, limit: int = 3):
    result = await db.execute(
        select(Vacancy)
        .where(Vacancy.is_approved == True)
        .order_by(Vacancy.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()

async def create_feedback(db, telegram_id: int, text: str):
    fb = Feedback(
        user_id=telegram_id,
        text=text,
        created_at=datetime.now()
    )
    db.add(fb)
    await db.commit()
    return fb

async def get_feedback_by_user(db, telegram_id: int):
    result = await db.execute(select(Feedback).where(Feedback.user_id == telegram_id))
    return result.scalars().first()


async def get_vacancies_count_last_24h(db):
    ago = datetime.now() - timedelta(days=1)
    result = await db.execute(
        select(func.count(Vacancy.id)).where(Vacancy.created_at >= ago)
    )
    return result.scalar()


async def get_current_subscription_status(db, telegram_id: int):
    result = await db.execute(
        select(Subscription).where(Subscription.user_id == telegram_id)
    )
    sub = result.scalars().first()
    if not sub:
        return None  # Никогда не имел подписки

    now = datetime.now()
    if sub.is_active and sub.end_date > now:
        return "active"
    elif sub.is_active and sub.end_date <= now:
        return "expired"
    else:
        return "cancelled"


async def get_last_post_index(db, telegram_id: int) -> int:
    """
    Возвращает индекс последнего отправленного полезного поста.
    Если не было — возвращает -1.
    """
    result = await db.execute(
        select(PaidPostLog.post_index)
        .join(User)
        .where(User.telegram_id == telegram_id)
        .order_by(PaidPostLog.sent_at.desc())
        .limit(1)
    )
    row = result.scalar()
    return row if row is not None else -1


async def is_duplicate_vacancy(db, text: str, user_id: int = None) -> bool:
    """
    Проверяет дубликат только по тексту (первые 50 символов + длина), без медиа
    """
    if not text or not user_id:
        return False

    # Нормализуем текст
    clean_text = text.strip()
    if not clean_text:
        return False

    short_text = clean_text[:50]
    text_length = len(clean_text)

    query = select(Vacancy).where(
        Vacancy.user_id == user_id,
        Vacancy.is_approved == True,
        func.substr(Vacancy.text, 1, 50) == short_text,
        func.abs(func.length(Vacancy.text) - text_length) < 50
    )

    # Добавляем проверку по времени (например, только за последние 30 дней)
    time_threshold = datetime.now() - timedelta(days=30)
    query = query.where(Vacancy.created_at >= time_threshold)

    result = await db.execute(query)
    return result.scalars().first() is not None


async def add_to_blacklist(db, user_id: int, username: str, first_name: str):
    db.add(BlacklistedUser(
        telegram_id=user_id,
        username=username,
        first_name=first_name,
        reason="Admin ban"
    ))
    await db.commit()


async def remove_from_blacklist(db, user_id: int):
    result = await db.execute(
        select(BlacklistedUser).where(BlacklistedUser.telegram_id == user_id)
    )
    user = result.scalars().first()
    if user:
        await db.delete(user)
        await db.commit()


async def get_blacklist(db, offset: int = 0, limit: int = 10):
    result = await db.execute(
        select(BlacklistedUser)
        .order_by(BlacklistedUser.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return result.scalars().all()


async def get_blacklist_count(db):
    return await db.execute(select(func.count(BlacklistedUser.id)))


async def get_active_subscribers(db):
    """
    Возвращает список ВСЕХ пользователей с активной подпиской
    """
    result = await db.execute(
        select(User)
        .join(Subscription)
        .where(
            Subscription.is_active == True,
            Subscription.end_date > datetime.now()
        )
    )
    return result.scalars().all()


async def get_last_paid_post_sent(db, user_id: int) -> tuple[int, datetime] | None:
    """
    Возвращает (post_index, sent_at) последнего отправленного платного поста
    """
    result = await db.execute(
        select(PaidPostLog.post_index, PaidPostLog.sent_at)
        .join(User)
        .where(User.telegram_id == user_id)
        .order_by(PaidPostLog.sent_at.desc())
        .limit(1)
    )
    row = result.first()
    return row if row else None


async def save_post_sent(db, telegram_id: int, post_index: int):
    """
    Сохраняет факт отправки платного поста
    """
    user = await get_user(db, telegram_id)
    if not user:
        return
    log = PaidPostLog(user_id=user.id, post_index=post_index)
    db.add(log)
    await db.commit()


async def get_active_paid_subscribers(db):
    """
    Возвращает пользователей с активной **платной** подпиской (не пробной)
    """
    result = await db.execute(
        select(User)
        .join(Subscription)
        .where(
            Subscription.is_active == True,
            Subscription.end_date > datetime.now(),
            Subscription.is_trial == False  # только платные
        )
    )
    return result.scalars().all()


async def create_userbot(db, name: str, phone: str, session_data: str = None):
    userbot = UserBot(
        name=name,
        phone=phone,
        session_data=session_data,
        is_active=session_data is not None
    )
    db.add(userbot)
    await db.commit()
    await db.refresh(userbot)
    return userbot


async def get_payment_link_by_period(db, period: str) -> PaymentLink:
    result = await db.execute(
        select(PaymentLink).where(
            PaymentLink.period == period,
            PaymentLink.is_active == True
        ).order_by(PaymentLink.updated_at.desc())
    )
    return result.scalars().first()


async def create_or_update_payment_link(db, period: str, price: int, description: str) -> PaymentLink:
    # Деактивируем старые ссылки для этого периода
    await db.execute(
        update(PaymentLink)
        .where(PaymentLink.period == period)
        .values(is_active=False)
    )
    
    # Создаем новую активную ссылку
    link = PaymentLink(
        period=period, 
        price=price,
        description=description
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return link

async def get_all_active_payment_links(db):
    result = await db.execute(
        select(PaymentLink).where(PaymentLink.is_active == True)
    )
    return result.scalars().all()


async def get_all_chats(db, offset: int = 0, limit: int = 10):
    result = await db.execute(
        select(Chat)
        .order_by(Chat.added_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return result.scalars().all()

async def get_chat_count(db):
    result = await db.execute(select(func.count(Chat.id)))
    return result.scalar()

async def add_chat(db, chat_id: int, title: str, username: str = None, type: str = "group"):
    chat = Chat(
        chat_id=chat_id,
        title=title,
        username=username,
        type=type,
        is_active=True
    )
    db.add(chat)
    await db.commit()
    return chat

async def deactivate_chat(db, chat_id: int):
    await db.execute(
        update(Chat)
        .where(Chat.chat_id == chat_id)
        .values(is_active=False)
    )
    await db.commit()

async def activate_chat(db, chat_id: int):
    await db.execute(
        update(Chat)
        .where(Chat.chat_id == chat_id)
        .values(is_active=True)
    )
    await db.commit()