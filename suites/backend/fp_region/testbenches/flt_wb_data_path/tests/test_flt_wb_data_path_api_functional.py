"""Real-DUT basic transaction-API functional cases (``@pytest.mark.api``).

These are DUT functional cases, not environment self-checks. Each case drives
the nine-source producer interface only through ``env.emit`` / ``env.emit_all``
(the physical pin write stays inside the environment), advances the single
``Execution`` with ``env.accept`` and then compares against the *input history*:

* the source pins actually accepted on the sampled edge,
* the first one-cycle registered response (``out_wb0_N_*``), and
* the same-cycle combinational bypass (``out_wb0Next_N_data``),

and closes with ``env.finish()`` so the bounded direct-comparison status is
checked. The independent expectation is derived from the request that was
emitted plus the declared map/merge contract, never from the DUT output.

Only the confirmed legal single-source (or idle-with-zero) frames are driven;
the OPEN-ENV-01 conflicting double-source frame stays out of domain.
"""

import pytest

from suites.backend.fp_region.testbenches.flt_wb_data_path.env.transaction import SourceRequest

# slot1..5 are the direct sources eu1_1/eu1_2/eu1_3/eu0_6/eu0_7 (REQ-WB-DIRECT).
DIRECT_CASES = [
    ("eu1_1", 1, 0x21, 0x1122334455667788),
    ("eu1_2", 2, 0x7F, 0xFFFFFFFFFFFFFFFF),
    ("eu1_3", 3, 0x80, 0x5555555555555555),
    ("eu0_6", 4, 0xFF, 0xAAAAAAAAAAAAAAAA),
    ("eu0_7", 5, 0x00, 0x0123456789ABCDEF),
]

# Merge-slot scenario samples: (active source, idle source, idle pdest, active
# pdest, active data, idle data). The idle source is explicitly driven with
# wen=0 but a non-zero payload so a merge slot that ORs without masking would be
# distinguished (REQ-WB-MERGE0/6). Each direction gets its own function-level
# scenario association below.
MERGE_SAMPLES = {
    "S-MAP-MERGE0-EU0": ("eu0_2", "eu1_0", 0x5A, 0x33, 0xDEADBEEFCAFEF00D, 0x7777777777777777),
    "S-MAP-MERGE0-EU1": ("eu1_0", "eu0_2", 0x5A, 0x44, 0x1111222233334444, 0xAAAAAAAAAAAAAAAA),
    "S-MAP-MERGE6-EU0": ("eu0_8", "eu2_0", 0x3C, 0x55, 0x0102030405060708, 0x0F0F0F0F0F0F0F0F),
    "S-MAP-MERGE6-EU2": ("eu2_0", "eu0_8", 0x3C, 0x66, 0x9090909090909090, 0x5555555555555555),
}


async def _drive_response(env, slot, request, idle_inputs=()):
    """Emit one frame, accept two edges, return the last same-cycle snapshot."""
    env.clear_inputs()
    await env.reset()
    for idle_source, idle_pdest, idle_data in idle_inputs:
        env.emit(SourceRequest(idle_source, 0, idle_pdest, idle_data))
    env.emit(request)

    samples = await env.accept(2)
    last = samples[-1]
    # The request must actually be on the sampled source pins.
    assert last.inputs[request.source] == (
        request.wen,
        request.pdest,
        request.data,
    )
    return last


def _assert_finished(status):
    assert status.failed == 0, f"direct comparison failed: {status!r}"
    assert status.checked > 0, "no comparison was performed"


@pytest.mark.api
@pytest.mark.scenario("S-MAP-DIRECT")
@pytest.mark.parametrize("source, slot, pdest, data", DIRECT_CASES)
async def test_direct_slot_emit_accept_first_response(flt_wb_data_path__env, source, slot, pdest, data):
    """A direct source writes back its own payload one edge after acceptance."""
    env = flt_wb_data_path__env
    request = SourceRequest(source, 1, pdest, data)
    last = await _drive_response(env, slot, request)

    wb = env.registered(slot)
    assert (wb.wen, wb.pdest, wb.data) == (1, pdest, data)
    # The snapshot taken on the accepted edge carries the very same response.
    snap = last.registered[slot]
    assert (snap.wen, snap.pdest, snap.data) == (1, pdest, data)
    # Same-cycle bypass equals the driving source data (REQ-WB-BYPASS).
    assert last.bypass[slot] == data
    assert env.bypass_response(slot) == data

    _assert_finished(await env.finish())


async def _check_merge_slot(env, slot, scenario):
    """Drive one single-active merge frame and compare the masked result."""
    active, idle, idle_pdest, pdest, data, idle_data = MERGE_SAMPLES[scenario]
    request = SourceRequest(active, 1, pdest, data)
    last = await _drive_response(
        env, slot, request, idle_inputs=[(idle, idle_pdest, idle_data)]
    )

    # The idle source is really driven wen=0 with a non-zero payload.
    assert last.inputs[idle] == (0, idle_pdest, idle_data)

    wb = env.registered(slot)
    assert (wb.wen, wb.pdest, wb.data) == (1, pdest, data)
    # Bypass is the masked OR, so the idle payload must not leak in.
    assert last.bypass[slot] == data

    _assert_finished(await env.finish())


@pytest.mark.api
@pytest.mark.scenario("S-MAP-MERGE0-EU0")
async def test_merge_slot0_eu0_active(flt_wb_data_path__env):
    """slot0 selects eu0_2 when it is the single wen=1 source."""
    env = flt_wb_data_path__env
    await _check_merge_slot(env, 0, "S-MAP-MERGE0-EU0")


@pytest.mark.api
@pytest.mark.scenario("S-MAP-MERGE0-EU1")
async def test_merge_slot0_eu1_active(flt_wb_data_path__env):
    """slot0 selects eu1_0 when it is the single wen=1 source."""
    env = flt_wb_data_path__env
    await _check_merge_slot(env, 0, "S-MAP-MERGE0-EU1")


@pytest.mark.api
@pytest.mark.scenario("S-MAP-MERGE6-EU0")
async def test_merge_slot6_eu0_active(flt_wb_data_path__env):
    """slot6 selects eu0_8 when it is the single wen=1 source."""
    env = flt_wb_data_path__env
    await _check_merge_slot(env, 6, "S-MAP-MERGE6-EU0")


@pytest.mark.api
@pytest.mark.scenario("S-MAP-MERGE6-EU2")
async def test_merge_slot6_eu2_active(flt_wb_data_path__env):
    """slot6 selects eu2_0 when it is the single wen=1 source."""
    env = flt_wb_data_path__env
    await _check_merge_slot(env, 6, "S-MAP-MERGE6-EU2")


@pytest.mark.api
@pytest.mark.scenario("S-BOUNDARY")
async def test_emit_stages_accept_registers_and_finish_settles(flt_wb_data_path__env):
    """emit only stages pins; the registered response appears after accept."""
    env = flt_wb_data_path__env
    env.clear_inputs()
    await env.reset()
    request = SourceRequest("eu1_1", 1, 0x2A, 0xCAFEBABEDEADBEEF)

    before = env.registered(1)
    env.emit(request)
    # Emission is a pin write, not an accepted/registered transaction yet.
    assert env.read_inputs()[request.source] == (1, 0x2A, 0xCAFEBABEDEADBEEF)
    assert env.registered(1) == before

    samples = await env.accept(2)
    last = samples[-1]
    assert last.inputs[request.source] == (1, 0x2A, 0xCAFEBABEDEADBEEF)

    response = env.response(1)
    assert (response.wen, response.pdest, response.data) == (
        1,
        0x2A,
        0xCAFEBABEDEADBEEF,
    )
    assert last.bypass[1] == 0xCAFEBABEDEADBEEF

    _assert_finished(await env.finish())
