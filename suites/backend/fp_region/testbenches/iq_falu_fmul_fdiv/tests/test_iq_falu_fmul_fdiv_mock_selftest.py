"""Upstream dispatcher double self-checks (``@pytest.mark.mockcheck``).

Only validates that the mock producer follows the legal dispatch discipline and
uses the public environment API; it is not a DUT functional test.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env import EnqRequest


@pytest.mark.selftest
@pytest.mark.mockcheck
async def test_mock_offers_legal_requests(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__upstream_mock):
    env = iq_falu_fmul_fdiv__env
    upstream_mock = iq_falu_fmul_fdiv__upstream_mock
    async with env:
        first = EnqRequest(robIdx_value=0x01, pdest=0x10, tag="m0")
        second = EnqRequest(robIdx_value=0x02, pdest=0x11, tag="m1")
        upstream_mock.submit(first, slot=0)
        upstream_mock.submit(second, slot=1)
        offered = await upstream_mock.pump(max_cycles=8)
        assert [offer.request.tag for offer in offered] == ["m0", "m1"]
        assert env.model.occupancy() == 2
        await env.wait(2)
        assert env.current_occupancy() == 2


@pytest.mark.selftest
@pytest.mark.mockcheck
async def test_mock_rejects_invalid_slot(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__upstream_mock):
    env = iq_falu_fmul_fdiv__env
    upstream_mock = iq_falu_fmul_fdiv__upstream_mock
    async with env:
        with pytest.raises(ValueError):
            upstream_mock.submit(EnqRequest(tag="bad"), slot=2)
