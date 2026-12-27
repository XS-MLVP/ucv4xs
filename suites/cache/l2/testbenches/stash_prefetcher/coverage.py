"""Toffee functional coverage for the StashPrefetcher leaf.

Group IDs and requirement ownership follow the design specification. The three
integration-only groups have no leaf coverage bins. Their evidence remains
open in the verification matrix.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import Iff


GROUP_REQUIREMENTS = {
    "G-HINT": ("P-RECV", "P-ADDR-DOMAIN"),
    "G-QUEUE": ("P-QUEUE", "P-QUEUE-INTENT"),
    "G-LOCAL-ID": ("P-ENTRY", "P-QUEUE-INTENT", "P-RESET-EPOCH"),
    "G-LEAF-TX": ("P-TX", "P-TX-ARB", "P-TX-PARENT"),
    "G-PARENT-TX": ("P-TX-PARENT", "P-ADDR-DOMAIN"),
    "G-LEAF-RSP": ("P-RSP", "P-ENTRY", "P-RSP-PARENT"),
    "G-PARENT-RSP": ("P-RSP-PARENT", "P-RESET-EPOCH"),
    "G-CHI": ("P-CHI-COMP", "P-TX-PARENT", "P-RSP-PARENT"),
    "G-PROGRESS": ("P-TX-ARB", "P-PROGRESS"),
    "G-RESET": ("P-RESET", "P-RESET-EPOCH"),
}

CHECKPOINT_REQUIREMENTS = {
    "CK-RECV": "P-RECV",
    "CK-QUEUE": "P-QUEUE",
    "CK-ENTRY": "P-ENTRY",
    "CK-TX": "P-TX",
    "CK-WAIT": "P-TX",
    "CK-ARB": "P-TX-ARB",
    "CK-RSP": "P-RSP",
    "CK-ENV": "P-RSP",
    "CK-RESET": "P-RESET",
    "CK-ADDR-DOMAIN": "P-ADDR-DOMAIN",
    "CK-QUEUE-INTENT": "P-QUEUE-INTENT",
    "CK-TX-PARENT": "P-TX-PARENT",
    "CK-RSP-PARENT": "P-RSP-PARENT",
    "CK-CHI-COMP": "P-CHI-COMP",
    "CK-PROGRESS": "P-PROGRESS",
    "CK-RESET-EPOCH": "P-RESET-EPOCH",
}

INTEGRATION_GROUPS = {
    "G-PARENT-TX": ("S-TX-PARENT", "S-ADDR-DOMAIN"),
    "G-PARENT-RSP": ("S-RSP-PARENT", "S-RESET-EPOCH"),
    "G-CHI": ("S-CHI-COMP", "S-CHI-CACHE-EFFECT"),
}

OPEN_CHECKPOINTS = {
    "CK-ADDR-DOMAIN": "S-ADDR-DOMAIN",
    "CK-QUEUE-INTENT": "S-QUEUE-INTENT",
    "CK-TX-PARENT": "S-TX-PARENT",
    "CK-RSP-PARENT": "S-RSP-PARENT",
    "CK-CHI-COMP": "S-CHI-COMP",
    "CK-PROGRESS": "S-PROGRESS-CONTRACT",
    "CK-RESET-EPOCH": "S-RESET-EPOCH",
}


def _point(name, checkpoint, observation, bins):
    return CoverPointDef(
        name,
        {label: Bin.values(value) for label, value in bins.items()},
        # A transaction sample deliberately supplies only points justified
        # at its observation or comparison phase.
        iff=Iff.equals(f"{name}_sampled", True),
        description=f"{checkpoint} {observation}",
        goal=100,
    )


def _classes(name, checkpoint, observation, *labels):
    return _point(name, checkpoint, observation, {label: label for label in labels})


COVER_GROUPS = {
    "G-HINT": CoverGroupDef("G-HINT", (
        _classes(
            "hint_gate", "CK-RECV",
            "stimulus, non-reset pre-edge valid and enable",
            "invalid_disabled", "invalid_enabled", "valid_disabled", "qualified",
        ),
        _classes(
            "hint_checked", "CK-RECV",
            "UID-linked actual delivery or checked absence",
            "gate_no_extra", "disabled_old_uid", "adjacent", "isolated_bypass", "bits_zero", "bits_ones",
            "bits_lsb_pair", "bits_high_alias",
        ),
    ), goal=100),
    "G-QUEUE": CoverGroupDef("G-QUEUE", (
        _point(
            "queue_depth_before", "CK-QUEUE",
            "reconciled UID history, pre-event occupancy",
            {str(value): value for value in range(17)},
        ),
        _classes(
            "queue_event_cross", "CK-QUEUE",
            "occupancy x hint x existing free slot x release phase, reconciled drain",
            "empty_blocked", "append", "hold", "dequeue", "nonfull_swap", "full_replace", "full_release_n",
            "full_swap_n1", "wraparound",
        ),
    ), goal=100),
    "G-LOCAL-ID": CoverGroupDef("G-LOCAL-ID", (
        _point(
            "accepted_id", "CK-ENTRY",
            "observed TX handshake, full transaction ID",
            {str(value): value for value in range(16)},
        ),
        _classes(
            "allocation_checked", "CK-ENTRY",
            "reconciled UID/address/ID against pre-edge free set",
            "sole_slot", "lowest_of_many", "repeated_raw_addr", "low48_alias",
        ),
        _classes(
            "reuse_cross", "CK-ENTRY",
            "response consumption x pre-edge free set x post-edge candidate x actual acceptance",
            "full_delayed", "other_slot_now",
        ),
    ), goal=100),
    "G-LEAF-TX": CoverGroupDef("G-LEAF-TX", (
        _classes(
            "tx_phase", "CK-TX CK-WAIT",
            "observed pre-edge valid and ready",
            "idle", "wait", "accept",
        ),
        _classes(
            "payload_checked", "CK-TX",
            "actual accepted request compared on all 16 fields",
            "complete_payload",
        ),
        _classes(
            "wait_checked", "CK-WAIT",
            "checked candidate/qualification or zero-extra interval",
            "idle_empty", "blocked", "blocked_reselect", "sent_full", "released_once",
        ),
        _classes(
            "arb_group_cross", "CK-ARB",
            "candidate group membership x previous accepted group history x observed winning group",
            "low_only", "high_only", "reset_both_high", "after_low_only_both_low",
            "after_high_only_both_high", "both_low_to_high", "both_high_to_low",
        ),
        _classes(
            "arb_history_cross", "CK-ARB",
            "candidate set x retained history x wait/other-group x actual winning ID",
            "low_retained", "low_current_min", "low_wrap", "high_retained", "high_current_min", "high_wrap",
            "retained_with_wait", "retained_without_wait", "other_group_preserved",
        ),
    ), goal=100),
    "G-LEAF-RSP": CoverGroupDef("G-LEAF-RSP", (
        _classes(
            "rsp_phase", "CK-RSP",
            "observed pre-edge valid and ready",
            "idle_unready", "ready_without_valid", "present_unready", "consume",
        ),
        _classes(
            "rsp_result", "CK-RSP",
            "compared full-ID qualification from pre-edge UID ownership",
            "matched_0", "matched_15", "out_of_order", "owned_no_valid", "unowned", "pending_only",
            "high_010", "high_fff", "high_alias", "repeat_freed", "repeat_reallocated",
        ),
        _classes(
            "rsp_tx_cross", "CK-RSP",
            "actual TX acceptance x response ID relationship x compared pre/post qualification",
            "same_id_early", "different_id_consumed",
        ),
        _classes(
            "early_trace_checked", "CK-RSP",
            "post-edge ready then continuing or withdrawn/re-presented diagnostic",
            "held_next_edge", "withdrawn_represented",
        ),
        _classes(
            "source_checked", "CK-ENV",
            "checked test-source ownership and present-to-consume history",
            "owned_consumed_once",
        ),
    ), goal=100),
    "G-PROGRESS": CoverGroupDef("G-PROGRESS", (
        _classes(
            "drain_checked", "CK-ARB with scope limited by CK-PROGRESS",
            "reconciled UIDs, checked sentinel and quiet probes under controlled service",
            "drained_with_sentinel",
        ),
    ), goal=100),
    "G-RESET": CoverGroupDef("G-RESET", (
        _classes(
            "reset_cancel_cross", "CK-RESET",
            "pre-reset work state x checked stable qualification before next rise x reconciled recovery",
            "idle", "queued", "tx_pending", "rsp_owned", "mixed",
        ),
        _classes(
            "reset_restart_checked", "CK-RESET",
            "checked pulse/first qualifying edge and new epoch recovery",
            "reset_hint_withdrawn", "first_hint_after_release", "old_id_before_resend",
            "initial_high_after_reset",
        ),
    ), goal=100),
}


# The phase adapter uses actual port snapshots from the Monitor. A request
# mapping is present only when TX valid was observed; its keys are pin suffixes.
TX_FIELDS = frozenset((
    "addr", "txnID", "qos", "tgtID", "opcode", "size", "likelyshared",
    "allowRetry", "order", "pCrdType", "memAttr_allocate", "memAttr_cacheable",
    "memAttr_device", "memAttr_ewa", "snpAttr", "expCompAck",
))
LOCAL_IDS = frozenset(range(16))
IDLE_PROBES = 16


@dataclass(frozen=True)
class Edge:
    """Unified stable snapshot immediately before the numbered rising edge."""

    cycle: int
    reset: bool
    hint_valid: bool
    hint_enable: bool
    hint_addr: int
    tx_ready: bool
    tx: Mapping[str, int] | None
    rsp_valid: bool
    rsp_ready: bool
    rsp_id: int

    @property
    def hint(self):
        return not self.reset and self.hint_valid and self.hint_enable

    @property
    def tx_fire(self):
        return not self.reset and self.tx is not None and self.tx_ready

    @property
    def rsp_fire(self):
        return not self.reset and self.rsp_valid and self.rsp_ready


@dataclass(frozen=True)
class Stable:
    """Off-edge stable port observation following the specified rising edge."""

    after_cycle: int
    reset: bool
    tx: Mapping[str, int] | None
    rsp_id: int
    rsp_ready: bool


@dataclass(frozen=True)
class Reconciled:
    """Receipt from the checker after comparing and accounting for a window.

    The retained UID stream is in the order promised by the specific window,
    including its sentinel if required. observed is taken from real accepts,
    compared lists field-compared UIDs, and settled lists genuinely consumed
    UIDs. A separate ledger comparison handles expected drops and cancellations.
    """

    retained: tuple[int, ...]
    observed: tuple[int, ...]
    compared: frozenset[int]
    settled: frozenset[int]
    no_unexpected_effects: bool

    @property
    def complete(self):
        retained = frozenset(self.retained)
        return (
            len(retained) == len(self.retained)
            and self.observed == self.retained
            and self.compared == self.settled == retained
            and self.no_unexpected_effects
        )


def make_coverage(*, capture=True):
    """Create fresh Toffee groups for one DUT lifetime or an isolated selftest."""
    return {
        group_id: definition.instantiate(f"stash_prefetcher.{group_id}", capture=capture)
        for group_id, definition in COVER_GROUPS.items()
    }


class Coverage:
    """Monitor and checker consume methods for manual sampling.

    Call sample_edge even on a DUT mismatch, before a checker can abort. The
    remaining methods consume actual comparisons and UID reconciliation from
    the checker. A label alone, a scenario declaration or a model prediction
    cannot deliver coverage through the monitor API.
    """

    def __init__(self, *, capture=True):
        self.groups = make_coverage(capture=capture)

    def _sample(self, group, **fields):
        enabled = {f"{point.name}_sampled": point.name in fields
                   for point in COVER_GROUPS[group].points}
        self.groups[group].sample({**enabled, **fields})

    def sample_edge(self, edge: Edge):
        if edge.reset:
            return
        gate = (
            ("invalid_disabled", "invalid_enabled"),
            ("valid_disabled", "qualified"),
        )[edge.hint_valid][edge.hint_enable]
        tx_phase = "idle" if edge.tx is None else ("accept" if edge.tx_fire else "wait")
        rsp_phase = (
            ("idle_unready", "ready_without_valid"),
            ("present_unready", "consume"),
        )[edge.rsp_valid][edge.rsp_ready]
        self._sample("G-HINT", hint_gate=gate)
        self._sample("G-LEAF-TX", tx_phase=tx_phase)
        self._sample("G-LEAF-RSP", rsp_phase=rsp_phase)
        if edge.tx_fire:
            self._sample("G-LOCAL-ID", accepted_id=edge.tx["txnID"])

    def sample_tx_compared(self, edge: Edge, *, matched_fields):
        """matched_fields names each successful field comparison at this accept."""
        if edge.tx_fire and TX_FIELDS <= edge.tx.keys() and TX_FIELDS <= matched_fields:
            self._sample("G-LEAF-TX", payload_checked="complete_payload")

    def sample_hint_reconciled(self, source: Edge, accepted: Edge, *, receipt: Reconciled,
                               uid, bypass=False, adjacent: Edge | None = None,
                               bit_control: tuple[Edge, Edge, int] | None = None):
        """Checker supplies the UID linkage plus relevant captured controls."""
        if not (receipt.complete and uid in receipt.compared and source.hint
                and accepted.tx_fire and accepted.tx["addr"] == source.hint_addr & ((1 << 48) - 1)):
            return
        if bypass and accepted.cycle == source.cycle + 1:
            self._sample("G-HINT", hint_checked="isolated_bypass")
        if adjacent is not None and adjacent.hint and adjacent.cycle == source.cycle - 1:
            if len(receipt.compared) >= 2:
                self._sample("G-HINT", hint_checked="adjacent")
        if source.hint_addr == 0:
            self._sample("G-HINT", hint_checked="bits_zero")
        if source.hint_addr == (1 << 48) - 1:
            self._sample("G-HINT", hint_checked="bits_ones")
        if bit_control is not None:
            control_source, control_accept, control_uid = bit_control
            if (control_uid != uid and control_uid in receipt.compared and control_source.hint
                    and control_accept.tx_fire
                    and control_accept.tx["addr"] == control_source.hint_addr & ((1 << 48) - 1)):
                delta = source.hint_addr ^ control_source.hint_addr
                if delta == 1:
                    self._sample("G-HINT", hint_checked="bits_lsb_pair")
                elif delta and delta & ((1 << 48) - 1) == 0:
                    self._sample("G-HINT", hint_checked="bits_high_alias")

    def sample_disabled_hint_reconciled(self, source: Edge, probe: Edge, accepted: Edge,
                                        completed: Edge, quiet: Edge, *,
                                        receipt: Reconciled, uid):
        """Sample the checked CK-RECV window before the re-enabled sentinel."""
        if not (receipt.complete and receipt.retained == (uid,) and source.hint
                and not source.tx_fire and probe.hint_valid and not probe.tx_ready):
            return
        window = (probe, accepted, completed, quiet)
        if any(edge.cycle != source.cycle + offset or edge.reset or edge.hint_enable
               for offset, edge in enumerate(window, 1)):
            return
        if any(edge.hint_valid for edge in window[1:]):
            return

        address_mask = (1 << 48) - 1
        address = source.hint_addr & address_mask
        if not (accepted.tx_fire and accepted.tx["addr"] == address
                and (probe.hint_addr & address_mask) != address):
            return
        txn_id = accepted.tx["txnID"]
        if (not probe.rsp_fire and not accepted.rsp_fire
                and completed.tx_ready and completed.tx is None and completed.rsp_fire
                and completed.rsp_id == txn_id
                and quiet.tx_ready and quiet.tx is None and quiet.rsp_id == txn_id
                and not quiet.rsp_valid and not quiet.rsp_ready):
            self._sample("G-HINT", hint_checked="disabled_old_uid")

    def sample_gate_reconciled(self, probes: tuple[Edge, ...], *, receipt: Reconciled):
        """Isolated distinct-address probe windows with zero unauthorized UIDs."""
        gates = {(e.hint_valid, e.hint_enable) for e in probes if not e.reset}
        distinct_addresses = len({edge.hint_addr for edge in probes}) == len(probes)
        if receipt.complete and distinct_addresses and gates == {(0, 0), (0, 1), (1, 0), (1, 1)}:
            if len(receipt.retained) == sum(e.hint for e in probes):
                self._sample("G-HINT", hint_checked="gate_no_extra")

    def sample_queue_reconciled(self, edge: Edge, *, queued_before, free_before,
                                receipt: Reconciled, previous: Edge | None = None,
                                rollover_checked=False):
        """Call after single-slot drain checks the unique UID stream and drops.

        queued_before and free_before come from the reconstructed pre-edge
        ledger. rollover_checked certifies the checker covered a full wrap by
        observable sequence and drain, without reading the pointer.
        """
        depth = len(queued_before)
        if edge.reset or depth > 16 or not receipt.complete:
            return
        self._sample("G-QUEUE", queue_depth_before=depth)
        if edge.hint:
            if not free_before:
                if depth == 0:
                    event = "empty_blocked"
                elif depth < 16:
                    event = "append"
                else:
                    event = "full_release_n" if edge.rsp_fire else "full_replace"
            elif 0 < depth < 16:
                event = "nonfull_swap"
            elif depth == 16 and previous is not None and previous.rsp_fire and previous.cycle + 1 == edge.cycle:
                event = "full_swap_n1"
            else:
                event = None
        elif depth:
            event = "dequeue" if free_before else "hold"
        else:
            event = None
        if event is not None:
            self._sample("G-QUEUE", queue_event_cross=event)
        if rollover_checked:
            self._sample("G-QUEUE", queue_event_cross="wraparound")

    def sample_entry_compared(self, accepted: Edge, *, free_before, same_uid_matched):
        """free_before is the independently built set at the allocating edge."""
        if not (accepted.tx_fire and same_uid_matched and free_before):
            return
        if accepted.tx["txnID"] == min(free_before):
            event = "sole_slot" if len(free_before) == 1 else "lowest_of_many"
            self._sample("G-LOCAL-ID", allocation_checked=event)

    def sample_alias_reconciled(self, first: tuple[Edge, Edge, int], second: tuple[Edge, Edge, int],
                                *, receipt: Reconciled, owned_at_second_accept):
        """Tag two distinct delivered UIDs while the older accepted ID is still owned."""
        first_hint, first_accept, first_uid = first
        second_hint, second_accept, second_uid = second
        if not (receipt.complete and first_uid != second_uid and {first_uid, second_uid} <= receipt.compared
                and first_hint.hint and second_hint.hint and first_accept.tx_fire and second_accept.tx_fire
                and first_hint.cycle < first_accept.cycle < second_hint.cycle < second_accept.cycle
                and first_accept.tx["txnID"] in owned_at_second_accept
                and first_accept.tx["txnID"] != second_accept.tx["txnID"]):
            return
        low_mask = (1 << 48) - 1
        delta = first_hint.hint_addr ^ second_hint.hint_addr
        if (delta & low_mask == 0
                and first_accept.tx["addr"] == second_accept.tx["addr"] == first_hint.hint_addr & low_mask):
            event = "low48_alias" if delta else "repeated_raw_addr"
            self._sample("G-LOCAL-ID", allocation_checked=event)

    def sample_reuse_compared(self, release: Edge, stable: Stable, accepted: Edge, *,
                              free_before, same_uid_matched, queued_before,
                              next_stable: Stable | None = None):
        """Cross an isolated N hint and release with stable candidate and actual accept."""
        if not (release.hint and release.rsp_fire and release.tx is None and release.tx_ready
                and not queued_before and same_uid_matched and accepted.tx_fire
                and stable.after_cycle == release.cycle and not stable.reset):
            return
        txn_id = accepted.tx["txnID"]
        if free_before:
            if (stable.tx == accepted.tx and accepted.cycle == release.cycle + 1
                    and txn_id in free_before and txn_id != release.rsp_id):
                self._sample("G-LOCAL-ID", reuse_cross="other_slot_now")
        elif (stable.tx is None and next_stable is not None and not next_stable.reset
              and next_stable.after_cycle == release.cycle + 1 and next_stable.tx == accepted.tx
              and accepted.cycle == release.cycle + 2 and txn_id == release.rsp_id):
            self._sample("G-LOCAL-ID", reuse_cross="full_delayed")

    def sample_wait_compared(self, edge: Edge, *, pending_before, sent_before,
                             matched, previous: Edge | None = None,
                             receipt: Reconciled | None = None):
        """Use distinct pre-edge histories even when TX valid is identical."""
        if edge.reset or not matched:
            return
        if edge.tx is None and not pending_before:
            if not sent_before:
                self._sample("G-LEAF-TX", wait_checked="idle_empty")
            elif set(sent_before) == LOCAL_IDS:
                self._sample("G-LEAF-TX", wait_checked="sent_full")
        elif edge.tx is not None and not edge.tx_ready and edge.tx["txnID"] in pending_before:
            self._sample("G-LEAF-TX", wait_checked="blocked")
            if (previous is not None and not previous.reset and not previous.tx_ready
                    and previous.cycle + 1 == edge.cycle and previous.tx is not None
                    and previous.tx["txnID"] != edge.tx["txnID"]):
                self._sample("G-LEAF-TX", wait_checked="blocked_reselect")
        if (edge.tx_fire and previous is not None and previous.tx is not None
                and not previous.reset and not previous.tx_ready and previous.cycle + 1 == edge.cycle
                and previous.tx == edge.tx
                and receipt is not None and receipt.complete and len(receipt.retained) == 1):
            self._sample("G-LEAF-TX", wait_checked="released_once")

    def sample_arbitration_compared(self, edge: Edge, *, candidates_before, matched,
                                    previous_accept=None, previous_same_group=None,
                                    retained_preference=None, waited_cycles=0):
        """Accept history entries are (accepted ID, candidate IDs before acceptance).

        The candidates and retained preference are from the independent history.
        matched comes from the checker comparing the actual selected ID/address.
        """
        if not (edge.tx_fire and matched):
            return
        chosen = edge.tx["txnID"]
        if chosen not in candidates_before or not set(candidates_before) <= LOCAL_IDS:
            return
        chosen_group = chosen // 8
        group = "high" if chosen_group else "low"
        groups = {txn_id // 8 for txn_id in candidates_before}
        event = None
        if len(groups) == 1:
            event = f"{group}_only"
        elif previous_accept is None and chosen_group:
            event = "reset_both_high"
        elif previous_accept is not None:
            last_id, last_candidates = previous_accept
            previous_group = "high" if last_id // 8 else "low"
            if len({txn_id // 8 for txn_id in last_candidates}) == 1:
                if last_id // 8 == chosen_group:
                    event = f"after_{group}_only_both_{group}"
            elif last_id // 8 != chosen_group:
                event = f"both_{previous_group}_to_{group}"
        if event is not None:
            self._sample("G-LEAF-TX", arb_group_cross=event)
        same_group = {txn_id for txn_id in candidates_before if txn_id // 8 == chosen_group}
        if chosen == retained_preference and chosen != min(same_group):
            self._sample("G-LEAF-TX", arb_history_cross=f"{group}_retained")
            wait_bin = "retained_with_wait" if waited_cycles >= 3 else "retained_without_wait"
            if waited_cycles == 0 or waited_cycles >= 3:
                self._sample("G-LEAF-TX", arb_history_cross=wait_bin)
            if previous_accept is not None and previous_accept[0] // 8 != chosen_group:
                self._sample("G-LEAF-TX", arb_history_cross="other_group_preserved")
        elif previous_same_group is not None:
            last_id, _ = previous_same_group
            if len(same_group) > 1 and chosen == min(same_group) and retained_preference is None:
                self._sample("G-LEAF-TX", arb_history_cross=f"{group}_current_min")
            elif len(same_group) == 1 and chosen < last_id:
                self._sample("G-LEAF-TX", arb_history_cross=f"{group}_wrap")

    def sample_response_compared(self, edge: Edge, *, sent_before, pending_before,
                                 consumed_before, matched, stable: Stable | None = None,
                                 checked_release=False):
        """sent_before is the ordered full-ID accept history still outstanding.

        consumed_before contains IDs released in this epoch and not yet resent.
        matched covers ready, actual consumption and untouched UID obligations.
        A concurrency hit additionally needs the checked post-edge qualification.
        """
        if edge.reset or not matched:
            return
        txn_id = edge.rsp_id
        if edge.rsp_ready and txn_id in sent_before:
            if not edge.rsp_valid:
                self._sample("G-LEAF-RSP", rsp_result="owned_no_valid")
            else:
                if txn_id in (0, 15):
                    self._sample("G-LEAF-RSP", rsp_result=f"matched_{txn_id}")
                if txn_id != sent_before[0]:
                    self._sample("G-LEAF-RSP", rsp_result="out_of_order")
        elif edge.rsp_valid and not edge.rsp_ready:
            if txn_id in consumed_before:
                event = "repeat_reallocated" if txn_id in pending_before else "repeat_freed"
            elif txn_id in pending_before:
                event = "pending_only"
            elif txn_id in (0x010, 0xFFF):
                event = "high_010" if txn_id == 0x010 else "high_fff"
            elif txn_id in LOCAL_IDS and txn_id not in sent_before:
                event = "unowned"
            else:
                event = None
            if event is not None:
                self._sample("G-LEAF-RSP", rsp_result=event)
            if 0x10 <= txn_id <= 0xFFF and (txn_id & 0xF) in sent_before:
                self._sample("G-LEAF-RSP", rsp_result="high_alias")
        if (edge.tx_fire and edge.rsp_valid and stable is not None and not stable.reset
                and stable.after_cycle == edge.cycle and stable.rsp_id == txn_id
                and edge.tx["txnID"] == txn_id and not edge.rsp_ready
                and txn_id not in sent_before and stable.rsp_ready):
            self._sample("G-LEAF-RSP", rsp_tx_cross="same_id_early")

    def sample_concurrent_compared(self, edge: Edge, stable: Stable, new_probe: Edge, *,
                                   old_uid_consumed, new_uid_accepted):
        """The stable sample keeps the old driven ID; probe the new ID next."""
        if (old_uid_consumed and new_uid_accepted and edge.tx_fire and edge.rsp_fire
                and edge.tx["txnID"] != edge.rsp_id and stable.after_cycle == edge.cycle
                and not stable.reset and stable.rsp_id == edge.rsp_id and not stable.rsp_ready
                and new_probe.cycle == edge.cycle + 1 and not new_probe.reset
                and new_probe.rsp_id == edge.tx["txnID"] and not new_probe.rsp_valid
                and new_probe.rsp_ready):
            self._sample("G-LEAF-RSP", rsp_tx_cross="different_id_consumed")

    def sample_early_reconciled(self, first: Edge, stable: Stable, followups: tuple[Edge, ...],
                                *, receipt: Reconciled, checked_release):
        """Use consecutive same-ID snapshots from the first send through consumption."""
        txn_id = first.rsp_id
        if not (receipt.complete and len(receipt.retained) == 1 and checked_release
                and first.tx_fire and first.tx["txnID"] == txn_id
                and first.rsp_valid and not first.rsp_ready and stable.after_cycle == first.cycle
                and not stable.reset and stable.rsp_id == txn_id and stable.rsp_ready
                and followups and followups[-1].rsp_fire):
            return
        if any(e.cycle != first.cycle + i or e.reset or e.rsp_id != txn_id or not e.rsp_ready
               for i, e in enumerate(followups, 1)):
            return
        if len(followups) == 1:
            self._sample("G-LEAF-RSP", early_trace_checked="held_next_edge")
        elif all(not e.rsp_valid for e in followups[:-1]):
            self._sample("G-LEAF-RSP", early_trace_checked="withdrawn_represented")

    def sample_source_compared(self, accepted: Edge, response: tuple[Edge, ...], *,
                               owned_once, stable_through_consume):
        """Positive source check only. Fault injections use uncaptured groups."""
        if not (accepted.tx_fire and response and owned_once and stable_through_consume):
            return
        txn_id = accepted.tx["txnID"]
        if (response[0].cycle > accepted.cycle and response[-1].rsp_fire
                and all(e.cycle == response[0].cycle + i and not e.reset
                        and e.rsp_valid and e.rsp_id == txn_id for i, e in enumerate(response))
                and all(not e.rsp_fire for e in response[:-1])):
            self._sample("G-LEAF-RSP", source_checked="owned_consumed_once")

    def sample_drain_reconciled(self, *, receipt: Reconciled, max_allocated, max_queued,
                                sentinel_uid, quiet_probes: tuple[Edge, ...]):
        """Call only after the controlled service and completion-window checks."""
        if (receipt.complete and max_allocated == 16 and max_queued == 16
                and receipt.retained and receipt.retained[-1] == sentinel_uid
                and len(quiet_probes) == IDLE_PROBES
                and {e.rsp_id for e in quiet_probes} == LOCAL_IDS
                and all(e.cycle == quiet_probes[0].cycle + i and not e.reset and not e.hint
                        and e.tx is None and e.tx_ready and not e.rsp_valid and not e.rsp_ready
                        for i, e in enumerate(quiet_probes))):
            self._sample("G-PROGRESS", drain_checked="drained_with_sentinel")

    def sample_reset_reconciled(self, before: Stable, asserted: Stable, *,
                                queued_before, pending_before, sent_before, receipt: Reconciled):
        """Both snapshots are within the same no-rising-edge reset assertion window."""
        if not (receipt.complete and not before.reset and asserted.reset
                and before.after_cycle == asserted.after_cycle
                and asserted.tx is None and not asserted.rsp_ready):
            return
        if sent_before and not (before.rsp_id in sent_before and before.rsp_ready
                                and asserted.rsp_id == before.rsp_id):
            return
        if pending_before and before.tx is None:
            return
        if queued_before and pending_before and sent_before:
            event = "mixed"
        elif queued_before:
            event = "queued"
        elif pending_before:
            event = "tx_pending"
        elif sent_before:
            event = "rsp_owned"
        else:
            event = "idle"
        self._sample("G-RESET", reset_cancel_cross=event)

    def sample_reset_hint_reconciled(self, in_reset: Edge, first_released: Edge, *,
                                     new_hint_uid, receipt: Reconciled):
        """The recovery checker links a held hint or rejects a withdrawn probe."""
        if not (in_reset.reset and in_reset.hint_valid and in_reset.hint_enable
                and not first_released.reset and first_released.cycle == in_reset.cycle + 1
                and receipt.complete):
            return
        if (first_released.hint and first_released.hint_addr == in_reset.hint_addr
                and new_hint_uid in receipt.settled):
            self._sample("G-RESET", reset_restart_checked="first_hint_after_release")
        elif not first_released.hint_valid and new_hint_uid is None:
            self._sample("G-RESET", reset_restart_checked="reset_hint_withdrawn")

    def sample_restart_compared(self, old_probe: Edge, first_contested: Edge, *,
                                candidates_before, cancelled_ids, resent_before_probe,
                                matched, receipt: Reconciled):
        if not (matched and receipt.complete and not old_probe.reset
                and old_probe.rsp_id in cancelled_ids and old_probe.rsp_id not in resent_before_probe
                and not old_probe.rsp_ready and old_probe.cycle < first_contested.cycle):
            return
        self._sample("G-RESET", reset_restart_checked="old_id_before_resend")
        if (first_contested.tx_fire and {txn_id // 8 for txn_id in candidates_before} == {0, 1}
                and first_contested.tx["txnID"] in candidates_before
                and first_contested.tx["txnID"] >= 8):
            self._sample("G-RESET", reset_restart_checked="initial_high_after_reset")


# Compare the authored result domains with the coverage adapter. This table
# contains status cardinalities, while the specification owns outcome text,
# scope, rationale, oracle, completion and future node/run evidence.
SCENARIO_OUTCOME_STATUS = {
    "S-HINT-GATE": ("planned", "planned", "planned"),
    "S-HINT-STREAM": ("planned",),
    "S-HINT-BITS": ("planned",),
    "S-QUEUE-HOLD": ("planned", "planned"),
    "S-QUEUE-SWAP": ("planned",),
    "S-QUEUE-FULL": ("planned", "planned"),
    "S-ID-ALLOC": ("planned",),
    "S-ID-REUSE": ("planned", "planned"),
    "S-ID-REPEAT": ("planned",),
    "S-TX-PAYLOAD": ("planned", "na"),
    "S-TX-WAIT": ("planned",),
    "S-ARB-GROUP": ("planned",),
    "S-ARB-HISTORY": ("planned", "planned", "gap"),
    "S-RSP-MATCH": ("planned", "planned", "na"),
    "S-RSP-REJECT": ("planned",),
    "S-RSP-EARLY": ("planned", "planned", "planned"),
    "S-RSP-CONCURRENT": ("planned",),
    "S-RSP-DUP": ("planned", "planned"),
    "S-RSP-SOURCE": ("planned",),
    "S-PROGRESS-DRAIN": ("planned",),
    "S-RESET-CANCEL": ("planned", "planned"),
    "S-RESET-HINT": ("planned", "planned"),
    "S-RESET-RESTART": ("planned",),
    "S-ADDR-DOMAIN": ("gap",),
    "S-QUEUE-INTENT": ("gap",),
    "S-TX-PARENT": ("gap",),
    "S-RSP-PARENT": ("gap",),
    "S-CHI-COMP": ("gap",),
    "S-PROGRESS-CONTRACT": ("gap",),
    "S-RESET-EPOCH": ("gap",),
    "S-CHI-CACHE-EFFECT": ("out-of-domain",),
}


def check_contract(design, verification):
    """Check coverage traceability against parsed design and verification blocks."""
    from collections import Counter

    def assertion(condition, message):
        if not condition:
            raise ValueError(message)

    group_requirements = {group["id"]: tuple(group["requirements"])
                          for group in design["behavior_groups"]}
    assertion(group_requirements == GROUP_REQUIREMENTS, "coverage group ownership differs from design")
    requirement_ids = {row["id"] for row in design["requirements"]}
    assertion(requirement_ids == {req for reqs in GROUP_REQUIREMENTS.values() for req in reqs},
              "design requirement missing from coverage ownership")
    checkpoints = {row["id"]: row["requirement"] for row in design["checkpoints"]}
    assertion(checkpoints == CHECKPOINT_REQUIREMENTS, "coverage checkpoint ownership differs from design")
    open_requirements = {row["id"] for row in design["requirements"] if row["basis"] == "open"}
    assertion(open_requirements == {checkpoints[ck] for ck in OPEN_CHECKPOINTS},
              "coverage adapter must preserve each open requirement")
    assertion(set(COVER_GROUPS).isdisjoint(INTEGRATION_GROUPS)
              and set(COVER_GROUPS) | set(INTEGRATION_GROUPS) == set(group_requirements),
              "unclassified or duplicate Toffee group scope")

    scenarios = {row["id"]: row for row in verification["scenarios"]}
    assertion(set(scenarios) == set(SCENARIO_OUTCOME_STATUS), "coverage scenario map differs from spec")
    assertion({row["requirement"] for row in scenarios.values()} == requirement_ids,
              "at least one requirement lacks a mapped scenario")
    for checkpoint, scenario_id in OPEN_CHECKPOINTS.items():
        scenario = scenarios[scenario_id]
        assertion(scenario["requirement"] == checkpoints[checkpoint]
                  and scenario["status"] == "deferred" and scenario.get("reason"),
                  f"{checkpoint} lacks its deferred disposition")

    outcomes = {}
    for row in verification["behavior_matrix"]:
        key = (row["scenario"], row["outcome"])
        assertion(key not in outcomes, f"duplicate outcome {key}")
        if row["status"] in {"gap", "na", "out-of-domain"}:
            assertion(bool(row.get("reason")), f"missing disposition for {key}")
        outcomes[key] = row["status"]
    seen = {}
    for (scenario, _), status in outcomes.items():
        seen.setdefault(scenario, Counter())[status] += 1
    for scenario_id, statuses in SCENARIO_OUTCOME_STATUS.items():
        assertion(seen.get(scenario_id) == Counter(statuses), f"unmapped result domain for {scenario_id}")
        assertion(("planned" in statuses) == (scenarios[scenario_id]["status"] == "active"),
                  f"scenario status contradicts coverage disposition for {scenario_id}")
    assertion(set(seen) == set(scenarios), "matrix references unknown scenarios")


def check_isolated_sampling():
    """Self-check the local adapter against real Toffee reports without DUT credit."""
    from copy import deepcopy
    from dataclasses import replace

    coverage = Coverage(capture=False)
    hint = coverage.groups["G-HINT"]
    tx = coverage.groups["G-LEAF-TX"]
    hint_before = deepcopy(hint.report())
    coverage.sample_edge(Edge(0, True, True, True, 0x100, True, None, False, False, 0))
    assert hint.report() == hint_before, "reset-time hint leaked into normal coverage"

    masked = Edge(1, False, True, False, 0x100, True, None, False, False, 0)
    coverage.sample_edge(masked)
    assert hint.report() != hint_before, "masked stimulus did not reach its qualification bin"

    tx_before = deepcopy(tx.report())
    payload = {name: 0 for name in TX_FIELDS}
    blocked = Edge(2, False, False, True, 0, False, payload, False, False, 0)
    accepted = Edge(3, False, False, True, 0, True, payload, False, False, 0)
    coverage.sample_tx_compared(blocked, matched_fields=TX_FIELDS)
    coverage.sample_tx_compared(accepted, matched_fields=TX_FIELDS - {"addr"})
    assert tx.report() == tx_before, "unchecked or unaccepted payload hit a checked bin"
    coverage.sample_tx_compared(accepted, matched_fields=TX_FIELDS)
    assert tx.report() != tx_before, "accepted and compared payload did not hit"

    source = Edge(4, False, True, True, 0x100, False, None, False, False, 0)
    probe = Edge(5, False, True, False, 0x200, False, None, False, False, 0)
    request = Edge(6, False, False, False, 0, True, {"addr": 0x100, "txnID": 1},
                   False, False, 0)
    response = Edge(7, False, False, False, 0, True, None, True, True, 1)
    quiet = Edge(8, False, False, False, 0, True, None, False, False, 1)
    receipt = Reconciled((1,), (1,), frozenset({1}), frozenset({1}), True)

    def disabled_old_uid_hits():
        point = next(point for point in hint.report()["points"] if point["name"] == "hint_checked")
        return point["counts"]["disabled_old_uid"]

    controls = (
        ("enable at acceptance", replace(request, hint_enable=True), response, quiet, receipt),
        ("enable at response", request, replace(response, hint_enable=True), quiet, receipt),
        ("missing continuous edge", request, response, replace(quiet, cycle=9), receipt),
        ("no TX handshake", replace(request, tx_ready=False), response, quiet, receipt),
        ("no response handshake", request, replace(response, rsp_ready=False), quiet, receipt),
        ("different full ID", request, replace(response, rsp_id=0x11), quiet, receipt),
        ("old ID remains ready", request, response, replace(quiet, rsp_ready=True), receipt),
        ("incomplete UID", request, response, quiet, replace(receipt, settled=frozenset())),
    )
    for reason, tx_edge, rsp_edge, quiet_edge, reconciliation in controls:
        coverage.sample_disabled_hint_reconciled(
            source, probe, tx_edge, rsp_edge, quiet_edge, receipt=reconciliation, uid=1,
        )
        assert disabled_old_uid_hits() == 0, reason

    coverage.sample_disabled_hint_reconciled(source, probe, request, response, quiet,
                                             receipt=receipt, uid=1)
    assert disabled_old_uid_hits() == 1, "checked disable window did not hit exactly once"
