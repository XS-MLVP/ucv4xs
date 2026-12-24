"""Targeted discriminator probes for the open static candidates (stage 16).

These are *characterization / probe* cases (marked ``selftest``), not functional
credit for the DUT. They are used only to establish, at the real ports, whether a
static candidate's mechanism is reproduced. Where reachability depends on an
``open`` external contract (here ``R-RESP-PHASE``), a probe records the observed
mechanism and never asserts that the producer history is legal.

S-RESP-TIMER-1 hypothesis: each entry saturates its ``issuedTimer`` at ``3'h3``
(ex1); a single shared ``in_resps_ex1_0_*`` pulse therefore phase-matches every
issued entry whose timer has saturated, so one pulse can release/cancel several
in-flight items instead of exactly one.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item


@pytest.mark.selftest
async def test_sresp_timer1_single_saturated_item_releases_once(iq_falu_fmul_fcvt_fcmp__env):
    """Control: a single issued item whose timer saturates at ex1 is released by
    one ex1 success pulse; no over-release is possible with only one item.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=80,
        psrc_0=100,
        psrc_1=101,
        psrc_2=102,
        opcode=0x700,
        uopIdx=0,
    )
    assert (await env.offer(0, **payload)).accepted is True
    for lane, source in enumerate(sources(payload)):
        await env.wakeup("m2", lane, pdest=source)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
    before = env.latest.valid_num()
    assert before == 1, f"expected one occupant, observed {before}"

    # Let the issued timer saturate at 3'h3 (ex1) with no response yet.
    await env.cycle(5)
    await env.respond("ex1", "success")
    after = await env.cycle(2)
    assert after.valid_num() == 0, (
        f"single saturated item not released by ex1 success: validNum={after.valid_num()}"
    )
    assert env.issue_count() == 1


@pytest.mark.selftest
async def test_sresp_timer1_saturated_ex1_multihit(iq_falu_fmul_fcvt_fcmp__env):
    """Discriminator for S-RESP-TIMER-1.

    Two items are issued and then left without any response for enough cycles
    that both ``issuedTimer`` values saturate at ``3'h3`` (ex1). A single shared
    ``in_resps_ex1_0_success`` pulse is then driven.

    PASS means the candidate mechanism is reproduced at the port: the one pulse
    released both in-flight items. FAIL means exactly one item was released and
    the hypothesis did not reproduce.

    ``R-RESP-PHASE`` is ``open``: whether a real producer may legally leave two
    items in the same phase is not asserted here. The review keeps the candidate
    ``unconfirmed`` unless the external launch/writeback timing contract makes
    this history legal.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    shared = 250
    first_payload = waiting_item(
        robIdx_value=70,
        psrc_0=shared,
        psrc_1=100,
        psrc_2=101,
        opcode=0x710,
        uopIdx=0,
    )
    second_payload = waiting_item(
        robIdx_value=71,
        psrc_0=shared,
        psrc_1=110,
        psrc_2=111,
        opcode=0x711,
        uopIdx=1,
    )
    assert (await env.offer(0, **first_payload)).accepted is True
    assert (await env.offer(0, **second_payload)).accepted is True
    await env.cycle(1)

    # Ready both items in the same cycle through a shared psrc broadcast.
    for payload in (first_payload, second_payload):
        for lane, source in enumerate(sources(payload)):
            if source == shared:
                continue
            await env.wakeup("m2", lane, pdest=source)
    await env.wakeup("m2", 5, pdest=shared)

    first = await env.wait_issue(after=0, timeout_cycles=32)
    second = await env.wait_issue(after=1, timeout_cycles=32)
    assert {first.identity(), second.identity()} == {
        identity(first_payload),
        identity(second_payload),
    }
    before = env.latest.valid_num()
    assert before == 2, f"expected both items occupied, observed {before}"

    # No response yet: both issued timers saturate at ex1 (3'h3).
    await env.cycle(5)
    await env.respond("ex1", "success")
    after = await env.cycle(2)
    released = before - after.valid_num()
    assert released == 2, (
        "S-RESP-TIMER-1 not reproduced: one ex1 success pulse released "
        f"released={released}, before={before}, after={after.valid_num()}"
    )
    assert after.valid_num() == 0, f"expected empty queue, validNum={after.valid_num()}"
    assert env.issue_count() == 2, f"unexpected re-emission: {env.issue_count()} issues"
