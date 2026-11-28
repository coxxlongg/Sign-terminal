"""Live model check: camera -> hands and shoulders -> word on the screen.

Run (train first: server/train.py):
    uv run --group server python server/recognize.py [--camera 0|URL] [--threshold 0.65]

How it works: it keeps the last 2 seconds of frames (like one dataset recording) and asks the model
"which word is this" several times per second. A word is accepted when the model is confident
(>= threshold) twice in a row; then a pause, so one sign is not counted twice.
The recognized words build up at the bottom, as on the terminal screen. C — clear, Q — quit.

For the staff website (only one program can use the camera, so this one does everything):
  - every accepted word is published to MQTT terminal/<id>/gesture (broker from .env, see staff_app/config.py);
  - the camera video with the skeleton is served at http://localhost:8081/video, like server/stream.py.
Turn these off with --no-mqtt / --no-video.

Presence: the station's ultrasonic sensor publishes terminal/<id>/presence {"present": true/false}.
While nobody stands at the station, recognition pauses (no stray words at rest). Until the first presence
message arrives (no station connected) it recognizes all the time. --ignore-presence always recognizes.
"""
import argparse
import json
import logging
import threading
import time
from collections import deque
from datetime import datetime

import cv2
import joblib
import numpy as np
import paho.mqtt.client as mqtt
from PIL import Image, ImageDraw

import stream
from landmarks import Tracker, draw
from record_dataset import FONT_BIG, FONT_SMALL, KEYS_QUIT
from sign_features import clip_features
from staff_app import config

MODEL_PATH = "models/sign_model.joblib"
PREDICT_EVERY = 0.2   # seconds between model predictions
COOLDOWN = 1.5        # after a recognized word, nothing is accepted for this many seconds
KEYS_CLEAR = {ord("c"), ord("C"), ord("с"), ord("С")}  # Latin and Russian "c"


class Recognizer:
    """Sliding window of frames + deciding when a word is accepted. No camera or window here."""

    def __init__(self, bundle: dict, threshold: float):
        self.model = bundle["model"]
        self.names = bundle["names"]
        self.window = bundle["clip_seconds"]
        self.threshold = threshold
        self.frames: deque = deque()
        self.last_predict = 0.0
        self.last_word_at = -COOLDOWN
        self.candidate = None
        self.probs = {c: 0.0 for c in self.model.classes_}
        self.words: list[str] = []

    def reset(self) -> None:
        """Forget the current window (the visitor left): the next sign starts from scratch."""
        self.frames.clear()
        self.candidate = None
        self.probs = {c: 0.0 for c in self.model.classes_}

    def add(self, now: float, vec: np.ndarray) -> str | None:
        """Adds a frame. Returns the word id if a word was just accepted."""
        self.frames.append((now, vec))
        while self.frames and now - self.frames[0][0] > self.window:
            self.frames.popleft()
        if now - self.last_predict < PREDICT_EVERY or now - self.frames[0][0] < self.window * 0.9:
            return None
        self.last_predict = now

        x = np.stack([v for _, v in self.frames])
        t = np.array([ts - self.frames[0][0] for ts, _ in self.frames], np.float32)
        p = self.model.predict_proba(clip_features(x, t)[None])[0]
        self.probs = dict(zip(self.model.classes_, p))
        best = self.model.classes_[p.argmax()]

        if best == "none" or p.max() < self.threshold or now - self.last_word_at < COOLDOWN:
            self.candidate = None
            return None
        if self.candidate != best:  # confident for the first time: wait for the next window to confirm
            self.candidate = best
            return None
        self.candidate = None
        self.last_word_at = now
        self.words = (self.words + [self.names[best]])[-6:]
        return best


class Presence:
    """Whether someone stands at the station, from its ultrasonic sensor. None = the station never reported."""

    def __init__(self) -> None:
        self.present: bool | None = None

    def on_message(self, client, userdata, message) -> None:
        try:
            payload = json.loads(message.payload.decode("utf-8"))
            present = bool(payload["present"])
        except (ValueError, KeyError, TypeError):
            return  # not the expected JSON: ignore
        if present != self.present:
            print("Station: visitor arrived, recognizing" if present else "Station: visitor left, recognition paused")
        self.present = present

    def allows(self) -> bool:
        return self.present is not False  # no station data yet -> recognize


def start_mqtt(presence: Presence | None = None) -> mqtt.Client:
    """Connects to the broker in the background; reconnects by itself. Never blocks or fails."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if config.MQTT_USER:
        client.username_pw_set(config.MQTT_USER, config.MQTT_PASSWORD)
    if config.MQTT_TLS:
        client.tls_set()
    client.reconnect_delay_set(min_delay=1, max_delay=10)

    def on_connect(c, userdata, flags, reason, properties):
        if reason.is_failure:
            print(f"MQTT: refused ({reason})")
            return
        print(f"MQTT: connected to {config.MQTT_HOST}:{config.MQTT_PORT}")
        if presence is not None:
            c.subscribe(config.TOPIC_PRESENCE)  # on every connect, so it survives reconnects

    client.on_connect = on_connect
    if presence is not None:
        client.on_message = presence.on_message
    client.connect_async(config.MQTT_HOST, config.MQTT_PORT)
    client.loop_start()
    return client


def publish_word(client: mqtt.Client, word_id: str, name: str, confidence: float) -> None:
    payload = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "word": name,
               "confidence": round(confidence, 3), "is_help": word_id == "help"}
    if client.publish(config.TOPIC_GESTURE, json.dumps(payload, ensure_ascii=False), qos=1).rc != mqtt.MQTT_ERR_SUCCESS:
        print("MQTT: not connected, the word was not sent")


def start_video_server(port: int) -> None:
    """Serves the latest frame as MJPEG at /video (the same server as stream.py) on a background thread."""
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # no log line per request
    threading.Thread(target=stream.app.run, kwargs={"host": "0.0.0.0", "port": port, "threaded": True},
                     daemon=True).start()
    print(f"Video for the website: http://localhost:{port}/video")


def render(frame, rec: Recognizer, flash: bool, paused: bool) -> np.ndarray:
    height, width = frame.shape[:2]
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(image, "RGBA")

    # Top: probability of each word
    rows = sorted(rec.probs.items(), key=lambda kv: -kv[1])[:5]
    d.rectangle((0, 0, 330, 14 + 30 * len(rows)), fill=(15, 20, 28, 190))
    for i, (cid, p) in enumerate(rows):
        y = 10 + 30 * i
        color = (94, 234, 212) if p >= rec.threshold and cid != "none" else (148, 163, 184)
        d.rectangle((16, y + 4, 16 + int(120 * p), y + 22), fill=color)
        d.text((146, y), f"{rec.names[cid]}  {p:.0%}", font=FONT_SMALL, fill=(255, 255, 255))

    # Bottom: the word line, as on the terminal screen (Russian UI)
    d.rectangle((0, height - 100, width, height), fill=(15, 20, 28, 200))
    text = " ".join(rec.words) or ("посетителя нет — ждём" if paused else "покажите жест…")
    d.text((16, height - 92), text, font=FONT_BIG, fill=(94, 234, 212) if flash else (255, 255, 255))
    hint = "у станции никого нет · распознавание на паузе   " if paused else ""
    d.text((16, height - 34), hint + "C — очистить   Q — выход", font=FONT_SMALL,
           fill=(251, 191, 36) if paused else (203, 213, 225))
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def main() -> None:
    parser = argparse.ArgumentParser(description="Live sign recognition")
    parser.add_argument("--camera", default="0", help="camera index or stream URL")
    parser.add_argument("--threshold", type=float, default=0.65, help="model confidence needed to accept a word")
    parser.add_argument("--no-mqtt", action="store_true", help="do not publish words to MQTT")
    parser.add_argument("--no-video", action="store_true", help="do not serve video for the website")
    parser.add_argument("--port", type=int, default=8081, help="video port for the website")
    parser.add_argument("--ignore-presence", action="store_true",
                        help="recognize all the time, even when the station reports nobody is there")
    args = parser.parse_args()

    try:
        bundle = joblib.load(MODEL_PATH)
    except FileNotFoundError:
        print(f"No model at {MODEL_PATH}. Train first: uv run --group server python server/train.py")
        return
    source = int(args.camera) if args.camera.isdigit() else args.camera
    capture = cv2.VideoCapture(source)
    if not capture.isOpened() and isinstance(source, int):
        print("The camera did not open. Run this from your own Terminal app and allow camera access.")
        return

    tracker = Tracker()
    rec = Recognizer(bundle, args.threshold)
    started = time.monotonic()
    flash_until = 0.0
    print("Model words:", ", ".join(bundle["names"].values()))
    presence = None if args.ignore_presence else Presence()
    client = None if args.no_mqtt else start_mqtt(presence)
    if not args.no_video:
        start_video_server(args.port)

    failed_since = None
    while True:
        ok, frame = capture.read()
        if not ok:
            # The camera can be unavailable for a couple of seconds: wait instead of quitting
            failed_since = failed_since or time.monotonic()
            if time.monotonic() - failed_since > 5:
                if isinstance(source, int):
                    print("No frames for 5 seconds. Is another program using the camera, or was it disconnected?")
                    break
                # A network camera (ESP32-CAM) can stall or drop the connection: reconnect instead of quitting
                print("No frames for 5 seconds, reconnecting to the camera...")
                if not args.no_video:
                    stream.publish(stream.status_frame("Нет связи с камерой"))
                capture.release()
                time.sleep(2)
                capture = cv2.VideoCapture(source)
                rec.reset()
                failed_since = None
            time.sleep(0.1)
            continue
        failed_since = None
        frame = cv2.flip(frame, 1)
        now = time.monotonic()
        vec, hands, pose = tracker.process(frame, int((now - started) * 1000))
        paused = presence is not None and not presence.allows()
        if paused:
            rec.reset()
            word = None
        else:
            word = rec.add(now, vec)
        if word:
            print("Recognized:", word, rec.names[word])
            flash_until = now + 0.8
            if client is not None:
                publish_word(client, word, rec.names[word], float(rec.probs[word]))

        draw(frame, hands, pose)
        if not args.no_video:
            stream.publish(frame)  # the website gets the clean video with the skeleton
        cv2.imshow("Распознавание (Q — выход)", render(frame, rec, now < flash_until, paused))
        key = cv2.waitKeyEx(1)
        if key in KEYS_QUIT:
            break
        if key in KEYS_CLEAR:
            rec.words = []

    capture.release()
    cv2.destroyAllWindows()
    if client is not None:
        client.loop_stop()


if __name__ == "__main__":
    main()
