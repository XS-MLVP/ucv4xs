"""Run the real fixture and exercise failure detection at its boundaries."""

from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import patch

import pytest

from suites.cache.llc.testbenches.rxreq import checker, coverage
from suites.cache.llc.testbenches.rxreq.env import RxreqBundle, open_environment
from suites.cache.llc.testbenches.rxreq.env.agent import RxreqDriver, RxreqMonitor
from suites.cache.llc.testbenches.rxreq.transactions import (
    AddressBit20Witness,
    AddressBit21Witness,
    ColdAcquireBlockNtoTReadUniqueWitness,
    ColdGetReadNotSharedDirtyWitness,
    OrdinaryStreamFirstWitness,
    OrdinaryStreamSecondWitness,
    Request,
    RequestPayload,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

# Distinct, full-width bit patterns for facility checks on Slice bank zero.
# The sample carries no assertion of product opcode or CHI eligibility.
PAYLOAD = RequestPayload(
    tgtID=0x405, srcID=0x227, txnID=0x833, opcode=0x35, size=2,
    addr=(1 << 47) + (1 << 21) + (3 << 8) + 16,
    allowRetry=1, order=2, pCrdType=9, memAttr_allocate=1,
    memAttr_cacheable=0, memAttr_device=1, memAttr_ewa=0,
    snpAttr=0, expCompAck=1,
)


async def test_handoff_wait_and_off_edge_reset(rxreq_env):
    first = Request(1, PAYLOAD)
    assert await rxreq_env.offer(first, ready=False) is None
    assert await rxreq_env.offer(first, ready=False) is None
    handoff = await rxreq_env.offer(first, ready=True)
    assert handoff.uid == 1
    assert handoff.task["reqID"] == 0
    assert (handoff.task["tag"], handoff.task["set"], handoff.task["off"]) == (0x4000001, 3, 16)
    assert (handoff.task["tgtID"], handoff.task["srcID"], handoff.task["txnID"]) == (
        0x405, 0x227, 0x833,
    )

    second = Request(2, replace(PAYLOAD, txnID=0x104))
    handoff = await rxreq_env.offer(second, ready=True)
    assert handoff.uid == 2 and handoff.task["reqID"] == 1
    asserted = await rxreq_env.set_reset(True)
    assert asserted.clock == 0 and asserted.low_id == 0
    await rxreq_env.diagnostic(PAYLOAD, ready=True, rising=True)
    released = await rxreq_env.set_reset(False)
    assert released.clock == 0 and released.low_id == 0
    resumed = await rxreq_env.offer(Request(3, PAYLOAD), ready=True)
    assert resumed.uid == 3 and resumed.task["reqID"] == 0
    await rxreq_env.finish(observe_cycles=2)


async def test_wrong_expected_task_field_is_rejected(rxreq_native_dut, monkeypatch):
    correct_task = checker.task_fields

    def wrong_task(payload, preceding_accepts):
        fields = correct_task(payload, preceding_accepts)
        fields["txnID"] ^= 1 << 11
        return fields

    monkeypatch.setattr(checker, "task_fields", wrong_task)
    with pytest.raises(AssertionError, match="candidate task fields"):
        async with open_environment(rxreq_native_dut, capture=False) as agent:
            await agent.offer(Request(1, PAYLOAD), ready=True)


async def test_handshake_first_error_keeps_reached_without_checked_credit(rxreq_native_dut, monkeypatch):
    request = Request(41, PAYLOAD)
    capture = RxreqMonitor.capture

    def missing_task_valid(monitor):
        sample = capture(monitor)
        if sample.clock == 0 and sample.req_valid and sample.task_ready:
            # Corrupt one observed level at the monitor boundary, on a real release edge.
            assert sample.task_valid
            return replace(sample, task_valid=False)
        return sample

    with pytest.raises(AssertionError, match="UID 41 was never accepted"):
        async with open_environment(rxreq_native_dut, capture=False) as rxreq_env:
            assert await rxreq_env.offer(request, ready=False) is None
            monkeypatch.setattr(RxreqMonitor, "capture", missing_task_valid)
            with patch.object(coverage, "_sample_fields", wraps=coverage._sample_fields) as samples:
                with pytest.raises(AssertionError, match="candidate task valid"):
                    await rxreq_env.offer(request, ready=True)

            # Drive 11, observed source fire 1 and task fire 0. Any checked bin is extra.
            assert [call.args[1] for call in samples.call_args_list] == [
                {"valid_ready": 3, "drive_and_actual_fires": 0b1110},
            ]
            with pytest.raises(AssertionError, match="UID 41 was never accepted"):
                await rxreq_env.finish()


def _assert_offer_edge(edge, request, *, ready, next_id):
    for sample in (edge.pre, edge.post):
        assert not sample.reset
        assert sample.request == request.payload
        assert sample.req_valid and sample.task_valid
        assert (sample.req_ready, sample.task_ready) == (ready, ready)
    assert (edge.pre.low_id, edge.post.low_id) == (0, next_id)


@pytest.mark.parametrize("completion", ["explicit", "context-exit", "drained"])
async def test_first_dual_fire_requires_checked_handoff(rxreq_native_dut, completion):
    request = Request(61, PAYLOAD)
    correct_task = checker.task_fields
    capture = RxreqMonitor.capture
    observed = []

    def wrong_task(payload, preceding_accepts):
        fields = correct_task(payload, preceding_accepts)
        fields["txnID"] ^= 1 << 11
        return fields

    def observe(monitor):
        sample = capture(monitor)
        observed.append(sample)
        return sample

    comparison = "candidate task fields"
    unsettled = r"all accepted UIDs checked and handed off in order"
    expected_exit = {
        "explicit": pytest.raises(AssertionError, match=comparison),
        "context-exit": pytest.raises(AssertionError, match=unsettled),
        "drained": nullcontext(),
    }[completion]
    with expected_exit as escaped:
        async with open_environment(rxreq_native_dut, bank=0, capture=False) as agent:
            assert agent.delivered_uids == ()
            if completion == "drained":
                handoff = await agent.offer(request, ready=True)
                _assert_offer_edge(agent.last_edge, request, ready=True, next_id=1)
                assert (handoff.uid, handoff.task["txnID"]) == (61, PAYLOAD.txnID)
                assert agent.delivered_uids == (61,)
                await agent.finish()
                return

            before = agent.last_edge
            with patch.object(RxreqMonitor, "capture", observe), \
                    patch.object(checker, "task_fields", wrong_task), \
                    patch.object(coverage, "_sample_fields", wraps=coverage._sample_fields) as samples:
                with pytest.raises(AssertionError, match=comparison) as primary:
                    await agent.offer(request, ready=True)

            pre, post = observed
            assert (pre.clock, post.clock) == (0, 1)
            assert (pre.low_id, post.low_id) == (0, 1)
            for sample in observed:
                assert not sample.reset and sample.request == request.payload
                assert sample.req_valid and sample.req_ready
                assert sample.task_valid and sample.task_ready
                assert sample.task["txnID"] == PAYLOAD.txnID
            assert [call.args[1] for call in samples.call_args_list] == [
                {"valid_ready": 3, "drive_and_actual_fires": 0b1111},
            ]
            assert agent.last_edge is before
            assert agent.delivered_uids == agent.identity_checked_uids == ()

            if completion == "explicit":
                with pytest.raises(AssertionError, match=unsettled) as finish_error:
                    await agent.finish()
                assert "61" in str(finish_error.value)
                raise primary.value

    if completion == "explicit":
        assert escaped.value is primary.value
    else:
        assert "61" in str(escaped.value)


async def test_finish_reports_an_unaccepted_uid(rxreq_env):
    request = Request(71, PAYLOAD)
    assert await rxreq_env.offer(request, ready=False) is None
    waited = rxreq_env.last_edge
    _assert_offer_edge(waited, request, ready=False, next_id=0)
    with pytest.raises(AssertionError, match="UID 71 was never accepted"):
        await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.last_edge is waited
    assert rxreq_env.delivered_uids == ()
    with pytest.raises(ValueError, match="UID 71 must hold"):
        await rxreq_env.offer(Request(72, PAYLOAD), ready=True)
    handoff = await rxreq_env.offer(request, ready=True)
    accepted = rxreq_env.last_edge
    _assert_offer_edge(accepted, request, ready=True, next_id=1)
    assert (handoff.uid, handoff.cycle, handoff.task["reqID"]) == (71, waited.cycle + 1, 0)
    with pytest.raises(ValueError, match="duplicate offered UID 71"):
        await rxreq_env.offer(request, ready=True)
    await rxreq_env.finish(observe_cycles=1)
    assert rxreq_env.last_edge.cycle == accepted.cycle + 1
    assert rxreq_env.last_edge.post.low_id == 1
    assert rxreq_env.delivered_uids == (71,)
    assert rxreq_env.identity_checked_uids == ()


@pytest.mark.parametrize("exit_mode", ["pending", "drained", "body-error"])
async def test_context_exit_with_fixed_bank_backpressure(rxreq_native_dut, exit_mode):
    request = Request(71, PAYLOAD)
    primary = RuntimeError("primary error with a pending UID")
    expected = {
        "pending": pytest.raises(AssertionError, match="UID 71 was never accepted"),
        "drained": nullcontext(),
        "body-error": pytest.raises(RuntimeError, match="primary error with a pending UID"),
    }[exit_mode]
    clocks = []
    rxreq_native_dut.StepRis(lambda cycle: clocks.append(("rise", cycle)))
    rxreq_native_dut.StepFal(lambda cycle: clocks.append(("fall", cycle)))

    with patch.object(RxreqDriver, "drive", autospec=True, side_effect=RxreqDriver.drive) as drives, \
            patch.object(RxreqMonitor, "capture", autospec=True, side_effect=RxreqMonitor.capture) as captures, \
            patch.object(coverage, "_sample_fields", wraps=coverage._sample_fields) as samples:
        def activity():
            return len(clocks), drives.call_count, captures.call_count, samples.call_count

        with expected as raised:
            async with open_environment(rxreq_native_dut, bank=0, capture=False) as agent:
                for _ in range(2):
                    assert await agent.offer(request, ready=False) is None
                    _assert_offer_edge(agent.last_edge, request, ready=False, next_id=0)
                    assert agent.delivered_uids == ()
                waited = agent.last_edge

                delivered = ()
                if exit_mode == "drained":
                    handoff = await agent.offer(request, ready=True)
                    _assert_offer_edge(agent.last_edge, request, ready=True, next_id=1)
                    assert (handoff.uid, handoff.cycle, handoff.task["reqID"]) == (71, waited.cycle + 1, 0)
                    delivered = (71,)
                before_exit = agent.last_edge
                assert agent.delivered_uids == delivered
                assert agent.identity_checked_uids == ()
                before_activity = activity()
                assert all(before_activity)  # Each probe observed work before the exit.
                if exit_mode == "body-error":
                    raise primary

        assert activity() == before_activity

    assert agent.last_edge is before_exit
    assert agent.delivered_uids == delivered
    assert agent.identity_checked_uids == ()
    if exit_mode == "body-error":
        assert raised.value is primary


def test_rejects_missing_binding_and_duplicate_claim(rxreq_native_dut):
    class PinView:
        """Inject one binding defect while forwarding all other live native pins."""

        def __init__(self, field, replacement):
            self.field = field
            self.replacement = replacement

        def __getattr__(self, name):
            return self.replacement if name == self.field else getattr(rxreq_native_dut, name)

    with pytest.raises(ValueError, match="missing output pin io_task_bits_txnID"):
        RxreqBundle(PinView("io_task_bits_txnID", None))
    with pytest.raises(ValueError, match="io_req_bits_tgtID width 12, expected 11"):
        RxreqBundle(PinView("io_req_bits_tgtID", rxreq_native_dut.io_req_bits_txnID))
    with pytest.raises(ValueError, match="io_task_bits_size direction .* expected output"):
        RxreqBundle(PinView("io_task_bits_size", rxreq_native_dut.io_req_bits_size))
    with pytest.raises(ValueError, match="io_req_bits_srcID aliases io_req_bits_tgtID"):
        RxreqBundle(PinView("io_req_bits_srcID", rxreq_native_dut.io_req_bits_tgtID))

    bundle = RxreqBundle(rxreq_native_dut)
    owner = object()
    bundle.claim(owner, "io_req_valid")
    with pytest.raises(ValueError, match="duplicate claim for io_req_valid"):
        bundle.claim(object(), "reset", "io_req_valid")
    # The failed composite claim should leave the other input unclaimed.
    bundle.claim(owner, "reset")
    with pytest.raises(ValueError, match="drive without driver ownership for reset"):
        bundle.drive(object(), {"reset": 1})
    with pytest.raises(ValueError, match="already bound"):
        RxreqBundle(rxreq_native_dut)


async def test_only_frozen_witnesses_qualify_production_credit(rxreq_env):
    initial = rxreq_env.last_edge
    first = OrdinaryStreamFirstWitness(uid=91)
    second = OrdinaryStreamSecondWitness(uid=92)
    counterfeit = Request(90, first.payload, production_supported=True, txn_id_applicable=True)
    with pytest.raises(ValueError, match="requires a source-bound witness"):
        await rxreq_env.offer(counterfeit, ready=True)
    with pytest.raises(ValueError, match="immediately adjacent edge"):
        await rxreq_env.offer(second, ready=True)
    assert rxreq_env.last_edge is initial
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == ()

    first_handoff = await rxreq_env.offer(first, ready=True)
    first_edge = rxreq_env.last_edge
    with pytest.raises(ValueError, match="inserted idle edge"):
        await rxreq_env.idle(ready=True)
    with pytest.raises(ValueError, match="inserted isolated observation"):
        await rxreq_env.diagnostic(first.payload, ready=True)
    with pytest.raises(ValueError, match="ready high"):
        await rxreq_env.offer(second, ready=False)
    assert rxreq_env.last_edge is first_edge
    assert rxreq_env.diagnostic_samples == ()
    second_handoff = await rxreq_env.offer(second, ready=True)
    assert second_handoff.cycle == first_handoff.cycle + 1
    with pytest.raises(ValueError, match="cannot be replayed"):
        await rxreq_env.offer(OrdinaryStreamFirstWitness(uid=93), ready=True)
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (91, 92)


# Only the two recorded bank-0 histories have this timing. Their first
# payloads are identical, so a value-only match cannot distinguish sources.
SPACED_PAIRS = [
    pytest.param(AddressBit20Witness, AddressBit21Witness,
                 ColdAcquireBlockNtoTReadUniqueWitness, id="address"),
    pytest.param(ColdGetReadNotSharedDirtyWitness, ColdAcquireBlockNtoTReadUniqueWitness,
                 AddressBit21Witness, id="opcode"),
]


async def _reject_before_drive(rxreq_env, action, reason):
    before = rxreq_env.last_edge
    accounts = rxreq_env.delivered_uids, rxreq_env.identity_checked_uids
    with patch.object(RxreqDriver, "drive", autospec=True, side_effect=RxreqDriver.drive) as drives, \
            patch.object(coverage, "_sample_fields", wraps=coverage._sample_fields) as samples:
        try:
            await action
        except ValueError as exc:
            assert reason in str(exc)
        else:
            pytest.fail(f"expected {reason}, drives={drives.call_count}, "
                        f"delivered={rxreq_env.delivered_uids}, identities={rxreq_env.identity_checked_uids}, "
                        f"samples={[c.args[1] for c in samples.call_args_list]}")
        drives.assert_not_called()
        samples.assert_not_called()
    assert rxreq_env.last_edge is before
    assert (rxreq_env.delivered_uids, rxreq_env.identity_checked_uids) == accounts


@pytest.mark.parametrize("first,second,foreign", SPACED_PAIRS)
async def test_spaced_requires_fresh_prefix(rxreq_env, first, second, foreign):
    await _reject_before_drive(rxreq_env, rxreq_env.offer(second(2), ready=True), "first UID")
    await _reject_before_drive(rxreq_env, rxreq_env.offer(first(1), ready=False), "ready high")
    await rxreq_env.offer(Request(3, PAYLOAD), ready=True)
    await _reject_before_drive(rxreq_env, rxreq_env.offer(first(4), ready=True), "empty history")
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == (3,)
    assert rxreq_env.identity_checked_uids == ()


@pytest.mark.parametrize("first,second,foreign", SPACED_PAIRS)
@pytest.mark.parametrize("fault", ["early", "late", "cross", "reset", "interrupt", "missing", "replay"])
async def test_spaced_pair_admission_and_recovery(rxreq_env, first, second, foreign, fault):
    start = await rxreq_env.offer(first(1), ready=True)
    assert start.task["reqID"] == 0
    if fault == "reset":
        await _reject_before_drive(rxreq_env, rxreq_env.set_reset(True), "inserted reset")
    elif fault == "interrupt":
        await _reject_before_drive(rxreq_env, rxreq_env.offer(Request(3, PAYLOAD), ready=True), "same source")
        await _reject_before_drive(rxreq_env, rxreq_env.offer(OrdinaryStreamFirstWitness(3), ready=True), "same source")
        await _reject_before_drive(rxreq_env, rxreq_env.offer(first(3), ready=True), "same source")
        await _reject_before_drive(rxreq_env, rxreq_env.diagnostic(PAYLOAD, ready=True), "isolated observation")
    elif fault == "missing":
        await _reject_before_drive(rxreq_env, rxreq_env.finish(observe_cycles=2), "missing its second UID")

    for _ in range(5):
        assert await rxreq_env.idle(ready=True) is None
    if fault == "early":
        await _reject_before_drive(rxreq_env, rxreq_env.offer(second(2), ready=True), "6 idle edges")
    assert await rxreq_env.idle(ready=True) is None
    if fault == "late":
        await _reject_before_drive(rxreq_env, rxreq_env.idle(ready=True), "6 idle edges")
    elif fault == "cross":
        assert second.source != foreign.source
        await _reject_before_drive(rxreq_env, rxreq_env.offer(foreign(2), ready=True), "same source")
    elif fault == "missing":
        await _reject_before_drive(rxreq_env, rxreq_env.finish(), "missing its second UID")
        await _reject_before_drive(rxreq_env, rxreq_env.offer(second(2), ready=False), "ready high")
        await _reject_before_drive(rxreq_env, rxreq_env.offer(second(1), ready=True), "duplicate offered UID")

    end = await rxreq_env.offer(second(2), ready=True)
    assert end.cycle == start.cycle + 7 and end.task["reqID"] == 1
    if fault == "replay":
        await _reject_before_drive(rxreq_env, rxreq_env.offer(first(3), ready=True), "empty history")
        await _reject_before_drive(rxreq_env, rxreq_env.offer(second(4), ready=True), "first UID")
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (1, 2)


async def test_spaced_context_exit_requires_second_uid(rxreq_native_dut):
    with pytest.raises(ValueError, match="missing its second UID"):
        async with open_environment(rxreq_native_dut, capture=False) as agent:
            accepted = await agent.offer(AddressBit20Witness(1), ready=True)
            assert accepted.uid == 1


async def test_adjacent_context_exit_requires_second_uid(rxreq_native_dut):
    with pytest.raises(ValueError, match="missing its second adjacent UID"):
        async with open_environment(rxreq_native_dut, capture=False) as agent:
            accepted = await agent.offer(OrdinaryStreamFirstWitness(1), ready=True)
            assert accepted.uid == 1
            with pytest.raises(ValueError, match="missing its second adjacent UID"):
                await agent.finish(observe_cycles=2)
            assert agent.last_edge.cycle == accepted.cycle
