import tomllib
from pathlib import Path
from types import SimpleNamespace

from spsvalidator import version
from spsvalidator.version import APP_DISPLAY_NAME, __version__


def test_version_matches_pyproject():
    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    expected = tomllib.load(pyproject_path.open("rb"))["project"]["version"]
    assert __version__ == expected
    assert APP_DISPLAY_NAME == f"SPSValidator-v{expected}"


def test_version_comes_from_build_info_when_packaged(monkeypatch):
    monkeypatch.setattr(version, "is_running_from_source", lambda: False)
    monkeypatch.setattr(
        version, "load_build_info", lambda: SimpleNamespace(APP_VERSION="9.9.9")
    )

    assert version._load_version() == "9.9.9"


def test_version_comes_from_package_metadata_when_installed(monkeypatch):
    monkeypatch.setattr(version, "is_running_from_source", lambda: False)
    monkeypatch.setattr(version, "load_build_info", lambda: None)
    monkeypatch.setattr(version.metadata, "version", lambda name: f"{name}-1.2.3")

    assert version._load_version() == "spsvalidator-1.2.3"
