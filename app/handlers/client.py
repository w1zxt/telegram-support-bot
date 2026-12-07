from aiogram import Router
from aiogram.exceptions import SkipHandler
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings
from app.database import Database
from app.utils import escape

router = Router()


@router.message(Command("new"))
async def new_ticket(message: Message, db: Database) -> None:
    subject = message.text.partition(" ")[2].strip()
    if not subject:
        await message.answer("Напишите тему обращения после команды.\nПример: /new Не проходит оплата")
        return
    ticket_id = await db.create_ticket(
        message.from_user.id,
        message.from_user.username,
        message.from_user.full_name,
        subject[:500],
    )
    await message.answer(
        f"Обращение <b>#{ticket_id}</b> создано. Операторы скоро ответят.\n"
        f"Дополнительные сообщения: /reply {ticket_id} текст"
    )
    for admin_id in settings.admin_ids:
        try:
            await message.bot.send_message(
                admin_id,
                f"Новое обращение <b>#{ticket_id}</b>\n"
                f"Клиент: {escape(message.from_user.full_name)} "
                f"(ID <code>{message.from_user.id}</code>)\n"
                f"Тема: {escape(subject[:500])}\n"
                f"Ответ: /reply {ticket_id} текст",
            )
        except Exception:
            pass


@router.message(Command("mytickets"))
async def my_tickets(message: Message, db: Database) -> None:
    rows = await db.list_user_tickets(message.from_user.id)
    if not rows:
        await message.answer("У вас пока нет обращений.")
        return
    status_names = {"open": "новое", "in_progress": "в работе", "closed": "закрыто"}
    lines = [
        f"#{row['id']} · {escape(row['subject'])} · {status_names[row['status']]}"
        for row in rows
    ]
    await message.answer("\n".join(lines))


@router.message(Command("reply"))
async def client_reply(message: Message, db: Database) -> None:
    if message.from_user.id in settings.admin_ids:
        raise SkipHandler
    parts = message.text.split(maxsplit=2)
    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer("Формат: /reply ID текст")
        return
    ticket_id, body = int(parts[1]), parts[2].strip()
    ticket = await db.get_ticket(ticket_id)
    if ticket is None or ticket["user_id"] != message.from_user.id:
        await message.answer("Обращение не найдено.")
        return
    if not await db.add_message(ticket_id, message.from_user.id, "client", body):
        await message.answer("Обращение закрыто. Создайте новое через /new.")
        return
    await message.answer("Сообщение отправлено оператору.")
    for admin_id in settings.admin_ids:
        try:
            await message.bot.send_message(
                admin_id,
                f"Новое сообщение в обращении <b>#{ticket_id}</b> "
                f"от {escape(message.from_user.full_name)}:\n{escape(body)}",
            )
        except Exception:
            pass


@router.message(Command("close"))
async def client_close(message: Message, db: Database) -> None:
    if message.from_user.id in settings.admin_ids:
        raise SkipHandler
    parts = message.text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /close ID")
        return
    ticket_id = int(parts[1])
    ticket = await db.get_ticket(ticket_id)
    if ticket is None or ticket["user_id"] != message.from_user.id:
        await message.answer("Обращение не найдено.")
        return
    if not await db.set_status(ticket_id, "closed"):
        await message.answer("Не удалось закрыть обращение.")
        return
    await message.answer(f"Обращение #{ticket_id} закрыто.")
    for admin_id in settings.admin_ids:
        try:
            await message.bot.send_message(admin_id, f"Клиент закрыл обращение #{ticket_id}.")
        except Exception:
            pass
