"""O relatório HTML e o CSV mostram o ``guide`` do packtools ("Por que corrigir?")."""
from __future__ import annotations

import io
import re
import zipfile

import pytest
from packtools.version import __version__

from spsvalidator.app import create_app
from test_packtools_validations import _article


def _package_without_permissions() -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("article.xml", _article(include_permissions=False))
    buffer.seek(0)
    return buffer


@pytest.mark.parametrize(
    "accept_language, label, guide_start, validator_label",
    [
        ("pt-BR", "Por que corrigir?", "Sem &lt;permissions&gt;", "Validador XML"),
        ("en", "Why fix it?", "Without &lt;permissions&gt;", "XML validator"),
        ("es", "¿Por qué corregir?", "Sin &lt;permissions&gt;", "Validador XML"),
    ],
)
def test_report_and_csv_show_guide_in_interface_language(
    tmp_path, accept_language, label, guide_start, validator_label
):
    app = create_app(str(tmp_path))
    app.testing = True
    client = app.test_client()
    headers = {"Accept-Language": accept_language}

    response = client.post(
        "/validate",
        data={"package_zip": (_package_without_permissions(), "package.zip")},
        content_type="multipart/form-data",
        headers=headers,
    )
    history_id = re.search(r"history_id=([^&]+)", response.headers["Location"]).group(1)

    html = client.get(f"/validation/{history_id}/report.html", headers=headers).get_data(as_text=True)
    assert f"<summary>{label}</summary>" in html
    assert f"<p>{guide_start}" in html
    assert f"{validator_label} {__version__}</p>" in html

    csv_text = client.get(f"/validation/{history_id}/report.csv", headers=headers).get_data().decode("utf-8")
    assert label in csv_text.splitlines()[0]
    assert guide_start.replace("&lt;", "<").replace("&gt;", ">") in csv_text
