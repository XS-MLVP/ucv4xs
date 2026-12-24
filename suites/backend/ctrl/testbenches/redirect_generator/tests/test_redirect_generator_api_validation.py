"""Basic transaction API legal-domain negative controls (Stage 9).

Each case proves that an illegal request or an out-of-order lifecycle call is
rejected explicitly. No case relies on zero-fill, guessing or a physical pin
write, and every accepted emission is settled so the environment finish
obligation remains honest.
"""

import pytest

from suites.backend.ctrl.testbenches.redirect_generator.env.api import (
    DuplicateDriveError,
    DuplicateFieldError,
    IllegalFieldValueError,
    MissingFieldError,
    OutstandingResponseError,
    Request,
    ResponseNotReadyError,
    RequestStateError,
    TransactionAPI,
    UnknownFieldError,
    minimal_exu_payload,
)


def _payload(**overrides):
    payload = minimal_exu_payload()
    payload.update(overrides)
    return payload


@pytest.mark.selftest
def test_unknown_field_rejected():
    payload = _payload()
    payload["not_a_field"] = 0
    with pytest.raises(UnknownFieldError):
        Request(exu=payload)


@pytest.mark.selftest
def test_physical_pin_name_rejected():
    payload = _payload()
    payload["io_oldestExuRedirect_bits_pc"] = payload["pc"]
    with pytest.raises(UnknownFieldError):
        Request(exu=payload)


@pytest.mark.selftest
def test_missing_field_rejected():
    payload = _payload()
    del payload["target"]
    with pytest.raises(MissingFieldError):
        Request(exu=payload)


@pytest.mark.selftest
def test_out_of_range_rejected():
    with pytest.raises(IllegalFieldValueError):
        Request(exu=_payload(robIdx_value=1 << 8))


@pytest.mark.selftest
def test_non_integer_rejected():
    with pytest.raises(IllegalFieldValueError):
        Request(exu=_payload(pc="0x1000"))


@pytest.mark.selftest
def test_duplicate_canonical_and_alias_rejected():
    payload = _payload()
    payload["attribute.branchType"] = 1
    with pytest.raises(DuplicateFieldError):
        Request(exu=payload)


@pytest.mark.selftest
def test_dotted_alias_equivalent_to_canonical():
    payload = _payload()
    del payload["attribute_branchType"]
    payload["attribute.branchType"] = 2
    request = Request(exu=payload)
    assert request.exu["attribute_branchType"] == 2


@pytest.mark.selftest
async def test_duplicate_emit_rejected(redirect_generator__env):
    env = redirect_generator__env
    api = TransactionAPI(env)
    await api.reset()
    emission = await api.emit(exu=minimal_exu_payload())
    with pytest.raises(DuplicateDriveError):
        await api.emit(exu=minimal_exu_payload())
    await api.accept(emission)
    api.response(emission)
    await api.finish()


@pytest.mark.selftest
async def test_response_before_accept_rejected(redirect_generator__env):
    env = redirect_generator__env
    api = TransactionAPI(env)
    await api.reset()
    emission = await api.emit(exu=minimal_exu_payload())
    with pytest.raises(ResponseNotReadyError):
        api.response(emission)
    await api.accept(emission)
    api.response(emission)
    await api.finish()


@pytest.mark.selftest
async def test_finish_reports_unconsumed_response(redirect_generator__env):
    env = redirect_generator__env
    api = TransactionAPI(env)
    await api.reset()
    emission = await api.emit(exu=minimal_exu_payload())
    await api.accept(emission)
    with pytest.raises(OutstandingResponseError):
        await api.finish()
    api.response(emission)
    await api.finish()


@pytest.mark.selftest
async def test_accept_rejects_new_source_on_response_cycle(redirect_generator__env):
    env = redirect_generator__env
    api = TransactionAPI(env)
    await api.reset()
    emission = await api.emit(exu=minimal_exu_payload())
    with pytest.raises(RequestStateError):
        await api.accept(
            emission,
            response_inputs=Request(exu=minimal_exu_payload()),
        )
    await api.accept(emission)
    api.response(emission)
    await api.finish()
