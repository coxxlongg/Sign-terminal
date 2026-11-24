"""A dialog event (sign, reply, alarm, system note) and the functions that create it."""
from dataclasses import dataclass
from datetime import datetime

from . import config


@dataclass
class Event:
    """One log row. Field order = CSV column order."""

    ts: str
    terminal_id: str
    dialog_id: str
    direction: str  # "visitor" / "staff" / "system"
    kind: str  # "gesture" / "reply" / "help" / "system"
    text: str
    confidence: float | None = None  # signs only
    source: str = ""  # replies only: text / quick / voice


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def new_dialog_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def is_help(payload: dict) -> bool:
    """Alarm: the is_help flag or the word «помощь» (help)."""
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
    """Event as the frontend sees it: time as HH:MM only, no empty confidence."""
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
