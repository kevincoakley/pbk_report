"""CLI utility to compare student IDs/PIDs between two CSV files."""

import argparse
import csv
import sys
from collections.abc import Sequence
from pathlib import Path


def get_ids_from_csv(file_path: Path) -> set[str]:
    """Read the 'id' or 'pid' column from a CSV file and return a set of IDs."""
    ids: set[str] = set()
    with file_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"No columns found in {file_path}")

        lower_fieldnames = {name.lower(): name for name in reader.fieldnames if name}
        id_col = lower_fieldnames.get("id") or lower_fieldnames.get("pid")

        if id_col is None:
            raise ValueError(f"Neither 'id' nor 'pid' column found in {file_path}")

        for row in reader:
            val = row.get(id_col)
            if val:
                ids.add(val.strip())
    return ids


def compare_csv_ids(file1: Path, file2: Path) -> tuple[set[str], set[str]]:
    """Return (ids_unique_to_file1, ids_unique_to_file2)."""
    ids1 = get_ids_from_csv(file1)
    ids2 = get_ids_from_csv(file2)
    return ids1 - ids2, ids2 - ids1


def main(argv: Sequence[str] | None = None) -> int:
    """Main entry point for the pbk-check-pids CLI."""
    parser = argparse.ArgumentParser(
        prog="pbk-check-pids",
        description="Find unique IDs that exist in one CSV but not the other.",
    )
    parser.add_argument("file1", type=Path, help="Path to the first CSV file")
    parser.add_argument("file2", type=Path, help="Path to the second CSV file")

    args = parser.parse_args(argv)

    try:
        unique_to_file1, unique_to_file2 = compare_csv_ids(args.file1, args.file2)
    except FileNotFoundError as exc:
        print(f"Error: File not found {exc.filename}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if unique_to_file1:
        print(f"--- IDs unique to {args.file1} ---")
        for uid in sorted(unique_to_file1):
            print(uid)

    if unique_to_file2:
        if unique_to_file1:
            print()
        print(f"--- IDs unique to {args.file2} ---")
        for uid in sorted(unique_to_file2):
            print(uid)

    if not unique_to_file1 and not unique_to_file2:
        print("No unique IDs found. Both files contain the exact same IDs.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
