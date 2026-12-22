"""Tests for course mapping, filtering, sorting, and student binning."""

from pathlib import Path

from pbk_report.classifier import (
    build_binned_students,
    get_ap_classes,
    get_class_types,
    get_classes,
    get_ib_classes,
    get_transfer_classes,
    load_students,
    map_class_types,
)
from pbk_report.loaders import DataStore


def _write_csv(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def test_get_class_types() -> None:
    assert get_class_types() == {
        "LS": "Humanities",
        "SS": "Social Sciences",
        "NS": "Natural Sciences",
        "MS": "Mathematics",
        "LA": "Language",
    }


def test_map_class_types_exact_fuzzy_and_wildcard(tmp_path: Path) -> None:
    _write_csv(
        tmp_path / "coursecrit.csv",
        (
            "courseid,department,coursenumber,courseletter,anyUD,classtype\n"
            "1,MATH,101,A,N,MS\n"
            "2,HIST,*,*,N,SS\n"
            "3,PSYC,60,A,N,MS\n"
            "4,PSYC,60,A,N,SS\n"
            "5,SIO,20R,,N,NS\n"
            "6,COGS,18,A,N,SS\n"
            "7,LIT,*,*,Y,LS\n"
            "8,MIX,*,*,N,SS\n"
            "9,MIX,*,*,Y,LS\n"
            "10,BOTH,100,,N,MS\n"
            "11,BOTH,*,*,Y,SS\n"
            "12,AP,*,*,N,MS\n"
            "13,IB,*,*,N,SS\n"
        ),
    )
    store = DataStore(data_dir=tmp_path)

    # Exact match
    assert map_class_types(store, "MATH", "101", "A") == ["MS"]
    assert sorted(map_class_types(store, "PSYC", "60", "A")) == ["MS", "SS"]

    # Fuzzy: split input -> combined CSV
    assert map_class_types(store, "SIO", "20", "R") == ["NS"]
    # Fuzzy: combined input -> split CSV
    assert map_class_types(store, "COGS", "18A", "") == ["SS"]

    # Wildcards
    assert map_class_types(store, "HIST", "99", "") == ["SS"]
    assert map_class_types(store, "LIT", "105", "") == ["LS"]
    assert map_class_types(store, "LIT", "50", "") == []
    assert map_class_types(store, "MIX", "10", "") == ["SS"]
    assert map_class_types(store, "MIX", "150", "") == ["LS"]
    assert sorted(map_class_types(store, "BOTH", "100", "")) == ["MS", "SS"]

    # AP/IB ignore wildcards
    assert map_class_types(store, "AP", "10", "") == []
    assert map_class_types(store, "IB", "10", "") == []

    # Non-numeric course number with wildcard defaults to 0 (< 100)
    assert map_class_types(store, "HIST", "ABC", "") == ["SS"]

    # No match
    assert map_class_types(store, "ART", "101", "A") == []


def test_map_class_types_missing_file(tmp_path: Path) -> None:
    store = DataStore(data_dir=tmp_path)
    assert map_class_types(store, "MATH", "101", "A") == []


def test_load_students(tmp_path: Path) -> None:
    headers = (
        "Full Name,First Name,Middle Name,Last Name,PID,College,Major Code,"
        "Major Description,Class Level,Gender,Cumulative Units,Cumulative GPA,"
        "Email(UCSD),Permanent Mailing Addresss Line 1,Permanent Mailing City Line 1,"
        "Permanent Mailing State Line 1,Permanent Mailing Zip Code Line 1,"
        "Permanent Mailing Country Line 1,Permanent Phone Number,Graduating Quarter,"
        "Registration Status"
    )
    row1 = "Doe,John,M,Doe,12345,Col,Maj,Desc,U,M,100,4.0,e@mail,Addr,City,ST,12345,US,555,2023,Reg"
    row2 = "Smith,Jane,F,Smith,67890,Col,Maj,Desc,U,F,100,4.0,e@mail,Addr,City,ST,12345,XX,555,2023,Reg"
    _write_csv(tmp_path / "pbk_screening.csv", f"{headers}\n{row1}\n{row2}\n")
    _write_csv(
        tmp_path / "country_codes.csv",
        "country_code,country_name,include_city\nUS,United States,N\nCA,Canada,Y\n",
    )
    _write_csv(
        tmp_path / "colleges.csv", "college_code,college_name\nCol,TestCollege\n"
    )

    store = DataStore(data_dir=tmp_path)
    students = load_students(store)

    assert len(students) == 2
    assert students[0]["id"] == "12345"
    assert students[0]["country"] == "United States"
    assert students[0]["include_city"] is False
    assert students[0]["college_name"] == "TestCollege"
    assert students[0]["csv_row"] == 1
    assert students[0]["bin"] == 0

    assert students[1]["id"] == "67890"
    assert students[1]["country"] == "XX"
    assert students[1]["include_city"] is False
    assert students[1]["csv_row"] == 2


def test_load_students_missing_file(tmp_path: Path) -> None:
    assert load_students(DataStore(data_dir=tmp_path)) == []


def test_get_classes_filters_force_include_and_invalid_types(tmp_path: Path) -> None:
    _write_csv(
        tmp_path / "coursecrit.csv",
        (
            "courseid,department,coursenumber,courseletter,anyUD,classtype\n"
            "1,MATH,101,A,N,MS\n"
            "2,PSYC,60,,N,MS\n"
            "3,PSYC,60,,N,SS\n"
            "4,ETHN,1,,N,SS\n"
            "5,POLI,5,,N,SS\n"
            "6,POLI,5,,N,XX\n"
            "7,HUM,2,,N,LS\n"
        ),
    )
    _write_csv(
        tmp_path / "pbk_screening_classes.csv",
        (
            "id,dept,crsnum,grade,units\n"
            "12345,MATH,101A,A,4.0\n"
            "12345,MATH,102,W,4.0\n"
            "12345,MATH,103,w,4.0\n"
            "12345,MATH,90,A,4.0\n"
            "12345,MATH, 90 ,A,4.0\n"
            "12345,MATH,104,A,2.0\n"
            "12345,MATH,105,A,1.0\n"
            "12345,MATH,106,A,bad_units\n"
            "12345,PSYC,60,A,4.0\n"
            "12345,HUM,1,A,4.0\n"
            "12345,HUM,2,A,4.0\n"
            "12345,ETHN,1,A,4.0\n"
            "12345,POLI,5,A,4.0\n"
        ),
    )

    store = DataStore(data_dir=tmp_path)
    classes = get_classes(store, "12345")

    assert [c["crsnum"] for c in classes["MS"]] == ["101A", "60"]
    psyc60 = next(c for c in classes["MS"] if c["dept"] == "PSYC")
    assert sorted(psyc60["types"]) == ["MS", "SS"]

    # HUM 1 (forced LS), HUM 2 (mapped LS, not duplicated), ETHN 1 (SS + forced LS)
    ls_courses = [(c["dept"], c["crsnum"]) for c in classes["LS"]]
    assert ls_courses == [("ETHN", "1"), ("HUM", "1"), ("HUM", "2")]

    ethn_ls = next(c for c in classes["LS"] if c["dept"] == "ETHN")
    assert sorted(ethn_ls["types"]) == ["LS", "SS"]

    # POLI 5 has invalid type "XX" stripped so only ["SS"] remains
    poli_ss = next(c for c in classes["SS"] if c["dept"] == "POLI")
    assert poli_ss["types"] == ["SS"]


def test_get_classes_sorting(tmp_path: Path) -> None:
    _write_csv(
        tmp_path / "coursecrit.csv",
        (
            "courseid,department,coursenumber,courseletter,anyUD,classtype\n"
            "1,ANTH,*,*,N,LS\n"
            "2,ANTH,*,*,Y,LS\n"
            "3,BIO,*,*,N,LS\n"
        ),
    )
    _write_csv(
        tmp_path / "pbk_screening_classes.csv",
        (
            "id,dept,crsnum,grade,units\n"
            "12345,ANTH,100A,A,4.0\n"
            "12345,BIO,1,A,4.0\n"
            "12345,ANTH,2,A,4.0\n"
            "12345,ANTH,100,A,4.0\n"
        ),
    )

    classes = get_classes(DataStore(data_dir=tmp_path), "12345")
    assert [(c["dept"], c["crsnum"]) for c in classes["LS"]] == [
        ("ANTH", "2"),
        ("ANTH", "100"),
        ("ANTH", "100A"),
        ("BIO", "1"),
    ]


def test_get_ap_ib_and_transfer_classes_deduplication(tmp_path: Path) -> None:
    _write_csv(
        tmp_path / "coursecrit.csv",
        (
            "courseid,department,coursenumber,courseletter,anyUD,classtype\n"
            "1,AP,MA4,,N,MS\n"
            "2,IB,HS5,,N,SS\n"
        ),
    )
    ap_headers = "id,dept,crsnum,title,units,approx_course_crsnum"
    _write_csv(
        tmp_path / "pbk_screening_apclasses.csv",
        (
            f"{ap_headers}\n"
            "12345,AP,MA4,Calc,4.0,1a\n"
            "12345,AP,MA4,Calc,4.0,1b\n"
            "12345,AP,HIST,History,4.0,2a\n"
        ),
    )
    _write_csv(
        tmp_path / "pbk_screening_ibclasses.csv",
        (f"{ap_headers}\n" "12345,IB,HS5,World,4.0,4a\n" "12345,IB,HS5,World,4.0,4b\n"),
    )
    _write_csv(
        tmp_path / "pbk_screening_transferclasses.csv",
        (
            "id,dept,crsnum,title,units,grade,approx_course_crsnum\n"
            "12345,TRNS,101,Transfer 101,3,T,12a\n"
            "12345,TRNS,101,Transfer 101,3,T,12b\n"
        ),
    )

    store = DataStore(data_dir=tmp_path)

    ap_classes, ap_uncat = get_ap_classes(store, "12345")
    assert len(ap_classes["MS"]) == 1
    assert ap_classes["MS"][0]["crsnum"] == "MA4"
    assert len(ap_uncat) == 1
    assert ap_uncat[0]["crsnum"] == "HIST"
    assert ap_uncat[0]["grade"] == "P"

    ib_classes, ib_uncat = get_ib_classes(store, "12345")
    assert len(ib_classes["SS"]) == 1
    assert ib_uncat == []

    transfers = get_transfer_classes(store, "12345")
    assert len(transfers) == 1
    assert transfers[0]["title"] == "Transfer 101"


def test_build_binned_students_assigns_all_bins(tmp_path: Path) -> None:
    _write_csv(
        tmp_path / "coursecrit.csv",
        "courseid,department,coursenumber,courseletter,anyUD,classtype\n1,SPAN,1,,N,LA\n",
    )
    _write_csv(
        tmp_path / "pbk_screening.csv",
        (
            "Full Name,PID,College,Permanent Mailing Country Line 1\n"
            "Bin3 Student,S3,RE,US\n"
            "Bin2 Student,S2,RE,US\n"
            "Bin1 Student,S1,MU,US\n"
            "Bin3 HasLA,S4,MU,US\n"
        ),
    )
    _write_csv(
        tmp_path / "pbk_screening_classes.csv",
        "id,dept,crsnum,grade,units\nS4,SPAN,1,A,4.0\n",
    )
    transfer_rows = "\n".join(f"S2,TRNS,{i},Course {i},4,A" for i in range(1, 9))
    _write_csv(
        tmp_path / "pbk_screening_transferclasses.csv",
        f"id,dept,crsnum,title,units,grade\n{transfer_rows}\n",
    )

    students = build_binned_students(DataStore(data_dir=tmp_path))
    assert [(s["id"], s["bin"]) for s in students] == [
        ("S1", 1),
        ("S2", 2),
        ("S3", 3),
        ("S4", 3),
    ]
