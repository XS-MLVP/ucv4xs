"""Frozen scenario plans for the public-292ba8ef6 DefaultConfig TXREQ leaf.

The caller supplies every pin expectation before driving CreditAgent.
Those expectations are RTL-derived characterization in this configuration.
Only plan consistency and reconciliation of local events are modeled here.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Request, WindowExpectation


Phase = Literal["edge", "assert", "release"]
Offer = Literal["none", "hold", "accept"]


@dataclass(frozen=True)
class PlannedWindow:
    """One stage-9 API call, indexed by its phase and local rising-edge count.

    An edge supplies stimulus. Reset transitions retain the last driven inputs.
    "hold" permits a decline on this specific edge and requires the identical
    producer request to remain outstanding. "accept" requires same-edge local
    completion after the full flit comparison. A reset assertion can close a
    held offer only by explicitly naming its UID as a local cancellation.
    """

    phase: Phase
    edge: int
    characterization: WindowExpectation
    stimulus: CycleStimulus | None = None
    offer: Offer = "none"
    cancel_uid: int | None = None

    def __post_init__(self) -> None:
        if self.phase not in ("edge", "assert", "release"):
            raise ValueError("unknown window phase")
        if type(self.edge) is not int or self.edge < 0:
            raise ValueError("edge must be a nonnegative integer")
        if not isinstance(self.characterization, WindowExpectation):
            raise TypeError("supply an explicit WindowExpectation for characterization")
        if self.offer not in ("none", "hold", "accept"):
            raise ValueError("unknown offer disposition")
        if self.phase == "edge":
            if not isinstance(self.stimulus, CycleStimulus):
                raise TypeError("each edge requires a CycleStimulus")
        elif self.stimulus is not None or self.offer != "none":
            raise ValueError("reset transitions do not drive or offer a new request")
        if self.cancel_uid is not None and (
            self.phase != "assert" or type(self.cancel_uid) is not int or self.cancel_uid < 0
        ):
            raise ValueError("only reset assertion can explicitly cancel a producer UID")


@dataclass(frozen=True)
class WindowEvents:
    """Receipt for one window, reported independently of the plan.

    A credit pulse is the binary lcrdv sample on an edge, including a reset-held
    edge. None means there was no edge to sample. Completion means a successful
    comparison of the accepted UID's full flit in this window. UID is the
    producer-side identity and is independent of the payload field txnID.
    """

    phase: Phase
    edge: int
    credit_pulse: bool | None = None
    offered_uid: int | None = None
    accepted_uid: int | None = None
    completed_uid: int | None = None
    cancelled_uid: int | None = None

    def __post_init__(self) -> None:
        if self.phase not in ("edge", "assert", "release"):
            raise ValueError("unknown receipt phase")
        if type(self.edge) is not int or self.edge < 0:
            raise ValueError("receipt edge must be a nonnegative integer")
        if self.phase == "edge":
            if type(self.credit_pulse) is not bool:
                raise ValueError("edge receipt requires a binary credit sample")
        elif self.credit_pulse is not None:
            raise ValueError("a reset transition cannot contribute a credit sample")
        for uid in (self.offered_uid, self.accepted_uid, self.completed_uid, self.cancelled_uid):
            if uid is not None and (type(uid) is not int or uid < 0):
                raise ValueError("receipt UIDs must be nonnegative integers")


@dataclass(frozen=True)
class ReferencePlan:
    """Validate and freeze the finite schedule before the first agent call.

    Reset state, the edge count and the UID ledger derive solely from the
    schedule. Credit samples count port events, with no balance or send-permit
    calculation. Reconcile the full receipt stream only after executing the
    plan with the existing pin checker.
    """

    windows: tuple[PlannedWindow, ...]
    expected_events: tuple[WindowEvents, ...] = field(init=False)

    def __post_init__(self) -> None:
        windows = tuple(self.windows)
        if not windows:
            raise ValueError("a reference plan requires at least one reset window")
        if not all(isinstance(window, PlannedWindow) for window in windows):
            raise TypeError("a reference plan requires PlannedWindow entries")
        if windows[0].phase != "assert":
            raise ValueError("begin with a reset assertion at edge 0")
        object.__setattr__(self, "windows", windows)
        object.__setattr__(self, "expected_events", self._plan_events())

    def _plan_events(self) -> tuple[WindowEvents, ...]:
        receipts = []
        edge = 0
        reset = False
        pending: Request | None = None
        seen: set[int] = set()
        for window in self.windows:
            if window.phase == "edge":
                edge += 1
            if window.edge != edge:
                raise ValueError(f"{window.phase} window expects edge {edge}, got {window.edge}")

            stimulus = window.stimulus
            if stimulus is None:
                asserted = window.phase == "assert"
                if reset == asserted:
                    raise ValueError(f"edge {edge}: repeated reset transition")
                pending_uid = pending.uid if pending is not None else None
                if asserted and window.cancel_uid != pending_uid:
                    raise ValueError(f"edge {edge}: reset cancellation must name held UID {pending_uid}")
                reset = asserted
                if asserted:
                    pending = None
                receipts.append(WindowEvents(window.phase, edge, cancelled_uid=window.cancel_uid))
                continue

            request = stimulus.request
            if request is None:
                if pending is not None:
                    raise ValueError(f"edge {edge}: held UID {pending.uid} disappeared")
                if window.offer != "none":
                    raise ValueError(f"edge {edge}: disposition requires an offered request")
                receipts.append(WindowEvents("edge", edge, stimulus.credit))
                continue

            if reset or window.offer == "none":
                raise ValueError(f"edge {edge}: offer requires released reset and an explicit disposition")
            if pending is not None and request != pending:
                raise ValueError(f"edge {edge}: held UID {pending.uid} or its fields changed")
            if pending is None and request.uid in seen:
                raise ValueError(f"edge {edge}: repeated offer of UID {request.uid}")

            accept = window.offer == "accept"
            if (window.characterization.ready, window.characterization.valid) != (accept, accept):
                raise ValueError(f"edge {edge}: characterization contradicts {window.offer} for UID {request.uid}")
            seen.add(request.uid)
            pending = None if accept else request
            accepted = request.uid if accept else None
            receipts.append(WindowEvents(
                "edge", edge, stimulus.credit, request.uid,
                accepted_uid=accepted, completed_uid=accepted,
            ))

        if pending is not None:
            raise ValueError(f"unfinished request UID {pending.uid} at end of plan")
        return tuple(receipts)

    def reconcile(self, receipts: Iterable[WindowEvents]) -> None:
        """Require one matching receipt per planned window in execution order."""
        receipts = tuple(receipts)
        if len(receipts) != len(self.expected_events):
            raise AssertionError(
                f"expected {len(self.expected_events)} window receipts, got {len(receipts)}"
            )
        for index, (expected, reported) in enumerate(zip(self.expected_events, receipts), start=1):
            if reported != expected:
                raise AssertionError(f"window {index}: expected {expected!r}, got {reported!r}")
