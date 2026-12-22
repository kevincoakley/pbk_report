"""Tests for CSV loading and DataStore indexing."""

from pathlib import Path
from unittest.mock import patch

import pytest

from pbk_report.loaders import DataStore, read_csv_rows


def test_read_csv_rows_missing_file(tmp_path: Path) -> None:
    assert read_csv_rows(tmp_path / "does_not_exist.csv") is None


def test_read_csv_rows_empty_file(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    assert read_csv_rows(empty_file) == []


def test_read_csv_rows_skips_bad_lines_and_fills_missing(tmp_path: Path) -> None:
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "a,b,c\n1,2,3\n4,5\n6,7,8,extra\n",
        encoding="utf-8",
    )
    rows = read_csv_rows(csv_file)
    assert rows == [
        {"a": "1", "b": "2", "c": "3"},
        {"a": "4", "b": "5", "c": ""},
    ]


def test_read_csv_rows_os_error_writes_to_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_file = tmp_path / "unreadable.csv"
    csv_file.write_text("a\n1\n", encoding="utf-8")

    with patch.object(Path, "open", side_effect=OSError("permission denied")):
        result = read_csv_rows(csv_file)

    assert result is None
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error reading" in captured.err


def test_datastore_reference_dir_and_fallback(tmp_path: Path) -> None:
    data_dir = tmp_path / "input"
    ref_dir = tmp_path / "reference"
    data_dir.mkdir()
    ref_dir.mkdir()

    (ref_dir / "colleges.csv").write_text(
        "college_code,college_name\nRE,Revelle\n", encoding="utf-8"
    )
    (data_dir / "country_codes.csv").write_text(
        "country_code,country_name,include_city\nCA,Canada,Y\n", encoding="utf-8"
    )

    store = DataStore(data_dir=data_dir, reference_dir=ref_dir)
    assert store.get_college_lookup() == {"RE": "Revelle"}
    assert store.get_country_lookup() == {
        "CA": {"name": "Canada", "include_city": True}
    }


def test_datastore_missing_lookups_return_empty(tmp_path: Path) -> None:
    store = DataStore(data_dir=tmp_path)
    assert store.get_college_lookup() == {}
    assert store.get_country_lookup() == {}
    assert store.get_student_records("pbk_screening_classes.csv", "123") == []
