"""Точки тела для модели с движением: обе руки + (если есть модель) плечи и локти.

На каждый кадр получается вектор из FEATURES = 150 чисел:
  [0:63]    левая рука, 21 точка × (x, y, z)        — нули, если руки нет
  [63:126]  правая рука, 21 точка × (x, y, z)       — нули, если руки нет
  [126]     1, если левая рука найдена
  [127]     1, если правая рука найдена
  [128:149] поза: нос, плечи, локти, запястья, 7 точек × (x, y, z) — нули без модели позы
  [149]     1, если поза найдена
Координаты сырые (0..1 от размера кадра). Нормализация делается при обучении,
поэтому её можно менять, не перезаписывая датасет.

Кадр должен быть уже отзеркален (как в stream.py), иначе «левая» и «правая» поменяются местами.
"""
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

from hands import DOT_COLOR, LINE_COLOR, draw_hand

HAND_MODEL = "models/hand_landmarker.task"
POSE_MODEL = "models/pose_landmarker_lite.task"  # необязательно: без него поза = нули

POSE_POINTS = [0, 11, 12, 13, 14, 15, 16]  # нос, плечи, локти, запястья
POSE_EDGES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]
FEATURES = 150


class Tracker:
    """Находит руки и позу на кадрах видео. Кадры подавать по порядку."""

    def __init__(self, use_pose: bool = True):
        self.hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=HAND_MODEL),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
        ))
        self.pose = None
        if use_pose and Path(POSE_MODEL).exists():
            self.pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                base_options=mp_tasks.BaseOptions(model_asset_path=POSE_MODEL),
                running_mode=vision.RunningMode.VIDEO,
                num_poses=1,
            ))
        self._last_ts = -1

    @property
    def has_pose(self) -> bool:
        return self.pose is not None

    def process(self, frame, timestamp_ms: int):
        """Возвращает (вектор FEATURES чисел, найденные руки, найденная поза) для одного кадра."""
        # MediaPipe требует, чтобы время кадров строго росло
        timestamp_ms = max(int(timestamp_ms), self._last_ts + 1)
        self._last_ts = timestamp_ms

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        vec = np.zeros(FEATURES, dtype=np.float32)

        result = self.hands.detect_for_video(image, timestamp_ms)
        hands = []
        for landmarks, handedness in zip(result.hand_landmarks, result.handedness):
            side = 0 if handedness[0].category_name == "Left" else 1
            if vec[126 + side]:  # две руки с одной стороны — берём первую
                continue
            vec[side * 63:(side + 1) * 63] = [c for p in landmarks for c in (p.x, p.y, p.z)]
            vec[126 + side] = 1
            hands.append(landmarks)

        pose = None
        if self.pose is not None:
            poses = self.pose.detect_for_video(image, timestamp_ms).pose_landmarks
            if poses:
                pose = poses[0]
                vec[128:149] = [c for i in POSE_POINTS for c in (pose[i].x, pose[i].y, pose[i].z)]
                vec[149] = 1
        return vec, hands, pose


def draw(frame, hands, pose) -> None:
    """Рисует скелет рук и плеч на кадре."""
    for landmarks in hands:
        draw_hand(frame, landmarks)
    if pose is not None:
        height, width = frame.shape[:2]
        point = lambda i: (int(pose[i].x * width), int(pose[i].y * height))
        for a, b in POSE_EDGES:
            cv2.line(frame, point(a), point(b), LINE_COLOR, 2)
        for i in POSE_POINTS[1:]:
            cv2.circle(frame, point(i), 4, DOT_COLOR, -1)
