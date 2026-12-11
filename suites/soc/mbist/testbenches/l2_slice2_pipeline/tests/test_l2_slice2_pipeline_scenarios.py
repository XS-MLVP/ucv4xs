"""Known-value leaf diagnostics for L2Slice_2.

The candidate equations and fixed vectors are frozen from the accepted
same-baseline design text and verification plan. They remain inferred leaf
expectations. Producer legality, product meaning and terminal obligations
remain OPEN. Inputs, phases and window completion are independently checked by
the registered native environment and WindowChecker.
"""
from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import (
    ChildResponse, IDLE_COMMAND, IDLE_INPUTS, Inputs, Outputs, ParentCommand,
)

R0 = (1 << 147) | (1 << 137) | 0x15
R1 = (1 << 136) | 0x2A
R0_NEXT = (1 << 146) | 0x39
R1_NEXT = (1 << 135) | 0x64
A0 = (1 << 147) | (1 << 136) | 5
B0 = (1 << 137) | 2


def _inputs(parent=IDLE_COMMAND, ack0=0, data0=R0, ack1=0, data1=R1):
    return Inputs(parent, ChildResponse(ack0, data0), ChildResponse(ack1, data1))


def _outputs(saved, req, outdata, inputs):
    """Expected current outputs from the previously sampled command history."""
    p = saved
    in0 = 0x35 <= p.array <= 0x3E
    in1 = 0x3F <= p.array <= 0x46
    d0, d1 = in0 or bool(p.all), in1 or bool(p.all)

    def lane(route, selected):
        mask = (1 << 10) - 1 if route == 0 else (1 << 13) - 1
        data = p.indata if route == 0 else p.indata & ((1 << 137) - 1)
        be = p.be if route == 0 else p.be & 1
        return ParentCommand(
            (p.array & 0x3F if route == 0 else p.array) if selected else 0,
            p.all if selected else 0,
            req,
            p.writeen if selected else 0,
            be,
            (p.addr & mask) if selected else 0,
            data,
            p.readen if selected else 0,
            (p.addr_rd & mask) if selected else 0,
        )

    ack = req & (inputs.child0.ack | inputs.child1.ack)
    return saved, Outputs(lane(0, d0), lane(1, d1), ack, outdata)


def _return(saved, inputs):
    if 0x35 <= saved.array <= 0x3E:
        return inputs.child0.outdata
    if 0x3F <= saved.array <= 0x46:
        return inputs.child1.outdata
    return 0


async def _cycle(agent, saved, req, outdata, inputs):
    before = _outputs(saved, req, outdata, inputs)[1]
    active = bool(inputs.parent.all or (
        inputs.parent.req and 0x35 <= inputs.parent.array <= 0x46
    ))
    post_saved = saved
    if active:
        command = inputs.parent
        payload = command if command.writeen or command.readen else saved
        post_saved = replace(
            saved, array=command.array, all=command.all,
            writeen=command.writeen, readen=command.readen,
            be=payload.be, addr=payload.addr, indata=payload.indata,
            addr_rd=payload.addr_rd,
        )
    _, post = _outputs(post_saved, inputs.parent.req, outdata, inputs)
    if active:
        post = replace(post, outdata=_return(saved, inputs))
    await agent.cycle(inputs, before=before, after=post)
    return post_saved, inputs.parent.req, post.outdata


async def _empty_history(agent, saved, req, word):
    """Establish checked zero command state without assuming a readback reset."""
    await agent.inter_edge(IDLE_INPUTS, expected=_outputs(saved, req, word, IDLE_INPUTS)[1])
    cleared = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, word)
    await agent.set_reset(True, expected=cleared)
    await agent.cycle(IDLE_INPUTS, before=cleared, after=cleared)
    await agent.inter_edge(IDLE_INPUTS, expected=cleared)
    await agent.set_reset(False, expected=cleared)
    return IDLE_COMMAND, 0, word


@pytest.mark.scenario("SC-SELECT-KNOWN")
async def test_select_array_domain_and_command_history(l2_slice2_pipeline_env):
    """Cross every array/all/req with a freshly established old route."""
    saved, req, word = IDLE_COMMAND, 0, None
    histories = (
        None,
        replace(IDLE_COMMAND, array=0x35, req=1, writeen=1),
        replace(IDLE_COMMAND, array=0x46, req=1, readen=1),
        replace(IDLE_COMMAND, array=0x7F, all=1, writeen=1, readen=1),
    )
    mid_command = _inputs(replace(IDLE_COMMAND, array=0x47, readen=1))
    async with l2_slice2_pipeline_env as agent:
        for history in histories:
            for code in range(128):
                for all_bit in (0, 1):
                    for request in (0, 1):
                        if history is None:
                            saved, req, word = await _empty_history(agent, saved, req, word)
                        else:
                            saved, req, word = await _cycle(
                                agent, saved, req, word, _inputs(history),
                            )
                        command = replace(
                            IDLE_COMMAND, array=code, all=all_bit, req=request,
                            writeen=(code >> 1) & 1, readen=code & 1,
                        )
                        inputs = _inputs(command, ack1=(code + all_bit + request) & 1)
                        saved, req, word = await _cycle(agent, saved, req, word, inputs)

            if history is None:
                saved, req, word = await _empty_history(agent, saved, req, word)
            else:
                saved, req, word = await _cycle(agent, saved, req, word, _inputs(history))
            await agent.inter_edge(
                mid_command, expected=_outputs(saved, req, word, mid_command)[1],
            )
        agent.finish()


@pytest.mark.scenario("SC-PAYLOAD-KNOWN")
async def test_payload_activity_enables_and_lane_widths(l2_slice2_pipeline_env):
    """Exercise both widths, qualification, full-tuple updates and holds."""
    saved, req, word = IDLE_COMMAND, 0, None
    vectors = (
        (0, 0, 0, 0), (0x1FFF, 0x1FFF, 0xFF, (1 << 148) - 1),
        (0x03FF, 0x0400, 0x01, 1 << 0), (0x0400, 0x03FF, 0x80, 1 << 136),
        (0x1FFF, 0, 0x81, 1 << 137), (0, 0x1FFF, 0xFF, 1 << 147),
        (0x1401, 0x0BFE, 0x81, A0), (0x1BFF, 0x1002, 0x80, B0),
    )
    async with l2_slice2_pipeline_env as agent:
        for n, (addr, addr_rd, be, data) in enumerate(vectors):
            for array, all_bit in ((0x35, 0), (0x3F, 0), (0x7F, 1)):
                for writeen, readen in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    command = ParentCommand(
                        array, all_bit, 1, writeen, be, addr, data,
                        readen, addr_rd,
                    )
                    inputs = _inputs(command, ack0=n & 1, ack1=(n + 1) & 1)
                    saved, req, word = await _cycle(agent, saved, req, word, inputs)
        # Restore an anchor before each bit flip to isolate the sampled difference.
        changes = (
            ("addr", 1 << 10), ("addr", 1),
            ("addr_rd", 1 << 10), ("addr_rd", 1),
            ("be", 0x80), ("be", 1),
            *(("indata", 1 << bit) for bit in (0, 136, 137, 147)),
        )
        for array, all_bit in ((0x35, 0), (0x3F, 0), (0x7F, 1)):
            anchor = ParentCommand(array, all_bit, 1, 1, 0x81, 0x1401, A0, 0, 0x0BFE)
            baseline = _inputs(anchor)
            for field, bit in changes:
                saved, req, word = await _cycle(agent, saved, req, word, baseline)
                changed = _inputs(replace(anchor, **{field: getattr(anchor, field) ^ bit}))
                await agent.inter_edge(changed, expected=_outputs(saved, req, word, changed)[1])
                saved, req, word = await _cycle(agent, saved, req, word, changed)

        # Check payload hold with a different input tuple during route switches.
        for array, all_bit in ((0x35, 0), (0x3F, 0), (0x7F, 1)):
            switch = _inputs(ParentCommand(array, all_bit, 1, 0, 0x80, 0x1BFF, B0, 0, 0x1002))
            saved, req, word = await _cycle(agent, saved, req, word, switch)
        for writeen, readen in ((0, 0), (0, 1), (1, 0), (1, 1)):
            miss = _inputs(ParentCommand(0x47, 0, 1, writeen, 0x55, 7, 0x12345, readen, 9))
            saved, req, word = await _cycle(agent, saved, req, word, miss)
        agent.finish()


@pytest.mark.scenario("SC-ACK-KNOWN")
async def test_ack_sampled_request_across_command_histories(l2_slice2_pipeline_env):
    """Check the stable truth table, sampled withdrawal and bounded waits."""
    saved, req, word = IDLE_COMMAND, 0, None
    async with l2_slice2_pipeline_env as agent:
        saved, req, word = await _empty_history(agent, saved, req, word)
        for history in (0x00, 0x35, 0x3F, 0x7F):
            if history:
                command = replace(IDLE_COMMAND, array=history, all=int(history == 0x7F),
                                  req=1, writeen=1)
                saved, req, word = await _cycle(agent, saved, req, word, _inputs(command))
            for sampled_req in (0, 1):
                # A nonmatching command samples req without altering propagation.
                miss = replace(IDLE_COMMAND, array=0x47, req=sampled_req)
                saved, req, word = await _cycle(agent, saved, req, word, _inputs(miss))
                for ack0, ack1 in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0)):
                    levels = _inputs(miss, ack0=ack0, ack1=ack1)
                    await agent.inter_edge(
                        levels, expected=_outputs(saved, req, word, levels)[1],
                    )

            # Keep the same child ACK high through all three withdrawal windows.
            asserted = _inputs(miss, ack1=1)
            await agent.inter_edge(asserted, expected=_outputs(saved, req, word, asserted)[1])
            withdrawn = replace(asserted, parent=replace(miss, req=0))
            await agent.inter_edge(withdrawn, expected=_outputs(saved, req, word, withdrawn)[1])
            saved, req, word = await _cycle(agent, saved, req, word, withdrawn)

        anchor = _inputs(ParentCommand(0x35, 0, 1, 1, 0x81, 0x1401, A0, 0, 0x0BFE), ack0=1)
        # The second route0 edge fixes known old-route readback at R0 before waiting.
        for _ in range(2):
            saved, req, word = await _cycle(agent, saved, req, word, anchor)
        switch = _inputs(
            ParentCommand(0x3F, 0, 1, 1, 0x80, 0x1BFF, B0, 0, 0x1002),
            data0=R0_NEXT, data1=R1_NEXT,
        )
        saved, req, word = await _cycle(agent, saved, req, word, switch)
        resumed = replace(switch, child1=ChildResponse(1, R1_NEXT))
        await agent.inter_edge(resumed, expected=_outputs(saved, req, word, resumed)[1])

        # Three checked dual-low rising edges, followed by a stable ACK boundary.
        for _ in range(3):
            saved, req, word = await _cycle(agent, saved, req, word, switch)
        await agent.inter_edge(resumed, expected=_outputs(saved, req, word, resumed)[1])
        agent.finish()


@pytest.mark.scenario("SC-RETURN-KNOWN")
async def test_return_old_selection_and_new_command_cross(l2_slice2_pipeline_env):
    """Separate old readback selection from new propagation, ACK and enables."""
    saved, req, word = IDLE_COMMAND, 0, None
    async with l2_slice2_pipeline_env as agent:
        saved, req, word = await _empty_history(agent, saved, req, word)
        old_commands = (
            (0x7F, 1), (0x35, 0), (0x3F, 0), (0x35, 1), (0x3F, 1),
        )
        new_commands = (
            (0x47, 1), (0x3E, 0), (0x46, 0), (0x3E, 1), (0x46, 1),
        )
        for old_array, old_all in old_commands:
            old = _inputs(replace(IDLE_COMMAND, array=old_array, all=old_all, req=1))
            for new_array, new_all in new_commands:
                saved, req, word = await _cycle(agent, saved, req, word, old)
                new = _inputs(
                    replace(IDLE_COMMAND, array=new_array, all=new_all, req=1),
                    data0=R0_NEXT, data1=R1_NEXT,
                )
                saved, req, word = await _cycle(agent, saved, req, word, new)
            if old_array != 0x7F:
                saved, req, word = await _cycle(agent, saved, req, word, old)
                read = _inputs(replace(old.parent, readen=1), ack1=1,
                               data0=R0_NEXT, data1=R1_NEXT)
                saved, req, word = await _cycle(agent, saved, req, word, read)

        route0 = _inputs(replace(IDLE_COMMAND, array=0x35, req=1))
        for array, all_bit in ((0x7F, 1), (0x35, 0), (0x3F, 0)):
            saved, req, word = await _cycle(agent, saved, req, word, route0)
            current = _inputs(replace(IDLE_COMMAND, array=array, all=all_bit, req=1))
            saved, req, word = await _cycle(agent, saved, req, word, current)
            # The held R0 differs from every would-be value (zero, R0', R1').
            changed = _inputs(current.parent, data0=R0_NEXT, data1=R1_NEXT)
            await agent.inter_edge(changed, expected=_outputs(saved, req, word, changed)[1])
            miss = replace(changed, parent=replace(IDLE_COMMAND, array=0x47))
            saved, req, word = await _cycle(agent, saved, req, word, miss)
        agent.finish()


@pytest.mark.scenario("SC-RETURN-KNOWN")
async def test_native_feedback_word_rails_by_selected_lane(l2_slice2_pipeline_env, record_property):
    """Check every feedback bit and reject unselected data in a broadcast."""
    lane0_ones = (1 << 148) - 1
    lane1_ones = (1 << 137) - 1
    # Fixed input/expected rows: vary the children independently while both
    # receive the command. Lane 1 can never set the parent's top eleven bits.
    cases = (
        (0x35, ((lane0_ones, 0, lane0_ones), (0, lane1_ones, 0), (0, 0, 0))),
        (0x3F, ((lane0_ones, 0, 0), (0, lane1_ones, lane1_ones), (0, 0, 0))),
    )
    previous = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    checked = []
    async with l2_slice2_pipeline_env as agent:
        for array, rails in cases:
            command = replace(IDLE_COMMAND, array=array, req=1, all=1, writeen=1, readen=1)
            anchor = _inputs(command, data0=0, data1=0)
            # This edge uses the old route with zero data; it establishes the
            # selected array for the following observations.
            broadcast = Outputs(command, command, 0, 0)
            await agent.cycle(anchor, before=previous, after=broadcast)
            previous = broadcast
            for data0, data1, expected_word in rails:
                inputs = _inputs(command, data0=data0, data1=data1)
                current = replace(broadcast, outdata=expected_word)
                pre, post = await agent.cycle(inputs, before=previous, after=current)
                checked.append((array, pre.timestamp >> 32, post.timestamp >> 32, post.outputs.outdata))
                previous = current
        agent.finish()
    record_property("checked_feedback_words", tuple(checked))


@pytest.mark.scenario("SC-RESET-KNOWN")
@pytest.mark.parametrize("reset_edge_active", [False, True], ids=["inactive-edge", "active-edge"])
async def test_reset_from_known_zero_return(l2_slice2_pipeline_env, reset_edge_active):
    """Check asynchronous command clear and independently sampled readback reset."""
    saved, req, word = IDLE_COMMAND, 0, None
    async with l2_slice2_pipeline_env as agent:
        setup = _inputs(replace(IDLE_COMMAND, array=0x35, req=1, writeen=1),
                        1, R0, 1, R1)
        saved, req, word = await _cycle(agent, saved, req, word, setup)
        broadcast = _inputs(replace(IDLE_COMMAND, array=0x7F, all=1, req=1,
                                    writeen=1, readen=1, addr=0x1401,
                                    addr_rd=0x0BFE, be=0x81, indata=A0),
                            1, 0, 1, R1)
        saved, req, word = await _cycle(agent, saved, req, word, broadcast)
        await agent.inter_edge(broadcast, expected=_outputs(saved, req, word, broadcast)[1])
        cleared = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, word)
        await agent.set_reset(True, expected=cleared)
        reset_command = (
            replace(IDLE_COMMAND, array=0x7F, all=1, req=0)
            if reset_edge_active else replace(IDLE_COMMAND, array=0x47, req=0)
        )
        held_reset = _inputs(reset_command)
        after_edge = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, 0 if reset_edge_active else word)
        await agent.cycle(held_reset, before=cleared, after=after_edge)
        await agent.set_reset(False, expected=after_edge)
        recovery = _inputs(replace(IDLE_COMMAND, array=0x3F, req=1, writeen=1),
                           0, R0, 0, R1)
        pre_out = after_edge
        post_out = Outputs(
            replace(IDLE_COMMAND, req=1),
            ParentCommand(0x3F, 0, 1, 1, 0, 0, 0, 0, 0),
            0, after_edge.outdata,
        )
        await agent.cycle(recovery, before=pre_out, after=post_out)
        next_inputs = _inputs(recovery.parent, 0, R0, 0, R1_NEXT)
        next_out = replace(post_out, outdata=R1_NEXT & ((1 << 137) - 1))
        await agent.cycle(next_inputs, before=post_out, after=next_out)
        agent.finish()
