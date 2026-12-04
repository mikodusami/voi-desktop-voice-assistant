"""Probe F9: does Claude Code take a new message from the user in the middle of a job?

Claude Code runs with ``--input-format stream-json``, so its input stays open after the
job. A second message, "the user adds", is written while Claude's first step is under
way. The probe records what Claude sends to the model afterwards: whether the new words
arrive inside the same turn, after it, or never. With ``--replay-user-messages``,
Claude Code also repeats each message on its output when it takes it in.

Free: Claude talks to a fake model on this Mac, with a fake key, a throwaway home and
no other traffic. Nothing reaches Anthropic.

Run: uv run python experiments/steering/probe.py [during|after|closed]

- ``during``: the message comes while the first step runs.
- ``after``: it comes after the first answer.
- ``closed``: no message; the input is closed after the job, as Voi does today.
"""

import asyncio
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

FIRST = "Read note.txt and say what it says."
LATER = "The user adds: skip Amazon."


class Model:
    """A fake model: one tool call, then answers. It notes every request."""

    def __init__(self, note: Path) -> None:
        """Nothing asked yet."""
        self.note = note
        self.requests: list[list[str]] = []
        self.first_seen = asyncio.Event()
        self.go_on = asyncio.Event()

    async def serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Answer one request."""
        head = (await reader.readuntil(b"\r\n\r\n")).decode()
        size = int(head.lower().split("content-length: ")[1].split("\r\n")[0])
        request = json.loads(await reader.readexactly(size))
        if "tools" not in request:
            # A side request, such as a title. Answered, not counted.
            body = _stream(request["model"], {"type": "text", "text": ""}, "x")
        else:
            self.requests.append([_said(m) for m in request["messages"]])
            if len(self.requests) == 1:
                self.first_seen.set()
                await self.go_on.wait()
                block = {
                    "type": "tool_use",
                    "id": "t1",
                    "name": "Read",
                    "input": {},
                }
                body = _stream(request["model"], block, str(self.note))
            else:
                body = _stream(
                    request["model"],
                    {"type": "text", "text": ""},
                    f"answer {len(self.requests)}",
                )
        writer.write(
            b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\n"
            b"connection: close\r\ncontent-length: %d\r\n\r\n%b"
            % (len(body), body.encode())
        )
        await writer.drain()
        writer.close()


def _said(message: dict[str, Any]) -> str:
    """One message, short: who, and what kinds of parts with a little text."""
    content = message["content"]
    if isinstance(content, str):
        return f"{message['role']}: {content[:60]}"
    parts = []
    for part in content:
        kind = part.get("type")
        text = part.get("text") or str(part.get("content", ""))
        parts.append(f"{kind}({text[:60] if kind != 'tool_result' else text[-400:]!r})")
    return f"{message['role']}: " + ", ".join(parts)


def _stream(model: str, block: dict[str, Any], words: str) -> str:
    """The event stream for one answer: a tool call with a path, or some text."""
    if block["type"] == "tool_use":
        delta = {
            "type": "input_json_delta",
            "partial_json": json.dumps({"file_path": words}),
        }
        reason = "tool_use"
    else:
        delta = {"type": "text_delta", "text": words}
        reason = "end_turn"
    message: dict[str, Any] = {
        "id": "m",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    events: list[dict[str, Any]] = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": reason, "stop_sequence": None},
            "usage": {"output_tokens": 1},
        },
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def _user(text: str) -> bytes:
    """One message from the user, as Claude Code reads it."""
    line = {"type": "user", "message": {"role": "user", "content": text}}
    return json.dumps(line).encode() + b"\n"


async def main(mode: str) -> None:
    """Run one job with a fake model and report what happened."""
    home = Path(tempfile.mkdtemp(prefix="voi-steer-"))
    note = home / "note.txt"
    note.write_text("Tea is 4 euros.\n")
    model = Model(note)
    server = await asyncio.start_server(model.serve, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    program = shutil.which("claude")
    if program is None:
        raise SystemExit("Claude Code is not installed")
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "TMPDIR": str(home),
        "CLAUDE_CONFIG_DIR": str(home / "claude"),
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}",
        "ANTHROPIC_API_KEY": "sk-fake",
        "DISABLE_AUTOUPDATER": "1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    claude = await asyncio.create_subprocess_exec(
        program,
        "--print",
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
        "--replay-user-messages",
        "--model",
        "claude-sonnet-4-5",
        "--tools",
        "Read",
        "--permission-mode",
        "bypassPermissions",
        "--no-session-persistence",
        "--setting-sources",
        "",
        "--strict-mcp-config",
        cwd=home,
        env=environment,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    if claude.stdin is None or claude.stdout is None:
        raise SystemExit("no pipes")
    stdin, stdout = claude.stdin, claude.stdout
    stdin.write(_user(FIRST))
    await stdin.drain()
    if mode == "closed":
        stdin.close()
    events: list[str] = []

    async def read() -> None:
        """Note the kind of every line Claude writes."""
        async for raw in stdout:
            line = json.loads(raw)
            kind = line.get("type")
            if kind == "result":
                events.append(f"result({line.get('result', '')!r})")
                if mode == "after" and sum("result" in e for e in events) == 1:
                    stdin.write(_user(LATER))
                    await stdin.drain()
            elif kind == "user" and line.get("isReplay"):
                # Claude Code repeats a message from its input as it takes it in.
                events.append(f"took in({line['message']['content'][:30]!r})")
            elif kind in {"assistant", "user"}:
                parts = line["message"]["content"]
                listed = isinstance(parts, list)
                names = [p.get("type") for p in parts] if listed else []
                events.append(f"{kind}{names}")
            else:
                events.append(f"{kind}:{line.get('subtype', '')}")

    reading = asyncio.ensure_future(read())
    await asyncio.wait_for(model.first_seen.wait(), 60)
    if mode == "during":
        stdin.write(_user(LATER))
        await stdin.drain()
        await asyncio.sleep(1)
    model.go_on.set()
    # Long enough for any further turn to start.
    await asyncio.sleep(8)
    if not stdin.is_closing():
        stdin.close()
    try:
        await asyncio.wait_for(claude.wait(), 30)
    except TimeoutError:
        claude.kill()
        events.append("did not end")
    await reading
    server.close()
    shutil.rmtree(home, ignore_errors=True)
    print(f"mode {mode}: exit {claude.returncode}")
    for number, messages in enumerate(model.requests, 1):
        print(f"  request {number}:")
        for said in messages:
            print(f"    {said}")
    print("  output:", ", ".join(events))


if __name__ == "__main__":
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "during"))
