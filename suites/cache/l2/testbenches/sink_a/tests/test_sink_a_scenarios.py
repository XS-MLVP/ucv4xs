"""Transaction scenarios on the real, two-state SinkA cut point."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.sink_a.transactions import (
    APayload, ICACHE_GET_X, ICACHE_GET_Y, Offer, PrefetchPayload, TaskPayload, Window,
)


# Fixed structural coordinates and answers from the design mapping table.
# The independently qualified ICache Get vectors are used separately below.
X = Offer("a-x", APayload(
    opcode=4, param=1, size=3, source=0xB1, address=0x800001001025,
    user_reqSource=0x12, user_alias=2, user_vaddr=0xBCD12345678,
    user_needHint=1, echo_isKeyword=1, corrupt=1,
))
Y = Offer("a-y", APayload(
    opcode=7, param=6, size=2, source=0x4D, address=0x12345678C012,
    user_reqSource=0x05, user_alias=1, user_vaddr=0x009874321AB,
    user_needHint=0, echo_isKeyword=0, corrupt=0,
))
P = Offer("prefetch-p", PrefetchPayload(
    tag=0x9831223B, set=0x29F, vaddr=0x123456789AB,
    needT=1, source=0x17, pfSource=9, cdpPfDepth=3,
))
X_TASK = TaskPayload(
    set=0x010, tag=0x20000040, off=0x25, alias=2, vaddr=0xBCD12345678,
    isKeyword=1, opcode=4, param=1, size=3, sourceId=0xB1, corrupt=1,
    fromL2pft=0, needHint=1, cdpPfDepth=0, reqSource=0x12,
)
Y_TASK = TaskPayload(
    set=0x0C0, tag=0x048D159E, off=0x12, alias=1, vaddr=0x009874321AB,
    isKeyword=0, opcode=7, param=6, size=2, sourceId=0x4D, corrupt=0,
    fromL2pft=0, needHint=0, cdpPfDepth=0, reqSource=0x05,
)
P_TASK = TaskPayload(
    set=0x3A7, tag=0x260C488E, off=0, alias=0, vaddr=0x123456789AB,
    isKeyword=0, opcode=5, param=1, size=6, sourceId=0x17, corrupt=0,
    fromL2pft=1, needHint=0, cdpPfDepth=3, reqSource=9,
)
X_CANDIDATE = ("a", X, X_TASK)
Y_CANDIDATE = ("a", Y, Y_TASK)
P_CANDIDATE = ("prefetch", P, P_TASK)
EMPTY = (Window(task_ready=True), Window())

# Verification contract eight-cell table. The indices are input pins
# A valid / prefetch valid / task ready. The answers are the remaining
# three control pins followed by A / prefetch / task handshakes.
LEAF_CELLS = {
    "000": ("000", "000"),
    "001": ("110", "000"),
    "010": ("001", "000"),
    "011": ("111", "011"),
    "100": ("001", "000"),
    "101": ("101", "101"),
    "110": ("001", "000"),
    "111": ("101", "101"),
}


def _bits(*values):
    return "".join(str(int(value)) for value in values)


async def _check_history(sink_a_env, history, cells, candidates, deliveries):
    """Compare stable pin samples and fixed answers using registered UIDs."""
    samples = await sink_a_env.run(history)
    accepted = []
    delivered = []
    for number, (plan, sample, cell, candidate) in enumerate(
        zip(history, samples, cells, candidates, strict=True), 1,
    ):
        assert sample.number == number
        label = f"stable window {number}, input cell {cell}"
        assert _bits(sample.a.valid, sample.prefetch.valid, sample.task.ready) == cell, label
        controls, fires = LEAF_CELLS[cell]
        assert _bits(sample.a.ready, sample.prefetch.ready, sample.task.valid) == controls, label
        assert _bits(*sample.handshakes) == fires, label

        for channel, offer, observed in (
            ("a", plan.a, sample.a), ("prefetch", plan.prefetch, sample.prefetch),
        ):
            if offer is not None:
                assert observed.payload == offer.payload, (label, offer.uid)
                if observed.fire:
                    accepted.append((number, channel, offer.uid))
        if plan.inactive_prefetch is not None:
            assert sample.prefetch.payload == plan.inactive_prefetch, label

        assert sample.task.valid == (candidate is not None), label
        if candidate is not None:
            channel, offer, expected = candidate
            assert sample.task.payload.signature == expected.signature, (label, offer.uid)
            assert sample.task.payload == expected, (label, offer.uid)
            if sample.task.fire:
                delivered.append((number, channel, offer.uid))

    assert tuple(accepted) == deliveries
    assert tuple(delivered) == deliveries
    assert len({uid for _, _, uid in accepted}) == len(accepted)
    assert samples[-1].handshakes == (False, False, False)
    print(f"Compared {len(samples)} stable windows, including {sum(c is not None for c in candidates)} "
          f"full task candidates. Matched input and task transfers (window, channel, UID): {delivered}")
    return samples

@pytest.mark.scenario("SC-A-ACCEPT-HISTORY", "SC-A-TASK-MAP")
async def test_a_valid_ready_four_cells(sink_a_env):
    """Exercise isolated A valid/ready 00, 01, 10 and 11 in the leaf domain."""
    history = (Window(), Window(task_ready=True), Window(a=X), Window(a=X, task_ready=True)) + EMPTY
    await _check_history(
        sink_a_env, history, ("000", "001", "100", "101", "001", "000"),
        (None, None, X_CANDIDATE, X_CANDIDATE, None, None), ((4, "a", X.uid),),
    )


@pytest.mark.scenario("SC-A-ACCEPT-HISTORY")
async def test_a_held_offer_delivers_once_on_resume(sink_a_env):
    """Hold the same structural X through two rejected windows."""
    history = (Window(a=X), Window(a=X), Window(a=X, task_ready=True)) + EMPTY
    await _check_history(
        sink_a_env, history, ("100", "100", "101", "001", "000"),
        (X_CANDIDATE, X_CANDIDATE, X_CANDIDATE, None, None), ((3, "a", X.uid),),
    )


@pytest.mark.scenario("SC-A-WITHDRAW-REPLACE")
async def test_a_withdrawal_leaves_no_transfer_when_ready_returns(sink_a_env):
    """Withdraw structural X after rejection, then return ready with no offer."""
    await _check_history(
        sink_a_env, (Window(a=X),) + EMPTY, ("100", "001", "000"),
        (X_CANDIDATE, None, None), (),
    )


@pytest.mark.scenario("SC-A-WITHDRAW-REPLACE")
async def test_a_replacement_delivers_y_and_retires_unaccepted_x(sink_a_env):
    """Replace rejected structural X with distinguishable Y before recovery."""
    history = (Window(a=X), Window(a=Y), Window(a=Y, task_ready=True)) + EMPTY
    await _check_history(
        sink_a_env, history, ("100", "100", "101", "001", "000"),
        (X_CANDIDATE, Y_CANDIDATE, Y_CANDIDATE, None, None), ((3, "a", Y.uid),),
    )


# Compare the witnessed Get inputs with fixed leaf task projections. The
# §4.1 answers are registered as the four window histories and release events.
GET_X = Offer("icache-get-x", ICACHE_GET_X)
GET_Y = Offer("icache-get-y", ICACHE_GET_Y)
GET_X_TASK = TaskPayload(
    set=0, tag=0x2000, off=0, alias=0, vaddr=0, isKeyword=0, opcode=4,
    param=0, size=6, sourceId=0x90, corrupt=0, fromL2pft=0, needHint=0,
    cdpPfDepth=0, reqSource=1,
)
GET_Y_TASK = replace(GET_X_TASK, set=1, sourceId=0x91)
GET_X_CANDIDATE = ("a", GET_X, GET_X_TASK)
GET_Y_CANDIDATE = ("a", GET_Y, GET_Y_TASK)


@pytest.mark.scenario("SC-A-ACCEPT-HISTORY", "SC-A-TASK-MAP")
async def test_icache_get_valid_ready_four_cells(sink_a_env):
    """Check isolated A 00, 01, 10 and 11 with the witnessed single beat."""
    await _check_history(
        sink_a_env, (Window(), Window(task_ready=True), Window(a=GET_X),
              Window(a=GET_X, task_ready=True)) + EMPTY,
        ("000", "001", "100", "101", "001", "000"),
        (None, None, GET_X_CANDIDATE, GET_X_CANDIDATE, None, None),
        ((4, "a", GET_X.uid),),
    )


@pytest.mark.scenario("SC-A-ACCEPT-HISTORY")
async def test_icache_get_hold_then_accept_once(sink_a_env):
    """Hold the full witnessed X through two rejected stable windows."""
    await _check_history(
        sink_a_env, (Window(a=GET_X), Window(a=GET_X), Window(a=GET_X, task_ready=True)) + EMPTY,
        ("100", "100", "101", "001", "000"),
        (GET_X_CANDIDATE, GET_X_CANDIDATE, GET_X_CANDIDATE, None, None),
        ((3, "a", GET_X.uid),),
    )


@pytest.mark.scenario("SC-A-WITHDRAW-REPLACE")
async def test_icache_get_withdrawal_has_no_acceptance_or_delivery(sink_a_env):
    """Withdraw the witnessed beat in a leaf history allowed by §4.1."""
    await _check_history(
        sink_a_env, (Window(a=GET_X),) + EMPTY, ("100", "001", "000"),
        (GET_X_CANDIDATE, None, None), (),
    )


@pytest.mark.scenario("SC-A-WITHDRAW-REPLACE")
async def test_icache_get_replacement_accepts_only_y(sink_a_env):
    """Replace rejected X with witnessed Y before independently raising ready."""
    await _check_history(
        sink_a_env, (Window(a=GET_X), Window(a=GET_Y), Window(a=GET_Y, task_ready=True)) + EMPTY,
        ("100", "100", "101", "001", "000"),
        (GET_X_CANDIDATE, GET_Y_CANDIDATE, GET_Y_CANDIDATE, None, None),
        ((3, "a", GET_Y.uid),),
    )


@pytest.mark.scenario("SC-ARB-CONTROL-8GRID")
async def test_arbitration_compares_every_two_state_control_cell(sink_a_env):
    """Visit each two-state cell before separately settling blocked prefetch."""
    p_after_preemption = replace(P, uid="prefetch-after-arbitration")
    p_recovery = ("prefetch", p_after_preemption, P_TASK)
    history = (
        Window(), Window(task_ready=True),
        Window(prefetch=P), Window(prefetch=P, task_ready=True),
        Window(a=X), Window(a=X, task_ready=True),
        Window(a=Y, prefetch=p_after_preemption),
        Window(a=Y, prefetch=p_after_preemption, task_ready=True),
        Window(prefetch=p_after_preemption, task_ready=True),
    ) + EMPTY
    await _check_history(
        sink_a_env, history, ("000", "001", "010", "011", "100", "101", "110", "111", "011", "001", "000"),
        (None, None, P_CANDIDATE, P_CANDIDATE, X_CANDIDATE, X_CANDIDATE,
         Y_CANDIDATE, Y_CANDIDATE, p_recovery, None, None),
        ((4, "prefetch", P.uid), (6, "a", X.uid), (8, "a", Y.uid),
         (9, "prefetch", p_after_preemption.uid)),
    )


@pytest.mark.scenario("SC-COMB-WAIT-HISTORY")
async def test_a_wait_candidate_is_independent_of_preceding_accepted_offer(sink_a_env):
    """Compare the first X candidate with identical pins immediately after Y."""
    later_x = replace(X, uid="a-x-after-y")
    later_candidate = ("a", later_x, X_TASK)
    history = (
        Window(a=X), Window(a=X, task_ready=True), Window(),
        Window(a=Y, task_ready=True), Window(a=later_x), Window(a=later_x, task_ready=True),
    ) + EMPTY
    samples = await _check_history(
        sink_a_env, history, ("100", "101", "000", "101", "100", "101", "001", "000"),
        (X_CANDIDATE, X_CANDIDATE, None, Y_CANDIDATE, later_candidate, later_candidate, None, None),
        ((2, "a", X.uid), (4, "a", Y.uid), (6, "a", later_x.uid)),
    )

    fresh, after_y = samples[0], samples[4]
    assert (fresh.a, fresh.prefetch, fresh.task) == (after_y.a, after_y.prefetch, after_y.task)



@pytest.mark.scenario("SC-PF-PREEMPT-RESUME")
@pytest.mark.parametrize("with_a", [True, False], ids=["with-a", "without-a"])
async def test_prefetch_holds_all_102_bits_through_a_preemption(sink_a_env, with_a):
    """Keep the same structural P on every window through actual acceptance."""
    if with_a:
        history = (
            Window(prefetch=P), Window(a=X, prefetch=P),
            Window(a=X, prefetch=P, task_ready=True), Window(prefetch=P, task_ready=True),
            Window(task_ready=True), Window(),
        )
        cells = ("010", "110", "111", "011", "001", "000")
        candidates = (P_CANDIDATE, X_CANDIDATE, X_CANDIDATE, P_CANDIDATE, None, None)
        deliveries = ((3, "a", X.uid), (4, "prefetch", P.uid))
        p_acceptance = 4
    else:
        history = (
            Window(prefetch=P), Window(prefetch=P),
            Window(prefetch=P, task_ready=True), Window(task_ready=True),
            Window(task_ready=True), Window(),
        )
        cells = ("010", "010", "011", "001", "001", "000")
        candidates = (P_CANDIDATE, P_CANDIDATE, P_CANDIDATE, None, None, None)
        deliveries = ((3, "prefetch", P.uid),)
        p_acceptance = 3

    samples = await _check_history(sink_a_env, history, cells, candidates, deliveries)
    assert tuple(sample.prefetch.payload for sample in samples[:p_acceptance]) == (
        P.payload,
    ) * p_acceptance


# Zero, low and high edge bits, all ones and alternating patterns for each
# fragment. Distinct direct-field extremes and mixed values are separate vectors.
_A_ZERO = APayload(
    opcode=0, param=0, size=0, source=0, address=0, user_reqSource=0,
    user_alias=0, user_vaddr=0, user_needHint=0, echo_isKeyword=0, corrupt=0,
)
A_VECTORS = (
    (0, 0, 0, _A_ZERO),
    (1, 0, 0, _A_ZERO), (0x20000000, 0, 0, _A_ZERO),
    (0x3FFFFFFF, 0, 0, _A_ZERO), (0x2AAAAAAA, 0, 0, _A_ZERO),
    (0, 1, 0, _A_ZERO), (0, 0x200, 0, _A_ZERO),
    (0, 0x3FF, 0, _A_ZERO), (0, 0x155, 0, _A_ZERO),
    (0, 0, 1, _A_ZERO), (0, 0, 0x20, _A_ZERO),
    (0, 0, 0x3F, _A_ZERO), (0, 0, 0x2A, _A_ZERO),
    (0x3FFFFFFF, 0x3FF, 0x3F, APayload(
        opcode=15, param=7, size=7, source=0xFF, address=0,
        user_reqSource=31, user_alias=3, user_vaddr=0xFFFFFFFFFFF,
        user_needHint=1, echo_isKeyword=1, corrupt=1,
    )),
    (0x15555555, 0x2AA, 0x15, X.payload),
    (0x2AAAAAAA, 0x155, 0x2A, Y.payload),
)


@pytest.mark.scenario("SC-A-TASK-MAP")
async def test_a_mapping_boundaries_and_inactive_prefetch_isolation(sink_a_env):
    """Exercise fixed address fragments and vary the inactive P pins under A."""
    windows = []
    cells = []
    candidates = []
    deliveries = []
    inactive_zero = PrefetchPayload(0, 0, 0, 0, 0, 0, 0)
    inactive_mixed = PrefetchPayload(0xFFFFFFFF, 0x3FF, 0xFFFFFFFFFFF, 1, 0xFF, 8, 3)
    for index, (tag, set_index, offset, fields) in enumerate(A_VECTORS):
        offer = Offer(f"a-map-{index}", replace(
            fields, address=(tag << 18) | (set_index << 8) | offset,
        ))
        expected = TaskPayload(
            set=set_index, tag=tag, off=offset, alias=fields.user_alias,
            vaddr=fields.user_vaddr, isKeyword=fields.echo_isKeyword,
            opcode=fields.opcode, param=fields.param, size=fields.size,
            sourceId=fields.source, corrupt=fields.corrupt, fromL2pft=0,
            needHint=fields.user_needHint, cdpPfDepth=0,
            reqSource=fields.user_reqSource,
        )
        windows.extend((
            Window(a=offer, inactive_prefetch=inactive_zero),
            Window(a=offer, inactive_prefetch=inactive_mixed),
            Window(a=offer, task_ready=True, inactive_prefetch=inactive_mixed),
        ))
        cells.extend(("100", "100", "101"))
        candidates.extend((("a", offer, expected),) * 3)
        deliveries.append((len(windows), "a", offer.uid))

    # Exercise both directions of the unprojected address bits [7:6].  These
    # are structural pin patterns only; they do not establish the legal domain
    # or close OPEN-A-ADDR-01.
    for index, gap_bits in enumerate((1 << 6, 1 << 7, 0), start=len(A_VECTORS)):
        offer = Offer(f"a-map-gap-{index}", replace(_A_ZERO, address=gap_bits))
        expected = TaskPayload(
            set=0, tag=0, off=0, alias=0, vaddr=0, isKeyword=0, opcode=0,
            param=0, size=0, sourceId=0, corrupt=0, fromL2pft=0,
            needHint=0, cdpPfDepth=0, reqSource=0,
        )
        windows.extend((
            Window(a=offer, inactive_prefetch=inactive_zero),
            Window(a=offer, inactive_prefetch=inactive_mixed),
            Window(a=offer, task_ready=True, inactive_prefetch=inactive_mixed),
        ))
        cells.extend(("100", "100", "101"))
        candidates.extend((("a", offer, expected),) * 3)
        deliveries.append((len(windows), "a", offer.uid))

    samples = await _check_history(
        sink_a_env, tuple(windows) + EMPTY, (*cells, "001", "000"),
        (*candidates, None, None), tuple(deliveries),
    )
    for first, second in zip(samples[:len(windows):3], samples[1:len(windows):3], strict=True):
        assert first.prefetch.payload != second.prefetch.payload
        assert first.a.payload == second.a.payload
        assert first.task == second.task


# Each tuple names the 30-bit tag, two-bit bank and eight-bit index
# directly. Form physical inputs by packing those fixed pieces, then compare
# the projected pieces rather than extracting them back from the DUT input.
PREFETCH_FRAGMENTS = (
    (0, 0, 0),
    (1, 0, 0), (0x20000000, 0, 0), (0x3FFFFFFF, 0, 0), (0x2AAAAAAA, 0, 0),
    (0, 1, 0), (0, 2, 0), (0, 3, 0),
    (0, 0, 1), (0, 0, 0x80), (0, 0, 0xFF), (0, 0, 0x55),
    (0x15555555, 2, 0xAA),
)

# Fixed classification answers from the locked map, including both neighbors.
PREFETCH_CLASSIFICATIONS = ((0, 0), (7, 0), (8, 1), (9, 1), (10, 0), (31, 0))


@pytest.mark.scenario("SC-PF-TASK-MAP")
async def test_prefetch_mapping_split_boundaries_and_classification_neighbors(sink_a_env):
    """Check all task fields at candidate and transfer for each structural P."""
    windows = []
    cells = []
    candidates = []
    deliveries = []
    fragments = (
        (tag, bank, index, 0, 0, 0, 0, 0, 0, 0) for tag, bank, index in PREFETCH_FRAGMENTS
    )
    classifications = (
        (0x15555555, 2, 0xAA, 3, 0xFFFFFFFFFFF, 1, 0xFF, source, 3, expected_class)
        for source, expected_class in PREFETCH_CLASSIFICATIONS
    )
    mixed = (0x2AAAAAAA, 1, 0x55, 1, 0xABC12345678, 0, 0x45, 0x12, 2, 0)
    for index, vector in enumerate((*fragments, *classifications, mixed)):
        tag, bank, set_index, low_set, vaddr, need_t, source, pf_source, depth, l2pft = vector
        offer = Offer(f"prefetch-map-{index}", PrefetchPayload(
            tag=(tag << 2) | bank, set=(set_index << 2) | low_set, vaddr=vaddr,
            needT=need_t, source=source, pfSource=pf_source, cdpPfDepth=depth,
        ))
        expected = TaskPayload(
            set=(bank << 8) | set_index, tag=tag, off=0, alias=0, vaddr=vaddr,
            isKeyword=0, opcode=5, param=need_t, size=6, sourceId=source,
            corrupt=0, fromL2pft=l2pft, needHint=0, cdpPfDepth=depth,
            reqSource=pf_source,
        )
        windows.extend((Window(prefetch=offer), Window(prefetch=offer, task_ready=True)))
        cells.extend(("010", "011"))
        candidates.extend((("prefetch", offer, expected),) * 2)
        deliveries.append((len(windows), "prefetch", offer.uid))

    await _check_history(
        sink_a_env, tuple(windows) + EMPTY, (*cells, "001", "000"),
        (*candidates, None, None), tuple(deliveries),
    )
