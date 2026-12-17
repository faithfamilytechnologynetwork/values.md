"""Where a tool connection may go: the address check, the backend that connects only to an
address it checked, and the transport that refuses a redirect. The backend is tested with a
stand-in lookup and stand-in connections, so no network socket is opened."""

from __future__ import annotations

import asyncio

import httpx2
import pytest
from standins import PRIVATE_V4, PUBLIC_V4, PUBLIC_V6, SERVER_NAME, Network, not_answering, redirecting, tool_server

from values_host import netguard

ADDRESSES = [
    # Public, of each family.
    ("93.184.216.34", True),
    ("1.1.1.1", True),
    ("100.63.255.255", True),  # just below the shared range
    ("100.128.0.0", True),  # just above it
    ("172.32.0.1", True),  # just above the private 172.16.0.0/12
    ("2606:2800:220:1:248:1893:25c8:1946", True),
    ("2a00:1450:4009:81f::200e", True),
    # Loopback.
    ("127.0.0.1", False),
    ("127.255.255.254", False),
    ("::1", False),
    # Private and unique-local.
    ("10.0.0.7", False),
    ("172.16.0.1", False),
    ("172.31.255.255", False),
    ("192.168.1.1", False),
    ("fd12:3456:789a::1", False),
    ("fc00::1", False),
    # Link-local, the cloud metadata address included.
    ("169.254.169.254", False),
    ("fe80::1", False),
    ("fe80::1%1", False),
    # Shared.
    ("100.64.0.1", False),
    ("100.127.255.255", False),
    # Unspecified.
    ("0.0.0.0", False),
    ("0.1.2.3", False),
    ("::", False),
    # Multicast.
    ("224.0.0.1", False),
    ("239.255.255.250", False),
    ("ff02::1", False),
    # Reserved.
    ("240.0.0.1", False),
    ("255.255.255.255", False),
    ("192.0.0.8", False),
    ("192.0.2.1", False),
    ("198.18.0.1", False),
    ("198.51.100.1", False),
    ("203.0.113.1", False),
    ("192.88.99.1", False),
    ("2001:db8::1", False),
    ("3fff::1", False),
    ("4000::1", False),
    # IPv4 written inside IPv6: mapped, compatible, translated, 6to4 and Teredo, of a private
    # address and of a public one alike.
    ("::ffff:127.0.0.1", False),
    ("::ffff:10.0.0.7", False),
    ("::ffff:93.184.216.34", False),
    ("::127.0.0.1", False),
    ("64:ff9b::7f00:1", False),
    ("64:ff9b::5db8:d822", False),
    ("2002:7f00:1::1", False),
    ("2002:5db8:d822::1", False),
    ("2001:0:4136:e378:8000:63bf:3fff:fdd2", False),
    # Not an address.
    ("tools.example", False),
    ("", False),
]


@pytest.mark.parametrize(("address", "public"), ADDRESSES)
def test_the_address_check(address, public):
    assert netguard.is_public(address) is public


def _connect(network: Network, name: str = SERVER_NAME):
    return asyncio.run(network.backend().connect_tcp(name, 443))


def test_the_backend_connects_only_to_an_address_it_checked():
    network = Network({SERVER_NAME: [[PUBLIC_V4]]})
    _connect(network)
    assert network.lookups == [SERVER_NAME]
    assert network.connected == [(PUBLIC_V4, 443)]


@pytest.mark.parametrize("answer", [[PUBLIC_V4, PRIVATE_V4], [PRIVATE_V4, PUBLIC_V4], [PUBLIC_V6, "::1"]])
def test_a_name_with_one_public_and_one_private_address_is_refused(answer):
    network = Network({SERVER_NAME: [answer]})
    with pytest.raises(netguard.Refused, match="which is not on the public internet"):
        _connect(network)
    assert network.connected == []


@pytest.mark.parametrize("answer", [[PUBLIC_V4], [PUBLIC_V6, PUBLIC_V4]])
def test_a_public_address_of_this_machine_is_refused(answer):
    network = Network({SERVER_NAME: [answer]}, own=(PUBLIC_V4,))
    with pytest.raises(netguard.Refused, match=f"resolves to {PUBLIC_V4}, an address of this machine"):
        _connect(network)
    assert network.connected == []


@pytest.mark.enable_socket
def test_an_address_is_this_machines_when_a_socket_can_be_bound_to_it():
    """A socket is bound to port 0 and closed; nothing is listened on or connected to."""
    assert netguard.is_own("127.0.0.1") is True
    assert netguard.is_own("203.0.113.77") is False
    assert netguard.is_own("2001:db8::77") is False


def test_a_lookup_that_answers_public_then_private_is_resolved_once_per_connection():
    """The address connected to is the address checked, so a second lookup that answers
    differently makes no difference to the first connection, and is itself refused."""
    network = Network({SERVER_NAME: [[PUBLIC_V4], [PRIVATE_V4]]})
    backend = network.backend()

    async def main() -> None:
        await backend.connect_tcp(SERVER_NAME, 443)
        assert network.lookups == [SERVER_NAME]
        with pytest.raises(netguard.Refused):
            await backend.connect_tcp(SERVER_NAME, 443)

    asyncio.run(main())
    assert network.connected == [(PUBLIC_V4, 443)]


def test_a_name_with_no_address_is_refused():
    with pytest.raises(netguard.Refused, match="has no address"):
        _connect(Network({SERVER_NAME: [[]]}))


def test_the_next_checked_address_is_tried_when_one_cannot_be_reached():
    network = Network({SERVER_NAME: [[PUBLIC_V6, PUBLIC_V4]]}, unreachable=(PUBLIC_V6,))
    _connect(network)
    assert network.connected == [(PUBLIC_V4, 443)]


def test_a_name_none_of_whose_addresses_can_be_reached_fails():
    network = Network({SERVER_NAME: [[PUBLIC_V6, PUBLIC_V4]]}, unreachable=(PUBLIC_V6, PUBLIC_V4))
    with pytest.raises(netguard.httpcore2.ConnectError):
        _connect(network)
    assert network.connected == []


def test_a_local_socket_is_refused():
    with pytest.raises(netguard.Refused):
        asyncio.run(netguard.Backend().connect_unix_socket("/tmp/anything"))


async def _get(network: Network, url: str) -> httpx2.Response:
    async with netguard.client(network.backend()) as client:
        return await client.get(url)


def test_every_request_of_the_client_goes_through_the_backend_and_tls_is_started_with_the_name():
    """If httpx2 ever stopped using the pool the host puts under it, this request would go to the
    system's resolver instead, which the tests forbid, and fail differently."""
    network = Network({SERVER_NAME: [[PUBLIC_V4]]})
    # Nothing is behind the stand-in connection, so the request ends at TLS.
    with pytest.raises(httpx2.ConnectError, match="no server behind it"):
        asyncio.run(_get(network, f"https://{SERVER_NAME}/mcp"))
    assert network.lookups == [SERVER_NAME]
    assert network.connected == [(PUBLIC_V4, 443)]
    assert network.tls == [SERVER_NAME]


def test_the_client_refuses_a_private_address_before_connecting():
    network = Network({SERVER_NAME: [[PRIVATE_V4]]})
    with pytest.raises(netguard.Refused, match=f"{SERVER_NAME} resolves to {PRIVATE_V4}"):
        asyncio.run(_get(network, f"https://{SERVER_NAME}/mcp"))
    assert network.connected == []
    assert network.tls == []


def test_the_client_takes_nothing_from_the_environment(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.example:3128")
    network = Network({SERVER_NAME: [[PUBLIC_V4]]})
    with pytest.raises(httpx2.ConnectError):
        asyncio.run(_get(network, f"https://{SERVER_NAME}/mcp"))
    assert network.lookups == [SERVER_NAME]


@pytest.mark.parametrize("location", ["/mcp/", f"https://{SERVER_NAME}/elsewhere", "https://other.example/mcp"])
def test_a_redirect_is_refused_within_the_origin_or_outside_it(location):
    async def main() -> None:
        async with tool_server(app=redirecting(location)) as server:
            network = Network({SERVER_NAME: [[PUBLIC_V4]]}, servers={PUBLIC_V4: server.path})
            with pytest.raises(netguard.Refused, match=r"answered with a redirect \(HTTP 307\)"):
                await _get(network, f"https://{SERVER_NAME}/mcp")
            assert network.lookups == [SERVER_NAME]

    asyncio.run(main())


def test_an_answer_that_is_not_a_redirect_is_passed_on():
    async def main() -> None:
        async with tool_server("http") as server:
            network = Network({SERVER_NAME: [[PUBLIC_V4]]}, servers={PUBLIC_V4: server.path})
            response = await _get(network, f"https://{SERVER_NAME}/elsewhere")
            assert response.status_code == 404

    asyncio.run(main())


def test_the_stand_in_that_does_not_answer_holds_the_request():
    """The stand-in used for the connect deadline does hold a request past a short deadline."""

    async def main() -> None:
        async with tool_server(app=not_answering()) as server:
            network = Network({SERVER_NAME: [[PUBLIC_V4]]}, servers={PUBLIC_V4: server.path})
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.2):
                    await _get(network, f"https://{SERVER_NAME}/mcp")

    asyncio.run(main())


def test_a_name_lookup_fails_outside_the_live_tests():
    """The backend's own lookup goes to the system's resolver, which the tests do not let reach
    the network."""
    with pytest.raises(OSError, match="a name lookup in a test that may not use the network"):
        asyncio.run(netguard.system_lookup("mcp.ansari.chat", 443))
