from datetime import datetime, timezone
from pathlib import Path

import aiosqlite


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = await aiosqlite.connect(self.path)
        self.connection.row_factory = aiosqlite.Row
        await self.connection.execute("PRAGMA foreign_keys = ON")
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT NOT NULL,
                subject TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                assigned_to INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER NOT NULL REFERENCES tickets(id),
                sender_id INTEGER NOT NULL,
                sender_role TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        await self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_user ON tickets(user_id, status)"
        )
        await self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status, updated_at)"
        )
        await self.connection.commit()

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None

    def _db(self) -> aiosqlite.Connection:
        if self.connection is None:
            raise RuntimeError("Database is not connected.")
        return self.connection

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    async def create_ticket(
        self, user_id: int, username: str | None, full_name: str, subject: str
    ) -> int:
        db = self._db()
        now = self._now()
        cursor = await db.execute(
            """INSERT INTO tickets(
                user_id, username, full_name, subject, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, username, full_name, subject, now, now),
        )
        ticket_id = cursor.lastrowid
        await db.execute(
            """INSERT INTO messages(ticket_id, sender_id, sender_role, body, created_at)
               VALUES (?, ?, 'client', ?, ?)""",
            (ticket_id, user_id, subject, now),
        )
        await db.commit()
        return ticket_id

    async def get_ticket(self, ticket_id: int):
        cursor = await self._db().execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
        )
        return await cursor.fetchone()

    async def add_message(
        self, ticket_id: int, sender_id: int, sender_role: str, body: str
    ) -> bool:
        db = self._db()
        ticket = await self.get_ticket(ticket_id)
        if ticket is None or ticket["status"] == "closed":
            return False
        now = self._now()
        await db.execute(
            """INSERT INTO messages(ticket_id, sender_id, sender_role, body, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (ticket_id, sender_id, sender_role, body, now),
        )
        await db.execute(
            "UPDATE tickets SET updated_at = ? WHERE id = ?", (now, ticket_id)
        )
        await db.commit()
        return True

    async def get_messages(self, ticket_id: int):
        cursor = await self._db().execute(
            """SELECT sender_id, sender_role, body, created_at
               FROM messages WHERE ticket_id = ? ORDER BY id""",
            (ticket_id,),
        )
        return await cursor.fetchall()

    async def list_user_tickets(self, user_id: int):
        cursor = await self._db().execute(
            """SELECT id, subject, status, created_at, updated_at
               FROM tickets WHERE user_id = ? ORDER BY updated_at DESC LIMIT 20""",
            (user_id,),
        )
        return await cursor.fetchall()

    async def list_active_tickets(self, limit: int = 20):
        cursor = await self._db().execute(
            """SELECT id, user_id, username, full_name, subject, status,
                      assigned_to, created_at, updated_at
               FROM tickets WHERE status != 'closed'
               ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, updated_at
               DESC LIMIT ?""",
            (limit,),
        )
        return await cursor.fetchall()

    async def set_status(
        self, ticket_id: int, status: str, assigned_to: int | None = None
    ) -> bool:
        cursor = await self._db().execute(
            """UPDATE tickets SET status = ?, assigned_to = COALESCE(?, assigned_to),
                      updated_at = ? WHERE id = ?""",
            (status, assigned_to, self._now(), ticket_id),
        )
        await self._db().commit()
        return cursor.rowcount > 0

    async def get_stats(self):
        cursor = await self._db().execute(
            """SELECT COUNT(*) AS total,
                SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open_count,
                SUM(CASE WHEN status = 'in_progress' THEN 1 ELSE 0 END) AS active_count,
                SUM(CASE WHEN status = 'closed' THEN 1 ELSE 0 END) AS closed_count
                FROM tickets"""
        )
        return await cursor.fetchone()
