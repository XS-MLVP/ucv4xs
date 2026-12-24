"""Transaction environment for the native VfRegFile register file.

The environment owns the only clock driver and the only input driver for one
test.  Tests describe a ``CycleRequest`` (seven write ports plus fourteen read
addresses) and receive an immutable ``CycleObservation`` of every read port and
debug snapshot after the edge.  The DUT has no reset port, so ``reset()`` only
presents idle inputs for one edge and never claims to clear memory.
"""

from __future__ import annotations

from toffee import (
    Bundle,
    Execution,
    SyncSingleCycleDriver,
    XCommClockBackend,
)

from .bundle import (
    BUNDLE_PATH,
    EXPECTED_INPUTS,
    EXPECTED_OUTPUTS,
    EXPECTED_PORTS,
    PortClaimError,
    PortOwnership,
    UnknownPortError,
    build_bundle,
    exported_ports,
    verify_bundle,
)
from .checker import (
    CheckError,
    CycleLedger,
    ObservationError,
    VfRegFileChecker,
)
from .coverage_support import FunctionalCoverage, verify_traceability
from .transactions import (
    CycleObservation,
    CycleOutcome,
    CycleRequest,
    DEBUG_PORT_COUNT,
    IDLE_INPUT,
    ReadTransaction,
    READ_PORT_COUNT,
    TransactionError,
    TransactionPhase,
    WRITE_PORT_COUNT,
    WritePort,
    WriteTransaction,
    make_cycle_request,
)

__all__ = [
    "BUNDLE_PATH",
    "CheckError",
    "CycleLedger",
    "CycleObservation",
    "CycleOutcome",
    "CycleRequest",
    "FunctionalCoverage",
    "ObservationError",
    "EXPECTED_INPUTS",
    "EXPECTED_OUTPUTS",
    "EXPECTED_PORTS",
    "PortClaimError",
    "PortOwnership",
    "ReadTransaction",
    "TransactionError",
    "TransactionPhase",
    "UnknownPortError",
    "VfRegFileChecker",
    "VfRegFileEnv",
    "WritePort",
    "WriteTransaction",
    "build_bundle",
    "exported_ports",
    "make_cycle_request",
    "verify_bundle",
    "verify_traceability",
]


def _as_int(value: object) -> int:
    as_int = getattr(value, "as_int", None)
    return as_int() if callable(as_int) else int(value)


class VfRegFileEnv:
    """One native DUT, one Execution and one unique input driver."""

    def __init__(self, dut: object, *, enable_coverage: bool = False) -> None:
        self.dut = dut
        self.bundle = build_bundle(dut)
        self.ownership = PortOwnership()
        self.inputs = Bundle(
            {
                "write_ports": self.bundle["write_ports"],
                "read_addrs": tuple(
                    self.bundle["read_ports"][index]["addr"]
                    for index in range(READ_PORT_COUNT)
                ),
            },
            path=f"{BUNDLE_PATH}.inputs",
        )
        self.driver = SyncSingleCycleDriver(
            clock=self.bundle["clock"],
            bits=self.inputs,
            idle=IDLE_INPUT,
            name="vfregfile_cycle",
            encoder=lambda request: request.drive_value(),
        )
        self.backend = XCommClockBackend(dut.GetXClock())
        if enable_coverage:
            verify_traceability()
        self.coverage = FunctionalCoverage() if enable_coverage else None
        self.execution = Execution(self.backend, drivers=[self.driver])
        self.checker = VfRegFileChecker("vfregfile")
        self.ownership.claim("clock_backend", "clock")
        self.ownership.claim(
            "cycle_driver",
            tuple(port for port in EXPECTED_INPUTS if port != "clock"),
        )
        self.ownership.claim("read_monitor", EXPECTED_OUTPUTS)
        self._entered = False
        self._issued = 0
        self._observed = 0
        self._completed = 0
        self._cycle = 0
        self._edges = 0

    async def __aenter__(self) -> "VfRegFileEnv":
        if self._entered:
            raise RuntimeError("VfRegFileEnv is already entered")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        if not self._entered:
            return
        self._entered = False
        await self.execution.__aexit__(exc_type, exc, traceback)

    def _require_active(self) -> None:
        if not self._entered:
            raise RuntimeError("VfRegFileEnv must be used inside its Execution context")

    async def reset(self) -> CycleObservation:
        """Present idle inputs for one edge; DUT memory is not cleared."""

        self._require_active()
        return await self.cycle(CycleRequest.idle())

    async def drive(self, request: CycleRequest) -> None:
        """Apply exactly one transaction edge without producing an observation."""

        self._require_active()
        if not isinstance(request, CycleRequest):
            raise TypeError(
                f"drive requires a CycleRequest, got {type(request).__name__}"
            )
        await self.driver.send(request)
        self._edges += 1

    @staticmethod
    def _settle_request(request: CycleRequest) -> CycleRequest:
        return CycleRequest(
            writes=tuple(
                WritePort(0, 0, 0) for _ in range(WRITE_PORT_COUNT)
            ),
            read_addrs=request.read_addrs,
        )

    async def cycle(
        self, request: CycleRequest | None = None
    ) -> CycleObservation:
        """Apply one transaction, hold read addresses for one settle edge, sample.

        The settle edge keeps the transaction's read addresses and disables all
        writes, so the sampled read/debug values are the stable post-edge state
        of the requested transaction.  The DUT has no reset or response path.
        """

        self._require_active()
        if request is None:
            request = CycleRequest.idle()
        if not isinstance(request, CycleRequest):
            raise TypeError(
                f"cycle requires a CycleRequest, got {type(request).__name__}"
            )
        await self.drive(request)
        await self.drive(self._settle_request(request))
        self._issued += 1
        self._cycle += 1
        observation = self.observe(self._cycle)
        self._observed += 1
        return observation

    async def submit(self, request: CycleRequest) -> CycleOutcome:
        """Emit, drive the acceptance edge, sample the response, return outcome.

        Emission is the validated :class:`CycleRequest`.  Acceptance is the set
        of write ports with ``wen=1`` (read addresses are captured on every edge
        and the DUT has no ready/backpressure).  The response is the stable-point
        :class:`CycleObservation`.  Completion stays a caller obligation: compare
        the response, then call :meth:`complete` with the returned outcome.
        """

        observation = await self.cycle(request)
        return CycleOutcome(
            request=request,
            observation=observation,
            accepted_write_ports=request.accepted_write_ports,
        )

    def complete(self, outcome: CycleOutcome) -> CycleOutcome:
        """Record that the caller settled this outcome's comparison obligation."""

        self._require_active()
        if not isinstance(outcome, CycleOutcome):
            raise TypeError(
                f"complete requires a CycleOutcome, got {type(outcome).__name__}"
            )
        self._completed += 1
        return outcome.complete()

    async def write_transaction(self, transaction: WriteTransaction) -> CycleOutcome:
        """Drive one validated single-port write and return its outcome."""

        self._require_active()
        if not isinstance(transaction, WriteTransaction):
            raise TypeError(
                f"write_transaction requires a WriteTransaction, "
                f"got {type(transaction).__name__}"
            )
        writes = [WritePort(0, 0, 0) for _ in range(WRITE_PORT_COUNT)]
        writes[transaction.port] = transaction.to_port()
        request = CycleRequest(
            writes=tuple(writes),
            read_addrs=tuple(0 for _ in range(READ_PORT_COUNT)),
        )
        return await self.submit(request)

    async def read_transaction(self, transaction: ReadTransaction) -> CycleOutcome:
        """Drive one validated single-port read address and return its outcome."""

        self._require_active()
        if not isinstance(transaction, ReadTransaction):
            raise TypeError(
                f"read_transaction requires a ReadTransaction, "
                f"got {type(transaction).__name__}"
            )
        addrs = [0 for _ in range(READ_PORT_COUNT)]
        addrs[transaction.port] = transaction.addr
        return await self.submit(CycleRequest.build(read_addrs=addrs))

    @property
    def completed_count(self) -> int:
        return self._completed

    def observe(self, cycle: int | None = None) -> CycleObservation:
        """Sample every read port and debug index at the current stable point."""

        self._require_active()
        snapshot = self.bundle.sample()
        read_data = tuple(
            _as_int(snapshot["read_ports"][index]["data"])
            for index in range(READ_PORT_COUNT)
        )
        debug = tuple(
            _as_int(snapshot["debug"][index])
            for index in range(DEBUG_PORT_COUNT)
        )
        return CycleObservation(
            cycle=self._cycle if cycle is None else cycle,
            read_data=read_data,
            debug=debug,
        )

    async def write(
        self, port: int, addr: int, data: int
    ) -> CycleObservation:
        if not 0 <= port < WRITE_PORT_COUNT:
            raise IndexError(f"write port out of range: {port}")
        writes = [WritePort(0, 0, 0) for _ in range(WRITE_PORT_COUNT)]
        writes[port] = WritePort(1, addr, data)
        return await self.cycle(
            CycleRequest(
                writes=tuple(writes),
                read_addrs=tuple(0 for _ in range(READ_PORT_COUNT)),
            )
        )

    async def read(self, port: int, addr: int) -> CycleObservation:
        if not 0 <= port < READ_PORT_COUNT:
            raise IndexError(f"read port out of range: {port}")
        addrs = [0 for _ in range(READ_PORT_COUNT)]
        addrs[port] = addr
        return await self.cycle(CycleRequest.build(read_addrs=addrs))

    async def read_all(self, addrs) -> CycleObservation:
        return await self.cycle(CycleRequest.build(read_addrs=addrs))

    def finish(self) -> int:
        """Check cycle conservation without resetting or inventing responses."""

        self._require_active()
        if self._issued != self._observed:
            raise RuntimeError(
                "environment obligation mismatch: "
                f"issued={self._issued} observed={self._observed}"
            )
        return self._issued
