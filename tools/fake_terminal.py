"""Fake terminal: test the website without hardware.

Publishes random gesture / presence / light / status messages and prints everything that arrives in reply.
Run: uv run python tools/fake_terminal.py
"""
import json
import random
import time
from datetime import datetime

import paho.mqtt.client as mqtt

from staff_app import config

WORDS = ["здравствуйте", "спасибо", "да", "нет", "документ", "где", "подождите"]
HELP_CHANCE = 0.15  # how often «помощь» (help) is sent instead of a normal word
PAUSE_S = 3  # pause between events


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def send(client: mqtt.Client, topic: str, payload, retain: bool = False) -> None:
    body = json.dumps(payload, ensure_ascii=False)
    client.publish(topic, body, retain=retain)
    print(f"-> {topic}: {body}")


def on_connect(client, userdata, flags, reason_code, properties) -> None:
    client.subscribe(config.TOPIC_REPLY)
    print("Connected to the broker, waiting for staff replies...")


def on_message(client, userdata, msg) -> None:
    print(f"<- STAFF REPLY ({msg.topic}): {msg.payload.decode('utf-8')}")


def build_client() -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if config.MQTT_USER:
        client.username_pw_set(config.MQTT_USER, config.MQTT_PASSWORD)
    if config.MQTT_TLS:
        client.tls_set()
    # If the script dies, the broker announces that the terminal is offline
    client.will_set(config.TOPIC_STATUS, json.dumps("offline"), retain=True)
    client.on_connect = on_connect
    client.on_message = on_message
    return client


def publish_gesture(client: mqtt.Client) -> None:
    is_help = random.random() < HELP_CHANCE
    word = "помощь" if is_help else random.choice(WORDS)
    confidence = round(random.uniform(0.8, 0.99), 2)
    send(client, config.TOPIC_GESTURE,
         {"ts": now(), "word": word, "confidence": confidence, "is_help": is_help})


def publish_sensors(client: mqtt.Client) -> None:
    present = random.random() < 0.8
    distance = random.randint(20, 70) if present else random.randint(120, 300)
    send(client, config.TOPIC_PRESENCE, {"ts": now(), "present": present, "distance_cm": distance})
    send(client, config.TOPIC_LIGHT, {"ts": now(), "dark": random.random() < 0.2})


def main() -> None:
    client = build_client()
    client.connect(config.MQTT_HOST, config.MQTT_PORT)
    client.loop_start()
    time.sleep(1)
    send(client, config.TOPIC_STATUS, "online", retain=True)
    try:
        while True:
            publish_sensors(client)
            publish_gesture(client)
            time.sleep(PAUSE_S)
    except KeyboardInterrupt:
        send(client, config.TOPIC_STATUS, "offline", retain=True)
        time.sleep(0.5)


if __name__ == "__main__":
    main()
