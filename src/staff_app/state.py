"""Состояние диалога: текущий диалог, лента, статусы терминала, тревога. Без веб-фреймворков."""
from dataclasses import dataclass, field

from . import config, events, storage
from .events import Event
from .mqtt_client import Message


@dataclass
class TerminalStatus:
    """None значит «данных ещё не было»."""

    online: bool | None = None
    present: bool | None = None
    distance_cm: float | None = None
    dark: bool | None = None


@dataclass
class DialogState:
    dialog_id: str = ""
    active: bool = False  # идёт ли диалог (посетитель у терминала)
    feed: list[Event] = field(default_factory=list)
    status: TerminalStatus = field(default_factory=TerminalStatus)
    alarm_time: str = ""  # непустая строка = показывать красную плашку
    notice_time: str = ""  # непустая строка = показывать оранжевую плашку

    def start_dialog(self) -> None:
        """Начинает новый диалог: лента очищается, старый остаётся в журнале."""
        self.dialog_id = events.new_dialog_id()
        self.active = True
        self.feed = []

    def ensure_dialog(self) -> None:
        if not self.active:
            self.start_dialog()

    def end_dialog(self) -> None:
        """Закрывает диалог. Лента остаётся на экране, пока не начнётся следующий."""
        self.active = False

    def add_event(self, event: Event) -> None:
        """Кладёт событие в ленту и в журнал."""
        self.feed.append(event)
        storage.append(event)


def _hhmm(ts: str) -> str:
    return ts[11:16]


def _on_gesture(state: DialogState, payload: dict) -> None:
    state.ensure_dialog()
    event = events.from_gesture(payload, state.dialog_id)
    state.add_event(event)
    if event.kind == "help":
        state.alarm_time = _hhmm(event.ts)


def _visitor_came(state: DialogState) -> None:
    state.start_dialog()
    event = events.make_system("посетитель подошёл", state.dialog_id)
    state.add_event(event)
    state.notice_time = _hhmm(event.ts)


def _visitor_left(state: DialogState) -> None:
    state.add_event(events.make_system("посетитель ушёл", state.dialog_id))
    state.end_dialog()
    state.notice_time = ""


def _on_presence(state: DialogState, payload: dict) -> None:
    present = bool(payload.get("present"))
    state.status.present = present
    state.status.distance_cm = payload.get("distance_cm")
    if present and not state.active:
        _visitor_came(state)  # новый посетитель: новый диалог без подтверждения
    elif not present and state.active:
        _visitor_left(state)


def _on_light(state: DialogState, payload: dict) -> None:
    state.status.dark = bool(payload.get("dark"))


def _on_status(state: DialogState, payload: object) -> None:
    state.status.online = payload == "online"


# Какой топик какой функцией обрабатывается
HANDLERS = {
    config.TOPIC_GESTURE: _on_gesture,
    config.TOPIC_PRESENCE: _on_presence,
    config.TOPIC_LIGHT: _on_light,
    config.TOPIC_STATUS: _on_status,
}


def apply(state: DialogState, message: Message) -> None:
    """Обновляет состояние по одному входящему сообщению."""
    handler = HANDLERS.get(message.topic)
    if handler:
        handler(state, message.payload)
