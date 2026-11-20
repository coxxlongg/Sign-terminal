"""Из записи жеста (кадры × 150 точек, см. landmarks.py) делает один вектор признаков для модели.

Одинаково используется при обучении (train.py) и при распознавании (recognize.py) —
поэтому любые изменения здесь требуют переобучить модель.

Шаги:
  1. Нормализация: начало координат — середина плеч, единица длины — ширина плеч.
     Тогда неважно, где человек стоит в кадре и насколько он далеко от камеры.
  2. Пропуски: если рука пропала на пару кадров, берём её положение из ближайшего кадра, где она была.
  3. Ровно N_FRAMES кадров по времени: камера даёт разный FPS, а модели нужен вектор одной длины.
  4. Сжатие: средние положения по SEGMENTS отрезкам времени (порядок движения: «рука вверх» ≠ «рука вниз»)
     + по каждой точке среднее, разброс, минимум, максимум и скорость за всю запись.
     На малом датасете это работает заметно лучше, чем подавать модели все кадры подряд.
"""
import numpy as np

N_FRAMES = 30
CLIP_SECONDS = 2.0
SEGMENTS = 5
POINT_FEATURES = 42 * 2 + 7 * 2  # обе руки (x, y), 7 точек позы (x, y)
FEATURES = POINT_FEATURES * (SEGMENTS + 5) + 2  # + доля кадров, где видна левая / правая рука

_HAND = [np.arange(side * 63, side * 63 + 63).reshape(21, 3)[:, :2].ravel() for side in (0, 1)]
_POSE = np.arange(128, 149).reshape(7, 3)[:, :2].ravel()
_L_SHOULDER, _R_SHOULDER = 1, 2  # номера в 7 точках позы: нос, плечи, локти, запястья


def _reference(x: np.ndarray) -> tuple[np.ndarray, float]:
    """Середина плеч и ширина плеч по всей записи (медиана — устойчиво к дрожанию)."""
    has_pose = x[:, 149] > 0
    if not has_pose.any():
        return np.array([0.5, 0.5], np.float32), 0.25  # без позы — центр кадра, примерный масштаб
    pose = x[has_pose][:, _POSE].reshape(-1, 7, 2)
    left, right = pose[:, _L_SHOULDER], pose[:, _R_SHOULDER]
    center = np.median((left + right) / 2, axis=0)
    width = float(np.median(np.linalg.norm(left - right, axis=1)))
    return center.astype(np.float32), max(width, 0.05)


def _fill_gaps(points: np.ndarray, present: np.ndarray) -> np.ndarray:
    """Для кадров, где точек нет, копирует ближайший кадр, где они есть."""
    if present.all() or not present.any():
        return points
    idx = np.flatnonzero(present)
    nearest = idx[np.abs(np.arange(len(points))[:, None] - idx[None, :]).argmin(axis=1)]
    return points[nearest]


def clip_features(x: np.ndarray, t: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
    """Вектор FEATURES чисел для одной записи. rng — для случайных искажений при обучении."""
    if len(x) == 0:
        return np.zeros(FEATURES, np.float32)
    seq = sequence(x, t, rng)
    points, flags = seq[:, :POINT_FEATURES], seq[:, POINT_FEATURES:]
    segments = points.reshape(SEGMENTS, N_FRAMES // SEGMENTS, -1).mean(axis=1).ravel()
    speed = np.abs(np.diff(points, axis=0)).mean(axis=0)
    return np.concatenate([segments, points.mean(0), points.std(0), points.min(0), points.max(0),
                           speed, flags.mean(0)]).astype(np.float32)


def sequence(x: np.ndarray, t: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
    """Нормализованная запись: N_FRAMES кадров × (POINT_FEATURES + 2 флага рук)."""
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
    points = np.concatenate(parts + [pose], axis=1)  # кадры × 49 точек × 2
    visible = np.concatenate([np.repeat(flags[0][:, None], 21, 1), np.repeat(flags[1][:, None], 21, 1),
                              np.repeat(has_pose[:, None], 7, 1)], axis=1) > 0
    visible |= np.abs(points).sum(axis=2) > 0  # заполненные пропуски тоже считаем видимыми

    # Время: N_FRAMES моментов от начала до конца записи
    duration = float(t[-1]) if len(t) > 1 else CLIP_SECONDS
    targets = np.linspace(0, duration, N_FRAMES)
    if rng is not None:
        # Искажения: чуть быстрее/медленнее, сдвиг, масштаб, поворот — как будто другой человек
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
