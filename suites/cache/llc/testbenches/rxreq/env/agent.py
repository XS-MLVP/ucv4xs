"""RXREQ transaction driver, paired-edge sampling and semantic agent."""

from toffee import CombStable, FallingEdge, RisingEdge

from ..checker import IsolatedLedger
from ..transactions import (
    SOURCE_WITNESS_TYPES,
    SPACED_WITNESS_PAIRS,
    SPACED_WITNESS_TYPES,
    Handoff,
    IsolatedOffer,
    LeafDrive,
    LeafEdge,
    OrdinaryStreamFirstWitness,
    OrdinaryStreamSecondWitness,
    PortSnapshot,
    ReadNotSharedDirtyWitness,
    Request,
    RequestPayload,
)
from . import INPUT_WIDTHS, REQUEST_WIDTHS, TASK_WIDTHS, RxreqBundle


class RxreqDriver:
    """Own the persistent drive levels for both peers and asynchronous reset."""

    def __init__(self, bundle: RxreqBundle):
        self._bundle = bundle
        self._bundle.claim(self, *(name for name in INPUT_WIDTHS if name != "clock"))
        self._bundle.immediate_inputs(self)

    def drive(self, drive: LeafDrive):
        payload = drive.payload
        bits = drive.idle_payload if drive.idle_payload is not None else payload
        values = bits.values() if bits is not None else dict.fromkeys(REQUEST_WIDTHS, 0)
        self._bundle.drive(self, {
            "reset": drive.reset, "io_req_valid": payload is not None, "io_task_ready": drive.ready,
            **{f"io_req_bits_{field}": value for field, value in values.items()},
        })


class RxreqMonitor:
    """Take one immutable snapshot of both channels in each settled phase."""

    def __init__(self, bundle: RxreqBundle):
        self._bundle = bundle

    def capture(self) -> PortSnapshot:
        sample = self._bundle.sample
        return PortSnapshot(
            clock=sample("clock"),
            reset=bool(sample("reset")),
            req_valid=bool(sample("io_req_valid")),
            req_ready=bool(sample("io_req_ready")),
            task_valid=bool(sample("io_task_valid")),
            task_ready=bool(sample("io_task_ready")),
            request=RequestPayload(**{
                field: sample(f"io_req_bits_{field}") for field in REQUEST_WIDTHS
            }),
            task={field: sample(f"io_task_bits_{field}") for field in TASK_WIDTHS},
        )


class RxreqAgent:
    """Issue semantic requests and report their leaf handoff on the same edge."""

    def __init__(self, clock, driver, monitor, checker):
        self._clock = clock
        self._driver = driver
        self._monitor = monitor
        self._checker = checker
        self._cycle = 0
        self._reset_window = 0
        self.last_edge: LeafEdge | None = None
        self._diagnostic_samples = []
        self._diagnostic_edges = []
        self._reset = False
        self._initialized = False
        self._traffic_started = False
        self._ordinary_stream_active = False
        self._ordinary_stream_index = 0
        self._ordinary_stream_last_cycle = None
        self._spaced_pending: tuple[type[Request], int, int] | None = None

    async def initialize(self):
        """Drive reset high and then low, with one real rising edge at each level."""
        await FallingEdge(self._clock)
        await self.set_reset(True)
        await self.idle()
        await self.set_reset(False)
        await self.idle()
        self._initialized = True

    async def _settle(self, drive: LeafDrive):
        self._checker.validate_drive(drive)
        self._driver.drive(drive)
        if drive.payload is not None:
            self._traffic_started = True
        await CombStable()
        return self._monitor.capture()

    async def _step(self, drive: LeafDrive):
        expected_identity = self._checker.prepare_chi_identity(drive)
        pre = await self._settle(drive)
        # A one-shot trigger samples every emitted rise without an autonomous
        # monitor subscription advancing the idle native clock between commands.
        await RisingEdge(self._clock)
        post = self._monitor.capture()
        self._cycle += 1
        handoff = self._checker.check_edge(
            self._cycle, pre, post, drive, expected_identity=expected_identity,
        )
        self.last_edge = LeafEdge(self._cycle, self._reset_window, pre, post)
        if drive.diagnostic:
            self._diagnostic_edges.append(self.last_edge)
        await FallingEdge(self._clock)
        return handoff

    async def _offer_spaced(self, drive: LeafDrive) -> Handoff:
        """Replay a recorded slice-0 pair at its observed acceptance spacing."""
        request = drive.request
        kind = type(request)
        if self._spaced_pending is None:
            if kind not in SPACED_WITNESS_PAIRS:
                raise ValueError("spaced witness requires its first UID")
            if self._traffic_started:
                raise ValueError("spaced witness requires empty history")
        else:
            expected, due, idle_edges = self._spaced_pending
            if kind is not expected:
                raise ValueError("spaced witness requires the second UID from the same source")
            if self._cycle + 1 != due:
                raise ValueError(f"spaced witness requires {idle_edges} idle edges")

        if self._checker.bank != request.bank or not self._initialized or drive.reset or not drive.ready:
            raise ValueError("spaced witness requires initialized bank 0, reset low and ready high")
        handoff = await self._step(drive)
        if handoff is None:
            raise AssertionError("spaced witness UID was not accepted")
        # Commit only after the monitored edge and all comparisons succeeded.
        if self._spaced_pending is None:
            second, idle_edges = SPACED_WITNESS_PAIRS[kind]
            self._spaced_pending = (second, handoff.cycle + idle_edges + 1, idle_edges)
        else:
            self._spaced_pending = None
        return handoff

    async def offer(self, request: Request, *, ready: bool) -> Handoff | None:
        """Present or hold one UID and return its checked RequestBuffer input handoff."""
        if not isinstance(request, Request):
            raise TypeError("RXREQ offer requires a Request")
        drive = LeafDrive(request, ready, self._reset)
        if self._spaced_pending is not None:
            return await self._offer_spaced(drive)
        if type(request) is OrdinaryStreamFirstWitness:
            if self._ordinary_stream_active or self._ordinary_stream_index != 0:
                raise ValueError("ordinary CHI stream witness cannot be replayed")
            if self._checker.bank != request.bank:
                raise ValueError(f"ordinary CHI stream witness requires fixed Slice bank {request.bank}")
            if not self._initialized or self._reset or self._traffic_started or not drive.ready:
                raise ValueError("ordinary CHI stream witness requires an initialized empty history and ready high")
            self._ordinary_stream_active = True
            handoff = await self._step(drive)
            if handoff is None:
                raise AssertionError("ordinary CHI stream first UID was not accepted")
            self._ordinary_stream_index = 1
            self._ordinary_stream_last_cycle = handoff.cycle
            return handoff
        if type(request) is OrdinaryStreamSecondWitness:
            if (not self._ordinary_stream_active or self._ordinary_stream_index != 1
                    or self._cycle != self._ordinary_stream_last_cycle):
                raise ValueError("ordinary CHI stream second UID requires the immediately adjacent edge")
            if self._checker.bank != request.bank or not drive.ready or self._reset:
                raise ValueError("ordinary CHI stream second UID requires bank 0, reset low and ready high")
            handoff = await self._step(drive)
            if handoff is None:
                raise AssertionError("ordinary CHI stream second UID was not accepted")
            self._ordinary_stream_index = 2
            self._ordinary_stream_active = False
            return handoff
        if self._ordinary_stream_active:
            raise ValueError("ordinary CHI stream witness permits only its next adjacent UID")
        if type(request) is ReadNotSharedDirtyWitness:
            if self._checker.bank != request.bank:
                raise ValueError(f"CK-CHI-IDENTITY witness requires fixed Slice bank {request.bank}")
            if not self._initialized or self._reset or self._traffic_started:
                raise ValueError("CK-CHI-IDENTITY witness requires an initialized leaf with empty traffic history")
            if not drive.ready:
                raise ValueError("CK-CHI-IDENTITY witness requires ready on its first offer")
        elif (request.production_supported or request.txn_id_applicable) and type(request) not in SOURCE_WITNESS_TYPES:
            raise ValueError("RXREQ production qualification requires a source-bound witness")
        if type(request) in SPACED_WITNESS_TYPES:
            return await self._offer_spaced(drive)
        return await self._step(drive)

    async def idle(self, *, ready: bool = False, bits: RequestPayload | None = None):
        """Advance one producer-idle edge and check for an unexpected handoff."""
        if self._ordinary_stream_active:
            raise ValueError("ordinary CHI stream witness forbids an inserted idle edge")
        if self._spaced_pending is not None:
            _, due, idle_edges = self._spaced_pending
            if self._cycle + 1 >= due:
                raise ValueError(f"spaced witness permits only {idle_edges} idle edges")
        return await self._step(LeafDrive(None, ready, self._reset, idle_payload=bits))

    async def set_reset(self, asserted: bool):
        """Settle the reset change off-edge and preserve the explicit reset window."""
        if self._ordinary_stream_active:
            raise ValueError("ordinary CHI stream witness forbids an inserted reset")
        if self._spaced_pending is not None:
            raise ValueError("spaced witness forbids an inserted reset")
        if type(asserted) is not bool:
            raise TypeError("RXREQ reset level must be a boolean")
        if asserted == self._reset:
            raise ValueError("RXREQ reset level is already selected")
        drive = LeafDrive(None, False, asserted)
        self._checker.validate_drive(drive)
        previous = self._monitor.capture()
        sample = await self._settle(drive)
        if asserted:
            self._checker.reset_asserted(previous)
        self._checker.check_stable(self._cycle, sample, drive)
        self._checker.reset_level_checked(sample, asserted)
        if asserted:
            self._reset_window += 1
        self._reset = asserted
        return sample

    async def diagnostic(self, payload: RequestPayload | None, *, ready: bool, rising: bool = False):
        """Check isolated structural inputs, optionally at an asserted-reset edge."""
        if self._ordinary_stream_active:
            raise ValueError("ordinary CHI stream witness forbids an inserted isolated observation")
        if self._spaced_pending is not None:
            raise ValueError("spaced witness forbids an inserted isolated observation")
        if type(rising) is not bool:
            raise TypeError("RXREQ diagnostic edge selector must be a boolean")
        if rising and not self._reset:
            raise ValueError("RXREQ diagnostic rising edges require asserted reset")
        drive = LeafDrive(None, ready, self._reset, diagnostic=True, diagnostic_payload=payload)
        if rising:
            await self._step(drive)
            return None
        sample = await self._settle(drive)
        self._checker.check_stable(self._cycle, sample, drive)
        self._diagnostic_samples.append(sample)
        return sample

    async def isolated_sequence(self, offers: tuple[IsolatedOffer, ...]) -> tuple[LeafEdge, ...]:
        """Execute a complete diagnostic window on a freshly initialized leaf."""
        if (not self._initialized or self._reset or self._traffic_started
                or self._ordinary_stream_active or self._reset_window != 1):
            raise ValueError("isolated sequence requires fresh initialization")
        if not isinstance(offers, tuple) or not offers or any(type(x) is not IsolatedOffer for x in offers):
            raise TypeError("expected a nonempty tuple of isolated offers")

        ledger = IsolatedLedger(self._checker, offers, first_cycle=self._cycle + 1,
                                reset_window=self._reset_window)
        coverage = self._checker.coverage
        groups = (coverage.handoff, coverage.address, coverage.local_id, coverage.payload,
                  coverage.chi_identity, coverage.reset, coverage.reset_interface, coverage.bitpattern)
        baseline = [group.report() for group in groups]

        async def advance(payload=None, *, ready=True):
            drive = LeafDrive(None, ready, False, diagnostic=payload is not None,
                              diagnostic_payload=payload)
            pre = await self._settle(drive)
            await RisingEdge(self._clock)
            post = self._monitor.capture()
            self._cycle += 1
            edge = LeafEdge(self._cycle, self._reset_window, pre, post)
            ledger.observe(edge, drive)
            self.last_edge = edge
            self._diagnostic_edges.append(edge)
            await FallingEdge(self._clock)

        for offer in offers:
            for _ in range(offer.idle_before):
                await advance()
            for _ in range(offer.stalls):
                await advance(offer.payload, ready=False)
            await advance(offer.payload)
        for _ in range(2):
            await advance()
        ledger.finish()
        if [group.report() for group in groups] != baseline:
            raise AssertionError("isolated edges changed functional coverage")
        # Clear the physical counter before returning control to normal APIs.
        await self.set_reset(True)
        return tuple(ledger.accepted)

    @property
    def delivered_uids(self) -> tuple[int, ...]:
        return self._checker.delivered_uids

    @property
    def identity_checked_uids(self) -> tuple[int, ...]:
        return self._checker.identity_checked_uids

    @property
    def diagnostic_samples(self) -> tuple[PortSnapshot, ...]:
        return tuple(self._diagnostic_samples)

    @property
    def diagnostic_edges(self) -> tuple[LeafEdge, ...]:
        return tuple(self._diagnostic_edges)

    def wrap_counts(self) -> dict[str, int]:
        return self._checker.coverage.wrap_counts()

    def check_witness_completion(self):
        if self._ordinary_stream_active:
            raise ValueError("ordinary CHI stream witness is missing its second adjacent UID")
        if self._spaced_pending is not None:
            raise ValueError("spaced witness is missing its second UID")

    def check_completion(self):
        """Check pending obligations without advancing or changing the environment."""
        self.check_witness_completion()
        self._checker.finish()

    async def finish(self, *, observe_cycles: int = 0):
        """Check conservation and observe a caller-selected finite quiet tail."""
        self.check_witness_completion()
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("RXREQ quiet-tail cycles must be a nonnegative integer")
        self._checker.finish()
        for _ in range(observe_cycles):
            await self.idle(ready=True)
        self._checker.finish()
