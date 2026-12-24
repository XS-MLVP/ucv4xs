"""Strict transaction-API boundary checks and one minimal real-DUT receipt.

The construction checks reject out-of-domain encodings, non-prefix input,
unknown keys and missing required fields at the environment boundary.  The
real-DUT node proves only the API wiring and the offered/accepted/responded/
completed separation for one minimal legal transaction; it is not full
functional verification and does not claim DUT coverage.
"""

import pytest

from suites.backend.ctrl.testbenches.trace.env.transactions import (
    BLOCK_COUNT,
    InputRequest,
    OfferReceipt,
    OutputCycle,
    RobBlock,
    idle_block,
    idle_request,
    request_with_blocks,
    valid_block,
    validate_prefix,
)

pytestmark = pytest.mark.selftest


def test_valid_block_accepts_legal_fields():
    block = valid_block(ftqIdx=3, ftqOffset=2, itype=1, iretire=5, ilastsize=1)
    assert block.as_dict() == {
        "valid": 1,
        "ftqIdx": 3,
        "ftqOffset": 2,
        "itype": 1,
        "iretire": 5,
        "ilastsize": 1,
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("ftqIdx", 64),
        ("ftqOffset", 32),
        ("itype", 16),
        ("iretire", 32),
        ("ilastsize", 2),
    ],
)
def test_out_of_width_fields_are_rejected(field, value):
    kwargs = dict(ftqIdx=1, ftqOffset=1, itype=1, iretire=1, ilastsize=1)
    kwargs[field] = value
    with pytest.raises(ValueError, match="does not fit"):
        valid_block(**kwargs)


def test_non_integer_field_is_rejected():
    with pytest.raises(TypeError, match="must be an integer"):
        valid_block(ftqIdx=True, ftqOffset=0, itype=0, iretire=0, ilastsize=0)


def test_unknown_and_missing_block_fields_are_rejected():
    good = {
        "valid": 1,
        "ftqIdx": 1,
        "ftqOffset": 1,
        "itype": 1,
        "iretire": 1,
        "ilastsize": 1,
    }
    with pytest.raises(ValueError, match="unknown field"):
        RobBlock.from_mapping({**good, "extra": 0})
    with pytest.raises(ValueError, match="missing required field"):
        RobBlock.from_mapping({k: v for k, v in good.items() if k != "iretire"})


def test_non_prefix_is_rejected():
    blocks = [idle_block() for _ in range(BLOCK_COUNT)]
    blocks[1] = valid_block(1, 0, 1, 1, 0)
    with pytest.raises(ValueError, match="non-contiguous"):
        validate_prefix(blocks)


def test_request_requires_all_fields():
    blocks = tuple(idle_block() for _ in range(BLOCK_COUNT))
    with pytest.raises(TypeError):
        InputRequest(blocks=blocks)
    with pytest.raises(TypeError):
        InputRequest(blocks=blocks, enable=1)


def test_request_from_mapping_rejects_unknown_and_missing():
    blocks = [idle_block().as_dict() for _ in range(BLOCK_COUNT)]
    good = {"blocks": blocks, "enable": 1, "stall": 0}
    with pytest.raises(ValueError, match="unknown field"):
        InputRequest.from_mapping({**good, "bogus": 1})
    with pytest.raises(ValueError, match="missing required field"):
        InputRequest.from_mapping({"blocks": blocks, "enable": 1})


def test_request_control_widths_are_rejected():
    blocks = tuple(idle_block() for _ in range(BLOCK_COUNT))
    with pytest.raises(ValueError, match="does not fit"):
        InputRequest(blocks=blocks, enable=2, stall=0)
    with pytest.raises(ValueError, match="does not fit"):
        InputRequest(blocks=blocks, enable=1, stall=2)


def test_request_with_blocks_pads_only_the_invalid_tail():
    request = request_with_blocks([valid_block(1, 0, 1, 1, 0)])
    assert len(request.blocks) == BLOCK_COUNT
    assert request.blocks[0].valid == 1
    assert all(not block.valid for block in request.blocks[1:])
    with pytest.raises(ValueError, match="at most"):
        request_with_blocks([valid_block(1, 0, 1, 1, 0)] * (BLOCK_COUNT + 1))


def test_idle_request_is_all_invalid():
    request = idle_request()
    assert all(not block.valid for block in request.blocks)
    assert request.enable == 1
    assert request.stall == 0


@pytest.mark.api
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_minimal_api_receipt_separates_states(trace__env):
    env = trace__env
    receipt = await env.offer_block(
        ftqIdx=3, ftqOffset=2, itype=1, iretire=5, ilastsize=1
    )
    assert isinstance(receipt, OfferReceipt)
    assert receipt.offered_blocks == 1
    assert receipt.captured_blocks == 1
    assert isinstance(receipt.snapshot, OutputCycle)

    # The driver returning and the ingress capture are not group acceptance:
    # the group is formed from the captured ingress at the following edge.
    assert receipt.accepted_ids == ()
    assert receipt.completed_ids == ()
    assert receipt.outstanding_ids == ()
    assert env.offered_block_count == 1
    assert env.accepted_ids == set()

    formed = await env.idle()
    assert len(formed.accepted_ids) == 1
    accepted = set(formed.accepted_ids)
    assert set(formed.completed_ids) <= accepted
    assert set(formed.outstanding_ids) <= accepted
    assert env.accepted_ids == accepted

    await env.finish()
    assert env.completed_ids == accepted
    assert env.responded_ids >= accepted
    assert env.outstanding_ids == set()


@pytest.mark.asyncio
async def test_offer_rejects_non_request(trace__env):
    env = trace__env
    with pytest.raises(TypeError, match="InputRequest"):
        await env.offer({"blocks": []})
