"""CSV event log: append, read, delete a dialog."""
import csv
import threading
from dataclasses import asdict, fields
from pathlib import Path

import pandas as pd

from . import config
from .events import Event

COLUMNS = [f.name for f in fields(Event)]
_lock = threading.Lock()  # writing and deleting must not happen at the same time


def _path() -> Path:
    return Path(config.LOG_PATH)


def _archive_if_old_format(path: Path) -> None:
    """If the file is from an old version (different columns), move it aside."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    if header != COLUMNS:
        path.rename(path.with_suffix(".old.csv"))


def append(event: Event) -> None:
    """Appends an event to the file. Creates the folder and header if needed."""
    path = _path()
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        _archive_if_old_format(path)
        is_new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            if is_new:
                writer.writeheader()
            writer.writerow(asdict(event))


def read_all() -> pd.DataFrame:
    """Reads the whole log (all columns as text). No file: an empty table."""
    path = _path()
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    with _lock:
        return pd.read_csv(path, dtype=str, keep_default_na=False)


def delete_dialog(dialog_id: str) -> None:
    """Deletes all rows of a dialog from the file."""
    df = read_all()
    _write(df[df.dialog_id != dialog_id])


def delete_all(keep_dialog_id: str | None = None) -> None:
    """Deletes everything except the current (active) dialog."""
    df = read_all()
    _write(df[df.dialog_id == keep_dialog_id] if keep_dialog_id else df.iloc[0:0])


def _write(df: pd.DataFrame) -> None:
    with _lock:
        df.to_csv(_path(), index=False)
