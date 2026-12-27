"""Real native RXSNP scenarios across queue, mapping, blockers and releases.

Every test builds a legal transaction history through the public API, relies on
the checker's independent source/bitfield/gate/release model, and closes its UID
ledger only after real target handshakes plus a trailing quiet window.
"""

import random
from dataclasses import replace
from itertools import product

import pytest

from suites.cache.l2.testbenches.rxsnp.model import canonical_source_from_snoop, expected_task_from_source
from suites.cache.l2.testbenches.rxsnp.transactions import DriveFrame, IDLE_SLOTS, SLOT_WIDTHS, Snoop


BASE_TASK_FIELDS = (
    "src_id",
    "txn_id",
    "fwd_nid",
    "fwd_txn_id",
    "chi_opcode",
    "tag",
    "set",
    "off",
    "ret_to_src",
    "trace_tag",
)
METADATA_FIELDS = (
    "dirty",
    "state",
    "clients",
    "alias",
    "prefetch",
    "prefetch_src",
    "accessed",
    "tag_err",
    "data_err",
    "cdp_pf_depth",
)
OMITTED_ATTRIBUTES = (
    "qos",
    "ns",
    "do_not_go_to_sd",
    "mpam_perf_mon_group",
    "mpam_part_id",
    "mpam_mpam_ns",
)


def packet(uid, **fields):
    """Build a complete width-checked source transaction with explicit values."""
    base = Snoop(
        uid,
        0x123400,
        0x07,
        0x075,
        0x3EA,
        qos=0,
        fwd_nid=0,
        fwd_txn_id=0,
        ns=0,
        do_not_go_to_sd=1,
        ret_to_src=0,
        trace_tag=0,
        mpam_perf_mon_group=0,
        mpam_part_id=0,
        mpam_mpam_ns=0,
    )
    return replace(base, **fields)


def task_of(snoop):
    return expected_task_from_source(canonical_source_from_snoop(snoop))


def slot_image(*entries):
    slots = list(IDLE_SLOTS)
    for index, state in entries:
        slots[index] = state
    return tuple(slots)


def matching_slot(snoop, **fields):
    task = task_of(snoop)
    base = replace(
        IDLE_SLOTS[0],
        valid=True,
        set=task["set"],
        req_tag=task["tag"],
        meta_tag=task["tag"],
    )
    return replace(base, **fields)


def request_slot(snoop, **fields):
    base = replace(
        matching_slot(snoop),
        w_grantfirst=1,
        block_refill=1,
        w_rprobeacklast=0,
        w_releaseack=0,
        alias_task=0,
        will_free=0,
    )
    return replace(base, **fields)


def replacement_slot(snoop, **fields):
    base = replace(
        matching_slot(snoop),
        dir_hit=0,
        meta_state=1,
        s_cmoresp=1,
        w_repl_resp=0,
        w_rprobeacklast=1,
        w_releaseack=0,
        w_grantfirst=0,
        alias_task=0,
        block_refill=0,
        will_free=0,
    )
    return replace(base, **fields)


def release_slot(snoop, **fields):
    base = replace(
        matching_slot(snoop),
        dir_hit=0,
        meta_state=1,
        s_cmoresp=0,
        w_rprobeacklast=1,
        w_releaseack=0,
        will_free=0,
        w_grantfirst=0,
        alias_task=0,
        block_refill=0,
    )
    return replace(base, **fields)


def cmo_slot(snoop, **fields):
    task = task_of(snoop)
    base = replace(
        matching_slot(snoop),
        set=task["set"] ^ 1,
        meta_tag=task["tag"] ^ 1,
        dir_hit=1,
        meta_state=1,
        s_cmoresp=0,
        s_release=0,
        w_rprobeacklast=0,
        s_cmometaw=0,
        w_grantfirst=0,
        alias_task=0,
        block_refill=0,
        w_releaseack=0,
        will_free=0,
    )
    return replace(base, **fields)


def assert_base_task(edge, snoop):
    assert edge.task is not None
    expected = task_of(snoop)
    assert tuple(edge.task[name] for name in BASE_TASK_FIELDS) == tuple(
        expected[name] for name in BASE_TASK_FIELDS
    )


async def enqueue(rxsnp_env, snoop, *, slots=None):
    rxsnp_env.offer(snoop)
    edge = await rxsnp_env.step(ready=False, slots=slots)
    assert edge.accepted == snoop.uid
    assert edge.delivered is None
    return edge


async def take(rxsnp_env, snoop, *, slots=None):
    edge = await rxsnp_env.step(ready=True, slots=slots)
    assert edge.delivered == snoop.uid
    assert_base_task(edge, snoop)
    return edge


async def finish(rxsnp_env, accepted, *, cancelled=()):
    accepted = tuple(accepted)
    cancelled = tuple(cancelled)
    terminal = await rxsnp_env.finish(
        timeout_cycles=0,
        observe_cycles=2,
        minimum_accepted=len(accepted),
    )
    assert terminal.accepted == accepted
    assert terminal.cancelled == cancelled
    assert terminal.delivered == tuple(uid for uid in accepted if uid not in cancelled)
    assert terminal.quiet_cycles == 2
    return terminal


@pytest.mark.scenario("S-HANDOFF-WAIT")
async def test_handoff_wait_separates_empty_blocked_and_target_backpressure(rxsnp_env):
    async with rxsnp_env:
        empty = await rxsnp_env.step(ready=True)
        assert empty.accepted is None and empty.delivered is None
        assert not empty.target_valid

        first = packet("wait-A")
        await enqueue(rxsnp_env, first)

        target_wait = await rxsnp_env.step(ready=False)
        assert target_wait.pending == (first.uid,)
        assert target_wait.target_valid and not target_wait.target_ready
        assert target_wait.delivered is None

        blocked_slots = slot_image((0, request_slot(first)))
        blocked = await rxsnp_env.step(ready=True, slots=blocked_slots)
        assert blocked.block_mask == 1
        assert not blocked.target_valid and blocked.delivered is None

        blocked_backpressure = await rxsnp_env.step(ready=False, slots=blocked_slots)
        assert blocked_backpressure.block_mask == 1
        assert blocked_backpressure.pending == (first.uid,)
        assert blocked_backpressure.delivered is None

        released_head = await rxsnp_env.step(ready=False, slots=IDLE_SLOTS)
        assert released_head.block_mask == 0
        assert released_head.target_valid and not released_head.target_ready
        assert released_head.delivered is None

        delivered = await take(rxsnp_env, first, slots=IDLE_SLOTS)
        assert delivered.pending == (first.uid,)
        await finish(rxsnp_env, (first.uid,))


@pytest.mark.parametrize("occupancy", (0, 1, 2))
@pytest.mark.parametrize("source_valid", (False, True))
@pytest.mark.parametrize("target_ready", (False, True))
@pytest.mark.scenario("S-QUEUE-EDGE")
async def test_queue_edge_matrix_covers_occupancy_and_both_handshakes(
    rxsnp_env, occupancy, source_valid, target_ready
):
    async with rxsnp_env:
        before = tuple(packet(f"edge-before-{index}", txn_id=index) for index in range(occupancy))
        for snoop in before:
            await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)

        incoming = packet("edge-incoming", txn_id=0x123)
        if source_valid:
            rxsnp_env.offer(incoming)

        edge = await rxsnp_env.step(ready=target_ready, slots=IDLE_SLOTS)
        should_accept = source_valid and occupancy < 2
        should_deliver = target_ready and occupancy > 0
        assert edge.pending == tuple(snoop.uid for snoop in before)
        assert edge.source_ready == (occupancy < 2)
        assert edge.accepted == (incoming.uid if should_accept else None)
        assert edge.delivered == (before[0].uid if should_deliver else None)
        assert edge.target_valid == (occupancy > 0)

        accepted = [snoop.uid for snoop in before]
        if source_valid:
            # A full queue rejects this edge, but the source role holds the
            # offer until a later non-full edge accepts it.
            accepted.append(incoming.uid)
        await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
        terminal = await rxsnp_env.finish(
            timeout_cycles=8,
            observe_cycles=2,
            minimum_accepted=len(accepted),
        )
        assert terminal.accepted == tuple(accepted)
        assert terminal.delivered == tuple(accepted)
        assert terminal.cancelled == ()


@pytest.mark.scenario("S-QUEUE-WRAP")
async def test_queue_wrap_preserves_old_identity_and_saved_fields(rxsnp_env):
    async with rxsnp_env:
        first = packet("wrap-A")
        second = packet("wrap-B", address=0x123500, txn_id=0x3EB, fwd_nid=0x10)
        third = packet(
            "wrap-C",
            address=0x128400,
            opcode=8,
            txn_id=0x111,
            fwd_nid=0x101,
            fwd_txn_id=0x202,
        )
        fourth = packet(
            "wrap-D",
            address=0x12A000,
            opcode=9,
            src_id=0x076,
            txn_id=0x3EC,
            fwd_nid=0x20,
            fwd_txn_id=0x30,
        )

        await enqueue(rxsnp_env, first, slots=IDLE_SLOTS)
        await enqueue(rxsnp_env, second, slots=IDLE_SLOTS)

        idle_one = await rxsnp_env.step(
            ready=False,
            slots=IDLE_SLOTS,
            inactive_payload=third,
        )
        idle_two = await rxsnp_env.step(
            ready=False,
            slots=IDLE_SLOTS,
            inactive_payload=fourth,
        )
        assert idle_one.raw_source != idle_two.raw_source
        assert idle_one.pending == idle_two.pending == (first.uid, second.uid)
        assert idle_one.target_valid and idle_two.target_valid

        rxsnp_env.offer(third)
        full_wait = await rxsnp_env.step(ready=False, slots=IDLE_SLOTS)
        assert full_wait.pending == (first.uid, second.uid)
        assert not full_wait.source_ready and full_wait.accepted is None
        assert full_wait.delivered is None

        first_out = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
        assert first_out.delivered == first.uid and first_out.accepted is None
        assert_base_task(first_out, first)

        exchange = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
        assert (exchange.accepted, exchange.delivered) == (third.uid, second.uid)
        assert_base_task(exchange, second)

        third_out = await take(rxsnp_env, third, slots=IDLE_SLOTS)
        rxsnp_env.compare_pair(first_out, third_out)

        await enqueue(rxsnp_env, fourth, slots=IDLE_SLOTS)
        await take(rxsnp_env, fourth, slots=IDLE_SLOTS)
        await finish(
            rxsnp_env,
            (first.uid, second.uid, third.uid, fourth.uid),
        )


@pytest.mark.scenario("S-FIELDS-OMIT")
async def test_omitted_source_attributes_do_not_change_saved_task_fields(rxsnp_env):
    changes = (
        ("qos", 0, 0xF),
        ("ns", 0, 1),
        ("do_not_go_to_sd", 1, 0),
        ("mpam_perf_mon_group", 0, 1),
        ("mpam_part_id", 0, 0x1FF),
        ("mpam_mpam_ns", 0, 1),
    )
    accepted = []
    async with rxsnp_env:
        for attribute, low, high in changes:
            first = packet(f"omit-{attribute}-low", **{attribute: low})
            second = replace(first, uid=f"omit-{attribute}-high", **{attribute: high})
            await enqueue(rxsnp_env, first, slots=IDLE_SLOTS)

            wait = await rxsnp_env.step(ready=False, slots=IDLE_SLOTS)
            assert wait.pending == (first.uid,)
            assert wait.target_valid and not wait.target_ready

            await enqueue(rxsnp_env, second, slots=IDLE_SLOTS)
            first_out = await take(rxsnp_env, first, slots=IDLE_SLOTS)
            second_out = await take(rxsnp_env, second, slots=IDLE_SLOTS)

            for edge in (first_out, second_out):
                assert not (set(OMITTED_ATTRIBUTES) & set(edge.task))
            assert tuple(first_out.task[name] for name in BASE_TASK_FIELDS) == tuple(
                second_out.task[name] for name in BASE_TASK_FIELDS
            )
            rxsnp_env.compare_pair(first_out, second_out)
            accepted.extend((first.uid, second.uid))

        await finish(rxsnp_env, accepted)


@pytest.mark.scenario("S-ADDRESS-MAP")
async def test_address_map_uses_independent_bitfield_expectations(rxsnp_env):
    probes = [
        packet(
            "addr-zero",
            address=0,
            opcode=0,
            ret_to_src=0,
            trace_tag=0,
            src_id=0x001,
            txn_id=0x001,
        ),
        packet(
            "addr-all-ones",
            address=(1 << 48) - 8,
            opcode=31,
            ret_to_src=1,
            trace_tag=1,
            src_id=0x7FF,
            txn_id=0xFFF,
            fwd_nid=0x7FE,
            fwd_txn_id=0xFFE,
        ),
        packet(
            "addr-tag",
            address=1 << 18,
            opcode=7,
            ret_to_src=0,
            trace_tag=1,
            src_id=0x011,
            txn_id=0x012,
        ),
        packet(
            "addr-set",
            address=1 << 8,
            opcode=8,
            ret_to_src=1,
            trace_tag=0,
            src_id=0x021,
            txn_id=0x022,
        ),
        packet(
            "addr-off",
            address=1 << 5,
            opcode=9,
            ret_to_src=0,
            trace_tag=0,
            src_id=0x031,
            txn_id=0x032,
        ),
    ]
    for low_bits in range(8):
        probes.append(
            packet(
                f"addr-low3-{low_bits}",
                address=0x200000 + (low_bits << 3),
                opcode=(0, 7, 8, 9, 31, 8, 0, 9)[low_bits],
                ret_to_src=low_bits & 1,
                trace_tag=(low_bits >> 1) & 1,
                src_id=0x040 + low_bits,
                txn_id=0x050 + low_bits,
                fwd_nid=0x060 + low_bits,
                fwd_txn_id=0x070 + low_bits,
            )
        )

    address_43_low = packet(
        "addr-43-low",
        address=0x123400,
        opcode=9,
        ret_to_src=1,
        trace_tag=1,
        src_id=0x0A1,
        txn_id=0x0A2,
    )
    address_43_high = replace(
        address_43_low,
        uid="addr-43-high",
        address=0x123440,
    )
    probes.extend((address_43_low, address_43_high))

    delivered = {}
    async with rxsnp_env:
        for snoop in probes:
            await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)
            edge = await take(rxsnp_env, snoop, slots=IDLE_SLOTS)
            expected = task_of(snoop)
            assert edge.task["tag"] == expected["tag"]
            assert edge.task["set"] == expected["set"]
            assert edge.task["off"] == expected["off"]
            assert edge.task["chi_opcode"] == snoop.opcode
            delivered[snoop.uid] = edge

        low_out = delivered[address_43_low.uid]
        high_out = delivered[address_43_high.uid]
        assert tuple(low_out.task[name] for name in BASE_TASK_FIELDS) == tuple(
            high_out.task[name] for name in BASE_TASK_FIELDS
        )
        rxsnp_env.compare_pair(low_out, high_out)
        await finish(rxsnp_env, (snoop.uid for snoop in probes))


@pytest.mark.scenario("S-BLOCK-REQ")
async def test_request_block_gate_matches_independent_formula(rxsnp_env):
    cases = []
    template = packet("request-template")
    base = request_slot(template)
    cases.extend(
        (
            ("grant-refill", base, 1),
            (
                "alias-no-probe",
                replace(
                    base,
                    w_grantfirst=0,
                    alias_task=1,
                    w_rprobeacklast=0,
                ),
                1,
            ),
            ("release-ack", replace(base, w_releaseack=1), 1),
            ("will-free", replace(base, will_free=1), 0),
            ("no-grant", replace(base, w_grantfirst=0), 0),
            (
                "probe-complete",
                replace(
                    base,
                    w_grantfirst=0,
                    alias_task=1,
                    w_rprobeacklast=1,
                ),
                0,
            ),
            (
                "no-refill-or-ack",
                replace(base, block_refill=0, w_releaseack=0),
                0,
            ),
            ("request-set-miss", replace(base, set=base.set ^ 1), 0),
            ("request-tag-miss", replace(base, req_tag=base.req_tag ^ 1), 0),
            ("invalid-slot", replace(base, valid=False), 0),
        )
    )

    accepted = []
    async with rxsnp_env:
        for slot_index in (0, 7, 15):
            for name, state, blocked in cases:
                snoop = packet(f"request-{slot_index}-{name}")
                await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)
                states = slot_image((slot_index, state))
                edge = await rxsnp_env.step(ready=True, slots=states)
                if blocked:
                    assert edge.block_mask == 1
                    assert edge.pending == (snoop.uid,)
                    assert not edge.target_valid and edge.delivered is None
                    delivered = await take(rxsnp_env, snoop, slots=IDLE_SLOTS)
                    assert delivered.pending == (snoop.uid,)
                else:
                    assert edge.block_mask == 0
                    assert edge.delivered == snoop.uid
                    assert_base_task(edge, snoop)
                accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.scenario("S-BLOCK-REPL")
async def test_replacement_block_gate_uses_current_and_previous_edge_inputs(rxsnp_env):
    history_cases = []
    template = packet("replacement-template")
    for previous, current in product((0, 1), repeat=2):
        history_cases.append(
            (
                f"history-{previous}-{current}",
                previous,
                replacement_slot(template, w_repl_resp=current),
                int(previous == 0 and current == 1),
            )
        )
    history_cases.extend(
        (
            (
                "probe-due",
                0,
                replacement_slot(
                    template,
                    w_repl_resp=1,
                    w_rprobeacklast=0,
                ),
                1,
            ),
            (
                "release-acked",
                1,
                replacement_slot(
                    template,
                    w_repl_resp=1,
                    w_releaseack=1,
                ),
                1,
            ),
            (
                "will-free",
                0,
                replacement_slot(
                    template,
                    w_repl_resp=1,
                    will_free=1,
                ),
                0,
            ),
            (
                "metadata-mismatch",
                0,
                replace(
                    replacement_slot(template, w_repl_resp=1),
                    meta_tag=task_of(template)["tag"] ^ 1,
                ),
                0,
            ),
        )
    )

    accepted = []
    async with rxsnp_env:
        for name, previous, state, blocked in history_cases:
            snoop = packet(f"replacement-{name}")
            history_slots = slot_image(
                (7, replace(IDLE_SLOTS[7], w_repl_resp=previous))
            )
            await enqueue(rxsnp_env, snoop, slots=history_slots)
            states = slot_image((7, state))
            edge = await rxsnp_env.step(ready=True, slots=states)
            assert edge.previous_repl == previous
            assert edge.current_repl == state.w_repl_resp
            if blocked:
                assert edge.block_mask & 2
                assert not edge.target_valid and edge.delivered is None
                await take(rxsnp_env, snoop, slots=IDLE_SLOTS)
            else:
                assert edge.delivered == snoop.uid
                assert_base_task(edge, snoop)
            accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.scenario("S-BLOCK-CMO")
async def test_cmo_block_gate_ignores_set_and_metatag_but_checks_completion(rxsnp_env):
    template = packet("cmo-template")
    complete = cmo_slot(
        template,
        dir_hit=1,
        meta_state=1,
        s_cmoresp=0,
        s_release=1,
        w_rprobeacklast=1,
        s_cmometaw=1,
    )
    cases = [
        ("complete", complete, 0),
        ("release-zero", replace(complete, s_release=0), 1),
        ("probe-zero", replace(complete, w_rprobeacklast=0), 1),
        ("cmo-meta-w-zero", replace(complete, s_cmometaw=0), 1),
        ("will-free", replace(complete, will_free=1), 0),
        ("directory-miss", replace(complete, dir_hit=0), 0),
        ("zero-state", replace(complete, meta_state=0), 0),
        ("cmo-response", replace(complete, s_cmoresp=1), 0),
        ("invalid", replace(complete, valid=False), 0),
    ]

    accepted = []
    async with rxsnp_env:
        for name, state, blocked in cases:
            snoop = packet(f"cmo-{name}")
            await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)
            states = slot_image((15, state))
            edge = await rxsnp_env.step(ready=True, slots=states)
            if blocked:
                assert edge.block_mask == 4
                assert not edge.target_valid and edge.delivered is None
                await take(rxsnp_env, snoop, slots=IDLE_SLOTS)
            else:
                assert edge.block_mask == 0
                assert edge.delivered == snoop.uid
                assert_base_task(edge, snoop)
            accepted.append(snoop.uid)

        # A non-blocking candidate at slot 0 is the selected observation while
        # slot 15 supplies the actual CMO blocker; this exercises willFree on
        # the selected slot without pretending it contributed the block.
        snoop = packet("cmo-selected-will-free")
        await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)
        selected = replace(
            complete,
            set=task_of(snoop)["set"] ^ 2,
            meta_tag=task_of(snoop)["tag"] ^ 2,
            will_free=1,
        )
        blocker = replace(complete, s_release=0, will_free=0)
        blocked = await rxsnp_env.step(
            ready=True,
            slots=slot_image((0, selected), (15, blocker)),
        )
        assert blocked.block_mask == 4
        assert blocked.slot is not None and blocked.slot.index == 0
        assert not blocked.target_valid and blocked.delivered is None
        await take(rxsnp_env, snoop, slots=IDLE_SLOTS)
        accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.parametrize("mask", range(1, 8))
@pytest.mark.parametrize("target_ready", (False, True))
@pytest.mark.scenario("S-BLOCK-OVERLAP")
async def test_overlapping_gates_release_only_after_last_blocker_clears(
    rxsnp_env, mask, target_ready
):
    async with rxsnp_env:
        first = packet(f"overlap-{mask}-{int(target_ready)}-A")
        second = packet(
            f"overlap-{mask}-{int(target_ready)}-B",
            address=0x123500,
            txn_id=0x3EB,
            opcode=8,
        )
        request = request_slot(first)
        replacement = replacement_slot(first, w_repl_resp=1)
        cmo = cmo_slot(first)

        def active_slots(active_mask):
            return slot_image(
                *(
                    (index, state)
                    for bit, index, state in (
                        (1, 0, request),
                        (2, 7, replacement),
                        (4, 15, cmo),
                    )
                    if active_mask & bit
                )
            )

        await enqueue(rxsnp_env, first, slots=IDLE_SLOTS)
        rxsnp_env.offer(second)
        blocked = await rxsnp_env.step(
            ready=target_ready,
            slots=active_slots(mask),
        )
        assert blocked.block_mask == mask
        assert blocked.pending == (first.uid,)
        assert blocked.accepted == second.uid
        assert not blocked.target_valid and blocked.delivered is None

        remaining = mask
        if remaining & 2:
            # A replacement blocker is qualified by the previous-edge H_block.
            # The first checked acceptance commits w_replResp=1, so the next
            # edge must record that qualified blocker as released.
            remaining &= ~2
            partial = await rxsnp_env.step(
                ready=True,
                slots=active_slots(remaining),
            )
            assert partial.block_mask == remaining
            assert partial.pending == (first.uid, second.uid)
            if remaining:
                assert not partial.target_valid and partial.delivered is None
            else:
                assert partial.delivered == first.uid
                assert_base_task(partial, first)

        active_bits = [bit for bit in (1, 4) if remaining & bit]
        for bit in active_bits[:-1]:
            remaining &= ~bit
            partial = await rxsnp_env.step(
                ready=True,
                slots=active_slots(remaining),
            )
            assert partial.block_mask == remaining
            assert partial.pending == (first.uid, second.uid)
            assert not partial.target_valid and partial.delivered is None

        if remaining:
            released = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
            assert released.block_mask == 0
            assert released.delivered == first.uid
            assert_base_task(released, first)
        elif not (mask & 2):
            released = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
            assert released.delivered == first.uid
            assert_base_task(released, first)

        await take(rxsnp_env, second, slots=IDLE_SLOTS)
        await finish(rxsnp_env, (first.uid, second.uid))


@pytest.mark.scenario("S-RELEASE-NOHIT")
async def test_no_hit_release_distinguishes_index_15_and_history_controls(rxsnp_env):
    async with rxsnp_env:
        clean = packet("release-no-hit-clean")
        await enqueue(rxsnp_env, clean, slots=IDLE_SLOTS)
        clean_out = await take(rxsnp_env, clean, slots=IDLE_SLOTS)
        assert (clean_out.task["hit"], clean_out.task["slot"]) == (0, 15)
        assert clean_out.task["to_clean"] == 0
        assert clean_out.task["to_inval"] == 0
        assert clean_out.task["with_data"] == 0

        current_only = packet("release-current-only")
        zero_history = slot_image(
            (15, replace(IDLE_SLOTS[15], w_repl_resp=0))
        )
        await enqueue(rxsnp_env, current_only, slots=zero_history)
        current_out = await take(
            rxsnp_env,
            current_only,
            slots=slot_image((15, release_slot(current_only, w_repl_resp=1))),
        )
        assert (current_out.previous_repl, current_out.current_repl) == (0, 1)
        assert current_out.task["hit"] == 0
        assert current_out.task["slot"] == 15

        acknowledged = packet("release-acknowledged")
        one_history = slot_image(
            (15, replace(IDLE_SLOTS[15], w_repl_resp=1))
        )
        await enqueue(rxsnp_env, acknowledged, slots=one_history)
        ack_out = await take(
            rxsnp_env,
            acknowledged,
            slots=slot_image((15, release_slot(acknowledged, w_releaseack=1))),
        )
        assert ack_out.task["hit"] == 0
        assert ack_out.task["slot"] == 15

        probe_incomplete = packet("release-probe-incomplete")
        await enqueue(rxsnp_env, probe_incomplete, slots=one_history)
        probe_out = await take(
            rxsnp_env,
            probe_incomplete,
            slots=slot_image(
                (15, release_slot(probe_incomplete, w_rprobeacklast=0))
            ),
        )
        assert probe_out.task["hit"] == 0
        assert probe_out.task["slot"] == 15

        slot_15 = packet("release-slot-15-hit")
        await enqueue(rxsnp_env, slot_15, slots=one_history)
        hit_out = await take(
            rxsnp_env,
            slot_15,
            slots=slot_image(
                (15, release_slot(slot_15, w_repl_resp=1))
            ),
        )
        assert (hit_out.task["hit"], hit_out.task["slot"]) == (1, 15)

        await finish(
            rxsnp_env,
            (
                clean.uid,
                current_only.uid,
                acknowledged.uid,
                probe_incomplete.uid,
                slot_15.uid,
            ),
        )


@pytest.mark.scenario("S-RELEASE-SINGLE")
async def test_single_hit_release_sweeps_slots_directions_and_metadata(rxsnp_env):
    hit_metadata = [
        (
            "all_ones",
            {
                "meta_dirty": 1,
                "meta_state": 3,
                "meta_clients": 1,
                "meta_alias": 3,
                "meta_prefetch": 1,
                "meta_prefetch_src": 15,
                "meta_accessed": 1,
                "meta_tag_err": 1,
                "meta_data_err": 1,
                "meta_cdp_pf_depth": 3,
            },
        ),
        ("dirty", {"meta_state": 1, "meta_dirty": 1}),
        ("state_low", {"meta_state": 1}),
        ("state_high", {"meta_state": 3}),
        ("clients", {"meta_state": 1, "meta_clients": 1}),
        ("alias_low", {"meta_state": 1, "meta_alias": 1}),
        ("alias_high", {"meta_state": 1, "meta_alias": 3}),
        ("prefetch", {"meta_state": 1, "meta_prefetch": 1}),
        ("prefetch_src_low", {"meta_state": 1, "meta_prefetch_src": 3}),
        ("prefetch_src_high", {"meta_state": 1, "meta_prefetch_src": 8}),
        ("accessed", {"meta_state": 1, "meta_accessed": 1}),
        ("tag_err", {"meta_state": 1, "meta_tag_err": 1}),
        ("data_err", {"meta_state": 1, "meta_data_err": 1}),
        ("cdp_depth_low", {"meta_state": 1, "meta_cdp_pf_depth": 1}),
        ("cdp_depth_high", {"meta_state": 1, "meta_cdp_pf_depth": 3}),
    ]
    jobs = []
    for boundary_index in (0, 7, 15):
        for clean, data in product((0, 1), repeat=2):
            label, metadata = hit_metadata[len(jobs) % len(hit_metadata)]
            jobs.append((boundary_index, clean, data, label, metadata))

    # One clean no-hit delivery supplies the all-zero metadata observation;
    # every other non-boundary slot gets a real single-hit probe.
    jobs.append((1, 0, 0, "all_zero", {"meta_state": 0}))
    non_boundary = (2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14)
    for number, index in enumerate(non_boundary):
        label, metadata = hit_metadata[(12 + number) % len(hit_metadata)]
        jobs.append((index, index & 1, (index >> 1) & 1, label, metadata))
    jobs.append((1, 1, 1, "slot-1-hit-control", {"meta_state": 1}))

    accepted = []
    async with rxsnp_env:
        for number, (slot_index, clean, data, label, metadata) in enumerate(jobs):
            snoop = packet(
                f"release-single-{number}-{slot_index}-{label}",
                address=0x123400 + ((number % 8) << 7),
                txn_id=0x100 + number,
            )
            history_slots = slot_image(
                (slot_index, replace(IDLE_SLOTS[slot_index], w_repl_resp=1))
            )
            await enqueue(rxsnp_env, snoop, slots=history_slots)
            state = release_slot(
                snoop,
                release_to_clean=clean,
                replace_data=data,
                **metadata,
            )
            edge = await take(
                rxsnp_env,
                snoop,
                slots=slot_image((slot_index, state)),
            )
            expected_hit = metadata.get("meta_state", 0) != 0
            if expected_hit:
                assert (edge.task["hit"], edge.task["slot"]) == (1, slot_index)
                assert edge.task["to_clean"] == clean
                assert edge.task["to_inval"] == 1 - clean
                assert edge.task["with_data"] == data
                for field in METADATA_FIELDS:
                    assert edge.task[field] == metadata.get(f"meta_{field}", 0)
            else:
                assert (edge.task["hit"], edge.task["slot"]) == (0, 15)
                assert edge.task["to_clean"] == 0
                assert edge.task["to_inval"] == 0
                assert edge.task["with_data"] == 0
                for field in METADATA_FIELDS:
                    assert edge.task[field] == 0
            accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.parametrize("previous,current", tuple(product((0, 1), repeat=2)))
@pytest.mark.scenario("S-RELEASE-HISTORY")
async def test_release_history_uses_previous_edge_phase_only(rxsnp_env, previous, current):
    async with rxsnp_env:
        snoop = packet(f"release-history-{previous}-{current}")
        history_slots = slot_image(
            (15, replace(IDLE_SLOTS[15], w_repl_resp=previous))
        )
        await enqueue(rxsnp_env, snoop, slots=history_slots)
        state = release_slot(snoop, w_repl_resp=current, meta_state=1)
        edge = await take(rxsnp_env, snoop, slots=slot_image((15, state)))
        assert edge.previous_repl == previous
        assert edge.current_repl == current
        assert edge.task["hit"] == previous
        assert edge.task["slot"] == (15 if previous else 15)
        await finish(rxsnp_env, (snoop.uid,))


@pytest.mark.scenario("S-RELEASE-MULTI")
async def test_multi_hit_release_is_isolated_diagnostic_oracle(rxsnp_diagnostic_env):
    def task_metadata_or(states, hit_indices):
        matched = [states[index] for index in hit_indices]
        out = {}
        for field in METADATA_FIELDS:
            value = 0
            for item in matched:
                value |= int(getattr(item, f"meta_{field}"))
            out[field] = value
        return out

    cases = []
    single = packet("multi-release-single")
    single_state = release_slot(
        single,
        meta_state=1,
        meta_dirty=1,
        meta_tag_err=1,
        release_to_clean=0,
    )
    cases.append((single, {7: single_state}, (7,)))

    double = packet("multi-release-double")
    low = release_slot(
        double,
        meta_state=1,
        meta_dirty=1,
        meta_prefetch_src=3,
        meta_tag_err=1,
        release_to_clean=0,
        replace_data=0,
    )
    high = release_slot(
        double,
        meta_state=2,
        meta_clients=1,
        meta_alias=2,
        meta_prefetch=1,
        meta_prefetch_src=8,
        meta_accessed=1,
        meta_data_err=1,
        meta_cdp_pf_depth=2,
        release_to_clean=1,
        replace_data=1,
    )
    cases.append((double, {0: low, 15: high}, (0, 15)))

    triple = packet("multi-release-triple")
    three_low = release_slot(
        triple,
        meta_state=1,
        meta_dirty=1,
        meta_prefetch_src=1,
        meta_tag_err=1,
        release_to_clean=0,
        replace_data=0,
    )
    three_mid = release_slot(
        triple,
        meta_state=2,
        meta_clients=1,
        meta_alias=1,
        meta_data_err=1,
        meta_cdp_pf_depth=1,
        release_to_clean=1,
        replace_data=0,
    )
    three_high = release_slot(
        triple,
        meta_state=1,
        meta_prefetch=1,
        meta_prefetch_src=8,
        meta_accessed=1,
        release_to_clean=0,
        replace_data=1,
    )
    cases.append((triple, {0: three_low, 7: three_mid, 15: three_high}, (0, 7, 15)))

    accepted = []
    async with rxsnp_diagnostic_env as rxsnp_env:
        for snoop, current_by_slot, hit_indices in cases:
            history_slots = slot_image(
                *(
                    (
                        index,
                        replace(IDLE_SLOTS[index], w_repl_resp=1),
                    )
                    for index in hit_indices
                )
            )
            await enqueue(rxsnp_env, snoop, slots=history_slots)
            current_slots = slot_image(*current_by_slot.items())
            edge = await take(rxsnp_env, snoop, slots=current_slots)
            assert edge.diagnostic
            assert edge.hit_slots == tuple(sorted(hit_indices))
            assert len(edge.hit_slots) == len(hit_indices)
            assert edge.task["hit"] == 1
            assert edge.task["slot"] == min(hit_indices)
            assert edge.task["to_clean"] == int(
                any(current_by_slot[index].release_to_clean for index in hit_indices)
            )
            assert edge.task["to_inval"] == int(
                any(not current_by_slot[index].release_to_clean for index in hit_indices)
            )
            assert edge.task["with_data"] == int(
                any(current_by_slot[index].replace_data for index in hit_indices)
            )
            expected_metadata = task_metadata_or(current_by_slot, hit_indices)
            for field in METADATA_FIELDS:
                assert edge.task[field] == expected_metadata[field]
            accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)
        diagnostics = rxsnp_env.diagnostic_reports()
        assert "COV-RELEASE-MULTI" in diagnostics


@pytest.mark.scenario("S-ERROR-SINGLE")
async def test_single_hit_error_bits_propagate_all_four_combinations(rxsnp_env):
    accepted = []
    async with rxsnp_env:
        for tag_error, data_error in product((0, 1), repeat=2):
            snoop = packet(f"error-single-{tag_error}{data_error}")
            history_slots = slot_image(
                (7, replace(IDLE_SLOTS[7], w_repl_resp=1))
            )
            await enqueue(rxsnp_env, snoop, slots=history_slots)
            edge = await take(
                rxsnp_env,
                snoop,
                slots=slot_image(
                    (
                        7,
                        release_slot(
                            snoop,
                            meta_tag_err=tag_error,
                            meta_data_err=data_error,
                        ),
                    )
                ),
            )
            assert (edge.task["hit"], edge.task["slot"]) == (1, 7)
            assert (edge.task["tag_err"], edge.task["data_err"]) == (
                tag_error,
                data_error,
            )
            accepted.append(snoop.uid)

        bare = packet("error-bare-at-backpressure")
        history_slots = slot_image(
            (7, replace(IDLE_SLOTS[7], w_repl_resp=1))
        )
        await enqueue(rxsnp_env, bare, slots=history_slots)
        waiting = await rxsnp_env.step(
            ready=False,
            slots=slot_image(
                (
                    7,
                    release_slot(
                        bare,
                        w_repl_resp=1,
                        meta_tag_err=1,
                        meta_data_err=0,
                    ),
                )
            ),
        )
        assert waiting.target_valid and not waiting.target_ready
        assert waiting.delivered is None and waiting.task is None
        delivered = await take(rxsnp_env, bare, slots=IDLE_SLOTS)
        assert (delivered.task["hit"], delivered.task["tag_err"], delivered.task["data_err"]) == (
            0,
            0,
            0,
        )
        accepted.append(bare.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.scenario("S-ERROR-MASK")
async def test_error_mask_rejects_nonmatch_invalid_and_blocked_slot_data(rxsnp_env):
    accepted = []
    async with rxsnp_env:
        mismatch = packet("error-valid-mismatch")
        await enqueue(rxsnp_env, mismatch, slots=IDLE_SLOTS)
        mismatch_state = replace(
            release_slot(
                mismatch,
                meta_tag_err=1,
                meta_data_err=1,
            ),
            meta_tag=task_of(mismatch)["tag"] ^ 1,
        )
        mismatch_out = await take(
            rxsnp_env,
            mismatch,
            slots=slot_image((0, mismatch_state)),
        )
        assert mismatch_out.error_context == "valid_mismatch_masked"
        assert (mismatch_out.task["hit"], mismatch_out.task["tag_err"], mismatch_out.task["data_err"]) == (
            0,
            0,
            0,
        )
        accepted.append(mismatch.uid)

        invalid = packet("error-invalid-slot")
        history_slots = slot_image(
            (7, replace(IDLE_SLOTS[7], w_repl_resp=1))
        )
        await enqueue(rxsnp_env, invalid, slots=history_slots)
        invalid_state = replace(
            release_slot(
                invalid,
                meta_tag_err=1,
                meta_data_err=1,
            ),
            valid=False,
        )
        invalid_out = await take(
            rxsnp_env,
            invalid,
            slots=slot_image((7, invalid_state)),
        )
        assert invalid_out.error_context == "invalid_slot_masked"
        assert (invalid_out.task["hit"], invalid_out.task["tag_err"], invalid_out.task["data_err"]) == (
            0,
            0,
            0,
        )
        accepted.append(invalid.uid)

        blocked_head = packet("error-blocked-then-released")
        await enqueue(rxsnp_env, blocked_head, slots=history_slots)
        hit_state = release_slot(
            blocked_head,
            w_repl_resp=1,
            meta_tag_err=1,
            meta_data_err=0,
        )
        blocker = request_slot(blocked_head)
        blocked = await rxsnp_env.step(
            ready=True,
            slots=slot_image((0, blocker), (7, hit_state)),
        )
        assert blocked.block_mask & 1
        assert blocked.pending == (blocked_head.uid,)
        assert blocked.delivered is None and blocked.task is None
        assert blocked.error_context == "blocked_wait_no_consume"

        released = await take(
            rxsnp_env,
            blocked_head,
            slots=slot_image((7, hit_state)),
        )
        assert released.error_context == "released_after_block"
        assert (released.task["hit"], released.task["slot"]) == (1, 7)
        assert (released.task["tag_err"], released.task["data_err"]) == (1, 0)
        accepted.append(blocked_head.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.scenario("S-ERROR-MULTI")
async def test_multi_hit_error_bits_are_isolated_structural_diagnostic(rxsnp_diagnostic_env):
    cases = []

    single = packet("error-multi-single")
    single_state = release_slot(
        single,
        meta_state=1,
        meta_tag_err=1,
        meta_data_err=0,
    )
    cases.append((single, {7: single_state}, (7,), (1, 0)))

    double = packet("error-multi-double")
    low = release_slot(
        double,
        meta_state=1,
        meta_tag_err=1,
        meta_data_err=0,
    )
    high = release_slot(
        double,
        meta_state=1,
        meta_tag_err=0,
        meta_data_err=1,
    )
    cases.append((double, {0: low, 15: high}, (0, 15), (1, 1)))

    accepted = []
    async with rxsnp_diagnostic_env as rxsnp_env:
        for snoop, current_by_slot, hit_indices, expected_error in cases:
            history_slots = slot_image(
                *(
                    (index, replace(IDLE_SLOTS[index], w_repl_resp=1))
                    for index in hit_indices
                )
            )
            await enqueue(rxsnp_env, snoop, slots=history_slots)
            edge = await take(
                rxsnp_env,
                snoop,
                slots=slot_image(*current_by_slot.items()),
            )
            assert edge.diagnostic
            assert edge.hit_slots == tuple(sorted(hit_indices))
            assert (edge.task["tag_err"], edge.task["data_err"]) == expected_error
            if len(hit_indices) > 1:
                assert "error_or" in edge.diagnostic_checks
            accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)
        diagnostics = rxsnp_env.diagnostic_reports()
        assert "COV-RELEASE-MULTI" in diagnostics


@pytest.mark.parametrize("occupancy", (0, 1, 2))
@pytest.mark.parametrize("rising_edges", (0, 2))
@pytest.mark.scenario("S-RESET-QUEUE")
async def test_reset_cancels_queued_identities_across_timing_variants(
    rxsnp_env, occupancy, rising_edges
):
    async with rxsnp_env:
        pending = tuple(
            packet(f"reset-queue-{occupancy}-{rising_edges}-{index}", txn_id=index)
            for index in range(occupancy)
        )
        for snoop in pending:
            await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)

        idle_image = packet(
            f"reset-idle-image-{occupancy}-{rising_edges}",
            txn_id=0x800 + occupancy,
        )
        initial = DriveFrame(
            None,
            False,
            IDLE_SLOTS,
            reset=True,
            inactive_payload=idle_image,
        )
        edge_frames = None
        if rising_edges:
            edge_frames = (
                DriveFrame(
                    packet(
                        f"reset-hold-a-{occupancy}-{rising_edges}",
                        txn_id=0x901,
                    ),
                    True,
                    IDLE_SLOTS,
                    reset=True,
                ),
                DriveFrame(
                    packet(
                        f"reset-hold-b-{occupancy}-{rising_edges}",
                        txn_id=0x902,
                    ),
                    True,
                    IDLE_SLOTS,
                    reset=True,
                ),
            )
        pulse = await rxsnp_env.reset(
            rising_edges=rising_edges,
            initial_frame=initial,
            edge_frames=edge_frames,
        )
        assert pulse.pending == pulse.cancelled == tuple(s.uid for s in pending)
        assert pulse.occupancy == occupancy
        assert pulse.rising_edges == rising_edges
        assert pulse.phase_values() == {
            "occupancy": occupancy,
            "pulse": "crosses_rise" if rising_edges else "no_rise",
        }

        empty = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
        assert empty.pending == ()
        assert empty.accepted is None and empty.delivered is None
        assert not empty.target_valid

        fresh = packet(
            f"reset-queue-new-{occupancy}-{rising_edges}",
            address=0x12A000,
            opcode=9,
            src_id=0x7FF,
            txn_id=0xFFF,
            fwd_nid=0x7FE,
            fwd_txn_id=0xFFE,
        )
        await enqueue(rxsnp_env, fresh, slots=IDLE_SLOTS)
        await take(rxsnp_env, fresh, slots=IDLE_SLOTS)
        await finish(
            rxsnp_env,
            (*[snoop.uid for snoop in pending], fresh.uid),
            cancelled=tuple(snoop.uid for snoop in pending),
        )


@pytest.mark.parametrize("previous,current", tuple(product((0, 1), repeat=2)))
@pytest.mark.scenario("S-RESET-HISTORY")
async def test_reset_preserves_previous_repl_history_across_edges(
    rxsnp_env, previous, current
):
    async with rxsnp_env:
        old = packet(f"reset-history-old-{previous}-{current}")
        prior_slots = slot_image(
            (7, replace(IDLE_SLOTS[7], w_repl_resp=previous))
        )
        await enqueue(rxsnp_env, old, slots=prior_slots)

        initial = DriveFrame(None, False, prior_slots, reset=True)
        changed_slots = slot_image(
            (7, replace(IDLE_SLOTS[7], w_repl_resp=1 - previous))
        )
        edge_frames = (
            DriveFrame(None, False, changed_slots, reset=True),
            DriveFrame(None, False, prior_slots, reset=True),
        )
        pulse = await rxsnp_env.reset(
            rising_edges=2,
            initial_frame=initial,
            edge_frames=edge_frames,
        )
        assert pulse.cancelled == (old.uid,)
        assert pulse.phase_values()["pulse"] == "crosses_rise"

        fresh = packet(
            f"reset-history-new-{previous}-{current}",
            address=0x123500,
            opcode=9,
        )
        await enqueue(rxsnp_env, fresh, slots=prior_slots)
        opportunity_slots = slot_image(
            (
                7,
                replacement_slot(
                    fresh,
                    w_repl_resp=current,
                    meta_state=1,
                    s_cmoresp=1,
                    w_rprobeacklast=1,
                ),
            )
        )
        opportunity = await rxsnp_env.step(ready=True, slots=opportunity_slots)
        assert opportunity.previous_repl == previous
        assert opportunity.current_repl == current
        if previous == 0 and current == 1:
            assert opportunity.block_mask & 2
            assert opportunity.pending == (fresh.uid,)
            assert not opportunity.target_valid and opportunity.delivered is None
            follow = await take(rxsnp_env, fresh, slots=IDLE_SLOTS)
            assert follow.previous_repl == 1
        else:
            assert opportunity.delivered == fresh.uid
            assert_base_task(opportunity, fresh)
            follow = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
            assert follow.delivered is None

        await finish(
            rxsnp_env,
            (old.uid, fresh.uid),
            cancelled=(old.uid,),
        )


@pytest.mark.parametrize("state", ("empty", "full"))
@pytest.mark.scenario("S-RESET-RAM")
async def test_reset_clears_visible_queue_without_assuming_ram_contents(rxsnp_env, state):
    async with rxsnp_env:
        touched_one = packet(f"reset-ram-{state}-old-0", txn_id=0x010)
        touched_two = packet(
            f"reset-ram-{state}-old-1",
            address=0x123500,
            txn_id=0x011,
        )
        await enqueue(rxsnp_env, touched_one, slots=IDLE_SLOTS)
        await take(rxsnp_env, touched_one, slots=IDLE_SLOTS)
        await enqueue(rxsnp_env, touched_two, slots=IDLE_SLOTS)
        await take(rxsnp_env, touched_two, slots=IDLE_SLOTS)

        pending = ()
        if state == "full":
            pending = (
                packet(f"reset-ram-full-A", txn_id=0x020),
                packet(
                    f"reset-ram-full-B",
                    address=0x123500,
                    txn_id=0x021,
                ),
            )
            for snoop in pending:
                await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)

        initial = DriveFrame(None, False, IDLE_SLOTS, reset=True)
        edge_frames = (
            DriveFrame(
                packet("reset-ram-high-source-A", txn_id=0xA01),
                True,
                IDLE_SLOTS,
                reset=True,
            ),
            DriveFrame(
                packet("reset-ram-high-source-B", txn_id=0xA02),
                True,
                IDLE_SLOTS,
                reset=True,
            ),
        )
        pulse = await rxsnp_env.reset(
            rising_edges=2,
            initial_frame=initial,
            edge_frames=edge_frames,
        )
        assert pulse.cancelled == tuple(snoop.uid for snoop in pending)
        assert pulse.occupancy == len(pending)

        empty = await rxsnp_env.step(ready=True, slots=IDLE_SLOTS)
        assert empty.pending == ()
        assert empty.accepted is None and empty.delivered is None
        assert not empty.target_valid

        fresh = packet(
            f"reset-ram-{state}-new",
            address=0x12A000,
            opcode=9,
            src_id=0x7FF,
            txn_id=0xFFF,
            fwd_nid=0x7FE,
            fwd_txn_id=0xFFE,
        )
        await enqueue(rxsnp_env, fresh, slots=IDLE_SLOTS)
        waiting = await rxsnp_env.step(ready=False, slots=IDLE_SLOTS)
        assert waiting.pending == (fresh.uid,)
        assert waiting.target_valid and not waiting.target_ready
        await take(rxsnp_env, fresh, slots=IDLE_SLOTS)

        accepted = (touched_one.uid, touched_two.uid, *[s.uid for s in pending], fresh.uid)
        await finish(rxsnp_env, accepted, cancelled=tuple(snoop.uid for snoop in pending))


def _random_packet(uid, rng):
    """Generate one width-legal source snapshot across the full exported fields."""
    return packet(
        uid,
        address=rng.getrandbits(45) << 3,
        opcode=rng.getrandbits(5),
        src_id=rng.getrandbits(11),
        txn_id=rng.getrandbits(12),
        qos=rng.getrandbits(4),
        fwd_nid=rng.getrandbits(11),
        fwd_txn_id=rng.getrandbits(12),
        ns=rng.getrandbits(1),
        do_not_go_to_sd=rng.getrandbits(1),
        ret_to_src=rng.getrandbits(1),
        trace_tag=rng.getrandbits(1),
        mpam_perf_mon_group=rng.getrandbits(1),
        mpam_part_id=rng.getrandbits(9),
        mpam_mpam_ns=rng.getrandbits(1),
    )


@pytest.mark.random
@pytest.mark.scenario("S-QUEUE-WRAP", "S-FIELDS-SAVE", "S-ADDRESS-MAP")
async def test_constrained_random_source_fields_and_queue_wrap(rxsnp_env, rxsnp_native_seed):
    rng = random.Random(rxsnp_native_seed)
    snoops = tuple(
        _random_packet(f"random-source-{index}", rng) for index in range(24)
    )
    by_uid = {snoop.uid: snoop for snoop in snoops}
    accepted = []
    delivered = []
    next_to_offer = 0
    offered = None
    steps = 0
    max_steps = len(snoops) * 10 + 20

    async with rxsnp_env:
        while len(delivered) < len(snoops):
            assert steps < max_steps
            if (
                offered is None
                and next_to_offer < len(snoops)
                and (steps >= 2 * len(snoops) or rng.random() < 0.75)
            ):
                offered = snoops[next_to_offer]
                next_to_offer += 1
                rxsnp_env.offer(offered)

            pre_pending = tuple(accepted[len(delivered) :])
            ready = steps >= 4 * len(snoops) or rng.random() < 0.62
            inactive_payload = None
            if offered is None and rng.random() < 0.7:
                inactive_payload = _random_packet(
                    f"random-inactive-{steps}", rng
                )
            edge = await rxsnp_env.step(
                ready=ready,
                slots=IDLE_SLOTS,
                inactive_payload=inactive_payload,
            )

            assert edge.pending == pre_pending
            assert edge.source_ready == (len(pre_pending) < 2)
            assert edge.target_valid == bool(pre_pending)
            expected_accept = (
                offered.uid
                if offered is not None and len(pre_pending) < 2
                else None
            )
            expected_deliver = (
                pre_pending[0] if ready and pre_pending else None
            )
            assert edge.accepted == expected_accept
            assert edge.delivered == expected_deliver

            if edge.accepted is not None:
                accepted.append(edge.accepted)
                offered = None
            if edge.delivered is not None:
                delivered.append(edge.delivered)
                assert_base_task(edge, by_uid[edge.delivered])
                assert {"C-FIELDS", "C-ADDRESS"} <= edge.checks
            steps += 1

        await finish(rxsnp_env, (snoop.uid for snoop in snoops))


@pytest.mark.random
@pytest.mark.scenario("S-RELEASE-SINGLE", "S-FIELDS-SAVE")
async def test_constrained_random_single_hit_release_metadata(rxsnp_env, rxsnp_native_seed):
    rng = random.Random(rxsnp_native_seed ^ 0x51A7)
    accepted = []

    async with rxsnp_env:
        for ordinal in range(24):
            snoop = _random_packet(f"random-release-{ordinal}", rng)
            slot_index = rng.randrange(16)
            history_slots = slot_image(
                (slot_index, replace(IDLE_SLOTS[slot_index], w_repl_resp=1))
            )
            await enqueue(rxsnp_env, snoop, slots=history_slots)

            metadata = {
                f"meta_{field}": rng.getrandbits(
                    SLOT_WIDTHS[f"meta_{field}"]
                )
                for field in METADATA_FIELDS
            }
            metadata["meta_state"] = rng.randrange(1, 4)
            clean = rng.getrandbits(1)
            data = rng.getrandbits(1)
            current_repl = rng.getrandbits(1)
            state = release_slot(
                snoop,
                release_to_clean=clean,
                replace_data=data,
                w_repl_resp=current_repl,
                **metadata,
            )
            edge = await take(
                rxsnp_env,
                snoop,
                slots=slot_image((slot_index, state)),
            )

            assert edge.previous_repl == 1
            assert edge.current_repl == current_repl
            assert (edge.task["hit"], edge.task["slot"]) == (1, slot_index)
            assert edge.task["to_clean"] == clean
            assert edge.task["to_inval"] == 1 - clean
            assert edge.task["with_data"] == data
            for field in METADATA_FIELDS:
                assert edge.task[field] == metadata[f"meta_{field}"]
            accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)


@pytest.mark.random
@pytest.mark.scenario(
    "S-BLOCK-REQ",
    "S-BLOCK-REPL",
    "S-BLOCK-CMO",
    "S-BLOCK-OVERLAP",
)
async def test_constrained_random_overlapping_gate_composition(rxsnp_env, rxsnp_native_seed):
    rng = random.Random(rxsnp_native_seed ^ 0xB10C)
    accepted = []

    async with rxsnp_env:
        for ordinal in range(18):
            snoop = _random_packet(f"random-block-{ordinal}", rng)
            mask = rng.randrange(1, 8)
            active_bits = [bit for bit in (1, 2, 4) if mask & bit]
            slots = rng.sample(range(16), len(active_bits))
            current_by_slot = {}
            bit_by_slot = {}
            for bit, slot_index in zip(active_bits, slots):
                if bit == 1:
                    state = request_slot(snoop)
                elif bit == 2:
                    state = replacement_slot(
                        snoop,
                        w_repl_resp=1,
                        w_rprobeacklast=0,
                    )
                else:
                    state = cmo_slot(snoop)
                current_by_slot[slot_index] = state
                bit_by_slot[slot_index] = bit

            await enqueue(rxsnp_env, snoop, slots=IDLE_SLOTS)
            edge = await rxsnp_env.step(
                ready=bool(rng.getrandbits(1)),
                slots=slot_image(*current_by_slot.items()),
            )
            assert edge.block_mask == mask
            assert edge.pending == (snoop.uid,)
            assert edge.delivered is None
            assert not edge.target_valid

            if mask & (mask - 1):
                clear_bit = rng.choice(active_bits)
                remaining = mask ^ clear_bit
                partial_slots = {
                    index: state
                    for index, state in current_by_slot.items()
                    if bit_by_slot[index] & remaining
                }
                partial = await rxsnp_env.step(
                    ready=False,
                    slots=slot_image(*partial_slots.items()),
                )
                assert partial.block_mask == remaining
                assert partial.pending == (snoop.uid,)
                assert partial.delivered is None
                assert not partial.target_valid

            await take(rxsnp_env, snoop, slots=IDLE_SLOTS)
            accepted.append(snoop.uid)

        await finish(rxsnp_env, accepted)
