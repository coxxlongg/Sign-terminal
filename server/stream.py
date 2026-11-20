"""Видео-сервер: камера -> MediaPipe -> скелет руки на кадре -> MJPEG на http://localhost:8081/video

Сайт показывает этот поток обычным <img>, поэтому работает и во встроенном окне без getUserMedia.
Запуск (из вашего Терминала, чтобы macOS спросил доступ к камере):
    uv run --group server python server/stream.py
Другая камера или URL потока (ESP32-CAM, телефон): --camera 1  или  --camera http://192.168.1.50:81/stream
"""
import argparse
import threading
import time

import cv2
import numpy as np
from flask import Flask, Response
from PIL import Image, ImageDraw, ImageFont

from hands import detect, draw_hand, make_landmarker

PORT = 8081
RECONNECT_S = 2  # через сколько секунд пробовать снова, если камеры нет
FONT_PATHS = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf", "DejaVuSans.ttf"]

app = Flask(__name__)
latest = {"jpeg": b""}  # последний готовый кадр (JPEG)
lock = threading.Lock()


def load_font(size: int):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def status_frame(text: str):
    """Серый кадр с надписью (кириллицу OpenCV не рисует, поэтому Pillow)."""
    image = Image.new("RGB", (640, 480), (42, 49, 64))
    draw = ImageDraw.Draw(image)
    font = load_font(28)
    width = draw.textlength(text, font=font)
    draw.text(((640 - width) / 2, 220), text, font=font, fill=(203, 213, 225))
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def publish(frame) -> None:
    ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    if ok:
        with lock:
            latest["jpeg"] = buffer.tobytes()


def process(landmarker, frame, started: float):
    """Один кадр: зеркало, поиск руки, скелет."""
    frame = cv2.flip(frame, 1)
    hands = detect(landmarker, frame, int((time.monotonic() - started) * 1000))
    if hands:
        draw_hand(frame, hands[0])
    return frame


def read_camera(capture, landmarker, started: float) -> None:
    """Читает камеру, пока она работает. Когда кадры перестают приходить, выходит."""
    if not capture.isOpened():
        publish(status_frame("Нет связи с камерой"))
        return
    print("Камера открыта")
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        publish(process(landmarker, frame, started))
    capture.release()
    publish(status_frame("Нет связи с камерой"))


def capture_loop(source, capture) -> None:
    """Вечный цикл: если камера пропала, пробуем подключиться снова."""
    landmarker = make_landmarker()
    started = time.monotonic()
    while True:
        read_camera(capture, landmarker, started)
        time.sleep(RECONNECT_S)
        capture = cv2.VideoCapture(source)


def mjpeg():
    """Отдаёт последний кадр всем подключённым зрителям (формат multipart/x-mixed-replace)."""
    while True:
        with lock:
            jpeg = latest["jpeg"]
        if jpeg:
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        time.sleep(0.06)  # ~15 к/с


@app.get("/video")
def video():
    return Response(mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", default="0", help="номер камеры или URL потока")
    parser.add_argument("--port", type=int, default=PORT)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    source = int(args.camera) if args.camera.isdigit() else args.camera
    publish(status_frame("Запуск…"))
    # Камеру первый раз открываем в главном потоке: только так macOS показывает запрос доступа
    first_capture = cv2.VideoCapture(source)
    threading.Thread(target=capture_loop, args=(source, first_capture), daemon=True).start()
    app.run(host="0.0.0.0", port=args.port, threaded=True)
