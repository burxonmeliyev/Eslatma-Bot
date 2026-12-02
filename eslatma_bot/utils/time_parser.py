import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from config import TZ


@dataclass(frozen=True)
class RepeatRule:
    repeat_type: str
    repeat_day: int | None
    repeat_time: str


def parse_calendar_date(text: str, now: datetime) -> date | None:
    source = text.strip()
    try:
        return date.fromisoformat(source)
    except ValueError:
        pass

    if not re.fullmatch(r"\d{1,2}\.\d{1,2}", source):
        return None
    try:
        return datetime.strptime(
            f"{source}.{now.year}",
            "%d.%m.%Y",
        ).date()
    except ValueError:
        return None


def parse_clock_time(text: str) -> str | None:
    if not re.fullmatch(r"\d{1,2}:\d{2}", text.strip()):
        return None
    try:
        parsed = datetime.strptime(text.strip(), "%H:%M").time()
    except ValueError:
        return None
    return parsed.strftime("%H:%M")


def parse_month_day(text: str) -> int | None:
    source = text.strip()
    if not re.fullmatch(r"\d{1,2}", source):
        return None
    day = int(source)
    if not 1 <= day <= 31:
        return None
    return day


def build_local_datetime(date_text: str, time_text: str) -> datetime | None:
    parsed_time = parse_clock_time(time_text)
    if parsed_time is None:
        return None
    try:
        parsed_date = date.fromisoformat(date_text)
    except ValueError:
        return None
    hour, minute = map(int, parsed_time.split(":"))
    return datetime.combine(
        parsed_date,
        time(hour, minute),
        tzinfo=ZoneInfo(TZ),
    )


_WEEKDAYS = {
    "dushanba": 0,
    "seshanba": 1,
    "chorshanba": 2,
    "payshanba": 3,
    "juma": 4,
    "shanba": 5,
    "yakshanba": 6,
}


def parse_recurring(text: str) -> tuple[RepeatRule, str] | None:
    source = text.strip()
    patterns = (
        (r"^har\s+kuni(?:\s+(\d{1,2}:\d{2}))?\s+(.+)$", "daily"),
        (
            r"^har\s+(?:hafta\s+)?(dushanba|seshanba|chorshanba|payshanba|juma|shanba|yakshanba)"
            r"(?:\s+(\d{1,2}:\d{2}))?\s+(.+)$",
            "weekly",
        ),
        (r"^har\s+oy\s+(\d{1,2})(?:\s+(\d{1,2}:\d{2}))?\s+(.+)$", "monthly"),
    )

    for pattern, repeat_type in patterns:
        match = re.match(pattern, source, re.IGNORECASE)
        if match is None:
            continue

        if repeat_type == "daily":
            time_text, reminder_text = match.groups()
            repeat_day = None
        elif repeat_type == "weekly":
            weekday, time_text, reminder_text = match.groups()
            repeat_day = _WEEKDAYS[weekday.lower()]
        else:
            day_text, time_text, reminder_text = match.groups()
            repeat_day = int(day_text)
            if not 1 <= repeat_day <= 31:
                return None

        if time_text is None:
            time_text = "09:00"
        try:
            hour, minute = map(int, time_text.split(":"))
        except ValueError:
            return None
        if hour > 23 or minute > 59:
            return None

        reminder_text = reminder_text.strip()
        if not reminder_text:
            return None
        return RepeatRule(
            repeat_type=repeat_type,
            repeat_day=repeat_day,
            repeat_time=f"{hour:02d}:{minute:02d}",
        ), reminder_text

    return None


async def parse_datetime(text: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}", text):
        raise ValueError("Noto'g'ri sana/vaqt formati")

    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(TZ))


async def parse_natural(text: str, now: datetime) -> tuple[datetime, str] | None:
    source = text.strip()
    if not source:
        return None

    timezone = ZoneInfo(TZ)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone)
    else:
        now = now.astimezone(timezone)

    def parse_time(time_text: str | None) -> tuple[int, int]:
        if time_text is None:
            return 9, 0
        hour, minute = map(int, time_text.split(":"))
        if hour > 23 or minute > 59:
            raise ValueError("Noto'g'ri soat")
        return hour, minute

    def make_result(run_at: datetime, reminder_text: str) -> tuple[datetime, str] | None:
        reminder_text = reminder_text.strip()
        if not reminder_text or run_at <= now:
            return None
        return run_at, reminder_text

    match = re.match(
        r"^(bugun|ertaga|indinga|indiga)\b(?:\s+(\d{1,2}:\d{2}))?(?:\s+(.+))?$",
        source,
        re.IGNORECASE,
    )
    if match:
        relative_day, time_text, reminder_text = match.groups()
        try:
            hour, minute = parse_time(time_text)
        except ValueError:
            return None

        day_offset = {"bugun": 0, "ertaga": 1, "indinga": 2, "indiga": 2}
        run_at = (now + timedelta(days=day_offset[relative_day.lower()])).replace(
            hour=hour,
            minute=minute,
            second=0,
            microsecond=0,
        )
        return make_result(run_at, reminder_text or "")

    match = re.match(
        r"^(\d+)\s+(soat|soatdan|minut|minutdan|kun|kundan)\s+keyin(?:\s+(.+))?$",
        source,
        re.IGNORECASE,
    )
    if match:
        amount_text, unit, reminder_text = match.groups()
        amount = int(amount_text)
        unit = unit.lower()

        if unit in ("soat", "soatdan"):
            run_at = now + timedelta(hours=amount)
        elif unit in ("minut", "minutdan"):
            run_at = now + timedelta(minutes=amount)
        else:
            run_at = now + timedelta(days=amount)
        return make_result(run_at, reminder_text or "")

    weekdays = {
        "dushanba": 0,
        "seshanba": 1,
        "chorshanba": 2,
        "payshanba": 3,
        "juma": 4,
        "shanba": 5,
        "yakshanba": 6,
    }
    match = re.match(
        r"^(dushanba|seshanba|chorshanba|payshanba|juma|shanba|yakshanba)"
        r"(?:\s+(?:soat\s*)?(\d{1,2}:\d{2}))?(?:\s+(.+))?$",
        source,
        re.IGNORECASE,
    )
    if match:
        weekday_text, time_text, reminder_text = match.groups()
        try:
            hour, minute = parse_time(time_text)
        except ValueError:
            return None

        days_ahead = (weekdays[weekday_text.lower()] - now.weekday()) % 7
        run_at = (now + timedelta(days=days_ahead)).replace(
            hour=hour,
            minute=minute,
            second=0,
            microsecond=0,
        )
        if run_at <= now:
            run_at += timedelta(days=7)
        return make_result(run_at, reminder_text or "")

    match = re.match(
        r"^(\d{1,2}\.\d{1,2}(?:\.\d{4})?)"
        r"(?:\s+(?:soat\s*)?(\d{1,2}:\d{2}))?"
        r"(?:\s+(.+))?$",
        source,
    )
    if match:
        date_text, time_text, reminder_text = match.groups()
        try:
            hour, minute = parse_time(time_text)
            if date_text.count(".") == 1:
                run_at = datetime.strptime(
                    f"{date_text}.{now.year}",
                    "%d.%m.%Y",
                ).replace(
                    hour=hour,
                    minute=minute,
                    second=0,
                    microsecond=0,
                    tzinfo=timezone,
                )
            else:
                run_at = datetime.strptime(date_text, "%d.%m.%Y").replace(
                    hour=hour,
                    minute=minute,
                    second=0,
                    microsecond=0,
                    tzinfo=timezone,
                )
        except ValueError:
            return None
        return make_result(run_at, reminder_text or "")

    match = re.match(
        r"^(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})(?:\s+(.+))?$",
        source,
    )
    if match:
        date_text, time_text, reminder_text = match.groups()
        try:
            run_at = await parse_datetime(f"{date_text} {time_text}")
        except ValueError:
            return None
        return make_result(run_at, reminder_text or "")

    return None
