"""Журнал событий в CSV: дописать, прочитать, удалить диалог."""
import csv
import threading
from dataclasses import asdict, fields
from pathlib import Path

import pandas as pd

from . import config
from .events import Event

COLUMNS = [f.name for f in fields(Event)]
_lock = threading.Lock()  # запись и удаление не должны идти одновременно


def _path() -> Path:
    return Path(config.LOG_PATH)


def _archive_if_old_format(path: Path) -> None:
    """Если файл от старой версии (другие колонки), откладываем его в сторону."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    if header != COLUMNS:
        path.rename(path.with_suffix(".old.csv"))


def append(event: Event) -> None:
    """Дописывает событие в конец файла. Папку и заголовок создаёт сам."""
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
    """Читает весь журнал (все колонки как текст). Нет файла: пустая таблица."""
    path = _path()
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    with _lock:
        return pd.read_csv(path, dtype=str, keep_default_na=False)


def delete_dialog(dialog_id: str) -> None:
    """Удаляет все строки диалога из файла."""
    df = read_all()
    _write(df[df.dialog_id != dialog_id])


def delete_all(keep_dialog_id: str | None = None) -> None:
    """Удаляет всё, кроме текущего (активного) диалога."""
    df = read_all()
    _write(df[df.dialog_id == keep_dialog_id] if keep_dialog_id else df.iloc[0:0])


def _write(df: pd.DataFrame) -> None:
    with _lock:
        df.to_csv(_path(), index=False)
