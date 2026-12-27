"""Known-value and discriminating-rule self-checks for the leaf oracle."""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.model import ORACLE_SCOPE
from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import (
    ChildResponse,
    IDLE_COMMAND,
    IDLE_INPUTS,
    Inputs,
    Outputs,
    ParentCommand,
    TransactionContractError,
)

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

_LANE1_DATA_MASK = (1 << 137) - 1
_R0 = (1 << 147) | (1 << 137) | 0x15
_R1 = (1 << 136) | 0x2A
_R0_NEXT = (1 << 147) | (1 << 137) | 0x2B
_R1_NEXT = (1 << 136) | 0x3C
_A = (1 << 147) | (1 << 136) | 5
_B = (1 << 137) | 2


def _command(**changes) -> ParentCommand:
    return replace(IDLE_COMMAND, **changes)


def _inputs(
    parent: ParentCommand = IDLE_INPUTS.parent,
    *,
    ack0: int = 0,
    ack1: int = 0,
    data0: int = 0,
    data1: int = 0,
) -> Inputs:
    return Inputs(
        parent,
        ChildResponse(ack0, data0),
        ChildResponse(ack1, data1),
    )


def test_window_clock_position_fixed_vectors_and_rejections(
    l2_slice2_pipeline_reference_model,
    record_property,
):
    """Keep the frozen native half-tick contract and reject invalid phases."""
    fixed = (
        ("PRE", 3, (2, 0)),
        ("POST", 4, (2, 1)),
        ("MID", 5, (2, 0)),
        ("ASSERT", 5, (2, 0)),
        ("RELEASE", 5, (2, 0)),
        ("PRE", 5, (3, 0)),
        ("POST", 6, (3, 1)),
    )
    predictions = tuple(
        (phase, tick, l2_slice2_pipeline_reference_model(phase, tick))
        for phase, tick, _ in fixed
    )
    assert predictions == fixed
    record_property("fixed_clock_positions", predictions)

    with pytest.raises(
        AssertionError,
        match="^POST requires a native rising half-tick, got 3$",
    ):
        l2_slice2_pipeline_reference_model("POST", 3)
    with pytest.raises(
        AssertionError,
        match="^PRE requires a native low half-tick, got 4$",
    ):
        l2_slice2_pipeline_reference_model("PRE", 4)
    with pytest.raises(AssertionError, match="Unknown observation phase"):
        l2_slice2_pipeline_reference_model("UNKNOWN", 3)


def test_reference_model_requires_explicit_history_and_keeps_unknown_readback(
    l2_slice2_pipeline_leaf_model,
):
    """After-reset command state is known, while initial readback stays open."""
    model = l2_slice2_pipeline_leaf_model.after_reset()
    zero = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)

    assert model.outputs(IDLE_INPUTS) == zero
    next_model, post = model.step(IDLE_INPUTS)
    assert post == zero
    assert next_model.state.outdata is None

    with pytest.raises(TypeError, match="typed Inputs"):
        model.outputs(object())
    with pytest.raises(TransactionContractError, match="one-bit integer"):
        model.outputs(IDLE_INPUTS, reset=True)
    with pytest.raises(TransactionContractError, match="one-bit integer"):
        model.step(IDLE_INPUTS, reset=2)

    assert ORACLE_SCOPE["basis"].startswith("inferred")
    assert set(ORACLE_SCOPE["open_boundaries"]) == {
        "OPEN-CTRL-01",
        "OPEN-ACK-01",
        "OPEN-DATA-01",
        "OPEN-RESET-01",
        "OPEN-X-01",
        "OPEN-EXEC-01",
    }


def test_all_128_array_codes_follow_selection_and_payload_history(l2_slice2_pipeline_leaf_model):
    """Enumerate the tiny array domain without consulting live DUT values."""
    lane0_codes = frozenset(range(0x35, 0x3F))
    lane1_codes = frozenset(range(0x3F, 0x47))
    active_codes = lane0_codes | lane1_codes
    checked = 0

    for array in range(1 << 7):
        for all_level in (0, 1):
            for req_level in (0, 1):
                parent = _command(
                    array=array,
                    all=all_level,
                    req=req_level,
                    writeen=1,
                    be=0x81,
                    addr=0x1BFF,
                    indata=_B,
                    readen=1,
                    addr_rd=0x1002,
                )
                model, post = l2_slice2_pipeline_leaf_model.after_reset().step(_inputs(parent))
                active = bool(all_level or (req_level and array in active_codes))
                lane0_enabled = bool(all_level or array in lane0_codes)
                lane1_enabled = bool(all_level or array in lane1_codes)

                if active:
                    assert post.child0.array == (
                        array & 0x3F if lane0_enabled else 0
                    )
                    assert post.child0.addr == (0x1BFF & 0x3FF if lane0_enabled else 0)
                    assert post.child0.addr_rd == (0x1002 & 0x3FF if lane0_enabled else 0)
                    assert post.child0.all == all_level
                    assert post.child0.writeen == (1 if lane0_enabled else 0)
                    assert post.child0.readen == (1 if lane0_enabled else 0)
                    assert post.child0.be == 0x81
                    assert post.child0.indata == _B
                    assert post.child1.array == (array if lane1_enabled else 0)
                    assert post.child1.addr == (0x1BFF if lane1_enabled else 0)
                    assert post.child1.addr_rd == (0x1002 if lane1_enabled else 0)
                    assert post.child1.all == all_level
                    assert post.child1.writeen == (1 if lane1_enabled else 0)
                    assert post.child1.readen == (1 if lane1_enabled else 0)
                    assert post.child1.be == 1
                    assert post.child1.indata == _B & _LANE1_DATA_MASK
                    assert post.outdata == 0
                else:
                    assert post.child0.array == 0
                    assert post.child1.array == 0
                    assert post.child0.be == 0
                    assert post.child1.be == 0
                    assert post.child0.indata == 0
                    assert post.child1.indata == 0
                    assert post.child0.addr == 0
                    assert post.child1.addr == 0
                    assert post.child0.addr_rd == 0
                    assert post.child1.addr_rd == 0
                    assert post.outdata is None
                    assert model.state.command.array == 0
                    assert model.state.command.be == 0

                assert post.child0.req == req_level
                assert post.child1.req == req_level
                assert post.ack == 0
                checked += 1

    assert checked == 512


def test_reference_model_select_payload_and_ack_known_samples(l2_slice2_pipeline_leaf_model):
    """Compare fixed broadcast, routed, hold and live-ACK samples."""
    model = l2_slice2_pipeline_leaf_model.after_reset()

    broadcast = _command(
        array=0x35,
        all=1,
        req=0,
        writeen=1,
        be=0x81,
        addr=0x1401,
        indata=_A,
        readen=0,
        addr_rd=0x0BFE,
    )
    model, post0 = model.step(
        _inputs(broadcast, ack0=1, ack1=0, data0=_R0, data1=_R1)
    )
    expected_child0 = _command(
        array=0x35,
        all=1,
        req=0,
        writeen=1,
        be=0x81,
        addr=0x001,
        indata=_A,
        readen=0,
        addr_rd=0x3FE,
    )
    expected_child1 = _command(
        array=0x35,
        all=1,
        req=0,
        writeen=1,
        be=1,
        addr=0x1401,
        indata=_A & _LANE1_DATA_MASK,
        readen=0,
        addr_rd=0x0BFE,
    )
    assert post0 == Outputs(expected_child0, expected_child1, 0, 0)

    route1 = _command(
        array=0x3F,
        all=0,
        req=1,
        writeen=0,
        be=0x80,
        addr=0x1BFF,
        indata=_B,
        readen=1,
        addr_rd=0x1002,
    )
    routed_inputs = _inputs(route1, ack0=1, ack1=0, data0=_R0, data1=_R1)

    # Parent changes and child ACKs are live at MID, but sampled command outputs
    # and readback history do not pass through.
    mid = model.outputs(routed_inputs)
    assert mid == Outputs(expected_child0, expected_child1, 0, 0)

    model, post1 = model.step(routed_inputs)
    expected_route1_child0 = _command(
        array=0,
        all=0,
        req=1,
        writeen=0,
        be=0x80,
        addr=0,
        indata=_B,
        readen=0,
        addr_rd=0,
    )
    expected_route1_child1 = _command(
        array=0x3F,
        all=0,
        req=1,
        writeen=0,
        be=0,
        addr=0x1BFF,
        indata=_B & _LANE1_DATA_MASK,
        readen=1,
        addr_rd=0x1002,
    )
    # The readback source is the pre-edge lane 0 route; an unselected lane 0
    # ACK still contributes to the parent ACK.
    assert post1 == Outputs(expected_route1_child0, expected_route1_child1, 1, _R0)

    no_enable = _command(
        array=0x46,
        all=0,
        req=1,
        writeen=0,
        readen=0,
        be=0xFF,
        addr=0x1FFF,
        indata=(1 << 148) - 1,
        addr_rd=0x1FFF,
    )
    model, post2 = model.step(
        _inputs(no_enable, ack0=0, ack1=0, data0=_R0_NEXT, data1=_R1)
    )
    expected_hold_child0 = replace(expected_route1_child0, array=0, all=0)
    expected_hold_child1 = replace(
        expected_route1_child1,
        array=0x46,
        readen=0,
    )
    assert post2 == Outputs(expected_hold_child0, expected_hold_child1, 0, _R1)

    inactive = _command(
        array=0x34,
        all=0,
        req=0,
        writeen=1,
        readen=1,
        be=0xFF,
        addr=0x1FFF,
        indata=(1 << 148) - 1,
        addr_rd=0x1FFF,
    )
    model, post3 = model.step(
        _inputs(inactive, ack0=1, ack1=1, data0=_R0, data1=_R1_NEXT)
    )
    assert post3 == Outputs(
        replace(expected_hold_child0, req=0),
        replace(expected_hold_child1, req=0),
        0,
        _R1,
    )
    assert model.state.command.be == 0x80
    assert model.state.command.addr == 0x1BFF
    assert model.state.command.indata == _B
    assert model.state.command.addr_rd == 0x1002


def test_reference_model_return_uses_pre_edge_route(l2_slice2_pipeline_leaf_model):
    """Use old route for readback, zero-extend lane 1, and ignore all broadcast."""
    model = l2_slice2_pipeline_leaf_model.after_reset()
    route0 = _command(array=0x35, all=0, req=1)
    model, post0 = model.step(_inputs(route0, data0=_R0, data1=_R1))
    assert post0.outdata == 0

    route1 = _command(array=0x46, all=0, req=1)
    model, post1 = model.step(_inputs(route1, data0=_R0, data1=_R1))
    assert post1.outdata == _R0

    mid = _inputs(_command(array=0x00, all=0, req=0), data0=_R0_NEXT, data1=_R1_NEXT)
    assert model.outputs(mid).outdata == _R0

    empty_broadcast = _command(array=0x00, all=1, req=0)
    model, post2 = model.step(
        _inputs(empty_broadcast, data0=_R0_NEXT, data1=_R1_NEXT)
    )
    # all broadcasts commands but cannot replace the old lane 1 readback source.
    assert post2.child0.array == 0
    assert post2.child1.array == 0
    assert post2.outdata == _R1_NEXT

    model, post3 = model.step(
        _inputs(empty_broadcast, data0=_R0, data1=_R1)
    )
    # The previous sampled route is now empty despite all=1.
    assert post3.outdata == 0

    immutable = _inputs(_command(array=0x35, all=1, req=1), data0=_R0, data1=_R1)
    model, post4 = model.step(immutable)
    assert post4.outdata == 0


def test_reference_model_reset_preserves_then_recovers_readback(l2_slice2_pipeline_leaf_model):
    """Separate asynchronous command clearing from independent readback history."""
    model = l2_slice2_pipeline_leaf_model.after_reset()
    model, _ = model.step(
        _inputs(_command(array=0x35, req=1), data0=_R0, data1=_R1)
    )
    model, post = model.step(
        _inputs(_command(array=0x3F, req=1), data0=_R0, data1=_R1)
    )
    assert post.outdata == _R0

    asserted = model.reset_asserted()
    reset_mid = _inputs(
        _command(array=0x46, all=1, req=1),
        ack0=1,
        ack1=1,
        data0=_R0_NEXT,
        data1=_R1_NEXT,
    )
    assert asserted.outputs(reset_mid, reset=1) == Outputs(
        IDLE_COMMAND,
        IDLE_COMMAND,
        0,
        _R0,
    )

    # An active edge while reset is high sees the already cleared old route,
    # so readback becomes zero even though command writes remain suppressed.
    reset_active = _inputs(
        _command(array=0x46, all=1, req=0),
        ack0=1,
        ack1=1,
        data0=_R0_NEXT,
        data1=_R1_NEXT,
    )
    held_reset, reset_post = asserted.step(reset_active, reset=1)
    assert reset_post == Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, 0)

    released = held_reset.outputs(reset_active, reset=0)
    assert released == Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, 0)

    first_recovery = _command(array=0x3F, all=0, req=1)
    model, first_post = held_reset.step(
        _inputs(first_recovery, data0=_R0, data1=_R1)
    )
    assert first_post.outdata == 0
    assert first_post.child1.array == 0x3F

    second_recovery = _inputs(
        _command(array=0x35, all=0, req=1),
        data0=_R0_NEXT,
        data1=_R1_NEXT,
    )
    model, second_post = model.step(second_recovery)
    assert second_post.outdata == _R1_NEXT
    assert second_post.child0.array == 0x35


def test_reference_model_distinguishes_representative_wrong_rules(l2_slice2_pipeline_leaf_model):
    """Keep paired controls that separate the model from common wrong rules."""
    active_empty = l2_slice2_pipeline_leaf_model.after_reset()
    active_empty, correct_all = active_empty.step(
        _inputs(_command(array=0x00, all=1, req=0, writeen=1, be=0x01))
    )

    # Wrong rule 1: require req before all can activate a broadcast.
    wrong_all_requires_req = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    assert correct_all != wrong_all_requires_req

    # Wrong rule 2: combine child ACKs with AND instead of OR.
    ack_model, _ = l2_slice2_pipeline_leaf_model.after_reset().step(
        _inputs(_command(array=0x35, req=1))
    )
    ack_level = _inputs(_command(array=0x35, req=0), ack0=1, ack1=0)
    correct_ack = ack_model.outputs(ack_level)
    wrong_ack = replace(correct_ack, ack=0)
    assert correct_ack.ack == 1 and correct_ack != wrong_ack

    # Wrong rule 3: gate the readback selection with the current input array.
    route_model, _ = l2_slice2_pipeline_leaf_model.after_reset().step(
        _inputs(_command(array=0x3F, req=1), data0=_R0, data1=_R1)
    )
    switching = _inputs(
        _command(
            array=0x35,
            req=1,
            writeen=1,
            be=0x81,
            addr=0x123,
            indata=_A,
            addr_rd=0x234,
        ),
        data0=_R0,
        data1=_R1,
    )
    route_model, correct_switch = route_model.step(switching)
    wrong_live_route = replace(correct_switch, outdata=_R0)
    assert correct_switch.outdata == _R1 and correct_switch != wrong_live_route

    # Wrong rule 4: let an unpropagated lane retain its raw address.
    wrong_addr = replace(
        correct_switch,
        child1=replace(correct_switch.child1, addr=0x123),
    )
    assert correct_switch.child1.addr == 0
    assert correct_switch != wrong_addr

    # Wrong rule 5: clear readback when reset is asserted.
    preserved = route_model.reset_asserted().outputs(
        _inputs(_command(array=0x35))
    )
    wrong_reset_clear = replace(preserved, outdata=0)
    assert preserved != wrong_reset_clear

    # Wrong rule 6: pollute the reserved high bits of a lane 1 return.
    lane1_model, _ = l2_slice2_pipeline_leaf_model.after_reset().step(
        _inputs(_command(array=0x3F, req=1), data0=_R0, data1=_R1)
    )
    lane1_model, lane1_return = lane1_model.step(
        _inputs(_command(array=0x35, req=1), data0=_R0, data1=_R1)
    )
    polluted = replace(lane1_return, outdata=lane1_return.outdata | (1 << 147))
    assert lane1_return.outdata == _R1
    assert lane1_return != polluted

    # Wrong rule 7: exclude the lower active boundary code 0x35.
    excluded = l2_slice2_pipeline_leaf_model.after_reset()
    excluded, boundary_post = excluded.step(
        _inputs(_command(array=0x35, req=1, writeen=1, be=0x01))
    )
    wrong_boundary = Outputs(
        replace(IDLE_COMMAND, req=1),
        replace(IDLE_COMMAND, req=1),
        0,
        None,
    )
    assert boundary_post.child0.array == 0x35
    assert excluded.state.command.array == 0x35
    assert boundary_post != wrong_boundary


async def test_reference_model_native_positive(l2_slice2_pipeline_leaf_model, l2_slice2_pipeline_env, record_property):
    """Run one fixed model sample through the real native checker path."""
    model = l2_slice2_pipeline_leaf_model.after_reset()
    idle = model.outputs(IDLE_INPUTS)
    request = _inputs(
        _command(
            array=0x35,
            all=1,
            req=1,
            writeen=1,
            be=0x81,
            addr=0x1401,
            indata=_A,
            readen=0,
            addr_rd=0x0BFE,
        ),
        data0=_R0,
        data1=_R1,
    )
    pre = model.outputs(request)
    next_model, post = model.step(request)
    mid_inputs = _inputs(
        _command(array=0x3F, all=0, req=0),
        ack0=1,
        ack1=1,
        data0=_R0_NEXT,
        data1=_R1_NEXT,
    )
    mid = next_model.outputs(mid_inputs)

    async with l2_slice2_pipeline_env as agent:
        idle_frames = await agent.cycle(IDLE_INPUTS, before=idle, after=idle)
        request_frames = await agent.cycle(request, before=pre, after=post)
        mid_frame = await agent.inter_edge(mid_inputs, expected=mid)

    record_property(
        "model_native_positive",
        {
            "idle_edges": tuple(frame.edge for frame in idle_frames),
            "request_edges": tuple(frame.edge for frame in request_frames),
            "mid_ack": mid_frame.outputs.ack,
            "mid_outdata": mid_frame.outputs.outdata,
        },
    )
    assert request_frames[1].outputs == post
    assert mid_frame.outputs.ack == 1


async def test_reference_model_native_single_error_control(
    l2_slice2_pipeline_leaf_model,
    l2_slice2_pipeline_env,
    record_property,
):
    """Require the real checker to reject one wrong ACK model level."""
    idle = l2_slice2_pipeline_leaf_model.after_reset().outputs(IDLE_INPUTS)
    wrong_post = replace(idle, ack=1)
    with pytest.raises(
        AssertionError,
        match=r"mbist_ack: expected 1, actual 0",
    ) as rejection:
        async with l2_slice2_pipeline_env as agent:
            await agent.cycle(IDLE_INPUTS, before=idle, after=wrong_post)
    record_property("rejected_wrong_model_output", str(rejection.value))
