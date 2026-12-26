"""Environment self-checks: paired positive and single-deviation negative controls.

Synthetic snapshots exercise the independent ledger comparison path; the real
DUT tests verify binding, reset, sampling and transaction interaction.  These
tests are selftest/envcheck and do not count as DUT functional coverage.
"""

import copy

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.l2tlbwrapper.env.ucagent.bundle import CHANNEL_SPECS
from suites.memblock.mmu.testbenches.l2tlbwrapper.env.ucagent.checker import CycleSnapshot, IndependentLedger
from suites.memblock.mmu.testbenches.l2tlbwrapper.tests.dut_helpers import (
    make_pte,
    single_high_half_actual_outcome,
    single_high_half_outcome_ok,
)


def make_snapshot(cycle, **overrides):
    channels = {}
    for name, specs in CHANNEL_SPECS.items():
        channels[name] = {spec.field: 0 for spec in specs}
    for channel, fields in overrides.items():
        channels[channel].update(fields)
    return CycleSnapshot(cycle=cycle, channels=channels, widths={})


def check_no_violation(ut_check, label, ledger, kind):
    ut_check(label, expected=[], actual=ledger.violations_of(kind))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_q_hold_positive_negative(ut_check):
    """Q held under backpressure passes; changing payload on a held beat fails."""
    ledger = IndependentLedger()
    ledger.observe(make_snapshot(0, q0_in={"valid": 1, "vpn": 5, "s2xlate": 0}))
    ledger.observe(make_snapshot(1, q0_in={"valid": 1, "vpn": 5, "s2xlate": 0}))
    check_no_violation(ut_check, "M-ENV-QHOLD", ledger, "Q_HOLD")

    bad_ledger = IndependentLedger()
    bad_ledger.observe(make_snapshot(0, q0_in={"valid": 1, "vpn": 5, "s2xlate": 0}))
    bad_ledger.observe(make_snapshot(1, q0_in={"valid": 1, "vpn": 6, "s2xlate": 0}))
    with pytest.raises(ScoreboardMismatch, match="M-ENV-QHOLD"):
        check_no_violation(ut_check, "M-ENV-QHOLD", bad_ledger, "Q_HOLD")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_d_double_refill_and_gap_positive_negative(ut_check):
    """Double beat with gap assembles {high, low}; interleaved source fails."""
    low = 0x0123456789ABCDEF
    high = 0xFEDCBA9876543210
    ledger = IndependentLedger()
    ledger.observe(make_snapshot(0, a_out={"valid": 1, "source": 2, "address": 0x1000}, a_in={"ready": 1}))
    ledger.observe(make_snapshot(1, d_in={"valid": 1, "source": 2, "opcode": 1, "size": 6, "data": low}))
    ledger.observe(make_snapshot(2))
    ledger.observe(make_snapshot(3, d_in={"valid": 1, "source": 2, "opcode": 1, "size": 6, "data": high}))
    kinds = [event["kind"] for event in ledger.d_beats]
    ut_check(
        "M-FLOW-DDOUBLE",
        expected=["double_first", "double_gap", "double_second"],
        actual=kinds,
    )
    ut_check("M-FLOW-DDOUBLE", expected=(high << 256) | low, actual=ledger.d_beats[-1]["refill"])
    ut_check("M-FLOW-DGAP", expected=0, actual=ledger.wait_bits)
    check_no_violation(ut_check, "M-ENV-DSRC", ledger, "D_INTERLEAVE")

    bad_ledger = IndependentLedger()
    bad_ledger.observe(make_snapshot(0, a_out={"valid": 1, "source": 2, "address": 0x1000}, a_in={"ready": 1}))
    bad_ledger.observe(make_snapshot(1, d_in={"valid": 1, "source": 2, "opcode": 1, "size": 6, "data": low}))
    bad_ledger.observe(make_snapshot(2, d_in={"valid": 1, "source": 3, "opcode": 1, "size": 6, "data": high}))
    with pytest.raises(ScoreboardMismatch, match="M-ENV-DSRC"):
        check_no_violation(ut_check, "M-ENV-DSRC", bad_ledger, "D_INTERLEAVE")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_wfi_safe_positive_negative(ut_check):
    """Safe output equals two-cycle-old request AND one-cycle-old empty waits."""
    ledger = IndependentLedger()
    ledger.observe(make_snapshot(0, w_in={"wfiReq": 1}))
    ledger.observe(make_snapshot(1, w_in={"wfiReq": 1}))
    ledger.observe(make_snapshot(2, w_in={"wfiReq": 1}, w_out={"wfiSafe": 1}))
    ut_check("M-SAFE-WFI-IDLE", expected=1, actual=ledger.wfi_samples[-1]["expected_safe"])
    check_no_violation(ut_check, "M-SAFE-WFI-IDLE", ledger, "WFI_SAFE")

    bad_ledger = IndependentLedger()
    bad_ledger.observe(make_snapshot(0, w_in={"wfiReq": 1}))
    bad_ledger.observe(make_snapshot(1, w_in={"wfiReq": 1}))
    bad_ledger.observe(make_snapshot(2, w_in={"wfiReq": 1}, w_out={"wfiSafe": 0}))
    with pytest.raises(ScoreboardMismatch, match="M-SAFE-WFI-IDLE"):
        check_no_violation(ut_check, "M-SAFE-WFI-IDLE", bad_ledger, "WFI_SAFE")

    waiting_ledger = IndependentLedger()
    waiting_ledger.observe(make_snapshot(0, a_out={"valid": 1, "source": 1, "address": 0x2000}, a_in={"ready": 1}, w_in={"wfiReq": 1}))
    waiting_ledger.observe(make_snapshot(1, w_in={"wfiReq": 1}, w_out={"wfiSafe": 0}))
    waiting_ledger.observe(make_snapshot(2, w_in={"wfiReq": 1}, w_out={"wfiSafe": 0}))
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=waiting_ledger.wfi_samples[-1]["expected_safe"])
    check_no_violation(ut_check, "M-SAFE-WFI-WAIT", waiting_ledger, "WFI_SAFE")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_a_align_positive_negative(ut_check):
    """A handshake with low six bits zero passes; a misaligned address fails."""
    ledger = IndependentLedger()
    ledger.observe(make_snapshot(0, a_out={"valid": 1, "source": 4, "address": 0xABC40}, a_in={"ready": 1}))
    check_no_violation(ut_check, "M-FLOW-AALIGN", ledger, "A_ALIGN")

    bad_ledger = IndependentLedger()
    bad_ledger.observe(make_snapshot(0, a_out={"valid": 1, "source": 4, "address": 0xABC41}, a_in={"ready": 1}))
    with pytest.raises(ScoreboardMismatch, match="M-FLOW-AALIGN"):
        check_no_violation(ut_check, "M-FLOW-AALIGN", bad_ledger, "A_ALIGN")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_dut_reset_binding_and_q_accept(uca_l2tlbwrapper_env, ut_check):
    """Real DUT: widths match spec, reset clears ledger, legal Q handshake is sampled."""
    env = uca_l2tlbwrapper_env
    ut_check("M-ENV-QHOLD", expected={}, actual=env.width_mismatches())
    assert env.last_snapshot is not None
    assert env.last_snapshot.ch("reset_in")["reset"] == 0
    accepted = await env.send_q(0, vpn=0x12345, s2xlate=0, timeout_cycles=30)
    ut_check("M-FLOW-QACC", expected=(0, 0x12345, 0), actual=(accepted.channel, accepted.vpn, accepted.s2xlate))
    ut_check("M-FLOW-COUNT", expected=1, actual=env.ledger.count)
    check_no_violation(ut_check, "M-ENV-QHOLD", env.ledger, "Q_HOLD")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_dut_query_interaction_and_negative_copy(uca_l2tlbwrapper_env, ut_check):
    """Real DUT: drive Q, accept A, return D, observe R and derive a bad snapshot copy."""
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
    await env.send_q(0, vpn=0x100, s2xlate=0, timeout_cycles=30)
    env.set_a_ready(1)
    env.set_r0_ready(1)
    a_handshakes = []
    responded = set()
    for _ in range(200):
        await env.run_cycles(1)
        for event in list(env.a_accepted_events):
            if event["cycle"] not in responded:
                responded.add(event["cycle"])
                a_handshakes.append((event["cycle"], event["source"], event["address"]))
                await env.send_d(event["source"], data=0, opcode=0, size=0)
        if env.r0_consumed_events:
            break
    assert a_handshakes, "expected an A memory request for a cold Sv39 query"
    ut_check("M-FLOW-AALIGN", expected=0, actual=a_handshakes[0][2] & 0x3F)
    assert env.r0_consumed_events, "expected an R0 response after returning D"
    check_no_violation(ut_check, "M-ENV-QHOLD", env.ledger, "Q_HOLD")
    check_no_violation(ut_check, "M-FLOW-AALIGN", env.ledger, "A_ALIGN")
    ut_check("M-FLOW-COUNT", expected=0, actual=env.ledger.count)
    ut_check("M-FLOW-DRAIN", expected=0, actual=env.ledger.wait_bits)

    positive_snap = env.last_snapshot
    aligned = copy.deepcopy(positive_snap)
    aligned.channels["a_out"]["valid"] = 1
    aligned.channels["a_out"]["address"] = 0x4000
    positive_ledger = IndependentLedger()
    positive_ledger.observe(aligned)
    check_no_violation(ut_check, "M-FLOW-AALIGN", positive_ledger, "A_ALIGN")

    misaligned = copy.deepcopy(aligned)
    misaligned.channels["a_out"]["address"] = 0x4001
    bad_ledger = IndependentLedger()
    bad_ledger.observe(misaligned)
    with pytest.raises(ScoreboardMismatch, match="M-FLOW-AALIGN"):
        check_no_violation(ut_check, "M-FLOW-AALIGN", bad_ledger, "A_ALIGN")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_dsingle_high_half_single_bit_and_stale_control(ut_check):
    """Current PTE leaf passes; stale or single-bit-mutated refill fails compare."""
    current_pte = make_pte(0x7000, r=1, w=1, x=1, u=1, a=1, d=1)
    good = {
        "s1_pf": 0,
        "s1_entry_ppn": 0x7000 >> 3,
        "s1_entry_level": 0,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_w": 1,
        "s1_entry_perm_x": 1,
    }
    ut_check(
        "M-FLOW-DSINGLE",
        expected=("leaf", 0x7000 >> 3, 0, 1, 1, 1),
        actual=single_high_half_actual_outcome(good),
    )
    ut_check("M-FLOW-DSINGLE", expected=True, actual=single_high_half_outcome_ok(good, current_pte))

    one_bit = dict(good)
    one_bit["s1_entry_ppn"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-FLOW-DSINGLE"):
        ut_check(
            "M-FLOW-DSINGLE",
            expected=("leaf", 0x7000 >> 3, 0, 1, 1, 1),
            actual=single_high_half_actual_outcome(one_bit),
        )
    stale = dict(good)
    stale["s1_entry_ppn"] = 0x6000 >> 3
    with pytest.raises(ScoreboardMismatch, match="M-FLOW-DSINGLE"):
        ut_check(
            "M-FLOW-DSINGLE",
            expected=("leaf", 0x7000 >> 3, 0, 1, 1, 1),
            actual=single_high_half_actual_outcome(stale),
        )
    fault = dict(good)
    fault["s1_pf"] = 1
    ut_check(
        "M-FLOW-DSINGLE",
        expected=("fault",),
        actual=single_high_half_actual_outcome(fault),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_perf_history_mask_after_reset_control(ut_check):
    """Unreset six-stage perf chain changes are masked; post-history change is kept."""
    ledger = IndependentLedger()
    for cycle in range(2):
        ledger.observe(
            make_snapshot(
                cycle,
                reset_in={"reset": 1},
                p_out={f"perf_{lane}": 0 for lane in range(19)},
            )
        )
    for step in range(7):
        values = {f"perf_{lane}": (lane + step * 3) & 0x3F for lane in range(19)}
        ledger.observe(make_snapshot(2 + step, p_out=values))
    ut_check("M-TAP-PERF", expected=[], actual=ledger.perf_changes)
    ledger.observe(
        make_snapshot(9, p_out={f"perf_{lane}": 0 for lane in range(19)})
    )
    changed_lanes = sorted({change["lane"] for change in ledger.perf_changes})
    ut_check("M-TAP-PERF", expected=list(range(19)), actual=changed_lanes)
