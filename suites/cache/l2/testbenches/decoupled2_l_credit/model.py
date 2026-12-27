"""Contract-derived binary-window characterization model for Decoupled2LCredit.

Applicable configuration: public-9b0eeb0a5 / DefaultConfig, leaf
``decoupled2_l_credit``. The source is the design contract's P-READY, P-POOL,
P-FLIT, and P-RESET candidate rules plus its fixed 29-field mapping. Those
rules are inferred from the generated RTL and are not an independent protocol
oracle.

The model never reads DUT observations. Its state is driven only by frozen
stimuli, reset transitions, producer UIDs, and the local credit/send history.
Producer UID is independent of the payload field ``txnID``. A credit unit is
one boolean ``io_out_lcrdv`` sample on a non-reset rising edge; granularity is
one edge window, one 162-bit registered flit, or one asynchronous reset window.
Raw-flit retention outside a valid send is characterization and may be omitted
by a caller that does not want to over-constrain an invalid window.

Protocol semantics, parent completion, four-state power-up, same-edge reset,
and current-DUT acceptance remain open.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Literal

from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import REQUEST_FIELDS, CycleStimulus, Request, WindowExpectation


Phase = Literal["edge", "assert", "release"]
Offer = Literal["none", "hold", "accept"]
SendKind = Literal["none", "ordinary", "empty"]


@dataclass(frozen=True)
class ModelConfiguration:
    """Fixed scope and source identity for every answer produced here."""

    dut: str
    baseline: str
    configuration: str
    state_bits: int
    credit_bits: int
    flit_bits: int
    basis: Literal["inferred"]
    source: str

    def __post_init__(self) -> None:
        if self.basis != "inferred":
            raise ValueError("this model is characterization, not a confirmed protocol oracle")
        if self.state_bits != 2 or self.credit_bits != 4 or self.flit_bits != 162:
            raise ValueError("model configuration must match the fixed public-9b0eeb0a5 leaf")


MODEL_CONFIGURATION = ModelConfiguration(
    dut="decoupled2_l_credit",
    baseline="public-9b0eeb0a5",
    configuration="DefaultConfig",
    state_bits=2,
    credit_bits=4,
    flit_bits=162,
    basis="inferred",
    source=(
        "ut_project/docs/spec/design/decoupled2_l_credit.md"
        "#interface-fields; clock-reset-same-edge; structured-contract"
    ),
)


@dataclass(frozen=True)
class FieldLayout:
    """One public input field's width and physical flit offset."""

    name: str
    width: int
    lsb: int

    def __post_init__(self) -> None:
        if not self.name or self.width <= 0 or self.lsb < 0:
            raise ValueError("field layout entries require a name, width, and offset")
        if self.lsb + self.width > MODEL_CONFIGURATION.flit_bits:
            raise ValueError(f"{self.name} exceeds the 162-bit flit")

    @property
    def mask(self) -> int:
        return ((1 << self.width) - 1) << self.lsb


# This is the design table's physical mapping, not an observation-derived answer.
# The memAttr bits are deliberately non-monotonic in declaration order.
FLIT_LAYOUT = (
    FieldLayout("qos", 4, 0),
    FieldLayout("tgtID", 11, 4),
    FieldLayout("srcID", 11, 15),
    FieldLayout("txnID", 12, 26),
    FieldLayout("returnNID", 11, 38),
    FieldLayout("stashNIDValid", 1, 49),
    FieldLayout("returnTxnID", 12, 50),
    FieldLayout("opcode", 7, 62),
    FieldLayout("size", 3, 69),
    FieldLayout("addr", 48, 72),
    FieldLayout("ns", 1, 120),
    FieldLayout("likelyshared", 1, 121),
    FieldLayout("allowRetry", 1, 122),
    FieldLayout("order", 2, 123),
    FieldLayout("pCrdType", 4, 125),
    FieldLayout("memAttr_allocate", 1, 132),
    FieldLayout("memAttr_cacheable", 1, 131),
    FieldLayout("memAttr_device", 1, 130),
    FieldLayout("memAttr_ewa", 1, 129),
    FieldLayout("snpAttr", 1, 133),
    FieldLayout("lpIDWithPadding", 8, 134),
    FieldLayout("snoopMe", 1, 142),
    FieldLayout("expCompAck", 1, 143),
    FieldLayout("tagOp", 2, 144),
    FieldLayout("traceTag", 1, 146),
    FieldLayout("mpam_perfMonGroup", 1, 157),
    FieldLayout("mpam_partID", 9, 148),
    FieldLayout("mpam_mpamNS", 1, 147),
    FieldLayout("rsvdc", 4, 158),
)


def _validate_layout() -> None:
    request_names = tuple(name for name, _ in REQUEST_FIELDS)
    layout_names = tuple(item.name for item in FLIT_LAYOUT)
    if layout_names != request_names:
        raise RuntimeError("flit layout order must match the public request field order")
    covered = 0
    for item in FLIT_LAYOUT:
        if covered & item.mask:
            raise RuntimeError(f"overlapping flit layout for {item.name}")
        covered |= item.mask
    if covered != (1 << MODEL_CONFIGURATION.flit_bits) - 1:
        raise RuntimeError("flit layout must cover every bit from 0 through 161")


_validate_layout()


def pack_fields(fields: Iterable[int]) -> int:
    """Pack one complete 29-field tuple using the fixed design-table mapping."""
    values = tuple(fields)
    if len(values) != len(FLIT_LAYOUT):
        raise ValueError("a flit requires all 29 request fields")
    word = 0
    for layout, value in zip(FLIT_LAYOUT, values, strict=True):
        if type(value) is not int or not 0 <= value < 1 << layout.width:
            raise ValueError(f"{layout.name} must fit {layout.width} unsigned bits")
        word |= value << layout.lsb
    return word


def pack_flit(request: Request) -> int:
    """Return the candidate full-width flit for a producer request."""
    if not isinstance(request, Request):
        raise TypeError("pack_flit requires a Request")
    return pack_fields(request.fields)


@dataclass(frozen=True)
class ModelState:
    """Software state after the last modeled window."""

    reset: bool
    credit: int
    flitpend: bool
    flitv: bool
    raw_flit: int | None
    edge: int
    last_state: int

    def __post_init__(self) -> None:
        if type(self.reset) is not bool or type(self.flitpend) is not bool or type(self.flitv) is not bool:
            raise ValueError("model control state must be boolean")
        if type(self.credit) is not int or not 0 <= self.credit < 1 << MODEL_CONFIGURATION.credit_bits:
            raise ValueError("model credit must fit the four-bit representation")
        if type(self.edge) is not int or self.edge < 0:
            raise ValueError("model edge must be nonnegative")
        if type(self.last_state) is not int or not 0 <= self.last_state < 1 << MODEL_CONFIGURATION.state_bits:
            raise ValueError("model state pin must fit two bits")
        if self.raw_flit is not None and (
            type(self.raw_flit) is not int
            or not 0 <= self.raw_flit < 1 << MODEL_CONFIGURATION.flit_bits
        ):
            raise ValueError("raw model flit must fit 162 bits or be unknown")


@dataclass(frozen=True)
class ModelResult:
    """One modeled window with explicit units and local event classification."""

    phase: Phase
    edge: int
    expectation: WindowExpectation
    credit_before: int
    credit_after: int
    send: SendKind
    accepted: bool
    offered_uid: int | None
    state_after: ModelState

    def __post_init__(self) -> None:
        if self.phase not in ("edge", "assert", "release"):
            raise ValueError("model result phase must be edge, assert, or release")
        if type(self.edge) is not int or self.edge < 0:
            raise ValueError("model result edge must be nonnegative")
        if not isinstance(self.expectation, WindowExpectation):
            raise TypeError("model result requires a WindowExpectation")
        if self.send not in ("none", "ordinary", "empty"):
            raise ValueError("unknown modeled send kind")
        if type(self.accepted) is not bool:
            raise ValueError("modeled acceptance must be boolean")
        if self.offered_uid is not None and (type(self.offered_uid) is not int or self.offered_uid < 0):
            raise ValueError("modeled producer UID must be nonnegative or None")
        if self.expectation.valid != (self.send != "none"):
            raise ValueError("modeled flitv must agree with the send classification")
        if self.phase != "edge" and (self.accepted or self.send != "none" or self.offered_uid is not None):
            raise ValueError("reset transitions cannot accept, offer, or send")
        if self.send == "ordinary" and (not self.accepted or self.offered_uid is None):
            raise ValueError("ordinary sends require an accepted producer request")
        if self.send == "empty" and (self.accepted or self.offered_uid is not None):
            raise ValueError("empty sends have no producer identity")
        if self.send == "none" and self.accepted:
            raise ValueError("an accepted request must be registered on the same edge")
        if self.state_after.edge != self.edge or self.state_after.credit != self.credit_after:
            raise ValueError("model result state does not match its reported edge and credit")


class CreditReferenceModel:
    """Stateful characterization model for one binary-window test history.

    Construct this before the first explicit reset assertion. The constructor's
    zeroed software state is not a claim about hardware power-up. Each call
    consumes one reset transition or one rising-edge window; callers must not
    use actual observations to choose or repair an expected answer.
    """

    def __init__(self, *, initial_raw_flit: int | None = None) -> None:
        self._state = ModelState(
            reset=False,
            credit=0,
            flitpend=False,
            flitv=False,
            raw_flit=initial_raw_flit,
            edge=0,
            last_state=0,
        )

    @property
    def state(self) -> ModelState:
        return self._state

    @staticmethod
    def _ready(state: int, credit: int) -> bool:
        return credit != 0 and state in (2, 3)

    def reset_transition(self, asserted: bool) -> ModelResult:
        """Consume an asynchronous reset assertion or release between edges."""
        if type(asserted) is not bool:
            raise ValueError("reset assertion must be boolean")
        previous = self._state
        if asserted == previous.reset:
            raise ValueError("a reset transition must change the reset level")
        if asserted:
            current = replace(
                previous,
                reset=True,
                credit=0,
                flitpend=False,
                flitv=False,
            )
        else:
            current = replace(previous, reset=False)
        expectation = WindowExpectation(
            ready=self._ready(previous.last_state, current.credit),
            pending=current.flitpend,
            valid=current.flitv,
            flit=current.raw_flit,
        )
        result = ModelResult(
            phase="assert" if asserted else "release",
            edge=current.edge,
            expectation=expectation,
            credit_before=previous.credit,
            credit_after=current.credit,
            send="none",
            accepted=False,
            offered_uid=None,
            state_after=current,
        )
        self._state = current
        return result

    def step(self, stimulus: CycleStimulus) -> ModelResult:
        """Consume one rising-edge input plan and return the post-edge answer."""
        if not isinstance(stimulus, CycleStimulus):
            raise TypeError("step requires a CycleStimulus")
        previous = self._state
        edge = previous.edge + 1
        state_pin = stimulus.state

        if previous.reset:
            current = replace(previous, edge=edge, last_state=state_pin)
            expectation = WindowExpectation(
                ready=self._ready(state_pin, current.credit),
                pending=current.flitpend,
                valid=current.flitv,
                flit=current.raw_flit,
            )
            result = ModelResult(
                phase="edge",
                edge=edge,
                expectation=expectation,
                credit_before=previous.credit,
                credit_after=current.credit,
                send="none",
                accepted=False,
                offered_uid=None,
                state_after=current,
            )
            self._state = current
            return result

        request = stimulus.request
        pre_ready = self._ready(state_pin, previous.credit)
        if previous.credit == 0:
            send: SendKind = "none"
        elif state_pin == 3:
            send = "ordinary" if request is not None else "empty"
        elif state_pin == 2 and request is not None:
            send = "ordinary"
        else:
            send = "none"
        accepted = request is not None and pre_ready

        credit_event = stimulus.credit and state_pin != 0
        if send != "none":
            credit_after = previous.credit if credit_event else previous.credit - 1
        elif credit_event:
            credit_after = (previous.credit + 1) & 0xF
        else:
            credit_after = previous.credit

        if send == "ordinary":
            assert request is not None
            raw_flit: int | None = pack_flit(request)
        elif send == "empty":
            raw_flit = 0
        else:
            raw_flit = previous.raw_flit

        current = ModelState(
            reset=False,
            credit=credit_after,
            flitpend=True,
            flitv=send != "none",
            raw_flit=raw_flit,
            edge=edge,
            last_state=state_pin,
        )
        expectation = WindowExpectation(
            ready=pre_ready,
            pending=current.flitpend,
            valid=current.flitv,
            flit=current.raw_flit,
        )
        result = ModelResult(
            phase="edge",
            edge=edge,
            expectation=expectation,
            credit_before=previous.credit,
            credit_after=credit_after,
            send=send,
            accepted=accepted,
            offered_uid=request.uid if request is not None else None,
            state_after=current,
        )
        self._state = current
        return result


@dataclass(frozen=True)
class PlannedWindow:
    """One planned API window, indexed by phase and local rising-edge count.

    An edge supplies a frozen CycleStimulus. Reset transitions retain the last
    driven inputs. ``hold`` requires the same producer UID and full fields to
    remain outstanding; ``accept`` requires pre-edge ready and same-edge local
    completion after full-flit comparison. Reset assertion may cancel a held
    offer only by naming that UID explicitly.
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


def _check_declared_expectation(
    where: str,
    declared: WindowExpectation,
    predicted: WindowExpectation,
) -> None:
    if declared.ready != predicted.ready:
        raise ValueError(
            f"{where}: declared ready {declared.ready} disagrees with reference model {predicted.ready}"
        )
    if declared.pending != predicted.pending:
        raise ValueError(
            f"{where}: declared flitpend {declared.pending} disagrees with reference model {predicted.pending}"
        )
    if declared.valid != predicted.valid:
        raise ValueError(
            f"{where}: declared flitv {declared.valid} disagrees with reference model {predicted.valid}"
        )
    if declared.flit is not None:
        if predicted.flit is None:
            raise ValueError(f"{where}: reference model has no known flit to compare")
        if declared.flit != predicted.flit:
            raise ValueError(
                f"{where}: declared flit {declared.flit:#x} disagrees with reference model "
                f"{predicted.flit:#x}"
            )


@dataclass(frozen=True)
class ReferencePlan:
    """Freeze a finite schedule and compute its characterization answers.

    ``expected_events`` is the local producer/credit obligation ledger.
    ``predicted_results`` is the stateful model answer for every window and can
    be passed to a model fixture. A caller-declared expectation may omit the
    raw flit on an invalid window, but every declared control or supplied flit
    must agree with the model.
    """

    windows: tuple[PlannedWindow, ...]
    expected_events: tuple[WindowEvents, ...] = field(init=False)
    predicted_results: tuple[ModelResult, ...] = field(init=False)

    def __post_init__(self) -> None:
        windows = tuple(self.windows)
        if not windows:
            raise ValueError("a reference plan requires at least one reset window")
        if not all(isinstance(window, PlannedWindow) for window in windows):
            raise TypeError("a reference plan requires PlannedWindow entries")
        if windows[0].phase != "assert":
            raise ValueError("begin with a reset assertion at edge 0")
        object.__setattr__(self, "windows", windows)
        events, results = self._simulate_plan()
        object.__setattr__(self, "expected_events", events)
        object.__setattr__(self, "predicted_results", results)

    @property
    def predictions(self) -> tuple[WindowExpectation, ...]:
        """Model answers in the same order as ``windows``."""
        return tuple(result.expectation for result in self.predicted_results)

    def _simulate_plan(self) -> tuple[tuple[WindowEvents, ...], tuple[ModelResult, ...]]:
        receipts: list[WindowEvents] = []
        results: list[ModelResult] = []
        model = CreditReferenceModel()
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
                result = model.reset_transition(asserted)
                _check_declared_expectation(
                    f"{window.phase} at edge {edge}", window.characterization, result.expectation,
                )
                results.append(result)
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
            else:
                if reset or window.offer == "none":
                    raise ValueError(f"edge {edge}: offer requires released reset and an explicit disposition")
                if pending is not None and request != pending:
                    raise ValueError(f"edge {edge}: held UID {pending.uid} or its fields changed")
                if pending is None and request.uid in seen:
                    raise ValueError(f"edge {edge}: repeated offer of UID {request.uid}")

            result = model.step(stimulus)
            _check_declared_expectation(f"edge {edge}", window.characterization, result.expectation)
            results.append(result)

            if request is None:
                receipts.append(WindowEvents("edge", edge, stimulus.credit))
                continue

            accept = window.offer == "accept"
            if result.accepted != accept:
                predicted = "accept" if result.accepted else "hold"
                raise ValueError(
                    f"edge {edge}: model predicts {predicted} for UID {request.uid}, "
                    f"but the plan declares {window.offer}"
                )
            if (window.characterization.ready, window.characterization.valid) != (accept, accept):
                raise ValueError(
                    f"edge {edge}: characterization contradicts {window.offer} for UID {request.uid}"
                )
            seen.add(request.uid)
            pending = None if accept else request
            accepted = request.uid if accept else None
            receipts.append(WindowEvents(
                "edge", edge, stimulus.credit, request.uid,
                accepted_uid=accepted, completed_uid=accepted,
            ))

        if pending is not None:
            raise ValueError(f"unfinished request UID {pending.uid} at end of plan")
        return tuple(receipts), tuple(results)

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
