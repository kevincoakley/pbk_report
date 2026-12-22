"""HTML and CSV report rendering for PBK screening data."""

import csv
from collections.abc import Sequence
from typing import TextIO

from jinja2 import Environment, PackageLoader, select_autoescape

from pbk_report.models import CLASS_TYPES, Student


def _get_jinja_env() -> Environment:
    """Create a configured Jinja2 environment with HTML autoescaping enabled."""
    return Environment(
        loader=PackageLoader("pbk_report", "templates"),
        autoescape=select_autoescape(enabled_extensions=("html", "j2")),
    )


def render_html(
    students: Sequence[Student],
    class_types: dict[str, str] | None = None,
) -> str:
    """Render the PBK screening report as an HTML document."""
    env = _get_jinja_env()
    template = env.get_template("pbk_styling.j2")
    return template.render(
        students=students,
        class_types=class_types if class_types is not None else CLASS_TYPES,
    )


def write_csv(students: Sequence[Student], stream: TextIO) -> None:
    """Write the summary CSV report to the given text stream.

    Columns: File #, Full Name, PID, Email, Major
    """
    writer = csv.writer(stream)
    writer.writerow(["File #", "Full Name", "PID", "Email", "Major"])

    for index, student in enumerate(students, start=1):
        writer.writerow(
            [
                str(index),
                student["name"],
                student["id"],
                student["email"],
                student["major_desc"],
            ]
        )
