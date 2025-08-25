# app/userbot/services.py
import asyncio
import logging
import gspread
from pyrogram import Client
from pyrogram.errors import FloodWait, ChannelPrivate, PeerIdInvalid, UsernameInvalid

from app.config import GOOGLE_SHEETS_CREDENTIALS, GOOGLE_SHEETS_URL

logger = logging.getLogger(__name__)


async def search_and_join_chats(userbot: Client):
    """Присоединение к чатам из Google Sheets"""
    try:
        # Авторизация в Google Sheets
        gc = gspread.service_account(filename=GOOGLE_SHEETS_CREDENTIALS)
        sh = gc.open_by_url(GOOGLE_SHEETS_URL)
        worksheet = sh.sheet1  # Первый лист
        rows = worksheet.get_all_values()

        # Пропускаем заголовок
        for row in rows[1:]:
            if len(row) < 2:
                continue
            title = row[0].strip()
            link = row[1].strip()

            if not link:
                continue

            try:
                # Извлекаем username или invite link
                if "t.me/joinchat/" in link:
                    # Приватная ссылка
                    invite_hash = link.split("/")[-1]
                    await userbot.join_chat(invite_hash)
                elif "t.me/" in link:
                    username = link.split("/")[-1]
                    await userbot.join_chat(username)
                else:
                    logger.warning(f"Некорректная ссылка: {link}")
                    continue

                logger.info(f"✅ Присоединились к чату: {title} ({link})")
            except FloodWait as e:
                logger.warning(f"FloodWait: ждём {e.value} секунд")
                await asyncio.sleep(e.value)
            except (ChannelPrivate, PeerIdInvalid, UsernameInvalid):
                logger.warning(f"❌ Не удалось присоединиться к {link}")
            except Exception as e:
                logger.error(f"Ошибка при присоединении к {link}: {e}")

            await asyncio.sleep(3)  # Задержка между чатами

    except Exception as e:
        logger.error(f"❌ Ошибка при работе с Google Sheets: {e}")