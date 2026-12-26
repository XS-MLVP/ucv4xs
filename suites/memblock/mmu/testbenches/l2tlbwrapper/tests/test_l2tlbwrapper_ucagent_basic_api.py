"""Basic real-DUT transaction API test for L2TLBWrapper.

Runs one legal cold Sv39 query end to end on the real DUT: issue a Q0 request,
observe the actual valid&&ready acceptance, service the resulting A memory
read with a legal single-beat D return, sample the first R0 response at the
contract-specified valid beat, compare it against independent ledger and
spec-width expectations, consume it on the R0 double-high edge, and settle all
obligations within a bounded finish window.
"""

import pytest


@pytest.mark.api
@pytest.mark.scenario(
    "S-ENV-QHOLD", "S-ENV-DSRC", "S-FLOW-QACC", "S-FLOW-COUNT", "S-FLOW-DRAIN"
)
async def test_basic_q0_cold_query_transaction(uca_l2tlbwrapper_env, ut_check):
    """One legal Q0 query walks to its first R0 response and settles."""
    env = uca_l2tlbwrapper_env
    await env.reset()
    await env.configure_pmp_allow_all()
    await env.pulse_fence(cycles=1, rs1=0, rs2=0, addr=0, id=0, hv=0, hg=0)
    await env.run_cycles(4)
    env.set_csr(satp_mode=8, satp_asid=0, satp_ppn=0x2000, vsatp_mode=0, hgatp_mode=0)
    env.set_csr(satp_changed=1)
    await env.run_cycles(1)
    env.set_csr(satp_changed=0)
    await env.run_cycles(3)

    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    ut_check("M-ENV-QHOLD", expected="issued", actual=issued.state)
    ut_check("M-ENV-QHOLD", expected=0, actual=env.ledger.accepted_q)
    assert issued.accepted_cycle is None

    accepted = await env.wait_q_accepted(issued, timeout_cycles=30)
    ut_check("M-FLOW-QACC", expected="accepted", actual=accepted.state)
    ut_check("M-FLOW-QACC", expected=1, actual=env.ledger.accepted_q)
    ut_check("M-FLOW-COUNT", expected=1, actual=env.ledger.count)
    assert accepted.accepted_cycle >= issued.issued_cycle

    env.set_a_ready(1)
    env.set_r0_ready(0)
    processed_a = 0
    a_events = []
    first_response = None
    for _ in range(200):
        await env.run_cycles(1)
        while processed_a < len(env.a_accepted_events):
            event = env.a_accepted_events[processed_a]
            processed_a += 1
            a_events.append(event)
            await env.send_d(source=event["source"], data=0, opcode=0, size=0)
        if first_response is None and env.last_snapshot.ch("r0_out")["resp_valid"]:
            first_response = env.response_from_snapshot(env.last_snapshot, 0)
        if first_response is not None:
            break

    assert a_events, "expected an A memory request for a cold Sv39 query"
    first_a = a_events[0]
    ut_check("M-FLOW-AALIGN", expected=0, actual=first_a["address"] & 0x3F)
    ut_check("M-FLOW-AALIGN", expected=True, actual=0 <= first_a["source"] <= 7)
    ut_check("M-ENV-DSRC", expected=[], actual=env.ledger.violations_of("D_INTERLEAVE"))
    ut_check("M-ENV-DSRC", expected=first_a["source"], actual=env.ledger.d_beats[-1]["source"])

    assert first_response is not None, "expected an R0 response within the bounded window"
    ut_check("M-FLOW-QACC", expected=0, actual=first_response.channel)
    ut_check("M-FLOW-QACC", expected={}, actual=first_response.width_mismatches)
    for field, value in first_response.payload.items():
        limit = 1 << first_response.spec_widths[field]
        assert 0 <= value < limit, f"response field {field} out of spec width"
    assert first_response.cycle > accepted.accepted_cycle
    assert len(env.ledger.r1_events) == 0
    ut_check(
        "M-FLOW-R0BP",
        expected=(1, False),
        actual=(env.ledger.count, env.ledger.r0_events[-1]["consumed"]),
    )
    ut_check("M-FLOW-COUNT", expected=1, actual=env.ledger.count)
    assert env.ledger.wait_bits == 0
    assert env.ledger.d_beats[-1]["kind"] == "single"

    env.set_r0_ready(1)
    consumed_snap = await env.run_cycles(1)
    consumed = env.response_from_snapshot(consumed_snap, 0)
    assert consumed_snap.ch("r0_out")["resp_valid"] and consumed_snap.ch("r0_in")["resp_ready"]
    ut_check("M-FLOW-COUNT", expected=0, actual=env.ledger.count)
    ut_check("M-FLOW-QACC", expected={}, actual=consumed.width_mismatches)
    ut_check("M-ENV-QHOLD", expected=[], actual=env.ledger.violations_of("Q_HOLD"))
    env.check_invariants()

    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DRAIN", expected=True, actual=status.finished)
    ut_check("M-FLOW-DRAIN", expected=0, actual=status.count)
    ut_check("M-FLOW-DRAIN", expected=0, actual=status.wait_bits)
    ut_check("M-FLOW-DRAIN", expected=[], actual=status.violations)
    assert status.settled()
