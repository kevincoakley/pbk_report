"""Tests for the pbk-report CLI and end-to-end regression parity."""

from pathlib import Path

import pytest

from pbk_report.cli import main

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_cli_csv_matches_golden_fixture(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(
        [
            "--csv",
            "--data-dir",
            str(REPO_ROOT / "data/input"),
            "--reference-dir",
            str(REPO_ROOT / "data/reference"),
        ]
    )
    assert exit_code == 0

    captured = capsys.readouterr()
    expected = (REPO_ROOT / "tests/fixtures/expected_report.csv").read_text(
        encoding="utf-8"
    )
    assert captured.out.replace("\r\n", "\n") == expected.replace("\r\n", "\n")


def test_cli_html_output_to_file(tmp_path: Path) -> None:
    out_file = tmp_path / "report.html"
    exit_code = main(
        [
            "--html",
            "--data-dir",
            str(REPO_ROOT / "data/input"),
            "--reference-dir",
            str(REPO_ROOT / "data/reference"),
            "--output",
            str(out_file),
        ]
    )
    assert exit_code == 0
    content = out_file.read_text(encoding="utf-8")
    assert content.startswith("<!DOCTYPE html>")
    assert "Alpha Index:" in content


def test_cli_csv_output_to_file(tmp_path: Path) -> None:
    out_file = tmp_path / "report.csv"
    exit_code = main(
        [
            "--csv",
            "--data-dir",
            str(REPO_ROOT / "data/input"),
            "--reference-dir",
            str(REPO_ROOT / "data/reference"),
            "--output",
            str(out_file),
        ]
    )
    assert exit_code == 0
    expected = (REPO_ROOT / "tests/fixtures/expected_report.csv").read_bytes()
    assert out_file.read_bytes() == expected


def test_cli_default_html_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(["--data-dir", str(tmp_path), "--reference-dir", str(tmp_path)])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "<!DOCTYPE html>" in captured.out


def test_cli_mutually_exclusive_flags() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--html", "--csv"])
    assert exc_info.value.code == 2
