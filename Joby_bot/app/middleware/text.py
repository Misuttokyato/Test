def truncate_text(text: str, max_length: int = 4090) -> str:
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "…"

def message_to_dict(message):
    """Преобразует объект Message в словарь с file_id медиа"""
    if message.photo:
        return {"type": "photo", "file_id": message.photo[-1].file_id}
    elif message.video:
        return {"type": "video", "file_id": message.video.file_id}
    elif message.document:
        return {"type": "document", "file_id": message.document.file_id}
    elif message.animation:
        return {"type": "animation", "file_id": message.animation.file_id}
    return None