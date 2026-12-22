"""Scan repository or staged files for real (non-synthetic) student data."""

from __future__ import annotations

import argparse
import csv
import fnmatch
import io
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "htmlcov",
        "dist",
        "build",
    }
)

SKIP_FILES: frozenset[str] = frozenset(
    {
        "uv.lock",
        ".DS_Store",
        ".coverage",
    }
)

BINARY_SUFFIXES: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".ico",
        ".pdf",
        ".zip",
        ".gz",
        ".tar",
        ".whl",
        ".so",
        ".dylib",
    }
)

SENSITIVE_CSV_HEADERS: frozenset[str] = frozenset(
    {
        "ssn",
        "social_security",
        "social_security_number",
        "birth_dt",
        "dob",
        "date_of_birth",
        "birthdate",
    }
)

PID_RE = re.compile(r"\bA\d{7,9}\b")
SYNTHETIC_PID_RE = re.compile(r"^A00000\d\d$")

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SYNTHETIC_EMAIL_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"^first\d+last\d+@ucsd\.edu$", re.IGNORECASE),
    re.compile(r"^(?:jdoe|jsmith|test)@ucsd\.edu$", re.IGNORECASE),
    re.compile(r"^[^@]+@example\.(?:com|org|net)$", re.IGNORECASE),
)

PHONE_RE = re.compile(r"(?<!\d)(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\d)")
SYNTHETIC_PHONE_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\(858\) 555-10\d\d$"),
    re.compile(r"^(?:\(\d{3}\)|\d{3})[-.\s]555[-.\s]\d{4}$"),
)

SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")

SYNTHETIC_FULL_NAME_RE = re.compile(
    r"^(?:First\d+(?: M\d+)? Last\d+|John Doe|Jane Smith)$"
)
SYNTHETIC_ADDRESS_RE = re.compile(r"^\d+ Main St$")


@dataclass(frozen=True)
class Finding:
    """A single potential real student data match."""

    path: str
    line: int
    category: str
    redacted_sample: str


def redact(value: str) -> str:
    """Mask a matched string so scanner output never prints raw PII."""
    if "@" in value:
        local, domain = value.split("@", 1)
        prefix = local[:2] if len(local) > 2 else local[:1]
        return f"{prefix}***@{domain}"
    if len(value) <= 4:
        return "*" * len(value)
    return f"{value[:2]}{'*' * (len(value) - 3)}{value[-1]}"


def _is_allowed_email(email: str) -> bool:
    return any(pattern.fullmatch(email) for pattern in SYNTHETIC_EMAIL_RES)


def _is_allowed_phone(phone: str) -> bool:
    return any(pattern.fullmatch(phone) for pattern in SYNTHETIC_PHONE_RES)


def _is_binary_bytes(raw: bytes) -> bool:
    return b"\x00" in raw[:8192]


def _scan_csv_structure(path_label: str, text: str) -> list[Finding]:
    """Check CSV headers and student-specific columns for non-synthetic data."""
    findings: list[Finding] = []
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return findings

    lower_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    for sensitive in sorted(SENSITIVE_CSV_HEADERS):
        if sensitive in lower_headers:
            findings.append(
                Finding(
                    path=path_label,
                    line=1,
                    category="sensitive CSV header",
                    redacted_sample=lower_headers[sensitive],
                )
            )

    full_name_col = lower_headers.get("full name")
    address_col = lower_headers.get(
        "permanent mailing addresss line 1"
    ) or lower_headers.get("permanent mailing address line 1")

    if full_name_col or address_col:
        for line_num, row in enumerate(reader, start=2):
            if full_name_col:
                name_val = (row.get(full_name_col) or "").strip()
                if name_val and not SYNTHETIC_FULL_NAME_RE.fullmatch(name_val):
                    findings.append(
                        Finding(
                            path=path_label,
                            line=line_num,
                            category="non-synthetic student name",
                            redacted_sample=redact(name_val),
                        )
                    )
            if address_col:
                addr_val = (row.get(address_col) or "").strip()
                if addr_val and not SYNTHETIC_ADDRESS_RE.fullmatch(addr_val):
                    findings.append(
                        Finding(
                            path=path_label,
                            line=line_num,
                            category="non-synthetic mailing address",
                            redacted_sample=redact(addr_val),
                        )
                    )

    return findings


def scan_text(path_label: str, text: str) -> list[Finding]:
    """Scan decoded text content for potential real student data."""
    findings: list[Finding] = []

    if path_label.lower().endswith(".csv"):
        findings.extend(_scan_csv_structure(path_label, text))

    for line_num, line in enumerate(text.splitlines(), start=1):
        for match in PID_RE.findall(line):
            if not SYNTHETIC_PID_RE.fullmatch(match):
                findings.append(
                    Finding(
                        path=path_label,
                        line=line_num,
                        category="non-synthetic PID",
                        redacted_sample=redact(match),
                    )
                )

        for match in EMAIL_RE.findall(line):
            if not _is_allowed_email(match):
                findings.append(
                    Finding(
                        path=path_label,
                        line=line_num,
                        category="non-synthetic email",
                        redacted_sample=redact(match),
                    )
                )

        for match in PHONE_RE.findall(line):
            if not _is_allowed_phone(match):
                findings.append(
                    Finding(
                        path=path_label,
                        line=line_num,
                        category="non-synthetic phone",
                        redacted_sample=redact(match),
                    )
                )

        for match in SSN_RE.findall(line):
            findings.append(
                Finding(
                    path=path_label,
                    line=line_num,
                    category="SSN pattern",
                    redacted_sample=redact(match),
                )
            )

    return findings


def scan_bytes(path_label: str, raw: bytes) -> list[Finding]:
    """Scan raw file bytes, skipping binary content."""
    if _is_binary_bytes(raw):
        return []
    text = raw.decode("utf-8", errors="replace")
    return scan_text(path_label, text)


def _should_skip_path(path: Path) -> bool:
    if any(part in SKIP_DIRS for part in path.parts):
        return True
    if path.name in SKIP_FILES:
        return True
    if path.suffix.lower() in BINARY_SUFFIXES:
        return True
    return False


def _matches_gitignore_file(root: Path, rel_paths: Sequence[Path]) -> set[str]:
    """Fallback .gitignore matcher when git is unavailable or target is not a git repo."""
    gitignore_path = root / ".gitignore"
    if not gitignore_path.is_file():
        return set()

    patterns: list[tuple[bool, bool, str]] = []
    for raw_line in gitignore_path.read_text(
        encoding="utf-8", errors="replace"
    ).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        negated = line.startswith("!")
        if negated:
            line = line[1:]
        dir_only = line.endswith("/")
        if dir_only:
            line = line.rstrip("/")
        anchored = line.startswith("/")
        if anchored:
            line = line.lstrip("/")
        if line:
            patterns.append((negated, dir_only or anchored, line))

    ignored: set[str] = set()
    for rel_path in rel_paths:
        posix = rel_path.as_posix()
        parts = rel_path.parts
        is_ignored = False
        for negated, anchored_or_dir, pattern in patterns:
            matched = False
            if "/" in pattern or anchored_or_dir:
                if fnmatch.fnmatch(posix, pattern) or any(
                    fnmatch.fnmatch("/".join(parts[:i]), pattern)
                    for i in range(1, len(parts) + 1)
                ):
                    matched = True
            else:
                if fnmatch.fnmatch(rel_path.name, pattern) or any(
                    fnmatch.fnmatch(part, pattern) for part in parts[:-1]
                ):
                    matched = True
            if matched:
                is_ignored = not negated
        if is_ignored:
            ignored.add(posix)
    return ignored


def _find_gitignored_paths(root: Path, rel_paths: Sequence[Path]) -> set[str]:
    """Return the set of POSIX relative paths ignored by .gitignore rules."""
    if not rel_paths:
        return set()

    payload = "\x00".join(p.as_posix() for p in rel_paths).encode("utf-8")
    try:
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", "--stdin", "-z"],
            cwd=root,
            input=payload,
            capture_output=True,
        )
    except OSError:
        return _matches_gitignore_file(root, rel_paths)

    if result.returncode in (0, 1):
        raw_out = result.stdout.decode("utf-8", errors="replace")
        return {Path(p).as_posix() for p in raw_out.split("\x00") if p}

    return _matches_gitignore_file(root, rel_paths)


def scan_path(
    target: Path,
    base_dir: Path | None = None,
    *,
    respect_gitignore: bool = False,
) -> list[Finding]:
    """Scan a file or recursively scan a directory for potential student data."""
    findings: list[Finding] = []
    if target.is_file():
        if _should_skip_path(target):
            return []
        root = base_dir or target.parent
        rel_path = target.relative_to(root)
        if respect_gitignore and rel_path.as_posix() in _find_gitignored_paths(
            root, [rel_path]
        ):
            return []
        label = str(target.relative_to(base_dir)) if base_dir else str(target)
        return scan_bytes(label, target.read_bytes())

    if target.is_dir():
        root = base_dir or target
        candidates: list[tuple[Path, Path]] = []
        for file_path in sorted(target.rglob("*")):
            if not file_path.is_file():
                continue
            rel_path = file_path.relative_to(root)
            if _should_skip_path(rel_path):
                continue
            candidates.append((file_path, rel_path))

        ignored: set[str] = set()
        if respect_gitignore and candidates:
            ignored = _find_gitignored_paths(root, [rel for _, rel in candidates])

        for file_path, rel_path in candidates:
            if rel_path.as_posix() in ignored:
                continue
            findings.extend(scan_bytes(str(rel_path), file_path.read_bytes()))
        return findings

    raise FileNotFoundError(f"Path not found: {target}")


def get_staged_files(repo_root: Path | None = None) -> list[str]:
    """Return paths of files staged for commit (Added, Copied, Modified, Renamed)."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
        cwd=repo_root,
        capture_output=True,
        check=True,
    )
    raw_names = result.stdout.decode("utf-8", errors="replace")
    return [name for name in raw_names.split("\x00") if name]


def scan_staged(repo_root: Path | None = None) -> list[Finding]:
    """Scan the exact staged blob contents for all files about to be committed."""
    findings: list[Finding] = []
    for rel_path in get_staged_files(repo_root):
        path_obj = Path(rel_path)
        if _should_skip_path(path_obj):
            continue
        blob = subprocess.run(
            ["git", "show", f":{rel_path}"],
            cwd=repo_root,
            capture_output=True,
            check=True,
        )
        findings.extend(scan_bytes(rel_path, blob.stdout))
    return findings


def _format_findings(findings: Sequence[Finding], max_per_file: int = 5) -> str:
    """Format findings grouped by file with a cap per file for readability."""
    by_file: dict[str, list[Finding]] = {}
    for finding in findings:
        by_file.setdefault(finding.path, []).append(finding)

    lines: list[str] = [
        f"ERROR: Potential real student data detected ({len(findings)} finding(s) across {len(by_file)} file(s)):"
    ]
    for path, file_findings in by_file.items():
        lines.append(f"  {path} ({len(file_findings)} finding(s)):")
        for item in file_findings[:max_per_file]:
            lines.append(
                f"    line {item.line}: {item.category} ({item.redacted_sample})"
            )
        remaining = len(file_findings) - max_per_file
        if remaining > 0:
            lines.append(f"    ... and {remaining} more finding(s) in this file")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Main entry point for the pbk-scan-data CLI."""
    parser = argparse.ArgumentParser(
        prog="pbk-scan-data",
        description="Scan files or staged git changes for real (non-synthetic) student data.",
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="Scan only files staged for commit in git (for use in a pre-commit hook).",
    )
    parser.add_argument(
        "--gitignore",
        action="store_true",
        help="Ignore files and directories matched by .gitignore rules.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Files or directories to scan (defaults to current directory when --staged is not set).",
    )

    args = parser.parse_args(argv)

    try:
        if args.staged:
            findings = scan_staged()
        else:
            targets = args.paths or [Path(".")]
            findings = []
            for target in targets:
                findings.extend(scan_path(target, respect_gitignore=args.gitignore))
    except (FileNotFoundError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if findings:
        print(_format_findings(findings), file=sys.stderr)
        return 1

    print("OK: No real student data detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
