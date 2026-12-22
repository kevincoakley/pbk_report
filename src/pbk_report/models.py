"""Data models and constants for PBK screening reports."""

from typing import TypedDict

# Always include classes from these departments as Humanities (LS) classes.
ALWAYS_INCLUDE_DEPT: tuple[str, ...] = (
    "HUM",
    "MMW",
    "DOC",
    "ETHN",
    "THHI",
    "CULT",
    "CAT",
)

CLASS_TYPES: dict[str, str] = {
    "LS": "Humanities",
    "SS": "Social Sciences",
    "NS": "Natural Sciences",
    "MS": "Mathematics",
    "LA": "Language",
}


class CountryInfo(TypedDict):
    """Country metadata loaded from country_codes.csv."""

    name: str
    include_city: bool


class ClassItem(TypedDict):
    """A regular UCSD course taken by a student."""

    dept: str
    crsnum: str
    grade: str
    types: list[str]


class ApIbClassItem(TypedDict):
    """A categorized AP or IB course."""

    dept: str
    crsnum: str
    description: str
    units: str


class UncategorizedClassItem(TypedDict):
    """An uncategorized AP or IB course displayed in the Transfer Classes section."""

    dept: str
    crsnum: str
    title: str
    units: str
    grade: str


class TransferClassItem(TypedDict):
    """A transfer course taken at another institution."""

    dept: str
    crsnum: str
    title: str
    units: str
    grade: str


class Student(TypedDict):
    """Enriched student record rendered in HTML and CSV reports."""

    name: str
    fname: str
    mname: str
    lname: str
    id: str
    college: str
    college_name: str
    major: str
    major_desc: str
    level: str
    sex: str
    cumunits: str
    cumgpa: str
    email: str
    pm_line1: str
    pm_city: str
    pm_state: str
    pm_zip: str
    pm_country: str
    pm_phone: str
    gradqtr: str
    reg_status: str
    major2: str
    major2_desc: str
    apln_term: str
    lang: str
    country: str
    include_city: bool
    csv_row: int
    classes: dict[str, list[ClassItem]]
    apClasses: dict[str, list[ApIbClassItem]]
    apTransferClasses: list[UncategorizedClassItem]
    ibClasses: dict[str, list[ApIbClassItem]]
    ibTransferClasses: list[UncategorizedClassItem]
    transferClasses: list[TransferClassItem]
    bin: int
