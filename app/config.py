import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def parse_admin_ids(raw: str) -> set[int]:
    result: set[int] = set()
    for value in raw.split(","):
        value = value.strip()
        if not value:
            continue
        try:
            result.add(int(value))
        except ValueError as exc:
            raise ValueError(f"Invalid Telegram ID: {value}") from exc
    return result


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_ids: set[int]
    database_path: str
    business_name: str


def load_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "123456:replace_me":
        raise RuntimeError("Set a valid BOT_TOKEN in .env.")

    path = os.getenv("DATABASE_PATH", "data/support.sqlite3")
    Path(path).parent.mkdir(parents=True, exist_ok=True)

    return Settings(
        bot_token=token,
        admin_ids=parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        database_path=path,
        business_name=os.getenv("BUSINESS_NAME", "Служба поддержки"),
    )


settings = load_settings()
