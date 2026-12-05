#!/usr/bin/env python3
"""Move uploaded media files referenced in a CSV into an 'uploaded' subfolder.

Usage:
    python yt_move_uploaded_data.py data.csv
    python yt_move_uploaded_data.py data.csv --dry-run
    python yt_move_uploaded_data.py data.csv --dest somewhere/else
"""
from pathlib import Path
import argparse
import csv
import shutil
import sys

FILE_COLUMNS = [
    "File Path",
    "Description Source",
    "Thumbnail Source",
    "Subtitle Source",
]

IGNORE_VALUES = {"", "none", "no thumbnail found"}


def is_uploaded(row: dict) -> bool:
    result = (row.get("Upload result") or "").strip().lower()
    link = (row.get("Video link") or "").strip()
    if result.startswith("upload failed"):
        return False
    return result.startswith("scheduled") or link.startswith("http")


def main() -> None:
    ap = argparse.ArgumentParser(description="Move uploaded files listed in a CSV into an 'uploaded' subfolder.")
    ap.add_argument("csv", nargs="?", default=Path("upload.csv"), type=Path,
                    help="Path to the CSV (default: ./upload.csv)")
    ap.add_argument("--dry-run", action="store_true",
                    help="Preview what would move without touching anything")
    ap.add_argument("--dest", type=Path, default=None,
                    help="Destination folder (default: '<csv dir>/uploaded')")
    args = ap.parse_args()

    csv_path = args.csv.resolve()
    if not csv_path.exists():
        sys.exit(f"CSV not found: {csv_path}")

    base = csv_path.parent
    dest = (args.dest or (base / "uploaded")).resolve()
    if not args.dry_run:
        dest.mkdir(parents=True, exist_ok=True)

    moved = 0
    skipped_existing = 0
    missing = 0
    not_uploaded = 0

    with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
        for row_num, row in enumerate(csv.DictReader(f), start=2):
            if not is_uploaded(row):
                not_uploaded += 1
                continue
            for column in FILE_COLUMNS:
                raw = (row.get(column) or "").strip()
                if raw.lower() in IGNORE_VALUES:
                    continue
                src = Path(raw)
                if not src.is_absolute():
                    src = base / src
                if not src.exists():
                    print(f"missing: {src.name}")
                    missing += 1
                    continue
                dst = dest / src.name
                if dst.exists():
                    print(f"skip (exists): {src.name}")
                    skipped_existing += 1
                    continue
                prefix = "[DRY RUN] " if args.dry_run else ""
                print(f"{prefix}move: {src.name}")
                if not args.dry_run:
                    shutil.move(str(src), str(dst))
                moved += 1

    verb = "Would move" if args.dry_run else "Moved"
    print()
    print(f"{verb} {moved} file(s) -> {dest}")
    print(f"Skipped (already in dest): {skipped_existing}")
    print(f"Missing files:             {missing}")
    print(f"Rows not uploaded (skipped): {not_uploaded}")


if __name__ == "__main__":
    main()