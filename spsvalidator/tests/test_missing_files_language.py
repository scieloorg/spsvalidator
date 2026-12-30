"""As mensagens de PDF e de arquivo ausentes seguem o idioma da interface."""
from __future__ import annotations

import io
import re
import zipfile

import pytest

from spsvalidator.app import create_app
from test_validate_sps_xml_with_pre import _article_xml


@pytest.mark.parametrize(
    "accept_language, texts",
    [
        (
            "pt-BR",
            [
                "O XML menciona o idioma pt, mas o PDF desse idioma não está no pacote.",
                "Adicione ao pacote o PDF do idioma pt",
                "O XML menciona o arquivo fig1.jpg, mas ele não está no pacote.",
                "Adicione ao pacote o arquivo fig1.jpg",
            ],
        ),
        (
            "en",
            [
                "The XML mentions the language pt, but the PDF",
                "Add the PDF for the language pt",
                "The XML mentions the file fig1.jpg, but it is not in the package.",
                "Add the file fig1.jpg",
            ],
        ),
        (
            "es",
            [
                "El XML menciona el idioma pt, pero el PDF",
                "Agregue al paquete el PDF del idioma pt",
                "El XML menciona el archivo fig1.jpg, pero no está en el paquete.",
                "Agregue al paquete el archivo fig1.jpg",
            ],
        ),
    ],
)
def test_missing_pdf_and_asset_messages_follow_interface_language(
    tmp_path, accept_language, texts
):
    client = create_app(str(tmp_path)).test_client()
    headers = {"Accept-Language": accept_language}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("article.xml", _article_xml(graphic_href="fig1.jpg"))
    buffer.seek(0)

    response = client.post(
        "/validate",
        data={"package_zip": (buffer, "package.zip")},
        content_type="multipart/form-data",
        headers=headers,
    )
    history_id = re.search(r"history_id=([^&]+)", response.headers["Location"]).group(1)
    html = client.get(
        f"/validation/{history_id}/report.html", headers=headers
    ).get_data(as_text=True)

    for text in texts:
        assert text in html
