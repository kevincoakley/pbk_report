"""Tests for HTML and CSV report rendering."""

import io
from typing import Any

from pbk_report.models import CLASS_TYPES, Student
from pbk_report.render import render_html, write_csv


def _make_student(**overrides: Any) -> Student:
    base: Student = {
        "name": "Test Student",
        "fname": "Test",
        "mname": "",
        "lname": "Student",
        "id": "12345",
        "college": "MU",
        "college_name": "Muir",
        "major": "CS25",
        "major_desc": "Computer Science",
        "level": "SR",
        "sex": "F",
        "cumunits": "180",
        "cumgpa": "3.95",
        "email": "test@ucsd.edu",
        "pm_line1": "123 Main St",
        "pm_city": "La Jolla",
        "pm_state": "CA",
        "pm_zip": "92093",
        "pm_country": "US",
        "pm_phone": "555-0100",
        "gradqtr": "SP26",
        "reg_status": "RG",
        "major2": "",
        "major2_desc": "",
        "apln_term": "FA25",
        "lang": "N",
        "country": "United States",
        "include_city": False,
        "csv_row": 1,
        "classes": {k: [] for k in CLASS_TYPES},
        "apClasses": {k: [] for k in CLASS_TYPES},
        "apTransferClasses": [],
        "ibClasses": {k: [] for k in CLASS_TYPES},
        "ibTransferClasses": [],
        "transferClasses": [],
        "bin": 3,
    }
    base.update(overrides)  # type: ignore[typeddict-item]
    return base


def test_render_html_ap_ib_suppression() -> None:
    student = _make_student()
    for c_type in CLASS_TYPES:
        student["apClasses"][c_type].append(
            {"dept": "AP", "crsnum": "100", "description": "AP Test", "units": "4.0"}
        )
        student["ibClasses"][c_type].append(
            {"dept": "IB", "crsnum": "100", "description": "IB Test", "units": "4.0"}
        )

    output = render_html([student])

    assert "<!DOCTYPE html>" in output
    assert output.count("<h6>AP Classes</h6>") == 2
    assert output.count("<h6>IB Classes</h6>") == 2


def test_render_html_italicize_multiple_types() -> None:
    student = _make_student()
    student["classes"]["MS"].append(
        {"dept": "MATH", "crsnum": "101", "grade": "A", "types": ["MS"]}
    )
    multi = {"dept": "PSYC", "crsnum": "60", "grade": "A", "types": ["MS", "SS"]}
    student["classes"]["MS"].append(multi)  # type: ignore[arg-type]
    student["classes"]["SS"].append(multi)  # type: ignore[arg-type]

    output = render_html([student])

    assert "<td>MATH 101</td>" in output
    assert output.count("<td><i>PSYC 60</i></td>") == 2


def test_render_html_country_city_and_autoescape() -> None:
    s1 = _make_student(
        name="O'Brien <Admin>",
        pm_country="CA",
        country="Canada",
        include_city=True,
        pm_city="Toronto",
        bin=1,
        level="JR",
    )
    s2 = _make_student(
        pm_country="FR",
        country="France",
        include_city=False,
        pm_city="Paris",
        bin=2,
    )

    output = render_html([s1, s2])

    assert "Canada (Toronto)" in output
    assert "France" in output
    assert "France (Paris)" not in output
    assert "O&#39;Brien &lt;Admin&gt;" in output
    assert '<span class="bin-1">1</span>' in output
    assert '<span class="bin-2">2</span>' in output
    assert 'class="non-senior"' in output


def test_write_csv() -> None:
    students = [
        _make_student(
            name="John Doe",
            id="12345",
            email="jdoe@ucsd.edu",
            major_desc="Computer Science",
        ),
        _make_student(
            name="Jane Smith",
            id="67890",
            email="jsmith@ucsd.edu",
            major_desc="Biology",
        ),
    ]
    buf = io.StringIO()
    write_csv(students, buf)

    expected = (
        "File #,Full Name,PID,Email,Major\r\n"
        "1,John Doe,12345,jdoe@ucsd.edu,Computer Science\r\n"
        "2,Jane Smith,67890,jsmith@ucsd.edu,Biology\r\n"
    )
    assert buf.getvalue() == expected
