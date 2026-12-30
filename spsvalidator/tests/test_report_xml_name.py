"""O relatório HTML mostra o XML de origem de cada ocorrência."""
from __future__ import annotations

import io
import re
import zipfile

import pytest

from spsvalidator.app import create_app
from test_packtools_validations import _article

XML_NAMES = ("artigo-01.xml", "artigo-02.xml")


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path))
    app.testing = True
    return app.test_client()


def _validate(client, xml_names=XML_NAMES) -> str:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name in xml_names:
            zf.writestr(name, _article(include_permissions=False))
    buffer.seek(0)
    response = client.post(
        "/validate",
        data={"package_zip": (buffer, "lote.zip")},
        content_type="multipart/form-data",
    )
    history_id = re.search(r"history_id=([^&]+)", response.headers["Location"]).group(1)
    return f"/validation/{history_id}/report.html"


def _html(client, url, **kwargs) -> str:
    return client.get(url, **kwargs).get_data(as_text=True)


def _xml_names(html: str) -> list[str]:
    return re.findall(r'<p class="xml-name">.*?</span> (.*?)</p>', html)


@pytest.mark.parametrize(
    "accept_language, label",
    [("pt-BR", "Arquivo XML"), ("en", "XML file"), ("es", "Archivo XML")],
)
def test_report_shows_xml_name_in_every_occurrence(client, accept_language, label):
    url = _validate(client)

    html = _html(client, url, headers={"Accept-Language": accept_language})

    names = _xml_names(html)
    assert set(names) == set(XML_NAMES)
    assert len(names) == len(re.findall(r'class="occurrence"', html))
    assert f'<span class="field-label">{label}:</span> artigo-01.xml' in html


def test_report_filtered_by_xml_shows_only_that_file(client):
    url = _validate(client)

    html = _html(client, f"{url}?xml=artigo-02.xml")

    assert set(_xml_names(html)) == {"artigo-02.xml"}
    assert '<option value="artigo-02.xml" selected>' in html


def test_report_ignores_unknown_xml_filter(client):
    url = _validate(client)

    assert set(_xml_names(_html(client, f"{url}?xml=outro.xml"))) == set(XML_NAMES)


@pytest.mark.parametrize(
    "xml_names, has_filter", [(XML_NAMES, True), (XML_NAMES[:1], False)]
)
def test_xml_filter_appears_only_with_more_than_one_xml(client, xml_names, has_filter):
    html = _html(client, _validate(client, xml_names))

    assert ('<select id="xml-filter"' in html) is has_filter


@pytest.mark.parametrize(
    "accept_language, option",
    [
        ("pt-BR", "Todos os arquivos XML (2)"),
        ("en", "All XML files (2)"),
        ("es", "Todos los archivos XML (2)"),
    ],
)
def test_xml_filter_is_translated(client, accept_language, option):
    url = _validate(client)

    assert option in _html(client, url, headers={"Accept-Language": accept_language})
