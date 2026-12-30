from types import SimpleNamespace

import pytest

from spsvalidator import build_metadata


def _simulate(monkeypatch, *, system, build_info=None, from_source=False):
    monkeypatch.setattr(build_metadata, "is_running_from_source", lambda: from_source)
    monkeypatch.setattr(build_metadata, "load_build_info", lambda: build_info)
    monkeypatch.setattr(build_metadata.platform, "system", lambda: system)


def _build_info(platform_name, macos_version="development"):
    return SimpleNamespace(
        APP_VERSION="0.6.0",
        BUILD_PLATFORM=platform_name,
        BUILD_MACOS_VERSION=macos_version,
    )


@pytest.mark.parametrize(
    "system, build_info, expected",
    [
        ("Windows", _build_info("Windows"), "Compilado para Windows"),
        ("Linux", _build_info("Linux"), "Compilado para Linux"),
        (
            "Darwin",
            _build_info("macOS", "15.0 (24A335)"),
            "Compilado para macOS 15.0 (24A335)",
        ),
    ],
)
def test_footer_shows_build_platform_when_packaged(
    monkeypatch, system, build_info, expected
):
    _simulate(monkeypatch, system=system, build_info=build_info)

    assert build_metadata.get_footer_build_label() == expected


def test_footer_ignores_stale_macos_build_info_on_other_platforms(monkeypatch):
    """build_info.py de outra plataforma nao deve fazer o rodape mentir."""
    _simulate(
        monkeypatch,
        system="Windows",
        build_info=_build_info("macOS", "15.0 (24A335)"),
    )

    assert "macOS" not in build_metadata.get_footer_build_label()


@pytest.mark.parametrize(
    "system, expected",
    [
        ("Windows", "Build de desenvolvimento (Windows)"),
        ("Linux", "Build de desenvolvimento (Linux)"),
        ("Darwin", "Build de desenvolvimento (macOS)"),
    ],
)
def test_footer_shows_dev_label_when_running_from_source(monkeypatch, system, expected):
    _simulate(monkeypatch, system=system, from_source=True)

    assert build_metadata.get_footer_build_label() == expected
