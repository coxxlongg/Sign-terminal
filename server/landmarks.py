"""Body points for the dynamic-sign model: both hands + (if the model is available) shoulders and elbows.

Every frame becomes a vector of FEATURES = 150 numbers:
  [0:63]    left hand, 21 points × (x, y, z)         — zeros if there is no hand
  [63:126]  right hand, 21 points × (x, y, z)        — zeros if there is no hand
  [126]     1 if the left hand was found
  [127]     1 if the right hand was found
  [128:149] pose: nose, shoulders, elbows, wrists, 7 points × (x, y, z) — zeros without the pose model
  [149]     1 if the pose was found
Coordinates are raw (0..1 of the frame size). Normalization happens during training,
so it can be changed without re-recording the dataset.

The frame must already be mirrored (as in stream.py), otherwise "left" and "right" swap.
"""
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

from hands import DOT_COLOR, LINE_COLOR, draw_hand

HAND_MODEL = "models/hand_landmarker.task"
POSE_MODEL = "models/pose_landmarker_lite.task"  # optional: without it the pose is zeros

POSE_POINTS = [0, 11, 12, 13, 14, 15, 16]  # nose, shoulders, elbows, wrists
POSE_EDGES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]
FEATURES = 150


class Tracker:
    """Finds hands and pose on video frames. Frames must be passed in order."""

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
        """Returns (vector of FEATURES numbers, found hands, found pose) for one frame."""
        # MediaPipe requires strictly increasing frame timestamps
        timestamp_ms = max(int(timestamp_ms), self._last_ts + 1)
        self._last_ts = timestamp_ms

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        vec = np.zeros(FEATURES, dtype=np.float32)

        result = self.hands.detect_for_video(image, timestamp_ms)
        hands = []
        for landmarks, handedness in zip(result.hand_landmarks, result.handedness):
            side = 0 if handedness[0].category_name == "Left" else 1
            if vec[126 + side]:  # two hands on the same side: keep the first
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
    """Draws the hand and shoulder skeleton on the frame."""
    for landmarks in hands:
        draw_hand(frame, landmarks)
    if pose is not None:
        height, width = frame.shape[:2]
        point = lambda i: (int(pose[i].x * width), int(pose[i].y * height))
        for a, b in POSE_EDGES:
            cv2.line(frame, point(a), point(b), LINE_COLOR, 2)
        for i in POSE_POINTS[1:]:
            cv2.circle(frame, point(i), 4, DOT_COLOR, -1)
