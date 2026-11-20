"""Вкладка «История»: список диалогов, переписка, статистика (из журнала CSV)."""
from datetime import date

import pandas as pd

from .events import Event, to_view


def list_dialogs(df: pd.DataFrame) -> list[dict]:
    """Краткая сводка по каждому диалогу, новые сверху."""
    result = []
    for dialog_id, rows in df.groupby("dialog_id", sort=False):
        if not dialog_id:
            continue
        visitor = rows[rows.direction == "visitor"]
        result.append({
            "id": dialog_id,
            "start": rows.ts.iloc[0],
            "end": rows.ts.iloc[-1],
            "visitorCount": len(visitor),
            "staffCount": int((rows.direction == "staff").sum()),
            "help": bool((rows.kind == "help").any()),
            "preview": ", ".join(visitor.text.head(3)),
        })
    return result[::-1]


def get_dialog(df: pd.DataFrame, dialog_id: str) -> list[dict]:
    """Вся переписка одного диалога."""
    rows = df[df.dialog_id == dialog_id]
    events = [Event(**{**r, "confidence": r["confidence"] or None}) for r in rows.to_dict("records")]
    return [to_view(e, i) for i, e in enumerate(events)]


def stats(df: pd.DataFrame) -> dict:
    """Метрики и топ жестов."""
    today = date.today().isoformat()
    gestures = df[df.kind.isin(["gesture", "help"])]
    today_dialogs = df[df.ts.str.startswith(today)].dialog_id.nunique()
    top = gestures.text.value_counts().head(8)
    return {
        "visitor": int((df.direction == "visitor").sum()),
        "staff": int((df.direction == "staff").sum()),
        "help": int((df.kind == "help").sum()),
        "today": int(today_dialogs),
        "topGestures": [{"word": w, "count": int(c)} for w, c in top.items()],
    }
