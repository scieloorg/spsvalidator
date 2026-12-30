from flask_babel import gettext

SUPPORTED_LANGUAGES = ("pt", "en", "es")


def normalize_language(locale_name):
    if not locale_name:
        return None

    language = locale_name.replace("-", "_").split("_", 1)[0].lower()
    return language if language in SUPPORTED_LANGUAGES else None


def csv_headers() -> dict[str, str]:
    """Cabeçalhos do CSV no idioma da interface."""
    return {
        "package": gettext("Pacote"),
        "status": gettext("Gravidade"),
        "subject": gettext("Categoria"),
        "message": gettext("Problema"),
        "advise": gettext("Ação de correção"),
        "guide": gettext("Por que corrigir?"),
    }
