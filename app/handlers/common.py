from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.config import settings

router = Router()


@router.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(
        f"Здравствуйте! Это служба поддержки <b>{settings.business_name}</b>.\n\n"
        "Чтобы создать обращение, отправьте /new.\n"
        "Ваши обращения: /mytickets\n"
        "Помощь: /help"
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "Команды клиента:\n"
        "/new — создать обращение\n"
        "/mytickets — список обращений\n"
        "/reply ID текст — написать в обращение\n"
        "/close ID — закрыть обращение"
    )
