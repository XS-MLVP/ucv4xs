"""Basic real-DUT transaction API scenarios (stage 12).

Each case drives one legal transaction through the public environment API and
checks contract properties with the independent model and ut_check matrix.
The DUT resets PMP to default-deny and marks low addresses non-cacheable, so
every case first establishes a legal system configuration: PMP entry 0 allows
access and the Sv39 root table sits in the cacheable DRAM PMA window.
"""

import pytest

from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import L2TLBModel


def _model_at(env, tick):
    """Replay observed snapshots through a fresh independent model up to tick."""
    model = L2TLBModel()
    for snapshot in env.cycles:
        if snapshot.tick > tick:
            break
        model.observe(snapshot)
    return model


async def _wait_r0_valid(env, *, timeout_cycles=64):
    """Wait for the first R0 valid cycle without requiring ready."""
    for _ in range(timeout_cycles):
        for snapshot in env.cycles:
            if snapshot.r0["valid"].as_int() == 1:
                return snapshot
        await env.wait_cycles(1)
    raise TimeoutError(
        f"no R0 valid observed within {timeout_cycles} cycles"
    )


async def _configure_legal_system(env):
    await env.reset()
    await env.configure_pmp_allow_all()
    await env.configure_translation()


@pytest.mark.api
@pytest.mark.scenario(
    "S-ADMIT-HOLD",
    "S-READ-SINGLE",
    "S-TRACK-RELEASE",
    "S-RETIRE-R0",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_basic_q0_request_completes_on_r0(uca_l2tlb_env, ut_check):
    """One Q0 request is accepted, reads a PTE, consumes R0, and settles."""
    env = uca_l2tlb_env
    await _configure_legal_system(env)
    env.set_a_ready(1)
    env.set_r0_ready(1)

    record = await env.request("q0", 0, 0, timeout_cycles=64)
    assert record.accepted

    q0_handshakes = [
        snap
        for snap in env.cycles
        if snap.q0["valid"].as_int() == 1 and snap.q0["ready"].as_int() == 1
    ]
    ut_check("M-ADMIT-ONCE", expected=1, actual=len(q0_handshakes))

    read = await env.receive_read_request(timeout_cycles=64)
    ut_check("M-READ-ALIGN", expected=0, actual=read.address & 0x3F)
    ut_check("M-READ-SOURCE", expected=True, actual=0 <= read.source <= 7)
    ut_check(
        "M-TRACK-SET",
        expected=True,
        actual=_model_at(env, read.tick).waiting[read.source],
    )

    await env.send_d(opcode=0, size=0, source=read.source, data=0)

    response = await env.receive_response("r0", timeout_cycles=64)
    consumed = [
        snap
        for snap in env.cycles
        if snap.r0["valid"].as_int() == 1 and snap.r0["ready"].as_int() == 1
    ]
    ut_check(
        "M-RETIRE-R0",
        expected=(True, 1),
        actual=(response.tick == consumed[0].tick, len(consumed)),
    )

    after_tail = _model_at(env, response.tick)
    ut_check("M-TRACK-CLEAR", expected=False, actual=after_tail.waiting[read.source])
    ut_check(
        "M-READ-SINGLE",
        expected=(0, False),
        actual=(after_tail.assembled.get(read.source), after_tail.waiting[read.source]),
    )
    ut_check(
        "M-CREDIT-INC",
        expected=1,
        actual=_model_at(env, record.accept_tick).credit,
    )
    ut_check("M-CREDIT-DEC", expected=0, actual=after_tail.credit)

    print(
        "observed response:",
        {
            k: response.values[k]
            for k in ("s2xlate", "s1_pf", "s1_entry_v", "s1_entry_ppn")
        },
        "read:",
        {"source": read.source, "address": hex(read.address), "tick": read.tick},
        "response tick:",
        response.tick,
    )
    env.scoreboard.check(
        expected=(0, 2),
        actual=(response.values["s2xlate"], response.widths["s2xlate"]),
    )

    await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario(
    "S-ADMIT-HOLD",
    "S-READ-SINGLE",
    "S-TRACK-RELEASE",
    "S-RETIRE-R0",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_q0_r0_backpressure_then_first_response(uca_l2tlb_env, ut_check):
    """R0 valid waits for ready, then the first handshake consumes one result."""
    env = uca_l2tlb_env
    await _configure_legal_system(env)
    env.set_a_ready(1)
    env.set_r0_ready(0)

    offer = env.offer_request("q0", 0, 0)
    assert offer.accepted is False
    record = await env.wait_accepted(offer, timeout_cycles=64)
    assert record.accepted is True

    q0_handshakes = [
        snap
        for snap in env.cycles
        if snap.q0["valid"].as_int() == 1 and snap.q0["ready"].as_int() == 1
    ]
    ut_check("M-ADMIT-ONCE", expected=1, actual=len(q0_handshakes))

    read = await env.receive_read_request(timeout_cycles=64)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)

    first_valid = await _wait_r0_valid(env, timeout_cycles=64)
    await env.wait_cycles(3)
    consumed_while_waiting = [
        snap
        for snap in env.cycles
        if snap.r0["valid"].as_int() == 1 and snap.r0["ready"].as_int() == 1
    ]
    ut_check(
        "M-RETIRE-R0",
        expected=(1, 0, 0, 1),
        actual=(
            first_valid.r0["valid"].as_int(),
            first_valid.r0["ready"].as_int(),
            len(consumed_while_waiting),
            _model_at(env, first_valid.tick).credit,
        ),
    )

    env.set_r0_ready(1)
    response = await env.receive_response("r0", timeout_cycles=64)
    consumed = [
        snap
        for snap in env.cycles
        if snap.r0["valid"].as_int() == 1 and snap.r0["ready"].as_int() == 1
    ]
    ut_check(
        "M-RETIRE-R0",
        expected=(True, 1),
        actual=(response.tick == consumed[0].tick, len(consumed)),
    )
    ut_check(
        "M-CREDIT-DEC",
        expected=0,
        actual=_model_at(env, response.tick).credit,
    )

    await env.wait_cycles(2)
    extra_consumed = [
        snap
        for snap in env.cycles
        if snap.tick > response.tick
        and snap.r0["valid"].as_int() == 1
        and snap.r0["ready"].as_int() == 1
    ]
    ut_check("M-RETIRE-NO-CONSUME", expected=0, actual=len(extra_consumed))
    env.scoreboard.check(
        expected=(0, 2),
        actual=(response.values["s2xlate"], response.widths["s2xlate"]),
    )

    await env.finish()


@pytest.mark.api
@pytest.mark.scenario(
    "S-ADMIT-HOLD",
    "S-READ-SINGLE",
    "S-TRACK-RELEASE",
    "S-RETIRE-R1",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_q1_request_completes_on_r1(uca_l2tlb_env, ut_check):
    """One Q1 request is accepted, reads a PTE, and consumes R1 on valid."""
    env = uca_l2tlb_env
    await _configure_legal_system(env)
    env.set_a_ready(1)

    record = await env.request_fields(
        {"channel": "q1", "vpn": 0, "s2xlate": 0}, timeout_cycles=64
    )
    assert record.accepted

    q1_handshakes = [
        snap
        for snap in env.cycles
        if snap.q1["valid"].as_int() == 1 and snap.q1["ready"].as_int() == 1
    ]
    ut_check("M-ADMIT-ONCE", expected=1, actual=len(q1_handshakes))

    read = await env.receive_read_request(timeout_cycles=64)
    ut_check("M-READ-ALIGN", expected=0, actual=read.address & 0x3F)
    ut_check("M-READ-SOURCE", expected=True, actual=0 <= read.source <= 7)
    ut_check(
        "M-TRACK-SET",
        expected=True,
        actual=_model_at(env, read.tick).waiting[read.source],
    )

    await env.send_d_fields(
        {"opcode": 0, "size": 0, "source": read.source, "data": 0}
    )

    response = await env.receive_response("r1", timeout_cycles=64)
    r1_valid = [
        snap for snap in env.cycles if snap.r1["valid"].as_int() == 1
    ]
    ut_check(
        "M-RETIRE-R1",
        expected=(True, 1),
        actual=(response.tick == r1_valid[0].tick, len(r1_valid)),
    )

    after_tail = _model_at(env, response.tick)
    ut_check("M-TRACK-CLEAR", expected=False, actual=after_tail.waiting[read.source])
    ut_check(
        "M-CREDIT-INC",
        expected=1,
        actual=_model_at(env, record.accept_tick).credit,
    )
    ut_check("M-CREDIT-DEC", expected=0, actual=after_tail.credit)
    env.scoreboard.check(
        expected=(0, 2),
        actual=(response.values["s2xlate"], response.widths["s2xlate"]),
    )

    await env.finish(observe_cycles=2)
