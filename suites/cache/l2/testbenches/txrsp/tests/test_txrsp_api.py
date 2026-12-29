"""Directed native leaf API checks for public-292ba8ef6 / DefaultConfig.

These width-stress vectors exercise the API and inferred fixed-closure
projection only. IHI 0050E.b Table 13-14 reserves Pipe 0x13. Direct MSHR
CompAck requires 0x02, with no such authority for 0x0B. Keep every edge,
assertion and local count isolated from published functional results.
"""

from dataclasses import replace
from pathlib import Path
from runpy import run_path

import pytest

from suites.cache.l2.testbenches.txrsp.transactions import Drive, ExpectedResponse, MshrPayload, Offer, PipePayload, Response


# Load the bench's coverage definitions even if pytest has loaded coverage.py
# from the installed Python coverage package.
_coverage = run_path(str(Path(__file__).resolve().parents[1] / "coverage.py"))
Delivery = _coverage["Delivery"]
Snapshot = _coverage["Snapshot"]
Status = _coverage["Status"]
TxrspCoverage = _coverage["TxrspCoverage"]
OUTPUT_FIELDS = _coverage["OUTPUT_FIELDS"]

pytestmark = pytest.mark.api

PIPE = Offer("pipe:0", PipePayload(
    denied=1, tgtID=0x512, srcID=0x077, txnID=0x345, dbID=0x678,
    chiOpcode=0x13, resp=5, fwdState=3, pCrdType=9, traceTag=1,
))
MSHR = Offer("mshr:0", MshrPayload(tgtID=0x123, txnID=0x987, opcode=0x0B, traceTag=0))
EXPECTED = {
    PIPE.uid: ExpectedResponse(
        Response(qos=0, tgtID=0x512, txnID=0x345, opcode=0x13, respErr=3, resp=5,
                 fwdState=3, cBusy=0, dbID=0x678, pCrdType=9, tagOp=0, traceTag=1),
        "Authored Pipe pass-through. Inferred fixed-closure projection/constants "
        "from CP-TXRSP-PIPE-FIELDS and CP-TXRSP-PACKING.",
    ),
    MSHR.uid: ExpectedResponse(
        Response(qos=0, tgtID=0x123, txnID=0x987, opcode=0x0B, respErr=0, resp=0,
                 fwdState=0, cBusy=0, dbID=0, pCrdType=0, tagOp=0, traceTag=0),
        "Authored MSHR pass-through. Inferred fixed-closure zero fill "
        "from CP-TXRSP-MSHR-FIELDS and CP-TXRSP-PACKING.",
    ),
}

EMPTY = frozenset({"CP-TXRSP-EMPTY"})
INVALID = frozenset({"CP-TXRSP-INVALID"})
CONSUME = frozenset({"CP-TXRSP-CONSUME"})
CONCURRENT = frozenset({"CP-TXRSP-CONCURRENT"})
PAYLOAD = frozenset({"CP-TXRSP-PIPE-FIELDS", "CP-TXRSP-MSHR-FIELDS"})


def _audit_stress(sampler, capsys, *, edges, delivery=0, storage=0, payload=0):
    """Expose the old contributions for reconciliation, including implicit edges."""
    counts = {}
    for name, group in sampler.groups.items():
        report = group.report()
        if report["samples"]:
            counts[name] = report["samples"]
    expected = {"G-TXRSP-SELECT": edges, "G-TXRSP-MSHR": 1}
    for name, n in (("DELIVERY", delivery), ("STORAGE", storage), ("PAYLOAD", payload)):
        if n:
            expected[f"G-TXRSP-{name}"] = n
    assert counts == expected
    with capsys.disabled():
        print(f"TXRSP pressure capture=False local={counts}")


def _declare(txrsp_env, model):
    for offer in (PIPE, MSHR):
        expected = EXPECTED[offer.uid]
        model.expect(offer, expected)
        txrsp_env.expect(offer, expected)


def _check_head(edge, head):
    detail = f"{edge.phase} cycle {edge.cycle}, planned head {head}"
    assert edge.out_valid == (head is not None), detail
    if head is not None:
        assert edge.out_payload == head.expectation.response, detail


def _check_trace(txrsp_env, model, sampler, planned, observed, *, held=False, empty_at=None):
    """Check the API results against the pre-authored plan, then sample them."""
    txrsp_env.finish()
    model.finish()
    occupancy = 0
    accepted_edges = {}
    deliveries = {}
    pre = []
    post = []
    for plan, actual in zip(planned, observed, strict=True):
        assert (actual.pre.phase, actual.post.phase) == ("pre", "post")
        assert actual.pre.cycle == actual.post.cycle
        if pre:
            assert actual.pre.cycle == pre[-1].cycle + 1
        assert actual.pre.epoch == actual.post.epoch == plan.epoch
        assert actual.pre.normal_edge and not actual.post.reset
        for edge in (actual.pre, actual.post):
            assert edge.out_ready == plan.drive.out_ready
            for source in ("pipe", "mshr"):
                offer = getattr(plan.drive, source)
                assert getattr(edge, f"{source}_valid") == (offer is not None)
                assert getattr(edge, f"{source}_uid") == (offer.uid if offer else None)
                if offer is not None:
                    assert getattr(edge, f"{source}_payload") == offer.payload
        assert actual.mshr_accepted == (plan.expect_mshr is True)
        assert actual.pre.consumes == (plan.due is not None)
        _check_head(actual.pre, plan.pre_head)
        _check_head(actual.post, plan.post_head)

        pre.append(actual.pre.coverage_snapshot(Snapshot, Status, occupancy=occupancy))
        if plan.accepted is not None:
            offer = plan.accepted.offer
            assert offer.uid not in accepted_edges
            accepted_edges[offer.uid] = actual.pre, occupancy
            occupancy += 1

        completion = actual.completion
        if plan.due is None:
            assert completion is None
        else:
            assert completion is not None
            uid = plan.due.offer.uid
            assert completion.uid == uid and uid not in deliveries
            assert completion.edge == actual.pre
            accepted_edge, offer_occupancy = accepted_edges[uid]
            assert completion.accepted.edge == accepted_edge
            assert completion.accepted.offer == plan.due.offer
            assert completion.accepted.source == plan.due.source
            assert completion.fields == OUTPUT_FIELDS
            deliveries[uid] = completion.coverage_delivery(
                Delivery, Snapshot, Status, offer_occupancy=offer_occupancy,
                consume_occupancy=pre[-1].occupancy,
            )
            occupancy -= 1
        post.append(actual.post.coverage_snapshot(Snapshot, Status, occupancy=occupancy))

    assert occupancy == 0
    assert set(accepted_edges) == set(deliveries)
    for index, sample in enumerate(pre):
        history = empty_at.get(index) if empty_at is not None else None
        compared = INVALID if history else CONSUME if held else frozenset()
        sampler.sample_edge(sample, compared=compared, empty_history=history,
                            fields=OUTPUT_FIELDS if sample.out_valid else frozenset())
    return pre, post, deliveries


@pytest.mark.scenario("SC-TXRSP-EMPTY-FIRST", "SC-TXRSP-INVALID-LEAF")
@pytest.mark.parametrize('first,second', [
    pytest.param(PIPE, MSHR, id="pipe-then-mshr"),
    pytest.param(MSHR, PIPE, id="mshr-then-pipe"),
])
async def test_empty_first_and_reentry(txrsp_env, txrsp_model, first, second, capsys):
    """Check normal empty windows, including the first possible consuming edge.

    Local INVALID-LEAF diagnostics include the initial and drained histories.
    """
    model = txrsp_model
    _declare(txrsp_env, model)
    idle = Drive()
    ready = Drive(out_ready=True)

    def plan_first(offer):
        if offer is PIPE:
            return model.advance(Drive(pipe=offer, out_ready=True), pipe_admitted=True)
        return model.advance(Drive(mshr=offer, out_ready=True), expect_mshr=True)

    async def submit_first(offer):
        if offer is PIPE:
            return await txrsp_env.submit_pipe(offer, out_ready=True)
        return await txrsp_env.offer_mshr(offer, expect_accept=True, out_ready=True)

    planned = (
        model.advance(idle), model.advance(ready), plan_first(first), model.advance(ready),
        model.advance(idle), model.advance(ready), plan_first(second),
        *model.drain(timeout_cycles=1, observe_cycles=2),
    )
    observed = (
        await txrsp_env.cycle(idle), await txrsp_env.cycle(ready), await submit_first(first),
        await txrsp_env.receive(timeout_cycles=1),
        await txrsp_env.cycle(idle), await txrsp_env.cycle(ready), await submit_first(second),
        *await txrsp_env.drain(timeout_cycles=1, observe_cycles=2),
    )

    sampler = TxrspCoverage(capture=False)
    pre, post, by_uid = _check_trace(
        txrsp_env, model, sampler, planned, observed,
        empty_at={0: "initial", 1: "initial", 4: "drained", 5: "drained",
                  8: "drained", 9: "drained"},
    )
    for index, offer, history in ((2, first, "initial"), (6, second, "drained")):
        sampler.sample_first_head(pre[index], post[index], offer.uid,
                                  compared=EMPTY, fields=OUTPUT_FIELDS, empty_history=history)
        delivery = by_uid[offer.uid]
        sampler.sample_consumption(
            replace(delivery, compared=EMPTY | INVALID),
            empty_history=history, after_invalid=pre[index - 1],
        )
    _audit_stress(sampler, capsys, edges=10, delivery=8, storage=6)


@pytest.mark.scenario("SC-TXRSP-DELIVERY-HOLD-DRAIN",
                      "SC-TXRSP-PIPE-FIELDS", "SC-TXRSP-MSHR-FIELDS")
async def test_hold_append_and_drain(txrsp_env, txrsp_model, capsys):
    """Hold the head with and without an append, then compare both deliveries.

    Local checks cover both stress vectors, including the nonzero Pipe
    fields checked against the subsequent MSHR zero fill. No slot is reused.
    """
    model = txrsp_model
    _declare(txrsp_env, model)
    planned = (
        model.advance(Drive(pipe=PIPE), pipe_admitted=True),
        model.advance(), model.advance(),
        model.advance(Drive(mshr=MSHR), expect_mshr=True),
        *model.drain(timeout_cycles=2, observe_cycles=2),
    )
    observed = (
        await txrsp_env.submit_pipe(PIPE),
        *await txrsp_env.backpressure(cycles=2),
        await txrsp_env.offer_mshr(MSHR, expect_accept=True),
        *await txrsp_env.drain(timeout_cycles=2, observe_cycles=2),
    )

    sampler = TxrspCoverage(capture=False)
    pre, _, by_uid = _check_trace(txrsp_env, model, sampler, planned, observed, held=True)
    deliveries = []
    for offer in (PIPE, MSHR):
        result = by_uid[offer.uid]
        delivery = replace(result, compared=CONSUME | PAYLOAD)
        hold_fields = OUTPUT_FIELDS if offer is MSHR else frozenset()
        sampler.sample_consumption(delivery, hold_fields=hold_fields)
        deliveries.append(delivery)
    sampler.sample_drain((PIPE.uid, MSHR.uid), deliveries, pre[-2:], compared=CONSUME)
    _audit_stress(sampler, capsys, edges=8, delivery=7, payload=2)


@pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW")
async def test_mshr_accepts_with_old_pipe_pop(txrsp_env, txrsp_model, capsys):
    """Check the Q=1 MSHR append and the simultaneous pop of the old Pipe."""
    model = txrsp_model
    _declare(txrsp_env, model)
    planned = (
        model.advance(Drive(pipe=PIPE), pipe_admitted=True),
        model.advance(Drive(mshr=MSHR, out_ready=True), expect_mshr=True),
        *model.drain(timeout_cycles=1, observe_cycles=2),
    )
    launched = await txrsp_env.submit_pipe(PIPE)
    overlap = await txrsp_env.offer_mshr(MSHR, expect_accept=True, out_ready=True)
    assert overlap.mshr_accepted and overlap.pre.consumes
    assert overlap.completion is not None and overlap.completion.uid == PIPE.uid
    observed = (launched, overlap, *await txrsp_env.drain(timeout_cycles=1, observe_cycles=2))

    sampler = TxrspCoverage(capture=False)
    _, _, by_uid = _check_trace(txrsp_env, model, sampler, planned, observed)
    result = by_uid[MSHR.uid]
    sampler.sample_consumption(
        replace(result, compared=CONCURRENT),
        old_head=by_uid[PIPE.uid],
    )
    _audit_stress(sampler, capsys, edges=5, storage=1)
