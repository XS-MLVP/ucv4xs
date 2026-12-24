"""Real per-scenario cases for the remaining active scenarios.

This module is the registered entry point for every active scenario in
``docs/spec/verification/DummyDPICWrapper_PhyFpRegState.md`` that is *not*
implemented in ``test_basic_api_functional.py``.  Each case:

* is associated with its real scenario ID through ``@pytest.mark.scenario``;
* drives a legal precondition/stimulus through the stable transaction API
  (``emit``/``accept``/``conclude``/``finish``);
* compares the observed rising-edge input snapshot with the independently
  recorded offered input history (256 values by channel index, the 8-bit core
  id bit pattern, the reset level) -- real field comparison, not a model
  self-test;
* settles the ``offered == observed`` completion ledger in ``finish``.

Honest boundary (Q-CONFIG / Q-ENV still open): the registered build defines no
``DIFFTEST`` macro and links no approved ``v_difftest_PhyFpRegState`` endpoint,
so the DPI call body is compiled out.  The DPI call event and the 257 (256 value
+ coreid) actual arguments are therefore **unobservable** (``present=False``),
which is an unknown -- not a verified zero.  These cases exercise the legal
stimulus, the same-edge input-history comparison and the completion obligation;
they assert the honest ``INCOMPLETE`` call-boundary status and never claim
R-FORWARD-VALUE / R-FORWARD-COREID / R-CALL-COUNT / R-ENV-LINK as proven.
Pin echo is explicitly not treated as a DPI-forwarding proof.

Already covered elsewhere (association only, not rewritten here):
``test_basic_api_functional.py`` covers ``S-ACCEPT-SINGLE``, ``S-ACCEPT-RUN``,
``S-SUPPRESS-RESET`` and ``S-RESET-RECOVER``.
"""

import pytest

from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env import checker as checker_mod
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.transactions import Stimulus

VALUE_COUNT = 256
MASK64 = (1 << 64) - 1


def _edge_payload(seed: int) -> tuple[int, ...]:
    """Distinct, in-range 64-bit payload with one identity per channel."""

    return tuple(((index + 1) * 0x0101010101010101 ^ seed) & MASK64 for index in range(VALUE_COUNT))


def _value_patterns() -> list[tuple[str, tuple[int, ...]]]:
    """The distinguishable value patterns required by S-FWD-VALUE.

    The oracle is the injected port history; these patterns are chosen to make
    truncation, swizzle and adjacent-channel wiring errors visible.
    """

    all_zero = (0,) * VALUE_COUNT
    all_one = (MASK64,) * VALUE_COUNT
    channel_id = tuple(range(VALUE_COUNT))
    single_bit_walk = tuple(1 << (index % 64) for index in range(VALUE_COUNT))
    adjacent_diff: list[int] = []
    accumulator = 0
    for index in range(VALUE_COUNT):
        accumulator ^= 1 << (index % 64)
        adjacent_diff.append(accumulator)
    all_same = (0xDEADBEEFCAFEBABE,) * VALUE_COUNT
    return [
        ("all_zero", all_zero),
        ("all_one", all_one),
        ("channel_id_increment", channel_id),
        ("single_bit_walk", single_bit_walk),
        ("adjacent_one_bit_diff", tuple(adjacent_diff)),
        ("all_same_nonzero", all_same),
    ]


def _assert_input_history(result, values, coreid: int, reset: int) -> None:
    """Compare the observed same-edge snapshot with the independent history."""

    assert result.expected == Stimulus(reset=reset, values=values, coreid=coreid)
    assert result.observed.reset == reset
    assert result.observed.values == values
    assert result.observed.coreid == coreid
    assert result.pin_echo_status == checker_mod.PASS
    assert result.mismatches == ()


def _assert_call_boundary_unknown(result) -> None:
    """The DPI call event/args are unobservable in this build (honest gap)."""

    assert result.boundary.present is False
    assert result.boundary.calls is None
    assert "DIFFTEST" in result.boundary.reason
    assert result.call_boundary_status == checker_mod.INCOMPLETE


@pytest.mark.api
@pytest.mark.scenario("S-FWD-VALUE")
async def test_accepted_edge_forwards_all_256_value_arguments(dummy_dpic_wrapper__env):
    """S-FWD-VALUE: legal 256-value patterns; same-edge input-history check.

    Legal stimulus: with reset released (``reset=0``), the producer drives the
    256 ``io_bits_value_i`` ports with distinguishable 64-bit patterns (all-0,
    all-1, per-channel unique increment, single-bit walk, adjacent-channel
    one-bit differences and an all-same non-zero fill) held stable before the
    ``clock`` rising edge.

    Independent expected: the observed same-edge input snapshot must carry all
    256 values bit-for-bit equal to the injected port history, one identity per
    channel index -- no truncation, swizzle or fill.  The oracle is the offered
    input history, not DUT internals.

    Completion: every edge is concluded exactly once and ``offered == observed``.

    Gap (Q-CONFIG/Q-ENV): the DPI-boundary 256 value arguments themselves are
    unobservable (call body compiled out), so R-FORWARD-VALUE stays unproven;
    pin echo is not a forwarding proof.
    """

    env = dummy_dpic_wrapper__env
    patterns = _value_patterns()
    for edge, (_name, values) in enumerate(patterns):
        coreid = (0x10 + edge) & 0xFF
        result = await env.offer(values, coreid)
        _assert_input_history(result, values, coreid, 0)
        _assert_call_boundary_unknown(result)

    summary = await env.finish()
    assert summary.offered == len(patterns)
    assert summary.observed == len(patterns)
    assert summary.pin_echo_pass == len(patterns)
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == len(patterns)
    assert summary.endpoint_present is False


@pytest.mark.api
@pytest.mark.scenario("S-FWD-COREID")
async def test_accepted_edge_forwards_coreid_bit_pattern(dummy_dpic_wrapper__env):
    """S-FWD-COREID: boundary/alternating coreid bit patterns.

    Legal stimulus: on legal ``reset=0`` edges drive ``io_bits_coreid`` to
    0x00, 0x01, 0x80, 0xFF, 0x55 and 0xAA, held stable before each rising edge,
    each with a distinct 256-value payload.

    Independent expected: the observed same-edge input snapshot carries the same
    8-bit coreid bit pattern as the injected port value (no bit reversal, no
    signed rewrite).  The oracle is the applied coreid bit-pattern history; the
    signed interpretation is a separate deferred concern (S-COREID-SIGN /
    Q-COREID) and is not judged here.

    Completion: all six patterns are observed bit-equal and ``offered ==
    observed``.  The DPI-boundary coreid argument is unobservable
    (Q-CONFIG/Q-ENV), so R-FORWARD-COREID stays unproven.
    """

    env = dummy_dpic_wrapper__env
    coreids = (0x00, 0x01, 0x80, 0xFF, 0x55, 0xAA)
    for edge, coreid in enumerate(coreids):
        values = _edge_payload(0xF000 + edge)
        result = await env.offer(values, coreid)
        _assert_input_history(result, values, coreid, 0)
        _assert_call_boundary_unknown(result)

    summary = await env.finish()
    assert summary.offered == len(coreids)
    assert summary.observed == len(coreids)
    assert summary.pin_echo_pass == len(coreids)
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == len(coreids)


@pytest.mark.api
@pytest.mark.scenario("S-CALL-COUNT")
async def test_mixed_edges_call_exactly_once_per_enable_edge(dummy_dpic_wrapper__env):
    """S-CALL-COUNT: mixed enable/suppress edges; per-edge classification.

    Legal stimulus: a mixed sequence interleaves several ``reset=0`` enable
    edges (each with a different payload/coreid) and several ``reset=1``
    suppressed edges, updating the payload before every edge.

    Independent expected: the oracle is the independently recorded edge class
    (enable = ``~reset``): every enable edge must be accepted and every
    suppressed edge must not.  The per-edge accept decision and the
    ``offered == observed`` ledger are checked.  The DPI call count itself
    needs the call body (DIFFTEST) and a linked endpoint (Q-CONFIG/Q-ENV), so
    with the boundary unobservable R-CALL-COUNT stays a gap and is not faked as
    zero or counted as a pass.

    Completion: every emitted edge is observed exactly once.
    """

    env = dummy_dpic_wrapper__env
    sequence = (0, 0, 1, 0, 1, 0, 0, 1, 0)
    enabled = 0
    suppressed = 0
    for edge, reset in enumerate(sequence):
        values = _edge_payload(0xC100 + edge)
        coreid = (0x40 + edge) & 0xFF
        emission = env.emit(values, coreid, reset=reset)
        acceptance = await env.accept(emission)
        assert acceptance.accepted == (reset == 0)
        assert acceptance.suppressed == (reset == 1)
        result = env.conclude(acceptance)
        _assert_input_history(result, values, coreid, reset)
        _assert_call_boundary_unknown(result)
        if reset == 0:
            enabled += 1
        else:
            suppressed += 1

    summary = await env.finish()
    assert summary.offered == len(sequence)
    assert summary.observed == len(sequence)
    assert summary.pin_echo_pass == len(sequence)
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == len(sequence)
    assert enabled + suppressed == len(sequence)
    assert enabled == sum(1 for reset in sequence if reset == 0)


@pytest.mark.api
@pytest.mark.scenario("S-ENV-LINK")
async def test_dpi_endpoint_is_absent_and_env_link_stays_open(dummy_dpic_wrapper__env):
    """S-ENV-LINK: record the real endpoint state instead of faking a link.

    The registered build defines no ``DIFFTEST`` and links no approved
    ``v_difftest_PhyFpRegState`` endpoint (Q-CONFIG / Q-ENV open).  This case
    drives one legal ``reset=0`` edge and checks that the environment reports
    the boundary honestly: ``present=False``, calls ``None`` with a reason that
    names the missing ``DIFFTEST`` / endpoint, never a fabricated call or zero.

    Independent expected: the honest endpoint state for this build is "absent".
    The DPI endpoint existence/void-return/readable records required by
    R-ENV-LINK are therefore NOT satisfied and remain open/gap; this case must
    not be read as an R-ENV-LINK hardware pass.  Completion still settles the
    offered/observed ledger for the legal edge.
    """

    env = dummy_dpic_wrapper__env
    values = _edge_payload(0xE100)
    emission = env.emit(values, 0x00, reset=0)
    acceptance = await env.accept(emission)
    assert acceptance.accepted is True
    response = env.respond(acceptance)
    assert response.present is False
    assert response.calls is None
    assert "DIFFTEST" in response.reason
    result = env.conclude(acceptance, response)
    _assert_input_history(result, values, 0x00, 0)
    assert env.dpi_boundary_present is False
    _assert_call_boundary_unknown(result)

    summary = await env.finish()
    assert summary.offered == 1
    assert summary.observed == 1
    assert summary.pin_echo_pass == 1
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == 1
    assert summary.endpoint_present is False
