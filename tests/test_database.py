import pytest

from app.database import Database


@pytest.mark.asyncio
async def test_ticket_lifecycle_and_message_history(tmp_path):
    db = Database(str(tmp_path / "test.sqlite3"))
    await db.connect()
    try:
        ticket_id = await db.create_ticket(101, "client", "Test Client", "Payment issue")
        ticket = await db.get_ticket(ticket_id)
        assert ticket["status"] == "open"
        assert ticket["user_id"] == 101

        assert await db.add_message(ticket_id, 101, "client", "Additional details")
        assert await db.add_message(ticket_id, 202, "admin", "We are checking")
        history = await db.get_messages(ticket_id)
        assert [item["body"] for item in history] == [
            "Payment issue", "Additional details", "We are checking"
        ]

        assert await db.set_status(ticket_id, "closed")
        assert not await db.add_message(ticket_id, 101, "client", "This should fail")
        assert await db.set_status(ticket_id, "open")
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_ticket_lists_are_scoped_to_user(tmp_path):
    db = Database(str(tmp_path / "test.sqlite3"))
    await db.connect()
    try:
        await db.create_ticket(101, None, "Client A", "First")
        await db.create_ticket(202, None, "Client B", "Second")
        rows = await db.list_user_tickets(101)
        assert len(rows) == 1
        assert rows[0]["subject"] == "First"
    finally:
        await db.close()
