from __future__ import annotations

import os
import zipfile
from pathlib import PurePosixPath

from lxml import etree
from packtools.sps.models.article_license import ArticleLicense
from packtools.sps.pid_provider.models.article_renditions import ArticleRenditions
from packtools.sps.pid_provider.models.journal_meta import JournalID, Publisher, Title
from packtools.sps.pid_provider.xml_sps_lib import XMLWithPre
from packtools.sps.validation.file_name import validate_package_file_names
from packtools.sps.validation.xml_node import with_file_lines
from packtools.sps.validation.xml_validator import get_validation_results

from spsvalidator.domain.metadata import extract_article_snapshot


# grupo das regras de nome de arquivo no packtools
FILE_NAME_SUBJECT = "file name"


def _extract_journal_data(xmltree):
    try:
        license_code = None
        for license_item in ArticleLicense(xmltree).licenses:
            code = license_item.get("code")
            if code:
                license_code = code
                break
        return {
            "abbrev_journal_title": Title(xmltree).abbreviated_journal_title,
            "publisher_name_list": Publisher(xmltree).publishers_names,
            "nlm_journal_title": JournalID(xmltree).nlm_ta,
            "license_code": license_code,
        }
    except Exception:
        return {}


def _expected_renditions(xml_with_pre) -> list[dict]:
    """PDFs que o XML declara, com o nome que o pacote deve ter.

    O packtools 4.18.3 devolve ``renditions == []`` quando ``zip_namelist`` está
    vazia, e o carregador do zip não põe os XMLs nessa lista. Num pacote só com
    o XML, a ausência dos PDFs deixaria de ser verificada. Nesse caso os nomes
    são montados aqui, com a mesma regra do packtools.
    """
    if xml_with_pre.zip_namelist:
        return list(xml_with_pre.renditions)
    items = []
    for rendition in ArticleRenditions(xml_with_pre.xmltree).article_renditions:
        suffix = ".pdf" if rendition.is_main_language else f"-{rendition.language}.pdf"
        items.append({
            "name": f"{xml_with_pre.xml_name}{suffix}",
            "lang": rendition.language,
            "component_type": "rendition",
            "main": rendition.is_main_language,
        })
    return items


def _file_name_rows(package: str, paths: list[str]) -> list[dict]:
    return [
        {
            "package": package,
            "status": result["response"],
            "subject": FILE_NAME_SUBJECT,
            "message": result["message"],
            "advise": result["advice"],
            "guide": result["guide"],
            "data": {**result, "group": FILE_NAME_SUBJECT},
        }
        for result in validate_package_file_names(paths)
        if result["response"] != "OK"
    ]


def _is_system_file(path: str) -> bool:
    parts = path.split("/")
    return parts[0] == "__MACOSX" or any(part.startswith(".") for part in parts)


def validate_package_names(zip_path: str, xml_rows: list[dict]) -> list[dict]:
    """Confere os nomes do zip, das pastas e dos arquivos que não são XML.

    O nome de cada XML é conferido em ``validate_sps_xml_with_pre``. Os nomes já
    apontados em ``xml_rows`` (ex.: imagem citada no XML) não são repetidos.
    """
    paths = [os.path.basename(zip_path)]
    with zipfile.ZipFile(zip_path) as package:
        for path in package.namelist():
            if _is_system_file(path):
                continue
            if path.endswith(".xml"):
                path = path[: path.rfind("/") + 1]
            paths.append(path)

    reported = {
        row["data"]["got_value"]
        for row in xml_rows
        if row.get("subject") == FILE_NAME_SUBJECT
    }
    return [
        row
        for row in _file_name_rows("", paths)
        if row["data"]["got_value"] not in reported
    ]


def validate_sps_xml_with_pre(xml_with_pre) -> dict:
    """Valida um único artigo já parseado (``xml_with_pre``).

    Recebe uma instância de ``packtools.sps.pid_provider.xml_sps_lib.XMLWithPre``
    em vez de um caminho de zip, para permitir que quem já tenha parseado o
    pacote (ex.: para também gerar a prévia HTML) não precise reabri-lo.
    """
    package = PurePosixPath(xml_with_pre.filename).stem
    files_in_zip = set(xml_with_pre.filenames or [])

    rows = _file_name_rows(package, [PurePosixPath(xml_with_pre.filename).name])
    exceptions = []

    for rendition in _expected_renditions(xml_with_pre):
        if rendition["name"] not in files_in_zip:
            lang = rendition["lang"]
            rows.append({
                "package": package,
                "status": "ERROR",
                "subject": "Renditions",
                "message": f"{lang} language is mentioned in the XML but its PDF file not present in the package.",
                "advise": f"Add the {lang} PDF file to the package or remove the {lang} rendition reference from the XML.",
                "data": rendition,
            })

    for asset in xml_with_pre.assets:
        if asset["name"] not in files_in_zip:
            name = asset["name"]
            rows.append({
                "package": package,
                "status": "CRITICAL",
                "subject": "Assets",
                "message": f"{name} file is mentioned in the XML but not present in the package.",
                "advise": f"Add the {name} file to the package or remove its reference from the XML.",
                "data": {**asset, "xml_path": xml_with_pre.filename},
            })

    # linhas contadas desde o início do arquivo (inclui <?xml?> e <!DOCTYPE>)
    xmltree = with_file_lines(xml_with_pre)
    rules = {"journal_data": _extract_journal_data(xmltree)}
    for result in get_validation_results(xmltree, rules):
        if not result:
            continue
        if result.get("response") == "exception":
            exceptions.append(result)
            continue
        if result.get("response") == "OK":
            continue
        row = {
            "package": package,
            "status": result.get("response"),
            "subject": result.get("group"),
            # já traduzidos pelo packtools no idioma ativo (app.sync_packtools_locale)
            "message": result.get("message"),
            "advise": result.get("advice"),
            # por que a regra importa, com as fontes (SPS, Critérios SciELO);
            # None nas regras que ainda não têm texto
            "guide": result.get("guide"),
            "data": dict(result),
        }
        rows.append(row)

    article = extract_article_snapshot(etree.tostring(xmltree), xml_with_pre.filename)
    # Todas as linhas vêm deste XML. O ``parent`` dos resultados é o elemento
    # (article, sub-article), não o arquivo, e não serve para associá-los ao artigo.
    issue_count = len(rows)
    article["issue_count"] = issue_count
    article["article_status"] = "issue" if issue_count else "ok"

    return {"rows": rows, "exceptions": exceptions, "article": article}


def validate_sps_zip(zip_path: str) -> dict:
    if not os.path.isfile(zip_path):
        raise FileNotFoundError(zip_path)

    rows = []
    exceptions = []
    articles = []
    for xml_with_pre in XMLWithPre.create(path=zip_path):
        result = validate_sps_xml_with_pre(xml_with_pre)
        rows.extend(result["rows"])
        exceptions.extend(result["exceptions"])
        articles.append(result["article"])
    rows.extend(validate_package_names(zip_path, rows))
    return {"rows": rows, "exceptions": exceptions, "articles": articles}