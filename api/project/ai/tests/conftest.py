"""Pytest configuration for the AI test suite.

Currently provides one piece of infrastructure: a session-scoped probe that
detects whether the external community MCP servers (Arkime MCP on
:8086, OpenSearch MCP on :8087) are reachable on localhost. Tests decorated
with ``@pytest.mark.skip_if_no_external_mcp`` are auto-skipped when the
probe fails, so connect-refused noise from the absent community MCPs (see
audit § 2.13.R) doesn't surface as test failures.

Per proposal prop-langgraph-0513 § P7.2, restoring the missing community
MCP servers is explicitly out of scope; this file only makes the skip path
explicit instead of letting the tests fall through to a TCP connect error.
"""

from __future__ import annotations

import socket
from typing import Iterable

import pytest


# Ports that must all be open for ``skip_if_no_external_mcp`` tests to run.
# Both Arkime MCP (8086) and OpenSearch MCP (8087) are required because the
# integration tests cover both in a single session.
_EXTERNAL_MCP_PORTS: tuple[int, ...] = (8086, 8087)
_PROBE_HOST = "127.0.0.1"
_PROBE_TIMEOUT_SECONDS = 2.0


def _probe_port(port: int, host: str = _PROBE_HOST, timeout: float = _PROBE_TIMEOUT_SECONDS) -> bool:
    """Return True iff a TCP connection to ``host:port`` succeeds within ``timeout``."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _all_ports_open(ports: Iterable[int]) -> bool:
    return all(_probe_port(p) for p in ports)


# Module-level cache. Computed once per pytest invocation (the module is
# imported exactly once during collection), so we pay the 2-second-per-port
# probe budget at most once per test session.
_EXTERNAL_MCP_AVAILABLE: bool = _all_ports_open(_EXTERNAL_MCP_PORTS)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Apply the ``skip_if_no_external_mcp`` skip condition during collection.

    Using a collection-time hook (instead of a per-test fixture) keeps the
    skip reason visible in pytest's ``-v`` output and avoids requiring tests
    to take an injected fixture parameter. Tests opt in by simply applying
    the ``@pytest.mark.skip_if_no_external_mcp`` decorator.
    """
    if _EXTERNAL_MCP_AVAILABLE:
        return

    reason = (
        f"external community MCP servers not reachable on "
        f"{_PROBE_HOST}:{'/'.join(str(p) for p in _EXTERNAL_MCP_PORTS)} "
        f"(2s TCP probe failed); see proposal § P7.2 — restoring these MCPs "
        f"is out of scope."
    )
    skip_marker = pytest.mark.skip(reason=reason)

    for item in items:
        if item.get_closest_marker("skip_if_no_external_mcp") is not None:
            item.add_marker(skip_marker)
