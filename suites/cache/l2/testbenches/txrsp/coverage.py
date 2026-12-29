"""TXRSP transaction coverage, keyed by accepted behavior and checkpoint IDs.

The monitor supplies immutable, stable observations. The checker calls the
comparison entry points only after comparing that observation. Occupancy and
ordinals come from independent input history and actual handshakes. A Pipe
offer only gets delivery credit when its identity is matched at consumption.

Use one TxrspCoverage per monitor. For a diagnostic trajectory (including its
setup and drain), construct it with diagnostic=True. Synthetic selftests use
capture=False. Neither path registers groups in the formal aggregate.
"""

from dataclasses import dataclass
from typing import Hashable

from toffee import Bin, CoverGroupDef, CoverPointDef


OUTPUT_FIELDS = frozenset((
    "qos", "tgtID", "txnID", "opcode", "respErr", "resp", "fwdState",
    "cBusy", "dbID", "pCrdType", "tagOp", "traceTag",
))


def _point(name, checkpoint, *bins):
    return CoverPointDef(
        name, {label: Bin.values(label) for label in bins}, description=checkpoint
    )


def _cross(name, checkpoint, *combinations):
    """Sparse cross: one Toffee bin per specified combination of axes."""
    return _point(name, checkpoint, *("/".join(map(str, axes)) for axes in combinations))


_WRAP_NUMBERS = (15, 16, 17, 31, 32, 33)
_EDGE_SOURCES = ("pipe", "mshr")
_EMPTY_HISTORIES = ("initial", "drained")
_EMPTY_PHASES = ("pre", "post", "consume")

COVERAGE_GROUPS = (
    CoverGroupDef("G-TXRSP-PIPE", (
        _cross("admitted_pipe", "CP-TXRSP-PIPE-ADMIT",
               (0, "none"), (13, "none"), (13, "mshr"), (13, "both"),
               (15, "mshr"), (15, "both")),
        _point("consecutive_pipe", "CP-TXRSP-PIPE-ADMIT", "matched"),
    )),
    CoverGroupDef("G-TXRSP-MSHR", (
        _point("handshake", "CP-TXRSP-MSHR-HANDSHAKE",
               "wait", "wait_on_pop", "accept"),
        _point("after_wait", "CP-TXRSP-MSHR-HANDSHAKE", "next_edge", "delivered"),
    )),
    CoverGroupDef("G-TXRSP-SELECT", (
        _point("offered_sources", "CP-TXRSP-SELECT", "none", "mshr", "pipe"),
    )),
    CoverGroupDef("G-TXRSP-FLOW", (
        _cross("ready_phase", "CP-TXRSP-THRESHOLDS",
               (14, "pre", "waiting"), (13, "post", "ready"), (13, "next", "accepted")),
    )),
    CoverGroupDef("G-TXRSP-PAYLOAD", (
        _point("pipe_fields", "CP-TXRSP-PIPE-FIELDS", "valid_vector"),
        _point("mshr_fields", "CP-TXRSP-MSHR-FIELDS", "valid_vector", "after_pipe_reuse"),
        _point("packing", "CP-TXRSP-PACKING", *_EDGE_SOURCES),
    )),
    CoverGroupDef("G-TXRSP-DELIVERY", (
        _point("valid_head", "CP-TXRSP-CONSUME", "held", "held_with_append", "consumed"),
        _point("drain", "CP-TXRSP-CONSUME", "complete"),
        _cross("invalid_ready", "CP-TXRSP-INVALID",
               *((history, ready) for history in ("initial", "drained", "reset")
                 for ready in (0, 1))),
        _point("invalid_recovery", "CP-TXRSP-INVALID", "compared_consume"),
    )),
    CoverGroupDef("G-TXRSP-STORAGE", (
        _cross("empty_first", "CP-TXRSP-EMPTY",
               *((source, history, phase) for source in _EDGE_SOURCES
                 for history in _EMPTY_HISTORIES for phase in _EMPTY_PHASES)),
        _point("full_boundary", "CP-TXRSP-FULL", "held", "old_pop", "capacity_reused"),
        _cross("concurrent", "CP-TXRSP-CONCURRENT", (1, "pipe"), (15, "pipe"), (1, "mshr")),
        _cross("wrap", "CP-TXRSP-WRAP",
               *((direction, n) for direction in ("read", "write") for n in _WRAP_NUMBERS)),
    )),
    CoverGroupDef("G-TXRSP-RESET", (
        _cross("logical_reset", "CP-TXRSP-RESET-LOGICAL",
               ("empty", "async"), ("pending", "async"), ("empty", "held"),
               ("pending", "held"), ("empty", "released"), ("pending", "released"),
               ("empty", "new_epoch"), ("pending", "new_epoch")),
    )),
)

_STATUS12_CASES = (
    "channel_selected", "channel_unselected", "tx_selected", "tx_unselected",
    "invalid", "other_bits",
)
_STATUS34_CASES = ("channel", "mshr_task", "neither", "invalid", "no_tx", "other_bits")

# Leaf-only probes. Fixed-closure expectations remain diagnostics even when
# derived from real pins and compared successfully.
DIAGNOSTIC_GROUPS = (
    CoverGroupDef("G-TXRSP-MSHR", (
        _point("withdrawal", "CP-TXRSP-MSHR-HANDSHAKE",
               "quiet_then_drained", "reoffered_then_drained"),
    )),
    CoverGroupDef("G-TXRSP-SELECT", (
        _point("offered_sources", "CP-TXRSP-SELECT", "none", "mshr", "pipe", "both"),
        _point("selection_checked", "CP-TXRSP-SELECT",
               "no_offer", "mshr_accept", "mshr_wait", "pipe_only",
               "both_room", "both_full_stall", "both_full_pop", "pipe_before_waiter"),
    )),
    CoverGroupDef("G-TXRSP-FLOW", (
        _cross("status12", "CP-TXRSP-STATUS-12",
               *((slot, case) for slot in (1, 2) for case in _STATUS12_CASES)),
        _cross("status34", "CP-TXRSP-STATUS-34",
               *((slot, case) for slot in (3, 4) for case in _STATUS34_CASES)),
        _point("hit_count", "CP-TXRSP-HIT-COUNT", "0", "1", "2", "3", "4", "4_to_3"),
        _cross("threshold_control", "CP-TXRSP-THRESHOLDS",
               *((q, h, pipe) for q, h in ((13, 0), (14, 0), (15, 0), (15, 1),
                                          (16, 0), (16, 1), (16, 2), (16, 3))
                 for pipe in (0, 1))),
        _cross("release_control", "CP-TXRSP-THRESHOLDS",
               (14, "010", 13, "100"), (16, "011", 15, "010")),
    )),
    CoverGroupDef("G-TXRSP-PAYLOAD", (
        _point("packing_constants", "CP-TXRSP-PACKING", *_EDGE_SOURCES),
        _point("pipe_projection", "CP-TXRSP-PIPE-FIELDS",
               "denied_low", "denied_high", "opcode_high_alias", "opcode_low_control"),
        _point("packing_pair", "CP-TXRSP-PACKING", "src_alias", "adjacent_control"),
    )),
    CoverGroupDef("G-TXRSP-STORAGE", (
        _point("full_pressure", "CP-TXRSP-FULL", "stall_drop", "pop_drop"),
    )),
    CoverGroupDef("G-TXRSP-RESET", (
        _point("ram_visible", "CP-TXRSP-RESET-RAM", "idle_hold", "attempt_hold"),
        _cross("flow_reset", "CP-TXRSP-FLOW-RESET",
               ("before", "011"), ("asserted", "100"), ("held", "100"),
               ("held", "000"), ("released", "100")),
    )),
)


# A Toffee group samples every point together. Inactive axes carry an
# unmatched value, so only fields present in this monitored event can hit bins.
_GROUP_POINTS = {
    definition.name: tuple(point.name for point in definition.points)
    for definition in COVERAGE_GROUPS
}
_DIAGNOSTIC_POINTS = {
    definition.name: tuple(point.name for point in definition.points)
    for definition in DIAGNOSTIC_GROUPS
}


def make_groups(*, capture=True):
    """Instantiate fresh formal definitions with Toffee's default goals."""
    return {definition.name: definition.instantiate(definition.name, capture=capture)
            for definition in COVERAGE_GROUPS}


@dataclass(frozen=True)
class Status:
    """One captured input status. Other channel bits are kept for paired controls."""

    valid: bool
    channel: int
    tx_channel: int
    mshr_task: bool

    @property
    def channel_bit(self):
        return bool(self.channel & 2)

    @property
    def tx_bit(self):
        return bool(self.tx_channel & 2)

    def qualifies(self, slot):
        """Classify applied inputs by the candidate status table (diagnostic only)."""
        if slot <= 2:
            return self.valid and (self.tx_bit if self.mshr_task else self.channel_bit)
        return self.valid and self.tx_bit and (self.channel_bit or self.mshr_task)


@dataclass(frozen=True)
class Snapshot:
    """Captured pins plus independent pre/post history.

    A monitor labels phases from clock/reset events. Use the same cycle number
    for a pre/post pair at one edge. Identities are assigned on the input side
    and attached to the actual observed valid offer; they are absent if invalid.
    """

    cycle: int
    epoch: int
    phase: str
    occupancy: int
    pipe_uid: Hashable | None
    mshr_uid: Hashable | None
    pipe_valid: bool
    mshr_valid: bool
    mshr_ready: bool
    out_valid: bool
    out_ready: bool
    block_mshr: bool = False
    block_sink_b: bool = False
    reset: bool = False
    status: tuple[Status, ...] = ()
    pipe_payload: tuple[tuple[str, int], ...] = ()
    out_payload: tuple[tuple[str, int], ...] = ()

    @property
    def normal_edge(self):
        return self.phase == "pre" and not self.reset

    @property
    def pop(self):
        return self.normal_edge and self.out_valid and self.out_ready

    @property
    def accepts_mshr(self):
        return self.normal_edge and self.mshr_valid and self.mshr_ready

    @property
    def control(self):
        return f"{int(self.mshr_ready)}{int(self.block_mshr)}{int(self.block_sink_b)}"

    @property
    def sources(self):
        if self.pipe_valid:
            return "both" if self.mshr_valid else "pipe"
        return "mshr" if self.mshr_valid else "none"

    def offered_source(self, uid):
        if uid is not None and self.pipe_valid and self.pipe_uid == uid:
            return "pipe"
        if uid is not None and self.mshr_uid == uid and self.accepts_mshr:
            return "mshr"
        return None


@dataclass(frozen=True)
class Delivery:
    """One matched checker comparison at actual consumption.

    `offer` is the earlier snapshot recorded for the same input identity.
    `compared` and `fields` come from the successful comparisons at `edge`.
    A wrong field still fails in the checker. Offer and edge ordinals are
    supplied only for distinct matched identities in the current epoch.
    """

    edge: Snapshot
    offer: Snapshot
    uid: Hashable
    compared: frozenset[str]
    fields: frozenset[str]
    write_number: int = 0
    read_number: int = 0

    @property
    def payload(self):
        return self.edge.out_payload

    @property
    def source(self):
        return self.offer.offered_source(self.uid)

    @property
    def transport_matched(self):
        return (
            self.edge.pop and self.offer.normal_edge and self.source is not None
            and self.offer.epoch == self.edge.epoch and self.offer.cycle < self.edge.cycle
            and 0 <= self.offer.occupancy < 16 and {"tgtID", "txnID", "opcode"} <= self.fields
        )

    @property
    def matched(self):
        return self.transport_matched and OUTPUT_FIELDS <= self.fields


def _bin_value(*parts):
    return "/".join(map(str, parts))


def _same_edge(pre, post):
    return pre.epoch == post.epoch and pre.cycle == post.cycle


def _matched_drain(expected, deliveries, empty_edges):
    """The post-comparison ledger supplies the ordered expected and actual drains."""
    if len(empty_edges) < 2 or tuple(expected) != tuple(item.uid for item in deliveries):
        return False
    if len(set(expected)) != len(expected) or not all(item.matched for item in deliveries):
        return False
    edges = [item.edge for item in deliveries] + list(empty_edges)
    return (
        all(edge.normal_edge and edge.epoch == edges[0].epoch for edge in edges)
        and all(left.cycle < right.cycle for left, right in zip(edges, edges[1:]))
        and all(edge.occupancy == 0 and edge.out_ready and not edge.out_valid
                and edge.sources == "none" for edge in empty_edges)
    )


class TxrspCoverage:
    """Sample monitored events from the same observation used by the checker."""

    def __init__(self, *, capture=True, diagnostic=False):
        self.groups = make_groups(capture=capture and not diagnostic)
        self.diagnostics = {
            definition.name: definition.instantiate(
                f"diagnostic.{definition.name}", capture=False
            )
            for definition in DIAGNOSTIC_GROUPS
        }

    def _sample(self, family, **values):
        name = f"G-TXRSP-{family}"
        self.groups[name].sample({point: values.get(point) for point in _GROUP_POINTS[name]})

    def _diagnose(self, family, **values):
        name = f"G-TXRSP-{family}"
        self.diagnostics[name].sample({
            point: values.get(point) for point in _DIAGNOSTIC_POINTS[name]
        })

    def sample_edge(self, edge, *, compared=frozenset(), fields=frozenset(),
                    empty_history=None):
        """Sample after the monitored normal edge. Compared IDs are checker receipts."""
        if not edge.normal_edge:
            return

        if edge.sources == "both" or (edge.pipe_valid and edge.occupancy == 16):
            self._diagnose("SELECT", offered_sources=edge.sources)
            return
        self._sample("SELECT", offered_sources=edge.sources)
        if edge.mshr_valid:
            event = "accept" if edge.accepts_mshr else "wait_on_pop" if edge.pop else "wait"
            self._sample("MSHR", handshake=event)

        if ("CP-TXRSP-CONSUME" in compared and OUTPUT_FIELDS <= fields
                and edge.out_valid and not edge.out_ready):
            self._sample("DELIVERY", valid_head="held")
        if ("CP-TXRSP-INVALID" in compared and edge.occupancy == 0 and not edge.out_valid
                and edge.sources == "none" and empty_history in ("initial", "drained", "reset")):
            self._sample("DELIVERY", invalid_ready=_bin_value(empty_history, int(edge.out_ready)))
        if "CP-TXRSP-FULL" in compared and edge.occupancy == 16 and edge.out_valid:
            self._sample("STORAGE", full_boundary="old_pop" if edge.pop else "held")

    def sample_wait_recovery(self, wait, release, post, next_edge, *, compared, delivery=None):
        """A stalled identity survives the pop and accepts on the next edge."""
        if (
            "CP-TXRSP-MSHR-HANDSHAKE" not in compared or not wait.normal_edge
            or not release.pop or wait.out_ready or wait.mshr_ready or release.mshr_ready
            or wait.sources != "mshr" or release.sources != "mshr"
            or next_edge.sources != "mshr" or not next_edge.accepts_mshr
            or wait.mshr_uid is None or wait.mshr_uid != release.mshr_uid or wait.mshr_uid != next_edge.mshr_uid
            or wait.epoch != release.epoch or wait.cycle >= release.cycle
            or post.reset or post.phase != "post" or not _same_edge(release, post)
            or next_edge.epoch != post.epoch or next_edge.cycle != post.cycle + 1
            or not post.mshr_ready or not post.mshr_valid or post.mshr_uid != release.mshr_uid
            or (wait.occupancy, release.occupancy, post.occupancy, next_edge.occupancy)
               != (14, 14, 13, 13)
        ):
            return
        self._sample("MSHR", after_wait="next_edge")
        if (delivery is not None and delivery.transport_matched and delivery.offer == next_edge
                and delivery.uid == next_edge.mshr_uid
                and "CP-TXRSP-MSHR-HANDSHAKE" in delivery.compared):
            self._sample("MSHR", after_wait="delivered")
        if "CP-TXRSP-THRESHOLDS" in compared:
            for phase, observation, event in (
                ("pre", release, "waiting"), ("post", post, "ready"),
                ("next", next_edge, "accepted"),
            ):
                self._sample("FLOW", ready_phase=_bin_value(observation.occupancy, phase, event))

    def sample_first_head(self, offer, post, uid, *, compared, fields, empty_history):
        """Compare no pre-edge consume and the valid new head in the stable post phase."""
        source = offer.offered_source(uid)
        if (
            "CP-TXRSP-EMPTY" not in compared or OUTPUT_FIELDS - fields
            or source is None or offer.sources != source or offer.occupancy != 0
            or not offer.normal_edge or not offer.out_ready or offer.out_valid
            or not _same_edge(offer, post) or post.reset or post.phase != "post"
            or not post.out_valid or post.occupancy != 1 or empty_history not in _EMPTY_HISTORIES
        ):
            return
        for phase in ("pre", "post"):
            self._sample("STORAGE", empty_first=_bin_value(source, empty_history, phase))

    def sample_pipe_admission(self, delivery, *, previous_pipe=None):
        """Credit Pipe admission after comparing the delivered opcode and identity."""
        offer = delivery.offer
        if (not delivery.transport_matched or offer.sources != "pipe"
                or "CP-TXRSP-PIPE-ADMIT" not in delivery.compared):
            return
        if not offer.out_ready:
            blocks = {(False, False): "none", (True, False): "mshr", (True, True): "both"}
            mode = blocks.get((offer.block_mshr, offer.block_sink_b))
            cross = (offer.occupancy, mode)
            if cross in ((0, "none"), (13, "none"), (13, "mshr"), (13, "both"),
                         (15, "mshr"), (15, "both")):
                self._sample("PIPE", admitted_pipe=_bin_value(*cross))
        if (previous_pipe is not None and previous_pipe.transport_matched
                and "CP-TXRSP-PIPE-ADMIT" in previous_pipe.compared
                and previous_pipe.offer.sources == "pipe" and previous_pipe.uid != delivery.uid
                and previous_pipe.offer.epoch == offer.epoch
                and previous_pipe.offer.cycle + 1 == offer.cycle):
            self._sample("PIPE", consecutive_pipe="matched")

    def sample_paired_fifo(self, fifo):
        """Publish only queue invariants after validating the entire closed trace."""
        receipts = fifo.finish()
        wraps = len(receipts) >= max(_WRAP_NUMBERS)
        retired = {}
        events = []
        for number, receipt in enumerate(receipts, 1):
            done = receipt.completion
            assert number == receipt.write_number == receipt.read_number
            offer = done.accepted.edge.coverage_snapshot(
                Snapshot, Status, occupancy=receipt.offer_q,
            )
            edge = done.edge.coverage_snapshot(
                Snapshot, Status, occupancy=receipt.consume_q,
            )
            old = retired.get((offer.epoch, offer.cycle))
            checks = set()
            if offer.pop:
                assert old is not None and old.edge == offer and old.uid != done.uid
                checks.add("CP-TXRSP-CONCURRENT")
            if wraps:
                checks.add("CP-TXRSP-WRAP")
            delivery = Delivery(
                edge, offer, done.uid, frozenset(checks), receipt.compared_fields,
                receipt.write_number, receipt.read_number,
            )
            assert delivery.matched, "incomplete transport comparison"
            assert delivery.source == offer.sources == done.accepted.source
            assert (edge.epoch, edge.cycle) not in retired
            retired[edge.epoch, edge.cycle] = delivery
            if checks:
                events.append((delivery, old))
        for delivery, old in events:
            self.sample_consumption(delivery, old_head=old)

    def sample_consumption(self, delivery, *, previous_pipe=None, old_head=None,
                           hold_fields=frozenset(), full_pop=None, empty_history=None,
                           last_in_slot=None, after_invalid=None):
        """Sample a checked delivery and its monitored history.

        Payload, storage and hold bins require the full response comparison.
        The old head is the actual simultaneous consumption at the offer edge.
        `hold_fields` records the comparison on that stalled offer snapshot.
        """
        self.sample_pipe_admission(delivery, previous_pipe=previous_pipe)
        if not delivery.matched or delivery.offer.sources != delivery.source:
            return
        edge, offer, source = delivery.edge, delivery.offer, delivery.source
        checked = delivery.compared
        if source == "pipe" and "CP-TXRSP-PIPE-FIELDS" in checked:
            self._sample("PAYLOAD", pipe_fields="valid_vector")
            denied = dict(offer.pipe_payload).get("denied")
            if denied in (0, 1):
                self._diagnose("PAYLOAD", pipe_projection="denied_high" if denied else "denied_low")
        if source == "mshr" and "CP-TXRSP-MSHR-FIELDS" in checked:
            self._sample("PAYLOAD", mshr_fields="valid_vector")
            if (last_in_slot is not None and last_in_slot.matched and last_in_slot.source == "pipe"
                    and last_in_slot.offer.epoch == offer.epoch and last_in_slot.write_number > 0
                    and last_in_slot.write_number + 16 == delivery.write_number
                    and all(dict(last_in_slot.payload).get(field, 0) for field in (
                        "respErr", "resp", "fwdState", "dbID", "pCrdType"
                    ))):
                self._sample("PAYLOAD", mshr_fields="after_pipe_reuse")
        if "CP-TXRSP-PACKING" in checked:
            self._sample("PAYLOAD", packing=source)
            actual = dict(edge.out_payload)
            if all(actual.get(field) == 0 for field in ("qos", "cBusy", "tagOp")):
                self._diagnose("PAYLOAD", packing_constants=source)

        if "CP-TXRSP-CONSUME" in checked:
            self._sample("DELIVERY", valid_head="consumed")
            if offer.out_valid and not offer.out_ready and OUTPUT_FIELDS <= hold_fields:
                self._sample("DELIVERY", valid_head="held_with_append")
        if ("CP-TXRSP-INVALID" in checked and after_invalid is not None
                and after_invalid.normal_edge and not after_invalid.out_valid
                and after_invalid.occupancy == 0 and after_invalid.epoch == offer.epoch
                and after_invalid.cycle < offer.cycle):
            self._sample("DELIVERY", invalid_recovery="compared_consume")
        if ("CP-TXRSP-EMPTY" in checked and offer.occupancy == 0 and offer.out_ready
                and not offer.out_valid and edge.cycle == offer.cycle + 1
                and empty_history in _EMPTY_HISTORIES):
            self._sample("STORAGE", empty_first=_bin_value(source, empty_history, "consume"))
        if (source == "pipe" and "CP-TXRSP-FULL" in checked
                and full_pop is not None and full_pop.pop
                and full_pop.occupancy == 16 and full_pop.epoch == offer.epoch
                and full_pop.cycle + 1 == offer.cycle and offer.occupancy == 15):
            self._sample("STORAGE", full_boundary="capacity_reused")
        if ("CP-TXRSP-CONCURRENT" in checked and old_head is not None and old_head.matched
                and old_head.edge == offer and old_head.uid != delivery.uid
                and (offer.occupancy, source) in ((1, "pipe"), (15, "pipe"), (1, "mshr"))):
            self._sample("STORAGE", concurrent=_bin_value(offer.occupancy, source))
        if "CP-TXRSP-WRAP" in checked:
            for direction, number in (("write", delivery.write_number), ("read", delivery.read_number)):
                if number in _WRAP_NUMBERS:
                    self._sample("STORAGE", wrap=_bin_value(direction, number))

    def sample_drain(self, expected, deliveries, empty_edges, *, compared):
        """The checker has closed the bounded ledger and found two empty edges."""
        if "CP-TXRSP-CONSUME" not in compared or not deliveries:
            return
        if not _matched_drain(expected, deliveries, empty_edges):
            return
        drain_edges = [item.edge for item in deliveries] + list(empty_edges)
        if (all(edge.sources == "none" for edge in drain_edges)
                and all(left.cycle + 1 == right.cycle
                        for left, right in zip(drain_edges, drain_edges[1:]))):
            self._sample("DELIVERY", drain="complete")

    def sample_selection(self, edge, expected, deliveries, empty_edges, *, compared,
                         waiting_delivery=None):
        """Local leaf diagnostic after the queue has drained and forbidden UIDs were checked."""
        if (not edge.normal_edge or "CP-TXRSP-SELECT" not in compared
                or not _matched_drain(expected, deliveries, empty_edges)
                or empty_edges[0].epoch != edge.epoch or empty_edges[0].cycle <= edge.cycle):
            return
        by_uid = {item.uid: item for item in deliveries}
        pipe = by_uid.get(edge.pipe_uid)
        mshr = by_uid.get(edge.mshr_uid)
        pipe_here = pipe is not None and pipe.offer == edge
        mshr_here = mshr is not None and mshr.offer == edge
        if edge.sources == "none":
            case = "no_offer"
        elif edge.sources == "mshr":
            if edge.accepts_mshr and mshr_here:
                case = "mshr_accept"
            elif not edge.accepts_mshr and not mshr_here:
                case = "mshr_wait"
            else:
                return
        elif edge.sources == "pipe" and edge.occupancy < 16 and pipe_here:
            case = "pipe_only"
        elif edge.sources == "both" and not edge.accepts_mshr and not mshr_here:
            if edge.occupancy < 16 and pipe_here:
                case = "both_room"
            elif edge.occupancy == 16 and edge.out_valid and not pipe_here and pipe is None:
                case = "both_full_pop" if edge.pop else "both_full_stall"
            else:
                return
        else:
            return
        self._diagnose("SELECT", offered_sources=edge.sources, selection_checked=case)
        if (pipe_here and waiting_delivery is not None and waiting_delivery.matched
                and waiting_delivery.source == "mshr" and waiting_delivery.offer.epoch == edge.epoch
                and waiting_delivery.uid == edge.mshr_uid and waiting_delivery.offer.cycle > edge.cycle
                and pipe.edge.cycle < waiting_delivery.edge.cycle
                and by_uid.get(waiting_delivery.uid) == waiting_delivery):
            self._diagnose("SELECT", selection_checked="pipe_before_waiter")

    def sample_full_rejection(self, full, expected, deliveries, empty_edges, *, compared):
        """A full Pipe offer is checked by its absence from a complete delivery ledger."""
        if ("CP-TXRSP-FULL" in compared and full.normal_edge and full.occupancy == 16
                and full.out_valid and full.pipe_valid and full.pipe_uid is not None
                and _matched_drain(expected, deliveries, empty_edges)
                and empty_edges[0].epoch == full.epoch and empty_edges[0].cycle > full.cycle
                and full.pipe_uid not in expected):
            self._diagnose("STORAGE", full_pressure="pop_drop" if full.pop else "stall_drop")

    def sample_withdrawal(self, wait, quiet, expected, deliveries, empty_edges, *, compared):
        """Observe the quiet ready-high edge and close the waiter UID's final fate."""
        if ("CP-TXRSP-MSHR-HANDSHAKE" not in compared or not wait.normal_edge
                or not _matched_drain(expected, deliveries, empty_edges)
                or wait.sources != "mshr" or wait.mshr_ready or wait.mshr_uid is None
                or not quiet.normal_edge or quiet.sources != "none" or not quiet.mshr_ready
                or wait.epoch != quiet.epoch or quiet.epoch != empty_edges[0].epoch
                or wait.cycle >= quiet.cycle
                or quiet.cycle >= empty_edges[0].cycle):
            return
        matching = next((item for item in deliveries if item.uid == wait.mshr_uid), None)
        if matching is None:
            self._diagnose("MSHR", withdrawal="quiet_then_drained")
        elif matching.source == "mshr" and matching.offer.cycle > quiet.cycle:
            self._diagnose("MSHR", withdrawal="reoffered_then_drained")

    def sample_flow_probe(self, snapshot, *, compared, previous=None):
        """Sample local combinational controls after a stable comparison.

        Status bins are applied-input classes distinguished by actual compared
        control outputs. Only single-status perturbations at Q13 enter the
        slot crosses. Count classes are derived from driving bits, without
        asserting that a native internal counter was observed.
        """
        if (snapshot.phase != "between" or snapshot.reset or snapshot.out_ready
                or snapshot.mshr_valid or len(snapshot.status) != 4):
            return
        occupancy = snapshot.occupancy
        hits = sum(status.qualifies(i) for i, status in enumerate(snapshot.status, 1))
        if ("CP-TXRSP-THRESHOLDS" in compared
                and (occupancy, hits) in ((13, 0), (14, 0), (15, 0), (15, 1),
                                          (16, 0), (16, 1), (16, 2), (16, 3))):
            self._diagnose("FLOW", threshold_control=_bin_value(
                occupancy, hits, int(snapshot.pipe_valid)
            ))
        if occupancy != 13 or snapshot.pipe_valid:
            return
        paired = (previous is not None and previous.phase == "between" and _same_edge(previous, snapshot)
                  and not previous.reset and previous.sources == "none" and not previous.out_ready
                  and previous.occupancy == occupancy and len(previous.status) == 4)
        if "CP-TXRSP-HIT-COUNT" in compared:
            self._diagnose("FLOW", hit_count=str(hits))
            if (hits == 3 and paired
                    and all(status.qualifies(i) for i, status in enumerate(previous.status, 1))):
                self._diagnose("FLOW", hit_count="4_to_3")

        idle = Status(False, 0, 0, False)
        for index, status in enumerate(snapshot.status):
            if status == idle or any(other != idle for i, other in enumerate(snapshot.status) if i != index):
                continue
            slot = index + 1
            other_bits = False
            if paired:
                old = previous.status[index]
                other_bits = (
                    previous.control == snapshot.control and old != status
                    and previous.status[:index] == snapshot.status[:index]
                    and previous.status[index + 1:] == snapshot.status[index + 1:]
                    and (old.valid, old.channel_bit, old.tx_bit, old.mshr_task)
                        == (status.valid, status.channel_bit, status.tx_bit, status.mshr_task)
                )
            if slot <= 2 and "CP-TXRSP-STATUS-12" in compared:
                case = None
                if not status.valid:
                    case = "invalid"
                elif status.channel_bit != status.tx_bit:
                    selected = status.tx_bit if status.mshr_task else status.channel_bit
                    axis = "tx" if status.mshr_task else "channel"
                    case = f"{axis}_{'selected' if selected else 'unselected'}"
                if case is not None:
                    self._diagnose("FLOW", status12=_bin_value(slot, case))
                if other_bits:
                    self._diagnose("FLOW", status12=_bin_value(slot, "other_bits"))
            if slot >= 3 and "CP-TXRSP-STATUS-34" in compared:
                case = None
                if not status.valid:
                    case = "invalid"
                elif not status.tx_bit and (status.channel_bit or status.mshr_task):
                    case = "no_tx"
                elif status.tx_bit and not (status.channel_bit and status.mshr_task):
                    case = "channel" if status.channel_bit else "mshr_task" if status.mshr_task else "neither"
                if case is not None:
                    self._diagnose("FLOW", status34=_bin_value(slot, case))
                if other_bits:
                    self._diagnose("FLOW", status34=_bin_value(slot, "other_bits"))

    def sample_flow_release(self, pre, post, *, compared):
        """Read the control pair around an actual dequeue with no ingress acceptance."""
        if ("CP-TXRSP-THRESHOLDS" in compared and pre.pop and not pre.pipe_valid
                and not pre.accepts_mshr and _same_edge(pre, post)
                and post.phase == "post" and not post.reset
                and (pre.occupancy, pre.control, post.occupancy, post.control) in (
                    (14, "010", 13, "100"), (16, "011", 15, "010")
                )):
            self._diagnose("FLOW", release_control=_bin_value(
                pre.occupancy, pre.control, post.occupancy, post.control
            ))

    def sample_payload_pair(self, left, right):
        """Record a compared two-trajectory differential with observed input/output words."""
        if (not left.matched or not right.matched or left.source != "pipe" or right.source != "pipe"
                or left.offer == right.offer):
            return
        left_in, right_in = dict(left.offer.pipe_payload), dict(right.offer.pipe_payload)
        left_out, right_out = dict(left.payload), dict(right.payload)
        if (set(left_in) != set(right_in) or not OUTPUT_FIELDS <= left_out.keys()
                or not OUTPUT_FIELDS <= right_out.keys()):
            return
        in_diff = {key for key in left_in if left_in[key] != right_in[key]}
        out_diff = {key for key in OUTPUT_FIELDS if left_out[key] != right_out[key]}
        if in_diff == {"chiOpcode"} and all("CP-TXRSP-PIPE-FIELDS" in item.compared for item in (left, right)):
            mask = left_in["chiOpcode"] ^ right_in["chiOpcode"]
            if mask & 0x60 and not (mask & 0x1f) and not out_diff:
                self._diagnose("PAYLOAD", pipe_projection="opcode_high_alias")
            elif mask in (1, 2, 4, 8, 16) and out_diff == {"opcode"}:
                self._diagnose("PAYLOAD", pipe_projection="opcode_low_control")
        if all("CP-TXRSP-PACKING" in item.compared for item in (left, right)):
            if in_diff == {"srcID"} and not out_diff:
                self._diagnose("PAYLOAD", packing_pair="src_alias")
            elif len(in_diff) == 1 and in_diff == out_diff and in_diff <= {"tgtID", "txnID"}:
                field = next(iter(in_diff))
                mask = left_in[field] ^ right_in[field]
                if mask > 0 and mask & (mask - 1) == 0:
                    self._diagnose("PAYLOAD", packing_pair="adjacent_control")

    def sample_reset_phase(self, before, observation, *, compared):
        """Use the last stable pre-assertion observation for this reset epoch."""
        changed_epoch = observation.epoch == before.epoch + 1
        no_clock = observation.cycle == before.cycle
        if before.phase != "before" or before.reset or before.sources != "none" or before.out_ready:
            return
        if "CP-TXRSP-RESET-LOGICAL" in compared and changed_epoch and not observation.out_valid:
            history = "pending" if before.out_valid and before.occupancy > 0 else "empty"
            if observation.phase == "asserted" and observation.reset and no_clock:
                self._sample("RESET", logical_reset=_bin_value(history, "async"))
            elif (observation.phase == "held" and observation.reset
                  and observation.cycle > before.cycle and observation.sources == "none"):
                self._sample("RESET", logical_reset=_bin_value(history, "held"))
            elif (observation.phase == "released" and not observation.reset
                  and observation.cycle > before.cycle and observation.sources == "none"):
                self._sample("RESET", logical_reset=_bin_value(history, "released"))
        if "CP-TXRSP-FLOW-RESET" in compared and before.occupancy == 16:
            state = (observation.phase, observation.control)
            if observation == before and state == ("before", "011"):
                self._diagnose("RESET", flow_reset=_bin_value(*state))
            elif (changed_epoch and not observation.out_ready and not observation.mshr_valid
                  and ((observation.reset and state in (
                      ("asserted", "100"), ("held", "100"), ("held", "000")
                  )) or (not observation.reset and state == ("released", "100")))):
                self._diagnose("RESET", flow_reset=_bin_value(*state))

    def sample_reset_drain(self, before, released, expected, deliveries, empty_edges,
                           *, compared, held_pre=None, held_post=None):
        """Close the leaf-visible new epoch and the optional isolated RAM probe."""
        if (before.phase != "before" or before.reset or released.phase != "released"
                or released.reset or released.out_valid or released.epoch != before.epoch + 1
                or not deliveries or not _matched_drain(expected, deliveries, empty_edges)
                or any(item.offer.epoch != released.epoch or item.offer.cycle <= released.cycle
                       for item in deliveries)):
            return
        if "CP-TXRSP-RESET-LOGICAL" in compared:
            history = "pending" if before.out_valid and before.occupancy > 0 else "empty"
            self._sample("RESET", logical_reset=_bin_value(history, "new_epoch"))
        if ("CP-TXRSP-RESET-RAM" in compared and held_pre is not None and held_post is not None
                and held_pre.phase == "pre" and held_post.phase == "post"
                and held_pre.reset and held_post.reset and _same_edge(held_pre, held_post)
                and before.cycle < held_pre.cycle < released.cycle and held_pre.epoch == released.epoch
                and not held_pre.out_valid and not held_post.out_valid
                and not held_pre.mshr_valid and not held_post.mshr_valid
                and (not held_pre.pipe_valid
                     or (held_pre.pipe_uid is not None and held_pre.pipe_uid not in expected))):
            self._diagnose("RESET", ram_visible="attempt_hold" if held_pre.pipe_valid else "idle_hold")

# Traceability to the scenario index in docs/spec/verification/txrsp.md.
# Each entry is an (accepted checkpoint, disposition, coverage routes or
# external dependency) tuple. No sampling method consumes this table.
SCENARIO_COVERAGE = {
    "SC-TXRSP-PIPE-CAPACITY": (
        "CP-TXRSP-PIPE-ADMIT", "active",
        "PIPE.admitted_pipe, PIPE.consecutive_pipe",
    ),
    "SC-TXRSP-MSHR-WAIT-NEXT": (
        "CP-TXRSP-MSHR-HANDSHAKE", "active",
        "MSHR.handshake, MSHR.after_wait, FLOW.ready_phase",
    ),
    "SC-TXRSP-MSHR-WITHDRAW": (
        "CP-TXRSP-MSHR-HANDSHAKE", "active",
        "diagnostic.MSHR.withdrawal",
    ),
    "SC-TXRSP-SELECT-LEAF": (
        "CP-TXRSP-SELECT", "active",
        "SELECT.offered_sources, diagnostic.SELECT.offered_sources, diagnostic.SELECT.selection_checked",
    ),
    "SC-TXRSP-SELECT-RULE": (
        "CP-TXRSP-SELECT", "deferred",
        "OPEN-PARENT-01: Slice production permission and arbitration",
    ),
    "SC-TXRSP-FLOW-STATUS-12": (
        "CP-TXRSP-STATUS-12", "active",
        "diagnostic.FLOW.status12",
    ),
    "SC-TXRSP-FLOW-STATUS-34": (
        "CP-TXRSP-STATUS-34", "active",
        "diagnostic.FLOW.status34",
    ),
    "SC-TXRSP-FLOW-ENCODING-12": (
        "CP-TXRSP-STATUS-12", "deferred",
        "OPEN-PARENT-01: RequestArb/MainPipe encoding and history",
    ),
    "SC-TXRSP-FLOW-ENCODING-34": (
        "CP-TXRSP-STATUS-34", "deferred",
        "OPEN-PARENT-01: MainPipe stage encoding and history",
    ),
    "SC-TXRSP-FLOW-COUNT-LEAF": (
        "CP-TXRSP-HIT-COUNT", "active",
        "diagnostic.FLOW.hit_count",
    ),
    "SC-TXRSP-FLOW-COUNT-RULE": (
        "CP-TXRSP-HIT-COUNT", "deferred",
        "OPEN-PARENT-01: four-hit reachability and count precision",
    ),
    "SC-TXRSP-FLOW-LIMIT-LEAF": (
        "CP-TXRSP-THRESHOLDS", "active",
        "FLOW.ready_phase, diagnostic.FLOW.threshold_control, diagnostic.FLOW.release_control",
    ),
    "SC-TXRSP-FLOW-LIMIT-RULE": (
        "CP-TXRSP-THRESHOLDS", "deferred",
        "OPEN-PARENT-01: resource thresholds and RequestArb consumption",
    ),
    "SC-TXRSP-PIPE-FIELDS": (
        "CP-TXRSP-PIPE-FIELDS", "active",
        "PAYLOAD.pipe_fields, diagnostic.PAYLOAD.pipe_projection",
    ),
    "SC-TXRSP-MSHR-FIELDS": (
        "CP-TXRSP-MSHR-FIELDS", "active",
        "PAYLOAD.mshr_fields",
    ),
    "SC-TXRSP-PACKING-LEAF": (
        "CP-TXRSP-PACKING", "active",
        "PAYLOAD.packing, diagnostic.PAYLOAD.packing_constants, diagnostic.PAYLOAD.packing_pair",
    ),
    "SC-TXRSP-DELIVERY-HOLD-DRAIN": (
        "CP-TXRSP-CONSUME", "active",
        "DELIVERY.valid_head, DELIVERY.drain",
    ),
    "SC-TXRSP-INVALID-LEAF": (
        "CP-TXRSP-INVALID", "active",
        "DELIVERY.invalid_ready, DELIVERY.invalid_recovery",
    ),
    "SC-TXRSP-EMPTY-FIRST": (
        "CP-TXRSP-EMPTY", "active",
        "STORAGE.empty_first",
    ),
    "SC-TXRSP-FULL-HISTORY": (
        "CP-TXRSP-FULL", "active",
        "STORAGE.full_boundary, diagnostic.STORAGE.full_pressure",
    ),
    "SC-TXRSP-CONCURRENT-OLD-NEW": (
        "CP-TXRSP-CONCURRENT", "active",
        "STORAGE.concurrent",
    ),
    "SC-TXRSP-WRAP-AGE": (
        "CP-TXRSP-WRAP", "active",
        "STORAGE.wrap",
    ),
    "SC-TXRSP-RESET-ASYNC-EPOCH": (
        "CP-TXRSP-RESET-LOGICAL", "active",
        "RESET.logical_reset",
    ),
    "SC-TXRSP-RESET-RAM-VISIBLE": (
        "CP-TXRSP-RESET-RAM", "active",
        "diagnostic.RESET.ram_visible",
    ),
    "SC-TXRSP-RESET-RAM-INTERNAL": (
        "CP-TXRSP-RESET-RAM", "deferred",
        "Need directly observable RAM write enable, address and data",
    ),
    "SC-TXRSP-RESET-FLOW-COMB": (
        "CP-TXRSP-FLOW-RESET", "active",
        "diagnostic.RESET.flow_reset",
    ),
    "SC-TXRSP-OPEN-CHI-FIELDS": (
        "CP-TXRSP-OPEN-CHI", "deferred",
        "OPEN-CHI-01: applicable CHI encoding and independent field rules",
    ),
    "SC-TXRSP-CHI-LINK-DELIVERY": (
        "CP-TXRSP-OPEN-CHI", "out-of-domain",
        "OPEN-CHI-01: link identity and credits owned by integration",
    ),
    "SC-TXRSP-OPEN-PARENT-PRODUCTION": (
        "CP-TXRSP-OPEN-PARENT", "deferred",
        "OPEN-PARENT-01: fixed parent traces, authorization and obligations",
    ),
    "SC-TXRSP-OPEN-GEN-MAPPING": (
        "CP-TXRSP-OPEN-GEN", "deferred",
        "OPEN-GEN-01: source generation and shared-output consumption",
    ),
    "SC-TXRSP-OPEN-RESET-SYSTEM": (
        "CP-TXRSP-OPEN-RESET", "deferred",
        "OPEN-RESET-01: reset masking, cancellation and replay",
    ),
    "SC-TXRSP-OPEN-VALID-CONSUMER": (
        "CP-TXRSP-OPEN-VALID", "deferred",
        "OPEN-VALID-01: suppression of actual consumer side effects",
    ),
    "SC-TXRSP-OPEN-QUEUE-EVIDENCE": (
        "CP-TXRSP-OPEN-QUEUE", "deferred",
        "OPEN-QUEUE-01: signed FIFO histories or independently bound properties",
    ),
}
