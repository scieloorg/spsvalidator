from pathlib import Path

import pytest
from babel.messages.extract import extract_from_dir
from babel.messages.frontend import parse_mapping_cfg
from babel.messages.pofile import read_po

from spsvalidator.app import create_app
from spsvalidator.web import i18n

PROJECT_DIR = Path(__file__).resolve().parents[1]


def test_normalize_language_handles_system_locale():
    assert i18n.normalize_language("pt_BR") == "pt"
    assert i18n.normalize_language("en-US") == "en"
    assert i18n.normalize_language("es_AR") == "es"
    assert i18n.normalize_language("de_DE") is None
    assert i18n.normalize_language(None) is None


def test_gettext_catalogs_exist_for_all_supported_languages():
    translations_dir = (
        Path(__file__).resolve().parents[1] / "src" / "spsvalidator" / "translations"
    )
    for language in i18n.SUPPORTED_LANGUAGES:
        catalog_dir = translations_dir / language / "LC_MESSAGES"
        assert (catalog_dir / "messages.po").is_file()

    with (translations_dir / "en" / "LC_MESSAGES" / "messages.po").open(
        encoding="utf-8"
    ) as catalog:
        translations = read_po(catalog)
    assert translations.get("Validação de pacotes SPS").string == (
        "SPS package validation"
    )


def _interface_messages() -> set[str]:
    with (PROJECT_DIR / "babel.cfg").open(encoding="utf-8") as config:
        method_map, options_map = parse_mapping_cfg(config)
    extracted = extract_from_dir(PROJECT_DIR, method_map, options_map)
    return {message for _, _, message, _, _ in extracted}


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_interface_message_is_translated(language):
    catalog_path = (
        PROJECT_DIR
        / f"src/spsvalidator/translations/{language}/LC_MESSAGES/messages.po"
    )
    with catalog_path.open(encoding="utf-8") as catalog_file:
        catalog = read_po(catalog_file)
    translated = {m.id for m in catalog if m.id and m.string and not m.fuzzy}

    assert _interface_messages() - translated == set()


@pytest.mark.parametrize(
    "language, texts",
    [
        ("en", ["Search by package name", "Items per page", "Shut down SPS Validator"]),
        ("es", ["Buscar por nombre del paquete", "Elementos por página", "Cerrar SPS Validator"]),
    ],
)
def test_index_is_shown_in_the_browser_language(tmp_path, language, texts):
    client = create_app(str(tmp_path)).test_client()

    html = client.get("/", headers={"Accept-Language": language}).get_data(as_text=True)

    for text in texts:
        assert text in html
    assert "Itens por página" not in html
