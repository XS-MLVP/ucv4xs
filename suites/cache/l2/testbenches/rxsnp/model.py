"""Independent transaction ledger and bitfield expectations for RXSNP.

This module derives expectations only from accepted public input snapshots and
the candidate contracts recorded in ``docs/spec/design/rxsnp.md``.  It never
reads DUT internal pointers, RAM contents, or history registers.
"""

from collections import deque
from collections.abc import Hashable, Mapping
from typing import NamedTuple

from suites.cache.l2.testbenches.rxsnp.transactions import Snoop


QUEUE_CAPACITY = 2

SOURCE_FIELD_NAMES = (
    "qos",
    "src_id",
    "txn_id",
    "fwd_nid",
    "fwd_txn_id",
    "opcode",
    "address",
    "ns",
    "do_not_go_to_sd",
    "ret_to_src",
    "trace_tag",
    "mpam_perf_mon_group",
    "mpam_part_id",
    "mpam_mpam_ns",
)

SOURCE_WIRE_FIELD_NAMES = tuple(
    "addr" if name == "address" else name for name in SOURCE_FIELD_NAMES
)


def _require_exact_fields(
    mapping: Mapping, expected: tuple[str, ...], label: str
) -> None:
    if not isinstance(mapping, Mapping):
        raise TypeError(f"{label} fields must be a mapping")
    actual = set(mapping)
    required = set(expected)
    missing = [name for name in expected if name not in actual]
    unexpected = sorted(str(name) for name in actual - required)
    if missing or unexpected:
        raise ValueError(
            f"{label} fields differ: missing={missing}, unexpected={unexpected}"
        )


def canonical_source_from_snoop(snoop: Snoop) -> dict[str, int]:
    """Project a byte-addressed source transaction into wire-field units."""
    return {
        "qos": snoop.qos,
        "src_id": snoop.src_id,
        "txn_id": snoop.txn_id,
        "fwd_nid": snoop.fwd_nid,
        "fwd_txn_id": snoop.fwd_txn_id,
        "opcode": snoop.opcode,
        "address": snoop.wire_address,
        "ns": snoop.ns,
        "do_not_go_to_sd": snoop.do_not_go_to_sd,
        "ret_to_src": snoop.ret_to_src,
        "trace_tag": snoop.trace_tag,
        "mpam_perf_mon_group": snoop.mpam_perf_mon_group,
        "mpam_part_id": snoop.mpam_part_id,
        "mpam_mpam_ns": snoop.mpam_mpam_ns,
    }


def canonical_source_from_wire(mapping: Mapping[str, int]) -> dict[str, int]:
    """Validate and normalize a complete canonical or wire source mapping."""
    if not isinstance(mapping, Mapping):
        raise TypeError("source fields must be a mapping")
    if "address" in mapping:
        _require_exact_fields(mapping, SOURCE_FIELD_NAMES, "canonical source")
        return {name: int(mapping[name]) for name in SOURCE_FIELD_NAMES}
    _require_exact_fields(mapping, SOURCE_WIRE_FIELD_NAMES, "wire source")
    return {
        "qos": int(mapping["qos"]),
        "src_id": int(mapping["src_id"]),
        "txn_id": int(mapping["txn_id"]),
        "fwd_nid": int(mapping["fwd_nid"]),
        "fwd_txn_id": int(mapping["fwd_txn_id"]),
        "opcode": int(mapping["opcode"]),
        "address": int(mapping["addr"]),
        "ns": int(mapping["ns"]),
        "do_not_go_to_sd": int(mapping["do_not_go_to_sd"]),
        "ret_to_src": int(mapping["ret_to_src"]),
        "trace_tag": int(mapping["trace_tag"]),
        "mpam_perf_mon_group": int(mapping["mpam_perf_mon_group"]),
        "mpam_part_id": int(mapping["mpam_part_id"]),
        "mpam_mpam_ns": int(mapping["mpam_mpam_ns"]),
    }


def idle_source_mapping() -> dict[str, int]:
    return {name: 0 for name in SOURCE_FIELD_NAMES}


class SnoopExpectation(NamedTuple):
    """Visible task mapping derived from a source transaction."""

    src_id: int
    txn_id: int
    fwd_nid: int
    fwd_txn_id: int
    chi_opcode: int
    tag: int
    set: int
    off: int
    ret_to_src: int
    trace_tag: int


def expected_task_from_source(source: Mapping[str, int]) -> dict[str, int]:
    """Apply the documented O-BITFIELD mapping to a 45-bit wire address."""
    address = int(source["address"])
    return {
        "src_id": int(source["src_id"]),
        "txn_id": int(source["txn_id"]),
        "fwd_nid": int(source["fwd_nid"]),
        "fwd_txn_id": int(source["fwd_txn_id"]),
        "chi_opcode": int(source["opcode"]),
        "tag": (address >> 15) & ((1 << 30) - 1),
        "set": (address >> 5) & ((1 << 10) - 1),
        "off": (address & 0x7) << 3,
        "ret_to_src": int(source["ret_to_src"]),
        "trace_tag": int(source["trace_tag"]),
    }


def expected_snoop(snoop: Snoop) -> SnoopExpectation:
    """Interpret one source transaction in wire-field coordinates."""
    source = canonical_source_from_snoop(snoop)
    fields = expected_task_from_source(source)
    return SnoopExpectation(
        fields["src_id"],
        fields["txn_id"],
        fields["fwd_nid"],
        fields["fwd_txn_id"],
        fields["chi_opcode"],
        fields["tag"],
        fields["set"],
        fields["off"],
        fields["ret_to_src"],
        fields["trace_tag"],
    )


class HandoffCompletion(NamedTuple):
    accepted: tuple[Hashable, ...]
    delivered: tuple[Hashable, ...]
    cancelled: tuple[Hashable, ...]


class RxsnpModel:
    """Track offered, accepted, delivered, withdrawn and cancelled identities."""

    def __init__(self) -> None:
        self._offered: dict[Hashable, dict[str, int]] = {}
        self._accepted: list[Hashable] = []
        self._delivered: list[Hashable] = []
        self._cancelled: list[Hashable] = []
        self._withdrawn: list[Hashable] = []
        self._pending: deque[tuple[Hashable, dict[str, int]]] = deque()

    def offer(self, snoop: Snoop) -> None:
        if snoop.uid in self._offered:
            raise ValueError(f"reused snoop UID {snoop.uid!r}")
        self._offered[snoop.uid] = canonical_source_from_snoop(snoop)

    @property
    def head(self) -> tuple[Hashable, dict[str, int]] | None:
        return self._pending[0] if self._pending else None

    @property
    def pending(self) -> tuple[Hashable, ...]:
        return tuple(uid for uid, _ in self._pending)

    def _require_unaccepted_offer(self, uid: Hashable) -> None:
        if uid not in self._offered:
            raise AssertionError(f"source transaction was not registered for UID {uid!r}")
        if uid in self._accepted:
            raise AssertionError(f"duplicate source acceptance for UID {uid!r}")
        if uid in self._withdrawn:
            raise AssertionError(f"source transaction already withdrawn for UID {uid!r}")

    def advance(
        self,
        *,
        accepted_uid: Hashable | None,
        accepted_source: Mapping[str, int] | None,
        target_transfer: bool,
    ) -> tuple[Hashable | None, Hashable | None]:
        """Settle the old head before appending the same-edge new acceptance."""
        if target_transfer and not self._pending:
            raise AssertionError("unexpected or duplicate target response with no old head")
        if accepted_uid is not None and len(self._pending) >= QUEUE_CAPACITY:
            raise AssertionError(
                f"source acceptance while full queue: {list(self.pending)}"
            )
        if accepted_uid is not None:
            self._require_unaccepted_offer(accepted_uid)
            if accepted_source is None or dict(accepted_source) != self._offered[accepted_uid]:
                raise AssertionError(
                    f"accepted source payload differs from the registered offer for UID {accepted_uid!r}"
                )

        delivered_uid = None
        if target_transfer:
            delivered_uid, _ = self._pending.popleft()
            self._delivered.append(delivered_uid)

        if accepted_uid is not None:
            self._accepted.append(accepted_uid)
            self._pending.append((accepted_uid, self._offered[accepted_uid]))

        return accepted_uid, delivered_uid

    def cancel(self, withdrawn_uid: Hashable | None) -> tuple[tuple[Hashable, ...], tuple[Hashable, ...]]:
        withdrawn: tuple[Hashable, ...] = ()
        if withdrawn_uid is not None:
            self._require_unaccepted_offer(withdrawn_uid)
            withdrawn = (withdrawn_uid,)
            self._withdrawn.append(withdrawn_uid)
        cancelled = self.pending
        self._cancelled.extend(cancelled)
        self._pending.clear()
        return cancelled, withdrawn

    def close(self) -> None:
        """Discard all session bookkeeping after either success or failure."""
        self._offered.clear()
        self._accepted.clear()
        self._delivered.clear()
        self._cancelled.clear()
        self._withdrawn.clear()
        self._pending.clear()

    def require_settled(self, minimum_accepted: int) -> None:
        if len(self._accepted) < minimum_accepted:
            raise AssertionError(
                f"zero or insufficient accepts: {len(self._accepted)} < {minimum_accepted}"
            )
        if self._pending:
            raise AssertionError(f"unsettled accepted UIDs: {list(self.pending)}")
        resolved = set(self._accepted) | set(self._withdrawn)
        unaccepted = [uid for uid in self._offered if uid not in resolved]
        if unaccepted:
            raise AssertionError(f"unaccepted offered UIDs remain: {unaccepted}")

    def complete(
        self,
        minimum_accepted: int,
        quiet_cycles: int,
        required_quiet_cycles: int,
    ) -> HandoffCompletion:
        self.require_settled(minimum_accepted)
        if not 0 < required_quiet_cycles <= quiet_cycles:
            raise ValueError("completion requires a closed, ordered ledger and quiet window")
        return HandoffCompletion(
            tuple(self._accepted),
            tuple(self._delivered),
            tuple(self._cancelled),
        )

    @property
    def accepted(self) -> tuple[Hashable, ...]:
        return tuple(self._accepted)

    @property
    def delivered(self) -> tuple[Hashable, ...]:
        return tuple(self._delivered)

    @property
    def cancelled(self) -> tuple[Hashable, ...]:
        return tuple(self._cancelled)
