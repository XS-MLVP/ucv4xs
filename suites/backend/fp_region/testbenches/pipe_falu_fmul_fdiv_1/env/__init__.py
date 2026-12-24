"""Transaction environment for the ``IssuePipeFaluFmulFdiv_1`` native DUT.

Responsibilities are split the way the project requires:

* ``bundle``    - real port binding, direction/width validation, unique ownership.
* ``driver``    - the single owner of every input pin; drives one cycle per send.
* ``monitor``   - one immutable multi-channel snapshot per rising edge.
* ``checker``   - independent field comparison (Toffee ``Scoreboard`` direct mode).
* this module   - a single ``Execution`` owns the driver, monitor and (optionally)
                  the signal coverage groups; it is the only component that
                  advances the clock. Tests never call ``dut.Step`` directly.

``Execution`` is created from ``XCommClockBackend(dut.GetXClock())``. Because the
backend controls the clock, no code path issues an extra raw ``Step`` while the
environment is active; a whole cycle is ``driver.send(request)`` followed by one
monitor snapshot on the same rising edge.
"""

from __future__ import annotations

from toffee import Bundle, Execution, XCommClockBackend

from .bundle import IssuePipeBundle
from .checker import IssueChecker
from .driver import IssueInputDriver
from .monitor import IssueOutputMonitor
from .transactions import CycleRequest
from .uop import Offer, Response, Uop, UopFieldError, expected_ex0_identity

__all__ = [
    "IssuePipeFaluFmulFdiv_1Env",
    "IssuePipeBundle",
    "IssueInputDriver",
    "IssueOutputMonitor",
    "IssueChecker",
    "Uop",
    "UopFieldError",
    "Offer",
    "Response",
]

# Channels whose pins are driven by the input driver. The clock itself is owned
# by the execution backend, not the driver, so it is excluded below.
_DRIVE_CHANNELS = ("clock_reset", "entry", "flush", "cancel", "bypass", "control")
_OBSERVE_CHANNELS = ("response", "readaddr", "wakeup", "ex0", "writeback", "unused")


class IssuePipeFaluFmulFdiv_1Env:
    """Bind the real native DUT and expose a single-owner transaction env."""

    def __init__(self, dut, enable_coverage: bool = False):
        self.dut = dut
        self.bundle = IssuePipeBundle(dut)
        self.clock = dut.clock

        input_pins: dict[str, object] = {}
        for channel in _DRIVE_CHANNELS:
            for pin, signal in self.bundle.by_name[channel].bundle.fields.items():
                if pin == "clock":
                    continue
                input_pins[pin] = signal
        self.input_pins = tuple(input_pins)
        self.input_bundle = Bundle(input_pins, path="inputs")
        self.idle = {pin: 0 for pin in input_pins}

        self.driver = IssueInputDriver(self.clock, self.input_bundle, self.idle)
        self.monitor = IssueOutputMonitor(
            self.clock,
            {name: self.bundle.by_name[name] for name in _OBSERVE_CHANNELS},
        )
        self.checker = IssueChecker()
        self.enable_coverage = enable_coverage
        self.backend = None
        self.execution = None
        self.last_snapshot = None
        # Transaction ledger: one entry per accepted, not-yet-observed offer.
        self._next_uid = 0
        self.issue_cycle = 0
        self.ledger: dict[int, Offer] = {}
        self.offers: list[Offer] = []

    # -- lifecycle ---------------------------------------------------------
    async def start(self):
        self.backend = XCommClockBackend(self.dut.GetXClock())
        coverage = self._build_coverage() if self.enable_coverage else ()
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=coverage,
        )
        await self.execution.__aenter__()
        return self

    async def close(self):
        if self.execution is not None:
            await self.execution.__aexit__(None, None, None)
            self.execution = None
        if self.backend is not None:
            self.backend.close()
            self.backend = None

    async def __aenter__(self):
        return await self.start()

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()

    def _build_coverage(self):
        from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.coverage import SIGNAL_FIELDS, SIGNAL_GROUPS
        from toffee import RisingEdge

        groups = []
        for name, definition in SIGNAL_GROUPS.items():
            group = definition.instantiate(f"IssuePipeFaluFmulFdiv_1.{name}")
            fields = {
                field: getattr(self.dut, pin)
                for field, pin in SIGNAL_FIELDS[name].items()
            }
            group.bind(
                trigger=RisingEdge(self.backend.clock),
                fields=fields,
                strategy="auto",
            )
            groups.append(group)
        return groups

    # -- transactions ------------------------------------------------------
    def build_request(self, overrides=None, **kwargs):
        """Return a complete input vector: idle defaults plus overrides."""
        values = dict(self.idle)
        if overrides:
            values.update(overrides)
        values.update(kwargs)
        unknown = [pin for pin in values if pin not in self.idle]
        if unknown:
            raise KeyError(f"unknown input pin(s): {unknown}")
        return values

    async def _drive(self, values):
        """Drive one full vector, tick one edge, return the same-edge snapshot.

        This is the only place that advances the clock: ``driver.send`` owns the
        edge and the monitor captures on the very same rising edge, so the
        snapshot is never a different-cycle poll.
        """
        await self.driver.send(values)
        self.last_snapshot = await self.monitor.next_snapshot()
        return self.last_snapshot

    async def cycle(self, overrides=None, **kwargs):
        """Drive one full input vector and return the same-edge snapshot."""
        values = self.build_request(overrides, **kwargs)
        return await self._drive(values)

    # -- stable base transaction API --------------------------------------
    async def offer(self, uop: Uop, reset: int = 0) -> Offer:
        """Emit one validated uop request and record its accept expectation.

        The DUT has no ready: emitting a ``valid`` uop without reset means the
        entry latch is expected to accept it. This base path only drives the
        entry payload plus reset, leaving flush/cancel/bypass idle; scenarios
        that need those channels use the same driver through a richer API. The
        request emission, the independent accept decision and the independent
        ex0 identity expectation are all recorded on the returned ``Offer``.
        """
        if not isinstance(uop, Uop):
            raise TypeError("env.offer expects a Uop, got %r" % type(uop).__name__)
        if reset not in (0, 1):
            raise ValueError("reset must be 0 or 1, got %r" % (reset,))

        values = dict(self.idle)
        values.update(uop.to_pins())
        values["reset"] = int(reset)
        self.issue_cycle += 1
        snapshot = await self._drive(values)

        valid = uop.get("valid")
        accepted = valid == 1 and int(reset) == 0
        expected = (
            expected_ex0_identity(uop, in_frm=values.get("in_frm", 0))
            if accepted
            else {}
        )
        offer = Offer(
            uid=self._next_uid,
            rob_idx_value=uop.get("robIdx_value"),
            rob_idx_flag=uop.get("robIdx_flag"),
            uop_idx=uop.get("uopIdx"),
            emitted=True,
            accepted=accepted,
            issue_cycle=self.issue_cycle,
            request=CycleRequest(values),
            snapshot=snapshot,
            expected_ex0=expected,
        )
        self._next_uid += 1
        self.offers.append(offer)
        if accepted:
            self.ledger[offer.uid] = offer
        return offer

    async def receive(self, offer: Offer, timeout_cycles: int = 8) -> Response:
        """Wait (bounded) for the offered uop's identity at the ex0 mirror.

        Accepting the request is not the response: the response is observed
        later when the tracked uop reaches ``out_ex0_valid`` with matching
        identity. Idle cycles are driven in between; the first matching
        snapshot settles the obligation. A timeout is a real failure, it is
        never masked by reset or by injecting a fake response.
        """
        if not isinstance(offer, Offer):
            raise TypeError("env.receive expects an Offer, got %r" % type(offer).__name__)
        if not offer.accepted:
            raise RuntimeError(
                "env.receive: offer uid=%d was not accepted (valid=0 or reset)"
                % offer.uid
            )
        if offer.uid not in self.ledger:
            raise RuntimeError(
                "env.receive: offer uid=%d is already settled or unknown" % offer.uid
            )
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be >= 0")

        snapshot = offer.snapshot
        for elapsed in range(timeout_cycles + 1):
            if offer.matches_ex0(snapshot):
                self.ledger.pop(offer.uid, None)
                return Response(offer=offer, snapshot=snapshot, elapsed_cycles=elapsed)
            if elapsed == timeout_cycles:
                break
            snapshot = await self.cycle()

        raise TimeoutError(
            "env.receive: uid=%d robIdx_value=%d never reached the ex0 mirror "
            "within %d cycles" % (offer.uid, offer.rob_idx_value, timeout_cycles)
        )

    async def reset(self, cycles: int = 1):
        """Assert reset for ``cycles`` edges, then release it for one edge."""
        for _ in range(cycles):
            await self.cycle({"reset": 1})
        return await self.cycle({"reset": 0})

    async def idle_cycle(self):
        """Drive the idle vector for one edge (no uop, no cancel)."""
        return await self.cycle()

    async def finish(self, timeout_cycles: int = 40, observe_cycles: int = 0):
        """Bounded completion: no driver work and no unsettled accepted offer.

        The environment never resets the DUT or injects responses to clear
        debt. An accepted offer that was not observed by ``receive`` still owes
        a response obligation, so ``finish`` fails instead of silently passing;
        reset/unaccepted emissions do not create an obligation.
        """
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("finish budgets must be >= 0")
        outstanding = getattr(self.driver, "has_outstanding", False)
        if outstanding:
            raise RuntimeError(
                "env.finish: input driver still has outstanding work"
            )
        if self.ledger:
            pending = sorted(self.ledger)
            raise RuntimeError(
                "env.finish: %d accepted offer(s) still unresolved: uids=%s"
                % (len(pending), pending)
            )
        return True
