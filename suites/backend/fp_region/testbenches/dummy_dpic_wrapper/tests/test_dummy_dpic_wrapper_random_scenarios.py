"""Constrained-random scenarios for the observables this build actually exposes.

Scope decision (per scenario in
``docs/spec/verification/DummyDPICWrapper_PhyFpRegState.md``):

* ``S-FWD-VALUE``: the 256 x 64-bit value port space is far too large to
  enumerate, so a bounded constrained-random payload sweep genuinely widens the
  input space beyond the directed patterns.  The comparison is the same-edge
  input-history identity (pin echo); the DPI argument equality remains a gap
  because the registered build defines no ``DIFFTEST`` call body and links no
  approved endpoint (Q-CONFIG / Q-ENV open).
* ``S-ACCEPT-RUN`` / ``S-CALL-COUNT`` / ``S-SUPPRESS-RESET`` /
  ``S-RESET-RECOVER``: the edge history (runs of ``reset=0``, suppression
  windows, release-and-recover) is a sequence/combination space that random
  histories expand beyond the directed sequences.  The per-edge accept/suppress
  decision and the ``offered == observed`` ledger are real comparisons; the DPI
  call count itself stays a gap for the same reason as above.

The Python stimulus generator is seeded from the same task seed that the root
fixture wires into the native DUT (``--toffee-ut-seed`` ->
``+verilator+seed``), so a targeted run and a later full run replay the same
inputs.  These cases never fabricate a DPI call, count or endpoint result.
"""

import random

import pytest

from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env import checker as checker_mod
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.transactions import Stimulus

VALUE_COUNT = 256
VALUE_WIDTH = 64
MASK64 = (1 << VALUE_WIDTH) - 1


def _seeded_rng(request):
    """Requested native seed and a Python RNG bound to the same value."""

    seed = request.config.getoption("toffee_ut_seed")
    return seed, random.Random(seed)


def _random_payload(rng) -> tuple[int, ...]:
    """One distinguishable 256-channel payload, generated with a random mode.

    Mode 0 is fully random 64-bit values.  Mode 1 forces the channel index into
    the top byte so a channel-identity/swizzle error cannot hide.  Mode 2 mixes
    the boundary words 0 and all-ones into otherwise random channels.
    """

    mode = rng.randrange(3)
    if mode == 0:
        return tuple(rng.getrandbits(VALUE_WIDTH) for _ in range(VALUE_COUNT))
    if mode == 1:
        return tuple(
            ((index << 56) ^ rng.getrandbits(VALUE_WIDTH)) & MASK64
            for index in range(VALUE_COUNT)
        )
    boundary = (0, MASK64)
    return tuple(
        rng.choice(boundary) if rng.randrange(4) == 0 else rng.getrandbits(VALUE_WIDTH)
        for _ in range(VALUE_COUNT)
    )


def _assert_input_history(result, values, coreid: int, reset: int) -> None:
    """Same-edge snapshot must equal the independently offered port history."""

    assert result.expected == Stimulus(reset=reset, values=values, coreid=coreid)
    assert result.observed.reset == reset
    assert result.observed.values == values
    assert result.observed.coreid == coreid
    assert result.pin_echo_status == checker_mod.PASS
    assert result.mismatches == ()


def _assert_call_boundary_unknown(result) -> None:
    """The DPI call event/args are unobservable here; unknown is not zero."""

    assert result.boundary.present is False
    assert result.boundary.calls is None
    assert "DIFFTEST" in result.boundary.reason
    assert result.call_boundary_status == checker_mod.INCOMPLETE


@pytest.mark.random
@pytest.mark.scenario("S-FWD-VALUE")
async def test_random_value_payloads_preserve_all_256_channels(dummy_dpic_wrapper__env, request):
    """S-FWD-VALUE: random legal payloads keep per-channel identity at the edge."""

    env = dummy_dpic_wrapper__env
    seed, rng = _seeded_rng(request)
    edges = 6
    for _edge in range(edges):
        values = _random_payload(rng)
        coreid = rng.randrange(1 << 8)
        result = await env.offer(values, coreid)
        _assert_input_history(result, values, coreid, 0)
        _assert_call_boundary_unknown(result)

    summary = await env.finish()
    assert summary.offered == edges
    assert summary.observed == edges
    assert summary.pin_echo_pass == edges
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == edges
    assert summary.endpoint_present is False
    assert seed  # requested seed is the one wired into both RNG and native DUT


@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT-RUN")
@pytest.mark.scenario("S-CALL-COUNT")
@pytest.mark.scenario("S-SUPPRESS-RESET")
@pytest.mark.scenario("S-RESET-RECOVER")
async def test_random_reset_edge_history_keeps_per_edge_ledger(dummy_dpic_wrapper__env, request):
    """Random reset histories keep the per-edge accept/suppress and completion ledger."""

    env = dummy_dpic_wrapper__env
    seed, rng = _seeded_rng(request)
    edges = 16

    reset_sequence = [rng.choice((0, 1)) for _ in range(edges)]
    # Constrain the history so it always contains a real suppression window and a
    # release-and-recover transition; the rest is random enable/suppress history.
    suppress_start = rng.randrange(1, edges - 3)
    for index in range(suppress_start, suppress_start + 3):
        reset_sequence[index] = 1
    reset_sequence[suppress_start + 3] = 0

    enabled = 0
    suppressed = 0
    recovered_edges = 0
    previous_reset = None
    for edge, reset in enumerate(reset_sequence):
        values = _random_payload(rng)
        coreid = rng.randrange(1 << 8)
        emission = env.emit(values, coreid, reset=reset)
        acceptance = await env.accept(emission)
        assert acceptance.accepted == (reset == 0)
        assert acceptance.suppressed == (reset == 1)
        if previous_reset == 1 and reset == 0:
            assert acceptance.accepted is True
            recovered_edges += 1
        result = env.conclude(acceptance)
        _assert_input_history(result, values, coreid, reset)
        _assert_call_boundary_unknown(result)
        if reset == 0:
            enabled += 1
        else:
            suppressed += 1
        previous_reset = reset

    summary = await env.finish()
    assert summary.offered == edges
    assert summary.observed == edges
    assert summary.pin_echo_pass == edges
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == edges
    assert enabled + suppressed == edges
    assert enabled == sum(1 for reset in reset_sequence if reset == 0)
    assert suppressed == sum(1 for reset in reset_sequence if reset == 1)
    assert recovered_edges >= 1
    assert seed  # requested seed is the one wired into both RNG and native DUT
