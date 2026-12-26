"""Fixture lifecycle self-check for the root native_dut/env fixtures."""

import pytest

from transactions import QueryRequest


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_fixture_lifecycle(env):
    """The root fixtures must yield the real native DUT behind the env API."""
    assert type(env.dut).__name__ == "DUTLqPAddrModule_1"
    snapshot = await env.reset()
    assert all(not command.enabled for command in snapshot.write.ports)
    response = await env.query(QueryRequest.idle())
    assert response.request == QueryRequest.idle()
    assert len(response.masks.port_masks) == 2
    assert all(len(row) == 56 for row in response.masks.slots)
