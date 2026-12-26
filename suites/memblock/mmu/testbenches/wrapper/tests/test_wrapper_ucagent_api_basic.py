"""Basic transaction API check against the real TlbStorageWrapper DUT.

One complete legal fill -> read transaction is driven through the public
environment API: offer without touching pins, accept at the next rising edge,
consume the fixed one-beat response, compare against the independent minimal
oracle from the verification specification, then settle all obligations.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper.env.ucagent import (
    MINIMAL_LEGAL_VPN,
    minimal_legal_expected,
    minimal_legal_write,
)


@pytest.mark.api
@pytest.mark.scenario("S-ENV-SAMPLE", "S-READ-PPN-ATTR")
async def test_basic_api_minimal_transaction(uca_wrapper_env):
    """Fill one page, read it back at the next beat, compare and finish."""
    env = uca_wrapper_env
    await env.reset(cycles=2)

    write_handle = env.send_write(minimal_legal_write())
    await env.accept(write_handle)

    read_handle = env.send_read(MINIMAL_LEGAL_VPN, 0)
    await env.accept(read_handle)
    response = await env.wait_response(read_handle)

    expected = minimal_legal_expected()
    fields = tuple(expected.values)
    actual = {name: response.outputs[name] for name in fields}
    env.check_response(
        "M-READ-PPN",
        expected=dict(expected.values),
        actual=actual,
    )

    idle_handle = env.send()
    await env.accept(idle_handle)
    idle_record = idle_handle.record
    summary = await env.finish()

    expected_env = {
        "write_accepted": ["write"],
        "read_accepted": ["read"],
        "idle_accepted": [],
        "response_cycle_is_accept_beat": True,
        "response_read_valid": 1,
        "response_widths": dict(expected.widths),
        "idle_read_valid": 0,
        "finish_accepted": 3,
        "finish_responses": 1,
        "finish_ended": 3,
    }
    actual_env = {
        "write_accepted": list(write_handle.accepted_channels),
        "read_accepted": list(read_handle.accepted_channels),
        "idle_accepted": list(idle_handle.accepted_channels),
        "response_cycle_is_accept_beat": (
            response.cycle_index == read_handle.accepted_index
        ),
        "response_read_valid": response.read_valid,
        "response_widths": {
            name: response.observed_width(name) for name in expected.widths
        },
        "idle_read_valid": idle_record.read.valid,
        "finish_accepted": summary["accepted"],
        "finish_responses": summary["responses"],
        "finish_ended": summary["ended"],
    }
    env.check_response(
        "M-ENV-SAMPLE",
        expected=expected_env,
        actual=actual_env,
    )
