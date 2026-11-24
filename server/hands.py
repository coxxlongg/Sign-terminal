"""MediaPipe Hand Landmarker: finding a hand on a frame and drawing its skeleton."""
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

MODEL_PATH = "models/hand_landmarker.task"

# Which of the 21 hand points are connected by lines (wrist, thumb, other fingers)
HAND_EDGES = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]
LINE_COLOR = (212, 234, 94)  # teal (BGR), matches the website
DOT_COLOR = (36, 191, 251)  # yellow (BGR)


def make_landmarker() -> vision.HandLandmarker:
    options = vision.HandLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
    )
    return vision.HandLandmarker.create_from_options(options)


def detect(landmarker: vision.HandLandmarker, frame, timestamp_ms: int):
    """Returns a list of hands (empty if none). timestamp_ms must only increase."""
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    return landmarker.detect_for_video(image, timestamp_ms).hand_landmarks


def draw_hand(frame, landmarks) -> None:
    """Draws the hand skeleton on the frame (point coordinates from 0 to 1)."""
    height, width = frame.shape[:2]
    points = [(int(p.x * width), int(p.y * height)) for p in landmarks]
    for a, b in HAND_EDGES:
        cv2.line(frame, points[a], points[b], LINE_COLOR, 3)
    for point in points:
        cv2.circle(frame, point, 5, DOT_COLOR, -1)
