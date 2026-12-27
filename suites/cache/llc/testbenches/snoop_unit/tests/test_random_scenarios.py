"""Constrained-random real-DUT tests for SnoopUnit.

Each node derives its stimulus from the task seed via ``random.Random(seed)``
and replays it through the same real-DUT ``SnoopUnitEnv``, independent
``ReferenceModel`` and per-cycle full-vector checker as the directed scenarios.
Only scenarios whose legal input, history or combination space is not
exhaustively enumerated by the directed tests get a random node; enumerable
single-condition negatives and fixed full/reset boundaries stay directed.
"""

from __future__ import annotations

import os

from random import Random

import pytest

from suites.cache.llc.testbenches.snoop_unit.env import Ack, Request, RespInfo


MATCH_OPCODES = (0x26, 0x07, 0x0C)
ACK_OPCODE = 0x02


def _exported(payload):
    """Return the seven exported payload fields of a Request/OutputSnapshot."""
    return (
        payload.set,
        payload.bank,
        payload.tag,
        payload.snp_vec_0,
        payload.txn_id,
        payload.chi_opcode,
        payload.ret_to_src,
    )


def _observed_record(output):
    """(valid, exported payload, fwdNID, fwdTxnID, doNotGoToSD) from a snapshot."""
    return (
        output.valid,
        _exported(output),
        output.fwd_nid,
        output.fwd_txn_id,
        output.do_not_go_to_sd,
    )


def _observed_record_from_request(request):
    """Independent O-HIST expectation for a valid buffered emission."""
    return (1, _exported(request), 0, 0, 1)


def _random_request(rng: Random, *, repl_snp: int = 0) -> Request:
    """Build one legal request with random field values across spec widths."""
    return Request(
        set=rng.getrandbits(13),
        bank=rng.getrandbits(2),
        tag=rng.getrandbits(27),
        repl_snp=repl_snp,
        snp_vec_0=rng.getrandbits(1),
        txn_id=rng.getrandbits(12),
        chi_opcode=rng.getrandbits(7),
        ret_to_src=rng.getrandbits(1),
    )


def _random_distinct_requests(rng: Random, count: int) -> list[Request]:
    """Return ``count`` requests with pairwise distinct exported payloads."""
    seen: set[tuple[int, ...]] = set()
    requests: list[Request] = []
    while len(requests) < count:
        request = _random_request(rng)
        key = _exported(request)
        if key in seen:
            continue
        seen.add(key)
        requests.append(request)
    return requests


def _match_entry(request: Request, *, opcode: int, req_id: int) -> RespInfo:
    """Build one valid respInfo entry matching ``request``'s set/tag."""
    return RespInfo(
        valid=1,
        set=request.set,
        tag=request.tag,
        opcode=opcode,
        req_id=req_id,
        w_compack=0,
    )


def _ack(txn_id: int) -> Ack:
    return Ack(valid=1, txn_id=txn_id, opcode=ACK_OPCODE)


# ---------------------------------------------------------------------------
# FG-BYPASS
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-EMPTY-READY")
async def test_random_bypass_payload_fidelity(snoop_unit_env, request):
    """Random bypass payloads keep every field and same-cycle constants."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    requests = [_random_request(rng, repl_snp=0) for _ in range(6)]
    observations = []
    samecycle = []
    for req in requests:
        before = len(snoop_unit_env.handshakes)
        result = await snoop_unit_env.offer(req, out_ready=1)
        assert result.handshake is not None
        assert result.handshake.source == "bypass"
        assert result.handshake.uid == result.prediction.offer_uid
        assert result.handshake.cycle_index == result.cycle_index
        idle = [await snoop_unit_env.idle(out_ready=1) for _ in range(2)]
        assert [r for r in idle if r.handshake is not None] == []
        observations.append(
            (_exported(result.actual_output), _const_fields(result.actual_output))
        )
        samecycle.append(
            (
                result.actual_output.valid,
                int(result.accepted),
                len(snoop_unit_env.handshakes) - before,
                sum(1 for r in idle if r.handshake is not None),
            )
        )
    trailing = await snoop_unit_env.drain(16)
    assert [r for r in trailing if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-BYPASS-PAYLOAD",
        expected=[_exported(req) for req in requests],
        actual=[obs[0] for obs in observations],
    )
    snoop_unit_env.compare(
        "M-BYPASS-CONST",
        expected=[(0, 0, 1)] * len(requests),
        actual=[obs[1] for obs in observations],
    )
    snoop_unit_env.compare(
        "M-BYPASS-SAMECYCLE",
        expected=[(1, 1, 1, 0)] * len(requests),
        actual=samecycle,
    )
    summary = await snoop_unit_env.finish()
    assert summary.offered == len(requests)
    assert summary.accepted == len(requests)
    assert summary.completed == len(requests)
    assert summary.outstanding == 0


def _const_fields(output):
    return (output.fwd_nid, output.fwd_txn_id, output.do_not_go_to_sd)


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-BACKPRESSURE-BUFFER")
async def test_random_backpressure_buffer_hold(snoop_unit_env, request):
    """Random backpressure duration holds one random payload, then emits once."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    req = _random_request(rng, repl_snp=0)
    hold_cycles = rng.randint(1, 6)
    held = await snoop_unit_env.offer(req, out_ready=0)
    assert held.prediction.can_flow is True
    assert held.prediction.alloc is True
    assert held.handshake is None
    stall = [await snoop_unit_env.idle(out_ready=0) for _ in range(hold_cycles)]
    assert all(r.actual_output.valid == 1 for r in [held, *stall])
    assert all(
        _exported(r.actual_output) == _exported(req) for r in [held, *stall]
    )
    assert all(r.handshake is None for r in [held, *stall])
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert emitted.handshake.source == "buffer"
    assert _exported(emitted.handshake.payload) == _exported(req)
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-BYPASS-BP-VALID",
        expected=(
            (1, _exported(req)),
            [(1, _exported(req))] * hold_cycles,
        ),
        actual=(
            (held.actual_output.valid, _exported(held.actual_output)),
            [(r.actual_output.valid, _exported(r.actual_output)) for r in stall],
        ),
    )
    snoop_unit_env.compare(
        "M-BYPASS-BP-BUFFERED-ONCE",
        expected=_observed_record_from_request(req),
        actual=_observed_record(emitted.actual_output),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-BLOCKED-BY-READY")
async def test_random_blocked_by_ready(snoop_unit_env, request):
    """A random ready-buffer occupancy still blocks same-cycle bypass."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(1, 15)
    buffered = _random_distinct_requests(rng, count)
    for req in buffered:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    new = _random_request(rng, repl_snp=0)
    while _exported(new) in {_exported(r) for r in buffered}:
        new = _random_request(rng, repl_snp=0)
    blocked = await snoop_unit_env.offer(new, out_ready=1)
    assert blocked.prediction.can_flow is False
    assert blocked.prediction.bypass_handshake is False
    assert blocked.prediction.alloc is True
    assert blocked.handshake is not None
    assert blocked.handshake.source == "buffer"
    assert _exported(blocked.handshake.payload) == _exported(buffered[0])
    drain = await snoop_unit_env.drain(count + 16)
    emitted = [r.handshake for r in drain if r.handshake is not None]
    expected_order = [_exported(r) for r in buffered[1:]] + [_exported(new)]
    assert [_exported(hs.payload) for hs in emitted] == expected_order
    assert [r for r in drain[count:] if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-BYPASS-BLOCKED",
        expected=(_exported(buffered[0]), _exported(new)),
        actual=(
            _exported(blocked.handshake.payload),
            _exported(emitted[-1].payload),
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count + 1
    assert summary.completed == count + 1
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-BUFFER / FC-BUFFER-ALLOC
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-FIELD-HOLD")
async def test_random_buffer_alloc_payloads(snoop_unit_env, request):
    """Random buffered payload vectors keep every field without crosstalk."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(2, 16)
    requests = _random_distinct_requests(rng, count)
    for req in requests:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    drain = await snoop_unit_env.drain(count + 16)
    handshakes = [r.handshake for r in drain if r.handshake is not None]
    assert len(handshakes) == count
    assert all(hs.source == "buffer" for hs in handshakes)
    assert [r for r in drain[count:] if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-ALLOC-FIELDS",
        expected=[_exported(req) for req in requests],
        actual=[_exported(hs.payload) for hs in handshakes],
    )
    snoop_unit_env.compare(
        "M-ALLOC-NO-DUP-LOSS",
        expected=(count, count, [_exported(req) for req in requests]),
        actual=(
            len(handshakes),
            len({_exported(hs.payload) for hs in handshakes}),
            [_exported(hs.payload) for hs in handshakes],
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count
    assert summary.completed == count
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-LOWEST-SLOT")
async def test_random_alloc_lowest_slot(snoop_unit_env, request):
    """Random fill/grant/refill counts refill the lowest free slot first."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(2, 16)
    grants = rng.randint(1, count)
    refills = rng.randint(1, grants)
    requests = _random_distinct_requests(rng, count + refills)
    old = requests[:count]
    new = requests[count:]
    for req in old:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    granted = [await snoop_unit_env.idle(out_ready=1) for _ in range(grants)]
    assert all(r.handshake is not None for r in granted)
    assert [_exported(r.handshake.payload) for r in granted] == [
        _exported(r) for r in old[:grants]
    ]
    refill_results = [await snoop_unit_env.offer(req, out_ready=0) for req in new]
    assert all(r.prediction.alloc is True for r in refill_results)
    assert all(r.handshake is None for r in refill_results)
    pending = (count - grants) + refills
    drain = await snoop_unit_env.drain(pending + 16)
    emitted = [r.handshake for r in drain if r.handshake is not None]
    expected_tail = [_exported(r) for r in old[grants:]] + [
        _exported(r) for r in new
    ]
    assert [_exported(hs.payload) for hs in emitted] == expected_tail
    assert [r for r in drain[pending:] if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-ALLOC-LOWEST-SLOT",
        expected=[_exported(r) for r in old] + [_exported(r) for r in new],
        actual=[_exported(hs.payload) for hs in snoop_unit_env.handshakes],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count + refills
    assert summary.completed == count + refills
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-DEP-WAITING")
async def test_random_alloc_dep_waiting(snoop_unit_env, request):
    """A random-occupancy write of a matched request waits until its ack."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(0, 15)
    old = _random_distinct_requests(rng, count)
    for req in old:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    waiting = _random_request(rng, repl_snp=1)
    while _exported(waiting) in {_exported(r) for r in old}:
        waiting = _random_request(rng, repl_snp=1)
    entry = _match_entry(
        waiting, opcode=rng.choice(MATCH_OPCODES), req_id=rng.getrandbits(12)
    )
    write = await snoop_unit_env.offer(
        waiting, out_ready=1, resp_info={rng.randrange(16): entry}
    )
    assert write.prediction.dep_match is True
    assert write.prediction.can_flow is False
    assert write.prediction.alloc is True
    assert write.prediction.insert_index == count
    if count:
        assert write.handshake is not None
        assert _exported(write.handshake.payload) == _exported(old[0])
    else:
        assert write.handshake is None
    drain_old = [await snoop_unit_env.idle(out_ready=1) for _ in range(max(0, count - 1))]
    assert [_exported(r.handshake.payload) for r in drain_old] == [
        _exported(r) for r in old[1:]
    ]
    wait_window = [
        await snoop_unit_env.idle(out_ready=1) for _ in range(rng.randint(1, 4))
    ]
    assert [r for r in wait_window if r.handshake is not None] == []
    ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(entry.req_id))
    assert ack_cycle.prediction.ack_unlock_index == count
    assert ack_cycle.handshake is None
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert emitted.handshake.source == "buffer"
    assert _exported(emitted.handshake.payload) == _exported(waiting)
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    pre_ack_w = [
        r
        for r in [write, *drain_old, *wait_window]
        if r.actual_output.valid
        and _exported(r.actual_output) == _exported(waiting)
    ]
    snoop_unit_env.compare(
        "M-ALLOC-DEP-WAIT",
        expected=(0, 0),
        actual=(
            len(pre_ack_w),
            len([r for r in wait_window if r.handshake is not None]),
        ),
    )
    snoop_unit_env.compare(
        "M-ALLOC-DEP-AFTER-ACK",
        expected=_observed_record_from_request(waiting),
        actual=_observed_record(emitted.actual_output),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count + 1
    assert summary.completed == count + 1
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-BUFFER / FC-BUFFER-ISSUE and FC-CONCURRENCY
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-RR-DRAIN")
async def test_random_rr_drain_occupancy(snoop_unit_env, request):
    """Random fill/grant/refill counts keep round-robin order and one-per-cycle."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(1, 16)
    grants = rng.randint(1, count)
    refills = rng.randint(0, grants)
    requests = _random_distinct_requests(rng, count + refills)
    old = requests[:count]
    new = requests[count:]
    for req in old:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    granted = [await snoop_unit_env.idle(out_ready=1) for _ in range(grants)]
    assert all(r.handshake is not None for r in granted)
    assert [_exported(r.handshake.payload) for r in granted] == [
        _exported(r) for r in old[:grants]
    ]
    refill_results = [await snoop_unit_env.offer(req, out_ready=0) for req in new]
    assert all(r.prediction.alloc is True for r in refill_results)
    assert all(r.handshake is None for r in refill_results)
    pending = (count - grants) + refills
    drain = await snoop_unit_env.drain(pending + 16)
    emitted = [r.handshake for r in drain if r.handshake is not None]
    expected_tail = [_exported(r) for r in old[grants:]] + [
        _exported(r) for r in new
    ]
    assert [_exported(hs.payload) for hs in emitted] == expected_tail
    assert [r for r in drain[pending:] if r.handshake is not None] == []
    expected_order = [_exported(r) for r in old] + [_exported(r) for r in new]
    all_emitted = [_exported(hs.payload) for hs in snoop_unit_env.handshakes]
    assert all_emitted == expected_order
    accepted_count = len(snoop_unit_env.accepted_results())
    emitted_count = len(snoop_unit_env.handshakes)
    distinct_emitted = len(
        {(hs.uid, _exported(hs.payload)) for hs in snoop_unit_env.handshakes}
    )
    snoop_unit_env.compare("M-ISSUE-RR-ORDER", expected=expected_order, actual=all_emitted)
    snoop_unit_env.compare(
        "M-ISSUE-COUNT-ONCE",
        expected=(count + refills, count + refills, count + refills),
        actual=(accepted_count, emitted_count, distinct_emitted),
    )
    snoop_unit_env.compare(
        "M-ISSUE-RATE",
        expected=([1] * grants, [1] * pending + [0] * 16),
        actual=(
            [int(r.handshake is not None) for r in granted],
            [int(r.handshake is not None) for r in drain],
        ),
    )
    snoop_unit_env.compare(
        "M-ISSUE-RELEASE",
        expected=(sorted(expected_order), count + refills),
        actual=(sorted(all_emitted), distinct_emitted),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count + refills
    assert summary.completed == count + refills
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-BACKPRESSURE")
async def test_random_backpressure_pattern(snoop_unit_env, request):
    """Random per-item backpressure patterns hold and resume each ready item."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(2, 12)
    requests = _random_distinct_requests(rng, count)
    for req in requests:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    hold_actual = []
    hold_expected = []
    resume_expected = []
    resume_actual = []
    for req in requests:
        for _ in range(rng.randint(1, 4)):
            stall = await snoop_unit_env.idle(out_ready=0)
            assert stall.actual_output.valid == 1
            assert stall.handshake is None
            assert _exported(stall.actual_output) == _exported(req)
            hold_actual.append(
                (stall.actual_output.valid, _exported(stall.actual_output))
            )
            hold_expected.append((1, _exported(req)))
        granted = await snoop_unit_env.idle(out_ready=1)
        assert granted.handshake is not None
        assert granted.handshake.source == "buffer"
        assert _exported(granted.handshake.payload) == _exported(req)
        resume_actual.append(_exported(granted.actual_output))
        resume_expected.append(_exported(req))
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare("M-ISSUE-BP-HOLD", expected=hold_expected, actual=hold_actual)
    snoop_unit_env.compare("M-ISSUE-BP-RESUME", expected=resume_expected, actual=resume_actual)
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count
    assert summary.completed == count
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-CONC-ISSUE-ALLOC")
async def test_random_conc_issue_alloc(snoop_unit_env, request):
    """Random occupancy still issues the old item and buffers the new one."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(1, 15)
    requests = _random_distinct_requests(rng, count + 1)
    old = requests[:count]
    new = requests[count]
    for req in old:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
    same_cycle = await snoop_unit_env.offer(new, out_ready=1)
    assert same_cycle.prediction.alloc is True
    assert same_cycle.prediction.insert_index == count
    assert same_cycle.prediction.bypass_handshake is False
    assert same_cycle.prediction.can_flow is False
    assert same_cycle.handshake is not None
    assert same_cycle.handshake.source == "buffer"
    assert _exported(same_cycle.handshake.payload) == _exported(old[0])
    assert _exported(same_cycle.actual_output) == _exported(old[0])
    drain = await snoop_unit_env.drain(count + 16)
    emitted = [r.handshake for r in drain if r.handshake is not None]
    expected_tail = [_exported(r) for r in old[1:]] + [_exported(new)]
    assert [_exported(hs.payload) for hs in emitted] == expected_tail
    assert [r for r in drain[count:] if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-CONC-ISSUE-OLD",
        expected=_observed_record_from_request(old[0]),
        actual=_observed_record(same_cycle.actual_output),
    )
    snoop_unit_env.compare(
        "M-CONC-NEW-BUFFERED",
        expected=[_exported(new)],
        actual=[_exported(emitted[-1].payload)],
    )
    snoop_unit_env.compare(
        "M-CONC-NO-REUSE",
        expected=[_exported(r) for r in old] + [_exported(new)],
        actual=[_exported(hs.payload) for hs in snoop_unit_env.handshakes],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count + 1
    assert summary.completed == count + 1
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-DEP / FC-DEP-MATCH and FC-DEP-ACK
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-DEP-MATCH-POS")
async def test_random_dep_match_positive(snoop_unit_env, request):
    """Random matching set/tag/opcode/reqID wait without bypass, then unlock."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    write_cycles = []
    hold_handshakes = 0
    emitted = []
    for _ in range(4):
        req = _random_request(rng, repl_snp=1)
        entry = _match_entry(
            req, opcode=rng.choice(MATCH_OPCODES), req_id=rng.getrandbits(12)
        )
        write = await snoop_unit_env.offer(
            req, out_ready=1, resp_info={rng.randrange(16): entry}
        )
        assert write.prediction.dep_match is True
        assert write.prediction.can_flow is False
        assert write.actual_output.valid == 0
        assert write.prediction.alloc is True
        assert write.handshake is None
        write_cycles.append(write)
        hold = [await snoop_unit_env.idle(out_ready=1) for _ in range(rng.randint(1, 8))]
        assert [r for r in hold if r.handshake is not None] == []
        hold_handshakes += len([r for r in hold if r.handshake is not None])
        ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(entry.req_id))
        assert ack_cycle.handshake is None
        response = await snoop_unit_env.idle(out_ready=1)
        assert response.handshake is not None
        assert _exported(response.handshake.payload) == _exported(req)
        emitted.append(response)
        settle = [await snoop_unit_env.idle(out_ready=1) for _ in range(2)]
        assert [r for r in settle if r.handshake is not None] == []
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-DEP-MATCH-NOBYPASS",
        expected=[(0, 0)] * 4,
        actual=[
            (r.actual_output.valid, int(r.handshake is not None))
            for r in write_cycles
        ],
    )
    snoop_unit_env.compare("M-DEP-MATCH-HOLD", expected=0, actual=hold_handshakes)
    snoop_unit_env.compare(
        "M-DEP-MATCH-ACK-UNLOCK",
        expected=[_exported(r.handshake.payload) for r in emitted],
        actual=[_exported(r.actual_output) for r in emitted],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 4
    assert summary.completed == 4
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-DEP-MATCH-MULTI")
async def test_random_dep_match_multi(snoop_unit_env, request):
    """A random subset of matching respInfo slots uses the lowest index reqID."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    wrong_handshakes = 0
    emitted = []
    for _ in range(3):
        req = _random_request(rng, repl_snp=1)
        count = rng.randint(2, 5)
        indices = sorted(rng.sample(range(16), count))
        req_ids = rng.sample(range(1, 4096), count)
        entries = {
            index: RespInfo(
                valid=1,
                set=req.set,
                tag=req.tag,
                opcode=rng.choice(MATCH_OPCODES),
                req_id=req_id,
                w_compack=0,
            )
            for index, req_id in zip(indices, req_ids)
        }
        write = await snoop_unit_env.offer(req, out_ready=1, resp_info=entries)
        assert write.prediction.dep_match is True
        assert write.actual_output.valid == 0
        assert write.handshake is None
        assert write.prediction.alloc is True
        wrong_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(req_ids[-1]))
        assert wrong_ack.handshake is None
        wrong_window = [
            await snoop_unit_env.idle(out_ready=1) for _ in range(rng.randint(2, 8))
        ]
        assert [r for r in wrong_window if r.handshake is not None] == []
        wrong_handshakes += len(
            [r for r in wrong_window if r.handshake is not None]
        )
        low_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(req_ids[0]))
        assert low_ack.handshake is None
        response = await snoop_unit_env.idle(out_ready=1)
        assert response.handshake is not None
        assert _exported(response.handshake.payload) == _exported(req)
        emitted.append(response)
        settle = [await snoop_unit_env.idle(out_ready=1) for _ in range(2)]
        assert [r for r in settle if r.handshake is not None] == []
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-DEP-MATCH-LOWEST-REQID",
        expected=(
            0,
            [1] * 3,
            [_exported(r.handshake.payload) for r in emitted],
        ),
        actual=(
            wrong_handshakes,
            [int(r.handshake is not None) for r in emitted],
            [_exported(r.actual_output) for r in emitted],
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 3
    assert summary.completed == 3
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-DEP-ACK-MATCH")
async def test_random_dep_ack_match(snoop_unit_env, request):
    """Random waitIDs and ack delays still unlock the waiting item exactly once."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    emitted = []
    for _ in range(4):
        req = _random_request(rng, repl_snp=1)
        entry = _match_entry(
            req, opcode=rng.choice(MATCH_OPCODES), req_id=rng.getrandbits(12)
        )
        write = await snoop_unit_env.offer(
            req, out_ready=1, resp_info={rng.randrange(16): entry}
        )
        assert write.prediction.alloc is True
        assert write.handshake is None
        delay = [await snoop_unit_env.idle(out_ready=1) for _ in range(rng.randint(0, 5))]
        assert [r for r in delay if r.handshake is not None] == []
        ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(entry.req_id))
        assert ack_cycle.prediction.ack_unlock_index == 0
        assert ack_cycle.handshake is None
        response = await snoop_unit_env.idle(out_ready=1)
        assert response.handshake is not None
        assert response.handshake.source == "buffer"
        assert _exported(response.handshake.payload) == _exported(req)
        emitted.append(response)
        settle = [await snoop_unit_env.idle(out_ready=1) for _ in range(2)]
        assert [r for r in settle if r.handshake is not None] == []
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-DEP-ACK-MATCH-UNLOCK",
        expected=[_observed_record_from_request(r.handshake.payload) for r in emitted],
        actual=[_observed_record(r.actual_output) for r in emitted],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 4
    assert summary.completed == 4
    assert summary.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-DEP-ACK-MULTI")
async def test_random_dep_ack_multi(snoop_unit_env, request):
    """A random number of waiters sharing waitID unlock one-per-ack, lowest first."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    count = rng.randint(2, 6)
    wait_id = rng.getrandbits(12)
    shared_set = rng.getrandbits(13)
    shared_tag = rng.getrandbits(27)
    requests: list[Request] = []
    seen: set[tuple[int, ...]] = set()
    while len(requests) < count:
        req = Request(
            set=shared_set,
            bank=rng.getrandbits(2),
            tag=shared_tag,
            repl_snp=1,
            snp_vec_0=rng.getrandbits(1),
            txn_id=rng.getrandbits(12),
            chi_opcode=rng.choice(MATCH_OPCODES),
            ret_to_src=rng.getrandbits(1),
        )
        key = _exported(req)
        if key in seen:
            continue
        seen.add(key)
        requests.append(req)
    entry = RespInfo(
        valid=1,
        set=shared_set,
        tag=shared_tag,
        opcode=rng.choice(MATCH_OPCODES),
        req_id=wait_id,
        w_compack=0,
    )
    for req in requests:
        write = await snoop_unit_env.offer(req, out_ready=1, resp_info={0: entry})
        assert write.prediction.dep_match is True
        assert write.prediction.alloc is True
        assert write.handshake is None
    pre_ack = [await snoop_unit_env.idle(out_ready=1) for _ in range(rng.randint(1, 4))]
    assert [r for r in pre_ack if r.handshake is not None] == []
    emitted = []
    between_counts = []
    for index in range(count):
        ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id))
        assert ack_cycle.handshake is None
        response = await snoop_unit_env.idle(out_ready=1)
        assert response.handshake is not None
        assert response.handshake.source == "buffer"
        assert _exported(response.handshake.payload) == _exported(requests[index])
        emitted.append(response)
        gap = [await snoop_unit_env.idle(out_ready=1) for _ in range(rng.randint(0, 2))]
        assert [r for r in gap if r.handshake is not None] == []
        between_counts.append(len([r for r in gap if r.handshake is not None]))
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare(
        "M-DEP-ACK-ONE-PER-CYCLE",
        expected=(
            0,
            [1] * count,
            [_exported(req) for req in requests],
            [0] * count,
        ),
        actual=(
            len([r for r in pre_ack if r.handshake is not None]),
            [int(r.handshake is not None) for r in emitted],
            [_exported(r.actual_output) for r in emitted],
            between_counts,
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == count
    assert summary.completed == count
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-OUT / FC-OUT-HANDSHAKE
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-OUT-HANDSHAKE")
async def test_random_out_handshake_sequence(snoop_unit_env, request):
    """Random mixed bypass/buffered offers count handshakes and keep sources."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(seed)
    await snoop_unit_env.reset()
    bypass_count = rng.randint(1, 4)
    buffer_count = rng.randint(1, 8)
    bypasses = [_random_request(rng, repl_snp=0) for _ in range(bypass_count)]
    buffered = _random_distinct_requests(rng, buffer_count)
    for req in bypasses:
        result = await snoop_unit_env.offer(req, out_ready=1)
        assert result.handshake is not None
        assert result.handshake.source == "bypass"
        assert _exported(result.handshake.payload) == _exported(req)
        settle = [
            await snoop_unit_env.idle(out_ready=rng.getrandbits(1))
            for _ in range(rng.randint(0, 2))
        ]
        assert [r for r in settle if r.handshake is not None] == []
    hold_cycles = []
    hold_expected = []
    for req in buffered:
        result = await snoop_unit_env.offer(req, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
        assert result.actual_output.valid == 1
        assert _exported(result.actual_output) == _exported(buffered[0])
        hold_cycles.append(result)
        hold_expected.append((1, _exported(buffered[0])))
    for req in buffered:
        for _ in range(rng.randint(0, 2)):
            stall = await snoop_unit_env.idle(out_ready=0)
            assert stall.actual_output.valid == 1
            assert stall.handshake is None
            assert _exported(stall.actual_output) == _exported(req)
            hold_cycles.append(stall)
            hold_expected.append((1, _exported(req)))
        granted = await snoop_unit_env.idle(out_ready=1)
        assert granted.handshake is not None
        assert granted.handshake.source == "buffer"
        assert _exported(granted.handshake.payload) == _exported(req)
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    valid_ready_edges = sum(
        1 for r in snoop_unit_env.results if r.actual_output.valid and r.frame.out_ready
    )
    total = bypass_count + buffer_count
    snoop_unit_env.compare(
        "M-OUT-VALID-INDEP-READY",
        expected=hold_expected,
        actual=[
            (r.actual_output.valid, _exported(r.actual_output))
            for r in hold_cycles
        ],
    )
    snoop_unit_env.compare(
        "M-OUT-HANDSHAKE-COUNT",
        expected=(total, total, 0),
        actual=(
            valid_ready_edges,
            len(snoop_unit_env.handshakes),
            sum(1 for r in hold_cycles if r.handshake is not None),
        ),
    )
    snoop_unit_env.compare(
        "M-OUT-SOURCE-SELECT",
        expected=[("bypass", _exported(r)) for r in bypasses]
        + [("buffer", _exported(r)) for r in buffered],
        actual=[(hs.source, _exported(hs.payload)) for hs in snoop_unit_env.handshakes],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == total
    assert summary.completed == total
    assert summary.outstanding == 0
