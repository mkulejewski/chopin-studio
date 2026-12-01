"""Recover suggested comparison-page boundaries from saved Audiveris jobs."""

from itertools import accumulate
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring


def audiveris_page_ends(folder, job):
    attempt = job["engines"].get("audiveris", {}).get("attempt")
    if not attempt or not attempt.startswith("audiveris-") or "/" in attempt:
        return []
    projects = list((folder / attempt).glob("*.omr"))
    if len(projects) != 1:
        return []
    try:
        with ZipFile(projects[0]) as project:
            if project.getinfo("book.xml").file_size > 1024 * 1024:
                return []
            book = fromstring(project.read("book.xml"))
        scores = book.findall("score")
        if len(scores) != 1:
            return []
        sheets = book.findall("sheet")
        pages = scores[0].findall("page")
        count = job["last"] - job["first"] + 1
        if len(sheets) != count or len(pages) != count:
            return []
        lengths = []
        for number, (sheet, ref) in enumerate(zip(sheets, pages), 1):
            entries = sheet.findall("page")
            if (
                len(entries) != 1
                or sheet.get("number") != str(number)
                or ref.get("sheet-number") != str(number)
                or ref.get("sheet-page-id") != entries[0].get("id")
            ):
                return []
            lengths.append(int(entries[0].get("delta-measure-id", "")))
        return list(accumulate(lengths)) if all(n > 0 for n in lengths) else []
    except (OSError, KeyError, ValueError, BadZipFile, ParseError, DefusedXmlException):
        return []
