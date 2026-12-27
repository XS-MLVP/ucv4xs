"""Real L2Slice_2 basic transaction API scenarios.

The fixed vectors describe inferred leaf behavior from the current design
specification. They are independent of live DUT reads, but do not establish a
product-level controller contract, target acceptance, response identity, or
hardware transaction completion.
"""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import ChildResponse, IDLE_COMMAND, Inputs, Outputs


WRITE_A = (1 << 147) | (1 << 136) | 5
WRITE_B = (1 << 137) | 2
RETURN_0 = (1 << 147) | (1 << 137) | 0x15
RETURN_1 = (1 << 136) | 0x2A
NEXT_RETURN_0 = (1 << 146) | 0x39
NEXT_RETURN_1 = (1 << 135) | 0x64

WRITE_LANE0 = replace(
    IDLE_COMMAND,
    array=0x35,
    req=1,
    writeen=1,
    be=0x81,
    addr=0x1401,
    indata=WRITE_A,
    addr_rd=0x0BFE,
)
READ_LANE1 = replace(
    IDLE_COMMAND,
    array=0x3F,
    req=1,
    readen=1,
    be=0x80,
    addr=0x1BFF,
    indata=WRITE_B,
    addr_rd=0x1002,
)

# A and B are the fixed payload controls in SC-PAYLOAD-KNOWN. The unselected
# route still exposes the saved mask and data plus the sampled request bit.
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
    """Record actual coordinates and compare them with planned half-ticks."""
    positions = tuple((frame.phase, frame.timestamp >> 32) for frame in frames)
    record_property(
        "checked_windows",
        tuple(
            (frame.ordinal, frame.phase, frame.timestamp >> 32, frame.edge, frame.reset)
            for frame in frames
        ),
    )
    assert positions == schedule
    assert tuple(frame.ordinal for frame in frames) == tuple(
        range(1, len(schedule) + 1)
    )


def assert_unobservable_lifecycle(issue):
    """Check that the API does not invent acceptance or response identity."""
    assert issue.acceptance == "not-observable"
    assert issue.response.valid == "not-observable"
    assert issue.response.identity == "not-observable"


@pytest.mark.api
@pytest.mark.scenario(
    "SC-SELECT-KNOWN",
    "SC-PAYLOAD-KNOWN",
    "SC-RETURN-KNOWN",
)
async def test_issue_request_samples_command_and_old_return_path(
    l2_slice2_pipeline_env, record_property
):
    """Compare one emitted request, payload hold, and old-selection readback."""
    first = Inputs(
        WRITE_LANE0,
        ChildResponse(0, RETURN_0),
        ChildResponse(0, RETURN_1),
    )
    switch = Inputs(
        replace(READ_LANE1, readen=0),
        ChildResponse(0, NEXT_RETURN_0),
        ChildResponse(0, NEXT_RETURN_1),
    )
    # The new selection moves the saved addresses to lane 1 without sampling B.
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
        first_issue = await agent.issue_request(
            first,
            before=INITIAL,
            after=AFTER_WRITE,
        )
        assert first_issue.emitted == first
        assert first_issue.response.phase == "POST"
        assert first_issue.response.ack == 0
        assert first_issue.response.outdata == 0
        assert_unobservable_lifecycle(first_issue)

        mid = await agent.inter_edge(switch, expected=AFTER_WRITE)
        switch_pre, switch_post = await agent.cycle(
            switch,
            before=AFTER_WRITE,
            after=after_switch,
        )
        read_pre, read_post = await agent.cycle(
            read,
            before=after_switch,
            after=after_read,
        )
        miss_pre, miss_post = await agent.cycle(
            miss,
            before=after_read,
            after=after_read,
        )
        receipt = agent.finish()

    frames = (
        first_issue.pre,
        first_issue.post,
        mid,
        switch_pre,
        switch_post,
        read_pre,
        read_post,
        miss_pre,
        miss_post,
    )
    record_checked_windows(
        record_property,
        frames,
        (
            ("PRE", 3),
            ("POST", 4),
            ("MID", 5),
            ("PRE", 5),
            ("POST", 6),
            ("PRE", 7),
            ("POST", 8),
            ("PRE", 9),
            ("POST", 10),
        ),
    )
    assert receipt.checked_windows == len(frames)
    assert receipt.scope == "observation-ledger-only"
    assert receipt.product_completion == "not-proven"


@pytest.mark.api
@pytest.mark.scenario("SC-ACK-KNOWN")
async def test_inter_edge_ack_uses_sampled_request(l2_slice2_pipeline_env, record_property):
    """Exercise both child ACK sources and withdraw parent req between edges."""
    first = Inputs(
        WRITE_LANE0,
        ChildResponse(0, RETURN_0),
        ChildResponse(1, RETURN_1),
    )
    ack_high = replace(AFTER_WRITE, ack=1)
    withdrawn = replace(first, parent=replace(WRITE_LANE0, req=0))
    after_withdrawal = Outputs(
        replace(AFTER_WRITE.child0, req=0),
        replace(AFTER_WRITE.child1, req=0),
        ack=0,
        outdata=0,
    )

    async with l2_slice2_pipeline_env as agent:
        first_issue = await agent.issue_request(
            first,
            before=INITIAL,
            after=ack_high,
        )
        assert first_issue.response.phase == "POST"
        assert first_issue.response.ack == 1
        assert first_issue.response.outdata == 0
        assert_unobservable_lifecycle(first_issue)

        mids = []
        # q=1 levels include ACK from the unselected lane alone.
        for ack0, ack1, parent_ack in (
            (0, 0, 0),
            (1, 0, 1),
            (1, 1, 1),
            (0, 1, 1),
            (0, 0, 0),
        ):
            levels = replace(
                first,
                child0=ChildResponse(ack0, RETURN_0),
                child1=ChildResponse(ack1, RETURN_1),
            )
            mids.append(
                await agent.inter_edge(
                    levels,
                    expected=replace(AFTER_WRITE, ack=parent_ack),
                )
            )

        withdraw_mid = await agent.inter_edge(withdrawn, expected=ack_high)
        withdraw_pre, withdraw_post = await agent.cycle(
            withdrawn,
            before=ack_high,
            after=after_withdrawal,
        )
        receipt = agent.finish()

    frames = (
        first_issue.pre,
        first_issue.post,
        *mids,
        withdraw_mid,
        withdraw_pre,
        withdraw_post,
    )
    record_checked_windows(
        record_property,
        frames,
        (
            ("PRE", 3),
            ("POST", 4),
            *(("MID", 5),) * 6,
            ("PRE", 5),
            ("POST", 6),
        ),
    )
    assert receipt.checked_windows == len(frames)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-KNOWN")
@pytest.mark.parametrize(
    ("reset_edge_active", "retained_return"),
    [(False, RETURN_0), (True, 0)],
    ids=["inactive-edge-holds-return", "active-edge-updates-return"],
)
async def test_set_reset_clears_commands_and_preserves_return_until_edge(
    l2_slice2_pipeline_env,
    record_property,
    reset_edge_active,
    retained_return,
):
    """Distinguish asynchronous command clearing from edge-dependent readback."""
    first = Inputs(
        WRITE_LANE0,
        ChildResponse(1, RETURN_0),
        ChildResponse(1, RETURN_1),
    )
    broadcast = replace(
        first,
        parent=replace(WRITE_LANE0, array=0x7F, all=1, readen=1),
    )
    broadcast_outputs = Outputs(
        replace(
            LANE0_A,
            array=0x3F,
            all=1,
            writeen=1,
            readen=1,
            addr=0x001,
            addr_rd=0x3FE,
        ),
        replace(
            LANE1_A,
            array=0x7F,
            all=1,
            writeen=1,
            readen=1,
            addr=0x1401,
            addr_rd=0x0BFE,
        ),
        ack=1,
        outdata=RETURN_0,
    )
    cleared_at_assert = Outputs(
        IDLE_COMMAND,
        IDLE_COMMAND,
        ack=0,
        outdata=RETURN_0,
    )
    cleared_after_edge = replace(cleared_at_assert, outdata=retained_return)
    inactive = replace(first, parent=replace(READ_LANE1, array=0x47, req=0))
    active_in_reset = replace(
        broadcast,
        parent=replace(broadcast.parent, req=0),
    )
    in_reset = active_in_reset if reset_edge_active else inactive
    recovery = replace(first, parent=replace(READ_LANE1, writeen=1))
    recovery_outputs = Outputs(
        LANE0_B,
        replace(LANE1_B, writeen=1),
        ack=1,
        outdata=0,
    )
    next_read = replace(recovery, child1=ChildResponse(1, NEXT_RETURN_1))

    async with l2_slice2_pipeline_env as agent:
        after_write = replace(AFTER_WRITE, ack=1)
        first_pre, first_post = await agent.cycle(
            first,
            before=INITIAL,
            after=after_write,
        )
        broadcast_pre, broadcast_post = await agent.cycle(
            broadcast,
            before=after_write,
            after=broadcast_outputs,
        )
        assert_mid = await agent.inter_edge(
            broadcast,
            expected=broadcast_outputs,
        )
        asserted = await agent.set_reset(True, expected=cleared_at_assert)
        reset_pre, reset_post = await agent.cycle(
            in_reset,
            before=cleared_at_assert,
            after=cleared_after_edge,
        )
        release_mid = await agent.inter_edge(
            recovery,
            expected=cleared_after_edge,
        )
        released = await agent.set_reset(
            False,
            expected=cleared_after_edge,
        )
        inactive_pre, inactive_post = await agent.cycle(
            inactive,
            before=cleared_after_edge,
            after=cleared_after_edge,
        )
        recovery_pre, recovery_post = await agent.cycle(
            recovery,
            before=cleared_after_edge,
            after=recovery_outputs,
        )
        next_pre, next_post = await agent.cycle(
            next_read,
            before=recovery_outputs,
            after=replace(recovery_outputs, outdata=NEXT_RETURN_1),
        )
        receipt = agent.finish()

    frames = (
        first_pre,
        first_post,
        broadcast_pre,
        broadcast_post,
        assert_mid,
        asserted,
        reset_pre,
        reset_post,
        release_mid,
        released,
        inactive_pre,
        inactive_post,
        recovery_pre,
        recovery_post,
        next_pre,
        next_post,
    )
    record_checked_windows(
        record_property,
        frames,
        (
            ("PRE", 3),
            ("POST", 4),
            ("PRE", 5),
            ("POST", 6),
            ("MID", 7),
            ("ASSERT", 7),
            ("PRE", 7),
            ("POST", 8),
            ("MID", 9),
            ("RELEASE", 9),
            ("PRE", 9),
            ("POST", 10),
            ("PRE", 11),
            ("POST", 12),
            ("PRE", 13),
            ("POST", 14),
        ),
    )
    assert receipt.checked_windows == len(frames)
    assert receipt.product_completion == "not-proven"
