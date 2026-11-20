"""Живая проверка модели: камера -> руки и плечи -> слово на экране.

Запуск (сначала обучить: server/train.py):
    uv run --group server python server/recognize.py [--camera 0|URL] [--threshold 0.7]

Как работает: постоянно держит последние 2 секунды кадров (как одна запись в датасете)
и несколько раз в секунду спрашивает модель «какое это слово». Слово засчитывается, если модель
уверена (≥ threshold) два раза подряд; потом пауза, чтобы один жест не засчитался дважды.
Внизу копится строка распознанных слов — как будет на экране терминала. C — очистить, Q — выход.
"""
import argparse
import time
from collections import deque

import cv2
import joblib
import numpy as np
from PIL import Image, ImageDraw

from landmarks import Tracker, draw
from record_dataset import FONT_BIG, FONT_SMALL, KEYS_QUIT
from sign_features import clip_features

MODEL_PATH = "models/sign_model.joblib"
PREDICT_EVERY = 0.2   # секунд между вопросами к модели
COOLDOWN = 1.5        # после распознанного слова столько секунд ничего не засчитываем
KEYS_CLEAR = {ord("c"), ord("C"), ord("с"), ord("С")}  # латинская и русская «с»


class Recognizer:
    """Скользящее окно кадров + решение, когда слово засчитано. Без камеры и окна."""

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

    def add(self, now: float, vec: np.ndarray) -> str | None:
        """Добавляет кадр. Возвращает id слова, если оно только что засчитано."""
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
        if self.candidate != best:  # первый раз уверена — ждём подтверждения следующим окном
            self.candidate = best
            return None
        self.candidate = None
        self.last_word_at = now
        self.words = (self.words + [self.names[best]])[-6:]
        return best


def render(frame, rec: Recognizer, flash: bool) -> np.ndarray:
    height, width = frame.shape[:2]
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(image, "RGBA")

    # Сверху — вероятности каждого слова
    rows = sorted(rec.probs.items(), key=lambda kv: -kv[1])[:5]
    d.rectangle((0, 0, 330, 14 + 30 * len(rows)), fill=(15, 20, 28, 190))
    for i, (cid, p) in enumerate(rows):
        y = 10 + 30 * i
        color = (94, 234, 212) if p >= rec.threshold and cid != "none" else (148, 163, 184)
        d.rectangle((16, y + 4, 16 + int(120 * p), y + 22), fill=color)
        d.text((146, y), f"{rec.names[cid]}  {p:.0%}", font=FONT_SMALL, fill=(255, 255, 255))

    # Снизу — строка слов, как на экране терминала
    d.rectangle((0, height - 100, width, height), fill=(15, 20, 28, 200))
    text = " ".join(rec.words) or "покажите жест…"
    d.text((16, height - 92), text, font=FONT_BIG, fill=(94, 234, 212) if flash else (255, 255, 255))
    d.text((16, height - 34), "C — очистить   Q — выход", font=FONT_SMALL, fill=(203, 213, 225))
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def main() -> None:
    parser = argparse.ArgumentParser(description="Живое распознавание жестов")
    parser.add_argument("--camera", default="0", help="номер камеры или URL потока")
    parser.add_argument("--threshold", type=float, default=0.7, help="уверенность модели, чтобы засчитать слово")
    args = parser.parse_args()

    try:
        bundle = joblib.load(MODEL_PATH)
    except FileNotFoundError:
        print(f"Нет модели {MODEL_PATH} — сначала: uv run --group server python server/train.py")
        return
    source = int(args.camera) if args.camera.isdigit() else args.camera
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        print("Камера не открылась. Запускайте из своего Терминала и разрешите доступ к камере.")
        return

    tracker = Tracker()
    rec = Recognizer(bundle, args.threshold)
    started = time.monotonic()
    flash_until = 0.0
    print("Слова модели:", ", ".join(bundle["names"].values()))

    failed_since = None
    while True:
        ok, frame = capture.read()
        if not ok:
            # Камера бывает недоступна пару секунд — ждём, а не закрываемся сразу
            failed_since = failed_since or time.monotonic()
            if time.monotonic() - failed_since > 5:
                print("Кадры не приходят 5 секунд — камеру заняла другая программа или она отключилась?")
                break
            time.sleep(0.1)
            continue
        failed_since = None
        frame = cv2.flip(frame, 1)
        now = time.monotonic()
        vec, hands, pose = tracker.process(frame, int((now - started) * 1000))
        word = rec.add(now, vec)
        if word:
            print("Распознано:", rec.names[word])
            flash_until = now + 0.8

        draw(frame, hands, pose)
        cv2.imshow("Распознавание (Q — выход)", render(frame, rec, now < flash_until))
        key = cv2.waitKeyEx(1)
        if key in KEYS_QUIT:
            break
        if key in KEYS_CLEAR:
            rec.words = []

    capture.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
