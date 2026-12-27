"""TXREQ functional coverage for the bounded leaf-level scenarios.

The clocked consumer supplies the same pre-edge snapshot used for comparison.
Stable combinational windows are supplied explicitly. Coverage records reach;
the checker separately owns expected values, comparisons and UID completion.

Consumer handoff for the seven inferred checkpoints:

* TXREQ-CK-SELECT: idle and single-source contrasts start from reset; the
  competition starts with one older MSHR item. Compare pre-edge MSHR ready
  and the old head. Verify the P, M output order and each local delivery.
* TXREQ-CK-PRESSURE: FILL14/15 and the q=10/11/12/16 histories use observed
  accepts and stalled service. Use sample_pressure on settled status changes.
  On release and contention use sample_edge with the old depth. Compare
  candidate table block and ready in both windows and verify later accepts.
* TXREQ-CK-QUEUE: use an idle, an occupied and a FILL16 history with distinct
  input identities. Cover an entrance at empty, concurrency and the full pipe
  attempt with and without service. Ordinals 16 and 32 count port handshakes
  in one epoch. Check FIFO order, all visible fields and bounded drain; a
  milestone supplies no pointer or RAM-write proof.
* TXREQ-CK-FIELDS: drive different P/M payloads, one-hot memAttr and a mixed
  queue during stall. Join by the observed output identity. Compare the
  26-field actual payload to the frozen independent input-derived dictionary
  on every valid presentation and account for each delivery.
* TXREQ-CK-ADDRESS: sample stable slice/ingress boundary contrasts at delivery.
  Cover high-bit probe values separately. On live slice changes use
  sample_slice_change between rising edges. Independently compare the full
  48-bit address and all unaffected fields, then verify one final delivery.
* TXREQ-CK-DELIVERY: on each pre-edge snapshot cover ready-only, valid-only,
  consecutive service and stalled/back-to-back histories. Compare the valid
  head under fixed configuration and close each UID only at a handshake.
* TXREQ-CK-RESET: prepare empty, one, partial and full old histories, with
  sources and status quiet. Observe both sides of a between-edge assertion.
  Compare withdrawal and no old UID reappearance, then the first fresh MSHR
  item and two quiet edges. Keep previously delivered UIDs in the local
  delivery record in the checker. RESET-CONVERGENCE has a separate history
  starting at the first released edge after 50 complete simulation reset
  cycles. Its two controls require a new MSHR UID and a quiet drain.

These histories are bounded port-level candidates from the verification
specification. Full pipe, address high bits and live slice cases are probes.
Sparse crosses are encoded as single points over the permitted cells, so
each selected conjunction keeps the default goal without requiring unrelated
Cartesian cells. A local self-check can construct TxreqCoverage(capture=False)
and inspect each group's report. The signed functional JSON later establishes
registration, hit counts and isolation from auxiliary groups.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff


def _point(name, checkpoint, bins):
    return CoverPointDef(
        name,
        {label: Bin.values(value) for label, value in bins.items()},
        iff=Iff(f"{name}_present"),
        description=checkpoint,
    )


# P/M valid bits (P is bit 1) observed before the rising edge.
SELECT = CoverGroupDef("select", (
    _point("request_valids", "TXREQ-CK-SELECT", {
        "neither": 0, "mshr_only": 1, "pipe_only": 2, "both": 3,
    }),
    # Only the discriminating cells exercised by the accepted scenarios.
    _point("request_valids_x_old_delivery", "TXREQ-CK-SELECT", {
        "neither_no_delivery": 0, "neither_with_delivery": 1,
        "mshr_only_no_delivery": 2, "pipe_only_no_delivery": 4,
        "both_with_delivery": 7,
    }),
    _point("competition", "TXREQ-CK-SELECT", {
        "blocked_mshr": 0, "held_mshr_later_accepted": 1,
    }),
    _point("competition_x_old_head", "TXREQ-CK-SELECT", {
        "empty_no_bypass": 0,
        "one_delivered": 1,
        "one_without_pipe": 2,
    }),
))

# Status pins and real block/ready, conditioned on an established local history.
PRESSURE = CoverGroupDef("pressure", (
    _point("first_slot_x_block", "TXREQ-CK-PRESSURE", {
        "valid_nonmatching_allows": 0, "invalid_blocks": 3, "matching_blocks": 5,
    }),
    _point("other_slot_x_block", "TXREQ-CK-PRESSURE", {
        "slot2_allows": 4, "slot2_blocks": 5, "slot3_allows": 6, "slot3_blocks": 7,
        "slot4_allows": 8, "slot4_blocks": 9,
    }),
    _point("other_slot_channel", "TXREQ-CK-PRESSURE", {
        "channel1": 1, "channel2": 2, "channel3": 3,
    }),
    _point("all_slots_x_history_depth_x_block", "TXREQ-CK-PRESSURE", {
        "depth10_allows": 20, "depth11_blocks": 23, "depth12_blocks": 25,
        "depth16_blocks": 33,
    }),
    _point("single_missing_slot_x_block", "TXREQ-CK-PRESSURE", {
        "depth11_slot1_allows": 2, "depth12_slot1_blocks": 19,
        "depth11_slot2_allows": 4, "depth12_slot2_blocks": 21,
        "depth11_slot3_allows": 6, "depth12_slot3_blocks": 23,
        "depth11_slot4_allows": 8, "depth12_slot4_blocks": 25,
    }),
    _point("release_and_contention", "TXREQ-CK-PRESSURE", {
        "full_mshr_wait": 0, "full_release_without_accept": 1,
        "later_mshr_accept": 2, "physical_space_with_pipe_and_block": 3,
    }),
    _point("depth14_first_x_block_ready", "TXREQ-CK-PRESSURE", {
        "invalid_allows": 1,
        "matching_blocks": 6,
    }),
    _point("held_mshr_x_admission", "TXREQ-CK-PRESSURE", {
        "return_without_service": 0,
        "second_service_window": 1,
        "third_service_edge": 2,
    }),
))

# Actual edge events, not internal FIFO pointers or write strobes.
QUEUE = CoverGroupDef("queue", (
    _point("edge_history", "TXREQ-CK-QUEUE", {
        "empty_ingress_no_bypass": 0, "nonempty_concurrent": 1,
        "nonempty_ingress_while_stalled": 2,
        "full_pipe_probe_stalled": 3, "full_pipe_probe_with_delivery": 4,
    }),
    _point("delivery_ordinal_milestone", "TXREQ-CK-QUEUE", {
        "sixteenth": 16, "thirty_second": 32,
    }),
    _point("drained_x_service_history", "TXREQ-CK-QUEUE", {
        "wrap_continuous": 0,
        "wrap_intermittent": 1,
        "full_then_seventeen": 2,
    }),
))

# Associate the actual head with the captured unique ingress identity.
# Address cells use the actual driven input history and actual valid output.
FIELDS = CoverGroupDef("fields", (
    _point("source_x_delivery", "TXREQ-CK-FIELDS", {
        "pipe_stall": 0, "pipe_delivery": 1, "mshr_stall": 2, "mshr_delivery": 3,
    }),
    _point("source_profile", "TXREQ-CK-FIELDS", {
        "pipe_14_0_1": 0, "mshr_3_2_0": 1,
    }),
    _point("source_x_memattr", "TXREQ-CK-FIELDS", {
        "pipe_zero": 0, "pipe_allocate": 8, "pipe_cacheable": 4,
        "pipe_device": 2, "pipe_ewa": 1, "mshr_zero": 16,
        "mshr_allocate": 24, "mshr_cacheable": 20, "mshr_device": 18, "mshr_ewa": 17,
    }),
    _point("fixed_source_x_observed_slice", "TXREQ-CK-ADDRESS", {
        "pipe_slice0": 0, "pipe_slice1": 1, "pipe_slice2": 2, "pipe_slice3": 3,
        "mshr_slice0": 4, "mshr_slice1": 5, "mshr_slice2": 6, "mshr_slice3": 7,
    }),
    _point("address_input_boundary", "TXREQ-CK-ADDRESS", {
        "zero": 0, "bit5": 1 << 5, "bit6": 1 << 6, "bit45": 1 << 45,
    }),
    _point("address_input_high_bits_probe", "TXREQ-CK-ADDRESS", {
        "clear": 0, "bit46": 1, "bit47": 2, "both": 3,
    }),
    _point("combinational_slice_transition", "TXREQ-CK-ADDRESS", {
        "zero_to_one": 1, "one_to_three": 7, "three_to_two": 14,
    }),
))

# Ready/valid and consecutive eligible edges. Receipt by a remote consumer is OPEN.
DELIVERY = CoverGroupDef("delivery", (
    _point("service", "TXREQ-CK-DELIVERY", {
        "ready_only": 0, "valid_only": 1, "delivery_after_stall": 2,
        "consecutive_delivery": 3, "multi_edge_stall": 4,
    }),
    _point("stall_length_at_resume", "TXREQ-CK-DELIVERY", {
        "one_edge": 1,
        "three_or_more": 3,
    }),
))

# Control observation between rising edges and first confirmed new local delivery.
RESET = CoverGroupDef("reset", (
    _point("depth_at_async_withdrawal", "TXREQ-CK-RESET", {
        "empty": 0, "one": 1, "partial": 2, "full": 16,
    }),
    _point("recovery", "TXREQ-CK-RESET", {
        "first_new_delivery": 1,
    }),
    _point("simulation_release_x_quiet_delivery", "TXREQ-CK-RESET", {
        "initial_low": 0,
        "initial_high": 1,
    }),
))

COVERAGE_DEFINITIONS = (SELECT, PRESSURE, QUEUE, FIELDS, DELIVERY, RESET)



class Source(Enum):
    PIPE = "pipe"
    MSHR = "mshr"


@dataclass(frozen=True)
class Slot:
    valid: bool
    mshr_task: bool
    channel: int

    @property
    def matches(self):
        return self.valid and self.mshr_task and bool(self.channel & 1)


@dataclass(frozen=True)
class Observation:
    """A stable all-channel snapshot, taken without advancing the DUT.

    The consumer numbers rising edges. Before-edge snapshots use the upcoming
    edge number. Observations within the same interval use the same number.
    Qualified payloads use leaf field names. Invalid ingress probe samples
    preserve driven bits separately and never identify a transaction.
    observed_depth is the monitor's separate port-event ledger depth. Pass None
    if pipe write qualification or prior history is unresolved. This is never
    a direct q reading or a substitute for the reference FIFO depth.
    """

    edge: int
    reset: bool
    pipe_valid: bool
    mshr_valid: bool
    mshr_ready: bool
    out_valid: bool
    out_ready: bool
    block: bool
    slots: tuple[Slot, Slot, Slot, Slot]
    slice_id: int
    observed_depth: int | None = None
    pipe_payload: Mapping[str, int] | None = None
    mshr_payload: Mapping[str, int] | None = None
    out_payload: Mapping[str, int] | None = None
    invalid_pipe_bits: Mapping[str, int] | None = None
    invalid_mshr_bits: Mapping[str, int] | None = None

    def __post_init__(self):
        for name in ("pipe_payload", "mshr_payload", "out_payload",
                     "invalid_pipe_bits", "invalid_mshr_bits"):
            payload = getattr(self, name)
            if payload is not None:
                object.__setattr__(self, name, MappingProxyType(dict(payload)))

    @property
    def accepts_mshr(self):
        return not self.reset and self.mshr_valid and self.mshr_ready

    @property
    def delivers(self):
        return not self.reset and self.out_valid and self.out_ready

    @property
    def mshr_txn_id(self):
        return self.mshr_payload["txnID"] if self.mshr_valid else None


@dataclass(frozen=True)
class Ingress:
    """Captured original input associated by actual visible txnID.

    MSHR records require an observed handshake. Pipe records are actual port
    attempts associated only when their distinct txnID appears at valid out.
    Use no association for an unknown, duplicated or ambiguous identity.
    slice_stable tracks actual sliceId history for this item.
    """

    source: Source
    payload: Mapping[str, int]
    slice_id: int
    slice_stable: bool

    def __post_init__(self):
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))

    def matches(self, observation):
        return (
            observation.out_valid
            and observation.out_payload["txnID"] == self.payload["txnID"]
        )


# Rows are (old depth, s2 reservation, block, delivery). All rows have
# an unchanged MSHR offer. Only the last row has ready and acceptance.
_ADMISSION_WINDOWS = (
    # return_without_service
    (
        (15, "reserved", True, False),
        (15, "returned", False, False),
    ),
    # second_service_window
    (
        (16, "returned", True, False),
        (16, "returned", True, True),
        (15, "returned", False, False),
    ),
    # third_service_edge
    (
        (16, "reserved", True, False),
        (16, "reserved", True, True),
        (15, "reserved", True, True),
        (14, "reserved", False, True),
    ),
)


class TxreqCoverage:
    """Per-execution Toffee groups, manually sampled by one Monitor consumer.

    These groups use Toffee's capture registry for reporting. The consumer
    samples them directly, with no automatic Execution trigger binding. Invoke sample_edge once using the pre-edge
    snapshot of each completed rising edge. Use the explicit other methods
    for stable combinational or asynchronous windows. The same consumer runs
    the comparisons on the original snapshots even if a bin is unclassified.
    """

    def __init__(self, *, capture=True):
        names = ("select", "pressure", "queue", "fields", "delivery", "reset")
        self._groups = {
            name: definition.instantiate(f"txreq.{name}", capture=capture)
            for name, definition in zip(names, COVERAGE_DEFINITIONS, strict=True)
        }
        self._point_names = {
            name: tuple(point.name for point in definition.points)
            for name, definition in zip(names, COVERAGE_DEFINITIONS, strict=True)
        }
        self._last_edge = None
        self._startup = []
        self._reset_history()

    @property
    def groups(self):
        """Runtime groups for local selftest reporting."""
        return tuple(self._groups.values())

    def _reset_history(self):
        self._last_delivery = False
        self._stall_edges = 0
        self._stalled_txn = None
        self._deliveries = 0
        self._accepts = 0
        self._mshr_only = True
        self._service_gap = False
        self._quiet_edges = 0
        self._full_resume = None
        self._offers = deque(maxlen=max(map(len, _ADMISSION_WINDOWS)))
        self._stall_start = None
        self._contending_txn = None
        self._released_txn = None
        self._recovery_open = False
        self._recovery_ingress = set()

    def _sample(self, group, values):
        if values:
            # A sparse conditional sample has no value for an inactive point.
            presence = {f"{name}_present": name in values for name in self._point_names[group]}
            self._groups[group].sample({**presence, **values})

    def sample_edge(self, observed: Observation, *, head: Ingress | None = None):
        """Consume the actual pre-edge snapshot of a single rising edge."""
        if self._last_edge is not None:
            if observed.edge <= self._last_edge:
                raise ValueError("TXREQ coverage requires increasing edge numbers")
            if observed.edge != self._last_edge + 1:
                raise ValueError("TXREQ coverage needs every edge to classify history")
        self._last_edge = observed.edge
        if self._startup is not None:
            if observed.reset or observed.edge != len(self._startup) + 1 or observed.edge > 5:
                self._startup = None
            else:
                self._startup.append(observed)
        if observed.reset:
            return

        previous_contender = self._contending_txn
        previous_release = self._released_txn
        self._contending_txn = None
        self._released_txn = None

        self._sample_select(observed, previous_contender)
        if previous_release is not None and (
            observed.accepts_mshr and observed.mshr_txn_id == previous_release
        ):
            self._sample("pressure", {"release_and_contention": 2})
        self._sample_pressure_edge(observed)
        self._sample_admission(observed)
        self._sample_queue(observed)
        if head is not None and head.matches(observed):
            self._sample_fields(observed, head)
        self._sample_delivery(observed)
        self._sample_recovery(observed)

    def _sample_select(self, observed, previous_contender):
        valids = 2 * int(observed.pipe_valid) + int(observed.mshr_valid)
        values = {
            "request_valids": valids,
            "request_valids_x_old_delivery": 2 * valids + int(observed.delivers),
        }
        if valids == 3 and not observed.mshr_ready and observed.observed_depth == 1:
            self._contending_txn = observed.mshr_txn_id
            values["competition"] = 0
        elif previous_contender is not None and (
            observed.accepts_mshr and observed.mshr_txn_id == previous_contender
        ):
            values["competition"] = 1
        if (
            observed.out_ready and observed.mshr_valid and not observed.block
            and not any(slot.valid for slot in observed.slots)
        ):
            depth = observed.observed_depth
            if observed.pipe_valid and not observed.mshr_ready:
                if observed.pipe_payload["txnID"] != observed.mshr_txn_id:
                    if depth == 0 and not observed.out_valid:
                        values["competition_x_old_head"] = 0
                    elif depth == 1 and observed.delivers:
                        values["competition_x_old_head"] = 1
            elif not observed.pipe_valid and observed.accepts_mshr and depth == 1 and observed.delivers:
                values["competition_x_old_head"] = 2
        self._sample("select", values)

    def sample_pressure(self, observed: Observation):
        """Sample static slot contrasts in a stable, non-edge window."""
        if (
            observed.reset or observed.pipe_valid or observed.mshr_valid
            or observed.out_ready or not observed.out_valid
        ):
            return
        depth = observed.observed_depth
        first, *others = observed.slots
        block = int(observed.block)
        values = {}
        if depth == 15 and all(not slot.valid for slot in others):
            category = 2 if first.matches else int(not first.valid)
            values["first_slot_x_block"] = 2 * category + block

        if depth == 14 and (not first.valid or first.matches) and not any(s.valid for s in others):
            values["depth14_first_x_block_ready"] = (
                4 * int(first.matches) + 2 * block + int(observed.mshr_ready)
            )

        if depth == 14 and not first.valid:
            # Identify the isolated slot even in the valid=0 contrast.
            stimulated = [
                (index, slot) for index, slot in enumerate(others, start=2)
                if slot.valid or slot.mshr_task or slot.channel
            ]
            if len(stimulated) == 1:
                index, slot = stimulated[0]
                values["other_slot_x_block"] = 2 * index + block
                if slot.valid and slot.mshr_task:
                    values["other_slot_channel"] = slot.channel

        if depth in (10, 11, 12, 16) and all(slot.matches for slot in observed.slots):
            values["all_slots_x_history_depth_x_block"] = 2 * depth + block
        if depth in (11, 12):
            missing = [
                index for index, slot in enumerate(observed.slots, start=1)
                if not slot.matches
            ]
            if len(missing) == 1 and not observed.slots[missing[0] - 1].valid:
                # Keep the q=11/q=12 controls distinct for each slot.
                values["single_missing_slot_x_block"] = (
                    16 * (depth - 11) + 2 * missing[0] + block
                )
        self._sample("pressure", values)

    def _sample_pressure_edge(self, observed):
        if (
            observed.observed_depth == 16 and observed.out_valid
            and not observed.pipe_valid and observed.mshr_valid
            and observed.block and not observed.mshr_ready
        ):
            self._sample("pressure", {"release_and_contention": int(observed.delivers)})
            if observed.delivers:
                self._released_txn = observed.mshr_txn_id
        elif (
            observed.observed_depth == 15 and observed.pipe_valid
            and observed.mshr_valid and observed.block and not observed.mshr_ready
            and not observed.out_ready
        ):
            self._sample("pressure", {"release_and_contention": 3})

    def _sample_admission(self, observed):
        """Classify the actual transition from a held offer to its handshake."""
        first, *others = observed.slots
        if (
            observed.pipe_valid or not observed.mshr_valid or not observed.out_valid
            or first.matches or any(slot.valid for slot in others)
            or observed.block == observed.mshr_ready
        ):
            self._offers.clear()
            return
        if self._offers:
            previous = self._offers[-1]
            if (previous.mshr_payload != observed.mshr_payload
                    or previous.slice_id != observed.slice_id):
                self._offers.clear()
        self._offers.append(observed)
        if not observed.accepts_mshr:
            return
        history = tuple(
            (edge.observed_depth, "returned" if edge.slots[0].valid else "reserved",
             edge.block, edge.delivers)
            for edge in self._offers
        )
        for index, window in enumerate(_ADMISSION_WINDOWS):
            if history[-len(window):] == window:
                self._sample("pressure", {"held_mshr_x_admission": index})
                if index == 2 and self._accepts == 16 and self._deliveries == 2:
                    self._full_resume = observed.edge
        self._offers.clear()

    def _sample_queue(self, observed):
        values = {}
        depth = observed.observed_depth
        if depth == 0 and observed.accepts_mshr and observed.out_ready and not observed.out_valid:
            values["edge_history"] = 0
        elif depth is not None and 0 < depth < 16 and observed.accepts_mshr:
            if observed.out_valid:
                values["edge_history"] = 1 if observed.delivers else 2
        elif depth == 16 and observed.pipe_valid and observed.out_valid:
            values["edge_history"] = 3 + int(observed.delivers)
        if observed.delivers:
            self._deliveries += 1
            values["delivery_ordinal_milestone"] = self._deliveries
        self._accepts += int(observed.accepts_mshr)
        self._mshr_only &= not observed.pipe_valid and depth is not None
        if self._deliveries and observed.out_valid and not observed.out_ready:
            self._service_gap = True
        quiet = (
            depth == 0 and not observed.out_valid and observed.out_ready
            and not observed.mshr_valid and not observed.pipe_valid
        )
        self._quiet_edges = self._quiet_edges + 1 if quiet else 0
        if self._quiet_edges == 2 and self._mshr_only and self._accepts == self._deliveries:
            if self._deliveries == 36:
                values["drained_x_service_history"] = int(self._service_gap)
            elif self._deliveries == 17 and self._full_resume == observed.edge - 16:
                # Fourteen more deliveries and two empty ready edges.
                values["drained_x_service_history"] = 2
        self._sample("queue", values)

    def _sample_fields(self, observed, head):
        source = int(head.source is Source.MSHR)
        payload = observed.out_payload
        values = {"source_x_delivery": 2 * source + int(observed.delivers)}
        profile = payload["qos"], payload["order"], payload["snpAttr"]
        if not source and profile == (14, 0, 1):
            values["source_profile"] = 0
        elif source and profile == (3, 2, 0):
            values["source_profile"] = 1

        if observed.delivers:
            mem_attr = 0
            for name in ("allocate", "cacheable", "device", "ewa"):
                mem_attr = 2 * mem_attr + payload[f"memAttr_{name}"]
            values["source_x_memattr"] = 16 * source + mem_attr
            if head.slice_stable and head.slice_id == observed.slice_id:
                visible_slice = (payload["addr"] >> 6) & 3
                values["fixed_source_x_observed_slice"] = 4 * source + visible_slice
                address = head.payload["addr"]
                values["address_input_boundary"] = address
                if observed.slice_id == 2 and address & ((1 << 46) - 1) == 0x40:
                    values["address_input_high_bits_probe"] = address >> 46
        self._sample("fields", values)

    def sample_slice_change(self, before: Observation, after: Observation):
        """Observe one changed sliceId while the same visible head is stalled."""
        if (
            before.edge == after.edge and not before.reset and not after.reset
            and before.out_valid and after.out_valid
            and not before.out_ready and not after.out_ready
            and before.slice_id != after.slice_id
            and before.out_payload["txnID"] == after.out_payload["txnID"]
        ):
            old_visible_slice = (before.out_payload["addr"] >> 6) & 3
            new_visible_slice = (after.out_payload["addr"] >> 6) & 3
            self._sample("fields", {
                "combinational_slice_transition": 4 * old_visible_slice + new_visible_slice,
            })

    def _sample_delivery(self, observed):
        values = {}
        txn_id = observed.out_payload["txnID"] if observed.out_valid else None
        if observed.out_valid and not observed.out_ready:
            if txn_id != self._stalled_txn:
                self._stall_edges = 0
                self._stall_start = observed
            self._stalled_txn = txn_id
            self._stall_edges += 1
            values["service"] = 4 if self._stall_edges >= 2 else 1
        else:
            if observed.out_ready and not observed.out_valid:
                values["service"] = 0
            elif observed.delivers and txn_id == self._stalled_txn:
                values["service"] = 2
                first = self._stall_start
                if (
                    first.observed_depth == 1 and first.accepts_mshr
                    and first.mshr_txn_id != txn_id and not first.pipe_valid
                    and observed.observed_depth == 2 and not observed.mshr_valid
                    and not observed.pipe_valid and first.slice_id == observed.slice_id
                    and first.out_payload == observed.out_payload
                ):
                    values["stall_length_at_resume"] = min(3, self._stall_edges)
            elif observed.delivers and self._last_delivery:
                values["service"] = 3
            self._stall_edges = 0
            self._stalled_txn = None
            self._stall_start = None
        self._last_delivery = observed.delivers
        self._sample("delivery", values)

    def sample_convergence(self, *, reset_levels, results, status):
        """Called once by env after checking the fifth released CycleResult.

        reset_levels contains input readbacks (clock, reset) at first eval
        and each rise, fall and release. The fixture verifies silent inputs
        and actual half ticks. No transaction data precedes the release.
        Supply the five checked results and the accepted UID's RequestStatus.
        Permission, the independent field oracle and comparison of both runs
        remain obligations of the caller.
        """
        levels = tuple(reset_levels)
        if (
            len(levels) != 151 or levels[0] not in ((0, 0), (0, 1))
            or levels[1:] != ((1, 1), (0, 1), (0, 0)) * 50
        ):
            raise ValueError("missing complete TXREQ simulation reset trace")
        if self._startup is None or len(self._startup) != 5 or len(results) != 5:
            raise ValueError("expected the first five released TXREQ edges")
        # Old async-reset histories, detached snapshots and replay cannot count.
        for saved, result in zip(self._startup, results, strict=True):
            if result.before is not saved or result.after.edge != saved.edge:
                raise ValueError("TXREQ convergence requires this session's monitored edges")
        self._startup = None

        # Old depth, M.valid, O.ready, O.valid before and after each rise.
        expected_history = (
            (0, False, False, False, False),
            (0, True, False, False, True),
            (1, False, True, True, False),
            (0, False, True, False, False),
            (0, False, True, False, False),
        )
        slice_id = results[0].before.slice_id
        for result, expected in zip(results, expected_history, strict=True):
            before, after = result.before, result.after
            if any(
                obs.reset or obs.pipe_valid or any(slot.valid for slot in obs.slots)
                or obs.slice_id != slice_id or obs.block or not obs.mshr_ready
                for obs in (before, after)
            ):
                return
            actual = (before.observed_depth, before.mshr_valid, before.out_ready,
                      before.out_valid, after.out_valid)
            if actual != expected or before.mshr_valid != after.mshr_valid:
                return
            if before.out_ready != after.out_ready or result.pipe_emitted is not None:
                return
            if before.accepts_mshr != (result.mshr_accepted is not None):
                return
            if before.delivers != (result.delivery is not None):
                return

        launch, service = results[1:3]
        uid = launch.mshr_accepted
        delivery = service.delivery
        payload = service.before.out_payload
        if (
            uid.source is Source.MSHR and delivery.uid == uid and delivery.edge == 3
            and status.offered_edge == status.accepted_edge == 2
            and status.delivered_edge == 3 and status.cancellation is None
            and status.unqualified_edge is None and status.pipe_candidate_edge is None
            and len(payload) == 26 and launch.after.out_payload == payload == delivery.payload
            and launch.before.mshr_txn_id == payload["txnID"]
            and self._accepts == self._deliveries == 1 and self._quiet_edges == 2
        ):
            self._sample("reset", {"simulation_release_x_quiet_delivery": levels[0][1]})

    def sample_reset_assert(self, before: Observation, after: Observation):
        """Observe reset assertion and propagation without a rising edge."""
        if before.reset or not after.reset or before.edge != after.edge:
            raise ValueError("expected asynchronous reset assertion in one edge interval")
        self._startup = None
        self._reset_history()
        self._recovery_open = True
        depth = before.observed_depth
        if (
            depth is not None and bool(depth) == before.out_valid
            and not before.out_ready and not after.out_ready
            and not before.pipe_valid and not before.mshr_valid
            and not after.pipe_valid and not after.mshr_valid
            and not any(slot.valid for slot in before.slots + after.slots)
            and not after.out_valid and not after.block and after.mshr_ready
        ):
            bucket = 2 if 1 < depth < 16 else depth
            self._sample("reset", {"depth_at_async_withdrawal": bucket})

    def _sample_recovery(self, observed):
        if not self._recovery_open:
            return
        if observed.delivers:
            delivered = observed.out_payload["txnID"]
            if delivered in self._recovery_ingress:
                self._sample("reset", {"recovery": 1})
            self._recovery_open = False
            self._recovery_ingress.clear()
        elif observed.accepts_mshr:
            self._recovery_ingress.add(observed.mshr_txn_id)



# Accepted specification: requirement -> all associated scenarios. The
# open dispositions explicitly carry no product bins. Each scenario keeps
# its oracle, owner and closing condition in the verification specification.
CHECKPOINT_LINKS = {
    "TXREQ-CK-SELECT": ("TXREQ-R-SELECT", (
        "TXREQ-S-SELECT-IDLE", "TXREQ-S-SELECT-PIPE",
        "TXREQ-S-SELECT-MSHR", "TXREQ-S-SELECT-BOTH",
    )),
    "TXREQ-CK-PRESSURE": ("TXREQ-R-PRESSURE", (
        "TXREQ-S-PRESSURE-FIRST", "TXREQ-S-PRESSURE-OTHER-SLOTS",
        "TXREQ-S-PRESSURE-ALL", "TXREQ-S-PRESSURE-FULL-RELEASE",
        "TXREQ-S-PRESSURE-PIPE-BLOCK",
    )),
    "TXREQ-CK-QUEUE": ("TXREQ-R-QUEUE", (
        "TXREQ-S-QUEUE-EMPTY", "TXREQ-S-QUEUE-CONCURRENT",
        "TXREQ-S-QUEUE-FULL-PIPE-PROBE", "TXREQ-S-QUEUE-WRAP",
    )),
    "TXREQ-CK-FIELDS": ("TXREQ-R-FIELDS", (
        "TXREQ-S-FIELDS-SOURCES", "TXREQ-S-FIELDS-BITS", "TXREQ-S-FIELDS-HISTORY",
    )),
    "TXREQ-CK-ADDRESS": ("TXREQ-R-ADDRESS", (
        "TXREQ-S-ADDRESS-FIXED", "TXREQ-S-ADDRESS-HIGH-PROBE", "TXREQ-S-ADDRESS-LIVE-PROBE",
    )),
    "TXREQ-CK-DELIVERY": ("TXREQ-R-DELIVERY", (
        "TXREQ-S-DELIVERY-STALL", "TXREQ-S-DELIVERY-GAPS",
    )),
    "TXREQ-CK-RESET": ("TXREQ-R-RESET", (
        "TXREQ-S-RESET-EMPTY", "TXREQ-S-RESET-OCCUPIED",
        "TXREQ-S-RESET-CONVERGENCE",
    )),
    "TXREQ-CK-OBSERVE": ("TXREQ-R-OBSERVE", (
        "TXREQ-S-OBSERVE-PAYLOAD", "TXREQ-S-OBSERVE-STORAGE",
    )),
    "TXREQ-CK-PRODUCT": ("TXREQ-R-PROTOCOL", ("TXREQ-S-PROTOCOL-LEGAL",)),
    "TXREQ-CK-SLICE": ("TXREQ-R-SLICE", ("TXREQ-S-SLICE-CONTRACT",)),
    "TXREQ-CK-ORACLE": ("TXREQ-R-ORACLE", ("TXREQ-S-ORACLE-INDEPENDENT",)),
    "TXREQ-CK-PIPE": ("TXREQ-R-PIPE", ("TXREQ-S-PIPE-PERMISSION",)),
    "TXREQ-CK-CREDIT": ("TXREQ-R-CREDIT", (
        "TXREQ-S-CREDIT-SYSTEM", "TXREQ-S-CREDIT-RESPONSE-DIRECT",
    )),
    "TXREQ-CK-RESET-CONTRACT": ("TXREQ-R-RESET-CONTRACT", (
        "TXREQ-S-RESET-WINDOW", "TXREQ-S-RESET-OUTSTANDING",
    )),
    "TXREQ-CK-VERIFY": ("TXREQ-R-VERIFY", ("TXREQ-S-VERIFY-EVIDENCE",)),
}

OPEN_CHECKPOINTS = {
    "TXREQ-CK-OBSERVE": "OPEN-OBSERVE-01: consumer fields and storage observations",
    "TXREQ-CK-PRODUCT": "OPEN-PROTOCOL-01: applicable CHI and interface contracts",
    "TXREQ-CK-SLICE": "OPEN-SLICE-01: SAM mapping and live configuration rules",
    "TXREQ-CK-ORACLE": "OPEN-ORACLE-01: independent product rules and negative controls",
    "TXREQ-CK-PIPE": "OPEN-PIPE-01: producer permission and parent-level acceptance",
    "TXREQ-CK-CREDIT": "OPEN-CREDIT-01: remote response, reclaim and credit evidence",
    "TXREQ-CK-RESET-CONTRACT": "OPEN-RESET-01: integrated reset and outstanding disposition",
    "TXREQ-CK-VERIFY": "OPEN-VERIFY-01: signed full run and actual comparisons",
}
