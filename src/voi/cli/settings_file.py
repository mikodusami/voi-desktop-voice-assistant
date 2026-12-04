"""Saving one setting, such as the chosen microphone, in the configuration file.

The user's own file is edited in place: comments and every other setting stay.
The edit is a simple line change, so the result is parsed and compared before
anything is written. A layout the edit cannot handle is refused, not guessed.

:requirements: R14.3.
"""

import json
import math
import os
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from voi import config
from voi.security import files

__all__ = ["save_microphone", "save_setting", "save_settings"]

Value = str | bool | float | list[str]
"""What a setting saved by Voi can be."""

_TABLE: Final[re.Pattern[str]] = re.compile(r"\s*\[\[?[^\[\]]+\]\]?\s*(#.*)?\r?")
"""A line that starts a table. A line inside an array, such as ``  ["a"],``, does
not."""


def _toml(value: Value) -> str:
    """Return a value as TOML writes it.

    JSON is nearly TOML, but not quite: TOML wants DEL escaped and spells odd numbers
    ``nan`` and ``inf``.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if math.isnan(value):
            return "nan"
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")
    return f"[{', '.join(_toml(item) for item in value)}]"


def _with_setting(text: str, table: str, key: str, value: Value) -> str:
    """Return configuration text with one setting replaced or added.

    ``table`` and ``key`` are plain names chosen by Voi, never by the user. The caller
    must check the result, because this only looks at lines.
    """
    header = re.compile(rf"\s*\[\s*{re.escape(table)}\s*\]\s*(#.*)?")
    existing = re.compile(rf"\s*{re.escape(key)}\s*=")
    setting = f"{key} = {_toml(value)}"
    # Files written on Windows end their lines differently. They keep their way.
    end = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(end)
    found = next((i for i, line in enumerate(lines) if header.fullmatch(line)), None)
    if found is None:
        before = f"{text.rstrip()}{end}{end}" if text.strip() else ""
        return f"{before}[{table}]{end}{setting}{end}"
    for index in range(found + 1, len(lines)):
        if _TABLE.fullmatch(lines[index]):
            break
        if existing.match(lines[index]):
            lines[index] = setting
            return end.join(lines)
    lines.insert(found + 1, setting)
    return end.join(lines)


def save_microphone(path: Path, name: str) -> None:
    """Remember which microphone to use. ``"default"`` means the Mac's own choice."""
    save_setting(path, "audio", "input_device", name)


def save_setting(path: Path, table: str, key: str, value: Value) -> None:
    """Change one setting in ``config.toml`` and nothing else. See ``save_settings``."""
    save_settings(path, table, {key: value})


def save_settings(path: Path, table: str, values: Mapping[str, Value]) -> None:
    """Change some settings of one table in ``config.toml`` and nothing else.

    Creates the file and Voi's folder if needed, and replaces the file in one step.
    Either exactly these settings changed, all of them, or nothing did.

    Raises ``ConfigError`` if the current file is broken, and ``FileAccessError`` if it
    cannot be edited or written safely.
    """
    config.load_settings(path)
    # A linked config.toml is fine (D-021), so edit the file behind the link.
    path = path.resolve()
    # The one place allowed into Voi's own folder: this code runs for the user, not
    # for a task.
    old = (
        files.read_file(str(path), allow_voi_folder=True)
        if os.path.lexists(path)
        else None
    )
    try:
        text = (old or b"").decode("utf-8")
        wanted = tomllib.loads(text)
        section = wanted
        for name in table.split("."):
            section = section.setdefault(name, {})
        new = text
        for key, value in values.items():
            section[key] = value
            new = _with_setting(new, table, key, value)
        config.VoiSettings.model_validate(tomllib.loads(new))
        safe = tomllib.loads(new) == wanted
    except ValueError:  # Includes TOML and schema errors.
        safe = False
    if not safe:
        raise files.FileAccessError(
            "config.toml has a layout that Voi cannot edit safely"
        )
    if len(new.encode("utf-8")) > config.MAX_CONFIG_BYTES:
        raise files.FileAccessError("config.toml would become too large")
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise files.FileAccessError("Voi's folder could not be created") from None
    files.write_file(
        str(path),
        new.encode("utf-8"),
        expected=None if old is None else files.content_hash(old),
        allow_voi_folder=True,
    )
