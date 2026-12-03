"""Runs any command, in the locked room and nowhere else.

"Any command" sounds frightening, and outside the room it would be. Inside, a command
sees a copy of one folder, the programs installed on this Mac, and that is all: no
network, no real files, no keys, no other apps, and a clock. This is the same wall that
holds a project's own tests (``agents/sandbox.py``), with less room behind it.

Requirements: R07.2, R13.2, R13.3, R20.1, R20.5; ADR-49.
"""

import contextlib
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from voi.agents import sandbox
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import files
from voi.security import models as security_models

__all__ = ["CLOSED", "TOOL", "closed", "offline", "programs", "run", "search_path"]

TOOL: Final[str] = "room.run"
"""The tool name a grant must allow."""

_MAC: Final[tuple[str, ...]] = (
    "/opt/homebrew",
    "/opt/local",
    "/usr/local",
    "/Library/Java",
    "/Library/TeX",
    "/Library/Frameworks",
    "/Library/Developer",
    "/Applications/Xcode.app/Contents/Developer",
)
_CONDA: Final[tuple[str, ...]] = (
    "miniconda3",
    "miniforge3",
    "anaconda3",
    "opt/anaconda3",
    "opt/miniconda3",
)
"""Where Conda is usually installed, inside the home folder."""
_HOME: Final[tuple[str, ...]] = (
    ".local/share/uv/python",
    ".local/share/mise/installs",
    ".local/share/fnm/node-versions",
    "Library/Application Support/fnm/node-versions",
    ".pyenv/versions",
    ".rye/py",
    ".nvm/versions",
    ".asdf/installs",
    ".volta/tools",
    ".rustup/toolchains",
    ".cargo/bin",
    ".cargo/registry",
    ".rbenv/versions",
    ".sdkman/candidates",
    ".swiftly/toolchains",
    "go/pkg/mod",
    ".deno/bin",
    ".bun/bin",
    *_CONDA,
)
"""Where programs live, for the whole Mac and inside the home folder. No settings, no
keys: ``.cargo/credentials``, for example, is not below any of them."""

CLOSED: Final[tuple[str, ...]] = (
    "/opt/homebrew/var",
    "/opt/homebrew/etc",
    "/usr/local/var",
    "/usr/local/etc",
    "/opt/local/var",
    "/opt/local/etc",
)
"""Databases and settings of installed services. Those are data, not programs."""

_CONDA_SECRETS: Final[tuple[str, ...]] = (
    ".condarc",
    "condarc.d",
    "etc/conda",
    ".netrc",
)
"""Inside a Conda folder: its settings, which can hold keys for private channels, and
the scripts that run when an environment starts, where people often put their keys."""
_MOST_ENVIRONMENTS: Final[int] = 200

_SECONDS: Final[float] = 600.0
_OUTPUT: Final[int] = 400_000


def programs() -> tuple[str, ...]:
    """Return the folders with installed programs that exist, as real paths."""
    home = Path.home()
    wanted = [*map(Path, _MAC), *(home / place for place in _HOME)]
    found = [files.true_path(str(place)) for place in wanted if place.is_dir()]
    inside = files.true_path(str(home))
    return tuple(
        dict.fromkeys(
            place
            for place in found
            # A link to the home folder, or to anything above it, opens nothing.
            if place != "/" and not Path(inside).is_relative_to(place)
        )
    )


def closed() -> tuple[str, ...]:
    """Return what stays shut, although it is inside a folder with programs.

    That is ``CLOSED``, and the places in every Conda folder and environment where
    settings and keys are kept. Conda folders hold whole environments, so they are
    opened as a whole, and these are taken out again. All paths are real.
    """
    home = Path.home()
    shut = list(CLOSED)
    for name in _CONDA:
        root = home / name
        if not root.is_dir():
            continue
        places = [root]
        with contextlib.suppress(OSError):
            places += sorted(
                place
                for place in (root / "envs").iterdir()
                if place.name.replace("-", "")
                .replace(".", "")
                .replace("_", "")
                .isalnum()
            )[:_MOST_ENVIRONMENTS]
        shut += [
            files.true_path(str(place / spot))
            for place in places
            for spot in _CONDA_SECRETS
            if os.path.lexists(place / spot)
        ]
    return tuple(dict.fromkeys(shut))


def search_path(work: str) -> str:
    """Return where commands are looked for: the project's own first, then the Mac's."""
    home = Path.home()
    places = [
        *(f"{work}/.venv/bin", f"{work}/node_modules/.bin"),
        *("/opt/homebrew/bin", "/usr/local/bin", "/opt/local/bin"),
        *(str(home / name) for name in (".cargo/bin", ".deno/bin", ".bun/bin")),
        *("/Library/TeX/texbin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"),
    ]
    return ":".join(places)


async def run(
    processes: supervisor.ProcessSupervisor,
    command: Sequence[str],
    work: str,
    scratch: str,
    context: security_models.ExecutionContext,
    cancellation: executor.CancellationToken,
    *,
    reads: Sequence[str] = (),
    seconds: float = _SECONDS,
    services: Sequence[str] = (),
    installed: bool = True,
) -> supervisor.ProcessOutcome:
    """Run one command behind the wall. Ask the permission engine first.

    It may write to ``work`` and ``scratch``, read those, installed programs and
    ``reads``, and reach nothing else. ``services`` of macOS are for Voi's own document
    reader only. Without ``installed``, the installed programs stay shut too; Voi's own
    readers need none of them. All paths must be real.
    """
    wall = sandbox.code_profile(
        work,
        (*(programs() if installed else ()), *reads),
        also=(scratch,),
        never=closed(),
        services=services,
    )
    return await processes.run(
        supervisor.CommandTemplate(
            name=TOOL,
            executable=sandbox.SANDBOX_EXEC,
            arguments=("-p", wall, *command),
            risk=security_models.RiskLevel.REVERSIBLE,
            timeout_seconds=seconds,
            max_output_bytes=_OUTPUT,
        ),
        work,
        context,
        cancellation,
        {
            "HOME": scratch,
            "TMPDIR": scratch,
            "PATH": search_path(work),
            "CI": "1",
            "NO_COLOR": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            **offline(scratch),
        },
        private_roots=(work, scratch),
    )


def offline(home: str) -> dict[str, str]:
    """Return settings that tell common tools there is no internet in the room.

    Offline is a fact there. Tools that know it fail fast instead of waiting. Rust's
    tools also need to know where they are installed, and get a writable cache in the
    room's ``home``. Unknown tools simply ignore all of this.
    """
    return {
        "CARGO_NET_OFFLINE": "true",
        "GOFLAGS": "-mod=mod",
        "GOPROXY": "off",
        "npm_config_offline": "true",
        "RUSTUP_HOME": str(Path.home() / ".rustup"),
        "CARGO_HOME": f"{home}/cargo",
    }
