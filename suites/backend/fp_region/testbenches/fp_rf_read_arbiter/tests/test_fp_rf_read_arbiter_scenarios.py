"""Real per-scenario cases for the remaining active FpRFReadArbiter scenarios.

These nodes drive the real native DUT through the environment transaction API,
compute the expected selection from the offered request history plus the
confirmed spec rules (``docs/spec/verification/FpRFReadArbiter.md``), compare
the same-edge output/``ready`` and settle every offered request.  Scenario tags
reference that specification.

Age ordering is decided by an independent oracle in
``transactions.age_key_older``: it is a pure function of the offered payloads
(the ``robIdx`` flag/value wrap relation, ``isFormer`` and ``chanelIdx`` order)
and never reads DUT priority registers or the actual output.  The first
dual-valid edge after reset/idle is the documented default first-input warm-up
and is checked separately, not credited as age ordering; by the third and later
dual-valid edges the selection must follow the age key.

Reset cases observe the asynchronous reset-active, release-first and later edges
on real pins (pass-through equality, arbitration ``valid``=OR and default
priority after the valid history is cleared).  ``S-RESET-ROB`` additionally
records that the "retained ROB/channel history changes the post-release
selection" premise is not separately observable at this layer's pins: the
ROB/channel registers are clock-updated, the reset edge re-latches the current
inputs, and the ``valid`` registers that gate the priority update are cleared,
so the post-release selection is fully explained by the default priority plus
the newly latched keys.  That sub-claim stays open rather than being asserted
with a fabricated expectation.

Deferred/gap scenarios (``S-UNUSED-INTENT``, ``S-TIE``, ``S-RESET-ORDER``,
``S-STABLE``) and out-of-domain scenarios (``S-NA-ERROR-DOMAIN``,
``S-OOD-OUTPUT-BACKPRESSURE``, ``S-OOD-UPSTREAM-ORDER``) remain out of this
module for the reasons recorded in the verification specification.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import (
    ReadRequest,
    age_key_older,
    expected_arb_valid,
)

ARB_GROUPS = (
    ("arbA", "11_0_0", "17_0_0", "12"),
    ("arbB", "12_0_0", "18_0_0", "13"),
)

PASS_SOURCE = "13_0_0"
PASS_SINK = "0"


def _request(**overrides):
    """Build one legal read request (``valid=1`` unless overridden)."""
    fields = dict(
        valid=1,
        addr=0x00,
        robIdx_flag=0,
        robIdx_value=0x00,
        robIdx_isFormer=0,
        chanelIdx=0,
        issueValid=0,
    )
    fields.update(overrides)
    return ReadRequest(**fields)


def _selected(result, ch0, ch1):
    """Return the channel a dual-valid arbitration edge accepted.

    Requires exactly one asserted ``ready``; a DUT that consumes both or neither
    is a real failure and is not hidden behind a selected value.
    """
    ready0 = result.snapshot.input_ready(ch0)
    ready1 = result.snapshot.input_ready(ch1)
    assert ready0 + ready1 == 1, (
        f"dual-valid must assert exactly one ready, got ({ready0},{ready1})"
    )
    return ch0 if ready0 else ch1


def _assert_output(result, sink, request):
    """Compare the full 7-field arbitration output against the expected source."""
    observed = result.output_of(sink)
    assert observed is not None, f"no valid output on out_{sink}"
    assert observed.request.as_fields() == request.as_fields(), (
        f"out_{sink} payload mismatch: expected={request.as_fields()} "
        f"actual={observed.request.as_fields()}"
    )


def _fresh_payload(request, step):
    """Return the same age keys with a new ``addr`` (a genuinely new request UID)."""
    fields = request.as_fields()
    fields["addr"] = (fields["addr"] + step) & 0xFF
    return ReadRequest.from_fields(fields)


async def _run_age_hold(env, cases):
    """Drive a dual-valid age pair per group without repeating a request.

    ``cases`` is ``[(group, ch0, ch1, sink, newer, older), ...]`` where the
    independent age oracle already says ``older`` (on ``ch1``) is older.  The
    selected first-input request is replaced with a fresh request each warm-up
    edge (legal producer behaviour: a new request after acceptance) while the
    unselected older request stays held.  The first edge is the documented
    default warm-up; from the third dual-valid edge the older request must be
    selected.  Withdrawing the older request then settles the pending newer
    request exactly once, so the completion ledger has no repeat and no
    abandoned emission.
    """
    for group, _ch0, _ch1, _sink, newer, older in cases:
        assert age_key_older(older, newer) is True, (
            f"{group}: constructed 'older' request is not older per the age oracle"
        )

    last_newer = {}
    for step in range(3):
        offers = {}
        for group, ch0, ch1, _sink, newer, older in cases:
            current = _fresh_payload(newer, step)
            last_newer[group] = current
            offers[ch0] = current
            offers[ch1] = older
        result = await env.cycle(offers)
        for group, ch0, ch1, sink, newer, older in cases:
            assert expected_arb_valid(newer, older) == 1
            if step == 0:
                assert _selected(result, ch0, ch1) == ch0, (
                    f"{group}: first dual-valid edge must use default first-input priority"
                )
                _assert_output(result, sink, last_newer[group])
            elif step == 2:
                assert _selected(result, ch0, ch1) == ch1, (
                    f"{group}: after the age history the older (ch1) request must be selected"
                )
                _assert_output(result, sink, older)

    settled = await env.cycle(
        {ch0: last_newer[group] for group, ch0, _ch1, _s, _n, _o in cases}
    )
    for group, ch0, ch1, sink, _newer, _older in cases:
        assert settled.accepted_on(ch0) is not None
        assert settled.accepted_on(ch1) is None
        _assert_output(settled, sink, last_newer[group])

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
    assert summary["txn_duplicate_accepts"] == 0


@pytest.mark.scenario("S-ARB-DEFAULT-PRIORITY")
async def test_arb_default_priority_after_idle(fp_rf_read_arbiter__env):
    """Idle prior edge resets the choice to the default first input.

    Both inputs of each group are held low for one rising edge, then both
    ``valid`` are raised while the age keys make the *second* input older.  The
    confirmed ``#P-ARB`` default rule selects the first input (A ->
    ``io_in_11_0_0``, B -> ``io_in_12_0_0``) regardless of the age keys, which
    would otherwise select the second input.
    """
    env = fp_rf_read_arbiter__env
    idle = await env.cycle({})
    assert idle.accepted == ()
    for _group, ch0, ch1, sink in ARB_GROUPS:
        assert idle.snapshot.input_ready(ch0) == 1
        assert idle.snapshot.input_ready(ch1) == 1
        assert idle.snapshot.output_fields(sink)["valid"] == 0

    cases = (
        (
            "arbA",
            "11_0_0",
            "17_0_0",
            "12",
            _request(addr=0x21, robIdx_value=0x20, chanelIdx=1),
            _request(addr=0x12, robIdx_value=0x10, chanelIdx=2),
        ),
        (
            "arbB",
            "12_0_0",
            "18_0_0",
            "13",
            _request(addr=0x81, robIdx_value=0x80, chanelIdx=3),
            _request(addr=0x42, robIdx_value=0x40, chanelIdx=4),
        ),
    )
    offers = {}
    for _group, ch0, ch1, _sink, first_req, second_req in cases:
        offers[ch0] = first_req
        offers[ch1] = second_req

    dual = await env.cycle(offers)
    for group, ch0, ch1, sink, first_req, second_req in cases:
        assert age_key_older(second_req, first_req) is True
        assert expected_arb_valid(first_req, second_req) == 1
        assert _selected(dual, ch0, ch1) == ch0, (
            f"{group}: idle->dual must select the default first input, not the older second input"
        )
        _assert_output(dual, sink, first_req)

    settled = await env.cycle(
        {ch1: second_req for _group, _ch0, ch1, _sink, _first, second_req in cases}
    )
    for _group, ch0, ch1, sink, _first_req, second_req in cases:
        assert settled.accepted_on(ch0) is None
        assert settled.accepted_on(ch1) is not None, "withdrawn first input must let the second settle"
        _assert_output(settled, sink, second_req)

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.scenario("S-AGE-FLAG")
async def test_age_flag_wrap_order(fp_rf_read_arbiter__env):
    """``robIdx_flag`` wrap relation is the age discriminant.

    Both inputs stay valid for several edges.  The ``flag`` fields differ and
    the value relation is chosen so the *second* input is older only under the
    wrap rule (different ``flag`` reverses the value compare).  A naive single
    ``robIdx_value`` compare that ignores ``flag`` would select the other input,
    so the sample distinguishes right from wrong.
    """
    env = fp_rf_read_arbiter__env
    cases = (
        (
            "arbA",
            "11_0_0",
            "17_0_0",
            "12",
            _request(addr=0x11, robIdx_flag=0, robIdx_value=0x10, chanelIdx=1),
            _request(addr=0x22, robIdx_flag=1, robIdx_value=0x20, chanelIdx=2),
        ),
        (
            "arbB",
            "12_0_0",
            "18_0_0",
            "13",
            _request(addr=0x33, robIdx_flag=1, robIdx_value=0x30, chanelIdx=3),
            _request(addr=0x44, robIdx_flag=0, robIdx_value=0xE0, chanelIdx=4),
        ),
    )
    for _group, _ch0, _ch1, _sink, newer, older in cases:
        assert older.robIdx_flag != newer.robIdx_flag
        assert newer.robIdx_value < older.robIdx_value, (
            "naive smaller-value compare must disagree with the flag-aware wrap rule"
        )
    await _run_age_hold(env, cases)


@pytest.mark.scenario("S-AGE-VALUE")
async def test_age_value_order(fp_rf_read_arbiter__env):
    """``robIdx_value`` magnitude orders equal-``flag`` requests.

    With equal ``robIdx_flag`` the smaller value is the older request.  The pair
    is arranged so the second input has the smaller value (older) and the wrong
    larger-value direction would pick the first input.
    """
    env = fp_rf_read_arbiter__env
    cases = (
        (
            "arbA",
            "11_0_0",
            "17_0_0",
            "12",
            _request(addr=0x51, robIdx_flag=0, robIdx_value=0x40, chanelIdx=1),
            _request(addr=0x62, robIdx_flag=0, robIdx_value=0x20, chanelIdx=2),
        ),
        (
            "arbB",
            "12_0_0",
            "18_0_0",
            "13",
            _request(addr=0x73, robIdx_flag=0, robIdx_value=0x80, chanelIdx=3),
            _request(addr=0x84, robIdx_flag=0, robIdx_value=0x7F, chanelIdx=4),
        ),
    )
    for _group, _ch0, _ch1, _sink, newer, older in cases:
        assert older.robIdx_flag == newer.robIdx_flag
        assert older.robIdx_value < newer.robIdx_value, (
            "wrong larger-value direction must be detectable"
        )
    await _run_age_hold(env, cases)


@pytest.mark.scenario("S-AGE-ISFORMER")
async def test_age_isformer_order(fp_rf_read_arbiter__env):
    """``robIdx_isFormer`` breaks the flag/value tie.

    The flag and value are identical and only ``isFormer`` differs; per ``#P-ARB``
    the ``isFormer=1`` request (the second input here) is older.  Using only
    ``robIdx_value`` cannot distinguish the pair, so this sample exposes the
    ``isFormer`` tie-break.
    """
    env = fp_rf_read_arbiter__env
    cases = (
        (
            "arbA",
            "11_0_0",
            "17_0_0",
            "12",
            _request(addr=0x15, robIdx_value=0x33, robIdx_isFormer=0, chanelIdx=2),
            _request(addr=0x26, robIdx_value=0x33, robIdx_isFormer=1, chanelIdx=2),
        ),
        (
            "arbB",
            "12_0_0",
            "18_0_0",
            "13",
            _request(addr=0x37, robIdx_value=0x5A, robIdx_isFormer=0, chanelIdx=4),
            _request(addr=0x48, robIdx_value=0x5A, robIdx_isFormer=1, chanelIdx=4),
        ),
    )
    for _group, _ch0, _ch1, _sink, newer, older in cases:
        assert older.robIdx_flag == newer.robIdx_flag
        assert older.robIdx_value == newer.robIdx_value
        assert older.robIdx_isFormer == 1 and newer.robIdx_isFormer == 0
    await _run_age_hold(env, cases)


@pytest.mark.scenario("S-AGE-CHANEL")
async def test_age_chanel_order(fp_rf_read_arbiter__env):
    """``chanelIdx`` is the final age discriminant.

    Flag, value and ``isFormer`` are identical and only ``chanelIdx`` differs, so
    the smaller channel index (the second input here) is older.  Treating the
    pair as indistinguishable would be a detectable error.
    """
    env = fp_rf_read_arbiter__env
    cases = (
        (
            "arbA",
            "11_0_0",
            "17_0_0",
            "12",
            _request(addr=0x19, robIdx_value=0x24, chanelIdx=5),
            _request(addr=0x2A, robIdx_value=0x24, chanelIdx=2),
        ),
        (
            "arbB",
            "12_0_0",
            "18_0_0",
            "13",
            _request(addr=0x3B, robIdx_value=0x24, chanelIdx=7),
            _request(addr=0x4C, robIdx_value=0x24, chanelIdx=0),
        ),
    )
    for _group, _ch0, _ch1, _sink, newer, older in cases:
        assert older.robIdx_flag == newer.robIdx_flag
        assert older.robIdx_value == newer.robIdx_value
        assert older.robIdx_isFormer == newer.robIdx_isFormer
        assert older.chanelIdx < newer.chanelIdx
    await _run_age_hold(env, cases)


@pytest.mark.scenario("S-AGE-PIPELINE")
async def test_age_pipeline_two_cycle_history(fp_rf_read_arbiter__env):
    """The latched age history takes about two edges to reflect a new ordering.

    History is built with the first input older (``K``).  The keys are then
    reversed so the second input becomes older (``K'``) while both inputs stay
    valid.  The first edge of the new keys still follows the latched old
    priority (first input), and the next edge reflects the new age (second
    input).  Expectations come from the driven input history plus the stated
    pipeline delay, never from ``lzdHit``/``priorityVecReg``.
    """
    env = fp_rf_read_arbiter__env
    ch0, ch1, sink = "11_0_0", "17_0_0", "12"
    held = _request(addr=0x61, robIdx_value=0x20, chanelIdx=2)  # second input keeps its keys
    warm_first = _request(addr=0x52, robIdx_value=0x10, chanelIdx=1)  # ch0 older under K
    reversed_first = _request(addr=0x53, robIdx_value=0x30, chanelIdx=1)  # ch0 newer under K'

    assert age_key_older(warm_first, held) is True, "K: first input must be older"
    assert age_key_older(reversed_first, held) is False, "K': second input must be older"

    # Two dual-valid edges build the K history while the default first input is
    # selected; each accepted first-input request is replaced by a fresh one.
    for step in range(2):
        current = _fresh_payload(warm_first, step)
        warm = await env.cycle({ch0: current, ch1: held})
        assert _selected(warm, ch0, ch1) == ch0, "warm-up uses the default first input"
        _assert_output(warm, sink, current)

    # Reverse the age keys.  The first two edges still follow the latched old
    # priority (first input).
    for step in range(2):
        current = _fresh_payload(reversed_first, step)
        old = await env.cycle({ch0: current, ch1: held})
        assert age_key_older(current, held) is False
        assert _selected(old, ch0, ch1) == ch0, (
            "the latched old priority still selects the first input after the reversal"
        )
        _assert_output(old, sink, current)

    last_ch0 = _fresh_payload(reversed_first, 2)
    new_age = await env.cycle({ch0: last_ch0, ch1: held})
    assert _selected(new_age, ch0, ch1) == ch1, (
        "third edge after the reversal must reflect the new age ordering"
    )
    _assert_output(new_age, sink, held)

    final = await env.cycle({ch0: last_ch0})
    assert final.accepted_on(ch0) is not None
    assert final.accepted_on(ch1) is None
    _assert_output(final, sink, last_ch0)

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
    assert summary["txn_duplicate_accepts"] == 0


def _reset_cases():
    """Two groups where the constructed ch1 request is older per the age oracle."""
    return (
        (
            "arbA",
            "11_0_0",
            "17_0_0",
            "12",
            _request(addr=0x71, robIdx_value=0x20, chanelIdx=1),
            _request(addr=0x82, robIdx_value=0x10, chanelIdx=2),
        ),
        (
            "arbB",
            "12_0_0",
            "18_0_0",
            "13",
            _request(addr=0x93, robIdx_value=0x80, chanelIdx=3),
            _request(addr=0xA4, robIdx_value=0x40, chanelIdx=4),
        ),
    )


def _assert_arb_cycle(result, cases, expected_channel):
    for group, ch0, ch1, sink, first_req, second_req in cases:
        expected = ch0 if expected_channel == "ch0" else ch1
        assert expected_arb_valid(first_req, second_req) == 1
        assert _selected(result, ch0, ch1) == expected, (
            f"{group}: expected {expected_channel} to be selected"
        )
        _assert_output(result, sink, first_req if expected == ch0 else second_req)


async def _assert_pass_through(env, result, request):
    assert result.snapshot.input_ready(PASS_SOURCE) == 1
    observed = result.output_of(PASS_SINK)
    assert observed is not None, "pass-through output must be valid during reset scenarios"
    assert observed.request.as_fields() == request.as_fields()


async def _run_reset_scenario(env, *, record_retained_note):
    cases = _reset_cases()
    for group, _ch0, _ch1, _sink, first_req, second_req in cases:
        assert age_key_older(second_req, first_req) is True, (
            f"{group}: reset case must use a distinguishable pair with ch1 older"
        )

    history_offers = {}
    for _group, ch0, ch1, _sink, first_req, second_req in cases:
        history_offers[ch0] = first_req
        history_offers[ch1] = second_req

    # Build a dual-valid history long enough (third dual-valid edge onward) that
    # the age ordering is active before reset.
    history = await env.cycle(history_offers)
    for _ in range(3):
        history = await env.cycle()
    _assert_arb_cycle(history, cases, "ch1")  # age ordering active before reset

    # Asynchronous reset asserted between sampled edges; keep arbitration and
    # one pass-through request driven while reset is high.
    env.set_reset(1)
    assert env.reset_level == 1
    passthrough_during = []
    for index in range(2):
        passthrough = _request(addr=(0xB0 + index) & 0xFF, chanelIdx=index, issueValid=index & 1)
        passthrough_during.append(passthrough)
        during = await env.cycle({**history_offers, PASS_SOURCE: passthrough})
        await _assert_pass_through(env, during, passthrough)
        # Reset cleared the arbitration valid history and restored the default
        # first-input priority, so the first input is selected even though the
        # age keys make the second input older.
        _assert_arb_cycle(during, cases, "ch0")

    env.set_reset(0)
    assert env.reset_level == 0

    # Release keeps the documented two-edge warm-up: the first and second
    # post-release dual-valid edges still use the default first-input priority.
    release = await env.cycle({**history_offers, PASS_SOURCE: passthrough_during[-1]})
    await _assert_pass_through(env, release, passthrough_during[-1])
    _assert_arb_cycle(release, cases, "ch0")

    release_second = await env.cycle()
    _assert_arb_cycle(release_second, cases, "ch0")

    # ... and from the third dual-valid edge the re-latched age history applies.
    after_release = await env.cycle()
    _assert_arb_cycle(after_release, cases, "ch1")

    # Settle every offered request: withdraw the older second input and accept
    # the first input; then drop the pass-through request.
    settled = await env.cycle(
        {ch0: first_req for _group, ch0, _ch1, _sink, first_req, _second in cases}
    )
    for _group, ch0, ch1, sink, first_req, _second in cases:
        assert settled.accepted_on(ch0) is not None
        assert settled.accepted_on(ch1) is None
        _assert_output(settled, sink, first_req)

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0

    if record_retained_note:
        print(
            "S-RESET-ROB retained-history note: the pre-reset ROB/channel keys do not "
            "produce a separately observable post-release selection. The ROB/channel "
            "registers are clock-updated and the clock edge re-latches the current "
            "inputs, while the valid registers that gate the priority update are "
            "cleared by reset; the post-release selection is fully explained by the "
            "default first-input priority on release and the age ordering on the "
            "following edge. The 'retained history changes the first post-release "
            "selection' premise therefore stays open, not asserted as PASS."
        )


@pytest.mark.scenario("S-RESET-ACTIVE")
async def test_reset_active_clears_arbitration(fp_rf_read_arbiter__env):
    """Asynchronous reset clears arbitration history and restores default order.

    A dual-valid age history is built and observed active, then ``reset`` is
    raised between edges while dual-valid arbitration inputs and a pass-through
    request stay driven.  During reset the arbitration output ``valid`` is still
    the OR of the current inputs, the pass-through output stays equal to its
    input, and the cleared history makes the default first input win.  After
    release the first two dual-valid edges are the documented default warm-up and
    the third edge reflects the age ordering again.
    """
    env = fp_rf_read_arbiter__env
    await _run_reset_scenario(env, record_retained_note=False)


@pytest.mark.scenario("S-RESET-ROB")
async def test_reset_rob_preserves_history(fp_rf_read_arbiter__env):
    """Reset clears arbitration valid/priority while ROB/channel history is not reset.

    Before reset the two groups hold a distinguishable ``robIdx``/``chanelIdx``
    pair with the second input older.  The reset-active, release-first and later
    edges are checked exactly like ``S-RESET-ACTIVE``.  The retained-history
    effect is recorded honestly: this layer cannot observe a post-release
    selection driven by the pre-reset ROB/channel registers, so that sub-claim
    stays open instead of being replaced by a fabricated expectation.
    """
    env = fp_rf_read_arbiter__env
    await _run_reset_scenario(env, record_retained_note=True)
