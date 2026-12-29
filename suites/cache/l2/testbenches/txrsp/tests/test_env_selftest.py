"""Native TXRSP environment controls. All stimulus goes through transactions."""

from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from runpy import run_path

import pytest

from suites.cache.l2.testbenches.txrsp.checker import ExpectedResponse, TxrspChecker
from suites.cache.l2.testbenches.txrsp.transactions import Drive, MshrPayload, Offer, PipePayload, PipeStatus, Response


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _pipe(uid="pipe", txn=0x345):
    offer = Offer(uid, PipePayload(
        denied=0, tgtID=0x512, srcID=0x217, txnID=txn, dbID=0x37A,
        chiOpcode=4, resp=2, fwdState=1, pCrdType=0, traceTag=1,
    ))
    expected = ExpectedResponse(
        Response(qos=0, tgtID=0x512, txnID=txn, opcode=4, respErr=0, resp=2, fwdState=1,
                 cBusy=0, dbID=0x37A, pCrdType=0, tagOp=0, traceTag=1),
        "Fixed leaf transport control from authored input and candidate CP-TXRSP-PIPE-FIELDS",
    )
    return offer, expected


def _mshr(uid="mshr"):
    offer = Offer(uid, MshrPayload(tgtID=0x123, txnID=0x987, opcode=3, traceTag=0))
    expected = ExpectedResponse(
        Response(qos=0, tgtID=0x123, txnID=0x987, opcode=3, respErr=0, resp=0, fwdState=0,
                 cBusy=0, dbID=0, pCrdType=0, tagOp=0, traceTag=0),
        "Fixed leaf transport control from authored input and candidate CP-TXRSP-MSHR-FIELDS",
    )
    return offer, expected


async def test_native_full_transaction_path(txrsp_env):
    empty = await txrsp_env.cycle()
    assert not empty.pre.out_valid and not empty.post.out_valid
    assert empty.pre.cycle == empty.post.cycle
    between = await txrsp_env.probe()
    assert between.phase == "between"
    assert between.native_tick == empty.post.native_tick

    pipe, pipe_expected = _pipe()
    mshr, mshr_expected = _mshr()
    txrsp_env.expect(pipe, pipe_expected)
    txrsp_env.expect(mshr, mshr_expected)
    status = (PipeStatus(0, 3, 5, 1), PipeStatus(0, 2, 1, 0),
              PipeStatus(0, 4, 7, 1), PipeStatus(0, 5, 4, 0))
    first = await txrsp_env.cycle(Drive(pipe=pipe, out_ready=True, status=status), pipe_admitted=True)
    assert first.pre.pipe_uid == pipe.uid and first.pre.pipe_payload == pipe.payload
    assert first.pre.status == first.post.status == status
    assert not first.pre.consumes and first.post.out_valid
    assert first.post.out_payload == pipe_expected.response
    assert first.completion is None
    with pytest.raises(FrozenInstanceError):
        first.pre.out_ready = False

    overlap = await txrsp_env.cycle(Drive(mshr=mshr, out_ready=True), expect_mshr=True)
    assert overlap.pre.mshr_payload == mshr.payload
    assert overlap.pre.accepts_mshr and overlap.pre.consumes
    assert overlap.completion.uid == pipe.uid
    assert overlap.post.out_payload == mshr_expected.response

    delivered = await txrsp_env.cycle(Drive(out_ready=True))
    assert delivered.completion.uid == mshr.uid
    coverage = run_path(str(Path(__file__).resolve().parents[1] / "coverage.py"))
    delivery = delivered.completion.coverage_delivery(
        coverage["Delivery"], coverage["Snapshot"], coverage["Status"],
        offer_occupancy=1, consume_occupancy=1,
    )
    assert delivery.matched and delivery.source == "mshr"
    assert delivery.fields == coverage["OUTPUT_FIELDS"]
    assert not delivery.compared
    coverage["TxrspCoverage"](capture=False).sample_consumption(delivery)
    assert not delivered.post.out_valid
    for _ in range(2):
        assert not (await txrsp_env.cycle(Drive(out_ready=True))).pre.consumes
    txrsp_env.finish()


async def _two_responses(txrsp_env):
    pipe, ep = _pipe()
    mshr, em = _mshr()
    txrsp_env.expect(pipe, ep)
    txrsp_env.expect(mshr, em)
    first = await txrsp_env.cycle(Drive(pipe=pipe), pipe_admitted=True)
    second = await txrsp_env.cycle(Drive(mshr=mshr), expect_mshr=True)
    consumed = [await txrsp_env.cycle(Drive(out_ready=True)) for _ in range(2)]
    assert [cycle.completion.uid for cycle in consumed] == [pipe.uid, mshr.uid]
    empty = await txrsp_env.cycle(Drive(out_ready=True))
    assert not empty.pre.out_valid
    txrsp_env.finish()
    return pipe, ep, mshr, em, first, second, consumed, empty


@pytest.mark.parametrize('fault,message', [
    ("field", "wrong fields fwdState"),
    ("identity", "wrong identity"),
    ("order", "out-of-order"),
    ("duplicate", "duplicate response"),
])
async def test_checker_rejects_one_fault_in_native_trace(txrsp_env, fault, message):
    pipe, ep, mshr, em, first, second, consumed, empty = await _two_responses(txrsp_env)
    checker = TxrspChecker()
    if fault == "field":
        ep = replace(ep, response=replace(ep.response, fwdState=ep.response.fwdState ^ 1))
    elif fault == "identity":
        ep = replace(ep, response=replace(ep.response, txnID=ep.response.txnID ^ 1))
    checker.expect(pipe, ep)
    checker.expect(mshr, em)
    checker.observe(first.pre, pipe_admitted=True)
    if fault in ("field", "identity"):
        with pytest.raises(AssertionError, match=message):
            checker.check_head(first.post)
        return

    checker.check_head(first.post)
    checker.observe(second.pre, expect_mshr=True)
    checker.check_head(second.post)
    if fault == "order":
        wrong_head = replace(consumed[0].pre, out_payload=consumed[1].pre.out_payload)
        with pytest.raises(AssertionError, match=message):
            checker.observe(wrong_head)
        return

    for cycle in consumed:
        assert checker.observe(cycle.pre).uid == cycle.completion.uid
    checker.finish()
    repeated = replace(empty.pre, out_valid=True, out_payload=consumed[-1].pre.out_payload)
    with pytest.raises(AssertionError, match=message):
        checker.observe(repeated)


async def test_mshr_not_accepted_until_ready(txrsp_env):
    # Capacity-limited witness, with no dual-source overlap and no status pressure.
    for index in range(14):
        offer, expected = _pipe(f"pipe:{index}", index)
        txrsp_env.expect(offer, expected)
        await txrsp_env.cycle(Drive(pipe=offer), pipe_admitted=True)
    waiter, expected = _mshr()
    txrsp_env.expect(waiter, expected)
    held = await txrsp_env.cycle(Drive(mshr=waiter), expect_mshr=False)
    assert held.pre.mshr_valid and not held.pre.accepts_mshr
    assert held.pre.block_mshr and not held.pre.block_sink_b
    with pytest.raises(AssertionError, match="not accepted.*mshr"):
        txrsp_env.finish()

    # A native release edge may change ready only for the next rising edge.
    released = await txrsp_env.cycle(Drive(mshr=waiter, out_ready=True), expect_mshr=False)
    assert released.completion.uid == "pipe:0"
    assert not released.pre.mshr_ready and released.post.mshr_ready
    accepted = await txrsp_env.cycle(Drive(mshr=waiter, out_ready=True), expect_mshr=True)
    assert accepted.pre.accepts_mshr and accepted.completion.uid == "pipe:1"
    assert txrsp_env.pending == tuple(f"pipe:{i}" for i in range(2, 14)) + (waiter.uid,)
    drained = [await txrsp_env.cycle(Drive(out_ready=True)) for _ in range(13)]
    assert [cycle.completion.uid for cycle in drained] == [
        *(f"pipe:{i}" for i in range(2, 14)), waiter.uid,
    ]
    txrsp_env.finish()


async def test_uncompleted_accepted_offer_is_detected(txrsp_env):
    offer, expected = _pipe()
    txrsp_env.expect(offer, expected)
    await txrsp_env.cycle(Drive(pipe=offer), pipe_admitted=True)
    held = await txrsp_env.cycle()
    assert held.pre.out_valid and not held.pre.consumes
    assert held.completion is None
    with pytest.raises(AssertionError, match="accepted but not completed.*pipe"):
        txrsp_env.finish()
    released = await txrsp_env.cycle(Drive(out_ready=True))
    assert released.completion.uid == offer.uid
    txrsp_env.finish()


async def test_binding_rejects_missing_and_duplicate_claim(txrsp_env, txrsp_native_dut):
    from suites.cache.l2.testbenches.txrsp.env.bundle import DRIVER_INPUTS, PORTS, TxrspBundle
    from suites.cache.l2.testbenches.txrsp.env.driver import TxrspDriver

    required = DRIVER_INPUTS[-1]

    class MissingPort:
        def __getattr__(self, name):
            if name == required:
                raise AttributeError(name)
            return getattr(txrsp_native_dut, name)

    with pytest.raises(ValueError, match=f"missing TXRSP port {required}"):
        TxrspBundle(MissingPort())

    class AliasedPort:
        def __init__(self, original, substitute):
            self.original = original
            self.substitute = substitute

        def __getattr__(self, name):
            return getattr(txrsp_native_dut, self.substitute if name == self.original else name)

    multibit_input = next(name for name, shape in PORTS.items() if shape == ("input", 11))
    multibit_output = next(name for name, shape in PORTS.items() if shape == ("output", 11))
    for substitution in (required, multibit_output):
        with pytest.raises(ValueError, match=f"{multibit_input} expected input/11"):
            TxrspBundle(AliasedPort(multibit_input, substitution))

    valid_bundle = TxrspBundle(txrsp_native_dut)
    with pytest.raises(ValueError, match="duplicate TXRSP port in claim"):
        valid_bundle.driver_signals((required, required))
    with pytest.raises(RuntimeError, match="signals already have a driver"):
        async with TxrspDriver(valid_bundle):
            pytest.fail("overlapping driver should fail to acquire its claim")

    with pytest.raises(TypeError, match="traceTag"):
        MshrPayload(tgtID=1, txnID=2, opcode=3)
    assert not (await txrsp_env.cycle()).pre.out_valid
    txrsp_env.finish()


async def test_fixture_execution_releases_claims_after_exception(txrsp_native_dut):
    from suites.cache.l2.testbenches.txrsp.env.agent import TxrspAgent

    class BodyFailure(Exception):
        pass

    first = TxrspAgent(txrsp_native_dut)
    with pytest.raises(BodyFailure, match="first failure"):
        async with first:
            assert not (await first.cycle()).pre.out_valid
            raise BodyFailure("first failure")
    with pytest.raises(RuntimeError, match="closed"):
        await first.cycle()

    async with TxrspAgent(txrsp_native_dut) as second:
        reset = await second.reset()
        assert reset.asserted.epoch == 1 and not reset.released.reset
        assert reset.before.native_tick == reset.asserted.native_tick
        assert reset.before.cycle == reset.asserted.cycle
        assert reset.released.native_tick == reset.held[-1].post.native_tick
        assert all(step.pre.reset and not step.post.out_valid for step in reset.held)
        assert not reset.released.out_valid
        second.finish()
