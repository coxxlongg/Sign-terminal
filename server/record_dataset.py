"""Запись датасета жестов с движением (обе руки).

Видео НЕ сохраняется — только точки рук и плеч (см. landmarks.py). Так и легче, и нет лиц людей.

Запуск (из своего Терминала, чтобы macOS дал доступ к камере):
    uv run --group server python server/record_dataset.py --person p1
    --person   код человека, НЕ имя: p1, p2, ... (нужен, чтобы проверять модель на «новом» человеке)
    --camera   номер камеры или URL потока (ESP32-CAM: http://<ip>:81/stream), по умолчанию 0

Как записывать:
    A / D (или стрелки) — выбрать слово
    ПРОБЕЛ — начать серию повторов; ещё раз ПРОБЕЛ — остановить
        каждый повтор: «Приготовьтесь» (руки опущены) -> «ЖЕСТ!» 2 секунды -> руки опустить
    X — удалить последний повтор (если ошиблись)
    Q или Esc — выход
Нужно по 40 повторов каждого слова от каждого человека, плюс «НЕТ ЖЕСТА»: в нём делайте
обычные движения, которые жестом НЕ являются (поправить волосы, почесаться, просто стоять).

Куда пишется:
    data/dataset/<слово>/<человек>_<время>.npz   — x: точки по кадрам (кадры × 150), t: время кадра в секундах
    data/dataset/index.csv                       — список всех записей
"""
import argparse
import csv
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from landmarks import FEATURES, Tracker, draw
from signs import CLIP_SECONDS, MIN_HAND_RATIO, PAUSE_SECONDS, READY_SECONDS, SIGNS, TARGET_PER_PERSON

DATA_DIR = Path("data/dataset")
INDEX_FIELDS = ["file", "sign", "person", "recorded_at", "frames", "seconds", "fps", "hand_ratio", "pose"]
FONT_PATHS = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf", "DejaVuSans.ttf"]

# Коды клавиш: латиница, та же клавиша в русской раскладке, стрелки (macOS / Windows / Linux)
KEYS_PREV = {ord("a"), ord("A"), ord("ф"), ord("Ф"), 63234, 2424832, 65361}
KEYS_NEXT = {ord("d"), ord("D"), ord("в"), ord("В"), 63235, 2555904, 65363}
KEYS_DELETE = {ord("x"), ord("X"), ord("ч"), ord("Ч"), 8, 127}
KEYS_QUIT = {ord("q"), ord("Q"), ord("й"), ord("Й"), 27}


class Recorder:
    """Серия повторов одного слова: состояния, буфер кадров, сохранение. Без камеры и окна."""

    def __init__(self, data_dir: Path, person: str, has_pose: bool):
        self.data_dir = data_dir
        self.index = data_dir / "index.csv"
        self.person = person
        self.has_pose = has_pose
        self.state = "idle"      # idle | ready | record | pause
        self.state_since = 0.0
        self.sign = SIGNS[0][0]
        self.frames: list[np.ndarray] = []
        self.times: list[float] = []
        self.last_saved: Path | None = None
        self.message = ""
        self.counts = self._load_counts()  # (слово, человек) -> сколько повторов

    def _load_counts(self) -> Counter:
        counts = Counter()
        if self.index.exists():
            with open(self.index, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    counts[(row["sign"], row["person"])] += 1
        return counts

    def mine(self, sign: str) -> int:
        return self.counts[(sign, self.person)]

    def total(self, sign: str) -> int:
        return sum(n for (s, _), n in self.counts.items() if s == sign)

    def toggle(self, now: float) -> None:
        """ПРОБЕЛ: начать или остановить серию. Остановка посреди записи — повтор выбрасывается."""
        if self.state == "idle":
            self._go("ready", now)
            self.message = ""
        else:
            self._go("idle", now)
            self.message = "Серия остановлена"

    def tick(self, now: float, vec: np.ndarray) -> None:
        """Вызывается на каждом кадре."""
        elapsed = now - self.state_since
        if self.state == "ready" and elapsed >= READY_SECONDS:
            self._go("record", now)
        elif self.state == "record":
            self.frames.append(vec)
            self.times.append(now - self.state_since)
            if elapsed >= CLIP_SECONDS:
                self._finish_clip()
                self._go("pause", now)
        elif self.state == "pause" and elapsed >= PAUSE_SECONDS:
            self._go("ready", now)

    def _go(self, state: str, now: float) -> None:
        self.state, self.state_since = state, now
        if state == "record":
            self.frames, self.times = [], []

    def _finish_clip(self) -> None:
        x = np.stack(self.frames) if self.frames else np.zeros((0, FEATURES), np.float32)
        hand_ratio = float(np.mean(np.maximum(x[:, 126], x[:, 127]))) if len(x) else 0.0
        # Для «нет жеста» руки могут быть не видны — это нормально
        if self.sign != "none" and hand_ratio < MIN_HAND_RATIO:
            self.message = f"Руки почти не видно ({hand_ratio:.0%} кадров) — повтор не сохранён"
            return
        self._save(x, np.array(self.times, dtype=np.float32), hand_ratio)

    def _save(self, x: np.ndarray, t: np.ndarray, hand_ratio: float) -> None:
        folder = self.data_dir / self.sign
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = folder / f"{self.person}_{stamp}.npz"
        np.savez_compressed(path, x=x, t=t)

        seconds = float(t[-1]) if len(t) else 0.0
        row = {
            "file": path.relative_to(self.data_dir).as_posix(),
            "sign": self.sign,
            "person": self.person,
            "recorded_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "frames": len(x),
            "seconds": round(seconds, 2),
            "fps": round(len(x) / seconds, 1) if seconds else 0,
            "hand_ratio": round(hand_ratio, 2),
            "pose": int(self.has_pose),
        }
        is_new = not self.index.exists()
        with open(self.index, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
            if is_new:
                writer.writeheader()
            writer.writerow(row)
        self.counts[(self.sign, self.person)] += 1
        self.last_saved = path
        self.message = f"Сохранено: {len(x)} кадров"

    def delete_last(self) -> None:
        """X: удалить последний сохранённый повтор (файл и строку в index.csv)."""
        if self.last_saved is None:
            self.message = "Нечего удалять"
            return
        name = self.last_saved.relative_to(self.data_dir).as_posix()
        with open(self.index, encoding="utf-8") as f:
            rows = [row for row in csv.DictReader(f) if row["file"] != name]
        with open(self.index, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        self.last_saved.unlink(missing_ok=True)
        sign = name.split("/")[0]
        self.counts[(sign, self.person)] -= 1
        self.last_saved = None
        self.message = "Последний повтор удалён"


# ----------------------------------------------------------------------
# Экран записи
# ----------------------------------------------------------------------
def load_font(size: int):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


FONT_BIG, FONT, FONT_SMALL = load_font(40), load_font(24), load_font(17)
STATE_TEXT = {"idle": ("ПРОБЕЛ — старт", (148, 163, 184)), "ready": ("Приготовьтесь… руки вниз", (251, 191, 36)),
              "record": ("ЖЕСТ!", (239, 68, 68)), "pause": ("Опустите руки", (148, 163, 184))}


def render(frame, rec: Recorder, sign_name: str, hint: str, hands_count: int) -> np.ndarray:
    """Подписи по-русски поверх кадра (OpenCV не умеет кириллицу, поэтому Pillow)."""
    height, width = frame.shape[:2]
    if rec.state in ("ready", "record"):
        color = (68, 68, 239) if rec.state == "record" else (36, 191, 251)  # BGR
        cv2.rectangle(frame, (0, 0), (width - 1, height - 1), color, 12)
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(image, "RGBA")
    d.rectangle((0, 0, width, 104), fill=(15, 20, 28, 190))
    d.text((16, 8), sign_name, font=FONT_BIG, fill=(255, 255, 255))
    mine = rec.mine(rec.sign)
    done = (94, 234, 212) if mine >= TARGET_PER_PERSON else (255, 255, 255)
    d.text((16, 58), f"{rec.person}: {mine}/{TARGET_PER_PERSON}  ·  всего: {rec.total(rec.sign)}",
           font=FONT, fill=done)
    text, color = STATE_TEXT[rec.state]
    d.text((width - 16 - d.textlength(text, font=FONT), 58), text, font=FONT, fill=color)

    d.rectangle((0, height - 58, width, height), fill=(15, 20, 28, 190))
    d.text((16, height - 52), rec.message or hint or " ", font=FONT_SMALL, fill=(251, 191, 36))
    hands_text = f"рук в кадре: {hands_count}"
    d.text((width - 16 - d.textlength(hands_text, font=FONT_SMALL), height - 52), hands_text,
           font=FONT_SMALL, fill=(203, 213, 225))
    d.text((16, height - 28), "A/D — слово   ПРОБЕЛ — старт/стоп   X — удалить последний   Q — выход",
           font=FONT_SMALL, fill=(203, 213, 225))
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Запись датасета жестов с движением")
    parser.add_argument("--person", required=True, help="код человека, не имя: p1, p2, ...")
    parser.add_argument("--camera", default="0", help="номер камеры или URL потока")
    parser.add_argument("--no-pose", action="store_true", help="не искать плечи даже если есть модель позы")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source = int(args.camera) if args.camera.isdigit() else args.camera
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        print("Камера не открылась. Запускайте из своего Терминала и разрешите доступ к камере "
              "(Системные настройки > Конфиденциальность и безопасность > Камера).")
        return

    tracker = Tracker(use_pose=not args.no_pose)
    if not tracker.has_pose:
        print("Модели позы нет (models/pose_landmarker_lite.task) — пишу только руки, плечи будут нулями.")
    rec = Recorder(DATA_DIR, args.person, tracker.has_pose)
    names = {sid: name for sid, name, _ in SIGNS}
    hints = {sid: hint for sid, _, hint in SIGNS}
    order = [sid for sid, _, _ in SIGNS]
    started = time.monotonic()
    window = "Запись датасета (Q — выход)"

    failed_since = None
    while True:
        ok, frame = capture.read()
        if not ok:
            # Камера бывает занята пару секунд (другая программа ещё не отпустила её) — ждём
            failed_since = failed_since or time.monotonic()
            if time.monotonic() - failed_since > 5:
                print("Кадры не приходят 5 секунд — камеру заняла другая программа "
                      "(старое окно записи, вкладка сайта с камерой, FaceTime, Zoom)?")
                break
            time.sleep(0.1)
            continue
        failed_since = None
        frame = cv2.flip(frame, 1)  # зеркало, как в stream.py
        now = time.monotonic()
        vec, hands, pose = tracker.process(frame, int((now - started) * 1000))
        rec.tick(now, vec)

        draw(frame, hands, pose)
        cv2.imshow(window, render(frame, rec, names[rec.sign], hints[rec.sign], len(hands)))

        key = cv2.waitKeyEx(1)
        if key == -1:
            continue
        if key in KEYS_QUIT:
            break
        if key == ord(" "):
            rec.toggle(now)
        elif key in KEYS_DELETE:
            rec.delete_last()
        elif (key in KEYS_PREV or key in KEYS_NEXT) and rec.state == "idle":
            step = -1 if key in KEYS_PREV else 1
            rec.sign = order[(order.index(rec.sign) + step) % len(order)]
            rec.message = ""

    capture.release()
    cv2.destroyAllWindows()
    print("Записано у этого человека:")
    for sid in order:
        print(f"  {names[sid]:<15} {rec.mine(sid):>3}/{TARGET_PER_PERSON}")


if __name__ == "__main__":
    main()
