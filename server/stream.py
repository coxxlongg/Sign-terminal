"""Video server: camera -> MediaPipe -> hand skeleton on the frame -> MJPEG at http://localhost:8081/video

The website shows this stream with a plain <img>, so it also works in embedded windows without getUserMedia.
Run (from your own Terminal app, so that macOS asks for camera access):
    uv run --group server python server/stream.py
Another camera or stream URL (ESP32-CAM, phone): --camera 1  or  --camera http://192.168.1.50:81/stream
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
RECONNECT_S = 2  # seconds before retrying when the camera is missing
FONT_PATHS = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf", "DejaVuSans.ttf"]

app = Flask(__name__)
latest = {"jpeg": b""}  # the latest ready frame (JPEG)
lock = threading.Lock()


def load_font(size: int):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def status_frame(text: str):
    """A grey frame with a caption (OpenCV cannot draw Cyrillic, so Pillow is used)."""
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
    """One frame: mirror, find the hand, draw the skeleton."""
    frame = cv2.flip(frame, 1)
    hands = detect(landmarker, frame, int((time.monotonic() - started) * 1000))
    if hands:
        draw_hand(frame, hands[0])
    return frame


def read_camera(capture, landmarker, started: float) -> None:
    """Reads the camera while it works. Returns when frames stop arriving."""
    if not capture.isOpened():
        publish(status_frame("Нет связи с камерой"))
        return
    print("Camera opened")
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        publish(process(landmarker, frame, started))
    capture.release()
    publish(status_frame("Нет связи с камерой"))


def capture_loop(source, capture) -> None:
    """Endless loop: if the camera is lost, try to reconnect."""
    landmarker = make_landmarker()
    started = time.monotonic()
    while True:
        read_camera(capture, landmarker, started)
        time.sleep(RECONNECT_S)
        capture = cv2.VideoCapture(source)


def mjpeg():
    """Serves the latest frame to every connected viewer (multipart/x-mixed-replace)."""
    while True:
        with lock:
            jpeg = latest["jpeg"]
        if jpeg:
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        time.sleep(0.06)  # ~15 fps


@app.get("/video")
def video():
    return Response(mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", default="0", help="camera index or stream URL")
    parser.add_argument("--port", type=int, default=PORT)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    source = int(args.camera) if args.camera.isdigit() else args.camera
    publish(status_frame("Запуск…"))
    # Open the camera for the first time on the main thread: only then does macOS show the access prompt
    first_capture = cv2.VideoCapture(source)
    threading.Thread(target=capture_loop, args=(source, first_capture), daemon=True).start()
    app.run(host="0.0.0.0", port=args.port, threaded=True)
