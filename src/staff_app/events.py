"""Событие диалога (жест, ответ, тревога, системная отметка) и функции, которые его создают."""
from dataclasses import dataclass
from datetime import datetime

from . import config


@dataclass
class Event:
    """Одна строка журнала. Порядок полей = порядок колонок в CSV."""

    ts: str
    terminal_id: str
    dialog_id: str
    direction: str  # "visitor" / "staff" / "system"
    kind: str  # "gesture" / "reply" / "help" / "system"
    text: str
    confidence: float | None = None  # только для жестов
    source: str = ""  # для ответов: text / quick / voice


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def new_dialog_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def is_help(payload: dict) -> bool:
    """Тревога: флаг is_help или слово «помощь»."""
    word = str(payload.get("word", "")).lower()
    return bool(payload.get("is_help")) or word == config.HELP_WORD


def from_gesture(payload: dict, dialog_id: str) -> Event:
    return Event(
        ts=payload.get("ts") or now_iso(),
        terminal_id=config.TERMINAL_ID,
        dialog_id=dialog_id,
        direction="visitor",
        kind="help" if is_help(payload) else "gesture",
        text=str(payload.get("word", "")),
        confidence=payload.get("confidence"),
    )


def make_reply(text: str, source: str, dialog_id: str) -> Event:
    return Event(now_iso(), config.TERMINAL_ID, dialog_id, "staff", "reply", text, source=source)


def make_system(text: str, dialog_id: str) -> Event:
    return Event(now_iso(), config.TERMINAL_ID, dialog_id, "system", "system", text)


def to_view(event: Event, index: int) -> dict:
    """Вид события для фронта: время только ЧЧ:ММ, уверенность без пустых значений."""
    confidence = event.confidence if event.confidence not in (None, "") else None
    return {
        "id": index,
        "ts": event.ts[11:16],
        "direction": event.direction,
        "kind": event.kind,
        "text": event.text,
        "confidence": float(confidence) if confidence is not None else None,
        "source": event.source or None,
    }
