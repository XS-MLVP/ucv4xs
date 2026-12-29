"""Known answers from the verification spec section 空历史 Q 与独立判据.

These plans keep every producer disabled. The empty ledger supplies the
fixed answers, and the two-sample Q contract supplies the performance mask.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mshr_ctl.transactions import (
    ALL_READY,
    ConsumerReady,
    InvalidMerge,
    InvalidReplacement,
    InvalidRXDAT,
    InvalidRXRSP,
    InvalidSinkC,
    LineAddress,
    QuietCycle,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

CHANNELS = ("tx.req", "tx.rsp", "pipe.task", "probe.out")
NO_READY = (False, False, False, False)
ZERO_PERF = (0, 0, 0)


def _assert_empty(window, ready, *, reset=False):
    assert window.reset is reset
    assert window.active_slots == ()
    assert tuple(send.channel for send in window.sends) == CHANNELS
    assert tuple(send.ready for send in window.sends) == ready
    assert tuple(send.valid for send in window.sends) == (False, False, False, False)
    if reset:
        assert window.effects is None
        return

    effects = window.effects
    assert effects is not None
    assert effects.credit_queries == (), "credit queries"
    assert effects.refill_latency is None, "refill notification"
    assert effects.nested_index is None, "nested index notification"
    assert effects.miss is False, "miss level"


def _assert_no_accepts(edge):
    assert edge.input_accepts == 0, "input accepts"
    assert edge.accepted_sends == (), "send accepts"


def _assert_perf(edge, pre, post):
    assert edge.pre.effects.perf == pre, "pre-edge performance"
    assert edge.post.effects.perf == post, "post-edge performance"


def _with_perf(window, perf):
    return replace(window, effects=replace(window.effects, perf=perf))


def _settle(model):
    first = model.advance(QuietCycle())
    second = model.advance(QuietCycle())
    assert (first.pre.cycle, second.pre.cycle) == (1, 2)
    _assert_perf(first, None, None)
    _assert_perf(second, None, ZERO_PERF)


def _assert_quiet_edge(edge, ready=NO_READY):
    _assert_empty(edge.pre, ready)
    _assert_empty(edge.post, ready)
    _assert_no_accepts(edge)
    _assert_perf(edge, ZERO_PERF, ZERO_PERF)


@pytest.mark.parametrize('ready,expected_ready', [
    pytest.param(ALL_READY, (True, True, True, True), id="all-ready"),
    pytest.param(ConsumerReady(tx_rsp=True), (False, True, False, False), id="tx-rsp-ready"),
])
def test_consumer_ready_creates_no_accepts(mshr_ctl_quiet_model, ready, expected_ready):
    _settle(mshr_ctl_quiet_model)
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(QuietCycle()))
    plan = QuietCycle(ready=ready)
    edge = mshr_ctl_quiet_model.advance(plan)
    _assert_quiet_edge(edge, expected_ready)

    # A ready-only rule invents one acceptance for each ready consumer.
    guessed_sends = tuple(channel for channel, is_ready in zip(CHANNELS, plan.ready) if is_ready)
    with pytest.raises(AssertionError, match="send accepts"):
        _assert_no_accepts(replace(edge, accepted_sends=guessed_sends))


@pytest.mark.parametrize("plan", [
    pytest.param(QuietCycle(rxrsp=InvalidRXRSP(0x81, 0x3, 0x231, 0x42, 5)), id="rxrsp"),
    pytest.param(QuietCycle(sinkc=InvalidSinkC(LineAddress(19, 0x456), last=True)), id="sinkc"),
    pytest.param(QuietCycle(replacement=InvalidReplacement(retry=True, mshr_id=0x82)), id="retry"),
    pytest.param(QuietCycle(merge=InvalidMerge(targets=0x8001, opcode=5)), id="merge"),
])
def test_invalid_payload_has_no_effect(mshr_ctl_quiet_model, plan):
    _settle(mshr_ctl_quiet_model)
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(QuietCycle()))
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(plan))
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(QuietCycle()))


@pytest.mark.parametrize("address", [
    pytest.param(LineAddress(3, 0x125), id="set-3"),
    pytest.param(LineAddress(23, 0x431), id="set-23"),
])
def test_address_without_operation_has_no_effect(mshr_ctl_quiet_model, address):
    _settle(mshr_ctl_quiet_model)
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(QuietCycle()))
    plan = QuietCycle(nested_address=address)
    edge = mshr_ctl_quiet_model.advance(plan)
    _assert_quiet_edge(edge)
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(QuietCycle()))

    wrong_effects = replace(edge.pre.effects, nested_index=plan.nested_address.set_index)
    with pytest.raises(AssertionError, match="nested index notification"):
        _assert_empty(replace(edge.pre, effects=wrong_effects), NO_READY)


def test_invalid_rxdat_last_never_counts_as_event(mshr_ctl_quiet_model):
    _settle(mshr_ctl_quiet_model)
    payload = InvalidRXDAT(mshr_id=0xA1, opcode=0x35, dbid=0x761)
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(QuietCycle(rxdat=payload)))
    plan = QuietCycle(rxdat=replace(payload, last=True))
    _assert_quiet_edge(mshr_ctl_quiet_model.advance(plan))
    following = mshr_ctl_quiet_model.advance(QuietCycle(rxdat=payload))
    _assert_quiet_edge(following)

    # This counter samples raw last and carries it into the next post window.
    raw_count = (0, int(plan.rxdat.last), 0)
    wrong = replace(following, post=_with_perf(following.post, raw_count))
    with pytest.raises(AssertionError, match="post-edge performance"):
        _assert_perf(wrong, ZERO_PERF, ZERO_PERF)


def _assert_reset_history(model, start):
    plan = QuietCycle(ready=ALL_READY)
    for _ in range(2):
        window = model.reset_window(plan)
        _assert_empty(window, (True, True, True, True), reset=True)
        assert window.cycle == start

    for cycle in (start + 1, start + 2):
        edge = model.advance(plan, reset=True)
        _assert_no_accepts(edge)
        for window in (edge.pre, edge.post):
            _assert_empty(window, (True, True, True, True), reset=True)
            assert window.cycle == cycle

    quiet = QuietCycle()
    first = model.advance(quiet)
    second = model.advance(quiet)
    third = model.advance(quiet)
    for cycle, edge in enumerate((first, second, third), start=start + 3):
        assert (edge.pre.cycle, edge.post.cycle) == (cycle, cycle)
        _assert_empty(edge.pre, NO_READY)
        _assert_empty(edge.post, NO_READY)
        _assert_no_accepts(edge)

    _assert_perf(first, None, None)
    _assert_perf(second, None, ZERO_PERF)
    _assert_perf(third, ZERO_PERF, ZERO_PERF)
    return second


def test_reset_preserves_edge_count_and_restarts_performance_window(mshr_ctl_quiet_model):
    _assert_reset_history(mshr_ctl_quiet_model, start=0)
    second = _assert_reset_history(mshr_ctl_quiet_model, start=5)

    # Applying the post-edge mask to both samples exposes the pre sample early.
    early = replace(second, pre=_with_perf(second.pre, ZERO_PERF))
    with pytest.raises(AssertionError, match="pre-edge performance"):
        _assert_perf(early, None, ZERO_PERF)

    # Holding the pre-edge mask through the edge hides the first defined zero.
    late = replace(second, post=_with_perf(second.post, None))
    with pytest.raises(AssertionError, match="post-edge performance"):
        _assert_perf(late, None, ZERO_PERF)
