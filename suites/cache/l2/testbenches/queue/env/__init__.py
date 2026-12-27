"""Bind and exercise the registered Queue leaf through transaction commands."""

from contextlib import contextmanager

from toffee import Bundle, SignalDriver

from suites.cache.l2.testbenches.queue.checker import QueueChecker
from suites.cache.l2.testbenches.queue.model import CAPACITY, QueueModel
from suites.cache.l2.testbenches.queue.transactions import (
    Offer,
    QueueCycle,
    QueueReset,
    QueueSnapshot,
    validate_payload,
)

from suites.cache.l2.testbenches.queue.coverage import (
    EXTRA_FIELDS,
    EXTRA_WIDTHS,
    PAYLOAD_FIELDS,
    PAYLOAD_WIDTHS,
    Payload,
    QueueCoverage,
)


ENQUEUE_PAYLOAD = tuple(f"io_enq_bits_{field}" for field in PAYLOAD_FIELDS)
ENQUEUE_EXTRAS = tuple(f"io_enq_bits_{field}" for field in EXTRA_FIELDS)
DEQUEUE_PAYLOAD = tuple(f"io_deq_bits_{field}" for field in PAYLOAD_FIELDS)
DRIVEN_PORTS = {
    "reset": 1,
    "io_enq_valid": 1,
    "io_deq_ready": 1,
    **dict(zip(ENQUEUE_PAYLOAD, PAYLOAD_WIDTHS, strict=True)),
    **dict(zip(ENQUEUE_EXTRAS, EXTRA_WIDTHS, strict=True)),
}
OUTPUT_PORTS = {
    "io_deq_valid": 1,
    **dict(zip(DEQUEUE_PAYLOAD, PAYLOAD_WIDTHS, strict=True)),
}


class QueueBundle:
    """Bind one native interface and lease all transaction inputs together.

    The registered clock backend owns clock. The fixture establishes reset
    before handing control to the transaction driver.
    """

    def __init__(self, dut):
        signals = {}
        identities = {}
        for ports, method in (
            ({"clock": 1, **DRIVEN_PORTS}, "IsInIO"),
            (OUTPUT_PORTS, "IsOutIO"),
        ):
            for name, width in ports.items():
                signal = getattr(dut, name, None)
                if signal is None:
                    raise ValueError(f"missing Queue export port {name}")
                # Picker represents scalar ports with a zero XData width.
                actual_width = signal.W() or 1
                if actual_width != width or not getattr(signal, method)():
                    raise ValueError(
                        f"Queue port {name}: expected {method} and "
                        f"width {width}, got width {actual_width}"
                    )
                identity = signal.CSelf()
                if identity in identities:
                    raise ValueError(
                        f"Queue port {name} aliases {identities[identity]}"
                    )
                identities[identity] = name
                signals[name] = signal
        self._bound = Bundle.bind(
            dut, {name: name for name in signals}, path="queue"
        )
        self._dut = dut
        self._signals = signals

    def read(self, name: str) -> int:
        if name not in self._signals:
            raise ValueError(f"Queue bundle has no export port {name}")
        signal = self._signals[name]
        # Verilator resolves these pins to 0/1. Reject unknowns if a backend
        # exposes them, especially valid before reading a payload.
        if signal.XMask():
            raise ValueError(f"unknown value on Queue port {name}")
        return int(self._bound[name].value)

    def claim(self):
        """Use the native DUT object as the ownership domain across bindings."""
        attr = "_queue_transaction_driver"
        if getattr(self._dut, attr, None) is not None:
            raise RuntimeError("Queue transaction inputs already claimed")
        lease = QueueDriveLease(self, attr)
        setattr(self._dut, attr, lease)
        return lease


class QueueDriveLease:
    """Only the active lease can write mapped data/control inputs."""

    def __init__(self, bundle: QueueBundle, owner_attr: str):
        self._bundle = bundle
        self._owner_attr = owner_attr

    def _require_owner(self) -> None:
        if getattr(self._bundle._dut, self._owner_attr, None) is not self:
            raise RuntimeError("Queue transaction input claim is inactive")

    def drive(self, values: dict[str, int]) -> None:
        self._require_owner()
        for name, value in values.items():
            if name not in DRIVEN_PORTS:
                raise ValueError(f"Queue driver cannot write {name}")
            if not isinstance(value, int) or not 0 <= value < (1 << DRIVEN_PORTS[name]):
                raise ValueError(
                    f"Queue drive value out of range for {name}: {value!r}"
                )
        for name, value in values.items():
            self._bundle._signals[name].ImmSet(value)

    def close(self) -> None:
        self._require_owner()
        delattr(self._bundle._dut, self._owner_attr)


class QueueDriver(SignalDriver):
    """Drive each full transaction before the rising edge and own reset."""

    def __init__(self, bundle: QueueBundle):
        super().__init__(
            [bundle._bound[name] for name in DRIVEN_PORTS], name="queue"
        )
        self.bundle = bundle
        self._lease = None

    def acquire(self) -> None:
        if self._lease is not None:
            raise RuntimeError("Queue driver already owns the transaction inputs")
        self._lease = self.bundle.claim()

    async def send(
        self,
        offer: Offer | None,
        *,
        ready: bool,
        reset: bool,
        idle_payload: Payload | None = None,
    ) -> None:
        if self._lease is None:
            raise RuntimeError("Queue driver has no transaction input claim")
        payload = offer.payload if offer is not None else idle_payload
        if payload is None:
            payload = (0,) * len(ENQUEUE_PAYLOAD)
        else:
            validate_payload(payload)
        extras = offer.extras if offer is not None else (0,) * len(ENQUEUE_EXTRAS)
        self._lease.drive(
            {
                "reset": reset,
                "io_enq_valid": offer is not None,
                "io_deq_ready": ready,
                **dict(zip(ENQUEUE_PAYLOAD, payload, strict=True)),
                **dict(zip(ENQUEUE_EXTRAS, extras, strict=True)),
            }
        )

    def release(self) -> None:
        if self._lease is not None:
            self._lease.close()
            self._lease = None


class QueueMonitor:
    """Freeze every relevant public signal while the simulator is settled."""

    def __init__(self, bundle: QueueBundle):
        self._bundle = bundle

    def capture(self) -> QueueSnapshot:
        read = self._bundle.read
        reset = bool(read("reset"))
        ready = bool(read("io_deq_ready"))
        proposal = read("io_enq_valid")
        valid = read("io_deq_valid")
        raw_enq = tuple(map(read, ENQUEUE_PAYLOAD))
        return QueueSnapshot(
            reset=reset,
            ready=ready,
            enq=raw_enq if proposal else None,
            extras=tuple(map(read, ENQUEUE_EXTRAS)) if proposal else None,
            head=tuple(map(read, DEQUEUE_PAYLOAD)) if valid else None,
            raw_enq=raw_enq,
        )


class QueueEnv:
    """Phase-controlled leaf transactions using the registered native DUT.

    The monitor samples all channels together. The model predicts from the
    command and input history, and the checker separately counts actual fires.
    No public input-accept signal exists. Later FIFO delivery and absence of
    rejected proposals establish the evidence for modeled acceptances.
    """

    def __init__(self, dut, *, capture: bool = True):
        self._bundle = QueueBundle(dut)
        self._driver = QueueDriver(self._bundle)
        self._monitor = QueueMonitor(self._bundle)
        self._model = QueueModel()
        self.checker = QueueChecker()
        self.coverage = QueueCoverage(capture=capture)
        self._active = False
        self._finished = False
        self._faulted = False
        self._clock = dut.GetXClock()
        self._cycle = 0
        self._previous = None

    async def __aenter__(self):
        if self._active:
            raise RuntimeError("Queue environment is already active")
        if self._finished:
            raise RuntimeError("Queue environment is already finished")
        self._require_healthy()
        self._driver.acquire()
        try:
            if self._bundle.read("clock") != 0:
                self._clock.StepHalf()
            if self._bundle.read("clock") != 0:
                raise RuntimeError("Queue clock did not settle low")
        except BaseException:
            self._driver.release()
            raise
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        self._active = False
        self._driver.release()

    def _require_healthy(self) -> None:
        if self._faulted:
            raise RuntimeError(
                "Queue environment is unusable after a failed native operation"
            )

    def _require_active(self) -> None:
        if not self._active:
            raise RuntimeError("Queue environment must be entered before use")
        self._require_healthy()

    def _require_mutable(self) -> None:
        self._require_active()
        if self._finished:
            raise RuntimeError("Queue environment is already finished")

    @contextmanager
    def _native_operation(self):
        try:
            yield
        except BaseException:
            # The clock or pins may have advanced without a matching ledger update.
            self._faulted = True
            raise

    def _settle(self) -> QueueSnapshot:
        # This environment is the sole timing owner after fixture setup.
        # RefreshComb settles immediate writes before the coherent snapshot.
        self._clock.RefreshComb()
        if self._bundle.read("clock") != 0:
            raise RuntimeError(
                "Queue pre-edge/reset snapshot requires a low clock"
            )
        return self._monitor.capture()

    def _clock_edge(self, expected_level: int) -> None:
        self._clock.StepHalf()
        if self._bundle.read("clock") != expected_level:
            raise RuntimeError(
                f"Queue clock did not reach level {expected_level}"
            )

    async def step(
        self,
        offer: Offer | None = None,
        *,
        ready: bool = False,
        idle_payload: Payload | None = None,
    ) -> QueueCycle:
        """Launch one optional request and advance exactly one rising edge.

        ``enq``/``offered_uid`` describe the proposal actually driven by this
        call. ``expected_accepted_uid`` and ``expected_rejected_uid`` are the
        independent history classification; the leaf has no public enqueue
        ready, so these are predictions rather than observed DUT feedback.
        ``transfer``/``delivered_uid`` describe a response only after every
        public field and handshake phase passed comparison. Set reset is managed
        through :meth:`set_reset`, never through this transaction method.
        """
        self._require_mutable()
        if offer is not None and not isinstance(offer, Offer):
            raise TypeError("Queue step requires an Offer or None")
        if type(ready) is not bool:
            raise ValueError("Queue ready must be a bool")
        if idle_payload is not None:
            if offer is not None:
                raise ValueError("Queue idle payload requires no offer")
            validate_payload(idle_payload)
        self.checker.require_fresh(offer)
        reset = self._model.reset
        expected = self._model.predict(offer, ready=ready)

        with self._native_operation():
            await self._driver.send(
                offer,
                ready=ready,
                reset=reset,
                idle_payload=idle_payload,
            )
            before = self._settle()
            self._clock_edge(1)
            after = self._monitor.capture()
            self._cycle += 1
            self.checker.check_edge(
                self._cycle,
                offer,
                ready,
                reset,
                before,
                after,
                expected,
                idle_payload=idle_payload,
            )
            self._model.commit(expected)
            edge = QueueCycle(
                cycle=self._cycle,
                epoch=self._model.epoch,
                occupancy=expected.occupancy,
                enq=before.enq,
                extras=before.extras,
                before=before.head,
                after=after.head,
                ready=before.ready,
                reset=before.reset,
                offered_uid=offer.uid if offer is not None else None,
                expected_accepted_uid=(
                    expected.accepted.uid
                    if expected.accepted is not None
                    else None
                ),
                expected_rejected_uid=(
                    expected.rejected.uid
                    if expected.rejected is not None
                    else None
                ),
                delivered_uid=(
                    expected.completed.uid
                    if expected.completed is not None
                    else None
                ),
                idle_payload=before.raw_enq if idle_payload is not None else None,
            )
            self.coverage.sample_edge(edge, previous=self._previous)
            self._previous = edge
            self._clock_edge(0)
        return edge

    async def set_reset(self, asserted: bool) -> QueueReset:
        """Change reset between edges and settle logical cancellation immediately.

        Assertion checks that every pending UID is cancelled exactly once in
        the model/checker ledgers. Release requires a quiet input state and
        never fabricates a response or advances the clock.
        """
        self._require_mutable()
        if type(asserted) is not bool or asserted == self._model.reset:
            raise ValueError("Queue reset requires a new boolean level")

        with self._native_operation():
            before = self._settle()
            if not asserted and (before.enq is not None or before.ready):
                # Withdraw a held offer while reset is still asserted. The
                # two observations use the same low phase without another edge.
                await self._driver.send(None, ready=False, reset=True)
                before = self._settle()
                self.checker.compare(
                    "quiesce before reset release",
                    expected=(True, False, None, None),
                    actual=(before.reset, before.ready, before.enq, before.head),
                )
            occupancy, epoch = self._model.occupancy, self._model.epoch
            await self._driver.send(None, ready=False, reset=asserted)
            after = self._settle()
            self.checker.check_reset(
                before,
                after,
                asserted=asserted,
                head=self._model.head,
            )
            cancelled = self._model.set_reset(asserted)
            if asserted:
                self.checker.cancel(cancelled)
                self._previous = None
            window = QueueReset(
                before_cycle=self._cycle,
                after_cycle=self._cycle,
                epoch=epoch,
                occupancy=occupancy,
                reset_before=before.reset,
                reset_after=after.reset,
                before=before.head,
                after=after.head,
                cancelled_uids=cancelled,
            )
            self.coverage.sample_reset_assertion(window)
        return window

    async def drain(self, *, limit: int = CAPACITY) -> tuple[QueueCycle, ...]:
        """Issue up to ``limit`` ready/no-offer response edges.

        Draining neither appends a trailing empty edge nor settles obligations.
        Use :meth:`finish` explicitly after any required trailing observation;
        a zero or insufficient budget simply returns without closing the env.
        """
        self._require_mutable()
        if (
            self._model.reset
            or type(limit) is not int
            or limit < 0
        ):
            raise ValueError(
                "Queue drain requires reset released and a nonnegative budget"
            )
        edges = []
        for _ in range(min(limit, self._model.occupancy)):
            edges.append(await self.step(ready=True))
        return tuple(edges)

    def finish(self) -> None:
        """Settle all UIDs without advancing time or fabricating inputs.

        A failed settlement leaves the environment open so the caller can
        observe or drain the reported UIDs. A successful settlement is terminal:
        later request, reset, drain and finish calls are rejected.
        """
        self._require_mutable()
        self.checker.finish(self._model.outstanding)
        self._finished = True
