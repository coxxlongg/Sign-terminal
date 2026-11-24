"""Adds recordings made on another computer to your dataset.

Someone sends their data/dataset folder (a zip is fine, unzip it). Run:
    uv run --group server python server/import_dataset.py path/to/received/dataset

What it does:
  - copies the .npz files into data/dataset/<word>/ and appends rows to data/dataset/index.csv;
  - skips recordings you already have (safe to run again with the same archive);
  - does NOT add people whose code (p1, p2, ...) already exists in your dataset with other recordings,
    otherwise two different people would merge into one and "unseen person" testing would be unfair.
    If it really is the same person (who recorded on another computer), add --same-person.
Retrain the model after importing: server/train.py
"""
import argparse
import csv
import shutil
from collections import Counter
from pathlib import Path

from record_dataset import DATA_DIR, INDEX_FIELDS


def read_index(folder: Path) -> list[dict]:
    index = folder / "index.csv"
    if not index.exists():
        return []
    with open(index, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    parser = argparse.ArgumentParser(description="Import sign recordings from another computer")
    parser.add_argument("source", type=Path, help="the received dataset folder (contains index.csv)")
    parser.add_argument("--same-person", action="store_true",
                        help="allow person codes you already have (it is the same person)")
    args = parser.parse_args()

    src_rows = read_index(args.source)
    if not src_rows:
        print(f"{args.source} has no index.csv or it is empty. Is this really a dataset folder?")
        return
    if args.source.resolve() == DATA_DIR.resolve():
        print("This is your own dataset folder, nothing to import.")
        return

    dst_rows = read_index(DATA_DIR)
    have_files = {row["file"] for row in dst_rows}
    have_people = {row["person"] for row in dst_rows}
    new_rows = [row for row in src_rows if row["file"] not in have_files]
    clash = sorted({row["person"] for row in new_rows} & have_people)
    if clash and not args.same_person:
        print(f"You already have people with codes {', '.join(clash)}. If the received recordings are from "
              f"DIFFERENT people, they need another code (or re-record with --person p4, p5, ...). "
              f"If they are the same people, run with --same-person. Nothing was added.")
        return

    added, missing = Counter(), 0
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    index = DATA_DIR / "index.csv"
    is_new = not index.exists()
    with open(index, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=INDEX_FIELDS, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        for row in new_rows:
            src = args.source / row["file"]
            if not src.exists():
                missing += 1
                continue
            dst = DATA_DIR / row["file"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            writer.writerow(row)
            added[(row["person"], row["sign"])] += 1

    print(f"Added recordings: {sum(added.values())}, already present: {len(src_rows) - len(new_rows)}"
          + (f", files not found: {missing}" if missing else ""))
    for (person, sign), n in sorted(added.items()):
        print(f"  {person}  {sign:<14} +{n}")
    if added:
        print("Now retrain the model: uv run --group server python server/train.py")


if __name__ == "__main__":
    main()
