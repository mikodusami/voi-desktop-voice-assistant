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

_MAX_PART = 30 * 1024 * 1024
_MAX_PARTS = 2_000
_MAX_CELLS = 100_000


def _part(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
    """Return one XML part, if it is of a sane size and without definitions."""
    if archive.getinfo(name).file_size > _MAX_PART:
        raise ValueError("too big")
    with archive.open(name) as file:
        data = file.read(_MAX_PART + 1)
    if len(data) > _MAX_PART or b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("too big or too clever")
    return ElementTree.fromstring(data)  # noqa: S314 (bounded, and in the room)


def _texts(node: ElementTree.Element) -> str:
    """Return all text below a node."""
    return "".join(
        child.text or "" for child in node.iter() if child.tag.endswith("}t")
    )


def _numbered(archive: zipfile.ZipFile, pattern: str) -> list[str]:
    """Return the parts that fit a pattern, by their number."""
    found = [(re.fullmatch(pattern, name), name) for name in archive.namelist()]
    fitting = [(int(match[1]), name) for match, name in found if match]
    return [name for _, name in sorted(fitting)][:_MAX_PARTS]


def sheets(archive: zipfile.ZipFile) -> Iterator[str]:
    """Yield an Excel file's rows, sheet by sheet, with tabs between the cells."""
    shared: list[str] = []
    if "xl/sharedStrings.xml" in archive.namelist():
        shared = [_texts(item) for item in _part(archive, "xl/sharedStrings.xml")]
    cells = 0
    for name in _numbered(archive, r"xl/worksheets/sheet(\d+)\.xml"):
        yield f"=== {name.rpartition('/')[2].removesuffix('.xml')} ==="
        for row in _part(archive, name).iter():
            if not row.tag.endswith("}row"):
                continue
            line = []
            for cell in row:
                cells += 1
                value = next((n.text for n in cell if n.tag.endswith("}v")), None)
                kind = cell.get("t")
                if kind == "s" and value is not None and value.isdigit():
                    number = int(value)
                    value = shared[number] if number < len(shared) else ""
                elif kind == "inlineStr":
                    value = _texts(cell)
                formula = next((n.text for n in cell if n.tag.endswith("}f")), None)
                shown = value or ""
                line.append(f"{shown} (={formula})" if formula else shown)
            yield "\t".join(line)
            if cells > _MAX_CELLS:
                yield "[The rest was left out.]"
                return


def slides(archive: zipfile.ZipFile) -> Iterator[str]:
    """Yield a PowerPoint file's text, slide by slide."""
    for number, name in enumerate(
        _numbered(archive, r"ppt/slides/slide(\d+)\.xml"), start=1
    ):
        yield f"=== Slide {number} ==="
        for paragraph in _part(archive, name).iter():
            if paragraph.tag.endswith("}p") and (text := _texts(paragraph).strip()):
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
