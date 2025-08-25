import asyncio
from app.database.data import engine
from app.database.models import Base
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

async def recreate_tables():
    async with engine.begin() as conn:
        # Удаляем внешние ключи и таблицы
        await conn.run_sync(Base.metadata.drop_all)
        # Создаём заново
        await conn.run_sync(Base.metadata.create_all)

asyncio.run(recreate_tables())