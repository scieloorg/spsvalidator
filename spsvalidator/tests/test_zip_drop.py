"""A tela inicial aceita o ZIP arrastado, além do botão de escolher arquivo."""
from __future__ import annotations

import json

import pytest

from spsvalidator.app import create_app


@pytest.mark.parametrize(
    "accept_language, hint, one_file_message",
    [
        (
            "pt-BR",
            "ou arraste o arquivo .zip para esta área",
            "Solte um arquivo .zip por vez.",
        ),
        (
            "en",
            "or drag the .zip file to this area",
            "Drop one .zip file at a time.",
        ),
        (
            "es",
            "o arrastre el archivo .zip a esta área",
            "Suelte un archivo .zip a la vez.",
        ),
    ],
)
def test_index_offers_zip_drop_and_keeps_file_button(
    tmp_path, accept_language, hint, one_file_message
):
    client = create_app(str(tmp_path)).test_client()

    html = client.get("/", headers={"Accept-Language": accept_language}).get_data(
        as_text=True
    )

    assert hint in html
    assert one_file_message in html
    assert '<input type="file" name="package_zip" accept=".zip" required' in html
    assert '<input type="file" id="zip-drop" multiple' in html


@pytest.mark.parametrize(
    "accept_language, button, no_file, required_message",
    [
        ("pt-BR", "Escolher arquivo", "Nenhum arquivo escolhido", "Escolha um arquivo .zip."),
        ("en", "Choose file", "No file chosen", "Choose a .zip file."),
        ("es", "Elegir archivo", "Ningún archivo elegido", "Elija un archivo .zip."),
    ],
)
def test_file_button_follows_the_interface_language(
    tmp_path, accept_language, button, no_file, required_message
):
    client = create_app(str(tmp_path)).test_client()

    html = client.get("/", headers={"Accept-Language": accept_language}).get_data(
        as_text=True
    )

    assert f'<span class="button" aria-hidden="true">{button}</span>' in html
    assert f'<span class="file-picker-name" aria-hidden="true">{no_file}</span>' in html
    assert f"var chooseFileMessage = {json.dumps(required_message)};" in html
