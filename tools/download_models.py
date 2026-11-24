"""Downloads the MediaPipe models into models/ (they are not in git: large and publicly available).

Run:
    uv run --group server python tools/download_models.py
"""
import urllib.request
from pathlib import Path

MODELS = {
    "hand_landmarker.task":
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
    "pose_landmarker_lite.task":
        "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
}


def main() -> None:
    folder = Path("models")
    folder.mkdir(exist_ok=True)
    for name, url in MODELS.items():
        path = folder / name
        if path.exists() and path.stat().st_size > 0:
            print(f"already present: {path}")
            continue
        print(f"downloading {name}...")
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.rename(path)
        print(f"  done: {path} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
