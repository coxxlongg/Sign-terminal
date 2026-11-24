"""Trains the dynamic sign model on recordings made with record_dataset.py.

Run:
    uv run --group server python server/train.py

What it does:
  1. Reads data/dataset/index.csv and the .npz recordings.
  2. Evaluation: with 2+ people it trains without one person and tests on them (an honest estimate of
     "will the model recognize a sign from a new visitor"). With a single person it splits their
     recordings into 5 folds; that estimate is inflated.
  3. Trains the final model on all recordings and saves it to models/sign_model.joblib.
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
AUGMENT = 10  # distorted copies of each recording added during training


def load_dataset(data_dir: Path):
    with open(data_dir / "index.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    clips, labels, people = [], [], []
    for row in rows:
        path = data_dir / row["file"]
        if not path.exists():
            print(f"  missing file {row['file']}, skipping")
            continue
        data = np.load(path)
        clips.append((data["x"], data["t"]))
        labels.append(row["sign"])
        people.append(row["person"])
    return clips, np.array(labels), np.array(people)


def make_model():
    # A forest of decision trees: on tens of recordings per word it is more reliable than a neural network
    # and needs no tuning. With thousands of recordings, try a GRU on sign_features.sequence().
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
    print(" " * width + "  ".join(f"{names[c][:10]:>10}" for c in classes) + "   <- predicted")
    for c, row in zip(classes, matrix):
        print(f"{names[c]:<{width}}" + "  ".join(f"{n:>10}" for n in row))


def evaluate(clips, labels, people, names):
    classes = [sid for sid, _, _ in SIGNS if sid in set(labels)]
    persons = sorted(set(people))
    if len(persons) >= 2:
        for c in classes:
            who = sorted(set(people[labels == c]))
            if len(who) < 2:
                print(f"WARNING: {c} ({names.get(c, c)}) is recorded only by {who[0]}, so it cannot be tested "
                      f"on a new person and is left out of the evaluation. Record it with other people.")
        print(f"Testing on an unseen person: train without one of {len(persons)} people, test on them")
        splits = [(np.flatnonzero(people != p), np.flatnonzero(people == p), p) for p in persons]
    else:
        print("Only one person: splitting their recordings into 5 folds (the score is INFLATED: the model has seen this person).")
        folds = min(5, min(Counter(labels).values()))
        cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=0)
        splits = [(tr, te, f"fold {k + 1}") for k, (tr, te) in enumerate(cv.split(np.zeros(len(labels)), labels))]

    true, pred = [], []
    for train_idx, test_idx, name in splits:
        # Test only words the model has seen from other people; otherwise the error is guaranteed
        known = set(labels[train_idx])
        skipped = int(sum(labels[i] not in known for i in test_idx))
        test_idx = np.array([i for i in test_idx if labels[i] in known], dtype=int)
        note = f"  (skipped {skipped}: these words are not recorded by other people)" if skipped else ""
        if len(test_idx) == 0:
            print(f"  {name}: nothing to test{note}")
            continue
        model = fit([clips[i] for i in train_idx], labels[train_idx])
        X_test, _ = features([clips[i] for i in test_idx], labels[test_idx], augment=0)
        p = model.predict(X_test)
        print(f"  {name}: {accuracy_score(labels[test_idx], p):.0%} correct of {len(test_idx)}{note}")
        true.extend(labels[test_idx])
        pred.extend(p)

    print(f"\nOverall correct: {accuracy_score(true, pred):.0%}\n")
    print_confusion(true, pred, [c for c in classes if c in set(true)], names)
    errors = [(names[a], names[b]) for a, b in zip(true, pred) if a != b]
    if errors:
        print("\nErrors (true -> predicted):")
        for (a, b), n in Counter(errors).most_common():
            print(f"  {a} -> {b}: {n}")


def main():
    parser = argparse.ArgumentParser(description="Train the sign model")
    parser.add_argument("--no-eval", action="store_true", help="train the final model right away, without evaluation")
    args = parser.parse_args()

    names = {sid: name for sid, name, _ in SIGNS}
    clips, labels, people = load_dataset(DATA_DIR)
    print(f"Recordings: {len(clips)}, people: {len(set(people))}")
    for sid, n in Counter(labels).most_common():
        print(f"  {names.get(sid, sid):<15} {n}")
    if len(set(labels)) < 2:
        print("At least 2 words are needed (for example, none and one word).")
        return
    print()

    if not args.no_eval:
        evaluate(clips, labels, people, names)

    model = fit(clips, labels)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({"model": model, "names": {c: names.get(c, c) for c in model.classes_},
                 "n_frames": N_FRAMES, "clip_seconds": CLIP_SECONDS}, MODEL_PATH)
    print(f"\nModel saved: {MODEL_PATH}  (words: {', '.join(names.get(c, c) for c in model.classes_)})")


if __name__ == "__main__":
    main()
