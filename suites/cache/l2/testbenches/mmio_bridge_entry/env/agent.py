"""Assemble the typed, lifecycle-aware transaction API over the native DUT."""

from contextlib import asynccontextmanager

from toffee import Agent, Execution, FallingEdge

from suites.cache.l2.testbenches.mmio_bridge_entry.checker import EdgeChecker, ObligationError
from suites.cache.l2.testbenches.mmio_bridge_entry.coverage import CoverageMonitor
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion,
    EdgeExpectation,
    ExchangeOutcome,
    Outputs,
    Request,
    RxData,
    RxResponse,
    Stimulus,
    TransactionProgress,
)

from .backend import NativeClockBackend
from .bundle import bind_bundle
from .driver import InputDriver, encode
from .monitor import EdgeMonitor


RESET_OUTPUTS = Outputs(request_ready=True)
RESET_EDGE = EdgeExpectation(RESET_OUTPUTS, RESET_OUTPUTS)


class BridgeEnv:
    def __init__(self, dut, *, capture=True):
        self.dut = dut
        ports = bind_bundle(dut)
        self.ports = ports
        self._driver = InputDriver(ports)
        self._monitor = EdgeMonitor(ports)
        self._checker = EdgeChecker()
        self._coverage = CoverageMonitor(capture=capture)
        self._running = False
        self._edge = 0
        self._last_rising_tick = int(dut.GetXClock().GetHalfTick())
        self._previous = None
        self._last_expectation = None
        self._stepping = False
        self._entry_ids = {}

    @asynccontextmanager
    async def start(self):
        """Run one Execution for the fixture lifetime, with reverse-order cleanup."""
        backend = NativeClockBackend(self.dut.GetXClock())
        try:
            async with Execution(
                backend,
                agents=[Agent("mmio_bridge_entry", driver=self._driver)],
            ):
                self._running = True
                try:
                    await self.reset()
                    yield self
                finally:
                    self._running = False
        finally:
            backend.close()

    async def reset(self):
        """Assert two edges of reset, then check the release edge."""
        for active in (True, True, False):
            await self.cycle(
                Stimulus(reset=active),
                RESET_EDGE,
            )

    @staticmethod
    def _validate_uid(uid):
        if type(uid) is not int or uid < 0:
            raise ValueError("uid must be a nonnegative integer")
        return uid

    def _entry_key(self, uid, *, epoch=None):
        selected_epoch = self._checker.epoch if epoch is None else epoch
        return selected_epoch, uid

    def _resolve_entry_id(self, uid, entry_id, *, require_existing):
        key = self._entry_key(uid)
        stored = self._entry_ids.get(key)
        if entry_id is None:
            if stored is None:
                raise ValueError(
                    "entry_id is required for a new transaction; "
                    "later edges use the stored value"
                )
            return stored
        if type(entry_id) is not int:
            raise TypeError("entry_id must be an int")
        if not 0 <= entry_id < 2:
            raise ValueError("entry_id must be an unsigned 1-bit value")
        if stored is not None and stored != entry_id:
            raise ValueError(
                f"entry_id changed for uid={uid}: {stored} -> {entry_id}"
            )
        if require_existing and stored is None:
            raise ValueError(
                f"uid={uid} has no transaction in the current reset epoch"
            )
        return entry_id

    def progress(self, uid: int, *, epoch: int | None = None):
        """Return the checked history of an offer in a reset epoch."""
        return self._checker.progress(uid, epoch=epoch)

    def _require_live(self, uid, *, accepted):
        self._validate_uid(uid)
        try:
            progress = self.progress(uid)
        except KeyError as exc:
            raise ValueError(
                f"uid={uid} has no transaction in the current reset epoch"
            ) from exc
        if progress.cancelled_at is not None:
            raise ObligationError(
                f"uid={uid} was cancelled by reset at edge {progress.cancelled_at}"
            )
        if progress.released_at is not None:
            raise ObligationError(
                f"uid={uid} already finished at edge {progress.released_at}"
            )
        if accepted and progress.accepted_at is None:
            raise ObligationError(
                f"uid={uid} was emitted but not accepted by the DUT"
            )
        return progress

    def require_accepted(self, uid: int, *, epoch: int | None = None):
        """Require a checked request acceptance and return its progress."""
        progress = self.progress(uid, epoch=epoch)
        if progress.accepted_at is None:
            raise ObligationError(
                f"uid={uid} request was not accepted: {progress}"
            )
        return progress

    def require_response_returned(
        self,
        uid: int,
        *,
        epoch: int | None = None,
    ):
        """Require that the checked DUT response has become visible."""
        progress = self.progress(uid, epoch=epoch)
        if progress.response_observed_at is None:
            raise ObligationError(
                f"uid={uid} response has not returned: {progress}"
            )
        return progress

    def require_response_consumed(
        self,
        uid: int,
        *,
        epoch: int | None = None,
    ):
        """Require an actual N^- response handshake, distinct from release."""
        progress = self.progress(uid, epoch=epoch)
        if progress.response_consumed_at is None:
            raise ObligationError(
                f"uid={uid} response has not been consumed: {progress}"
            )
        return progress

    def require_finished(self, uid: int, *, epoch: int | None = None):
        """Require consumption and release with no cancellation or open debt."""
        progress = self.progress(uid, epoch=epoch)
        if progress.cancelled_at is not None:
            raise ObligationError(
                f"uid={uid} was cancelled at edge {progress.cancelled_at}"
            )
        if progress.released_at is None:
            missing = []
            if progress.accepted_at is None:
                missing.append("request_acceptance")
            if progress.response_observed_at is None:
                missing.append("response_return")
            if progress.response_consumed_at is None:
                missing.append("response_consumption")
            missing.append("release")
            raise ObligationError(
                f"uid={uid} is not finished; missing {', '.join(missing)}"
            )
        return progress

    async def exchange(
        self,
        expected: EdgeExpectation,
        *,
        uid: int | None = None,
        entry_id: int | None = None,
        request: Request | None = None,
        completion: Completion | None = None,
        accept_tx_request: bool = False,
        accept_tx_data: bool = False,
        consume_response: bool = False,
        return_rx_response: RxResponse | None = None,
        return_rx_data: RxData | None = None,
        grant_credit: bool = False,
        reset: bool = False,
        diagnostic: bool = False,
    ) -> ExchangeOutcome:
        """Apply one semantic transaction edge and return lifecycle outcomes.

        Tests name request emission, peer acceptance, response return and
        consumption through these fields; they never write pins or advance the
        Execution. ``expected`` must come from an independent oracle.
        """
        if request is not None and not isinstance(request, Request):
            raise TypeError("request must be a Request")
        if completion is not None and not isinstance(completion, Completion):
            raise TypeError("completion must be a Completion")
        if return_rx_response is not None and not isinstance(
            return_rx_response,
            RxResponse,
        ):
            raise TypeError("return_rx_response must be an RxResponse")
        if return_rx_data is not None and not isinstance(return_rx_data, RxData):
            raise TypeError("return_rx_data must be an RxData")
        if type(diagnostic) is not bool:
            raise TypeError("diagnostic must be a bool")

        peer_event = any((
            accept_tx_request,
            accept_tx_data,
            consume_response,
            grant_credit,
            return_rx_response is not None,
            return_rx_data is not None,
        ))
        if reset:
            if any((
                uid is not None,
                entry_id is not None,
                request is not None,
                completion is not None,
                peer_event,
            )):
                raise ValueError("reset cannot be combined with transaction events")
            resolved_entry_id = 0
        else:
            if request is not None:
                self._validate_uid(request.uid)
                if uid is not None and uid != request.uid:
                    raise ValueError("uid does not match request.uid")
                uid = request.uid
            elif completion is not None:
                raise ValueError("completion requires a new request offer")

            if uid is None:
                if peer_event:
                    raise ValueError(
                        "uid is required for peer acceptance or response events"
                    )
                if entry_id is not None:
                    raise ValueError("entry_id requires uid or request")
                resolved_entry_id = 0
            else:
                self._validate_uid(uid)
                if request is None:
                    self._require_live(uid, accepted=peer_event)
                resolved_entry_id = self._resolve_entry_id(
                    uid,
                    entry_id,
                    require_existing=request is None,
                )

        stimulus = Stimulus(
            request=request,
            rx_response=return_rx_response,
            rx_data=return_rx_data,
            response_ready=consume_response,
            tx_request_ready=accept_tx_request,
            tx_data_ready=accept_tx_data,
            entry_id=resolved_entry_id,
            credit_grant=grant_credit,
            reset=reset,
        )
        outputs = await self.cycle(
            stimulus,
            expected,
            completion=completion,
            diagnostic=diagnostic,
        )

        if request is not None:
            self._entry_ids[self._entry_key(request.uid)] = resolved_entry_id

        progress = self.progress(uid) if uid is not None else None
        return ExchangeOutcome(
            outputs=outputs,
            request_emitted=request is not None,
            request_accepted=bool(
                progress is not None
                and progress.accepted_at == self._edge
            ),
            response_returned=bool(
                progress is not None
                and progress.response_observed_at is not None
            ),
            response_consumed=bool(
                progress is not None
                and progress.response_consumed_at == self._edge
            ),
            finished=bool(
                progress is not None
                and progress.released_at is not None
                and progress.cancelled_at is None
            ),
            progress=progress,
        )

    async def offer(
        self,
        request: Request,
        completion: Completion,
        expected: EdgeExpectation,
        *,
        entry_id: int | None = None,
        **events,
    ) -> ExchangeOutcome:
        """Emit one request offer; acceptance is reported separately."""
        if not isinstance(request, Request):
            raise TypeError("request must be a Request")
        if not isinstance(completion, Completion):
            raise TypeError("completion must be a Completion")
        return await self.exchange(
            expected,
            request=request,
            completion=completion,
            entry_id=entry_id,
            **events,
        )

    async def finish_transaction(
        self,
        uid: int,
        *,
        observe_cycles: int = 2,
    ) -> TransactionProgress:
        """Require lifecycle completion, then check an environment-owned tail."""
        progress = self.require_finished(uid)
        await self.finish(observe_cycles=observe_cycles)
        return progress

    async def cycle(
        self,
        stimulus: Stimulus,
        expected: EdgeExpectation,
        *,
        completion: Completion | None = None,
        diagnostic: bool = False,
    ) -> Outputs:
        """Low-level checked edge primitive used by the semantic API."""
        if not self._running or self._stepping:
            raise RuntimeError(
                "cycle requires the running environment and one transaction caller"
            )
        if (
            not isinstance(expected, EdgeExpectation)
            or type(diagnostic) is not bool
        ):
            raise TypeError(
                "cycle requires an EdgeExpectation and a bool diagnostic flag"
            )
        driven = encode(stimulus)
        self._checker.validate_stimulus(
            self._edge + 1,
            stimulus,
            completion,
            diagnostic,
        )
        self._stepping = True
        try:
            fall = await FallingEdge(self._monitor.clock)
            drive = await self._driver.send(stimulus)
            before = self._monitor.before_rise()
            rise, after = await self._monitor.after_rise()
            if (
                fall.tick != self._last_rising_tick + 1
                or drive.tick != fall.tick
                or rise.tick != fall.tick + 1
                or before.pins["clock"] != 0
                or after.pins["clock"] != 1
            ):
                raise AssertionError(
                    f"unexpected sample phases at fall={fall.tick}, "
                    f"drive={drive.tick}, rise={rise.tick}, "
                    f"previous rise={self._last_rising_tick}"
                )
            self._last_rising_tick = rise.tick
            self._edge += 1
            checked = self._checker.observe(
                self._edge,
                stimulus,
                driven,
                before,
                after,
                expected,
                completion,
                diagnostic=diagnostic,
            )
            if self._previous is not None:
                self._coverage.sample_live_id(
                    self._previous.pins,
                    before.pins,
                    checked=checked,
                )
                self._coverage.sample_reset(
                    self._previous.pins,
                    before.pins,
                    checked=checked,
                )
            self._coverage.sample_cycle(
                self._edge,
                before.pins,
                after.pins,
                checked=checked,
            )
            self._previous = after
            self._last_expectation = expected
            return after.outputs()
        finally:
            self._stepping = False

    async def finish(self, *, observe_cycles: int = 2):
        """Require all obligations settled, then compare a checked quiet tail."""
        if not self._running or self._stepping:
            raise RuntimeError(
                "finish requires the running environment and one transaction caller"
            )
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles must be a nonnegative integer")
        self._checker.assert_drained()
        idle = Outputs(
            request_ready=True,
            is_read=self._last_expectation.after.is_read,
        )
        for _ in range(observe_cycles):
            await self.cycle(Stimulus(), EdgeExpectation(idle, idle))
        self._checker.assert_drained()
