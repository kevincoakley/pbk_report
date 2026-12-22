"""Tests for the pbk-scan-data student PII scanner."""

from pathlib import Path

import pytest

from pbk_report.scan_student_data import (
    main,
    redact,
    scan_bytes,
    scan_path,
    scan_text,
)


def test_redact_masks_values() -> None:
    assert redact("A0000001") == "A0*****1"
    assert redact("student" + "@ucsd.edu") == "st***@ucsd.edu"
    assert redact("abcd") == "****"


def test_synthetic_data_passes_cleanly() -> None:
    csv_text = (
        "Full Name,PID,Email(UCSD),Permanent Mailing Addresss Line 1,Permanent Phone Number\n"
        "First0 M0 Last0,A0000000,first0last0@ucsd.edu,0 Main St,(858) 555-1000\n"
        "First99 Last99,A0000099,first99last99@ucsd.edu,99 Main St,(858) 555-1099\n"
    )
    assert scan_text("pbk_screening.csv", csv_text) == []


def test_allowed_test_placeholders_pass() -> None:
    text = (
        "emails: jdoe@ucsd.edu jsmith@ucsd.edu test@ucsd.edu user@example.com\n"
        "phone: (858) 555-0199\n"
    )
    assert scan_text("tests/sample.py", text) == []


def test_detects_real_pid_email_phone_ssn() -> None:
    real_pid = f"A{16422824}"
    real_email = "real.student" + "@gmail.com"
    real_phone = "(858) " + "234-5678"
    real_ssn = "123-" + "45-6789"

    text = f"{real_pid},{real_email},{real_phone},{real_ssn}\n"
    findings = scan_text("export.csv", text)
    categories = {f.category for f in findings}

    assert categories == {
        "non-synthetic PID",
        "non-synthetic email",
        "non-synthetic phone",
        "SSN pattern",
    }
    # Ensure raw values are redacted in findings
    for finding in findings:
        assert real_pid not in finding.redacted_sample
        assert real_email not in finding.redacted_sample
        assert real_phone not in finding.redacted_sample
        assert real_ssn not in finding.redacted_sample


def test_detects_sensitive_csv_headers_and_non_synthetic_name_address() -> None:
    csv_text = (
        "Full Name,ssn,birth_dt,Permanent Mailing Addresss Line 1\n"
        "Alice Realperson,,,4250 Regents Rd\n"
    )
    findings = scan_text("real_export.csv", csv_text)
    categories = [f.category for f in findings]

    assert categories.count("sensitive CSV header") == 2
    assert "non-synthetic student name" in categories
    assert "non-synthetic mailing address" in categories


def test_binary_bytes_are_skipped() -> None:
    real_pid = f"A{16422824}".encode()
    assert scan_bytes("file.bin", b"\x00\x01\x02" + real_pid) == []


def test_scan_path_skips_ignored_dirs_and_files(tmp_path: Path) -> None:
    real_pid = f"A{16422824}"
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "leak.txt").write_text(real_pid, encoding="utf-8")
    (tmp_path / "uv.lock").write_text(real_pid, encoding="utf-8")
    (tmp_path / "clean.txt").write_text("A0000001\n", encoding="utf-8")

    assert scan_path(tmp_path) == []


def test_main_clean_and_dirty_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clean_file = tmp_path / "clean.csv"
    clean_file.write_text("id\nA0000001\n", encoding="utf-8")
    assert main([str(clean_file)]) == 0
    assert "OK:" in capsys.readouterr().out

    dirty_file = tmp_path / "dirty.csv"
    dirty_file.write_text(f"id\nA{16422824}\n", encoding="utf-8")
    assert main([str(dirty_file)]) == 1
    err = capsys.readouterr().err
    assert "Potential real student data detected" in err
    assert "non-synthetic PID" in err


def test_main_missing_path_returns_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(tmp_path / "does_not_exist.csv")]) == 2
    assert "Error:" in capsys.readouterr().err


def test_gitignore_flag_skips_ignored_files_and_dirs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    real_pid = f"A{16422824}"
    (tmp_path / ".gitignore").write_text("output.csv\nprivate/\n", encoding="utf-8")
    (tmp_path / "output.csv").write_text(f"id\n{real_pid}\n", encoding="utf-8")
    (tmp_path / "private").mkdir()
    (tmp_path / "private" / "real.csv").write_text(
        f"id\n{real_pid}\n", encoding="utf-8"
    )
    (tmp_path / "tracked.csv").write_text("id\nA0000001\n", encoding="utf-8")

    # Without --gitignore, both files are flagged
    assert main([str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "output.csv" in err
    assert "private/real.csv" in err

    # With --gitignore, ignored files and directories are skipped
    assert main(["--gitignore", str(tmp_path)]) == 0
    assert "OK:" in capsys.readouterr().out


def test_gitignore_flag_inside_git_repo(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    real_pid = f"A{16422824}"
    (tmp_path / ".gitignore").write_text("*.secret\nignored_dir/\n", encoding="utf-8")
    (tmp_path / "data.secret").write_text(f"{real_pid}\n", encoding="utf-8")
    (tmp_path / "ignored_dir").mkdir()
    (tmp_path / "ignored_dir" / "leak.csv").write_text(
        f"id\n{real_pid}\n", encoding="utf-8"
    )
    (tmp_path / "kept.csv").write_text("id\nA0000001\n", encoding="utf-8")

    assert len(scan_path(tmp_path, respect_gitignore=False)) == 2
    assert scan_path(tmp_path, respect_gitignore=True) == []
