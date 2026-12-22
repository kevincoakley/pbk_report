"""Tests for the pbk-check-pids CLI utility."""

from pathlib import Path

import pytest

from pbk_report.check_pids import compare_csv_ids, get_ids_from_csv, main


def test_get_ids_from_csv_supports_id_and_pid(tmp_path: Path) -> None:
    f1 = tmp_path / "one.csv"
    f2 = tmp_path / "two.csv"
    f1.write_text("id,name\n A001 ,Alice\nA002,Bob\n", encoding="utf-8")
    f2.write_text("PID,name\nA002,Bob\nA003,Carol\n", encoding="utf-8")

    assert get_ids_from_csv(f1) == {"A001", "A002"}
    assert get_ids_from_csv(f2) == {"A002", "A003"}
    assert compare_csv_ids(f1, f2) == ({"A001"}, {"A003"})


def test_get_ids_from_csv_errors(tmp_path: Path) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="No columns found"):
        get_ids_from_csv(empty)

    no_id = tmp_path / "no_id.csv"
    no_id.write_text("name,email\nAlice,a@example.com\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Neither 'id' nor 'pid'"):
        get_ids_from_csv(no_id)


def test_main_prints_differences(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    f1 = tmp_path / "f1.csv"
    f2 = tmp_path / "f2.csv"
    f1.write_text("id\nA1\nA2\n", encoding="utf-8")
    f2.write_text("pid\nA2\nA3\n", encoding="utf-8")

    assert main([str(f1), str(f2)]) == 0
    out = capsys.readouterr().out
    assert "A1" in out
    assert "A3" in out


def test_main_identical_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    f1 = tmp_path / "f1.csv"
    f2 = tmp_path / "f2.csv"
    f1.write_text("id\nA1\n", encoding="utf-8")
    f2.write_text("pid\nA1\n", encoding="utf-8")

    assert main([str(f1), str(f2)]) == 0
    assert "No unique IDs found" in capsys.readouterr().out


def test_main_missing_file_returns_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    f1 = tmp_path / "missing.csv"
    f2 = tmp_path / "also_missing.csv"

    assert main([str(f1), str(f2)]) == 1
    assert "File not found" in capsys.readouterr().err
