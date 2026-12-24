"""Stable transaction-API self-check for ``DummyDPICWrapper_PhyFpRegState``.

These are facility self-checks (``selftest`` + ``envcheck``): they prove the
admission boundary rejects unknown/missing fields, and that the public API keeps
the request/emit, accept, response and finish phases distinct.  The tests call
only the environment API; they never write physical pins or call ``Step``.

They do **not** prove DUT forwarding: the DPI boundary is unobservable in this
build, so the response phase is ``INCOMPLETE`` by contract.
"""

import pytest

from suites.backend.fp_region.testbenches.dummy_dpic_wrapper import coverage as cov  # noqa: F401  (kept alongside the env self-check family)
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env import checker as checker_mod
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.environment import EnvironmentError
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.transactions import (
    STIMULUS_FIELDS,
    Emission,
    Stimulus,
    TransactionError,
)


def _values(seed: int) -> tuple[int, ...]:
    return tuple(
        ((index + 1) * 0x0101010101010101 ^ seed) & ((1 << 64) - 1)
        for index in range(256)
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_stimulus_mapping_rejects_unknown_and_missing_fields():
    valid = {"reset": 0, "values": (0,) * 256, "coreid": 0}
    stimulus = Stimulus.from_mapping(valid)
    assert stimulus == Stimulus.minimal()
    assert STIMULUS_FIELDS == frozenset(valid)

    with_unknown = dict(valid)
    with_unknown["resett"] = 0
    with pytest.raises(TransactionError) as unknown_error:
        Stimulus.from_mapping(with_unknown)
    assert "unknown" in str(unknown_error.value)

    with_missing = dict(valid)
    with_missing.pop("coreid")
    with pytest.raises(TransactionError) as missing_error:
        Stimulus.from_mapping(with_missing)
    assert "missing" in str(missing_error.value)

    with pytest.raises(TransactionError):
        Stimulus.from_mapping("not a mapping")  # type: ignore[arg-type]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_stimulus_domain_validation_still_applies():
    with pytest.raises(TransactionError):
        Stimulus(reset=0, values=(0,) * 255, coreid=0)
    with pytest.raises(TransactionError):
        Stimulus(reset=0, values=(0,) * 256, coreid=0x100)
    with pytest.raises(TransactionError):
        Stimulus(reset=2, values=(0,) * 256, coreid=0)
    with pytest.raises(TransactionError):
        Stimulus(reset=0, values=(0,) * 255 + (1 << 64,), coreid=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_emit_accept_respond_conclude_and_finish_are_distinct(dummy_dpic_wrapper__env):
    env = dummy_dpic_wrapper__env
    values = _values(0x4000)

    emission = env.emit(values, 0x80)
    assert isinstance(emission, Emission)
    assert emission.sequence == 1
    assert emission.request.values == values
    # Emit only records the offered request; no edge has been observed yet.
    assert env.checker.pending == 1

    acceptance = await env.accept(emission)
    assert acceptance.emission is emission
    assert acceptance.accepted is True
    assert acceptance.suppressed is False
    assert acceptance.snapshot.values == values
    assert acceptance.snapshot.coreid == 0x80
    assert acceptance.snapshot.reset == 0

    response = env.respond(acceptance)
    assert response.present is False
    assert response.calls is None
    assert "DIFFTEST" in response.reason

    result = env.conclude(acceptance, response)
    assert result.pin_echo_status == checker_mod.PASS
    assert result.call_boundary_status == checker_mod.INCOMPLETE

    summary = await env.finish()
    assert summary.offered == 1
    assert summary.observed == 1
    assert summary.pin_echo_pass == 1
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == 1
    assert summary.endpoint_present is False
    assert summary.status == checker_mod.INCOMPLETE


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_suppressed_edge_and_outstanding_emission_guard(dummy_dpic_wrapper__env):
    env = dummy_dpic_wrapper__env
    with pytest.raises(EnvironmentError):
        await env.accept()

    emission = env.request(_values(0x5000), 0x01, reset=1)

    with pytest.raises(EnvironmentError):
        env.emit(_values(0x5001), 0x02)

    acceptance = await env.accept()
    assert acceptance.emission is emission
    assert acceptance.accepted is False
    assert acceptance.suppressed is True
    assert acceptance.snapshot.reset == 1

    result = env.conclude(acceptance)
    assert result.pin_echo_status == checker_mod.PASS
    assert result.call_boundary_status == checker_mod.INCOMPLETE

    summary = await env.finish()
    assert summary.offered == 1
    assert summary.observed == 1
    assert summary.status == checker_mod.INCOMPLETE
