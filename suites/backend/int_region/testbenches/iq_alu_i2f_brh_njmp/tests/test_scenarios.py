"""Scenario tests for IssueQueueAluI2fBrhNjmp (first implementation batch)."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.tests._helpers import (
    blocked_req,
    complete_port,
    fill_blocked_unique,
    fill_blocked_until_ready_low,
    flush_all,
    identity,
    make_req,
    wait_for_deq_logs,
    wait_for_deq_snapshot,
)
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp import coverage as cov
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.checker import expected_deq_fields, expected_og1_fields
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import (
    FU_ALU,
    FU_BRH,
    FU_I2F,
    FU_KIND_BY_VALUE,
    FU_NJMP,
    SRC_STATE_BUSY,
    SRC_STATE_RDY,
    SRC_TYPE_FP,
    SRC_TYPE_IMM,
    SRC_TYPE_XP,
)


def _wakeup_expected(
    *,
    pdest: int,
    rf_wen: int,
    is0_lat: int,
    rc_dest: int = 0,
) -> dict:
    expected = {
        "valid": 1,
        "rfWen": rf_wen,
        "fpWen": 0,
        "pdest": pdest,
        "is0Lat": is0_lat,
        "rcDest": rc_dest,
        "loadDependency_0": 0,
        "loadDependency_1": 0,
        "loadDependency_2": 0,
        "fpWenCopy_5": 0,
        "fpWenCopy_6": 0,
    }
    for index in range(7):
        expected[f"pdestCopy_{index}"] = pdest
        expected[f"rfWenCopy_{index}"] = rf_wen
        for dep in range(3):
            expected[f"loadDependencyCopy_{index}_{dep}"] = 0
    return expected


def _wakeup_subset(fields: dict, expected: dict) -> dict:
    return {key: int(fields.get(key, -1)) for key in expected}


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_reset_idle(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Reset keeps queues/ready counters clear and recovers after release."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    reset_history = await env.reset()
    first_release = next(
        snap
        for snap in reset_history
        if snap.input("control", "reset") == 0
    )
    settled = await env.idle(3)
    ut_check(
        "M-RESET-IDLE-STATE",
        expected={
            "first_release_pre_ready": 0,
            "idle_ready": 1,
            "valid_counts": [(0, 0)] * len(settled),
            "busy_table_i2f": [0] * len(settled),
            "fp_wb_busy_write": [0] * len(settled),
        },
        actual={
            "first_release_pre_ready": first_release.pre_enq_ready,
            "idle_ready": settled[-1].enq_ready,
            "valid_counts": [
                (snap.valid_cnt_0, snap.valid_cnt_1) for snap in settled
            ],
            "busy_table_i2f": [snap.busy_table_i2f for snap in settled],
            "fp_wb_busy_write": [snap.fp_wb_busy_write for snap in settled],
        },
    )


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_reset_no_spurious(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """No dequeue beat is attributed to an empty queue after reset."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    empty = await env.idle(4)
    ut_check(
        "M-RESET-NO-SPURIOUS",
        expected=[(0, 0)] * len(empty),
        actual=[(snap.deq0_valid, snap.deq1_valid) for snap in empty],
    )


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_reset_recover(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A legal request accepted after reset still issues on its configured port."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x13, FU_ALU, channel_idx=3, imm=0x1357_9BDF, pdest=0x2A)
    accepted = await env.send(req)
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-RESET-RECOVER",
        expected={"accepted": True, "issued": [identity(req)]},
        actual={"accepted": accepted.accepted(0), "issued": observed},
    )
    if accepted.accepted(0) and observed == [identity(req)]:
        cov.sample_reset("recovered_enqueue_issue")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ENQ-SHARED-READY")
@pytest.mark.asyncio
async def test_enq_shared_ready(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Both enq ports share ready; ready=0 rejects both and ready=1 accepts both."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req0 = make_req(0x21, FU_ALU, channel_idx=1)
    req1 = make_req(0x22, FU_BRH, channel_idx=2, ftq_ptr_value=0x12)
    snap_both = await env.enqueue_both(req0, req1, timeout_cycles=5)
    await wait_for_deq_logs(env, {0: 1, 1: 1}, timeout_cycles=10)
    issued = (
        identity(env.deq_log[0][0]),
        identity(env.deq_log[1][0]),
    )
    ut_check(
        "M-ENQ-SHARED-BOTH",
        expected={"accepted": (True, True), "issued": (identity(req0), identity(req1))},
        actual={
            "accepted": (snap_both.accepted(0), snap_both.accepted(1)),
            "issued": issued,
        },
    )
    await complete_port(env, 0, wait_cycles=2)
    await complete_port(env, 1, wait_cycles=2)
    env.finish(expected_outstanding=0)

    await env.reset()
    await fill_blocked_until_ready_low(env, start_rob=0x20, max_entries=18)
    low0 = make_req(0x60, FU_ALU)
    low1 = make_req(0x61, FU_BRH, ftq_ptr_value=0x20)
    low_actual = []

    async def record_low_step(**stimulus):
        snap = await env.step(**stimulus)
        low_actual.append(
            {
                "pre_ready": snap.pre_enq_ready,
                "accepted": (snap.accepted(0), snap.accepted(1)),
            }
        )

    await record_low_step(enq0=low0, enq1=low1)
    await env.reset()
    await fill_blocked_until_ready_low(env, start_rob=0x20, max_entries=18)
    await record_low_step(enq0=make_req(0x62, FU_ALU))
    await env.reset()
    await fill_blocked_until_ready_low(env, start_rob=0x20, max_entries=18)
    await record_low_step(enq1=make_req(0x63, FU_BRH, ftq_ptr_value=0x21))
    ut_check(
        "M-ENQ-SHARED-LOW",
        expected={
            "observations": [
                {"pre_ready": 0, "accepted": (False, False)}
            ]
            * len(low_actual)
        },
        actual={"observations": low_actual},
    )
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ENQ-BACKPRESSURE")
@pytest.mark.asyncio
async def test_enq_backpressure(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Hold a request while ready=0 and accept it exactly once on resume."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    await fill_blocked_until_ready_low(env, start_rob=1, max_entries=18)
    rejected_snaps = []
    for offset, fu_type in enumerate((FU_ALU, FU_I2F, FU_BRH, FU_NJMP)):
        if offset:
            await env.reset()
            await fill_blocked_until_ready_low(env, start_rob=1, max_entries=18)
        rejected_snaps.append(
            await env.step(
                enq0=blocked_req(
                    0x70 + offset,
                    fu_type,
                    psrc_0=0x70 + offset,
                    psrc_1=0x70 + offset,
                )
            )
        )
    await env.reset()
    await fill_blocked_until_ready_low(env, start_rob=1, max_entries=18)
    hold = blocked_req(0x78, FU_ALU, psrc_0=0x78, psrc_1=0x78)
    snap_reject = await env.step(enq0=hold)
    rejected_snaps.append(snap_reject)
    ut_check(
        "M-ENQ-BP-REJECT",
        expected=[{"pre_ready": 0, "accepted": False}] * len(rejected_snaps),
        actual=[
            {
                "pre_ready": snap.pre_enq_ready,
                "accepted": snap.accepted(0),
            }
            for snap in rejected_snaps
        ],
    )

    accepted_count = 0
    for _ in range(12):
        snap = await env.step(
            enq0=hold,
            wakeup_from_iq={0: {"rfWen": 1, "pdest": 0x20, "is0Lat": 0}},
        )
        if snap.accepted(0):
            accepted_count += 1
            break

    await env.pulse_wakeup_iq(0, 0x78, rf_wen=1, fields={"is0Lat": 0})
    for _ in range(30):
        await env.step()
        if any(identity(obs) == identity(hold) for obs in env.deq_log[0]):
            break
    matching = [
        identity(obs)
        for obs in env.deq_log[0]
        if identity(obs) == identity(hold)
    ]
    ut_check(
        "M-ENQ-BP-RESUME",
        expected={"accepted_count": 1, "issued": identity(hold)},
        actual={
            "accepted_count": accepted_count,
            "issued": matching[0] if matching else None,
        },
    )
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ENQ-FLUSH-GATE")
@pytest.mark.asyncio
async def test_enq_flush_gate(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Flush in the enqueue cycle suppresses acceptance; flush=0 accepts."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    flush_actual = []
    for offset, fu_type in enumerate((FU_ALU, FU_I2F, FU_BRH, FU_NJMP)):
        req = make_req(
            0x31 + offset,
            fu_type,
            imm=0x1122_3344 + offset,
            ftq_ptr_value=0x10 + offset,
        )
        snap = await env.step(
            enq0=req,
            flush={
                "valid": 1,
                "level": 0,
                "robIdx_flag": 0,
                "robIdx_value": 0,
                "robIdx_isFormer": 0,
            },
        )
        flush_actual.append(
            {
                "pre_ready": snap.pre_enq_ready,
                "accepted": snap.accepted(0),
            }
        )
    await env.idle(3)
    ut_check(
        "M-ENQ-FLUSH-SUPPRESS",
        expected={
            "observations": [{"pre_ready": 1, "accepted": False}] * 4,
            "deq_beats": 0,
        },
        actual={
            "observations": flush_actual,
            "deq_beats": len(env.deq_log[0]),
        },
    )

    ctrl = make_req(0x35, FU_ALU, imm=0x5566_7788)
    accepted = await env.enqueue(0, ctrl, timeout_cycles=5)
    await wait_for_deq_logs(env, {0: 1}, timeout_cycles=10)
    observed = identity(env.deq_log[0][-1])
    ut_check(
        "M-ENQ-FLUSH-CONTROL",
        expected={"accepted": True, "issued": identity(ctrl)},
        actual={"accepted": accepted.accepted(0), "issued": observed},
    )
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ENQ-TRANSITION")
@pytest.mark.asyncio
async def test_enq_transition(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """More than two enqueues migrate across pools without loss or duplication."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    blocked = await fill_blocked_until_ready_low(env, start_rob=1, max_entries=16)
    assert len(blocked) >= 3, f"only {len(blocked)} blocked entries accepted"
    n = len(blocked)
    await env.idle(2)
    await env.pulse_wakeup_iq(0, 0x20, rf_wen=1, fields={"is0Lat": 0})
    for _ in range(n + 10):
        await env.step()
        if len(env.deq_log[0]) >= n:
            break
    observed = [identity(obs) for obs in env.deq_log[0][:n]]
    expected_seq = [identity(req) for req in blocked]
    ut_check(
        "M-ENQ-TRANS-NO-LOSS",
        expected={"accepted": n, "issued": sorted(expected_seq)},
        actual={"accepted": n, "issued": sorted(observed)},
    )
    ut_check("M-ENQ-TRANS-AGE", expected=expected_seq, actual=observed)

    await env.idle(2)
    for _ in range(n + 2):
        await env.pulse_og1_final_success(0)
    await env.idle(1)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-CANISSUE")
@pytest.mark.asyncio
async def test_issue_canissue_busy_block(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Busy sources keep an accepted entry from issuing until a wakeup arrives."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = blocked_req(0x20, FU_ALU, psrc_0=0x21, psrc_1=0x21)
    await env.send(req)
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check("M-CANISSUE-BLOCK-BUSY", expected=[], actual=observed)
    if not observed:
        cov.sample_issue_canissue("src_busy_blocked")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-CANISSUE")
@pytest.mark.asyncio
async def test_issue_canissue_wake(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A matching wakeup makes the blocked integer source eligible and issues it."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = blocked_req(0x21, FU_ALU, psrc_0=0x22, psrc_1=0x22)
    await env.send(req)
    await env.idle(2)
    await env.pulse_wakeup_iq(0, 0x22, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-CANISSUE-WAKE-ISSUE",
        expected=[identity(req)],
        actual=observed,
    )
    if observed == [identity(req)]:
        cov.sample_issue_canissue("wakeup_issued")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-CANISSUE")
@pytest.mark.asyncio
async def test_issue_canissue_busy_mask(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """The external busy table mask blocks i2f while asserted and releases it after."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x22, FU_I2F, fp_wen=1)
    await env.send(req)
    masked_snaps = [await env.step(busy_read=0b1000) for _ in range(3)]
    masked_beats = sum(snap.deq0_valid for snap in masked_snaps)
    await env.idle(5)
    unmasked_seen = len(env.deq_log[0]) == 1
    ut_check(
        "M-CANISSUE-BUSY-MASK",
        expected={"masked_beats": 0, "unmasked_seen": True},
        actual={"masked_beats": masked_beats, "unmasked_seen": unmasked_seen},
    )
    if masked_beats == 0:
        cov.sample_issue_canissue("busy_mask_blocked")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-CANISSUE")
@pytest.mark.asyncio
async def test_issue_canissue_flush_and_issued_block(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A flushed entry never issues and an already-issued entry does not reissue."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    blocked = blocked_req(0x23, FU_ALU, psrc_0=0x23, psrc_1=0x23)
    await env.send(blocked)
    await env.idle(2)
    await env.pulse_flush(blocked.rob_idx, level=1)
    await env.pulse_wakeup_iq(0, 0x23, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(4)
    flushed_ids = [identity(obs) for obs in env.deq_log[0]]

    await env.reset()
    issued = make_req(0x24, FU_ALU)
    await env.send(issued)
    await env.idle(4)
    first_ids = [identity(obs) for obs in env.deq_log[0]]
    await env.idle(4)
    stable_ids = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-CANISSUE-FLUSH-BLOCK",
        expected={"flushed": [], "issued_once": [identity(issued)]},
        actual={"flushed": flushed_ids, "issued_once": stable_ids},
    )
    if not flushed_ids:
        cov.sample_issue_canissue("flush_blocked")
        cov.sample_flush("level1_exact_match", "single_entry")
    if stable_ids == [identity(issued)]:
        cov.sample_issue_canissue("issued_blocked")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-FUTYPE-SPLIT")
@pytest.mark.asyncio
async def test_issue_futype_split_deq0(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """ALU and I2F are accepted and issued only on deq0."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    alu = make_req(0x30, FU_ALU, channel_idx=1)
    i2f = make_req(0x31, FU_I2F, channel_idx=2)
    await env.enqueue_both(alu, i2f)
    await env.idle(5)
    deq0 = sorted(identity(obs) for obs in env.deq_log[0])
    deq1 = sorted(identity(obs) for obs in env.deq_log[1])
    ut_check(
        "M-FUTYPE-DEQ0",
        expected={"deq0": sorted([identity(alu), identity(i2f)]), "deq1": []},
        actual={"deq0": deq0, "deq1": deq1},
    )
    await complete_port(env, 0, wait_cycles=2, hold_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-FUTYPE-SPLIT")
@pytest.mark.asyncio
async def test_issue_futype_split_deq1(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """BRH and NJMP are accepted and issued only on deq1."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    brh = make_req(0x32, FU_BRH, channel_idx=3, ftq_ptr_value=0x11)
    njmp = make_req(0x33, FU_NJMP, channel_idx=4, ftq_ptr_value=0x12)
    await env.enqueue_both(brh, njmp)
    await env.idle(5)
    deq0 = sorted(identity(obs) for obs in env.deq_log[0])
    deq1 = sorted(identity(obs) for obs in env.deq_log[1])
    ut_check(
        "M-FUTYPE-DEQ1",
        expected={"deq0": [], "deq1": sorted([identity(brh), identity(njmp)])},
        actual={"deq0": deq0, "deq1": deq1},
    )
    await complete_port(env, 1, wait_cycles=2, hold_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-PRIORITY-AGE")
@pytest.mark.asyncio
async def test_issue_priority_age_class(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Complex beats simple and simple beats enqueue-only candidates."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    blocked = []
    for offset in range(17):
        psrc = 0x20 if offset in (0, 10, 16) else 0x30 + offset
        req = blocked_req(
            0x10 + offset,
            FU_ALU,
            psrc_0=psrc,
            psrc_1=psrc,
        )
        await env.send(req)
        blocked.append(req)
    complex_req = blocked[0]
    simple_req = blocked[10]
    enq_req = blocked[16]
    await env.idle(2)
    await env.pulse_wakeup_iq(0, 0x20, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(6)
    observed = [identity(obs) for obs in env.deq_log[0]]
    expected = [
        identity(complex_req),
        identity(simple_req),
        identity(enq_req),
    ]
    ut_check("M-PRIORITY-CLASS", expected=expected, actual=observed)
    if observed[:2] == expected[:2]:
        cov.sample_issue_priority_age("complex_over_simple")
    if expected[1:] == observed[1:3]:
        cov.sample_issue_priority_age("simple_over_enq")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-PRIORITY-AGE")
@pytest.mark.asyncio
async def test_issue_priority_age_oldest(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Within one candidate class the older accepted entry issues first."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    blocked = await fill_blocked_unique(
        env, start_rob=0x30, count=8, psrc_base=0x80
    )
    older = blocked[0]
    younger = blocked[5]
    await env.idle(2)
    await env.step(
        wakeup_from_iq={
            0: {"rfWen": 1, "pdest": older.psrc_0, "is0Lat": 0},
            1: {"rfWen": 1, "pdest": younger.psrc_0, "is0Lat": 0},
        }
    )
    await env.idle(6)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-PRIORITY-OLDEST",
        expected=[identity(older), identity(younger)],
        actual=observed,
    )
    if observed == [identity(older), identity(younger)]:
        cov.sample_issue_priority_age("oldest_same_pool")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-PRIORITY-AGE")
@pytest.mark.asyncio
async def test_issue_priority_age_port_filter(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Both dequeue ports independently select their legal FuType subset."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    requests = [
        blocked_req(0x51, FU_ALU, psrc_0=0x81, psrc_1=0x81),
        blocked_req(0x52, FU_BRH, psrc_0=0x82, psrc_1=0x82),
        blocked_req(0x53, FU_ALU, psrc_0=0x83, psrc_1=0x83),
        blocked_req(0x54, FU_BRH, psrc_0=0x84, psrc_1=0x84),
    ]
    for req in requests:
        await env.send(req)
    await env.idle(2)
    wakeup = {
        index: {"rfWen": 1, "pdest": req.psrc_0, "is0Lat": 0}
        for index, req in enumerate(requests)
    }
    await env.step(wakeup_from_iq=wakeup)
    await env.idle(6)
    actual = {
        "deq0": [identity(obs) for obs in env.deq_log[0]],
        "deq1": [identity(obs) for obs in env.deq_log[1]],
    }
    expected = {
        "deq0": [identity(requests[0]), identity(requests[2])],
        "deq1": [identity(requests[1]), identity(requests[3])],
    }
    ut_check("M-PRIORITY-PORT-FILTER", expected=expected, actual=actual)
    if actual == expected:
        cov.sample_issue_priority_age("dual_port_independent")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-ONCE")
@pytest.mark.asyncio
async def test_issue_once_no_duplicate(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """An issued entry remains visible once until a response changes its lifecycle."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x55, FU_ALU, channel_idx=5)
    await env.send(req)
    await env.idle(6)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-ISSUE-ONCE-NODUP",
        expected=[identity(req)],
        actual=observed,
    )
    if observed == [identity(req)]:
        cov.sample_issue_once_resp("issued_once", "deq0")
        cov.sample_issue_once_resp("no_dup_while_issued", "deq0")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-ONCE")
@pytest.mark.asyncio
async def test_issue_once_done_clear(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """finalSuccess completes the entry and prevents any further issue."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x56, FU_ALU, channel_idx=2)
    await env.send(req)
    await env.idle(3)
    await env.pulse_og1_final_success(0)
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-ISSUE-DONE-CLEAR",
        expected=[identity(req)],
        actual=observed,
    )
    if observed == [identity(req)]:
        cov.sample_issue_once_resp("og1_final_success_clear", "deq0")
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-ONCE")
@pytest.mark.asyncio
async def test_issue_once_fail_retry(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """og0Resp failed clears issued and allows the same entry to be reissued."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x57, FU_ALU, channel_idx=3)
    await env.send(req)
    await env.step()
    await env.step(responses={"og0Resp_0_failed": 1, "og0Resp_0_fuType": FU_ALU})
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-ISSUE-FAIL-RETRY",
        expected=[identity(req), identity(req)],
        actual=observed,
    )
    if observed == [identity(req), identity(req)]:
        cov.sample_issue_once_resp("og0_failed_retry", "deq0")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-DUAL")
@pytest.mark.asyncio
async def test_issue_dual_both(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Both dequeue ports can assert valid in the same cycle."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    alu = make_req(0x60, FU_ALU, channel_idx=1)
    brh = make_req(0x61, FU_BRH, channel_idx=2, ftq_ptr_value=0x14)
    await env.enqueue_both(alu, brh)
    dual = []
    for _ in range(6):
        snap = await env.step()
        if snap.deq0_valid and snap.deq1_valid:
            dual.append(
                (
                    identity(snap.deq_observation(0)),
                    identity(snap.deq_observation(1)),
                )
            )
    ut_check(
        "M-DUAL-BOTH",
        expected=[(identity(alu), identity(brh))],
        actual=dual,
    )
    await complete_port(env, 0, wait_cycles=2)
    await complete_port(env, 1, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-ISSUE-DUAL")
@pytest.mark.asyncio
async def test_issue_dual_single(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A missing candidate on one port leaves only the other port valid."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    await env.send(make_req(0x62, FU_ALU))
    alu_seen = [0, 0]
    for _ in range(5):
        snap = await env.step()
        alu_seen[0] |= snap.deq0_valid
        alu_seen[1] |= snap.deq1_valid
    await env.reset()
    await env.send(make_req(0x63, FU_BRH, ftq_ptr_value=0x15))
    brh_seen = [0, 0]
    for _ in range(5):
        snap = await env.step()
        brh_seen[0] |= snap.deq0_valid
        brh_seen[1] |= snap.deq1_valid
    ut_check(
        "M-DUAL-SINGLE",
        expected={"alu_only": [1, 0], "brh_only": [0, 1]},
        actual={"alu_only": alu_seen, "brh_only": brh_seen},
    )
    await complete_port(env, 1, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-VALIDCNT")
@pytest.mark.asyncio
async def test_valid_cnt_empty(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """An empty queue reports zero eligible entries on both dequeue ports."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    snap = await env.step()
    ut_check(
        "M-VALIDCNT-EMPTY",
        expected=(0, 0),
        actual=(snap.valid_cnt_0, snap.valid_cnt_1),
    )
    if (snap.valid_cnt_0, snap.valid_cnt_1) == (0, 0):
        cov.sample_valid_cnt("empty_zero", "deq0_zero")
        cov.sample_valid_cnt("empty_zero", "deq1_zero")


@pytest.mark.scenario("S-VALIDCNT")
@pytest.mark.asyncio
async def test_valid_cnt_type_filter(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Counts include only accepted FuTypes legal for each dequeue port."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    await env.enqueue_both(
        blocked_req(0x64, FU_ALU, psrc_0=0x31, psrc_1=0x31),
        blocked_req(0x65, FU_I2F, psrc_0=0x32, psrc_1=0x32),
    )
    await env.idle(2)
    deq0_case = (env.history[-1].valid_cnt_0, env.history[-1].valid_cnt_1)
    await env.reset()
    await env.enqueue_both(
        blocked_req(0x66, FU_BRH, psrc_0=0x33, psrc_1=0x33),
        blocked_req(0x67, FU_NJMP, psrc_0=0x34, psrc_1=0x34),
    )
    await env.idle(2)
    deq1_case = (env.history[-1].valid_cnt_0, env.history[-1].valid_cnt_1)
    ut_check(
        "M-VALIDCNT-TYPE",
        expected={"deq0_types": (2, 0), "deq1_types": (0, 2)},
        actual={"deq0_types": deq0_case, "deq1_types": deq1_case},
    )
    if deq0_case == (2, 0):
        cov.sample_valid_cnt("multi_mixed", "deq0_nonzero")
    if deq1_case == (0, 2):
        cov.sample_valid_cnt("multi_mixed", "deq1_nonzero")


@pytest.mark.scenario("S-VALIDCNT")
@pytest.mark.asyncio
async def test_valid_cnt_single_types(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Each legal FuType produces one eligible count on exactly its dequeue port."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    cases = (
        (FU_ALU, 0x69, "alu", (1, 0)),
        (FU_I2F, 0x6A, "i2f", (1, 0)),
        (FU_BRH, 0x6B, "brh", (0, 1)),
        (FU_NJMP, 0x6C, "njmp", (0, 1)),
    )
    actual = {}
    for index, (fu_type, rob_idx, kind, expected) in enumerate(cases):
        await env.reset()
        req = blocked_req(
            rob_idx,
            fu_type,
            psrc_0=0x90 + index,
            psrc_1=0x90 + index,
        )
        await env.send(req)
        await env.idle(2)
        observed = (env.history[-1].valid_cnt_0, env.history[-1].valid_cnt_1)
        actual[kind] = observed
        if observed == expected:
            relation = "deq0_nonzero" if expected[0] else "deq1_nonzero"
            cov.sample_valid_cnt(f"single_{kind}", relation)
    await env.reset()
    ut_check(
        "M-VALIDCNT-TYPE",
        expected={kind: expected for _, _, kind, expected in cases},
        actual=actual,
    )
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-VALIDCNT")
@pytest.mark.asyncio
async def test_valid_cnt_issued_deduction(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Valid count falls as an entry transitions from eligible to issued."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = blocked_req(0x68, FU_ALU, psrc_0=0x35, psrc_1=0x35)
    await env.send(req)
    await env.idle(2)
    before = env.history[-1].valid_cnt_0
    wake_snap = await env.pulse_wakeup_iq(
        0, 0x35, rf_wen=1, fields={"is0Lat": 0}
    )
    after_snaps = await env.idle(4)
    after = [snap.valid_cnt_0 for snap in after_snaps]
    ut_check(
        "M-VALIDCNT-ISSUED",
        expected={"before_wakeup": 1, "after_wakeup": [0] * len(after)},
        actual={"before_wakeup": before, "after_wakeup": after},
    )
    if before == 1 and after == [0] * len(after):
        cov.sample_valid_cnt("issued_adjusted", "deq0_zero")
    all_snaps = [wake_snap] + after_snaps
    if any(snap.deq0_valid and snap.valid_cnt_0 == 0 for snap in all_snaps):
        cov.sample_valid_cnt("same_cycle_issue", "deq0_zero")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-FLUSH")
@pytest.mark.asyncio
async def test_flush_level_exact_match(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Level 1 flushes the matching ROB entry and all younger entries, keeping older ones."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req_old = blocked_req(3, FU_ALU, psrc_0=0x30, psrc_1=0x30)
    req_a = blocked_req(5, FU_ALU, psrc_0=0x30, psrc_1=0x30)
    req_b = blocked_req(7, FU_ALU, psrc_0=0x30, psrc_1=0x30)
    req_c = blocked_req(9, FU_ALU, psrc_0=0x30, psrc_1=0x30)
    for req in (req_old, req_a, req_b, req_c):
        await env.send(req)
    await env.idle(2)
    await env.pulse_flush(5, rob_flag=0, rob_is_former=0, level=1)
    await env.idle(1)
    await env.pulse_wakeup_iq(0, 0x30, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(6)

    observed = [identity(obs) for obs in env.deq_log[0]]
    expected = [identity(req_old)]
    ut_check("M-FLUSH-LEVEL", expected=expected, actual=observed)
    ut_check("M-FLUSH-KEEP", expected=expected, actual=observed)
    if observed == expected:
        cov.sample_flush("level1_exact_match", "multi_entry")
        cov.sample_flush("unmatched_kept", "multi_entry")

    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-FLUSH")
@pytest.mark.asyncio
async def test_flush_order_and_keep(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Level 0 order flush removes younger entries and keeps the older entry."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req_a = blocked_req(5, FU_ALU, psrc_0=0x31, psrc_1=0x31)
    req_b = blocked_req(7, FU_ALU, psrc_0=0x31, psrc_1=0x31)
    req_c = blocked_req(9, FU_ALU, psrc_0=0x31, psrc_1=0x31)
    for req in (req_a, req_b, req_c):
        await env.send(req)
    await env.idle(2)
    await env.pulse_flush(6, rob_flag=0, rob_is_former=0, level=0)
    await env.idle(1)
    await env.pulse_wakeup_iq(0, 0x31, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(6)

    observed = [identity(obs) for obs in env.deq_log[0]]
    expected = [identity(req_a)]
    ut_check("M-FLUSH-ORDER", expected=expected, actual=observed)
    ut_check("M-FLUSH-KEEP", expected=expected, actual=observed)
    if observed == expected:
        cov.sample_flush("level0_order_match", "multi_entry")
        cov.sample_flush("unmatched_kept", "multi_entry")

    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-FLUSH")
@pytest.mark.asyncio
async def test_flush_high_rob_idx(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A level-0 flush above ROB index 63 keeps the matching entry and flushes younger."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req_old = blocked_req(0x3F, FU_ALU, psrc_0=0x33, psrc_1=0x33)
    req_match = blocked_req(0x40, FU_ALU, psrc_0=0x33, psrc_1=0x33)
    req_young = blocked_req(0x41, FU_ALU, psrc_0=0x33, psrc_1=0x33)
    for req in (req_old, req_match, req_young):
        await env.send(req)
    await env.idle(2)
    await env.pulse_flush(0x40, rob_flag=0, rob_is_former=0, level=0)
    await env.idle(1)
    await env.pulse_wakeup_iq(0, 0x33, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(6)

    observed = [identity(obs) for obs in env.deq_log[0]]
    expected = [identity(req_old), identity(req_match)]
    ut_check("M-FLUSH-HIGH-ROB", expected=expected, actual=observed)
    await env.idle(2)
    for _ in range(4):
        await env.pulse_og1_final_success(0)
    await env.idle(1)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-CANCEL-LOAD")
@pytest.mark.asyncio
async def test_cancel_load(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """ld2Cancel blocks issue, clears readiness and allows recovery by wakeup."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(
        0x61,
        FU_ALU,
        src_type_0=SRC_TYPE_XP,
        src_type_1=SRC_TYPE_XP,
        psrc_0=0x40,
        psrc_1=0x40,
        src_state_0=SRC_STATE_RDY,
        src_state_1=SRC_STATE_RDY,
        src_load_dependency_0=(0b01, 0, 0),
        src_load_dependency_1=(0b01, 0, 0),
    )
    await env.send(req)
    snap_cancel = await env.step(cancel={"ldCancel_0_ld2Cancel": 1})
    await env.idle(2)
    issued_during_cancel = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-LDCANCEL-BLOCK",
        expected={"cancel_beat_valid": 0, "issued": []},
        actual={
            "cancel_beat_valid": snap_cancel.deq0_valid,
            "issued": issued_during_cancel,
        },
    )
    if snap_cancel.deq0_valid == 0 and not issued_during_cancel:
        cov.sample_cancel("ldcancel_blocks", "src0")
        cov.sample_cancel("ldcancel_blocks", "src1")

    await env.pulse_wakeup_iq(0, 0x40, rf_wen=1)
    await env.idle(4)
    issued_after = [identity(obs) for obs in env.deq_log[0]]
    ut_check("M-LDCANCEL-RECOVER", expected=[identity(req)], actual=issued_after)
    if issued_after == [identity(req)]:
        cov.sample_cancel("ldcancel_recovers", "src0")
        cov.sample_cancel("ldcancel_recovers", "src1")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-CANCEL-OG0")
@pytest.mark.asyncio
async def test_cancel_og0_blocks_bypass(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """og0Cancel cancels a same-cycle 0-latency IQ wakeup bypass in the complex pool."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    blocked = await fill_blocked_unique(
        env, start_rob=0x40, count=12, psrc_base=0x60
    )
    req = blocked[5]
    await env.idle(2)
    snap_cancel = await env.step(
        wakeup_from_iq={
            0: {"rfWen": 1, "pdest": req.psrc_0, "is0Lat": 1}
        },
        cancel={"og0Cancel_0": 1},
    )
    await env.idle(2)
    observed = [identity(obs) for obs in env.deq_log[0]]
    cov.sample_cancel("og0cancel_blocks_bypass", "src0")
    ut_check(
        "M-OG0CANCEL-BLOCK",
        expected={"cancel_beat_valid": 0, "issued": []},
        actual={
            "cancel_beat_valid": snap_cancel.deq0_valid,
            "issued": observed,
        },
    )
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-CANCEL-OG0")
@pytest.mark.asyncio
async def test_cancel_og0_control_issues(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Without og0Cancel a matching 0-latency IQ wakeup bypasses the complex busy source."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    blocked = await fill_blocked_unique(
        env, start_rob=0x40, count=12, psrc_base=0x60
    )
    req = blocked[5]
    await env.idle(2)
    snap_ctrl = await env.step(
        wakeup_from_iq={
            0: {"rfWen": 1, "pdest": req.psrc_0, "is0Lat": 1}
        }
    )
    await env.idle(2)
    observed = [identity(obs) for obs in env.deq_log[0]]
    first = observed[0] if observed else None
    cov.sample_cancel("og0cancel_control_issues", "src0")
    ut_check(
        "M-OG0CANCEL-CONTROL",
        expected={"bypass_issued": True, "identity": identity(req)},
        actual={
            "bypass_issued": first == identity(req),
            "identity": first,
        },
    )
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-RESP-OG0-OG1")
@pytest.mark.asyncio
async def test_resp_og0_failed(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """og0Resp failed clears issued and allows a retry on the same port."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x70, FU_BRH, channel_idx=4, ftq_ptr_value=0x18)
    await env.send(req)
    await env.step()
    await env.step(responses={"og0Resp_1_failed": 1})
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[1]]
    ut_check(
        "M-RESP-FAILED",
        expected=[identity(req), identity(req)],
        actual=observed,
    )
    if observed == [identity(req), identity(req)]:
        cov.sample_issue_once_resp("og0_failed_retry", "deq1")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-RESP-OG0-OG1")
@pytest.mark.asyncio
async def test_resp_og1_final_success(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """og1Resp finalSuccess completes the entry so it never reissues."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x71, FU_ALU, channel_idx=5)
    await env.send(req)
    await env.idle(3)
    await env.pulse_og1_final_success(0)
    await env.idle(3)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-RESP-FINAL-SUCCESS",
        expected=[identity(req)],
        actual=observed,
    )
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-RESP-OG0-OG1")
@pytest.mark.asyncio
async def test_resp_og1_final_zero(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """og1Resp finalSuccess=0 keeps the issued entry and prevents a duplicate."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x72, FU_BRH, channel_idx=6, ftq_ptr_value=0x19)
    await env.send(req)
    await env.idle(3)
    await env.step(responses={"og1Resp_1_finalSuccess": 0})
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[1]]
    ut_check(
        "M-RESP-FINAL-ZERO",
        expected=[identity(req)],
        actual=observed,
    )
    if observed == [identity(req)]:
        cov.sample_issue_once_resp("og1_final_zero_hold", "deq1")
    await env.pulse_og1_final_success(1)
    await env.idle(2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-SRC")
@pytest.mark.asyncio
async def test_wakeup_src_nomatch(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Non-matching or disabled wakeups do not make an integer source ready."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = blocked_req(0x80, FU_ALU, psrc_0=0x41, psrc_1=0x41)
    await env.send(req)
    await env.idle(2)
    await env.pulse_wakeup_iq(0, 0x42, rf_wen=1, fields={"is0Lat": 0})
    await env.pulse_wakeup_iq(0, 0x41, rf_wen=0, fields={"is0Lat": 0})
    await env.pulse_wakeup_wb(0x43, rf_wen=1, valid=1)
    await env.pulse_wakeup_wb(0x41, rf_wen=0, valid=1)
    await env.idle(2)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check("M-WAKE-NOMATCH", expected=[], actual=observed)
    if not observed:
        cov.sample_wakeup_src("iq_nomatch", "src0")
        cov.sample_wakeup_src("iq_rfwen0", "src0")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-SRC")
@pytest.mark.asyncio
async def test_wakeup_src_iq_ready(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A matching IQ wakeup with rfWen=1 makes a busy integer source ready."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = blocked_req(0x81, FU_ALU, psrc_0=0x44, psrc_1=0x44)
    await env.send(req)
    await env.idle(2)
    await env.pulse_wakeup_iq(0, 0x44, rf_wen=1, fields={"is0Lat": 0})
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check("M-WAKE-IQ-READY", expected=[identity(req)], actual=observed)
    if observed == [identity(req)]:
        cov.sample_wakeup_src("iq_match", "src0")
        cov.sample_wakeup_src("iq_match", "src1")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-SRC")
@pytest.mark.asyncio
async def test_wakeup_src_iq_delayed_enq_entry(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Delayed IQ wakeup updates both sources while an entry is in the enq slot."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(
        0x84,
        FU_ALU,
        src_type_0=SRC_TYPE_XP,
        src_type_1=SRC_TYPE_XP,
        src_state_0=SRC_STATE_BUSY,
        src_state_1=SRC_STATE_BUSY,
        psrc_0=0x71,
        psrc_1=0x72,
        use_reg_cache_0=1,
        use_reg_cache_1=1,
        reg_cache_idx_0=0x21,
        reg_cache_idx_1=0x22,
    )
    await env.send(req)
    await env.step(
        wakeup_from_iq_delayed={
            0: {"rfWen": 1, "pdest": 0x71, "rcDest": 0x23},
            1: {"rfWen": 1, "pdest": 0x72, "rcDest": 0x24},
        }
    )
    await env.idle(4)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check("M-WAKE-IQ-READY", expected=[identity(req)], actual=observed)
    if observed == [identity(req)]:
        cov.sample_wakeup_src("iq_match", "src0")
        cov.sample_wakeup_src("iq_match", "src1")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-SRC")
@pytest.mark.asyncio
async def test_wakeup_src_wb_ready(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """WB wakeup requires valid=1, rfWen=1, and a matching destination."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(
        0x82,
        FU_ALU,
        src_type_0=SRC_TYPE_XP,
        src_type_1=SRC_TYPE_XP,
        psrc_0=0x46,
        psrc_1=0x45,
        src_state_0=SRC_STATE_RDY,
        src_state_1=SRC_STATE_BUSY,
    )
    await env.send(req)
    await env.idle(2)
    await env.pulse_wakeup_wb(0x45, rf_wen=1, valid=0)
    await env.idle(2)
    after_invalid = [identity(obs) for obs in env.deq_log[0]]
    await env.pulse_wakeup_wb(0x45, rf_wen=1, valid=1)
    await env.idle(4)
    after_valid = [identity(obs) for obs in env.deq_log[0]]
    ut_check(
        "M-WAKE-WB-READY",
        expected={
            "valid_zero_beats": 0,
            "valid_one_issued": [identity(req)],
        },
        actual={
            "valid_zero_beats": len(after_invalid),
            "valid_one_issued": after_valid,
        },
    )
    if not after_invalid:
        cov.sample_wakeup_src("wb_invalid", "src1")
    if after_valid == [identity(req)]:
        cov.sample_wakeup_src("wb_valid_match", "src1")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-SRC")
@pytest.mark.asyncio
async def test_wakeup_src_nonint(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A non-integer source is not woken by IQ or WB wakeup broadcasts."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(
        0x83,
        FU_ALU,
        src_type_0=SRC_TYPE_FP,
        psrc_0=0x46,
        src_state_0=SRC_STATE_BUSY,
    )
    await env.send(req)
    await env.idle(2)
    await env.pulse_wakeup_iq(0, 0x46, rf_wen=1, fields={"is0Lat": 0})
    await env.pulse_wakeup_wb(0x46, rf_wen=1, valid=1)
    await env.idle(3)
    observed = [identity(obs) for obs in env.deq_log[0]]
    ut_check("M-WAKE-NONINT", expected=[], actual=observed)
    if not observed:
        cov.sample_wakeup_src("nonint_blocked", "src0")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-BUSYTABLE")
@pytest.mark.asyncio
async def test_busytable_mask_write_bitmap(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """External read bit3 masks i2f; write shifts bit2; bitmap mismatch is explicit."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req1 = make_req(0x81, FU_I2F, fp_wen=1)
    await env.send(req1)
    masked_snaps = [await env.step(busy_read=0b1000) for _ in range(3)]
    masked_valid = [snap.deq0_valid for snap in masked_snaps]
    ut_check(
        "M-BUSY-EXT-I2F",
        expected=0,
        actual=sum(masked_valid),
    )
    if sum(masked_valid) == 0:
        cov.sample_busy_table("i2f", "bit3_set", "no_write")

    issue_snap = await wait_for_deq_snapshot(
        env, 0, timeout_cycles=8, busy_read=0
    )
    write_seq = [issue_snap.fp_wb_busy_write]
    for _ in range(3):
        write_seq.append((await env.step()).fp_wb_busy_write)
    ut_check(
        "M-BUSY-WRITE-SHIFT",
        expected=[4, 2, 1, 0],
        actual=write_seq,
    )
    if write_seq == [4, 2, 1, 0]:
        for event in ("write_shift_100", "write_shift_010", "write_shift_001"):
            cov.sample_busy_table("i2f", "all_zero", event)
    await flush_all(env)
    env.finish(expected_outstanding=0)

    await env.reset()
    req2 = make_req(0x82, FU_I2F, fp_wen=1)
    await env.send(req2)
    otherbits_snaps = [
        await env.step(busy_read=0b0100) for _ in range(6)
    ]
    otherbits_valid = [snap.deq0_valid for snap in otherbits_snaps]
    ut_check(
        "M-BUSY-EXT-OTHERBITS",
        expected=1,
        actual=sum(otherbits_valid),
    )
    ut_check(
        "M-BUSY-BITMAP-DIFF",
        expected={
            "write_value": 4,
            "bit3_masks_i2f": True,
            "write_value_masks_i2f": False,
        },
        actual={
            "write_value": write_seq[0],
            "bit3_masks_i2f": sum(masked_valid) == 0,
            "write_value_masks_i2f": sum(otherbits_valid) == 0,
        },
    )
    if any(otherbits_valid):
        cov.sample_busy_table("i2f", "other_bits_set", "no_write")
    if (
        write_seq[0] == 4
        and sum(masked_valid) == 0
        and sum(otherbits_valid) == 1
    ):
        cov.sample_busy_table("i2f", "bit3_set", "write_read_bitmap_diff")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-BUSYTABLE")
@pytest.mark.asyncio
async def test_busytable_alu_control_read_modes(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """ALU remains issuable under every external busy-table read mode."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    modes = (
        (0b1000, "bit3_set"),
        (0b0100, "other_bits_set"),
        (0b0000, "all_zero"),
    )
    actual = {}
    for offset, (busy_read, label) in enumerate(modes):
        await env.reset()
        req = make_req(
            0x84 + offset,
            FU_ALU,
            channel_idx=offset + 1,
            psrc_0=0x55,
            psrc_1=0x55,
        )
        await env.send(req)
        snaps = [await env.step(busy_read=busy_read) for _ in range(4)]
        observed = sum(snap.deq0_valid for snap in snaps)
        actual[label] = observed
        if observed == 1:
            cov.sample_busy_table("alu", label, "no_write")
    await env.reset()
    ut_check(
        "M-BUSY-EXT-OTHERBITS",
        expected={label: 1 for _, label in modes},
        actual=actual,
    )
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-BUSYTABLE")
@pytest.mark.asyncio
async def test_busytable_og0_clear(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """og0Resp failed clears the fpWb busy table bit for i2f."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x83, FU_I2F, fp_wen=1)
    await env.send(req)
    issue_snap = await env.step()
    clear_snap = await env.step(
        responses={"og0Resp_0_failed": 1, "og0Resp_0_fuType": FU_I2F}
    )
    ut_check(
        "M-BUSY-OG0-CLEAR",
        expected={"issue_seen": True, "clear_write": 0},
        actual={
            "issue_seen": bool(issue_snap.deq0_valid),
            "clear_write": clear_snap.fp_wb_busy_write,
        },
    )
    if issue_snap.deq0_valid and clear_snap.fp_wb_busy_write == 0:
        cov.sample_busy_table("i2f", "all_zero", "og0_failed_clear")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-BUSYTABLE-I2F")
@pytest.mark.asyncio
async def test_busytable_i2f_window(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """busyTableI2F shifts 100 -> 010 -> 001 -> 000 only after fpWen issue."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x91, FU_I2F, fp_wen=1)
    await env.send(req)
    issue_snap = await wait_for_deq_snapshot(env, 0, timeout_cycles=8)
    seq = [issue_snap.busy_table_i2f]
    for _ in range(3):
        seq.append((await env.step()).busy_table_i2f)
    ut_check(
        "M-I2F-BUSY-WINDOW",
        expected=[4, 2, 1, 0],
        actual=seq,
    )
    if seq == [4, 2, 1, 0]:
        for label in ("bit2_set", "bit1_set", "bit0_set", "cleared"):
            cov.sample_busytable_i2f(label)
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-BUSYTABLE-I2F")
@pytest.mark.asyncio
async def test_busytable_i2f_no_fpwen_control(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """fpWen=0 issue does not set busyTableI2F."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0x92, FU_ALU, fp_wen=0)
    await env.send(req)
    issue_snap = await wait_for_deq_snapshot(env, 0, timeout_cycles=8)
    seq = [issue_snap.busy_table_i2f]
    for _ in range(3):
        seq.append((await env.step()).busy_table_i2f)
    ut_check(
        "M-I2F-BUSY-NOFP",
        expected=[0, 0, 0, 0],
        actual=seq,
    )
    if seq == [0, 0, 0, 0]:
        cov.sample_busytable_i2f("nofp_no_set")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-TO-IQ")
@pytest.mark.asyncio
async def test_wakeup_to_iq(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """wakeupToIQ_0 emits alu lat0/i2f lat3 fields and cancels on flush/fail."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0xB0, FU_ALU, rf_wen=1, pdest=0x35)
    await env.send(req)
    issue_cycle = None
    wake_events = []
    for _ in range(5):
        snap = await env.step(cancel={"replaceRCIdx_0": 0x2A})
        wake = snap.wakeup_fields()
        if snap.deq0_valid and issue_cycle is None:
            issue_cycle = snap.cycle
        if wake.get("valid", 0):
            wake_events.append((snap.cycle, wake))
    expected_fields = _wakeup_expected(
        pdest=0x35,
        rf_wen=1,
        is0_lat=1,
        rc_dest=0x2A,
    )
    actual_events = [
        {
            "offset": cycle - issue_cycle if issue_cycle is not None else None,
            "fields": _wakeup_subset(fields, expected_fields),
        }
        for cycle, fields in wake_events
    ]
    ut_check(
        "M-WAKEIQ-ALU",
        expected={
            "issue_seen": True,
            "events": [{"offset": 0, "fields": expected_fields}],
        },
        actual={"issue_seen": issue_cycle is not None, "events": actual_events},
    )
    if issue_cycle is not None:
        cov.sample_wakeup_to_iq("alu_lat0", "nonzero")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-TO-IQ")
@pytest.mark.asyncio
async def test_wakeup_to_iq_i2f(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """wakeupToIQ_0 delays i2f by three cycles and preserves payload fields."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0xB1, FU_I2F, rf_wen=1, pdest=0x36)
    await env.send(req)
    issue_cycle = None
    wake_events = []
    for _ in range(8):
        snap = await env.step(cancel={"replaceRCIdx_0": 0x2B})
        wake = snap.wakeup_fields()
        if snap.deq0_valid and issue_cycle is None:
            issue_cycle = snap.cycle
        if wake.get("valid", 0):
            wake_events.append((snap.cycle, wake))
    expected_fields = _wakeup_expected(
        pdest=0x36,
        rf_wen=1,
        is0_lat=0,
        rc_dest=0x2B,
    )
    actual_events = [
        {
            "offset": cycle - issue_cycle if issue_cycle is not None else None,
            "fields": _wakeup_subset(fields, expected_fields),
        }
        for cycle, fields in wake_events
    ]
    ut_check(
        "M-WAKEIQ-I2F",
        expected={
            "issue_seen": True,
            "events": [{"offset": 3, "fields": expected_fields}],
        },
        actual={"issue_seen": issue_cycle is not None, "events": actual_events},
    )
    if issue_cycle is not None:
        cov.sample_wakeup_to_iq("i2f_lat3", "nonzero")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-TO-IQ")
@pytest.mark.asyncio
async def test_wakeup_to_iq_no_rfwen(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """rfWen=0 is propagated as a non-write wakeup control, never as rfWen=1."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    req = make_req(0xB2, FU_ALU, rf_wen=0, pdest=0)
    await env.send(req)
    issue_cycle = None
    wake_events = []
    for _ in range(5):
        snap = await env.step(cancel={"replaceRCIdx_0": 0x2C})
        wake = snap.wakeup_fields()
        if snap.deq0_valid and issue_cycle is None:
            issue_cycle = snap.cycle
        if wake.get("valid", 0):
            wake_events.append((snap.cycle, wake))
    expected_fields = _wakeup_expected(
        pdest=0,
        rf_wen=0,
        is0_lat=1,
        rc_dest=0x2C,
    )
    actual_events = [
        {
            "offset": cycle - issue_cycle if issue_cycle is not None else None,
            "fields": _wakeup_subset(fields, expected_fields),
        }
        for cycle, fields in wake_events
    ]
    ut_check(
        "M-WAKEIQ-NO-RFWEN",
        expected={
            "issue_seen": True,
            "events": [{"offset": 0, "fields": expected_fields}],
        },
        actual={"issue_seen": issue_cycle is not None, "events": actual_events},
    )
    if issue_cycle is not None:
        cov.sample_wakeup_to_iq("rfwen0_no_wakeup", "zero")
    await complete_port(env, 0, wait_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-TO-IQ")
@pytest.mark.asyncio
async def test_wakeup_to_iq_cancel(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Queued i2f wakeups are cancelled by flush, ldCancel, and og0Resp failed."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    flush_wakes = []
    flush_req = make_req(0xB3, FU_I2F, rf_wen=1, pdest=0x41)
    await env.reset()
    start = len(env.wakeup_log)
    await env.send(flush_req)
    await env.step()
    await env.step(
        flush={
            "valid": 1,
            "level": 1,
            "robIdx_flag": flush_req.rob_flag,
            "robIdx_value": flush_req.rob_idx,
            "robIdx_isFormer": flush_req.rob_is_former,
        }
    )
    await env.idle(5)
    flush_wakes = [
        obs["pdest"] for obs in env.wakeup_log[start:] if obs.get("valid", 0)
    ]

    ld_wakes = []
    ld_req = make_req(
        0xB4,
        FU_I2F,
        rf_wen=1,
        pdest=0x42,
        src_type_0=SRC_TYPE_XP,
        psrc_0=0x50,
        src_state_0=SRC_STATE_BUSY,
    )
    await env.reset()
    start = len(env.wakeup_log)
    await env.send(ld_req)
    await env.step(
        wakeup_from_iq={
            0: {
                "rfWen": 1,
                "pdest": 0x50,
                "is0Lat": 1,
                "loadDependency_0": 1,
            }
        }
    )
    await env.step(cancel={"ldCancel_0_ld2Cancel": 1})
    await env.idle(5)
    ld_wakes = [
        obs["pdest"] for obs in env.wakeup_log[start:] if obs.get("valid", 0)
    ]

    fail_wakes = []
    fail_req = make_req(0xB5, FU_I2F, rf_wen=1, pdest=0x43)
    await env.reset()
    start = len(env.wakeup_log)
    await env.send(fail_req)
    await env.step()
    await env.step(
        responses={"og0Resp_0_failed": 1},
        busy_read=0b1000,
    )
    for _ in range(5):
        await env.step(busy_read=0b1000)
    fail_wakes = [
        obs["pdest"] for obs in env.wakeup_log[start:] if obs.get("valid", 0)
    ]
    ut_check(
        "M-WAKEIQ-CANCEL",
        expected={"flush": [], "ld_cancel": [], "og0_fail": []},
        actual={
            "flush": flush_wakes,
            "ld_cancel": ld_wakes,
            "og0_fail": fail_wakes,
        },
    )
    if not flush_wakes:
        cov.sample_wakeup_to_iq("cancel_flush", "nonzero")
    if not ld_wakes:
        cov.sample_wakeup_to_iq("cancel_ldcancel", "nonzero")
    if not fail_wakes:
        cov.sample_wakeup_to_iq("cancel_og0fail", "nonzero")
    await flush_all(env)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-OUT-PAYLOAD")
@pytest.mark.asyncio
async def test_out_payload_deq0(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """deq0 payload fields match the accepted transaction history."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    requests = [
        make_req(
            0x90,
            FU_ALU,
            fu_op_type=0x123,
            channel_idx=1,
            rob_flag=1,
            rob_is_former=1,
            ftq_ptr_flag=1,
            ftq_ptr_value=0x2A,
            ftq_offset=0x13,
            psrc_0=0x12,
            psrc_1=0x13,
            pdest=0x55,
            rf_wen=1,
            fp_wen=1,
            sel_imm=0xA,
            imm=0xDEAD_BEEF,
            frm=5,
            fflags_wen=1,
            reg_cache_idx_0=0x2B,
            reg_cache_idx_1=0x2C,
        ),
        make_req(
            0x91,
            FU_I2F,
            fu_op_type=0x234,
            channel_idx=2,
            rob_flag=0,
            rob_is_former=1,
            ftq_ptr_flag=0,
            ftq_ptr_value=0x15,
            ftq_offset=0x0A,
            psrc_0=0x14,
            psrc_1=0x15,
            pdest=0x56,
            rf_wen=0,
            fp_wen=1,
            sel_imm=0x5,
            imm=0xCAFE_BABE,
            frm=2,
            fflags_wen=0,
            reg_cache_idx_0=0x2D,
            reg_cache_idx_1=0x2E,
        ),
    ]
    await env.enqueue_both(requests[0], requests[1])
    await env.idle(6)
    expected = {identity(req): expected_deq_fields(0, req) for req in requests}
    actual = {}
    for obs in env.deq_log[0]:
        oid = identity(obs)
        req = next(req for req in requests if identity(req) == oid)
        fields = expected_deq_fields(0, req)
        actual[oid] = {
            key: int(obs["fields"].get(key, -1)) for key in fields
        }
    ut_check("M-OUT-DEQ0", expected=expected, actual=actual)
    for obs in env.deq_log[0]:
        if obs["fu_kind"] in ("alu", "i2f"):
            cov.sample_out_payload(f"deq0_{obs['fu_kind']}", "deqdelay")
    await complete_port(env, 0, wait_cycles=2, hold_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-OUT-PAYLOAD")
@pytest.mark.asyncio
async def test_out_payload_deq1(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """deq1 payload fields match the accepted transaction history."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    requests = [
        make_req(
            0x92,
            FU_BRH,
            fu_op_type=0x345,
            channel_idx=3,
            rob_flag=1,
            rob_is_former=0,
            is_rvc=1,
            pred_taken=1,
            ftq_ptr_flag=1,
            ftq_ptr_value=0x31,
            ftq_offset=0x17,
            psrc_0=0x16,
            psrc_1=0x17,
            sel_imm=0xB,
            imm=0xABCDE,
            ras_action=2,
            reg_cache_idx_0=0x2F,
            reg_cache_idx_1=0x30,
        ),
        make_req(
            0x93,
            FU_NJMP,
            fu_op_type=0x456,
            channel_idx=4,
            rob_flag=0,
            rob_is_former=1,
            is_rvc=0,
            pred_taken=0,
            ftq_ptr_flag=0,
            ftq_ptr_value=0x09,
            ftq_offset=0x03,
            psrc_0=0x18,
            psrc_1=0x19,
            sel_imm=0xC,
            imm=0x12345,
            ras_action=1,
            reg_cache_idx_0=0x31,
            reg_cache_idx_1=0x32,
        ),
    ]
    await env.enqueue_both(requests[0], requests[1])
    await env.idle(6)
    expected = {identity(req): expected_deq_fields(1, req) for req in requests}
    actual = {}
    for obs in env.deq_log[1]:
        oid = identity(obs)
        req = next(req for req in requests if identity(req) == oid)
        fields = expected_deq_fields(1, req)
        actual[oid] = {
            key: int(obs["fields"].get(key, -1)) for key in fields
        }
    ut_check("M-OUT-DEQ1", expected=expected, actual=actual)
    for obs in env.deq_log[1]:
        if obs["fu_kind"] in ("brh", "njmp"):
            cov.sample_out_payload(f"deq1_{obs['fu_kind']}", "deqdelay")
    await complete_port(env, 1, wait_cycles=2, hold_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-OUT-PAYLOAD")
@pytest.mark.asyncio
async def test_out_payload_og1(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """deqOg1Payload fields align for every legal FuType on its dequeue port."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    requests = [
        make_req(
            0x94,
            FU_ALU,
            fu_op_type=0x567,
            channel_idx=5,
            rob_flag=1,
            rob_is_former=1,
            psrc_0=0x21,
            psrc_1=0x22,
            sel_imm=0xD,
            imm=0x89AB_CDEF,
            frm=3,
            fflags_wen=1,
        ),
        make_req(
            0x95,
            FU_I2F,
            fu_op_type=0x568,
            channel_idx=6,
            rob_flag=0,
            rob_is_former=1,
            psrc_0=0x25,
            psrc_1=0x26,
            sel_imm=0x4,
            imm=0x1234_5678,
            frm=4,
            fflags_wen=0,
        ),
        make_req(
            0x96,
            FU_BRH,
            fu_op_type=0x678,
            channel_idx=5,
            rob_flag=0,
            rob_is_former=1,
            ftq_ptr_value=0x22,
            psrc_0=0x23,
            psrc_1=0x24,
            is_rvc=1,
            pred_taken=1,
            sel_imm=0xE,
            imm=0x76543,
            ras_action=3,
        ),
        make_req(
            0x97,
            FU_NJMP,
            fu_op_type=0x679,
            channel_idx=7,
            rob_flag=1,
            rob_is_former=0,
            ftq_ptr_value=0x23,
            psrc_0=0x27,
            psrc_1=0x28,
            is_rvc=0,
            pred_taken=0,
            sel_imm=0x3,
            imm=0x34567,
            ras_action=2,
        ),
    ]
    await env.enqueue_both(requests[0], requests[1])
    await env.enqueue_both(requests[2], requests[3])
    await env.idle(10)
    expected = {
        identity(req): expected_og1_fields(req.deq_port, req) for req in requests
    }
    actual = {}
    for port, observations in ((0, env.deq_log[0]), (1, env.deq_log[1])):
        for obs in observations:
            oid = identity(obs)
            req = next(req for req in requests if identity(req) == oid)
            expected_fields = expected_og1_fields(port, req)
            actual[oid] = {
                key: int(obs["og1"].get(key, -1)) for key in expected_fields
            }
            cov.sample_out_payload(f"deq{port}_{req.kind}", "og1payload")
    ut_check("M-OUT-OG1", expected=expected, actual=actual)
    await complete_port(env, 0, wait_cycles=2, hold_cycles=2)
    await complete_port(env, 1, wait_cycles=2, hold_cycles=2)
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-OUT-PAYLOAD")
@pytest.mark.scenario("S-ENQ-TRANSITION")
@pytest.mark.asyncio
async def test_payload_full_queue_high_low_sweep(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """High/low payload sweep through a full queue checks every field and toggle direction."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    fu_pattern = (FU_ALU, FU_I2F, FU_BRH, FU_NJMP)

    def compare_payloads(requests, start0, start1, check_no_loss):
        observed0 = env.deq_log[0][start0:]
        observed1 = env.deq_log[1][start1:]
        observed_ids = sorted(
            identity(obs) for obs in observed0 + observed1
        )
        if check_no_loss:
            ut_check(
                "M-ENQ-TRANS-NO-LOSS",
                expected={
                    "count": len(requests),
                    "issued_sorted": sorted(identity(req) for req in requests),
                },
                actual={
                    "count": len(observed0) + len(observed1),
                    "issued_sorted": observed_ids,
                },
            )
        expected_fields0 = {}
        actual_fields0 = {}
        expected_fields1 = {}
        actual_fields1 = {}
        expected_og1 = {}
        actual_og1 = {}
        for port, observations in ((0, observed0), (1, observed1)):
            for obs in observations:
                oid = identity(obs)
                req = next(req for req in requests if identity(req) == oid)
                if port == 0:
                    expected = expected_deq_fields(0, req)
                    expected_fields0[oid] = expected
                    actual_fields0[oid] = {
                        key: int(obs["fields"].get(key, -1)) for key in expected
                    }
                else:
                    expected = expected_deq_fields(1, req)
                    expected_fields1[oid] = expected
                    actual_fields1[oid] = {
                        key: int(obs["fields"].get(key, -1)) for key in expected
                    }
                expected_og1[oid] = expected_og1_fields(port, req)
                actual_og1[oid] = {
                    key: int(obs["og1"].get(key, -1))
                    for key in expected_og1[oid]
                }
        ut_check("M-OUT-DEQ0", expected=expected_fields0, actual=actual_fields0)
        ut_check("M-OUT-DEQ1", expected=expected_fields1, actual=actual_fields1)
        ut_check("M-OUT-OG1", expected=expected_og1, actual=actual_og1)

    high_requests = []
    for offset in range(17):
        high_requests.append(
            make_req(
                0xFF - offset,
                fu_pattern[offset % len(fu_pattern)],
                fu_op_type=0xFFF,
                channel_idx=0x7,
                rob_flag=1,
                rob_is_former=1,
                is_rvc=1,
                pred_taken=1,
                ftq_ptr_flag=1,
                ftq_ptr_value=0x3F,
                ftq_offset=0x1F,
                src_type_0=SRC_TYPE_XP,
                src_type_1=SRC_TYPE_FP,
                src_state_0=SRC_STATE_BUSY,
                src_state_1=SRC_STATE_RDY,
                psrc_0=0xFF,
                psrc_1=0xFF,
                pdest=0xFF,
                rf_wen=1,
                fp_wen=1,
                sel_imm=0xF,
                imm=0xFFFF_FFFF,
                frm=7,
                fflags_wen=1,
                ras_action=3,
                src_load_dependency_0=(3, 3, 3),
                src_load_dependency_1=(3, 3, 3),
                use_reg_cache_0=1,
                use_reg_cache_1=1,
                reg_cache_idx_0=0x3F,
                reg_cache_idx_1=0x3F,
            )
        )
    for req in high_requests:
        await env.send(req)
    await env.idle(2)
    await env.pulse_wakeup_iq(
        0,
        0xFF,
        rf_wen=1,
        fields={"is0Lat": 0, "rcDest": 0x3F},
    )
    await wait_for_deq_logs(env, {0: 9, 1: 8}, timeout_cycles=50)
    await env.idle(1)
    compare_payloads(high_requests, 0, 0, check_no_loss=True)

    for _ in range(25):
        await env.step(
            responses={
                "og1Resp_0_finalSuccess": 1,
                "og1Resp_1_finalSuccess": 1,
            }
        )
    env.finish(expected_outstanding=0)

    base0 = len(env.deq_log[0])
    base1 = len(env.deq_log[1])
    low_requests = []
    for offset in range(17):
        low_requests.append(
            make_req(
                offset,
                fu_pattern[offset % len(fu_pattern)],
                fu_op_type=0,
                channel_idx=0,
                rob_flag=0,
                rob_is_former=0,
                is_rvc=0,
                pred_taken=0,
                ftq_ptr_flag=0,
                ftq_ptr_value=0,
                ftq_offset=0,
                src_type_0=SRC_TYPE_IMM,
                src_type_1=SRC_TYPE_IMM,
                src_state_0=SRC_STATE_RDY,
                src_state_1=SRC_STATE_RDY,
                psrc_0=0,
                psrc_1=0,
                pdest=0,
                rf_wen=0,
                fp_wen=0,
                sel_imm=0,
                imm=0,
                frm=0,
                fflags_wen=0,
                ras_action=0,
                src_load_dependency_0=(0, 0, 0),
                src_load_dependency_1=(0, 0, 0),
                use_reg_cache_0=0,
                use_reg_cache_1=0,
                reg_cache_idx_0=0,
                reg_cache_idx_1=0,
            )
        )
    for req in low_requests:
        await env.send(req)
    await wait_for_deq_logs(
        env,
        {0: base0 + 9, 1: base1 + 8},
        timeout_cycles=50,
    )
    await env.idle(1)
    compare_payloads(low_requests, base0, base1, check_no_loss=True)

    for _ in range(25):
        await env.step(
            responses={
                "og1Resp_0_finalSuccess": 1,
                "og1Resp_1_finalSuccess": 1,
            }
        )
    env.finish(expected_outstanding=0)


@pytest.mark.scenario("S-WAKEUP-SRC")
@pytest.mark.asyncio
async def test_wakeup_all_sources_sweep(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Every IQ wakeup source, direct/delayed WB and replaceRCIdx drive a legal wake."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    results = {}
    for delayed in (False, True):
        for source in range(9):
            await env.reset()
            req = make_req(
                0x30 + source + (9 if delayed else 0),
                FU_ALU,
                src_type_0=SRC_TYPE_XP,
                psrc_0=0xFF,
                src_state_0=SRC_STATE_BUSY,
                reg_cache_idx_0=0x3F,
            )
            await env.send(req)
            fields = {"rfWen": 1, "pdest": 0xFF, "rcDest": 0x3F}
            if source <= 5:
                fields.update(
                    {
                        "is0Lat": 1,
                        "loadDependency_0": 3,
                        "loadDependency_1": 3,
                        "loadDependency_2": 3,
                    }
                )
            group = "wakeup_from_iq_delayed" if delayed else "wakeup_from_iq"
            start = len(env.deq_log[0])
            await env.step(
                **{group: {source: fields}},
                cancel={"replaceRCIdx_0": 0x3F},
            )
            await env.idle(4)
            label = f"{'delayed' if delayed else 'direct'}_iq{source}"
            results[label] = [
                identity(x) for x in env.deq_log[0][start:]
            ] == [identity(req)]
            await complete_port(env, 0, wait_cycles=2)
            env.finish(expected_outstanding=0)

    for delayed in (False, True):
        await env.reset()
        req = make_req(
            0x50 + (1 if delayed else 0),
            FU_ALU,
            src_type_0=SRC_TYPE_XP,
            psrc_0=0xFF,
            src_state_0=SRC_STATE_BUSY,
        )
        await env.send(req)
        group = "wakeup_from_wb_delayed" if delayed else "wakeup_from_wb"
        start = len(env.deq_log[0])
        await env.step(
            **{group: {"valid": 1, "rfWen": 1, "pdest": 0xFF}},
            cancel={"replaceRCIdx_0": 0x3F},
        )
        await env.idle(4)
        label = f"{'delayed' if delayed else 'direct'}_wb"
        results[label] = [
            identity(x) for x in env.deq_log[0][start:]
        ] == [identity(req)]
        await complete_port(env, 0, wait_cycles=2)
        env.finish(expected_outstanding=0)

    ut_check(
        "M-WAKE-IQ-READY",
        expected={label: True for label in results},
        actual=results,
    )


@pytest.mark.scenario("S-ENQ-TRANSITION")
@pytest.mark.asyncio
async def test_futype_full_queue_sweep(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Fill both enqueue slots and the blocked queue with each FuType, then drain in order."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    observed = {}
    for fu_type in (FU_ALU, FU_I2F, FU_BRH, FU_NJMP):
        label = FU_KIND_BY_VALUE[fu_type]
        port = 0 if fu_type in (FU_ALU, FU_I2F) else 1
        await env.reset()
        blocked = []
        for offset in range(18):
            if env.history and env.history[-1].enq_ready == 0:
                break
            req = blocked_req(1 + offset, fu_type=fu_type)
            snap = await env.enqueue(offset % 2, req, timeout_cycles=2)
            blocked.append(req)
            if snap.enq_ready == 0:
                break
        n = len(blocked)
        base0 = len(env.deq_log[0])
        base1 = len(env.deq_log[1])
        await env.idle(2)
        await env.pulse_wakeup_iq(0, 0x20, rf_wen=1, fields={"is0Lat": 0})
        for _ in range(n + 30):
            await env.step()
            if len(env.deq_log[port]) - (base0 if port == 0 else base1) >= n:
                break
        issued_port = [
            identity(x)
            for x in env.deq_log[port][base0 if port == 0 else base1 :]
        ]
        other_port = [
            identity(x)
            for x in env.deq_log[1 - port][base1 if port == 0 else base0 :]
        ]
        expected_ids = [identity(req) for req in blocked]
        observed[label] = {
            "accepted": n,
            "issued_count": len(issued_port),
            "other_port_count": len(other_port),
            "ordered": issued_port == expected_ids,
        }
        for _ in range(n + 2):
            await env.pulse_og1_final_success(port)
        await env.idle(2)
        env.finish(expected_outstanding=0)

    ut_check(
        "M-FUTYPE-FULL-SWEEP",
        expected={
            label: {
                "accepted": 16,
                "issued_count": 16,
                "other_port_count": 0,
                "ordered": True,
            }
            for label in observed
        },
        actual=observed,
    )


@pytest.mark.scenario("S-OUT-PAYLOAD")
@pytest.mark.asyncio
async def test_out_rf_bank_ren(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Ready integer sources drive the one-hot rfBankRen bank selected by psrc[1:0]."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    cases = (
        ("deq0_bank01", FU_ALU, 0, 0x30, 0x31),
        ("deq0_bank23", FU_I2F, 0, 0x32, 0x33),
        ("deq0_src1_bank2", FU_ALU, 0, 0x30, 0x32),
        ("deq1_bank12", FU_BRH, 1, 0x31, 0x32),
        ("deq1_bank30", FU_NJMP, 1, 0x33, 0x30),
        ("deq1_src1_bank1", FU_BRH, 1, 0x33, 0x31),
        ("deq0_zero_src", FU_ALU, 0, 0x00, 0x31),
    )
    expected_by_label = {}
    actual_by_label = {}
    beat_counts = {}
    for label, fu_type, port, psrc0, psrc1 in cases:
        await env.reset()
        req = make_req(
            0x90 + len(beat_counts),
            fu_type,
            src_type_0=SRC_TYPE_XP,
            src_type_1=SRC_TYPE_XP,
            src_state_0=SRC_STATE_RDY,
            src_state_1=SRC_STATE_RDY,
            psrc_0=psrc0,
            psrc_1=psrc1,
        )
        base = len(env.deq_log[port])
        await env.send(req)
        await env.idle(4)
        beats = env.deq_log[port][base:]
        fields = beats[0]["fields"] if beats else {}

        expected = {}
        for src, psrc in enumerate((psrc0, psrc1)):
            mask = 1 << (psrc & 0x3) if psrc != 0 else 0
            for bank in range(4):
                expected[f"rfBankRen_{src}_{bank}"] = int(
                    bool(mask & (1 << bank))
                )
        expected_by_label[label] = expected
        actual_by_label[label] = {
            key: int(fields.get(key, -1)) for key in expected
        }
        beat_counts[label] = len(beats)
        await complete_port(env, port, wait_cycles=2)
        env.finish(expected_outstanding=0)

    ut_check(
        "M-OUT-RFBANKREN",
        expected=expected_by_label,
        actual=actual_by_label,
    )
    ut_check(
        "M-OUT-RFBANKREN-BEATS",
        expected={label: 1 for label in expected_by_label},
        actual=beat_counts,
    )


@pytest.mark.scenario("S-CANCEL-LOAD")
@pytest.mark.asyncio
async def test_cancel_load_all_channels(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Every ld2Cancel channel, source dependency slot and enqueue port blocks then recovers."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    observed = {}
    for dep in range(3):
        for src in (0, 1):
            for enq_port in (0, 1):
                label = f"dep{dep}_src{src}_enq{enq_port}"
                await env.reset()
                deps = tuple(0b01 if index == dep else 0 for index in range(3))
                psrc = 0x40 + dep * 4 + src * 2 + enq_port
                req = make_req(
                    0x61 + dep * 4 + src * 2 + enq_port,
                    FU_ALU,
                    src_type_0=SRC_TYPE_XP,
                    src_type_1=SRC_TYPE_XP,
                    psrc_0=psrc,
                    psrc_1=psrc,
                    src_state_0=SRC_STATE_RDY,
                    src_state_1=SRC_STATE_RDY,
                    src_load_dependency_0=deps if src == 0 else (0, 0, 0),
                    src_load_dependency_1=deps if src == 1 else (0, 0, 0),
                )
                await env.send(req, port=enq_port)
                base0 = len(env.deq_log[0])
                snap_cancel = await env.step(cancel={f"ldCancel_{dep}_ld2Cancel": 1})
                await env.idle(2)
                blocked_issued = [
                    identity(x) for x in env.deq_log[0][base0:]
                ]
                await env.pulse_wakeup_iq(
                    0,
                    psrc,
                    rf_wen=1,
                    fields={"is0Lat": 0},
                )
                await env.idle(4)
                recovered = [
                    identity(x) for x in env.deq_log[0][base0:]
                ] == [identity(req)]
                observed[label] = {
                    "cancel_beat_valid": snap_cancel.deq0_valid,
                    "blocked_issued": blocked_issued,
                    "recovered": recovered,
                }
                await complete_port(env, 0, wait_cycles=2)
                env.finish(expected_outstanding=0)

    ut_check(
        "M-LDCANCEL-ALL-CHANNELS",
        expected={
            label: {
                "cancel_beat_valid": 0,
                "blocked_issued": [],
                "recovered": True,
            }
            for label in observed
        },
        actual=observed,
    )


@pytest.mark.scenario("S-CANCEL-OG0")
@pytest.mark.asyncio
async def test_cancel_og0_all_lanes(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Each exported og0Cancel lane suppresses its matching 0-latency complex wakeup."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    lanes = ((0, 0), (2, 1), (4, 2), (6, 3), (7, 4), (8, 5))
    observed = {}
    for cancel_index, wakeup_source in lanes:
        label = f"og0Cancel_{cancel_index}"
        await env.reset()
        blocked = await fill_blocked_unique(
            env, start_rob=0x40, count=12, psrc_base=0x60
        )
        req = blocked[5]
        await env.idle(2)
        base0 = len(env.deq_log[0])
        snap_cancel = await env.step(
            wakeup_from_iq={
                wakeup_source: {
                    "rfWen": 1,
                    "pdest": req.psrc_0,
                    "is0Lat": 1,
                }
            },
            cancel={f"og0Cancel_{cancel_index}": 1},
        )
        await env.idle(2)
        observed[label] = {
            "cancel_beat_valid": snap_cancel.deq0_valid,
            "issued": [identity(x) for x in env.deq_log[0][base0:]],
        }
        await flush_all(env)
        env.finish(expected_outstanding=0)

    ut_check(
        "M-OG0CANCEL-ALL-LANES",
        expected={
            label: {"cancel_beat_valid": 0, "issued": []}
            for label in observed
        },
        actual=observed,
    )
