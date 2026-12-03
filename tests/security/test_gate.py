"""The browser's guest list, without a browser (R13.2, R18.3, R18.4; P16)."""

import asyncio
from collections.abc import Sequence
from typing import Any

import pytest

from voi.browser import gate


@pytest.mark.parametrize(
    ("said", "site"),
    [
        ("example.com", "example.com"),
        (" WWW.Example.com ", "example.com"),
        ("https://shop.example.com/a?b#c", "shop.example.com"),
        ("example.com:443", "example.com"),
        ("https://user:pw@example.com/", "example.com"),
        ("bücher.de", "xn--bcher-kva.de"),
    ],
)
def test_names_of_sites(said: str, site: str) -> None:
    """However it is said, the plain name comes out."""
    assert gate.clean_site(said) == site


@pytest.mark.parametrize(
    "said",
    [
        *("", "localhost", "router", "127.0.0.1", "http://[::1]/", "10.0.0.1", "1.2"),
        *("printer.local", "a.internal", "example.com.", "..", "a b.com", "-a.com"),
        *("x" * 300 + ".com", "example.c", "exa_mple.com", "://", "a.onion"),
    ],
)
def test_what_is_no_public_site(said: str) -> None:
    """Numbers, local names and nonsense."""
    if said == "example.com.":
        assert gate.clean_site(said) == "example.com"
        return
    with pytest.raises(gate.SiteError):
        gate.clean_site(said)


def test_belonging_to_a_site() -> None:
    """Below it counts. Looking like it does not."""
    sites = ("example.com",)
    for host in ("example.com", "a.b.example.com", "EXAMPLE.com."):
        assert gate.site_of(host, sites) == "example.com"
    for host in ("notexample.com", "example.com.evil.org", "com", "", "xample.com"):
        assert gate.site_of(host, sites) is None


async def _knock(door: gate.Gate, line: str) -> bytes:
    """Send one request line and return the first answer."""
    reader, writer = await asyncio.open_connection("127.0.0.1", door.port)
    writer.write(f"{line}\r\nhost: x\r\n\r\n".encode())
    try:
        async with asyncio.timeout(5):
            return await reader.read(100)
    finally:
        writer.close()


@pytest.mark.asyncio
async def test_only_listed_encrypted_and_public() -> None:
    """The check and the connection use the same address, so it cannot be swapped."""
    connected: list[tuple[str, int]] = []
    answers: dict[str, Sequence[str]] = {
        "example.com": ("93.184.215.14",),
        "cdn.example.net": ("2606:2800:220:1::1",),
        "home.example.com": ("93.184.215.14", "192.168.1.1"),
    }

    async def look_up(host: str) -> Sequence[str]:
        """Answer from a list."""
        return answers.get(host, ())

    async def connect(address: str, port: int) -> Any:
        """Note it, and be unreachable."""
        connected.append((address, port))
        raise OSError

    helpers = {"example.com": ["cdn.example.net"], "other.org": ["evil.org"]}
    async with gate.Gate(["example.com"], helpers, look_up, connect) as door:
        for line in (
            "CONNECT evil.org:443 HTTP/1.1",
            "CONNECT example.com:80 HTTP/1.1",
            "CONNECT example.com:22 HTTP/1.1",
            "CONNECT example.com HTTP/1.1",
            "CONNECT 127.0.0.1:443 HTTP/1.1",
            "GET http://example.com/ HTTP/1.1",
            "CONNECT home.example.com:443 HTTP/1.1",
            "CONNECT gone.example.com:443 HTTP/1.1",
            "nonsense",
        ):
            assert b"403" in await _knock(door, line), line
        assert connected == []
        for host in ("example.com", "cdn.example.net"):
            await _knock(door, f"CONNECT {host}:443 HTTP/1.1")
        assert connected == [
            ("93.184.215.14", 443),
            ("2606:2800:220:1::1", 443),
        ]
        assert door.refused["evil.org"] == 1


@pytest.mark.parametrize(
    "address",
    [
        *("127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.0.1", "169.254.169.254"),
        *(
            "0.0.0.0",  # noqa: S104
            "100.64.0.1",
            "224.0.0.1",
            "255.255.255.255",
            "::1",
            "fe80::1%en0",
        ),
        *("fc00::1", "::ffff:127.0.0.1", "2002:7f00:1::", "2001:0:1::", "nonsense"),
    ],
)
def test_local_addresses(address: str) -> None:
    """Every disguise of "here" and "next door"."""
    assert not gate._is_public(address)


@pytest.mark.asyncio
async def test_bytes_pass_both_ways() -> None:
    """Once let through, the gate only carries.

    And it cuts everything when it closes.
    """

    async def echo(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Say it again."""
        while piece := await reader.read(100):
            writer.write(piece)
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(echo, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]

    async def look_up(_host: str) -> Sequence[str]:
        """Exist."""
        return ("93.184.215.14",)

    async def connect(_address: str, _port: int) -> gate.Streams:
        """Be the echo."""
        return await asyncio.open_connection("127.0.0.1", port)

    async with gate.Gate(["example.com"], None, look_up, connect) as door:
        reader, writer = await asyncio.open_connection("127.0.0.1", door.port)
        writer.write(b"CONNECT example.com:443 HTTP/1.1\r\n\r\n")
        assert b"200" in await reader.readuntil(b"\r\n\r\n")
        writer.write(b"hello")
        assert await reader.readexactly(5) == b"hello"
    assert await reader.read() == b""
    writer.close()
    server.close()
    await gate.Gate([]).__aexit__()
