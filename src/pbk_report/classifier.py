"""Course classification, filtering, sorting, and student binning logic."""

import re
from collections.abc import Mapping
from typing import Any

from pbk_report.loaders import DataStore
from pbk_report.models import (
    ALWAYS_INCLUDE_DEPT,
    CLASS_TYPES,
    ApIbClassItem,
    ClassItem,
    Student,
    TransferClassItem,
    UncategorizedClassItem,
)

_NON_DIGITS_RE = re.compile(r"[^0-9]")
_DIGITS_RE = re.compile(r"[0-9]")
_LEADING_DIGITS_RE = re.compile(r"^\d+")


def get_class_types() -> dict[str, str]:
    """Return mapping of class type codes to display names."""
    return CLASS_TYPES


def course_sort_key(item: Mapping[str, Any]) -> tuple[str, int, str]:
    """Return sort key for courses: (department, numeric course number, suffix)."""
    dept = str(item.get("dept", ""))
    crsnum = str(item.get("crsnum", ""))

    c_num_str = _NON_DIGITS_RE.sub("", crsnum)
    c_let_str = _DIGITS_RE.sub("", crsnum)
    c_num = int(c_num_str) if c_num_str else 0

    return (dept, c_num, c_let_str)


def _sort_class_dict(class_dict: Mapping[str, list[Any]]) -> None:
    """Sort every course list in a categorized class dictionary in-place."""
    for items in class_dict.values():
        items.sort(key=course_sort_key)


def map_class_types(
    store: DataStore, department: str, coursenumber: str, courseletter: str
) -> list[str]:
    """Map a course to its PBK class types using exact, fuzzy, and wildcard rules."""
    exact_index = store.get_coursecrit_exact()
    wildcard_index = store.get_coursecrit_wildcard()

    matches: set[str] = set()

    # 1. Exact match
    matches.update(exact_index.get((department, coursenumber, courseletter), ()))

    # 2. Fuzzy match (only if no exact match found)
    if not matches:
        if courseletter:
            combined_num = coursenumber + courseletter
            matches.update(exact_index.get((department, combined_num, ""), ()))
        else:
            c_num = _NON_DIGITS_RE.sub("", coursenumber)
            c_let = _DIGITS_RE.sub("", coursenumber)
            if c_let:
                matches.update(exact_index.get((department, c_num, c_let), ()))

    # 3. Wildcard match (always checked, except for AP/IB)
    if department not in {"AP", "IB"}:
        wildcard_rules = wildcard_index.get(department, [])
        if wildcard_rules:
            c_num_match = _LEADING_DIGITS_RE.search(coursenumber)
            course_num_int = int(c_num_match.group()) if c_num_match else 0
            for any_ud, classtype in wildcard_rules:
                if any_ud == "Y" and course_num_int >= 100:
                    matches.add(classtype)
                elif any_ud == "N" and course_num_int < 100:
                    matches.add(classtype)

    return list(matches)


def load_students(store: DataStore) -> list[Student]:
    """Load base student records from pbk_screening.csv."""
    rows = store.get_rows("pbk_screening.csv")
    if rows is None:
        return []

    country_lookup = store.get_country_lookup()
    college_lookup = store.get_college_lookup()
    students: list[Student] = []

    for index, data in enumerate(rows, start=1):
        pm_country_code = data.get("Permanent Mailing Country Line 1", "")
        country_info = country_lookup.get(
            pm_country_code, {"name": pm_country_code, "include_city": False}
        )
        college_code = data.get("College", "")

        student: Student = {
            "name": data.get("Full Name", ""),
            "fname": data.get("First Name", ""),
            "mname": data.get("Middle Name", ""),
            "lname": data.get("Last Name", ""),
            "id": data.get("PID", ""),
            "college": college_code,
            "college_name": college_lookup.get(college_code, ""),
            "major": data.get("Major Code", ""),
            "major_desc": data.get("Major Description", ""),
            "level": data.get("Class Level", ""),
            "sex": data.get("Gender", ""),
            "cumunits": data.get("Cumulative Units", ""),
            "cumgpa": data.get("Cumulative GPA", ""),
            "email": data.get("Email(UCSD)", ""),
            "pm_line1": data.get("Permanent Mailing Addresss Line 1", ""),
            "pm_city": data.get("Permanent Mailing City Line 1", ""),
            "pm_state": data.get("Permanent Mailing State Line 1", ""),
            "pm_zip": data.get("Permanent Mailing Zip Code Line 1", ""),
            "pm_country": pm_country_code,
            "pm_phone": data.get("Permanent Phone Number", ""),
            "gradqtr": data.get("Graduating Quarter", ""),
            "reg_status": data.get("Registration Status", ""),
            "major2": "",
            "major2_desc": "",
            "apln_term": data.get("Apln Term", ""),
            "lang": "N",
            "country": country_info["name"],
            "include_city": country_info["include_city"],
            "csv_row": index,
            "classes": {},
            "apClasses": {},
            "apTransferClasses": [],
            "ibClasses": {},
            "ibTransferClasses": [],
            "transferClasses": [],
            "bin": 0,
        }
        students.append(student)

    return students


def get_classes(store: DataStore, student_id: str) -> dict[str, list[ClassItem]]:
    """Load, filter, categorize, and sort regular UCSD classes for a student."""
    classes: dict[str, list[ClassItem]] = {k: [] for k in CLASS_TYPES}
    records = store.get_student_records("pbk_screening_classes.csv", student_id)

    for data in records:
        crsnum = data.get("crsnum", "")
        grade = data.get("grade", "").strip()
        units_str = data.get("units", "0")

        # Exclude withdrawn courses, course number 90, and courses with <= 2 units.
        if grade.upper() == "W":
            continue
        if crsnum.strip() == "90":
            continue
        try:
            if float(units_str) <= 2:
                continue
        except ValueError, TypeError:
            continue

        coursenumber = _NON_DIGITS_RE.sub("", crsnum)
        courseletter = _DIGITS_RE.sub("", crsnum)
        dept = data.get("dept", "")

        types = [
            t
            for t in map_class_types(store, dept, coursenumber, courseletter)
            if t in CLASS_TYPES
        ]

        if dept in ALWAYS_INCLUDE_DEPT and "LS" not in types:
            types.append("LS")

        if types:
            class_item: ClassItem = {
                "dept": dept,
                "crsnum": crsnum,
                "grade": data.get("grade", ""),
                "types": types,
            }
            for type_ in types:
                classes[type_].append(class_item)

    _sort_class_dict(classes)
    return classes


def _process_ap_ib_classes(
    store: DataStore, filename: str, student_id: str
) -> tuple[dict[str, list[ApIbClassItem]], list[UncategorizedClassItem]]:
    """Load, deduplicate, categorize, and sort AP or IB classes for a student."""
    categorized: dict[str, list[ApIbClassItem]] = {k: [] for k in CLASS_TYPES}
    uncategorized: list[UncategorizedClassItem] = []

    records = store.get_student_records(filename, student_id)
    seen: set[tuple[str, str, str, str]] = set()

    for data in records:
        dept = data.get("dept", "")
        crsnum = data.get("crsnum", "")
        title = data.get("title", "")
        units = data.get("units", "")

        dedup_key = (dept, crsnum, title, units)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        types = map_class_types(store, dept, crsnum, "")
        if types:
            for type_ in types:
                if type_ in categorized:
                    categorized[type_].append(
                        {
                            "dept": dept,
                            "crsnum": crsnum,
                            "description": title,
                            "units": units,
                        }
                    )
        else:
            uncategorized.append(
                {
                    "dept": dept,
                    "crsnum": crsnum,
                    "title": title,
                    "units": units,
                    "grade": "P",
                }
            )

    _sort_class_dict(categorized)
    uncategorized.sort(key=course_sort_key)
    return categorized, uncategorized


def get_ap_classes(
    store: DataStore, student_id: str
) -> tuple[dict[str, list[ApIbClassItem]], list[UncategorizedClassItem]]:
    """Load categorized and uncategorized AP classes for a student."""
    return _process_ap_ib_classes(store, "pbk_screening_apclasses.csv", student_id)


def get_ib_classes(
    store: DataStore, student_id: str
) -> tuple[dict[str, list[ApIbClassItem]], list[UncategorizedClassItem]]:
    """Load categorized and uncategorized IB classes for a student."""
    return _process_ap_ib_classes(store, "pbk_screening_ibclasses.csv", student_id)


def get_transfer_classes(store: DataStore, student_id: str) -> list[TransferClassItem]:
    """Load, deduplicate, and sort transfer classes for a student."""
    transfer_classes: list[TransferClassItem] = []
    records = store.get_student_records("pbk_screening_transferclasses.csv", student_id)
    seen: set[tuple[str, str, str, str, str]] = set()

    for data in records:
        dept = data.get("dept", "")
        crsnum = data.get("crsnum", "")
        title = data.get("title", "")
        units = data.get("units", "")
        grade = data.get("grade", "")

        dedup_key = (dept, crsnum, title, units, grade)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        transfer_classes.append(
            {
                "dept": dept,
                "crsnum": crsnum,
                "title": title,
                "units": units,
                "grade": grade,
            }
        )

    transfer_classes.sort(key=course_sort_key)
    return transfer_classes


def build_binned_students(store: DataStore) -> list[Student]:
    """Enrich students with coursework and sort them into screening bins.

    Binning rules:
    - Bin 1: College is NOT Revelle (RE) or ERC/Fifth (FI), zero LA classes
      (regular, AP, or IB), and permanent mailing country is US.
    - Bin 2: Not in Bin 1, and at least 8 transfer classes (>= 8).
    - Bin 3: All remaining students.
    """
    students = load_students(store)
    bin1_students: list[Student] = []
    bin2_students: list[Student] = []
    bin3_students: list[Student] = []

    for student in students:
        s_id = student["id"]
        student["classes"] = get_classes(store, s_id)
        student["apClasses"], student["apTransferClasses"] = get_ap_classes(store, s_id)
        student["ibClasses"], student["ibTransferClasses"] = get_ib_classes(store, s_id)
        student["transferClasses"] = get_transfer_classes(store, s_id)

        has_la_classes = bool(
            student["classes"]["LA"]
            or student["apClasses"]["LA"]
            or student["ibClasses"]["LA"]
        )

        is_bin1 = (
            student["college"] not in {"RE", "FI"}
            and not has_la_classes
            and student["pm_country"] == "US"
        )

        if is_bin1:
            student["bin"] = 1
            bin1_students.append(student)
        elif len(student["transferClasses"]) >= 8:
            student["bin"] = 2
            bin2_students.append(student)
        else:
            student["bin"] = 3
            bin3_students.append(student)

    return bin1_students + bin2_students + bin3_students
