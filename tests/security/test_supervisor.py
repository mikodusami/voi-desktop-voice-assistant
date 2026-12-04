"""Tests for :mod:`voi.runtime.supervisor` with real processes.

Programs are small Python scripts run by this interpreter.

:requirements: R06, R07.2, R13, R16; properties P02 and P06.
"""

import asyncio
import os
import signal
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from voi.memory.state_store import StateStore
from voi.orchestration.executor import CancellationToken
from voi.runtime.process_identity import process_group_of, process_start
from voi.runtime.supervisor import (
    CommandError,
    CommandTemplate,
    ManagedProcess,
    ProcessOutcome,
    ProcessSupervisor,
)
from voi.security.models import ExecutionContext, RiskLevel

PYTHON = os.path.realpath(sys.executable)

# Starts a child that ignores SIGTERM, prints its PID and waits.
_WITH_CHILD = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", {child!r}], {options})
print(child.pid, flush=True)
{after}
"""
_STUBBORN = (
    "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"
)


def python(code: str, **fields: Any) -> CommandTemplate:
    """Return a template that runs ``code``."""
    return CommandTemplate(
        name="test", executable=PYTHON, arguments=("-c", code), **fields
    )


class Runner:
    """Runs templates for one attempt."""

    def __init__(self, store: StateStore, workspace: Path) -> None:
        """Create a supervisor with short limits."""
        self.store = store
        self.supervisor = ProcessSupervisor(store, term_seconds=0.3, kill_seconds=1.0)
        self.workspace = str(workspace.resolve())
        self.context = ExecutionContext(task_id=uuid4(), attempt_id=uuid4(), revision=1)
        self.token = CancellationToken()

    async def run(self, template: CommandTemplate) -> ProcessOutcome:
        """Run one template."""
        return await self.supervisor.run(
            template, self.workspace, self.context, self.token
        )

    async def unended(self) -> list[ManagedProcess]:
        """Return recorded processes that have not been verified as ended."""
        return await self.supervisor._unended(self.context.attempt_id)


@pytest.fixture
def runner(store: StateStore, tmp_path: Path) -> Runner:
    """Return a runner in a temporary workspace."""
    return Runner(store, tmp_path)


@pytest.fixture
def strays() -> Iterator[list[int]]:
    """Collect PIDs that a test must not leave behind."""
    pids: list[int] = []
    yield pids
    for pid in pids:
        if process_start(pid) is not None:
            os.kill(pid, signal.SIGKILL)


def _alive(pid: int) -> bool:
    """Return whether a process is still running."""
    return process_start(pid) is not None


# ---------------------------------------------------------------------------
# What may run
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "executable",
    ["/bin/sh", "/bin/zsh", "/bin/BASH", "/usr/bin/sudo", "/usr/bin/osascript", "ls"],
)
def test_shells_and_privilege_tools_have_no_template(executable: str) -> None:
    """Configuration cannot register a shell or a relative program."""
    with pytest.raises(ValidationError):
        CommandTemplate(name="x", executable=executable)


@pytest.mark.asyncio
async def test_unsafe_executables_and_workspaces_are_refused(
    runner: Runner, tmp_path: Path
) -> None:
    """Nothing is started for a missing, replaceable or disguised program."""
    writable = tmp_path / "writable"
    writable.write_bytes(b"#!/bin/sh\n")
    writable.chmod(0o777)
    shared = tmp_path / "shared"
    shared.write_bytes(b"#!/usr/bin/true\n")
    shared.chmod(0o775)
    plain = tmp_path / "plain"
    plain.touch()
    (tmp_path / "shell").symlink_to("/bin/zsh")
    unrunnable = tmp_path / "unrunnable"
    unrunnable.write_bytes(b"not a program")
    unrunnable.chmod(0o755)
    for name in ("missing", "writable", "shared", "plain", "shell", "unrunnable"):
        with pytest.raises(CommandError):
            await runner.run(CommandTemplate(name="x", executable=str(tmp_path / name)))
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    runner.workspace += "/link"
    with pytest.raises(CommandError, match="workspace"):
        await runner.run(python("pass"))
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_no_descriptors_leak(runner: Runner) -> None:
    """Repeated runs leave no open files behind."""
    await runner.run(python("pass"))
    await asyncio.sleep(0.05)
    before = len(os.listdir("/dev/fd"))
    for _ in range(5):
        await runner.run(python("print('x')"))
    await asyncio.sleep(0.05)
    assert len(os.listdir("/dev/fd")) <= before


def test_operation_describes_the_exact_command() -> None:
    """The permission engine sees the program, its arguments and the folder."""
    operation = python("pass", risk=RiskLevel.REVERSIBLE).operation("/project")

    assert operation.arguments == (PYTHON, "-c", "pass")
    assert (operation.reads, operation.writes) == (("/project",), ("/project",))
    assert python("", risk=RiskLevel.READ_ONLY).operation("/p").writes == ()


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_result_is_the_real_outcome(runner: Runner) -> None:
    """Exit code and both streams are reported, and the record is closed."""
    outcome = await runner.run(
        python("import os,sys; print(os.getcwd()); print('e',file=sys.stderr); exit(3)")
    )

    assert outcome.exit_code == 3
    assert outcome.stdout.decode().strip() == runner.workspace
    assert outcome.stderr == b"e\n"
    assert (outcome.verified, outcome.stopped, outcome.truncated) == (
        True,
        False,
        False,
    )
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_environment_has_no_secrets(
    runner: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only four harmless variables reach the program, and HOME is not yours."""
    monkeypatch.setenv("GEMINI_API_KEY", "sk-test-SECRET")

    outcome = await runner.run(
        python("import os; print(sorted(os.environ)); print(os.environ['HOME'])")
    )

    names, home = outcome.stdout.decode().splitlines()
    # macOS itself adds __CF_USER_TEXT_ENCODING; Python may add LC_CTYPE.
    added = {"__CF_USER_TEXT_ENCODING", "LC_CTYPE"}
    assert set(eval(names)) - added == {  # noqa: S307
        "HOME",
        "LANG",
        "PATH",
        "TMPDIR",
        "VOI_RUN_ID",
    }
    assert home != os.environ["HOME"]
    assert "voi-run-" in home
    assert not os.access(home, os.F_OK)


@pytest.mark.asyncio
async def test_a_full_home_is_cleared_without_stopping_voi(runner: Runner) -> None:
    """Even a folder that the program locked against writing goes."""
    outcome = await runner.run(
        python(
            "import os; d = os.environ['HOME'] + '/cache/sub'; os.makedirs(d);"
            " open(d + '/f', 'w').write('x'); os.chmod(d, 0o555);"
            " print(os.environ['HOME'])"
        )
    )
    home = outcome.stdout.decode().strip()
    assert "voi-run-" in home
    assert not os.access(home, os.F_OK)


@pytest.mark.asyncio
async def test_huge_output_is_bounded_and_does_not_block(runner: Runner) -> None:
    """The program finishes although most of its output is discarded."""
    outcome = await runner.run(
        python("import sys; sys.stdout.write('x'*5_000_000)", max_output_bytes=1000)
    )

    assert (len(outcome.stdout), outcome.truncated, outcome.exit_code) == (
        1000,
        True,
        0,
    )


# ---------------------------------------------------------------------------
# Stopping
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["timeout", "cancel"])
async def test_stubborn_program_and_child_are_killed(
    runner: Runner, strays: list[int], reason: str
) -> None:
    """Both ignore SIGTERM; SIGKILL to the group ends them, and that is verified."""
    code = _WITH_CHILD.format(child=_STUBBORN, options="", after=_STUBBORN)
    template = python(code, timeout_seconds=0.7 if reason == "timeout" else 60)
    if reason == "cancel":
        asyncio.get_running_loop().call_later(0.7, runner.token.cancel)

    outcome = await runner.run(template)

    strays.append(int(outcome.stdout))
    assert (outcome.stopped, outcome.verified) == (True, True)
    assert outcome.timed_out == (reason == "timeout")
    assert outcome.exit_code == -signal.SIGKILL
    assert not _alive(strays[0])
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_child_left_behind_after_a_normal_exit_is_stopped(
    runner: Runner, strays: list[int]
) -> None:
    """A background child in the group does not survive its parent."""
    options = "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL"
    outcome = await runner.run(
        python(_WITH_CHILD.format(child=_STUBBORN, options=options, after=""))
    )

    strays.append(int(outcome.stdout))
    assert (outcome.exit_code, outcome.verified) == (0, True)
    assert not _alive(strays[0])


@pytest.mark.asyncio
async def test_escaped_setsid_child_is_caught_and_killed(
    runner: Runner, strays: list[int]
) -> None:
    """A child that starts its own session is caught by the sweep and killed."""
    outcome = await runner.run(
        python(
            _WITH_CHILD.format(
                child=_STUBBORN, options="start_new_session=True", after=""
            )
        )
    )

    strays.append(int(outcome.stdout))
    assert not _alive(strays[0])
    assert outcome.verified
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_double_forked_setsid_daemon_is_caught_by_run_tag(
    runner: Runner, strays: list[int]
) -> None:
    """A double-forked child reparented to PID 1 with closed pipes is still caught."""
    # Spawn an intermediate process that spawns a stubborn grandchild in its own
    # session with DEVNULL, prints the grandchild PID, and exits immediately.
    code = f"""
import os, subprocess, sys
mid = subprocess.Popen(
    [sys.executable, "-c",
     "import subprocess, sys; "
     "gc = subprocess.Popen([sys.executable, '-c', {_STUBBORN!r}], "
     "start_new_session=True, stdin=subprocess.DEVNULL, "
     "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
     "print(gc.pid, flush=True)"],
    stdout=subprocess.PIPE,
)
pid_bytes, _ = mid.communicate()
print(pid_bytes.decode().strip(), flush=True)
"""
    outcome = await runner.run(python(code))

    strays.append(int(outcome.stdout.strip()))
    assert not _alive(strays[0])
    assert outcome.verified
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_clearenv_escaped_child_in_private_home_is_caught_by_cwd(
    runner: Runner, strays: list[int]
) -> None:
    """An escaped child that wiped its env is caught if its CWD is the run home."""
    code = f"""
import os, subprocess, sys
child = subprocess.Popen(
    [sys.executable, "-c", {_STUBBORN!r}],
    start_new_session=True,
    cwd=os.environ["HOME"],
    env={{}},
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
print(child.pid, flush=True)
"""
    outcome = await runner.run(python(code))

    strays.append(int(outcome.stdout.strip()))
    assert not _alive(strays[0])
    assert outcome.verified
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_fully_cloaked_child_holding_output_is_reported_unverified(
    runner: Runner, strays: list[int]
) -> None:
    """A fully cloaked child that keeps stdout open still fails verification."""
    # Even when a process defeats every unprivileged identifier on macOS, keeping the
    # output pipe open still prevents Voi from falsely claiming verification.
    code = f"""
import os, subprocess, sys
child = subprocess.Popen(
    [sys.executable, "-c", {_STUBBORN!r}],
    start_new_session=True,
    cwd="/",
    env={{}},
)
print(child.pid, flush=True)
"""
    # Let the parent exit before Voi sweeps so parent-tree ancestry is also broken.
    outcome = await runner.run(python(code))

    strays.append(int(outcome.stdout.strip()))
    assert _alive(strays[0])
    assert not outcome.verified
    assert len(await runner.unended()) == 1


@pytest.mark.asyncio
async def test_escaped_sweep_never_touches_unrelated_process(
    runner: Runner, strays: list[int]
) -> None:
    """An unrelated same-user process running alongside a job is left alone."""
    bystander = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    strays.append(bystander.pid)
    outcome = await runner.run(
        python(
            _WITH_CHILD.format(
                child=_STUBBORN, options="start_new_session=True", after=""
            )
        )
    )
    strays.append(int(outcome.stdout))
    assert not _alive(strays[1])
    assert bystander.poll() is None
    bystander.kill()
    bystander.wait()


@pytest.mark.asyncio
async def test_escaped_child_is_stopped_after_restart_by_run_tag(
    runner: Runner, strays: list[int]
) -> None:
    """After a simulated restart, ``stop_attempt`` sweeps tagged escaped survivors."""
    run_id = uuid4().hex
    leader = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", "import time; time.sleep(60)"],
        start_new_session=True,
        env={**os.environ, "VOI_RUN_ID": run_id},
    )
    strays.append(leader.pid)
    identity = process_start(leader.pid)
    escaped = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", _STUBBORN],
        start_new_session=True,
        env={**os.environ, "VOI_RUN_ID": run_id},
    )
    strays.append(escaped.pid)
    await runner.supervisor._record(leader.pid, identity, runner.context, run_id=run_id)
    # Kill only the leader first, simulating a crash where the leader died but a
    # setsid() child survived.
    leader.kill()
    leader.wait()

    assert await runner.supervisor.stop_attempt(runner.context.attempt_id)
    assert not _alive(escaped.pid)
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_cancelled_caller_still_stops_the_process(
    runner: Runner, tmp_path: Path
) -> None:
    """Cancelling the coroutine raises only after the process has ended."""
    running = asyncio.ensure_future(
        runner.run(
            python(
                f"import os,time; open('pid','w').write(str(os.getpid()));{_STUBBORN}"
            )
        )
    )
    async with asyncio.timeout(10):
        while not (tmp_path / "pid").exists() or not (tmp_path / "pid").read_text():  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    pid = int((tmp_path / "pid").read_text())
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    assert not _alive(pid)
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_cancellation_during_cleanup_is_not_lost(
    runner: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelling while the end is being verified waits for it, then applies."""
    cleaning = asyncio.Event()
    finished: list[bool] = []
    real = runner.supervisor._finish

    async def slow(*arguments: Any, **keywords: Any) -> bool:
        """Announce the clean-up, give the test time to cancel, then do it."""
        cleaning.set()
        await asyncio.sleep(0.05)
        finished.append(await real(*arguments, **keywords))
        return finished[0]

    monkeypatch.setattr(runner.supervisor, "_finish", slow)
    running = asyncio.ensure_future(runner.run(python("pass")))
    await cleaning.wait()
    running.cancel()

    with pytest.raises(asyncio.CancelledError):
        await running
    assert finished == [True]
    assert await runner.unended() == []


@pytest.mark.asyncio
@pytest.mark.parametrize(("arrives", "verified"), [(True, True), (False, False)])
async def test_late_exit_notice_is_waited_for(
    runner: Runner, arrives: bool, verified: bool
) -> None:
    """The process is gone but the paperwork is late: wait a moment, not forever."""
    gone = await asyncio.create_subprocess_exec(
        PYTHON, "-c", "", start_new_session=True
    )
    await gone.wait()
    loop = asyncio.get_running_loop()
    ended: asyncio.Future[int] = loop.create_future()
    output: asyncio.Future[None] = loop.create_future()
    output.set_result(None)
    if arrives:
        loop.call_later(0.05, ended.set_result, 0)

    assert await runner.supervisor._finish(gone.pid, None, ended, [output]) is verified


@pytest.mark.asyncio
async def test_second_cancellation_cannot_skip_the_paperwork(
    runner: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelling twice still leaves the stored record marked as ended."""
    recording = asyncio.Event()
    real = runner.supervisor._mark_ended

    async def slow(record: ManagedProcess) -> None:
        """Announce the recording and give the test time to interrupt it."""
        recording.set()
        await asyncio.sleep(0.05)
        await real(record)

    monkeypatch.setattr(runner.supervisor, "_mark_ended", slow)
    running = asyncio.ensure_future(runner.run(python("import time; time.sleep(60)")))
    async with asyncio.timeout(10):
        while not await runner.unended():  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    running.cancel()
    await recording.wait()
    running.cancel()

    with pytest.raises(asyncio.CancelledError):
        await running
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_unrecordable_process_is_stopped(
    runner: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If ownership cannot be stored, the process must not keep running."""
    pids: list[int] = []

    async def broken(
        pid: int, _identity: str | None, _context: ExecutionContext, **_extra: Any
    ) -> ManagedProcess:
        """Fail as a full disk would."""
        pids.append(pid)
        raise OSError("disk")

    monkeypatch.setattr(runner.supervisor, "_record", broken)
    with pytest.raises(OSError, match="disk"):
        await runner.run(python("import time; time.sleep(60)"))
    assert not _alive(pids[0])


@pytest.mark.asyncio
async def test_already_cancelled_execution_starts_nothing(runner: Runner) -> None:
    """A stop requested before the start wins."""
    runner.token.cancel()
    with pytest.raises(CommandError, match="being stopped"):
        await runner.run(python("pass"))


# ---------------------------------------------------------------------------
# After a restart (R16.2)
# ---------------------------------------------------------------------------


async def _remember(runner: Runner, pid: int, identity: str | None = None) -> None:
    """Store a process as if an earlier Voi had started it."""
    await runner.supervisor._record(pid, identity or process_start(pid), runner.context)


@pytest.mark.asyncio
async def test_recorded_process_is_stopped_after_restart(
    runner: Runner, strays: list[int]
) -> None:
    """The right process is recognised by its start time and stopped."""
    process = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    strays.append(process.pid)
    assert process_group_of(process.pid) == process.pid
    await _remember(runner, process.pid)
    reaper = asyncio.ensure_future(asyncio.to_thread(process.wait))

    assert await runner.supervisor.stop_attempt(runner.context.attempt_id)
    assert await reaper == -signal.SIGTERM
    assert await runner.supervisor.stop_attempt(runner.context.attempt_id)


@pytest.mark.asyncio
async def test_reused_pid_is_never_signalled(runner: Runner, strays: list[int]) -> None:
    """An unrelated program that inherited the PID is left alone."""
    innocent = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    strays.append(innocent.pid)
    await _remember(runner, innocent.pid, identity="1.000000")

    assert await runner.supervisor.stop_attempt(runner.context.attempt_id)
    await asyncio.sleep(0.1)
    assert innocent.poll() is None
    innocent.kill()
    innocent.wait()


@pytest.mark.asyncio
async def test_an_unknown_start_proves_nothing(
    runner: Runner, strays: list[int]
) -> None:
    """Without a noted start, a live process may be ours or not.

    It is never signalled, and never called ended while its group lives.
    """
    unknown = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    strays.append(unknown.pid)
    await runner.supervisor._record(unknown.pid, None, runner.context)

    assert not await runner.supervisor.stop_attempt(runner.context.attempt_id)
    await asyncio.sleep(0.1)
    assert unknown.poll() is None
    unknown.kill()
    unknown.wait()
    assert await runner.supervisor.stop_attempt(runner.context.attempt_id)


@pytest.mark.asyncio
async def test_orphans_without_a_leader_are_reported_not_signalled(
    runner: Runner, strays: list[int]
) -> None:
    """If only unidentifiable group members remain, the stop is unverified."""
    options = "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL"
    leader = subprocess.Popen(  # noqa: ASYNC220, S603
        [PYTHON, "-c", _WITH_CHILD.format(child=_STUBBORN, options=options, after="")],
        start_new_session=True,
        stdout=subprocess.PIPE,
    )
    await _remember(runner, leader.pid)
    output, _ = leader.communicate()
    strays.append(int(output))

    assert not await runner.supervisor.stop_attempt(runner.context.attempt_id)
    assert _alive(strays[0])


@pytest.mark.asyncio
async def test_output_can_be_watched_as_it_comes(runner: Runner) -> None:
    """Also what is not kept. A watcher that falls over stops nothing."""
    pieces: list[bytes] = []
    template = python("print('x' * 5000)", max_output_bytes=10)
    seen = await runner.supervisor.run(
        template,
        runner.workspace,
        runner.context,
        runner.token,
        None,
        pieces.append,
    )
    assert (len(b"".join(pieces)), len(seen.stdout), seen.truncated) == (5001, 10, True)

    def broken(_piece: bytes) -> None:
        """Fall over."""
        raise RuntimeError

    again = await runner.supervisor.run(
        python("print('fine')"),
        runner.workspace,
        runner.context,
        runner.token,
        None,
        broken,
    )
    assert (again.exit_code, again.stdout) == (0, b"fine\n")


@pytest.mark.asyncio
async def test_a_program_can_be_given_an_input(runner: Runner) -> None:
    """It reads what Voi writes, until Voi closes the writing end (D-101)."""
    reading, writing = os.pipe()
    os.write(writing, b"skip Amazon\n")
    os.close(writing)
    seen = await runner.supervisor.run(
        python("import sys; print(sys.stdin.read().upper(), end='')"),
        runner.workspace,
        runner.context,
        runner.token,
        stdin=reading,
    )
    assert (seen.exit_code, seen.stdout) == (0, b"SKIP AMAZON\n")
    # Handed over: Voi's copy of the reading end is closed.
    with pytest.raises(OSError):
        os.fstat(reading)


@pytest.mark.asyncio
async def test_without_an_input_a_program_reads_nothing(runner: Runner) -> None:
    """As before: the input is empty, not Voi's own."""
    seen = await runner.run(python("import sys; print(repr(sys.stdin.read()))"))
    assert seen.stdout == b"''\n"


@pytest.mark.asyncio
async def test_an_open_input_does_not_stop_a_stop(runner: Runner) -> None:
    """A program waiting on its input is stopped like any other, with proof."""
    reading, writing = os.pipe()
    try:
        running = asyncio.ensure_future(
            runner.supervisor.run(
                python("import sys; sys.stdin.read()"),
                runner.workspace,
                runner.context,
                runner.token,
                stdin=reading,
            )
        )
        await asyncio.sleep(0.3)
        runner.token.cancel()
        seen = await running
    finally:
        os.close(writing)
    assert (seen.stopped, seen.timed_out, seen.verified) == (True, False, True)
    assert await runner.unended() == []


@pytest.mark.asyncio
async def test_an_input_is_closed_even_if_the_start_fails(runner: Runner) -> None:
    """A program that cannot start leaves no open copy of the input behind."""
    reading, writing = os.pipe()
    os.close(writing)
    runner.token.cancel()
    with pytest.raises(CommandError):
        await runner.supervisor.run(
            python("pass"),
            runner.workspace,
            runner.context,
            runner.token,
            stdin=reading,
        )
    with pytest.raises(OSError):
        os.fstat(reading)


# ---------------------------------------------------------------------------
# Disk quota watchdog
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_disk_quota_kills_runaway_writer(
    runner: Runner, store: StateStore
) -> None:
    """A process that fills its temporary home past the byte cap is stopped."""
    supervisor = ProcessSupervisor(
        store,
        term_seconds=0.2,
        kill_seconds=0.8,
        max_disk_bytes=64 * 1024,
        quota_poll_seconds=0.03,
    )
    context = ExecutionContext(task_id=uuid4(), attempt_id=uuid4(), revision=1)
    token = CancellationToken()
    code = (
        "import os, time\n"
        "p = os.path.join(os.environ['HOME'], 'blob')\n"
        "with open(p, 'wb') as f:\n"
        "    f.write(b'x' * (256 * 1024))\n"
        "    f.flush()\n"
        "    os.fsync(f.fileno())\n"
        "print(os.environ['HOME'], flush=True)\n"
        "time.sleep(30)\n"
    )
    outcome = await supervisor.run(python(code), runner.workspace, context, token)

    home = outcome.stdout.decode().strip()
    assert (outcome.stopped, outcome.quota_exceeded, outcome.timed_out) == (
        True,
        True,
        False,
    )
    assert outcome.verified
    assert not token.is_cancelled
    assert home and not os.access(home, os.F_OK)


@pytest.mark.asyncio
async def test_disk_quota_kills_inode_bomb_in_private_root(
    runner: Runner, store: StateStore
) -> None:
    """Creating too many files inside a private root triggers the quota watchdog."""
    room = f"{runner.workspace}/room"
    os.mkdir(room)
    supervisor = ProcessSupervisor(
        store,
        term_seconds=0.2,
        kill_seconds=0.8,
        max_disk_entries=25,
        quota_poll_seconds=0.03,
    )
    context = ExecutionContext(task_id=uuid4(), attempt_id=uuid4(), revision=1)
    token = CancellationToken()
    code = (
        f"import os, time\n"
        f"for i in range(60):\n"
        f"    open(os.path.join({room!r}, f'f{{i}}'), 'w').close()\n"
        f"time.sleep(30)\n"
    )
    outcome = await supervisor.run(
        python(code),
        room,
        context,
        token,
        private_roots=(room,),
    )

    assert (outcome.stopped, outcome.quota_exceeded, outcome.timed_out) == (
        True,
        True,
        False,
    )
    assert outcome.verified
