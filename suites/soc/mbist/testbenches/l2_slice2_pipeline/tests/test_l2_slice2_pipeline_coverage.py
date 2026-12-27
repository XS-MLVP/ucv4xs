"""Exhaustive known-value coverage scenarios for the L2Slice_2 leaf.

The expected values come from ``ReferenceModel`` and the explicit verification
contract.  The native DUT is only observed through ``L2SliceAgent``; no live
DUT output is used to form an expectation.
"""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import ChildResponse, IDLE_COMMAND, Inputs


def _command(**changes):
    return replace(IDLE_COMMAND, **changes)


def _inputs(command, *, ack0=0, ack1=0, data0=0, data1=0):
    return Inputs(command, ChildResponse(ack0, data0), ChildResponse(ack1, data1))


async def _cycle(agent, model, inputs, *, reset=0):
    before = model.outputs(inputs, reset=reset)
    next_model, after = model.step(inputs, reset=reset)
    await agent.cycle(inputs, before=before, after=after)
    return next_model


async def _mid(agent, model, inputs, *, reset=0):
    return await agent.inter_edge(
        inputs,
        expected=model.outputs(inputs, reset=reset),
    )


async def _bootstrap_known(agent, l2_slice2_pipeline_leaf_model):
    """Establish known command, payload, request, and readback history."""
    model = l2_slice2_pipeline_leaf_model.after_reset()
    first = _inputs(
        _command(
            array=0x35,
            req=1,
            writeen=1,
            be=0x81,
            addr=0x1401,
            addr_rd=0x0BFE,
            indata=(1 << 147) | (1 << 136) | 5,
        ),
        data0=0x101,
        data1=0x202,
    )
    model = await _cycle(agent, model, first)
    second = _inputs(
        _command(
            array=0x3F,
            req=1,
            readen=1,
            be=0x80,
            addr=0x1BFF,
            addr_rd=0x1002,
            indata=(1 << 137) | 2,
        ),
        data0=0x303,
        data1=0x404,
    )
    model = await _cycle(agent, model, second)
    return model


async def _reset_to_empty(agent, model, inputs):
    """Assert and release reset while keeping the known readback history."""
    await _mid(agent, model, inputs)
    cleared = model.reset_asserted()
    await agent.set_reset(True, expected=cleared.outputs(inputs, reset=1))
    await _mid(agent, cleared, inputs, reset=1)
    await agent.set_reset(False, expected=cleared.outputs(inputs, reset=0))
    return cleared


def _route_command(route):
    if route == "route0":
        return _command(array=0x35, req=1)
    if route == "route1":
        return _command(array=0x3F, req=1)
    if route == "broadcast":
        return _command(all=1, req=0)
    return IDLE_COMMAND


def _current_input(array, all_bit, req_bit):
    return _inputs(
        _command(array=array, all=all_bit, req=req_bit),
        data0=0x11,
        data1=0x22,
    )


@pytest.mark.api
@pytest.mark.scenario("SC-SELECT-KNOWN")
async def test_select_exhaustive_array_all_req_old_route(l2_slice2_pipeline_env, l2_slice2_pipeline_leaf_model):
    """Cover every array x all x req x prior-route selection cell."""
    async with l2_slice2_pipeline_env as agent:
        model = await _bootstrap_known(agent, l2_slice2_pipeline_leaf_model)

        for old_route in ("route0", "route1", "broadcast"):
            setup = _inputs(_route_command(old_route), data0=0x11, data1=0x22)
            for array in range(1 << 7):
                for all_bit in (0, 1):
                    for req_bit in (0, 1):
                        model = await _cycle(agent, model, setup)
                        model = await _cycle(
                            agent,
                            model,
                            _current_input(array, all_bit, req_bit),
                        )

        # Old route is empty only after reset.  Keep it empty for inactive
        # combinations, and reset before every active combination.
        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
        for array in range(1 << 7):
            model = await _cycle(agent, model, _current_input(array, 0, 0))

        for array in range(1 << 7):
            if not 0x35 <= array <= 0x46:
                model = await _cycle(agent, model, _current_input(array, 0, 1))

        for array in range(1 << 7):
            for all_bit, req_bit in ((0, 1), (1, 0), (1, 1)):
                if all_bit == 0 and not 0x35 <= array <= 0x46:
                    continue
                model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
                model = await _cycle(
                    agent,
                    model,
                    _current_input(array, all_bit, req_bit),
                )

        receipt = agent.finish()

    assert receipt.checked_windows > 0


def _payload_command(route, *, writeen=1, readen=0, all_req=None):
    if route == "route0":
        return _command(
            array=0x35,
            all=0,
            req=1,
            writeen=writeen,
            readen=readen,
            be=0x81,
            addr=0x1401,
            addr_rd=0x0BFE,
            indata=(1 << 147) | (1 << 136) | 5,
        )
    if route == "route1":
        return _command(
            array=0x3F,
            all=0,
            req=1,
            writeen=writeen,
            readen=readen,
            be=0x80,
            addr=0x1BFF,
            addr_rd=0x1002,
            indata=(1 << 137) | 2,
        )
    if route == "broadcast":
        all_bit, req_bit = (1, 0) if all_req is None else all_req
        return _command(
            array=0x00,
            all=all_bit,
            req=req_bit,
            writeen=writeen,
            readen=readen,
            be=0x81,
            addr=0x1401,
            addr_rd=0x0BFE,
            indata=(1 << 147) | (1 << 136) | 5,
        )
    return IDLE_COMMAND


@pytest.mark.api
@pytest.mark.scenario("SC-PAYLOAD-KNOWN", "SC-SELECT-KNOWN")
async def test_payload_activity_route_and_mid_changes(l2_slice2_pipeline_env, l2_slice2_pipeline_leaf_model):
    """Cover payload gating, route changes, ACK cross products, and MID changes."""
    async with l2_slice2_pipeline_env as agent:
        model = await _bootstrap_known(agent, l2_slice2_pipeline_leaf_model)

        # Complete all four all/req modes and all enable pairs.  Vary child ACK
        # independently so select and payload ACK-state bins are also exercised.
        modes = (
            ("all0_req0", 0x00, 0, 0),
            ("all0_req1", 0x35, 0, 1),
            ("all1_req0", 0x00, 1, 0),
            ("all1_req1", 0x00, 1, 1),
        )
        for mode_index, (_, array, all_bit, req_bit) in enumerate(modes):
            for pair_index, (writeen, readen) in enumerate(
                ((0, 0), (0, 1), (1, 0), (1, 1))
            ):
                ack0 = (mode_index + pair_index) & 1
                inputs = _inputs(
                    _command(
                        array=array,
                        all=all_bit,
                        req=req_bit,
                        writeen=writeen,
                        readen=readen,
                        be=0x81,
                        addr=0x1401,
                        addr_rd=0x0BFE,
                        indata=(1 << 147) | (1 << 136) | 5,
                    ),
                    ack0=ack0,
                    ack1=0,
                    data0=0x11,
                    data1=0x22,
                )
                model = await _cycle(agent, model, inputs)

        # Route-specific update/ACK cells.
        for route in ("route0", "route1", "broadcast"):
            for ack_state in ("dual_low", "any_high"):
                ack0 = 1 if ack_state == "any_high" else 0
                model = await _cycle(
                    agent,
                    model,
                    _inputs(
                        _payload_command(route, writeen=1),
                        ack0=ack0,
                        ack1=0,
                        data0=0x11,
                        data1=0x22,
                    ),
                )

        # Explicit all=1/req=0 hold and update cells.
        model = await _cycle(
            agent,
            model,
            _inputs(
                _payload_command("broadcast", writeen=0, readen=0),
                data0=0x11,
                data1=0x22,
            ),
        )
        model = await _cycle(
            agent,
            model,
            _inputs(
                _payload_command("broadcast", writeen=1),
                data0=0x11,
                data1=0x22,
            ),
        )

        # Route switches with enables low: route0->route1, route1->broadcast,
        # broadcast->route0.  The saved payload remains nonzero.
        for route in ("route1", "broadcast", "route0"):
            model = await _cycle(
                agent,
                model,
                _inputs(
                    _payload_command(route, writeen=0, readen=0),
                    data0=0x11,
                    data1=0x22,
                ),
            )

        # One-field MID payload changes, with no clock edge and no output change.
        current = _inputs(
            _payload_command("route0", writeen=0, readen=0),
            data0=0x11,
            data1=0x22,
        )
        for field, value in (
            ("addr", 0x1402),
            ("addr_rd", 0x0BFF),
            ("be", 0x80),
            ("indata", (1 << 147) | (1 << 136) | 6),
        ):
            parent = replace(current.parent, **{field: value})
            current = replace(current, parent=parent)
            await _mid(agent, model, current)

        receipt = agent.finish()

    assert receipt.checked_windows > 0


def _vector_inputs(
    route,
    *,
    addr,
    addr_rd,
    be,
    data,
    writeen=1,
    readen=0,
    ack0=0,
    ack1=0,
):
    return _inputs(
        _command(
            array=0x35 if route == "route0" else 0x3F if route == "route1" else 0x00,
            all=1 if route == "broadcast" else 0,
            req=0 if route == "broadcast" else 1,
            writeen=writeen,
            readen=readen,
            be=be,
            addr=addr,
            addr_rd=addr_rd,
            indata=data,
        ),
        ack0=ack0,
        ack1=ack1,
        data0=0x11,
        data1=0x22,
    )


@pytest.mark.api
@pytest.mark.scenario("SC-PAYLOAD-KNOWN")
async def test_payload_address_mask_and_data_vectors(l2_slice2_pipeline_env, l2_slice2_pipeline_leaf_model):
    """Cover every route-specific address, mask, data, and change bin."""
    async with l2_slice2_pipeline_env as agent:
        model = await _bootstrap_known(agent, l2_slice2_pipeline_leaf_model)

        for route in ("route0", "route1", "broadcast"):
            # Exact address vectors for both independent address fields.
            for address in (0x0000, 0x1FFF, 0x03FF, 0x0400):
                model = await _cycle(
                    agent,
                    model,
                    _vector_inputs(
                        route,
                        addr=address,
                        addr_rd=address,
                        be=0x00,
                        data=0,
                    ),
                )

            # One-field address changes: high-only then low-only for each
            # address field, with the other field held stable.
            address_sequence = (
                (0x0000, 0x0000),
                (0x0400, 0x0000),
                (0x0401, 0x0000),
                (0x0401, 0x0400),
                (0x0401, 0x0401),
            )
            for addr, addr_rd in address_sequence:
                model = await _cycle(
                    agent,
                    model,
                    _vector_inputs(
                        route,
                        addr=addr,
                        addr_rd=addr_rd,
                        be=0x00,
                        data=0,
                    ),
                )

            # Mask vectors with the address and data fields held stable.
            for be in (0x00, 0x01, 0x80, 0x81, 0xFF):
                model = await _cycle(
                    agent,
                    model,
                    _vector_inputs(
                        route,
                        addr=0x0401,
                        addr_rd=0x0401,
                        be=be,
                        data=0,
                    ),
                )

            # Data vectors: exact zero/all-ones plus each single-bit delta.
            model = await _cycle(
                agent,
                model,
                _vector_inputs(
                    route,
                    addr=0x0401,
                    addr_rd=0x0401,
                    be=0x00,
                    data=0,
                ),
            )
            for bit in (0, 136, 137, 147):
                model = await _cycle(
                    agent,
                    model,
                    _vector_inputs(
                        route,
                        addr=0x0401,
                        addr_rd=0x0401,
                        be=0x00,
                        data=1 << bit,
                    ),
                )
                model = await _cycle(
                    agent,
                    model,
                    _vector_inputs(
                        route,
                        addr=0x0401,
                        addr_rd=0x0401,
                        be=0x00,
                        data=0,
                    ),
                )
            model = await _cycle(
                agent,
                model,
                _vector_inputs(
                    route,
                    addr=0x0401,
                    addr_rd=0x0401,
                    be=0x00,
                    data=(1 << 148) - 1,
                ),
            )
            model = await _cycle(
                agent,
                model,
                _vector_inputs(
                    route,
                    addr=0x0401,
                    addr_rd=0x0401,
                    be=0x00,
                    data=0,
                ),
            )

        # An inactive post after reset keeps the empty route while payload
        # history is known, completing hold_route's empty cell.
        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
        model = await _cycle(
            agent,
            model,
            _inputs(IDLE_COMMAND, data0=0x11, data1=0x22),
        )

        receipt = agent.finish()

    assert receipt.checked_windows > 0


def _ack_inputs(route, *, q, ack_pair, data0=0x11, data1=0x22):
    ack0, ack1 = ack_pair
    if route == "route0":
        command = _command(array=0x35, all=0, req=q, readen=1)
    elif route == "route1":
        command = _command(array=0x3F, all=0, req=q, readen=1)
    elif route == "broadcast":
        command = _command(array=0x00, all=1, req=q, readen=1)
    else:
        command = _command(array=0x00, all=0, req=q)
    return _inputs(command, ack0=ack0, ack1=ack1, data0=data0, data1=data1)


@pytest.mark.api
@pytest.mark.scenario("SC-ACK-KNOWN")
async def test_ack_sampled_q_route_ack_cross_and_waits(l2_slice2_pipeline_env, l2_slice2_pipeline_leaf_model):
    """Cover q x ACK x route, MID transitions, withdrawal, and wait lengths."""
    async with l2_slice2_pipeline_env as agent:
        model = await _bootstrap_known(agent, l2_slice2_pipeline_leaf_model)

        ack_pairs = ((0, 0), (1, 0), (0, 1), (1, 1))
        for route in ("route0", "route1", "broadcast"):
            for q in (0, 1):
                for ack_pair in ack_pairs:
                    if route == "broadcast":
                        setup = _ack_inputs(route, q=1, ack_pair=(0, 0))
                    else:
                        setup = _ack_inputs(route, q=1, ack_pair=(0, 0))
                    model = await _cycle(agent, model, setup)
                    if q == 0 and route != "broadcast":
                        # A non-active edge preserves the prior route while
                        # sampling q=0.
                        current = _inputs(
                            _command(array=0x00, all=0, req=0),
                            ack0=ack_pair[0],
                            ack1=ack_pair[1],
                            data0=0x11,
                            data1=0x22,
                        )
                    else:
                        current = _ack_inputs(route, q=q, ack_pair=ack_pair)
                    model = await _cycle(agent, model, current)

        # Empty route is stable after reset even though q changes on every
        # inactive edge.
        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
        for q in (0, 1):
            for ack_pair in ack_pairs:
                model = await _cycle(
                    agent,
                    model,
                    _ack_inputs("empty", q=q, ack_pair=ack_pair),
                )

        # q=1 MID ACK transitions 00 -> 10 -> 11 -> 01 -> 00.
        route0 = _ack_inputs("route0", q=1, ack_pair=(0, 0))
        model = await _cycle(agent, model, route0)
        for ack_pair in ((1, 0), (1, 1), (0, 1), (0, 0)):
            await _mid(agent, model, _ack_inputs("route0", q=1, ack_pair=ack_pair))

        # Withdraw req between edges while q=1 and one child ACK is high; the
        # next sampled edge must still expose the old q for the withdrawal bin.
        model = await _cycle(
            agent,
            model,
            _ack_inputs("route0", q=1, ack_pair=(1, 0)),
        )
        await _mid(
            agent,
            model,
            _ack_inputs("route0", q=0, ack_pair=(1, 0)),
        )
        model = await _cycle(
            agent,
            model,
            _ack_inputs("route0", q=0, ack_pair=(1, 0)),
        )

        # One-edge and three-edge dual-low waits, each followed by ACK high.
        model = await _cycle(agent, model, _ack_inputs("route0", q=1, ack_pair=(0, 0)))
        model = await _cycle(agent, model, _ack_inputs("route0", q=1, ack_pair=(1, 0)))
        model = await _cycle(agent, model, _ack_inputs("route0", q=1, ack_pair=(0, 0)))
        model = await _cycle(agent, model, _ack_inputs("route0", q=1, ack_pair=(0, 0)))
        model = await _cycle(agent, model, _ack_inputs("route0", q=1, ack_pair=(0, 0)))
        model = await _cycle(agent, model, _ack_inputs("route0", q=1, ack_pair=(1, 0)))

        # Same-edge command/payload/return change while q=1 and ACK is low.
        setup = _inputs(
            _command(
                array=0x35,
                all=0,
                req=1,
                writeen=1,
                be=0x81,
                addr=0x1401,
                addr_rd=0x0BFE,
                indata=(1 << 147) | (1 << 136) | 5,
            ),
            ack0=0,
            ack1=0,
            data0=0x101,
            data1=0x202,
        )
        model = await _cycle(agent, model, setup)
        current = _inputs(
            _command(
                array=0x3F,
                all=0,
                req=1,
                writeen=1,
                be=0x80,
                addr=0x1BFF,
                addr_rd=0x1002,
                indata=(1 << 137) | 2,
            ),
            ack0=0,
            ack1=0,
            data0=0x303,
            data1=0x404,
        )
        model = await _cycle(agent, model, current)

        receipt = agent.finish()

    assert receipt.checked_windows > 0


def _return_command(route, *, all_bit=0, req_bit=1, readen=0, writeen=0):
    if route == "route0":
        array = 0x35
    elif route == "route1":
        array = 0x3F
    else:
        array = 0x00
    return _command(
        array=array,
        all=all_bit,
        req=req_bit,
        writeen=writeen,
        readen=readen,
    )


def _return_inputs(command, *, data0, data1, ack0=0, ack1=0):
    return _inputs(command, ack0=ack0, ack1=ack1, data0=data0, data1=data1)


async def _prepare_readback(agent, model, route, *, data0, data1):
    command = _return_command(route)
    for _ in range(2):
        model = await _cycle(
            agent,
            model,
            _return_inputs(command, data0=data0, data1=data1),
        )
    return model


@pytest.mark.api
@pytest.mark.scenario("SC-RETURN-KNOWN")
async def test_return_selection_hold_broadcast_and_transition(l2_slice2_pipeline_env, l2_slice2_pipeline_leaf_model):
    """Cover old/new selection, hold phases, broadcast, and return guards."""
    async with l2_slice2_pipeline_env as agent:
        model = await _bootstrap_known(agent, l2_slice2_pipeline_leaf_model)

        # Every reachable old/new selection and all bit combination.
        for old in ("empty", "route0", "route1"):
            for all_bit in (0, 1):
                for new in ("empty", "route0", "route1"):
                    if all_bit == 0 and new == "empty":
                        continue
                    if old == "empty":
                        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
                    else:
                        model = await _prepare_readback(
                            agent,
                            model,
                            old,
                            data0=0x101,
                            data1=0x202,
                        )
                    current = _return_command(
                        new,
                        all_bit=all_bit,
                        req_bit=0 if all_bit else 1,
                    )
                    model = await _cycle(
                        agent,
                        model,
                        _return_inputs(
                            current,
                            data0=0x303,
                            data1=0x404,
                        ),
                    )

        # POST and MID hold bins for route0, route1, and empty.  Establish a
        # distinguishable held word, then change the child data without an edge.
        for route in ("route0", "route1"):
            model = await _prepare_readback(
                agent,
                model,
                route,
                data0=0x101,
                data1=0x202,
            )
            model = await _cycle(
                agent,
                model,
                _return_inputs(
                    IDLE_COMMAND,
                    data0=0x303,
                    data1=0x404,
                ),
            )
            model = await _prepare_readback(
                agent,
                model,
                route,
                data0=0x101,
                data1=0x202,
            )
            await _mid(
                agent,
                model,
                _return_inputs(
                    IDLE_COMMAND,
                    data0=0x303,
                    data1=0x404,
                ),
            )

        # Empty-route hold uses a preserved nonzero readback across reset.
        model = await _prepare_readback(
            agent,
            model,
            "route0",
            data0=0x101,
            data1=0x202,
        )
        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
        )
        await _mid(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x505, data1=0x606),
        )

        # Broadcast command followed by an active edge exposes the old lane
        # selected by lane1's sampled array, without OR-ing the two words.
        for old, array in (("empty", 0x00), ("route0", 0x35), ("route1", 0x3F)):
            broadcast = _return_command(
                "broadcast",
                all_bit=1,
                req_bit=0,
            )
            broadcast = replace(broadcast, array=array)
            model = await _cycle(
                agent,
                model,
                _return_inputs(broadcast, data0=0x101, data1=0x202),
            )
            model = await _cycle(
                agent,
                model,
                _return_inputs(
                    _return_command("route0"),
                    data0=0x303,
                    data1=0x404,
                ),
            )

        # First active edge after reset while the old route is empty.
        model = await _prepare_readback(
            agent,
            model,
            "route0",
            data0=0x101,
            data1=0x202,
        )
        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("route0"),
                data0=0x303,
                data1=0x404,
            ),
        )

        # Route1 high-11 zero-extension evidence with a distinguishable child0.
        model = await _prepare_readback(
            agent,
            model,
            "route1",
            data0=(1 << 147) | 0x11,
            data1=0x202,
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("route1"),
                data0=(1 << 147) | 0x11,
                data1=0x404,
            ),
        )

        # Dual-low, enables=00 transitions are ungated by command enables.
        for old, new in (
            ("route0", "route1"),
            ("route1", "route0"),
        ):
            model = await _prepare_readback(
                agent,
                model,
                old,
                data0=0x101,
                data1=0x202,
            )
            model = await _cycle(
                agent,
                model,
                _return_inputs(
                    _return_command(new),
                    data0=0x303,
                    data1=0x404,
                ),
            )

        model = await _prepare_readback(
            agent,
            model,
            "route0",
            data0=0x101,
            data1=0x202,
        )
        model = await _reset_to_empty(agent, model, _inputs(IDLE_COMMAND))
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("empty", all_bit=1, req_bit=0),
                data0=0x303,
                data1=0x404,
            ),
        )

        # Readen is not a return gate; a child ACK high still exposes the word.
        for route in ("route0", "route1"):
            model = await _prepare_readback(
                agent,
                model,
                route,
                data0=0x101,
                data1=0x202,
            )
            model = await _cycle(
                agent,
                model,
                _return_inputs(
                    _return_command(route, readen=1),
                    ack0=1,
                    data0=0x303,
                    data1=0x404,
                ),
            )

        receipt = agent.finish()

    assert receipt.checked_windows > 0


async def _assert_reset(agent, model, inputs):
    await _mid(agent, model, inputs)
    cleared = model.reset_asserted()
    await agent.set_reset(True, expected=cleared.outputs(inputs, reset=1))
    return cleared


async def _release_reset(agent, model, inputs):
    await _mid(agent, model, inputs, reset=1)
    await agent.set_reset(False, expected=model.outputs(inputs, reset=0))
    return model


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-KNOWN")
async def test_reset_history_activity_release_and_recovery(l2_slice2_pipeline_env, l2_slice2_pipeline_leaf_model):
    """Cover reset history cross products, assertion, release, and recovery."""
    async with l2_slice2_pipeline_env as agent:
        model = l2_slice2_pipeline_leaf_model.after_reset()

        # Establish known zero readback, then exercise reset=0 hold/active
        # windows and reset=1 hold/active windows with zero readback.
        route0 = _return_command("route0")
        model = await _cycle(
            agent,
            model,
            _return_inputs(route0, data0=0, data1=0x202),
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(route0, data0=0, data1=0x202),
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(route0, data0=0, data1=0x202),
        )

        model = await _assert_reset(agent, model, _return_inputs(route0, data0=0, data1=0x202))
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
            reset=1,
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("empty", all_bit=1, req_bit=0),
                data0=0x303,
                data1=0x404,
            ),
            reset=1,
        )
        model = await _release_reset(
            agent,
            model,
            _return_inputs(route0, data0=0x303, data1=0x404),
        )

        # Recovery after release: first inactive, first active, next active.
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(route0, data0=0x303, data1=0x404),
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("route1"),
                data0=0x505,
                data1=0x606,
            ),
        )

        # Establish nonzero readback and cover reset=0 hold/active nonzero.
        model = await _prepare_readback(
            agent,
            model,
            "route0",
            data0=0x101,
            data1=0x202,
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(route0, data0=0x101, data1=0x202),
        )

        # Live broadcast command with nonzero readback, ack, and payload.
        live_broadcast = _inputs(
            _command(
                array=0x35,
                all=1,
                req=1,
                writeen=1,
                be=0x81,
                addr=0x1401,
                addr_rd=0x0BFE,
                indata=(1 << 147) | (1 << 136) | 5,
            ),
            ack0=1,
            ack1=0,
            data0=0x101,
            data1=0x202,
        )
        model = await _cycle(agent, model, live_broadcast)
        model = await _assert_reset(agent, model, live_broadcast)

        # Reset=1 hold with nonzero history, then release while active so the
        # release-with-activity bin sees nonzero history.
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
            reset=1,
        )
        model = await _release_reset(
            agent,
            model,
            _return_inputs(route0, data0=0x303, data1=0x404),
        )

        # A second reset sequence reaches reset=1 active-nonzero (which
        # changes readback to zero), then hold-zero and active-zero.
        model = await _prepare_readback(
            agent,
            model,
            "route0",
            data0=0x101,
            data1=0x202,
        )
        model = await _cycle(agent, model, live_broadcast)
        model = await _assert_reset(agent, model, live_broadcast)
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("empty", all_bit=1, req_bit=0),
                data0=0x303,
                data1=0x404,
            ),
            reset=1,
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(IDLE_COMMAND, data0=0x303, data1=0x404),
            reset=1,
        )
        model = await _cycle(
            agent,
            model,
            _return_inputs(
                _return_command("empty", all_bit=1, req_bit=0),
                data0=0x303,
                data1=0x404,
            ),
            reset=1,
        )
        model = await _release_reset(
            agent,
            model,
            _return_inputs(route0, data0=0x303, data1=0x404),
        )

        receipt = agent.finish()

    assert receipt.checked_windows > 0
