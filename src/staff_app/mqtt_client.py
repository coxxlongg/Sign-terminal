"""MQTT-клиент в фоновом потоке: принимает сообщения в очередь и публикует ответы."""
import json
import queue
from dataclasses import dataclass

import paho.mqtt.client as mqtt

from . import config


@dataclass
class Message:
    """Входящее сообщение: топик и уже разобранный JSON."""

    topic: str
    payload: object


def parse_payload(raw: bytes) -> object:
    """JSON -> объект. Если это не JSON, возвращаем обычную строку."""
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


class MqttClient:
    """Подключается к брокеру сам и сам переподключается, если связь пропала."""

    def __init__(self) -> None:
        self.inbox: "queue.Queue[Message]" = queue.Queue()
        self.connected = False
        self._client = self._build_client()

    def _build_client(self) -> mqtt.Client:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        if config.MQTT_USER:
            client.username_pw_set(config.MQTT_USER, config.MQTT_PASSWORD)
        if config.MQTT_TLS:
            client.tls_set()  # системные сертификаты, для HiveMQ Cloud
        client.reconnect_delay_set(min_delay=1, max_delay=10)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        return client

    # --- обработчики событий paho (вызываются из фонового потока) ---

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        self.connected = not reason_code.is_failure
        # Подписываемся при каждом подключении, иначе после обрыва подписки пропадут
        for topic in config.SUBSCRIBE_TOPICS:
            client.subscribe(topic)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        self.connected = False

    def _on_message(self, client, userdata, msg) -> None:
        self.inbox.put(Message(msg.topic, parse_payload(msg.payload)))

    # --- то, что используют остальные модули ---

    def start(self) -> None:
        """Запускает фоновый поток. Не падает, даже если брокера нет."""
        self._client.connect_async(config.MQTT_HOST, config.MQTT_PORT)
        self._client.loop_start()

    def drain(self) -> list[Message]:
        """Забирает все накопившиеся сообщения (и очищает очередь)."""
        messages = []
        while not self.inbox.empty():
            messages.append(self.inbox.get_nowait())
        return messages

    def publish_reply(self, text: str, source: str, ts: str) -> bool:
        """Отправляет ответ сотрудника на терминал. False, если нет связи."""
        if not self.connected:
            return False
        body = json.dumps({"ts": ts, "text": text, "source": source}, ensure_ascii=False)
        self._client.publish(config.TOPIC_REPLY, body, qos=1)
        return True
