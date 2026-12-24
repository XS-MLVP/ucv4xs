"""FusionDecoder verification environment.

Native construction lives here so the root fixture only owns registration and
release.  ``FusionDecoderEnv`` exposes reset and legal-cycle transaction methods
on top of the real exported Bundle, a single input driver, a rising-edge phase
monitor and the independent checker.
"""

from __future__ import annotations

import asyncio

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFusionDecoder = _ucv_load_dut_class('fusion_decoder')

from suites.backend.ctrl.testbenches.fusion_decoder.env.bundle import BundleContractError, FusionDecoderBundle
from suites.backend.ctrl.testbenches.fusion_decoder.env.driver import CycleRequest, FusionDecoderDriver
from suites.backend.ctrl.testbenches.fusion_decoder.env.monitor import CycleSnapshot, FusionDecoderMonitor
from suites.backend.ctrl.testbenches.fusion_decoder.transactions import (
    InstructionPair,
    PairAcceptance,
    PairOffer,
    PairResponse,
    TransactionContractError,
)


def _response_request(request):
    """Build the response-phase request.

    The response phase must keep the legal ``dec.optype`` (and reset/config)
    stable while deasserting the accepted handshake, so that live 24/25 fuOpType
    composition is sampled under its documented stable-input precondition.  A
    legal wait request (no pair ready) is held unchanged so consecutive
    ``ready=0`` edges remain a continuous wait.
    """

    if isinstance(request, InstructionPair):
        dec_optype = [0] * 7
        dec_optype[request.pair] = request.dec_optype
        return CycleRequest(
            dec_optype=tuple(dec_optype),
            disable_fusion=request.disable_fusion,
        )
    if not any(request.ready):
        return request
    return CycleRequest(
        dec_optype=request.dec_optype,
        disable_fusion=request.disable_fusion,
        reset=request.reset,
    )


def create_native_dut(seed: int) -> DUTFusionDecoder:
    """Construct the native DUT, register its real clock pin and seed argv."""

    native_dut = DUTFusionDecoder([f"+seed={seed}"])
    native_dut.InitClock("clock")
    return native_dut


class FusionDecoderEnv:
    """Transaction facade over one Execution, driver, monitor and checker."""

    def __init__(
        self,
        dut,
        execution,
        driver,
        monitor,
        checker,
        transaction_groups,
        aux_group,
    ) -> None:
        self.dut = dut
        self.execution = execution
        self.driver = driver
        self.monitor = monitor
        self.checker = checker
        self.transaction_groups = transaction_groups
        self.aux_group = aux_group
        self.last_accepted_snapshot = None
        self.last_result_snapshot = None
        self.last_offer = None
        self.last_acceptance = None
        self.last_response = None
        self._next_transaction_uid = 1
        self._entered = False
        self._finished = False

    async def __aenter__(self):
        if self._entered:
            raise RuntimeError("environment is already entered")
        if self._finished:
            raise RuntimeError("environment is already finished")
        self._entered = True
        await self.reset()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            await self.finish()
        except Exception:
            if exc_type is None:
                raise
        return False

    async def cycle(self, request: CycleRequest, *, expected=None, timeout_s: float = 10.0):
        if self._finished:
            raise RuntimeError("environment is already finished")
        if not isinstance(request, CycleRequest):
            raise TypeError("env.cycle requires a CycleRequest")
        self.monitor.drain()
        await self.driver.send(request)
        accepted_transfer = await asyncio.wait_for(self.monitor.recv(), timeout=timeout_s)
        snapshot = accepted_transfer.value
        self.last_accepted_snapshot = snapshot
        self.checker.observe(snapshot, accepted_pairs=snapshot.accepted_pairs())

        self.monitor.drain()
        await self.driver.send(_response_request(request))
        result_transfer = await asyncio.wait_for(self.monitor.recv(), timeout=timeout_s)
        snapshot = result_transfer.value
        self.last_result_snapshot = snapshot
        self.checker.observe(
            snapshot,
            accepted_pairs=(),
            reset_high=bool(request.reset),
        )
        if expected is not None:
            self.checker.check_expected(expected, snapshot.outputs)
        return snapshot

    async def reset(self):
        self.checker.require_reset_release()
        await self.cycle(CycleRequest.idle(reset=1))
        return await self.cycle(CycleRequest.idle(reset=0))

    async def idle(self, cycles: int = 1, *, disable_fusion=0):
        if cycles <= 0:
            raise ValueError("idle cycles must be positive")
        snapshot = None
        for _ in range(cycles):
            snapshot = await self.cycle(
                CycleRequest.idle(disable_fusion=disable_fusion)
            )
        return snapshot

    async def drive_pair(
        self,
        pair: int,
        first_word: int,
        second_word: int,
        *,
        ready: int = 1,
        dec_optype: int = 0,
        disable_fusion: int = 0,
        expected=None,
    ):
        request = CycleRequest.for_pair(
            pair,
            first_word,
            second_word,
            ready=ready,
            dec_optype=dec_optype,
            disable_fusion=disable_fusion,
        )
        return await self.cycle(request, expected=expected)

    async def drive_pairs(
        self,
        pairs,
        *,
        disable_fusion: int = 0,
        expected=None,
    ):
        request = CycleRequest.from_pairs(pairs, disable_fusion=disable_fusion)
        return await self.cycle(request, expected=expected)

    def _check_transaction_open(self):
        if self._finished:
            raise RuntimeError("environment is already finished")

    async def offer(self, request, *, timeout_s: float = 10.0) -> PairOffer:
        """Emit one legal pair request and return a request-emission receipt.

        Traceability: R-ACCEPT/C-ACCEPT/S-ACCEPT and R-CAPTURE/C-CAPTURE/
        S-CAPTURE.  Emission is not acceptance; call ``await_accept`` for the
        real fire edge.
        """

        self._check_transaction_open()
        if not isinstance(request, InstructionPair):
            raise TypeError("env.offer requires an InstructionPair")
        uid = self._next_transaction_uid
        self._next_transaction_uid += 1
        self.monitor.drain()
        await self.driver.send(
            CycleRequest.for_pair(
                request.pair,
                request.first_word,
                request.second_word,
                ready=request.ready,
                dec_optype=request.dec_optype,
                disable_fusion=request.disable_fusion,
            )
        )
        self.checker.record_offer(uid, request.pair)
        offer = PairOffer(uid=uid, request=request)
        self.last_offer = offer
        return offer

    async def await_accept(
        self, offer: PairOffer, *, timeout_s: float = 10.0
    ) -> PairAcceptance:
        """Observe the real rising-edge acceptance and its first latched response.

        Traceability: R-ACCEPT/C-ACCEPT/S-ACCEPT.  The snapshot is taken at the
        acceptance rising edge, so its input levels are the actual held request
        and its outputs are the first latched response.  A pair fires iff both
        slot valid levels and the pair ready level are high; ``ready=0`` settles
        the offer as a legal wait with no response obligation.
        """

        self._check_transaction_open()
        if not isinstance(offer, PairOffer):
            raise TypeError("env.await_accept requires a PairOffer")
        transfer = await asyncio.wait_for(self.monitor.recv(), timeout=timeout_s)
        snapshot = transfer.value
        self.last_accepted_snapshot = snapshot
        actual_pairs = snapshot.accepted_pairs()
        self.checker.observe(snapshot, accepted_pairs=actual_pairs)
        if offer.request.pair in actual_pairs:
            self.checker.record_accept(offer.uid)
        else:
            self.checker.record_reject(offer.uid)
        acceptance = PairAcceptance(
            uid=offer.uid,
            request=offer.request,
            snapshot=snapshot,
            accepted_pairs=actual_pairs,
        )
        self.last_acceptance = acceptance
        return acceptance

    async def await_response(
        self, acceptance: PairAcceptance, *, timeout_s: float = 10.0
    ) -> PairResponse:
        """Observe the one-register-cycle response and settle its obligation.

        Traceability: R-CLEAR/C-CLEAR/S-CLEAR.  The response is latched state,
        not a ready/valid handshake; ``finish`` later proves that no accepted
        transaction was left without a response.
        """

        self._check_transaction_open()
        if not isinstance(acceptance, PairAcceptance):
            raise TypeError("env.await_response requires a PairAcceptance")
        self.monitor.drain()
        await self.driver.send(_response_request(acceptance.request))
        transfer = await asyncio.wait_for(self.monitor.recv(), timeout=timeout_s)
        snapshot = transfer.value
        self.last_result_snapshot = snapshot
        self.checker.observe(snapshot, accepted_pairs=())
        if acceptance.accepted:
            self.checker.record_complete(acceptance.uid)
        response = PairResponse(
            uid=acceptance.uid,
            request=acceptance.request,
            snapshot=snapshot,
        )
        self.last_response = response
        return response

    async def transaction(
        self, request, *, expected=None, timeout_s: float = 10.0
    ) -> PairResponse:
        """Run offer -> real acceptance -> response for one legal pair.

        This is the stable API used by later basic API tests.  It does not
        touch physical pins and does not add an extra ``Step`` inside
        ``Execution``; timing advancement stays in ``await_response``.
        """

        offer = await self.offer(request, timeout_s=timeout_s)
        acceptance = await self.await_accept(offer, timeout_s=timeout_s)
        response = await self.await_response(acceptance, timeout_s=timeout_s)
        if expected is not None:
            self.checker.check_expected(expected, response.snapshot.outputs)
        return response

    def sample_transaction_coverage(self, transaction_snapshot):
        from suites.backend.ctrl.testbenches.fusion_decoder.coverage import sample_all_transactions

        return sample_all_transactions(self.transaction_groups, transaction_snapshot)

    def aux_report(self):
        return self.aux_group.report()

    async def finish(self):
        if self._finished:
            return
        self._finished = True
        self.checker.finish()


__all__ = [
    "BundleContractError",
    "CycleRequest",
    "CycleSnapshot",
    "DUTFusionDecoder",
    "FusionDecoderBundle",
    "FusionDecoderDriver",
    "FusionDecoderEnv",
    "FusionDecoderMonitor",
    "InstructionPair",
    "PairAcceptance",
    "PairOffer",
    "PairResponse",
    "TransactionContractError",
    "create_native_dut",
]
