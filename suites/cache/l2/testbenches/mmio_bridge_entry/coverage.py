"""Functional coverage definitions for the mmio_bridge_entry leaf contract.

The current design and verification specifications define eight behavior groups,
24 requirements, and 26 checkpoints. The 20 checkpoints whose prerequisites can
be observed at the public leaf interface map to the 23 active scenarios. The
six open contract/integration checkpoints stay explicitly outside this leaf
coverage cut.

Each cover point keeps its checkpoint ID in ``description`` so the coverage
definition remains mechanically traceable to the specification. Sampling paths
are implemented separately and must only count observations whose relevant
fields were actually compared.
"""

from dataclasses import dataclass, field

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


def point(name, checkpoint, bins):
    """Build named exact-value bins at the default functional goal."""
    return CoverPointDef(
        name,
        {label: Bin.values(value) for label, value in bins.items()},
        iff=Iff.equals(name + "_valid", True),
        description=checkpoint,
    )


def categories(name, checkpoint, *labels):
    """Build one exact-value bin for each named behavior class."""
    return point(name, checkpoint, {label: label for label in labels})


INGRESS = CoverGroupDef("G-INGRESS", (
    point("request", "C-ENTRY", {
        "read": 4,
        "write_full": 0,
        "write_partial": 1,
    }),
    point("entry_edge", "C-ENTRY", {
        "idle": "idle",
        "accepted": "accepted",
        "blocked": "blocked",
        "successor": "successor",
    }),
    categories(
        "reserved_order",
        "C-ENTRY-DIAG",
        "response_before_txreq",
        "txreq_before_response",
    ),
))

TXREQ = CoverGroupDef("G-TXREQ", (
    point("request_opcode", "C-TXREQ-FIELDS", {"read": 4, "write": 28}),
    point("request_size", "C-TXREQ-FIELDS", {"size0": 0, "size3": 3}),
    point("request_fixed_id", "C-TXREQ-FIELDS", {"id0": 0, "id1": 1}),
    point("request_attributes", "C-TXREQ-FIELDS", {
        "mm_nc_00": "00:310",
        "mm_nc_01": "01:311",
        "mm_nc_10": "10:201",
        "mm_nc_11": "11:201",
    }),
    categories("live_id", "C-TXREQ-FIELDS", "rise", "fall"),
    point("send", "C-TXREQ-EDGE", {
        "first_stalled": "1:0",
        "first_accepted": "1:1",
        "retry_stalled": "0:0",
        "retry_accepted": "0:1",
    }),
))

RETURN = CoverGroupDef("G-RETURN", (
    categories(
        "rxrsp_gate",
        "C-RSP-GATE",
        "first_early",
        "retry_early",
        "invalid",
        "wrong_opcode",
        "match",
        "closed_retry",
    ),
    categories(
        "write_return",
        "C-RSP-WRITE",
        "combined",
        "comp_then_dbid",
        "dbid_then_comp",
    ),
    point("dbid_opcode", "C-RSP-WRITE", {
        "combined": 5,
        "dbid": 6,
        "ordered_dbid": 14,
    }),
    categories(
        "rewrite",
        "C-RSP-REWRITE",
        "dbid_open",
        "dbid_closed",
        "retry_open",
        "retry_closed",
        "denied_open",
        "denied_closed",
    ),
    point("receipt_data_order", "C-RSP-RECEIPT", {
        "before": -1,
        "same": 0,
        "after": 1,
    }),
    point("receipt_consume_order", "C-RSP-RECEIPT", {
        "before": -1,
        "same": 0,
        "after": 1,
    }),
))

CREDIT = CoverGroupDef("G-CREDIT", (
    categories(
        "reissue",
        "C-REISSUE",
        "first",
        "retry_after_grant",
        "successor_first",
    ),
    point("query_type", "C-CREDIT-WAIT", {"low": 0, "high": 15}),
    point("grant_timing", "C-CREDIT-WAIT", {
        name: name
        for name in ("prior_pulse", "same_edge", "waiting", "delayed")
    }),
))

WRITE = CoverGroupDef("G-WRITE", (
    point("write_transfer", "C-TXDAT-EDGE", {"stalled": 0, "accepted": 1}),
    point("completion_txdat_order", "C-TXDAT-EDGE", {
        "before": -1,
        "same": 0,
        "after": 1,
    }),
    categories(
        "dbid_ready",
        "C-TXDAT-EDGE",
        "ready_at_dbid",
        "blocked_at_dbid",
    ),
    point("write_lane", "C-TXDAT-BYTES", {
        f"lane_{lane}": lane
        for lane in range(4)
    }),
    point("write_mask", "C-TXDAT-BYTES", {"all": 255, "sparse": 165}),
    categories("txdat_diagnostic", "C-TXDAT-BYTES", "zero_mask", "corrupt"),
    point("write_address_bit5", "C-TXDAT-BYTES", {"low": 0, "high": 1}),
    point("write_opcode", "C-TXDAT-BYTES", {"full": 0, "partial": 1}),
), crosses=(CrossDef("lane_mask", ("write_lane", "write_mask")),))

READ = CoverGroupDef("G-READ", (
    categories(
        "rxdat_edge",
        "C-RXDAT-EDGE",
        "early_first",
        "early_retry",
        "held_first",
        "held_retry",
        "accepted_first",
        "accepted_retry",
        "accepted_after_receipt",
    ),
    point("dat_error", "C-RX-ERROR-SOURCES", {
        f"err{err}": err
        for err in range(4)
    }),
    point("rsp_error", "C-RX-ERROR-SOURCES", {
        f"err{err}": err
        for err in range(4)
    }),
    point("check_flip", "C-RX-ERROR-SOURCES", {"selected": 1, "unselected": 0}),
    point("poison_bit", "C-RX-ERROR-SOURCES", {
        f"bit{bit}": 1 << bit
        for bit in range(4)
    }),
    categories(
        "error_priority",
        "C-RX-ERROR-PRIORITY",
        "simultaneous",
        "response_first",
        "sticky_denied",
        "clean_successor",
    ),
    point("read_lane", "C-RXDAT-LANE", {
        f"lane_{lane}": lane
        for lane in range(4)
    }),
))

RESULT = CoverGroupDef("G-RESULT", (
    categories(
        "release",
        "C-RELEASE",
        "read_receipt_before",
        "read_receipt_same",
        "read_receipt_after",
        "write",
    ),
    point("presentation", "C-PRESENT", {
        name: name
        for name in (
            "read_awaits_receipt",
            "write_missing_completion",
            "write_missing_txdat",
            "write_missing_dbid_and_txdat",
            "write_presented",
        )
    }),
    point("consume", "C-CONSUME", {
        "write_stalled": "0:0",
        "write_accepted": "0:1",
        "read_stalled": "1:0",
        "read_accepted": "1:1",
    }),
))

RESET = CoverGroupDef("G-RESET", (
    categories(
        "reset_edge",
        "C-RESET-LOCAL",
        "high_with_offer",
        "new_uid_complete",
    ),
    point("reset_history", "C-RESET-LOCAL", {
        "idle": "idle",
        "txreq": "txreq",
        "txdat": "txdat",
        "credit": "credit",
        "receipt": "receipt",
        "response": "response",
    }),
))

GROUPS = (INGRESS, TXREQ, RETURN, CREDIT, WRITE, READ, RESULT, RESET)

# Active checkpoints to the verification scenarios that exercise them. A
# checkpoint may have multiple active scenarios when the requirement is split
# into distinct legal histories at the same observation point.
ACTIVE_CHECKPOINT_SCENARIOS = {
    "C-ENTRY": ("S-ENTRY",),
    "C-ENTRY-DIAG": ("S-ENTRY-RESERVED",),
    "C-TXREQ-FIELDS": ("S-TXREQ-FIELDS", "S-TXREQ-ID-LIVE"),
    "C-TXREQ-EDGE": ("S-TXREQ-EDGE",),
    "C-RSP-GATE": ("S-RSP-GATE",),
    "C-RSP-WRITE": ("S-RSP-WRITE",),
    "C-RSP-RECEIPT": ("S-RSP-RECEIPT",),
    "C-RSP-REWRITE": ("S-RSP-REWRITE",),
    "C-CREDIT-WAIT": ("S-CREDIT-WAIT",),
    "C-REISSUE": ("S-REISSUE",),
    "C-TXDAT-EDGE": ("S-TXDAT-EDGE",),
    "C-TXDAT-BYTES": ("S-TXDAT-BYTES",),
    "C-RXDAT-EDGE": ("S-RXDAT-EDGE", "S-RXDAT-HOLD"),
    "C-RXDAT-LANE": ("S-RXDAT-LANE",),
    "C-RX-ERROR-SOURCES": ("S-RX-ERROR-DAT", "S-RX-ERROR-RSP"),
    "C-RX-ERROR-PRIORITY": ("S-RX-ERROR-PRIORITY",),
    "C-PRESENT": ("S-PRESENT",),
    "C-CONSUME": ("S-CONSUME",),
    "C-RELEASE": ("S-RELEASE",),
    "C-RESET-LOCAL": ("S-RESET-LOCAL",),
}

# These checkpoints require independent contract or parent-level evidence and
# therefore have no credited bins at this leaf cut.
OPEN_CHECKPOINTS = {
    "C-LEGAL-INPUT": "S-LEGAL-INPUT",
    "C-PARENT-CREDIT-ID": "S-PARENT-CREDIT-ID",
    "C-PARENT-PROGRESS": "S-PARENT-PROGRESS",
    "C-PARENT-RETURN": "S-PARENT-RETURN",
    "C-PROTOCOL-FIELDS": "S-PROTOCOL-FIELDS",
    "C-RESET-ISOLATION": "S-RESET-ISOLATION",
}

# Group-level traceability is checked below without claiming dynamic coverage.
GROUP_REQUIREMENTS = {
    "G-INGRESS": (
        "MMIO-ENTRY-ACCEPT",
        "MMIO-ENTRY-DIAG",
        "MMIO-LEGAL-INPUT",
    ),
    "G-TXREQ": ("MMIO-TXREQ-FIELDS", "MMIO-TXREQ-ACCEPT"),
    "G-RETURN": (
        "MMIO-RXRSP-GATE",
        "MMIO-RXRSP-DECODE",
        "MMIO-RXRSP-REWRITE",
        "MMIO-PARENT-RETURN",
    ),
    "G-CREDIT": (
        "MMIO-CREDIT-WAIT",
        "MMIO-CREDIT-REISSUE",
        "MMIO-PARENT-CREDIT-ID",
    ),
    "G-WRITE": (
        "MMIO-TXDAT-ACCEPT",
        "MMIO-TXDAT-LANE",
        "MMIO-PROTOCOL-FIELDS",
    ),
    "G-READ": (
        "MMIO-RXDAT-ACCEPT",
        "MMIO-RXDAT-LANE",
        "MMIO-RX-ERRORS",
    ),
    "G-RESULT": (
        "MMIO-UPSTREAM-PRESENT",
        "MMIO-UPSTREAM-CONSUME",
        "MMIO-RELEASE",
        "MMIO-PARENT-PROGRESS",
    ),
    "G-RESET": ("MMIO-RESET-LOCAL", "MMIO-RESET-ISOLATION"),
}

GROUP_CHECKPOINTS = {
    "G-INGRESS": ("C-ENTRY", "C-ENTRY-DIAG", "C-LEGAL-INPUT"),
    "G-TXREQ": ("C-TXREQ-FIELDS", "C-TXREQ-EDGE"),
    "G-RETURN": (
        "C-RSP-GATE",
        "C-RSP-WRITE",
        "C-RSP-RECEIPT",
        "C-RSP-REWRITE",
        "C-PARENT-RETURN",
    ),
    "G-CREDIT": (
        "C-CREDIT-WAIT",
        "C-REISSUE",
        "C-PARENT-CREDIT-ID",
    ),
    "G-WRITE": (
        "C-TXDAT-EDGE",
        "C-TXDAT-BYTES",
        "C-PROTOCOL-FIELDS",
    ),
    "G-READ": (
        "C-RXDAT-EDGE",
        "C-RXDAT-LANE",
        "C-RX-ERROR-SOURCES",
        "C-RX-ERROR-PRIORITY",
    ),
    "G-RESULT": (
        "C-PRESENT",
        "C-CONSUME",
        "C-RELEASE",
        "C-PARENT-PROGRESS",
    ),
    "G-RESET": ("C-RESET-LOCAL", "C-RESET-ISOLATION"),
}

defined_checkpoints = tuple(
    definition.description
    for group in GROUPS
    for definition in group.points
)
assert set(defined_checkpoints) == set(ACTIVE_CHECKPOINT_SCENARIOS)
assert set(GROUP_REQUIREMENTS) == {group.name for group in GROUPS}
assert set(GROUP_CHECKPOINTS) == {group.name for group in GROUPS}
assert set(ACTIVE_CHECKPOINT_SCENARIOS).isdisjoint(OPEN_CHECKPOINTS)
assert set(GROUP_CHECKPOINTS["G-INGRESS"]).issuperset({"C-ENTRY", "C-ENTRY-DIAG", "C-LEGAL-INPUT"})


# Sampling contract: one observer per simulator instance. It consumes the
# monitor's immutable full DUT snapshots and the checkpoint IDs whose actual
# comparisons passed for that observation. Ordinary cycles use N-/N+.
# Prefixes of the five valid/ready channels in the DUT wrapper.
REQ = "io_req"
TXREQ_PORT = "io_chi_tx_req"
TXDAT_PORT = "io_chi_tx_dat"
RXDAT_PORT = "io_chi_rx_dat"
RESP = "io_resp"
RSP = "io_chi_rx_rsp"
TXREQ_FIELDS = (
    "txnID",
    "opcode",
    "size",
    "addr",
    "allowRetry",
    "order",
    "pCrdType",
    "memAttr_device",
    "memAttr_ewa",
)
QUERY = "io_pCrd_query_valid"
GRANT = "io_pCrd_grant"
WAIT_RECEIPT = "io_waitOnReadReceipt"
RXDAT_FIELDS = ("data", "dataCheck", "poison", "respErr")
ORDER_NAMES = {-1: "before", 0: "same", 1: "after"}


def relative_order(left, right):
    return (left > right) - (left < right)


def fire(pins, port):
    return bool(pins[port + "_valid"] and pins[port + "_ready"])


def bits(pins, port, field_name):
    return pins[port + "_bits_" + field_name]


@dataclass
class EntryHistory:
    """A generation whose UID is its actual nonreset acceptance edge."""

    uid: int
    request: dict
    sends: list = field(default_factory=list)
    txdat: int | None = None
    rxdat: int | None = None
    consumed: int | None = None
    completion: int | None = None
    completion_opcode: int | None = None
    dbid: int | None = None
    receipt: int | None = None
    retry_ack: int | None = None
    grant: int | None = None
    released: int | None = None
    release_class: str | None = None
    live_id_changed: bool = False
    rxdat_pins: dict | None = None
    stalled_rxdat: tuple | None = None
    rxdat_hold_ok: bool = True
    rsp_errors: list = field(default_factory=list)
    dbid_opcode: int | None = None
    error_observed: set = field(default_factory=set)
    follows_reset: bool = False

    @property
    def opcode(self):
        return self.request["io_req_bits_opcode"]

    @property
    def is_read(self):
        return self.opcode == 4

    @property
    def is_write(self):
        return self.opcode in (0, 1)


class CoverageMonitor:
    """Single consumer for checked DUT observations and per-entry history.

    Call ``sample_cycle`` once per rising edge, after the checker has consumed
    the same N-/N+ snapshots. Include a checkpoint only when its relevant
    fields and phase were compared successfully. Pass an empty set on
    unchecked cycles so event history still advances.
    """

    def __init__(self, *, capture=True):
        self.definitions = {definition.name: definition for definition in GROUPS}
        self.groups = {
            name: definition.instantiate(
                "mmio_bridge_entry." + name,
                capture=capture,
            )
            for name, definition in self.definitions.items()
        }
        self.entry = None
        self.previous = None
        self.last_edge = None
        self.unclaimed_grant = None
        self.awaiting_recovery = False

    def _sample(self, group, **values):
        # Toffee evaluates the group schema on every call. Only the points
        # defined by this event may contribute to that sample or its crosses.
        sample = {}
        for definition in self.definitions[group].points:
            sample[definition.name] = values.get(definition.name)
            sample[definition.name + "_valid"] = definition.name in values
        self.groups[group].sample(sample)

    def sample_cycle(self, edge, before, after, *, checked):
        if self.last_edge is not None and edge <= self.last_edge:
            raise ValueError(
                "coverage requires one chronological sample per rising edge"
            )
        self.last_edge = edge
        if before["reset"] or after["reset"]:
            if (
                before["reset"]
                and after["reset"]
                and fire(before, REQ)
                and "C-RESET-LOCAL" in checked
                and self._reset_qualifications(after)
            ):
                self._sample("G-RESET", reset_edge="high_with_offer")
            self.entry = self.previous = self.unclaimed_grant = None
            return

        entry = self.entry
        accepted = fire(before, REQ)
        if "C-ENTRY" in checked:
            self._sample_entry(edge, before, after, accepted)

        if entry is not None:
            self._observe_active(edge, before, after, entry, checked)
            if not before["io_req_ready"] and after["io_req_ready"]:
                entry.released = edge
                self.previous = entry
                self.entry = None

        if accepted:
            if (
                "C-RELEASE" in checked
                and self.previous is not None
                and self.previous.released == edge - 1
                and self.previous.release_class
            ):
                self._sample(
                    "G-RESULT",
                    release=self.previous.release_class,
                )
            self.entry = EntryHistory(
                edge,
                dict(before),
                follows_reset=self.awaiting_recovery,
            )
            self.awaiting_recovery = False

        if (
            before[GRANT]
            and not before[QUERY]
            and (entry is None or entry.grant != edge)
        ):
            self.unclaimed_grant = edge

    def _sample_entry(self, edge, before, after, accepted):
        ready = before["io_req_ready"]
        valid = before["io_req_valid"]
        if accepted and not after["io_req_ready"]:
            opcode = bits(before, REQ, "opcode")
            if opcode in (0, 1, 4) and after["io_isRead"] == int(opcode == 4):
                successor = (
                    self.previous is not None
                    and self.previous.released == edge - 1
                )
                self._sample(
                    "G-INGRESS",
                    request=opcode,
                    entry_edge="successor" if successor else "accepted",
                )
        elif valid and not ready:
            self._sample("G-INGRESS", entry_edge="blocked")
        elif ready and not valid:
            self._sample("G-INGRESS", entry_edge="idle")

    def _observe_active(self, edge, before, after, entry, checked):
        self._record_events(edge, before, after, entry)

        if "C-TXREQ-FIELDS" in checked:
            self._sample_txreq_fields(edge, before, entry)
        if "C-TXREQ-EDGE" in checked and entry.is_read:
            self._sample_txreq_edge(before, after, entry)
        if "C-TXDAT-EDGE" in checked and entry.is_write:
            self._sample_txdat_edge(edge, before, after, entry)
        if "C-RSP-RECEIPT" in checked and entry.is_read:
            self._sample_receipt(edge, entry)
        if (
            "C-RXDAT-LANE" in checked
            and entry.is_read
            and entry.rxdat is not None
            and entry.consumed == edge
            and entry.rxdat < edge
        ):
            self._sample(
                "G-READ",
                read_lane=(bits(entry.request, REQ, "address") >> 3) & 3,
            )
        if "C-RESET-LOCAL" in checked and entry.follows_reset:
            complete_read = (
                entry.is_read
                and entry.rxdat is not None
                and entry.receipt is not None
            )
            complete_write = (
                entry.is_write
                and entry.txdat is not None
                and entry.completion is not None
            )
            if (
                not before["io_req_ready"]
                and after["io_req_ready"]
                and len(entry.sends) == 1
                and entry.consumed is not None
                and (complete_read or complete_write)
            ):
                self._sample("G-RESET", reset_edge="new_uid_complete")
        if "C-REISSUE" in checked and (entry.is_read or entry.is_write):
            self._sample_reissue(edge, before, entry)
        if "C-RELEASE" in checked:
            self._record_release(before, after, entry)
        if "C-RSP-GATE" in checked and entry.is_read:
            self._sample_rsp_gate(edge, before, after, entry)
        if "C-RSP-WRITE" in checked and entry.is_write:
            self._sample_write_return(edge, entry)
        if "C-RSP-REWRITE" in checked:
            self._sample_rewrite(before, after, entry)
        if "C-RXDAT-EDGE" in checked and entry.is_read:
            self._sample_rxdat_edge(edge, before, after, entry)
        if (
            "C-TXDAT-BYTES" in checked
            and entry.is_write
            and entry.txdat == edge
        ):
            self._sample_write_bytes(before, entry)
        if checked.intersection(
            ("C-RX-ERROR-SOURCES", "C-RX-ERROR-PRIORITY")
        ):
            self._sample_errors(before, after, entry, checked)

        if "C-ENTRY-DIAG" in checked and entry.opcode == 15:
            if (
                entry.consumed is not None
                and len(entry.sends) == 1
                and entry.txdat is None
                and after["io_req_ready"]
                and edge == max(entry.consumed, entry.sends[0])
            ):
                if entry.consumed < entry.sends[0]:
                    self._sample(
                        "G-INGRESS",
                        reserved_order="response_before_txreq",
                    )
                elif entry.sends[0] < entry.consumed:
                    self._sample(
                        "G-INGRESS",
                        reserved_order="txreq_before_response",
                    )
        if "C-CREDIT-WAIT" in checked and entry.is_read:
            self._sample_credit(edge, before, after, entry)
        if "C-PRESENT" in checked:
            self._sample_presentation(before, after, entry)
        if "C-CONSUME" in checked and (entry.is_read or entry.is_write):
            if before["io_resp_valid"]:
                ready = before["io_resp_ready"]
                if not ready or not after["io_resp_valid"]:
                    self._sample(
                        "G-RESULT",
                        consume=f"{bits(before, RESP, 'opcode')}:{ready}",
                    )

    @staticmethod
    def _record_events(edge, before, after, entry):
        was_sent = bool(entry.sends) and (
            entry.retry_ack is None or entry.sends[-1] > entry.retry_ack
        )
        if fire(before, TXREQ_PORT):
            entry.sends.append(edge)
        if fire(before, TXDAT_PORT) and entry.txdat is None:
            entry.txdat = edge
        if before["io_chi_rx_dat_valid"]:
            payload = tuple(
                bits(before, RXDAT_PORT, field_name)
                for field_name in RXDAT_FIELDS
            )
            if entry.stalled_rxdat is not None:
                entry.rxdat_hold_ok &= payload == entry.stalled_rxdat
            elif not before["io_chi_rx_dat_ready"]:
                entry.stalled_rxdat = payload
        elif entry.stalled_rxdat is not None:
            entry.rxdat_hold_ok = False
        if fire(before, RXDAT_PORT) and entry.rxdat is None:
            entry.rxdat = edge
            entry.rxdat_pins = dict(before)
        if fire(before, RESP) and entry.consumed is None:
            entry.consumed = edge

        if (
            entry.is_read
            and before[WAIT_RECEIPT]
            and not after[WAIT_RECEIPT]
        ):
            if before["io_chi_rx_rsp_valid"]:
                opcode = bits(before, RSP, "opcode")
                if opcode == 8 and entry.receipt is None:
                    entry.receipt = edge
                elif opcode == 3:
                    entry.retry_ack = edge
                    entry.grant = edge if before[GRANT] else None
        if before[QUERY] and before[GRANT] and not after[QUERY]:
            entry.grant = edge

        if (
            was_sent
            and before["io_chi_rx_rsp_valid"]
            and (entry.retry_ack is None or entry.retry_ack != edge)
        ):
            opcode = bits(before, RSP, "opcode")
            if (
                (entry.is_read and before[WAIT_RECEIPT] and opcode == 4)
                or (entry.is_write and opcode in (4, 5))
            ):
                entry.rsp_errors.append(
                    (edge, bits(before, RSP, "respErr"))
                )
        if was_sent and entry.is_write and before["io_chi_rx_rsp_valid"]:
            opcode = bits(before, RSP, "opcode")
            if opcode in (4, 5) and entry.completion is None:
                entry.completion = edge
                entry.completion_opcode = opcode
            if (
                opcode in (5, 6, 14)
                and entry.dbid is None
                and after["io_chi_tx_dat_valid"]
            ):
                entry.dbid = edge
                entry.dbid_opcode = opcode

    def _sample_credit(self, edge, before, after, entry):
        if before[QUERY]:
            self._sample(
                "G-CREDIT",
                query_type=bits(before, "io_pCrd_query", "pCrdType"),
            )
            if entry.grant == edge and not after[QUERY]:
                self._sample("G-CREDIT", grant_timing="delayed")
            elif not before[GRANT] and after[QUERY]:
                self._sample("G-CREDIT", grant_timing="waiting")
        if entry.retry_ack == edge:
            if (
                entry.grant == edge
                and not after[QUERY]
                and after["io_chi_tx_req_valid"]
            ):
                self._sample("G-CREDIT", grant_timing="same_edge")
            elif self.unclaimed_grant is not None and after[QUERY]:
                self._sample("G-CREDIT", grant_timing="prior_pulse")
            self.unclaimed_grant = None

    def _sample_presentation(self, before, after, entry):
        if entry.is_read:
            if (
                after["io_resp_valid"]
                and after[WAIT_RECEIPT]
                and entry.rxdat is not None
            ):
                self._sample(
                    "G-RESULT",
                    presentation="read_awaits_receipt",
                )
            return
        if not entry.is_write:
            return
        if after["io_resp_valid"]:
            if (
                not before["io_resp_valid"]
                and entry.txdat is not None
                and entry.completion is not None
            ):
                self._sample(
                    "G-RESULT",
                    presentation="write_presented",
                )
        elif entry.consumed is None:
            if entry.completion is None and entry.txdat is not None:
                self._sample(
                    "G-RESULT",
                    presentation="write_missing_completion",
                )
            elif entry.completion is not None and entry.txdat is None:
                suffix = (
                    "txdat"
                    if entry.dbid is not None
                    else "dbid_and_txdat"
                )
                self._sample(
                    "G-RESULT",
                    presentation="write_missing_" + suffix,
                )

    def _sample_reissue(self, edge, before, entry):
        if not entry.sends or entry.sends[-1] != edge:
            return
        retry_allowed = bits(before, TXREQ_PORT, "allowRetry")
        credit_type = bits(before, TXREQ_PORT, "pCrdType")
        if len(entry.sends) == 1 and retry_allowed and not credit_type:
            self._sample("G-CREDIT", reissue="first")
            if self.previous is not None and len(self.previous.sends) == 2:
                self._sample("G-CREDIT", reissue="successor_first")
        if (
            len(entry.sends) == 2
            and not retry_allowed
            and entry.grant is not None
            and entry.grant < edge
        ):
            self._sample("G-CREDIT", reissue="retry_after_grant")

    @staticmethod
    def _record_release(before, after, entry):
        if (
            before["io_req_ready"]
            or not after["io_req_ready"]
            or not before["io_req_valid"]
        ):
            return
        if entry.consumed is None or after[WAIT_RECEIPT]:
            return
        if entry.is_read and entry.receipt is not None:
            order = relative_order(entry.receipt, entry.consumed)
            entry.release_class = "read_receipt_" + ORDER_NAMES[order]
        elif (
            entry.is_write
            and entry.txdat is not None
            and entry.completion is not None
        ):
            entry.release_class = "write"

    def _sample_rsp_gate(self, edge, before, after, entry):
        valid = before["io_chi_rx_rsp_valid"]
        opcode = bits(before, RSP, "opcode")
        if (
            valid
            and opcode == 8
            and entry.sends
            and entry.sends[-1] == edge
        ):
            if not before[WAIT_RECEIPT] and after[WAIT_RECEIPT]:
                when = "first" if len(entry.sends) == 1 else "retry"
                self._sample("G-RETURN", rxrsp_gate=when + "_early")
        elif before[WAIT_RECEIPT]:
            if entry.receipt == edge:
                self._sample("G-RETURN", rxrsp_gate="match")
            elif after[WAIT_RECEIPT]:
                if not valid and opcode == 8:
                    self._sample("G-RETURN", rxrsp_gate="invalid")
                elif valid and opcode == 0:
                    self._sample("G-RETURN", rxrsp_gate="wrong_opcode")
        elif (
            entry.receipt is not None
            and valid
            and opcode == 3
            and before["io_resp_valid"]
            and not before["io_resp_ready"]
            and not after[QUERY]
            and not after["io_chi_tx_req_valid"]
        ):
            self._sample("G-RETURN", rxrsp_gate="closed_retry")

    def _sample_write_return(self, edge, entry):
        events = (entry.txdat, entry.completion, entry.dbid)
        if None in events or edge != max(events):
            return
        order = relative_order(entry.completion, entry.dbid)
        label = {
            -1: "comp_then_dbid",
            0: "combined",
            1: "dbid_then_comp",
        }[order]
        self._sample(
            "G-RETURN",
            write_return=label,
            dbid_opcode=entry.dbid_opcode,
        )

    def _sample_rewrite(self, before, after, entry):
        if not before["io_chi_rx_rsp_valid"]:
            return
        opcode = bits(before, RSP, "opcode")
        if (
            entry.is_write
            and before["io_chi_tx_dat_valid"]
            and after["io_chi_tx_dat_valid"]
            and not before["io_chi_tx_dat_ready"]
        ):
            if opcode in (6, 14):
                fields = ("tgtID", "txnID", "traceTag")
                old, new = (
                    tuple(
                        bits(snapshot, TXDAT_PORT, field_name)
                        for field_name in fields
                    )
                    for snapshot in (before, after)
                )
                offered = tuple(
                    bits(before, RSP, field_name)
                    for field_name in ("srcID", "dbID", "traceTag")
                )
                if offered != old and new in (old, offered):
                    effect = "open" if new == offered else "closed"
                    self._sample("G-RETURN", rewrite="dbid_" + effect)
            elif opcode == 3 and not before[GRANT]:
                old, new = (
                    bits(snapshot, TXDAT_PORT, "tgtID")
                    for snapshot in (before, after)
                )
                offered = bits(before, RSP, "srcID")
                if offered != old and new in (old, offered):
                    if (new == offered) == bool(after[QUERY]):
                        effect = "open" if after[QUERY] else "closed"
                        self._sample(
                            "G-RETURN",
                            rewrite="retry_" + effect,
                        )
        elif (
            entry.is_read
            and opcode == 4
            and bits(before, RSP, "respErr") == 2
            and before["io_resp_valid"]
            and after["io_resp_valid"]
            and not before["io_resp_ready"]
            and not bits(before, RESP, "denied")
        ):
            denied = bool(bits(after, RESP, "denied"))
            if denied == bool(before[WAIT_RECEIPT]):
                self._sample(
                    "G-RETURN",
                    rewrite="denied_open" if denied else "denied_closed",
                )

    def _sample_rxdat_edge(self, edge, before, after, entry):
        if not before["io_chi_rx_dat_valid"] or not entry.sends:
            return
        attempt = "first" if len(entry.sends) == 1 else "retry"
        if (
            entry.sends[-1] == edge
            and not before["io_chi_rx_dat_ready"]
            and after["io_chi_rx_dat_ready"]
        ):
            self._sample("G-READ", rxdat_edge="early_" + attempt)
        if entry.rxdat == edge and not after["io_chi_rx_dat_ready"]:
            self._sample("G-READ", rxdat_edge="accepted_" + attempt)
            if entry.receipt is not None and entry.receipt < edge:
                self._sample(
                    "G-READ",
                    rxdat_edge="accepted_after_receipt",
                )
            if entry.stalled_rxdat is not None and entry.rxdat_hold_ok:
                self._sample("G-READ", rxdat_edge="held_" + attempt)

    def _sample_write_bytes(self, before, entry):
        address = bits(entry.request, REQ, "address")
        lane = (address >> 3) & 3
        be = bits(before, TXDAT_PORT, "be")
        mask = (be >> (8 * lane)) & 255
        if be == 0 and bits(entry.request, REQ, "mask") == 0:
            self._sample("G-WRITE", txdat_diagnostic="zero_mask")
        if bits(entry.request, REQ, "corrupt"):
            if (
                bits(before, TXDAT_PORT, "respErr") == 2
                and bits(before, TXDAT_PORT, "poison") == 15
            ):
                self._sample("G-WRITE", txdat_diagnostic="corrupt")
        elif (
            mask in (165, 255)
            and mask == bits(entry.request, REQ, "mask")
            and be == mask << (8 * lane)
        ):
            self._sample(
                "G-WRITE",
                write_lane=lane,
                write_mask=mask,
                write_address_bit5=bits(before, TXDAT_PORT, "dataID") >> 1,
                write_opcode=entry.opcode,
            )

    def _sample_errors(self, before, after, entry, checked):
        if before["io_resp_valid"]:
            actual = before
        elif after["io_resp_valid"]:
            actual = after
        else:
            return
        ready = checked.difference(entry.error_observed)
        if "C-RX-ERROR-SOURCES" in ready:
            self._sample_error_sources(actual, entry)
            entry.error_observed.add("C-RX-ERROR-SOURCES")
        if (
            "C-RX-ERROR-PRIORITY" in ready
            and entry.is_read
            and entry.rxdat_pins
        ):
            self._sample_error_priority(actual, entry)
            entry.error_observed.add("C-RX-ERROR-PRIORITY")

    def _sample_error_sources(self, actual, entry):
        flags = (
            bits(actual, RESP, "denied"),
            bits(actual, RESP, "corrupt"),
        )
        if entry.is_write and len(entry.rsp_errors) == 1:
            error = entry.rsp_errors[0][1]
            if flags == (int(error >= 2), 0):
                self._sample("G-READ", rsp_error=error)
        elif entry.is_read and entry.rxdat_pins and not entry.rsp_errors:
            pins = entry.rxdat_pins
            error = bits(pins, RXDAT_PORT, "respErr")
            poison = bits(pins, RXDAT_PORT, "poison")
            data = bits(pins, RXDAT_PORT, "data")
            expected_check = sum(
                int(byte.bit_count() % 2 == 0) << index
                for index, byte in enumerate(data.to_bytes(32, "little"))
            )
            mismatch = (
                bits(pins, RXDAT_PORT, "dataCheck") ^ expected_check
            )
            if not mismatch and not poison:
                expected = (
                    (0, 0),
                    (0, 0),
                    (0, 1),
                    (1, 1),
                )[error]
                if flags == expected:
                    self._sample("G-READ", dat_error=error)
            elif not error and flags == (0, 1):
                if not poison and mismatch.bit_count() == 1:
                    lane = (
                        bits(entry.request, REQ, "address") >> 3
                    ) & 3
                    byte_index = (mismatch.bit_length() - 1) // 8
                    self._sample(
                        "G-READ",
                        check_flip=int(byte_index == lane),
                    )
                elif not mismatch and poison.bit_count() == 1:
                    self._sample("G-READ", poison_bit=poison)

    def _sample_error_priority(self, actual, entry):
        dat_error = bits(entry.rxdat_pins, RXDAT_PORT, "respErr")
        flags = (
            bits(actual, RESP, "denied"),
            bits(actual, RESP, "corrupt"),
        )
        if len(entry.rsp_errors) == 1:
            edge, rsp_error = entry.rsp_errors[0]
            if rsp_error == 0 and dat_error == 3:
                if edge == entry.rxdat and flags == (0, 1):
                    self._sample(
                        "G-READ",
                        error_priority="simultaneous",
                    )
                elif edge < entry.rxdat and flags == (1, 1):
                    self._sample(
                        "G-READ",
                        error_priority="response_first",
                    )
            elif (
                edge < entry.rxdat
                and rsp_error == 2
                and dat_error == 0
                and flags == (1, 0)
            ):
                self._sample(
                    "G-READ",
                    error_priority="sticky_denied",
                )
        elif not entry.rsp_errors and self.previous and self.previous.rsp_errors:
            old = self.previous
            old_error = old.rsp_errors[0][1] >= 2 or (
                old.rxdat_pins is not None
                and bits(old.rxdat_pins, RXDAT_PORT, "respErr") >= 2
            )
            if old_error and not dat_error and flags == (0, 0):
                self._sample(
                    "G-READ",
                    error_priority="clean_successor",
                )

    def _sample_txreq_fields(self, edge, before, entry):
        if not (entry.is_read or entry.is_write):
            return
        if entry.sends != [edge]:
            return
        if entry.live_id_changed or not bits(
            before, TXREQ_PORT, "allowRetry"
        ):
            return
        opcode = bits(before, TXREQ_PORT, "opcode")
        size = bits(before, TXREQ_PORT, "size")
        mm = bits(entry.request, REQ, "user_memBackType_MM")
        nc = bits(entry.request, REQ, "user_memPageType_NC")
        order = bits(before, TXREQ_PORT, "order")
        device = bits(before, TXREQ_PORT, "memAttr_device")
        ewa = bits(before, TXREQ_PORT, "memAttr_ewa")
        values = {
            "request_opcode": opcode,
            "request_attributes": f"{mm}{nc}:{order}{device}{ewa}",
        }
        if size in (0, 3):
            values["request_size"] = size
        if before["io_id"] == entry.request["io_id"]:
            values["request_fixed_id"] = bits(
                before, TXREQ_PORT, "txnID"
            )
        self._sample("G-TXREQ", **values)

    def sample_live_id(self, before, after, *, checked):
        """Observe combinational TXREQ ID propagation between rising edges."""
        entry = self.entry
        if (
            entry is None
            or entry.sends
            or not (entry.is_read or entry.is_write)
            or before["reset"]
            or after["reset"]
        ):
            return
        if before["io_id"] == after["io_id"]:
            return
        entry.live_id_changed = True
        if "C-TXREQ-FIELDS" not in checked:
            return
        fields = TXREQ_FIELDS[1:]
        if not all(
            snapshot["io_chi_tx_req_valid"]
            and not snapshot["io_chi_tx_req_ready"]
            and bits(snapshot, TXREQ_PORT, "txnID") == snapshot["io_id"]
            for snapshot in (before, after)
        ):
            return
        if all(
            bits(before, TXREQ_PORT, field_name)
            == bits(after, TXREQ_PORT, field_name)
            for field_name in fields
        ):
            direction = "rise" if after["io_id"] else "fall"
            self._sample("G-TXREQ", live_id=direction)

    def _sample_txreq_edge(self, before, after, entry):
        if not before["io_chi_tx_req_valid"]:
            return
        accepted = bool(before["io_chi_tx_req_ready"])
        if before["io_chi_rx_dat_ready"] or before[WAIT_RECEIPT]:
            return
        if accepted:
            if after["io_chi_tx_req_valid"]:
                return
        elif not after["io_chi_tx_req_valid"]:
            return
        allowed = bits(before, TXREQ_PORT, "allowRetry")
        if (allowed and entry.retry_ack is None) or (
            not allowed and entry.grant is not None
        ):
            self._sample("G-TXREQ", send=f"{allowed}:{int(accepted)}")

    def _sample_txdat_edge(self, edge, before, after, entry):
        if (
            before["io_chi_tx_dat_valid"]
            and not before["io_chi_tx_dat_ready"]
            and after["io_chi_tx_dat_valid"]
        ):
            self._sample("G-WRITE", write_transfer=0)
        elif entry.txdat == edge and not after["io_chi_tx_dat_valid"]:
            self._sample("G-WRITE", write_transfer=1)
        if (
            entry.dbid == edge
            and not before["io_chi_tx_dat_valid"]
            and entry.txdat is None
        ):
            label = (
                "ready_at_dbid"
                if before["io_chi_tx_dat_ready"]
                else "blocked_at_dbid"
            )
            self._sample("G-WRITE", dbid_ready=label)
        if entry.completion_opcode == 4 and entry.txdat is not None:
            if edge == max(entry.completion, entry.txdat):
                order = relative_order(entry.completion, entry.txdat)
                self._sample(
                    "G-WRITE",
                    completion_txdat_order=order,
                )

    def _sample_receipt(self, edge, entry):
        if entry.receipt is None:
            return
        values = {}
        if entry.rxdat is not None and edge == max(
            entry.receipt, entry.rxdat
        ):
            values["receipt_data_order"] = relative_order(
                entry.receipt,
                entry.rxdat,
            )
        if entry.consumed is not None and edge == max(
            entry.receipt, entry.consumed
        ):
            values["receipt_consume_order"] = relative_order(
                entry.receipt,
                entry.consumed,
            )
        if values:
            self._sample("G-RETURN", **values)

    @staticmethod
    def _reset_qualifications(pins):
        quiescent = (
            "io_resp_valid",
            "io_chi_tx_req_valid",
            "io_chi_tx_dat_valid",
            "io_chi_rx_dat_ready",
            QUERY,
            WAIT_RECEIPT,
            "io_isRead",
        )
        return pins["io_req_ready"] and not any(
            pins[name] for name in quiescent
        )

    def sample_reset(self, before, after, *, checked):
        """Consume a checked asynchronous reset assertion."""
        if before["reset"] or not after["reset"]:
            return
        if (
            "C-RESET-LOCAL" in checked
            and self._reset_qualifications(after)
        ):
            label = None
            if self.entry is None and before["io_req_ready"]:
                label = "idle"
            elif before[QUERY]:
                label = "credit"
            elif (
                before["io_resp_valid"]
                and not before["io_resp_ready"]
            ):
                label = "response"
            elif (
                before["io_chi_tx_req_valid"]
                and not before["io_chi_tx_req_ready"]
            ):
                label = "txreq"
            elif (
                before["io_chi_tx_dat_valid"]
                and not before["io_chi_tx_dat_ready"]
            ):
                label = "txdat"
            elif before[WAIT_RECEIPT]:
                label = "receipt"
            if label is not None:
                self._sample("G-RESET", reset_history=label)
            self.awaiting_recovery = True
        self.entry = self.previous = self.unclaimed_grant = None
