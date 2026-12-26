"""Self-checks for the typed transaction API and minimal legal transactions.

These tests validate the API boundary, acceptance/response/completion
semantics and minimal independent expected values on the real DUT.  They are
marked selftest+envcheck and are not the stage-12 scenario-tagged API
functional tests.
"""

import pytest

from env import (
    ControlRequest,
    DataRequest,
    ResetRequest,
    TagRequest,
    TransactionValidationError,
)

TAGS = (0x012345679, 0x0ABCDEF01, 0x0FEDCBA98, 1)
TAG_MASKS = (0, 1 << 35, 1, 1 << 17)
DATA = tuple((0xA500 + 0x11 * index) & 0xFFFF for index in range(32))
DATA_MASKS = tuple(1 << (index % 16) for index in range(32))


def xor_tags(tags, masks):
    return tuple(tag ^ mask for tag, mask in zip(tags, masks))


def xor_data(data, masks):
    return tuple(value ^ mask for value, mask in zip(data, masks))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_requests_reject_unknown_and_missing_fields():
    with pytest.raises(TransactionValidationError, match="unknown field"):
        TagRequest.from_mapping(
            {"tags": TAGS, "masks": TAG_MASKS, "enable": 1, "reset": 0, "ghost": 1}
        )
    with pytest.raises(TransactionValidationError, match="missing required field"):
        TagRequest.from_mapping({"tags": TAGS, "enable": 1, "reset": 0})
    with pytest.raises(TransactionValidationError, match="requires 4 values"):
        TagRequest.from_mapping(
            {"tags": TAGS[:3], "masks": TAG_MASKS, "enable": 1, "reset": 0}
        )
    with pytest.raises(TransactionValidationError, match="does not fit in 36 unsigned bits"):
        TagRequest.from_mapping(
            {"tags": (1 << 36, 0, 0, 0), "masks": TAG_MASKS, "enable": 1, "reset": 0}
        )
    with pytest.raises(TransactionValidationError, match="enable must be 0 or 1"):
        TagRequest.from_mapping(
            {"tags": TAGS, "masks": TAG_MASKS, "enable": 2, "reset": 0}
        )
    with pytest.raises(TransactionValidationError, match="unknown field"):
        DataRequest.from_mapping({"data": DATA, "masks": DATA_MASKS, "extra": 0})
    with pytest.raises(TransactionValidationError, match="missing required field"):
        DataRequest.from_mapping({"masks": DATA_MASKS})
    with pytest.raises(TransactionValidationError, match="requires 32 values"):
        DataRequest.from_mapping({"data": DATA[:31], "masks": DATA_MASKS})
    with pytest.raises(TransactionValidationError, match="unknown field"):
        ControlRequest.from_mapping({"reset": 0, "bogus": 1})
    with pytest.raises(TransactionValidationError, match="missing required field"):
        ControlRequest.from_mapping({})
    with pytest.raises(TransactionValidationError, match="clock_level must be 0 or 1"):
        ControlRequest.from_mapping({"clock_level": 2})
    assert ControlRequest.from_mapping({"clock_level": 0}).clock_level == 0
    with pytest.raises(TransactionValidationError, match="unknown field"):
        ResetRequest.from_mapping({"tag_enable": 0, "extra": 1})
    with pytest.raises(TransactionValidationError, match="missing required field"):
        ResetRequest.from_mapping({})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_tag_transaction_minimal_acceptance_hold_and_reset_priority(env):
    reset_outcome = await env.submit_reset(
        ResetRequest.from_mapping({"tag_enable": 0})
    )
    assert reset_outcome.emitted is True and reset_outcome.accepted is True
    assert reset_outcome.acceptance == "async_reset_asserted_then_released_idle"
    assert reset_outcome.expected_tags_asserted == (0, 0, 0, 0)
    assert reset_outcome.expected_tags_released == (0, 0, 0, 0)
    assert reset_outcome.asserted_response.corrected_tags == (0, 0, 0, 0)
    assert reset_outcome.released_response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(reset_outcome)

    expected = xor_tags(TAGS, TAG_MASKS)
    accepted = await env.submit_tag(
        TagRequest.from_mapping(
            {"tags": TAGS, "masks": TAG_MASKS, "enable": 1, "reset": 0}
        )
    )
    assert accepted.emitted is True and accepted.accepted is True
    assert accepted.acceptance == "enabled_edge"
    assert accepted.expected_tags == expected
    assert accepted.response.corrected_tags == expected
    assert accepted.mask_domains == ("zero", "single_bit", "single_bit", "single_bit")
    env.check_outcome(accepted)

    hold_tags = (0x00000000F, 0x0000000F0, 0x000000F00, 0x00000F000)
    hold_masks = (3, 5, 0x11, 0)
    held = await env.submit_tag(
        TagRequest.from_mapping(
            {"tags": hold_tags, "masks": hold_masks, "enable": 0, "reset": 0}
        )
    )
    assert held.emitted is True and held.accepted is False
    assert held.acceptance == "hold_disabled"
    assert held.expected_tags == expected
    assert held.response.corrected_tags == expected
    env.check_outcome(held)

    reset_priority = await env.submit_tag(
        TagRequest.from_mapping(
            {"tags": hold_tags, "masks": hold_masks, "enable": 1, "reset": 1}
        )
    )
    assert reset_priority.accepted is False
    assert reset_priority.acceptance == "reset_priority"
    assert reset_priority.expected_tags == (0, 0, 0, 0)
    assert reset_priority.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(reset_priority)

    released = await env.submit_control(
        ControlRequest.from_mapping({"reset": 0, "tag_enable": 0})
    )
    assert released.acceptance == "async_reset_released"
    assert released.expected_tags == (0, 0, 0, 0)
    assert released.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(released)
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_data_transaction_minimal_and_reset_data_path(env):
    reset_outcome = await env.submit_reset(
        ResetRequest.from_mapping({"tag_enable": 0})
    )
    env.check_outcome(reset_outcome)

    expected_data = xor_data(DATA, DATA_MASKS)
    outcome = await env.submit_data(
        DataRequest.from_mapping({"data": DATA, "masks": DATA_MASKS})
    )
    assert outcome.emitted is True
    assert outcome.accepted is None
    assert outcome.acceptance == "combinational_settled"
    assert outcome.expected_data == expected_data
    assert outcome.response.corrected_data == expected_data
    assert outcome.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(outcome)

    mapped = await env.submit({"data": DATA, "masks": DATA_MASKS})
    assert mapped.expected_data == expected_data
    assert mapped.response.corrected_data == expected_data
    env.check_outcome(mapped)

    during_reset = await env.submit_data(
        DataRequest.from_mapping(
            {"data": DATA, "masks": DATA_MASKS, "reset": 1, "tag_enable": 1}
        )
    )
    assert during_reset.acceptance == "combinational_settled"
    assert during_reset.expected_data == expected_data
    assert during_reset.response.corrected_data == expected_data
    assert during_reset.response.corrected_tags == (0, 0, 0, 0)
    env.check_outcome(during_reset)
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejects_bad_request_before_touch_and_enforces_completion(env):
    await env.reset()
    with pytest.raises(TransactionValidationError, match="unknown field"):
        await env.submit_tag(
            {"tags": TAGS, "masks": TAG_MASKS, "enable": 1, "reset": 0, "ghost": 1}
        )
    assert env.stats["emitted"] == 0
    assert env.monitor.pending() == {"tag": 0, "comb": 0}

    outcome = await env.submit_tag(
        TagRequest.from_mapping(
            {"tags": TAGS, "masks": TAG_MASKS, "enable": 1, "reset": 0}
        )
    )
    assert outcome.completed is True
    with pytest.raises(AssertionError, match="unchecked transaction outcomes"):
        env.finish()
    env.check_outcome(outcome)
    env.finish()
    with pytest.raises(AssertionError, match="not an open transaction"):
        env.check_outcome(outcome)
