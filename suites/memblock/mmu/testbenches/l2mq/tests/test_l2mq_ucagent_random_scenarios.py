"""Constrained-random replayable tests for active L2TlbMissQueue scenarios.

Every node drives legal port transactions through the real compiled DUT with a
reproducible RNG seeded from the task ``toffee_ut_seed`` option, compares each
pre-edge snapshot against the independent reference queue, and settles all
accepted entries before finishing.
"""

import random
from collections import Counter

import pytest

from suites.memblock.mmu.testbenches.l2mq.env.ucagent import Request

SOURCES = ("sfence", "satp", "vsatp", "hgatp", "priv_virt")
VPN_ALL_ONES = (1 << 38) - 1


def _task_seed(request):
    seed = request.config.getoption("toffee_ut_seed", default=None)
    return 1 if seed is None else int(seed)


def expected_output(request):
    return (
        request.vpn,
        request.s2xlate,
        request.source,
        0,
        request.is_llptw,
        0,
    )


def observed_deliveries(results):
    return [
        (r.delivered_request.identity, r.actual_state[2])
        for r in results
        if r.delivered and r.delivered_request is not None
    ]


def observed_ready_valid(results):
    return [(r.actual_state[0], r.actual_state[1]) for r in results]


class RequestFactory:
    """Random legal request generator with explicit duplicate/alias modes."""

    def __init__(self, rng):
        self.rng = rng
        self.last = None

    def make(self):
        rng = self.rng
        mode = rng.random()
        if self.last is not None and mode < 0.22:
            request = self.last
        elif self.last is not None and mode < 0.42:
            request = Request(
                vpn=self.last.vpn,
                s2xlate=(self.last.s2xlate + rng.randint(1, 3)) & 3,
                source=(self.last.source + rng.randint(1, 3)) & 3,
                is_llptw=rng.randint(0, 1),
            )
        else:
            pick = rng.random()
            if pick < 0.12:
                vpn = 0
            elif pick < 0.24:
                vpn = VPN_ALL_ONES
            else:
                vpn = rng.getrandbits(38)
            request = Request(
                vpn=vpn,
                s2xlate=rng.randint(0, 3),
                source=rng.randint(0, 3),
                is_llptw=rng.randint(0, 1),
            )
        self.last = request
        return request


class UniqueRequestFactory:
    """Requests with non-overlapping VPN identities for clear/reset batches."""

    def __init__(self, rng, base):
        self.rng = rng
        self.next_vpn = base

    def make(self, *, is_llptw=None):
        vpn = self.next_vpn
        self.next_vpn += 1
        if vpn > VPN_ALL_ONES:
            raise RuntimeError("unique vpn space exhausted")
        if is_llptw is None:
            is_llptw = self.rng.randint(0, 1)
        return Request(
            vpn=vpn,
            s2xlate=self.rng.randint(0, 3),
            source=self.rng.randint(0, 3),
            is_llptw=is_llptw,
        )


@pytest.mark.random
@pytest.mark.scenario("DATA-FIELDS")
@pytest.mark.scenario("DATA-ORDER-DUP")
@pytest.mark.scenario("CLEAR-INACTIVE")
@pytest.mark.asyncio
async def test_random_data_stream(uca_l2mq_env, ut_check, request):
    """Random legal stream with duplicates, aliases and bursty backpressure."""
    env = uca_l2mq_env
    rng = random.Random(_task_seed(request) * 1000003 + 11)
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    factory = RequestFactory(rng)
    pending = None
    results = []
    idle_cycles = []
    burst_left = 0
    burst_value = 0

    for _ in range(160):
        if pending is not None:
            in_valid = 1
            req = pending
        elif rng.random() < 0.72:
            in_valid = 1
            req = factory.make()
            pending = req
        else:
            in_valid = 0
            req = factory.make()
        if burst_left <= 0:
            burst_left = rng.randint(1, 5)
            burst_value = 0 if rng.random() < 0.35 else 1
        out_ready = burst_value
        burst_left -= 1

        result = await env.cycle(in_valid=in_valid, req=req, out_ready=out_ready)
        results.append(result)
        if in_valid == 0:
            idle_cycles.append(result)
            assert result.accepted is False
        elif result.accepted:
            pending = None
        else:
            assert pending is req

    while pending is not None:
        result = await env.cycle(in_valid=1, req=pending, out_ready=1)
        results.append(result)
        if result.accepted:
            pending = None
    results.extend(await env.drain())
    assert len(env.model) == 0
    assert idle_cycles

    accepted = list(env.accepted_history)
    assert len(accepted) == len(env.delivered_history)
    assert len(accepted) > 40
    expected_all = [(item.identity, item.output_tuple()) for item in accepted]
    actual_all = observed_deliveries(results)
    ut_check("M-DATA-ORDER-ONCE", expected=expected_all, actual=actual_all)
    ut_check(
        "M-DATA-HEAD-FIELDS",
        expected=[item.output_tuple() for item in accepted],
        actual=[head for _, head in actual_all],
    )

    occupancies = [result.occupancy_before for result in results]
    ut_check(
        "M-DATA-READY-VALID",
        expected=[(int(n < 40), int(n > 0)) for n in occupancies],
        actual=observed_ready_valid(results),
    )

    payload_counts = Counter(
        (item.vpn, item.s2xlate, item.source, item.is_llptw) for item in accepted
    )
    duplicate_payloads = {key for key, count in payload_counts.items() if count > 1}
    assert duplicate_payloads
    duplicate_ids = {
        item.identity
        for item in accepted
        if (item.vpn, item.s2xlate, item.source, item.is_llptw) in duplicate_payloads
    }
    ut_check(
        "M-DATA-DUPLICATE",
        expected=[
            (item.identity, item.output_tuple())
            for item in accepted
            if item.identity in duplicate_ids
        ],
        actual=[(ident, head) for ident, head in actual_all if ident in duplicate_ids],
    )

    expected_inactive = (
        [False] * len(results),
        expected_all,
    )
    actual_inactive = (
        [result.flush_active or result.reset_active for result in results],
        actual_all,
    )
    ut_check("M-CLEAR-INACTIVE", expected=expected_inactive, actual=actual_inactive)

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.random
@pytest.mark.scenario("DATA-BACKPRESSURE")
@pytest.mark.scenario("DATA-IDLE-NO-WRITE")
@pytest.mark.asyncio
async def test_random_backpressure_idle(uca_l2mq_env, ut_check, request):
    """Random multi-cycle backpressure holds plus idle and full-wait no-writes."""
    env = uca_l2mq_env
    rng = random.Random(_task_seed(request) * 1000003 + 23)
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    factory = RequestFactory(rng)
    blocked_expected = []
    blocked_actual = []
    release_expected = []
    release_actual = []

    for round_index in range(4):
        start_identity = env.model.accept_total
        head = factory.make()
        head = Request(
            vpn=head.vpn,
            s2xlate=head.s2xlate,
            source=head.source,
            is_llptw=round_index & 1,
        )
        result = await env.cycle(in_valid=1, req=head, out_ready=0)
        assert result.accepted and not result.delivered
        accepted_round = [head]
        for _ in range(rng.randint(1, 3)):
            req = factory.make()
            result = await env.cycle(in_valid=1, req=req, out_ready=0)
            assert result.accepted and not result.delivered
            accepted_round.append(req)

        pending = None
        blocked_results = []
        for _ in range(rng.randint(2, 6)):
            if pending is not None:
                in_valid, req = 1, pending
            elif rng.random() < 0.4:
                in_valid, req = 0, factory.make()
            else:
                in_valid, req = 1, factory.make()
                pending = req
            result = await env.cycle(in_valid=in_valid, req=req, out_ready=0)
            blocked_results.append(result)
            assert result.out_valid == 1 and result.out_ready == 0
            if in_valid == 0:
                assert not result.accepted
            elif result.accepted:
                accepted_round.append(req)
                pending = None
            else:
                assert pending is req

        blocked_expected.extend([expected_output(head)] * len(blocked_results))
        blocked_actual.extend([result.actual_state[2] for result in blocked_results])

        release_results = []
        while pending is not None:
            result = await env.cycle(in_valid=1, req=pending, out_ready=1)
            release_results.append(result)
            if result.accepted:
                accepted_round.append(pending)
                pending = None
        release_results.extend(await env.drain())
        assert len(env.model) == 0

        release_expected.extend(
            (start_identity + index, expected_output(req))
            for index, req in enumerate(accepted_round)
        )
        release_actual.extend(observed_deliveries(release_results))

    ut_check("M-DATA-BLOCK-HOLD", expected=blocked_expected, actual=blocked_actual)
    ut_check("M-DATA-BLOCK-RELEASE", expected=release_expected, actual=release_actual)

    phase_start = env.model.accept_total
    phase_results = []
    accepted_phase = []
    for _ in range(rng.randint(2, 5)):
        req = factory.make()
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        assert result.accepted and not result.delivered
        accepted_phase.append(req)
        phase_results.append(result)

    idle_only = []
    for _ in range(rng.randint(3, 7)):
        candidate = factory.make()
        result = await env.cycle(
            in_valid=0, req=candidate, out_ready=rng.randint(0, 1)
        )
        assert not result.accepted
        idle_only.append(result)
        phase_results.append(result)

    while len(env.model) < 40:
        req = factory.make()
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        assert result.accepted and not result.delivered
        accepted_phase.append(req)
        phase_results.append(result)

    full_candidate = factory.make()
    full_wait = []
    for _ in range(rng.randint(2, 3)):
        result = await env.cycle(in_valid=1, req=full_candidate, out_ready=0)
        assert not result.accepted and result.in_ready == 0
        full_wait.append(result)
        phase_results.append(result)

    phase_results.extend(await env.drain())
    assert len(env.model) == 0
    expected_phase = [
        (phase_start + index, expected_output(req))
        for index, req in enumerate(accepted_phase)
    ]
    actual_phase = observed_deliveries(phase_results)
    ut_check(
        "M-DATA-NO-WRITE",
        expected=(
            [False] * len(idle_only),
            [False] * len(full_wait),
            expected_phase,
        ),
        actual=(
            [result.accepted for result in idle_only],
            [result.accepted for result in full_wait],
            actual_phase,
        ),
    )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.random
@pytest.mark.scenario("LIMIT-FULL-RELEASE")
@pytest.mark.scenario("LIMIT-WRAP")
@pytest.mark.asyncio
async def test_random_limit_traffic(uca_l2mq_env, ut_check, request):
    """Random traffic crosses capacity boundaries and cumulative wrap of 40."""
    env = uca_l2mq_env
    rng = random.Random(_task_seed(request) * 1000003 + 37)
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    factory = RequestFactory(rng)
    results = []

    first_req = factory.make()
    first_accept = await env.cycle(in_valid=1, req=first_req, out_ready=1)
    assert first_accept.accepted and not first_accept.delivered
    results.append(first_accept)
    first_delivery = await env.cycle(in_valid=0, out_ready=1)
    assert first_delivery.delivered and not first_delivery.accepted
    results.append(first_delivery)

    fill_reqs = []
    for _ in range(40):
        req = factory.make()
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        assert result.accepted and not result.delivered
        fill_reqs.append(req)
        results.append(result)
    assert len(env.model) == 40

    req41 = factory.make()
    full_wait0 = await env.cycle(in_valid=1, req=req41, out_ready=0)
    assert not full_wait0.accepted and not full_wait0.delivered
    full_wait1 = await env.cycle(in_valid=1, req=req41, out_ready=1)
    assert not full_wait1.accepted and full_wait1.delivered
    release_next = await env.cycle(in_valid=1, req=req41, out_ready=1)
    assert release_next.accepted and release_next.delivered
    results.extend([full_wait0, full_wait1, release_next])

    pending = None
    dual_results = []
    for _ in range(120):
        if pending is not None:
            in_valid, req = 1, pending
        elif rng.random() < 0.75:
            in_valid = 1
            req = factory.make()
            pending = req
        else:
            in_valid, req = 0, factory.make()
        out_ready = 1 if rng.random() < 0.65 else 0
        result = await env.cycle(in_valid=in_valid, req=req, out_ready=out_ready)
        results.append(result)
        if in_valid and result.accepted:
            pending = None
            if result.delivered:
                dual_results.append(result)
        if env.model.accept_total >= 55:
            break

    while pending is not None:
        result = await env.cycle(in_valid=1, req=pending, out_ready=1)
        results.append(result)
        if result.accepted:
            if result.delivered:
                dual_results.append(result)
            pending = None
    results.extend(await env.drain())
    assert len(env.model) == 0
    assert env.model.accept_total >= 55
    assert dual_results

    occupancies = [result.occupancy_before for result in results]
    assert all(0 <= n <= 40 for n in occupancies)
    expected_rv = [(int(n < 40), int(n > 0)) for n in occupancies]
    ut_check("M-LIMIT-OCC", expected=expected_rv, actual=observed_ready_valid(results))
    ut_check(
        "M-LIMIT-WRAP-CAP",
        expected=expected_rv,
        actual=observed_ready_valid(results),
    )

    ut_check(
        "M-LIMIT-FULL-WAIT",
        expected=[(40, 0, 1, False, False), (40, 0, 1, False, True)],
        actual=[
            (r.occupancy_before, r.in_ready, r.out_valid, r.accepted, r.delivered)
            for r in (full_wait0, full_wait1)
        ],
    )
    ut_check(
        "M-LIMIT-FULL-RELEASE",
        expected=[
            (40, 0, 1, False, True, expected_output(fill_reqs[0])),
            (39, 1, 1, True, True, expected_output(fill_reqs[1])),
        ],
        actual=[
            (
                r.occupancy_before,
                r.in_ready,
                r.out_valid,
                r.accepted,
                r.delivered,
                r.actual_state[2],
            )
            for r in (full_wait1, release_next)
        ],
    )

    assert all(0 < r.occupancy_before < 40 for r in dual_results)
    ut_check(
        "M-LIMIT-DUAL",
        expected=[r.delivered_request.output_tuple() for r in dual_results],
        actual=[r.actual_state[2] for r in dual_results],
    )
    ut_check(
        "M-LIMIT-EMPTY-NOBYPASS",
        expected=[
            (0, 1, 0, True, False, None),
            (1, 1, 1, False, True, expected_output(first_req)),
        ],
        actual=[
            (
                r.occupancy_before,
                r.in_ready,
                r.out_valid,
                r.accepted,
                r.delivered,
                r.actual_state[2],
            )
            for r in (first_accept, first_delivery)
        ],
    )

    expected_deliveries = [
        (item.identity, item.output_tuple()) for item in env.accepted_history
    ]
    ut_check(
        "M-LIMIT-WRAP-ORDER",
        expected=expected_deliveries,
        actual=observed_deliveries(results),
    )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.random
@pytest.mark.scenario("CLEAR-SINGLE")
@pytest.mark.scenario("CLEAR-MULTI-CONSEC")
@pytest.mark.scenario("CLEAR-RESET-PRIORITY")
@pytest.mark.asyncio
async def test_random_clear_events(uca_l2mq_env, ut_check, request):
    """Randomized clear kinds, occupancies, sources and handshakes."""
    env = uca_l2mq_env
    rng = random.Random(_task_seed(request) * 1000003 + 47)
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    unique = UniqueRequestFactory(rng, base=0x100000)

    async def fill(count, *, out_ready=0):
        requests = [unique.make() for _ in range(count)]
        for req in requests:
            result = await env.cycle(in_valid=1, req=req, out_ready=out_ready)
            assert result.accepted and not result.delivered
        return requests

    async def settle_new():
        new_req = unique.make()
        accept = await env.cycle(in_valid=1, req=new_req, out_ready=0)
        assert accept.accepted and not accept.delivered
        assert accept.actual_state == (1, 0, None)
        delivery = await env.cycle(in_valid=0, out_ready=1)
        assert delivery.delivered and not delivery.accepted
        assert delivery.actual_state[2] == expected_output(new_req)
        observe = await env.cycle(in_valid=0, out_ready=1)
        assert not observe.delivered and observe.out_valid == 0
        assert len(env.model) == 0
        return new_req, accept, delivery, observe

    single_expected = {"empty": [], "partial": [], "full": []}
    single_actual = {"empty": [], "partial": [], "full": []}
    single_specs = [
        ("sfence", 0, 0, 0),
        ("satp", rng.randint(1, 38), 1, 1),
        ("vsatp", 40, rng.randint(0, 1), rng.randint(0, 1)),
        ("hgatp", rng.randint(1, 38), rng.randint(0, 1), rng.randint(0, 1)),
        ("priv_virt", rng.choice([0, 40]), rng.randint(0, 1), rng.randint(0, 1)),
    ]
    for source, count, in_valid_clear, out_ready_clear in single_specs:
        old_reqs = await fill(count)
        old_head = expected_output(old_reqs[0]) if old_reqs else None
        clear_req = unique.make()
        flush_result = await env.cycle(
            in_valid=in_valid_clear,
            req=clear_req if in_valid_clear else None,
            out_ready=out_ready_clear,
            flush={source: 1},
        )
        assert flush_result.flush_active and not flush_result.reset_active
        assert len(env.model) == 0
        expected_acc = bool(in_valid_clear and count < 40)
        expected_del = bool(out_ready_clear and count > 0)
        assert flush_result.accepted is expected_acc
        assert flush_result.delivered is expected_del
        if expected_del:
            assert flush_result.delivered_request is not None
            assert flush_result.actual_state[2] == old_head
        post = await env.cycle(in_valid=0, out_ready=0)
        assert post.actual_state == (1, 0, None)
        new_req, _, delivery, _ = await settle_new()
        expected_rec = (
            source,
            count,
            int(count < 40),
            int(count > 0),
            old_head,
            expected_acc,
            expected_del,
            0,
            None,
            expected_output(new_req),
        )
        actual_rec = (
            source,
            flush_result.occupancy_before,
            flush_result.in_ready,
            flush_result.out_valid,
            flush_result.actual_state[2],
            flush_result.accepted,
            flush_result.delivered,
            post.out_valid,
            post.actual_state[2],
            delivery.actual_state[2],
        )
        if count == 0:
            single_expected["empty"].append(expected_rec)
            single_actual["empty"].append(actual_rec)
        elif count == 40:
            single_expected["full"].append(expected_rec)
            single_actual["full"].append(actual_rec)
        elif expected_acc and expected_del:
            single_expected["partial"].append(expected_rec)
            single_actual["partial"].append(actual_rec)

    ut_check(
        "M-CLEAR-SINGLE-EMPTY",
        expected=single_expected["empty"],
        actual=single_actual["empty"],
    )
    ut_check(
        "M-CLEAR-SINGLE-PARTIAL",
        expected=single_expected["partial"],
        actual=single_actual["partial"],
    )
    ut_check(
        "M-CLEAR-SINGLE-FULL",
        expected=single_expected["full"],
        actual=single_actual["full"],
    )

    multi_expected = []
    multi_actual = []
    for _ in range(2):
        count = rng.randint(1, 40)
        subset = rng.sample(SOURCES, rng.randint(2, 5))
        old_reqs = await fill(count)
        old_head = expected_output(old_reqs[0])
        in_valid_clear = rng.randint(0, 1)
        out_ready_clear = rng.randint(0, 1)
        clear_req = unique.make()
        flush_result = await env.cycle(
            in_valid=in_valid_clear,
            req=clear_req if in_valid_clear else None,
            out_ready=out_ready_clear,
            flush={source: 1 for source in subset},
        )
        assert flush_result.flush_active and not flush_result.reset_active
        assert len(env.model) == 0
        expected_acc = bool(in_valid_clear and count < 40)
        expected_del = bool(out_ready_clear and count > 0)
        assert flush_result.accepted is expected_acc
        assert flush_result.delivered is expected_del
        if expected_del:
            assert flush_result.actual_state[2] == old_head
        post = await env.cycle(in_valid=0, out_ready=0)
        assert post.actual_state == (1, 0, None)
        new_req, _, delivery, _ = await settle_new()
        multi_expected.append(
            (
                tuple(sorted(subset)),
                count,
                int(count < 40),
                int(count > 0),
                old_head,
                expected_acc,
                expected_del,
                0,
                None,
                expected_output(new_req),
            )
        )
        multi_actual.append(
            (
                tuple(sorted(subset)),
                flush_result.occupancy_before,
                flush_result.in_ready,
                flush_result.out_valid,
                flush_result.actual_state[2],
                flush_result.accepted,
                flush_result.delivered,
                post.out_valid,
                post.actual_state[2],
                delivery.actual_state[2],
            )
        )
    ut_check("M-CLEAR-MULTI", expected=multi_expected, actual=multi_actual)

    consec_expected = []
    consec_actual = []
    for _ in range(2):
        count = rng.randint(1, 40)
        source = rng.choice(SOURCES)
        length = rng.randint(2, 4)
        old_reqs = await fill(count)
        old_head = expected_output(old_reqs[0])
        consec_results = []
        for _ in range(length):
            in_valid = rng.randint(0, 1)
            req = unique.make() if in_valid else None
            result = await env.cycle(
                in_valid=in_valid,
                req=req,
                out_ready=rng.randint(0, 1),
                flush={source: 1},
            )
            assert result.flush_active and not result.reset_active
            assert len(env.model) == 0
            consec_results.append(result)
        post = await env.cycle(in_valid=0, out_ready=0)
        assert post.actual_state == (1, 0, None)
        new_req, accept, delivery, _ = await settle_new()
        expected_list = [
            (
                count if index == 0 else 0,
                int((count if index == 0 else 0) < 40),
                int((count if index == 0 else 0) > 0),
                old_head if index == 0 else None,
            )
            for index in range(length)
        ]
        actual_list = [
            (
                result.occupancy_before,
                result.in_ready,
                result.out_valid,
                result.actual_state[2],
            )
            for result in consec_results
        ]
        consec_expected.append(
            (
                expected_list,
                0,
                None,
                True,
                expected_output(new_req),
            )
        )
        consec_actual.append(
            (
                actual_list,
                post.out_valid,
                post.actual_state[2],
                accept.accepted,
                delivery.actual_state[2],
            )
        )
    ut_check("M-CLEAR-CONSEC", expected=consec_expected, actual=consec_actual)

    prio_expected = []
    prio_actual = []
    for _ in range(2):
        count = rng.randint(1, 39)
        subset = rng.sample(SOURCES, rng.randint(1, 3))
        old_reqs = await fill(count)
        old_head = expected_output(old_reqs[0])
        pre = await env.cycle(in_valid=0, out_ready=0)
        assert pre.out_valid == 1 and pre.in_ready == 1
        clear_req = unique.make()
        priority = await env.cycle(
            reset=1,
            flush={source: 1 for source in subset},
            in_valid=1,
            req=clear_req,
            out_ready=rng.randint(0, 1),
        )
        assert priority.reset_active and priority.flush_active
        assert priority.accepted_request is None
        assert priority.delivered_request is None
        assert priority.delivered is False
        assert len(env.model) == 0
        release = await env.cycle(reset=0, in_valid=0, out_ready=0)
        assert not release.reset_active and release.actual_state == (1, 0, None)
        new_req, accept, delivery, _ = await settle_new()
        prio_expected.append(
            (
                (count, 1, 1, old_head),
                (0, True, True, 1, 0, None, True, True),
                (0, None, True),
                expected_output(new_req),
            )
        )
        prio_actual.append(
            (
                (
                    pre.occupancy_before,
                    pre.in_ready,
                    pre.out_valid,
                    pre.actual_state[2],
                ),
                (
                    priority.occupancy_before,
                    priority.reset_active,
                    priority.flush_active,
                    priority.in_ready,
                    priority.out_valid,
                    priority.actual_state[2],
                    priority.accepted_request is None,
                    priority.delivered_request is None,
                ),
                (release.out_valid, release.actual_state[2], accept.accepted),
                delivery.actual_state[2],
            )
        )
    ut_check(
        "M-CLEAR-RESET-PRIORITY", expected=prio_expected, actual=prio_actual
    )

    await env.finish(observe_cycles=1)
    assert len(env.model) == 0


@pytest.mark.random
@pytest.mark.scenario("CLEAR-RESET")
@pytest.mark.asyncio
async def test_random_async_reset(uca_l2mq_env, ut_check, request):
    """Random occupancy and reset hold lengths; hold writes never survive."""
    env = uca_l2mq_env
    rng = random.Random(_task_seed(request) * 1000003 + 61)
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    unique = UniqueRequestFactory(rng, base=0x200000)
    async_expected = []
    async_actual = []
    hold_expected = []
    hold_actual = []
    delivered_new_vpns = set()

    for _ in range(4):
        count = rng.choice([1, 2, rng.randint(3, 39), 40])
        old_reqs = [unique.make() for _ in range(count)]
        for req in old_reqs:
            result = await env.cycle(in_valid=1, req=req, out_ready=0)
            assert result.accepted and not result.delivered
        old_head = expected_output(old_reqs[0])
        pre_block = await env.cycle(in_valid=0, out_ready=0)
        assert pre_block.out_valid == 1
        assert pre_block.in_ready == int(count < 40)
        assert pre_block.delivered is False

        hold_req = unique.make()
        hold_cycles = rng.randint(1, 4)
        reset_results = []
        for _ in range(hold_cycles):
            result = await env.cycle(
                reset=1,
                in_valid=1,
                req=hold_req,
                out_ready=rng.randint(0, 1),
            )
            assert result.reset_active
            assert result.accepted_request is None
            assert len(env.model) == 0
            assert result.out_valid == 0 and result.in_ready == 1
            assert result.actual_state[2] is None
            reset_results.append(result)
        first = reset_results[0]
        assert first.clock_level == 0

        new_req = unique.make()
        release = await env.cycle(reset=0, in_valid=1, req=new_req, out_ready=0)
        assert not release.reset_active
        assert release.accepted and not release.delivered
        assert release.actual_state == (1, 0, None)
        new_delivery = await env.cycle(in_valid=0, out_ready=1)
        assert new_delivery.delivered and not new_delivery.accepted
        assert new_delivery.actual_state[2] == expected_output(new_req)
        observe = await env.cycle(in_valid=0, out_ready=1)
        assert not observe.delivered
        assert len(env.model) == 0
        assert all(item.vpn != hold_req.vpn for item in env.accepted_history)
        delivered_new_vpns.add(new_req.vpn)

        async_expected.append(
            (
                (1, int(count < 40), old_head),
                (0, True, 0, 1, None),
                (0, None, expected_output(new_req)),
            )
        )
        async_actual.append(
            (
                (pre_block.out_valid, pre_block.in_ready, pre_block.actual_state[2]),
                (
                    first.clock_level,
                    first.reset_active,
                    first.out_valid,
                    first.in_ready,
                    first.actual_state[2],
                ),
                (
                    release.out_valid,
                    release.actual_state[2],
                    new_delivery.actual_state[2],
                ),
            )
        )
        hold_expected.append(
            (
                [(True, 0, 1, True)] * len(reset_results),
                (True, [expected_output(new_req)]),
            )
        )
        hold_actual.append(
            (
                [
                    (
                        result.reset_active,
                        result.out_valid,
                        result.in_ready,
                        result.accepted_request is None,
                    )
                    for result in reset_results
                ],
                (release.accepted, [new_delivery.actual_state[2]]),
            )
        )

    ut_check("M-CLEAR-RESET-ASYNC", expected=async_expected, actual=async_actual)
    ut_check("M-CLEAR-RESET-HOLD", expected=hold_expected, actual=hold_actual)
    assert all(
        item.vpn in delivered_new_vpns for item in env.delivered_history
    )

    await env.finish(observe_cycles=1)
    assert len(env.model) == 0
