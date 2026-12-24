"""Real native DUT functional scenarios through the base transaction API.

Each case drives only ``env`` transaction entry points (request emission, one
accepted rising edge, between-edge observation and bounded ``finish``); it never
touches physical pins or calls ``dut.Step``.  Expected values come from the
provided contract words (P-SHIFT / P-SET / P-CHANNEL / P-RESET / I/O appendix)
and the accepted input history, and every sampled edge is also compared by the
independent ``checker.WindowReferenceModel`` inside the environment.

The scenario tags point at the active scenarios in
``docs/spec/verification/WbFuBusyTable.md``.
"""

import pytest

from suites.backend.vec_region.testbenches.wb_fu_busy_table.env import PORT_SPEC


async def _drive(env, edges):
    """Drive a list of ``(ch3, ch4)`` requests, one accepted edge each."""
    return [await env.step(ch3, ch4) for ch3, ch4 in edges]


async def _settle(env):
    result = await env.finish()
    assert result["outstanding_edges"] == 0
    assert result["captured_edges"] == result["checked_edges"]
    assert result["release_pending"] is False
    return result


@pytest.mark.api
@pytest.mark.scenario("SC-SHIFT-IDLE")
async def test_shift_idle_keeps_both_windows_zero(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    for _ in range(13):
        snapshot = await env.tick()
        assert snapshot.busy3 == 0x000
        assert snapshot.busy4 == 0x000
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SHIFT-K0")
async def test_shift_k0_bit_visible_one_cycle(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(env, [((1, 0), (0, 0)), ((0, 0), (0, 0)), ((0, 0), (0, 0))])
    assert [s.busy3 for s in snaps] == [0x001, 0x000, 0x000]
    assert [s.busy4 for s in snaps] == [0x000, 0x000, 0x000]
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SHIFT-MID")
async def test_shift_mid_drains_in_k_plus_one_cycles(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(
        env,
        [((1, 2), (0, 0))] + [((0, 0), (0, 0))] * 4,
    )
    assert [s.busy3 for s in snaps] == [0x004, 0x002, 0x001, 0x000, 0x000]
    assert all(s.busy4 == 0x000 for s in snaps)
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SHIFT-K11")
async def test_shift_k11_visible_twelve_cycles(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(env, [((1, 11), (0, 0))] + [((0, 0), (0, 0))] * 12)
    assert [s.busy3 for s in snaps] == [
        0x800,
        0x400,
        0x200,
        0x100,
        0x080,
        0x040,
        0x020,
        0x010,
        0x008,
        0x004,
        0x002,
        0x001,
        0x000,
    ]
    assert all(s.busy4 == 0x000 for s in snaps)
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SET-INRANGE")
async def test_set_in_range_places_exactly_one_bit(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    for bits in (0, 5, 11):
        await env.reset()
        first = await env.offer(3, bits)
        expected = 1 << bits
        assert first.busy3 == expected
        assert bin(first.busy3).count("1") == 1, "exactly one lane may be set"
        assert first.busy4 == 0x000
        shifted = await env.idle(1)
        assert shifted.busy3 == (expected >> 1)
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SET-OOB")
async def test_out_of_range_index_is_accepted_without_set(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    for bits in (12, 15):
        await env.reset()
        snaps = await _drive(env, [((1, bits), (0, 0)), ((0, 0), (0, 0)), ((0, 0), (0, 0))])
        assert [s.busy3 for s in snaps] == [0x000, 0x000, 0x000]
        assert snaps[0].accepted_valid(3) is True, "valid=1 is always accepted"
        assert snaps[1].accepted_valid(3) is False, "idle edges carry no request"

    await env.reset()
    control = await _drive(
        env, [((0, 12), (0, 0)), ((0, 0), (0, 0)), ((0, 0), (0, 0))]
    )
    assert [s.busy3 for s in control] == [0x000, 0x000, 0x000]
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SET-DUP")
async def test_duplicate_and_overlap_set_use_bitwise_or(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    round_a = await _drive(
        env,
        [((1, 5), (0, 0)), ((1, 5), (0, 0))] + [((0, 0), (0, 0))] * 6,
    )
    assert round_a[0].busy3 == 0x020
    assert round_a[1].busy3 == 0x030, "re-set bit5 merges with shifted bit4"
    assert all(s.busy3 & 0x040 == 0 for s in round_a), "no carry into bit6"
    assert round_a[-1].busy3 == 0x000, "round A drains to zero"

    await env.reset()
    round_b = await _drive(
        env,
        [((1, 5), (0, 0)), ((1, 4), (0, 0))] + [((0, 0), (0, 0))] * 6,
    )
    assert round_b[0].busy3 == 0x020
    assert round_b[1].busy3 == 0x010, "overlap collapses to a single bit4"
    assert round_b[1].busy3 & 0x020 == 0, "no carry into bit5"
    assert round_b[1].busy3 & 0x008 == 0, "no carry into bit3"
    assert round_b[-1].busy3 == 0x000
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-CH-DIFF")
async def test_channels_shift_independently(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(env, [((1, 3), (1, 7))] + [((0, 0), (0, 0))] * 8)
    assert [s.busy3 for s in snaps] == [
        0x008,
        0x004,
        0x002,
        0x001,
        0x000,
        0x000,
        0x000,
        0x000,
        0x000,
    ]
    assert [s.busy4 for s in snaps] == [
        0x080,
        0x040,
        0x020,
        0x010,
        0x008,
        0x004,
        0x002,
        0x001,
        0x000,
    ]
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-CH-SAME")
async def test_same_edge_then_single_channel_set_does_not_mirror(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(
        env, [((1, 6), (1, 6)), ((1, 2), (0, 0))] + [((0, 0), (0, 0))] * 6
    )
    assert [s.busy3 for s in snaps] == [
        0x040,
        0x024,
        0x012,
        0x009,
        0x004,
        0x002,
        0x001,
        0x000,
    ]
    assert [s.busy4 for s in snaps] == [
        0x040,
        0x020,
        0x010,
        0x008,
        0x004,
        0x002,
        0x001,
        0x000,
    ]
    assert snaps[1].busy4 == 0x020, "channel 4 must not pick up channel 3's bit2"
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-CH-SINGLE")
async def test_single_channel_leaves_other_channel_zero(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(env, [((1, 9), (0, 0))] + [((0, 0), (0, 0))] * 12)
    assert [s.busy3 for s in snaps] == [
        0x200,
        0x100,
        0x080,
        0x040,
        0x020,
        0x010,
        0x008,
        0x004,
        0x002,
        0x001,
        0x000,
        0x000,
        0x000,
    ]
    assert all(s.busy4 == 0x000 for s in snaps)
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-NONZERO")
async def test_async_reset_clears_nonzero_windows_and_rebuilds(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    seeded = await env.step(ch3=(1, 3), ch4=(1, 7))
    assert seeded.busy3 == 0x008 and seeded.busy4 == 0x080

    held = await env.reset(hold_bits=4)
    assert env.reset_assert_prior is not None
    assert env.reset_assert_prior["busy3"] != 0
    assert env.reset_assert_prior["busy4"] != 0
    assert env.reset_assert_sample["busy3"] == 0x000, "async clear needs no edge"
    assert env.reset_assert_sample["busy4"] == 0x000
    assert held["reset"] == 1
    assert held["ch3_valid"] == 1 and held["ch4_valid"] == 1
    assert held["busy3"] == 0x000, "reset dominates the held-edge set"
    assert held["busy4"] == 0x000

    rebuilt = await env.step(ch3=(1, 1), ch4=(1, 1))
    assert rebuilt.busy3 == 0x002
    assert rebuilt.busy4 == 0x002
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-IDLE")
async def test_idle_reset_has_no_false_set_and_release_works(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    assert env.reset_assert_sample["busy3"] == 0x000
    assert env.reset_assert_sample["busy4"] == 0x000

    held = await env.reset(hold_bits=5)
    assert env.reset_assert_sample["busy3"] == 0x000
    assert env.reset_assert_sample["busy4"] == 0x000
    assert held["reset"] == 1
    assert held["busy3"] == 0x000 and held["busy4"] == 0x000

    rebuilt = await env.step(ch3=(1, 0), ch4=(1, 0))
    assert rebuilt.busy3 == 0x001
    assert rebuilt.busy4 == 0x001
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-OUTPUT-PHASE")
async def test_registered_output_lags_input_by_one_edge(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    request = env.make_request(ch3=(1, 8), ch4=(0, 0))
    await env.emit(request)
    pre0 = env.observe()
    assert pre0["ch3_valid"] == 1 and pre0["ch3_bits"] == 8
    assert pre0["busy3"] == 0x000, "no combinational feed-through before the edge"

    after0 = await env.accept()
    assert after0.pre["busy3"] == 0x000
    assert after0.busy3 == 0x100

    await env.emit(env.make_request(ch3=(0, 0), ch4=(0, 0)))
    pre1 = env.observe()
    assert pre1["busy3"] == 0x100, "output holds between edges"
    after1 = await env.accept()
    assert after1.pre["busy3"] == 0x100
    assert after1.busy3 == 0x080
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-OUTPUT-HOLD")
async def test_output_holds_between_edges_and_updates_once_per_edge(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    await env.offer(3, 2)
    first = env.observe()
    assert first["busy3"] == 0x004
    assert [env.observe()["busy3"] for _ in range(3)] == [0x004, 0x004, 0x004]

    step1 = await env.tick()
    assert step1.busy3 == 0x002
    assert [env.observe()["busy3"] for _ in range(2)] == [0x002, 0x002]

    step2 = await env.tick()
    assert step2.busy3 == 0x001
    step3 = await env.tick()
    assert step3.busy3 == 0x000
    assert env.observe()["busy3"] == 0x000
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-INPUT-ACCEPT")
async def test_valid_bits_combinations_are_accepted_without_ready(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    for valid, bits in ((0, 0), (0, 7), (1, 0), (1, 11), (1, 12), (1, 15)):
        await env.reset()
        request = env.make_request(ch3=(valid, bits), ch4=(0, 0))
        await env.emit(request)
        pre = env.observe()
        assert pre["ch3_valid"] == valid, "input is stable before the edge"
        assert pre["ch3_bits"] == bits
        response = await env.accept()
        expected = (1 << bits) if (valid and bits < 12) else 0
        assert response.busy3 == expected
        assert response.accepted_valid(3) is bool(valid)
        assert response.accepted_valid(4) is False
        shifted = await env.tick()
        assert shifted.busy3 == (expected >> 1)
        assert shifted.busy4 == 0x000
    await _settle(env)


@pytest.mark.api
@pytest.mark.scenario("SC-INPUT-NO-HANDSHAKE")
async def test_port_list_has_no_handshake_and_output_keeps_updating(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    expected_ports = {
        "clock",
        "reset",
        "in_fromIssueQueue_3_valid",
        "in_fromIssueQueue_3_bits",
        "in_fromIssueQueue_4_valid",
        "in_fromIssueQueue_4_bits",
        "out_fuBusyTable_3",
        "out_fuBusyTable_4",
    }
    assert set(PORT_SPEC) == expected_ports
    assert set(env.bundle.keys()) == expected_ports
    assert not any("ready" in name for name in expected_ports)
    assert not any("valid" in name for name in expected_ports if name.startswith("out_"))

    await env.reset()
    snaps = await _drive(
        env,
        [((1, 4), (0, 0)), ((0, 0), (0, 0)), ((0, 0), (0, 0))],
    )
    assert [s.busy3 for s in snaps] == [0x010, 0x008, 0x004]
    assert [env.observe()["busy3"] for _ in range(3)] == [0x004, 0x004, 0x004]
    await _settle(env)


# Extra legal stimuli for functional-coverage refinement.  Each sequence below
# is a contract-legal input history (P-SHIFT/P-SET/P-CHANNEL): every sampled
# edge is still compared by the independent reference model inside the env.

_OVERLAP_MID_EDGES = [
    ((1, 2), (0, 0)),
    ((0, 0), (0, 0)),
    ((1, 5), (0, 0)),
] + [((0, 0), (0, 0))] * 6

_OVERLAP_MID_EXPECTED = [
    0x004,
    0x002,
    0x021,
    0x010,
    0x008,
    0x004,
    0x002,
    0x001,
    0x000,
]

_OVERLAP_K11_EDGES = (
    [((1, 11), (0, 0))]
    + [((0, 0), (0, 0))] * 10
    + [((1, 5), (0, 0))]
    + [((0, 0), (0, 0))] * 6
)

_OVERLAP_K11_EXPECTED = [
    0x800,
    0x400,
    0x200,
    0x100,
    0x080,
    0x040,
    0x020,
    0x010,
    0x008,
    0x004,
    0x002,
    0x021,
    0x010,
    0x008,
    0x004,
    0x002,
    0x001,
    0x000,
]


@pytest.mark.api
@pytest.mark.scenario("SC-SET-DUP")
async def test_overlap_set_inside_visible_window_keeps_anchor_age(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    mid = await _drive(env, _OVERLAP_MID_EDGES)
    assert [s.busy3 for s in mid] == _OVERLAP_MID_EXPECTED
    assert mid[2].busy3 == 0x021, "mid-lane overlap keeps two lanes, no carry"
    assert all(s.busy4 == 0x000 for s in mid)

    await env.reset()
    long = await _drive(env, _OVERLAP_K11_EDGES)
    assert [s.busy3 for s in long] == _OVERLAP_K11_EXPECTED
    assert long[11].busy3 == 0x021, "k=11 overlap lands on its final visible edge"
    assert long[-1].busy3 == 0x000, "window drains after the k=11 overlap"
    assert all(s.busy4 == 0x000 for s in long)
    await _settle(env)


_CH4_ONLY_EDGES = [((0, 0), (1, 11))] + [((0, 0), (0, 0))] * 12

_CH4_ONLY_EXPECTED = [
    0x800,
    0x400,
    0x200,
    0x100,
    0x080,
    0x040,
    0x020,
    0x010,
    0x008,
    0x004,
    0x002,
    0x001,
    0x000,
]


@pytest.mark.api
@pytest.mark.scenario("SC-CH-SINGLE")
async def test_single_channel_ch4_only_leaves_ch3_zero(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snaps = await _drive(env, _CH4_ONLY_EDGES)
    assert [s.busy4 for s in snaps] == _CH4_ONLY_EXPECTED
    assert all(s.busy3 == 0x000 for s in snaps), "ch3 must stay idle"
    await _settle(env)


_BOUNDARY_REQUESTS = {
    "empty": [(0, 0)] * 12,
    "only_bit11": [(0, 0)] * 11 + [(1, 11)],
    "only_bit0": [(0, 0)] * 10 + [(1, 1), (0, 0)],
    "full_ones": [(1, 11)] * 12,
}

_BOUNDARY_WINDOWS = {
    "empty": [0x000] * 12,
    "only_bit11": [0x000] * 11 + [0x800],
    "only_bit0": [0x000] * 10 + [0x002, 0x001],
    "full_ones": [
        0x800,
        0xC00,
        0xE00,
        0xF00,
        0xF80,
        0xFC0,
        0xFE0,
        0xFF0,
        0xFF8,
        0xFFC,
        0xFFE,
        0xFFF,
    ],
}

_BOUNDARY_PAIRS = [
    (ch3, ch4)
    for ch3 in _BOUNDARY_REQUESTS
    for ch4 in _BOUNDARY_REQUESTS
]


@pytest.mark.api
@pytest.mark.scenario("SC-SET-DUP", "SC-CH-DIFF")
@pytest.mark.parametrize("ch3_profile,ch4_profile", _BOUNDARY_PAIRS)
async def test_window_boundary_pattern_combinations(wb_fu_busy_table__env, ch3_profile, ch4_profile):
    env = wb_fu_busy_table__env
    await env.reset()
    edges = [
        (req3, req4)
        for req3, req4 in zip(
            _BOUNDARY_REQUESTS[ch3_profile], _BOUNDARY_REQUESTS[ch4_profile]
        )
    ]
    snaps = await _drive(env, edges)
    assert [s.busy3 for s in snaps] == _BOUNDARY_WINDOWS[ch3_profile]
    assert [s.busy4 for s in snaps] == _BOUNDARY_WINDOWS[ch4_profile]
    assert snaps[-1].busy3 == _BOUNDARY_WINDOWS[ch3_profile][-1]
    assert snaps[-1].busy4 == _BOUNDARY_WINDOWS[ch4_profile][-1]
    await _settle(env)
