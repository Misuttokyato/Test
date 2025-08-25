# # app/payment/utils.py
# import decimal
# import hashlib
# from urllib.parse import urlencode
# import os

# # В app/payment/utils.py
# IS_TEST_MODE = os.getenv("IS_TEST_MODE", "1").lower() in ("1", "true", "on", "yes")

# def calculate_signature(*args) -> str:
#     """Создаёт MD5 подпись из аргументов."""
#     return hashlib.md5(':'.join(str(arg) for arg in args).encode()).hexdigest()


# def check_signature_result(
#     order_number: int,
#     received_sum: decimal.Decimal,
#     received_signature: str,
#     password: str
# ) -> bool:
#     """Проверяет подпись для ResultURL."""
#     signature = calculate_signature(received_sum, order_number, password)
#     return signature.lower() == received_signature.lower()


# def generate_payment_link(
#     merchant_login: str,
#     merchant_password_1: str,
#     cost: decimal.Decimal,
#     number: int,
#     description: str,
#     period: str,
#     user_id: int,
#     is_test: int = 0,
#     robokassa_payment_url: str = "https://auth.robokassa.ru/Merchant/Index.aspx"
# ) -> str:
#     """Генерирует ссылку на оплату."""
#     signature = calculate_signature(
#         merchant_login,
#         f"{cost:.2f}",
#         number,
#         merchant_password_1,
#         f"shp_period={period}",
#         f"shp_user_id={user_id}"
#     )

#     data = {
#         'MerchantLogin': merchant_login,
#         'OutSum': f"{cost:.2f}",
#         'InvId': number,
#         'Description': description,
#         'SignatureValue': signature,
#         'IsTest': is_test,
#         'shp_period': period,
#         'shp_user_id': user_id,
#         'Encoding': 'utf-8'
#     }
#     return f"{robokassa_payment_url}?{urlencode(data)}"


def get_day_word(days: int) -> str:
    """
    Склоняет слово "день" по числительному.
    """
    if 11 <= days % 100 <= 14:
        return "дней"
    days = days % 10
    if days == 1:
        return "день"
    if 2 <= days <= 4:
        return "дня"
    return "дней"






# app/payment/utils.py
import decimal
import hashlib
from urllib.parse import urlencode
import os

def calculate_signature(*args) -> str:
    """Создаёт MD5 подпись из аргументов. Аргументы должны быть в правильном порядке."""
    return hashlib.md5(':'.join(str(arg) for arg in args).encode()).hexdigest()

def generate_payment_link(
    merchant_login: str,
    merchant_password_1: str, # Используется Пароль #1 из тех. настроек
    cost: decimal.Decimal,
    number: int,
    description: str,
    period: str, # Ваш кастомный параметр
    user_id: int, # Ваш кастомный параметр
    is_test: int = 1
) -> str:
    """
    Генерирует ссылку на оплату.
    ВАЖНО: Для подписи кастомные параметры (shp_) добавляются в конец в алфавитном порядке.
    """
    
    # Формируем базовые параметры
    base_params = {
        'MerchantLogin': merchant_login,
        'OutSum': f"{cost:.2f}",
        'InvId': number,
        'Description': description,
        'IsTest': is_test,
        # Кастомные пользовательские параметры (добавляются отдельно)
        'shp_period': period,
        'shp_user_id': user_id
    }
    
    # Правильный порядок аргументов для подписи:
    # MerchantLogin:OutSum:InvId:Password1:shp_period=value:shp_user_id=value
    # Кастомные параметры ДОЛЖНЫ быть отсортированы по алфавиту и в формате key=value
    signature_args = [
        merchant_login,
        f"{cost:.2f}",
        number,
        merchant_password_1
    ]
    
    # Добавляем кастомные параметры в алфавитном порядке!
    custom_params = {f'shp_period': period, 'shp_user_id': user_id}
    # Сортируем по ключу
    sorted_custom_params = sorted(custom_params.items())
    # Добавляем в формате key=value
    for key, value in sorted_custom_params:
        signature_args.append(f"{key}={value}")
    
    # Рассчитываем подпись
    signature = calculate_signature(*signature_args)
    
    # Добавляем подпись в параметры ссылки
    base_params['SignatureValue'] = signature
    
    # Кодируем все параметры в URL
    robokassa_payment_url = "https://auth.robokassa.ru/Merchant/Index.aspx"
    return f'{robokassa_payment_url}?{urlencode(base_params)}'