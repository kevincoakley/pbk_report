"""CSV loading and in-memory indexing for PBK screening data."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from pbk_report.models import CountryInfo

REFERENCE_FILES: frozenset[str] = frozenset(
    {"colleges.csv", "country_codes.csv", "coursecrit.csv"}
)


def read_csv_rows(file_path: Path) -> list[dict[str, str]] | None:
    """Read a CSV file as a list of string dictionaries.

    Returns None if the file does not exist or cannot be read.
    Malformed rows with extra columns are skipped, and missing values default to "".
    """
    if not file_path.is_file():
        return None

    rows: list[dict[str, str]] = []
    try:
        with file_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                return []
            for raw_row in reader:
                if None in raw_row:
                    # Skip malformed rows with more fields than headers.
                    continue
                rows.append(
                    {k: (v if v is not None else "") for k, v in raw_row.items()}
                )
    except OSError as exc:
        print(f"Error reading {file_path}: {exc}", file=sys.stderr)
        return None
    return rows


class DataStore:
    """Loads and caches reference and student screening CSV datasets."""

    def __init__(
        self,
        data_dir: Path,
        reference_dir: Path | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.reference_dir = Path(reference_dir) if reference_dir is not None else None
        self._raw_cache: dict[str, list[dict[str, str]] | None] = {}
        self._student_index_cache: dict[str, dict[str, list[dict[str, str]]]] = {}
        self._coursecrit_exact: dict[tuple[str, str, str], set[str]] | None = None
        self._coursecrit_wildcard: dict[str, list[tuple[str, str]]] | None = None
        self._country_lookup: dict[str, CountryInfo] | None = None
        self._college_lookup: dict[str, str] | None = None

    def _resolve_path(self, filename: str) -> Path:
        """Resolve a CSV filename against reference_dir (for reference files) or data_dir."""
        if filename in REFERENCE_FILES and self.reference_dir is not None:
            candidate = self.reference_dir / filename
            if candidate.is_file():
                return candidate
        return self.data_dir / filename

    def get_rows(self, filename: str) -> list[dict[str, str]] | None:
        """Load and cache all rows for a CSV filename."""
        if filename not in self._raw_cache:
            self._raw_cache[filename] = read_csv_rows(self._resolve_path(filename))
        return self._raw_cache[filename]

    def get_student_records(
        self, filename: str, student_id: str
    ) -> list[dict[str, str]]:
        """Return all rows from a course CSV matching a student's ID."""
        if filename not in self._student_index_cache:
            rows = self.get_rows(filename)
            index: dict[str, list[dict[str, str]]] = defaultdict(list)
            if rows is not None:
                for row in rows:
                    index[row.get("id", "")].append(row)
            self._student_index_cache[filename] = dict(index)
        return self._student_index_cache[filename].get(student_id, [])

    def _ensure_coursecrit_index(self) -> None:
        """Build exact and wildcard lookup indexes from coursecrit.csv."""
        if self._coursecrit_exact is not None and self._coursecrit_wildcard is not None:
            return

        exact: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        wildcard: dict[str, list[tuple[str, str]]] = defaultdict(list)

        rows = self.get_rows("coursecrit.csv")
        if rows is not None:
            for row in rows:
                dept = row.get("department", "")
                num = row.get("coursenumber", "")
                letter = row.get("courseletter", "")
                classtype = row.get("classtype", "")
                if num == "*":
                    wildcard[dept].append((row.get("anyUD", ""), classtype))
                else:
                    exact[(dept, num, letter)].add(classtype)

        self._coursecrit_exact = dict(exact)
        self._coursecrit_wildcard = dict(wildcard)

    def get_coursecrit_exact(self) -> dict[tuple[str, str, str], set[str]]:
        """Return mapping of (department, coursenumber, courseletter) -> class types."""
        self._ensure_coursecrit_index()
        assert self._coursecrit_exact is not None
        return self._coursecrit_exact

    def get_coursecrit_wildcard(self) -> dict[str, list[tuple[str, str]]]:
        """Return mapping of department -> list of (anyUD, classtype) wildcard rules."""
        self._ensure_coursecrit_index()
        assert self._coursecrit_wildcard is not None
        return self._coursecrit_wildcard

    def get_country_lookup(self) -> dict[str, CountryInfo]:
        """Return mapping of country_code -> CountryInfo."""
        if self._country_lookup is None:
            lookup: dict[str, CountryInfo] = {}
            rows = self.get_rows("country_codes.csv")
            if rows is not None:
                for row in rows:
                    lookup[row.get("country_code", "")] = {
                        "name": row.get("country_name", ""),
                        "include_city": row.get("include_city", "") == "Y",
                    }
            self._country_lookup = lookup
        return self._country_lookup

    def get_college_lookup(self) -> dict[str, str]:
        """Return mapping of college_code -> college_name."""
        if self._college_lookup is None:
            lookup: dict[str, str] = {}
            rows = self.get_rows("colleges.csv")
            if rows is not None:
                for row in rows:
                    lookup[row.get("college_code", "")] = row.get("college_name", "")
            self._college_lookup = lookup
        return self._college_lookup
