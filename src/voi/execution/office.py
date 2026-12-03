"""Prints the text of an Excel or PowerPoint file. Runs alone in the locked room.

These files are ZIP archives full of XML. This program trusts nothing in them: sizes are
bounded before anything is unpacked, and XML with its own definitions is refused,
because that is how a small file becomes a very large one.
"""

import re
import sys
import zipfile
from collections.abc import Iterator
from xml.etree import ElementTree
from xml.parsers import expat

_MAX_PART = 30 * 1024 * 1024
_MAX_TOTAL = 100 * 1024 * 1024
_MAX_PARTS = 2_000
_MAX_CELLS = 100_000
_MAX_PARAGRAPHS = 50_000


class _Budget:
    """Bounds total uncompressed XML bytes read across all parts of an archive."""

    def __init__(self, limit: int | None = None) -> None:
        self.left = _MAX_TOTAL if limit is None else limit


def _forbid_doctype(*_args: object) -> None:
    """Reject any XML DTD/entity declaration regardless of character encoding."""
    raise ValueError("too clever")


def _is_tag(tag: str, name: str) -> bool:
    """Return whether an XML tag matches ``name``, with or without a namespace."""
    return tag == name or tag.endswith(f"}}{name}")


def _part(
    archive: zipfile.ZipFile, name: str, budget: _Budget | None = None
) -> ElementTree.Element:
    """Return one XML part, if it is of a sane size and without definitions."""
    limit = _MAX_PART if budget is None else min(_MAX_PART, budget.left)
    if limit <= 0 or archive.getinfo(name).file_size > limit:
        raise ValueError("too big")
    with archive.open(name) as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError("too big")
    if budget is not None:
        budget.left -= len(data)
    checker = expat.ParserCreate()
    checker.StartDoctypeDeclHandler = _forbid_doctype
    checker.Parse(data, True)
    return ElementTree.fromstring(data)  # noqa: S314 (DTD-checked, bounded, in the room)


def _texts(node: ElementTree.Element) -> str:
    """Return all text below a node."""
    return "".join(child.text or "" for child in node.iter() if _is_tag(child.tag, "t"))


def _numbered(archive: zipfile.ZipFile, pattern: str) -> list[str]:
    """Return unique parts that fit a pattern, by their number."""
    names = dict.fromkeys(archive.namelist())
    found = [(re.fullmatch(pattern, name), name) for name in names]
    fitting = [(int(match[1]), name) for match, name in found if match]
    return [name for _, name in sorted(fitting)][:_MAX_PARTS]


def sheets(archive: zipfile.ZipFile) -> Iterator[str]:
    """Yield an Excel file's rows, sheet by sheet, with tabs between the cells."""
    budget = _Budget()
    shared: list[str] = []
    if "xl/sharedStrings.xml" in archive.namelist():
        shared = [
            _texts(item) for item in _part(archive, "xl/sharedStrings.xml", budget)
        ]
    cells = 0
    for name in _numbered(archive, r"xl/worksheets/sheet(\d+)\.xml"):
        yield f"=== {name.rpartition('/')[2].removesuffix('.xml')} ==="
        for row in _part(archive, name, budget).iter():
            if not _is_tag(row.tag, "row"):
                continue
            line: list[str] = []
            for cell in row:
                cells += 1
                if cells > _MAX_CELLS:
                    if line:
                        yield "\t".join(line)
                    yield "[The rest was left out.]"
                    return
                value = next((n.text for n in cell if _is_tag(n.tag, "v")), None)
                kind = cell.get("t")
                if kind == "s" and value is not None and value.isdigit():
                    number = int(value)
                    value = shared[number] if number < len(shared) else ""
                elif kind == "inlineStr":
                    value = _texts(cell)
                formula = next((n.text for n in cell if _is_tag(n.tag, "f")), None)
                shown = value or ""
                line.append(f"{shown} (={formula})" if formula else shown)
            yield "\t".join(line)


def slides(archive: zipfile.ZipFile) -> Iterator[str]:
    """Yield a PowerPoint file's text, slide by slide."""
    budget = _Budget()
    paragraphs = 0
    for number, name in enumerate(
        _numbered(archive, r"ppt/slides/slide(\d+)\.xml"), start=1
    ):
        yield f"=== Slide {number} ==="
        for paragraph in _part(archive, name, budget).iter():
            if _is_tag(paragraph.tag, "p") and (text := _texts(paragraph).strip()):
                paragraphs += 1
                if paragraphs > _MAX_PARAGRAPHS:
                    yield "[The rest was left out.]"
                    return
                yield text


def main(path: str) -> None:
    """Print a file's text."""
    with zipfile.ZipFile(path) as archive:
        if len(archive.namelist()) > 20_000:
            raise ValueError("too many parts")
        read = slides if path.casefold().endswith(".pptx") else sheets
        for line in read(archive):
            sys.stdout.write(f"{line}\n")


if __name__ == "__main__":
    main(sys.argv[1])
