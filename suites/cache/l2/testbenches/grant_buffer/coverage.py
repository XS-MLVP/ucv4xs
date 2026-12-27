"""GrantBuffer functional coverage for monitor observations.

Each Toffee group is per test instance. The group keys follow the eight design
behavior families. Bin hits record observations. The checker owns expected
values, error attribution and the per-UID or per-event completion obligations.
"""

from collections import deque
from dataclasses import dataclass, field

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


GOAL = 100
HALF_BITS = 256
HALF_MASK = (1 << HALF_BITS) - 1
GRANT = 4
GRANT_DATA = 5
ACCESS_ACK_DATA = 1
DATA_OPCODES = (ACCESS_ACK_DATA, GRANT_DATA)
GRANT_OPCODES = (GRANT, GRANT_DATA)
SLOT_COUNT = 16
H_DEPTH = 10


def _point(name, values, description):
    return CoverPointDef(
        name, {value: Bin.values(value) for value in values},
        iff=Iff(f"present_{name}"), goal=GOAL, description=description,
    )


INGRESS = CoverGroupDef("ingress", (
    _point("route", ("d_only", "tracked_d", "h_only"),
           "CK-INGRESS | GB-INGRESS-PATHS | observed isolated leaf route"),
), goal=GOAL)

D_FIELDS = CoverGroupDef("d_fields", (
    _point("identity_source", ("main", "merge"),
           "CK-MERGE-ERROR | GB-D-MERGE-FIELDS | observed D acceptance and input origin"),
    _point("error_bits", ("clean", "corrupt", "denied_corrupt"),
           "CK-D-ERROR | GB-D-ERROR-BITS | effective denied and corrupt on actual D.fire"),
), goal=GOAL)

D_DELIVERY = CoverGroupDef("d_delivery", (
    _point("first_beat", ("valid_only", "fire"),
           "CK-D-FIRE | CK-D-FIRST-ACK | GB-D-FIRE, GB-E-FIRST | first D presentation and acceptance"),
    _point("wait", ("empty", "first_stalled"),
           "CK-WAIT-COVER | GB-D-WAIT | actual D valid/ready with FIFO context"),
    _point("fifo", ("first_fire", "concurrent_nonfull", "wrap"),
           "CK-D-FIFO | GB-D-FIFO | first D acceptance with actual ingress history"),
    _point("held_beat", ("stalled", "recovered"),
           "CK-D-HELD | GB-D-HELD-BASE | second D beat wait and actual recovery"),
    _point("half_order", ("low_high", "high_low"),
           "CK-D-HELD | CK-HELD-E | distinct input halves in observed D.fire order"),
    _point("held_e_history", ("none", "same", "other"),
           "CK-HELD-E | GB-D-HELD-E-NONE, GB-D-HELD-E-SAME, GB-D-HELD-E-OTHER | "
           "E history of a stalled beat closed by its actual recovery"),
), crosses=(
    CrossDef("half_order_x_held_e", ("half_order", "held_e_history"), goal=GOAL),
), goal=GOAL)

E_IDENTITY = CoverGroupDef("e_identity", (
    _point("ack_timing", ("complete_single", "complete_double", "first_only"),
           "CK-E-IDENTITY | CK-D-FIRST-ACK | CK-E-DIAG | GB-E-AFTER-D, GB-E-FIRST | "
           "actual E.fire paired to prior complete sink and identity; first_only is leaf candidate"),
), goal=GOAL)

TRACK_QUERY = CoverGroupDef("track_query", (
    _point("slot_transition", ("allocate", "clear", "reuse", "distinct_concurrent"),
           "CK-E-TRACK | GB-E-TRACK | public slot transitions around the work edge"),
    _point("query", ("exact_blocked", "set_only_open", "tag_only_open", "miss_open", "cleared_open"),
           "CK-B-QUERY | GB-B-QUERY | stable complete query address and actual blockB"),
), goal=GOAL)

H_EVENT = CoverGroupDef("h_event", (
    _point("flow", ("flow_through", "park", "nonfull_exchange", "drain", "empty"),
           "CK-PREFETCH | GB-H-FLOW | same-edge H handshake and observed notification history"),
), goal=GOAL)

RESOURCE = CoverGroupDef("resource", (
    *(
        _point(output, ("open", "blocked"),
               "CK-CAPACITY | GB-CAPACITY | actual stable public feedback")
        for output in ("block_a", "block_c", "block_mshr")
    ),
    *(
        _point(f"{mode}_{queue}", ("below", "equal", "above"),
               "CK-CAPACITY | GB-CAPACITY | isolated, legally reached neighbor; feedback retained by monitor")
        for mode in ("ordinary", "mshr") for queue in ("d", "e", "h")
    ),
    *(
        _point(f"stage{stage}", ("invalid", "bit0", "bit2"),
               "CK-PIPE-CLASS | GB-PIPE-CLASS | actual valid/channel with isolated stage history")
        for stage in range(1, 5)
    ),
), goal=GOAL)

RESET = CoverGroupDef("reset", (
    _point("reset_phase", ("idle_asserted", "busy_asserted", "new_d_fire", "new_h_fire"),
           "CK-RESET | GB-RESET | actual isolated reset and post-reset delivery"),
), goal=GOAL)

GROUP_DEFINITIONS = {
    "G-INGRESS": INGRESS,
    "G-D-FIELDS": D_FIELDS,
    "G-D-DELIVERY": D_DELIVERY,
    "G-E-IDENTITY": E_IDENTITY,
    "G-TRACK-QUERY": TRACK_QUERY,
    "G-H-EVENT": H_EVENT,
    "G-RESOURCE": RESOURCE,
    "G-RESET": RESET,
}


# Formal checkpoint bindings use group IDs, point names and the monitor entry.
# Scenario IDs and the lawful completion obligations are in the verification spec.
CHECKPOINT_BINDINGS = {
    "CK-INGRESS": ("G-INGRESS", ("route",), "observe_edge"),
    "CK-MERGE-ERROR": ("G-D-FIELDS", ("identity_source",), "observe_edge"),
    "CK-D-ERROR": ("G-D-FIELDS", ("error_bits",), "observe_edge"),
    "CK-D-FIRE": ("G-D-DELIVERY", ("first_beat",), "observe_edge"),
    "CK-D-FIFO": ("G-D-DELIVERY", ("fifo",), "observe_edge"),
    "CK-WAIT-COVER": ("G-D-DELIVERY", ("wait",), "observe_edge"),
    "CK-E-IDENTITY": ("G-E-IDENTITY", ("ack_timing",), "observe_edge"),
    "CK-D-FIRST-ACK": ("G-E-IDENTITY", ("ack_timing",), "observe_edge"),
    "CK-E-DIAG": ("G-E-IDENTITY", ("ack_timing",), "observe_edge"),
    "CK-D-HELD": ("G-D-DELIVERY", ("held_beat", "half_order"), "observe_edge"),
    "CK-HELD-E": ("G-D-DELIVERY", ("half_order_x_held_e",), "observe_edge"),
    "CK-E-TRACK": ("G-TRACK-QUERY", ("slot_transition",), "observe_edge"),
    "CK-B-QUERY": ("G-TRACK-QUERY", ("query",), "observe_query"),
    "CK-PREFETCH": ("G-H-EVENT", ("flow",), "observe_edge"),
    "CK-CAPACITY": ("G-RESOURCE", (
        "ordinary_d", "ordinary_e", "ordinary_h", "mshr_d", "mshr_e", "mshr_h",
        "block_a", "block_c", "block_mshr",
    ), "observe_resources"),
    "CK-PIPE-CLASS": ("G-RESOURCE", ("stage1", "stage2", "stage3", "stage4"), "observe_resources"),
    "CK-RESET": ("G-RESET", ("reset_phase",), "observe_reset/observe_edge"),
}


# These checkpoint mappings carry scope and the next evidence, with zero bin credit.
# See the counterpart scenario in the verification contract for producer and owner.
RESIDUALS = {
    "CK-INGRESS": ("GB-INGRESS-PATHS", "Nonlocal HintAck without leaf events needs production permission.",
                   "Obtain producer eligibility and prove the absence of local events across the drain window."),
    "CK-E-DIAG": ("GB-E-NEGATIVE", "Early, aliased, stale or duplicate E is outside functional coverage.",
                  "Use checker mutations with legal controls; record authorized pin diagnostics separately."),
    "CK-HELD-E": ("GB-E-FIRST-LOCAL-BINDING", "Leaf candidate early E cannot establish parent legality.",
                  "Obtain the applicable MissQueue implementation and a Slice delivery trace."),
    "CK-D-ERROR": ("GB-LEGAL-DOMAIN", "Only permitted response error combinations enter functional coverage.",
                   "Obtain the versioned MainPipe/MSHR error encoding and consumer rules."),
    "CK-B-QUERY": ("GB-B-DUPLICATE", "Multiple live grants to one address lack producer evidence.",
                   "Obtain a legal multi-grant history or a production exclusion rule."),
    "CK-WIDTH": ("GB-WIDTH", "Leaf width projection is visible; producer high-bit legality is open.",
                 "Obtain MainPipe and consumer field contracts and a legal distinct-bit sample."),
    "CK-OBSERVATION": ("GB-OBSERVATION", "D size, internal metadata and H request identity are absent.",
                       "Trace the missing fields and identities at the bound consumers."),
    "CK-CAPACITY-EQ": ("GB-CAPACITY-EQUAL", "Equality samples characterize the leaf implementation.",
                       "Obtain independent equality semantics and remaining legal neighbor histories."),
    "CK-PARENT-ADMISSION": ("GB-PARENT-ADMIT", "Leaf feedback does not observe parent acceptance.",
                            "Obtain the bound ReqArb/MainPipe budget and per-UID acceptance traces."),
    "CK-PROBE": ("GB-PROBE", "Leaf blockB is visible; actual B acceptance is outside the leaf.",
                 "Observe the bound SourceB release logic and the Probe handshake at the parent."),
    "CK-INPUT-LEGAL": ("GB-LEGAL-DOMAIN", "No coverage credit for unqualified task, pipe or E histories.",
                       "Obtain the bound encoding, concurrent budget and routing contracts."),
    "CK-CONSUMER": ("GB-CONSUMER", "Leaf sink cannot distinguish late E at the same reused sink.",
                    "Obtain end-to-end consumer, routing and old-epoch isolation traces."),
    "CK-TILELINK-SOURCE": ("GB-TILELINK-SOURCE", "Independent protocol source is missing.",
                           "Obtain the applicable TileLink text and local consumer binding."),
}


@dataclass(frozen=True)
class Identity:
    """Monitor correlation with accepted ingress and allocation generation."""

    epoch: int
    uid: int
    allocation: int


@dataclass(frozen=True)
class Ingress:
    """Actual task sampled at a budgeted ingress edge, tied to a legal source.

    The monitor attaches the transaction/slot generation from its independent
    ledger. The booleans describe eligibility of the sampled input fields.
    """

    identity: Identity
    makes_d: bool
    tracks_e: bool
    makes_h: bool
    merge: bool
    data: int

    def __post_init__(self):
        if not 0 <= self.data < (1 << (2 * HALF_BITS)):
            raise ValueError("Ingress capture needs the full 512-bit data line")
        if self.makes_h and self.makes_d:
            raise ValueError("Dual D/H routing needs producer evidence before formal sampling")


@dataclass(frozen=True)
class DBeat:
    """All public D fields, captured before the current work edge."""

    identity: Identity | None
    opcode: int
    param: int
    source: int
    sink: int
    denied: bool
    keyword: bool
    data: int
    corrupt: bool

    def __post_init__(self):
        if not 0 <= self.sink < 256 or not 0 <= self.data <= HALF_MASK:
            raise ValueError("D capture needs the full 8-bit sink and 256-bit beat")

    @property
    def response_identity(self):
        return (self.identity, self.opcode, self.param, self.source, self.sink, self.keyword)


@dataclass(frozen=True)
class Slot:
    valid: bool
    set_index: int
    tag: int

    @property
    def address(self):
        return self.set_index, self.tag


@dataclass(frozen=True)
class WorkEdge:
    """One real, non-reset rising edge with pre-edge pins and settled slot state.

    Valid D includes all public bits and the monitor's UID correlation, if
    available. An ingress record requires sampled task valid and a source-qualified
    input. An E route carries sender provenance against which the actual E valid
    and sink can be matched. Early E permission is the separately scoped leaf
    candidate from the contract, and does not represent parent-level evidence.
    Port-pressure and negative controls use a separate path or capture=False.
    """

    cycle: int
    d_valid: bool
    d_ready: bool
    d: DBeat | None
    e_valid: bool
    e_sink: int
    h_valid: bool
    h_ready: bool
    slots_before: tuple[Slot, ...]
    slots_after: tuple[Slot, ...]
    task_valid: bool
    ingress: Ingress | None = None
    e_route: Identity | None = None
    early_e_permitted: bool = False

    def __post_init__(self):
        if self.d_valid != (self.d is not None):
            raise ValueError("A valid D snapshot must carry its correlated beat")
        if not 0 <= self.e_sink < 256:
            raise ValueError("E capture needs the full 8-bit sink")
        if self.task_valid != (self.ingress is not None):
            raise ValueError("A valid ingress must carry its source-qualified sample")
        if len(self.slots_before) != SLOT_COUNT or len(self.slots_after) != SLOT_COUNT:
            raise ValueError("Work-edge capture needs all 16 grant status slots")


@dataclass
class _Delivery:
    ingress: Ingress
    first: DBeat | None = None
    first_cycle: int | None = None
    ingress_slot_changed: bool = False
    second: DBeat | None = None
    acknowledged: bool = False
    stalled: DBeat | None = None
    held_prior_ack: bool = False
    held_successor: bool = False
    held_relations: set[str] = field(default_factory=set)

    @property
    def two_beats(self):
        # Public GrantData and AccessAckData carry the two leaf halves.
        return self.first is not None and self.first.opcode in DATA_OPCODES

    @property
    def data_order(self):
        if self.second is None or not self.two_beats:
            return None
        low = self.ingress.data & HALF_MASK
        high = self.ingress.data >> HALF_BITS
        if low == high:
            return None
        observed = self.first.data, self.second.data
        if not self.first.keyword and observed == (low, high):
            return "low_high"
        if self.first.keyword and observed == (high, low):
            return "high_low"
        return None


class GrantBufferCoverage:
    """Per-test formal observations, consumed alongside independent checks.

    The monitor presents every work edge exactly once in increasing cycle order.
    The fixture starts this object after the initial reset or supplies an actual
    reset snapshot. Neither the coverage object nor the coverage report settles
    checker debts for D, E or H. Selftests instantiate with capture=False.
    """

    def __init__(self, *, capture=True):
        self.groups = {
            name: definition.instantiate(f"grant_buffer.{definition.name}", capture=capture)
            for name, definition in GROUP_DEFINITIONS.items()
        }
        self._last_cycle = -1
        self._epoch = 0
        self._deliveries = {}
        self._fifo = set()
        self._first_fires = 0
        self._h_pending = deque()
        self._seen_slots = set()
        self._allocated_slots = {}
        self._holding = None
        self._cleared_addresses = set()
        self._reset_recovery = set()

    def _sample(self, group, **values):
        runtime = self.groups[group]
        sample = {f"present_{point.name}": point.name in values
                  for point in GROUP_DEFINITIONS[group].points}
        runtime.sample(sample | values)

    def observe_edge(self, edge: WorkEdge):
        """Sample one work edge. E can use only prior actual D acceptances."""
        if edge.cycle <= self._last_cycle:
            raise ValueError("Coverage requires strictly increasing work edges")
        if edge.ingress is not None and edge.ingress.identity.epoch != self._epoch:
            raise ValueError("An ingress identity must belong to the current coverage epoch")
        self._last_cycle = edge.cycle

        # Resolve E before recording D.fire on this edge, including simultaneous first beats.
        ack = self._acknowledge(edge)
        delivery = self._deliveries.get(edge.d.identity) if edge.d_valid else None
        first_fire = edge.d_ready and delivery is not None and delivery.first is None
        self._observe_d(edge, delivery, ack)
        self._observe_slots(edge, ack)
        self._observe_h(edge, ack)

        if (first_fire and edge.ingress is not None and edge.ingress.makes_d
                and len(self._fifo) < SLOT_COUNT):
            self._sample("G-D-DELIVERY", fifo="concurrent_nonfull")
        if first_fire:
            self._fifo.discard(delivery.ingress.identity)

        if edge.ingress is not None and edge.ingress.makes_d:
            identity = edge.ingress.identity
            if identity in self._deliveries:
                raise ValueError("A coverage ingress identity must be unique within the epoch")
            self._deliveries[identity] = _Delivery(
                edge.ingress, ingress_slot_changed=self._slot_activity_seen(edge, ack)
            )
            self._fifo.add(identity)

    def _acknowledge(self, edge):
        if not edge.e_valid or edge.e_route is None:
            return None
        target = self._deliveries.get(edge.e_route)
        if target is None or target.acknowledged or not target.ingress.tracks_e or target.first is None:
            return None
        first = target.first
        if first.identity.epoch != self._epoch or target.first_cycle >= edge.cycle:
            return None
        if first.opcode not in GRANT_OPCODES or edge.e_sink != first.sink:
            return None
        if not 0 <= edge.e_sink < SLOT_COUNT or not edge.slots_before[edge.e_sink].valid:
            return None
        if self._allocated_slots.get(first.identity) != edge.e_sink:
            return None
        # Reused/ambiguous sink cannot be resolved from pins alone.
        if any(
            item is not target and item.first is not None and not item.acknowledged
            and item.ingress.tracks_e and item.first.sink == edge.e_sink
            for item in self._deliveries.values()
        ):
            return None
        if target.two_beats and target.second is None and not edge.early_e_permitted:
            return None
        timing = "complete_single"
        if target.two_beats:
            timing = "first_only" if target.second is None else "complete_double"
        target.acknowledged = True
        self._sample("G-E-IDENTITY", ack_timing=timing)
        return target

    def _observe_d(self, edge, delivery, ack):
        if not edge.d_valid and not self._fifo and not any(
            item.two_beats and item.second is None for item in self._deliveries.values()
        ):
            self._sample("G-D-DELIVERY", wait="empty")
        if self._holding is not None and (delivery is not self._holding or edge.d != self._holding.stalled):
            self._holding.held_relations.add("unstable")
        if delivery is None:
            return

        beat = edge.d
        if delivery.first is None:
            self._observe_first(edge, delivery)
        elif delivery.two_beats and delivery.second is None:
            if beat.response_identity != delivery.first.response_identity:
                return
            if edge.d_ready:
                self._observe_recovery(edge, delivery, ack)
            else:
                self._observe_hold(edge, delivery, ack)
        else:
            return
        if edge.d_ready:
            self._sample("G-D-FIELDS", identity_source="merge" if delivery.ingress.merge else "main")
            error = {
                (False, False): "clean",
                (False, True): "corrupt",
                (True, True): "denied_corrupt",
            }.get((beat.denied, beat.corrupt))
            if error is not None:
                self._sample("G-D-FIELDS", error_bits=error)

    def _observe_first(self, edge, delivery):
        if not edge.d_ready:
            self._sample("G-D-DELIVERY", first_beat="valid_only", wait="first_stalled")
            return
        delivery.first = edge.d
        delivery.first_cycle = edge.cycle
        self._first_fires += 1
        self._sample("G-D-DELIVERY", first_beat="fire", fifo="first_fire")
        if self._first_fires == SLOT_COUNT + 1:
            self._sample("G-D-DELIVERY", fifo="wrap")
        ingress = delivery.ingress
        if not ingress.makes_h:
            if (ingress.tracks_e and self._allocated_slots.get(ingress.identity) == edge.d.sink
                    and edge.slots_before[edge.d.sink].valid):
                self._sample("G-INGRESS", route="tracked_d")
            elif not ingress.tracks_e and not delivery.ingress_slot_changed:
                self._sample("G-INGRESS", route="d_only")
        if "new_d_fire" in self._reset_recovery:
            self._sample("G-RESET", reset_phase="new_d_fire")
            self._reset_recovery.remove("new_d_fire")

    def _observe_hold(self, edge, delivery, ack):
        beat = edge.d
        if delivery.stalled is None:
            delivery.stalled = beat
            delivery.held_prior_ack = delivery.acknowledged and ack is not delivery
            self._holding = delivery
        delivery.held_successor |= bool(self._fifo) or (
            edge.ingress is not None and edge.ingress.makes_d
        )
        self._sample("G-D-DELIVERY", held_beat="stalled")
        if beat != delivery.stalled:
            delivery.held_relations.add("unstable")
        if edge.e_valid:
            if ack is None:
                delivery.held_relations.add("unqualified")
            else:
                delivery.held_relations.add("same" if ack is delivery else "other")

    def _observe_recovery(self, edge, delivery, ack):
        delivery.second = edge.d
        if self._holding is delivery:
            self._holding = None
        if delivery.stalled is None or edge.d != delivery.stalled or "unstable" in delivery.held_relations:
            return
        self._sample("G-D-DELIVERY", held_beat="recovered")
        order = delivery.data_order
        if order is None:
            return
        history = delivery.held_relations
        if not history and not edge.e_valid:
            history = {"none"}
        if (delivery.held_successor and delivery.ingress.tracks_e and not delivery.held_prior_ack
                and len(history) == 1 and history <= {"none", "same", "other"}
                and (not edge.e_valid or ack is not None)):
            self._sample("G-D-DELIVERY", half_order=order, held_e_history=next(iter(history)))
        else:
            self._sample("G-D-DELIVERY", half_order=order)

    def _observe_slots(self, edge, ack):
        before = edge.slots_before
        after = edge.slots_after
        added = {index for index, slot in enumerate(after) if slot.valid and not before[index].valid}
        removed = {index for index, slot in enumerate(before) if slot.valid and not after[index].valid}
        legal_add = edge.ingress is not None and edge.ingress.tracks_e and len(added) == 1
        legal_clear = ack is not None and removed == {edge.e_sink}
        if legal_add:
            index = next(iter(added))
            self._sample("G-TRACK-QUERY", slot_transition="allocate")
            if index in self._seen_slots:
                self._sample("G-TRACK-QUERY", slot_transition="reuse")
            self._seen_slots.add(index)
            self._allocated_slots[edge.ingress.identity] = index
        if legal_clear:
            self._sample("G-TRACK-QUERY", slot_transition="clear")
            self._cleared_addresses.add(before[edge.e_sink].address)
            self._allocated_slots.pop(ack.ingress.identity, None)
            if legal_add:
                self._sample("G-TRACK-QUERY", slot_transition="distinct_concurrent")

    @staticmethod
    def _slot_activity_seen(edge, ack):
        return any(
            after.valid and (not before.valid or after.address != before.address)
            or (before.valid and not after.valid and (ack is None or index != edge.e_sink))
            for index, (before, after) in enumerate(zip(edge.slots_before, edge.slots_after, strict=True))
        )

    def _observe_h(self, edge, ack):
        ingress = edge.ingress
        ingress_h = ingress is not None and ingress.makes_h
        h_fire = edge.h_valid and edge.h_ready
        prior_count = len(self._h_pending)
        if ingress_h and edge.h_valid:
            if h_fire and not prior_count:
                self._sample("G-H-EVENT", flow="flow_through")
            elif not prior_count:
                self._sample("G-H-EVENT", flow="park")
            elif h_fire and prior_count < H_DEPTH:
                self._sample("G-H-EVENT", flow="nonfull_exchange")
        if not ingress_h and h_fire and prior_count == 1:
            self._sample("G-H-EVENT", flow="drain")
        if not ingress_h and not prior_count and not edge.h_valid:
            self._sample("G-H-EVENT", flow="empty")

        # This queue remembers ingress isolation. The H port has no UID.
        if ingress_h:
            self._h_pending.append(not self._slot_activity_seen(edge, ack))
        if h_fire and self._h_pending:
            isolated_ingress = self._h_pending.popleft()
            if isolated_ingress and not (edge.d_valid or edge.e_valid):
                self._sample("G-INGRESS", route="h_only")
            if "new_h_fire" in self._reset_recovery:
                self._sample("G-RESET", reset_phase="new_h_fire")
                self._reset_recovery.remove("new_h_fire")

    def observe_query(self, *, set_index, tag, block_b, slots):
        """Sample a stable combinational query with the corresponding live slots."""
        addresses = [slot.address for slot in slots if slot.valid]
        match = (set_index, tag)
        if block_b and match in addresses:
            self._sample("G-TRACK-QUERY", query="exact_blocked")
        if block_b or match in addresses:
            return
        if match in self._cleared_addresses:
            self._sample("G-TRACK-QUERY", query="cleared_open")
        set_hit = any(active_set == set_index for active_set, _ in addresses)
        tag_hit = any(active_tag == tag for _, active_tag in addresses)
        relation = {(True, False): "set_only_open", (False, True): "tag_only_open",
                    (False, False): "miss_open"}.get((set_hit, tag_hit))
        if relation is not None:
            self._sample("G-TRACK-QUERY", query=relation)

    def observe_resources(self, *, pipes, occupancies, block_a, block_c, block_mshr):
        """Sample stable A/C/MSHR and four independently qualified pipeline stages.

        Occupancies are reconstructed from the legal accepted task/D/E/H event
        ledger at the same phase as the actual feedback. Each pipe observation
        has actual (valid, channel[2:0]); qualification is a monitor precondition.
        """
        if len(pipes) != 4 or len(occupancies) != 3:
            raise ValueError("Resource sampling needs four stages and D/E/H occupancy")
        for valid, channel in pipes:
            if valid not in (False, True) or not 0 <= channel < 8:
                raise ValueError("Invalid pipeline pin value")
        if any(count < 0 for count in occupancies):
            raise ValueError("Invalid reconstructed occupancy")
        feedback = {"block_a": block_a, "block_c": block_c, "block_mshr": block_mshr}
        if any(value not in (0, 1) for value in feedback.values()):
            raise ValueError("Resource sampling needs all three public feedback bits")
        self._sample("G-RESOURCE", **{
            output: "blocked" if value else "open" for output, value in feedback.items()
        })
        d_pipes = sum(bool(channel & 0b101) for valid, channel in pipes if valid)
        eh_pipes = sum(bool(channel & 0b001) for valid, channel in pipes if valid)
        counts = tuple(base + pipes_count for base, pipes_count in zip(
            occupancies, (d_pipes, eh_pipes, eh_pipes), strict=True
        ))
        thresholds = {"ordinary": (16, 16, 10), "mshr": (15, 15, 9)}
        for mode, limits in thresholds.items():
            for index, queue in enumerate(("d", "e", "h")):
                if any(count >= limit for other, (count, limit) in enumerate(zip(counts, limits))
                       if other != index):
                    continue
                delta = counts[index] - limits[index]
                relation = {-1: "below", 0: "equal", 1: "above"}.get(delta)
                if relation is not None:
                    self._sample("G-RESOURCE", **{f"{mode}_{queue}": relation})

        for index, (valid, channel) in enumerate(pipes):
            if any(other_valid for other, (other_valid, _) in enumerate(pipes) if index != other):
                continue
            contribution = channel & 0b101
            if not valid and contribution in (1, 4):
                self._sample("G-RESOURCE", **{f"stage{index + 1}": "invalid"})
            elif valid and contribution in (1, 4):
                self._sample("G-RESOURCE", **{f"stage{index + 1}": "bit0" if contribution == 1 else "bit2"})

    def observe_reset(self, *, reset, isolated, d_valid, h_valid, slots, feedback):
        """Sample once per isolated assertion, settled before the next work edge."""
        if not reset or not isolated or len(slots) != SLOT_COUNT or len(feedback) != 4:
            raise ValueError("Reset coverage needs isolated assertion and all public control outputs")
        live_e = any(item.ingress.tracks_e and not item.acknowledged
                     for item in self._deliveries.values())
        held = self._holding is not None and "unstable" not in self._holding.held_relations
        idle = not (self._fifo or self._h_pending or live_e or self._holding)
        busy = bool(self._fifo and self._h_pending and live_e and held)
        if not (d_valid or h_valid or any(slot.valid for slot in slots) or any(feedback)):
            if idle:
                self._sample("G-RESET", reset_phase="idle_asserted")
            elif busy:
                self._sample("G-RESET", reset_phase="busy_asserted")
        self._epoch += 1
        self._deliveries.clear()
        self._fifo.clear()
        self._first_fires = 0
        self._h_pending.clear()
        self._seen_slots.clear()
        self._allocated_slots.clear()
        self._holding = None
        self._cleared_addresses.clear()
        self._reset_recovery = {"new_d_fire", "new_h_fire"}
