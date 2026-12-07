import asyncio
import logging

from app.config import settings
from app.database import Database
from app.handlers import admin, client, common
from app.loader import bot, dp


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    db = Database(settings.database_path)
    await db.connect()
    dp["db"] = db

    dp.include_router(common.router)
    dp.include_router(client.router)
    dp.include_router(admin.router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
