"""Per-scenario real implementations and deferred/out-of-domain placeholders.

Every active scenario of ``docs/spec/verification/IssueQueueVialu.md`` is backed
by one collectable pytest entry with an independent legal stimulus, an expected
answer / oracle and a completion obligation.  Deferred and out-of-domain
scenarios stay explicit ``skip`` placeholders that carry the accepted reason and
carrier; they are never turned into a PASS.

Timing contract used by every real test: the environment's ``play`` helper
drives one input plan per consecutive sampled rising edge and returns the real
snapshot where each plan is visible.  All expectations are computed from the
accepted specification and the independent input history; nothing reads the DUT
output to build the expected value.
"""

import ast
import pathlib

import pytest


ACTIVE_SCENARIOS = (
    "S-ENQ-ACCEPT-SINGLE",
    "S-ENQ-ACCEPT-DUAL",
    "S-ENQ-TRANSFER",
    "S-ENQ-IMM-LOW5",
    "S-WAKEUP-SRCSTATE",
    "S-WAKEUP-BYPASS",
    "S-ISSUE-READY",
    "S-ISSUE-PRIORITY",
    "S-ISSUE-ONCE",
    "S-BUSY-BLOCK",
    "S-BUSY-WRITE",
    "S-RESP-SUCCESS",
    "S-RESP-FAIL",
    "S-FLUSH",
    "S-RESET",
    "S-STATUS-COUNT",
    "S-STATUS-CANACCEPT",
    "S-STATUS-BOUNDARY",
)

DEFERRED_SCENARIOS = (
    "S-ENQ-OVERFLOW-OR",
    "S-WAKEUP-MULTI-OR",
    "S-BUSY-EXTERNAL",
    "S-RESP-WINDOW-EXTERNAL",
    "S-BLOCKED-RESET",
)

OUT_OF_DOMAIN_SCENARIOS = (
    "S-ENQ-IMM-HIGH-BITS",
    "S-WAKEUP-ENCODING",
    "S-ISSUE-CONSUMER-CAPTURE",
    "S-FLUSH-GLOBAL-ORDER",
    "S-CANACCEPT-CONSUME",
)


# Issue payload fields the specification documents as passing through unchanged
# to the issue request.  ``imm`` is compared separately because only its low
# five bits are exported (R-ENQ-IMM-TRUNC).
_DEQ_FIELD_MAP = {
    "fuType": "deq_bits_fuType",
    "opcode": "deq_bits_opcode",
    "robIdx_flag": "deq_bits_robIdx_flag",
    "robIdx_value": "deq_bits_robIdx_value",
    "robIdx_isFormer": "deq_bits_robIdx_isFormer",
    "uopIdx": "deq_bits_uopIdx",
    "chanelIdx": "deq_bits_chanelIdx",
    "psrc_0": "deq_bits_psrc_0",
    "psrc_1": "deq_bits_psrc_1",
    "psrc_2": "deq_bits_psrc_2",
    "pdest": "deq_bits_pdest",
    "latency": "deq_bits_latency",
    "vm": "deq_bits_vm",
    "src12Rev": "deq_bits_src12Rev",
    "vpWen": "deq_bits_vpWen",
    "v0Wen": "deq_bits_v0Wen",
    "pdestV0": "deq_bits_pdestV0",
    "vxsatWen": "deq_bits_vxsatWen",
}


def _payload(robIdx_value, uopIdx=0, imm=None, ready=True, **overrides):
    """Build a legal enqueue payload.

    ``ready`` derives the source-ready flags from the specification: all scalar
    and vector sources ready lets an accepted entry participate immediately.  A
    not-ready entry keeps source 0 unready and enables its scalar wakeup match
    through ``srcType_0[0]`` (gpRen) so a later gp wakeup can make it ready.
    """
    payload = {
        "robIdx_flag": 0,
        "robIdx_value": robIdx_value,
        "robIdx_isFormer": 0,
        "uopIdx": uopIdx,
        "fuType": 0x1,
        "opcode": 0x2,
        "chanelIdx": 0,
        "pdest": 0x11,
        "pdestV0": 0,
        "psrc_0": 0x21,
        "psrc_1": 0x22,
        "psrc_2": 0x23,
        "latency": 0,
        "imm": robIdx_value if imm is None else imm,
        "vm": 0,
        "src12Rev": 0,
        "vpWen": 0,
        "v0Wen": 0,
        "vxsatWen": 0,
        "srcType_0": 0,
        "srcType_1": 0,
        "srcType_2": 0,
        "v0Ren": 0,
        "vlRen": 0,
        "srcState_0": 1 if ready else 0,
        "srcState_1": 1,
        "srcState_2": 1,
        "srcStateV0": 1,
        "srcStateVl": 1,
    }
    if not ready:
        payload["srcType_0"] = 0x1
    payload.update(overrides)
    return payload


def _identity(snapshot):
    return (
        snapshot.get("deq_bits_robIdx_flag"),
        snapshot.get("deq_bits_robIdx_value"),
        snapshot.get("deq_bits_robIdx_isFormer"),
        snapshot.get("deq_bits_uopIdx"),
    )


def _flush_plan(value=0, flag=0, is_former=0, level=0):
    return {
        "flush_valid": 1,
        "flush_level": level,
        "flush_robIdx_flag": flag,
        "flush_robIdx_value": value,
        "flush_robIdx_isFormer": is_former,
    }


def _wake_gp(slot, pdest):
    return {f"wakeup_gp_{slot}_wen": 1, f"wakeup_gp_{slot}_pdest": pdest}


def _wake_bypass(kind, slot, pdest, delay=None, busy_bit=1 << 5):
    plan = {
        f"wakeup_{kind}_{slot}_wen": 1,
        f"wakeup_{kind}_{slot}_pdest": pdest,
        "busy_read_vp": busy_bit,
    }
    if delay is not None:
        plan[f"wakeup_{kind}_{slot}_delay"] = delay
    return plan


def _issue_edges(snapshots):
    return [(index, _identity(snapshot)) for index, snapshot in enumerate(snapshots)
            if snapshot.deq_valid]


def _expect_payload(payload, snapshot):
    for name, field in _DEQ_FIELD_MAP.items():
        assert snapshot.get(field) == payload[name], (
            f"issue field {name}: expected {payload[name]!r} "
            f"observed {snapshot.get(field)!r} at tick {snapshot.tick}"
        )
    expected_imm = payload["imm"] & 0x1F
    assert snapshot.get("deq_bits_imm") == expected_imm, (
        f"issue field imm[4:0]: expected {expected_imm!r} "
        f"observed {snapshot.get('deq_bits_imm')!r} at tick {snapshot.tick}"
    )


async def _fill_stable(env, count, rob_base=0x40):
    """Enqueue ``count`` not-ready entries one per edge and settle each.

    Entries 1..14 transfer into distinct fast slots; entry 15 stays in staging 0
    because fast is full, and entry 16 uses staging 1.  Returns the stable
    ``(index, valid_num, can_accept)`` observations after every accept.
    """
    snapshot = env.last_snapshot
    observations = [(0, snapshot.valid_num, snapshot.can_accept)]
    for n in range(1, count + 1):
        port = 0 if n <= 15 else 1
        result = await env.submit(port, _payload(rob_base + n, ready=False))
        assert result.accepted is True, f"entry {n} was not accepted"
        # One edge accepts into staging, the next transfers it into a fast slot;
        # read the second stable edge so occupancy and canAccept are post-transfer.
        settled = (await env.idle(2))[-1]
        observations.append((n, settled.valid_num, settled.can_accept))
    return observations


# ---------------------------------------------------------------------------
# G-ENQ-ADMIT: acceptance and imm truncation (also implemented in basic API).
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-ACCEPT-SINGLE")
async def test_scenario_enq_accept_single(iq_vialu__env):
    """R-ENQ-ACCEPT / S-ENQ-ACCEPT-SINGLE: single-port acceptance and issue.

    Stimulus: one fully ready legal offer on port 0.  Expected: the offer is
    accepted, the next stable edge raises ``out_validNum`` to one and issues the
    same identity once with the input payload unchanged; a bounded flush settles
    the outstanding entry.
    """
    env = iq_vialu__env
    entry = _payload(0x2A, uopIdx=1, imm=0x00000E1)
    plans = [env.enq_plan(0, entry), {}, {}, _flush_plan(), {}]
    visible = await env.play(plans)

    assert visible[1].valid_num == 1
    assert visible[1].deq_valid == 1
    assert _identity(visible[1]) == (0, 0x2A, 0, 1)
    _expect_payload(entry, visible[1])
    assert visible[2].deq_valid == 0, "issued entry must not be re-selected"
    assert visible[4].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["accepted"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-ACCEPT-DUAL")
async def test_scenario_enq_accept_dual(iq_vialu__env):
    """R-ENQ-ACCEPT / S-ENQ-ACCEPT-DUAL: same-edge dual acceptance.

    Stimulus: two distinguishable legal offers on ports 0 and 1 on one edge.
    Expected: both are accepted, occupancy rises to two, and each identity is
    issued exactly once with its own payload; a bounded flush settles both.
    """
    env = iq_vialu__env
    payload_0 = _payload(0x31, uopIdx=1, pdest=0x41, imm=0x0000011)
    payload_1 = _payload(0x32, uopIdx=2, pdest=0x42, imm=0x0000022)
    pair = dict(env.enq_plan(0, payload_0))
    pair.update(env.enq_plan(1, payload_1))
    plans = [pair, {}, {}, {}, _flush_plan(), {}]
    visible = await env.play(plans)

    issues = _issue_edges(visible)
    assert len(issues) == 2
    identities = sorted(identity for _, identity in issues)
    assert identities == [(0, 0x31, 0, 1), (0, 0x32, 0, 2)]
    for index, identity in issues:
        payload = payload_0 if identity == (0, 0x31, 0, 1) else payload_1
        _expect_payload(payload, visible[index])
    assert visible[3].valid_num == 2
    assert visible[5].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["accepted"] == 2
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-IMM-LOW5")
async def test_scenario_enq_imm_low5(iq_vialu__env):
    """R-ENQ-IMM-TRUNC / S-ENQ-IMM-LOW5: low five imm bits are preserved.

    Stimulus: two uops whose ``imm[31:5]`` differs and whose ``imm[4:0]`` are
    distinct.  Expected: each issued ``out_deq_0_bits_imm[4:0]`` equals the input
    low five bits; the high 27 bits have no observation path and are not claimed.
    """
    env = iq_vialu__env
    first = _payload(0x35, imm=0xABCDE1F)  # low5 = 0x1F
    second = _payload(0x36, imm=0x123450A)  # low5 = 0x0A
    plans = [
        env.enq_plan(0, first),
        {},
        _flush_plan(),
        {},
        env.enq_plan(0, second),
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[1].deq_valid == 1
    assert visible[1].get("deq_bits_imm") == 0x1F
    assert visible[5].deq_valid == 1
    assert visible[5].get("deq_bits_imm") == 0x0A
    assert visible[7].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_scenario_reset(iq_vialu__env):
    """R-RESET / S-RESET: asynchronous reset fixed answer.

    Stimulus: the fixture asserts and releases reset before the test; the test
    then samples the empty state on further edges.
    Expected: ``out_validNum=0``, ``out_deq_0_valid=0`` and ``out_canAccept=1``
    during and after reset release, with no ghost issue.
    Completion: three idle edges stay in the fixed empty state and the ledger has
    no accepted obligation.
    """
    env = iq_vialu__env
    snapshot = env.last_snapshot
    assert snapshot is not None
    assert snapshot.valid_num == 0
    assert snapshot.can_accept == 1
    assert snapshot.deq_valid == 0
    for _ in range(3):
        idle = (await env.idle(1))[0]
        assert idle.valid_num == 0
        assert idle.can_accept == 1
        assert idle.deq_valid == 0
    summary = await env.finish(require_empty=True)
    assert summary["offered"] == 0
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# G-ENQ-ADMIT: transfer.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ENQ-TRANSFER")
async def test_scenario_enq_transfer(iq_vialu__env):
    """R-ENQ-TRANSFER / S-ENQ-TRANSFER: staging to fast transfer.

    Stimulus: accept two distinguishable ready uops on the same input port on
    consecutive offer edges, so each transfers from a staging slot into the fast
    array with free slots available.
    Expected: a transfer does not change ``out_validNum``; each uop is issued
    exactly once with its identity (robIdx/uopIdx) and payload unchanged.  The
    physical fast slot index is not exported, so the slot-select rule is checked
    only through identity preservation and the independent occupancy count.
    Completion: both staged uops transfer, each issues once, occupancy stays at
    two outstanding entries until a bounded flush settles both.
    """
    env = iq_vialu__env
    first = _payload(0x10, uopIdx=1, pdest=0x51, imm=0x00000A1)
    second = _payload(0x11, uopIdx=2, pdest=0x52, imm=0x00000B2)
    plans = [
        env.enq_plan(0, first),
        {},
        env.enq_plan(0, second),
        {},
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[0].valid_num == 0
    issues = _issue_edges(visible)
    issued_ids = [identity for _, identity in issues]
    assert issued_ids == [(0, 0x10, 0, 1), (0, 0x11, 0, 2)], issued_ids
    for index, identity in issues:
        payload = first if identity == (0, 0x10, 0, 1) else second
        _expect_payload(payload, visible[index])
    # Occupancy is unchanged by the transfer: two live entries until flush.
    for snapshot in visible[3:6]:
        assert snapshot.valid_num == 2, snapshot.tick
    assert visible[6].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["accepted"] == 2
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-ENQ-TRANSFER")
async def test_scenario_enq_transfer_staging1_single_free_slot(iq_vialu__env):
    """R-ENQ-TRANSFER: staging1 alone transfers into the one remaining fast slot.

    Independent oracle (``IssueQueueVialu.md#P-ENQ-ADMIT``: staging 1 selects the
    highest empty index and "only one item may transfer"): with staging 0 empty,
    staging 1 holding one live uop and exactly one fast slot free, that uop must
    transfer into the single free slot.  Reaching the state offers on port 1 while
    ``status.canAccept=0``; the accepted contract leaves ``canAccept`` consumption
    to dispatch and the R-ENQ-ACCEPT precondition is only that the target staging
    slot is free, so the offer itself is legal.

    Stimulus: fill 13 of 14 fast slots (one free), accept uop B on port 1 into
    staging 1, then accept uop C on port 0.  If B transferred, fast is full and C
    stays in staging 0; if B did not transfer, C moves into the free fast slot and
    B stays in staging 1.  Wake both on one edge.
    Expected: fast priority issues the transferred B before the staging-bound C.
    Completion: both issue once, then a bounded flush settles every entry.
    """
    env = iq_vialu__env
    filled = await _fill_stable(env, 13)
    assert filled[-1][1] == 13
    settled = env.last_snapshot
    assert settled.valid_num == 13
    assert settled.can_accept == 0

    uop_b = _payload(0xA1, uopIdx=1, psrc_0=0x30, ready=False)
    result_b = await env.submit(1, uop_b)
    assert result_b.accepted is True
    await env.idle(2)

    uop_c = _payload(0xA2, uopIdx=2, psrc_0=0x31, ready=False)
    result_c = await env.submit(0, uop_c)
    assert result_c.accepted is True
    await env.idle(2)

    wake = dict(_wake_gp(0, 0x30))
    wake.update(_wake_gp(1, 0x31))
    visible = await env.play([wake, {}, {}, {}, {}, {}, {}, {}])

    issues = [
        (index, _identity(snapshot))
        for index, snapshot in enumerate(visible)
        if snapshot.deq_valid
    ]
    expected = [(0, 0xA1, 0, 1), (0, 0xA2, 0, 2)]
    assert [identity for _, identity in issues] == expected, (
        "R-ENQ-TRANSFER: staging 0 empty and one fast slot free, so staging 1 "
        f"must transfer and issue before the late staging entry; observed {issues}"
    )

    finish = await env.play([_flush_plan(), {}, {}])
    assert finish[2].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# G-ISSUE: readiness, priority and issued-once ownership.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ISSUE-READY")
async def test_scenario_issue_ready(iq_vialu__env):
    """R-ISSUE-READY / S-ISSUE-READY: per-cycle issuable set.

    Stimulus: empty queue, a not-ready entry, a busy-blocked ready entry and an
    already-issued entry, each observed on distinct sampled edges.
    Expected: the empty queue issues nothing; a not-ready entry waits; a ready
    entry with the busy bit set at ``latency+4`` is blocked; the busy clear
    releases it; once issued the same entry is not re-selected.
    Completion: empty, unready, busy-blocked, ready and issued states are each
    observed at least once and match the independent expectation.
    """
    env = iq_vialu__env
    empty = env.last_snapshot
    assert empty.valid_num == 0 and empty.deq_valid == 0

    entry = _payload(0x21, uopIdx=1, psrc_0=0x31, latency=1, vpWen=1, ready=False)
    busy = dict(_wake_gp(0, 0x31))
    busy["busy_read_vp"] = 1 << (1 + 4)
    plans = [
        env.enq_plan(0, entry),
        {},
        {},
        busy,
        {},
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[0].valid_num == 0
    assert visible[1].deq_valid == 0, "unready entry must not issue"
    assert visible[2].deq_valid == 0, "unready entry must not issue"
    assert visible[3].deq_valid == 0, "busy-blocked entry must not issue"
    assert visible[4].deq_valid == 1, "released ready entry must issue"
    assert _identity(visible[4]) == (0, 0x21, 0, 1)
    assert visible[5].deq_valid == 0, "issued entry must not be re-selected"
    assert visible[7].valid_num == 0

    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-ISSUE-PRIORITY")
async def test_scenario_issue_priority(iq_vialu__env):
    """R-ISSUE-PRIORITY / S-ISSUE-PRIORITY: oldest fast selection.

    Stimulus: accept uop A then uop B into separate fast slots, both not-ready,
    then wake both at the same edge so both are simultaneously issuable.
    Expected: the oldest fast entry (A) is selected first, then B on the next
    edge; each identity appears exactly once.
    Completion: both fast entries issue once in age order and a bounded flush
    settles them.
    """
    env = iq_vialu__env
    older = _payload(0x01, uopIdx=1, psrc_0=0x11, ready=False)
    younger = _payload(0x02, uopIdx=2, psrc_0=0x21, ready=False)
    wake = dict(_wake_gp(0, 0x11))
    wake.update(_wake_gp(1, 0x21))
    plans = [
        env.enq_plan(0, older),
        {},
        env.enq_plan(0, younger),
        {},
        wake,
        {},
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[4].deq_valid == 1
    assert _identity(visible[4]) == (0, 0x01, 0, 1), "oldest fast entry must win"
    assert visible[5].deq_valid == 1
    assert _identity(visible[5]) == (0, 0x02, 0, 2)
    issues = _issue_edges(visible)
    assert len(issues) == 2
    assert sorted(identity for _, identity in issues) == [(0, 0x01, 0, 1), (0, 0x02, 0, 2)]
    assert visible[8].valid_num == 0

    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-ISSUE-ONCE")
async def test_scenario_issue_once(iq_vialu__env):
    """R-ISSUE-ONCE / S-ISSUE-ONCE: no duplicate selection without a clear.

    Stimulus: issue one ready entry, then observe at least three further rising
    edges with no fail response, no flush and no success release.
    Expected: the identity appears only on its first issue edge; the following
    three sampled edges carry no issue request for it.
    Completion: three post-issue edges show no duplicate selection; a bounded
    flush then settles the outstanding issued entry.
    """
    env = iq_vialu__env
    entry = _payload(0x31, uopIdx=3)
    plans = [
        env.enq_plan(0, entry),
        {},
        {},
        {},
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[1].deq_valid == 1
    assert _identity(visible[1]) == (0, 0x31, 0, 3)
    for snapshot in visible[2:5]:
        assert snapshot.deq_valid == 0, f"duplicate issue at tick {snapshot.tick}"
    assert visible[6].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["issued"] == 1
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# G-BUSY: interlock and write-occupancy output.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-BUSY-BLOCK")
async def test_scenario_busy_block(iq_vialu__env):
    """R-BUSY-BLOCK / S-BUSY-BLOCK: shifted busy bit blocks then releases.

    Stimulus: a not-ready vp entry with ``fuType[23]/[25]=0`` becomes ready while
    the vp busy read has bit ``latency+4`` set; the same entry then observes the
    busy bit clear.  A control entry sets ``fuType[23]`` so the interlock is
    disabled.
    Expected: the busy-set edge blocks the entry (no ``out_deq_0_valid``); the
    clear edge releases it.  The fuType control issues even while the busy bit
    is set, because the guard removes the interlock.
    Completion: block, release and the fuType control each observed once with
    the identity preserved.
    """
    env = iq_vialu__env
    blocked_entry = _payload(0x41, uopIdx=1, psrc_0=0x31, latency=1, vpWen=1,
                             ready=False)
    control_entry = _payload(0x42, uopIdx=2, psrc_0=0x32, latency=2, vpWen=1,
                             ready=False, fuType=(1 << 23))
    set_busy = dict(_wake_gp(0, 0x31))
    set_busy["busy_read_vp"] = 1 << (1 + 4)
    guard_busy = dict(_wake_gp(0, 0x32))
    guard_busy["busy_read_vp"] = 1 << (2 + 4)
    plans = [
        env.enq_plan(0, blocked_entry),
        {},
        set_busy,
        {},
        {},
        _flush_plan(),
        {},
        env.enq_plan(0, control_entry),
        {},
        guard_busy,
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[2].deq_valid == 0, "busy bit must block the entry"
    assert visible[3].deq_valid == 1, "busy clear must release the entry"
    assert _identity(visible[3]) == (0, 0x41, 0, 1)
    assert visible[9].deq_valid == 1, "fuType guard must disable the interlock"
    assert _identity(visible[9]) == (0, 0x42, 0, 2)
    assert visible[12].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-BUSY-WRITE")
async def test_scenario_busy_write(iq_vialu__env):
    """R-BUSY-WRITE / S-BUSY-WRITE: issue-edge busy write occupancy.

    Stimulus: ready entries with vpWen, v0Wen, neither, and a fuType-guarded vp
    entry, each issued on its own edge and settled by a flush.
    Expected: on the selected issue edge the matching vp/v0 write ``valid`` is
    one with ``bits = latency+3``; a non-enabled or fuType-guarded entry drives
    ``valid`` zero.  The other channel stays zero.
    Completion: vp, v0, the neither control and the fuType-guarded control are
    each compared once.
    """
    env = iq_vialu__env
    vp_entry = _payload(0x51, uopIdx=1, vpWen=1, latency=2)
    v0_entry = _payload(0x52, uopIdx=2, v0Wen=1, latency=1)
    none_entry = _payload(0x53, uopIdx=3)
    guarded_entry = _payload(0x54, uopIdx=4, vpWen=1, latency=1,
                             fuType=(1 << 25))
    plans = [
        env.enq_plan(0, vp_entry),
        {},
        _flush_plan(),
        {},
        env.enq_plan(0, v0_entry),
        {},
        _flush_plan(),
        {},
        env.enq_plan(0, none_entry),
        {},
        _flush_plan(),
        {},
        env.enq_plan(0, guarded_entry),
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    # vp issue edge.
    assert visible[1].deq_valid == 1
    assert visible[1].get("busy_write_vp_valid") == 1
    assert visible[1].get("busy_write_vp_bits") == (2 + 3)
    assert visible[1].get("busy_write_v0_valid") == 0

    # v0 issue edge.
    assert visible[5].deq_valid == 1
    assert visible[5].get("busy_write_v0_valid") == 1
    assert visible[5].get("busy_write_v0_bits") == (1 + 3)
    assert visible[5].get("busy_write_vp_valid") == 0

    # neither wEnable.
    assert visible[9].deq_valid == 1
    assert visible[9].get("busy_write_vp_valid") == 0
    assert visible[9].get("busy_write_v0_valid") == 0

    # fuType-guarded vp entry issues but drives no busy write.
    assert visible[13].deq_valid == 1
    assert visible[13].get("busy_write_vp_valid") == 0
    assert visible[13].get("busy_write_v0_valid") == 0

    assert visible[15].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# G-RESP: timer-value success release and failure replay.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_scenario_resp_success(iq_vialu__env):
    """R-RESP-SUCCESS / S-RESP-SUCCESS: is0/is1 success release.

    Stimulus: a ready entry is issued, then ``in_resps_is0_0_success`` is driven
    on the first post-issue edge and (for a second entry) ``is1`` on the second.
    Expected: the matching issued entry is released on the following edge,
    ``out_validNum`` drops from one to zero exactly once, and the identity never
    reappears.
    Completion: is0 and is1 each release correctly with no over-decrement.
    """
    env = iq_vialu__env
    is0_entry = _payload(0x61, uopIdx=1)
    is1_entry = _payload(0x62, uopIdx=2)
    plans = [
        env.enq_plan(0, is0_entry),
        {},
        {"resp_is0_success": 1},
        {},
        env.enq_plan(0, is1_entry),
        {},
        {},
        {"resp_is1_success": 1},
        {},
        {},
    ]
    visible = await env.play(plans)

    assert visible[1].deq_valid == 1
    assert _identity(visible[1]) == (0, 0x61, 0, 1)
    assert visible[2].valid_num == 1
    assert visible[3].valid_num == 0, "is0 success must release exactly once"
    assert visible[3].deq_valid == 0

    assert visible[5].deq_valid == 1
    assert _identity(visible[5]) == (0, 0x62, 0, 2)
    assert visible[7].valid_num == 1
    assert visible[8].valid_num == 0, "is1 success must release exactly once"
    assert visible[8].deq_valid == 0

    summary = await env.finish(require_empty=True)
    assert summary["completed"] == 2
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RESP-FAIL")
async def test_scenario_resp_fail(iq_vialu__env):
    """R-RESP-FAIL / S-RESP-FAIL: failure clears issued state for replay.

    Stimulus: a ready entry is issued, then ``is0`` fail is driven at timer 0;
    the same entry arbitrates again.  A second entry repeats the experiment with
    an ``is1`` fail.
    Expected: the entry is retained (``out_validNum`` unchanged), its issued
    state is cleared and the same identity is re-selected; a later matching
    success (or flush) settles it without a premature release.
    Completion: is0 and is1 fail each retain the entry, the same identity
    re-issues once, and validNum never decreases before the final settle.
    """
    env = iq_vialu__env
    is0_entry = _payload(0x71, uopIdx=1)
    is1_entry = _payload(0x72, uopIdx=2)
    plans = [
        env.enq_plan(0, is0_entry),
        {},
        {"resp_is0_fail": 1},
        {},
        {"resp_is0_success": 1},
        {},
        env.enq_plan(0, is1_entry),
        {},
        {},
        {"resp_is1_fail": 1},
        {},
        _flush_plan(),
        {},
    ]
    visible = await env.play(plans)

    assert visible[1].deq_valid == 1
    assert _identity(visible[1]) == (0, 0x71, 0, 1)
    assert visible[2].valid_num == 1, "fail must not release the entry"
    assert visible[2].deq_valid == 0
    assert visible[3].deq_valid == 1, "same identity must re-issue after is0 fail"
    assert _identity(visible[3]) == (0, 0x71, 0, 1)
    assert visible[5].valid_num == 0, "matching success must release the re-issue"

    assert visible[7].deq_valid == 1
    assert _identity(visible[7]) == (0, 0x72, 0, 2)
    assert visible[9].valid_num == 1, "is1 fail must not release the entry"
    assert visible[9].deq_valid == 0
    assert visible[10].deq_valid == 1, "same identity must re-issue after is1 fail"
    assert _identity(visible[10]) == (0, 0x72, 0, 2)
    assert visible[12].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# G-FLUSH-RESET: flush hit/miss and same-edge enqueue suppression.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH")
async def test_scenario_flush(iq_vialu__env):
    """R-FLUSH / S-FLUSH: hit clearing, miss survival, same-edge enq suppress.

    Stimulus: accept alive uops A (robIdx 2) and B (robIdx 7); flush at point
    robIdx_value=5 removes B (after the point) and keeps A; then flush while a
    new offer is presented on the same edge.
    Expected: B disappears and A survives; the same-edge offer is not accepted;
    a later bounded flush clears the survivor.
    Completion: hit disappearance, miss survival and same-edge enqueue
    suppression each observed once.
    """
    env = iq_vialu__env
    survivor = _payload(0x02, uopIdx=1, psrc_0=0x12, ready=False)
    victim = _payload(0x07, uopIdx=2, ready=False)
    suppressed = _payload(0x30, uopIdx=3)
    plans = [
        env.enq_plan(0, survivor),
        {},
        env.enq_plan(0, victim),
        {},
        _flush_plan(value=5),
        {},
        None,  # placeholder replaced below with flush+enqueue on one edge
        {},
        _wake_gp(0, 0x12),
        {},
        _flush_plan(value=0),
        {},
    ]
    same_edge = dict(_flush_plan(value=5))
    same_edge.update(env.enq_plan(0, suppressed))
    plans[6] = same_edge
    visible = await env.play(plans)

    assert visible[3].valid_num == 2
    # B (robIdx 7) is after the flush point, A (robIdx 2) is not.
    assert visible[5].valid_num == 1, "hit flush must remove the after-point entry"
    # Same-edge enqueue is rejected but the survivor keeps the count at one.
    assert env.model.ledger.rejected >= 1
    assert visible[7].valid_num == 1
    # The survivor A is still live and issues once woken.
    assert visible[8].deq_valid == 1
    assert _identity(visible[8]) == (0, 0x02, 0, 1)
    assert visible[11].valid_num == 0

    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# G-STATUS: occupancy count, canAccept threshold and boundaries.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-STATUS-COUNT")
async def test_scenario_status_count(iq_vialu__env):
    """R-VALIDNUM / S-STATUS-COUNT: independent occupancy count.

    Stimulus: reach every occupancy 0..16 with legal not-ready enqueues, so the
    issue request never removes an entry and the count only grows by accept.
    Expected: every stable edge ``out_validNum`` equals the independent accepted
    count; the 0, 1, 2, 15 and 16 points are explicit and never overflow 5 bits.
    Completion: all five named occupancy points compared and the queue returns
    to zero after a bounded flush.
    """
    env = iq_vialu__env
    observations = await _fill_stable(env, 16)
    for n, valid_num, _ in observations:
        assert valid_num == n, f"occupancy at accept {n} was {valid_num}"
    for point in (0, 1, 2, 15, 16):
        assert observations[point][1] == point
        assert observations[point][1] <= 0x1F
    plans = [_flush_plan(value=0), {}, {}]
    visible = await env.play(plans)
    assert visible[2].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-STATUS-CANACCEPT")
async def test_scenario_status_canaccept(iq_vialu__env):
    """R-CANACCEPT / S-STATUS-CANACCEPT: fast empty-slot threshold.

    Stimulus: fill the 14 fast slots one at a time through legal transfers,
    covering fast free slots greater than 2, exactly 2, exactly 1 and 0.
    Expected: ``out_canAccept`` is one exactly when the independent fast
    free-slot count is at least two: free 12 (>2) -> 1, free 2 -> 1, free 1 -> 0,
    free 0 -> 0.
    Completion: the 2/1/0 free-slot boundaries plus a greater-than-2 control are
    each observed, then a bounded flush returns to the empty state.
    """
    env = iq_vialu__env
    observations = await _fill_stable(env, 14)
    occupancy = {n: valid for n, valid, _ in observations}
    can_accept = {n: can for n, _, can in observations}

    def fast_free(n):
        return 14 - n

    assert fast_free(occupancy[12]) == 2 and can_accept[12] == 1
    assert fast_free(occupancy[13]) == 1 and can_accept[13] == 0
    assert fast_free(occupancy[14]) == 0 and can_accept[14] == 0
    assert fast_free(occupancy[1]) > 2 and can_accept[1] == 1

    plans = [_flush_plan(value=0), {}, {}]
    visible = await env.play(plans)
    assert visible[2].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-STATUS-BOUNDARY")
async def test_scenario_status_boundary(iq_vialu__env):
    """R-COUNT-BOUNDARY / S-STATUS-BOUNDARY: count and free-slot boundaries.

    Stimulus: reach occupancy 0, 1, 2, 15 and 16, and fast free slots 2, 1 and 0,
    by legal transfer and staging occupancy (fast full leaves the last two uops
    in staging).
    Expected: each occupancy point matches the independent count with no 5-bit
    overflow; fast free 1/2 map to ``out_canAccept`` 0/1 and both outputs agree in
    the same stable state edge.
    Completion: the five occupancy points and the free-slot 2/1/0 boundaries are
    all compared, then a bounded flush returns to empty.
    """
    env = iq_vialu__env
    observations = await _fill_stable(env, 16)
    values = {n: valid for n, valid, _ in observations}
    can = {n: accept for n, _, accept in observations}

    assert values[0] == 0
    for point in (1, 2, 15, 16):
        assert values[point] == point, f"occupancy {point} mismatch"
    # 15 = 14 fast + 1 staging, 16 = 14 fast + 2 staging.
    assert values[15] == 15 and can[15] == 0
    assert values[16] == 16 and can[16] == 0
    # Fast free slots: 14-occupancy while staging is empty (n<=14).
    assert 14 - values[12] == 2 and can[12] == 1
    assert 14 - values[13] == 1 and can[13] == 0
    assert 14 - values[14] == 0 and can[14] == 0
    assert all(0 <= valid <= 16 for _, valid, _ in observations)

    plans = [_flush_plan(value=0), {}, {}]
    visible = await env.play(plans)
    assert visible[2].valid_num == 0 and visible[2].can_accept == 1
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# Wakeup scenarios: still templates, implemented in a following batch.
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-SRCSTATE")
async def test_scenario_wakeup_srcstate(iq_vialu__env):
    """R-WAKEUP-SRCSTATE / S-WAKEUP-SRCSTATE: wakeup merge into readiness.

    Stimulus: enqueue entries whose sources start not-ready, then drive one
    matching wakeup per class (gp/fp/v0/vl/vp) with ``wen=1`` and
    ``pdest=psrc``; also build an unmatched ``pdest`` control and an entry that
    is already ``srcState_*=1`` at acceptance.
    Expected: a matched wakeup makes the source ready on the next cycle and the
    entry can issue once the other conditions hold; the unmatched control must
    not become ready and must not issue; an enqueue-ready entry participates in
    arbitration immediately.
    Completion: all five classes, the unmatched control and the enqueue-ready
    case are each observed at least once, and no unready entry is issued early.
    """
    env = iq_vialu__env
    cases = [
        (_payload(0x81, psrc_0=0x31, ready=False, srcType_0=0x1),
         _wake_gp(0, 0x31), (0, 0x81, 0, 0)),
        (_payload(0x82, psrc_0=0x32, ready=False, srcType_0=0x2),
         {"wakeup_fp_0_wen": 1, "wakeup_fp_0_pdest": 0x32}, (0, 0x82, 0, 0)),
        (_payload(0x83, psrc_0=0x33, ready=False, srcType_0=0x4),
         {"wakeup_vp_0_wen": 1, "wakeup_vp_0_pdest": 0x33}, (0, 0x83, 0, 0)),
        (_payload(0x84, psrcV0=0x0B, ready=True, srcStateV0=0, v0Ren=1),
         {"wakeup_v0_0_wen": 1, "wakeup_v0_0_pdest": 0x0B}, (0, 0x84, 0, 0)),
        (_payload(0x85, psrcVl=0x09, ready=True, srcStateVl=0, vlRen=1),
         {"wakeup_vl_wen": 1, "wakeup_vl_pdest": 0x09}, (0, 0x85, 0, 0)),
    ]
    plans = []
    for payload, wake, _ in cases:
        plans += [env.enq_plan(0, payload), {}, wake, {}, _flush_plan(), {}]
    unmatched = _payload(0x86, psrc_0=0x36, ready=False, srcType_0=0x2)
    plans += [
        env.enq_plan(0, unmatched),
        {},
        {"wakeup_fp_0_wen": 1, "wakeup_fp_0_pdest": 0x7E},
        {},
        _flush_plan(),
        {},
    ]
    ready = _payload(0x87)
    plans += [env.enq_plan(0, ready), {}, _flush_plan(), {}]
    visible = await env.play(plans)

    for k, (_, _, identity) in enumerate(cases):
        base = 6 * k
        assert visible[base + 1].deq_valid == 0, "unready entry must wait"
        assert visible[base + 2].deq_valid == 1, "matched wakeup must enable issue"
        assert _identity(visible[base + 2]) == identity
        assert visible[base + 5].valid_num == 0

    unmatched_base = 6 * len(cases)
    assert visible[unmatched_base + 1].deq_valid == 0
    assert visible[unmatched_base + 2].deq_valid == 0, (
        "an unmatched wakeup must not make the entry ready"
    )
    assert visible[unmatched_base + 5].valid_num == 0

    ready_base = unmatched_base + 6
    assert visible[ready_base + 1].deq_valid == 1, (
        "an enqueue-ready entry must issue immediately"
    )
    assert _identity(visible[ready_base + 1]) == (0, 0x87, 0, 0)
    assert visible[ready_base + 3].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-BYPASS")
async def test_scenario_wakeup_bypass(iq_vialu__env):
    """R-WAKEUP-BYPASS / S-WAKEUP-BYPASS: bypass delay/source metadata.

    Stimulus: retain matched-wakeup entries until they issue, covering gp, fp,
    v0, vl and vp; for fp/vp use input ``delay`` in 0..3 and exercise the
    internal one-cycle copy (``delay+1`` saturated at 3).
    Expected: ``out_deq_0_bits_bypassDelay_0..2`` and
    ``out_deq_0_bits_bypassSource_0..2_idx`` equal an independent metadata model:
    gp is fixed at 3, fp/vp use the input delay, the copy is ``delay+1``
    saturated at 3, and the source names the actual physical wakeup index;
    unmatched sources keep their baseline metadata.
    Completion: each class compared field-by-field at least once, fp/vp delay
    0..3 plus the saturation boundary covered, and unmatched baseline preserved.

    Observable model: the issue-edge bypass read returns the next-state copy, so
    an entry woken at ``W`` and issued at ``W+1`` with no simultaneous wakeup
    reports ``min(delay+1, 3)`` for fp/vp and the fixed 3 for gp; the source index
    is the physical wakeup slot.  ``S-WAKEUP-SRCSTATE`` already proves the
    ``v0``/``vl`` readiness classes, which have no separate bypass-delay lane.
    """
    env = iq_vialu__env
    cases = [
        # (payload, wake plan, extra blocked cycles, expected delay, source slot)
        (_payload(0x91, psrc_0=0x41, ready=False, vpWen=1, latency=1,
                  srcType_0=0x1),
         _wake_bypass("gp", 2, 0x41), 0, 3, 2),
        (_payload(0x92, psrc_0=0x42, ready=False, vpWen=1, latency=1,
                  srcType_0=0x2),
         _wake_bypass("fp", 2, 0x42, 1), 0, 2, 2),
        (_payload(0x93, psrc_0=0x43, ready=False, vpWen=1, latency=1,
                  srcType_0=0x2),
         _wake_bypass("fp", 3, 0x43, 0), 3, 3, 3),
        (_payload(0x94, psrc_0=0x44, ready=False, vpWen=1, latency=1,
                  srcType_0=0x4),
         _wake_bypass("vp", 1, 0x44, 1), 0, 2, 1),
        (_payload(0x95, psrc_0=0x45, ready=False, vpWen=1, latency=1,
                  srcType_0=0x4),
         _wake_bypass("vp", 2, 0x45, 2), 0, 3, 2),
    ]
    plans = []
    bases = []
    for payload, wake, extra_blocked, _, _ in cases:
        bases.append(len(plans))
        plans += [env.enq_plan(0, payload), {}, wake]
        plans += [{"busy_read_vp": 1 << 5}] * extra_blocked
        plans += [{}, _flush_plan(), {}]
    visible = await env.play(plans)

    for (_, _, extra_blocked, expected_delay, source), base in zip(cases, bases):
        blocked = visible[base + 2]
        assert blocked.deq_valid == 0, "busy bit must block the woken entry"
        issue_index = base + 3 + extra_blocked
        snapshot = visible[issue_index]
        assert snapshot.deq_valid == 1
        assert snapshot.get("deq_bits_bypassDelay_0") == expected_delay, (
            f"bypassDelay_0 expected {expected_delay} at tick {snapshot.tick}"
        )
        assert snapshot.get("deq_bits_bypassSource_0_idx") == source
        # Sources 1 and 2 were never woken: their source index stays baseline.
        assert snapshot.get("deq_bits_bypassSource_1_idx") == 0
        assert snapshot.get("deq_bits_bypassSource_2_idx") == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# Additional functional-point coverage: reachable boundaries that the
# per-scenario tests above do not exercise.  Each test keeps an independent
# expectation from the driven stimulus and settles obligations with a flush.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ENQ-IMM-LOW5")
async def test_scenario_enq_imm_low5_bins(iq_vialu__env):
    """R-ENQ-IMM-TRUNC: low-five imm boundary values 0/1/15/31.

    Stimulus: four legal ready offers with ``imm[4:0]`` values 0, 1, 15 and 31
    and robIdx 3/0x12/0x13/0x14.  Expected: each issued ``out_deq_0_bits_imm``
    equals the offered low five bits and the issued identity keeps the offered
    robIdx (also reaching robIdx_value=3).  Completion: each entry issues once
    and a flush settles the outstanding entry.
    """
    env = iq_vialu__env
    cases = [
        (0x03, 0, 0xABCDE00),
        (0x12, 1, 0x1234001),
        (0x13, 2, 0x555500F),
        (0x14, 3, 0x2AAA01F),
    ]
    plans = []
    for rob, uop, imm in cases:
        plans += [env.enq_plan(0, _payload(rob, uopIdx=uop, imm=imm)), {},
                  _flush_plan(), {}]
    visible = await env.play(plans)

    for index, (rob, uop, imm) in enumerate(cases):
        base = 4 * index
        snapshot = visible[base + 1]
        assert snapshot.deq_valid == 1
        assert _identity(snapshot) == (0, rob, 0, uop)
        assert snapshot.get("deq_bits_imm") == (imm & 0x1F)
        assert visible[base + 3].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-BYPASS")
async def test_scenario_wakeup_bypass_source_index(iq_vialu__env):
    """R-WAKEUP-BYPASS: single-source bypassSource idx over gp slots 0..8.

    Stimulus: each gp wakeup slot 0..8 matches a distinct not-ready source; the
    entry is held one edge by the matching vp busy bit and then issues.
    Expected: bypassDelay_0 is the fixed gp value 3 and bypassSource_0_idx equals
    the driven gp slot.  Completion: every slot observed once and flushed.
    """
    env = iq_vialu__env
    plans = []
    bases = []
    for slot in range(9):
        pdest = 0x60 + slot
        payload = _payload(0x20 + slot, uopIdx=0, psrc_0=pdest, latency=1,
                           vpWen=1, ready=False, srcType_0=0x1)
        bases.append(len(plans))
        plans += [env.enq_plan(0, payload), {},
                  _wake_bypass("gp", slot, pdest), {}, _flush_plan(), {}]
    visible = await env.play(plans)

    for slot, base in enumerate(bases):
        assert visible[base + 2].deq_valid == 0
        snapshot = visible[base + 3]
        assert snapshot.deq_valid == 1
        assert snapshot.get("deq_bits_bypassDelay_0") == 3
        assert snapshot.get("deq_bits_bypassSource_0_idx") == slot
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-BYPASS")
async def test_scenario_wakeup_bypass_zero_input_delay(iq_vialu__env):
    """R-WAKEUP-BYPASS: fp input delay 0 issues with next-cycle delay 1.

    Stimulus: a not-ready fp source woken with delay=0 and held one edge by the
    vp busy bit.  Expected: issue-edge bypassDelay_0 is ``delay+1`` (1) and
    bypassSource_0_idx is the driven fp slot.  Completion: one issue and flush.
    """
    env = iq_vialu__env
    payload = _payload(0x30, uopIdx=0, psrc_0=0x70, latency=1, vpWen=1,
                       ready=False, srcType_0=0x2)
    plans = [env.enq_plan(0, payload), {},
             _wake_bypass("fp", 0, 0x70, 0), {}, _flush_plan(), {}]
    visible = await env.play(plans)
    assert visible[2].deq_valid == 0
    snapshot = visible[3]
    assert snapshot.deq_valid == 1
    assert snapshot.get("deq_bits_bypassDelay_0") == 1
    assert snapshot.get("deq_bits_bypassSource_0_idx") == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-BYPASS")
async def test_scenario_wakeup_bypass_second_source_delay(iq_vialu__env):
    """R-WAKEUP-BYPASS: second-source fp bypass delay 1 and 2.

    Stimulus: entries whose psrc_1 (fp) is not ready are woken with input delay 0
    and 1 and held one edge by the vp busy bit.  Expected: issue-edge
    bypassDelay_1 is ``delay+1`` (1 and 2) and bypassSource_1_idx names the
    driven fp slot.  Completion: both delays observed and each entry flushed.
    """
    env = iq_vialu__env
    cases = [(0x31, 0x78, 0, 1), (0x32, 0x79, 1, 2)]
    plans = []
    bases = []
    for rob, psrc1, delay, _expected in cases:
        payload = _payload(rob, uopIdx=0, psrc_1=psrc1, latency=1, vpWen=1,
                           srcState_1=0, srcType_1=0x2)
        bases.append(len(plans))
        plans += [env.enq_plan(0, payload), {},
                  _wake_bypass("fp", 0, psrc1, delay), {}, _flush_plan(), {}]
    visible = await env.play(plans)
    for (_rob, _psrc1, _delay, expected), base in zip(cases, bases):
        assert visible[base + 2].deq_valid == 0
        snapshot = visible[base + 3]
        assert snapshot.deq_valid == 1
        assert snapshot.get("deq_bits_bypassDelay_1") == expected
        assert snapshot.get("deq_bits_bypassSource_1_idx") == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-BUSY-WRITE")
async def test_scenario_busy_write_latency_points(iq_vialu__env):
    """R-BUSY-WRITE/R-BUSY-BLOCK: latency 0/1/2/3/7 and write-bit boundaries.

    Stimulus: ready vp entries with latency 0,1,2,3,7 and ready v0 entries with
    latency 0,2,7.  Expected: on each selected issue edge the enabled channel
    drives valid=1 with bits=latency+3, the other channel stays 0, and the issue
    latency equals the input.  Completion: every vp/v0 write cell and the
    latency 3/7 read boundaries are compared, then flushed.
    """
    env = iq_vialu__env
    cases = [("vp", lat) for lat in (0, 1, 2, 3, 7)] + \
            [("v0", lat) for lat in (0, 2, 7)]
    plans = []
    bases = []
    rob = 0x80
    for kind, latency in cases:
        overrides = {"latency": latency}
        overrides["vpWen" if kind == "vp" else "v0Wen"] = 1
        bases.append(len(plans))
        plans += [env.enq_plan(0, _payload(rob, uopIdx=0, **overrides)), {},
                  _flush_plan(), {}]
        rob += 1
    visible = await env.play(plans)
    for (kind, latency), base in zip(cases, bases):
        snapshot = visible[base + 1]
        assert snapshot.deq_valid == 1
        assert snapshot.get("deq_bits_latency") == latency
        if kind == "vp":
            assert snapshot.get("busy_write_vp_valid") == 1
            assert snapshot.get("busy_write_vp_bits") == latency + 3
            assert snapshot.get("busy_write_v0_valid") == 0
        else:
            assert snapshot.get("busy_write_v0_valid") == 1
            assert snapshot.get("busy_write_v0_bits") == latency + 3
            assert snapshot.get("busy_write_vp_valid") == 0
        assert visible[base + 3].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-BUSY-BLOCK")
async def test_scenario_busy_v0_block_and_futype_both(iq_vialu__env):
    """R-BUSY-BLOCK: v0 read nonzero blocks/releases; fuType both bits bypass.

    Stimulus: a ready v0Wen entry whose v0 busy read bit at latency+4 is set then
    cleared; a ready vpWen entry with fuType[23] and fuType[25] both set and the
    vp busy bit at latency+4 set.  Expected: the v0 entry is blocked while the
    read bit is set and issues after it clears; the fuType-both entry issues
    despite the busy bit and drives no busy write.  Completion: block, release
    and guarded issue each observed once, then flushed.
    """
    env = iq_vialu__env
    v0_entry = _payload(0x90, uopIdx=0, psrc_0=0x92, latency=1, v0Wen=1,
                        ready=False, srcType_0=0x1)
    v0_busy = dict(_wake_gp(0, 0x92))
    v0_busy["busy_read_v0"] = 1 << (1 + 4)
    guard_entry = _payload(0x91, uopIdx=1, psrc_0=0x93, vpWen=1, latency=2,
                           fuType=(1 << 23) | (1 << 25), ready=False,
                           srcType_0=0x1)
    vp_busy = dict(_wake_gp(0, 0x93))
    vp_busy["busy_read_vp"] = 1 << (2 + 4)
    plans = [
        env.enq_plan(0, v0_entry), {},
        v0_busy, {},
        {}, _flush_plan(), {},
        env.enq_plan(0, guard_entry), {},
        vp_busy, {},
        _flush_plan(), {},
    ]
    visible = await env.play(plans)
    assert visible[2].deq_valid == 0, "v0 busy bit must block the entry"
    assert visible[3].deq_valid == 1, "v0 busy clear must release the entry"
    assert _identity(visible[3]) == (0, 0x90, 0, 0)
    assert visible[3].get("busy_write_v0_valid") == 1
    assert visible[3].get("busy_write_v0_bits") == (1 + 3)
    assert visible[9].deq_valid == 1, "fuType[23]/[25] guard must bypass busy"
    assert _identity(visible[9]) == (0, 0x91, 0, 1)
    assert visible[9].get("busy_write_vp_valid") == 0
    assert visible[12].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-FLUSH")
async def test_scenario_flush_level_and_isformer(iq_vialu__env):
    """R-FLUSH: level=1/isFormer=1 flush removes after-point, keeps before-point.

    Stimulus: entries at robIdx 7 (after the point) and robIdx 4 (before), both
    not-ready; flush at robIdx_value=5 with level=1 and isFormer=1.  Expected:
    the robIdx 7 entry is not retained and the robIdx 4 entry survives, then
    issues once after a gp wakeup.  Completion: hit removal, miss survival, one
    survivor issue and a bounded final flush.
    """
    env = iq_vialu__env
    victim = _payload(0x07, uopIdx=0, psrc_0=0x82, ready=False, srcType_0=0x1)
    survivor = _payload(0x04, uopIdx=1, psrc_0=0x83, ready=False, srcType_0=0x1)
    flush_point = {
        "flush_valid": 1,
        "flush_level": 1,
        "flush_robIdx_flag": 0,
        "flush_robIdx_value": 5,
        "flush_robIdx_isFormer": 1,
    }
    plans = [
        env.enq_plan(0, victim), {},
        env.enq_plan(0, survivor), {},
        flush_point, {},
        _wake_gp(0, 0x83), {},
        _flush_plan(value=0), {},
    ]
    visible = await env.play(plans)
    assert visible[3].valid_num == 2
    assert visible[5].valid_num == 1, "after-point entry must be removed"
    assert visible[6].deq_valid == 1
    assert _identity(visible[6]) == (0, 0x04, 0, 1)
    assert visible[9].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# Deferred scenarios: legal domain / independent oracle still open.
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "deferred S-ENQ-OVERFLOW-OR: R-ENQ-OVERFLOW-OR is inferred; the legal "
        "producer domain for re-asserting an occupied, non-transferring staging "
        "slot and its expected value are not confirmed (carrier: dispatch/rename)."
    )
)
@pytest.mark.scenario("S-ENQ-OVERFLOW-OR")
def test_scenario_enq_overflow_or_deferred():
    """Closing condition: producer confirms slot-reuse / re-assert domain and expected."""
    pytest.skip("deferred: legal domain for occupied staging re-assert is unconfirmed")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "deferred S-WAKEUP-MULTI-OR: R-WAKEUP-MULTI-OR is inferred; the writeback "
        "level has not confirmed the legal same-edge multi-match domain, so the "
        "bitwise-or observation is not an independent oracle (carrier: writeback)."
    )
)
@pytest.mark.scenario("S-WAKEUP-MULTI-OR")
def test_scenario_wakeup_multi_or_deferred():
    """Closing condition: writeback provides same-edge multi-wakeup legality/priority."""
    pytest.skip("deferred: same-edge multi-match legality is unconfirmed")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "deferred S-BUSY-EXTERNAL: OPEN-BUSYTABLE-01; busy-table bit order, external "
        "write semantics and the release protocol are not provided (carrier: "
        "writeback busy table)."
    )
)
@pytest.mark.scenario("S-BUSY-EXTERNAL")
def test_scenario_busy_external_deferred():
    """Closing condition: busy-table owner provides bit order, write index, release."""
    pytest.skip("deferred: external busy-table protocol is open")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "deferred S-RESP-WINDOW-EXTERNAL: OPEN-ENV-RESP-01; the is0/is1 on-time "
        "window obligation and out-of-window response semantics are not provided "
        "(carrier: writeback)."
    )
)
@pytest.mark.scenario("S-RESP-WINDOW-EXTERNAL")
def test_scenario_resp_window_external_deferred():
    """Closing condition: writeback provides on-time window and out-of-window semantics."""
    pytest.skip("deferred: response timing-window contract is open")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "deferred S-BLOCKED-RESET: OPEN-RESET-BLOCKED-01; fast status_blocked has no "
        "functional reset value or set path, so its value after reset is unknown "
        "(carrier: RTL owner)."
    )
)
@pytest.mark.scenario("S-BLOCKED-RESET")
def test_scenario_blocked_reset_deferred():
    """Closing condition: RTL owner provides status_blocked initialization/reset contract."""
    pytest.skip("deferred: status_blocked reset contract is open")


# ---------------------------------------------------------------------------
# Out-of-domain scenarios: responsibility handed to another level.
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "out-of-domain S-ENQ-IMM-HIGH-BITS: out_deq_0_bits_imm exports only 5 bits, "
        "so imm[31:5] has no observation path (carrier: issue consumer/dispatch)."
    )
)
@pytest.mark.scenario("S-ENQ-IMM-HIGH-BITS")
def test_scenario_enq_imm_high_bits_out_of_domain():
    """No local check; full imm width is verified by the issue consumer/dispatch."""
    pytest.skip("out-of-domain: imm[31:5] is not observable at this layer")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "out-of-domain S-WAKEUP-ENCODING: writeback wen/pdest encoding and timing are "
        "owned by the writeback level; this layer matches raw bits only."
    )
)
@pytest.mark.scenario("S-WAKEUP-ENCODING")
def test_scenario_wakeup_encoding_out_of_domain():
    """No local check; writeback verifies its own wen/pdest encoding."""
    pytest.skip("out-of-domain: wakeup encoding is owned by the writeback level")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "out-of-domain S-ISSUE-CONSUMER-CAPTURE: issue has no ready/hold, so same-edge "
        "capture is an obligation of the issue-select level."
    )
)
@pytest.mark.scenario("S-ISSUE-CONSUMER-CAPTURE")
def test_scenario_issue_consumer_capture_out_of_domain():
    """No local check; the issue-select consumer verifies same-edge capture."""
    pytest.skip("out-of-domain: same-edge capture is owned by the issue-select level")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "out-of-domain S-FLUSH-GLOBAL-ORDER: flush generation timing and global "
        "ordering are owned by ROB/rename; this layer clears only by the given fields."
    )
)
@pytest.mark.scenario("S-FLUSH-GLOBAL-ORDER")
def test_scenario_flush_global_order_out_of_domain():
    """No local check; ROB/rename verifies flush global ordering."""
    pytest.skip("out-of-domain: flush global ordering is owned by ROB/rename")


@pytest.mark.selftest
@pytest.mark.skip(
    reason=(
        "out-of-domain S-CANACCEPT-CONSUME: when dispatch samples status.canAccept and "
        "decides to enqueue is owned by the dispatch scheduling contract."
    )
)
@pytest.mark.scenario("S-CANACCEPT-CONSUME")
def test_scenario_canaccept_consume_out_of_domain():
    """No local check; dispatch verifies the canAccept consumption timing."""
    pytest.skip("out-of-domain: canAccept consumption is owned by dispatch")


# ---------------------------------------------------------------------------
# Traceability self-check (not DUT functional credit).
# ---------------------------------------------------------------------------


IMPLEMENTED_IN_THIS_FILE = {
    "S-ENQ-TRANSFER",
    "S-WAKEUP-SRCSTATE",
    "S-WAKEUP-BYPASS",
    "S-ISSUE-READY",
    "S-ISSUE-PRIORITY",
    "S-ISSUE-ONCE",
    "S-BUSY-BLOCK",
    "S-BUSY-WRITE",
    "S-RESP-SUCCESS",
    "S-RESP-FAIL",
    "S-FLUSH",
    "S-STATUS-COUNT",
    "S-STATUS-CANACCEPT",
    "S-STATUS-BOUNDARY",
}

IMPLEMENTED_IN_BASIC_API = {
    "S-RESET",
    "S-ENQ-ACCEPT-SINGLE",
    "S-ENQ-ACCEPT-DUAL",
    "S-ENQ-IMM-LOW5",
}


def _collect_scenario_markers():
    """Return every scenario id used by a ``@pytest.mark.scenario(...)`` marker."""
    found = set()
    root = pathlib.Path(__file__).resolve().parent
    for path in sorted(root.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                call = decorator
                if not isinstance(call, ast.Call):
                    continue
                func = call.func
                if not isinstance(func, ast.Attribute) or func.attr != "scenario":
                    continue
                if call.args and isinstance(call.args[0], ast.Constant):
                    found.add(call.args[0].value)
    return found


@pytest.mark.selftest
def test_every_spec_scenario_has_a_collectable_entry_point():
    """Each spec scenario must be linked to a real test node, active or skip."""
    found = _collect_scenario_markers()
    expected = set(ACTIVE_SCENARIOS) | set(DEFERRED_SCENARIOS) | set(
        OUT_OF_DOMAIN_SCENARIOS
    )
    missing = sorted(expected - found)
    assert not missing, f"spec scenarios without a scenario-marked test entry: {missing}"


@pytest.mark.selftest
def test_active_scenario_templates_do_not_claim_a_pass():
    """Every not-yet-implemented active template keeps an explicit guard."""
    root = pathlib.Path(__file__).resolve().parent
    tree = ast.parse(
        (root / "test_scenario_templates.py").read_text(encoding="utf-8"),
        filename=str(root / "test_scenario_templates.py"),
    )
    implemented = IMPLEMENTED_IN_BASIC_API | IMPLEMENTED_IN_THIS_FILE
    guarded = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        scenarios = set()
        for decorator in node.decorator_list:
            if (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.func.attr == "scenario"
                and decorator.args
                and isinstance(decorator.args[0], ast.Constant)
            ):
                scenarios.add(decorator.args[0].value)
        if not scenarios:
            continue
        has_assert_false = any(
            isinstance(stmt, ast.Assert)
            and isinstance(stmt.test, ast.Constant)
            and stmt.test.value is False
            for stmt in node.body
        )
        guarded.update(scenario for scenario in scenarios if has_assert_false)
    missing = sorted(
        set(ACTIVE_SCENARIOS) - implemented - set(guarded)
    )
    assert not missing, (
        "active templates without an explicit assert False guard: "
        f"{missing}"
    )
