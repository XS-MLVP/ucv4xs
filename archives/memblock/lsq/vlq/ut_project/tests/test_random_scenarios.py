"""Constrained-random real-DUT scenarios for VirtualLoadQueue.

Every random node derives its deterministic Python RNG from the requested
native seed recorded by the root fixture, and the same seed is forwarded to the
native DUT constructor by conftest.py.  Stimulus is generated inside the
documented legal input domain using the independent ledger state only for
legality checks (never for expected values).  Every rising edge is compared by
VLQScenario/VLQLedgerModel and every allocated identity is settled through the
per-identity obligation tracker.
"""

from __future__ import annotations

import random

import pytest

from env import (
    DISPATCH_WIDTH,
    LQ_SLOT_COUNT,
    MAX_NUM_LS_ELEM,
    build_dispatch_request,
    build_redirect_request,
    build_writeback_request,
)
from vlq_scenario_support import VLQScenario, _need_flush, ptr_of

ROB_SIZE = 160
ROB_HALF_RING = ROB_SIZE // 2


def _seed(request):
    for name, value in request.node.user_properties:
        if name == "toffee_ut_seed":
            return int(value)
    raise AssertionError("native fixture did not record toffee_ut_seed")


def _rob_ptr(serial):
    serial = int(serial)
    return (serial // ROB_SIZE) % 2, serial % ROB_SIZE


def _random_parts(rng, total, count):
    assert 0 <= total <= count * MAX_NUM_LS_ELEM
    parts = []
    rem = total
    for index in range(count):
        left = count - index - 1
        lo = max(0, rem - left * MAX_NUM_LS_ELEM)
        hi = min(MAX_NUM_LS_ELEM, rem)
        if lo == 0 and rng.random() < 0.18:
            part = 0
        elif hi == MAX_NUM_LS_ELEM and rng.random() < 0.18:
            part = MAX_NUM_LS_ELEM
        else:
            part = rng.randint(lo, hi)
        parts.append(part)
        rem -= part
    assert rem == 0
    return parts


def _lanes_for(rng, k):
    if k == DISPATCH_WIDTH and rng.random() < 0.5:
        return list(range(DISPATCH_WIDTH))
    return sorted(rng.sample(range(DISPATCH_WIDTH), k))


def _specs_from_parts(lanes, parts):
    return [
        {"lane": lane, "num_ls_elem": int(part)}
        for lane, part in zip(lanes, parts)
    ]


class RandomStimulus:
    """Legal-domain stimulus generator bound to one VLQScenario ledger."""

    def __init__(self, sc, rng):
        self.sc = sc
        self.rng = rng
        self.rob_next = 0
        self.rob_live = {}
        self.prev_redirect = False
        self.prev_stall = 0

    def can_dispatch(self):
        return not self.prev_redirect and not self.prev_stall

    def plan_rob(self, count, *, allow_former_latter=False, force_pair=False):
        live = list(self.rob_live.values())
        oldest = min(live) if live else None
        serial = self.rob_next
        out = []
        if force_pair and count >= 2:
            if oldest is not None and serial - oldest >= ROB_HALF_RING:
                return None
            out.append((serial, 1))
            out.append((serial, 0))
            serial += 1
        while len(out) < count:
            if oldest is not None and serial - oldest >= ROB_HALF_RING:
                return None
            if (
                allow_former_latter
                and (count - len(out)) >= 2
                and self.rng.random() < 0.4
            ):
                out.append((serial, 1))
                out.append((serial, 0))
                serial += 1
            else:
                out.append((serial, 0))
                serial += 1
        if oldest is not None and (serial - 1) - oldest >= ROB_HALF_RING:
            return None
        return out, serial

    def build_dispatch_request(self, specs, rob_plan):
        ordered = sorted(specs, key=lambda item: item["lane"])
        cursor = self.sc.model.abs_enq
        lanes = {}
        plan = []
        for spec, (rob_serial, is_former) in zip(ordered, rob_plan):
            lane = int(spec["lane"])
            num = int(spec["num_ls_elem"])
            lq_flag, lq_value = ptr_of(cursor)
            rob_flag, rob_value = _rob_ptr(rob_serial)
            lanes[lane] = {
                "valid": 1,
                "rob_flag": rob_flag,
                "rob_value": rob_value,
                "is_former": int(is_former),
                "lq_flag": lq_flag,
                "lq_value": lq_value,
                "num_ls_elem": num,
            }
            plan.append((lane, cursor, num, rob_serial))
            cursor += num
        request = build_dispatch_request(lanes)
        self.sc.model.validate_dispatch_request(request)
        return request, plan

    async def emit(
        self,
        *,
        dispatch_specs=None,
        rob_plan=None,
        next_rob=None,
        writeback_specs=None,
        redirect_specs=None,
        dispatch_request=None,
        writeback_request=None,
        redirect_request=None,
    ):
        plan = None
        if dispatch_request is None and dispatch_specs is not None:
            if rob_plan is None:
                raise AssertionError("rob_plan required with dispatch_specs")
            if not self.can_dispatch():
                raise AssertionError(
                    "dispatch attempted while blocked by previous redirect/stall"
                )
            dispatch_request, plan = self.build_dispatch_request(dispatch_specs, rob_plan)
        if writeback_request is None and writeback_specs is not None:
            writeback_request = self.sc.build_writeback(writeback_specs)
        if redirect_request is None and redirect_specs is not None:
            redirect_request = self.sc.build_redirect(**redirect_specs)
        outcome, actual, transition = await self.sc.step(
            dispatch=dispatch_request,
            writeback=writeback_request,
            redirect=redirect_request,
        )
        if plan is not None:
            self.rob_next = int(next_rob)
            for _lane, start, num, rob_serial in plan:
                for offset in range(num):
                    serial = start + offset
                    slot = self.sc.model.slots.get(serial % LQ_SLOT_COUNT)
                    if slot is not None and slot.serial == serial:
                        self.rob_live[slot.uid] = rob_serial
            expected_lanes = tuple(lane for lane, _, _, _ in plan)
            if outcome.accepted.dispatch_lanes != expected_lanes:
                raise AssertionError(
                    "random dispatch accepted lanes %r != %r"
                    % (outcome.accepted.dispatch_lanes, expected_lanes)
                )
            expected_streams = sum(num for _, _, num, _ in plan)
            if outcome.accepted.dispatch_streams != expected_streams:
                raise AssertionError(
                    "random dispatch accepted streams %d != %d"
                    % (outcome.accepted.dispatch_streams, expected_streams)
                )
        if writeback_specs is not None:
            expected_entries = tuple(
                sorted(int(spec["entry"]) for spec in writeback_specs)
            )
            if outcome.accepted.writeback_entries != expected_entries:
                raise AssertionError("random writeback accepted entries mismatch")
        if redirect_request is not None:
            expected_redirect = bool(redirect_request["valid"])
            if outcome.accepted.redirect is not expected_redirect:
                raise AssertionError("random redirect acceptance mismatch")
        for uid in transition.cancelled_uids:
            self.rob_live.pop(uid, None)
        for uid in transition.published_uids:
            self.rob_live.pop(uid, None)
        self.prev_redirect = bool(
            redirect_request is not None and redirect_request.get("valid")
        )
        self.prev_stall = int(actual["lq_recover_stall"])
        return outcome, actual, transition

    def uncompleted_slots(self):
        return sorted(
            [
                (phys, slot)
                for phys, slot in self.sc.model.slots.items()
                if not slot.completed
            ],
            key=lambda item: item[1].serial,
        )

    def random_writeback_specs(self, targets, *, gating=None):
        specs = []
        for index, (phys, _slot) in enumerate(targets):
            uav, nr = (1, 0) if gating is None else gating
            specs.append(
                {
                    "entry": index,
                    "lq_idx_value": int(phys),
                    "update_addr_valid": int(uav),
                    "need_rep": int(nr),
                }
            )
        return specs

    def phys_of_serial(self, serial):
        slot = self.sc.model.slot_for_serial(serial)
        if slot is None:
            raise AssertionError("serial %d is not a live lifecycle" % serial)
        return serial % LQ_SLOT_COUNT, slot

    async def complete_serials(self, serials, *, batch_max=3):
        serials = list(serials)
        for start in range(0, len(serials), batch_max):
            chunk = serials[start : start + batch_max]
            targets = [self.phys_of_serial(s) for s in chunk]
            await self.emit(writeback_specs=self.random_writeback_specs(targets))

    async def complete_and_drain(self, rng, *, max_cycles=512):
        cycles = 0
        while (
            self.sc.model.slots
            or self.sc.model.prepared
            or self.sc.model._prepared_slots
        ):
            cycles += 1
            assert cycles <= max_cycles, "drain exceeded bounded cycle budget"
            uncompleted = self.uncompleted_slots()
            if uncompleted:
                rng.shuffle(uncompleted)
                batch = uncompleted[: rng.randint(1, 3)]
                await self.emit(
                    writeback_specs=self.random_writeback_specs(batch)
                )
            else:
                await self.emit()
        for _ in range(2):
            await self.emit()
        assert self.sc.model.is_settled()

    def live_rob_serials(self):
        serials = set()
        for slot in self.sc.model.slots.values():
            if slot.uid in self.rob_live:
                serials.add(self.rob_live[slot.uid])
        return sorted(serials)


async def _allocate_streams(
    stim, total, *, allow_zero=True, max_cycles=16, force_all8=False
):
    rng = stim.rng
    remaining = total
    first_cycle = True
    cycles = 0
    while remaining > 0:
        cycles += 1
        assert cycles <= max_cycles, "allocation exceeded cycle budget"
        live = len(stim.sc.model.slots)
        capacity = LQ_SLOT_COUNT - live
        chosen = None
        for _attempt in range(12):
            if force_all8 and first_cycle:
                k = DISPATCH_WIDTH
            elif not allow_zero:
                k = rng.randint(1, min(DISPATCH_WIDTH, remaining))
            else:
                k = rng.randint(1, DISPATCH_WIDTH)
            chunk = min(remaining, k * MAX_NUM_LS_ELEM)
            if chunk > capacity:
                continue
            if not allow_zero and chunk < k:
                continue
            plan_res = stim.plan_rob(k)
            if plan_res is None:
                continue
            lanes = _lanes_for(rng, k)
            parts = _random_parts(rng, chunk, k)
            specs = _specs_from_parts(lanes, parts)
            chosen = (specs, plan_res)
            break
        if chosen is None:
            raise AssertionError(
                "no legal dispatch room (capacity=%d remaining=%d)" % (capacity, remaining)
            )
        specs, (rob_plan, next_rob) = chosen
        await stim.emit(dispatch_specs=specs, rob_plan=rob_plan, next_rob=next_rob)
        remaining -= sum(spec["num_ls_elem"] for spec in specs)
        first_cycle = False


async def _wait_for_deq(stim, target, *, max_cycles=12):
    for _ in range(max_cycles):
        if (
            stim.sc.model.abs_deq >= target
            and stim.sc.model.prepared == 0
            and not stim.sc.model._prepared_slots
        ):
            await stim.emit()
            return
        await stim.emit()
    raise AssertionError("deq did not reach %d within bounded window" % target)


async def _observe_recovered(stim, rng, *, writebacks=True, max_cycles=24):
    for _ in range(max_cycles):
        wb_specs = None
        if writebacks:
            uncompleted = stim.uncompleted_slots()
            if uncompleted and rng.random() < 0.5:
                rng.shuffle(uncompleted)
                count = rng.randint(1, min(3, len(uncompleted)))
                wb_specs = stim.random_writeback_specs(uncompleted[:count])
        _, actual, _ = await stim.emit(writeback_specs=wb_specs)
        if (
            actual["lq_recover_stall"] == 0
            and actual["lq_redirect_valid"] == 0
            and not stim.sc.model.last_cycle_redirect
            and not stim.sc.model.last_last_cycle_redirect
        ):
            return
    raise AssertionError("recovery did not settle within %d cycles" % max_cycles)


def _toxic_requests(rng):
    enq_lanes = {}
    for lane in rng.sample(range(DISPATCH_WIDTH), rng.randint(1, 3)):
        enq_lanes[lane] = {
            "valid": 0,
            "rob_flag": rng.randint(0, 1),
            "rob_value": rng.randint(1, 255),
            "is_former": rng.randint(0, 1),
            "lq_flag": rng.randint(0, 1),
            "lq_value": rng.randint(0, LQ_SLOT_COUNT - 1),
            "num_ls_elem": rng.randint(0, MAX_NUM_LS_ELEM),
        }
    wb_entries = {}
    for entry in rng.sample(range(3), rng.randint(1, 2)):
        wb_entries[entry] = {
            "valid": 0,
            "lq_idx_value": rng.randint(0, LQ_SLOT_COUNT - 1),
            "update_addr_valid": rng.randint(0, 1),
            "need_rep": rng.randint(0, 1),
        }
    redirect = {
        "valid": 0,
        "level": rng.randint(0, 1),
        "rob_flag": rng.randint(0, 1),
        "rob_value": rng.randint(1, ROB_SIZE - 1),
        "is_former": rng.randint(0, 1),
    }
    return (
        build_dispatch_request(enq_lanes),
        build_writeback_request(wb_entries),
        build_redirect_request(redirect),
    )


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SINGLE")
@pytest.mark.scenario("S-ALLOC-MULTI")
@pytest.mark.scenario("S-ALLOC-ZERO-SPARSE")
@pytest.mark.scenario("S-ALLOC-ALL8")
@pytest.mark.scenario("S-COMPLETE-NORMAL")
@pytest.mark.scenario("S-COMPLETE-NEEDREP")
@pytest.mark.scenario("S-COMPLETE-NOADDR")
@pytest.mark.scenario("S-COMPLETE-BOTH")
@pytest.mark.scenario("S-ORDER-OOO")
@pytest.mark.scenario("S-ORDER-PARTIAL")
@pytest.mark.scenario("S-ORDER-MAX8")
@pytest.mark.scenario("S-TIMING-PHASE")
@pytest.mark.scenario("S-TIMING-SAMECYCLE-WB")
@pytest.mark.scenario("S-TIMING-CONT-BATCH")
@pytest.mark.scenario("S-IDLE-OCCUPIED")
@pytest.mark.scenario("S-IDLE-TOXIC")
async def test_random_mixed_dispatch_complete_release(env, request):
    seed = _seed(request)
    rng = random.Random("%d:mixed" % seed)
    sc = await VLQScenario(env).start()
    stim = RandomStimulus(sc, rng)

    # Phase 1: random all-8 (with 16 and 0 streams), sparse and single-lane dispatch.
    nums = [16, 0] + [rng.randint(0, 10) for _ in range(6)]
    rng.shuffle(nums)
    specs = _specs_from_parts(list(range(DISPATCH_WIDTH)), nums)
    plan_res = stim.plan_rob(len(specs))
    assert plan_res is not None
    await stim.emit(dispatch_specs=specs, rob_plan=plan_res[0], next_rob=plan_res[1])

    k_sparse = rng.randint(2, 4)
    lanes = _lanes_for(rng, k_sparse)
    parts = _random_parts(rng, rng.randint(1, min(12, k_sparse * 8)), k_sparse)
    if all(part > 0 for part in parts):
        parts[rng.randrange(k_sparse)] = 0
    specs = _specs_from_parts(lanes, parts)
    plan_res = stim.plan_rob(len(specs))
    assert plan_res is not None
    await stim.emit(dispatch_specs=specs, rob_plan=plan_res[0], next_rob=plan_res[1])

    specs = _specs_from_parts([rng.randrange(DISPATCH_WIDTH)], [rng.randint(1, 8)])
    plan_res = stim.plan_rob(1)
    assert plan_res is not None
    await stim.emit(dispatch_specs=specs, rob_plan=plan_res[0], next_rob=plan_res[1])
    assert sc.model.live_count() >= 4

    # Phase 2: repeated suppressed writebacks to the head (need_rep / noaddr / both).
    head_serial = sc.model.abs_deq
    head_slot = sc.model.slot_for_serial(head_serial)
    assert head_slot is not None and not head_slot.completed
    head_phys = head_serial % LQ_SLOT_COUNT
    gating_cases = [(1, 1), (0, 0), (0, 1)]
    rng.shuffle(gating_cases)
    ptr_before = ptr_of(head_serial)
    releases_before = len(sc.release_events)
    for uav, nr in gating_cases:
        _, actual, transition = await stim.emit(
            writeback_specs=[
                {
                    "entry": 0,
                    "lq_idx_value": head_phys,
                    "update_addr_valid": uav,
                    "need_rep": nr,
                }
            ]
        )
        assert transition.completed_targets == ()
        assert actual["lq_deq_valid"] == 0
        assert (actual["ld_wb_ptr_flag"], actual["ld_wb_ptr_value"]) == ptr_before
    uav, nr = rng.choice(gating_cases)
    await stim.emit(
        writeback_specs=[
            {
                "entry": 0,
                "lq_idx_value": head_phys,
                "update_addr_valid": uav,
                "need_rep": nr,
            }
        ]
    )
    for _ in range(3):
        _, actual, _ = await stim.emit()
        assert actual["lq_deq_valid"] == 0
        assert (actual["ld_wb_ptr_flag"], actual["ld_wb_ptr_value"]) == ptr_before
    assert sc.model.abs_deq == head_serial
    assert len(sc.release_events) == releases_before
    assert sc.model.slot_for_serial(head_serial).completed is False

    # Phase 3: out-of-order completion and partial prefix with a gap.
    base = sc.model.abs_deq
    end = sc.model.abs_enq
    live_count = end - base
    assert live_count >= 5
    gap = rng.randint(1, min(3, live_count - 2))
    ooo_candidates = list(range(base + gap + 1, end))
    rng.shuffle(ooo_candidates)
    ooo = sorted(ooo_candidates[: rng.randint(1, min(2, len(ooo_candidates)))])
    await stim.complete_serials(ooo, batch_max=2)
    assert sc.release_events == []
    for _ in range(2):
        _, actual, _ = await stim.emit()
        assert actual["lq_deq_valid"] == 0
    await stim.complete_serials(list(range(base, base + gap)), batch_max=3)
    for _ in range(10):
        if sc.model.abs_deq >= base + gap:
            break
        await stim.emit()
    await stim.emit()
    assert sc.model.abs_deq == base + gap
    assert sum(sc.release_events) == gap
    assert sc.model.slot_for_serial(base + gap).completed is False
    await stim.complete_and_drain(rng)
    assert sc.model.released_streams == sc.model.allocated_streams
    assert sc.model.cancelled_streams == 0

    # Phase 4: max-8 / continuous release batches over a random >=10 stream interval.
    target = rng.randint(10, 24)
    await _allocate_streams(stim, target, allow_zero=False)
    phase4_release_base = len(sc.release_events)
    base = sc.model.abs_deq
    end = sc.model.abs_enq
    assert end - base == target
    non_head = list(range(base + 1, end))
    rng.shuffle(non_head)
    for start in range(0, len(non_head), 3):
        await stim.complete_serials(non_head[start : start + 3], batch_max=3)
    assert len(sc.release_events) == phase4_release_base
    await stim.complete_serials([base], batch_max=1)
    start_idx = len(sc.release_events)
    for _ in range(32):
        if (
            sc.model.abs_deq == end
            and not sc.model.slots
            and sc.model.prepared == 0
            and not sc.model._prepared_slots
        ):
            break
        await stim.emit()
    for _ in range(2):
        await stim.emit()
    new_events = sc.release_events[start_idx:]
    assert sum(new_events) == target
    assert max(new_events) == 8
    assert len(new_events) >= 2
    assert sc.model.is_settled()

    # Phase 5: same-cycle writeback on the release-decision edge is not folded in.
    n = rng.randint(3, 6)
    await _allocate_streams(stim, n, allow_zero=False)
    base = sc.model.abs_deq
    p = rng.randint(1, min(3, n - 1))
    await stim.complete_serials(list(range(base, base + p)), batch_max=3)
    new_head = base + p
    _, actual, transition = await stim.emit(
        writeback_specs=[
            {
                "entry": 0,
                "lq_idx_value": new_head % LQ_SLOT_COUNT,
                "update_addr_valid": 1,
                "need_rep": 0,
            }
        ]
    )
    assert transition.completed_targets == (new_head,)
    assert transition.released_serials == tuple(range(base, base + p))
    assert actual["lq_deq_valid"] == 0
    await stim.complete_and_drain(rng)

    # Phase 6: occupied idle window then toxic invalid payload window.
    await _allocate_streams(stim, rng.randint(4, 10), allow_zero=False)
    idle_base = sc.model.abs_deq
    idle_ptr = ptr_of(idle_base)
    idle_releases = len(sc.release_events)
    for _ in range(3):
        _, actual, _ = await stim.emit()
        assert actual["lq_deq_valid"] == 0
        assert (actual["ld_wb_ptr_flag"], actual["ld_wb_ptr_value"]) == idle_ptr
    assert len(sc.release_events) == idle_releases
    assert sc.model.abs_deq == idle_base
    for _ in range(3):
        enq_req, wb_req, red_req = _toxic_requests(rng)
        outcome, actual, _ = await stim.emit(
            dispatch_request=enq_req,
            writeback_request=wb_req,
            redirect_request=red_req,
        )
        assert outcome.accepted.dispatch_lanes == ()
        assert outcome.accepted.dispatch_streams == 0
        assert outcome.accepted.writeback_entries == ()
        assert outcome.accepted.redirect is False
        assert outcome.snapshot.toxic_invalid_payload is True
        assert actual["lq_deq_valid"] == 0
        assert (actual["ld_wb_ptr_flag"], actual["ld_wb_ptr_value"]) == idle_ptr
    assert sc.model.abs_deq == idle_base
    await stim.complete_and_drain(rng)

    assert sc.model.released_streams == sc.model.allocated_streams
    assert sc.model.cancelled_streams == 0
    assert sc.model.abs_deq == sc.model.abs_enq
    await sc.finish(expected_completed=sc.model.released_streams, expected_cancelled=0)


@pytest.mark.random
@pytest.mark.scenario("S-CAP-EXACT120")
@pytest.mark.scenario("S-CAP-REMAIN1")
@pytest.mark.scenario("S-CAP-REMAIN2")
@pytest.mark.scenario("S-CAP-CROSSTAIL")
@pytest.mark.scenario("S-REUSE-WRAP")
@pytest.mark.scenario("S-REUSE-MULTILAP")
@pytest.mark.scenario("S-REUSE-OLD-SLOT")
async def test_random_capacity_wrap_and_reuse(env, request):
    seed = _seed(request)
    rng = random.Random("%d:capacity" % seed)
    sc = await VLQScenario(env).start()
    stim = RandomStimulus(sc, rng)

    # Lap 0: exact 120 fill/drain, then old-slot reuse at physical 0.
    await _allocate_streams(stim, 120, allow_zero=True)
    assert sc.model.live_count() == 120
    await stim.complete_serials(list(range(117)), batch_max=3)
    await _wait_for_deq(stim, 117)
    assert sc.model.abs_deq == 117 and sc.model.prepared == 0
    await stim.complete_serials([117, 118], batch_max=2)
    await _wait_for_deq(stim, 119)
    assert sc.model.abs_deq == 119 and sc.model.prepared == 0
    await stim.complete_serials([119], batch_max=1)
    await _wait_for_deq(stim, 120)
    for _ in range(2):
        await stim.emit()
    assert sc.model.is_settled()
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 120
    n_reuse = rng.randint(1, 3)
    await _allocate_streams(stim, n_reuse, allow_zero=False)
    assert sc.model.slots[0].serial == 120
    assert sc.model.slots[0].completed is False
    reuse_ptr = ptr_of(120)
    reuse_release_start = sum(sc.release_events)
    for _ in range(4):
        _, actual, _ = await stim.emit()
        assert actual["lq_deq_valid"] == 0
        assert (actual["ld_wb_ptr_flag"], actual["ld_wb_ptr_value"]) == reuse_ptr
    assert sum(sc.release_events) == reuse_release_start
    await stim.complete_and_drain(rng)
    assert sum(sc.release_events) == 120 + n_reuse

    # Lap A: remain-2 boundary (118 -> 120), release 2, refill 2.
    await _allocate_streams(stim, 118, allow_zero=True)
    assert sc.model.live_count() == 118
    await _allocate_streams(stim, 2, allow_zero=False)
    assert sc.model.live_count() == 120
    base = sc.model.abs_deq
    before_release = sum(sc.release_events)
    await stim.complete_serials([base, base + 1], batch_max=2)
    await _wait_for_deq(stim, base + 2)
    assert sc.model.live_count() == 118
    assert sum(sc.release_events) - before_release == 2
    await _allocate_streams(stim, 2, allow_zero=False)
    assert sc.model.live_count() == 120
    await stim.complete_and_drain(rng)

    # Lap B: remain-1 boundary (119 -> 120), release 1, refill 1.
    await _allocate_streams(stim, 119, allow_zero=True)
    assert sc.model.live_count() == 119
    await _allocate_streams(stim, 1, allow_zero=False)
    assert sc.model.live_count() == 120
    base = sc.model.abs_deq
    before_release = sum(sc.release_events)
    await stim.complete_serials([base], batch_max=1)
    await _wait_for_deq(stim, base + 1)
    assert sc.model.live_count() == 119
    assert sum(sc.release_events) - before_release == 1
    await _allocate_streams(stim, 1, allow_zero=False)
    assert sc.model.live_count() == 120
    await stim.complete_and_drain(rng)

    # Lap C: cross-tail multi-stream allocation across physical 119 -> 0.
    cur = sc.model.abs_enq
    adjust = (120 - (cur % 120)) % 120
    if adjust:
        await _allocate_streams(stim, adjust, allow_zero=True)
        await stim.complete_and_drain(rng)
    p = rng.randint(12, 15)
    await _allocate_streams(stim, p, allow_zero=True)
    await stim.complete_and_drain(rng)
    base_after_p = sc.model.abs_enq
    assert base_after_p % 120 == p
    await _allocate_streams(stim, 104, allow_zero=True)
    assert sc.model.live_count() == 104
    target_tail = base_after_p + 104
    assert sc.model.abs_enq == target_tail
    assert target_tail % 120 in (116, 117, 118, 119)
    await _allocate_streams(stim, 16, allow_zero=True)
    assert sc.model.live_count() == 120
    assert sc.model.abs_enq == target_tail + 16
    wrapped_start = ((target_tail + 119) // 120) * 120
    assert target_tail <= wrapped_start < target_tail + 16
    assert sc.model.slots[0].serial == wrapped_start
    await stim.complete_and_drain(rng)

    # Aggregate wrap / multi-lap observations.
    ptrs = {
        (int(edge.out[0]), int(edge.out[1]))
        for edge in env.snapshots
    }
    assert (0, 119) in ptrs and (1, 0) in ptrs
    assert sc.model.allocated_streams >= 240
    assert sc.model.allocated_streams == sc.model.released_streams
    assert sc.model.cancelled_streams == 0
    assert sc.model.abs_deq == sc.model.abs_enq
    assert ptr_of(sc.model.abs_deq)[1] == sc.model.abs_deq % LQ_SLOT_COUNT
    await sc.finish(expected_completed=sc.model.released_streams, expected_cancelled=0)


@pytest.mark.random
@pytest.mark.scenario("S-ORDER-REDIRECT-EXCL")
@pytest.mark.scenario("S-REDIRECT-FLUSHAFTER")
@pytest.mark.scenario("S-REDIRECT-FLUSHITSELF")
@pytest.mark.scenario("S-REDIRECT-FORMERLATTER")
@pytest.mark.scenario("S-REDIRECT-ROBWRAP")
@pytest.mark.scenario("S-REDIRECT-ZERO")
@pytest.mark.scenario("S-REDIRECT-ALL")
@pytest.mark.scenario("S-REDIRECT-SAMEDISPATCH")
@pytest.mark.scenario("S-RECOVER-SINGLE")
@pytest.mark.scenario("S-RECOVER-ADJACENT")
@pytest.mark.scenario("S-RECOVER-CONT")
@pytest.mark.scenario("S-RECOVER-OLDRELEASE")
@pytest.mark.scenario("S-RACE-WB-REDIRECT")
@pytest.mark.scenario("S-RACE-DISPATCH-REDIRECT")
@pytest.mark.scenario("S-RACE-REUSE-AFTER-RECOVER")
@pytest.mark.scenario("S-IDLE-PIPELINE")
@pytest.mark.scenario("S-CAP-REDIRECT-FULL")
async def test_random_redirect_flush_and_recovery(env, request):
    seed = _seed(request)
    rng = random.Random("%d:redirect" % seed)
    sc = await VLQScenario(env).start()
    stim = RandomStimulus(sc, rng)

    levels_seen = set()
    former_seen = set()
    wrap_redirect_seen = False
    same_dispatch_seen = False
    same_wb_cancel_seen = False
    zero_cancel_seen = False
    all_cancel_seen = False
    reuse_seen = False
    adjacent_seen = False

    # Episode 1: former/latter pair + ROB wrap + flushAfter/flushItself +
    # same-cycle dispatch and writeback + reuse after recovery.
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    rng.shuffle(combos)
    for index, (level, target_former) in enumerate(combos):
        base_rob = 157 if index == 0 else rng.randrange(0, 150)
        stim.rob_next = base_rob
        stim.rob_live.clear()
        stim.prev_redirect = False
        stim.prev_stall = 0
        plan = [
            (base_rob, 0),
            (base_rob + 1, 1),
            (base_rob + 1, 0),
            (base_rob + 2, 0),
            (base_rob + 3, 0),
            (base_rob + 4, 0),
            (base_rob + 5, 0),
            (base_rob + 6, 0),
        ]
        lanes = list(range(DISPATCH_WIDTH))
        parts = [rng.randint(1, 2) for _ in lanes]
        specs = _specs_from_parts(lanes, parts)
        await stim.emit(dispatch_specs=specs, rob_plan=plan, next_rob=base_rob + 7)
        used_phys = {serial % LQ_SLOT_COUNT for serial in sc.model.live_serials()}
        target_serial = base_rob + 1
        flag, value = _rob_ptr(target_serial)
        redirect_request = sc.build_redirect(
            level=level, rob_value=value, rob_flag=flag, is_former=target_former
        )
        live_slots = list(sc.model.slots.values())
        cancelled_slots = [
            slot
            for slot in live_slots
            if _need_flush(
                slot.rob_flag,
                slot.rob_value,
                slot.rob_former,
                (1, level, flag, value, target_former),
            )
        ]
        assert cancelled_slots
        d_lanes = _lanes_for(rng, rng.randint(1, 2))
        d_parts = [rng.randint(1, 2) for _ in d_lanes]
        d_specs = _specs_from_parts(d_lanes, d_parts)
        d_plan_res = stim.plan_rob(len(d_specs))
        assert d_plan_res is not None
        cancelled_uncompleted = [s for s in cancelled_slots if not s.completed]
        survivors_uncompleted = [
            s
            for s in live_slots
            if s not in cancelled_slots
            and not s.completed
            and stim.rob_live.get(s.uid, 10**9) < target_serial
        ]
        wb_targets = []
        if cancelled_uncompleted:
            wb_targets.append(
                cancelled_uncompleted[rng.randrange(len(cancelled_uncompleted))]
            )
        if survivors_uncompleted:
            wb_targets.append(
                min(
                    survivors_uncompleted,
                    key=lambda slot: stim.rob_live.get(slot.uid, 10**9),
                )
            )
        wb_specs = [
            {
                "entry": i,
                "lq_idx_value": slot.serial % LQ_SLOT_COUNT,
                "update_addr_valid": 1,
                "need_rep": 0,
            }
            for i, slot in enumerate(wb_targets)
        ]
        cancelled_dispatch_before = sc.model.cancelled_dispatch_streams
        red_before = len(sc.redirect_events)
        _, actual, transition = await stim.emit(
            dispatch_specs=d_specs,
            rob_plan=d_plan_res[0],
            next_rob=d_plan_res[1],
            writeback_specs=wb_specs or None,
            redirect_request=redirect_request,
        )
        levels_seen.add(level)
        former_seen.add(target_former)
        if base_rob == 157:
            wrap_redirect_seen = True
        assert transition.cancelled_serials
        assert (
            sc.model.cancelled_dispatch_streams - cancelled_dispatch_before
            == sum(d_parts)
        )
        same_dispatch_seen = True
        if cancelled_uncompleted:
            assert wb_targets[0].serial in transition.completed_targets
            same_wb_cancel_seen = True
        await stim.emit()
        await _observe_recovered(stim, rng, writebacks=True)
        assert len(sc.redirect_events) == red_before + 1
        assert sc.last_actual["lq_recover_stall"] == 0
        await stim.complete_and_drain(rng)
        # Reuse a freed physical slot after recovery: no release before its WB.
        new_serial = sc.model.abs_enq
        await _allocate_streams(stim, rng.randint(1, 3), allow_zero=False)
        new_phys = new_serial % LQ_SLOT_COUNT
        assert new_phys in used_phys
        assert sc.model.slots[new_phys].completed is False
        release_mark = sum(sc.release_events)
        for _ in range(4):
            _, actual, _ = await stim.emit()
            assert actual["lq_deq_valid"] == 0
        assert sum(sc.release_events) == release_mark
        await stim.complete_and_drain(rng)
        assert sum(sc.release_events) > release_mark
        reuse_seen = True

    # Episode 2: zero-cancel redirect positioned after all live entries.
    await _allocate_streams(stim, rng.randint(4, 9), allow_zero=False)
    live_rob = stim.live_rob_serials()
    target = max(live_rob) + 1 + rng.randint(0, 3)
    flag, value = _rob_ptr(target)
    level = rng.randint(0, 1)
    is_former = rng.randint(0, 1)
    before_live = sc.model.live_count()
    _, actual, transition = await stim.emit(
        redirect_request=sc.build_redirect(
            level=level, rob_value=value, rob_flag=flag, is_former=is_former
        )
    )
    assert transition.cancelled_serials == ()
    assert sc.model.live_count() == before_live
    levels_seen.add(level)
    former_seen.add(is_former)
    zero_cancel_seen = True
    await _observe_recovered(stim, rng, writebacks=False)
    await stim.complete_and_drain(rng)

    # Episode 3: near-full all-cancel redirect, recovery and refill to capacity.
    target_total = rng.choice([96, 108, 119, 120])
    await _allocate_streams(stim, target_total, allow_zero=True)
    assert sc.model.live_count() == target_total
    live_rob = stim.live_rob_serials()
    target = min(live_rob) - 1 - rng.randint(0, 2)
    flag, value = _rob_ptr(target)
    level = rng.randint(0, 1)
    is_former = rng.randint(0, 1)
    _, actual, transition = await stim.emit(
        redirect_request=sc.build_redirect(
            level=level, rob_value=value, rob_flag=flag, is_former=is_former
        )
    )
    assert len(transition.cancelled_serials) == target_total
    assert sc.model.live_count() == 0
    levels_seen.add(level)
    former_seen.add(is_former)
    all_cancel_seen = True
    await _observe_recovered(stim, rng, writebacks=False)
    assert sc.redirect_events[-1] == ptr_of(sc.model.abs_deq)
    await _allocate_streams(stim, 120 - sc.model.live_count(), allow_zero=True)
    assert sc.model.live_count() == 120
    await stim.complete_and_drain(rng)

    # Episode 4: completed prefix cancelled on the same edge -> excluded from release.
    await _allocate_streams(stim, rng.randint(4, 8), allow_zero=False)
    base = sc.model.abs_deq
    prefix_len = rng.randint(1, min(2, sc.model.live_count()))
    await stim.complete_serials(list(range(base, base + prefix_len)), batch_max=2)
    head_slot = sc.model.slot_for_serial(base)
    assert head_slot is not None and head_slot.completed
    head_rob = stim.rob_live[head_slot.uid]
    if rng.random() < 0.5:
        level = 1
        is_former = head_slot.rob_former
    else:
        level = 0
        is_former = rng.randint(0, 1)
        head_rob = head_rob - 1 - rng.randint(0, 2)
    flag, value = _rob_ptr(head_rob)
    before_release = len(sc.release_events)
    _, actual, transition = await stim.emit(
        redirect_request=sc.build_redirect(
            level=level, rob_value=value, rob_flag=flag, is_former=is_former
        )
    )
    assert base in transition.cancelled_serials
    assert transition.released_serials == ()
    assert actual["lq_deq_valid"] == 0
    levels_seen.add(level)
    await _observe_recovered(stim, rng, writebacks=False)
    assert len(sc.release_events) == before_release
    await stim.complete_and_drain(rng)

    # Episode 5: adjacent/continuous redirects with old release during recovery.
    k = rng.randint(4, 5)
    lanes = _lanes_for(rng, k)
    parts = [rng.randint(1, 2) for _ in lanes]
    specs = _specs_from_parts(lanes, parts)
    plan_res = stim.plan_rob(k)
    assert plan_res is not None
    await stim.emit(dispatch_specs=specs, rob_plan=plan_res[0], next_rob=plan_res[1])
    live_rob = stim.live_rob_serials()
    n_redirects = rng.randint(2, max(2, k - 2))
    targets = [live_rob[len(live_rob) - 2 - i] for i in range(n_redirects)]
    targets = sorted(set(targets), reverse=True)
    red_before = len(sc.redirect_events)
    oldest_serial = sc.model.live_serials()[0]
    for idx, target in enumerate(targets):
        flag, value = _rob_ptr(target)
        wb_specs = None
        if idx == 0:
            slot = sc.model.slot_for_serial(oldest_serial)
            if slot is not None and not slot.completed:
                wb_specs = [
                    {
                        "entry": 0,
                        "lq_idx_value": oldest_serial % LQ_SLOT_COUNT,
                        "update_addr_valid": 1,
                        "need_rep": 0,
                    }
                ]
        await stim.emit(
            writeback_specs=wb_specs,
            redirect_request=sc.build_redirect(
                level=rng.randint(0, 1),
                rob_value=value,
                rob_flag=flag,
                is_former=rng.randint(0, 1),
            ),
        )
    await _observe_recovered(stim, rng, writebacks=False)
    assert len(sc.redirect_events) - red_before >= len(targets)
    assert sc.last_actual["lq_recover_stall"] == 0
    await stim.complete_and_drain(rng)
    adjacent_seen = True

    # Episode 6: release pipeline drains during an idle window.
    n = rng.randint(3, 6)
    await _allocate_streams(stim, n, allow_zero=False)
    base = sc.model.abs_deq
    await stim.complete_serials(list(range(base, base + n)), batch_max=3)
    idle_snaps = []
    for _ in range(6):
        _, actual, _ = await stim.emit()
        idle_snaps.append(actual)
        if sc.model.is_settled():
            break
    assert any(int(actual["lq_deq_valid"]) == 1 for actual in idle_snaps)
    await stim.complete_and_drain(rng)

    assert levels_seen == {0, 1}
    assert former_seen == {0, 1}
    assert wrap_redirect_seen
    assert same_dispatch_seen and same_wb_cancel_seen
    assert zero_cancel_seen and all_cancel_seen and reuse_seen and adjacent_seen
    assert sc.model.slots == {}
    assert sc.model.abs_deq == sc.model.abs_enq
    await sc.finish(
        expected_completed=sc.model.released_streams,
        expected_cancelled=sc.model.cancelled_streams,
    )


@pytest.mark.random
@pytest.mark.scenario("S-RECOVER-TAIL-CLAMP")
@pytest.mark.scenario("S-RACE-RELEASE-RECOVER")
async def test_random_recovery_tail_clamp(env, request):
    seed = _seed(request)
    rng = random.Random("%d:tailclamp" % seed)
    sc = await VLQScenario(env).start()
    stim = RandomStimulus(sc, rng)

    p_offset = rng.randint(12, 15)
    await _allocate_streams(stim, p_offset, allow_zero=True)
    await stim.complete_and_drain(rng)
    assert sc.model.abs_deq == p_offset and sc.model.abs_enq == p_offset
    base = sc.model.abs_deq
    prefix = rng.randint(1, 3)
    parts = [prefix] + _random_parts(rng, 104 - prefix, 7)
    fill_specs = _specs_from_parts(list(range(DISPATCH_WIDTH)), parts)
    plan_res = stim.plan_rob(len(fill_specs))
    assert plan_res is not None
    await stim.emit(
        dispatch_specs=fill_specs, rob_plan=plan_res[0], next_rob=plan_res[1]
    )
    assert sc.model.live_count() == 104
    assert sc.model.abs_enq == p_offset + 104
    await _allocate_streams(stim, 16, allow_zero=True)
    assert sc.model.live_count() == 120
    assert sc.model.abs_enq == p_offset + 120
    assert sc.model.slots[0].serial == 120

    await stim.complete_serials(list(range(base, base + prefix)), batch_max=3)
    first_younger = sc.model.slot_for_serial(base + prefix)
    assert first_younger is not None
    rob_serial = stim.rob_live[first_younger.uid]
    flag, value = _rob_ptr(rob_serial)
    redirect_request = sc.build_redirect(
        level=1,
        rob_value=value,
        rob_flag=flag,
        is_former=first_younger.rob_former,
    )
    red_before = len(sc.redirect_events)
    release_before = sum(sc.release_events)
    _, actual, transition = await stim.emit(redirect_request=redirect_request)
    assert transition.released_serials == tuple(range(base, base + prefix))
    assert tuple(transition.cancelled_serials) == tuple(
        range(base + prefix, p_offset + 120)
    )
    assert sc.model.live_count() == 0
    assert sc.model.abs_deq == base
    assert sc.model.abs_enq == p_offset + 120
    await _observe_recovered(stim, rng, writebacks=False)
    assert sc.model.abs_deq == base + prefix
    assert sc.model.abs_enq == base + prefix
    assert sc.redirect_events[red_before:] == [ptr_of(base + prefix)]
    assert sum(sc.release_events) - release_before == prefix
    await _allocate_streams(stim, rng.randint(1, 4), allow_zero=False)
    await stim.complete_and_drain(rng)
    assert (
        sc.model.released_streams + sc.model.cancelled_streams
        == sc.model.allocated_streams
    )
    await sc.finish(
        expected_completed=sc.model.released_streams,
        expected_cancelled=sc.model.cancelled_streams,
    )


@pytest.mark.random
@pytest.mark.scenario("S-RESET-INFLIGHT")
@pytest.mark.scenario("S-RESET-RECOVER")
@pytest.mark.scenario("S-RESET-NOSYNCPIPE")
async def test_random_reset_contexts(env, request):
    seed = _seed(request)
    rng = random.Random("%d:reset" % seed)
    sc = await VLQScenario(env).start()
    stim = RandomStimulus(sc, rng)
    total_completed = 0
    total_cancelled = 0

    def accumulate_before_reset():
        nonlocal total_completed, total_cancelled
        total_completed += sc.model.released_streams
        outstanding = len(env.checker.obligations.outstanding())
        total_cancelled += sc.model.cancelled_streams + outstanding
        assert sc.model.allocated_streams == (
            sc.model.released_streams
            + sc.model.cancelled_streams
            + len(sc.model.slots)
            + len(sc.model._prepared_slots)
        )

    def reset_stim_state():
        stim.rob_next = 0
        stim.rob_live.clear()
        stim.prev_redirect = False
        stim.prev_stall = 0

    async def check_post_reset(post_reset):
        assert post_reset
        for edge in post_reset:
            raw = edge.raw_output_dict()
            assert raw["ld_wb_ptr_flag"] == 0 and raw["ld_wb_ptr_value"] == 0
            assert raw["lq_deq_valid"] == 0
            assert raw["lq_redirect_valid"] == 0
            assert raw["lq_recover_stall"] == 0

    async def fresh_closure():
        await _allocate_streams(stim, rng.randint(1, 8), allow_zero=True)
        await stim.complete_and_drain(rng)

    # Episode A: inflight pool with partial completions and a prepared batch.
    await _allocate_streams(stim, rng.randint(6, 16), allow_zero=True)
    base = sc.model.abs_deq
    live = sc.model.live_serials()
    prefix = rng.randint(1, min(2, len(live) - 1))
    wb_serials = list(range(base, base + prefix))
    if len(live) > prefix:
        wb_serials.append(live[-1])
    await stim.complete_serials(wb_serials, batch_max=3)
    await stim.emit()
    assert sc.model.prepared == prefix
    assert sc.model.live_count() > 0
    accumulate_before_reset()
    old_release = len(sc.release_events)
    old_redirect = len(sc.redirect_events)
    new_snapshots, post_reset = await sc.reset_mid_scenario(
        cycles=rng.randint(6, 8), settle_cycles=rng.randint(1, 3)
    )
    await check_post_reset(post_reset)
    assert len(sc.release_events) == old_release
    assert len(sc.redirect_events) == old_redirect
    reset_stim_state()
    await fresh_closure()

    # Episode B: reset during an active redirect recovery pipeline.
    await _allocate_streams(stim, rng.randint(4, 10), allow_zero=True)
    live_rob = stim.live_rob_serials()
    target = rng.choice(live_rob[1:]) if len(live_rob) > 1 else live_rob[0]
    flag, value = _rob_ptr(target)
    await stim.emit(
        redirect_request=sc.build_redirect(
            level=rng.randint(0, 1),
            rob_value=value,
            rob_flag=flag,
            is_former=rng.randint(0, 1),
        )
    )
    _, actual, _ = await stim.emit()
    assert actual["lq_recover_stall"] == 1
    assert sc.model.last_cycle_redirect or sc.model.last_last_cycle_redirect
    accumulate_before_reset()
    old_release = len(sc.release_events)
    old_redirect = len(sc.redirect_events)
    new_snapshots, post_reset = await sc.reset_mid_scenario(
        cycles=rng.randint(6, 8), settle_cycles=rng.randint(1, 3)
    )
    reset_raws = [
        edge.raw_output_dict() for edge in new_snapshots if edge.reset == 1
    ]
    assert sum(1 for raw in reset_raws if raw["lq_redirect_valid"] == 1) <= 1
    await check_post_reset(post_reset)
    assert len(sc.redirect_events) == old_redirect
    assert len(sc.release_events) == old_release
    reset_stim_state()
    await fresh_closure()

    # Episode C: plain inflight reset without prepared batch or recovery.
    await _allocate_streams(stim, rng.randint(4, 12), allow_zero=True)
    base = sc.model.abs_deq
    live = sc.model.live_serials()
    younger = [serial for serial in live if serial > base]
    if younger and rng.random() < 0.8:
        await stim.complete_serials([rng.choice(younger)], batch_max=1)
    await stim.emit()
    assert sc.model.live_count() > 0
    accumulate_before_reset()
    old_release = len(sc.release_events)
    old_redirect = len(sc.redirect_events)
    new_snapshots, post_reset = await sc.reset_mid_scenario(
        cycles=rng.randint(6, 8), settle_cycles=rng.randint(1, 3)
    )
    await check_post_reset(post_reset)
    assert len(sc.release_events) == old_release
    assert len(sc.redirect_events) == old_redirect
    reset_stim_state()
    await fresh_closure()

    total_completed += sc.model.released_streams
    total_cancelled += sc.model.cancelled_streams
    await sc.finish(
        expected_completed=total_completed,
        expected_cancelled=total_cancelled,
    )
