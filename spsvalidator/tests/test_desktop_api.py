from pathlib import Path

import pytest

from spsvalidator.app import create_app
from spsvalidator.desktop_api import DesktopApi
from spsvalidator.services import validation_service


@pytest.mark.parametrize(
    "system_language, header",
    [
        ("pt_BR", "Pacote,Gravidade,Categoria,Problema,Ação de correção,Por que corrigir?"),
        ("en_US", "Package,Severity,Category,Issue,Corrective action,Why fix it?"),
        ("es_ES", "Paquete,Gravedad,Categoría,Problema,Acción de corrección,¿Por qué corregir?"),
    ],
)
def test_save_validation_csv_writes_file_in_system_language(
    monkeypatch, tmp_path, system_language, header
):
    app = create_app(
        str(tmp_path), execution_mode="desktop", system_language=system_language
    )
    db_path = app.config["DB_PATH"]
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(
        "spsvalidator.desktop_api._reveal_in_file_manager",
        lambda path: None,
    )

    def fake_validate(xml_with_pre):
        return {
            "rows": [{"group": "g", "title": "t", "response": "ERROR"}],
            "exceptions": [],
            "article": {},
        }

    monkeypatch.setattr(validation_service, "validate_sps_xml_with_pre", fake_validate)
    monkeypatch.setattr(
        "packtools.sps.pid_provider.xml_sps_lib.XMLWithPre.create",
        classmethod(lambda cls, path=None, **kwargs: iter([object()])),
    )

    class UploadedFile:
        filename = "package.zip"

        def save(self, destination):
            Path(destination).write_bytes(b"zip")

    result = validation_service.run_validation(db_path, UploadedFile())
    api = DesktopApi(app)
    response = api.save_validation_csv(result["history_id"])
    target = tmp_path / "Downloads" / "package.validation.csv"
    assert response["ok"] is True
    assert target.is_file()
    assert target.read_text(encoding="utf-8").splitlines()[0] == header


def test_desktop_api_exposes_only_the_csv_method(tmp_path):
    api = DesktopApi(create_app(str(tmp_path)))

    assert [name for name in dir(api) if not name.startswith("_")] == [
        "save_validation_csv"
    ]
