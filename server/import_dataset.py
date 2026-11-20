"""Добавляет к своему датасету записи, сделанные на другом компьютере.

Другой человек присылает свою папку data/dataset (можно архивом — распакуйте). Запуск:
    uv run --group server python server/import_dataset.py путь/к/присланной/папке/dataset

Что делает:
  - копирует файлы .npz в data/dataset/<слово>/ и дописывает строки в data/dataset/index.csv;
  - пропускает записи, которые уже есть (можно запускать повторно с тем же архивом);
  - НЕ добавляет людей, чей код (p1, p2, …) уже есть в вашем датасете с другими записями —
    иначе два разных человека смешаются в одного и проверка «на новом человеке» станет нечестной.
    Если это правда тот же человек (просто записывался на другом компьютере) — добавьте --same-person.
После импорта переобучите модель: server/train.py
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
    parser = argparse.ArgumentParser(description="Импорт записей жестов с другого компьютера")
    parser.add_argument("source", type=Path, help="присланная папка dataset (в ней index.csv)")
    parser.add_argument("--same-person", action="store_true",
                        help="разрешить коды людей, которые уже есть у вас (это тот же человек)")
    args = parser.parse_args()

    src_rows = read_index(args.source)
    if not src_rows:
        print(f"В {args.source} нет index.csv или он пустой — это точно папка dataset?")
        return
    if args.source.resolve() == DATA_DIR.resolve():
        print("Это ваша же папка датасета — импортировать нечего.")
        return

    dst_rows = read_index(DATA_DIR)
    have_files = {row["file"] for row in dst_rows}
    have_people = {row["person"] for row in dst_rows}
    new_rows = [row for row in src_rows if row["file"] not in have_files]
    clash = sorted({row["person"] for row in new_rows} & have_people)
    if clash and not args.same_person:
        print(f"У вас уже есть люди с кодами {', '.join(clash)}. Если в присланных записях это ДРУГИЕ люди, "
              f"пусть они переименуют код (или запишутся заново с --person p3, p4…). "
              f"Если это те же люди — запустите с --same-person. Ничего не добавлено.")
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

    print(f"Добавлено записей: {sum(added.values())}, уже были: {len(src_rows) - len(new_rows)}"
          + (f", файлов не нашлось: {missing}" if missing else ""))
    for (person, sign), n in sorted(added.items()):
        print(f"  {person}  {sign:<14} +{n}")
    if added:
        print("Теперь переобучите модель: uv run --group server python server/train.py")


if __name__ == "__main__":
    main()
