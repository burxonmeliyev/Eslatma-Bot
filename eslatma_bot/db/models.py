from dataclasses import dataclass
from datetime import datetime


@dataclass
class Reminder:
    id: int | None
    chat_id: int
    text: str
    run_at: datetime
    done: bool = False
