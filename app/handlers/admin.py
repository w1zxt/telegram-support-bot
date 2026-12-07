from aiogram import Router
from aiogram.exceptions import SkipHandler
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings
from app.database import Database
from app.utils import escape

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(Command("queue"))
async def queue(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    rows = await db.list_active_tickets()
    if not rows:
        await message.answer("Активных обращений нет.")
        return
    status_names = {"open": "новое", "in_progress": "в работе"}
    lines = [
        f"#{row['id']} · {escape(row['subject'])} · {status_names[row['status']]} "
        f"· {escape(row['full_name'])}"
        for row in rows
    ]
    await message.answer("<b>Очередь обращений:</b>\n" + "\n".join(lines))


@router.message(Command("ticket"))
async def ticket_details(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /ticket ID")
        return
    ticket_id = int(parts[1])
    ticket = await db.get_ticket(ticket_id)
    if ticket is None:
        await message.answer("Обращение не найдено.")
        return
    history = await db.get_messages(ticket_id)
    status_names = {"open": "новое", "in_progress": "в работе", "closed": "закрыто"}
    lines = [
        f"<b>Обращение #{ticket_id}</b>",
        f"Клиент: {escape(ticket['full_name'])} · ID <code>{ticket['user_id']}</code>",
        f"Тема: {escape(ticket['subject'])}",
        f"Статус: {status_names[ticket['status']]}",
        "",
        "<b>История:</b>",
    ]
    for item in history[-15:]:
        role = "Клиент" if item["sender_role"] == "client" else "Оператор"
        lines.append(f"{role}: {escape(item['body'][:700])}")
    lines.extend([
        "",
        f"/reply {ticket_id} текст",
        f"/claim {ticket_id}",
        f"/close {ticket_id}",
        f"/reopen {ticket_id}",
    ])
    await message.answer("\n".join(lines))


@router.message(Command("reply"))
async def admin_reply(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        raise SkipHandler
    parts = message.text.split(maxsplit=2)
    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer("Формат: /reply ID текст")
        return
    ticket_id, body = int(parts[1]), parts[2].strip()
    ticket = await db.get_ticket(ticket_id)
    if ticket is None:
        await message.answer("Обращение не найдено.")
        return
    if not await db.add_message(ticket_id, message.from_user.id, "admin", body):
        await message.answer("Обращение закрыто. Сначала используйте /reopen ID.")
        return
    await message.answer(f"Ответ по обращению #{ticket_id} отправлен.")
    try:
        await message.bot.send_message(
            ticket["user_id"],
            f"Ответ службы поддержки по обращению <b>#{ticket_id}</b>:\n{escape(body)}",
        )
    except Exception:
        await message.answer("Не удалось доставить ответ клиенту в Telegram.")


@router.message(Command("claim"))
async def claim(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /claim ID")
        return
    ticket_id = int(parts[1])
    ticket = await db.get_ticket(ticket_id)
    if ticket is None or ticket["status"] == "closed":
        await message.answer("Активное обращение не найдено.")
        return
    await db.set_status(ticket_id, "in_progress", message.from_user.id)
    await message.answer(f"Обращение #{ticket_id} назначено вам.")


@router.message(Command("close"))
async def close_ticket(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        raise SkipHandler
    parts = message.text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /close ID")
        return
    if await db.set_status(int(parts[1]), "closed"):
        await message.answer("Обращение закрыто.")
    else:
        await message.answer("Обращение не найдено.")


@router.message(Command("reopen"))
async def reopen_ticket(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /reopen ID")
        return
    if await db.set_status(int(parts[1]), "open"):
        await message.answer("Обращение повторно открыто.")
    else:
        await message.answer("Обращение не найдено.")


@router.message(Command("stats"))
async def stats(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    row = await db.get_stats()
    await message.answer(
        f"Всего: {row['total'] or 0}\n"
        f"Новых: {row['open_count'] or 0}\n"
        f"В работе: {row['active_count'] or 0}\n"
        f"Закрытых: {row['closed_count'] or 0}"
    )
