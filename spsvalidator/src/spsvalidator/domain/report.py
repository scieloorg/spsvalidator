from __future__ import annotations

import hashlib
import re
from collections import Counter

SEVERITY_ORDER = ("CRITICAL", "ERROR", "WARNING")

TECHNICAL_DETAIL_FIELDS = (
    "line",
    "xml",
    "xpath",
    "item",
    "sub_item",
    "validation_type",
    "expected_value",
    "got_value",
)

# O packtools inicia a mensagem com a linha do problema, no idioma ativo
# ("Line 12: ", "Linha 12: ", "Línea 12: "). A linha fica nos detalhes de cada
# ocorrência; sem ela, problemas iguais em linhas diferentes ficam no mesmo grupo.
_LINE_PREFIX = re.compile(r"^\w+ (?:\d+|None): ")


def _problem_message(message: str) -> str:
    return _LINE_PREFIX.sub("", message, count=1)


def _technical_details(data: dict | None) -> dict:
    if not data:
        return {}
    return {
        field: data[field]
        for field in TECHNICAL_DETAIL_FIELDS
        if data.get(field) not in (None, "")
    }


def _row_guide(row: dict) -> str | None:
    # validações anteriores ao packtools 4.20.0 não têm ``guide``
    return row.get("guide") or (row.get("data") or {}).get("guide")


def _unique_guides(rows: list[dict]) -> list[str]:
    """Textos ``guide`` distintos das linhas, na ordem em que aparecem.

    O ``guide`` é o mesmo para todas as ocorrências de uma regra; por isso é
    mostrado uma vez por problema, e não em cada ocorrência.
    """
    guides = []
    for row in rows:
        guide = _row_guide(row)
        if guide and guide not in guides:
            guides.append(guide)
    return guides


def _xml_name(row: dict) -> str | None:
    package = row.get("package")
    return f"{package}.xml" if package else None


def _occurrence_key(*parts: str) -> str:
    """Chave estavel por ocorrencia, usada pelo relatorio HTML para lembrar
    (via localStorage do navegador) quais itens ja foram marcados como corrigidos."""
    digest = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
    return digest[:12]


def _with_occurrence_keys(rows: list[dict]) -> list[dict]:
    """Linhas com a chave da ocorrência, calculada sobre o pacote inteiro."""
    positions: dict[tuple, int] = {}
    keyed_rows = []
    for row in rows:
        group = (
            row.get("status") or "",
            row.get("subject") or "",
            _problem_message(row.get("message") or ""),
        )
        index = positions.get(group, 0)
        positions[group] = index + 1
        key = _occurrence_key(*group, row.get("advise") or "", str(index))
        keyed_rows.append({**row, "key": key})
    return keyed_rows


def count_occurrences_by_xml(rows: list[dict]) -> dict[str, int]:
    """Total de ocorrências de cada XML do pacote, em ordem alfabética."""
    counts = Counter(name for name in map(_xml_name, rows) if name)
    return dict(sorted(counts.items()))


def _group_by_message(rows: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for row in rows:
        message = _problem_message(row.get("message") or "")
        groups.setdefault(message, []).append(row)
    problems = []
    for message, message_rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        occurrences = [
            {
                "key": row["key"],
                "xml_name": _xml_name(row),
                "advise": row.get("advise"),
                "details": _technical_details(row.get("data")),
            }
            for row in message_rows
        ]
        problems.append(
            {
                "message": message,
                "count": len(occurrences),
                "guides": _unique_guides(message_rows),
                "occurrences": occurrences,
            }
        )
    return problems


def _group_by_category(rows: list[dict]) -> dict[str, list[dict]]:
    categories: dict[str, list[dict]] = {}
    for row in rows:
        category = row.get("subject") or ""
        categories.setdefault(category, []).append(row)
    return categories


def build_grouped_report(rows: list[dict], xml_name: str | None = None) -> list[dict]:
    """Agrupa ocorrencias de validacao por gravidade, categoria e mensagem.

    Gravidades seguem ordem fixa (CRITICAL, ERROR, WARNING); categorias dentro de
    cada gravidade ficam em ordem alfabetica; dentro de uma categoria, ocorrencias
    com a mesma mensagem de problema sao agrupadas juntas (mais frequentes primeiro),
    para nao repetir o mesmo texto uma vez por ocorrencia. Cada ocorrencia recebe uma
    chave estavel (``key``) usada pelo relatorio HTML para persistir, no navegador,
    quais itens ja foram marcados como corrigidos.

    Com ``xml_name``, o relatorio traz so as ocorrencias desse XML, com as mesmas
    chaves do relatorio completo.
    """
    rows = _with_occurrence_keys(rows)
    if xml_name:
        rows = [row for row in rows if _xml_name(row) == xml_name]

    by_severity: dict[str, list[dict]] = {}
    for row in rows:
        by_severity.setdefault(row.get("status") or "", []).append(row)

    ordered_severities = [severity for severity in SEVERITY_ORDER if severity in by_severity]
    ordered_severities += sorted(set(by_severity) - set(SEVERITY_ORDER))

    report = []
    for severity in ordered_severities:
        categories = _group_by_category(by_severity[severity])
        category_groups = [
            {
                "name": name,
                "count": len(category_rows),
                "problems": _group_by_message(category_rows),
            }
            for name, category_rows in sorted(categories.items())
        ]
        report.append(
            {
                "severity": severity,
                "count": sum(group["count"] for group in category_groups),
                "categories": category_groups,
            }
        )
    return report
