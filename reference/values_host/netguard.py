"""What the host puts under every connection to a tool server, so that the service reaches only
the public internet, and only the address a package declares.

- The address check says whether an address is public. It refuses the classes of address that
  are the service's own machine, a private network or not in use on the internet: loopback,
  private and unique-local, link-local, shared, unspecified, multicast and reserved addresses,
  and IPv4 written inside IPv6.
- The backend makes every connection the pool opens. It resolves the server's name once,
  checks every address the lookup returns, and connects only to one of the addresses it
  checked, never to the name. If any address is not public, or is one of this machine's own,
  nothing is connected. TLS is then started with the name, so the certificate is checked
  against the name.
- The transport refuses a redirect. The MCP SDK follows a redirect within the server's origin by
  itself, so the transport turns every 3xx response into an error before the SDK sees it.

The client from `client()` is the only one handed to the SDK."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable, Iterable

import anyio
import httpcore2
import httpx2

# The classes of address the check refuses, from IANA's registries of special-purpose addresses.
# An IPv4 address is public unless it is in one of these.
_REFUSED_V4 = tuple(
    ipaddress.IPv4Network(network)
    for network in (
        "0.0.0.0/8",  # this network, the unspecified address included
        "10.0.0.0/8",  # private
        "100.64.0.0/10",  # shared, between a carrier and its customers
        "127.0.0.0/8",  # loopback
        "169.254.0.0/16",  # link-local
        "172.16.0.0/12",  # private
        "192.0.0.0/24",  # reserved for protocol assignments
        "192.0.2.0/24",  # reserved for documentation
        "192.88.99.0/24",  # reserved, formerly 6to4 relays
        "192.168.0.0/16",  # private
        "198.18.0.0/15",  # reserved for benchmarking
        "198.51.100.0/24",  # reserved for documentation
        "203.0.113.0/24",  # reserved for documentation
        "224.0.0.0/4",  # multicast
        "240.0.0.0/4",  # reserved, the broadcast address included
    )
)

# Only global unicast is in use on the internet. The rest of the IPv6 space is loopback,
# unspecified, unique-local, link-local, multicast, IPv4 written inside IPv6 (mapped,
# compatible and translated) or reserved.
_GLOBAL_UNICAST_V6 = ipaddress.IPv6Network("2000::/3")
_REFUSED_V6 = tuple(
    ipaddress.IPv6Network(network)
    for network in (
        "2001::/23",  # reserved for protocol assignments, Teredo's IPv4 inside IPv6 included
        "2001:db8::/32",  # reserved for documentation
        "2002::/16",  # 6to4: IPv4 inside IPv6
        "3fff::/20",  # reserved for documentation
    )
)


class Refused(Exception):
    """A connection the host does not make. Its text says why, in plain words."""


def is_public(address: str) -> bool:
    """Whether an address, IPv4 or IPv6, is on the public internet. An address the host cannot
    read is not."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if ip.version == 4:
        return not any(ip in network for network in _REFUSED_V4)
    return ip in _GLOBAL_UNICAST_V6 and not any(ip in network for network in _REFUSED_V6)


def is_own(address: str) -> bool:
    """Whether a public address belongs to this machine: one a socket can be bound to here. A
    socket bound to port 0 is given a free port, is never listened on, and is closed at once. On
    a machine set to let a socket bind any address, every address is its own, and no tool server
    is connected."""
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            probe.bind((address, 0))
    except OSError:
        return False
    return True


Lookup = Callable[[str, int], Awaitable[list[str]]]
Own = Callable[[str], bool]
Connect = Callable[
    [str, int, float | None, str | None, Iterable | None],
    Awaitable[httpcore2.AsyncNetworkStream],
]


async def system_lookup(name: str, port: int) -> list[str]:
    """Every address the system's resolver gives for a name, in its order, each once."""
    found = await asyncio.get_running_loop().getaddrinfo(name, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(info[4][0] for info in found))


async def tcp_connect(
    address: str,
    port: int,
    timeout: float | None,
    local_address: str | None,
    socket_options: Iterable | None,
) -> httpcore2.AsyncNetworkStream:
    """A TCP connection to an address, never to a name."""
    return await httpcore2.AnyIOBackend().connect_tcp(
        address, port, timeout=timeout, local_address=local_address, socket_options=socket_options
    )


class Backend(httpcore2.AsyncNetworkBackend):
    """The pool's network backend. The lookup, the connection and the test of an address for
    this machine's own are given, so that a test can choose what a name resolves to, what a
    connection reaches and which addresses are the machine's."""

    def __init__(self, lookup: Lookup = system_lookup, connect: Connect = tcp_connect, own: Own = is_own) -> None:
        self._lookup = lookup
        self._connect = connect
        self._own = own

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable | None = None,
    ) -> httpcore2.AsyncNetworkStream:
        addresses = await self._lookup(host, port)
        if not addresses:
            raise Refused(f"{host} has no address.")
        for address in addresses:
            if not is_public(address):
                raise Refused(f"{host} resolves to {address}, which is not on the public internet.")
            if self._own(address):
                raise Refused(f"{host} resolves to {address}, an address of this machine.")
        # Each address in turn, until one connects. Only the addresses checked above are tried.
        for address in addresses[:-1]:
            try:
                return await self._connect(address, port, timeout, local_address, socket_options)
            except (httpcore2.ConnectError, httpcore2.ConnectTimeout):
                continue
        return await self._connect(addresses[-1], port, timeout, local_address, socket_options)

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: Iterable | None = None,
    ) -> httpcore2.AsyncNetworkStream:
        raise Refused("A tool server is reached over the internet, never through a local socket.")

    async def sleep(self, seconds: float) -> None:
        await anyio.sleep(seconds)


class Transport(httpx2.AsyncHTTPTransport):
    """An HTTP transport whose connections are all made by the host's backend, and which refuses
    every redirect."""

    def __init__(self, backend: Backend) -> None:
        super().__init__(trust_env=False)
        # httpx2 has no parameter for the pool's network backend, so the pool it built is replaced
        # by one on the host's backend. `_pool` is the one internal attribute of httpx2 this uses.
        self._pool = httpcore2.AsyncConnectionPool(
            ssl_context=httpx2.create_ssl_context(trust_env=False),
            network_backend=backend,
        )

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        response = await super().handle_async_request(request)
        if 300 <= response.status_code < 400:
            await response.aclose()
            raise Refused(
                f"{request.url.host} answered with a redirect (HTTP {response.status_code}), which this host does not follow."
            )
        return response


def client(backend: Backend | None = None) -> httpx2.AsyncClient:
    """The HTTP client for one tool server. Nothing is taken from the environment, so no proxy
    can carry a connection elsewhere. Deadlines are kept around each step by the caller."""
    return httpx2.AsyncClient(
        transport=Transport(backend or Backend()),
        trust_env=False,
        follow_redirects=False,
        timeout=None,
    )
