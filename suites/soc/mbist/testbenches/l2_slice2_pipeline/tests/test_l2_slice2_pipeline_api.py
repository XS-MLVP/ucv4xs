"""Real L2Slice_2 API scenarios for the accepted known-value leaf plans.

The frozen vectors describe inferred leaf behavior. The clock and input plans
are independent verification expectations. Neither a captured ACK level nor
a settled observation window establishes a product transaction terminal state.
"""

from dataclasses import replace
from hashlib import sha256
from itertools import product
from random import Random

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import ChildResponse, IDLE_COMMAND, Inputs, Outputs


WRITE_A = (1 << 147) | (1 << 136) | 5
WRITE_B = (1 << 137) | 2
RETURN_0 = (1 << 147) | (1 << 137) | 0x15
RETURN_1 = (1 << 136) | 0x2A
NEXT_RETURN_0 = (1 << 146) | 0x39
NEXT_RETURN_1 = (1 << 135) | 0x64

WRITE_LANE0 = replace(
    IDLE_COMMAND, array=0x35, req=1, writeen=1,
    be=0x81, addr=0x1401, indata=WRITE_A, addr_rd=0x0BFE,
)
READ_LANE1 = replace(
    IDLE_COMMAND, array=0x3F, req=1, readen=1,
    be=0x80, addr=0x1BFF, indata=WRITE_B, addr_rd=0x1002,
)

# A0 and B0 are the fixed payload controls in SC-PAYLOAD-KNOWN.
# The unselected output still presents the saved mask, data and sampled req.
LANE0_A = replace(IDLE_COMMAND, req=1, be=0x81, indata=WRITE_A)
LANE1_A = replace(IDLE_COMMAND, req=1, be=1, indata=(1 << 136) | 5)
LANE0_B = replace(IDLE_COMMAND, req=1, be=0x80, indata=WRITE_B)
LANE1_B = replace(READ_LANE1, be=0, indata=2)
AFTER_WRITE = Outputs(
    replace(LANE0_A, array=0x35, writeen=1, addr=0x001, addr_rd=0x3FE),
    LANE1_A,
    ack=0,
    outdata=0,
)
INITIAL = Outputs(IDLE_COMMAND, IDLE_COMMAND, ack=0, outdata=None)


def record_checked_windows(record_property, frames, schedule):
    """Record actual coordinates and compare them with the preplanned half-ticks."""
    positions = tuple((frame.phase, frame.timestamp >> 32) for frame in frames)
    record_property("checked_windows", tuple(
        (frame.ordinal, frame.phase, frame.timestamp >> 32, frame.edge, frame.reset)
        for frame in frames
    ))
    assert positions == schedule
    assert tuple(frame.ordinal for frame in frames) == tuple(range(1, len(schedule) + 1))


@pytest.mark.api
@pytest.mark.scenario("SC-SELECT-KNOWN", "SC-PAYLOAD-KNOWN", "SC-RETURN-KNOWN")
async def test_cycle_samples_new_command_and_old_return_path(l2_slice2_pipeline_env, record_property):
    """Compare command update, disabled payload hold and old-selection readback."""
    first = Inputs(WRITE_LANE0, ChildResponse(0, RETURN_0), ChildResponse(0, RETURN_1))
    switch = Inputs(
        replace(READ_LANE1, readen=0),
        ChildResponse(0, NEXT_RETURN_0),
        ChildResponse(0, NEXT_RETURN_1),
    )
    # The new selection moves the saved addresses to lane 1 without sampling B0.
    after_switch = Outputs(
        LANE0_A,
        replace(LANE1_A, array=0x3F, addr=0x1401, addr_rd=0x0BFE),
        ack=0,
        outdata=NEXT_RETURN_0,
    )
    read = replace(first, parent=READ_LANE1)
    after_read = Outputs(LANE0_B, LANE1_B, ack=0, outdata=RETURN_1)
    miss = replace(switch, parent=replace(WRITE_LANE0, array=0x47))

    async with l2_slice2_pipeline_env as agent:
        first_pre, first_post = await agent.cycle(first, before=INITIAL, after=AFTER_WRITE)
        mid = await agent.inter_edge(switch, expected=AFTER_WRITE)
        switch_pre, switch_post = await agent.cycle(
            switch, before=AFTER_WRITE, after=after_switch,
        )
        read_pre, read_post = await agent.cycle(read, before=after_switch, after=after_read)
        miss_pre, miss_post = await agent.cycle(miss, before=after_read, after=after_read)
        agent.finish()

    # The agent compares every driven field and each defined output in these frames.
    record_checked_windows(
        record_property,
        (first_pre, first_post, mid, switch_pre, switch_post, read_pre, read_post,
         miss_pre, miss_post),
        (("PRE", 3), ("POST", 4), ("MID", 5), ("PRE", 5), ("POST", 6),
         ("PRE", 7), ("POST", 8), ("PRE", 9), ("POST", 10)),
    )


@pytest.mark.api
@pytest.mark.scenario("SC-ACK-KNOWN")
async def test_inter_edge_ack_uses_sampled_request(l2_slice2_pipeline_env, record_property):
    """Exercise both child ACK sources and withdraw the parent req between edges."""
    first = Inputs(WRITE_LANE0, ChildResponse(0, RETURN_0), ChildResponse(1, RETURN_1))
    ack_high = replace(AFTER_WRITE, ack=1)
    withdrawn = replace(first, parent=replace(WRITE_LANE0, req=0))
    after_withdrawal = Outputs(
        replace(AFTER_WRITE.child0, req=0), replace(AFTER_WRITE.child1, req=0),
        ack=0, outdata=0,
    )

    async with l2_slice2_pipeline_env as agent:
        first_pre, first_post = await agent.cycle(first, before=INITIAL, after=ack_high)
        mids = []
        # Expected levels for q=1, including ACK from the unselected lane alone.
        for ack0, ack1, parent_ack in ((0, 0, 0), (1, 0, 1), (1, 1, 1), (0, 1, 1), (0, 0, 0)):
            levels = replace(
                first, child0=ChildResponse(ack0, RETURN_0), child1=ChildResponse(ack1, RETURN_1),
            )
            mids.append(await agent.inter_edge(levels, expected=replace(AFTER_WRITE, ack=parent_ack)))
        withdraw_mid = await agent.inter_edge(withdrawn, expected=ack_high)
        withdraw_pre, withdraw_post = await agent.cycle(
            withdrawn, before=ack_high, after=after_withdrawal,
        )
        agent.finish()

    record_checked_windows(
        record_property,
        (first_pre, first_post, *mids, withdraw_mid, withdraw_pre, withdraw_post),
        (("PRE", 3), ("POST", 4), *(("MID", 5),) * 6, ("PRE", 5), ("POST", 6)),
    )


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-KNOWN")
@pytest.mark.parametrize(
    ("reset_edge_active", "retained_return"),
    [(False, RETURN_0), (True, 0)],
    ids=["inactive-edge-holds-return", "active-edge-updates-return"],
)
async def test_set_reset_clears_commands_and_preserves_return_until_edge(
    l2_slice2_pipeline_env, record_property, reset_edge_active, retained_return,
):
    """Distinguish asynchronous command clearing from edge-dependent readback."""
    first = Inputs(WRITE_LANE0, ChildResponse(1, RETURN_0), ChildResponse(1, RETURN_1))
    broadcast = replace(first, parent=replace(WRITE_LANE0, array=0x7F, all=1, readen=1))
    broadcast_outputs = Outputs(
        replace(LANE0_A, array=0x3F, all=1, writeen=1, readen=1, addr=0x001, addr_rd=0x3FE),
        replace(LANE1_A, array=0x7F, all=1, writeen=1, readen=1, addr=0x1401, addr_rd=0x0BFE),
        ack=1,
        outdata=RETURN_0,
    )
    cleared_at_assert = Outputs(IDLE_COMMAND, IDLE_COMMAND, ack=0, outdata=RETURN_0)
    cleared_after_edge = replace(cleared_at_assert, outdata=retained_return)
    inactive = replace(first, parent=replace(READ_LANE1, array=0x47, req=0))
    active_in_reset = replace(broadcast, parent=replace(broadcast.parent, req=0))
    in_reset = active_in_reset if reset_edge_active else inactive
    recovery = replace(first, parent=replace(READ_LANE1, writeen=1))
    recovery_outputs = Outputs(LANE0_B, replace(LANE1_B, writeen=1), ack=1, outdata=0)
    next_read = replace(recovery, child1=ChildResponse(1, NEXT_RETURN_1))

    async with l2_slice2_pipeline_env as agent:
        after_write = replace(AFTER_WRITE, ack=1)
        first_pre, first_post = await agent.cycle(first, before=INITIAL, after=after_write)
        broadcast_pre, broadcast_post = await agent.cycle(
            broadcast, before=after_write, after=broadcast_outputs,
        )
        assert_mid = await agent.inter_edge(broadcast, expected=broadcast_outputs)
        asserted = await agent.set_reset(True, expected=cleared_at_assert)
        reset_pre, reset_post = await agent.cycle(
            in_reset, before=cleared_at_assert, after=cleared_after_edge,
        )
        release_mid = await agent.inter_edge(recovery, expected=cleared_after_edge)
        released = await agent.set_reset(False, expected=cleared_after_edge)
        inactive_pre, inactive_post = await agent.cycle(
            inactive, before=cleared_after_edge, after=cleared_after_edge,
        )
        recovery_pre, recovery_post = await agent.cycle(
            recovery, before=cleared_after_edge, after=recovery_outputs,
        )
        next_pre, next_post = await agent.cycle(
            next_read, before=recovery_outputs, after=replace(recovery_outputs, outdata=NEXT_RETURN_1),
        )
        agent.finish()

    record_checked_windows(
        record_property,
        (first_pre, first_post, broadcast_pre, broadcast_post, assert_mid, asserted, reset_pre,
         reset_post, release_mid, released, inactive_pre, inactive_post, recovery_pre,
         recovery_post, next_pre, next_post),
        (("PRE", 3), ("POST", 4), ("PRE", 5), ("POST", 6), ("MID", 7), ("ASSERT", 7),
         ("PRE", 7), ("POST", 8), ("MID", 9), ("RELEASE", 9), ("PRE", 9),
         ("POST", 10), ("PRE", 11), ("POST", 12), ("PRE", 13), ("POST", 14)),
    )


def _random_command(rng, route, broadcast, enables, tag):
    """Generate distinct leaf-width fields, including both sides of the cuts."""
    low, stop = ((0x35, 0x3F), (0x3F, 0x47))[route]
    writeen, readen = enables
    return replace(
        IDLE_COMMAND,
        array=rng.randrange(low, stop), all=broadcast,
        req=rng.getrandbits(1) if broadcast else 1,
        writeen=writeen, readen=readen,
        addr=(rng.getrandbits(11) << 2) | tag,
        addr_rd=(rng.getrandbits(11) << 2) | (tag ^ 3),
        be=(rng.getrandbits(6) << 2) | tag,
        indata=(rng.getrandbits(146) << 2) | tag,
    )


def _random_children(rng, tag, acks=(0, 0)):
    """Give each source a distinct identity and exercise its highest bit."""
    return (
        ChildResponse(acks[0], (1 << 147) | (rng.getrandbits(144) << 3) | (tag << 1)),
        ChildResponse(acks[1], (1 << 136) | (rng.getrandbits(133) << 3) | (tag << 1) | 1),
    )


def _forwarded(command, route, payload, *, word, ack=0):
    """Project a planned route and saved tuple into the contract's output fields."""
    children = []
    for lane, array_bits, address_bits, mask_bits, data_bits in (
        (0, 6, 10, 8, 148), (1, 7, 13, 1, 137),
    ):
        selected = command.all or lane == route
        children.append(replace(
            command if selected else replace(IDLE_COMMAND, req=command.req),
            array=command.array % (1 << array_bits) if selected else 0,
            addr=payload.addr % (1 << address_bits) if selected else 0,
            addr_rd=payload.addr_rd % (1 << address_bits) if selected else 0,
            be=payload.be % (1 << mask_bits),
            indata=payload.indata % (1 << data_bits),
        ))
    return Outputs(*children, ack=ack, outdata=word)


def _record_random_plan(record_property, seed, plan):
    record_property("stimulus_seed", seed)
    record_property("stimulus_sha256", sha256(repr(plan).encode("utf-8")).hexdigest())


def _record_random_windows(record_property, frames, phases):
    # The fixture releases reset on half-tick 3. MID and reset transitions
    # stay at that low tick or the low tick after the most recent POST.
    schedule = []
    low_tick = 3
    for phase in phases:
        if phase == "POST":
            schedule.append((phase, low_tick + 1))
            low_tick += 2
        else:
            schedule.append((phase, low_tick))
    record_checked_windows(record_property, frames, tuple(schedule))


@pytest.mark.random
@pytest.mark.scenario("SC-SELECT-KNOWN", "SC-PAYLOAD-KNOWN", "SC-RETURN-KNOWN")
async def test_random_route_history_and_wide_words(l2_slice2_pipeline_env, l2_slice2_pipeline_toffee_seed, record_property):
    """Distinguish current command, saved payload and old-route feedback."""
    rng = Random(l2_slice2_pipeline_toffee_seed)
    cases = list(product((0, 1), (0, 1), ((0, 0), (1, 0), (0, 1), (1, 1))))
    rng.shuffle(cases)
    plan = []
    for old_route, old_broadcast, enables in cases:
        new_route = 1 - old_route
        old = _random_command(rng, old_route, old_broadcast, (1, 1), tag=0)
        new = _random_command(rng, new_route, 1 - old_broadcast, enables, tag=1)
        miss = replace(
            _random_command(rng, new_route, 0, (1, 1), tag=2),
            array=rng.choice((0x00, 0x34, 0x47, 0x7F)),
        )
        park = replace(IDLE_COMMAND, array=0x7F, all=1)
        plan.append((
            old_route, Inputs(old, *_random_children(rng, tag=0)),
            new_route, Inputs(new, *_random_children(rng, tag=1)),
            Inputs(miss, *_random_children(rng, tag=2)),
            Inputs(park, *_random_children(rng, tag=3)),
        ))
    _record_random_plan(record_property, l2_slice2_pipeline_toffee_seed, tuple(plan))

    frames = []
    previous = INITIAL
    async with l2_slice2_pipeline_env as agent:
        for old_route, old, new_route, new, miss, park in plan:
            # Bootstrap or the preceding broadcast-miss park fixes old
            # selection to empty. Readback on this anchor must be zero.
            anchor = _forwarded(old.parent, old_route, old.parent, word=0)
            frames.extend(await agent.cycle(old, before=previous, after=anchor))
            frames.append(await agent.inter_edge(new, expected=anchor))

            # The new command moves the addresses. With enables 00, those
            # addresses and both continuous payload outputs still use the anchor.
            payload = new.parent if new.parent.writeen or new.parent.readen else old.parent
            old_word = (new.child0.outdata, new.child1.outdata)[old_route]
            switched = _forwarded(new.parent, new_route, payload, word=old_word)
            frames.extend(await agent.cycle(new, before=anchor, after=switched))

            # A miss samples req but may not alter the command, payload or word.
            frames.append(await agent.inter_edge(miss, expected=switched))
            held = replace(
                switched,
                child0=replace(switched.child0, req=1),
                child1=replace(switched.child1, req=1),
            )
            frames.extend(await agent.cycle(miss, before=switched, after=held))

            parked_word = (park.child0.outdata, park.child1.outdata)[new_route]
            previous = _forwarded(park.parent, None, payload, word=parked_word)
            frames.extend(await agent.cycle(park, before=held, after=previous))
        agent.finish()

    phases = ("PRE", "POST", "MID", "PRE", "POST", "MID", "PRE", "POST", "PRE", "POST")
    _record_random_windows(record_property, frames, phases * len(plan))


@pytest.mark.random
@pytest.mark.scenario("SC-ACK-KNOWN")
async def test_random_ack_wait_and_request_history(l2_slice2_pipeline_env, l2_slice2_pipeline_toffee_seed, record_property):
    """Keep the old route live across waiting, ACK pulses and req withdrawal."""
    rng = Random(l2_slice2_pipeline_toffee_seed)
    histories = []
    for wait in (4, rng.randrange(5, 8), rng.randrange(8, 13)):
        acks = [(1, 0), (0, 1), (1, 1), (0, 1)]
        rng.shuffle(acks)
        histories.append((wait, tuple(acks)))
    _record_random_plan(record_property, l2_slice2_pipeline_toffee_seed, tuple(histories))
    record_property("dual_low_wait_edges", tuple(wait for wait, _ in histories))

    first = Inputs(WRITE_LANE0, ChildResponse(0, RETURN_0), ChildResponse(0, RETURN_1))
    waiting = replace(first, parent=replace(WRITE_LANE0, array=0x47))
    holding = replace(AFTER_WRITE, outdata=RETURN_0)
    high = replace(holding, ack=1)
    withdrawn = replace(
        waiting, parent=replace(waiting.parent, req=0), child1=ChildResponse(1, RETURN_1),
    )
    sampled_low = Outputs(
        replace(holding.child0, req=0), replace(holding.child1, req=0),
        ack=0, outdata=RETURN_0,
    )
    restart = replace(withdrawn, parent=waiting.parent)
    frames = []
    phases = ["PRE", "POST", "PRE", "POST"]
    async with l2_slice2_pipeline_env as agent:
        frames.extend(await agent.cycle(first, before=INITIAL, after=AFTER_WRITE))
        frames.extend(await agent.cycle(first, before=AFTER_WRITE, after=holding))
        for wait, acks in histories:
            for _ in range(wait):
                frames.extend(await agent.cycle(waiting, before=holding, after=holding))
            phases.extend(("PRE", "POST") * wait)
            # Live req is low during the pulses. Only the sampled req may
            # qualify either child, including the unselected route 1.
            quiet = replace(withdrawn, child1=waiting.child1)
            for ack0, ack1 in acks:
                pulse = replace(
                    quiet, child0=ChildResponse(ack0, RETURN_0),
                    child1=ChildResponse(ack1, RETURN_1),
                )
                frames.append(await agent.inter_edge(pulse, expected=high))
                frames.append(await agent.inter_edge(quiet, expected=holding))
            phases.extend(("MID", "MID") * len(acks))

            frames.append(await agent.inter_edge(withdrawn, expected=high))
            frames.extend(await agent.cycle(withdrawn, before=high, after=sampled_low))
            frames.append(await agent.inter_edge(restart, expected=sampled_low))
            frames.extend(await agent.cycle(restart, before=sampled_low, after=high))
            phases.extend(("MID", "PRE", "POST", "MID", "PRE", "POST"))
        agent.finish()

    _record_random_windows(record_property, frames, phases)


@pytest.mark.random
@pytest.mark.scenario("SC-RESET-KNOWN")
async def test_random_reset_retained_word_and_recovery(l2_slice2_pipeline_env, l2_slice2_pipeline_toffee_seed, record_property):
    """Cross both old sources with reset activity and an independent new word."""
    rng = Random(l2_slice2_pipeline_toffee_seed)
    cases = list(product((0, 1), (0, 1)))
    rng.shuffle(cases)
    plan = []
    for old_route, active_in_reset in cases:
        new_route = 1 - old_route
        old = replace(_random_command(rng, old_route, 1, (1, 1), tag=1), req=1)
        new = _random_command(rng, new_route, 0, (1, 1), tag=2)
        reset_command = replace(
            IDLE_COMMAND, array=0x7F if active_in_reset else 0x47, all=active_in_reset,
        )
        plan.append((
            old_route, Inputs(old, ChildResponse(1, 0), ChildResponse(1, 0)),
            Inputs(old, *_random_children(rng, tag=0, acks=(1, 1))),
            active_in_reset, Inputs(reset_command, *_random_children(rng, tag=1, acks=(1, 1))),
            new_route, Inputs(new, *_random_children(rng, tag=2, acks=(1, 1))),
            Inputs(new, *_random_children(rng, tag=3, acks=(1, 1))),
        ))
    _record_random_plan(record_property, l2_slice2_pipeline_toffee_seed, tuple(plan))

    frames = []
    previous = INITIAL
    async with l2_slice2_pipeline_env as agent:
        for old_route, anchor, prime, active_in_reset, reset, new_route, new, reply in plan:
            zero = _forwarded(anchor.parent, old_route, anchor.parent, word=0, ack=1)
            frames.extend(await agent.cycle(anchor, before=previous, after=zero))
            old_word = (prime.child0.outdata, prime.child1.outdata)[old_route]
            live = replace(zero, outdata=old_word)
            frames.extend(await agent.cycle(prime, before=zero, after=live))

            cleared = Outputs(IDLE_COMMAND, IDLE_COMMAND, ack=0, outdata=old_word)
            frames.append(await agent.set_reset(True, expected=cleared))
            under_reset = replace(cleared, outdata=0) if active_in_reset else cleared
            frames.extend(await agent.cycle(reset, before=cleared, after=under_reset))
            frames.append(await agent.inter_edge(new, expected=under_reset))
            frames.append(await agent.set_reset(False, expected=under_reset))

            # There is no new-route readback until the second recovery edge.
            recovered = _forwarded(new.parent, new_route, new.parent, word=0, ack=1)
            frames.extend(await agent.cycle(new, before=under_reset, after=recovered))
            new_word = (reply.child0.outdata, reply.child1.outdata)[new_route]
            previous = replace(recovered, outdata=new_word)
            frames.extend(await agent.cycle(reply, before=recovered, after=previous))
        agent.finish()

    phases = (
        "PRE", "POST", "PRE", "POST", "ASSERT", "PRE", "POST", "MID", "RELEASE",
        "PRE", "POST", "PRE", "POST",
    )
    _record_random_windows(record_property, frames, phases * len(plan))
