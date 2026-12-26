"""Constrained-random real-DUT scenarios (stage 17).

Every case uses a fixed internal PRNG seed for reproducible constraints and the
task-requested native seed (passed through the conftest fixture) for the real
DUT.  Each random case compares against the independent expected values from
the input request and external agent ledger, settles every accepted identity
in a bounded window, and keeps the scenario tags limited to what the case
actually checks.
"""

from dataclasses import replace
import random

import pytest

from checker import (
    expected_bypass_fields,
    expected_exception_fields,
    expected_uncache_req_fields,
)
from transactions import (
    BypassS0ReqPayload,
    InputCycle,
    REQ_EXCEPTION_FIELDS,
    RedirectPayload,
    ReqLanePayload,
    UncacheIdRespPayload,
    UncacheRespPayload,
)


# ---------------------------------------------------------------------------
# Shared independent helpers
# ---------------------------------------------------------------------------

def _next_uid(env):
    counter = getattr(env, "_random_uid_counter", 700000)
    counter += 1
    setattr(env, "_random_uid_counter", counter)
    return counter


class _Offers:
    """Register explicit lane offers without using the contiguous-lane API."""

    def __init__(self, env):
        self.env = env
        self.items = []

    def add(self, lane, req):
        uid = _next_uid(self.env)
        self.env.checker.register_offer(uid, lane, req, -1)
        self.items.append((uid, lane, req))
        return uid

    async def drive(self, cycle):
        snaps = list(await self.env.apply(cycle))
        tick = snaps[0].tick if snaps else -1
        for uid, _lane, _req in self.items:
            self.env.checker.set_offered_tick(uid, tick)
        return snaps


def _make_random_request(
    env,
    rng,
    seq,
    *,
    nc=True,
    mmio=False,
    rob_flag=None,
    rob_value=None,
    rob_former=None,
):
    """Build one admitted legal request with random metadata and unique ids."""
    paddr = (0x200000 + seq * 0x80 + rng.randrange(0x40)) & ((1 << 48) - 1)
    fullva = ((rng.getrandbits(14) << 50) | paddr) & ((1 << 64) - 1)
    vaddr = rng.getrandbits(50)
    gpaddr = rng.getrandbits(64)
    return env.minimal_request(
        rob_idx_value=(rng.randrange(256) if rob_value is None else rob_value) & 0xFF,
        rob_idx_flag=(rng.randrange(2) if rob_flag is None else rob_flag) & 1,
        rob_idx_is_former=(rng.randrange(2) if rob_former is None else rob_former) & 1,
        lq_idx_value=seq & 0x7F,
        lq_idx_flag=rng.randrange(2),
        paddr=paddr,
        vaddr=vaddr,
        fullva=fullva,
        gpaddr=gpaddr,
        mask=rng.getrandbits(16),
        nc=nc,
        mmio=mmio,
        ftq_ptr_flag=rng.randrange(2),
        ftq_ptr_value=rng.randrange(64),
        ftq_offset=rng.randrange(32),
        is_rvc=rng.randrange(2),
        is_hyper=rng.randrange(2),
        is_for_vsnonleaf_pte=rng.randrange(2),
    )


def _assert_accepted(accepted, req):
    expected = expected_uncache_req_fields(req)
    for field, value in expected.items():
        assert accepted.payload[field] == value, (
            f"{field}: observed {accepted.payload[field]!r}, expected {value!r}"
        )
    assert 0 <= accepted.mid <= 15, f"mid {accepted.mid} outside legal 0..15"


def _older(a_req, a_lane, b_req, b_lane):
    """Independent wrap-aware ROB age comparator with smaller-lane tie break."""
    af, av, aformer = (
        a_req.bits_uop_robIdx_flag,
        a_req.bits_uop_robIdx_value,
        a_req.bits_uop_robIdx_isFormer,
    )
    bf, bv, bformer = (
        b_req.bits_uop_robIdx_flag,
        b_req.bits_uop_robIdx_value,
        b_req.bits_uop_robIdx_isFormer,
    )
    if af == bf and av == bv:
        if aformer != bformer:
            return aformer > bformer
        return a_lane < b_lane
    return bool((af ^ bf) ^ (av < bv))


def _age_order(items):
    remaining = list(items)
    ordered = []
    while remaining:
        best_idx = 0
        for idx in range(1, len(remaining)):
            a_req, a_lane = remaining[idx]
            b_req, b_lane = remaining[best_idx]
            if _older(a_req, a_lane, b_req, b_lane):
                best_idx = idx
        ordered.append(remaining.pop(best_idx))
    return ordered


def _redirect_covers(redir, req):
    """Independent ROB needFlush cover predicate (wrap-aware pointer age)."""
    if not redir.valid or not req.valid:
        return False
    same_ptr = (
        redir.bits_robIdx_flag == req.bits_uop_robIdx_flag
        and redir.bits_robIdx_value == req.bits_uop_robIdx_value
    )
    if same_ptr:
        if redir.bits_robIdx_isFormer == req.bits_uop_robIdx_isFormer:
            return bool(redir.bits_level)
        return bool(
            (not req.bits_uop_robIdx_isFormer) and redir.bits_robIdx_isFormer
        )
    flag_diff = redir.bits_robIdx_flag ^ req.bits_uop_robIdx_flag
    return bool(flag_diff ^ (req.bits_uop_robIdx_value > redir.bits_robIdx_value))


def _assert_idle(plain):
    assert plain["uncache_req"]["valid"] == 0
    assert plain["mmio_wakeup"]["valid"] == 0
    assert plain["nc_wakeup"]["valid"] == 0
    for lane in range(3):
        assert plain[f"bypass_{lane}_s1resp"]["valid"] == 0
        assert plain[f"bypass_{lane}_s2resp"]["valid"] == 0
    assert plain["rollback"]["valid"] == 0
    assert plain["exception_info"]["valid"] == 0
    assert plain["mmio_busy"] == 0


def _exception_events(env, uid):
    return [
        event
        for event in env.checker.events
        if event.get("kind") == "exception_info" and event.get("uid") == uid
    ]


def _check_exception(env, uid, req, error, nderr):
    events = _exception_events(env, uid)
    assert events, f"uid {uid}: missing exceptionInfo event"
    payload = events[-1]["payload"]
    expected, unverified = env.oracle.expected_exception_for_response(
        req, error=error, nderr=nderr
    )
    for field, value in expected.items():
        assert payload[field] == value, (
            f"exceptionInfo {field}: observed {payload[field]!r}, expected {value!r}"
        )
    if error or nderr:
        assert set(unverified) == {"bits_exceptionVec_5", "bits_exceptionVec_19"}
        assert any(payload[bit] == 1 for bit in unverified), (
            "non-clean response error vector bits must be nonzero"
        )
    else:
        assert unverified == ()
        for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
            assert payload[f"bits_exceptionVec_{bit}"] == 0


async def _finish_responded(env, uid, acc, req, *, data, error, nderr, lane, timeout=120):
    wake = await env.await_wakeup(uid, timeout_cycles=timeout)
    expected_kind = "mmio" if req.bits_mmio else "nc"
    assert wake.kind == expected_kind
    assert (wake.flag, wake.value) == (
        req.bits_uop_lqIdx_flag,
        req.bits_uop_lqIdx_value,
    )
    outcome = await env.consume(uid, lane=lane, timeout_cycles=timeout)
    expected = expected_bypass_fields(req, data=data, error=error, nderr=nderr)
    assert outcome.paddr == expected["s1_paddr"]
    assert outcome.data == expected["s2_data"]
    assert outcome.nderr == expected["s2_nderr"]
    assert outcome.derr == expected["s2_derr"]
    completion = await env.complete(uid, timeout_cycles=timeout)
    assert completion.mid == acc.mid
    _check_exception(env, uid, req, error, nderr)


async def _complete_entry(env, uid, accepted, req, *, sid, data, error, nderr, lane, timeout=120):
    binding = await env.bind_sid(accepted.mid, sid)
    assert binding.mid == accepted.mid and binding.sid == sid
    await env.return_response(sid, data=data, error=error, nderr=nderr)
    await _finish_responded(
        env, uid, accepted, req, data=data, error=error, nderr=nderr, lane=lane, timeout=timeout
    )


async def _finish_check(env, completed, *, timeout=150):
    status = await env.finish(timeout_cycles=timeout, observe_cycles=2)
    assert status["ledger"]["completed"] == completed, (
        f"completed {status['ledger']['completed']} != {completed}"
    )
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0
    return status


def _assert_rollback_matches(payload, req):
    expected = {
        "bits_ftqIdx_flag": req.bits_uop_ftqPtr_flag,
        "bits_ftqIdx_value": req.bits_uop_ftqPtr_value,
        "bits_ftqOffset": req.bits_uop_ftqOffset,
        "bits_isRVC": req.bits_uop_isRVC,
        "bits_robIdx_flag": req.bits_uop_robIdx_flag,
        "bits_robIdx_value": req.bits_uop_robIdx_value,
        "bits_robIdx_isFormer": req.bits_uop_robIdx_isFormer,
    }
    for field, value in expected.items():
        assert payload[field] == value, (
            f"rollback {field}: observed {payload[field]!r}, expected {value!r}"
        )
    assert payload["bits_level"] in (0, 1)


def _rollback_events(snapshots):
    events = []
    for snap in snapshots:
        rollback = snap.as_dict().get("rollback")
        if isinstance(rollback, dict) and rollback.get("valid") == 1:
            events.append((snap.tick, dict(rollback)))
    return events


# ---------------------------------------------------------------------------
# 1) Random legal traffic: sort, metadata, response/sid routing, reuse, idle
# ---------------------------------------------------------------------------

@pytest.mark.random
@pytest.mark.scenario(
    "SORT-LANE-PERM",
    "SORT-SPARSE",
    "SORT-FORMER-WRAP",
    "ALLOC-COMPRESS-123",
    "ALLOC-FREE-REUSE",
    "ARB-REQ-FIELDS",
    "ID-MID-ROUTE",
    "ID-RESP-MERGE",
    "ID-RESP-OUT-OF-ORDER",
    "WAKE-CROSS-TYPE",
    "BYP-RESP-FIELDS",
    "BYP-ERROR-DOMAIN",
    "EXC-VECTOR-10BITS",
    "EXC-META",
    "REUSE-NORMAL",
    "IDLE-MMIO-BUSY",
    "IDLE-NO-SIDE-EFFECT",
)
async def test_random_legal_traffic_roundtrips(env):
    await env.reset()
    rng = random.Random(0x51A7E001)
    seq = 0
    completed = 0

    def next_seq():
        nonlocal seq
        seq += 1
        return seq

    # Phase 1: random sparse lane masks, wrap/former ages and metadata (NC).
    masks = [[0], [1], [2], [0, 1], [1, 2], [0, 2], [0, 1, 2], [0, 1, 2]]
    rng.shuffle(masks)
    for round_index, lanes in enumerate(masks):
        mode = round_index % 4
        shared_flag = rng.randrange(2)
        shared_val = rng.choice([0x00, 0x01, 0x7F, 0x80, 0xFE, 0xFF])
        shared_former = rng.randrange(2)
        reqs = {}
        # Legal ROB in-flight window: pointers stay within a small 9-bit window
        # (optionally crossing the flag/value wrap) so the age comparator is a
        # total order; arbitrary cyclic pointer triples are not legal stimulus.
        window_base = rng.choice([0x10, 0x60, 0xB0, 0xE8, 0xF8, 0x100, 0x1E0])
        offsets = rng.sample(range(0, 16), len(lanes))
        for index, lane in enumerate(lanes):
            if mode == 0:
                ptr = (window_base + offsets[index]) & 0x1FF
                req = _make_random_request(
                    env, rng, next_seq(), nc=True,
                    rob_flag=(ptr >> 8) & 1, rob_value=ptr & 0xFF,
                )
            elif mode == 1:
                req = _make_random_request(
                    env, rng, next_seq(), nc=True,
                    rob_flag=shared_flag, rob_value=shared_val,
                )
            elif mode == 2:
                req = _make_random_request(
                    env, rng, next_seq(), nc=True,
                    rob_flag=shared_flag, rob_value=shared_val,
                    rob_former=shared_former,
                )
            else:
                wrap_base = rng.choice([0xF8, 0xFC, 0xFE])
                ptr = (wrap_base + offsets[index]) & 0x1FF
                req = _make_random_request(
                    env, rng, next_seq(), nc=True,
                    rob_flag=(ptr >> 8) & 1, rob_value=ptr & 0xFF,
                )
            reqs[lane] = req
        offers = _Offers(env)
        uids = {lane: offers.add(lane, req) for lane, req in reqs.items()}
        snaps = await offers.drive(
            InputCycle(**{f"req_{lane}": req for lane, req in reqs.items()}, uncache_req_ready=0)
        )
        for _ in range(rng.randint(1, 2)):
            snaps.extend(await env.advance(uncache_req_ready=0))
        handshakes = []
        for _ in range(120):
            snaps = await env.advance(uncache_req_ready=1)
            plain = snaps[-1].as_dict()
            ur = plain.get("uncache_req")
            if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
                handshakes.append(
                    (
                        ur["bits_addr"],
                        ur["bits_robIdx_value"],
                        ur["bits_robIdx_flag"],
                        ur["bits_robIdx_isFormer"],
                        ur["bits_id"],
                    )
                )
            if all(
                env.checker.requests[uid].state in ("accepted", "responded", "consumed", "completed")
                for uid in uids.values()
            ):
                break
        ordered = _age_order([(reqs[lane], lane) for lane in lanes])
        expected_ids = [
            (
                req.bits_paddr,
                req.bits_uop_robIdx_value,
                req.bits_uop_robIdx_flag,
                req.bits_uop_robIdx_isFormer,
            )
            for req, _lane in ordered
        ]
        observed_ids = [item[:4] for item in handshakes]
        assert len(observed_ids) == len(expected_ids), (
            f"round {round_index}: handshake count {observed_ids} != {expected_ids}"
        )
        assert set(observed_ids) == set(expected_ids), (
            f"round {round_index}: handshake identity set {observed_ids} != {expected_ids}"
        )
        if round_index == 0:
            # Fresh reset allocates low-group entry indices in age order, so the
            # first drain directly observes the independent age order.
            assert observed_ids == expected_ids, (
                f"round {round_index}: sort/handshake order {observed_ids} != {expected_ids}"
            )
        accepted = {}
        for lane, req in reqs.items():
            acc = await env.accept_request(uids[lane], timeout_cycles=40)
            _assert_accepted(acc, req)
            accepted[lane] = acc
        assert len({acc.mid for acc in accepted.values()}) == len(accepted)
        settle_lanes = list(lanes)
        rng.shuffle(settle_lanes)
        for lane in settle_lanes:
            await _complete_entry(
                env,
                uids[lane],
                accepted[lane],
                reqs[lane],
                sid=rng.randrange(16),
                data=rng.getrandbits(64),
                error=rng.randrange(2),
                nderr=rng.randrange(2),
                lane=rng.randrange(3),
            )
            completed += 1

    # Phase 2: random MMIO roundtrips with permitted pendingPtr.
    env.set_rob_pending(flag=0, value=0xFF, is_former=0)
    for _ in range(3):
        req = _make_random_request(
            env, rng, next_seq(), nc=False, mmio=True,
            rob_flag=0, rob_former=0, rob_value=rng.randrange(0xFE),
        )
        ticket = await env.offer_request(req)
        acc = await env.accept_request(ticket.uid, timeout_cycles=120)
        _assert_accepted(acc, req)
        assert acc.payload["bits_nc"] == 0 and acc.payload["bits_memBackTypeMM"] == 1
        await env.advance(uncache_req_ready=0)
        assert env.last_snapshot.as_dict()["mmio_busy"] == 1
        await _complete_entry(
            env, ticket.uid, acc, req,
            sid=rng.randrange(16), data=rng.getrandbits(64),
            error=rng.randrange(2), nderr=rng.randrange(2), lane=rng.randrange(3),
        )
        completed += 1
    await env.advance(uncache_req_ready=0, cycles=2)
    assert env.last_snapshot.as_dict()["mmio_busy"] == 0

    # Phase 3: cross-type shared-sid merge and randomized response order.
    for _ in range(3):
        req_nc1 = _make_random_request(env, rng, next_seq(), nc=True)
        req_nc2 = _make_random_request(env, rng, next_seq(), nc=True)
        req_mmio = _make_random_request(
            env, rng, next_seq(), nc=False, mmio=True,
            rob_flag=0, rob_former=0, rob_value=rng.randrange(0xFD),
        )
        t1 = await env.offer_request(req_nc1)
        a1 = await env.accept_request(t1.uid, timeout_cycles=120)
        _assert_accepted(a1, req_nc1)
        t2 = await env.offer_request(req_nc2)
        a2 = await env.accept_request(t2.uid, timeout_cycles=120)
        _assert_accepted(a2, req_nc2)
        t3 = await env.offer_request(req_mmio)
        a3 = await env.accept_request(t3.uid, timeout_cycles=120)
        _assert_accepted(a3, req_mmio)
        shared_sid = rng.randrange(16)
        other_sid = (shared_sid + 1 + rng.randrange(15)) % 16
        await env.bind_sid(a1.mid, shared_sid)
        await env.bind_sid(a3.mid, shared_sid)
        await env.bind_sid(a2.mid, other_sid)
        shared_data = rng.getrandbits(64)
        shared_err = rng.randrange(2)
        shared_nderr = rng.randrange(2)
        other_data = rng.getrandbits(64)
        other_err = rng.randrange(2)
        other_nderr = rng.randrange(2)
        if rng.randrange(2) == 0:
            await env.return_response(shared_sid, data=shared_data, error=shared_err, nderr=shared_nderr)
            await _finish_responded(
                env, t1.uid, a1, req_nc1,
                data=shared_data, error=shared_err, nderr=shared_nderr, lane=rng.randrange(3),
            )
            await _finish_responded(
                env, t3.uid, a3, req_mmio,
                data=shared_data, error=shared_err, nderr=shared_nderr, lane=rng.randrange(3),
            )
            await env.return_response(other_sid, data=other_data, error=other_err, nderr=other_nderr)
            await _finish_responded(
                env, t2.uid, a2, req_nc2,
                data=other_data, error=other_err, nderr=other_nderr, lane=rng.randrange(3),
            )
        else:
            await env.return_response(other_sid, data=other_data, error=other_err, nderr=other_nderr)
            await _finish_responded(
                env, t2.uid, a2, req_nc2,
                data=other_data, error=other_err, nderr=other_nderr, lane=rng.randrange(3),
            )
            await env.return_response(shared_sid, data=shared_data, error=shared_err, nderr=shared_nderr)
            await _finish_responded(
                env, t1.uid, a1, req_nc1,
                data=shared_data, error=shared_err, nderr=shared_nderr, lane=rng.randrange(3),
            )
            await _finish_responded(
                env, t3.uid, a3, req_mmio,
                data=shared_data, error=shared_err, nderr=shared_nderr, lane=rng.randrange(3),
            )
        completed += 3

    # Phase 4: random disabled input payloads and nonmatching bypass payloads.
    for _ in range(3):
        fields = {
            f"req_{lane}": replace(_make_random_request(env, rng, next_seq(), nc=True), valid=0)
            for lane in range(3)
        }
        for lane in range(3):
            fields[f"bypass_{lane}_s0req"] = BypassS0ReqPayload(
                valid=0,
                bits_lqIdx_flag=rng.randrange(2),
                bits_lqIdx_value=rng.randrange(128),
                bits_isNCReplay=rng.randrange(2),
                bits_isMMIOReplay=rng.randrange(2),
            )
        fields["uncache_id_resp"] = UncacheIdRespPayload(
            valid=0, bits_mid=rng.randrange(16), bits_sid=rng.randrange(16)
        )
        fields["uncache_resp"] = UncacheRespPayload(
            valid=0,
            bits_data=rng.getrandbits(64),
            bits_id=rng.randrange(16),
            bits_error=rng.randrange(2),
            bits_nderr=rng.randrange(2),
        )
        fields["redirect"] = RedirectPayload(
            valid=0,
            bits_level=rng.randrange(2),
            bits_robIdx_flag=rng.randrange(2),
            bits_robIdx_value=rng.randrange(256),
            bits_robIdx_isFormer=rng.randrange(2),
        )
        fields["uncache_req_ready"] = rng.randrange(2)
        snaps = list(await env.apply(InputCycle(**fields)))
        for _ in range(2):
            snaps.extend(await env.advance(uncache_req_ready=rng.randrange(2)))
        for snap in snaps:
            _assert_idle(snap.as_dict())
        assert env.checker.unexpected_events == []
        # valid=1 nonmatching bypass payload with no Out-valid entry
        lane = rng.randrange(3)
        payload = BypassS0ReqPayload(
            valid=1,
            bits_lqIdx_flag=rng.randrange(2),
            bits_lqIdx_value=rng.randrange(128),
            bits_isNCReplay=rng.randrange(2),
            bits_isMMIOReplay=rng.randrange(2),
        )
        snaps = list(await env.apply(InputCycle(**{f"bypass_{lane}_s0req": payload})))
        for _ in range(3):
            snaps.extend(await env.advance())
        for snap in snaps:
            _assert_idle(snap.as_dict())
        assert env.checker.unexpected_events == []

    await _finish_check(env, completed)


# ---------------------------------------------------------------------------
# 2) Random filtered inputs, redirect coverage and bypass mismatch payloads
# ---------------------------------------------------------------------------

async def _drive_filtered_raw(env, payload, *, observe=3):
    snaps = list(await env.apply(InputCycle(req_0=payload, uncache_req_ready=1)))
    for _ in range(observe):
        snaps.extend(await env.advance(uncache_req_ready=1))
    for snap in snaps:
        _assert_idle(snap.as_dict())
    assert env.checker.unexpected_events == []
    return snaps


@pytest.mark.random
@pytest.mark.scenario(
    "FILTER-EXCEPTION",
    "FILTER-REDIRECT-NOW",
    "FILTER-MIXED-COMPRESS",
    "BYP-MATCH-TYPE",
    "BYP-NONMATCH-NOSIDE",
)
async def test_random_filtered_redirect_and_bypass_mismatch(env):
    await env.reset()
    rng = random.Random(0x51A7E002)
    seq = 0
    completed = 0

    def next_seq():
        nonlocal seq
        seq += 1
        return seq

    # Random exception-bit subsets (1..4 bits), random legal companion fields.
    for _ in range(8):
        bits = rng.sample(REQ_EXCEPTION_FIELDS, rng.randint(1, 4))
        base = _make_random_request(env, rng, next_seq(), nc=True)
        await _drive_filtered_raw(env, replace(base, **{bit: 1 for bit in bits}))
    assert env.checker.ledger.counts().outstanding == 0

    # Random need_rep filter and attribute filter payloads.
    for _ in range(2):
        base = _make_random_request(env, rng, next_seq(), nc=True)
        await _drive_filtered_raw(
            env, replace(base, bits_rep_info_need_rep=1, bits_rep_info_cause_0=0)
        )
        base = _make_random_request(env, rng, next_seq(), nc=True)
        await _drive_filtered_raw(
            env, replace(base, bits_nc=0, bits_mmio=0, bits_memBackTypeMM=0)
        )

    # Random current-cycle redirect cover/non-cover decisions.
    for trial in range(6):
        req = _make_random_request(env, rng, next_seq(), nc=True)
        if trial % 4 == 0:
            redir = env.minimal_redirect(
                rob_idx_value=req.bits_uop_robIdx_value,
                rob_idx_flag=req.bits_uop_robIdx_flag,
                rob_idx_is_former=req.bits_uop_robIdx_isFormer,
                level=1,
            )
        elif trial % 4 == 1:
            redir = env.minimal_redirect(
                rob_idx_value=req.bits_uop_robIdx_value,
                rob_idx_flag=req.bits_uop_robIdx_flag,
                rob_idx_is_former=req.bits_uop_robIdx_isFormer,
                level=0,
            )
        else:
            redir = env.minimal_redirect(
                rob_idx_value=rng.randrange(256),
                rob_idx_flag=rng.randrange(2),
                rob_idx_is_former=rng.randrange(2),
                level=1,
            )
        covers = _redirect_covers(redir, req)
        if covers:
            snaps = list(
                await env.apply(InputCycle(req_0=req, redirect=redir, uncache_req_ready=1))
            )
            for _ in range(3):
                snaps.extend(await env.advance(uncache_req_ready=1))
            for snap in snaps:
                _assert_idle(snap.as_dict())
            assert env.checker.unexpected_events == []
        else:
            offers = _Offers(env)
            uid = offers.add(0, req)
            await offers.drive(
                InputCycle(req_0=req, redirect=redir, uncache_req_ready=0)
            )
            for _ in range(2):
                await env.advance(uncache_req_ready=0)
            acc = await env.accept_request(uid, timeout_cycles=80)
            _assert_accepted(acc, req)
            await _complete_entry(
                env, uid, acc, req,
                sid=rng.randrange(16), data=rng.getrandbits(64),
                error=rng.randrange(2), nderr=rng.randrange(2), lane=rng.randrange(3),
            )
            completed += 1

    # Random mixed 3-lane cycles: legal, filtered and redirect-covered lanes.
    for cycle_idx in range(3):
        raw = {}
        window_base = rng.choice([0x10, 0x60, 0xB0, 0xE8, 0xF8, 0x100])
        offsets = rng.sample(range(0, 16), 3)
        for lane in range(3):
            kind = rng.choice(["legal", "legal", "exception", "needrep", "attr"])
            ptr = (window_base + offsets[lane]) & 0x1FF
            req = _make_random_request(
                env, rng, next_seq(), nc=True,
                rob_flag=(ptr >> 8) & 1, rob_value=ptr & 0xFF,
            )
            if kind == "exception":
                bits = rng.sample(REQ_EXCEPTION_FIELDS, rng.randint(1, 3))
                raw[lane] = replace(req, **{bit: 1 for bit in bits})
            elif kind == "needrep":
                raw[lane] = replace(
                    req, bits_rep_info_need_rep=1, bits_rep_info_cause_0=0
                )
            elif kind == "attr":
                raw[lane] = replace(
                    req, bits_nc=0, bits_mmio=0, bits_memBackTypeMM=0
                )
            else:
                raw[lane] = req
        redir = None
        if cycle_idx % 2 == 0:
            target = rng.randrange(3)
            if rng.randrange(2) == 0:
                redir = env.minimal_redirect(
                    rob_idx_value=raw[target].bits_uop_robIdx_value,
                    rob_idx_flag=raw[target].bits_uop_robIdx_flag,
                    rob_idx_is_former=raw[target].bits_uop_robIdx_isFormer,
                    level=1,
                )
            else:
                redir = env.minimal_redirect(
                    rob_idx_value=rng.randrange(256),
                    rob_idx_flag=rng.randrange(2),
                    rob_idx_is_former=rng.randrange(2),
                    level=1,
                )

        def filtered(req):
            if any(getattr(req, field) for field in REQ_EXCEPTION_FIELDS):
                return True
            if req.bits_rep_info_need_rep and not req.bits_rep_info_cause_0:
                return True
            if not req.bits_nc and not req.bits_mmio:
                return True
            if redir is not None and _redirect_covers(redir, req):
                return True
            return False

        admitted = {lane: raw[lane] for lane in range(3) if not filtered(raw[lane])}
        offers = _Offers(env)
        uids = {lane: offers.add(lane, req) for lane, req in admitted.items()}
        fields = {f"req_{lane}": raw[lane] for lane in range(3)}
        if redir is not None:
            fields["redirect"] = redir
        if not admitted:
            fields["uncache_req_ready"] = 1
            snaps = list(await env.apply(InputCycle(**fields)))
            for _ in range(4):
                snaps.extend(await env.advance(uncache_req_ready=1))
            for snap in snaps:
                _assert_idle(snap.as_dict())
            assert env.checker.unexpected_events == []
            continue
        fields["uncache_req_ready"] = 0
        await offers.drive(InputCycle(**fields))
        for _ in range(2):
            await env.advance(uncache_req_ready=0)
        handshakes = []
        trace = []
        for _ in range(120):
            snaps = await env.advance(uncache_req_ready=1)
            plain = snaps[-1].as_dict()
            ur = plain.get("uncache_req")
            if isinstance(ur, dict):
                trace.append((snaps[-1].tick, ur.get("valid"), ur.get("bits_addr"), ur.get("bits_id")))
            if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
                handshakes.append(ur["bits_addr"])
            if all(
                env.checker.requests[uid].state in ("accepted", "responded", "consumed", "completed")
                for uid in uids.values()
            ):
                break
        ordered = _age_order([(admitted[lane], lane) for lane in admitted])
        expected_addrs = [req.bits_paddr for req, _lane in ordered]
        assert handshakes == expected_addrs, (
            f"mixed cycle {cycle_idx}: handshakes {handshakes} != {expected_addrs}; "
            f"admitted={[(l, r.bits_paddr, r.bits_uop_robIdx_flag, r.bits_uop_robIdx_value, r.bits_uop_robIdx_isFormer) for l, r in admitted.items()]}; "
            f"raw={[(l, r.valid, r.bits_nc, r.bits_mmio, r.bits_rep_info_need_rep, r.bits_uop_robIdx_flag, r.bits_uop_robIdx_value, r.bits_uop_robIdx_isFormer, r.bits_uop_exceptionVec_3, r.bits_uop_exceptionVec_4, r.bits_uop_exceptionVec_5) for l, r in raw.items()]}; "
            f"redir={None if redir is None else (redir.bits_level, redir.bits_robIdx_flag, redir.bits_robIdx_value, redir.bits_robIdx_isFormer)}; "
            f"trace={trace[:20]}"
        )
        accepted = {}
        for lane, req in admitted.items():
            acc = await env.accept_request(uids[lane], timeout_cycles=80)
            _assert_accepted(acc, req)
            accepted[lane] = acc
        for lane in list(admitted):
            await _complete_entry(
                env, uids[lane], accepted[lane], admitted[lane],
                sid=rng.randrange(16), data=rng.getrandbits(64),
                error=rng.randrange(2), nderr=rng.randrange(2), lane=rng.randrange(3),
            )
            completed += 1

    # Random nonmatching bypass payloads against a real Out-valid entry.
    req = _make_random_request(env, rng, next_seq(), nc=True)
    ticket = await env.offer_request(req)
    acc = await env.accept_request(ticket.uid, timeout_cycles=80)
    _assert_accepted(acc, req)
    sid = rng.randrange(16)
    data = rng.getrandbits(64)
    await env.bind_sid(acc.mid, sid)
    await env.return_response(sid, data=data, error=0, nderr=0)
    wake = await env.await_wakeup(ticket.uid, timeout_cycles=80)
    assert (wake.flag, wake.value) == (
        req.bits_uop_lqIdx_flag, req.bits_uop_lqIdx_value,
    )
    for attempt in range(4):
        lane = rng.randrange(3)
        mode = attempt % 4
        if mode == 0:
            payload = BypassS0ReqPayload(
                valid=0,
                bits_lqIdx_flag=rng.randrange(2),
                bits_lqIdx_value=rng.randrange(128),
                bits_isNCReplay=rng.randrange(2),
                bits_isMMIOReplay=rng.randrange(2),
            )
        elif mode == 1:
            payload = BypassS0ReqPayload(
                valid=1,
                bits_lqIdx_flag=req.bits_uop_lqIdx_flag,
                bits_lqIdx_value=req.bits_uop_lqIdx_value,
                bits_isNCReplay=0,
                bits_isMMIOReplay=1,
            )
        elif mode == 2:
            payload = BypassS0ReqPayload(
                valid=1,
                bits_lqIdx_flag=1 - req.bits_uop_lqIdx_flag,
                bits_lqIdx_value=req.bits_uop_lqIdx_value,
                bits_isNCReplay=1,
                bits_isMMIOReplay=0,
            )
        else:
            payload = BypassS0ReqPayload(
                valid=1,
                bits_lqIdx_flag=req.bits_uop_lqIdx_flag,
                bits_lqIdx_value=(req.bits_uop_lqIdx_value + 1 + rng.randrange(127)) % 128,
                bits_isNCReplay=1,
                bits_isMMIOReplay=0,
            )
        snaps = list(
            await env.apply(InputCycle(**{f"bypass_{lane}_s0req": payload}, uncache_req_ready=0))
        )
        for _ in range(3):
            snaps.extend(await env.advance(uncache_req_ready=0))
        for snap in snaps:
            plain = snap.as_dict()
            for l in range(3):
                assert plain[f"bypass_{l}_s1resp"]["valid"] == 0
                assert plain[f"bypass_{l}_s2resp"]["valid"] == 0
        assert env.checker.requests[ticket.uid].state == "responded"
        assert not _exception_events(env, ticket.uid)
    outcome = await env.consume(ticket.uid, lane=rng.randrange(3), timeout_cycles=80)
    expected_out = expected_bypass_fields(req, data=data, error=0, nderr=0)
    assert outcome.paddr == expected_out["s1_paddr"]
    assert outcome.data == expected_out["s2_data"]
    assert outcome.nderr == 0 and outcome.derr == 0
    await env.complete(ticket.uid, timeout_cycles=80)
    _check_exception(env, ticket.uid, req, 0, 0)
    completed += 1

    await _finish_check(env, completed)


# ---------------------------------------------------------------------------
# 3) Random capacity, rollback and multi-round reuse
# ---------------------------------------------------------------------------

@pytest.mark.random
@pytest.mark.scenario(
    "ALLOC-FILL16",
    "ALLOC-COMPRESS-123",
    "ALLOC-FREE-REUSE",
    "CAP-REMAIN-012",
    "CAP-MULTI-ROUND",
    "RB-OLDEST-IDENTITY",
    "RB-MULTI-REUSE",
)
async def test_random_capacity_and_rollback(env):
    await env.reset()
    rng = random.Random(0x51A7E003)
    seq = 0
    completed = 0
    rob_pool = list(range(256))
    rng.shuffle(rob_pool)

    def next_req():
        nonlocal seq
        seq += 1
        rob_val = rob_pool.pop()
        return _make_random_request(
            env, rng, seq, nc=True, rob_flag=0, rob_former=0, rob_value=rob_val
        )

    active = {}

    async def fill_to(target):
        while len(active) < target:
            need = target - len(active)
            n = min(rng.randint(1, 3), need)
            batch = [next_req() for _ in range(n)]
            tickets = await env.offer_requests(batch, start_lane=0, uncache_req_ready=1)
            for ticket in tickets:
                acc = await env.accept_request(ticket.uid, timeout_cycles=150)
                _assert_accepted(acc, ticket.request)
                active[ticket.uid] = (ticket, acc)

    async def release_one():
        nonlocal completed
        uid = rng.choice(list(active.keys()))
        ticket, acc = active.pop(uid)
        await _complete_entry(
            env, uid, acc, ticket.request,
            sid=rng.randrange(16), data=rng.getrandbits(64),
            error=rng.randrange(2), nderr=rng.randrange(2), lane=rng.randrange(3),
        )
        completed += 1

    async def probe(batch):
        free = 16 - len(active)
        assert free >= 0
        ordered = sorted(batch, key=lambda req: req.bits_uop_robIdx_value)
        accept_n = min(len(batch), free)
        exp_acc = ordered[:accept_n]
        exp_rej = ordered[accept_n:]
        tickets = await env.offer_requests(batch, start_lane=0, uncache_req_ready=0)
        snaps = []
        for _ in range(8):
            snaps.extend(await env.advance(uncache_req_ready=0))
        rollbacks = _rollback_events(snaps)
        if exp_rej:
            assert len(rollbacks) == 1, (
                f"expected one rollback for {[r.bits_paddr for r in exp_rej]}, got {rollbacks}"
            )
            _assert_rollback_matches(rollbacks[0][1], exp_rej[0])
        else:
            assert rollbacks == [], f"unexpected rollback {rollbacks}"
        acc_paddrs = {req.bits_paddr for req in exp_acc}
        rej_paddrs = {req.bits_paddr for req in exp_rej}
        for snap in snaps:
            plain = snap.as_dict()
            ur = plain.get("uncache_req")
            if isinstance(ur, dict) and ur.get("valid") == 1:
                assert ur["bits_addr"] in acc_paddrs, (
                    f"rejected/unknown request handshook: {ur}"
                )
        for ticket in tickets:
            if ticket.request.bits_paddr in rej_paddrs:
                life = env.checker.requests[ticket.uid]
                assert life.state == "offered"
                env.checker.ledger.cancel(ticket.uid)
                life.state = "cancelled"
                life.cancelled_tick = snaps[-1].tick
        for ticket in tickets:
            if ticket.request.bits_paddr in acc_paddrs:
                acc = await env.accept_request(ticket.uid, timeout_cycles=150)
                _assert_accepted(acc, ticket.request)
                active[ticket.uid] = (ticket, acc)

    for round_index in range(2):
        await fill_to(16)
        await env.advance(uncache_req_ready=0, cycles=2)
        await probe([next_req() for _ in range(rng.randint(1, 3))])
        await release_one()
        await env.advance(uncache_req_ready=0, cycles=2)
        await probe([next_req() for _ in range(rng.randint(1, 3))])
        await release_one()
        await release_one()
        await env.advance(uncache_req_ready=0, cycles=2)
        await probe([next_req() for _ in range(3)])
        while active:
            await release_one()
        await env.advance(uncache_req_ready=0, cycles=2)
        assert env.checker.ledger.counts().outstanding == 0

    await _finish_check(env, completed)


# ---------------------------------------------------------------------------
# 4) Random NC two-level RR waiter sets
# ---------------------------------------------------------------------------

class _TwoLevelRRModel:
    """Independent two-level round-robin model from design spec LQU-ARB."""

    def __init__(self):
        self.sel_low = False
        self.state = {
            "low": {"pending": [False] * 8, "grant": [False] * 8},
            "high": {"pending": [False] * 8, "grant": [False] * 8},
        }

    @staticmethod
    def _fast_choose(state, valids):
        mask = [state["grant"][i] and state["pending"][i] for i in range(8)]
        rr_idx = next((i for i in range(8) if mask[i]), None)
        if rr_idx is not None and valids[rr_idx]:
            return rr_idx
        return next((i for i in range(8) if valids[i]), None)

    @staticmethod
    def _fast_update(state, valids, chosen):
        state["pending"] = [valids[i] and i != chosen for i in range(8)]
        state["grant"] = [i > chosen for i in range(8)]

    def accept(self, valid_indices):
        valid_indices = set(valid_indices)
        low_valid = [i in valid_indices for i in range(8)]
        high_valid = [(i + 8) in valid_indices for i in range(8)]
        low_v = any(low_valid)
        high_v = any(high_valid)
        if not (low_v or high_v):
            return None
        final_sel_low = (low_v and high_v and self.sel_low) or (low_v and not high_v)
        if final_sel_low:
            local = self._fast_choose(self.state["low"], low_valid)
            chosen = local
            self._fast_update(self.state["low"], low_valid, local)
            self.sel_low = not high_v
        else:
            local = self._fast_choose(self.state["high"], high_valid)
            chosen = local + 8
            self._fast_update(self.state["high"], high_valid, local)
            self.sel_low = low_v
        return chosen

    def predict(self, first_index, subsequently_available):
        seq = [self.accept({first_index})]
        remaining = set(subsequently_available)
        while remaining:
            chosen = self.accept(remaining)
            seq.append(chosen)
            remaining.discard(chosen)
        return seq


async def _capture_pipeline_request(env, *, expected_req=None, timeout=40):
    visible = None
    for _ in range(timeout):
        snaps = await env.advance(uncache_req_ready=0)
        plain = snaps[-1].as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            visible = dict(ur)
            break
    assert visible is not None, "request was not captured into the output pipeline register"
    if expected_req is not None:
        expected = expected_uncache_req_fields(expected_req)
        for field, value in expected.items():
            assert visible[field] == value, (
                f"captured {field}: observed {visible[field]!r}, expected {value!r}"
            )
    return visible


@pytest.mark.random
@pytest.mark.scenario("ARB-NC-RR", "ARB-REQ-FIELDS")
async def test_random_nc_rr_waiter_sets(env):
    await env.reset()
    rng = random.Random(0x51A7E004)
    seq = 0
    completed = 0

    def next_req():
        nonlocal seq
        seq += 1
        return _make_random_request(
            env, rng, seq, nc=True,
            rob_flag=0, rob_former=0, rob_value=(seq * 7) & 0xFF,
        )

    for round_index in range(2):
        holder_req = next_req()
        holder_ticket = await env.offer_request(holder_req, uncache_req_ready=0)
        holder_payload = await _capture_pipeline_request(env, expected_req=holder_req)
        holder_mid = holder_payload["bits_id"]
        waiter_count = 9 + rng.randrange(2)
        waiters = []
        remaining = waiter_count
        while remaining > 0:
            n = min(rng.randint(1, 3), remaining)
            reqs = [next_req() for _ in range(n)]
            waiters.extend(await env.offer_requests(reqs, start_lane=0, uncache_req_ready=0))
            remaining -= n
        await env.advance(uncache_req_ready=0, cycles=rng.randint(1, 3))
        tickets = [holder_ticket] + waiters
        for ticket in tickets:
            assert env.checker.requests[ticket.uid].state == "offered"
        handshakes = []
        for _ in range(200):
            snaps = await env.advance(uncache_req_ready=1)
            plain = snaps[-1].as_dict()
            ur = plain.get("uncache_req")
            if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
                handshakes.append(
                    {
                        "mid": ur["bits_id"],
                        "rob": ur["bits_robIdx_value"],
                        "addr": ur["bits_addr"],
                    }
                )
            if all(
                env.checker.requests[ticket.uid].state in ("accepted", "responded", "consumed", "completed")
                for ticket in tickets
            ):
                break
        assert len(handshakes) == len(tickets)
        observed_mids = [h["mid"] for h in handshakes]
        assert observed_mids[0] == holder_mid
        assert len(set(observed_mids)) == len(tickets)
        offered_ids = {
            (t.request.bits_uop_robIdx_value, t.request.bits_paddr) for t in tickets
        }
        observed_ids = {(h["rob"], h["addr"]) for h in handshakes}
        assert observed_ids == offered_ids
        waiter_mids = set(observed_mids[1:])
        model = _TwoLevelRRModel()
        predicted = model.predict(holder_mid, waiter_mids)
        assert observed_mids == predicted, (
            f"round {round_index}: RR mismatch observed {observed_mids}, predicted {predicted}"
        )
        assert predicted != sorted(predicted)
        assert any(mid < 8 for mid in waiter_mids) and any(mid >= 8 for mid in waiter_mids)
        accepted = {}
        for ticket in tickets:
            acc = await env.accept_request(ticket.uid, timeout_cycles=120)
            _assert_accepted(acc, ticket.request)
            accepted[ticket.uid] = acc
        for ticket in tickets:
            await _complete_entry(
                env, ticket.uid, accepted[ticket.uid], ticket.request,
                sid=rng.randrange(16), data=rng.getrandbits(64),
                error=rng.randrange(2), nderr=rng.randrange(2), lane=rng.randrange(3),
            )
            completed += 1
        await env.advance(uncache_req_ready=0, cycles=2)

    await _finish_check(env, completed)


# ---------------------------------------------------------------------------
# 5) Random multi-entry wakeup order (shared sid merge)
# ---------------------------------------------------------------------------

@pytest.mark.random
@pytest.mark.scenario(
    "WAKE-MMIO-MULTI",
    "WAKE-NC-MULTI",
    "ID-RESP-MERGE",
    "BYP-RESP-FIELDS",
    "BYP-ERROR-DOMAIN",
)
async def test_random_wake_multi_shared_sid(env):
    await env.reset()
    rng = random.Random(0x51A7E005)
    seq = 0
    completed = 0

    def next_req(kind):
        nonlocal seq
        seq += 1
        if kind == "mmio":
            return _make_random_request(
                env, rng, seq, nc=False, mmio=True,
                rob_flag=0, rob_former=0, rob_value=rng.randrange(0xFE),
            )
        return _make_random_request(env, rng, seq, nc=True)

    env.set_rob_pending(flag=0, value=0xFF, is_former=0)
    for kind in ("mmio", "nc"):
        for _ in range(2):
            count = rng.randint(2, 3)
            entries = []
            for _ in range(count):
                req = next_req(kind)
                ticket = await env.offer_request(req)
                acc = await env.accept_request(ticket.uid, timeout_cycles=120)
                _assert_accepted(acc, req)
                entries.append({"uid": ticket.uid, "acc": acc, "req": req})
            entries.sort(key=lambda entry: entry["acc"].mid)
            shared_sid = rng.randrange(16)
            for entry in entries:
                binding = await env.bind_sid(entry["acc"].mid, shared_sid)
                assert binding.mid == entry["acc"].mid and binding.sid == shared_sid
            data = rng.getrandbits(64)
            error = rng.randrange(2)
            nderr = rng.randrange(2)
            await env.return_response(shared_sid, data=data, error=error, nderr=nderr)
            responded_tick = env.last_snapshot.tick
            snaps = []
            for _ in range(8):
                snaps.extend(await env.advance(uncache_req_ready=0))
            wake_events = []
            other_kind = "nc" if kind == "mmio" else "mmio"
            for snap in snaps:
                plain = snap.as_dict()
                wake = plain.get(f"{kind}_wakeup")
                other = plain.get(f"{other_kind}_wakeup")
                assert other["valid"] == 0
                if isinstance(wake, dict) and wake.get("valid") == 1:
                    wake_events.append((snap.tick, wake["bits_flag"], wake["bits_value"]))
            expected_ids = [
                (entry["req"].bits_uop_lqIdx_flag, entry["req"].bits_uop_lqIdx_value)
                for entry in entries
            ]
            observed_ids = [(flag, value) for _tick, flag, value in wake_events]
            assert observed_ids == expected_ids, (
                f"{kind} wakeup order {observed_ids} != {expected_ids}"
            )
            ticks = [tick for tick, _flag, _value in wake_events]
            assert all(tick > responded_tick for tick in ticks)
            assert len(set(ticks)) == len(ticks)
            for entry in entries:
                assert env.checker.requests[entry["uid"]].state == "responded"
            for _ in range(3):
                quiet = await env.advance(uncache_req_ready=0)
                for snap in quiet:
                    assert snap.as_dict()[f"{kind}_wakeup"]["valid"] == 0
            for entry in entries:
                lane = rng.randrange(3)
                outcome = await env.consume(entry["uid"], lane=lane, timeout_cycles=120)
                expected_out = expected_bypass_fields(
                    entry["req"], data=data, error=error, nderr=nderr
                )
                assert outcome.paddr == expected_out["s1_paddr"]
                assert outcome.data == expected_out["s2_data"]
                assert outcome.nderr == expected_out["s2_nderr"]
                assert outcome.derr == expected_out["s2_derr"]
                await env.complete(entry["uid"], timeout_cycles=120)
                _check_exception(env, entry["uid"], entry["req"], error, nderr)
                completed += 1
            await env.advance(uncache_req_ready=0, cycles=2)

    await _finish_check(env, completed)


# ---------------------------------------------------------------------------
# 6) Random same-cycle multi-entry exception priority
# ---------------------------------------------------------------------------

def _bypass_payload_for(req):
    return BypassS0ReqPayload(
        valid=1,
        bits_lqIdx_flag=req.bits_uop_lqIdx_flag,
        bits_lqIdx_value=req.bits_uop_lqIdx_value,
        bits_isNCReplay=req.bits_nc,
        bits_isMMIOReplay=req.bits_mmio,
    )


async def _drive_bypass_batch(env, *, payloads, pending, observe=5):
    for uid, lane, req, data, error, nderr in pending:
        env.checker.register_bypass(
            uid, lane, req, data=data, error=error, nderr=nderr
        )
    kwargs = {}
    for lane, payload in payloads.items():
        kwargs[f"bypass_{lane}_s0req"] = payload
    if getattr(env, "_rob_pending", None) is not None:
        kwargs["rob_pending"] = env._rob_pending
    kwargs.setdefault("uncache_req_ready", 0)
    snaps = list(await env.apply(InputCycle(**kwargs)))
    for _ in range(observe):
        snaps.extend(await env.advance(uncache_req_ready=0))
    outcomes = {}
    for uid, lane, req, data, error, nderr in pending:
        pend = env.checker.finish_bypass(lane)
        expected = expected_bypass_fields(req, data=data, error=error, nderr=nderr)
        assert pend["s1_seen"], f"lane {lane} uid {uid}: missing bypass s1 response"
        assert pend["s2_seen"], f"lane {lane} uid {uid}: missing bypass s2 response"
        assert pend["s1_tick"] <= pend["s2_tick"]
        assert pend["paddr"] == expected["s1_paddr"]
        assert pend["data"] == expected["s2_data"]
        assert pend["nderr"] == expected["s2_nderr"]
        assert pend["derr"] == expected["s2_derr"]
        assert pend["uid"] == uid
        outcomes[lane] = pend
    return outcomes, snaps


def _exc_events_in(snapshots):
    out = []
    for snap in snapshots:
        plain = snap.as_dict()
        ev = plain.get("exception_info")
        if isinstance(ev, dict) and ev.get("valid") == 1:
            out.append((snap.tick, dict(ev)))
    return out


def _close_unreported(env, entry):
    uid = entry["uid"]
    life = env.checker.requests[uid]
    assert life.state == "consumed"
    assert life.exception_tick is None
    env.checker.ledger.complete(uid)
    life.state = "completed"
    life.completed_tick = life.consumed_tick
    if life.mid is not None:
        env.checker.agent.release_mid(life.mid, tick=life.completed_tick)


@pytest.mark.random
@pytest.mark.scenario(
    "EXC-MULTI-PRIORITY",
    "EXC-META",
    "EXC-VECTOR-10BITS",
    "BYP-RESP-FIELDS",
    "BYP-ERROR-DOMAIN",
)
async def test_random_exception_priority(env):
    await env.reset()
    rng = random.Random(0x51A7E006)
    seq = 0
    completed = 0

    def next_req():
        nonlocal seq
        seq += 1
        return _make_random_request(
            env, rng, seq, nc=True,
            rob_flag=rng.randrange(2), rob_former=rng.randrange(2), rob_value=seq & 0xFF,
        )

    for count in (2, 3):
        entries = []
        for _ in range(count):
            req = next_req()
            ticket = await env.offer_request(req)
            acc = await env.accept_request(ticket.uid, timeout_cycles=120)
            _assert_accepted(acc, req)
            entries.append({"uid": ticket.uid, "acc": acc, "req": req})
        entries.sort(key=lambda entry: entry["acc"].mid)
        for idx, entry in enumerate(entries):
            sid = entry["acc"].mid
            binding = await env.bind_sid(entry["acc"].mid, sid)
            assert binding.mid == entry["acc"].mid and binding.sid == sid
            if idx == 0:
                error, nderr = 0, 0
            else:
                error, nderr = rng.randrange(2), rng.randrange(2)
            data = rng.getrandbits(64)
            await env.return_response(sid, data=data, error=error, nderr=nderr)
            wake = await env.await_wakeup(entry["uid"], timeout_cycles=120)
            assert (wake.flag, wake.value) == (
                entry["req"].bits_uop_lqIdx_flag,
                entry["req"].bits_uop_lqIdx_value,
            )
            entry.update(sid=sid, data=data, error=error, nderr=nderr)
        lanes = list(range(3))
        rng.shuffle(lanes)
        assigned = list(zip(lanes[:count], entries))
        payloads = {lane: _bypass_payload_for(entry["req"]) for lane, entry in assigned}
        pending = [
            (entry["uid"], lane, entry["req"], entry["data"], entry["error"], entry["nderr"])
            for lane, entry in assigned
        ]
        outcomes, snaps = await _drive_bypass_batch(
            env, payloads=payloads, pending=pending, observe=5
        )
        assert set(outcomes) == set(payloads.keys())
        evs = _exc_events_in(snaps)
        assert len(evs) == 1, f"expected one priority exceptionInfo, got {evs}"
        low = entries[0]
        payload = evs[0][1]
        expected_low, unverified_low = env.oracle.expected_exception_for_response(
            low["req"], error=low["error"], nderr=low["nderr"]
        )
        for field, value in expected_low.items():
            assert payload[field] == value, (
                f"priority exceptionInfo {field}: {payload[field]!r} != {value!r}"
            )
        assert payload["bits_robIdx_value"] == low["req"].bits_uop_robIdx_value
        assert payload["bits_vaddr"] == low["req"].bits_fullva
        assert payload["bits_gpaddr"] == low["req"].bits_gpaddr
        assert unverified_low == ()
        for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
            assert payload[f"bits_exceptionVec_{bit}"] == 0
        for high in entries[1:]:
            expected_high = expected_exception_fields(high["req"])
            assert payload["bits_robIdx_value"] != expected_high["bits_robIdx_value"]
            assert not _exception_events(env, high["uid"])
        await env.complete(low["uid"], timeout_cycles=120)
        later = []
        for _ in range(6):
            later.extend(await env.advance(uncache_req_ready=0))
        assert _exc_events_in(later) == []
        for high in entries[1:]:
            _close_unreported(env, high)
        completed += count

    await _finish_check(env, completed)
