import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent / ".env")

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
TZ: str = "Asia/Tashkent"
BOT_NAME: str = "Eslatma Bot"
BOT_VERSION: str = "1.0.0"
DEVELOPER_NAME: str = "Meliyev Burxon"
ADMIN_IDS: list[int] = [
    int(admin_id.strip())
    for admin_id in os.getenv("ADMIN_IDS", "").split(",")
    if admin_id.strip()
]

