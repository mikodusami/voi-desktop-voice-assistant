"""The browser's only way to the internet, with a guest list.

Chrome is told to send everything through this little proxy. The proxy lets a connection
out only if the host belongs to the job's sites, only encrypted, and only to a public
address that the proxy looked up itself. Your router, your printer and other programs on
this Mac are not public.

What is refused is counted by name, so that the job can say "this page also wanted...".

Requirements: R13.2, R13.3, R18.3, R18.4.
"""

import asyncio
import ipaddress
import logging
import re
import socket
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from typing import Any, Final

__all__ = ["Gate", "SiteError", "clean_site", "site_of"]

_HOST: Final[re.Pattern[str]] = re.compile(
    r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]"
)
_LOCAL_ENDINGS: Final[tuple[str, ...]] = (
    *(".local", ".localhost", ".internal", ".lan", ".home", ".corp", ".intranet"),
    *(".arpa", ".test", ".invalid", ".onion"),
)
_NAT64: Final = ipaddress.ip_network("64:ff9b::/96")
_NEVER: Final = tuple(
    ipaddress.ip_network(n) for n in ("64:ff9b:1::/48", "::ffff:0:0/96", "::/96")
)
_MAX_HEAD: Final[int] = 16 * 1024
_LINGER: Final[float] = 60.0
_MOST: Final[int] = 200
_SECONDS: Final[float] = 15.0

_log = logging.getLogger(__name__)

Streams = tuple[asyncio.StreamReader, asyncio.StreamWriter]


class SiteError(Exception):
    """A site cannot be used. The message is safe to show."""


def clean_site(text: str) -> str:
    """Return a site's plain name, such as ``example.com``, from what somebody said.

    An address is fine too; only its host counts. Raises ``SiteError`` for numbers,
    local names and nonsense.
    """
    host = text.strip().casefold()
    host = host.partition("://")[2] or host
    host = re.split(r"[/?#]", host, maxsplit=1)[0].rpartition("@")[2]
    host = host.partition(":")[0].strip(".")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise SiteError("that is not the name of a website") from None
    host = host.removeprefix("www.")
    if not _HOST.fullmatch(host) or host.endswith(_LOCAL_ENDINGS):
        raise SiteError("that is not the name of a public website")
    return host


def site_of(host: str, sites: Iterable[str]) -> str | None:
    """Return the site that a host belongs to: the site itself or something below it."""
    host = host.casefold().rstrip(".")
    return next((s for s in sites if host == s or host.endswith(f".{s}")), None)


async def _look_up(host: str) -> Sequence[str]:
    """Ask for a host's addresses."""
    loop = asyncio.get_running_loop()
    found = await loop.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return tuple(dict.fromkeys(str(entry[4][0]) for entry in found))


def _is_public(address: str) -> bool:
    """Return whether an address is out on the real internet."""
    try:
        number = ipaddress.ip_address(address.partition("%")[0])
    except ValueError:
        return False
    if isinstance(number, ipaddress.IPv6Address):
        if number in _NAT64:
            # A network that only speaks IPv6 wraps IPv4 addresses like this. Judge
            # the address inside, so that 64:ff9b::192.168.1.1 is your router again.
            return _is_public(str(ipaddress.IPv4Address(int(number) & 0xFFFFFFFF)))
        inner = number.ipv4_mapped or number.sixtofour
        if inner is not None or number.teredo is not None:
            return False
        if any(number in network for network in _NEVER):
            return False
    return number.is_global and not number.is_reserved and not number.is_multicast


class Gate:
    """The proxy for one browser job. Use it with ``async with``."""

    def __init__(
        self,
        sites: Sequence[str],
        helpers: Mapping[str, Sequence[str]] | None = None,
        look_up: Callable[[str], Awaitable[Sequence[str]]] = _look_up,
        connect: Callable[[str, int], Awaitable[Streams]] = asyncio.open_connection,
        is_public: Callable[[str], bool] = _is_public,
    ) -> None:
        """Write the guest list.

        ``helpers`` names further hosts that a site cannot work without, such as the one
        for its pictures. The rest are replaced in tests.
        """
        known = helpers or {}
        self.sites = tuple(sites)
        self._allowed = {*sites, *(h for site in sites for h in known.get(site, ()))}
        self._look_up = look_up
        self._connect = connect
        self._is_public = is_public
        self._server: asyncio.Server | None = None
        self._visitors: set[asyncio.Task[Any]] = set()
        self.refused: Counter[str] = Counter()
        self.port = 0

    async def __aenter__(self) -> "Gate":
        """Open on a free port that only this Mac can reach."""
        self._server = await asyncio.start_server(
            self._serve, "127.0.0.1", 0, limit=_MAX_HEAD
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_error: object) -> None:
        """Close, and cut every connection."""
        if self._server is None:
            return
        self._server.close()
        for visitor in self._visitors:
            visitor.cancel()
        await asyncio.gather(*self._visitors, return_exceptions=True)

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Check one connection and, if it is on the list, let it through."""
        if len(self._visitors) >= _MOST:
            writer.close()
            return
        if (visitor := asyncio.current_task()) is not None:
            self._visitors.add(visitor)
            visitor.add_done_callback(self._visitors.discard)
        outgoing: asyncio.StreamWriter | None = None
        try:
            async with asyncio.timeout(_SECONDS):
                head = await reader.readuntil(b"\r\n\r\n")
                host = self._check(head.split(b"\r\n", 1)[0])
                found = None if host is None else await self._open(host)
                if found is None:
                    writer.write(b"HTTP/1.1 403 no\r\ncontent-length: 0\r\n\r\n")
                    await writer.drain()
                    return
            incoming, outgoing = found
            writer.write(b"HTTP/1.1 200 ok\r\n\r\n")
            await _both_ways(reader, writer, incoming, outgoing)
        except (
            OSError,
            TimeoutError,
            asyncio.IncompleteReadError,
            asyncio.LimitOverrunError,
            asyncio.CancelledError,
        ):
            pass  # Broken, slow, rude or over.
        finally:
            writer.close()
            if outgoing is not None:
                outgoing.close()

    def _check(self, line: bytes) -> str | None:
        """Return the host if the request is an encrypted one to a listed host."""
        words = line.decode("latin-1").split(" ")
        if len(words) != 3 or words[0] != "CONNECT":
            return None
        host, _, port = words[1].rpartition(":")
        host = host.casefold()
        # Only plain names. A hidden zero byte would cut the name short further down,
        # so "bad.com\0.example.com" would pass the list and reach bad.com.
        plain = _HOST.fullmatch(host) is not None
        if port != "443" or not plain or site_of(host, self._allowed) is None:
            if len(self.refused) < _MOST:
                self.refused["".join(c for c in host if c.isalnum() or c in ".-")] += 1
            return None
        return host

    async def _open(self, host: str) -> Streams | None:
        """Connect to a public address of the host. Looked up once, used as it is.

        Otherwise a site could give a harmless answer for the check and your router's
        address for the connection.
        """
        addresses = await self._look_up(host)
        if not addresses or not all(map(self._is_public, addresses)):
            _log.warning("a listed site has a local address")
            return None
        for address in addresses:
            try:
                return await self._connect(address, 443)
            except OSError:
                continue
        return None


async def _both_ways(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    incoming: asyncio.StreamReader,
    outgoing: asyncio.StreamWriter,
) -> None:
    """Pass bytes in both directions until both sides are done. They are encrypted.

    When one side stops sending, the other is told so and may still finish its answer,
    for up to a minute.
    """

    async def pass_on(source: asyncio.StreamReader, to: asyncio.StreamWriter) -> None:
        """Pass bytes one way, then say that this way is finished."""
        while piece := await source.read(65_536):
            to.write(piece)
            await to.drain()
        if to.can_write_eof():
            to.write_eof()

    ways = [
        asyncio.ensure_future(pass_on(reader, outgoing)),
        asyncio.ensure_future(pass_on(incoming, writer)),
    ]
    try:
        done, rest = await asyncio.wait(ways, return_when=asyncio.FIRST_COMPLETED)
        if rest and all(way.exception() is None for way in done):
            await asyncio.wait(rest, timeout=_LINGER)
    finally:
        for way in ways:
            way.cancel()
        await asyncio.gather(*ways, return_exceptions=True)
