"""Characterize the minimal full-write then same-ID read API path."""

import pytest

from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    CycleRequest,
    FullWrite,
    MaskedWrite,
    Phase,
    ReadRequest,
)


pytestmark = pytest.mark.api

HIGH_HALF = int("935AC60F" * 8, 16)
LOW_HALF = int("28D74BE1" * 8, 16)
EXPECTED_LINE = (HIGH_HALF << 256) | LOW_HALF


@pytest.mark.selftest
def test_cycle_mapping_requires_complete_exact_schema():
    """Mapping factories reject omitted, unknown, and non-mapping fields."""
    value = {
        "read": {"valid": False, "raw_id": 0},
        "w0": {"valid": False, "raw_id": 0, "data": 0, "beat_mask": 0},
        "w1": {"valid": False, "raw_id": 0, "data": 0},
        "reset": False,
    }
    assert CycleRequest.from_mapping(value) == CycleRequest()

    missing = dict(value)
    missing.pop("w1")
    with pytest.raises(ValueError, match=r"missing \['w1'\]"):
        CycleRequest.from_mapping(missing)

    unknown = {**value, "ready": True}
    with pytest.raises(ValueError, match=r"unknown \['ready'\]"):
        CycleRequest.from_mapping(unknown)

    nested_unknown = {**value, "w0": {**value["w0"], "ack": True}}
    with pytest.raises(ValueError, match=r"unknown \['ack'\]"):
        CycleRequest.from_mapping(nested_unknown)

    with pytest.raises(TypeError, match="cycle must be a mapping"):
        CycleRequest.from_mapping([])


@pytest.mark.selftest
@pytest.mark.parametrize(
    "factory,args,error,field",
    [
        (ReadRequest, (True, -1), ValueError, "read.raw_id"),
        (ReadRequest, (True, 1 << 8), ValueError, "read.raw_id"),
        (ReadRequest, (1, 0), TypeError, "read.valid"),
        (FullWrite, (True, 0, 1 << 512), ValueError, "write.data"),
        (MaskedWrite, (True, 0, 0, 1 << 2), ValueError, "w0.beat_mask"),
    ],
)
def test_transaction_fields_enforce_width_and_type(factory, args, error, field):
    """Constructors stay strict instead of truncating or coercing raw fields."""
    with pytest.raises(error) as caught:
        factory(*args)
    assert field in str(caught.value)

    with pytest.raises(TypeError, match="read must be ReadRequest"):
        CycleRequest(read=FullWrite(True, 0, 0))


@pytest.mark.scenario("S-R-OLD")
@pytest.mark.asyncio
async def test_w1_full_write_then_read_same_id(mshr_buffer_env):
    """Sample one w1 write and one read of slot 3 on separate rising edges."""
    write_request = CycleRequest(w1=FullWrite(valid=True, raw_id=0x03, data=EXPECTED_LINE))
    read_request = CycleRequest(read=ReadRequest(valid=True, raw_id=0x03))

    async with mshr_buffer_env as agent:
        write_observation = await agent.transact(write_request)
        write_snapshot = write_observation.snapshot
        assert write_snapshot.phase is Phase.EDGE_SETTLED
        assert write_snapshot.edge == 1
        assert write_snapshot.inputs.reset is False
        assert write_snapshot.inputs.w0.valid is False
        assert write_snapshot.inputs.w1.valid is True
        assert write_snapshot.inputs.w1.raw_id == 0x03
        assert write_snapshot.inputs.w1.data == EXPECTED_LINE
        assert write_snapshot.inputs.read.valid is False
        assert write_observation.request_offered is True
        assert write_observation.accepted is None
        assert write_observation.response_sampled is True

        read_observation = await agent.transact(read_request)
        read_snapshot = read_observation.snapshot
        assert read_snapshot.phase is Phase.EDGE_SETTLED
        assert read_snapshot.edge == 2
        assert read_snapshot.inputs.reset is False
        assert read_snapshot.inputs.w0.valid is False
        assert read_snapshot.inputs.w1.valid is False
        assert read_snapshot.inputs.read.valid is True
        assert read_snapshot.inputs.read.raw_id == 0x03
        assert read_observation.request_offered is True
        assert read_observation.accepted is None
        assert read_observation.response_sampled is True
        assert read_observation.expected == EXPECTED_LINE
        assert read_observation.compared_bits == 512
        assert read_observation.comparison_passed is True

        await agent.finish(timeout_cycles=1, observe_cycles=0)
