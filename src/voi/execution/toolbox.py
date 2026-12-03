"""Runs any command, in the locked room and nowhere else.

"Any command" sounds frightening, and outside the room it would be. Inside, a command
sees a copy of one folder, the programs installed on this Mac, and that is all: no
network, no real files, no keys, no other apps, and a clock. This is the same wall that
holds a project's own tests (``agents/sandbox.py``), with less room behind it.

Requirements: R07.2, R13.2, R13.3, R20.1, R20.5; ADR-49.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Final

from voi.agents import sandbox
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import files
from voi.security import models as security_models

__all__ = ["CLOSED", "TOOL", "programs", "run", "search_path"]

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
    "miniconda3",
    "miniforge3",
    "anaconda3",
    "opt/anaconda3",
    "opt/miniconda3",
)
"""Where programs live, for the whole Mac and inside the home folder. No settings, no
keys: ``.cargo/credentials``, for example, is not below any of them."""

CLOSED: Final[tuple[str, ...]] = (
    "/opt/homebrew/var",
    "/opt/homebrew/etc",
    "/usr/local/var",
    "/usr/local/etc",
)
"""Databases and settings of installed services. Those are data, not programs."""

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
) -> supervisor.ProcessOutcome:
    """Run one command behind the wall. Ask the permission engine first.

    It may write to ``work`` and ``scratch``, read those, installed programs and
    ``reads``, and reach nothing else. ``services`` of macOS are for Voi's own document
    reader only. All paths must be real.
    """
    wall = sandbox.code_profile(
        work, (*programs(), *reads), also=(scratch,), never=CLOSED, services=services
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
            # Offline is a fact here. Tools that know it fail fast instead of waiting.
            "CARGO_NET_OFFLINE": "true",
            "GOFLAGS": "-mod=mod",
            "GOPROXY": "off",
            "npm_config_offline": "true",
            "RUSTUP_HOME": str(Path.home() / ".rustup"),
            "CARGO_HOME": f"{scratch}/cargo",
        },
    )
