"""A little internet on this Mac: encrypted pages for names that do not exist."""

import asyncio
import ssl
import subprocess
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from voi.browser import gate

FLAGS = ("--ignore-certificate-errors", "--use-mock-keychain")
"""Only for tests: our certificate is home-made, and no Keychain is touched."""


class FakeWeb:
    """Serves ``pages``: a host with a path, and a status with HTML or a redirect."""

    def __init__(self) -> None:
        """Nothing there yet."""
        self.pages: dict[str, tuple[int, str]] = {}
        self.asked: list[str] = []
        self.port = 0

    def add(self, address: str, html: str, status: int = 200) -> None:
        """Put a page online. With status 302, ``html`` is where it leads."""
        self.pages[address] = (status, html)

    async def serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Answer one request."""
        try:
            head = (await reader.readuntil(b"\r\n\r\n")).decode()
            method, path, _ = head.split("\r\n")[0].split(" ")
            host = head.lower().split("\r\nhost: ")[1].split("\r\n")[0]
            self.asked.append(f"{method} {host}{path}")
            status, html = self.pages.get(f"{host}{path}", (404, "nothing here"))
            more = f"location: {html}\r\n" if status == 302 else ""
            body = html.encode()
            answer = (
                f"HTTP/1.1 {status} x\r\ncontent-type: text/html; charset=utf-8\r\n"
                f"{more}connection: close\r\ncontent-length: {len(body)}\r\n\r\n"
            )
            writer.write(answer.encode() + body)
            await writer.drain()
        except (OSError, asyncio.IncompleteReadError, ValueError, IndexError):
            pass
        finally:
            writer.close()

    def make_gate(self, sites: Sequence[str], helpers: Any = None) -> gate.Gate:
        """Build a real gate whose internet is this one."""

        async def look_up(_host: str) -> Sequence[str]:
            """Every name exists."""
            return ("93.184.215.14",)

        async def connect(_address: str, _port: int) -> gate.Streams:
            """Every address is here."""
            return await asyncio.open_connection("127.0.0.1", self.port)

        return gate.Gate(sites, helpers, look_up, connect)


@asynccontextmanager
async def fake_web(folder: Path) -> AsyncIterator[FakeWeb]:
    """Go online, and offline again."""
    key, certificate = folder / "k.pem", folder / "c.pem"
    await asyncio.to_thread(
        subprocess.run,
        (
            *("/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes"),
            *("-keyout", str(key), "-out", str(certificate), "-days", "2"),
            *("-subj", "/CN=fake"),
        ),
        check=True,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    web = FakeWeb()
    server = await asyncio.start_server(web.serve, "127.0.0.1", 0, ssl=context)
    web.port = server.sockets[0].getsockname()[1]
    try:
        yield web
    finally:
        server.close()
