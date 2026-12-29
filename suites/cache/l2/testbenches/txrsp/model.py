"""Plan TXRSP leaf obligations from authored drives, before sampling the DUT.

Scope: public-292ba8ef6 / DefaultConfig, TXRSP + Queue16_CHIRSP + ram_16x62.
The applicable leaf history is in docs/spec/design/txrsp.md (检查点共同规则)
and docs/spec/verification/txrsp.md (判据、身份与结清). The unit is one response
entry. Offers use
a caller-assigned UID, unique within the scenario, with epoch and source as
logical context. The visible key is (tgtID, txnID). A comparison can distinguish
old and new entries only when the scenario assigns distinguishable wire values.

TxrspModel produces a stimulus-side plan. Register the same Offer and
ExpectedResponse with TxrspAgent.expect before driving it. For each PlannedCycle,
pass its drive and cycle_kwargs() to TxrspAgent.cycle. The monitor checks driven
pins, and TxrspChecker checks actual handshakes, the full valid payload, and
actual completion. The model's due entry is a prediction. Only the checker can
supply a Completion backed by a physical handshake. Neither an Edge nor a
Completion enters the model. The plan can be built before a DUT is constructed.

Start from a known logical empty epoch. The normal leaf domain is reset released,
idle status, one source per edge, width-valid payloads, capacity-eligible Pipe
and an explicitly authored MSHR acceptance decision on each offered edge.
The fixed capacity and old-head-first/empty-before-first-write phases come from
CP-TXRSP-PIPE-ADMIT, CP-TXRSP-QUEUE-EMPTY, CP-TXRSP-QUEUE-FULL and
CP-TXRSP-QUEUE-CONCURRENT. MSHR permission, diagnostic Pipe selection and exact
control vectors are scenario inputs. Give precise diagnostic vectors their
fixed-closure basis at the call site (CP-TXRSP-SELECT and CP-TXRSP-FLOW-*).
Sink readiness is a Drive input. Invalid payload is immaterial. Backpressure
changes no delivery state, and a stopped-source drain schedules the known
number of deliveries followed by at least two empty observations.

All six OPEN items retain the design spec's status and closure conditions.
Input history supplies the expected identity, age and pass-through fields.
Exact CHI encoding (OPEN-CHI-01), parent permission and flow (OPEN-PARENT-01),
local field conversion (OPEN-GEN-01), system cancel/replay (OPEN-RESET-01),
downstream valid gating (OPEN-VALID-01) and independent cross-module timing
(OPEN-QUEUE-01) require their corresponding contracts or evidence. The two
accepted RTL2Spec documents support inferred fixed-closure hypotheses.
Historical task-000109 was reviewed through the 8800 handoff index only.
Its old code, run receipts, waveforms and coverage originals were unavailable.

Manual controls exercised by tests/test_model_selftest.py:
  In epoch 1 use P with denied=1, tgtID=0x512, srcID=0x077, txnID=0x345,
  dbID=0x678, chiOpcode=0x13, resp=5, fwdState=3, pCrdType=9, traceTag=1,
  and M = MshrPayload(0x123, 0x987, 0x0b, 0).
  In Response declaration order, the hand-authored fixed-closure answers are
    P: (0, 0x512, 0x345, 0x13, 3, 5, 3, 0, 0x678, 9, 0, 1)
    M: (0, 0x123, 0x987, 0x0b, 0, 0, 0, 0, 0, 0, 0, 0)
  Check pre-head -> due -> post-head, with "-" meaning absent:
    Pipe first write, receiver ready:       - -> - -> P
    Stall with no source:                    P -> - -> P
    MSHR planned accepted, receiver ready:   P -> P -> M
    Source-idle drain, receiver ready:       M -> M -> -
    Two more receiver-ready edges:           - -> - -> - (each)
  Wrong head: use M instead of P on the overlap pre/consume sample.
  To distinguish LIFO as well, hold the receiver on M's accepted edge, then
  drain and require the response sequence P, M.
  Wrong edge: use P on the first write's pre sample with receiver ready.
  Wrong acceptance: in a separate empty-epoch pressure plan drive P and M
  together with pipe_admitted=True and expect_mshr=False (CP-TXRSP-SELECT).
  The MSHR has no obligation on that edge. Hold M into the next permitted
  edge. As a negative control change only the first edge's sampled MSHR
  ready from 0 to 1 and require the checker to report an acceptance mismatch.
  Unfinished: call finish after the overlap, with M still pending. Also
  check finish after registration but before any offer.
  Epoch pair: branch after the stall with only P declared. Without reset the
  next receive owes P. With explicit reset cancellation, hold one reset edge
  with distinct diagnostic marker (0x51a, 0x346), release, and submit M in
  epoch 2 after declaring it there. Require empty at asserted, held and
  released samples, then M only after its new write. Reset samples require
  explicit out_valid checks by the scenario (CP-TXRSP-RESET-LOGICAL);
  the agent suspends its normal comparison there. Inject stale P into the
  release window or substitute it for the post-write head in epoch 2.
  Projection pair: use the literal P vector for both chiOpcode=0x13 and
  chiOpcode=0x53 in isolated runs. Expect opcode=0x12 if the input is 0x52.
  Keep the high-bit variants in pressure. These controls use literal or
  independently authored answers, including for the projection helper.
"""

from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Hashable

from suites.cache.l2.testbenches.txrsp.transactions import Drive, ExpectedResponse, Offer, PipePayload, Response


_CAPACITY = 16


def fixed_closure_response(offer: Offer) -> ExpectedResponse:
    """Derive the full comparison vector from an authored leaf offer."""
    payload = offer.payload
    common = dict(qos=0, cBusy=0, tagOp=0, tgtID=payload.tgtID,
                  txnID=payload.txnID, traceTag=payload.traceTag)
    if isinstance(payload, PipePayload):
        # Candidate wire projection for the registered closure, including
        # pressure with upper opcode bits set. srcID has no leaf output pin.
        response = Response(
            **common, opcode=payload.chiOpcode & 0x1f,
            respErr=(0b00, 0b11)[payload.denied], resp=payload.resp,
            fwdState=payload.fwdState, dbID=payload.dbID, pCrdType=payload.pCrdType,
        )
        basis = (
            "Authored Pipe pass-through fields; inferred fixed public-292ba8ef6 / "
            "DefaultConfig projection and constants, CP-TXRSP-PIPE-FIELDS / CP-TXRSP-PACKING"
        )
    else:
        response = Response(
            **common, opcode=payload.opcode, respErr=0, resp=0, fwdState=0,
            dbID=0, pCrdType=0,
        )
        basis = (
            "Authored MSHR pass-through fields; inferred fixed public-292ba8ef6 / "
            "DefaultConfig zero fill, CP-TXRSP-MSHR-FIELDS / CP-TXRSP-PACKING"
        )
    return ExpectedResponse(response, basis)


class State(Enum):
    PLANNED = "planned"
    OFFERED = "offered"
    PENDING = "pending"
    SCHEDULED = "scheduled for delivery"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Entry:
    epoch: int
    offer: Offer
    expectation: ExpectedResponse

    @property
    def source(self) -> str:
        return "pipe" if isinstance(self.offer.payload, PipePayload) else "mshr"

    @property
    def identity(self) -> tuple[int, str, Hashable]:
        return self.epoch, self.source, self.offer.uid


@dataclass
class _Plan:
    entry: Entry
    state: State = State.PLANNED


@dataclass(frozen=True)
class PlannedCycle:
    epoch: int
    drive: Drive
    pre_head: Entry | None
    due: Entry | None
    accepted: Entry | None
    post_head: Entry | None
    pipe_admitted: bool
    expect_mshr: bool | None
    withdraw: Hashable | None
    pressure: bool

    def cycle_kwargs(self):
        """Forward these controls to the agent's existing cycle interface."""
        return dict(pipe_admitted=self.pipe_admitted, expect_mshr=self.expect_mshr,
                    withdraw=self.withdraw, pressure=self.pressure)


class TxrspModel:
    """Schedule expected leaf events from a single, ordered input history."""

    def __init__(self):
        self._epoch = 0
        self._reset = False
        self._plans: dict[Hashable, _Plan] = {}
        self._probes: dict[Hashable, Offer] = {}
        self._pending: deque[Entry] = deque()
        self._waiting_mshr: Offer | None = None

    @property
    def epoch(self) -> int:
        return self._epoch

    @property
    def pending(self) -> tuple[Entry, ...]:
        return tuple(self._pending)

    @property
    def head(self) -> Entry | None:
        return self._pending[0] if self._pending else None

    @property
    def outstanding(self) -> tuple[Entry, ...]:
        return tuple(plan.entry for plan in self._plans.values()
                     if plan.state in (State.PLANNED, State.OFFERED))

    def state(self, uid: Hashable) -> State:
        """Return the predicted lifecycle of a declared UID."""
        return self._plans[uid].state

    def expect(self, offer: Offer, expectation: ExpectedResponse) -> Entry:
        if self._reset:
            raise ValueError("declare planned responses after reset release")
        if not isinstance(offer, Offer) or not isinstance(expectation, ExpectedResponse):
            raise TypeError("expect requires an Offer and an ExpectedResponse")
        if offer.uid in self._plans or offer.uid in self._probes:
            raise ValueError(f"UID {offer.uid!r} already declared or driven")
        if offer.wire_identity != expectation.response.wire_identity:
            raise ValueError(f"expected wire identity differs from offer UID {offer.uid!r}")
        entry = Entry(self._epoch, offer, expectation)
        self._plans[offer.uid] = _Plan(entry)
        return entry

    def _plan_for(self, offer: Offer, *, required: bool) -> _Plan | None:
        plan = self._plans.get(offer.uid)
        if plan is None:
            if required:
                raise ValueError(f"declare UID {offer.uid!r} before driving")
            if self._probes.get(offer.uid, offer) != offer:
                raise ValueError(f"changed payload for diagnostic UID {offer.uid!r}")
        else:
            if plan.entry.offer != offer or plan.entry.epoch != self._epoch:
                raise ValueError(f"source, payload or epoch differs for UID {offer.uid!r}")
            if plan.state not in (State.PLANNED, State.OFFERED):
                raise ValueError(f"UID {offer.uid!r} has already been scheduled or cancelled")
        if any(entry.offer.wire_identity == offer.wire_identity for entry in self._pending):
            raise ValueError(f"offer wire identity {offer.wire_identity!r} aliases a pending entry")
        return plan

    def advance(self, drive: Drive = Drive(), *, expect_mshr: bool | None = None,
                pipe_admitted: bool | None = None, pressure: bool = False,
                withdraw: Hashable | None = None) -> PlannedCycle:
        """Plan one edge using only the drive, decision inputs and prior plans."""
        if not isinstance(drive, Drive):
            raise TypeError("advance requires a typed Drive")
        if (type(pressure) is not bool
                or (expect_mshr is not None and type(expect_mshr) is not bool)
                or (pipe_admitted is not None and type(pipe_admitted) is not bool)):
            raise TypeError("pressure and acceptance decisions must be boolean")
        if drive.reset != self._reset:
            raise ValueError("use assert_reset or release_reset to change epoch phase")
        if not pressure and (
            any(slot.valid for slot in drive.status)
            or (drive.pipe is not None and drive.mshr is not None)
            or (drive.reset and (drive.pipe is not None or drive.mshr is not None))
            or (drive.pipe is not None and drive.pipe.payload.chiOpcode >= 32)
        ):
            raise ValueError("this history requires a pressure plan")
        if drive.reset:
            if pipe_admitted or expect_mshr is not None or withdraw is not None:
                raise ValueError("reset-held edges have no normal leaf obligations")
            return PlannedCycle(self._epoch, drive, None, None, None, None,
                                False, None, None, pressure)

        if (drive.mshr is None) != (expect_mshr is None):
            raise ValueError("supply a planned acceptance decision for each MSHR offer")
        if not pressure and self._waiting_mshr is not None and drive.mshr != self._waiting_mshr:
            raise ValueError("hold the same MSHR offer until acceptance or plan pressure")

        pre_head = self.head
        has_space = len(self._pending) < _CAPACITY
        if drive.pipe is not None and pressure and pipe_admitted is None:
            raise ValueError("supply a diagnostic admission decision for the Pipe offer")
        if pipe_admitted is None:
            pipe_admitted = drive.pipe is not None and has_space
        if pipe_admitted and drive.pipe is None:
            raise ValueError("Pipe admission requires a Pipe offer")
        if drive.pipe is not None and not pressure and not pipe_admitted:
            raise ValueError("normal Pipe requires planned admission with prior capacity")
        if (pipe_admitted or expect_mshr) and not has_space:
            raise ValueError("the pre-edge response history is full")
        if pipe_admitted and expect_mshr:
            raise ValueError("only one new response entry may be admitted on an edge")

        pipe = self._plan_for(drive.pipe, required=pipe_admitted) if drive.pipe is not None else None
        mshr = (self._plan_for(drive.mshr, required=not pressure or bool(expect_mshr))
                if drive.mshr is not None else None)
        cancellation = None
        if withdraw is not None:
            cancellation = self._plans.get(withdraw)
            if (not pressure or cancellation is None or cancellation.state is not State.OFFERED
                    or getattr(drive, cancellation.entry.source) is not None):
                raise ValueError("withdrawal requires a previously offered, unaccepted UID and low source valid")

        due = self._pending.popleft() if pre_head is not None and drive.out_ready else None
        if due is not None:
            self._plans[due.offer.uid].state = State.SCHEDULED
        for offer, plan in ((drive.pipe, pipe), (drive.mshr, mshr)):
            if plan is not None:
                plan.state = State.OFFERED
            elif offer is not None:
                self._probes[offer.uid] = offer

        admitted = pipe if pipe_admitted else (mshr if expect_mshr else None)
        if admitted is not None:
            admitted.state = State.PENDING
            self._pending.append(admitted.entry)
        if cancellation is not None:
            cancellation.state = State.CANCELLED
        self._waiting_mshr = None if expect_mshr else drive.mshr
        return PlannedCycle(self._epoch, drive, pre_head, due,
                            admitted.entry if admitted is not None else None, self.head,
                            pipe_admitted, expect_mshr, withdraw, pressure)

    def assert_reset(self, *, cancel: bool = False) -> tuple[Entry, ...]:
        """Start a new leaf epoch; cancellation applies only to this plan."""
        if type(cancel) is not bool:
            raise TypeError("cancel must be boolean")
        if self._reset:
            raise ValueError("reset is already asserted")
        cancelled = (*self.pending, *self.outstanding) if cancel else ()
        if not cancel:
            self.finish()
        for entry in cancelled:
            self._plans[entry.offer.uid].state = State.CANCELLED
        self._pending.clear()
        self._waiting_mshr = None
        self._epoch += 1
        self._reset = True
        return cancelled

    def release_reset(self) -> None:
        if not self._reset:
            raise ValueError("reset must be asserted before release")
        self._reset = False

    def finish(self) -> None:
        """Check planned closure. Real delivery still requires checker.finish()."""
        if self._reset:
            raise ValueError("finish requires reset released")
        if self.outstanding:
            raise AssertionError(f"no planned acceptance: {[entry.identity for entry in self.outstanding]!r}")
        if self.pending:
            raise AssertionError(f"unscheduled deliveries: {[entry.identity for entry in self.pending]!r}")

    def drain(self, *, timeout_cycles: int, observe_cycles: int = 2) -> tuple[PlannedCycle, ...]:
        """Plan a bounded stop-source drain and the empty observation window."""
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError("timeout_cycles must be a positive integer")
        if type(observe_cycles) is not int or observe_cycles < 2:
            raise ValueError("observe_cycles must be at least two")
        if self._reset or self.outstanding or self._waiting_mshr is not None:
            raise ValueError("drain requires released reset and no outstanding source offers")
        count = len(self._pending)
        if count > timeout_cycles:
            raise TimeoutError(f"{count} planned responses exceed the {timeout_cycles}-cycle drain budget")
        return tuple(self.advance(Drive(out_ready=True)) for _ in range(count + observe_cycles))
