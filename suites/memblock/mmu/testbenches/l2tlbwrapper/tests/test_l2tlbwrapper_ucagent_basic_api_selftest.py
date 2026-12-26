"""Basic transaction API self-checks (not full functional templates).

These checks exercise the public transaction boundary: field validation for
unknown/missing/out-of-range payloads, the four-event distinction between
issued, accepted, response and finish, and response width recording with
specification-precision expectations.  They are selftest/envcheck and do not
claim full functional DUT coverage.
"""

import pytest

from suites.memblock.mmu.testbenches.l2tlbwrapper.env.ucagent import TransactionValidationError


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_payload_validation(uca_l2tlbwrapper_env):
    """Unknown, missing and out-of-range fields are rejected, never zero-filled."""
    env = uca_l2tlbwrapper_env
    with pytest.raises(TransactionValidationError, match="unknown field.*q0_in"):
        env.issue_q(0, vpn=1, s2xlate=0, bogus=1)
    with pytest.raises(TransactionValidationError, match="missing required field.*q0_in"):
        env.issue_q(0, vpn=1)
    with pytest.raises(TransactionValidationError, match="outside 38-bit range"):
        env.issue_q(0, vpn=1 << 38, s2xlate=0)
    with pytest.raises(TransactionValidationError, match="outside 2-bit range"):
        env.issue_q(0, vpn=1, s2xlate=4)
    with pytest.raises(TransactionValidationError, match="invalid Q channel"):
        env.issue_q(2, vpn=1, s2xlate=0)

    with pytest.raises(TransactionValidationError, match="missing required field.*d_in"):
        await env.send_d(source=0, data=0, opcode=0)
    with pytest.raises(TransactionValidationError, match="unknown field.*d_in"):
        await env.send_d(source=0, data=0, opcode=0, size=0, extra=1)
    with pytest.raises(TransactionValidationError, match="outside 4-bit range"):
        await env.send_d(source=16, data=0, opcode=0, size=0)
    with pytest.raises(TransactionValidationError, match="no outstanding accepted A"):
        await env.send_d(source=3, data=0, opcode=0, size=0)
    with pytest.raises(TransactionValidationError, match="opcode LSB=1 and size>=6"):
        await env.send_d_double(
            source=0, low_data=0, high_data=0, opcode=0, size=6
        )
    with pytest.raises(TransactionValidationError, match="missing required field.*d_in.double"):
        await env.send_d_double(source=0, low_data=0, high_data=0, opcode=1)
    with pytest.raises(TransactionValidationError, match="unknown field.*d_in.double"):
        await env.send_d_double(
            source=0, low_data=0, high_data=0, opcode=1, size=6, extra=1
        )
    with pytest.raises(TransactionValidationError, match="must be 0 or 1"):
        env.set_a_ready(2)

    with pytest.raises(TransactionValidationError, match="missing required field.*f_in"):
        env.set_fence(valid=1)
    with pytest.raises(TransactionValidationError, match="unknown field.*c_in"):
        env.set_csr(unknown_csr=1)
    with pytest.raises(TransactionValidationError, match="outside 12-bit range"):
        await env.write_distribute_csr(1 << 12, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_issue_accept_response_finish_with_widths(uca_l2tlbwrapper_env, ut_check):
    """Real DUT: four events stay distinct and response records sampled widths."""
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
    assert issued.accepted_cycle is None
    assert env.ledger.accepted_q == 0

    accepted = await env.wait_q_accepted(issued, timeout_cycles=30)
    ut_check("M-FLOW-QACC", expected="accepted", actual=accepted.state)
    ut_check("M-FLOW-QACC", expected=1, actual=env.ledger.accepted_q)
    ut_check("M-FLOW-COUNT", expected=1, actual=env.ledger.count)
    assert accepted.accepted_cycle is not None
    assert accepted.accepted_cycle >= issued.issued_cycle

    env.set_a_ready(1)
    env.set_r0_ready(0)
    responded_a = set()
    a_events = []
    for _ in range(200):
        await env.run_cycles(1)
        for event in list(env.a_accepted_events):
            if event["cycle"] not in responded_a:
                responded_a.add(event["cycle"])
                a_events.append(event)
                await env.send_d(
                    source=event["source"], data=0, opcode=0, size=0
                )
        if a_events:
            break
    assert a_events, "expected an A memory request for a cold Sv39 query"
    ut_check("M-FLOW-AALIGN", expected=0, actual=a_events[0]["address"] & 0x3F)

    resp = await env.wait_response(0, timeout_cycles=200, ready=True)
    ut_check("M-FLOW-QACC", expected=0, actual=resp.channel)
    ut_check("M-FLOW-QACC", expected="responded", actual=resp.state)
    assert set(resp.payload).issubset(resp.sampled_widths)
    ut_check("M-FLOW-AALIGN", expected={}, actual=resp.width_mismatches)
    ut_check("M-FLOW-AALIGN", expected=41, actual=resp.spec_widths["s1_entry_ppn"])
    ut_check("M-FLOW-AALIGN", expected=38, actual=resp.spec_widths["s2_entry_ppn"])
    for field, value in resp.payload.items():
        limit = 1 << resp.spec_widths[field]
        assert 0 <= value < limit, f"response field {field} out of spec width"
    assert resp.cycle > accepted.accepted_cycle

    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DRAIN", expected=True, actual=status.finished)
    ut_check("M-FLOW-DRAIN", expected=0, actual=status.count)
    ut_check("M-FLOW-DRAIN", expected=0, actual=status.wait_bits)
    ut_check("M-ENV-QHOLD", expected=[], actual=status.violations)
    assert status.settled()
