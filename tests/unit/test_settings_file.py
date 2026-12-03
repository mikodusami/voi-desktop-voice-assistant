"""Tests for :mod:`voi.cli.settings_file`."""

import tomllib
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.cli.settings_file import _with_setting, save_microphone, save_setting
from voi.config import MAX_CONFIG_BYTES, ConfigError, load_settings
from voi.security.files import FileAccessError


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("", '[audio]\ninput_device = "Desk"\n'),
        (
            '[voice]\nmodel = "m"',
            '[voice]\nmodel = "m"\n\n[audio]\ninput_device = "Desk"\n',
        ),
        (
            '[audio] # sound\nwake_word = "Hey"\ninput_device="Old"\n[voice]\n',
            '[audio] # sound\nwake_word = "Hey"\ninput_device = "Desk"\n[voice]\n',
        ),
        (
            '[audio]\n\n[voice]\nmodel = "m" # mine\n',
            '[audio]\ninput_device = "Desk"\n\n[voice]\nmodel = "m" # mine\n',
        ),
        (
            '# input_device = "x"\r\n[audio]\r\n# input_device = "y"\r\n',
            '# input_device = "x"\r\n[audio]\r\ninput_device = "Desk"\r\n'
            '# input_device = "y"\r\n',
        ),
    ],
    ids=["empty", "no-section", "replace", "add", "comments"],
)
def test_only_the_microphone_changes(tmp_path: Path, before: str, after: str) -> None:
    """Comments and other settings survive, byte for byte."""
    path = tmp_path / "config.toml"
    path.write_bytes(before.encode())

    save_microphone(path, "Desk")

    assert path.read_bytes() == after.encode()
    assert load_settings(path).audio.input_device == "Desk"


def test_first_run_creates_a_private_folder(tmp_path: Path) -> None:
    """No folder or file is needed beforehand, and saving again replaces."""
    path = tmp_path / "Application Support" / "Voi" / "config.toml"

    save_microphone(path, "Café iPhone")
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert load_settings(path).audio.input_device == "Café iPhone"
    save_microphone(path, "default")
    assert path.read_text() == '[audio]\ninput_device = "default"\n'


@pytest.mark.parametrize(
    "content",
    [
        'audio.input_device = "Old"\n',
        'audio = { input_device = "Old" }\n',
        '["audio"]\ninput_device = "Old"\n',
        '[audio]\nwake_word = """\ninput_device = 1\n"""\n',
        '[voice]\nmodel = """\n[audio]\n"""\n',
        '[audio]\ninput_device = """\nOld"""\n',
    ],
    ids=["dotted", "inline", "quoted", "in-value", "header-in-value", "multiline"],
)
def test_unusual_layout_is_left_alone(tmp_path: Path, content: str) -> None:
    """A valid file that a line edit would damage is refused unchanged."""
    path = tmp_path / "config.toml"
    path.write_text(content)
    load_settings(path)

    with pytest.raises(FileAccessError, match="cannot edit safely"):
        save_microphone(path, "Desk")

    assert path.read_text() == content


def test_invalid_file_and_name_are_refused(tmp_path: Path) -> None:
    """A broken file is reported, and a blank name is never stored."""
    path = tmp_path / "config.toml"
    with pytest.raises(FileAccessError):
        save_microphone(path, "  ")
    assert not path.exists()

    path.write_text("[audio\n")
    with pytest.raises(ConfigError):
        save_microphone(path, "Desk")
    assert path.read_text() == "[audio\n"


def test_symbolic_link_is_followed(tmp_path: Path) -> None:
    """Dotfiles people keep their link, and the real file gets the change."""
    target = tmp_path / "real.toml"
    target.write_text("[audio]\n")
    path = tmp_path / "config.toml"
    path.symlink_to(target)

    save_microphone(path, "Desk")

    assert path.is_symlink()
    assert target.read_text() == '[audio]\ninput_device = "Desk"\n'


def test_file_never_grows_past_the_limit(tmp_path: Path) -> None:
    """Voi must not write a file that Voi then refuses to read."""
    path = tmp_path / "config.toml"
    content = "#" * (MAX_CONFIG_BYTES - 1) + "\n"
    path.write_text(content)
    load_settings(path)

    with pytest.raises(FileAccessError, match="too large"):
        save_microphone(path, "Desk")

    assert path.read_text() == content


def test_folder_that_cannot_be_created(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failure to create the folder is explained without a raw error."""

    def refuse(*_args: object, **_options: object) -> None:
        """Fail like a read-only disk."""
        raise PermissionError

    monkeypatch.setattr(Path, "mkdir", refuse)
    with pytest.raises(FileAccessError, match="could not be created"):
        save_microphone(tmp_path / "Voi" / "config.toml", "Desk")


@given(st.text(st.characters(exclude_categories=["Cs"])))
def test_any_device_name_survives(name: str) -> None:
    """Quotes, backslashes and line breaks in a name cannot add settings."""
    assert tomllib.loads(_with_setting("", "audio", "input_device", name)) == {
        "audio": {"input_device": name}
    }


def test_nested_setting(tmp_path: Path) -> None:
    """A setting two tables deep is added, then changed, without touching others."""
    path = tmp_path / "config.toml"
    path.write_text('[agents.claude] # mine\nmax_turns = 5\n\n[voice]\nmodel = "m"\n')

    save_setting(path, "agents.claude", "enabled", True)
    save_setting(path, "agents.claude", "enabled", False)
    save_setting(path, "agents.claude", "folder", "/a")

    saved = load_settings(path)
    assert (saved.agents.claude.enabled, saved.agents.claude.folder) == (False, "/a")
    assert (saved.agents.claude.max_turns, saved.voice.model) == (5, "m")
    assert path.read_text().count("enabled") == 1


def test_windows_files_keep_their_line_ends(tmp_path: Path) -> None:
    """A new table in a file from Windows ends its lines the Windows way too."""
    path = tmp_path / "config.toml"
    path.write_bytes(b'[voice]\r\nmodel = "m"\r\n')
    save_microphone(path, "Desk")
    saved = path.read_bytes()
    assert (
        saved == b'[voice]\r\nmodel = "m"\r\n\r\n[audio]\r\ninput_device = "Desk"\r\n'
    )
    assert b"\n" not in saved.replace(b"\r\n", b"")


@pytest.mark.parametrize(
    ("value", "written"),
    [
        (True, "true"),
        (0.5, "0.5"),
        (float("nan"), "nan"),
        (float("inf"), "inf"),
        (float("-inf"), "-inf"),
        (["a", "b\x7f"], '["a", "b\\u007f"]'),
    ],
)
def test_values_are_written_as_toml(value: object, written: str) -> None:
    """JSON's ``NaN`` and a raw DEL are not TOML, so they are spelled TOML's way."""
    text = _with_setting("", "t", "k", value)  # type: ignore[arg-type]
    assert text == f"[t]\nk = {written}\n"
    found = tomllib.loads(text)["t"]["k"]
    assert found == value or found != found  # nan is never equal to itself.


def test_a_list_inside_an_array_is_no_table() -> None:
    """A line like ``["a"],`` inside an array does not end the table."""
    text = '[t]\nx = [\n  ["a"],\n]\ny = 1\n'
    changed = _with_setting(text, "t", "y", 2.0)
    assert tomllib.loads(changed) == {"t": {"x": [["a"]], "y": 2.0}}
