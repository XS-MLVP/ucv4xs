"""Input-side RequestBuffer properties for public-292ba8ef6 / DefaultConfig.

CP-IN, CP-FLOW, CP-TARGET and CP-RESET use the frozen transaction and
consumer service history. CP-ADDR, CP-WAIT and CP-SLOT use producer
feedback and the parent MSHR identity contract. See the verification spec
for the distinction between scoped properties and inferred policies.
"""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from suites.cache.l2.testbenches.request_buffer.coverage import Feedback
from suites.cache.l2.testbenches.request_buffer.transactions import Expect, Request, UID, Window


MSHR_COUNT = 16
ALL_DEPENDENCIES = (1 << MSHR_COUNT) - 1


def _block_address(address: int) -> tuple[int, int, int]:
    """Return (slice, set, tag) for a parent byte address."""
    if not 0 <= address < (1 << (30 + 10 + 2 + 6)):
        raise ValueError("address outside the DefaultConfig byte-address space")
    block = address >> 6
    slice_id = block & 0b11
    in_slice = block >> 2
    return slice_id, in_slice & 0x3FF, in_slice >> 10


def _active_tags(row: Feedback) -> set[int]:
    if not row.valid or row.will_free:
        return set()
    return {row.req_tag, row.meta_tag} if row.need_release else {row.req_tag}


def address_conflicts(request: Request, feedback: tuple[Feedback | None, ...]) -> int:
    """Return known current same-block conflicts in producer vector order."""
    if len(feedback) != MSHR_COUNT:
        raise ValueError("feedback must have 16 positions in producer vector order")
    return sum(
        1 << entry for entry, row in enumerate(feedback)
        if row is not None and row.set == request.set and request.tag in _active_tags(row)
    )


def effective_releases(feedback: tuple[Feedback, ...]) -> int:
    """Return release events from the current input edge only (CP-WAIT)."""
    return sum(1 << entry for entry, row in enumerate(feedback) if row.valid and row.will_free)


def next_dependency_mask(
    previous: int, feedback: tuple[Feedback, ...], *, recompute_for: Request | None = None,
) -> int:
    """Compute the scoped CP-WAIT transition from a case's independent window.

    The caller must establish any recomputation window from input history.
    Its existence and timing are inferred. The observed waitMP is never a
    selector for this calculation.
    """
    if recompute_for is not None:
        return address_conflicts(recompute_for, feedback)
    return previous & ~effective_releases(feedback)


@dataclass(frozen=True)
class OrdinaryFlight:
    """Accepted ordinary CHI TXREQ with its parent ledger's allocation generation."""

    txn_id: int
    byte_address: int
    generation: int

    def location(self) -> tuple[int, int]:
        if not 0 <= self.txn_id < 4096 or self.txn_id & 0x900:
            raise ValueError("TxnID is outside the ordinary CHI slice request class")
        slice_id, entry = self.txn_id >> 9, self.txn_id & 0xFF
        if entry >= MSHR_COUNT:
            raise ValueError("ordinary CHI entry outside the MSHR vector")
        return slice_id, entry


@dataclass(frozen=True)
class DependencyExpectation:
    value: int
    known_bits: int


def dependency_expectation(
    request: Request,
    *,
    accepted_get_address: int,
    flight: OrdinaryFlight,
    active: Mapping[tuple[int, int], OrdinaryFlight],
    feedback: tuple[Feedback | None, ...],
) -> DependencyExpectation:
    """Bind the saved bit to a same-block Get and a still-active TXREQ generation.

    The parent input ledger supplies the earlier Get and current in-flight
    table. Each feedback position must be independently known to compare the
    whole vector. Use None for a position without enough evidence.
    """
    slice_id, set_index, tag = _block_address(accepted_get_address)
    location = flight.location()
    if (
        (slice_id, set_index, tag) != _block_address(flight.byte_address)
        or (request.set, request.tag) != (set_index, tag)
        or location[0] != slice_id
    ):
        raise ValueError("accepted Get, ordinary TXREQ and dependent request must share a block")
    if active.get(location) != flight:
        raise ValueError("ordinary TXREQ generation is absent or has been reused")
    required_bit = 1 << location[1]
    known_conflicts = address_conflicts(request, feedback)
    row = feedback[location[1]]
    if row is None or row.req_tag != tag or not known_conflicts & required_bit:
        raise ValueError("active ordinary CHI entry lacks matching request feedback")
    if any(row is None for row in feedback):
        return DependencyExpectation(required_bit, required_bit)
    return DependencyExpectation(known_conflicts, ALL_DEPENDENCIES)


@dataclass(frozen=True)
class EdgePlan:
    offered: UID | None
    admission: str | None
    pending: Mapping[UID, Request]
    permitted: frozenset[UID]
    new_dependencies: int


class RequestBufferModel:
    """Leaf accounting with no slot allocation, arbitration or DUT reads."""

    def __init__(self):
        self.epoch = 0
        self.generations = Counter()
        self.live: dict[UID, Request] = {}
        self.offered: dict[UID, list[tuple[int, Request]]] = {}
        self.accepted: dict[UID, Request] = {}
        self.completed: dict[UID, tuple[str, int]] = {}
        self.cancelled: set[UID] = set()
        self.dependencies: dict[UID, int] = {}
        self.in_reset = False

    def uid(self, request: Request) -> UID:
        return self.epoch, request.sourceId, self.generations[request.sourceId]

    def predict(self, window: Window, expected: Expect, *, ingress_accepted: bool) -> EdgePlan:
        """Build permitted replies from prior obligations and this input edge.

        With an unspecified ingress timing contract, ingress_accepted is an
        observed input handshake. No output observation is used here.
        """
        if window.reset:
            return EdgePlan(None, None, MappingProxyType({}), frozenset(), 0)

        request = window.request
        offered = self.uid(request) if request is not None else None
        if ingress_accepted and offered is None:
            raise AssertionError("ingress accepted without an offer")
        released = effective_releases(window.feedback)
        if any(not 0 <= lane < MSHR_COUNT or not released & (1 << lane)
               for lane in expected.release):
            raise AssertionError("planned release missing valid willFree input")

        pending = self.live.copy()
        blocked = set(expected.blocked)
        blocked.update(uid for uid, mask in self.dependencies.items() if mask)
        admission = None
        dependencies = 0
        if expected.duplicate_hint is not None:
            older = self.live.get(expected.duplicate_hint)
            if (not ingress_accepted or request.opcode != 5 or older is None
                    or (request.set, request.tag) != (older.set, older.tag)):
                raise AssertionError("missing duplicate Hint history")
        if expected.duplicate_mshr is not None:
            lane = expected.duplicate_mshr
            if not 0 <= lane < MSHR_COUNT or not ingress_accepted or request.opcode != 5:
                raise AssertionError("missing MSHR duplicate Hint history")
            row = window.feedback[lane]
            if not (row.valid and row.acq_or_prefetch
                    and (row.set, row.req_tag) == (request.set, request.tag)):
                raise AssertionError("MSHR duplicate Hint index does not identify a live match")
        if ingress_accepted:
            if expected.merge_mask:
                admission = "merge"
            elif expected.duplicate_hint is not None or expected.duplicate_mshr is not None:
                admission = "duplicate"
            else:
                admission = "ordinary"
                pending[offered] = request
                dependencies = address_conflicts(request, window.feedback)
                if dependencies:
                    blocked.add(offered)

        return EdgePlan(offered, admission, MappingProxyType(pending),
                        frozenset(pending.keys() - blocked), dependencies)

    def record(self, window: Window, plan: EdgePlan, *, cycle: int,
               transferred: UID | None) -> None:
        """Apply only checked handshakes and the scenario's reset/feedback."""
        if window.reset:
            if not self.in_reset:
                self.cancelled.update(self.live)
                self.live.clear()
                self.dependencies.clear()
                self.generations.clear()
                self.epoch += 1
            self.in_reset = True
            return
        self.in_reset = False

        uid = plan.offered
        request = window.request
        if uid is not None:
            self.offered.setdefault(uid, []).append((cycle, request))
        if plan.admission is not None:
            self.accepted[uid] = request
            self.generations[request.sourceId] += 1
            if plan.admission == "ordinary":
                self.live[uid] = request
                self.dependencies[uid] = plan.new_dependencies
            else:
                self.completed[uid] = (plan.admission, cycle)
        if transferred is not None:
            self.completed[transferred] = ("transfer", cycle)
            del self.live[transferred]
            del self.dependencies[transferred]
        for uid, previous in self.dependencies.items():
            self.dependencies[uid] = next_dependency_mask(previous, window.feedback)

    def finish(self, minimum: int = 1) -> None:
        """Check accepted and settled identities at the caller's finite deadline."""
        if len(self.accepted) < minimum:
            raise AssertionError("insufficient accepts")
        completed = self.completed.keys()
        if self.live or completed & self.cancelled or self.accepted.keys() != completed | self.cancelled:
            raise AssertionError(f"outstanding: {list(self.live)}")
