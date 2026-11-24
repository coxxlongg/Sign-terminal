"""Ties together MQTT, dialog state and the log. All website logic lives here; the API only calls it."""
from . import events, state as dialog
from .mqtt_client import MqttClient


class NoConnection(Exception):
    """No connection to the broker: the reply cannot be sent."""


class Backend:
    def __init__(self) -> None:
        self.client = MqttClient()
        self.state = dialog.DialogState()

    def start(self) -> None:
        self.client.start()

    def poll(self) -> None:
        """Takes pending MQTT messages and applies them to the state."""
        for message in self.client.drain():
            dialog.apply(self.state, message)

    def reply(self, text: str, source: str) -> None:
        """Sends the staff reply to the terminal and records it in the dialog."""
        self.state.ensure_dialog()
        event = events.make_reply(text, source, self.state.dialog_id)
        if not self.client.publish_reply(text, source, event.ts):
            raise NoConnection
        self.state.add_event(event)

    def ack_alarm(self) -> None:
        self.state.alarm_time = ""

    def ack_notice(self) -> None:
        self.state.notice_time = ""

    def snapshot(self) -> dict:
        """Everything the frontend needs for the dialog, as one dict."""
        s = self.state
        return {
            "broker": self.client.connected,
            "dialogId": s.dialog_id,
            "active": s.active,
            "feed": [events.to_view(e, i) for i, e in enumerate(s.feed)],
            "status": {
                "online": s.status.online,
                "present": s.status.present,
                "distanceCm": s.status.distance_cm,
                "dark": s.status.dark,
            },
            "alarmTime": s.alarm_time,
            "noticeTime": s.notice_time,
        }
