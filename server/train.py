"""Обучение модели жестов с движением на записях из record_dataset.py.

Запуск:
    uv run --group server python server/train.py

Что делает:
  1. Читает data/dataset/index.csv и записи .npz.
  2. Проверка: если людей ≥ 2 — учит без одного человека и проверяет на нём (честная оценка:
     «узнает ли модель жест у нового посетителя»). Если человек один — делит его записи на 5 частей,
     эта оценка завышена.
  3. Учит итоговую модель на всех записях и сохраняет в models/sign_model.joblib.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import StratifiedKFold

from sign_features import CLIP_SECONDS, N_FRAMES, clip_features
from signs import SIGNS

DATA_DIR = Path("data/dataset")
MODEL_PATH = Path("models/sign_model.joblib")
AUGMENT = 10  # сколько искажённых копий каждой записи добавлять при обучении


def load_dataset(data_dir: Path):
    with open(data_dir / "index.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    clips, labels, people = [], [], []
    for row in rows:
        path = data_dir / row["file"]
        if not path.exists():
            print(f"  нет файла {row['file']} — пропускаю")
            continue
        data = np.load(path)
        clips.append((data["x"], data["t"]))
        labels.append(row["sign"])
        people.append(row["person"])
    return clips, np.array(labels), np.array(people)


def make_model():
    # Лес решающих деревьев: на десятках записей надёжнее нейросети и не требует подбора настроек.
    # Когда записей станет много (тысячи) — можно попробовать GRU по sign_features.sequence().
    return ExtraTreesClassifier(n_estimators=400, class_weight="balanced", random_state=0, n_jobs=-1)


def features(clips, labels, augment: int, seed: int = 0):
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for (x, t), y in zip(clips, labels):
        xs.append(clip_features(x, t))
        ys.append(y)
        for _ in range(augment):
            xs.append(clip_features(x, t, rng))
            ys.append(y)
    return np.stack(xs), np.array(ys)


def fit(clips, labels):
    X, y = features(clips, labels, AUGMENT)
    return make_model().fit(X, y)


def print_confusion(true, pred, classes, names):
    matrix = confusion_matrix(true, pred, labels=classes)
    width = max(len(names[c]) for c in classes) + 2
    print(" " * width + "  ".join(f"{names[c][:10]:>10}" for c in classes) + "   ← что сказала модель")
    for c, row in zip(classes, matrix):
        print(f"{names[c]:<{width}}" + "  ".join(f"{n:>10}" for n in row))


def evaluate(clips, labels, people, names):
    classes = [sid for sid, _, _ in SIGNS if sid in set(labels)]
    persons = sorted(set(people))
    if len(persons) >= 2:
        for c in classes:
            who = sorted(set(people[labels == c]))
            if len(who) < 2:
                print(f"ВНИМАНИЕ: «{names.get(c, c)}» записано только у {who[0]} — проверить на новом человеке "
                      f"нельзя, в проверку не входит. Запишите его у других людей.")
        print(f"Проверка на новом человеке: учу без одного из {len(persons)}, проверяю на нём")
        splits = [(np.flatnonzero(people != p), np.flatnonzero(people == p), p) for p in persons]
    else:
        print("Человек один — делю его записи на 5 частей (оценка ЗАВЫШЕНА: модель видела этого человека).")
        folds = min(5, min(Counter(labels).values()))
        cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=0)
        splits = [(tr, te, f"часть {k + 1}") for k, (tr, te) in enumerate(cv.split(np.zeros(len(labels)), labels))]

    true, pred = [], []
    for train_idx, test_idx, name in splits:
        # Проверяем только слова, которые модель видела у других людей — иначе ошибка «по определению»
        known = set(labels[train_idx])
        skipped = int(sum(labels[i] not in known for i in test_idx))
        test_idx = np.array([i for i in test_idx if labels[i] in known], dtype=int)
        note = f"  (пропущено {skipped}: этих слов нет у других людей)" if skipped else ""
        if len(test_idx) == 0:
            print(f"  {name}: проверить нечего{note}")
            continue
        model = fit([clips[i] for i in train_idx], labels[train_idx])
        X_test, _ = features([clips[i] for i in test_idx], labels[test_idx], augment=0)
        p = model.predict(X_test)
        print(f"  {name}: {accuracy_score(labels[test_idx], p):.0%} верно из {len(test_idx)}{note}")
        true.extend(labels[test_idx])
        pred.extend(p)

    print(f"\nВсего верно: {accuracy_score(true, pred):.0%}\n")
    print_confusion(true, pred, [c for c in classes if c in set(true)], names)
    errors = [(names[a], names[b]) for a, b in zip(true, pred) if a != b]
    if errors:
        print("\nОшибки (было → модель сказала):")
        for (a, b), n in Counter(errors).most_common():
            print(f"  {a} → {b}: {n}")


def main():
    parser = argparse.ArgumentParser(description="Обучение модели жестов")
    parser.add_argument("--no-eval", action="store_true", help="сразу учить итоговую модель, без проверки")
    args = parser.parse_args()

    names = {sid: name for sid, name, _ in SIGNS}
    clips, labels, people = load_dataset(DATA_DIR)
    print(f"Записей: {len(clips)}, людей: {len(set(people))}")
    for sid, n in Counter(labels).most_common():
        print(f"  {names.get(sid, sid):<15} {n}")
    if len(set(labels)) < 2:
        print("Нужно минимум 2 слова (например, «НЕТ ЖЕСТА» и одно слово).")
        return
    print()

    if not args.no_eval:
        evaluate(clips, labels, people, names)

    model = fit(clips, labels)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({"model": model, "names": {c: names.get(c, c) for c in model.classes_},
                 "n_frames": N_FRAMES, "clip_seconds": CLIP_SECONDS}, MODEL_PATH)
    print(f"\nМодель сохранена: {MODEL_PATH}  (слова: {', '.join(names.get(c, c) for c in model.classes_)})")


if __name__ == "__main__":
    main()
