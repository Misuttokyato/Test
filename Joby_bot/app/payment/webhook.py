# # app/payment/webhook.py
# from fastapi import APIRouter, Request, HTTPException
# from fastapi.responses import PlainTextResponse
# import decimal
# import os
# from sqlalchemy.ext.asyncio import AsyncSession

# from app.database.data import async_session_maker
# from app.database.models import User
# from app.database.crud import create_subscription, get_user
# from app.payment.utils import check_signature_result

# router = APIRouter()

# MERCHANT_LOGIN = os.getenv("MERCHANT_LOGIN")
# PASSWORD1 = os.getenv("PASSWORD1")
# PASSWORD2 = os.getenv("PASSWORD2")
# IS_TEST_MODE = os.getenv("IS_TEST_MODE", "1").lower() in ("1", "true", "on", "yes")


# @router.post("/robokassa/result")
# async def robokassa_result(request: Request):
#     """Обработчик ResultURL — подтверждение оплаты"""
#     form = await request.form()
#     out_sum = form.get("OutSum")
#     inv_id = form.get("InvId")
#     signature = form.get("SignatureValue")
#     shp_period = form.get("shp_period")
#     shp_user_id = form.get("shp_user_id")

#     if not all([out_sum, inv_id, signature, shp_period, shp_user_id]):
#         raise HTTPException(status_code=400, detail="Missing parameters")

#     try:
#         inv_id = int(inv_id)
#         shp_user_id = int(shp_user_id)
#         out_sum = decimal.Decimal(out_sum)
#     except Exception:
#         raise HTTPException(status_code=400, detail="Invalid data format")

#     # Проверяем подпись
#     if not check_signature_result(inv_id, out_sum, signature, PASSWORD2):
#         raise HTTPException(status_code=400, detail="Invalid signature")

#     # Активируем подписку
#     async with async_session_maker() as db:
#         user = await get_user(db, shp_user_id)
#         if not user:
#             raise HTTPException(status_code=404, detail="User not found")

#         period_map = {"week": 7, "month": 30, "3month": 90}
#         days = period_map.get(shp_period, 7)

#         await create_subscription(db, shp_user_id, is_trial=False, days=days)
#         await db.commit()

#     return PlainTextResponse(f"OK{inv_id}", status_code=200)


# @router.get("/robokassa/success")
# async def robokassa_success():
#     """Страница успеха (SuccessURL)"""
#     return PlainTextResponse("✅ Оплата прошла успешно! Подписка активирована.", status_code=200)


# @router.get("/robokassa/fail")
# async def robokassa_fail():
#     """Страница ошибки"""
#     return PlainTextResponse("❌ Оплата не удалась. Попробуйте снова.", status_code=200)
















# # app/payment/webhook.py
# from fastapi import APIRouter, Request
# from fastapi.responses import PlainTextResponse
# import decimal
# import os
# from sqlalchemy.ext.asyncio import AsyncSession
# from app.bot_instance import bot

# from app.database.data import async_session_maker
# from app.database.crud import create_subscription, get_user
# from app.payment.handlers import send_payment_success_message

# router = APIRouter()

# MERCHANT_LOGIN = os.getenv("MERCHANT_LOGIN")
# PASSWORD2 = os.getenv("PASSWORD2")
# IS_TEST_MODE = os.getenv("IS_TEST_MODE", "1").lower() in ("1", "true", "on", "yes")

# @router.post("/robokassa/result")
# async def robokassa_result(request: Request):
#     """Обработчик ResultURL — подтверждение оплаты"""
#     form = await request.form()
#     out_sum = form.get("OutSum")
#     inv_id = form.get("InvId")
#     signature = form.get("SignatureValue")
#     shp_period = form.get("shp_period")
#     shp_user_id = form.get("shp_user_id")

#     if not all([out_sum, inv_id, signature, shp_period, shp_user_id]):
#         return PlainTextResponse("ERROR", status_code=400)

#     try:
#         inv_id = int(inv_id)
#         shp_user_id = int(shp_user_id)
#         out_sum = decimal.Decimal(out_sum)
#     except Exception:
#         return PlainTextResponse("ERROR", status_code=400)

#     # Проверка подписи
#     sign_str = f"{out_sum}:{inv_id}:{PASSWORD2}:shp_period={shp_period}:shp_user_id={shp_user_id}"
#     signature_check = __import__("hashlib").md5(sign_str.encode()).hexdigest()

#     if signature.lower() != signature_check.lower():
#         return PlainTextResponse("ERROR", status_code=400)

#     # Активируем подписку
#     async with async_session_maker() as db:
#         user = await get_user(db, shp_user_id)
#         if not user:
#             return PlainTextResponse("ERROR", status_code=404)

#         period_map = {"week": 7, "month": 30, "3month": 90}
#         days = period_map.get(shp_period, 7)

#         await create_subscription(db, shp_user_id, is_trial=False, days=days)
#         await db.commit()

#     await send_payment_success_message(bot, shp_user_id, days)

#     return PlainTextResponse(f"OK{inv_id}", status_code=200)


# @router.get("/robokassa/success")
# async def robokassa_success():
#     return PlainTextResponse("✅ Оплата прошла успешно!", status_code=200)


# @router.get("/robokassa/fail")
# async def robokassa_fail():
#     return PlainTextResponse("❌ Оплата не удалась.", status_code=200)




































# app/payment/webhook.py
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import PlainTextResponse
import decimal
import hashlib
import os
from urllib.parse import urlencode

router = APIRouter()

MERCHANT_LOGIN = os.getenv("MERCHANT_LOGIN")
PASSWORD2 = os.getenv("PASSWORD2")

def calculate_signature(*args) -> str:
    return hashlib.md5(':'.join(str(arg) for arg in args).encode()).hexdigest()

# @router.post("/robokassa/result")
# async def robokassa_result(request: Request):
#     form = await request.form()
    
#     required_params = ["OutSum", "InvId", "SignatureValue", "shp_period", "shp_user_id"]
#     if not all(param in form for param in required_params):
#         return PlainTextResponse("ERROR: Missing parameters", status_code=400)

#     try:
#         out_sum = decimal.Decimal(form["OutSum"])
#         inv_id = int(form["InvId"])
#         signature = form["SignatureValue"]
#         shp_period = form["shp_period"]
#         shp_user_id = int(form["shp_user_id"])
#     except (ValueError, TypeError):
#         return PlainTextResponse("ERROR: Invalid data format", status_code=400)

#     # Проверка подписи
#     sign_str = f"{out_sum}:{inv_id}:{PASSWORD2}:shp_period={shp_period}:shp_user_id={shp_user_id}"
#     calculated_signature = hashlib.md5(sign_str.encode()).hexdigest()

#     if signature.lower() != calculated_signature.lower():
#         return PlainTextResponse("ERROR: Invalid signature", status_code=400)

#     # Здесь обрабатываем успешный платеж
#     # Активируем подписку пользователя shp_user_id на период shp_period
    
#     return PlainTextResponse(f"OK{inv_id}", status_code=200)

@router.get("/robokassa/success")
async def robokassa_success():
    return PlainTextResponse("✅ Оплата прошла успешно! Подписка активирована.")

@router.get("/robokassa/fail")
async def robokassa_fail():
    return PlainTextResponse("❌ Оплата не удалась. Попробуйте снова.")





from typing import Dict
from app.database.crud import (
    get_user,  
    create_subscription, 
    )
from app.database.data import async_session_maker

@router.post("/robokassa/result")
async def robokassa_result(request: Request):
    """Обработчик ResultURL — подтверждение оплаты. Должен возвращать OK<InvId>."""
    # Получаем данные из формы
    form_data: Dict = await request.form()
    out_sum = form_data.get("OutSum")
    inv_id = form_data.get("InvId")
    signature = form_data.get("SignatureValue")
    shp_period = form_data.get("shp_period")
    shp_user_id = form_data.get("shp_user_id")

    # Проверяем наличие всех обязательных параметров
    if not all([out_sum, inv_id, signature, shp_period, shp_user_id]):
        raise HTTPException(status_code=400, detail="Missing parameters")

    try:
        inv_id = int(inv_id)
        shp_user_id = int(shp_user_id)
        out_sum = decimal.Decimal(out_sum)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid data format")

    # ВАЖНО: Проверяем подпись с помощью PASSWORD2
    # Порядок параметров для проверки: OutSum:InvId:Password2:shp_period=...:shp_user_id=...
    signature_check_str = (
        f"{out_sum}:{inv_id}:{os.getenv('PASSWORD2')}:"
        f"shp_period={shp_period}:shp_user_id={shp_user_id}"
    )
    signature_check = hashlib.md5(signature_check_str.encode()).hexdigest()

    if signature.lower() != signature_check.lower():
        # Логируем попытку взлома
        print(f"Invalid signature received. Expected: {signature_check}, Got: {signature}")
        raise HTTPException(status_code=400, detail="Invalid signature")

    # Подпись верна. Активируем подписку пользователя.
    async with async_session_maker() as db:
        user = await get_user(db, shp_user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        period_map = {"week": 7, "month": 30, "3month": 90}
        days = period_map.get(shp_period, 7)

        await create_subscription(db, shp_user_id, is_trial=False, days=days)
        await db.commit()

    # ОБЯЗАТЕЛЬНО возвращаем OK и номер счёта
    return PlainTextResponse(f"OK{inv_id}")