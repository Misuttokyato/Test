from aiogram import BaseMiddleware
from typing import Callable, Dict, Any
from app.database.data import async_session_maker

class DatabaseMiddleware(BaseMiddleware):
    def __init__(self, session_maker):
        self.session_maker = session_maker

    async def __call__(
        self,
        handler: Callable,
        event: object,
        data: Dict[str, Any]
    ) -> Any:
        async with self.session_maker() as session:
            data['db'] = session
            return await handler(event, data)
        