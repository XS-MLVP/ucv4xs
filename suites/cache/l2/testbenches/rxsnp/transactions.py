"""Transaction and observation values for the RXSNP leaf contract.

The widths and field sets mirror the generated RXSNP export.  They are kept
independent of the RTL implementation so that missing or resized ports fail
loudly at the binding boundary instead of being silently zero-filled.
"""

from collections.abc import Hashable, Mapping
from dataclasses import KW_ONLY, dataclass

SLOT_COUNT = 16

SLOT_WIDTHS = {
    "set": 10,
    "req_tag": 30,
    "will_free": 1,
    "alias_task": 1,
    "block_refill": 1,
    "meta_dirty": 1,
    "meta_state": 2,
    "meta_clients": 1,
    "meta_alias": 2,
    "meta_prefetch": 1,
    "meta_prefetch_src": 4,
    "meta_accessed": 1,
    "meta_tag_err": 1,
    "meta_data_err": 1,
    "meta_cdp_pf_depth": 2,
    "meta_tag": 30,
    "dir_hit": 1,
    "w_grantfirst": 1,
    "s_release": 1,
    "s_cmoresp": 1,
    "s_cmometaw": 1,
    "w_releaseack": 1,
    "w_repl_resp": 1,
    "w_rprobeacklast": 1,
    "replace_data": 1,
    "release_to_clean": 1,
}

SNOOP_ATTRIBUTE_WIDTHS = {
    "qos": 4,
    "fwd_nid": 11,
    "fwd_txn_id": 12,
    "ns": 1,
    "do_not_go_to_sd": 1,
    "ret_to_src": 1,
    "trace_tag": 1,
    "mpam_perf_mon_group": 1,
    "mpam_part_id": 9,
    "mpam_mpam_ns": 1,
}

TASK_WIDTHS = {
    "set": 10,
    "tag": 30,
    "off": 6,
    "snp_hit_release": 1,
    "snp_hit_release_to_inval": 1,
    "snp_hit_release_to_clean": 1,
    "snp_hit_release_with_data": 1,
    "snp_hit_release_idx": 8,
    "snp_hit_release_meta_dirty": 1,
    "snp_hit_release_meta_state": 2,
    "snp_hit_release_meta_clients": 1,
    "snp_hit_release_meta_alias": 2,
    "snp_hit_release_meta_prefetch": 1,
    "snp_hit_release_meta_prefetch_src": 4,
    "snp_hit_release_meta_accessed": 1,
    "snp_hit_release_meta_tag_err": 1,
    "snp_hit_release_meta_data_err": 1,
    "snp_hit_release_meta_cdp_pf_depth": 2,
    "src_id": 11,
    "txn_id": 12,
    "fwd_nid": 11,
    "fwd_txn_id": 12,
    "chi_opcode": 7,
    "ret_to_src": 1,
    "trace_tag": 1,
}


def _check_uint(name: str, value: int, width: int) -> None:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer, got {value!r}")


@dataclass(frozen=True)
class Snoop:
    """One complete source snoop transaction and its testbench-owned identity.

    ``address`` is a 48-bit byte address.  The generated RXSNP source port
    carries ``address >> 3`` in its 45-bit ``addr`` field.  All 14 exported
    source fields must be supplied explicitly; missing or unknown fields fail
    at construction instead of being zero-filled.  Width and 8-byte alignment
    are checked here, while protocol legality remains an open external
    responsibility (O-PROTOCOL).
    """

    uid: Hashable
    address: int
    opcode: int
    src_id: int
    txn_id: int
    _: KW_ONLY
    qos: int
    fwd_nid: int
    fwd_txn_id: int
    ns: int
    do_not_go_to_sd: int
    ret_to_src: int
    trace_tag: int
    mpam_perf_mon_group: int
    mpam_part_id: int
    mpam_mpam_ns: int

    def __post_init__(self) -> None:
        if self.uid is None:
            raise ValueError("snoop UID is required")
        try:
            hash(self.uid)
        except TypeError as exc:
            raise TypeError("snoop UID must be hashable") from exc
        _check_uint("physical byte address", self.address, 48)
        if self.address % 8:
            raise ValueError("snoop byte address must be 8-byte aligned")
        _check_uint("snoop opcode", self.opcode, 5)
        _check_uint("snoop src_id", self.src_id, 11)
        _check_uint("snoop txn_id", self.txn_id, 12)
        for name, width in SNOOP_ATTRIBUTE_WIDTHS.items():
            _check_uint(f"snoop {name}", getattr(self, name), width)

    @property
    def wire_address(self) -> int:
        return self.address >> 3

    @property
    def attributes(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in SNOOP_ATTRIBUTE_WIDTHS}


@dataclass(frozen=True)
class SlotState:
    """One complete MSHR slot snapshot supplied by the upstream state role.

    Every exported slot field is required so a partial state cannot be
    mistaken for an all-zero inactive slot.  Use :meth:`idle` for the explicit
    known-zero inactive value and ``dataclasses.replace`` to derive active
    states from it.
    """

    valid: bool
    set: int
    req_tag: int
    will_free: int
    alias_task: int
    block_refill: int
    meta_dirty: int
    meta_state: int
    meta_clients: int
    meta_alias: int
    meta_prefetch: int
    meta_prefetch_src: int
    meta_accessed: int
    meta_tag_err: int
    meta_data_err: int
    meta_cdp_pf_depth: int
    meta_tag: int
    dir_hit: int
    w_grantfirst: int
    s_release: int
    s_cmoresp: int
    s_cmometaw: int
    w_releaseack: int
    w_repl_resp: int
    w_rprobeacklast: int
    replace_data: int
    release_to_clean: int

    @classmethod
    def idle(cls) -> "SlotState":
        """Return the explicit all-zero inactive MSHR slot value."""
        return cls(
            valid=False,
            **{name: 0 for name in SLOT_WIDTHS},
        )

    def __post_init__(self) -> None:
        if type(self.valid) is not bool:
            raise TypeError("MSHR valid must be boolean")
        for name, width in SLOT_WIDTHS.items():
            _check_uint(f"MSHR field {name}", getattr(self, name), width)


IDLE_SLOTS = (SlotState.idle(),) * SLOT_COUNT


@dataclass(frozen=True)
class DriveFrame:
    """One complete low-phase drive image for the RXSNP source and sink roles."""

    snoop: Snoop | None
    ready: bool
    slots: tuple[SlotState, ...] = IDLE_SLOTS
    reset: bool = False
    inactive_payload: Snoop | None = None

    def __post_init__(self) -> None:
        if self.snoop is not None and not isinstance(self.snoop, Snoop):
            raise TypeError("expected a Snoop transaction")
        if type(self.ready) is not bool:
            raise TypeError("target ready must be boolean")
        if type(self.reset) is not bool:
            raise TypeError("reset must be boolean")
        if self.inactive_payload is not None:
            if not isinstance(self.inactive_payload, Snoop):
                raise TypeError("inactive payload requires a Snoop image")
            if self.snoop is not None:
                raise ValueError("inactive payload requires an idle source")
        slots = tuple(self.slots)
        if len(slots) != SLOT_COUNT:
            raise ValueError(f"expected {SLOT_COUNT} MSHR slots, got {len(slots)}")
        for index, slot in enumerate(slots):
            if not isinstance(slot, SlotState):
                raise TypeError(f"MSHR slot {index} must be a SlotState")
        object.__setattr__(self, "slots", slots)


@dataclass(frozen=True)
class EdgeSnapshot:
    """One stable pre-edge observation of all public RXSNP channels."""

    reset: bool
    source_valid: bool
    source_ready: bool
    source: Mapping[str, int]
    target_valid: bool
    target_ready: bool
    task: Mapping[str, int] | None
    slots: tuple[SlotState, ...]
