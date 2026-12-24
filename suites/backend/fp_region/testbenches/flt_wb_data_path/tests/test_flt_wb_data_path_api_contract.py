"""Transaction-API contract self-checks (not DUT functional credit).

These nodes verify the API boundary only:

* a request mapping must carry exactly the four declared fields, so unknown or
  missing keys are rejected instead of being zero-filled;
* field values must fit their real port widths;
* the legal-domain validator accepts single-source and compatible
  same-destination merge frames and rejects the OPEN-ENV-01 conflicting
  double-source frame;
* the real-DUT API wiring separates emission (``emit``), acceptance
  (``accept``) and the one-cycle registered response (``response``).

They are marked ``selftest`` + ``envcheck`` so their PASS is not counted as a
functional scenario. No functional template is executed here.
"""

import pytest

from suites.backend.fp_region.testbenches.flt_wb_data_path.env.transaction import (
    FieldRangeError,
    IllegalRequestError,
    MissingFieldError,
    SOURCE_PORTS,
    SourceRequest,
    UnknownFieldError,
    UnknownSourceError,
    validate_request_batch,
)


def _idle_state():
    return {source: (0, 0, 0) for source in SOURCE_PORTS}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_rejects_unknown_and_missing_fields():
    with pytest.raises(UnknownFieldError):
        SourceRequest.from_mapping(
            {"source": "eu1_1", "wen": 1, "pdest": 1, "data": 2, "extra": 3}
        )
    with pytest.raises(MissingFieldError):
        SourceRequest.from_mapping({"source": "eu1_1", "wen": 1, "pdest": 1})
    with pytest.raises(UnknownSourceError):
        SourceRequest.from_mapping(
            {"source": "eu9_9", "wen": 1, "pdest": 1, "data": 2}
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_field_ranges():
    with pytest.raises(FieldRangeError):
        SourceRequest("eu1_1", wen=2, pdest=0, data=0)
    with pytest.raises(FieldRangeError):
        SourceRequest("eu1_1", wen=1, pdest=1 << 8, data=0)
    with pytest.raises(FieldRangeError):
        SourceRequest("eu1_1", wen=1, pdest=0, data=1 << 64)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_merge_legal_domain_validation():
    validate_request_batch(_idle_state(), [SourceRequest("eu0_2", 1, 0x11, 0xAAAA)])

    compatible = [
        SourceRequest("eu0_2", 1, 0x22, 0x5555),
        SourceRequest("eu1_0", 1, 0x22, 0x5555),
    ]
    validate_request_batch(_idle_state(), compatible)

    with pytest.raises(IllegalRequestError):
        validate_request_batch(
            _idle_state(),
            [
                SourceRequest("eu0_2", 1, 0x22, 0x5555),
                SourceRequest("eu1_0", 1, 0x33, 0x6666),
            ],
        )
    with pytest.raises(IllegalRequestError):
        validate_request_batch(
            _idle_state(),
            [SourceRequest("eu1_1", 1, 1, 2), SourceRequest("eu1_1", 1, 1, 2)],
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_transaction_api_emit_accept_response(flt_wb_data_path__env):
    env = flt_wb_data_path__env
    await env.reset()
    request = SourceRequest(
        source="eu1_1", wen=1, pdest=0x33, data=0x0123456789ABCDEF
    )
    assert env.emit(request) == request

    samples = await env.accept(2)
    assert samples[-1].inputs["eu1_1"] == (1, 0x33, 0x0123456789ABCDEF)

    response = env.response(1)
    assert response == env.registered(1)
    assert (response.wen, response.pdest, response.data) == (
        1,
        0x33,
        0x0123456789ABCDEF,
    )
    assert env.bypass_response(1) == 0x0123456789ABCDEF

    status = await env.finish()
    assert status.failed == 0
    assert status.checked > 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_missing_field_and_conflicting_merge(flt_wb_data_path__env):
    env = flt_wb_data_path__env
    await env.reset()
    with pytest.raises(MissingFieldError):
        env.emit({"source": "eu1_1", "wen": 1, "pdest": 0})

    env.emit(SourceRequest("eu0_2", 1, 0x01, 0xAAAA))
    with pytest.raises(IllegalRequestError):
        env.emit(SourceRequest("eu1_0", 1, 0x02, 0xBBBB))
