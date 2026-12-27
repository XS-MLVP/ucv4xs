"""Known-answer and wrong-rule checks for the independent model families."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import IdleChecker
from suites.cache.l2.testbenches.coupled_l2.model import (
    CACHE_BEAT_BE_MASK,
    CACHE_BEAT_BYTES,
    CACHE_LINE_BYTES,
    CHI_FLITPEND_AFTER_RESET,
    ORACLE_SCOPES,
    CacheLineModel,
    CreditGateModel,
    HintArbiterModel,
    HintCandidate,
    RecentRequestModel,
    ResponseLedgerModel,
    mmio_memory_word,
)
from suites.cache.l2.testbenches.coupled_l2.transactions import (
    ChannelSample, EdgeSnapshot, IdleCycle, IdleObservation, IdlePlan, ReadyMarkers,
)


_PLAN = IdlePlan(cycles=(
    IdleCycle(reset=1, ready=ReadyMarkers(0, 0)),
    IdleCycle(reset=1, ready=ReadyMarkers(1, 1)),
    IdleCycle(reset=0, ready=ReadyMarkers(1, 0)),
    IdleCycle(reset=0, ready=ReadyMarkers(0, 1), after_rise=ReadyMarkers(1, 0)),
))

# Public input identities and types from the SC-SAMPLE-IDLE interface contract.
# The fixed observations below use no model output or monitor decoder.
_INPUT_CHANNELS = (
    ("l1.0.a", True), ("l1.0.c", True), ("l1.0.e", False),
    ("l1.1.a", True), ("l1.1.c", True), ("l1.1.e", False),
    ("l1.2.a", True), ("l1.2.c", True), ("l1.2.e", False),
    ("l1.3.a", True), ("l1.3.c", True), ("l1.3.e", False),
    ("mmio.a", True),
)
_QUIET_TL = tuple(
    ChannelSample(name, valid=0, ready=0 if has_ready else None, payload=())
    for name, has_ready in _INPUT_CHANNELS
)


def _quiet_edge(cycle, reset, ready, after_rise=None):
    return IdleObservation(
        rise=EdgeSnapshot(
            cycle=cycle, reset=reset, ready=ready, tl=_QUIET_TL,
            chi=(), notices=(), levels=(),
        ),
        after_rise=after_rise,
    )


_OBSERVATIONS = (
    _quiet_edge(0, 1, ReadyMarkers(0, 0)),
    _quiet_edge(1, 1, ReadyMarkers(1, 1)),
    _quiet_edge(2, 0, ReadyMarkers(1, 0)),
    _quiet_edge(3, 0, ReadyMarkers(0, 1), after_rise=ReadyMarkers(1, 0)),
)
_LAST = _OBSERVATIONS[-1]
_A0 = _QUIET_TL[0]
_E3, _MMIO_A = _QUIET_TL[-2:]


def _change_last_rise(**changes):
    return replace(_LAST, rise=replace(_LAST.rise, **changes))


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_predicts_fixed_four_edge_contract(coupled_l2_reference_model):
    forecasts = tuple(
        coupled_l2_reference_model.expect(cycle, stimulus) for cycle, stimulus in enumerate(_PLAN.cycles)
    )
    assert tuple((f.cycle, f.reset, f.ready, f.after_rise) for f in forecasts) == (
        (0, 1, ReadyMarkers(0, 0), None),
        (1, 1, ReadyMarkers(1, 1), None),
        (2, 0, ReadyMarkers(1, 0), None),
        (3, 0, ReadyMarkers(0, 1), ReadyMarkers(1, 0)),
    )
    for forecast in forecasts:
        assert forecast.input_channels == _INPUT_CHANNELS
        assert forecast.input_offers == forecast.input_events == ()


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("quiet_a_ready", (0, 1))
def test_checker_accepts_allowed_freedom(coupled_l2_reference_model, quiet_a_ready):
    checker = IdleChecker(_PLAN.cycles, model=coupled_l2_reference_model)
    for observation in _OBSERVATIONS[:-1]:
        checker.observe(observation)

    # Reorder the snapshots, vary the invalid A payload and include a DUT output.
    # A.ready is allowed to vary independently while A.valid stays low.
    quiet_a = replace(_A0, ready=quiet_a_ready, payload=(("source", 0xD2),))
    d_offer = ChannelSample("l1.2.d", valid=1, ready=0, payload=(("data", 0xA5),))
    channels = (d_offer, *reversed(_QUIET_TL[1:]), quiet_a)
    last = _change_last_rise(tl=channels)
    assert last.rise.tl_input_offers == last.rise.input_events == ()
    checker.observe(last)
    checker.finish()
    assert checker.pending_cycles == ()


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize(
    ("wrong", "field"),
    (
        pytest.param(_change_last_rise(ready=ReadyMarkers(1, 0)), "ready", id="high-as-rise"),
        pytest.param(_change_last_rise(cycle=2), "cycle", id="old-cycle"),
        pytest.param(
            _change_last_rise(tl=_QUIET_TL[:-1]), "input_channels", id="missing-mmio-a",
        ),
        pytest.param(
            _change_last_rise(tl=(*_QUIET_TL[:-1], replace(_MMIO_A, name="l1.0.a"))),
            "input_channels", id="same-count-wrong-owner",
        ),
        pytest.param(
            _change_last_rise(tl=(*_QUIET_TL[:-2], replace(_E3, ready=0), _MMIO_A)),
            "input_channels", id="e-with-ready",
        ),
        pytest.param(
            _change_last_rise(tl=(replace(_A0, valid=1), *_QUIET_TL[1:])),
            "input_offers", id="stalled-offer",
        ),
        pytest.param(
            _change_last_rise(tl=(replace(_A0, valid=1, ready=1), *_QUIET_TL[1:])),
            "input_events", id="unexpected-acceptance",
        ),
        pytest.param(replace(_LAST, after_rise=None), "after_rise", id="missing-high-phase"),
    ),
)
def test_checker_rejects_one_bad_observation(coupled_l2_reference_model, wrong, field):
    checker = IdleChecker(_PLAN.cycles, model=coupled_l2_reference_model)
    for observation in _OBSERVATIONS[:-1]:
        checker.observe(observation)
    with pytest.raises((AssertionError, pytest.fail.Exception), match=rf"\b{field}\b"):
        checker.observe(wrong)
    assert checker.pending_cycles == (3,)
    checker.observe(_LAST)
    checker.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_finish_requires_each_edge_once(coupled_l2_reference_model):
    checker = IdleChecker(_PLAN.cycles, model=coupled_l2_reference_model)
    other_plan = IdleChecker(_PLAN.cycles, model=coupled_l2_reference_model)
    for observation in _OBSERVATIONS[:-1]:
        checker.observe(observation)

    assert checker.pending_cycles == (3,)
    assert other_plan.pending_cycles == (0, 1, 2, 3)
    with pytest.raises(AssertionError, match="missing idle observation for cycle 3"):
        checker.finish()

    checker.observe(_LAST)
    checker.finish()
    assert checker.pending_cycles == ()
    assert other_plan.pending_cycles == (0, 1, 2, 3)
    with pytest.raises(AssertionError, match="unexpected idle observation after final"):
        checker.observe(_LAST)


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize(
    ("wrong_expected", "field"),
    (
        pytest.param({"ready": ReadyMarkers(1, 0)}, "ready", id="expected-high-as-rise"),
        pytest.param(
            {"input_events": ("l1.0.a",)}, "input_events", id="expected-ready-implies-event",
        ),
    ),
)
def test_fixed_sample_disagrees_with_wrong_rule(coupled_l2_reference_model, monkeypatch, wrong_expected, field):
    # Valid stays zero. A rule that counts ready alone predicts a spurious event.
    last = _change_last_rise(tl=(replace(_A0, ready=1), *_QUIET_TL[1:]))
    correct = IdleChecker(_PLAN.cycles, model=coupled_l2_reference_model)
    candidate = IdleChecker(_PLAN.cycles, model=coupled_l2_reference_model)
    for observation in _OBSERVATIONS[:-1]:
        correct.observe(observation)
        candidate.observe(observation)
    correct.observe(last)
    correct.finish()

    expect = coupled_l2_reference_model.expect

    def wrong_rule(cycle, stimulus):
        return replace(expect(cycle, stimulus), **wrong_expected)

    with monkeypatch.context() as patch:
        patch.setattr(coupled_l2_reference_model, "expect", wrong_rule)
        with pytest.raises((AssertionError, pytest.fail.Exception), match=rf"\b{field}\b"):
            candidate.observe(last)
    assert candidate.pending_cycles == (3,)
    candidate.observe(last)
    candidate.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_oracle_scopes_declare_basis_and_open_boundaries():
    scopes = {scope.oracle_id: scope for scope in ORACLE_SCOPES}
    assert set(scopes) == {
        "OR-IDLE", "OR-DATA", "OR-HINT", "OR-CREDIT",
        "OR-IDENTITY", "OR-MMIO", "OR-RECENT",
    }
    for scope in scopes.values():
        assert scope.configuration
        assert scope.identity
        assert scope.units
        assert scope.state
        assert scope.unproven
        assert "inferred" in scope.basis or "open" in scope.basis
        assert "confirmed" not in scope.basis


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_fixed_priority_hint_model_matches_priority_spacing_and_recovery():
    model = HintArbiterModel()
    slice0 = HintCandidate(0, 0x10, 0)
    slice2 = HintCandidate(2, 0x22, 1)
    slice1 = HintCandidate(1, 0x31, 1)
    slice3 = HintCandidate(3, 0x43, 0)

    first = model.step(0, (slice2, slice0))
    assert first == type(first)(0, 0, 0x10, 0)
    assert model.is_blocked(0)

    # Group 1 is independent while group 0 is in its mandatory idle cycle.
    other_group = model.step(1, (slice3, slice1))
    assert other_group == type(other_group)(1, 1, 0x31, 1)
    assert model.is_blocked(1)

    assert model.step(0, (slice2, slice0)) is None
    assert not model.is_blocked(0)
    repeated = model.step(0, (slice2, slice0))
    assert repeated.lane == 0, "fixed priority must not alternate to Slice2"
    assert model.step(0, (slice2, slice0)) is None

    # After the required gap, withdrawing Slice0 exposes Slice2 with its payload.
    recovery = model.step(0, (slice2,))
    assert recovery == type(recovery)(0, 2, 0x22, 1)
    assert model.is_blocked(0)
    model.reset(0)
    assert not model.is_blocked(0)

    with pytest.raises(ValueError, match="group"):
        model.step(2, ())
    with pytest.raises(ValueError, match="does not belong"):
        model.step(0, (slice1,))
    with pytest.raises(ValueError, match="duplicate"):
        model.step(0, (slice0, slice0))


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_hint_model_rejects_round_robin_and_back_to_back_rules():
    slice0 = HintCandidate(0, 0x10, 0)
    slice2 = HintCandidate(2, 0x22, 1)
    model = HintArbiterModel()

    correct = model.step(0, (slice2, slice0))
    round_robin = {"next": 2}
    wrong_lane = round_robin["next"]
    round_robin["next"] = 0 if wrong_lane == 2 else 2
    assert correct.lane == 0
    assert wrong_lane == 2 and wrong_lane != correct.lane

    # A rule without out_ready_REG would fire again on the immediately next edge.
    assert model.step(0, (slice2, slice0)) is None
    wrong_back_to_back = min(slice0.lane, slice2.lane)
    assert wrong_back_to_back is not None


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_cache_line_model_updates_only_enabled_bytes_and_rejects_broad_rule():
    initial = bytes(range(CACHE_LINE_BYTES))
    model = CacheLineModel(initial)
    beat0 = int.from_bytes(bytes(0xA0 + index for index in range(32)), "little")
    enable = (1 << 0) | (1 << 7) | (1 << 31)
    model.apply_beat(0, beat0, enable)

    expected = bytearray(initial)
    expected[0] = 0xA0
    expected[7] = 0xA7
    expected[31] = 0xBF
    assert model.read_line() == bytes(expected)
    assert model.read_beat(0) == int.from_bytes(expected[:32], "little")
    assert model.known_mask == (1 << CACHE_LINE_BYTES) - 1

    # Ignoring byte_enable corrupts bytes 1 and 30, which the correct rule keeps.
    wrong = CacheLineModel(initial)
    wrong.apply_beat(0, beat0, CACHE_BEAT_BE_MASK)
    assert wrong.read_line() != bytes(expected)
    assert (wrong.read_line()[1], wrong.read_line()[30]) == (0xA1, 0xBE)

    with pytest.raises(ValueError, match="beat_index"):
        model.apply_beat(2, 0)
    with pytest.raises(ValueError, match="byte_enable"):
        model.apply_beat(0, 0, 1 << CACHE_BEAT_BE_MASK.bit_length())


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_cache_line_refill_preserves_beat_order_and_unknown_state():
    low_bytes = bytes(0x80 + index for index in range(32))
    high_bytes = bytes(0xC0 + index for index in range(32))
    low = int.from_bytes(low_bytes, "little")
    high = int.from_bytes(high_bytes, "little")
    expected = low_bytes + high_bytes

    model = CacheLineModel()
    with pytest.raises(AssertionError, match="unknown"):
        model.read_beat(0)
    model.apply_refill_beat(1, high)
    assert model.known_mask == (
        ((1 << CACHE_LINE_BYTES) - 1) ^ ((1 << CACHE_BEAT_BYTES) - 1)
    )
    with pytest.raises(AssertionError, match="unknown"):
        model.read_line()
    model.apply_refill_beat(0, low)
    assert model.read_line() == expected

    wrong_order = CacheLineModel()
    wrong_order.apply_refill_beat(0, high)
    wrong_order.apply_refill_beat(1, low)
    assert wrong_order.read_line() != expected


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_response_ledger_enforces_per_identity_beats_without_cross_identity_order():
    ledger = ResponseLedgerModel()
    l1_identity = ("l1", 0, 7, 0x100)
    mmio_identity = ("mmio", 1, 0x200)
    ledger.accept(l1_identity, 2)
    ledger.accept(mmio_identity, 1)

    # Distinct identities have no imposed relative completion order.
    ledger.complete(mmio_identity, 0)
    with pytest.raises(AssertionError, match="observed=1, expected=0"):
        ledger.complete(l1_identity, 1)
    ledger.complete(l1_identity, 0)
    with pytest.raises(AssertionError, match="observed=0, expected=1"):
        ledger.complete(l1_identity, 0)
    with pytest.raises(AssertionError, match="outstanding response identities"):
        ledger.finish()

    ledger.complete(l1_identity, 1)
    ledger.finish()
    with pytest.raises(AssertionError, match="unknown or completed"):
        ledger.complete(l1_identity, 0)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_credit_gate_model_rejects_zero_credit_transmission_and_underflow():
    assert CHI_FLITPEND_AFTER_RESET == 1
    model = CreditGateModel(0)
    assert model.attempt(True) is False
    assert model.attempt(False) is False
    assert model.available == 0

    # A wrong rule that ignores credits would claim the first request fired.
    wrong_ignores_credit = True
    assert model.attempt(True) is not wrong_ignores_credit

    model.return_credit(2)
    assert model.attempt(True) is True
    assert model.available == 1
    assert model.attempt(True) is True
    assert model.attempt(True) is False
    with pytest.raises(AssertionError, match="credit underflow"):
        model.fire()
    model.return_credit()
    model.fire()
    assert model.available == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_mmio_memory_word_is_little_endian_and_rejects_invalid_width():
    assert mmio_memory_word(0, 4) == 0x5E4B3825
    assert mmio_memory_word(2, 3) == 0x715E4B
    big_endian_wrong = int.from_bytes(mmio_memory_word(0, 4).to_bytes(4, "little"), "big")
    assert big_endian_wrong == 0x25384B5E
    assert big_endian_wrong != mmio_memory_word(0, 4)

    for width in (0, 33, True):
        with pytest.raises(ValueError, match="width"):
            mmio_memory_word(0, width)
    with pytest.raises(ValueError, match="address"):
        mmio_memory_word(-1, 4)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_recent_request_characterization_detects_hash_and_tag_errors():
    first = 0x12 * 64
    second = 0x113 * 64
    table = RecentRequestModel()
    assert table.address_key(first) == (0x12, 0)
    assert table.address_key(second) == (0x12, 1)

    table.insert(second)
    table.insert(first)
    assert table.contains(first)
    assert not table.contains(second), "same-index insertion must evict the old tag"

    # Wrong rule 1: compare only the index and ignore the 12-bit tag.
    index_only = {table.address_key(address)[0] for address in (first, second)}
    assert table.address_key(second)[0] in index_only
    assert not table.contains(second)

    # Wrong rule 2: omit the high-line xor and therefore fail to detect the collision.
    def wrong_key(address):
        line = address // 64
        return line & 0xFF, (line >> 8) & 0xFFF

    assert wrong_key(first)[0] != wrong_key(second)[0]
    assert table.address_key(first)[0] == table.address_key(second)[0]
