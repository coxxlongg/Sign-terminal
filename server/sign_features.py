"""Turns one sign recording (frames × 150 numbers, see landmarks.py) into a single feature vector.

Used the same way in training (train.py) and in recognition (recognize.py),
so any change here requires retraining the model.

Steps:
  1. Normalization: the origin is the midpoint between the shoulders, the unit is the shoulder width.
     Then it does not matter where the person stands in the frame or how far from the camera.
  2. Gaps: if a hand disappears for a few frames, take its position from the nearest frame where it was seen.
  3. Exactly N_FRAMES frames in time: the camera FPS varies, but the model needs a fixed-length vector.
  4. Compression: mean positions over SEGMENTS time segments (movement order: "hand up" != "hand down")
     + for every point the mean, spread, minimum, maximum and speed over the whole clip.
     On a small dataset this works noticeably better than feeding the model every frame.
"""
import numpy as np

N_FRAMES = 30
CLIP_SECONDS = 2.0
SEGMENTS = 5
POINT_FEATURES = 42 * 2 + 7 * 2  # both hands (x, y), 7 pose points (x, y)
FEATURES = POINT_FEATURES * (SEGMENTS + 5) + 2  # + share of frames where the left / right hand is visible

_HAND = [np.arange(side * 63, side * 63 + 63).reshape(21, 3)[:, :2].ravel() for side in (0, 1)]
_POSE = np.arange(128, 149).reshape(7, 3)[:, :2].ravel()
_L_SHOULDER, _R_SHOULDER = 1, 2  # indices among the 7 pose points: nose, shoulders, elbows, wrists


def _reference(x: np.ndarray) -> tuple[np.ndarray, float]:
    """Shoulder midpoint and shoulder width over the whole clip (median is robust to jitter)."""
    has_pose = x[:, 149] > 0
    if not has_pose.any():
        return np.array([0.5, 0.5], np.float32), 0.25  # no pose: frame center and a rough scale
    pose = x[has_pose][:, _POSE].reshape(-1, 7, 2)
    left, right = pose[:, _L_SHOULDER], pose[:, _R_SHOULDER]
    center = np.median((left + right) / 2, axis=0)
    width = float(np.median(np.linalg.norm(left - right, axis=1)))
    return center.astype(np.float32), max(width, 0.05)


def _fill_gaps(points: np.ndarray, present: np.ndarray) -> np.ndarray:
    """For frames without points, copies the nearest frame that has them."""
    if present.all() or not present.any():
        return points
    idx = np.flatnonzero(present)
    nearest = idx[np.abs(np.arange(len(points))[:, None] - idx[None, :]).argmin(axis=1)]
    return points[nearest]


def clip_features(x: np.ndarray, t: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
    """A vector of FEATURES numbers for one clip. rng enables random distortions for training."""
    if len(x) == 0:
        return np.zeros(FEATURES, np.float32)
    seq = sequence(x, t, rng)
    points, flags = seq[:, :POINT_FEATURES], seq[:, POINT_FEATURES:]
    segments = points.reshape(SEGMENTS, N_FRAMES // SEGMENTS, -1).mean(axis=1).ravel()
    speed = np.abs(np.diff(points, axis=0)).mean(axis=0)
    return np.concatenate([segments, points.mean(0), points.std(0), points.min(0), points.max(0),
                           speed, flags.mean(0)]).astype(np.float32)


def sequence(x: np.ndarray, t: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
    """Normalized clip: N_FRAMES frames × (POINT_FEATURES + 2 hand flags)."""
    x = np.asarray(x, np.float32)
    t = np.asarray(t, np.float32)
    center, scale = _reference(x)

    parts, flags = [], []
    for side in (0, 1):
        present = x[:, 126 + side] > 0
        points = (x[:, _HAND[side]].reshape(-1, 21, 2) - center) / scale
        points = _fill_gaps(points, present)
        if not present.any():
            points = np.zeros_like(points)
        parts.append(points)
        flags.append(present.astype(np.float32))
    has_pose = x[:, 149] > 0
    pose = _fill_gaps((x[:, _POSE].reshape(-1, 7, 2) - center) / scale, has_pose)
    if not has_pose.any():
        pose = np.zeros_like(pose)
    points = np.concatenate(parts + [pose], axis=1)  # frames × 49 points × 2
    visible = np.concatenate([np.repeat(flags[0][:, None], 21, 1), np.repeat(flags[1][:, None], 21, 1),
                              np.repeat(has_pose[:, None], 7, 1)], axis=1) > 0
    visible |= np.abs(points).sum(axis=2) > 0  # filled gaps also count as visible

    # Time: N_FRAMES moments from the start to the end of the clip
    duration = float(t[-1]) if len(t) > 1 else CLIP_SECONDS
    targets = np.linspace(0, duration, N_FRAMES)
    if rng is not None:
        # Distortions: slightly faster/slower, shift, scale, rotation, as if it were another person
        stretch = rng.uniform(0.85, 1.15)
        targets = np.clip(targets * stretch + rng.uniform(-0.1, 0.1) * duration, 0, duration)
        angle = np.deg2rad(rng.uniform(-10, 10))
        rot = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]], np.float32)
        points = points @ rot.T * rng.uniform(0.9, 1.1) + rng.uniform(-0.15, 0.15, 2)
        points = points + rng.normal(0, 0.01, points.shape)
        points[~visible] = 0
    frame_idx = np.abs(t[:, None] - targets[None, :]).argmin(axis=0)

    return np.concatenate([points[frame_idx].reshape(N_FRAMES, -1),
                           flags[0][frame_idx, None], flags[1][frame_idx, None]], axis=1).astype(np.float32)
