"""Command-line interface for generating PBK screening reports."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pbk_report.classifier import build_binned_students
from pbk_report.loaders import DataStore
from pbk_report.render import render_html, write_csv


def _default_data_dir() -> Path:
    """Return the default student input directory."""
    candidate = Path("data/input")
    if candidate.is_dir():
        return candidate
    return Path.cwd()


def _default_reference_dir() -> Path | None:
    """Return the default reference CSV directory if it exists."""
    candidate = Path("data/reference")
    if candidate.is_dir():
        return candidate
    return None


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for pbk-report."""
    parser = argparse.ArgumentParser(
        prog="pbk-report",
        description="Generate Phi Beta Kappa (PBK) student screening reports.",
    )
    format_group = parser.add_mutually_exclusive_group()
    format_group.add_argument(
        "--html",
        action="store_true",
        help="Output HTML report (default).",
    )
    format_group.add_argument(
        "--csv",
        action="store_true",
        help="Output CSV summary report.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Directory containing student screening CSV files (default: data/input or cwd).",
    )
    parser.add_argument(
        "--reference-dir",
        type=Path,
        default=None,
        help=(
            "Directory containing reference CSVs (colleges.csv, country_codes.csv, "
            "coursecrit.csv). Defaults to data/reference if present, falling back to --data-dir."
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Write report to a file path instead of stdout.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the PBK report generator CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    data_dir = args.data_dir if args.data_dir is not None else _default_data_dir()
    reference_dir = (
        args.reference_dir
        if args.reference_dir is not None
        else _default_reference_dir()
    )

    store = DataStore(data_dir=data_dir, reference_dir=reference_dir)
    students = build_binned_students(store)

    if args.csv:
        if args.output is not None:
            with args.output.open("w", encoding="utf-8", newline="") as f:
                write_csv(students, f)
        else:
            write_csv(students, sys.stdout)
    else:
        html_output = render_html(students)
        if args.output is not None:
            args.output.write_text(html_output + "\n", encoding="utf-8")
        else:
            print(html_output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
