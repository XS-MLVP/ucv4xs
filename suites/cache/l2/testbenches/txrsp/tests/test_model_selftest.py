"""Independent TXRSP model checks for the leaf contract and fixed closure.

The literal responses and edge histories come from model.py's manual controls
and docs/spec/verification/txrsp.md (判据、身份与结清). Identity, age and phase
are authored with the stimulus. Field projection and zero fill are inferred
for public-292ba8ef6 / DefaultConfig. The checks instantiate no native DUT.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.txrsp.checker import TxrspChecker
from suites.cache.l2.testbenches.txrsp.model import State, fixed_closure_response
from suites.cache.l2.testbenches.txrsp.transactions import Drive, Edge, ExpectedResponse, IDLE_STATUS, MshrPayload, Offer, PipePayload, Response


pytest_plugins = ("pytester",)
pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

PIPE = Offer("P", PipePayload(
    denied=1, tgtID=0x512, srcID=0x077, txnID=0x345, dbID=0x678,
    chiOpcode=0x13, resp=5, fwdState=3, pCrdType=9, traceTag=1,
))
MSHR = Offer("M", MshrPayload(0x123, 0x987, 0x0B, 0))
PIPE_RSP = Response(0, 0x512, 0x345, 0x13, 3, 5, 3, 0, 0x678, 9, 0, 1)
MSHR_RSP = Response(0, 0x123, 0x987, 0x0B, 0, 0, 0, 0, 0, 0, 0, 0)
PIPE_EXPECTED = ExpectedResponse(PIPE_RSP, "Handwritten inferred CP-TXRSP-PIPE-FIELDS / PACKING")
MSHR_EXPECTED = ExpectedResponse(MSHR_RSP, "Handwritten inferred CP-TXRSP-MSHR-FIELDS / PACKING")
P1 = ((1, "pipe", "P"), PIPE_RSP)
M1 = ((1, "mshr", "M"), MSHR_RSP)
M2 = ((2, "mshr", "M"), MSHR_RSP)
READY = Drive(out_ready=True)


def _start_epoch(model):
    assert (model.epoch, model.pending, model.outstanding) == (0, (), ())
    assert model.assert_reset() == ()
    assert model.epoch == 1
    model.release_reset()


def _check_cycle(label, cycle, *, pre=None, due=None, accepted=None, post=None):
    for field, expected in (
        ("pre_head", pre), ("due", due), ("accepted", accepted), ("post_head", post),
    ):
        entry = getattr(cycle, field)
        observed = None if entry is None else (entry.identity, entry.expectation.response)
        assert observed == expected, f"{label}.{field}: expected {expected!r}, got {observed!r}"


@pytest.mark.parametrize(
    ("opcode", "expected"),
    [
        (0x13, PIPE_RSP),
        (0x53, PIPE_RSP),
        (0x52, Response(0, 0x512, 0x345, 0x12, 3, 5, 3, 0, 0x678, 9, 0, 1)),
    ],
    ids=["base", "high-bit-alias", "adjacent-opcode"],
)
def test_fixed_closure_pipe_vector(txrsp_model, opcode, expected):
    _start_epoch(txrsp_model)
    offer = replace(PIPE, payload=replace(PIPE.payload, chiOpcode=opcode))
    prediction = fixed_closure_response(offer)
    assert prediction.response == expected
    assert "inferred" in prediction.basis
    txrsp_model.expect(offer, prediction)
    first = txrsp_model.advance(Drive(pipe=offer, out_ready=True), pressure=opcode != 0x13,
                                pipe_admitted=True)
    planned = ((1, "pipe", "P"), expected)
    _check_cycle("first write", first, accepted=planned, post=planned)
    consume, empty1, empty2 = txrsp_model.drain(timeout_cycles=1)
    _check_cycle("consume", consume, pre=planned, due=planned)
    _check_cycle("first empty", empty1)
    _check_cycle("second empty", empty2)


def test_fixed_closure_mshr_vector():
    prediction = fixed_closure_response(MSHR)
    assert prediction.response == MSHR_RSP
    assert "inferred" in prediction.basis


def test_empty_stall_overlap_and_drain(txrsp_model):
    model = txrsp_model
    _start_epoch(model)
    pipe = model.expect(PIPE, PIPE_EXPECTED)
    mshr = model.expect(MSHR, MSHR_EXPECTED)

    first = model.advance(Drive(pipe=PIPE, out_ready=True))
    _check_cycle("first write", first, accepted=P1, post=P1)
    with pytest.raises(AssertionError, match=r"first write\.pre_head"):
        _check_cycle("first write", replace(first, pre_head=pipe), accepted=P1, post=P1)
    with pytest.raises(AssertionError, match=r"first write\.due"):
        _check_cycle("first write", replace(first, due=pipe), accepted=P1, post=P1)

    stall = model.advance()
    _check_cycle("sink stall", stall, pre=P1, post=P1)
    overlap = model.advance(Drive(mshr=MSHR, out_ready=True), expect_mshr=True)
    _check_cycle("old head and new write", overlap, pre=P1, due=P1, accepted=M1, post=M1)
    with pytest.raises(AssertionError, match=r"old head and new write\.due"):
        _check_cycle("old head and new write", replace(overlap, due=mshr),
                     pre=P1, due=P1, accepted=M1, post=M1)

    with pytest.raises(AssertionError, match=r"unscheduled deliveries.*mshr.*M"):
        model.finish()
    consume, empty1, empty2 = model.drain(timeout_cycles=1)
    _check_cycle("MSHR consumption", consume, pre=M1, due=M1)
    _check_cycle("first empty", empty1)
    _check_cycle("second empty", empty2)
    assert model.state("P") is model.state("M") is State.SCHEDULED


def test_fifo_drain_rejects_lifo(txrsp_model):
    model = txrsp_model
    _start_epoch(model)
    model.expect(PIPE, PIPE_EXPECTED)
    mshr = model.expect(MSHR, MSHR_EXPECTED)
    _check_cycle("Pipe write", model.advance(Drive(pipe=PIPE)), accepted=P1, post=P1)
    held = model.advance(Drive(mshr=MSHR), expect_mshr=True)
    _check_cycle("MSHR behind stalled Pipe", held, pre=P1, accepted=M1, post=P1)

    first, second, empty1, empty2 = model.drain(timeout_cycles=2)
    _check_cycle("first drain", first, pre=P1, due=P1, post=M1)
    _check_cycle("second drain", second, pre=M1, due=M1)
    _check_cycle("first empty", empty1)
    _check_cycle("second empty", empty2)
    lifo = replace(first, pre_head=mshr, due=mshr, post_head=first.pre_head)
    with pytest.raises(AssertionError, match=r"first drain\.pre_head"):
        _check_cycle("first drain", lifo, pre=P1, due=P1, post=M1)


def test_mshr_without_admission_has_no_delivery_obligation(txrsp_model):
    model = txrsp_model
    _start_epoch(model)
    pipe = model.expect(PIPE, PIPE_EXPECTED)
    mshr = model.expect(MSHR, MSHR_EXPECTED)
    refused = model.advance(Drive(pipe=PIPE, mshr=MSHR), pressure=True,
                            pipe_admitted=True, expect_mshr=False)
    _check_cycle("refused MSHR", refused, accepted=P1, post=P1)
    assert model.pending == (pipe,)
    assert model.outstanding == (mshr,)
    assert model.state("M") is State.OFFERED
    with pytest.raises(AssertionError, match=r"refused MSHR\.accepted"):
        _check_cycle("refused MSHR", replace(refused, accepted=mshr), accepted=P1, post=P1)
    with pytest.raises(AssertionError, match=r"no planned acceptance.*mshr.*M"):
        model.finish()

    # Authored pre-edge snapshot from the fixed-closure pressure candidate.
    # Change only sampled ready to catch a spurious physical acceptance.
    snapshot = Edge(
        cycle=1, native_tick=0, epoch=1, phase="pre", reset=False,
        pipe_valid=True, pipe_payload=PIPE.payload, pipe_uid="P",
        mshr_valid=True, mshr_payload=MSHR.payload, mshr_uid="M", mshr_ready=False,
        out_valid=False, out_ready=False, out_payload=Response(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        status=IDLE_STATUS, block_mshr=False, block_sink_b=False,
    )
    checker = TxrspChecker()
    checker.expect(PIPE, PIPE_EXPECTED)
    checker.expect(MSHR, MSHR_EXPECTED)
    with pytest.raises(AssertionError, match=r"MSHR acceptance mismatch for UID 'M' at cycle 1"):
        checker.observe(replace(snapshot, mshr_ready=True), pipe_admitted=True, expect_mshr=False)
    assert checker.observe(snapshot, pipe_admitted=True, expect_mshr=False) is None
    assert checker.pending == ("P",)
    assert checker.outstanding == ("M",)

    permitted = model.advance(Drive(mshr=MSHR, out_ready=True), expect_mshr=True)
    _check_cycle("first permitted MSHR", permitted, pre=P1, due=P1, accepted=M1, post=M1)
    consumed, empty1, empty2 = model.drain(timeout_cycles=1)
    _check_cycle("MSHR once", consumed, pre=M1, due=M1)
    _check_cycle("first empty", empty1)
    _check_cycle("second empty", empty2)


def test_declared_without_offer_cannot_finish(txrsp_model):
    model = txrsp_model
    _start_epoch(model)
    model.expect(PIPE, PIPE_EXPECTED)
    assert model.state("P") is State.PLANNED
    with pytest.raises(AssertionError, match=r"no planned acceptance.*pipe.*P"):
        model.finish()
    _check_cycle("Pipe write", model.advance(Drive(pipe=PIPE, out_ready=True)), accepted=P1, post=P1)
    consumed, empty1, empty2 = model.drain(timeout_cycles=1)
    _check_cycle("Pipe consumption", consumed, pre=P1, due=P1)
    _check_cycle("first empty", empty1)
    _check_cycle("second empty", empty2)


@pytest.mark.parametrize("reset", [False, True], ids=["keep-old", "cancel-epoch"])
def test_reset_epoch_cannot_deliver_stale_head(txrsp_model, reset):
    model = txrsp_model
    _start_epoch(model)
    pipe = model.expect(PIPE, PIPE_EXPECTED)
    _check_cycle("Pipe write", model.advance(Drive(pipe=PIPE)), accepted=P1, post=P1)
    _check_cycle("sink stall", model.advance(), pre=P1, post=P1)
    if not reset:
        consumed, empty1, empty2 = model.drain(timeout_cycles=1)
        _check_cycle("no-reset consumption", consumed, pre=P1, due=P1)
        _check_cycle("first empty", empty1)
        _check_cycle("second empty", empty2)
        return

    assert model.assert_reset(cancel=True) == (pipe,)
    assert (model.epoch, model.head, model.pending, model.outstanding) == (2, None, (), ())
    assert model.state("P") is State.CANCELLED
    marker = Offer("reset-attempt", replace(PIPE.payload, tgtID=0x51A, txnID=0x346))
    held = model.advance(Drive(pipe=marker, out_ready=True, reset=True), pressure=True)
    assert held.epoch == 2
    _check_cycle("reset held", held)
    assert model.pending == model.outstanding == ()

    model.release_reset()
    released = model.advance(READY)
    assert released.epoch == 2
    _check_cycle("released empty", released)
    with pytest.raises(AssertionError, match=r"released empty\.pre_head"):
        _check_cycle("released empty", replace(released, pre_head=pipe))

    model.expect(MSHR, MSHR_EXPECTED)
    fresh = model.advance(Drive(mshr=MSHR, out_ready=True), expect_mshr=True)
    assert fresh.epoch == 2
    _check_cycle("new epoch write", fresh, accepted=M2, post=M2)
    with pytest.raises(AssertionError, match=r"new epoch write\.post_head"):
        _check_cycle("new epoch write", replace(fresh, post_head=pipe), accepted=M2, post=M2)
    with pytest.raises(AssertionError, match=r"new epoch write\.post_head"):
        _check_cycle("new epoch write", replace(fresh, post_head=replace(fresh.post_head, epoch=1)),
                     accepted=M2, post=M2)
    consumed, empty1, empty2 = model.drain(timeout_cycles=1)
    _check_cycle("new epoch consumption", consumed, pre=M2, due=M2)
    _check_cycle("first empty", empty1)
    _check_cycle("second empty", empty2)


def test_fixture_teardown_reports_open_work_and_preserves_body_failure(pytester, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)
    pytester.makeini("[pytest]")
    pytester.makeconftest(f"""
        import runpy
        import sys

        sys.path.insert(0, {str(root)!r})
        fixtures = runpy.run_path({str(root / "tests" / "fixtures.py")!r})
        txrsp_model = fixtures["txrsp_model"]
        pytest_runtest_makereport = fixtures["pytest_runtest_makereport"]
    """)
    pytester.makepyfile(test_fixture_contract="""
        from suites.cache.l2.testbenches.txrsp.transactions import Drive, ExpectedResponse, MshrPayload, Offer, Response

        def register(model, uid):
            offer = Offer(uid, MshrPayload(1, 2, 3, 0))
            expected = ExpectedResponse(
                Response(0, 1, 2, 3, 0, 0, 0, 0, 0, 0, 0, 0), "literal fixture control"
            )
            model.expect(offer, expected)
            return offer

        def test_unsettled_pass(txrsp_model):
            register(txrsp_model, "teardown-witness")

        def test_call_failure(txrsp_model):
            register(txrsp_model, "body-only-witness")
            raise RuntimeError("primary failure from the test body")

        def test_fresh_ledger(txrsp_model):
            assert txrsp_model.epoch == 0
            assert txrsp_model.pending == txrsp_model.outstanding == ()
            offer = register(txrsp_model, "teardown-witness")
            txrsp_model.advance(Drive(mshr=offer), expect_mshr=True)
            txrsp_model.drain(timeout_cycles=1)
    """)
    result = pytester.runpytest_subprocess("-q", "--tb=short")
    result.assert_outcomes(passed=2, failed=1, errors=1)
    result.stdout.fnmatch_lines([
        "*ERROR at teardown of test_unsettled_pass*",
        "*AssertionError: no planned acceptance:*teardown-witness*",
        "*RuntimeError: primary failure from the test body*",
    ])
    assert "AssertionError: no planned acceptance: [(0, 'mshr', 'body-only-witness')]" not in result.stdout.str()
