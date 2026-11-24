"""MQTT client on a background thread: queues incoming messages and publishes replies."""
import json
import queue
from dataclasses import dataclass

import paho.mqtt.client as mqtt

from . import config


@dataclass
class Message:
    """An incoming message: topic and parsed JSON."""

    topic: str
    payload: object


def parse_payload(raw: bytes) -> object:
    """JSON -> object. If it is not JSON, return the plain string."""
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


class MqttClient:
    """Connects to the broker and reconnects by itself if the connection drops."""

    def __init__(self) -> None:
        self.inbox: "queue.Queue[Message]" = queue.Queue()
        self.connected = False
        self._client = self._build_client()

    def _build_client(self) -> mqtt.Client:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        if config.MQTT_USER:
            client.username_pw_set(config.MQTT_USER, config.MQTT_PASSWORD)
        if config.MQTT_TLS:
            client.tls_set()  # system certificates, for HiveMQ Cloud
        client.reconnect_delay_set(min_delay=1, max_delay=10)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        return client

    # --- paho event handlers (called from the background thread) ---

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        self.connected = not reason_code.is_failure
        # Subscribe on every connect, otherwise subscriptions are lost after a disconnect
        for topic in config.SUBSCRIBE_TOPICS:
            client.subscribe(topic)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        self.connected = False

    def _on_message(self, client, userdata, msg) -> None:
        self.inbox.put(Message(msg.topic, parse_payload(msg.payload)))

    # --- used by the other modules ---

    def start(self) -> None:
        """Starts the background thread. Does not fail even if there is no broker."""
        self._client.connect_async(config.MQTT_HOST, config.MQTT_PORT)
        self._client.loop_start()

    def drain(self) -> list[Message]:
        """Takes all pending messages (and clears the queue)."""
        messages = []
        while not self.inbox.empty():
            messages.append(self.inbox.get_nowait())
        return messages

    def publish_reply(self, text: str, source: str, ts: str) -> bool:
        """Sends the staff reply to the terminal. False if there is no connection."""
        if not self.connected:
            return False
        body = json.dumps({"ts": ts, "text": text, "source": source}, ensure_ascii=False)
        self._client.publish(config.TOPIC_REPLY, body, qos=1)
        return True
