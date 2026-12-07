import html

from aiogram.enums import ContentType
from aiogram.types import Message


def escape(value: str | None) -> str:
    return html.escape(value or "")


def message_content(message: Message) -> str:
    if message.text:
        return message.text
    if message.caption:
        return message.caption
    labels = {
        ContentType.PHOTO: "[Фото]",
        ContentType.DOCUMENT: "[Документ]",
        ContentType.VIDEO: "[Видео]",
        ContentType.AUDIO: "[Аудио]",
        ContentType.VOICE: "[Голосовое сообщение]",
        ContentType.VIDEO_NOTE: "[Видеосообщение]",
        ContentType.STICKER: "[Стикер]",
    }
    return labels.get(message.content_type, "[Вложение]")
