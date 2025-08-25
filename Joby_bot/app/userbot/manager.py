# app/userbot/manager.py
import asyncio
import logging
from typing import List, Optional
from pyrogram import Client
from pyrogram.enums import ParseMode as PyroParseMode
from pyrogram.errors import SessionPasswordNeeded, PhoneCodeInvalid, PhoneCodeExpired

from sqlalchemy import select
from app.database.data import async_session_maker
from app.database.models import UserBot

logger = logging.getLogger(__name__)

class UserbotManager:
    def __init__(self, api_id: int, api_hash: str, workdir: str):
        self.api_id = api_id
        self.api_hash = api_hash
        self.workdir = workdir
        self.clients: List[Client] = []
        self.index = 0

    async def load_accounts(self):
        """Загрузка активных юзерботов из базы данных через SQLAlchemy"""
        async with async_session_maker() as session:
            try:
                # Получаем все активные юзерботы
                result = await session.execute(
                    select(UserBot).where(UserBot.is_active == True)
                )
                accounts = result.scalars().all()

                for acc in accounts:
                    session_name = acc.session_name
                    session_string = acc.session_string

                    if not session_string:
                        logger.warning(f"Пропуск юзербота {session_name}: отсутствует session_string")
                        continue

                    try:
                        client = Client(
                            session_name,
                            api_id=self.api_id,
                            api_hash=self.api_hash,
                            workdir=self.workdir,
                            parse_mode=PyroParseMode.HTML,
                            session_string=session_string,
                        )
                        await client.start()
                        self.clients.append(client)
                        logger.info(f"✅ Юзербот {session_name} успешно загружен и запущен")
                    except Exception as e:
                        logger.error(f"❌ Ошибка запуска юзербота {session_name}: {e}")
            except Exception as e:
                logger.error(f"❌ Ошибка при загрузке аккаунтов из БД: {e}")

    def get_next_userbot(self) -> Client:
        """Получение следующего юзербота по кругу (round-robin)"""
        if not self.clients:
            raise RuntimeError("❌ Нет доступных активных юзерботов. Проверьте базу данных и session_string.")
        
        client = self.clients[self.index % len(self.clients)]
        self.index += 1
        return client

    async def start_login(self, session_name: str, phone: str) -> dict:
        """
        Начало процесса входа: отправка кода
        Возвращает словарь с данными для продолжения
        """
        client = Client(
            session_name,
            api_id=self.api_id,
            api_hash=self.api_hash,
            workdir=self.workdir,
            parse_mode=PyroParseMode.HTML,
        )

        await client.connect()
        try:
            sent = await client.send_code(phone)
            return {
                "client": client,
                "phone": phone,
                "phone_code_hash": sent.phone_code_hash,
                "session_name": session_name,
            }
        except Exception as e:
            await client.disconnect()
            logger.error(f"❌ Ошибка отправки кода на {phone}: {e}")
            raise e

    async def sign_in_code(self, login_info: dict, code: str):
        """
        Вход по SMS-коду
        Возвращает клиент или строку 'password_required'
        """
        client: Client = login_info["client"]
        try:
            await client.sign_in(
                login_info["phone"],
                login_info["phone_code_hash"],
                code
            )
            return client
        except SessionPasswordNeeded:
            return "password_required"
        except (PhoneCodeInvalid, PhoneCodeExpired) as e:
            await client.disconnect()
            logger.error(f"❌ Неверный или просроченный код: {e}")
            raise
        except Exception as e:
            await client.disconnect()
            logger.error(f"❌ Ошибка входа по коду: {e}")
            raise

    async def complete_login(self, login_info: dict, password: str) -> str:
        """
        Завершение входа при наличии 2FA
        Возвращает session_string
        """
        client: Client = login_info["client"]
        try:
            await client.check_password(password)
            return await client.export_session_string()
        except Exception as e:
            logger.error(f"❌ Ошибка 2FA: {e}")
            raise
        finally:
            await client.disconnect()

    async def save_userbot_to_db(self, session_name: str, phone: str, session_string: str):
        """
        Сохраняет новую сессию юзербота в базу данных
        """
        async with async_session_maker() as session:
            try:
                # Проверяем, существует ли уже
                result = await session.execute(
                    select(UserBot).where(UserBot.session_name == session_name)
                )
                existing = result.scalars().first()

                if existing:
                    # Обновляем
                    existing.session_string = session_string
                    existing.phone = phone
                    existing.is_active = True
                else:
                    # Создаём новый
                    new_bot = UserBot(
                        session_name=session_name,
                        phone=phone,
                        session_string=session_string,
                        is_active=True
                    )
                    session.add(new_bot)

                await session.commit()
                logger.info(f"✅ Юзербот '{session_name}' сохранён в базу данных")
            except Exception as e:
                await session.rollback()
                logger.error(f"❌ Ошибка сохранения юзербота в БД: {e}")
                raise