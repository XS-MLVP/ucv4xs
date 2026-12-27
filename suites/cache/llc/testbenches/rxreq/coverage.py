"""Functional coverage declarations for the rxreq leaf.

The monitor supplies real snapshots and the checker reports successful
comparisons separately. The coverage bins describe classes of those samples.
"""

from dataclasses import dataclass
from enum import IntEnum

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import Iff

from .transactions import SOURCE_WITNESS_TYPES, Request


# Review metadata for checkpoints outside the current sampling contract.
# These are evidence requirements, with no associated CoverPointDef.
DEFERRED_CHECKPOINTS = {
    "CK-REQUEST-DOMAIN": (
        "OPEN-DOMAIN-01", "Locked request domain and parent rejection or response observations",
    ),
    "CK-ENV-HOLD": (
        "OPEN-STABLE-01", "Producer hold, withdrawal, reset exceptions and per-edge history",
    ),
    "CK-PARENT-REUSE": (
        "OPEN-REUSE-01", "Parent queue, dispatch, response and release tied to each UID",
    ),
    "CK-PARENT-RESET": (
        "OPEN-RESET-01", "Parent isolation, old UID terminal outcomes and recovery generation",
    ),
    "CK-EXEC-EVIDENCE": (
        "OPEN-EXEC-01", "Signed real-DUT results, comparisons, completion and coverage",
    ),
}


ADDRESS_BOUNDARY_BITS = (5, 6, 7, 8, 20, 21, 47)
ROUTED_BOUNDARY_BITS = (5, 8, 20, 21, 47)
IDENTITY_WIDTHS = {"tgtID": 11, "srcID": 11, "txnID": 12}
PAYLOAD_FIELDS = (
    "opcode", "size", "pCrdType", "order", "allowRetry", "expCompAck",
    "memAttr_allocate", "memAttr_cacheable", "memAttr_device", "memAttr_ewa",
    "snpAttr",
)


def _point(name, checkpoint, **bins):
    return CoverPointDef(
        name, {label: Bin.values(value) for label, value in bins.items()},
        # Each call carries only the points applicable to that observed event.
        iff=Iff(f"applicable.{name}"),
        description=checkpoint,
    )


def _sample_fields(group, values):
    applicable = {point.name: point.name in values for point in group.definition.points}
    group.sample({"applicable": applicable, **values})


# Joint bins express the contract's relevant combinations on one snapshot
# (or two checked events for wrap), with no unrestricted Cartesian product.
HANDOFF = CoverGroupDef("handoff", (
    _point("valid_ready", "CK-ACCEPT", idle=0, idle_ready=1, stalled=2, offered_ready=3),
    _point("drive_and_actual_fires", "CK-ACCEPT",
           idle_no_fire=0b0000, idle_ready_no_fire=0b0100,
           stalled_no_fire=0b1000, ready_both_fire=0b1111),
    _point("adjacent_distinct_accepts", "CK-ACCEPT", compared=1),
    _point("no_fire_hold", "CK-WAIT", idle=0, idle_ready=1, stalled=2),
    _point("waited_uid_release", "CK-WAIT", after_one_stall=1, after_multiple_stalls=2),
))

ADDRESS = CoverGroupDef("address", (
    *(_point(f"addr_bit_{bit}", "CK-ADDRESS", clear=0, set=1)
      for bit in ROUTED_BOUNDARY_BITS),
    _point("same_request_bank", "CK-ADDRESS", compared=1),
))

CHI_IDENTITY = CoverGroupDef("chi_identity", (
    *(_point(f"{field}_msb", "CK-CHI-IDENTITY", clear=0, set=1)
      for field in IDENTITY_WIDTHS),
    _point("distinct_identity_fields", "CK-CHI-IDENTITY", compared=1),
))

PAYLOAD = CoverGroupDef("payload", (
    _point("isolated_field_change", "CK-PAYLOAD",
           **{name: number for number, name in enumerate(PAYLOAD_FIELDS)}),
    _point("size_by_off_relation", "CK-PAYLOAD", equal=0, different=1),
))

LOCAL_ID = CoverGroupDef("local_id", (
    _point("accepted_ordinal", "CK-ID", first=1, before_wrap=512, after_wrap=513),
    _point("fixed_bank_wrap", "CK-COVER-WRAP", adjacent=0, with_no_fire_gap=1),
))

RESET = CoverGroupDef("reset", (
    _point("phase", "CK-RESET",
           before_assertion=0, deasserted_to_asserted_off_edge=1,
           high_rising_edge_no_fire=2, high_rising_edge_with_fires=3,
           released_stable=4, first_accept_before_edge=5,
           first_accept_after_edge=6),
))

RESET_INTERFACE = CoverGroupDef("reset_interface", (
    _point("changed_inputs", "CK-RESET-INTERFACE", captured=1),
    _point("high_window_handshake", "CK-RESET-INTERFACE",
           waiting_stable=0, both_fires_at_rising_edge=1),
))

BITPATTERN = CoverGroupDef("bitpattern", (
    _point("address_extremes", "CK-ADDRESS", all_zero=0, all_ones=(1 << 48) - 1),
    _point("bank_sweep", "CK-ADDRESS", bank0=0, bank1=1, bank2=2, bank3=3),
    _point("isolated_address_boundary", "CK-ADDRESS",
           **{f"bit_{bit}": bit for bit in ADDRESS_BOUNDARY_BITS}),
    _point("known_payload_pattern", "CK-BITPATTERN", compared=1),
    _point("known_identity_pattern", "CK-BITPATTERN", compared=1),
    _point("structural_handshake", "CK-BITPATTERN", ready_low=0, ready_high=1),
))


@dataclass(frozen=True)
class EdgeSnapshot:
    """Four handshake levels captured together, stable before a rising edge."""

    cycle: int
    reset: bool
    req_valid: bool
    req_ready: bool
    task_valid: bool
    task_ready: bool
    diagnostic: bool = False

    @property
    def drive(self) -> int:
        return 2 * self.req_valid + self.task_ready

    @property
    def request_fire(self) -> bool:
        return self.req_valid and self.req_ready

    @property
    def task_fire(self) -> bool:
        return self.task_valid and self.task_ready

    @property
    def ordinary_accept(self) -> bool:
        return not self.reset and not self.diagnostic and self.request_fire and self.task_fire


class ResetPhase(IntEnum):
    BEFORE_ASSERTION = 0
    ASSERTED_OFF_EDGE = 1
    HIGH_RISING_EDGE_NO_FIRE = 2
    HIGH_RISING_EDGE_WITH_FIRES = 3
    RELEASED_STABLE = 4
    FIRST_ACCEPT_BEFORE_EDGE = 5
    FIRST_ACCEPT_AFTER_EDGE = 6


class RxreqCoverage:
    """Sample once from the monitor's consumption path, one instance per case.

    Call observed methods with unfiltered real observations. Methods named
    record_*_checked require the corresponding comparison to have succeeded
    on those same snapshots. The checker owns comparison failures, UID
    obligations and end-of-window checks.
    """

    def __init__(self, *, bank: int, capture: bool = True):
        if bank not in range(4):
            raise ValueError("rxreq coverage needs the configured Slice bank")
        self.bank = bank
        self.handoff = HANDOFF.instantiate("rxreq.handoff", capture=capture)
        self.address = ADDRESS.instantiate("rxreq.address", capture=capture)
        self.chi_identity = CHI_IDENTITY.instantiate("rxreq.chi_identity", capture=capture)
        self.payload = PAYLOAD.instantiate("rxreq.payload", capture=capture)
        self.local_id = LOCAL_ID.instantiate("rxreq.local_id", capture=capture)
        self.reset = RESET.instantiate("rxreq.reset", capture=capture)
        self.reset_interface = RESET_INTERFACE.instantiate(
            "rxreq.reset_interface", capture=capture,
        )
        self.bitpattern = BITPATTERN.instantiate("rxreq.bitpattern", capture=capture)
        self.observe_reset_asserted()

    def observe_reset_asserted(self) -> None:
        """Discard acceptance history at every observed reset assertion."""
        self._last_handoff = None
        self._last_local_id = None

    def observe_ordinary_edge(self, edge: EdgeSnapshot) -> None:
        """CK-ACCEPT reached evidence, even when the later comparison fails."""
        if not edge.reset and not edge.diagnostic:
            actual_fires = 2 * edge.request_fire + edge.task_fire
            _sample_fields(self.handoff, {
                "valid_ready": edge.drive,
                "drive_and_actual_fires": 4 * edge.drive + actual_fires,
            })

    def record_handoff_checked(self, edge: EdgeSnapshot, *, uid, waited_edges: int = 0):
        """CK-ACCEPT and CK-WAIT on a settled leaf UID.

        waited_edges is the checker's count of stalled edges on which this UID
        held its valid and complete payload.
        """
        if not edge.ordinary_accept:
            return
        if self._last_handoff is not None:
            previous_cycle, previous_uid = self._last_handoff
            if edge.cycle == previous_cycle + 1 and uid != previous_uid:
                _sample_fields(self.handoff, {"adjacent_distinct_accepts": 1})
        self._last_handoff = edge.cycle, uid
        if waited_edges > 0:
            _sample_fields(self.handoff, {"waited_uid_release": min(2, waited_edges)})

    def record_hold_checked(self, edge: EdgeSnapshot, *, before: int, after: int):
        """CK-WAIT on a checked no-fire edge, with post-edge stable low nine bits."""
        if (not edge.reset and not edge.diagnostic and edge.drive != 3 and not edge.request_fire
                and not edge.task_fire and before == after):
            _sample_fields(self.handoff, {"no_fire_hold": edge.drive})

    def _routed_accept(self, edge: EdgeSnapshot, address: int) -> bool:
        return edge.ordinary_accept and ((address >> 6) & 3) == self.bank

    def record_address_checked(self, edge: EdgeSnapshot, *, request: Request):
        """CK-ADDRESS after checking all four segments, reconstruction and reqID bank."""
        # Timing-only requests still undergo structural checks. Neither their
        # bit pattern nor a caller-supplied flag establishes a legal address.
        if type(request) not in SOURCE_WITNESS_TYPES or not request.production_supported:
            return
        address = request.payload.addr
        if self._routed_accept(edge, address):
            _sample_fields(self.address, {
                "same_request_bank": 1,
                **{f"addr_bit_{bit}": (address >> bit) & 1 for bit in ROUTED_BOUNDARY_BITS},
            })

    def record_chi_identity_checked(
        self, edge: EdgeSnapshot, *, address: int, identity, production_supported: bool,
        txn_id_applicable: bool,
    ):
        """CK-CHI-IDENTITY after a full-width comparison on one aligned ordinary UID."""
        if production_supported and txn_id_applicable and self._routed_accept(edge, address):
            _sample_fields(self.chi_identity, {
                f"{field}_msb": (identity[field] >> (width - 1)) & 1
                for field, width in IDENTITY_WIDTHS.items()
            })
            if len({identity[field] for field in IDENTITY_WIDTHS}) == len(IDENTITY_WIDTHS):
                _sample_fields(self.chi_identity, {"distinct_identity_fields": 1})

    def record_payload_checked(
        self, edge: EdgeSnapshot, *, address: int, payload, reference_payload=None,
    ):
        """CK-PAYLOAD after comparing all named fields on a qualified ordinary UID.

        reference_payload, if supplied, is a previously checked legal ordinary
        snapshot from the same fixed-bank domain.
        """
        if not self._routed_accept(edge, address):
            return
        _sample_fields(self.payload, {"size_by_off_relation": int(payload["size"] != (address & 63))})
        if reference_payload is not None:
            changes = [
                index for index, field in enumerate(PAYLOAD_FIELDS)
                if payload[field] != reference_payload[field]
            ]
            if len(changes) == 1:
                _sample_fields(self.payload, {"isolated_field_change": changes[0]})

    def record_local_id_checked(
        self, edge: EdgeSnapshot, *, uid, ordinal: int, address: int,
        req_id_before: int, low_after: int,
    ):
        """CK-ID after full pre-edge and post-edge comparison using independent history."""
        if not edge.ordinary_accept:
            return
        if not self._routed_accept(edge, address):
            self._last_local_id = None
            return
        low_before = req_id_before & 511
        _sample_fields(self.local_id, {"accepted_ordinal": ordinal})
        if self._last_local_id is not None:
            prior_ordinal, prior_cycle, prior_uid, prior_transition = self._last_local_id
            if (prior_ordinal == 512 and ordinal == 513
                    and prior_transition == (511, 0) and (low_before, low_after) == (0, 1)
                    and uid != prior_uid and edge.cycle > prior_cycle):
                _sample_fields(self.local_id, {"fixed_bank_wrap": int(edge.cycle > prior_cycle + 1)})
        self._last_local_id = ordinal, edge.cycle, uid, (low_before, low_after)

    def wrap_counts(self) -> dict[str, int]:
        """Return the formal wrap bins for the current coverage instance."""
        point = next(point for point in self.local_id.report()["points"]
                     if point["name"] == "fixed_bank_wrap")
        return dict(point["counts"])

    def record_reset_checked(self, phase: ResetPhase, *, low_id: int):
        """CK-RESET after the checked, phase-specific real reset snapshot.

        The monitor provides the phase from clock, reset and both handshakes.
        It calls this for the nonzero-history sequence, with first acceptance
        tied to the same UID in the before/after samples.
        """
        if phase == ResetPhase.BEFORE_ASSERTION:
            qualifies = low_id != 0
        elif phase == ResetPhase.FIRST_ACCEPT_AFTER_EDGE:
            qualifies = low_id == 1
        else:
            qualifies = low_id == 0
        if qualifies:
            _sample_fields(self.reset, {"phase": int(phase)})

    def record_reset_interface_checked(
        self, edge: EdgeSnapshot, *, stable_inputs_changed: bool, rising: bool,
    ):
        """CK-RESET-INTERFACE, after checking the electrical snapshot and ordinary ledger."""
        if not edge.reset:
            return
        if stable_inputs_changed and not rising:
            _sample_fields(self.reset_interface, {"changed_inputs": 1})
        if not rising and edge.drive == 2 and not edge.request_fire and not edge.task_fire:
            _sample_fields(self.reset_interface, {"high_window_handshake": 0})
        elif rising and edge.request_fire and edge.task_fire:
            _sample_fields(self.reset_interface, {"high_window_handshake": 1})

    def record_bitpattern_checked(
        self, *, address: int, reference_address: int | None = None,
        payload=None, identity=None, task_ready: bool | None = None,
    ):
        """Sample only compared, stable, isolated diagnostics (CK-ADDRESS/CK-BITPATTERN).

        Optional fields are supplied only for the groups compared from this
        snapshot. reference_address is the checked single-bit contrast.
        """
        _sample_fields(self.bitpattern, {"address_extremes": address, "bank_sweep": (address >> 6) & 3})
        if reference_address is not None:
            changed = address ^ reference_address
            if changed > 0 and changed.bit_count() == 1:
                _sample_fields(self.bitpattern, {"isolated_address_boundary": changed.bit_length() - 1})
        if payload is not None and payload["opcode"] == 127 and (address & 63):
            if {payload[field] for field in PAYLOAD_FIELDS[4:]} == {0, 1}:
                _sample_fields(self.bitpattern, {"known_payload_pattern": 1})
        if identity is not None:
            fields = {identity[field] for field in IDENTITY_WIDTHS}
            if len(fields) == len(IDENTITY_WIDTHS):
                _sample_fields(self.bitpattern, {"known_identity_pattern": 1})
        if task_ready is not None:
            _sample_fields(self.bitpattern, {"structural_handshake": int(task_ready)})
