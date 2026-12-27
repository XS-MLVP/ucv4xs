"""Independent model checks and single-defect discriminators.

These tests do not instantiate the native DUT.  They validate the fixed local
port model against scripted input histories and prove that representative
wrong rules produce different answers before those rules are used as DUT
comparison controls.
"""

import pytest

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.model import expectation_from_model, with_sampled_return
from suites.soc.mbist.testbenches.l2_cache_pipeline.env.transactions import Command, Expectation, Feedback, PortsExpected
from suites.soc.mbist.testbenches.l2_cache_pipeline.model import L2CacheModel, array_lane, sampled_return

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

SOURCE = (
    "docs/spec/verification/l2_cache_pipeline.md#"
    "Oracle、采样与完成策略; inferred local port cut"
)

WIDE = (1 << 255) | (1 << 201) | 0xA7
NARROW_1 = (1 << 147) | 0xB9
NARROW_2 = (1 << 147) | 0xC3
NARROW_3 = (1 << 147) | 0xDA
NARROW_4 = (1 << 147) | 0xED
NARROW_MASK = (1 << 148) - 1
PEERS = (
    Feedback(0, WIDE),
    Feedback(0, NARROW_1),
    Feedback(0, NARROW_2),
    Feedback(0, NARROW_3),
    Feedback(0, NARROW_4),
)


def _feedback(*, ack_lane=None):
    return tuple(
        Feedback(int(index == ack_lane), peer.outdata)
        for index, peer in enumerate(PEERS)
    )


def _command(
    array,
    *,
    all=0,
    req=1,
    writeen=0,
    readen=1,
    be=0x1FF,
    addr=0x1ABC,
    indata=(1 << 200) | 0xA5,
    addr_rd=0x123,
):
    return Command(
        array=array,
        all=all,
        req=req,
        writeen=writeen,
        readen=readen,
        be=be,
        addr=addr,
        indata=indata,
        addr_rd=addr_rd,
    )


def _reject(actual, expected, rule):
    with pytest.raises(AssertionError) as mismatch:
        assert actual == expected, rule
    assert rule in str(mismatch.value)
    return str(mismatch.value)


@pytest.mark.parametrize(
    ("previous_lane", "new_lane", "expected"),
    [(0, 1, WIDE), (1, 0, NARROW_1)],
    ids=["0-to-1", "1-to-0"],
)
def test_return_uses_known_old_lane(previous_lane, new_lane, expected):
    actual = sampled_return(previous_lane=previous_lane, feedback=PEERS)
    assert actual == expected
    _reject(PEERS[new_lane].outdata, expected, "new lane must not replace old lane")


@pytest.mark.parametrize(
    ("lane", "expected"),
    [(1, NARROW_1), (2, NARROW_2), (3, NARROW_3), (4, NARROW_4)],
    ids=["lane1", "lane2", "lane3", "lane4"],
)
def test_narrow_return_is_zero_extended(lane, expected):
    actual = sampled_return(previous_lane=lane, feedback=PEERS)
    assert actual == expected
    assert actual >> 148 == 0

    sign_extended = expected | (((1 << 256) - 1) ^ NARROW_MASK)
    stale_high_bits = WIDE & ~NARROW_MASK
    _reject(sign_extended, expected, "148-bit sign extension")
    _reject(stale_high_bits | expected, expected, "stale wide high bits")


def test_wide_return_keeps_bit_255():
    wide_input = (1 << 255) | 0xD2
    peers = (Feedback(0, wide_input), *PEERS[1:])
    actual = sampled_return(previous_lane=0, feedback=peers)
    assert actual == wide_input
    _reject(wide_input & NARROW_MASK, wide_input, "truncation to 148 bits")
    _reject(wide_input & ((1 << 255) - 1), wide_input, "truncation to 255 bits")


def test_capture_eligibility_hold_and_broadcast_history():
    start = L2CacheModel.post_reset(return_data=0x1234)
    first_command = _command(
        0x11,
        req=1,
        readen=1,
        writeen=0,
        be=(1 << 63) | (1 << 8) | 0x5A,
        addr=(1 << 12) | (1 << 9) | 0x123,
        indata=(1 << 255) | (1 << 148) | (1 << 147) | 0x77,
        addr_rd=(1 << 12) | (1 << 8) | 0x45,
    )

    first = start.on_rising_edge(first_command, _feedback())
    captured = first.model
    assert (
        captured.array_reg,
        captured.all_reg,
        captured.req_reg,
        captured.writeen_reg,
        captured.readen_reg,
    ) == (0x11, 0, 1, 0, 1)
    assert captured.be_reg == first_command.be
    assert captured.addr_reg == first_command.addr
    assert captured.indata_reg == first_command.indata
    assert captured.addr_rd_reg == first_command.addr_rd
    assert first.outputs.ack == 0
    assert first.outputs.data == WIDE  # old lane 0, not the same-edge lane 1
    assert first.outputs.lanes[1].array == 0x11
    assert first.outputs.lanes[1].be == first_command.be & 0xFF
    assert first.outputs.lanes[1].indata == first_command.indata & NARROW_MASK
    assert first.outputs.lanes[0].array == 0
    assert first.outputs.lanes[0].addr == 0
    assert first.outputs.lanes[0].req == 1
    assert first.outputs.lanes[0].be == first_command.be
    assert first.outputs.lanes[0].indata == first_command.indata

    hold_command = _command(
        0x11,
        req=0,
        readen=0,
        writeen=1,
        be=0x2AA,
        addr=0x456,
        indata=0xABC,
        addr_rd=0x789,
    )
    hold = captured.on_rising_edge(hold_command, _feedback(ack_lane=4))
    assert hold.model.req_reg == 0
    assert (
        hold.model.array_reg,
        hold.model.all_reg,
        hold.model.writeen_reg,
        hold.model.readen_reg,
    ) == (0x11, 0, 0, 1)
    assert (
        hold.model.be_reg,
        hold.model.addr_reg,
        hold.model.indata_reg,
        hold.model.addr_rd_reg,
    ) == (
        first_command.be,
        first_command.addr,
        first_command.indata,
        first_command.addr_rd,
    )
    assert hold.outputs.ack == 0  # captured req=0 gates the live lane-4 ack
    assert hold.outputs.data == WIDE
    _reject(
        hold.outputs.lanes[0].indata,
        hold_command.indata,
        "ineligible same-edge input must not bypass captured payload",
    )

    miss = hold.model.on_rising_edge(
        _command(0x59, req=1, readen=0, writeen=1),
        _feedback(ack_lane=4),
    )
    assert miss.model.req_reg == 1
    assert miss.model.array_reg == 0x11  # miss updates req only
    assert miss.outputs.ack == 1
    assert miss.outputs.data == WIDE  # A=0 holds return

    broadcast_command = _command(
        0x59, all=1, req=0, readen=0, writeen=1
    )
    broadcast = miss.model.on_rising_edge(
        broadcast_command,
        _feedback(ack_lane=4),
    )
    assert broadcast.model.req_reg == 0
    assert broadcast.model.array_reg == 0x59
    assert broadcast.model.all_reg == 1
    assert broadcast.model.writeen_reg == 1
    assert broadcast.model.readen_reg == 0
    assert broadcast.outputs.ack == 0
    assert broadcast.outputs.data == NARROW_1  # old lane 1, not broadcast sum
    assert all(lane.all == 1 and lane.req == 0 for lane in broadcast.outputs.lanes)
    _reject(
        broadcast.outputs.lanes[0].indata,
        first_command.indata,
        "stale payload must not replace eligible capture",
    )


@pytest.mark.parametrize(
    ("code", "lane"),
    (
        (0x00, 0),
        (0x10, 0),
        (0x11, 1),
        (0x22, 1),
        (0x23, 2),
        (0x34, 2),
        (0x35, 3),
        (0x46, 3),
        (0x47, 4),
        (0x58, 4),
    ),
)
def test_dispatch_endpoints_and_non_selected_fields(code, lane):
    be = (1 << 63) | (1 << 8) | (1 << 7) | 0x5A
    addr = (1 << 12) | (1 << 9) | (1 << 8) | 0x123
    indata = (1 << 255) | (1 << 148) | (1 << 147) | 0x77
    addr_rd = (1 << 12) | (1 << 8) | 0x45
    command = _command(
        code,
        req=1,
        readen=1,
        writeen=0,
        be=be,
        addr=addr,
        indata=indata,
        addr_rd=addr_rd,
    )
    step = L2CacheModel.post_reset(return_data=0).on_rising_edge(
        command, _feedback()
    )
    selected = step.outputs.lanes[lane]
    assert selected.array == code & ((1 << (5, 6, 6, 7, 7)[lane]) - 1)
    assert selected.all == 0
    assert selected.req == 1
    assert selected.writeen == 0
    assert selected.readen == 1
    assert selected.be == be & ((1 << (64, 8, 8, 8, 8)[lane]) - 1)
    assert selected.addr == addr & ((1 << (9, 13, 13, 13, 13)[lane]) - 1)
    assert selected.indata == indata & (
        (1 << (256, 148, 148, 148, 148)[lane]) - 1
    )
    assert selected.addr_rd == addr_rd & (
        (1 << (9, 13, 13, 13, 13)[lane]) - 1
    )

    for index, output in enumerate(step.outputs.lanes):
        if index == lane:
            continue
        assert output.array == 0
        assert output.all == 0
        assert output.req == 1
        assert output.writeen == 0
        assert output.readen == 0
        assert output.addr == 0
        assert output.addr_rd == 0
        assert output.be == be & ((1 << (64, 8, 8, 8, 8)[index]) - 1)
        assert output.indata == indata & (
            (1 << (256, 148, 148, 148, 148)[index]) - 1
        )


def test_dispatch_aliases_broadcast_and_wrong_rule_controls():
    assert array_lane(0x11) == 1
    assert array_lane(0x51) == 4
    _reject(array_lane(0x51), 1, "high array bits must not alias to lane 1")

    be = (1 << 63) | (1 << 8) | (1 << 7) | 0x5A
    addr = (1 << 12) | (1 << 9) | (1 << 8) | 0x123
    indata = (1 << 255) | (1 << 148) | (1 << 147) | 0x77
    addr_rd = (1 << 12) | (1 << 8) | 0x45
    command = _command(
        0x51,
        all=1,
        req=0,
        readen=0,
        writeen=1,
        be=be,
        addr=addr,
        indata=indata,
        addr_rd=addr_rd,
    )
    step = L2CacheModel.post_reset(return_data=0).on_rising_edge(
        command, _feedback()
    )
    assert all(lane.all == 1 for lane in step.outputs.lanes)
    assert all(lane.req == 0 for lane in step.outputs.lanes)
    assert all(lane.writeen == 1 for lane in step.outputs.lanes)
    assert all(lane.readen == 0 for lane in step.outputs.lanes)
    assert [lane.array for lane in step.outputs.lanes] == [
        0x11,
        0x11,
        0x11,
        0x51,
        0x51,
    ]
    assert step.outputs.lanes[0].be == be
    assert step.outputs.lanes[0].indata == indata
    assert step.outputs.lanes[1].be == be & 0xFF
    assert step.outputs.lanes[1].indata == indata & NARROW_MASK
    _reject(step.outputs.lanes[1].indata, indata, "narrow lane data must be sliced")
    _reject(step.outputs.lanes[0].be, 0, "non-selected visible BE is not cleared")


def test_ack_is_captured_req_gated_live_or():
    all_ack = tuple(Feedback(1, 0) for _ in range(5))
    no_ack = tuple(Feedback(0, 0) for _ in range(5))

    low = L2CacheModel.post_reset(return_data=0)
    assert low.observe(all_ack).ack == 0
    _reject(low.observe(all_ack).ack, 1, "live ack without captured req must be low")

    high = L2CacheModel(array_reg=0x10, req_reg=1, return_reg=0)
    assert high.observe(no_ack).ack == 0
    for lane in range(5):
        single = tuple(
            Feedback(int(index == lane), 0) for index in range(5)
        )
        assert high.observe(single).ack == 1
    assert high.observe(all_ack).ack == 1

    sampled_low = high.on_rising_edge(
        _command(0x10, req=0, readen=1), all_ack
    )
    assert sampled_low.outputs.ack == 0
    sampled_high = sampled_low.model.on_rising_edge(
        _command(0x59, req=1, readen=1), no_ack
    )
    assert sampled_high.outputs.ack == 0  # miss still samples req independently
    assert sampled_high.model.observe(all_ack).ack == 1
    _reject(sampled_high.outputs.ack, 1, "captured req=1 cannot invent a peer ack")


def test_return_old_group_broadcast_hold_and_empty_selection():
    state = L2CacheModel(
        array_reg=0x23,
        all_reg=1,
        req_reg=1,
        readen_reg=1,
        return_reg=0xAB,
    )
    assert state.observe(PEERS).data == 0xAB

    step = state.on_rising_edge(
        _command(0x47, req=1, readen=0, writeen=1), PEERS
    )
    assert step.model.array_reg == 0x47
    assert step.outputs.data == NARROW_2
    _reject(step.outputs.data, PEERS[4].outdata, "new lane must not select return")
    _reject(step.outputs.data, 0, "readen=0 must not suppress return capture")

    changed_peers = tuple(
        Feedback(0, peer.outdata ^ 0x55) for peer in PEERS
    )
    held = step.model.observe(changed_peers)
    assert held.data == NARROW_2

    inactive = step.model.on_rising_edge(
        _command(0x47, req=0, readen=0, writeen=0), changed_peers
    )
    assert inactive.model.req_reg == 0
    assert inactive.outputs.data == NARROW_2

    empty = L2CacheModel(
        array_reg=0x59,
        all_reg=1,
        req_reg=1,
        readen_reg=1,
        return_reg=0x55,
    )
    empty_hold = empty.on_rising_edge(
        _command(0x10, req=0, all=0, readen=0, writeen=0), PEERS
    )
    assert empty_hold.outputs.data == 0x55
    empty_zero = empty_hold.model.on_rising_edge(
        _command(0x10, req=1, all=0, readen=1, writeen=0), PEERS
    )
    assert empty_zero.outputs.data == 0
    _reject(empty_zero.outputs.data, 0x55, "eligible empty selection must sample zero")


def test_reset_assert_release_and_high_clock_phase():
    captured = L2CacheModel(
        array_reg=0x47,
        all_reg=0,
        req_reg=1,
        writeen_reg=1,
        readen_reg=0,
        be_reg=0xAA,
        addr_reg=0x1555,
        indata_reg=0xDEAD,
        addr_rd_reg=0x1554,
        return_reg=0xCAFE,
    )
    ack_feedback = _feedback(ack_lane=1)
    assert captured.observe(ack_feedback).ack == 1

    reset = captured.on_reset_assert(ack_feedback)
    assert (
        reset.model.array_reg,
        reset.model.all_reg,
        reset.model.req_reg,
        reset.model.writeen_reg,
        reset.model.readen_reg,
        reset.model.be_reg,
        reset.model.addr_reg,
        reset.model.indata_reg,
        reset.model.addr_rd_reg,
    ) == (0,) * 9
    assert reset.model.return_reg == 0xCAFE
    assert reset.outputs.ack == 0
    assert all(lane == Command(0, 0, 0, 0, 0, 0, 0, 0, 0) for lane in reset.outputs.lanes)
    _reject(reset.outputs.data, 0, "reset must not clear return history")
    _reject(reset.model.array_reg, captured.array_reg, "reset must clear ingress")

    release = reset.model.on_reset_release(ack_feedback)
    assert release == reset.outputs
    _reject(release.data, PEERS[1].outdata, "reset release must not sample return")

    high_rise = reset.model.on_rising_edge(
        _command(0x59, all=1, req=1, readen=0, writeen=1),
        PEERS,
        reset=1,
    )
    assert (
        high_rise.model.array_reg,
        high_rise.model.all_reg,
        high_rise.model.req_reg,
        high_rise.model.writeen_reg,
        high_rise.model.readen_reg,
    ) == (0, 0, 0, 0, 0)
    assert high_rise.outputs.data == WIDE  # cleared old array selects lane 0
    assert high_rise.outputs.ack == 0
    assert all(lane == Command(0, 0, 0, 0, 0, 0, 0, 0, 0) for lane in high_rise.outputs.lanes)

    high_hold = high_rise.model.on_rising_edge(
        _command(0x10, req=0, all=0, readen=0, writeen=0),
        tuple(Feedback(0, value) for value in (0x111, 0x222, 0x333, 0x444, 0x555)),
        reset=1,
    )
    assert high_hold.outputs.data == WIDE

    first = high_hold.model.on_rising_edge(
        _command(0x35, req=1, readen=1),
        tuple(Feedback(0, value) for value in (0x111, 0x222, 0x333, 0x444, 0x555)),
    )
    assert first.model.array_reg == 0x35
    assert first.outputs.data == 0x111  # old reset-cleared array still selects lane 0
    _reject(high_rise.outputs.ack, 1, "reset high must mask live ack")


def test_unknown_return_is_not_default_zero():
    unknown = L2CacheModel.post_reset()
    assert unknown.observe(PEERS).data is None
    inactive = unknown.on_rising_edge(
        _command(0x11, req=0, all=0, readen=0, writeen=0), PEERS
    )
    assert inactive.outputs.data is None
    _reject(unknown.observe(PEERS).data, 0, "unknown return must not default to zero")

    known = inactive.model.on_rising_edge(
        _command(0x11, req=1, readen=1), PEERS
    )
    assert known.outputs.data == WIDE


def test_model_input_bounds_and_expectation_adapters():
    with pytest.raises(ValueError, match="array code"):
        array_lane(0x80)
    with pytest.raises(ValueError, match="five simultaneous"):
        L2CacheModel().observe((Feedback(0, 0),) * 4)
    with pytest.raises(ValueError, match="lane0.outdata"):
        L2CacheModel().observe(
            (Feedback(0, 1 << 256), Feedback(0, 0), Feedback(0, 0),
             Feedback(0, 0), Feedback(0, 0))
        )
    with pytest.raises(ValueError, match="reset"):
        L2CacheModel().on_rising_edge(_command(0x11), PEERS, reset=2)
    with pytest.raises(TypeError, match="upstream Command"):
        L2CacheModel().on_rising_edge(object(), PEERS)
    with pytest.raises(ValueError, match="previous lane"):
        sampled_return(previous_lane=5, feedback=PEERS)

    state = L2CacheModel(
        array_reg=0x10,
        req_reg=1,
        readen_reg=1,
        return_reg=0,
    )
    expectation = expectation_from_model(
        state,
        feedback=PEERS,
        source=SOURCE,
        checked=frozenset({"CK-RETURN"}),
    )
    assert expectation.outputs.data == 0
    assert expectation.source == SOURCE

    base = Expectation(
        PortsExpected(state.observe(PEERS).lanes, 0, None),
        SOURCE,
    )
    filled = with_sampled_return(base, previous_lane=0, feedback=PEERS)
    assert filled.outputs.data == WIDE
    assert filled.source == SOURCE
