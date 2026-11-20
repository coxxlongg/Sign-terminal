"""Тест камеры и MediaPipe Hand Landmarker: показывает видео со скелетом руки.

Запуск с окном (выход: клавиша q):
    uv run --group server python tools/camera_test.py
Без окна, для проверки (8 секунд, последний кадр сохранится в файл):
    uv run --group server python tools/camera_test.py --no-window --seconds 8 --save cam.jpg
"""
import argparse
import time

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

MODEL_PATH = "models/hand_landmarker.task"

# Какие из 21 точек руки соединять линиями (запястье, большой палец, остальные пальцы)
HAND_EDGES = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]
LINE_COLOR = (212, 234, 94)  # бирюзовый (BGR), как в design.md
DOT_COLOR = (36, 191, 251)  # жёлтый (BGR)


def make_landmarker() -> vision.HandLandmarker:
    options = vision.HandLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
    )
    return vision.HandLandmarker.create_from_options(options)


def draw_hand(frame, landmarks) -> None:
    """Рисует скелет руки на кадре (координаты точек от 0 до 1)."""
    height, width = frame.shape[:2]
    points = [(int(p.x * width), int(p.y * height)) for p in landmarks]
    for a, b in HAND_EDGES:
        cv2.line(frame, points[a], points[b], LINE_COLOR, 3)
    for point in points:
        cv2.circle(frame, point, 5, DOT_COLOR, -1)


def detect(landmarker, frame, started: float):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    timestamp_ms = int((time.time() - started) * 1000)
    return landmarker.detect_for_video(image, timestamp_ms).hand_landmarks


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", default="0", help="номер камеры или URL потока")
    parser.add_argument("--seconds", type=float, default=0, help="сколько работать (0 = до клавиши q)")
    parser.add_argument("--no-window", action="store_true", help="не открывать окно")
    parser.add_argument("--save", default="", help="сохранить последний кадр в этот файл")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source = int(args.camera) if args.camera.isdigit() else args.camera
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        print("Камера не открылась. Проверьте разрешение: Системные настройки > Конфиденциальность > Камера.")
        return

    landmarker = make_landmarker()
    started = time.time()
    frames = with_hand = 0
    last_frame = None
    while args.seconds == 0 or time.time() - started < args.seconds:
        ok, frame = capture.read()
        if not ok:
            continue
        frame = cv2.flip(frame, 1)  # зеркало, так привычнее
        hands = detect(landmarker, frame, started)
        frames += 1
        if hands:
            with_hand += 1
            draw_hand(frame, hands[0])
        last_frame = frame
        if not args.no_window:
            cv2.imshow("camera_test (q = выход)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    capture.release()
    cv2.destroyAllWindows()
    elapsed = time.time() - started
    print(f"Кадров: {frames}, ~{frames / elapsed:.1f} к/с, с рукой: {with_hand}")
    if args.save and last_frame is not None:
        cv2.imwrite(args.save, last_frame)
        print(f"Последний кадр: {args.save}")


if __name__ == "__main__":
    main()
