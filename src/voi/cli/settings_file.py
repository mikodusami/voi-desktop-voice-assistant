"""Saving the chosen microphone in the configuration file.

The user's own file is edited in place: comments and every other setting stay.
The edit is a simple line change, so the result is parsed and compared before
anything is written. A layout the edit cannot handle is refused, not guessed.

:requirements: R14.3.
"""

import json
import os
import re
import tomllib
from pathlib import Path
from typing import Final

from voi.config import MAX_CONFIG_BYTES, VoiSettings, load_settings
from voi.security.files import FileAccessError, content_hash, read_file, write_file

__all__ = ["save_microphone"]

_AUDIO: Final[re.Pattern[str]] = re.compile(r"\s*\[\s*audio\s*\]\s*(#.*)?")
_TABLE: Final[re.Pattern[str]] = re.compile(r"\s*\[")
_DEVICE: Final[re.Pattern[str]] = re.compile(r"\s*input_device\s*=")


def _with_microphone(text: str, name: str) -> str:
    """Return configuration text with ``audio.input_device`` replaced or added.

    :param text: The current text.
    :param name: The device name.
    :returns: The edited text. The caller must check it.
    """
    # A JSON string is also a TOML basic string.
    setting = f"input_device = {json.dumps(name, ensure_ascii=False)}"
    lines = text.split("\n")
    header = next((i for i, line in enumerate(lines) if _AUDIO.fullmatch(line)), None)
    if header is None:
        before = f"{text.rstrip()}\n\n" if text.strip() else ""
        return f"{before}[audio]\n{setting}\n"
    for index in range(header + 1, len(lines)):
        if _TABLE.match(lines[index]):
            break
        if _DEVICE.match(lines[index]):
            lines[index] = setting
            return "\n".join(lines)
    lines.insert(header + 1, setting)
    return "\n".join(lines)


def save_microphone(path: Path, name: str) -> None:
    """Store the microphone Voi should use.

    :param path: The configuration file. It is created if missing.
    :param name: A device name, or ``"default"`` for the system default.
    :raises ConfigError: If the current file is invalid.
    :raises FileAccessError: If it cannot be edited or written safely.

    :postcondition: Either only ``audio.input_device`` changed, or nothing did.
    :side effects: Creates Voi's folder if needed and replaces the file
        atomically.
    """
    load_settings(path)
    # A linked config.toml is fine (D-021), so edit the file behind the link.
    path = path.resolve()
    # The one place allowed into Voi's own folder: this code runs for the user, not
    # for a task.
    old = read_file(str(path), allow_voi_folder=True) if os.path.lexists(path) else None
    try:
        text = (old or b"").decode("utf-8")
        wanted = tomllib.loads(text)
        wanted.setdefault("audio", {})["input_device"] = name
        new = _with_microphone(text, name)
        VoiSettings.model_validate(tomllib.loads(new))
        safe = tomllib.loads(new) == wanted
    except ValueError:  # Includes TOML and schema errors.
        safe = False
    if not safe:
        raise FileAccessError("config.toml has a layout that Voi cannot edit safely")
    if len(new.encode("utf-8")) > MAX_CONFIG_BYTES:
        raise FileAccessError("config.toml would become too large")
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise FileAccessError("Voi's folder could not be created") from None
    write_file(
        str(path),
        new.encode("utf-8"),
        expected=None if old is None else content_hash(old),
        allow_voi_folder=True,
    )
