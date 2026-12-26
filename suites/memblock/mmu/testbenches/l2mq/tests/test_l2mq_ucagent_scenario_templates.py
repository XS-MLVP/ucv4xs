"""Scenario tests for active L2TlbMissQueue verification scenarios.

Each implemented test drives legal port transactions through the real compiled
DUT environment, compares observed port snapshots against the independent
reference queue and scenario-specific port-history expectations via ``ut_check``
with the verification matrix ids, and settles all completion obligations before
returning.  ``DATA-FIELDS`` lives in ``test_basic_api.py``.
"""

import pytest

from suites.memblock.mmu.testbenches.l2mq.env.ucagent import Request


def expected_output(request):
    return (
        request.vpn,
        request.s2xlate,
        request.source,
        0,
        request.is_llptw,
        0,
    )


def make_req(vpn, s2xlate=0, source=0, is_llptw=0):
    return Request(vpn=vpn, s2xlate=s2xlate, source=source, is_llptw=is_llptw)


def require(result, *, accepted=None, delivered=None, context=""):
    if accepted is not None:
        assert result.accepted is accepted, (
            f"{context}: expected accepted={accepted}, got {result.accepted}"
        )
    if delivered is not None:
        assert result.delivered is delivered, (
            f"{context}: expected delivered={delivered}, got {result.delivered}"
        )


def observed_deliveries(results):
    """Pair each settled model identity with the actual DUT head sampled on D."""
    return [
        (r.delivered_request.identity, r.actual_state[2])
        for r in results
        if r.delivered and r.delivered_request is not None
    ]


def observed_ready_valid(results):
    return [(r.actual_state[0], r.actual_state[1]) for r in results]


@pytest.mark.scenario("SRC-WAIT-HOLD")
@pytest.mark.asyncio
async def test_scenario_src_wait_hold(uca_l2mq_env, ut_check):
    """Upstream holds valid and four fields across full wait pairs until accepted."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    history = []

    async def step(in_valid, req, out_ready):
        result = await env.cycle(in_valid=in_valid, req=req, out_ready=out_ready)
        snapshot = env.ports.sample_inputs()
        fields = tuple(
            snapshot[name].as_int()
            for name in ("in_vpn", "in_s2xlate", "in_source", "in_is_llptw")
        )
        history.append((result, fields))
        return result

    fill_reqs = [
        make_req(0xA200 + index, index & 3, (index >> 2) & 3, index & 1)
        for index in range(40)
    ]
    for req in fill_reqs:
        result = await step(1, req, 0)
        require(result, accepted=True, delivered=False, context="hold fill")
    assert len(env.model) == 40

    wait_req = make_req(0xA900, 2, 1, 1)
    wait_fields = wait_req.as_tuple()
    wait0 = await step(1, wait_req, 0)
    wait1 = await step(1, wait_req, 0)
    wait2 = await step(1, wait_req, 1)
    admit = await step(1, wait_req, 1)
    require(wait0, accepted=False, delivered=False, context="full wait target low 0")
    require(wait1, accepted=False, delivered=False, context="full wait target low 1")
    require(wait2, accepted=False, delivered=True, context="full wait target ready")
    require(admit, accepted=True, delivered=True, context="wait request admitted")

    while len(env.model) > 0:
        result = await step(0, None, 1)
        require(result, accepted=False, delivered=True, context="hold drain")
    assert len(env.model) == 0

    wait_indices = [
        index
        for index, (result, _) in enumerate(history)
        if result.in_valid == 1
        and result.in_ready == 0
        and not result.reset_active
        and not result.flush_active
    ]
    expected_wait = [
        (40, 1, 0, 1, wait_fields, 0, False, False),
        (40, 1, 0, 1, wait_fields, 0, False, False),
        (40, 1, 0, 1, wait_fields, 1, False, True),
    ]
    actual_wait = [
        (
            history[index][0].occupancy_before,
            history[index][0].in_valid,
            history[index][0].in_ready,
            history[index][0].out_valid,
            history[index][1],
            history[index][0].out_ready,
            history[index][0].accepted,
            history[index][0].delivered,
        )
        for index in wait_indices
    ]
    ut_check("M-HOLD-WAIT-ENTER", expected=expected_wait, actual=actual_wait)

    expected_hold = []
    actual_hold = []
    for index in wait_indices:
        if index + 1 >= len(history):
            continue
        next_result, next_fields = history[index + 1]
        if next_result.reset_active or next_result.flush_active:
            continue
        expected_hold.append((1, wait_fields))
        actual_hold.append((next_result.in_valid, next_fields))
    assert len(expected_hold) == len(expected_wait) == 3
    ut_check("M-HOLD-STABLE", expected=expected_hold, actual=actual_hold)

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.scenario("DATA-ORDER-DUP")
@pytest.mark.asyncio
async def test_scenario_data_order_dup(uca_l2mq_env, ut_check):
    """Duplicate payloads and same-VPN/different-source requests each deliver once."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    duplicate = make_req(0x1234, 1, 2, 1)
    requests = [
        duplicate,
        duplicate,
        make_req(0x1234, 1, 0, 1),
        make_req(0x1234, 1, 3, 0),
        duplicate,
        make_req(0, 0, 0, 0),
        make_req((1 << 38) - 1, 3, 3, 1),
        duplicate,
    ]
    results = []
    for req in requests[:3]:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="initial accept")
        results.append(result)
    for req in requests[3:]:
        result = await env.cycle(in_valid=1, req=req, out_ready=1)
        require(result, accepted=True, delivered=True, context="dual transfer")
        results.append(result)
    results.extend(await env.drain())

    assert len(env.model) == 0
    assert [
        (item.identity, (item.vpn, item.s2xlate, item.source, item.is_llptw))
        for item in env.accepted_history
    ] == [(index, req.as_tuple()) for index, req in enumerate(requests)]

    expected_deliveries = [
        (index, expected_output(req)) for index, req in enumerate(requests)
    ]
    actual_deliveries = observed_deliveries(results)
    ut_check(
        "M-DATA-ORDER-ONCE",
        expected=expected_deliveries,
        actual=actual_deliveries,
    )

    duplicate_ids = [index for index, req in enumerate(requests) if req == duplicate]
    assert len(duplicate_ids) >= 3
    expected_duplicates = [
        (index, expected_output(requests[index])) for index in duplicate_ids
    ]
    actual_duplicates = [
        (identity, head)
        for identity, head in actual_deliveries
        if identity in duplicate_ids
    ]
    ut_check(
        "M-DATA-DUPLICATE",
        expected=expected_duplicates,
        actual=actual_duplicates,
    )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.scenario("DATA-BACKPRESSURE")
@pytest.mark.asyncio
async def test_scenario_data_backpressure(uca_l2mq_env, ut_check):
    """Blocked head holds its accepted fields for both low-level-flag values."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    for round_index, head_llptw in enumerate((0, 1)):
        start_identity = env.model.accept_total
        base = 0x300 + round_index * 0x100
        head = make_req(base, 1 + round_index, 1, head_llptw)
        tail = [
            make_req(base + 0x11, 0, 2, 1 - head_llptw),
            make_req(base + 0x12, 2, 3, head_llptw),
        ]
        accepted_this_round = [head] + tail
        round_results = []
        blocked_results = []

        head_result = await env.cycle(in_valid=1, req=head, out_ready=0)
        require(head_result, accepted=True, delivered=False, context="head accept")
        round_results.append(head_result)
        for req in tail:
            result = await env.cycle(in_valid=1, req=req, out_ready=0)
            require(
                result,
                accepted=True,
                delivered=False,
                context="tail accept while blocked",
            )
            round_results.append(result)
            blocked_results.append(result)

        candidate = make_req(base + 0x77, 3, 0, 1 - head_llptw)
        idle_candidate = await env.cycle(in_valid=0, req=candidate, out_ready=0)
        require(
            idle_candidate,
            accepted=False,
            delivered=False,
            context="idle candidate change",
        )
        round_results.append(idle_candidate)
        blocked_results.append(idle_candidate)

        for result in blocked_results:
            assert result.out_valid == 1 and result.out_ready == 0
            assert result.delivered is False
            assert 0 < result.occupancy_before < 40

        expected_blocked = [expected_output(head)] * len(blocked_results)
        actual_blocked = [result.actual_state[2] for result in blocked_results]
        ut_check(
            "M-DATA-BLOCK-HOLD", expected=expected_blocked, actual=actual_blocked
        )

        release = await env.cycle(in_valid=0, out_ready=1)
        require(release, accepted=False, delivered=True, context="release head")
        round_results.append(release)
        round_results.extend(await env.drain())
        assert len(env.model) == 0

        expected_release = [
            (start_identity + index, expected_output(req))
            for index, req in enumerate(accepted_this_round)
        ]
        actual_release = observed_deliveries(round_results)
        ut_check(
            "M-DATA-BLOCK-RELEASE",
            expected=expected_release,
            actual=actual_release,
        )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.scenario("DATA-IDLE-NO-WRITE")
@pytest.mark.asyncio
async def test_scenario_data_idle_no_write(uca_l2mq_env, ut_check):
    """Edges without an acceptance handshake write nothing and create no ghosts."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    initial = [
        make_req(0x100 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(3)
    ]
    accepted_reqs = []
    results = []
    for req in initial:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="initial accept")
        results.append(result)
        accepted_reqs.append(req)

    idle_cycles = []
    for index in range(4):
        candidate = make_req(
            0x800 + index * 0x40 + index, index & 3, index & 3, index & 1
        )
        result = await env.cycle(in_valid=0, req=candidate, out_ready=0)
        require(result, accepted=False, delivered=False, context="idle no-write")
        results.append(result)
        idle_cycles.append(result)

    for index in range(3):
        candidate = make_req(0x900 + index * 0x40, 1, 2, 1)
        result = await env.cycle(in_valid=0, req=candidate, out_ready=1)
        require(result, accepted=False, delivered=True, context="idle drain")
        results.append(result)
    assert len(env.model) == 0

    for index in range(40):
        req = make_req(0x200 + index, index & 3, (index >> 1) & 3, index & 1)
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="fill to full")
        results.append(result)
        accepted_reqs.append(req)
    assert len(env.model) == 40

    full_candidate = make_req(0x999, 3, 2, 1)
    full_idle = []
    for _ in range(2):
        result = await env.cycle(
            in_valid=1, req=full_candidate, out_ready=0
        )
        require(
            result,
            accepted=False,
            delivered=False,
            context="full idle no-write",
        )
        assert result.in_ready == 0
        results.append(result)
        full_idle.append(result)

    results.extend(await env.drain())
    assert len(env.model) == 0
    assert len(env.accepted_history) == len(accepted_reqs) == 43
    assert all(item.vpn < 0x800 for item in env.accepted_history)

    expected_deliveries = [
        (index, expected_output(req)) for index, req in enumerate(accepted_reqs)
    ]
    actual_deliveries = observed_deliveries(results)
    expected_no_write = (
        [False] * len(idle_cycles),
        [False] * len(full_idle),
        expected_deliveries,
    )
    actual_no_write = (
        [result.accepted for result in idle_cycles],
        [result.accepted for result in full_idle],
        actual_deliveries,
    )
    ut_check(
        "M-DATA-NO-WRITE", expected=expected_no_write, actual=actual_no_write
    )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.scenario("LIMIT-FULL-RELEASE")
@pytest.mark.asyncio
async def test_scenario_limit_full_release(uca_l2mq_env, ut_check):
    """Empty no-bypass, full wait/release, middle dual transfer and drain."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    results = []
    first_req = make_req(0x10, 1, 1, 0)
    first_accept = await env.cycle(in_valid=1, req=first_req, out_ready=1)
    require(
        first_accept,
        accepted=True,
        delivered=False,
        context="empty accept with target ready",
    )
    results.append(first_accept)
    first_delivery = await env.cycle(in_valid=0, out_ready=1)
    require(
        first_delivery,
        accepted=False,
        delivered=True,
        context="first delivery next edge",
    )
    results.append(first_delivery)

    fill_reqs = [
        make_req(0x200 + index, index & 3, (index >> 2) & 3, index & 1)
        for index in range(40)
    ]
    for req in fill_reqs:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="fill accept")
        results.append(result)
    assert len(env.model) == 40

    req41 = make_req(0x900, 2, 3, 1)
    full_wait0 = await env.cycle(in_valid=1, req=req41, out_ready=0)
    require(
        full_wait0,
        accepted=False,
        delivered=False,
        context="full wait target not ready",
    )
    results.append(full_wait0)
    full_wait1 = await env.cycle(in_valid=1, req=req41, out_ready=1)
    require(
        full_wait1,
        accepted=False,
        delivered=True,
        context="full release old head only",
    )
    results.append(full_wait1)
    release_next = await env.cycle(in_valid=1, req=req41, out_ready=1)
    require(
        release_next,
        accepted=True,
        delivered=True,
        context="ready recovered next edge",
    )
    results.append(release_next)

    dual_results = [release_next]
    for index in range(8):
        req = make_req(0x500 + index, index & 3, (index >> 1) & 3, index & 1)
        result = await env.cycle(in_valid=1, req=req, out_ready=1)
        require(
            result,
            accepted=True,
            delivered=True,
            context="middle dual transfer",
        )
        results.append(result)
        dual_results.append(result)

    results.extend(await env.drain())
    assert len(env.model) == 0
    for _ in range(2):
        result = await env.cycle(in_valid=0, out_ready=1)
        require(result, accepted=False, delivered=False, context="post-drain idle")
        results.append(result)

    occupancies = [result.occupancy_before for result in results]
    assert all(0 <= n <= 40 for n in occupancies)
    assert {0, 1, 39, 40}.issubset(set(occupancies))
    expected_rv = [(int(n < 40), int(n > 0)) for n in occupancies]
    ut_check(
        "M-LIMIT-OCC",
        expected=expected_rv,
        actual=observed_ready_valid(results),
    )

    expected_wait = [
        (40, 0, 1, False, False),
        (40, 0, 1, False, True),
    ]
    actual_wait = [
        (r.occupancy_before, r.in_ready, r.out_valid, r.accepted, r.delivered)
        for r in (full_wait0, full_wait1)
    ]
    ut_check("M-LIMIT-FULL-WAIT", expected=expected_wait, actual=actual_wait)

    expected_release = [
        (40, 0, 1, False, True, expected_output(fill_reqs[0])),
        (39, 1, 1, True, True, expected_output(fill_reqs[1])),
    ]
    actual_release = [
        (
            r.occupancy_before,
            r.in_ready,
            r.out_valid,
            r.accepted,
            r.delivered,
            r.actual_state[2],
        )
        for r in (full_wait1, release_next)
    ]
    ut_check(
        "M-LIMIT-FULL-RELEASE",
        expected=expected_release,
        actual=actual_release,
    )

    expected_dual = [
        (39, True, True, expected_output(fill_reqs[1 + index]))
        for index in range(len(dual_results))
    ]
    actual_dual = [
        (r.occupancy_before, r.accepted, r.delivered, r.actual_state[2])
        for r in dual_results
    ]
    ut_check("M-LIMIT-DUAL", expected=expected_dual, actual=actual_dual)

    expected_empty = [
        (0, 1, 0, True, False, None),
        (1, 1, 1, False, True, expected_output(first_req)),
    ]
    actual_empty = [
        (
            r.occupancy_before,
            r.in_ready,
            r.out_valid,
            r.accepted,
            r.delivered,
            r.actual_state[2],
        )
        for r in (first_accept, first_delivery)
    ]
    ut_check(
        "M-LIMIT-EMPTY-NOBYPASS", expected=expected_empty, actual=actual_empty
    )

    assert len(env.accepted_history) == len(env.delivered_history) == 50
    await env.finish()
    assert len(env.model) == 0


@pytest.mark.scenario("LIMIT-WRAP")
@pytest.mark.asyncio
async def test_scenario_limit_wrap(uca_l2mq_env, ut_check):
    """Cumulative acceptances cross 40 and delivery stays in acceptance order."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    requests = [
        make_req(0x4000 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(82)
    ]
    results = []
    for req in requests[:40]:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="wrap fill")
        results.append(result)
    assert len(env.model) == 40

    full_release = await env.cycle(in_valid=1, req=requests[40], out_ready=1)
    require(
        full_release,
        accepted=False,
        delivered=True,
        context="wrap full release",
    )
    results.append(full_release)
    admit40 = await env.cycle(in_valid=1, req=requests[40], out_ready=1)
    require(
        admit40,
        accepted=True,
        delivered=True,
        context="wrap admit 41st",
    )
    results.append(admit40)
    for req in requests[41:]:
        result = await env.cycle(in_valid=1, req=req, out_ready=1)
        require(
            result,
            accepted=True,
            delivered=True,
            context="wrap dual transfer",
        )
        results.append(result)
    assert len(env.model) == 39
    results.extend(await env.drain())
    assert len(env.model) == 0
    assert env.model.accept_total == 82

    running = 0
    crossed = False
    for result in results:
        if result.accepted:
            running += 1
            if running > 40:
                crossed = True
    assert crossed and running == 82

    expected_deliveries = [
        (index, expected_output(req)) for index, req in enumerate(requests)
    ]
    actual_deliveries = observed_deliveries(results)
    ut_check(
        "M-LIMIT-WRAP-ORDER",
        expected=expected_deliveries,
        actual=actual_deliveries,
    )

    occupancies = [result.occupancy_before for result in results]
    assert all(0 <= n <= 40 for n in occupancies)
    expected_cap = [(int(n < 40), int(n > 0)) for n in occupancies]
    ut_check(
        "M-LIMIT-WRAP-CAP",
        expected=expected_cap,
        actual=observed_ready_valid(results),
    )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.scenario("CLEAR-SINGLE")
@pytest.mark.asyncio
async def test_scenario_clear_single(uca_l2mq_env, ut_check):
    """Each of the five flush sources alone clears empty/partial-dual/full states."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    specs = [
        ("sfence", "empty", 0, True, False),
        ("satp", "partial_dual", 5, True, True),
        ("vsatp", "full", 40, False, False),
        ("hgatp", "partial_dual", 5, True, True),
        ("priv_virt", "empty", 0, False, False),
    ]
    expected_by_class = {"empty": [], "partial_dual": [], "full": []}
    actual_by_class = {"empty": [], "partial_dual": [], "full": []}

    for round_index, (source, occupancy_class, old_count, flush_in_valid, flush_out_ready) in enumerate(specs):
        assert len(env.model) == 0
        old_reqs = [
            make_req(
                0x1000 + round_index * 0x100 + index,
                index & 3,
                (index >> 1) & 3,
                index & 1,
            )
            for index in range(old_count)
        ]
        for req in old_reqs:
            result = await env.cycle(in_valid=1, req=req, out_ready=0)
            require(
                result,
                accepted=True,
                delivered=False,
                context="single flush old accept",
            )
        assert len(env.model) == old_count
        old_head_output = expected_output(old_reqs[0]) if old_reqs else None
        old_head_before = env.model.head

        clear_req = make_req(
            0xC000 + round_index * 0x100, 3, 2, 1
        )
        new_req = make_req(
            0x8000 + round_index * 0x100,
            (round_index + 1) & 3,
            round_index & 3,
            round_index & 1,
        )
        flush_result = await env.cycle(
            in_valid=1 if flush_in_valid else 0,
            req=clear_req if flush_in_valid else None,
            out_ready=1 if flush_out_ready else 0,
            flush={source: 1},
        )
        assert flush_result.flush_active is True
        assert flush_result.reset_active is False
        assert len(env.model) == 0
        expected_flush_accepted = bool(flush_in_valid and old_count < 40)
        expected_flush_delivered = bool(flush_out_ready and old_count > 0)
        assert flush_result.accepted is expected_flush_accepted
        assert flush_result.delivered is expected_flush_delivered
        if expected_flush_delivered:
            assert old_head_before is not None
            assert flush_result.delivered_request == old_head_before
            assert flush_result.actual_state[2] == old_head_output

        release_result = await env.cycle(in_valid=1, req=new_req, out_ready=0)
        require(
            release_result,
            accepted=True,
            delivered=False,
            context="single flush new accept",
        )
        assert release_result.actual_state == (1, 0, None)
        new_delivery = await env.cycle(in_valid=0, out_ready=1)
        require(
            new_delivery,
            accepted=False,
            delivered=True,
            context="single flush new delivery",
        )
        assert new_delivery.actual_state[2] == expected_output(new_req)
        assert len(env.model) == 0
        observe = await env.cycle(in_valid=0, out_ready=1)
        require(
            observe,
            accepted=False,
            delivered=False,
            context="single flush post drain",
        )

        round_deliveries = []
        if flush_result.delivered:
            round_deliveries.append(flush_result)
        round_deliveries.append(new_delivery)

        expected_record = (
            source,
            old_count,
            int(old_count < 40),
            int(old_count > 0),
            old_head_output,
            expected_flush_accepted,
            expected_flush_delivered,
            0,
            None,
            [old_head_output] * int(expected_flush_delivered)
            + [expected_output(new_req)],
        )
        actual_record = (
            source,
            flush_result.occupancy_before,
            flush_result.in_ready,
            flush_result.out_valid,
            flush_result.actual_state[2],
            flush_result.accepted,
            flush_result.delivered,
            release_result.out_valid,
            release_result.actual_state[2],
            [result.actual_state[2] for result in round_deliveries],
        )
        expected_by_class[occupancy_class].append(expected_record)
        actual_by_class[occupancy_class].append(actual_record)

    assert {spec[0] for spec in specs} == {
        "sfence",
        "satp",
        "vsatp",
        "hgatp",
        "priv_virt",
    }
    ut_check(
        "M-CLEAR-SINGLE-EMPTY",
        expected=expected_by_class["empty"],
        actual=actual_by_class["empty"],
    )
    ut_check(
        "M-CLEAR-SINGLE-PARTIAL",
        expected=expected_by_class["partial_dual"],
        actual=actual_by_class["partial_dual"],
    )
    ut_check(
        "M-CLEAR-SINGLE-FULL",
        expected=expected_by_class["full"],
        actual=actual_by_class["full"],
    )

    await env.finish(observe_cycles=1)
    assert len(env.model) == 0


@pytest.mark.scenario("CLEAR-MULTI-CONSEC")
@pytest.mark.asyncio
async def test_scenario_clear_multi_consec(uca_l2mq_env, ut_check):
    """Simultaneous and consecutive flush sources each clear all old entries."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    old_multi = [
        make_req(0x41000 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(4)
    ]
    for req in old_multi:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="multi old accept")
    assert len(env.model) == 4
    new_multi = make_req(0x42000, 1, 2, 1)
    multi_flush = await env.cycle(
        in_valid=0, out_ready=0, flush={"sfence": 1, "satp": 1}
    )
    assert multi_flush.flush_active and not multi_flush.reset_active
    assert len(env.model) == 0
    multi_accept = await env.cycle(in_valid=1, req=new_multi, out_ready=0)
    require(
        multi_accept, accepted=True, delivered=False, context="multi new accept"
    )
    multi_delivery = await env.cycle(in_valid=0, out_ready=1)
    require(
        multi_delivery,
        accepted=False,
        delivered=True,
        context="multi new delivery",
    )
    assert len(env.model) == 0

    expected_multi = (
        4,
        1,
        1,
        expected_output(old_multi[0]),
        False,
        False,
        0,
        None,
        [expected_output(new_multi)],
    )
    actual_multi = (
        multi_flush.occupancy_before,
        multi_flush.in_ready,
        multi_flush.out_valid,
        multi_flush.actual_state[2],
        multi_flush.accepted,
        multi_flush.delivered,
        multi_accept.out_valid,
        multi_accept.actual_state[2],
        [multi_delivery.actual_state[2]],
    )
    ut_check("M-CLEAR-MULTI", expected=expected_multi, actual=actual_multi)

    old_consec = [
        make_req(0x51000 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(3)
    ]
    for req in old_consec:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(
            result, accepted=True, delivered=False, context="consec old accept"
        )
    assert len(env.model) == 3
    consec_results = []
    for _ in range(3):
        result = await env.cycle(in_valid=0, out_ready=0, flush={"vsatp": 1})
        assert result.flush_active and not result.reset_active
        consec_results.append(result)
    assert len(env.model) == 0
    new_consec = make_req(0x52000, 2, 3, 0)
    consec_release = await env.cycle(in_valid=1, req=new_consec, out_ready=0)
    require(
        consec_release,
        accepted=True,
        delivered=False,
        context="consec release accept",
    )
    consec_delivery = await env.cycle(in_valid=0, out_ready=1)
    require(
        consec_delivery,
        accepted=False,
        delivered=True,
        context="consec new delivery",
    )
    assert len(env.model) == 0

    expected_consec = (
        [
            (3, 1, expected_output(old_consec[0]), False),
            (0, 0, None, False),
            (0, 0, None, False),
        ],
        0,
        None,
        True,
        [expected_output(new_consec)],
    )
    actual_consec = (
        [
            (
                result.occupancy_before,
                result.out_valid,
                result.actual_state[2],
                result.delivered,
            )
            for result in consec_results
        ],
        consec_release.out_valid,
        consec_release.actual_state[2],
        consec_release.accepted,
        [consec_delivery.actual_state[2]],
    )
    ut_check("M-CLEAR-CONSEC", expected=expected_consec, actual=actual_consec)

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0


@pytest.mark.scenario("CLEAR-RESET")
@pytest.mark.asyncio
async def test_scenario_clear_reset(uca_l2mq_env, ut_check):
    """Async reset between edges drops valid immediately and hold writes never live."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    old_reqs = [
        make_req(0x61000 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(3)
    ]
    for req in old_reqs:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="old accept")
    assert len(env.model) == 3
    old_head = expected_output(old_reqs[0])
    pre_block = await env.cycle(in_valid=0, out_ready=0)
    assert pre_block.out_valid == 1 and pre_block.in_ready == 1
    assert pre_block.delivered is False

    hold_req = make_req(0x62000, 3, 3, 1)
    reset_results = []
    for _ in range(3):
        result = await env.cycle(
            reset=1, in_valid=1, req=hold_req, out_ready=0
        )
        assert result.reset_active is True
        assert result.accepted_request is None
        assert len(env.model) == 0
        reset_results.append(result)
    first_reset = reset_results[0]
    assert first_reset.clock_level == 0
    assert first_reset.out_valid == 0 and first_reset.in_ready == 1
    assert first_reset.actual_state[2] is None

    new_req = make_req(0x63000, 2, 1, 0)
    release = await env.cycle(reset=0, in_valid=1, req=new_req, out_ready=0)
    require(release, accepted=True, delivered=False, context="release new accept")
    assert release.actual_state == (1, 0, None)
    new_delivery = await env.cycle(in_valid=0, out_ready=1)
    require(
        new_delivery, accepted=False, delivered=True, context="release new delivery"
    )
    assert new_delivery.actual_state[2] == expected_output(new_req)
    assert len(env.model) == 0
    observe = await env.cycle(in_valid=0, out_ready=1)
    require(observe, accepted=False, delivered=False, context="post-drain idle")
    assert all(item.vpn != 0x62000 for item in env.accepted_history)

    expected_async = (
        (1, 1, old_head),
        (0, True, 0, 1, None),
        (0, None, expected_output(new_req)),
    )
    actual_async = (
        (pre_block.out_valid, pre_block.in_ready, pre_block.actual_state[2]),
        (
            first_reset.clock_level,
            first_reset.reset_active,
            first_reset.out_valid,
            first_reset.in_ready,
            first_reset.actual_state[2],
        ),
        (release.out_valid, release.actual_state[2], new_delivery.actual_state[2]),
    )
    ut_check("M-CLEAR-RESET-ASYNC", expected=expected_async, actual=actual_async)

    expected_hold = (
        [(True, 0, 1, True)] * len(reset_results),
        (True, [expected_output(new_req)]),
    )
    actual_hold = (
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
    ut_check("M-CLEAR-RESET-HOLD", expected=expected_hold, actual=actual_hold)

    await env.finish()
    assert len(env.model) == 0


@pytest.mark.scenario("CLEAR-RESET-PRIORITY")
@pytest.mark.asyncio
async def test_scenario_clear_reset_priority(uca_l2mq_env, ut_check):
    """Coincident reset and flush clear with reset priority; old entries never return."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    old_reqs = [
        make_req(0x71000 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(4)
    ]
    for req in old_reqs:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="old accept")
    pre_state = await env.cycle(in_valid=0, out_ready=0)
    assert pre_state.out_valid == 1 and pre_state.in_ready == 1

    clear_req = make_req(0x72000, 3, 2, 1)
    priority = await env.cycle(
        reset=1, flush={"sfence": 1}, in_valid=1, req=clear_req, out_ready=1
    )
    assert priority.reset_active and priority.flush_active
    assert priority.accepted_request is None and priority.delivered_request is None
    assert priority.delivered is False
    assert len(env.model) == 0

    release = await env.cycle(reset=0, in_valid=0, out_ready=0)
    assert release.reset_active is False
    require(release, accepted=False, delivered=False, context="priority release")
    assert release.actual_state == (1, 0, None)

    new_req = make_req(0x73000, 1, 0, 1)
    new_accept = await env.cycle(in_valid=1, req=new_req, out_ready=0)
    require(new_accept, accepted=True, delivered=False, context="priority new accept")
    new_delivery = await env.cycle(in_valid=0, out_ready=1)
    require(
        new_delivery, accepted=False, delivered=True, context="priority new delivery"
    )
    assert new_delivery.actual_state[2] == expected_output(new_req)
    observe = await env.cycle(in_valid=0, out_ready=1)
    require(observe, accepted=False, delivered=False, context="priority post drain")
    assert len(env.model) == 0

    expected_priority = (
        (4, 1, 1, expected_output(old_reqs[0])),
        (0, True, True, 1, 0, None, True, True),
        (0, None, True),
        [expected_output(new_req)],
    )
    actual_priority = (
        (
            pre_state.occupancy_before,
            pre_state.in_ready,
            pre_state.out_valid,
            pre_state.actual_state[2],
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
        (release.out_valid, release.actual_state[2], new_accept.accepted),
        [new_delivery.actual_state[2]],
    )
    ut_check(
        "M-CLEAR-RESET-PRIORITY",
        expected=expected_priority,
        actual=actual_priority,
    )

    await env.finish()
    assert len(env.model) == 0


@pytest.mark.scenario("CLEAR-INACTIVE")
@pytest.mark.asyncio
async def test_scenario_clear_inactive(uca_l2mq_env, ut_check):
    """All flush low and reset inactive never cancels or loses entries."""
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    requests = [
        make_req(0x81000 + index, index & 3, (index >> 1) & 3, index & 1)
        for index in range(6)
    ]
    results = []
    for req in requests[:3]:
        result = await env.cycle(in_valid=1, req=req, out_ready=0)
        require(result, accepted=True, delivered=False, context="inactive accept")
        results.append(result)
    result = await env.cycle(in_valid=1, req=requests[3], out_ready=1)
    require(result, accepted=True, delivered=True, context="inactive dual 3")
    results.append(result)
    result = await env.cycle(in_valid=1, req=requests[4], out_ready=0)
    require(result, accepted=True, delivered=False, context="inactive hold 4")
    results.append(result)
    result = await env.cycle(in_valid=1, req=requests[5], out_ready=1)
    require(result, accepted=True, delivered=True, context="inactive dual 5")
    results.append(result)
    results.extend(await env.drain())
    assert len(env.model) == 0
    assert len(env.accepted_history) == 6
    assert len(env.delivered_history) == 6

    expected_inactive = (
        [False] * len(results),
        [(index, expected_output(req)) for index, req in enumerate(requests)],
    )
    actual_inactive = (
        [result.flush_active or result.reset_active for result in results],
        observed_deliveries(results),
    )
    ut_check(
        "M-CLEAR-INACTIVE", expected=expected_inactive, actual=actual_inactive
    )

    await env.finish(observe_cycles=2)
    assert len(env.model) == 0
