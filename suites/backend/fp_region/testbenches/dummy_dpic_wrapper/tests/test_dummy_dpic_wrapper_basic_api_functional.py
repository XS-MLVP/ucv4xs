"""Real-DUT basic transaction API functional cases (``@pytest.mark.api``).

Each case drives the registered native DUT through the stable environment
transaction API (``emit``/``request`` -> ``accept`` -> ``respond`` ->
``conclude`` -> ``finish``) with a legal complete payload and compares the
observed rising-edge snapshot against the independently recorded offered input
history.  These cases check the *acceptance decision* (``accepted = ~reset``),
the same-edge snapshot identity (all 256 values, coreid and reset), the honest
first response, and the bounded completion ledger (``offered == observed``).

Boundary: the registered build defines no ``DIFFTEST`` and links no approved DPI
endpoint recorder (open Q-CONFIG / Q-ENV), so the DPI call body is compiled out.
``respond`` therefore honestly reports ``present=False`` and the call-boundary
status stays ``INCOMPLETE``; it is never fabricated into a PASS or a zero-call.
Consequently these cases exercise the transaction API and the input-history
comparison, not the DPI forwarding semantics of R-FORWARD-VALUE /
R-FORWARD-COREID / R-CALL-COUNT, which remain open and are not claimed here.
"""

import pytest

from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env import checker as checker_mod
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.checker import CheckerIncompleteError
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.transactions import Stimulus


def _values(seed: int) -> tuple[int, ...]:
    return tuple(
        ((index + 1) * 0x0101010101010101 ^ seed) & ((1 << 64) - 1)
        for index in range(256)
    )


def _assert_absent_first_response(response) -> None:
    """The honest response phase: no endpoint, calls unknown, never a fake zero."""

    assert response.present is False
    assert response.calls is None
    assert "DIFFTEST" in response.reason


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-SINGLE")
async def test_single_valid_edge_is_accepted_and_compared(dummy_dpic_wrapper__env):
    """One legal ``reset=0`` edge: accepted, snapshot matches history, bounded."""

    env = dummy_dpic_wrapper__env
    values = _values(0xA100)
    emission = env.emit(values, 0x00)
    assert isinstance(emission, object)
    assert emission.sequence == 1
    assert emission.request == Stimulus(reset=0, values=values, coreid=0x00)
    # emit only records the offered request; no edge has been accepted yet.
    assert env.checker.pending == 1

    acceptance = await env.accept(emission)
    assert acceptance.emission is emission
    assert acceptance.accepted is True
    assert acceptance.suppressed is False
    snapshot = acceptance.snapshot
    assert snapshot.reset == 0
    assert snapshot.values == values
    assert snapshot.coreid == 0x00

    response = env.respond(acceptance)
    _assert_absent_first_response(response)

    result = env.conclude(acceptance, response)
    assert result.pin_echo_status == checker_mod.PASS
    assert result.call_boundary_status == checker_mod.INCOMPLETE
    assert result.mismatches == ()

    summary = await env.finish()
    assert summary.offered == 1
    assert summary.observed == 1
    assert summary.pin_echo_pass == 1
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == 1
    assert summary.endpoint_present is False
    assert env.checker.pending == 0


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-RUN")
async def test_consecutive_valid_edges_each_observed_once(dummy_dpic_wrapper__env):
    """Several distinguishable ``reset=0`` edges: each per-edge snapshot matches."""

    env = dummy_dpic_wrapper__env
    payloads = [(index, _values(0xA200 + index)) for index in range(4)]
    results = []
    for edge, (coreid, values) in enumerate(payloads):
        result = await env.offer(values, coreid)
        assert result.expected == Stimulus(reset=0, values=values, coreid=coreid)
        assert result.observed.values == values
        assert result.observed.coreid == coreid
        assert result.observed.reset == 0
        assert result.pin_echo_status == checker_mod.PASS
        assert result.call_boundary_status == checker_mod.INCOMPLETE
        assert result.mismatches == ()
        results.append(result)

    # Distinct sequence ids and no extra sampling: one observation per edge.
    sequences = [result.sequence for result in results]
    assert sequences == sorted(sequences)
    assert len(set(sequences)) == len(payloads)

    summary = await env.finish()
    assert summary.offered == len(payloads)
    assert summary.observed == len(payloads)
    assert summary.pin_echo_pass == len(payloads)
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == len(payloads)


@pytest.mark.api
@pytest.mark.scenario("S-SUPPRESS-RESET")
async def test_reset_window_edges_are_suppressed(dummy_dpic_wrapper__env):
    """Held ``reset=1`` edges are suppressed and still settle exactly once."""

    env = dummy_dpic_wrapper__env
    for edge in range(3):
        values = _values(0xB000 + edge)
        emission = env.emit(values, 0x10, reset=1)
        acceptance = await env.accept(emission)
        assert acceptance.accepted is False
        assert acceptance.suppressed is True
        assert acceptance.snapshot.reset == 1
        assert acceptance.snapshot.values == values
        assert acceptance.snapshot.coreid == 0x10
        result = env.conclude(acceptance)
        assert result.pin_echo_status == checker_mod.PASS
        assert result.call_boundary_status == checker_mod.INCOMPLETE

    summary = await env.finish()
    assert summary.offered == 3
    assert summary.observed == 3
    assert summary.pin_echo_fail == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESET-RECOVER")
async def test_first_valid_edge_after_reset_release(dummy_dpic_wrapper__env):
    """After a suppressed window the first ``reset=0`` edge is accepted again."""

    env = dummy_dpic_wrapper__env
    suppressed = []
    for edge in range(2):
        emission = env.emit(_values(0xC000 + edge), 0x22, reset=1)
        acceptance = await env.accept(emission)
        suppressed.append(acceptance.accepted)
        env.conclude(acceptance)

    recovered_values = _values(0xC010)
    emission = env.emit(recovered_values, 0x22, reset=0)
    acceptance = await env.accept(emission)
    recovered = acceptance.accepted
    assert acceptance.snapshot.reset == 0
    assert acceptance.snapshot.values == recovered_values
    result = env.conclude(acceptance)
    assert result.pin_echo_status == checker_mod.PASS

    assert suppressed == [False, False]
    assert recovered is True

    summary = await env.finish()
    assert summary.offered == 3
    assert summary.observed == 3
    assert summary.pin_echo_pass == 3


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-SINGLE")
async def test_finish_refuses_to_fabricate_an_unobserved_edge(dummy_dpic_wrapper__env):
    """Bounded completion: an emitted-but-unobserved edge is debt, not PASS."""

    env = dummy_dpic_wrapper__env
    env.emit(_values(0xD000), 0x01)
    with pytest.raises(CheckerIncompleteError):
        await env.finish()
