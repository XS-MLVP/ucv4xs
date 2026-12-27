"""Legal non-error observation for the status error reporting interface."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    capture_l1_batch,
    compare_all,
    expected_line_words,
    l1_get,
    prepare_wire,
)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-STAT-ERR-SINGLE")
def test_status_error_idle_without_trigger(coupled_l2_native_dut, ut_check):
    """Complete legal demand traffic, then check no unsolicited error pulses."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x7D)
    address = 0x80060000
    source = 0xB0
    words = expected_line_words(address)
    result = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=source, address=address)],
        {address: words},
        miss_addresses=(address,),
    )
    assert tuple(
        item[-1] for item in result["d_trace"]["responses"][(0, source)]
    ) == words

    error_events = 0
    for _ in range(32):
        sample = wire.tick({}, "io_error_valid")
        error_events += int(sample.before["io_error_valid"])
    compare_all(ut_check, (
        ("M-STAT-ERR-IDLE", 0, error_events),
    ))
