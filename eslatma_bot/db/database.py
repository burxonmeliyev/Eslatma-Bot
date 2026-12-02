import sqlite3
from pathlib import Path
from typing import Optional

import aiosqlite


class Database:
    def __init__(self, db_path: str = "reminders.db") -> None:
        self.db_path = Path(__file__).resolve().parent.parent / db_path
        self.connection: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self.connection = await aiosqlite.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row

    async def init_db(self) -> None:
        if self.connection is None:
            await self.connect()

        await self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                run_at TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                repeat_type TEXT,
                repeat_day INTEGER,
                repeat_time TEXT
            )
            """
        )
        cursor = await self.connection.execute("PRAGMA table_info(reminders)")
        columns = {row["name"] for row in await cursor.fetchall()}
        for column, definition in (
            ("repeat_type", "TEXT"),
            ("repeat_day", "INTEGER"),
            ("repeat_time", "TEXT"),
        ):
            if column not in columns:
                await self.connection.execute(
                    f"ALTER TABLE reminders ADD COLUMN {column} {definition}"
                )
        await self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                joined_at TEXT NOT NULL,
                last_active TEXT NOT NULL,
                is_blocked INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        await self.connection.commit()

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None


db = Database()
