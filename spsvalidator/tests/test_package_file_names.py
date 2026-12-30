from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from spsvalidator.app import create_app
from spsvalidator.domain.report import build_grouped_report
from spsvalidator.domain.validation import validate_sps_zip
from spsvalidator.services.validation_service import run_validation

XML = (
    '<article xmlns:xlink="http://www.w3.org/1999/xlink" xml:lang="pt">'
    "<front><article-meta/></front><body>{}</body></article>"
)


def _make_zip(tmp_path, *paths, zip_name="pacote.zip", graphic=None):
    body = f'<fig id="f1"><graphic xlink:href="{graphic}"/></fig>' if graphic else ""
    zip_path = tmp_path / zip_name
    with zipfile.ZipFile(zip_path, "w") as package:
        for path in paths:
            package.writestr(path, XML.format(body) if path.endswith(".xml") else b"x")
    return str(zip_path)


def _file_name_rows(result):
    return [
        (row["package"], row["status"], row["data"]["got_value"])
        for row in result["rows"]
        if row["subject"] == "file name"
    ]


@pytest.mark.parametrize(
    "name", ["a_1", "a.1", "a–1", "a—1", "ação", "a 1", "a#1"]
)
def test_invalid_xml_name_is_critical_and_belongs_to_the_article(tmp_path, name):
    result = validate_sps_zip(_make_zip(tmp_path, f"{name}.xml", "b-2.xml"))

    assert _file_name_rows(result) == [(name, "CRITICAL", f"{name}.xml")]
    counts = [article["issue_count"] for article in result["articles"]]
    assert sum(counts) == len(result["rows"])
    assert counts[0] == counts[1] + 1


def test_zip_folder_and_other_files_are_checked_without_an_xml(tmp_path):
    result = validate_sps_zip(
        _make_zip(tmp_path, "pasta_1/a-1.xml", "pasta_1/a 1.pdf", zip_name="meu pacote.zip")
    )

    assert _file_name_rows(result) == [
        ("", "CRITICAL", "meu pacote.zip"),
        ("", "CRITICAL", "pasta_1"),
        ("", "CRITICAL", "a 1.pdf"),
    ]


def test_image_cited_in_the_xml_is_reported_once(tmp_path):
    result = validate_sps_zip(
        _make_zip(tmp_path, "a-1.xml", "fig_1.jpg", graphic="fig_1.jpg")
    )

    assert _file_name_rows(result) == [("a-1", "CRITICAL", "fig_1.jpg")]


def test_valid_names_and_system_files_are_not_reported(tmp_path):
    result = validate_sps_zip(
        _make_zip(
            tmp_path,
            "pasta/a-1.xml",
            "pasta/a-1.pdf",
            "pasta/.DS_Store",
            "__MACOSX/pasta/._a-1.xml",
        )
    )

    assert _file_name_rows(result) == []


def test_run_validation_reports_package_names(tmp_path):
    source = Path(_make_zip(tmp_path, "a-1.xml", "a 1.pdf"))
    app = create_app(str(tmp_path / "data"))

    class UploadedFile:
        filename = "meu pacote.zip"

        def save(self, destination):
            Path(destination).write_bytes(source.read_bytes())

    result = run_validation(app.config["DB_PATH"], UploadedFile())

    assert _file_name_rows(result) == [
        ("", "CRITICAL", "meu pacote.zip"),
        ("", "CRITICAL", "a 1.pdf"),
    ]
    critical = build_grouped_report(result["rows"])[0]
    assert "file name" in [category["name"] for category in critical["categories"]]
    page = app.test_client().get(f"/validation/{result['history_id']}/report.html")
    assert "meu pacote.zip" in page.get_data(as_text=True)
