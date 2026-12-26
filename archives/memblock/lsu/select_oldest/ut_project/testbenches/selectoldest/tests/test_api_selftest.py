"""Self-checks for the SelectOldest transaction API boundary.

These tests are marked selftest + envcheck: they validate request encoding,
the emit/accept/response/complete lifecycle, the minimal legal transaction and
its independent expected, and completion-obligation enforcement.  They do not
touch physical pins directly and do not exercise the full feature-template
suite.
"""

import pytest

from env.bundle import FIELD_WIDTHS, LANE_COUNT, PAYLOAD_FIELDS, PayloadEncodingError
from transactions import LaneRequest, SelectResponse, SelectTransaction, SelectVector


def _lane(**overrides):
    payload = {field: 0 for field in PAYLOAD_FIELDS}
    payload.update(overrides)
    return payload


def _minimal_valid_lanes():
    """Port-syntax legal minimal vector: only lane 0 is valid.

    Producer reachability is not asserted (R-LEGAL-DOMAIN remains open); this
    is the documented minimal port-pressure transaction for basic API tests.
    """
    return [
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x10, robIdx_isFormer=0,
              exceptionVec_23=1, vaddr=0x1000, vaNeedExt=1, isHyper=0,
              gpaddr=0x2000, isForVSnonLeafPTE=1),
        _lane(valid=0, robIdx_flag=0, robIdx_value=0x20, robIdx_isFormer=0,
              vaddr=0x1001, gpaddr=0x2001),
        _lane(valid=0, robIdx_flag=0, robIdx_value=0x30, robIdx_isFormer=0,
              vaddr=0x1002, gpaddr=0x2002),
        _lane(valid=0, robIdx_flag=0, robIdx_value=0x40, robIdx_isFormer=0,
              vaddr=0x1003, gpaddr=0x2003),
    ]


def _all_invalid_lanes():
    return [
        _lane(valid=0, robIdx_flag=0, robIdx_value=0x50 + index,
              robIdx_isFormer=0, vaddr=0x3000 + index, gpaddr=0x4000 + index)
        for index in range(LANE_COUNT)
    ]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_types_validate_unknown_missing_and_range():
    good = _minimal_valid_lanes()[0]
    lane = LaneRequest(valid=good["valid"],
                       payload={f: good[f] for f in PAYLOAD_FIELDS})
    assert lane.valid == 1
    assert lane.width == 152
    with pytest.raises(TypeError):
        lane.payload["vaddr"] = 0

    missing = {f: good[f] for f in PAYLOAD_FIELDS if f != "vaddr"}
    with pytest.raises(PayloadEncodingError):
        LaneRequest(valid=1, payload=missing)
    unknown = {f: good[f] for f in PAYLOAD_FIELDS}
    unknown["unknown_field"] = 1
    with pytest.raises(PayloadEncodingError):
        LaneRequest(valid=1, payload=unknown)
    out_of_range = {f: good[f] for f in PAYLOAD_FIELDS}
    out_of_range["vaddr"] = 1 << FIELD_WIDTHS["vaddr"]
    with pytest.raises(PayloadEncodingError):
        LaneRequest(valid=1, payload=out_of_range)
    with pytest.raises(PayloadEncodingError):
        LaneRequest(valid=2, payload={f: good[f] for f in PAYLOAD_FIELDS})

    lanes = _minimal_valid_lanes()
    vector = SelectVector(tuple(lanes))
    assert len(vector.as_mappings()) == LANE_COUNT
    with pytest.raises(PayloadEncodingError):
        SelectVector(tuple(lanes[:3]))
    with pytest.raises(PayloadEncodingError):
        SelectVector(tuple(lanes[:3] + [{"valid": 0}]))
    with pytest.raises(PayloadEncodingError):
        SelectResponse(valid=1, payload=missing)
    with pytest.raises(PayloadEncodingError):
        SelectResponse(valid=1, payload=out_of_range)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_emit_accept_response_complete_are_distinct(env):
    vector = SelectVector(tuple(_minimal_valid_lanes()))
    handle = env.emit(vector)
    assert isinstance(handle, SelectTransaction)
    assert handle.emitted and not handle.accepted
    assert handle.response is None and handle.phase == "emitted"
    assert env.outstanding_count == 1

    # Emitting another request before capturing this response would overwrite
    # the combinational pins and lose the obligation, so it is rejected.
    with pytest.raises(RuntimeError):
        env.emit(SelectVector(tuple(_all_invalid_lanes())))

    env.accept(handle)
    assert handle.accepted and not handle.responded
    assert handle.phase == "accepted"
    assert handle.response is None

    response = env.response(handle)
    assert handle.responded and handle.phase == "responded"
    assert isinstance(response, SelectResponse)
    assert response.valid == 1
    assert response.payload["vaddr"] == 0x1000
    assert response.payload["robIdx_value"] == 0x10
    with pytest.raises(TypeError):
        response.payload["vaddr"] = 0
    assert env.response_of(handle) is response

    sample = env.complete(handle)
    assert handle.completed and handle.checked
    assert handle.phase == "completed"
    assert handle.expected["valid"] == 1
    assert handle.expected["selected_index"] == 0
    assert env.outstanding_count == 0
    assert sample.out_valid == 1
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_minimal_legal_transaction_and_independent_expected(env):
    lanes = _minimal_valid_lanes()
    vector = SelectVector(tuple(lanes))
    handle = env.submit(vector)
    response = env.response_of(handle)

    # Independent expectation 1: candidate reference model from request only.
    expected = env.expected_for(vector)
    assert expected["valid"] == 1
    assert expected["selected_index"] == 0
    # Independent expectation 2: simple fixed single-valid-lane property.
    assert response.valid == 1
    for field in PAYLOAD_FIELDS:
        assert response.payload[field] == lanes[0][field]
    assert handle.completed and env.checked_samples == env.applied_samples

    # All-invalid minimal transaction: valid=0 is an independent OR property;
    # io_out_bits is open (R-INVALID-BITS) and is not compared by the checker.
    invalid_handle = env.submit(SelectVector(tuple(_all_invalid_lanes())))
    assert invalid_handle.response.valid == 0
    assert invalid_handle.expected["valid"] == 0
    assert invalid_handle.completed
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_finish_reports_outstanding_emitted_transaction(env):
    vector = SelectVector(tuple(_minimal_valid_lanes()))
    env.emit(vector)
    assert env.outstanding_count == 1
    with pytest.raises(AssertionError) as excinfo:
        env.finish(require_all_checked=True)
    assert "completion obligation" in str(excinfo.value)
    assert env.closed
