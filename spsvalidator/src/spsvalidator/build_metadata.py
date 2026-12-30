from __future__ import annotations

import platform

from flask_babel import gettext

from spsvalidator.version import is_running_from_source, load_build_info


def _runtime_platform() -> str:
    system = platform.system()
    return "macOS" if system == "Darwin" else system


def get_footer_build_label() -> str:
    runtime_platform = _runtime_platform()
    build_info = None if is_running_from_source() else load_build_info()

    if build_info is None or build_info.BUILD_PLATFORM != runtime_platform:
        return gettext(
            "Build de desenvolvimento (%(platform)s)",
            platform=runtime_platform,
        )

    build_platform = build_info.BUILD_PLATFORM
    if build_info.BUILD_MACOS_VERSION != "development":
        build_platform = f"{build_platform} {build_info.BUILD_MACOS_VERSION}"
    return gettext("Compilado para %(platform)s", platform=build_platform)
