"""Check the first stable leaf snapshots for the CASE-CONCURRENT A-to-B pair."""

import pytest

from suites.cache.l2.testbenches.prefetch_receiver.transactions import WindowInputs, WindowOutputs


@pytest.mark.api
@pytest.mark.scenario("CASE-CONCURRENT")
async def test_concurrent_first_stable_windows(prefetch_receiver_env):
    """Check the current payload even when request qualification drops."""
    # Verification spec, "基础 API 测试的最小叶级窗口与对照", windows A and B.
    windows = (
        (
            WindowInputs(enable=1, recv_valid=1, address=0x0123800000010055, source=0x01),
            WindowOutputs(valid=1, tag=0x80000001, set_index=0x001, source=0x01),
        ),
        (
            WindowInputs(enable=0, recv_valid=1, address=0x4567400000024082, source=0x12),
            WindowOutputs(valid=0, tag=0x40000002, set_index=0x102, source=0x12),
        ),
    )

    for index, (request, expected) in enumerate(windows):
        snapshot = await prefetch_receiver_env.check_window(request, expected=expected)
        assert snapshot.index == index
        assert snapshot.inputs == request
        assert snapshot.observed == expected
