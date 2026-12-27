"""Controlled TXREQ environment checks, outside DUT functional coverage."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txreq.coverage import Source
from suites.cache.l2.testbenches.txreq.env.agent import TxreqEnv
from suites.cache.l2.testbenches.txreq.env.bundle import TxreqBundle
from suites.cache.l2.testbenches.txreq.transactions import Cycle, Expected, Request, Uid, first_read_unique

pytestmark = [pytest.mark.envcheck, pytest.mark.selftest]

# Frozen candidate fixture for the specification's address sample at slice 2.
# Every output field has a literal expectation independent of the DUT reading.
_MSHR_INPUT = {
    "qos": 3, "tgtID": 2, "txnID": 0x831, "opcode": 1, "size": 6, "addr": 0x40,
    "likelyshared": 0, "allowRetry": 1, "order": 2, "pCrdType": 0,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 0,
    "memAttr_ewa": 0, "snpAttr": 0, "expCompAck": 1,
}
_OUTPUT = {
    "qos": 3, "txnID": 0x831, "returnNID": 0, "stashNIDValid": 0,
    "returnTxnID": 0, "opcode": 1, "addr": 0x180, "ns": 0, "likelyshared": 0,
    "allowRetry": 1, "order": 2, "pCrdType": 0, "memAttr_allocate": 1,
    "memAttr_cacheable": 1, "memAttr_device": 0, "memAttr_ewa": 0,
    "snpAttr": 0, "lpIDWithPadding": 0, "snoopMe": 0, "expCompAck": 1,
    "tagOp": 0, "traceTag": 0, "mpam_perfMonGroup": 0, "mpam_partID": 0,
    "mpam_mpamNS": 0, "rsvdc": 0,
}


def mshr(sequence, *, generation=0, wrong_field=False):
    txn_id = _MSHR_INPUT["txnID"] + sequence
    fields = dict(_MSHR_INPUT, txnID=txn_id)
    expected = dict(_OUTPUT, txnID=txn_id, memAttr_device=int(wrong_field))
    return Request(Uid(generation, Source.MSHR, sequence), fields, Expected(
        "TXREQ verification spec, frozen address sample and visible-field table at slice 2",
        lambda slice_id: expected,
    ))


def pipe(sequence):
    fields = {
        key: value for key, value in _MSHR_INPUT.items()
        if key not in {"qos", "size", "order", "snpAttr"}
    }
    fields.update(srcID=3, txnID=0x341 + sequence)
    expected = dict(_OUTPUT, qos=14, txnID=fields["txnID"], order=0, snpAttr=1)
    return Request(Uid(0, Source.PIPE, sequence), fields, Expected(
        "TXREQ verification spec, frozen pipe profile and address sample at slice 2",
        lambda slice_id: expected,
    ))


def test_offer_requires_complete_input_and_answer():
    request = mshr(0)
    assert Cycle(mshr=request, slice_id=2).mshr.bits == _MSHR_INPUT
    for key, value, reason in (
        ("unknown", 0, "extra="), ("txnID", 4096, "does not fit"),
        ("size", True, "does not fit"),
    ):
        with pytest.raises(ValueError, match=reason):
            replace(request, bits=dict(request.bits, **{key: value}))
    missing = dict(request.bits)
    del missing["tgtID"]
    with pytest.raises(ValueError, match="missing=.*tgtID"):
        replace(request, bits=missing)
    with pytest.raises(ValueError, match="offer requires an expected payload"):
        Cycle(mshr=replace(request, expected=None))
    for fields in (dict(_OUTPUT, extra=0), {k: v for k, v in _OUTPUT.items() if k != "ns"}):
        wrong = Expected("incomplete or extended answer", lambda _, fields=fields: fields)
        with pytest.raises(ValueError, match="field mismatch"):
            Cycle(mshr=replace(request, expected=wrong), slice_id=2)
    with pytest.raises(ValueError, match="pipe priority"):
        Cycle(pipe=pipe(0), mshr=request, mshr_accept=True, slice_id=2)


def test_first_issue_profile_and_frozen_identity():
    # Constructor control only. No parent permission or DUT traffic here.
    fields = dict(_MSHR_INPUT, opcode=7, order=0, snpAttr=1)
    answer = dict(_OUTPUT, opcode=7, order=0, snpAttr=1, addr=0x100)
    oracle = Expected("Slice 0 frozen address table, constructor control", lambda _: answer)
    request = first_read_unique(fields, expected=oracle)
    assert request.uid == Uid(0, Source.MSHR, 0)
    assert request.expected.at_slice(0) == answer
    for key, value in (
        ("opcode", 0x26), ("size", 5), ("addr", 0x41), ("allowRetry", 0),
        ("pCrdType", 1), ("order", 2), ("snpAttr", 0), ("expCompAck", 0),
        ("memAttr_device", 1), ("memAttr_cacheable", 0), ("txnID", 1),
    ):
        with pytest.raises(ValueError, match="aligned" if key == "addr" else key):
            first_read_unique(dict(fields, **{key: value}), expected=oracle)
    with pytest.raises(ValueError, match="fixed Slice 0"):
        Cycle(mshr=request, slice_id=2)
    fields["txnID"] = answer["txnID"] = 3
    assert request.bits["txnID"] == request.expected.at_slice(0)["txnID"] == 0x831


async def test_offered_uid_waits_for_observed_acceptance(txreq_env):
    p, m = pipe(0), mshr(0)
    first = await txreq_env.exchange(txreq_env.plan(Cycle(pipe=p, mshr=m, slice_id=2)))
    assert first.mshr_offered == m.uid and first.mshr_accepted is None
    assert first.pipe_emitted == first.pipe_candidate == p.uid
    assert txreq_env.status(m.uid).offered_edge == 1
    assert txreq_env.status(m.uid).accepted_edge is None
    second = await txreq_env.exchange(txreq_env.plan(Cycle(mshr=m, ready=True, slice_id=2)))
    assert second.mshr_offered == second.mshr_accepted == m.uid
    assert second.delivery.uid == p.uid
    assert second.after.out_payload == _OUTPUT
    assert txreq_env.status(m.uid).offered_edge == 1
    assert txreq_env.status(m.uid).accepted_edge == 2
    await txreq_env.settle(txreq_env.plan(Cycle(ready=True, slice_id=2)))
    await txreq_env.finish(timeout_cycles=1)
    assert txreq_env.status(m.uid).delivered_edge == 3
    txreq_env.require_complete()


async def test_session_reentry_preserves_outer_context(txreq_native_dut):
    txreq = TxreqEnv(txreq_native_dut, capture=False)
    async with txreq as active:
        assert active is txreq
        with pytest.raises(RuntimeError, match="cannot be reopened"):
            async with txreq:
                pytest.fail("nested entry replaced the active session")
        await active.finish(timeout_cycles=0)
        active.require_complete()
    assert not txreq_native_dut.GetXClock().IsControlled()
    with pytest.raises(RuntimeError, match="cannot be reopened"):
        async with txreq.session():
            pytest.fail("session reopened after exit")


async def test_session_propagates_body_error(txreq_native_dut):
    txreq = TxreqEnv(txreq_native_dut, capture=False)
    failure = RuntimeError("injected scenario error")
    with pytest.raises(RuntimeError, match="injected scenario error") as caught:
        async with txreq as active:
            await active.exchange(Cycle())
            raise failure
    assert caught.value is failure
    assert not txreq_native_dut.GetXClock().IsControlled()
    with pytest.raises(RuntimeError, match="open session"):
        await txreq.exchange(Cycle())


async def test_startup_failure_unwinds_session(txreq_native_dut, monkeypatch):
    txreq = TxreqEnv(txreq_native_dut, capture=False)
    failure = RuntimeError("injected Execution startup error")
    close = txreq._backend.close
    closed = []

    async def fail_start(execution):
        assert execution is txreq._execution
        raise failure

    def record_close():
        close()
        closed.append(True)

    monkeypatch.setattr(type(txreq._execution), "__aenter__", fail_start)
    monkeypatch.setattr(txreq._backend, "close", record_close)
    with pytest.raises(RuntimeError, match="injected Execution startup error") as caught:
        async with txreq:
            pytest.fail("failed startup exposed a session")
    assert caught.value is failure
    assert closed == [True]
    assert txreq._session_manager is None
    assert not txreq_native_dut.GetXClock().IsControlled()


async def test_close_error_preserves_body_failure(txreq_native_dut, monkeypatch):
    txreq = TxreqEnv(txreq_native_dut, capture=False)
    close = txreq._backend.close
    cleanup = RuntimeError("injected backend close error")

    def fail_after_close():
        close()
        raise cleanup

    monkeypatch.setattr(txreq._backend, "close", fail_after_close)
    with pytest.raises(RuntimeError, match="injected backend close error") as caught:
        async with txreq:
            await txreq.exchange(Cycle())
            txreq.require_complete()
    assert caught.value is cleanup
    assert isinstance(cleanup.__context__, AssertionError)
    assert "did not complete its finish checks" in str(cleanup.__context__)
    assert txreq._session_manager is None
    assert not txreq_native_dut.GetXClock().IsControlled()


async def test_old_head_and_mshr_accept_same_edge(txreq_env):
    first = mshr(0)
    second = mshr(1)
    launch = Cycle(mshr=first, mshr_accept=True, ready=True, slice_id=2)
    empty = await txreq_env.cycle(launch)
    assert empty.accepts_mshr and not empty.out_valid

    simultaneous = await txreq_env.cycle(replace(launch, mshr=second))
    assert simultaneous.edge == empty.edge + 1
    assert simultaneous.accepts_mshr and simultaneous.delivers
    assert simultaneous.out_payload == _OUTPUT
    assert simultaneous.mshr_payload["txnID"] == second.bits["txnID"]
    assert txreq_env.checker.accepted == {first.uid: empty.edge, second.uid: simultaneous.edge}
    assert txreq_env.checker.delivered == {first.uid: simultaneous.edge}

    tail = await txreq_env.cycle(Cycle(ready=True, slice_id=2))
    assert tail.out_payload["txnID"] == second.bits["txnID"]
    assert simultaneous.out_payload["txnID"] == first.bits["txnID"]
    with pytest.raises(TypeError, match="does not support item assignment"):
        simultaneous.out_payload["txnID"] = 0
    await txreq_env.finish(timeout_cycles=0)
    points = {point["name"]: point for point in txreq_env.coverage.groups[0].report()["points"]}
    assert points["request_valids"]["counts"]["mshr_only"] == 2
    assert points["request_valids_x_old_delivery"]["counts"]["neither_with_delivery"] == 1
    assert points["competition"]["samples"] == 0


async def test_missing_simultaneous_acceptance_is_detected(txreq_env, monkeypatch):
    first, second = mshr(0), mshr(1)
    launch = Cycle(mshr=first, mshr_accept=True, ready=True, slice_id=2)
    assert (await txreq_env.exchange(launch)).mshr_accepted == first.uid
    snapshot = txreq_env._monitor.snapshot
    simultaneous = []

    def miss_acceptance(edge, depth):
        sample = snapshot(edge, depth)
        if (sample.delivers and sample.accepts_mshr
                and sample.mshr_txn_id == second.bits["txnID"]
                and sample.out_payload["txnID"] == first.bits["txnID"]):
            simultaneous.append(sample)
            return replace(sample, mshr_ready=False)
        return sample

    monkeypatch.setattr(txreq_env._monitor, "snapshot", miss_acceptance)
    with pytest.raises(AssertionError, match="edge 2 MSHR acceptance: expected True, observed False"):
        await txreq_env.exchange(replace(launch, mshr=second))
    assert len(simultaneous) == 1 and simultaneous[0].out_payload == _OUTPUT
    assert txreq_env.checker.accepted == {first.uid: 1}
    assert txreq_env.checker.delivered == {}


@pytest.mark.parametrize("txreq_precondition", ["high", "low"], indirect=True)
async def test_reset_trace_rejects_missing_launch(txreq_env, txreq_precondition):
    """Check fixture readbacks and guard against counting idle edges as a delivery."""
    initial = int(txreq_precondition == "high")
    assert txreq_env._reset_trace == ((0, initial),) + ((1, 1), (0, 1), (0, 0)) * 50
    results = [await txreq_env.exchange(Cycle(ready=edge >= 3)) for edge in range(1, 6)]
    assert all(not r.before.out_valid and not r.after.out_valid for r in results)
    uid = Uid(0, Source.MSHR, 0)
    with pytest.raises(ValueError, match="this session's first five checked results"):
        txreq_env.check_simulation_convergence([replace(results[0]), *results[1:]], uid)
    with pytest.raises(AssertionError, match="release UID history"):
        txreq_env.check_simulation_convergence(results, uid)
    await txreq_env.finish(timeout_cycles=0)
    txreq_env.require_complete()


async def test_waiting_offer_and_pipe_candidate(txreq_env):
    p, m = pipe(0), mshr(0)
    fight = await txreq_env.cycle(Cycle(pipe=p, pipe_enqueue=True, mshr=m, slice_id=2,
                                  expected_mshr_ready=False))
    assert fight.pipe_valid and fight.mshr_valid and not fight.accepts_mshr
    assert m.uid in txreq_env.checker.offered and m.uid not in txreq_env.checker.accepted
    assert p.uid in txreq_env.checker.pipe_candidates and p.uid not in txreq_env.checker.accepted

    release = await txreq_env.cycle(Cycle(mshr=m, mshr_accept=True, slice_id=2, ready=True,
                                    expected_mshr_ready=True))
    assert release.accepts_mshr and release.out_payload["txnID"] == p.bits["txnID"]
    assert txreq_env.checker.offered[m.uid] == fight.edge
    assert txreq_env.checker.accepted[m.uid] == release.edge
    await txreq_env.settle(Cycle(slice_id=2, ready=True))
    await txreq_env.finish(timeout_cycles=1)
    assert set(txreq_env.checker.delivered) == {p.uid, m.uid}


async def test_wrong_expected_rejected_on_first_valid_head(txreq_env):
    request = mshr(0, wrong_field=True)
    launch = Cycle(mshr=request, mshr_accept=True, slice_id=2)
    with pytest.raises(AssertionError, match=r"edge 1 after rise .*out\.memAttr_device: expected 1, observed 0") as first:
        await txreq_env.cycle(launch)
    assert txreq_env.checker.accepted == {request.uid: 1}
    assert request.uid not in txreq_env.checker.delivered
    with pytest.raises(AssertionError, match=r"out\.memAttr_device") as finish:
        await txreq_env.finish(timeout_cycles=1)
    assert finish.value is first.value


async def test_bounded_finish_rejects_undelivered_uid(txreq_env):
    request = mshr(0)
    accepted = await txreq_env.cycle(Cycle(mshr=request, mshr_accept=True, slice_id=2))
    assert accepted.accepts_mshr
    stalled = await txreq_env.settle(Cycle(slice_id=2))
    assert stalled.out_valid and not stalled.out_ready
    with pytest.raises(AssertionError, match="unfinished: outstanding="):
        await txreq_env.finish(timeout_cycles=2)
    assert txreq_env.checker.outstanding == (request.uid,)
    assert txreq_env.checker.delivered == {}


async def test_async_reset_cancels_only_local_pending(txreq_env):
    first, pending = mshr(0), mshr(1)
    launch = Cycle(mshr=first, mshr_accept=True, slice_id=2)
    await txreq_env.cycle(launch)
    await txreq_env.cycle(replace(launch, mshr=pending, ready=True))
    stalled = await txreq_env.settle(Cycle(slice_id=2))
    reset = await txreq_env.settle(Cycle(slice_id=2, reset=True))
    assert stalled.edge == reset.edge
    assert stalled.out_valid and reset.reset and not reset.out_valid
    assert txreq_env.checker.delivered.keys() == {first.uid}
    assert txreq_env.checker.cancelled.keys() == {pending.uid}
    new = mshr(2, generation=1)
    empty = await txreq_env.cycle(replace(launch, mshr=new))
    assert empty.accepts_mshr and not empty.out_valid
    await txreq_env.settle(Cycle(slice_id=2, ready=True))
    await txreq_env.finish(timeout_cycles=1)
    assert txreq_env.checker.delivered.keys() == {first.uid, new.uid}


def test_strict_port_binding_and_claim(txreq_native_dut):
    class PortOverride:
        def __init__(self, name, replacement=None):
            self.name, self.replacement = name, replacement

        def __getattr__(self, name):
            if name != self.name:
                return getattr(txreq_native_dut, name)
            if self.replacement is None:
                raise AttributeError(name)
            return getattr(txreq_native_dut, self.replacement)

    with pytest.raises(ValueError, match="missing TXREQ port: io_out_valid"):
        TxreqBundle(PortOverride("io_out_valid"))
    with pytest.raises(ValueError, match="io_out_bits_addr: expected 48 bits, got 12"):
        TxreqBundle(PortOverride("io_out_bits_addr", "io_out_bits_txnID"))
    with pytest.raises(ValueError, match="io_out_valid: wrong direction"):
        TxreqBundle(PortOverride("io_out_valid", "io_out_ready"))

    drive = TxreqBundle(txreq_native_dut).claim_driver(object())
    with pytest.raises(RuntimeError, match="already claimed"):
        TxreqBundle(txreq_native_dut).claim_driver(object())
    with pytest.raises(ValueError, match="cannot write io_out_valid"):
        drive({"io_out_valid": 1})


async def test_frozen_fields_reject_single_wrong_expectation(txreq_env):
    """Exercise check_head on the same live head for every control in spec line 50."""
    request = mshr(0)
    uid = request.uid
    launch = await txreq_env.exchange(Cycle(mshr=request, mshr_accept=True, slice_id=2))
    head = launch.after
    assert launch.mshr_accepted == uid and launch.delivery is None
    assert head.out_valid and not head.out_ready and head.out_payload == _OUTPUT
    assert txreq_env.checker.head_uid == uid and txreq_env.status(uid).delivered_edge is None

    tag = f"edge {launch.before.edge} after rise"
    txreq_env.checker.check_head(tag, head, _OUTPUT)
    for field in (
        "returnNID", "stashNIDValid", "returnTxnID", "ns", "lpIDWithPadding",
        "snoopMe", "tagOp", "traceTag", "mpam_perfMonGroup", "mpam_partID",
        "mpam_mpamNS", "rsvdc",
    ):
        wrong = {**_OUTPUT, field: 1}
        with pytest.raises(AssertionError) as rejected:
            txreq_env.checker.check_head(tag, head, wrong)
        assert str(rejected.value) == f"TXREQ {tag} {uid} out.{field}: expected 1, observed 0"

    assert head.out_payload == _OUTPUT
    assert txreq_env.checker.head_uid == uid and txreq_env.status(uid).delivered_edge is None
    txreq_env.checker.check_head(tag, head, _OUTPUT)
    service = await txreq_env.exchange(Cycle(ready=True, slice_id=2))
    assert service.before.delivers and not service.after.out_valid
    assert service.delivery.uid == uid and service.delivery.payload == _OUTPUT
    assert txreq_env.checker.delivered == {uid: service.before.edge}
    assert not txreq_env.checker.outstanding
    await txreq_env.finish(timeout_cycles=0)
    txreq_env.require_complete()
