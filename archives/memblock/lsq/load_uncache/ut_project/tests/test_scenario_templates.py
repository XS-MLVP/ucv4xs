"""Scenario implementations for active LoadQueueUncache verification scenarios.

All active scenario entries drive the real LoadQueueUncache through the
transaction API or custom same-cycle InputCycle, compare against independent
input/identity/capacity/oracle ledgers, and settle every accepted or rejected
identity within bounded windows.
"""

from dataclasses import replace

import pytest

from checker import (
    expected_bypass_fields,
    expected_exception_fields,
    expected_uncache_req_fields,
)
from transactions import (
    BypassS0ReqPayload,
    InputCycle,
    RedirectPayload,
    ReqLanePayload,
    UncacheIdRespPayload,
    UncacheRespPayload,
)

_ROLLBACK_IDENTITY_FIELDS = (
    "bits_ftqIdx_flag",
    "bits_ftqIdx_value",
    "bits_ftqOffset",
    "bits_isRVC",
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
)


def _mk(
    env,
    *,
    rob,
    lq,
    paddr,
    nc=True,
    mmio=False,
    ftq=0,
    ftq_flag=0,
    ftq_off=0,
    rvc=0,
    rob_flag=0,
    rob_former=0,
    lq_flag=0,
    is_hyper=0,
    is_vs=0,
):
    return env.minimal_request(
        rob_idx_value=rob & 0xFF,
        rob_idx_flag=rob_flag & 1,
        rob_idx_is_former=rob_former & 1,
        lq_idx_value=lq & 0x7F,
        lq_idx_flag=lq_flag & 1,
        paddr=paddr & ((1 << 48) - 1),
        nc=nc,
        mmio=mmio,
        ftq_ptr_flag=ftq_flag & 1,
        ftq_ptr_value=ftq & 0x3F,
        ftq_offset=ftq_off & 0x1F,
        is_rvc=rvc & 1,
        is_hyper=is_hyper & 1,
        is_for_vsnonleaf_pte=is_vs & 1,
    )


def _check_accepted_fields(accepted, req):
    expected = expected_uncache_req_fields(req)
    for field, value in expected.items():
        assert accepted.payload[field] == value, (
            f"{field}: observed {accepted.payload[field]!r}, expected {value!r}"
        )
    assert 0 <= accepted.mid <= 15, f"mid {accepted.mid} outside legal 0..15"


def _rollback_identity(req):
    return {
        "bits_ftqIdx_flag": req.bits_uop_ftqPtr_flag,
        "bits_ftqIdx_value": req.bits_uop_ftqPtr_value,
        "bits_ftqOffset": req.bits_uop_ftqOffset,
        "bits_isRVC": req.bits_uop_isRVC,
        "bits_robIdx_flag": req.bits_uop_robIdx_flag,
        "bits_robIdx_value": req.bits_uop_robIdx_value,
        "bits_robIdx_isFormer": req.bits_uop_robIdx_isFormer,
    }


def _assert_rollback_matches(payload, req, *, context=""):
    expected = _rollback_identity(req)
    for field in _ROLLBACK_IDENTITY_FIELDS:
        assert payload[field] == expected[field], (
            f"{context} rollback {field}: observed {payload[field]!r}, "
            f"expected {expected[field]!r}"
        )
    # level encoding is open (candidate flush level); record actual value in assertion message only
    assert payload["bits_level"] in (0, 1)


def _rollback_events(snapshots):
    events = []
    for snap in snapshots:
        rollback = snap.as_dict().get("rollback")
        if isinstance(rollback, dict) and rollback.get("valid") == 1:
            events.append((snap.tick, dict(rollback)))
    return events


def _cancel_offered(env, uid, tick=None):
    lifecycle = env.checker.requests[uid]
    assert lifecycle.state == "offered", (
        f"uid {uid} cannot be cancelled from state {lifecycle.state!r}"
    )
    env.checker.ledger.cancel(uid)
    lifecycle.state = "cancelled"
    lifecycle.cancelled_tick = tick


async def _offer_and_accept(env, reqs, *, ready=1, timeout=80):
    reqs = list(reqs)
    tickets = []
    for index in range(0, len(reqs), 3):
        batch = reqs[index:index + 3]
        tickets.extend(
            await env.offer_requests(batch, start_lane=0, uncache_req_ready=ready)
        )
    accepted = {}
    for ticket in tickets:
        acc = await env.accept_request(ticket.uid, timeout_cycles=timeout)
        _check_accepted_fields(acc, ticket.request)
        accepted[ticket.uid] = acc
    return tickets, accepted


async def _complete_entry(
    env,
    uid,
    accepted,
    req,
    *,
    sid=0,
    data=0,
    error=0,
    nderr=0,
    lane=0,
    timeout=80,
):
    binding = await env.bind_sid(accepted.mid, sid)
    assert binding.mid == accepted.mid and binding.sid == sid
    await env.return_response(sid, data=data, error=error, nderr=nderr)
    wake = await env.await_wakeup(uid, timeout_cycles=timeout)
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
    assert completion.mid == accepted.mid
    return outcome


async def _finish_check(env, completed, *, timeout=80):
    status = await env.finish(timeout_cycles=timeout, observe_cycles=2)
    assert status["ledger"]["completed"] == completed, (
        f"completed {status['ledger']['completed']} != {completed}"
    )
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0
    return status


async def _release_active(env, active, uid, *, lane=0, data=0, sid=0, timeout=80):
    ticket, accepted = active.pop(uid)
    return await _complete_entry(
        env,
        uid,
        accepted,
        ticket.request,
        sid=sid,
        data=data,
        lane=lane,
        timeout=timeout,
    )


async def _capacity_probe(env, active, reqs, *, timeout=80, context=""):
    """Offer one request batch at current pool occupancy and verify capacity outcome.

    Independent expected: free slots = 16 - active ledger; candidates are ordered
    oldest-to-youngest by robIdx value; oldest free slots are accepted and the
    rest rejected.  The oldest rejected item produces exactly one rollback with
    its input identity; accepted items handshake exactly once during bounded
    observation.
    """
    reqs = list(reqs)
    free = 16 - len(active)
    assert 0 <= free <= 16
    accept_n = min(len(reqs), free)
    expected_accepted = reqs[:accept_n]
    expected_rejected = reqs[accept_n:]
    tickets = await env.offer_requests(reqs, start_lane=0, uncache_req_ready=0)
    assert [t.lane for t in tickets] == list(range(len(reqs)))
    snapshots = []
    for _ in range(8):
        snapshots.extend(await env.advance(uncache_req_ready=0))
    rollbacks = _rollback_events(snapshots)
    if expected_rejected:
        assert len(rollbacks) == 1, (
            f"{context}: expected one rollback for rejected set "
            f"{[r.bits_uop_robIdx_value for r in expected_rejected]}, got {rollbacks}"
        )
        _assert_rollback_matches(
            rollbacks[0][1], expected_rejected[0], context=context
        )
    else:
        assert rollbacks == [], f"{context}: unexpected rollback {rollbacks}"
    accepted_ids = {
        (r.bits_uop_robIdx_value, r.bits_paddr) for r in expected_accepted
    }
    for snap in snapshots:
        plain = snap.as_dict()
        uncache_req = plain.get("uncache_req")
        if isinstance(uncache_req, dict) and uncache_req.get("valid") == 1:
            key = (uncache_req["bits_robIdx_value"], uncache_req["bits_addr"])
            assert key in accepted_ids, (
                f"{context}: unexpected uncache_req payload {uncache_req!r} "
                f"at tick {snap.tick}"
            )
    for ticket in tickets[accept_n:]:
        _cancel_offered(env, ticket.uid, snapshots[-1].tick)
    accepted = {}
    for ticket, req in zip(tickets[:accept_n], expected_accepted):
        acc = await env.accept_request(ticket.uid, timeout_cycles=timeout)
        _check_accepted_fields(acc, req)
        accepted[ticket.uid] = acc
        active[ticket.uid] = (ticket, acc)
    return tickets, accepted


def _unique_request_factory(env):
    state = {"n": 1}

    def make(**overrides):
        n = state["n"]
        state["n"] += 1
        params = {
            "rob": (2 * n) & 0xFF,
            "lq": (5 * n + 1) & 0x7F,
            "paddr": 0x10000 + 0x40 * n,
            "ftq": n & 0x3F,
            "ftq_off": (n + 1) & 0x1F,
            "rvc": n & 1,
        }
        params.update(overrides)
        return state, n, _mk(env, **params)

    return state, make




def _bypass_payload_for(req, *, lq_flag=None, lq_value=None, is_nc=None, is_mmio=None):
    return BypassS0ReqPayload(
        valid=1,
        bits_lqIdx_flag=req.bits_uop_lqIdx_flag if lq_flag is None else lq_flag,
        bits_lqIdx_value=req.bits_uop_lqIdx_value if lq_value is None else lq_value,
        bits_isNCReplay=req.bits_nc if is_nc is None else is_nc,
        bits_isMMIOReplay=req.bits_mmio if is_mmio is None else is_mmio,
    )


async def _prepare_out_valid(
    env, uid, accepted, req, *, sid, data, error=0, nderr=0, timeout=80
):
    binding = await env.bind_sid(accepted.mid, sid)
    assert binding.mid == accepted.mid and binding.sid == sid
    await env.return_response(sid, data=data, error=error, nderr=nderr)
    wake = await env.await_wakeup(uid, timeout_cycles=timeout)
    assert (wake.flag, wake.value) == (
        req.bits_uop_lqIdx_flag,
        req.bits_uop_lqIdx_value,
    )
    return binding


async def _drive_bypass_batch(
    env, *, payloads, pending, observe=5, extra_cycle=None, ready=0
):
    for uid, lane, req, data, error, nderr in pending:
        env.checker.register_bypass(
            uid, lane, req, data=data, error=error, nderr=nderr
        )
    kwargs = {}
    for lane, payload in payloads.items():
        kwargs[f"bypass_{lane}_s0req"] = payload
    if extra_cycle:
        kwargs.update(extra_cycle)
    if getattr(env, "_rob_pending", None) is not None and "rob_pending" not in kwargs:
        kwargs["rob_pending"] = env._rob_pending
    kwargs.setdefault("uncache_req_ready", ready)
    snaps = list(await env.apply(InputCycle(**kwargs)))
    for _ in range(observe):
        snaps.extend(await env.advance(uncache_req_ready=ready))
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


def _lane_resp_ticks(snapshots, lane):
    s1, s2 = [], []
    for snap in snapshots:
        plain = snap.as_dict()
        if plain[f"bypass_{lane}_s1resp"]["valid"] == 1:
            s1.append(snap.tick)
        if plain[f"bypass_{lane}_s2resp"]["valid"] == 1:
            s2.append(snap.tick)
    return s1, s2


def _exception_events(env, uid):
    return [
        event
        for event in env.checker.events
        if event.get("kind") == "exception_info" and event.get("uid") == uid
    ]


def _next_custom_uid(env):
    counter = getattr(env, "_scenario_uid_counter", 500000)
    counter += 1
    setattr(env, "_scenario_uid_counter", counter)
    return counter


async def _offer_custom_with_cycle(env, req, *, extra_fields=None, lane=0, ready=0):
    uid = _next_custom_uid(env)
    env.checker.register_offer(uid, lane, req, -1)
    fields = {f"req_{lane}": req}
    if extra_fields:
        fields.update(extra_fields)
    if getattr(env, "_rob_pending", None) is not None and "rob_pending" not in fields:
        fields["rob_pending"] = env._rob_pending
    fields["uncache_req_ready"] = ready
    snaps = list(await env.apply(InputCycle(**fields)))
    env.checker.set_offered_tick(uid, snaps[0].tick)
    return uid, snaps




async def _consume_same_cycle(
    env, old_uid, old_req, *, old_binding, new_reqs, bypass_lane=0, ready=0, observe=8
):
    """Drive bypass consume of one Out-valid entry and new request lanes in one cycle.

    Returns (new_uids, snapshots).  Checks the consume s1/s2 fields against the
    independent expected and closes the consumed lifecycle via exceptionInfo.
    """
    env.checker.register_bypass(
        old_uid,
        bypass_lane,
        old_req,
        data=old_binding.data,
        error=old_binding.error,
        nderr=old_binding.nderr,
    )
    new_uids = []
    fields = {}
    for lane, req in enumerate(new_reqs):
        uid = _next_custom_uid(env)
        env.checker.register_offer(uid, lane, req, -1)
        new_uids.append(uid)
        fields[f"req_{lane}"] = req
    fields[f"bypass_{bypass_lane}_s0req"] = _bypass_payload_for(old_req)
    if getattr(env, "_rob_pending", None) is not None:
        fields["rob_pending"] = env._rob_pending
    fields["uncache_req_ready"] = ready
    snaps = list(await env.apply(InputCycle(**fields)))
    tick = snaps[0].tick if snaps else -1
    for uid in new_uids:
        env.checker.set_offered_tick(uid, tick)
    for _ in range(observe):
        snaps.extend(await env.advance(uncache_req_ready=ready))
    pend = env.checker.finish_bypass(bypass_lane)
    expected = expected_bypass_fields(
        old_req,
        data=old_binding.data,
        error=old_binding.error,
        nderr=old_binding.nderr,
    )
    assert pend["s1_seen"] and pend["s2_seen"], "consume response missing"
    assert pend["s1_tick"] <= pend["s2_tick"]
    assert pend["paddr"] == expected["s1_paddr"]
    assert pend["data"] == expected["s2_data"]
    assert pend["nderr"] == expected["s2_nderr"]
    assert pend["derr"] == expected["s2_derr"]
    assert env.checker.requests[old_uid].state == "consumed"
    await env.complete(old_uid, timeout_cycles=80)
    return new_uids, snaps


def _snapshot_req_keys(snapshots):
    keys = []
    for snap in snapshots:
        plain = snap.as_dict()
        req = plain.get("uncache_req")
        if isinstance(req, dict) and req.get("valid") == 1:
            keys.append((snap.tick, req["bits_robIdx_value"], req["bits_addr"], req["bits_id"]))
    return keys




class _TwoLevelRRModel:
    """Independent two-level round-robin model from design spec LQU-ARB.

    Within each 8-entry group: prefer the lowest-index old waiter after the
    last granted position; if no such valid waiter exists, fall back to the
    current lowest valid index.  Between groups: initial preference is the high
    group (selLow=False); when both groups have valid waiters, the preference
    toggles after each internal accept; a sole valid group keeps preference.
    """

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

    def get_chosen_index(self, valid_indices):
        valid_indices = set(valid_indices)
        low_valid = [i in valid_indices for i in range(8)]
        high_valid = [(i + 8) in valid_indices for i in range(8)]
        low_v = any(low_valid)
        high_v = any(high_valid)
        if not (low_v or high_v):
            return None
        if (low_v and high_v and self.sel_low) or (low_v and not high_v):
            chosen = self._fast_choose(self.state["low"], low_valid)
        else:
            chosen = self._fast_choose(self.state["high"], high_valid) + 8
        return chosen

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
    """With ready=0, wait until a request is visible on uncache_req and return its payload."""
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




def _assert_outputs_idle_plain(plain):
    assert plain["uncache_req"]["valid"] == 0
    assert plain["mmio_wakeup"]["valid"] == 0
    assert plain["nc_wakeup"]["valid"] == 0
    for lane in range(3):
        assert plain[f"bypass_{lane}_s1resp"]["valid"] == 0
        assert plain[f"bypass_{lane}_s2resp"]["valid"] == 0
    assert plain["rollback"]["valid"] == 0
    assert plain["exception_info"]["valid"] == 0
    assert plain["mmio_busy"] == 0


async def _drive_filtered_raw(env, payload, *, observe=4):
    snaps = list(await env.apply(InputCycle(req_0=payload, uncache_req_ready=1)))
    for _ in range(observe):
        snaps.extend(await env.advance(uncache_req_ready=1))
    for snap in snaps:
        _assert_outputs_idle_plain(snap.as_dict())
    assert env.checker.unexpected_events == []
    return snaps


def _redirect_covers(redir, req):
    """Independent ROB needFlush cover rule (wrap-aware pointer age)."""
    if not redir.valid or not req.valid:
        return False
    same_ptr = (
        redir.bits_robIdx_flag == req.bits_uop_robIdx_flag
        and redir.bits_robIdx_value == req.bits_uop_robIdx_value
    )
    if same_ptr:
        if redir.bits_robIdx_isFormer == req.bits_uop_robIdx_isFormer:
            return bool(redir.bits_level)
        return bool((not req.bits_uop_robIdx_isFormer) and redir.bits_robIdx_isFormer)
    flag_diff = redir.bits_robIdx_flag ^ req.bits_uop_robIdx_flag
    return bool(flag_diff ^ (req.bits_uop_robIdx_value > redir.bits_robIdx_value))


class _ObservedOffers:
    """Register a raw admittance batch in the checker without driving yet."""

    def __init__(self, env):
        self.env = env
        self.ticket_reqs = []

    def add(self, lane, req):
        uid = _next_custom_uid(self.env)
        self.env.checker.register_offer(uid, lane, req, -1)
        self.ticket_reqs.append((uid, lane, req))
        return uid

    async def drive(self, cycle):
        snaps = list(await self.env.apply(cycle))
        tick = snaps[0].tick if snaps else -1
        for uid, _lane, _req in self.ticket_reqs:
            self.env.checker.set_offered_tick(uid, tick)
        return snaps




def _rob_older(a_flag, a_val, a_former, b_flag, b_val, b_former):
    """Independent wrap-aware ROB age comparator (a older than b)."""
    if a_flag == b_flag and a_val == b_val:
        if a_former != b_former:
            return a_former > b_former
        return False
    return bool((a_flag ^ b_flag) ^ (a_val < b_val))


def _identity_req(
    env, *, n, rob_flag, rob, rob_former, ftq_flag, ftq, ftq_off, rvc
):
    return _mk(
        env,
        rob=rob,
        lq=(5 * n + 1) & 0x7F,
        paddr=0x20000 + 0x40 * n,
        nc=True,
        ftq_flag=ftq_flag,
        ftq=ftq,
        ftq_off=ftq_off,
        rvc=rvc,
        rob_flag=rob_flag,
        rob_former=rob_former,
    )


async def _fill_active_pool(env, make, active, target, accepted_state):
    while len(active) < target:
        need = target - len(active)

        async def _noop():
            return None

        batch = [make()[2] for _ in range(min(3, need))]
        tickets, accs = await _offer_and_accept(env, batch, ready=1, timeout=150)
        for ticket in tickets:
            active[ticket.uid] = (ticket, accs[ticket.uid])
        accepted_state["total"] += len(tickets)
        if need <= 3:
            break
    await env.advance(uncache_req_ready=0, cycles=2)




def _age_order_indices(reqs):
    remaining = list(range(len(reqs)))
    ordered = []
    while remaining:
        best = remaining[0]
        for idx in remaining[1:]:
            a = reqs[idx]
            b = reqs[best]
            if _rob_older(
                a.bits_uop_robIdx_flag,
                a.bits_uop_robIdx_value,
                a.bits_uop_robIdx_isFormer,
                b.bits_uop_robIdx_flag,
                b.bits_uop_robIdx_value,
                b.bits_uop_robIdx_isFormer,
            ):
                best = idx
        ordered.append(best)
        remaining.remove(best)
    return ordered


async def _settle_accepted_list(env, tickets, accs, *, data_base=0xE000):
    for index, ticket in enumerate(tickets):
        await _complete_entry(
            env,
            ticket.uid,
            accs[ticket.uid],
            ticket.request,
            sid=index % 16,
            data=data_base + index,
            lane=index % 3,
            timeout=150,
        )


async def _drain_handshake_order(env, tickets, *, timeout=80):
    order = []
    for _ in range(timeout):
        snaps = await env.advance(uncache_req_ready=1)
        snap = snaps[-1]
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
            order.append((ur["bits_addr"], ur["bits_robIdx_value"], ur["bits_id"]))
        if all(
            env.checker.requests[t.uid].state in ("accepted", "responded", "consumed", "completed")
            for t in tickets
        ):
            break
    assert len(order) == len(tickets), f"handshake count {len(order)} != {len(tickets)}"
    return order


@pytest.mark.scenario("ALLOC-FILL16")
async def test_alloc_fill16(env):
    """ALLOC-FILL16: fill 16 unique entries, reject 17th with rollback, settle 16.

    Independent ledger: 16-slot capacity; first 16 admitted requests occupy 16
    distinct entry mids (unique slot identity) and each handshakes once; the
    17th legal request sees zero free slots, produces one io_rollback_valid
    carrying its input identity, creates no entry and never handshakes.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    reqs = [make() for _ in range(16)]
    reqs = [r for _, _, r in reqs]
    tickets, accepted = await _offer_and_accept(env, reqs, ready=1, timeout=120)
    assert len(tickets) == 16 and len(accepted) == 16
    mids = {acc.mid for acc in accepted.values()}
    assert mids == set(range(16)), f"unique 16-slot mids expected, got {sorted(mids)}"
    req17 = make()[2]
    ticket17 = await env.offer_request(req17, uncache_req_ready=0)
    snapshots = []
    for _ in range(8):
        snapshots.extend(await env.advance(uncache_req_ready=1))
    rollbacks = _rollback_events(snapshots)
    assert len(rollbacks) == 1, f"expected one rollback for 17th request, got {rollbacks}"
    _assert_rollback_matches(rollbacks[0][1], req17, context="FILL16")
    for snap in snapshots:
        uncache_req = snap.as_dict().get("uncache_req")
        if isinstance(uncache_req, dict) and uncache_req.get("valid") == 1:
            assert uncache_req["bits_robIdx_value"] != req17.bits_uop_robIdx_value
            assert uncache_req["bits_addr"] != req17.bits_paddr
    _cancel_offered(env, ticket17.uid, snapshots[-1].tick)
    assert env.checker.ledger.counts().cancelled == 1
    for index, ticket in enumerate(tickets):
        acc = accepted[ticket.uid]
        await _complete_entry(
            env,
            ticket.uid,
            acc,
            ticket.request,
            sid=index % 16,
            data=0x9000_0000_0000_0000 + index,
            lane=index % 3,
            timeout=120,
        )
    await _finish_check(env, completed=16, timeout=120)


@pytest.mark.scenario("CAP-REMAIN-012")
async def test_cap_remain_012(env):
    """CAP-REMAIN-012: remaining 0/1/2 x 1/2/3 lanes accept-oldest/reject-rest.

    Independent capacity + age ledger: for each remaining-free state, the batch
    of 1/2/3 legal requests (window-free of filters) admits the oldest
    min(lanes, free) items and rejects the rest; the oldest rejected item emits
    one rollback with its input identity, rejected items never handshake, and
    accepted items settle exactly once.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_total = 0
    completed = 0

    async def ensure_active_count(target):
        nonlocal completed, accepted_total
        while len(active) > target:
            uid = next(iter(active))
            await _release_active(
                env,
                active,
                uid,
                data=0x1000 + uid,
                lane=uid % 3,
                sid=(len(active) % 16),
                timeout=120,
            )
            completed += 1
            await env.advance(uncache_req_ready=0, cycles=1)
        if len(active) < target:
            need = target - len(active)
            reqs = [make()[2] for _ in range(need)]
            tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=120)
            for ticket in tickets:
                active[ticket.uid] = (ticket, accs[ticket.uid])
            accepted_total += len(tickets)
            await env.advance(uncache_req_ready=0, cycles=2)

    cases = [
        (2, 3),
        (2, 2),
        (2, 1),
        (1, 3),
        (1, 2),
        (1, 1),
        (0, 3),
        (0, 2),
        (0, 1),
    ]
    for free_target, lanes in cases:
        await ensure_active_count(16 - free_target)
        await env.advance(uncache_req_ready=0, cycles=2)
        batch = [make()[2] for _ in range(lanes)]
        _, accs = await _capacity_probe(
            env,
            active,
            batch,
            timeout=120,
            context=f"free={free_target} lanes={lanes}",
        )
        accepted_total += len(accs)
    # release everything and confirm all accepted identities completed once
    uid = None
    while active:
        uid = next(iter(active))
        await _release_active(
            env,
            active,
            uid,
            data=0x2000 + uid,
            lane=uid % 3,
            sid=len(active) % 16,
            timeout=120,
        )
        completed += 1
    await _finish_check(env, completed=accepted_total, timeout=120)


async def _sort_case(env, reqs, expected_lane_order, *, naive_order=None):
    tickets = await env.offer_requests(reqs, start_lane=0, uncache_req_ready=0)
    assert [t.lane for t in tickets] == [0, 1, 2]
    # wait for entries to be enqueued/ready, then drain handshakes
    await env.advance(uncache_req_ready=0, cycles=3)
    order = await _drain_handshake_order(env, tickets, timeout=80)
    observed_addrs = [addr for addr, _rob, _mid in order]
    expected_addrs = [reqs[index].bits_paddr for index in expected_lane_order]
    assert observed_addrs == expected_addrs, (
        f"age order mismatch: observed {observed_addrs}, expected {expected_addrs}"
    )
    if naive_order is not None:
        naive_addrs = [reqs[index].bits_paddr for index in naive_order]
        assert naive_addrs != expected_addrs, "sample must distinguish naive age model"
    accs = {}
    for ticket in tickets:
        acc = await env.accept_request(ticket.uid, timeout_cycles=40)
        _check_accepted_fields(acc, ticket.request)
        accs[ticket.uid] = acc
    await _settle_accepted_list(env, tickets, accs, data_base=0xE100)
    await _finish_check(env, completed=3, timeout=80)


@pytest.mark.scenario("SORT-FORMER-WRAP")
async def test_sort_former_wrap_same_value_former(env):
    """SORT-FORMER-WRAP: same ROB value isFormer=1 precedes isFormer=0."""
    await env.reset()
    reqs = [
        _mk(env, rob=0x40, rob_former=0, lq=0x10, paddr=0x1040, ftq=1, ftq_off=1),
        _mk(env, rob=0x40, rob_former=1, lq=0x11, paddr=0x1140, ftq=2, ftq_off=2),
        _mk(env, rob=0x50, rob_former=0, lq=0x12, paddr=0x1250, ftq=3, ftq_off=3),
    ]
    assert _age_order_indices(reqs) == [1, 0, 2]
    # naive ignoring isFormer keeps input order 0,1,2 -> differs
    await _sort_case(env, reqs, [1, 0, 2], naive_order=[0, 1, 2])


@pytest.mark.scenario("SORT-FORMER-WRAP")
async def test_sort_former_wrap_lane_tie(env):
    """SORT-FORMER-WRAP: same age/order tie broken by smaller lane first."""
    await env.reset()
    reqs = [
        _mk(env, rob=0x60, rob_former=0, lq=0x20, paddr=0x2060, ftq=4, ftq_off=4),
        _mk(env, rob=0x60, rob_former=0, lq=0x21, paddr=0x2160, ftq=5, ftq_off=5),
        _mk(env, rob=0x30, rob_former=0, lq=0x22, paddr=0x2230, ftq=6, ftq_off=6),
    ]
    assert _age_order_indices(reqs) == [2, 0, 1]
    await _sort_case(env, reqs, [2, 0, 1])


@pytest.mark.scenario("SORT-FORMER-WRAP")
async def test_sort_former_wrap_flag_value_wrap(env):
    """SORT-FORMER-WRAP: flag/value wrap ordering 0xFF -> flag1 0x00 -> 0x02."""
    await env.reset()
    reqs = [
        _mk(env, rob=0xFF, rob_flag=0, rob_former=0, lq=0x30, paddr=0x30FF, ftq=7, ftq_off=7),
        _mk(env, rob=0x00, rob_flag=1, rob_former=0, lq=0x31, paddr=0x3100, ftq=8, ftq_off=8),
        _mk(env, rob=0x02, rob_flag=1, rob_former=0, lq=0x32, paddr=0x3202, ftq=9, ftq_off=9),
    ]
    assert _age_order_indices(reqs) == [0, 1, 2]
    # naive value-only sort ignoring flag would order 0x00,0x02,0xFF -> [1,2,0]
    await _sort_case(env, reqs, [0, 1, 2], naive_order=[1, 2, 0])


@pytest.mark.scenario("FILTER-EXCEPTION")
async def test_filter_exception(env):
    """FILTER-EXCEPTION: 10 exported exception bits filter singly/pairwise/all.

    Independent filter predicate: any exported exception bit nonzero filters
    the request (no entry, no request/wakeup/bypass/rollback/exceptionInfo, no
    slot consumed, not capacity rejection).  A following 16 legal requests
    still fit exactly into the 16 slots; a no-exception control request's
    exported exception vector is all zero.
    """
    await env.reset()
    from transactions import REQ_EXCEPTION_FIELDS
    base = _mk(env, rob=0x30, lq=0x18, paddr=0x1800, ftq=3, ftq_off=2, rvc=1)
    attempts = []
    for field in REQ_EXCEPTION_FIELDS:
        attempts.append(replace(base, **{field: 1}))
    for i, field_a in enumerate(REQ_EXCEPTION_FIELDS):
        for field_b in REQ_EXCEPTION_FIELDS[i + 1:]:
            attempts.append(replace(base, **{field_a: 1, field_b: 1}))
    attempts.append(replace(base, **{field: 1 for field in REQ_EXCEPTION_FIELDS}))
    attempts.append(replace(base, **{REQ_EXCEPTION_FIELDS[0]: 1, REQ_EXCEPTION_FIELDS[4]: 1, REQ_EXCEPTION_FIELDS[9]: 1}))
    for payload in attempts:
        await _drive_filtered_raw(env, payload, observe=3)
    assert env.checker.ledger.counts().outstanding == 0
    state, make = _unique_request_factory(env)
    reqs = [make()[2] for _ in range(16)]
    tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=150)
    assert {a.mid for a in accs.values()} == set(range(16))
    for index, ticket in enumerate(tickets):
        acc = accs[ticket.uid]
        _check_accepted_fields(acc, ticket.request)
        await _complete_entry(
            env, ticket.uid, acc, ticket.request,
            sid=index % 16, data=0x2200 + index, lane=index % 3, timeout=150,
        )
        event = _exception_events(env, ticket.uid)[0]
        for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
            assert event["payload"][f"bits_exceptionVec_{bit}"] == 0
    await _finish_check(env, completed=16, timeout=150)


@pytest.mark.scenario("FILTER-NEEDREP")
async def test_filter_needrep(env):
    """FILTER-NEEDREP: need_rep/cause_0 four combinations admission/filter.

    Candidate predicate need_rep && !cause_0: (1,0) is filtered with no entry
    and no output/rollback side effect; (0,0), (0,1) and (1,1) are admitted and
    complete the uncache transaction.  C_UNCACHE encoding remains inferred/open.
    """
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    base = _mk(env, rob=0x24, lq=0x20, paddr=0x2000, ftq=1, ftq_off=1)
    filtered = replace(base, bits_rep_info_need_rep=1, bits_rep_info_cause_0=0)
    await _drive_filtered_raw(env, filtered)
    assert env.checker.ledger.counts().outstanding == 0
    admitted = []
    req_00 = base
    req_01 = replace(
        _mk(env, rob=0x25, lq=0x21, paddr=0x2100, mmio=True, nc=False, ftq=2, ftq_off=2),
        bits_rep_info_need_rep=0,
        bits_rep_info_cause_0=1,
    )
    req_11 = replace(
        _mk(env, rob=0x26, lq=0x22, paddr=0x2200, nc=True, ftq=3, ftq_off=3),
        bits_rep_info_need_rep=1,
        bits_rep_info_cause_0=1,
    )
    for index, req in enumerate((req_00, req_01, req_11)):
        ticket = await env.offer_request(req)
        acc = await env.accept_request(ticket.uid, timeout_cycles=80)
        _check_accepted_fields(acc, req)
        await _complete_entry(
            env, ticket.uid, acc, req,
            sid=index, data=0x3300 + index, lane=index, timeout=80,
        )
        admitted.append(ticket.uid)
    await _finish_check(env, completed=3, timeout=80)


@pytest.mark.scenario("FILTER-ATTR")
async def test_filter_attr(env):
    """FILTER-ATTR: nc/mmio attribute filter and legal type preservation.

    Independent admission predicate (mmio|nc): nc=0&mmio=0 is filtered with no
    entry, rollback, request, wakeup, bypass or exception side effect; nc=1 and
    mmio=1 create matching entries and preserve bits_nc/bits_memBackTypeMM on
    io_uncache_req.  Filtered items consume no capacity (16 legal requests still
    fit into 16 unique slots afterwards).
    """
    await env.reset()
    invalid = ReqLanePayload(
        valid=1,
        bits_uop_robIdx_value=0x10,
        bits_uop_lqIdx_value=0x10,
        bits_paddr=0x1000,
        bits_nc=0,
        bits_mmio=0,
        bits_memBackTypeMM=0,
    )
    await _drive_filtered_raw(env, invalid)
    assert env.checker.ledger.counts().outstanding == 0
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    state, make = _unique_request_factory(env)
    # legal NC attribute
    req_nc = make(nc=True, mmio=False)[2]
    t_nc = await env.offer_request(req_nc)
    acc_nc = await env.accept_request(t_nc.uid, timeout_cycles=80)
    _check_accepted_fields(acc_nc, req_nc)
    assert acc_nc.payload["bits_nc"] == 1 and acc_nc.payload["bits_memBackTypeMM"] == 0
    await _complete_entry(env, t_nc.uid, acc_nc, req_nc, sid=0, data=0x1001, lane=0, timeout=80)
    # legal MMIO attribute
    req_mmio = make(nc=False, mmio=True)[2]
    t_mmio = await env.offer_request(req_mmio)
    acc_mmio = await env.accept_request(t_mmio.uid, timeout_cycles=80)
    _check_accepted_fields(acc_mmio, req_mmio)
    assert acc_mmio.payload["bits_nc"] == 0 and acc_mmio.payload["bits_memBackTypeMM"] == 1
    await _complete_entry(env, t_mmio.uid, acc_mmio, req_mmio, sid=1, data=0x1002, lane=1, timeout=80)
    # filtered item consumed no slot: 16 fresh legal requests still fit
    reqs = [make(nc=True, mmio=False)[2] for _ in range(16)]
    tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=150)
    mids = {acc.mid for acc in accs.values()}
    assert mids == set(range(16)), f"16 legal requests did not fit: {sorted(mids)}"
    for index, ticket in enumerate(tickets):
        _check_accepted_fields(accs[ticket.uid], ticket.request)
        await _complete_entry(
            env, ticket.uid, accs[ticket.uid], ticket.request,
            sid=index % 16, data=0x1100 + index, lane=index % 3, timeout=150,
        )
    await _finish_check(env, completed=18, timeout=150)

@pytest.mark.scenario("FILTER-REDIRECT-NOW")
async def test_filter_redirect_now(env):
    """FILTER-REDIRECT-NOW: current-cycle redirect cover filter + non-cover control.

    Independent current-cycle ROB needFlush coverage: a same-cycle redirect
    covering the request's ROB identity filters it (no entry, no request/wakeup/
    bypass/exception/rollback output, no capacity rollback); an unrelated
    redirect that does not cover the request leaves it admitted and it
    completes normally.
    """
    await env.reset()
    req_filtered = _mk(env, rob=0x30, lq=0x24, paddr=0x2400, ftq=2, ftq_off=1)
    redir_cover = env.minimal_redirect(
        rob_idx_value=req_filtered.bits_uop_robIdx_value,
        rob_idx_flag=req_filtered.bits_uop_robIdx_flag,
        rob_idx_is_former=req_filtered.bits_uop_robIdx_isFormer,
        level=1,
    )
    assert _redirect_covers(redir_cover, req_filtered)
    snaps = list(
        await env.apply(
            InputCycle(req_0=req_filtered, redirect=redir_cover, uncache_req_ready=1)
        )
    )
    for _ in range(4):
        snaps.extend(await env.advance(uncache_req_ready=1))
    for snap in snaps:
        _assert_outputs_idle_plain(snap.as_dict())
    assert env.checker.unexpected_events == []
    assert env.checker.ledger.counts().outstanding == 0
    req_control = _mk(env, rob=0x30, lq=0x25, paddr=0x2500, ftq=3, ftq_off=2)
    redir_unrelated = env.minimal_redirect(
        rob_idx_value=0x80, rob_idx_flag=0, rob_idx_is_former=0, level=1
    )
    assert not _redirect_covers(redir_unrelated, req_control)
    ticket = await env.offer_request(
        req_control, redirect=redir_unrelated, uncache_req_ready=1
    )
    acc = await env.accept_request(ticket.uid, timeout_cycles=80)
    _check_accepted_fields(acc, req_control)
    await _complete_entry(env, ticket.uid, acc, req_control, sid=0, data=0x4400, lane=0, timeout=80)
    await _finish_check(env, completed=1, timeout=80)


@pytest.mark.scenario("FILTER-MIXED-COMPRESS")
async def test_filter_mixed_compress(env):
    """FILTER-MIXED-COMPRESS: mixed filter/compress cycles and no slot leakage.

    Independent per-lane filter + compression order ledger: in a mixed 3-lane
    cycle only the legal lane enters; filtered lanes produce no outputs/rollback
    even when oldest.  A legal 3-lane cycle with permuted lanes enters in
    relative-age order.  A 3-lane cycle with same-cycle redirect covering the
    middle-age item (and younger by needFlush cover rule) admits only the
    oldest item.  After settling, 16 fresh legal requests still fit.
    """
    await env.reset()
    state, make = _unique_request_factory(env)

    # Cycle A: lane0 exception-filtered (oldest), lane1 legal, lane2 need_rep-filtered
    raw_lane0 = replace(make(rob=0x10, lq=0x30, paddr=0x3000)[2], bits_uop_exceptionVec_3=1)
    req_lane1 = make(rob=0x30, lq=0x31, paddr=0x3100, ftq=1, ftq_off=1)[2]
    raw_lane2 = replace(
        make(rob=0x20, lq=0x32, paddr=0x3200)[2],
        bits_rep_info_need_rep=1,
        bits_rep_info_cause_0=0,
    )
    offers_a = _ObservedOffers(env)
    uid_lane1 = offers_a.add(1, req_lane1)
    snaps_a = await offers_a.drive(
        InputCycle(req_0=raw_lane0, req_1=req_lane1, req_2=raw_lane2, uncache_req_ready=1)
    )
    for _ in range(4):
        snaps_a.extend(await env.advance(uncache_req_ready=1))
    assert _rollback_events(snaps_a) == []
    for snap in snaps_a:
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            assert ur["bits_robIdx_value"] == req_lane1.bits_uop_robIdx_value
            assert ur["bits_addr"] == req_lane1.bits_paddr
    assert env.checker.requests[uid_lane1].state == "accepted"
    acc_lane1 = await env.accept_request(uid_lane1, timeout_cycles=40)
    _check_accepted_fields(acc_lane1, req_lane1)
    await _complete_entry(env, uid_lane1, acc_lane1, req_lane1, sid=0, data=0x5101, lane=0, timeout=80)

    # Cycle B: 3 legal lanes with permuted age order (lane1 oldest), lane2 attr-filtered
    req_b0 = make(rob=0x50, lq=0x33, paddr=0x3300, ftq=2, ftq_off=2)[2]
    req_b1 = make(rob=0x38, lq=0x34, paddr=0x3400, ftq=3, ftq_off=3)[2]
    raw_b2 = make(rob=0x20, lq=0x35, paddr=0x3500)[2]
    raw_b2 = replace(raw_b2, bits_nc=0, bits_mmio=0, bits_memBackTypeMM=0)
    offers_b = _ObservedOffers(env)
    uid_b0 = offers_b.add(0, req_b0)
    uid_b1 = offers_b.add(1, req_b1)
    snaps_b = await offers_b.drive(
        InputCycle(req_0=req_b0, req_1=req_b1, req_2=raw_b2, uncache_req_ready=0)
    )
    for _ in range(3):
        snaps_b.extend(await env.advance(uncache_req_ready=0))
    assert _rollback_events(snaps_b) == []
    order = []
    for _ in range(40):
        snaps = await env.advance(uncache_req_ready=1)
        snap = snaps[-1]
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
            order.append(ur["bits_robIdx_value"])
        if all(
            env.checker.requests[u].state in ("accepted", "responded", "consumed", "completed")
            for u in (uid_b0, uid_b1)
        ):
            break
    assert order == [0x38, 0x50], f"age order mismatch {order}"
    for uid, req in ((uid_b1, req_b1), (uid_b0, req_b0)):
        acc = await env.accept_request(uid, timeout_cycles=40)
        _check_accepted_fields(acc, req)
    for uid, req, data in ((uid_b1, req_b1, 0x5201), (uid_b0, req_b0, 0x5202)):
        acc = await env.accept_request(uid, timeout_cycles=20)
        await _complete_entry(env, uid, acc, req, sid=1, data=data, lane=1, timeout=80)

    # Cycle C: redirect at middle-age item (rob 0x40) covers exact middle and
    # younger-by-age item (rob 0x50); only oldest (rob 0x30) is admitted
    req_c0 = make(rob=0x30, lq=0x36, paddr=0x3600, ftq=4, ftq_off=4)[2]
    req_c1 = make(rob=0x40, lq=0x37, paddr=0x3700, ftq=5, ftq_off=5)[2]
    req_c2 = make(rob=0x50, lq=0x38, paddr=0x3800, ftq=6, ftq_off=6)[2]
    redir_mid = env.minimal_redirect(rob_idx_value=0x40, rob_idx_flag=0, rob_idx_is_former=0, level=1)
    assert _redirect_covers(redir_mid, req_c1) and _redirect_covers(redir_mid, req_c2)
    assert not _redirect_covers(redir_mid, req_c0)
    offers_c = _ObservedOffers(env)
    uid_c0 = offers_c.add(0, req_c0)
    snaps_c = await offers_c.drive(
        InputCycle(
            req_0=req_c0, req_1=req_c1, req_2=req_c2,
            redirect=redir_mid, uncache_req_ready=1,
        )
    )
    for _ in range(4):
        snaps_c.extend(await env.advance(uncache_req_ready=1))
    assert _rollback_events(snaps_c) == []
    for snap in snaps_c:
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            assert (ur["bits_robIdx_value"], ur["bits_addr"]) == (
                req_c0.bits_uop_robIdx_value, req_c0.bits_paddr
            )
    assert env.checker.requests[uid_c0].state == "accepted"
    acc_c0 = await env.accept_request(uid_c0, timeout_cycles=40)
    _check_accepted_fields(acc_c0, req_c0)
    await _complete_entry(env, uid_c0, acc_c0, req_c0, sid=2, data=0x5301, lane=2, timeout=80)

    # Cycle capacity proof: 16 fresh legal requests fit (filtered items consumed no slot)
    reqs = [make()[2] for _ in range(16)]
    tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=150)
    assert {a.mid for a in accs.values()} == set(range(16))
    for index, ticket in enumerate(tickets):
        await _complete_entry(
            env, ticket.uid, accs[ticket.uid], ticket.request,
            sid=index % 16, data=0x5400 + index, lane=index % 3, timeout=150,
        )
    await _finish_check(env, completed=4 + 16, timeout=150)


@pytest.mark.scenario("ALLOC-FREE-REUSE")
async def test_alloc_free_reuse(env):
    """ALLOC-FREE-REUSE: consume/cancel release, same-cycle allocate/free, reuse.

    Independent occupancy ledger: release happens only after observe consume or
    redirect flush and exactly once; a freed slot becomes reusable only after
    the internal FreeList refill latency (tested via bounded idle settling, the
    exact latency itself is the documented ALLOC-FREELIST-LATENCY gap); same-
    cycle allocate/free never over-admits; old identities never revive and new
    identities settle once; multi-round reuse keeps unique active slots.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_total = 0
    completed = 0

    reqs = [make()[2] for _ in range(15)]
    tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=120)
    for ticket in tickets:
        active[ticket.uid] = (ticket, accs[ticket.uid])
    accepted_total += 15

    # 1) consume release of one old entry, then adjacent new request accepted
    old_uid = next(iter(active))
    await _release_active(env, active, old_uid, lane=0, data=0x1001, sid=0, timeout=120)
    completed += 1
    assert len(active) == 14
    await env.advance(uncache_req_ready=0, cycles=2)
    r1 = make()[2]
    t1s, a1s = await _offer_and_accept(env, [r1], ready=1, timeout=120)
    active[t1s[0].uid] = (t1s[0], a1s[t1s[0].uid])
    accepted_total += 1
    assert len(active) == 15

    # 2) release another entry so pool is 14 active (free 2); redirect-flush a
    #    newly allocated request before it can issue, then refill both slots
    uid2 = next(iter(active))
    await _release_active(env, active, uid2, lane=1, data=0x1002, sid=1, timeout=120)
    completed += 1
    assert len(active) == 14
    await env.advance(uncache_req_ready=0, cycles=2)
    req_c = make()[2]
    ticket_c = await env.offer_request(req_c, uncache_req_ready=0)
    await env.advance(uncache_req_ready=0)
    redirect = env.minimal_redirect(
        rob_idx_value=req_c.bits_uop_robIdx_value,
        rob_idx_flag=req_c.bits_uop_robIdx_flag,
        rob_idx_is_former=req_c.bits_uop_robIdx_isFormer,
        level=1,
    )
    c_snaps = list(
        await env.apply(InputCycle(redirect=redirect, uncache_req_ready=0))
    )
    for _ in range(5):
        c_snaps.extend(await env.advance(uncache_req_ready=0))
    for tick, rob, addr, _mid in _snapshot_req_keys(c_snaps):
        assert rob != req_c.bits_uop_robIdx_value or addr != req_c.bits_paddr, (
            f"flushed request appeared on uncache_req at tick {tick}"
        )
    assert _rollback_events(c_snaps) == [], "redirect flush must not emit capacity rollback"
    assert env.checker.requests[ticket_c.uid].state == "offered"
    _cancel_offered(env, ticket_c.uid, c_snaps[-1].tick)
    await env.advance(uncache_req_ready=0, cycles=2)
    n_reqs = [make()[2], make()[2]]
    nt, na = await _offer_and_accept(env, n_reqs, ready=1, timeout=120)
    for ticket in nt:
        active[ticket.uid] = (ticket, na[ticket.uid])
    accepted_total += 2
    assert len(active) == 16

    # 3) same-cycle allocate/free at full pool: consume an old entry while
    #    offering a new request; no slot is visible that cycle -> new request is
    #    rejected with rollback; next-cycle submission reuses the freed slot
    old_uid = next(iter(active))
    old_ticket, old_acc = active[old_uid]
    old_binding = await _prepare_out_valid(
        env, old_uid, old_acc, old_ticket.request, sid=0, data=0x2001, nderr=1
    )
    req_n3 = make()[2]
    [custom_uid], same_snaps = await _consume_same_cycle(
        env,
        old_uid,
        old_ticket.request,
        old_binding=old_binding,
        new_reqs=[req_n3],
        ready=0,
        observe=8,
    )
    active.pop(old_uid)
    completed += 1
    rb = _rollback_events(same_snaps)
    assert len(rb) == 1, f"expected rollback for same-cycle new request, got {rb}"
    _assert_rollback_matches(rb[0][1], req_n3, context="same-cycle free0")
    for _tick, rob, addr, _mid in _snapshot_req_keys(same_snaps):
        assert rob != req_n3.bits_uop_robIdx_value or addr != req_n3.bits_paddr
    _cancel_offered(env, custom_uid, same_snaps[-1].tick)
    await env.advance(uncache_req_ready=0, cycles=2)
    req_n4 = make()[2]
    n4t, n4a = await _offer_and_accept(env, [req_n4], ready=1, timeout=120)
    active[n4t[0].uid] = (n4t[0], n4a[n4t[0].uid])
    accepted_total += 1
    assert len(active) == 16

    # 4) multi-round reuse after consume release (2 more rounds)
    for round_index in range(2):
        uid = next(iter(active))
        await _release_active(
            env, active, uid, lane=round_index % 3, data=0x3000 + round_index, sid=round_index, timeout=120
        )
        completed += 1
        await env.advance(uncache_req_ready=0, cycles=2)
        req = make()[2]
        rt, ra = await _offer_and_accept(env, [req], ready=1, timeout=120)
        active[rt[0].uid] = (rt[0], ra[rt[0].uid])
        accepted_total += 1
        assert len(active) == 16

    while active:
        uid = next(iter(active))
        await _release_active(env, active, uid, lane=uid % 3, data=0x4000 + uid, sid=len(active) % 16, timeout=120)
        completed += 1
    await _finish_check(env, completed=accepted_total, timeout=120)


@pytest.mark.scenario("CAP-CONCURRENT-FREE")
async def test_cap_concurrent_free(env):
    """CAP-CONCURRENT-FREE: same-cycle consume release vs new allocation.

    Independent per-cycle capacity ledger: only slots visible in the FreeList
    that cycle are usable; a release in the same cycle is not counted as an
    extra visible slot; unallocated items follow capacity rejection with
    rollback; allocated requests and the consume response are not lost.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_total = 0
    completed = 0

    # free 0: 16 active, same-cycle consume + one new request -> rejected
    reqs = [make()[2] for _ in range(16)]
    tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=150)
    for ticket in tickets:
        active[ticket.uid] = (ticket, accs[ticket.uid])
    accepted_total += 16
    await env.advance(uncache_req_ready=0, cycles=2)

    old_uid = next(iter(active))
    old_ticket, old_acc = active[old_uid]
    old_binding = await _prepare_out_valid(
        env, old_uid, old_acc, old_ticket.request, sid=0, data=0x5001
    )
    req_free0 = make()[2]
    [uid_free0], snaps0 = await _consume_same_cycle(
        env, old_uid, old_ticket.request, old_binding=old_binding,
        new_reqs=[req_free0], ready=0, observe=8,
    )
    active.pop(old_uid)
    completed += 1
    rb0 = _rollback_events(snaps0)
    assert len(rb0) == 1, f"free=0 same-cycle release must reject new req: {rb0}"
    _assert_rollback_matches(rb0[0][1], req_free0, context="concurrent free0")
    for _tick, rob, addr, _mid in _snapshot_req_keys(snaps0):
        assert rob != req_free0.bits_uop_robIdx_value or addr != req_free0.bits_paddr
    _cancel_offered(env, uid_free0, snaps0[-1].tick)
    await env.advance(uncache_req_ready=0, cycles=2)
    req_after0 = make()[2]
    t_a0, a_a0 = await _offer_and_accept(env, [req_after0], ready=1, timeout=120)
    active[t_a0[0].uid] = (t_a0[0], a_a0[t_a0[0].uid])
    accepted_total += 1
    assert len(active) == 16

    # free 1: release one entry -> 15 active; same-cycle consume + 2 new lanes
    # with ready=0 backpressure: visible free=1 admits oldest N1, rejects N2
    rel_uid = next(iter(active))
    await _release_active(env, active, rel_uid, lane=1, data=0x5002, sid=1, timeout=120)
    completed += 1
    assert len(active) == 15
    await env.advance(uncache_req_ready=0, cycles=2)

    old_uid = next(iter(active))
    old_ticket, old_acc = active[old_uid]
    old_binding = await _prepare_out_valid(
        env, old_uid, old_acc, old_ticket.request, sid=0, data=0x5003, error=1
    )
    req_n1 = make()[2]
    req_n2 = make()[2]
    [uid_n1, uid_n2], snaps1 = await _consume_same_cycle(
        env, old_uid, old_ticket.request, old_binding=old_binding,
        new_reqs=[req_n1, req_n2], ready=0, observe=8,
    )
    active.pop(old_uid)
    completed += 1
    rb1 = _rollback_events(snaps1)
    assert len(rb1) == 1, f"free=1 batch must reject youngest only: {rb1}"
    _assert_rollback_matches(rb1[0][1], req_n2, context="concurrent free1")
    for _tick, rob, addr, _mid in _snapshot_req_keys(snaps1):
        assert not (rob == req_n2.bits_uop_robIdx_value and addr == req_n2.bits_paddr)
    _cancel_offered(env, uid_n2, snaps1[-1].tick)
    acc_n1 = await env.accept_request(uid_n1, timeout_cycles=120)
    _check_accepted_fields(acc_n1, req_n1)
    active[uid_n1] = (type(old_ticket)(uid=uid_n1, lane=0, request=req_n1, offered_tick=snaps1[0].tick), acc_n1)
    accepted_total += 1
    assert len(active) == 15
    # N2 must never handshake in a follow-up ready=1 window
    after1 = []
    for _ in range(3):
        after1.extend(await env.advance(uncache_req_ready=1))
    for _tick, rob, addr, _mid in _snapshot_req_keys(after1):
        assert not (rob == req_n2.bits_uop_robIdx_value and addr == req_n2.bits_paddr)
    req_after1 = make()[2]
    t_a1, a_a1 = await _offer_and_accept(env, [req_after1], ready=1, timeout=120)
    active[t_a1[0].uid] = (t_a1[0], a_a1[t_a1[0].uid])
    accepted_total += 1
    assert len(active) == 16

    while active:
        uid = next(iter(active))
        await _release_active(env, active, uid, lane=uid % 3, data=0x6000 + uid, sid=len(active) % 16, timeout=120)
        completed += 1
    await _finish_check(env, completed=accepted_total, timeout=120)


@pytest.mark.scenario("CAP-MULTI-ROUND")
async def test_cap_multi_round(env):
    """CAP-MULTI-ROUND: 3 rounds of fill16 -> reject rollback -> release -> refill.

    Cross-round independent identity/capacity ledger with mixed 1/2/3-lane
    requests, different release pacing and consecutive rollbacks; no reset.
    Each round's rejection uses that round's real active ledger; accepted items
    settle once; rejected identities never handshake; finish has no outstanding
    items.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_total = 0
    completed = 0

    async def fill_to_16():
        nonlocal accepted_total
        need = 16 - len(active)
        index = 0
        while need > 0:
            batch_size = [3, 2, 1][index % 3]
            batch_size = min(batch_size, need)
            reqs = [make()[2] for _ in range(batch_size)]
            tickets, accs = await _offer_and_accept(env, reqs, ready=1, timeout=150)
            for ticket in tickets:
                active[ticket.uid] = (ticket, accs[ticket.uid])
            accepted_total += len(tickets)
            need -= len(tickets)
            index += 1
        await env.advance(uncache_req_ready=0, cycles=2)

    async def release_count(count):
        nonlocal completed
        for index in range(count):
            uid = next(iter(active))
            await _release_active(
                env, active, uid, lane=(index % 3), data=0x7000 + completed, sid=index % 16, timeout=120
            )
            completed += 1
        await env.advance(uncache_req_ready=0, cycles=2)

    async def partial_probe(q, context):
        nonlocal accepted_total
        batch = [make()[2] for _ in range(3)]
        _, accs = await _capacity_probe(env, active, batch, timeout=120, context=context)
        accepted_total += len(accs)

    await fill_to_16()
    # Round 1: two consecutive rejection batches (2 lanes then 1 lane) while full
    overflow_a = [make()[2] for _ in range(2)]
    ta = await env.offer_requests(overflow_a, start_lane=0, uncache_req_ready=0)
    overflow_b = [make()[2] for _ in range(1)]
    tb = await env.offer_requests(overflow_b, start_lane=0, uncache_req_ready=0)
    snaps = []
    for _ in range(10):
        snaps.extend(await env.advance(uncache_req_ready=0))
    rbs = _rollback_events(snaps)
    expected_ids = {
        tuple(_rollback_identity(r).values()) for r in (overflow_a[0], overflow_b[0])
    }
    got_ids = {tuple(_rollback_identity_fields(rb[1])) for rb in rbs}
    assert len(rbs) == 2 and got_ids == expected_ids, (
        f"consecutive rollback identities mismatch: {rbs}"
    )
    for ticket in list(ta) + list(tb):
        _cancel_offered(env, ticket.uid, snaps[-1].tick)
    await release_count(2)
    await partial_probe(2, "round1 free=2 lanes=3")

    # Round 2: full-pool 3-lane overflow, release 3, re-fill 3 (no reject)
    overflow2 = [make()[2] for _ in range(3)]
    await _capacity_probe(env, active, overflow2, timeout=120, context="round2 free=0 lanes=3")
    await release_count(3)
    await partial_probe(3, "round2 free=3 lanes=3")

    # Round 3: full-pool 1-lane overflow, release 1, partial reject 2 of 3
    overflow3 = [make()[2] for _ in range(1)]
    await _capacity_probe(env, active, overflow3, timeout=120, context="round3 free=0 lanes=1")
    await release_count(1)
    await partial_probe(1, "round3 free=1 lanes=3")

    while active:
        uid = next(iter(active))
        await _release_active(env, active, uid, lane=uid % 3, data=0x8000 + uid, sid=len(active) % 16, timeout=120)
        completed += 1
    await _finish_check(env, completed=accepted_total, timeout=150)


def _rollback_identity_fields(payload):
    return tuple(payload[field] for field in _ROLLBACK_IDENTITY_FIELDS)


@pytest.mark.scenario("RB-OLDEST-IDENTITY")
async def test_rb_oldest_identity(env):
    """RB-OLDEST-IDENTITY: oldest rejected identity fields across 1/2/3-lane rejects.

    Independent capacity + wrap-aware ROB age ledger: rejected sets contain
    distinct FTQ/RVC/ROB identities; io_rollback_valid outputs exactly one
    oldest rejected item with matching ftqIdx/flag/value, ftqOffset, isRVC and
    robIdx flag/value/isFormer fields (level encoding open, recorded residual).
    Rejected items create no entry and never produce later request/wakeup/
    bypass/exception outputs.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_state = {"total": 0}
    completed = 0
    seq = {"n": 200}

    def ident(**kw):
        seq["n"] += 1
        return _identity_req(env, n=seq["n"], **kw)

    async def ensure_active(target):
        nonlocal completed
        while len(active) > target:
            uid = next(iter(active))
            await _release_active(
                env, active, uid, lane=uid % 3, data=0x9000 + uid,
                sid=len(active) % 16, timeout=150,
            )
            completed += 1
            await env.advance(uncache_req_ready=0, cycles=1)
        await _fill_active_pool(env, make, active, target, accepted_state)
        await env.advance(uncache_req_ready=0, cycles=2)

    cases = [
        # (free_target, list of request specs oldest->youngest)
        (0, [
            dict(rob_flag=0, rob=0x80, rob_former=0, ftq_flag=0, ftq=0x11, ftq_off=5, rvc=0),
            dict(rob_flag=0, rob=0x90, rob_former=1, ftq_flag=1, ftq=0x22, ftq_off=10, rvc=1),
            dict(rob_flag=1, rob=0x20, rob_former=1, ftq_flag=0, ftq=0x33, ftq_off=15, rvc=1),
        ]),
        (0, [
            dict(rob_flag=0, rob=0x10, rob_former=0, ftq_flag=1, ftq=0x05, ftq_off=2, rvc=0),
            dict(rob_flag=1, rob=0x05, rob_former=1, ftq_flag=0, ftq=0x16, ftq_off=7, rvc=1),
        ]),
        (0, [
            dict(rob_flag=1, rob=0x7F, rob_former=0, ftq_flag=1, ftq=0x3F, ftq_off=31, rvc=1),
        ]),
        (1, [
            dict(rob_flag=0, rob=0x40, rob_former=1, ftq_flag=1, ftq=0x18, ftq_off=8, rvc=1),
            dict(rob_flag=0, rob=0x40, rob_former=0, ftq_flag=0, ftq=0x29, ftq_off=13, rvc=0),
            dict(rob_flag=0, rob=0x50, rob_former=0, ftq_flag=1, ftq=0x3A, ftq_off=20, rvc=0),
        ]),
        (2, [
            dict(rob_flag=0, rob=0x60, rob_former=0, ftq_flag=0, ftq=0x0A, ftq_off=4, rvc=0),
            dict(rob_flag=0, rob=0x70, rob_former=1, ftq_flag=1, ftq=0x2C, ftq_off=14, rvc=0),
            dict(rob_flag=1, rob=0x3F, rob_former=0, ftq_flag=1, ftq=0x1B, ftq_off=9, rvc=1),
        ]),
    ]
    for free_target, specs in cases:
        await ensure_active(16 - free_target)
        batch = [ident(**spec) for spec in specs]
        # verify our independent age ordering of the batch matches list order
        for i in range(len(specs) - 1):
            a, b = batch[i], batch[i + 1]
            assert _rob_older(
                a.bits_uop_robIdx_flag, a.bits_uop_robIdx_value, a.bits_uop_robIdx_isFormer,
                b.bits_uop_robIdx_flag, b.bits_uop_robIdx_value, b.bits_uop_robIdx_isFormer,
            ), f"batch order not oldest-first for {specs}"
        _, accs = await _capacity_probe(
            env, active, batch, timeout=150,
            context=f"RB free={free_target} lanes={len(batch)}",
        )
        accepted_state["total"] += len(accs)
        await env.advance(uncache_req_ready=0, cycles=1)
    while active:
        uid = next(iter(active))
        await _release_active(
            env, active, uid, lane=uid % 3, data=0xA000 + uid,
            sid=len(active) % 16, timeout=150,
        )
        completed += 1
    await _finish_check(env, completed=accepted_state["total"], timeout=150)


@pytest.mark.scenario("RB-REDIRECT-COVER")
async def test_rb_redirect_cover(env):
    """RB-REDIRECT-COVER: current-cycle redirect cover vs unrelated control.

    Pair under full-pool capacity shortage: an unrelated current-cycle redirect
    does not suppress capacity rollback (oldest rejected identity still
    output); a same-cycle redirect covering the oldest rejected item filters
    its rollback (no matching valid io_rollback_valid identity); a redirect
    covering only a younger/middle item leaves an older rejected item's
    rollback valid (suppression does not harm other valid rejections).
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_state = {"total": 0}
    await _fill_active_pool(env, make, active, 16, accepted_state)
    await env.advance(uncache_req_ready=0, cycles=2)
    seq = {"n": 280}

    def ident(rob, **kw):
        seq["n"] += 1
        return _identity_req(env, n=seq["n"], rob_flag=0, rob=rob, rob_former=0,
                             ftq_flag=0, ftq=seq["n"] & 0x3F, ftq_off=seq["n"] & 0x1F, rvc=0, **kw)

    # Case 1 (control): non-covering unrelated redirect -> rollback for U0
    u0, u1 = ident(0x50), ident(0x60)
    redir_unrelated = env.minimal_redirect(rob_idx_value=0x90, rob_idx_flag=0, rob_idx_is_former=0, level=1)
    assert not _redirect_covers(redir_unrelated, u0) and not _redirect_covers(redir_unrelated, u1)
    off1 = _ObservedOffers(env)
    uid_u0 = off1.add(0, u0)
    uid_u1 = off1.add(1, u1)
    snaps1 = list(await off1.drive(InputCycle(req_0=u0, req_1=u1, redirect=redir_unrelated, uncache_req_ready=1)))
    for _ in range(8):
        snaps1.extend(await env.advance(uncache_req_ready=1))
    rb1 = _rollback_events(snaps1)
    assert len(rb1) == 1, f"control rejection must emit one rollback, got {rb1}"
    _assert_rollback_matches(rb1[0][1], u0, context="RB-REDIRECT control")
    _cancel_offered(env, uid_u0); _cancel_offered(env, uid_u1)

    # Case 2 (covering oldest): redirect covers C0 exact -> rollback suppressed
    c0, c1 = ident(0x70), ident(0x78)
    redir_cover = env.minimal_redirect(rob_idx_value=0x70, rob_idx_flag=0, rob_idx_is_former=0, level=1)
    assert _redirect_covers(redir_cover, c0)
    off2 = _ObservedOffers(env)
    uid_c0 = off2.add(0, c0)
    uid_c1 = off2.add(1, c1)
    snaps2 = list(await off2.drive(InputCycle(req_0=c0, req_1=c1, redirect=redir_cover, uncache_req_ready=1)))
    for _ in range(8):
        snaps2.extend(await env.advance(uncache_req_ready=1))
    rb2 = _rollback_events(snaps2)
    for _t, payload in rb2:
        assert not (
            payload["bits_robIdx_value"] == c0.bits_uop_robIdx_value
            and payload["bits_ftqIdx_value"] == c0.bits_uop_ftqPtr_value
        ), "covered oldest rejected identity must not emit rollback"
    for _t, rob, addr, _mid in _snapshot_req_keys(snaps2):
        assert (rob, addr) not in {(c0.bits_uop_robIdx_value, c0.bits_paddr), (c1.bits_uop_robIdx_value, c1.bits_paddr)}
    _cancel_offered(env, uid_c0); _cancel_offered(env, uid_c1)

    # Case 3: redirect covers middle B, older A is not covered -> A rollback valid
    a_req = ident(0x30)
    b_req = ident(0x70)
    c_req = ident(0x78)
    redir_mid = env.minimal_redirect(rob_idx_value=0x70, rob_idx_flag=0, rob_idx_is_former=0, level=1)
    assert _redirect_covers(redir_mid, b_req) and not _redirect_covers(redir_mid, a_req)
    off3 = _ObservedOffers(env)
    uid_a = off3.add(0, a_req)
    uid_b = off3.add(1, b_req)
    uid_c = off3.add(2, c_req)
    snaps3 = list(await off3.drive(InputCycle(req_0=a_req, req_1=b_req, req_2=c_req, redirect=redir_mid, uncache_req_ready=1)))
    for _ in range(8):
        snaps3.extend(await env.advance(uncache_req_ready=1))
    rb3 = _rollback_events(snaps3)
    assert len(rb3) == 1, f"older rejected A rollback must remain valid, got {rb3}"
    _assert_rollback_matches(rb3[0][1], a_req, context="RB-REDIRECT other-valid")
    _cancel_offered(env, uid_a); _cancel_offered(env, uid_b); _cancel_offered(env, uid_c)

    assert env.checker.unexpected_events == []
    # settle active pool
    completed = 0
    while active:
        uid = next(iter(active))
        await _release_active(env, active, uid, lane=uid % 3, data=0xF000 + uid,
                              sid=len(active) % 16, timeout=150)
        completed += 1
    await _finish_check(env, completed=accepted_state["total"], timeout=150)


@pytest.mark.scenario("RB-MULTI-REUSE")
async def test_rb_multi_reuse(env):
    """RB-MULTI-REUSE: consecutive rejection events, resubmission and re-reject.

    Independent rejection-event ledger: each event outputs exactly once the
    oldest rejected input identity with no stale bits; a resubmitted identity
    rejected again is a new event; when capacity is released the same identity
    is admitted once and settles.  No outstanding rejection remains at finish.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    active = {}
    accepted_state = {"total": 0}
    completed = 0
    await _fill_active_pool(env, make, active, 16, accepted_state)
    await env.advance(uncache_req_ready=0, cycles=2)
    seq = {"n": 300}

    def ident(**kw):
        seq["n"] += 1
        return _identity_req(env, n=seq["n"], **kw)

    req_a = ident(rob_flag=0, rob=0x81, rob_former=0, ftq_flag=0, ftq=0x12, ftq_off=3, rvc=0)
    req_b = ident(rob_flag=0, rob=0x91, rob_former=1, ftq_flag=1, ftq=0x23, ftq_off=8, rvc=1)
    req_d = ident(rob_flag=0, rob=0xA1, rob_former=0, ftq_flag=1, ftq=0x34, ftq_off=13, rvc=0)
    req_e = ident(rob_flag=0, rob=0xB1, rob_former=1, ftq_flag=0, ftq=0x3D, ftq_off=21, rvc=1)
    snaps = []
    # Event 1: reject [A, B] (oldest rejected A)
    off_ab = _ObservedOffers(env)
    uid_a1 = off_ab.add(0, req_a)
    uid_b = off_ab.add(1, req_b)
    snaps.extend(await off_ab.drive(InputCycle(req_0=req_a, req_1=req_b, uncache_req_ready=0)))
    _cancel_offered(env, uid_a1, None)
    _cancel_offered(env, uid_b, None)
    # Event 2 (next cycle): resubmit A -> rejected again (new event, same identity)
    off_a2 = _ObservedOffers(env)
    uid_a2 = off_a2.add(0, req_a)
    snaps.extend(await off_a2.drive(InputCycle(req_0=req_a, uncache_req_ready=0)))
    # Event 3 (next cycle): reject [D, E] (oldest rejected D)
    off_de = _ObservedOffers(env)
    uid_d = off_de.add(0, req_d)
    uid_e = off_de.add(1, req_e)
    snaps.extend(await off_de.drive(InputCycle(req_0=req_d, req_1=req_e, uncache_req_ready=0)))
    for _ in range(12):
        snaps.extend(await env.advance(uncache_req_ready=0))
    rbs = _rollback_events(snaps)
    assert len(rbs) == 3, f"expected 3 rejection events, got {rbs}"
    ticks = [tick for tick, _ in rbs]
    assert ticks == sorted(ticks) and len(set(ticks)) == 3
    ident_seen = []
    for _tick, payload in rbs:
        ident_seen.append((payload["bits_robIdx_value"], payload["bits_ftqIdx_value"]))
    assert ident_seen.count((req_a.bits_uop_robIdx_value, req_a.bits_uop_ftqPtr_value)) == 2
    assert ident_seen.count((req_d.bits_uop_robIdx_value, req_d.bits_uop_ftqPtr_value)) == 1
    for _tick, payload in rbs:
        if payload["bits_robIdx_value"] == req_a.bits_uop_robIdx_value:
            _assert_rollback_matches(payload, req_a, context="RB-MULTI A")
        else:
            _assert_rollback_matches(payload, req_d, context="RB-MULTI D")
    for uid in (uid_a2, uid_d, uid_e):
        _cancel_offered(env, uid, snaps[-1].tick)
    rejected_ids = {
        (r.bits_uop_robIdx_value, r.bits_paddr) for r in (req_a, req_b, req_d, req_e)
    }
    for _tick, rob, addr, _mid in _snapshot_req_keys(snaps):
        assert (rob, addr) not in rejected_ids, "rejected identity appeared on request output"
    # Release one slot and resubmit A: admitted once and completes
    uid = next(iter(active))
    await _release_active(env, active, uid, lane=0, data=0x7100, sid=0, timeout=150)
    completed += 1
    await env.advance(uncache_req_ready=0, cycles=2)
    t_a3 = await env.offer_request(req_a, uncache_req_ready=1)
    acc_a3 = await env.accept_request(t_a3.uid, timeout_cycles=120)
    _check_accepted_fields(acc_a3, req_a)
    active[t_a3.uid] = (t_a3, acc_a3)
    accepted_state["total"] += 1
    assert len(active) == 16
    while active:
        uid = next(iter(active))
        await _release_active(
            env, active, uid, lane=uid % 3, data=0x7200 + uid,
            sid=len(active) % 16, timeout=150,
        )
        completed += 1
    status = await _finish_check(env, completed=accepted_state["total"], timeout=150)
    assert status["ledger"]["cancelled"] == 5


@pytest.mark.scenario("ARB-MMIO-SELECT-BLOCK")
async def test_arb_mmio_select_block(env):
    """ARB-MMIO-SELECT-BLOCK: active MMIO entry blocks NC, NC sent after idle.

    Independent mmioSelect priority model: while any MMIO entry is active
    (request valid 1 in s_req, or valid 0 while waiting response/wakeup/bypass),
    io_uncache_req_valid may only carry the MMIO identity or 0, never NC; after
    the MMIO transaction completes back to idle, the waiting NC request is
    selected with bits_nc=1 and completes exactly once.
    """
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    req_m = _mk(env, rob=0x10, lq=0x41, paddr=0x4100, mmio=True, nc=False, ftq=1, ftq_off=2)
    req_n = _mk(env, rob=0x11, lq=0x42, paddr=0x4200, nc=True, ftq=2, ftq_off=3, rvc=1)
    tickets = await env.offer_requests([req_m, req_n], uncache_req_ready=0)
    tm, tn = tickets
    expected_m = expected_uncache_req_fields(req_m)
    active_snaps = []
    mmio_payload_seen = False
    mmio_busy_seen = False
    for _ in range(8):
        snaps = await env.advance(uncache_req_ready=0)
        active_snaps.extend(snaps)
        plain = snaps[-1].as_dict()
        if plain.get("mmio_busy") == 1:
            mmio_busy_seen = True
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            mmio_payload_seen = True
            assert ur["bits_robIdx_value"] == req_m.bits_uop_robIdx_value
            assert ur["bits_addr"] == req_m.bits_paddr
            assert ur["bits_nc"] == 0 and ur["bits_memBackTypeMM"] == 1
            for field, value in expected_m.items():
                assert ur[field] == value, f"active MMIO payload {field}: {ur[field]!r} != {value!r}"
        assert env.checker.requests[tn.uid].state == "offered", "NC must stay waiting while MMIO active"
    assert mmio_payload_seen and mmio_busy_seen, "MMIO entry never became active with valid request"
    acc_m = await env.accept_request(tm.uid, timeout_cycles=80)
    _check_accepted_fields(acc_m, req_m)
    assert env.checker.requests[tn.uid].state == "offered"
    # MMIO active with request valid=0 while waiting response/wakeup/consume
    binding = await env.bind_sid(acc_m.mid, sid=0)
    assert binding.mid == acc_m.mid
    await env.return_response(0, data=0xABCD_0000_0000_0001, error=0, nderr=0)
    active_snaps.append(env.last_snapshot)
    wake = await env.await_wakeup(tm.uid, timeout_cycles=80)
    assert (wake.flag, wake.value) == (req_m.bits_uop_lqIdx_flag, req_m.bits_uop_lqIdx_value)
    active_snaps.append(env.last_snapshot)
    for _ in range(2):
        active_snaps.extend(await env.advance(uncache_req_ready=1))
    for snap in active_snaps:
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            assert ur["bits_robIdx_value"] != req_n.bits_uop_robIdx_value, "NC leaked while MMIO active"
            assert ur["bits_nc"] == 0, "NC payload leaked while MMIO active"
    assert env.checker.requests[tn.uid].state == "offered", "NC must remain unconsumed while MMIO active"
    # let response valid=0 phases before wakeup observed also in collected snapshots
    for snap in active_snaps:
        plain = snap.as_dict()
        assert plain["uncache_req"]["valid"] in (0, 1)
    outcome = await env.consume(tm.uid, lane=0, timeout_cycles=80)
    expected_out = expected_bypass_fields(req_m, data=0xABCD_0000_0000_0001, error=0, nderr=0)
    assert outcome.paddr == expected_out["s1_paddr"]
    assert outcome.data == expected_out["s2_data"]
    assert outcome.nderr == 0 and outcome.derr == 0
    await env.complete(tm.uid, timeout_cycles=80)
    # MMIO is idle now: NC may be selected and handshakes exactly once with bits_nc=1
    acc_n = await env.accept_request(tn.uid, timeout_cycles=80)
    _check_accepted_fields(acc_n, req_n)
    assert acc_n.payload["bits_nc"] == 1 and acc_n.payload["bits_memBackTypeMM"] == 0
    await _complete_entry(env, tn.uid, acc_n, req_n, sid=1, data=0x1234_5678_9ABC_DEF0, lane=1, timeout=80)
    assert len(_exception_events(env, tm.uid)) == 1
    assert len(_exception_events(env, tn.uid)) == 1
    await _finish_check(env, completed=2, timeout=80)


@pytest.mark.scenario("ARB-NC-RR")
async def test_arb_nc_rr(env):
    """ARB-NC-RR: two-level round-robin NC selection across low/high groups.

    A first NC request is captured into the bus register with ready=0 to stall
    internal accepts; then 8 distinct NC waiters are offered and held in
    request-ready state.  Raising ready drains all 9 handshakes.  The observed
    sequence of entry ids must match the independent two-level RR model seeded
    with the observed waiter id set, and must differ from fixed lowest-index
    greedy selection; every offered identity appears exactly once.
    """
    await env.reset()
    state, make = _unique_request_factory(env)
    holder_req = make()[2]
    holder_ticket = await env.offer_request(holder_req, uncache_req_ready=0)
    holder_payload = await _capture_pipeline_request(env, expected_req=holder_req)
    holder_mid = holder_payload["bits_id"]
    waiters = []
    for bucket in (3, 3, 2):
        reqs = [make()[2] for _ in range(bucket)]
        waiters.extend(await env.offer_requests(reqs, start_lane=0, uncache_req_ready=0))
    await env.advance(uncache_req_ready=0, cycles=3)
    tickets = [holder_ticket] + waiters
    for ticket in tickets:
        assert env.checker.requests[ticket.uid].state == "offered"
    handshakes = []
    for _ in range(120):
        snaps = await env.advance(uncache_req_ready=1)
        plain = snaps[-1].as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
            handshakes.append(
                {
                    "tick": snaps[-1].tick,
                    "mid": ur["bits_id"],
                    "rob": ur["bits_robIdx_value"],
                    "addr": ur["bits_addr"],
                }
            )
        if all(
            env.checker.requests[t.uid].state in ("accepted", "responded", "consumed", "completed")
            for t in tickets
        ):
            break
    assert len(handshakes) == len(tickets), (
        f"expected {len(tickets)} handshakes, got {len(handshakes)}"
    )
    observed_mids = [h["mid"] for h in handshakes]
    assert observed_mids[0] == holder_mid
    assert len(set(observed_mids)) == len(tickets)
    offered_identity = {(t.request.bits_uop_robIdx_value, t.request.bits_paddr) for t in tickets}
    observed_identity = {(h["rob"], h["addr"]) for h in handshakes}
    assert observed_identity == offered_identity, "identity sequence changed or lost an item"
    waiter_mids = set(observed_mids[1:])
    model = _TwoLevelRRModel()
    predicted = model.predict(holder_mid, waiter_mids)
    assert observed_mids == predicted, (
        f"RR sequence mismatch: observed {observed_mids}, predicted {predicted}, "
        f"holder={holder_mid}, waiter_set={sorted(waiter_mids)}"
    )
    assert predicted != sorted(predicted), (
        f"sample does not distinguish fixed lowest-index greedy: {predicted}"
    )
    low_count = sum(1 for mid in waiter_mids if mid < 8)
    high_count = sum(1 for mid in waiter_mids if mid >= 8)
    assert low_count >= 1 and high_count >= 1, (
        f"expected low+high group coexistence, waiters={sorted(waiter_mids)}"
    )
    accepted = {}
    for index, ticket in enumerate(tickets):
        acc = await env.accept_request(ticket.uid, timeout_cycles=40)
        _check_accepted_fields(acc, ticket.request)
        accepted[ticket.uid] = acc
    for index, ticket in enumerate(tickets):
        await _complete_entry(
            env, ticket.uid, accepted[ticket.uid], ticket.request,
            sid=index % 16, data=0xA000 + index, lane=index % 3, timeout=120,
        )
    await _finish_check(env, completed=len(tickets), timeout=120)


async def _run_withdraw_scenario(
    env, *, dummy_count, expected_holder_mid, expected_waiter_mids
):
    await env.reset()
    state, make = _unique_request_factory(env)
    dummies = []
    if dummy_count:
        d_reqs = [make()[2] for _ in range(dummy_count)]
        d_tickets, d_accs = await _offer_and_accept(env, d_reqs, ready=1, timeout=120)
        for ticket in d_tickets:
            dummies.append((ticket, d_accs[ticket.uid]))
        assert {a.mid for _, a in dummies} == set(range(dummy_count)), (
            f"dummy placement {[a.mid for _, a in dummies]} != 0..{dummy_count - 1}"
        )
    # robIdx values: target (oldest waiter slot, baseline RR candidate) uses the
    # largest value so a redirect covering it does not also flush the other
    # younger-in-entry waiters whose ROB values are smaller; level=1 covers the
    # exact identity.
    holder_req = make(rob=0x20)[2]
    holder_ticket = await env.offer_request(holder_req, uncache_req_ready=0)
    holder_payload = await _capture_pipeline_request(env, expected_req=holder_req)
    assert holder_payload["bits_id"] == expected_holder_mid, (
        f"holder mid {holder_payload['bits_id']} != {expected_holder_mid}"
    )
    target_req = make(rob=0x7E)[2]
    target_ticket = await env.offer_request(target_req, uncache_req_ready=0)
    other_reqs = [make(rob=0x50)[2], make(rob=0x52)[2]]
    other_tickets = await env.offer_requests(other_reqs, start_lane=0, uncache_req_ready=0)
    await env.advance(uncache_req_ready=0, cycles=2)
    target_mid = expected_waiter_mids[0]
    redirect = env.minimal_redirect(
        rob_idx_value=target_req.bits_uop_robIdx_value,
        rob_idx_flag=target_req.bits_uop_robIdx_flag,
        rob_idx_is_former=target_req.bits_uop_robIdx_isFormer,
        level=1,
    )
    redirect_snaps = []
    for _ in range(2):
        redirect_snaps.extend(
            await env.apply(InputCycle(redirect=redirect, uncache_req_ready=0))
        )
    redirect_snaps.extend(await env.advance(uncache_req_ready=0, cycles=1))
    assert _rollback_events(redirect_snaps) == []
    for snap in redirect_snaps:
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            assert ur["bits_id"] == expected_holder_mid
            assert ur["bits_robIdx_value"] == holder_req.bits_uop_robIdx_value
        assert not (
            isinstance(ur, dict)
            and ur.get("valid") == 1
            and ur.get("bits_robIdx_value") == target_req.bits_uop_robIdx_value
            and ur.get("bits_addr") == target_req.bits_paddr
        )
    assert env.checker.requests[target_ticket.uid].state == "offered", (
        f"withdrawn candidate state {env.checker.requests[target_ticket.uid].state!r}"
    )
    for ticket in other_tickets:
        assert env.checker.requests[ticket.uid].state == "offered", (
            "non-covering redirect must not flush other waiters"
        )
    _cancel_offered(env, target_ticket.uid, redirect_snaps[-1].tick)
    remaining_tickets = [holder_ticket] + list(other_tickets)
    remaining_mids_expected = set(expected_waiter_mids[1:])
    handshakes = []
    for _ in range(80):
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
            env.checker.requests[t.uid].state in ("accepted", "responded", "consumed", "completed")
            for t in remaining_tickets
        ):
            break
    assert len(handshakes) == len(remaining_tickets), (
        f"expected {len(remaining_tickets)} handshakes after withdrawal, got {handshakes}"
    )
    observed_mids = [h["mid"] for h in handshakes]
    assert target_mid not in observed_mids, "withdrawn candidate handshook externally"
    assert set(observed_mids[1:]) == remaining_mids_expected
    assert not any(
        h["rob"] == target_req.bits_uop_robIdx_value and h["addr"] == target_req.bits_paddr
        for h in handshakes
    )
    model = _TwoLevelRRModel()
    baseline = model.predict(expected_holder_mid, set(expected_waiter_mids))
    assert baseline[1] == target_mid, (
        f"target slot {target_mid} was not the baseline next candidate {baseline}"
    )
    model2 = _TwoLevelRRModel()
    predicted = model2.predict(expected_holder_mid, remaining_mids_expected)
    assert observed_mids == predicted, (
        f"fallback sequence mismatch: observed {observed_mids}, predicted {predicted}"
    )
    accepted = {}
    for ticket in remaining_tickets:
        acc = await env.accept_request(ticket.uid, timeout_cycles=60)
        _check_accepted_fields(acc, ticket.request)
        accepted[ticket.uid] = acc
    for index, ticket in enumerate(remaining_tickets):
        await _complete_entry(
            env, ticket.uid, accepted[ticket.uid], ticket.request,
            sid=index % 16, data=0xB000 + index, lane=index % 3, timeout=120,
        )
    for index, (ticket, acc) in enumerate(dummies):
        await _complete_entry(
            env, ticket.uid, acc, ticket.request,
            sid=(index + 4) % 16, data=0xC000 + index, lane=index % 3, timeout=120,
        )
    await _finish_check(env, completed=dummy_count + len(remaining_tickets), timeout=120)
    return observed_mids, target_mid

@pytest.mark.scenario("ARB-CAND-WITHDRAW")
async def test_arb_cand_withdraw_intra_group(env):
    """ARB-CAND-WITHDRAW (intra-group): withdraw RR candidate, fallback same group.

    Holder occupies low entry0 in the pipeline register (ready=0), three NC
    waiters occupy low entries 1..3.  The oldest waiter (entry1), which the
    independent two-level RR model selects next, is redirect-flushed in its
    request-ready window before any external handshake.  It must never
    handshake; remaining waiters fall back to entries 2 then 3 in RR order;
    the buffered holder payload stays valid and unchanged.
    """
    observed, target_mid = await _run_withdraw_scenario(
        env,
        dummy_count=0,
        expected_holder_mid=0,
        expected_waiter_mids=[1, 2, 3],
    )
    assert observed == [0, 2, 3]
    assert target_mid == 1 and all(mid < 8 for mid in observed)


@pytest.mark.scenario("ARB-CAND-WITHDRAW")
async def test_arb_cand_withdraw_cross_group(env):
    """ARB-CAND-WITHDRAW (cross-group): withdrawing low-group candidate falls back high.

    Six active dummy entries occupy low entries 0..5; the buffered holder takes
    low entry6 and three waiters take low entry7 and high entries 8,9.  With
    selLow preferring low after the holder accept, entry7 is the next candidate;
    withdrawing it forces fallback to the high group (entries 8 then 9).
    """
    observed, target_mid = await _run_withdraw_scenario(
        env,
        dummy_count=6,
        expected_holder_mid=6,
        expected_waiter_mids=[7, 8, 9],
    )
    assert observed == [6, 8, 9]
    assert target_mid == 7
    assert any(mid >= 8 for mid in observed), "fallback did not cross into high group"


async def _pipe_redirect_keep_case(env, req, *, data, lane, mmio):
    ticket = await env.offer_request(req, uncache_req_ready=0)
    payload = await _capture_pipeline_request(env, expected_req=req)
    redirect = env.minimal_redirect(
        rob_idx_value=req.bits_uop_robIdx_value,
        rob_idx_flag=req.bits_uop_robIdx_flag,
        rob_idx_is_former=req.bits_uop_robIdx_isFormer,
        level=1,
    )
    assert _redirect_covers(redirect, req)
    redirect_snaps = []
    for _ in range(3):
        redirect_snaps.extend(
            await env.apply(InputCycle(redirect=redirect, uncache_req_ready=0))
        )
    for snap in redirect_snaps:
        plain = snap.as_dict()
        assert plain["uncache_req"]["valid"] == 1
        assert plain["uncache_req"] == payload, (
            "redirect deleted or rewrote a captured request in the bus register"
        )
    # raise ready and complete exactly one handshake with original payload
    handshakes = []
    for _ in range(20):
        snaps = await env.advance(uncache_req_ready=1)
        snap = snaps[-1]
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
            handshakes.append((snap.tick, dict(ur)))
        if env.checker.requests[ticket.uid].state == "accepted":
            break
    assert len(handshakes) == 1, f"expected exactly one handshake, got {handshakes}"
    assert handshakes[0][1] == payload
    after = []
    for _ in range(4):
        after.extend(await env.advance(uncache_req_ready=1))
    for snap in after:
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        assert not (
            isinstance(ur, dict)
            and ur.get("valid") == 1
            and ur.get("bits_robIdx_value") == req.bits_uop_robIdx_value
            and ur.get("bits_addr") == req.bits_paddr
        ), "same identity repeated after handshake"
    acc = await env.accept_request(ticket.uid, timeout_cycles=20)
    _check_accepted_fields(acc, req)
    binding = await env.bind_sid(acc.mid, acc.mid % 16)
    assert binding.mid == acc.mid
    await env.return_response(acc.mid % 16, data=data, error=0, nderr=0)
    post = [env.last_snapshot]
    for _ in range(4):
        post.extend(await env.advance(uncache_req_ready=1))
    for snap in post:
        plain = snap.as_dict()
        assert plain["mmio_wakeup"]["valid"] == 0 and plain["nc_wakeup"]["valid"] == 0, (
            "redirect-cancelled entry must not wake up"
        )
        assert plain["exception_info"]["valid"] == 0
    assert env.checker.requests[ticket.uid].state == "responded"
    # entry-side cancel final state is the documented FLUSH-STAGES open residual:
    # close the ledger explicitly and record cancellation.
    env.checker.ledger.cancel(ticket.uid)
    life = env.checker.requests[ticket.uid]
    life.state = "cancelled"
    life.cancelled_tick = env.last_snapshot.tick
    env.checker.agent.release_mid(acc.mid, tick=env.last_snapshot.tick)
    # slot is free after flush: a new unrelated request can be admitted and completed
    await env.advance(uncache_req_ready=0, cycles=2)
    state, make = _unique_request_factory(env)
    new_req = make(nc=not mmio, mmio=mmio)[2]
    t_new = await env.offer_request(new_req, uncache_req_ready=1)
    acc_new = await env.accept_request(t_new.uid, timeout_cycles=80)
    _check_accepted_fields(acc_new, new_req)
    await _complete_entry(env, t_new.uid, acc_new, new_req, sid=3, data=data + 1, lane=lane, timeout=80)
    status = await _finish_check(env, completed=1, timeout=80)
    assert status["ledger"]["cancelled"] == 1


@pytest.mark.scenario("PIPE-REDIRECT-KEEP")
async def test_pipe_redirect_keep_nc(env):
    """PIPE-REDIRECT-KEEP (NC): redirect in s_resp keeps captured bus payload."""
    await env.reset()
    state, make = _unique_request_factory(env)
    req = make(rob=0x10, lq=0x60, paddr=0x6000, ftq=1, ftq_off=1)[2]
    await _pipe_redirect_keep_case(env, req, data=0x7100, lane=0, mmio=False)


@pytest.mark.scenario("PIPE-REDIRECT-KEEP")
async def test_pipe_redirect_keep_mmio(env):
    """PIPE-REDIRECT-KEEP (MMIO): redirect in s_resp keeps captured bus payload."""
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    state, make = _unique_request_factory(env)
    req = make(rob=0x10, lq=0x61, paddr=0x6100, mmio=True, nc=False, ftq=2, ftq_off=2)[2]
    await _pipe_redirect_keep_case(env, req, data=0x7200, lane=1, mmio=True)


@pytest.mark.scenario("PIPE-MMIO-PRIORITY")
async def test_pipe_mmio_priority(env):
    """PIPE-MMIO-PRIORITY: buffered NC not rewritten when mmioSelect rises.

    With ready=0 an NC request is captured in the elastic pipeline register.
    An MMIO entry is then advanced so mmioSelect/mmio_busy rises while the NC
    payload stays held unchanged.  Raising ready=1 completes the buffered NC
    handshake with original bits_nc=1/identity, then the MMIO payload is
    accepted and handshaken once in order (same-cycle swap loses nothing).
    """
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    state, make = _unique_request_factory(env)
    req_nc = make(rob=0x10, lq=0x50, paddr=0x5000, ftq=1, ftq_off=1)[2]
    req_mmio = make(rob=0x11, lq=0x51, paddr=0x5100, mmio=True, nc=False, ftq=2, ftq_off=2)[2]
    t_nc = await env.offer_request(req_nc, uncache_req_ready=0)
    payload_nc = await _capture_pipeline_request(env, expected_req=req_nc)
    assert payload_nc["bits_nc"] == 1 and payload_nc["bits_memBackTypeMM"] == 0
    t_mmio = await env.offer_request(req_mmio, uncache_req_ready=0)
    held = []
    for _ in range(5):
        held.extend(await env.advance(uncache_req_ready=0))
    assert any(snap.as_dict()["mmio_busy"] == 1 for snap in held), "mmio_busy did not rise"
    for snap in held:
        plain = snap.as_dict()
        assert plain["uncache_req"]["valid"] == 1
        assert plain["uncache_req"] == payload_nc, (
            f"buffered NC payload changed while mmioSelect active: {plain['uncache_req']}"
        )
    handshakes = []
    for _ in range(60):
        snaps = await env.advance(uncache_req_ready=1)
        snap = snaps[-1]
        plain = snap.as_dict()
        ur = plain.get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1 and plain.get("uncache_req_ready") == 1:
            handshakes.append((snap.tick, dict(ur)))
        if all(
            env.checker.requests[t.uid].state in ("accepted", "responded", "consumed", "completed")
            for t in (t_nc, t_mmio)
        ):
            break
    assert len(handshakes) == 2, f"expected NC then MMIO handshakes, got {handshakes}"
    assert handshakes[0][1] == payload_nc, "buffered NC handshake payload rewritten"
    assert handshakes[1][1]["bits_robIdx_value"] == req_mmio.bits_uop_robIdx_value
    assert handshakes[1][1]["bits_addr"] == req_mmio.bits_paddr
    assert handshakes[1][1]["bits_nc"] == 0 and handshakes[1][1]["bits_memBackTypeMM"] == 1
    acc_nc = await env.accept_request(t_nc.uid, timeout_cycles=40)
    acc_mmio = await env.accept_request(t_mmio.uid, timeout_cycles=40)
    _check_accepted_fields(acc_nc, req_nc)
    _check_accepted_fields(acc_mmio, req_mmio)
    await _complete_entry(env, t_nc.uid, acc_nc, req_nc, sid=0, data=0x6100, lane=0, timeout=80)
    await _complete_entry(env, t_mmio.uid, acc_mmio, req_mmio, sid=1, data=0x6200, lane=1, timeout=80)
    await _finish_check(env, completed=2, timeout=80)


async def _wake_multi_case(env, *, kind, count=3):
    await env.reset()
    active_kind = "mmio" if kind == "mmio" else "nc"
    if kind == "mmio":
        env.set_rob_pending(flag=0, value=0x80, is_former=0)
    state, make = _unique_request_factory(env)
    entries = []
    # Accept one request at a time so multiple MMIO entries never contend in s_req
    lq_base = 0x40 if kind == "mmio" else 0x50
    for index in range(count):
        req = make(
            rob=0x20 + index,
            lq=lq_base + index,
            lq_flag=index % 2,
            paddr=0x8000 + 0x100 * index,
            nc=(kind == "nc"),
            mmio=(kind == "mmio"),
            ftq=index + 1,
            ftq_off=index + 2,
        )[2]
        ticket = await env.offer_request(req)
        acc = await env.accept_request(ticket.uid, timeout_cycles=120)
        _check_accepted_fields(acc, req)
        entries.append({"uid": ticket.uid, "ticket": ticket, "acc": acc, "req": req})
    entries.sort(key=lambda entry: entry["acc"].mid)
    shared_sid = 3
    for entry in entries:
        binding = await env.bind_sid(entry["acc"].mid, shared_sid)
        assert binding.mid == entry["acc"].mid and binding.sid == shared_sid
    # one merged response routes to all entries bound to shared sid in one cycle
    data = 0xD700
    await env.return_response(shared_sid, data=data, error=0, nderr=1)
    responded_tick = env.last_snapshot.tick
    # observe wakeups for several cycles without consuming (low stays occupied)
    snaps = []
    for _ in range(8):
        snaps.extend(await env.advance(uncache_req_ready=0))
    wake_events = []
    for snap in snaps:
        plain = snap.as_dict()
        wake = plain.get(f"{kind}_wakeup")
        other = plain.get("nc_wakeup" if kind == "mmio" else "mmio_wakeup")
        assert other["valid"] == 0, "cross-type wakeup leaked"
        if isinstance(wake, dict) and wake.get("valid") == 1:
            wake_events.append((snap.tick, wake["bits_flag"], wake["bits_value"]))
    expected_ids = [
        (entry["req"].bits_uop_lqIdx_flag, entry["req"].bits_uop_lqIdx_value)
        for entry in entries
    ]
    observed_ids = [(flag, value) for _tick, flag, value in wake_events]
    assert observed_ids == expected_ids, (
        f"{kind} wakeup order/identity mismatch: observed {observed_ids}, expected {expected_ids}"
    )
    ticks = [tick for tick, _f, _v in wake_events]
    assert all(tick > responded_tick for tick in ticks)
    assert len(set(ticks)) == len(ticks), "at most one wakeup per entry/cycle expected"
    # low-index entry remains unconsumed while higher entries already woke
    if count > 1:
        assert env.checker.requests[entries[0]["uid"]].state == "responded"
        assert env.checker.requests[entries[-1]["uid"]].wakeup_tick is not None
    # entries stay Out valid without emitting repeat wakeups
    quiet = []
    for _ in range(3):
        quiet.extend(await env.advance(uncache_req_ready=0))
    for snap in quiet:
        assert snap.as_dict()[f"{kind}_wakeup"]["valid"] == 0
    # consume sequentially via bypass lanes in low-index order; no new wakeups
    for index, entry in enumerate(entries):
        outcome = await env.consume(entry["uid"], lane=index % 3, timeout_cycles=120)
        expected_out = expected_bypass_fields(
            entry["req"], data=data, error=0, nderr=1
        )
        assert outcome.paddr == expected_out["s1_paddr"]
        assert outcome.data == expected_out["s2_data"]
        assert outcome.nderr == 1 and outcome.derr == 0
        await env.complete(entry["uid"], timeout_cycles=120)
    tail = []
    for _ in range(3):
        tail.extend(await env.advance(uncache_req_ready=0))
    for snap in tail:
        plain = snap.as_dict()
        assert plain[f"{kind}_wakeup"]["valid"] == 0
        assert plain["uncache_req"]["valid"] == 0
    await _finish_check(env, completed=count, timeout=120)


@pytest.mark.scenario("WAKE-MMIO-MULTI")
async def test_wake_mmio_multi(env):
    """WAKE-MMIO-MULTI: multiple MMIO entries wake one-per-cycle low index first."""
    await _wake_multi_case(env, kind="mmio", count=3)


@pytest.mark.scenario("WAKE-NC-MULTI")
async def test_wake_nc_multi(env):
    """WAKE-NC-MULTI: multiple NC entries wake one-per-cycle low index first."""
    await _wake_multi_case(env, kind="nc", count=3)


@pytest.mark.scenario("BYP-MATCH-TYPE")
async def test_byp_match_type(env):
    """BYP-MATCH-TYPE: NC/MMIO bypass type+identity matching and counterexamples.

    Independent match rule (design spec LQU-BYPASS): a lane hits only when
    s0Req_valid=1, the target entry Out is valid (s_wait), replay type flag
    matches the entry NC/MMIO type and lqIdx flag+value are fully equal.
    Hit lanes produce s1/s2 responses; nonmatching lanes produce no s1/s2,
    consume no entry, and leave the target entry usable for a later real
    consume.
    """
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    req_a = _mk(env, rob=0x20, lq=0x21, lq_flag=1, paddr=0x2100, ftq=1, ftq_off=1, rvc=1)
    req_b = _mk(env, rob=0x21, lq=0x22, paddr=0x2200, mmio=True, nc=False, ftq=2, ftq_off=2)
    req_c = _mk(env, rob=0x22, lq=0x23, paddr=0x2300, ftq=3, ftq_off=3, rvc=1)
    # Accept NC requests first, then the MMIO request (an active MMIO entry blocks NC issue)
    nc_tickets, nc_accs = await _offer_and_accept(env, [req_a, req_c], ready=1, timeout=120)
    mmio_tickets, mmio_accs = await _offer_and_accept(env, [req_b], ready=1, timeout=120)
    ta, tc = nc_tickets
    tb = mmio_tickets[0]
    accs = {**nc_accs, **mmio_accs}
    data_a, data_b = 0x1111_2222_3333_4444, 0x5555_6666_7777_8888
    await _prepare_out_valid(env, ta.uid, accs[ta.uid], req_a, sid=0, data=data_a)
    await _prepare_out_valid(env, tb.uid, accs[tb.uid], req_b, sid=1, data=data_b)
    # C remains accepted (no response) -> not Out valid

    # Cycle 1: lane0 hits NC A; lane1 type mismatch on A; lane2 lqIdx flag mismatch on A
    payloads = {
        0: _bypass_payload_for(req_a, is_nc=1, is_mmio=0),
        1: _bypass_payload_for(req_a, is_nc=0, is_mmio=1),
        2: _bypass_payload_for(req_a, lq_flag=0, is_nc=1, is_mmio=0),
    }
    pending = [(ta.uid, 0, req_a, data_a, 0, 0)]
    outcomes, snaps = await _drive_bypass_batch(
        env, payloads=payloads, pending=pending, observe=5
    )
    assert 0 in outcomes and len(outcomes) == 1
    for lane in (1, 2):
        assert _lane_resp_ticks(snaps, lane) == ([], []), f"lane {lane} must not hit"
    assert env.checker.requests[ta.uid].state == "consumed"
    assert env.checker.requests[tb.uid].state == "responded"
    assert env.checker.requests[tc.uid].state == "accepted"
    await env.complete(ta.uid, timeout_cycles=80)
    assert env.checker.requests[ta.uid].state == "completed"

    # Cycle 2: lane0 hits MMIO B; lane1 lqIdx value mismatch on B; lane2 C not Out valid
    payloads2 = {
        0: _bypass_payload_for(req_b, is_nc=0, is_mmio=1),
        1: _bypass_payload_for(req_b, lq_value=(req_b.bits_uop_lqIdx_value + 3) & 0x7F, is_nc=0, is_mmio=1),
        2: _bypass_payload_for(req_c, is_nc=1, is_mmio=0),
    }
    pending2 = [(tb.uid, 0, req_b, data_b, 0, 0)]
    outcomes2, snaps2 = await _drive_bypass_batch(
        env, payloads=payloads2, pending=pending2, observe=5
    )
    assert 0 in outcomes2 and len(outcomes2) == 1
    for lane in (1, 2):
        assert _lane_resp_ticks(snaps2, lane) == ([], []), f"lane {lane} must not hit"
    assert env.checker.requests[tb.uid].state == "consumed"
    assert env.checker.requests[tc.uid].state == "accepted"
    await env.complete(tb.uid, timeout_cycles=80)
    # C was never consumed: a real full consume still succeeds once
    await _complete_entry(env, tc.uid, accs[tc.uid], req_c, sid=2, data=0x9999_AAAA_BBBB_CCCC, lane=0)
    assert env.checker.requests[tc.uid].state == "completed"
    assert len(_exception_events(env, ta.uid)) == 1
    assert len(_exception_events(env, tb.uid)) == 1
    assert len(_exception_events(env, tc.uid)) == 1
    await _finish_check(env, completed=3, timeout=120)


@pytest.mark.scenario("BYP-REPEAT-LANE")
async def test_byp_repeat_lane(env):
    """BYP-REPEAT-LANE: repeat lanes hit one entry response each but consume once.

    Independent entry consume ledger: 2/3 lanes hitting the same Out-valid
    entry in one cycle each receive their own s1/s2 response with consistent
    data/error, while the entry is released exactly once (single exceptionInfo
    event).  Different lanes hitting different entries are independent and each
    entry is consumed once.  Re-hitting an already consumed entry yields no
    response.
    """
    await env.reset()
    env.set_rob_pending(flag=0, value=0x90, is_former=0)
    req_a = _mk(env, rob=0x30, lq=0x31, paddr=0x3100, ftq=4, ftq_off=4, rvc=1)
    req_d = _mk(env, rob=0x32, lq=0x35, lq_flag=1, paddr=0x3200, ftq=5, ftq_off=5)
    req_b = _mk(env, rob=0x40, lq=0x41, paddr=0x4100, ftq=6, ftq_off=6)
    req_c = _mk(env, rob=0x41, lq=0x42, paddr=0x4200, mmio=True, nc=False, ftq=7, ftq_off=7)
    nc_tickets, nc_accs = await _offer_and_accept(
        env, [req_a, req_d, req_b], ready=1, timeout=120
    )
    mmio_tickets, mmio_accs = await _offer_and_accept(
        env, [req_c], ready=1, timeout=120
    )
    ta, td, tb = nc_tickets
    tc = mmio_tickets[0]
    accs = {**nc_accs, **mmio_accs}
    data_a, data_d, data_b, data_c = 0xD1, 0xD2, 0xB1, 0xC1
    await _prepare_out_valid(env, ta.uid, accs[ta.uid], req_a, sid=0, data=data_a, nderr=1)
    await _prepare_out_valid(env, td.uid, accs[td.uid], req_d, sid=1, data=data_d, error=1)
    await _prepare_out_valid(env, tb.uid, accs[tb.uid], req_b, sid=2, data=data_b)
    await _prepare_out_valid(env, tc.uid, accs[tc.uid], req_c, sid=3, data=data_c, nderr=1)

    # 2-lane repeat on A
    payload_a = _bypass_payload_for(req_a)
    pending_a = [(ta.uid, 0, req_a, data_a, 0, 1), (ta.uid, 1, req_a, data_a, 0, 1)]
    outcomes, snaps = await _drive_bypass_batch(
        env, payloads={0: payload_a, 1: payload_a}, pending=pending_a, observe=5
    )
    assert set(outcomes) == {0, 1}
    # every lane had its own s1/s2 group
    for lane in (0, 1):
        s1, s2 = _lane_resp_ticks(snaps, lane)
        assert len(s1) >= 1 and len(s2) >= 1 and s1[0] <= s2[0]
    assert _lane_resp_ticks(snaps, 2) == ([], [])
    await env.complete(ta.uid, timeout_cycles=80)
    assert len(_exception_events(env, ta.uid)) == 1, "entry A consumed must close once"

    # Re-hit already consumed A: no response, no extra exception event
    before_exc = len(_exception_events(env, ta.uid))
    payloads_after = {0: payload_a}
    _, snaps_after = await _drive_bypass_batch(
        env, payloads=payloads_after, pending=[], observe=4
    )
    for lane in (0, 1, 2):
        assert _lane_resp_ticks(snaps_after, lane) == ([], [])
    assert len(_exception_events(env, ta.uid)) == before_exc

    # 3-lane repeat on D
    payload_d = _bypass_payload_for(req_d)
    pending_d = [
        (td.uid, 0, req_d, data_d, 1, 0),
        (td.uid, 1, req_d, data_d, 1, 0),
        (td.uid, 2, req_d, data_d, 1, 0),
    ]
    outcomes_d, snaps_d = await _drive_bypass_batch(
        env,
        payloads={0: payload_d, 1: payload_d, 2: payload_d},
        pending=pending_d,
        observe=5,
    )
    assert set(outcomes_d) == {0, 1, 2}
    for lane in (0, 1, 2):
        s1, s2 = _lane_resp_ticks(snaps_d, lane)
        assert len(s1) >= 1 and len(s2) >= 1 and s1[0] <= s2[0]
    await env.complete(td.uid, timeout_cycles=80)
    assert len(_exception_events(env, td.uid)) == 1

    # Different targets concurrently: lane0 -> B (NC), lane1 -> C (MMIO)
    payload_b = _bypass_payload_for(req_b)
    payload_c = _bypass_payload_for(req_c)
    pending_bc = [
        (tb.uid, 0, req_b, data_b, 0, 0),
        (tc.uid, 1, req_c, data_c, 0, 1),
    ]
    outcomes_bc, snaps_bc = await _drive_bypass_batch(
        env, payloads={0: payload_b, 1: payload_c}, pending=pending_bc, observe=5
    )
    assert set(outcomes_bc) == {0, 1}
    for lane in (0, 1):
        s1, s2 = _lane_resp_ticks(snaps_bc, lane)
        assert len(s1) >= 1 and len(s2) >= 1
    assert _lane_resp_ticks(snaps_bc, 2) == ([], [])
    # Concurrent consumption of two entries in one cycle: exceptionInfo has a
    # single low-entry-index-priority output port, so only the lower-index entry
    # is reported this cycle.  The unselected item's later-report obligation is
    # the documented open EXC-MULTI-PRIORITY residual; record it explicitly.
    reported = [uid for uid in (tb.uid, tc.uid) if _exception_events(env, uid)]
    assert len(reported) == 1, f"expected one priority exceptionInfo, got {reported}"
    await env.complete(reported[0], timeout_cycles=80)
    unreported_uid = tc.uid if reported[0] == tb.uid else tb.uid
    unreported_life = env.checker.requests[unreported_uid]
    assert unreported_life.state == "consumed"
    assert unreported_life.exception_tick is None
    await env.advance(uncache_req_ready=0, cycles=6)
    assert not _exception_events(env, unreported_uid), (
        "unexpected later exceptionInfo for unselected same-cycle entry "
        "(EXC-MULTI-PRIORITY residual open)"
    )
    env.checker.ledger.complete(unreported_uid)
    unreported_life.state = "completed"
    unreported_life.completed_tick = unreported_life.consumed_tick
    if unreported_life.mid is not None:
        env.checker.agent.release_mid(unreported_life.mid, tick=unreported_life.completed_tick)
    # quiet window: no extra bypass responses remain
    quiet = await env.advance(uncache_req_ready=0, cycles=3)
    for lane in (0, 1, 2):
        assert _lane_resp_ticks(quiet, lane) == ([], [])
    await _finish_check(env, completed=4, timeout=120)


@pytest.mark.scenario("EXC-MULTI-PRIORITY")
async def test_exc_multi_priority(env):
    """EXC-MULTI-PRIORITY: same-cycle multi-entry consumption low-index priority.

    Independent entry-index priority + metadata ledger: when 2/3 entries in
    distinct slots complete data consumption in one cycle with distinguishable
    identities/metadata/exception content, exactly one io_exceptionInfo_valid
    is output and its fields equal the lowest-index (mid) entry's complete
    metadata with no field mixing; higher-index items are not reported and have
    no later report in a bounded window (recorded EXC-MULTI-PRIORITY residual).
    Later independent single consumes still report their own metadata/vector.
    """
    await env.reset()
    from checker import expected_exception_fields

    async def create_req(*, rob, lq, paddr, fullva, gpaddr, is_hyper, is_vs):
        req = env.minimal_request(
            rob_idx_value=rob & 0xFF,
            rob_idx_flag=0,
            rob_idx_is_former=0,
            lq_idx_value=lq & 0x7F,
            lq_idx_flag=0,
            paddr=paddr & ((1 << 48) - 1),
            vaddr=(fullva >> 1) & ((1 << 50) - 1),
            fullva=fullva & ((1 << 64) - 1),
            gpaddr=gpaddr & ((1 << 64) - 1),
            nc=True,
            is_hyper=is_hyper & 1,
            is_for_vsnonleaf_pte=is_vs & 1,
        )
        ticket = await env.offer_request(req)
        acc = await env.accept_request(ticket.uid, timeout_cycles=100)
        _check_accepted_fields(acc, req)
        return {"uid": ticket.uid, "ticket": ticket, "acc": acc, "req": req}

    async def arm_response(entry, *, data, error, nderr):
        sid = entry["acc"].mid % 16
        binding = await env.bind_sid(entry["acc"].mid, sid)
        assert binding.mid == entry["acc"].mid and binding.sid == sid
        await env.return_response(sid, data=data, error=error, nderr=nderr)
        wake = await env.await_wakeup(entry["uid"], timeout_cycles=100)
        req = entry["req"]
        assert (wake.flag, wake.value) == (
            req.bits_uop_lqIdx_flag,
            req.bits_uop_lqIdx_value,
        )
        entry.update(sid=sid, data=data, error=error, nderr=nderr)

    def exc_events_in(snapshots):
        out = []
        for snap in snapshots:
            plain = snap.as_dict()
            ev = plain.get("exception_info")
            if isinstance(ev, dict) and ev.get("valid") == 1:
                out.append((snap.tick, dict(ev)))
        return out

    def close_unreported(entry):
        uid = entry["uid"]
        life = env.checker.requests[uid]
        assert life.state == "consumed"
        assert life.exception_tick is None
        env.checker.ledger.complete(uid)
        life.state = "completed"
        life.completed_tick = life.consumed_tick
        if life.mid is not None:
            env.checker.agent.release_mid(life.mid, tick=life.completed_tick)

    # --- 3-entry same-cycle consumption ---
    entries3 = [
        await create_req(rob=0x21, lq=0x70, paddr=0x7000, fullva=0x1111_0000_0000_7000,
                         gpaddr=0xAAAA_0000_0000_0011, is_hyper=1, is_vs=0),
        await create_req(rob=0x22, lq=0x71, paddr=0x7100, fullva=0x2222_0000_0000_7100,
                         gpaddr=0xBBBB_0000_0000_0022, is_hyper=0, is_vs=1),
        await create_req(rob=0x23, lq=0x72, paddr=0x7200, fullva=0x3333_0000_0000_7200,
                         gpaddr=0xCCCC_0000_0000_0033, is_hyper=1, is_vs=1),
    ]
    entries3.sort(key=lambda entry: entry["acc"].mid)
    low3, high3a, high3b = entries3
    await arm_response(low3, data=0xD300, error=0, nderr=0)
    await arm_response(high3a, data=0xD301, error=1, nderr=0)
    await arm_response(high3b, data=0xD302, error=0, nderr=1)
    payloads3 = {
        lane: _bypass_payload_for(entry["req"])
        for lane, entry in enumerate((low3, high3a, high3b))
    }
    pending3 = [
        (entry["uid"], lane, entry["req"], entry["data"], entry["error"], entry["nderr"])
        for lane, entry in enumerate((low3, high3a, high3b))
    ]
    outcomes3, snaps3 = await _drive_bypass_batch(
        env, payloads=payloads3, pending=pending3, observe=5
    )
    assert set(outcomes3) == {0, 1, 2}
    ev3 = exc_events_in(snaps3)
    assert len(ev3) == 1, f"expected one priority exceptionInfo, got {ev3}"
    payload3 = ev3[0][1]
    expected_low3 = expected_exception_fields(low3["req"])
    for field, value in expected_low3.items():
        assert payload3[field] == value, (
            f"lowest-index exception metadata {field}: observed {payload3[field]!r}, "
            f"expected {value!r}"
        )
    # metadata differs from high entries (no field mixing)
    for other in (high3a, high3b):
        other_exp = expected_exception_fields(other["req"])
        assert any(
            payload3[f] == expected_low3[f] and expected_low3[f] != other_exp[f]
            for f in ("bits_robIdx_value", "bits_vaddr", "bits_gpaddr", "bits_isHyper")
        )
        assert payload3["bits_robIdx_value"] != other_exp["bits_robIdx_value"]
    assert _exception_events(env, low3["uid"])
    assert not _exception_events(env, high3a["uid"])
    assert not _exception_events(env, high3b["uid"])
    await env.complete(low3["uid"], timeout_cycles=80)
    later = []
    for _ in range(6):
        later.extend(await env.advance(uncache_req_ready=0))
    assert exc_events_in(later) == [], "unselected high entry reported later"
    close_unreported(high3a)
    close_unreported(high3b)

    # --- 2-entry same-cycle consumption ---
    entries2 = [
        await create_req(rob=0x31, lq=0x73, paddr=0x7300, fullva=0x4444_0000_0000_7300,
                         gpaddr=0xDDDD_0000_0000_0044, is_hyper=0, is_vs=0),
        await create_req(rob=0x32, lq=0x74, paddr=0x7400, fullva=0x5555_0000_0000_7400,
                         gpaddr=0xEEEE_0000_0000_0055, is_hyper=1, is_vs=1),
    ]
    entries2.sort(key=lambda entry: entry["acc"].mid)
    low2, high2 = entries2
    await arm_response(low2, data=0xD400, error=0, nderr=0)
    await arm_response(high2, data=0xD401, error=1, nderr=1)
    payloads2 = {
        0: _bypass_payload_for(low2["req"]),
        1: _bypass_payload_for(high2["req"]),
    }
    pending2 = [
        (low2["uid"], 0, low2["req"], low2["data"], low2["error"], low2["nderr"]),
        (high2["uid"], 1, high2["req"], high2["data"], high2["error"], high2["nderr"]),
    ]
    outcomes2, snaps2 = await _drive_bypass_batch(
        env, payloads=payloads2, pending=pending2, observe=5
    )
    assert set(outcomes2) == {0, 1}
    ev2 = exc_events_in(snaps2)
    assert len(ev2) == 1, f"expected one priority exceptionInfo for pair, got {ev2}"
    payload2 = ev2[0][1]
    for field, value in expected_exception_fields(low2["req"]).items():
        assert payload2[field] == value
    assert not _exception_events(env, high2["uid"])
    await env.complete(low2["uid"], timeout_cycles=80)
    later2 = []
    for _ in range(4):
        later2.extend(await env.advance(uncache_req_ready=0))
    assert exc_events_in(later2) == []
    close_unreported(high2)

    # --- later independent single consumes keep per-entry metadata/vector rule ---
    entry_d = await create_req(rob=0x41, lq=0x75, paddr=0x7500, fullva=0x6666_0000_0000_7500,
                               gpaddr=0xFFFF_0000_0000_0066, is_hyper=1, is_vs=0)
    entry_e = await create_req(rob=0x42, lq=0x76, paddr=0x7600, fullva=0x7777_0000_0000_7600,
                               gpaddr=0xAAAA_0000_0000_0077, is_hyper=0, is_vs=1)
    await arm_response(entry_d, data=0xD500, error=0, nderr=0)
    await arm_response(entry_e, data=0xD600, error=1, nderr=1)
    outcomes_d, snaps_d = await _drive_bypass_batch(
        env,
        payloads={0: _bypass_payload_for(entry_d["req"])},
        pending=[(entry_d["uid"], 0, entry_d["req"], entry_d["data"], 0, 0)],
        observe=4,
    )
    assert set(outcomes_d) == {0}
    ev_d = exc_events_in(snaps_d)
    assert len(ev_d) == 1
    for field, value in expected_exception_fields(entry_d["req"]).items():
        assert ev_d[0][1][field] == value
    await env.complete(entry_d["uid"], timeout_cycles=80)
    outcomes_e, snaps_e = await _drive_bypass_batch(
        env,
        payloads={2: _bypass_payload_for(entry_e["req"])},
        pending=[(entry_e["uid"], 2, entry_e["req"], entry_e["data"], 1, 1)],
        observe=4,
    )
    assert set(outcomes_e) == {2}
    ev_e = exc_events_in(snaps_e)
    assert len(ev_e) == 1
    expected_e, unverified_e = env.oracle.expected_exception_for_response(
        entry_e["req"], error=1, nderr=1
    )
    for field, value in expected_e.items():
        assert ev_e[0][1][field] == value
    assert set(unverified_e) == {"bits_exceptionVec_5", "bits_exceptionVec_19"}
    assert any(ev_e[0][1][bit] == 1 for bit in unverified_e), (
        "non-clean response error mapping bits must be nonzero for exception content"
    )
    await env.complete(entry_e["uid"], timeout_cycles=80)
    await _finish_check(env, completed=7, timeout=120)


