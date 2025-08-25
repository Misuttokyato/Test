from sqlalchemy import Column, Integer, BigInteger, String, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy import func
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime


Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(BigInteger, unique=True, nullable=False)
    username = Column(String)
    first_name = Column(String)
    last_name = Column(String)
    is_admin = Column(Boolean, default=False)
    is_banned = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    has_used_trial = Column(Boolean, default=False)
    paid_post_logs = relationship("PaidPostLog", back_populates="user", cascade="all, delete-orphan")
    
    subscriptions = relationship("Subscription", back_populates="user")
    vacancies = relationship("Vacancy", back_populates="user")
    feedbacks = relationship("Feedback", back_populates="user")
    post_logs = relationship("PaidPostLog", back_populates="user", cascade="all, delete-orphan")

class Subscription(Base):
    __tablename__ = 'subscriptions'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'))
    start_date = Column(DateTime, default=datetime.now)
    end_date = Column(DateTime)
    is_trial = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    
    user = relationship("User", back_populates="subscriptions")

class Vacancy(Base):
    __tablename__ = 'vacancies'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'), nullable=False)
    text = Column(String, nullable=False)
    media = Column(String)  # file_id
    media_type = Column(String)  # "photo", "video", "document", "animation"
    is_approved = Column(Boolean, default=False)
    is_duplicate = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    sent_message_ids = Column(JSON, nullable=True)
    sent_to_users = Column(JSON, nullable=True)  
    
    user = relationship("User", back_populates="vacancies")

class Feedback(Base):
    __tablename__ = 'feedbacks'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'))
    text = Column(String)
    is_approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    
    user = relationship("User", back_populates="feedbacks")

class AdminMessage(Base):
    __tablename__ = 'admin_messages'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'))
    text = Column(String)
    is_answered = Column(Boolean, default=False)
    created_at = Column(DateTime)
    
    user = relationship("User")

class PaidPostLog(Base):
    """
    Лог отправленных платных постов
    """
    __tablename__ = "paid_post_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    post_index = Column(Integer, nullable=False)  # Номер поста из PAID_POSTS
    sent_at = Column(DateTime, default=datetime.now)

    user = relationship("User", back_populates="post_logs")


class BlacklistedUser(Base):
    __tablename__ = "blacklisted_users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(BigInteger, unique=True, nullable=False)
    username = Column(String)
    first_name = Column(String)
    reason = Column(String)
    created_at = Column(DateTime, default=datetime.now)


class UserBot(Base):
    __tablename__ = "userbot_accounts"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    session_name: Mapped[str] = mapped_column(String(100), unique=True)
    session_string: Mapped[str] = mapped_column(String(500))
    phone: Mapped[str] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


class SubscriptionReminder(Base):
    __tablename__ = 'subscription_reminders'

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    first_notification_sent = Column(Boolean, default=False)
    second_notification_sent = Column(Boolean, default=False)
    reminder_date = Column(DateTime, default=func.now())
    last_subscription_end = Column(DateTime, nullable=False)


class PaymentLink(Base):
    __tablename__ = 'payment_links'
    
    id = Column(Integer, primary_key=True)
    period = Column(String, nullable=False)  # 'week', 'month', '3month'
    price = Column(Integer, nullable=False)  # Цена в рублях
    description = Column(String, nullable=False)  # Описание тарифа
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class Chat(Base):
    __tablename__ = "chats"

    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(Integer, unique=True)  # Может быть отрицательным (группа)
    title = Column(String(255))
    username = Column(String(100), nullable=True)
    type = Column(String(20))  # group, supergroup, channel
    added_at = Column(DateTime, default=datetime.now)
    is_active = Column(Boolean, default=True)
    last_checked = Column(DateTime, nullable=True)