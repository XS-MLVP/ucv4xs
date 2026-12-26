"""Real-DUT basic transaction API functional tests for DCacheEccCorrect.

Every test drives the DUT only through the typed transaction API in `env` and
compares all exported correctedTag/correctedData bits against the independent
input-history oracle through `env.check_outcome`.  Each test is marked `api`
and bound to one verification-specification scenario ID; the environment and
API self-checks stay in `test_env_selftest.py` and `test_transaction_api.py`.
"""

import pytest

from env import (
    ControlRequest,
    DataRequest,
    ResetRequest,
    TagRequest,
)

TAG_FULL = (1 << 36) - 1
DATA_FULL = (1 << 16) - 1

BASE_TAGS = (0x012345679, 0x0ABCDEF01, 0x0FEDCBA98, 0x001234567)
BASE_TAG_MASKS = (0, 1 << 35, 1, 1 << 17)
BASE_DATA = tuple((0xA500 + 0x11 * index) & 0xFFFF for index in range(32))
BASE_DATA_MASKS = tuple(1 << (index % 16) for index in range(32))

CHANGED_TAGS = (0x00000000F, 0x0000000F0, 0x000000F00, 0x00000F000)
CHANGED_TAG_MASKS = (3, 5, 0x11, 0)
NEW_TAGS = (0x0F0F0F0F0, 0x00FF00FF0, 0x0000FFFFF, 0x000000001)
NEW_TAG_MASKS = (1 << 3, 1 << 4, 1 << 5, 1 << 6)


def xor_tags(tags, masks):
    return tuple(tag ^ mask for tag, mask in zip(tags, masks))


def xor_data(data, masks):
    return tuple(value ^ mask for value, mask in zip(data, masks))


def tag_request(tags, masks, *, enable=1, reset=0):
    return TagRequest.from_mapping(
        {"tags": tags, "masks": masks, "enable": enable, "reset": reset}
    )


def data_request(data, masks, **optional):
    fields = {"data": data, "masks": masks}
    fields.update(optional)
    return DataRequest.from_mapping(fields)


async def reset_idle(env):
    outcome = await env.submit_reset(ResetRequest.from_mapping({"tag_enable": 0}))
    assert outcome.emitted is True and outcome.accepted is True
    assert outcome.acceptance == "async_reset_asserted_then_released_idle"
    env.check_outcome(outcome)
    return outcome


@pytest.mark.api
@pytest.mark.scenario("S-TAG-ENABLE-BASIC")
async def test_api_tag_enable_basic_capture_and_xor(env):
    await reset_idle(env)

    outcome = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS))
    assert outcome.emitted is True
    assert outcome.accepted is True
    assert outcome.acceptance == "enabled_edge"
    assert outcome.completed is True
    expected = xor_tags(BASE_TAGS, BASE_TAG_MASKS)
    assert outcome.expected_tags == expected
    assert outcome.response.corrected_tags == expected
    assert outcome.mask_domains == (
        "zero",
        "single_bit",
        "single_bit",
        "single_bit",
    )
    env.check_outcome(outcome)
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-TAG-ENABLE-BOUNDARY")
async def test_api_tag_enable_boundary_patterns_and_all_bit_positions(env):
    await reset_idle(env)

    even_bits = sum(1 << bit for bit in range(0, 36, 2))
    odd_bits = TAG_FULL ^ even_bits
    patterns = (
        ((0, 0, 0, 0), (0, 0, 0, 0)),
        ((TAG_FULL, TAG_FULL, TAG_FULL, TAG_FULL), (0, 0, 0, 0)),
        ((even_bits, odd_bits, even_bits, odd_bits), (0, 0, 0, 0)),
        ((even_bits, even_bits, odd_bits, odd_bits), (1 << 35, 1 << 0, 1 << 35, 1 << 0)),
    )
    for tags, masks in patterns:
        outcome = await env.submit_tag(tag_request(tags, masks))
        assert outcome.accepted is True
        assert outcome.acceptance == "enabled_edge"
        assert outcome.response.corrected_tags == xor_tags(tags, masks)
        env.check_outcome(outcome)

    seen_bits = [set() for _ in range(4)]
    for way in range(4):
        for bit in range(36):
            masks = [0, 0, 0, 0]
            masks[way] = 1 << bit
            outcome = await env.submit_tag(tag_request(BASE_TAGS, tuple(masks)))
            assert outcome.accepted is True
            assert outcome.acceptance == "enabled_edge"
            expected = xor_tags(BASE_TAGS, tuple(masks))
            assert outcome.response.corrected_tags == expected
            env.check_outcome(outcome)
            seen_bits[way].add(bit)

    assert all(bits == set(range(36)) for bits in seen_bits)
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-TAG-HOLD")
async def test_api_tag_hold_keeps_last_capture_across_disabled_edges(env):
    await reset_idle(env)

    captured = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS))
    assert captured.accepted is True
    env.check_outcome(captured)
    held = captured.expected_tags

    updates = (
        (CHANGED_TAGS, CHANGED_TAG_MASKS),
        (NEW_TAGS, NEW_TAG_MASKS),
        ((0, 0, 0, 0), (TAG_FULL, TAG_FULL, TAG_FULL, TAG_FULL)),
    )
    for tags, masks in updates:
        outcome = await env.submit_tag(tag_request(tags, masks, enable=0))
        assert outcome.accepted is False
        assert outcome.acceptance == "hold_disabled"
        assert outcome.response.corrected_tags == held
        env.check_outcome(outcome)

    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-TAG-HOLD-REENABLE")
async def test_api_tag_hold_then_reenable_sequence(env):
    await reset_idle(env)

    captured_a = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS))
    assert captured_a.accepted is True
    expected_a = xor_tags(BASE_TAGS, BASE_TAG_MASKS)
    assert captured_a.response.corrected_tags == expected_a
    env.check_outcome(captured_a)

    held = await env.submit_tag(
        tag_request(CHANGED_TAGS, CHANGED_TAG_MASKS, enable=0)
    )
    assert held.accepted is False
    assert held.acceptance == "hold_disabled"
    assert held.response.corrected_tags == expected_a
    env.check_outcome(held)

    captured_c = await env.submit_tag(tag_request(NEW_TAGS, NEW_TAG_MASKS))
    assert captured_c.accepted is True
    assert captured_c.acceptance == "enabled_edge"
    expected_c = xor_tags(NEW_TAGS, NEW_TAG_MASKS)
    assert expected_c != expected_a
    assert captured_c.response.corrected_tags == expected_c
    env.check_outcome(captured_c)
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-TAG")
async def test_api_reset_tag_priority_release_and_recapture(env):
    await reset_idle(env)

    captured = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS))
    assert captured.accepted is True
    env.check_outcome(captured)

    reset_en1 = await env.submit_tag(
        tag_request(BASE_TAGS, BASE_TAG_MASKS, enable=1, reset=1)
    )
    assert reset_en1.accepted is False
    assert reset_en1.acceptance == "reset_priority"
    assert reset_en1.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(reset_en1)

    reset_en0 = await env.submit_tag(
        tag_request(CHANGED_TAGS, CHANGED_TAG_MASKS, enable=0, reset=1)
    )
    assert reset_en0.accepted is False
    assert reset_en0.acceptance == "reset_priority"
    assert reset_en0.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(reset_en0)

    released = await env.submit_control(
        ControlRequest.from_mapping({"reset": 0, "tag_enable": 0})
    )
    assert released.acceptance == "async_reset_released"
    assert released.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(released)

    held_idle = await env.submit_tag(
        tag_request(NEW_TAGS, NEW_TAG_MASKS, enable=0, reset=0)
    )
    assert held_idle.accepted is False
    assert held_idle.acceptance == "hold_disabled"
    assert held_idle.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(held_idle)

    recaptured = await env.submit_tag(
        tag_request(NEW_TAGS, NEW_TAG_MASKS, enable=1, reset=0)
    )
    assert recaptured.accepted is True
    assert recaptured.acceptance == "enabled_edge"
    expected = xor_tags(NEW_TAGS, NEW_TAG_MASKS)
    assert expected != (0, 0, 0, 0)
    assert recaptured.response.corrected_tags == expected
    env.check_outcome(recaptured)
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-DATA-PATH")
async def test_api_reset_does_not_gate_combinational_data_path(env):
    await reset_idle(env)

    captured = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS))
    assert captured.accepted is True
    env.check_outcome(captured)

    alt_data = tuple((value ^ 0xFFFF) & 0xFFFF for value in BASE_DATA)
    alt_masks = tuple((mask << 1) & 0xFFFF for mask in BASE_DATA_MASKS)

    reset_en0 = await env.submit_data(
        data_request(BASE_DATA, BASE_DATA_MASKS, reset=1, tag_enable=0)
    )
    assert reset_en0.accepted is None
    assert reset_en0.acceptance == "combinational_settled"
    assert reset_en0.response.corrected_data == xor_data(BASE_DATA, BASE_DATA_MASKS)
    assert reset_en0.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(reset_en0)

    reset_en1 = await env.submit_data(
        data_request(alt_data, alt_masks, reset=1, tag_enable=1)
    )
    assert reset_en1.acceptance == "combinational_settled"
    assert reset_en1.response.corrected_data == xor_data(alt_data, alt_masks)
    assert reset_en1.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(reset_en1)

    released_en0 = await env.submit_data(
        data_request(BASE_DATA, BASE_DATA_MASKS, reset=0, tag_enable=0)
    )
    assert released_en0.response.corrected_data == xor_data(BASE_DATA, BASE_DATA_MASKS)
    assert released_en0.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(released_en0)

    released_en1 = await env.submit_data(
        data_request(alt_data, alt_masks, reset=0, tag_enable=1)
    )
    assert released_en1.response.corrected_data == xor_data(alt_data, alt_masks)
    assert released_en1.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(released_en1)
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-XOR-BASIC")
async def test_api_data_xor_basic_all_banks_and_bit_positions(env):
    await reset_idle(env)

    zero_masks = (0,) * 32
    vectors = [
        ((0,) * 32, zero_masks),
        ((DATA_FULL,) * 32, zero_masks),
        ((0,) * 32, (DATA_FULL,) * 32),
        (BASE_DATA, zero_masks),
        (BASE_DATA, BASE_DATA_MASKS),
    ]
    for bank in range(32):
        for bit in range(16):
            masks = [0] * 32
            masks[bank] = 1 << bit
            vectors.append((BASE_DATA, tuple(masks)))

    # Boundary data values for every bank/bit position and alternating patterns:
    # single-bit data values cover the data_value_class single_bit bin, while
    # 0x5555/0xAAAA cover the alternating bin; every vector is compared against
    # the independent XOR oracle over all 512 output bits.
    for bank in range(32):
        for bit in range(16):
            data = list(BASE_DATA)
            data[bank] = 1 << bit
            vectors.append((tuple(data), zero_masks))
    alternating_even = sum(1 << bit for bit in range(0, 16, 2))
    alternating_odd = DATA_FULL ^ alternating_even
    vectors.append(((alternating_even,) * 32, zero_masks))
    vectors.append(((alternating_odd,) * 32, zero_masks))

    for data, masks in vectors:
        outcome = await env.submit_data(data_request(data, masks))
        assert outcome.emitted is True
        assert outcome.accepted is None
        assert outcome.acceptance == "combinational_settled"
        assert outcome.completed is True
        expected = xor_data(data, masks)
        assert outcome.expected_data == expected
        assert outcome.response.corrected_data == expected
        env.check_outcome(outcome)

    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-XOR-INDEPENDENT")
async def test_api_data_xor_independent_of_clock_enable_reset_and_tags(env):
    await reset_idle(env)

    expected = xor_data(BASE_DATA, BASE_DATA_MASKS)
    base = await env.submit_data(data_request(BASE_DATA, BASE_DATA_MASKS))
    assert base.response.corrected_data == expected
    env.check_outcome(base)

    for optional in (
        {"tag_enable": 1},
        {"tag_enable": 0},
        {"reset": 1},
        {"reset": 0},
        {"tags": BASE_TAGS, "tag_masks": BASE_TAG_MASKS},
        {"tags": NEW_TAGS, "tag_masks": NEW_TAG_MASKS},
    ):
        outcome = await env.submit_data(
            data_request(BASE_DATA, BASE_DATA_MASKS, **optional)
        )
        assert outcome.response.corrected_data == expected
        env.check_outcome(outcome)

    edge = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS, enable=0))
    assert edge.response.corrected_data == expected
    env.check_outcome(edge)

    after_edge = await env.submit_data(
        data_request(BASE_DATA, BASE_DATA_MASKS, tag_enable=1)
    )
    assert after_edge.response.corrected_data == expected
    env.check_outcome(after_edge)

    # Single-variable clock level: keep data/masks and controls fixed and lower
    # the clock phase through a falling edge; the combinational output must stay
    # the same and is still compared over all 512 bits at the low phase.
    assert env.clock_level() == 1
    low_clock = await env.submit_control(
        ControlRequest.from_mapping({"clock_level": 0})
    )
    assert low_clock.acceptance == "control_settled"
    assert env.clock_level() == 0
    assert low_clock.response.corrected_data == expected
    env.check_outcome(low_clock)
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-INTERLEAVE-WAY-BANK")
async def test_api_interleave_way_and_bank_isolation(env):
    await reset_idle(env)

    tag_base = await env.submit_tag(tag_request(BASE_TAGS, BASE_TAG_MASKS))
    env.check_outcome(tag_base)
    base_tags = tag_base.expected_tags

    for way in range(4):
        tags = list(BASE_TAGS)
        tags[way] = BASE_TAGS[way] ^ (1 << (way * 7 % 36))
        outcome = await env.submit_tag(
            tag_request(tuple(tags), BASE_TAG_MASKS)
        )
        assert outcome.accepted is True
        assert outcome.acceptance == "enabled_edge"
        env.check_outcome(outcome)
        assert outcome.response.corrected_tags[way] != base_tags[way]
        for other in range(4):
            if other != way:
                assert outcome.response.corrected_tags[other] == base_tags[other]

    data_base = await env.submit_data(data_request(BASE_DATA, BASE_DATA_MASKS))
    env.check_outcome(data_base)
    base_data = data_base.expected_data

    for bank in range(32):
        data = list(BASE_DATA)
        data[bank] = BASE_DATA[bank] ^ (1 << (bank % 16))
        outcome = await env.submit_data(
            data_request(tuple(data), BASE_DATA_MASKS)
        )
        env.check_outcome(outcome)
        assert outcome.response.corrected_data[bank] != base_data[bank]
        for other in range(32):
            if other != bank:
                assert outcome.response.corrected_data[other] == base_data[other]

    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-MASK-APPLY-TAG")
async def test_api_tag_mask_apply_zero_single_and_multi_bit(env):
    await reset_idle(env)

    zero = (0, 0, 0, 0)
    single = (1, 1 << 35, 1 << 17, 1 << 18)
    multi = (0b101, (1 << 35) | 1, TAG_FULL, 0x0F0F0F0F0)
    cases = (
        (zero, ("zero", "zero", "zero", "zero")),
        (single, ("single_bit", "single_bit", "single_bit", "single_bit")),
        (multi, ("multi_bit", "multi_bit", "multi_bit", "multi_bit")),
    )

    for masks, domains in cases:
        outcome = await env.submit_tag(tag_request(BASE_TAGS, masks))
        assert outcome.accepted is True
        assert outcome.acceptance == "enabled_edge"
        assert outcome.mask_domains == domains
        assert outcome.response.corrected_tags == xor_tags(BASE_TAGS, masks)
        env.check_outcome(outcome)

    env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-MASK-APPLY-DATA")
async def test_api_data_mask_apply_zero_single_and_multi_bit(env):
    await reset_idle(env)

    zero = (0,) * 32
    single = tuple(1 << (bank % 16) for bank in range(32))
    multi = tuple(0b101 if bank % 2 == 0 else DATA_FULL for bank in range(32))
    cases = (
        (zero, ("zero",) * 32),
        (single, ("single_bit",) * 32),
        (multi, ("multi_bit",) * 32),
    )

    for masks, domains in cases:
        outcome = await env.submit_data(data_request(BASE_DATA, masks))
        assert outcome.accepted is None
        assert outcome.acceptance == "combinational_settled"
        assert outcome.mask_domains == domains
        assert outcome.response.corrected_data == xor_data(BASE_DATA, masks)
        env.check_outcome(outcome)

    env.finish()
