"""Single-promoter transaction environment for PipeGroupConnect.

The environment owns every drive the tests are allowed to perform and every
observation the checker consumes:

* :class:`IngressDriver` is the only writer of ingress valid/bits, egress
  ready, reset, flush and io_outAllFire (the ownership split declared by
  `env.bundle`).
* :class:`UpstreamMock` is the producer that decides which ingress payload is
  offered; it never touches a DUT output and never fabricates ingress ready.
* :class:`PipeMonitor` captures exactly one immutable snapshot after each
  rising edge; checking, model update and coverage all consume that same
  object instead of polling the pins again.
* :class:`PipeModel` is the independent expected state machine; :class:`
  PipeChecker` compares it through a Toffee Scoreboard.
* :class:`CoverageRecorder` feeds the *existing* `coverage.py` groups through
  their declared `sample_snapshot` entry point.

One `step()` call drives one legal input cycle, advances the clock once and
then performs sample -> compare -> coverage -> producer-retire in that order.
There is exactly one promoter; no second component calls `Step` and no
teardown path resets the DUT or injects extra responses to clear obligations.
"""
from __future__ import annotations

from typing import Mapping, Tuple

from .checker import PipeChecker
from .coverage_bridge import CoverageRecorder
from .driver import IngressDriver
from .mock import UpstreamMock
from .model import PipeModel
from .monitor import PipeMonitor
from .transactions import (
    LANES,
    EnvContractError,
    CycleInputs,
    ModelState,
    Response,
    require_bit,
    require_lane,
)


def _lane_widths(bundle, bundle_key: str, pin_side: str) -> Tuple[Mapping[str, int], ...]:
    # bundle_key names the logical view ("ingress"/"egress"); pin_side is the
    # real exported prefix ("in"/"out").  The two differ on this DUT.
    specs = bundle.port_specs
    widths = []
    for lane, channel in enumerate(bundle[bundle_key]):
        lane_widths = {}
        for name in channel["bits"].fields:
            pin = f"io_{pin_side}_{lane}_bits_{name}"
            lane_widths[name] = int(specs[pin].width)
        widths.append(lane_widths)
    return tuple(widths)


class EnvironmentClosedError(EnvContractError):
    """The environment was used after finish/close."""


class PipeGroupConnectEnv:
    """Legal-domain driver, same-edge monitor, model, checker and coverage.

    Parameters are the already-bound real DUT and its Bundle.  The environment
    never re-binds ports and never reads the DUT to derive an expected value.
    """

    def __init__(self, dut, bundle, *, seed: int = 0) -> None:
        self.dut = dut
        self.bundle = bundle
        self.seed = int(seed)

        self.ingress_fields = tuple(
            tuple(channel["bits"].fields) for channel in bundle["ingress"]
        )
        self.egress_fields = tuple(
            tuple(channel["bits"].fields) for channel in bundle["egress"]
        )
        # Payload widths are identical on both sides (_lane_fields), so read
        # them from the real egress pins (physical prefix "out").
        self.lane_widths = _lane_widths(bundle, "egress", "out")

        self.driver = IngressDriver(bundle)
        self.monitor = PipeMonitor(dut, bundle)
        self.mock = UpstreamMock(self.ingress_fields)
        self.model = PipeModel(self.egress_fields)
        self.checker = PipeChecker(self.egress_fields)
        self.coverage = CoverageRecorder(self.egress_fields, self.lane_widths)

        self.cycle = 0
        self._ready_mask = 0
        self._all_fire_desired = 0
        self._flush = 0
        self._snapshot = None
        self._started = False
        self._closed = False
        self._tag = 1
        self._reset_ready_observed = []

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self):
        """Capture and check the post-fixture-reset state without advancing."""
        if self._started:
            raise EnvContractError("environment already started")
        snapshot = self.monitor.sample()
        self._observe(self.model.snapshot(), snapshot, accepted_mask=0)
        self._started = True
        return snapshot

    def close(self) -> None:
        """Mark the environment closed; never reset or settle outstanding work."""
        self._closed = True

    # Context-manager lifecycle.  Entering takes the one initial post-reset
    # snapshot; leaving only marks the environment closed.  Neither path resets
    # the DUT or fabricates responses to settle outstanding obligations.
    def __enter__(self) -> "PipeGroupConnectEnv":
        if not self._started:
            self.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        self.close()
        return False

    def finish(self) -> dict:
        """Report the settled ledger without inventing responses or resetting."""
        summary = self.summary()
        self._closed = True
        return summary

    def _require_open(self) -> None:
        if self._closed:
            raise EnvironmentClosedError("environment is closed")

    # ------------------------------------------------------------------
    # Stimulus API
    # ------------------------------------------------------------------
    def make_payload(self, lane: int, tag: int) -> dict:
        """Build a deterministic payload that exercises every field of a lane."""
        lane = require_lane(lane)
        payload = {}
        widths = self.lane_widths[lane]
        for index, (name, width) in enumerate(widths.items()):
            mask = (1 << int(width)) - 1
            payload[name] = (int(tag) + 0x9E37 * (index + 1) + 0x11 * lane) & mask
        return payload

    def offer(self, lane: int, payload: Mapping[str, int] | None = None, *, uid: int | None = None):
        """Offer one legal ingress payload; it is held until accepted.

        The returned record is the traceable emission handle: it carries the
        physical lane identity and the payload that the independent expected
        model will compare against the first valid response.
        """
        self._require_open()
        lane = require_lane(lane)
        if payload is None:
            payload = self.make_payload(lane, self._tag)
            self._tag += 1
        return self.mock.offer(lane, payload, uid=uid)

    def set_ready(self, mask: int) -> None:
        """Set the per-lane egress ready level for the next edge."""
        try:
            value = int(mask)
        except (TypeError, ValueError):
            raise EnvContractError(f"ready mask must be an int, got {mask!r}") from None
        if value < 0 or value > 0xFF:
            raise EnvContractError(
                f"ready mask {value!r} is outside the eight lanes 0x00..0xff"
            )
        self._ready_mask = value

    def set_all_fire(self, desired: int) -> None:
        """Request io_outAllFire for the next edge; legality is checked at step."""
        self._all_fire_desired = require_bit("out_all_fire", desired)

    def set_flush(self, level: int) -> None:
        """Set io_flush for the next edge; only a strict 0/1 level is legal."""
        self._flush = require_bit("flush", level)

    # ------------------------------------------------------------------
    # Promotion
    # ------------------------------------------------------------------
    def reset(self, cycles: int = 2):
        """Assert reset for complete edges, then advance one idle cycle.

        Reset is an environment recovery.  Pending producer requests are
        explicitly cancelled (the design does not replay discarded entries),
        and the model is cleared on the same edges.  No DUT response is
        fabricated.
        """
        self._require_open()
        if cycles < 1:
            raise EnvContractError("reset needs at least one clock edge")
        self._cancel_all("reset")
        self._ready_mask = 0
        self._all_fire_desired = 0
        self._flush = 0
        empty = tuple(
            {name: 0 for name in self.ingress_fields[lane]} for lane in range(LANES)
        )
        inputs = CycleInputs(
            reset=1,
            flush=0,
            out_all_fire=0,
            in_valid=tuple(0 for _ in range(LANES)),
            in_bits=empty,
            out_ready=tuple(0 for _ in range(LANES)),
        )
        for _ in range(cycles):
            self.driver.drive(inputs)
            self.dut.Step(1)
            self.cycle += 1
            # The asynchronous clear is the independent oracle's reset, not a
            # copy of the observed valid vector.
            self.model.reset()
            self._observe(self.model.snapshot(), self.monitor.sample(), accepted_mask=0)
        # Release reset and settle one normal idle edge.
        self.step()
        return self._snapshot

    def step(self, reset: int = 0):
        """Drive one legal cycle, advance one edge, then observe and retire.

        ``reset`` defaults to 0 (the ordinary data-path edge).  A caller that
        needs the flush/reset priority history may pass ``reset=1`` to run one
        controlled edge with reset high on this same single promoter.  During a
        reset edge the asynchronous clear owns the valid vector, so ingress
        ready is recorded, not judged (RQ-RESET-READY stays open).
        """
        self._require_open()
        if not self._started:
            raise EnvContractError("call start() before step()")
        reset_level = require_bit("reset", reset)

        in_valid, in_bits = self.mock.vectors()
        ready_mask = self._ready_mask & 0xFF
        all_fire = UpstreamMock.all_fire_request(
            self._all_fire_desired,
            self._snapshot.out_valid_mask,
            ready_mask,
        )
        inputs = CycleInputs(
            reset=reset_level,
            flush=self._flush & 1,
            out_all_fire=all_fire,
            in_valid=in_valid,
            in_bits=in_bits,
            out_ready=tuple((ready_mask >> lane) & 1 for lane in range(LANES)),
        )
        can_acc = self.model.can_acc(inputs)
        # A request offered while reset is sampled does not become a completed
        # transaction: the valid bit is cleared asynchronously, so it is not
        # retired from the producer ledger on this edge.
        accepted_mask = (
            0 if reset_level else inputs.in_valid_mask & (0xFF if can_acc else 0)
        )
        expected = self.model.next_state(inputs)

        self.driver.drive(inputs)
        self.dut.Step(1)
        self.cycle += 1
        snapshot = self.monitor.sample()
        self._observe(expected, snapshot, accepted_mask, check_ready=not reset_level)
        self.model.apply(expected)
        self.mock.on_edge(
            tuple(lane for lane in range(LANES) if (accepted_mask >> lane) & 1)
        )
        return snapshot

    def assert_reset_between_edges(self):
        """O7 between-edge observation: assert reset without a clock edge.

        This is the only entry that drives reset outside a clock edge.  It is
        used exclusively to observe the asynchronous valid clear: after the
        assertion the egress is sampled immediately (no `Step`), so a
        synchronous-reset implementation would still show valid high here.
        Only the valid clear is checked; ingress ready is recorded for
        disclosure and is not a PASS/FAIL judgement while RQ-RESET-READY is
        open.  The independent oracle clears validVec only, leaving dataVec
        untouched, matching the RTL reset branch.
        """
        self._require_open()
        if not self._started:
            raise EnvContractError(
                "call start() before assert_reset_between_edges()"
            )
        self.driver.force_reset(1)
        # Evaluate the design without advancing the clock so the asynchronous
        # reset edge is visible.  This is not a clock edge: no register is
        # sampled from the data path here.
        xclock = self.dut.GetXClock()
        evaluator = getattr(xclock, "eval", None)
        if callable(evaluator):
            evaluator()
        # monitor.sample() then performs the same-edge RefreshComb + Bundle
        # read and still does not advance the clock.
        snapshot = self.monitor.sample()
        self.checker.check_async_valid_clear(snapshot)
        self._record_reset_ready(snapshot)
        self.model.clear_valid()
        self._snapshot = snapshot
        return snapshot

    def release_reset_between_edges(self) -> None:
        """Release the asynchronous reset level between edges, no clock edge."""
        self._require_open()
        self.driver.force_reset(0)

    def run_until_idle(self, max_cycles: int = 64, ready_mask: int = 0xFF):
        """Advance until the producer ledger and egress are empty."""
        self.set_ready(ready_mask)
        for _ in range(max_cycles):
            if self.mock.pending_mask == 0 and self._snapshot.out_valid_mask == 0:
                return self._snapshot
            self.step()
        raise EnvContractError(
            f"pipeline did not become idle within {max_cycles} cycles: "
            f"pending=0x{self.mock.pending_mask:02x} "
            f"valid=0x{self._snapshot.out_valid_mask:02x}"
        )

    # ------------------------------------------------------------------
    # Observation glue (one snapshot feeds compare and coverage)
    # ------------------------------------------------------------------
    def _observe(self, expected: ModelState, snapshot, accepted_mask: int, *, check_ready: bool = True) -> None:
        self.checker.check_state(expected, snapshot, self.cycle)
        if check_ready:
            self.checker.check_accept_ready(snapshot, self.cycle)
        else:
            # Reset-period ingress ready is disclosed, never judged: no
            # independent contract for it exists yet (RQ-RESET-READY open).
            self._record_reset_ready(snapshot)
        self.coverage.record(snapshot, accepted_mask)
        self._snapshot = snapshot

    def _record_reset_ready(self, snapshot) -> None:
        self._reset_ready_observed.append(
            tuple(int(level) for level in snapshot.in_ready)
        )

    def _cancel_all(self, reason: str) -> None:
        for lane in tuple(sorted(self.mock.pending_mask_lanes())):
            self.mock.drop(lane, reason)

    # ------------------------------------------------------------------
    # Ledger
    # ------------------------------------------------------------------
    @property
    def snapshot(self):
        return self._snapshot

    @property
    def reset_ready_observed(self):
        """Recorded ingress ready values sampled while reset is active."""
        return tuple(self._reset_ready_observed)

    # ------------------------------------------------------------------
    # Stable transaction API: emission, acceptance, response, completion
    # ------------------------------------------------------------------
    @property
    def offered(self):
        """Every request emitted so far, as traceable per-lane records."""
        return tuple(self.mock.offered)

    @property
    def accepted(self):
        """Acceptance ledger: one record per lane that valid&ready fired."""
        return tuple(self.mock.accepted)

    @property
    def cancelled(self):
        """Requests dropped only by an explicit contract-allowed cancel."""
        return tuple(self.mock.cancelled)

    @property
    def outstanding(self):
        """Offered requests that are still held and not yet accepted."""
        return self.mock.outstanding

    @property
    def first_response(self):
        """First valid egress response as a (lane, cycle) pair, or None."""
        if self.checker.first_response_lane is None:
            return None
        return Response(
            lane=int(self.checker.first_response_lane),
            cycle=int(self.checker.first_response_cycle),
        )

    @property
    def is_idle(self) -> bool:
        """True when no request is pending and no egress valid remains."""
        return self.mock.pending_mask == 0 and (
            self._snapshot is None or self._snapshot.out_valid_mask == 0
        )

    def ledger(self) -> dict:
        """Return the phase ledger with per-lane identity, never DUT-derived."""
        return {
            "offered": len(self.mock.offered),
            "accepted": len(self.mock.accepted),
            "cancelled": len(self.mock.cancelled),
            "outstanding": len(self.mock.outstanding),
            "accepted_lanes": tuple(record.lane for record in self.mock.accepted),
            "outstanding_lanes": tuple(record.lane for record in self.mock.outstanding),
            "first_response": self.first_response,
        }

    def summary(self) -> dict:
        return {
            "cycles": self.cycle,
            "offered": len(self.mock.offered),
            "accepted": len(self.mock.accepted),
            "cancelled": len(self.mock.cancelled),
            "outstanding": len(self.mock.outstanding),
            "first_response_cycle": self.checker.first_response_cycle,
            "first_response_lane": self.checker.first_response_lane,
            "checked_cycles": self.checker.checked_cycles,
            "checked_fields": self.checker.checked_fields,
        }
