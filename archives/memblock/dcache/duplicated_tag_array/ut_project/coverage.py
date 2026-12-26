"""Functional coverage model for the DuplicatedTagArray DUT.

Traceability is maintained in two places:
* each CoverGroupDef / CoverPointDef description carries the exact checkpoint ID;
* COVERAGE_CHECKS maps every design checkpoint to its group, cover points and
  intended sampling/comparison entry point.

All functional bins are sampled only after the consuming monitor/checker has
completed the independent comparison for that real DUT transaction.  A bin hit
or a definition alone is not a correctness proof.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

from model import encode_tag
from transactions import TAG_BITS

# ---------------------------------------------------------------------------
# dta.reset: reset / scan phase, ready observation and reset-inflight
# ---------------------------------------------------------------------------

RESET_PHASES = (
    "reset_asserted",
    "scan_active",
    "post_scan_idle",
    "post_scan_write",
)

DTA_RESET = CoverGroupDef(
    "dta.reset",
    (
        CoverPointDef(
            "phase",
            {name: Bin.values(name) for name in RESET_PHASES},
            description="C-CLK-RST",
        ),
        CoverPointDef(
            "ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-CLK-RST",
        ),
        CoverPointDef(
            "phase_ready",
            {
                "reset_asserted:0": Bin.values("reset_asserted:0"),
                "scan_active:0": Bin.values("scan_active:0"),
                "post_scan_idle:1": Bin.values("post_scan_idle:1"),
                "post_scan_write:0": Bin.values("post_scan_write:0"),
            },
            description="C-RESET-SWEEP",
        ),
        CoverPointDef(
            "scan_write",
            {
                "not_submitted": Bin.values("not_submitted"),
                "committed": Bin.values("committed"),
            },
            description="C-RESET-SWEEP",
        ),
        CoverPointDef(
            "reset_hold",
            {
                "short_assert": Bin.values("short_assert"),
                "multi_cycle_hold": Bin.values("multi_cycle_hold"),
            },
            description="C-CLK-RST",
        ),
        CoverPointDef(
            "inflight_kind",
            {
                "read": Bin.values("read"),
                "write": Bin.values("write"),
                "mbist": Bin.values("mbist"),
            },
            weight=0,
            description=(
                "C-RESET-INFLIGHT (open/deferred characterization only; "
                "DTA-RESET-INFLIGHT open and S-RST-INFLIGHT-* deferred in "
                "verification spec, excluded from scored coverage target)"
            ),
        ),
    ),
    description=(
        "Requirements DTA-CLK-RST, DTA-RESET, DTA-RESET-INFLIGHT; checkpoints "
        "C-CLK-RST, C-RESET-SWEEP, C-RESET-INFLIGHT"
    ),
)

# ---------------------------------------------------------------------------
# dta.read: 4-port read consistency and set addressing
# ---------------------------------------------------------------------------

SET_REGIONS = ("zero", "low", "mid", "high", "max")
READ_PORTS = (0, 1, 2, 3)
WAYS = (0, 1, 2, 3)
READ_PATTERNS = (
    "single",
    "same_set_4port",
    "diff_set_4port",
    "back_to_back",
    "repeat",
    "no_side_effect",
)

DTA_READ = CoverGroupDef(
    "dta.read",
    (
        CoverPointDef(
            "port",
            {f"p{port}": Bin.values(port) for port in READ_PORTS},
            description="C-READ-REP",
        ),
        CoverPointDef(
            "way",
            {f"w{way}": Bin.values(way) for way in WAYS},
            description="C-READ-REP",
        ),
        CoverPointDef(
            "port_way",
            {
                f"p{port}_w{way}": Bin.values(f"p{port}_w{way}")
                for port in READ_PORTS
                for way in WAYS
            },
            description="C-READ-REP",
        ),
        CoverPointDef(
            "set_region",
            {region: Bin.values(region) for region in SET_REGIONS},
            description="C-SET-ADDR",
        ),
        CoverPointDef(
            "pattern",
            {name: Bin.values(name) for name in READ_PATTERNS},
            description="C-READ-REP",
        ),
    ),
    crosses=(
        CrossDef("port_way_cross", ("port", "way"), description="C-READ-REP"),
    ),
    description=(
        "Requirements DTA-READ-REP, DTA-SET-ADDR; checkpoints C-READ-REP, "
        "C-SET-ADDR"
    ),
)

# ---------------------------------------------------------------------------
# dta.write: way mask, write-after-read visibility and ECC properties
# ---------------------------------------------------------------------------

WAY_MASK_CLASSES = ("zero", "single", "double", "triple", "all")
TAG_SHAPES = (
    "zero",
    "single_bit",
    "multi_bit",
    "all_ones",
    "alternating",
    "sparse",
    "dense",
    "random",
)
ECC_PROPERTIES = (
    "zero_codeword",
    "single_bit_sensitive",
    "linearity",
    "location_invariant",
    "formula_match",
)
WRITE_VISIBILITY = ("all_ports", "single_port")

DTA_WRITE = CoverGroupDef(
    "dta.write",
    (
        CoverPointDef(
            "way_mask",
            {f"0x{mask:x}": Bin.values(mask) for mask in range(16)},
            description="C-WAY-MASK",
        ),
        CoverPointDef(
            "way_mask_class",
            {name: Bin.values(name) for name in WAY_MASK_CLASSES},
            description="C-WAY-MASK",
        ),
        CoverPointDef(
            "mask_class_way",
            {
                f"{mask_class}:w{way}": Bin.values(f"{mask_class}:w{way}")
                for mask_class in ("single", "double", "triple", "all")
                for way in WAYS
            },
            description="C-WAY-MASK",
        ),
        CoverPointDef(
            "tag_shape",
            {name: Bin.values(name) for name in TAG_SHAPES},
            description="C-ECC",
        ),
        CoverPointDef(
            "set_region",
            {region: Bin.values(region) for region in SET_REGIONS},
            description="C-SET-ADDR",
        ),
        CoverPointDef(
            "visibility",
            {name: Bin.values(name) for name in WRITE_VISIBILITY},
            description="C-WAR-VIS",
        ),
        CoverPointDef(
            "ecc_property",
            {name: Bin.values(name) for name in ECC_PROPERTIES},
            description="C-ECC",
        ),
    ),
    description=(
        "Requirements DTA-WAY-MASK, DTA-WAR-VIS, DTA-ECC; checkpoints "
        "C-WAY-MASK, C-WAR-VIS, C-ECC"
    ),
)

# ---------------------------------------------------------------------------
# dta.conflict: single-port read/write mutual exclusion and read latency
# ---------------------------------------------------------------------------

CONFLICT_OPERATIONS = (
    "read_only",
    "write_only",
    "same_cycle_rw_same_set",
    "same_cycle_rw_diff_set",
    "write_hold_level",
    "back_to_back_read",
    "zero_mask_write_with_read",
    "write_read_turnaround",
)
CONFLICT_EXPECTED_READY = {
    "read_only": 1,
    "write_only": 0,
    "same_cycle_rw_same_set": 0,
    "same_cycle_rw_diff_set": 0,
    "write_hold_level": 0,
    "back_to_back_read": 1,
    "zero_mask_write_with_read": 0,
    "write_read_turnaround": 0,
}

DTA_CONFLICT = CoverGroupDef(
    "dta.conflict",
    (
        CoverPointDef(
            "operation",
            {name: Bin.values(name) for name in CONFLICT_OPERATIONS},
            description="C-RW-MUTEX",
        ),
        CoverPointDef(
            "ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-RW-MUTEX",
        ),
        CoverPointDef(
            "read_accepted",
            {"rejected": Bin.values(0), "accepted": Bin.values(1)},
            description="C-RW-MUTEX",
        ),
        CoverPointDef(
            "operation_ready",
            {
                f"{op}:{CONFLICT_EXPECTED_READY[op]}": Bin.values(
                    f"{op}:{CONFLICT_EXPECTED_READY[op]}"
                )
                for op in CONFLICT_OPERATIONS
            },
            description="C-RW-MUTEX",
        ),
    ),
    description="Requirement DTA-RW-MUTEX; checkpoint C-RW-MUTEX",
)

# ---------------------------------------------------------------------------
# dta.mbist: MBIST/DFT bypass access, masks, broadcast and characterization
# ---------------------------------------------------------------------------

MBIST_ARRAYS = tuple(range(0x20, 0x28))
MBIST_OPERATIONS = ("write", "read")
MBIST_BE_MASKS = (0, 1, 2, 3)
MBIST_ADDR_PATHS = ("addr_rd_low", "addr_bit8_truncated")
MBIST_READ_LATENCIES = ("2_cycle", "3_cycle")
MBIST_VISIBILITY = ("visible_port", "hidden_port")
MBIST_OUTDATA_SELECT = ("selected_bank",)
MBIST_CONFLICT_KINDS = ("read_during_ack", "write_during_ack")

DTA_MBIST = CoverGroupDef(
    "dta.mbist",
    (
        CoverPointDef(
            "array",
            {f"0x{array:02x}": Bin.values(array) for array in MBIST_ARRAYS},
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "operation",
            {name: Bin.values(name) for name in MBIST_OPERATIONS},
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "array_operation",
            {
                f"0x{array:02x}:{op}": Bin.values(f"0x{array:02x}:{op}")
                for array in MBIST_ARRAYS
                for op in MBIST_OPERATIONS
            },
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "be_mask",
            {f"be{mask}": Bin.values(mask) for mask in MBIST_BE_MASKS},
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "all_broadcast",
            {"single": Bin.values(0), "broadcast": Bin.values(1)},
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "outdata_select",
            {name: Bin.values(name) for name in MBIST_OUTDATA_SELECT},
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "addr_path",
            {name: Bin.values(name) for name in MBIST_ADDR_PATHS},
            description="C-MBIST-ACCESS",
        ),
        CoverPointDef(
            "read_latency",
            {name: Bin.values(name) for name in MBIST_READ_LATENCIES},
            weight=0,
            description=(
                "C-MBIST-ACCESS latency characterization (2 vs 3 cycle "
                "contract conflict retained as open in design/verification "
                "spec; excluded from scored coverage target)"
            ),
        ),
        CoverPointDef(
            "visibility",
            {name: Bin.values(name) for name in MBIST_VISIBILITY},
            description="C-MBIST-VIS",
        ),
        CoverPointDef(
            "conflict_kind",
            {name: Bin.values(name) for name in MBIST_CONFLICT_KINDS},
            weight=0,
            description=(
                "C-MBIST-CONFLICT (open/deferred characterization only; "
                "OBS-MBIST-CONCURRENT open and S-MBIST-CONCURRENT deferred, "
                "excluded from scored coverage target)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "array_operation_cross",
            ("array", "operation"),
            description="C-MBIST-ACCESS",
        ),
    ),
    description=(
        "Requirement DTA-MBIST; checkpoints C-MBIST-ACCESS, C-MBIST-VIS, "
        "C-MBIST-CONFLICT"
    ),
)

# ---------------------------------------------------------------------------
# Auxiliary coverage self-check group (never credited as DUT functional coverage)
# ---------------------------------------------------------------------------

DTA_SELFTEST = CoverGroupDef(
    "dta.selftest",
    (
        CoverPointDef(
            "selftest_sample",
            {
                "legal_control": Bin.values("legal_control"),
                "single_error_control": Bin.values("single_error_control"),
            },
            description="AUX-SELFTEST",
        ),
    ),
    description=(
        "Auxiliary coverage definition/sampling self-check; capture=False; "
        "not part of the formal DUT coverage report"
    ),
)


FORMAL_GROUP_DEFS = {
    "dta.reset": DTA_RESET,
    "dta.read": DTA_READ,
    "dta.write": DTA_WRITE,
    "dta.conflict": DTA_CONFLICT,
    "dta.mbist": DTA_MBIST,
}

AUX_GROUP_DEFS = {
    "dta.selftest": DTA_SELFTEST,
}

# Every design checkpoint -> coverage definition and intended sampling path.
# C-RESET-INFLIGHT and C-MBIST-CONFLICT are defined for characterization only;
# they remain open/deferred until the design owner confirms their contracts.
COVERAGE_CHECKS = {
    "C-CLK-RST": {
        "group": "dta.reset",
        "points": ("phase", "ready", "reset_hold"),
        "sampler": "CoverageRecorder.sample_reset",
        "comparison": "compare reset/scan phase and io_read_3_ready with independent reset model",
    },
    "C-RESET-SWEEP": {
        "group": "dta.reset",
        "points": ("phase_ready", "scan_write"),
        "sampler": "CoverageRecorder.sample_reset",
        "comparison": "compare scan-phase ready=0, 256-cycle sweep zero codewords and scan-write non-commit",
    },
    "C-RESET-INFLIGHT": {
        "group": "dta.reset",
        "points": ("inflight_kind",),
        "sampler": "CoverageRecorder.sample_reset",
        "comparison": "open/deferred: record reset-inflight characterization only after owner contract confirmation",
    },
    "C-READ-REP": {
        "group": "dta.read",
        "points": ("port", "way", "port_way", "port_way_cross", "pattern"),
        "sampler": "CoverageRecorder.sample_read",
        "comparison": "compare accepted read 4-way codewords across 4 ports with independent write-history table",
    },
    "C-SET-ADDR": {
        "group": "dta.read",
        "points": ("set_region",),
        "sampler": "CoverageRecorder.sample_read",
        "comparison": "compare target and control set codewords with independent 256-set table",
    },
    "C-WAY-MASK": {
        "group": "dta.write",
        "points": ("way_mask", "way_mask_class", "mask_class_way"),
        "sampler": "CoverageRecorder.sample_write",
        "comparison": "compare updated/retained ways and ready=0 against independent way-mask model",
    },
    "C-WAR-VIS": {
        "group": "dta.write",
        "points": ("visibility",),
        "sampler": "CoverageRecorder.sample_write",
        "comparison": "compare post-write read-back from all ports with independent write history",
    },
    "C-ECC": {
        "group": "dta.write",
        "points": ("tag_shape", "ecc_property"),
        "sampler": "CoverageRecorder.sample_write",
        "comparison": "compare 43-bit codeword and algebraic ECC properties; absolute SECDED formula remains open",
    },
    "C-RW-MUTEX": {
        "group": "dta.conflict",
        "points": ("operation", "ready", "read_accepted", "operation_ready"),
        "sampler": "CoverageRecorder.sample_conflict",
        "comparison": "compare ready and independent read acceptance per cycle with mutex model",
    },
    "C-MBIST-ACCESS": {
        "group": "dta.mbist",
        "points": (
            "array",
            "operation",
            "array_operation",
            "array_operation_cross",
            "be_mask",
            "all_broadcast",
            "outdata_select",
            "addr_path",
            "read_latency",
        ),
        "sampler": "CoverageRecorder.sample_mbist",
        "comparison": "compare ack timing, raw row, mask, broadcast and outdata with independent MBIST model",
    },
    "C-MBIST-VIS": {
        "group": "dta.mbist",
        "points": ("visibility",),
        "sampler": "CoverageRecorder.sample_mbist",
        "comparison": "record visible/hidden functional ports after single-bank DFT write; cross-port contract open",
    },
    "C-MBIST-CONFLICT": {
        "group": "dta.mbist",
        "points": ("conflict_kind",),
        "sampler": "CoverageRecorder.sample_mbist",
        "comparison": "open/deferred: bounded phenomenon observation only until owner defines concurrent priority/ready",
    },
}


class CoverageRecorder:
    """Instantiate the formal groups and sample only compared transactions.

    The future monitor/checker calls these methods in its single consumption
    path after the independent comparison succeeds.  `checked=False` skips
    sampling so an unverified observation can never produce a functional bin.
    """

    def __init__(self) -> None:
        self.groups = {
            name: definition.instantiate(name)
            for name, definition in FORMAL_GROUP_DEFS.items()
        }
        self.selftest_group = DTA_SELFTEST.instantiate(
            "dta.selftest", capture=False
        )
        self._reset_hold_cycles = 0
        self._awaiting_read_batch: tuple[Any, ...] = ()
        self._seen_read_pairs: set[tuple[int, int]] = set()
        self._pending_writes: dict[int, list[dict[str, Any]]] = {}
        self._tag_locations: dict[int, set[tuple[int, int]]] = {}
        self._recent_write_tags: list[int] = []
        self._captured_mbist: dict[str, Any] | None = None
        self._mbist_reads_pending: list[dict[str, Any]] = []
        self._dft_write_records: list[dict[str, Any]] = []
        self._pending_write_only: dict[str, int] | None = None
        self._prev_cycle_had_write = False
        self._prev_cycle_had_accepted_reads = False

    @staticmethod
    def _sample(group: Any, fields: Mapping[str, Any]) -> None:
        group.sample(dict(fields))

    # ------------------------------------------------------------------
    # Checked-cycle transaction coverage (single consumption path)
    # ------------------------------------------------------------------
    def _clear_transient_on_reset(self) -> None:
        self._awaiting_read_batch = ()
        self._seen_read_pairs.clear()
        self._pending_writes.clear()
        self._tag_locations.clear()
        self._recent_write_tags.clear()
        self._captured_mbist = None
        self._mbist_reads_pending.clear()
        self._dft_write_records.clear()
        self._pending_write_only = None
        self._prev_cycle_had_write = False
        self._prev_cycle_had_accepted_reads = False

    def on_checked_cycle(self, snapshot: Any, expectation: Any) -> None:
        """Sample formal groups only after checker comparison succeeded."""
        reset_in = snapshot.reset == 1
        if reset_in:
            self._reset_hold_cycles += 1
            self._clear_transient_on_reset()
        else:
            self._reset_hold_cycles = 0

        if reset_in:
            phase = "reset_asserted"
        elif getattr(expectation, "scan_done", True):
            phase = "post_scan_write" if snapshot.write_valid else "post_scan_idle"
        else:
            phase = "scan_active"

        scan_write = None
        if snapshot.write_valid:
            scan_write = (
                "committed" if expectation.write_committed else "not_submitted"
            )
        reset_hold = None
        if reset_in:
            reset_hold = (
                "short_assert"
                if self._reset_hold_cycles == 1
                else "multi_cycle_hold"
            )
        self.sample_reset(
            checked=True,
            phase=phase,
            ready=snapshot.ready,
            scan_write=scan_write,
            reset_hold=reset_hold,
            inflight_kind=None,
        )

        if expectation.write_committed and not reset_in:
            self._record_functional_write(snapshot)
        if expectation.read_responses and not reset_in:
            self._sample_read_responses(snapshot, expectation)
        self._handle_conflict(snapshot, expectation, reset_in)
        self._handle_mbist(snapshot, expectation, reset_in)

        self._awaiting_read_batch = (
            tuple(expectation.accepted_reads) if not reset_in else ()
        )
        self._prev_cycle_had_write = bool(snapshot.write_valid) and not reset_in
        self._prev_cycle_had_accepted_reads = (
            bool(expectation.accepted_reads) if not reset_in else False
        )

    def _record_functional_write(self, snapshot: Any) -> None:
        idx = snapshot.write_idx
        way_en = snapshot.write_way_en
        tag = snapshot.write_tag
        updated = tuple(way for way in range(4) if way_en & (1 << way))
        linearity = (
            len(self._recent_write_tags) == 2
            and tag == (self._recent_write_tags[0] ^ self._recent_write_tags[1])
        )
        self._recent_write_tags.append(tag)
        if len(self._recent_write_tags) > 2:
            self._recent_write_tags.pop(0)
        self._tag_locations.setdefault(tag, set()).add((idx, way_en))
        self._pending_writes.setdefault(idx, []).append(
            {
                "idx": idx,
                "way_en": way_en,
                "tag": tag,
                "updated": updated,
                "linearity": linearity,
            }
        )

    def _sample_write_record(
        self,
        record: dict[str, Any],
        visibility: str,
        expected_codewords: tuple[int, int, int, int],
    ) -> None:
        tag = record["tag"]
        updated = record["updated"]
        codeword = encode_tag(tag)
        updated_match = bool(updated) and all(
            expected_codewords[way] == codeword for way in updated
        )
        properties: list[str | None] = []
        if updated_match:
            properties.append("formula_match")
            if tag == 0 and all(expected_codewords[way] == 0 for way in updated):
                properties.append("zero_codeword")
            if tag.bit_count() == 1 and (codeword >> TAG_BITS) != 0:
                properties.append("single_bit_sensitive")
            if record["linearity"]:
                properties.append("linearity")
            if len(self._tag_locations.get(tag, ())) >= 2:
                properties.append("location_invariant")
        if not properties:
            properties = [None]
        shape = _classify_tag_shape(tag)
        for property_name in properties:
            self.sample_write(
                checked=True,
                way_mask=record["way_en"],
                tag_shape=shape,
                set_idx=record["idx"],
                visibility=visibility,
                updated_ways=updated,
                ecc_property=property_name,
            )

    def _sample_read_responses(self, snapshot: Any, expectation: Any) -> None:
        responses = expectation.read_responses
        batch = self._awaiting_read_batch
        distinct_sets = {request.idx for request in batch}
        common_patterns: set[str] = set()
        if len(batch) >= 4 and len(distinct_sets) == 1:
            common_patterns.add("same_set_4port")
        elif len(batch) >= 2 and len(distinct_sets) > 1:
            common_patterns.add("diff_set_4port")
        if batch and expectation.accepted_reads:
            common_patterns.add("back_to_back")
        ports_per_set: dict[int, set[int]] = {}
        for port, (idx, _expected) in responses.items():
            ports_per_set.setdefault(idx, set()).add(port)
        for port, (idx, expected_codewords) in responses.items():
            patterns = set(common_patterns)
            pair = (port, idx)
            if pair in self._seen_read_pairs:
                patterns.add("repeat")
                patterns.add("no_side_effect")
            if not patterns:
                patterns.add("single")
            for pattern in sorted(patterns):
                for way in range(4):
                    self.sample_read(
                        checked=True,
                        port=port,
                        way=way,
                        set_idx=idx,
                        pattern=pattern,
                    )
            self._seen_read_pairs.add(pair)
        for port, (idx, expected_codewords) in responses.items():
            records = self._pending_writes.pop(idx, None)
            if records:
                visibility = (
                    "all_ports"
                    if len(ports_per_set.get(idx, ())) >= 4
                    else "single_port"
                )
                for record in records:
                    self._sample_write_record(
                        record, visibility, expected_codewords
                    )
            self._sample_dft_visibility(idx, port)

    def _sample_dft_visibility(self, set_idx: int, port: int) -> None:
        port_banks = {2 * port, 2 * port + 1}
        remaining: list[dict[str, Any]] = []
        for record in self._dft_write_records:
            if record["set_idx"] != set_idx or port in record["seen_ports"]:
                remaining.append(record)
                continue
            visible = bool(record["banks"] & port_banks)
            self.sample_mbist(
                checked=True,
                array=record["array"],
                operation=record["operation"],
                be_mask=record["be"],
                all_broadcast=int(record["all"]),
                outdata_select=None,
                addr_path=record["addr_path"],
                read_latency=None,
                visibility="visible_port" if visible else "hidden_port",
                conflict_kind=None,
            )
            record["seen_ports"].add(port)
            if len(record["seen_ports"]) < 4:
                remaining.append(record)
        self._dft_write_records[:] = remaining

    @staticmethod
    def _addr_path_label(record: dict[str, Any]) -> str:
        return (
            "addr_bit8_truncated"
            if (record["addr_rd"] & 0x100)
            else "addr_rd_low"
        )

    def _handle_mbist(
        self, snapshot: Any, expectation: Any, reset_in: bool
    ) -> None:
        if reset_in:
            return
        if expectation.ack == 1 and self._captured_mbist is not None:
            record = self._captured_mbist
            self._captured_mbist = None
            addr_path = self._addr_path_label(record)
            if record["writeen"]:
                self.sample_mbist(
                    checked=True,
                    array=record["array"],
                    operation="write",
                    be_mask=record["be"],
                    all_broadcast=int(record["all"]),
                    outdata_select=None,
                    addr_path=addr_path,
                    read_latency=None,
                    visibility=None,
                    conflict_kind=None,
                )
                if record["all"]:
                    banks = set(range(8))
                else:
                    bank = record["array"] - 0x20
                    banks = {bank} if 0 <= bank < 8 else set()
                if banks:
                    self._dft_write_records.append(
                        {
                            "array": record["array"],
                            "all": record["all"],
                            "be": record["be"],
                            "operation": "write",
                            "addr_path": addr_path,
                            "set_idx": record["addr_rd"] & 0xFF,
                            "banks": banks,
                            "seen_ports": set(),
                        }
                    )
            if record["readen"]:
                self._mbist_reads_pending.append(record)
        if expectation.mbist_captured:
            self._captured_mbist = {
                "array": snapshot.mbist_array,
                "all": snapshot.mbist_all == 1,
                "writeen": snapshot.mbist_writeen == 1,
                "readen": snapshot.mbist_readen == 1,
                "be": snapshot.mbist_be,
                "addr": snapshot.mbist_addr,
                "addr_rd": snapshot.mbist_addr_rd,
                "indata": snapshot.mbist_indata,
                "capture_cycle": snapshot.cycle,
            }
        if expectation.outdata_valid and self._mbist_reads_pending:
            record = self._mbist_reads_pending.pop(0)
            latency = snapshot.cycle - record["capture_cycle"]
            self.sample_mbist(
                checked=True,
                array=record["array"],
                operation="read",
                be_mask=record["be"],
                all_broadcast=int(record["all"]),
                outdata_select="selected_bank",
                addr_path=self._addr_path_label(record),
                read_latency=f"{latency}_cycle",
                visibility=None,
                conflict_kind=None,
            )

    def _handle_conflict(
        self, snapshot: Any, expectation: Any, reset_in: bool
    ) -> None:
        read_present = any(snapshot.read_valid(port) for port in range(4))
        write_present = snapshot.write_valid == 1
        read_accepted = bool(expectation.accepted_reads)
        if self._pending_write_only is not None:
            turnaround = (
                not reset_in
                and expectation.scan_done
                and read_present
                and read_accepted
                and not write_present
            )
            pending = self._pending_write_only
            self._pending_write_only = None
            self.sample_conflict(
                checked=True,
                operation=(
                    "write_read_turnaround" if turnaround else "write_only"
                ),
                ready=pending["ready"],
                read_accepted=bool(pending["read_accepted"]),
            )
        if reset_in or not expectation.scan_done:
            return
        if write_present:
            if snapshot.write_way_en == 0 and read_present:
                operation = "zero_mask_write_with_read"
            elif self._prev_cycle_had_write:
                operation = "write_hold_level"
            elif read_present:
                read_idxs = [
                    snapshot.read_idx(port)
                    for port in range(4)
                    if snapshot.read_valid(port)
                ]
                operation = (
                    "same_cycle_rw_same_set"
                    if snapshot.write_idx in read_idxs
                    else "same_cycle_rw_diff_set"
                )
            else:
                self._pending_write_only = {
                    "ready": snapshot.ready,
                    "read_accepted": 0,
                }
                return
            self.sample_conflict(
                checked=True,
                operation=operation,
                ready=snapshot.ready,
                read_accepted=read_accepted,
            )
        elif read_present and read_accepted:
            operation = (
                "back_to_back_read"
                if self._prev_cycle_had_accepted_reads
                else "read_only"
            )
            self.sample_conflict(
                checked=True,
                operation=operation,
                ready=snapshot.ready,
                read_accepted=True,
            )

    def sample_reset(
        self,
        *,
        checked: bool,
        phase: str,
        ready: int,
        scan_write: str = "not_submitted",
        reset_hold: str = "short_assert",
        inflight_kind: str | None = None,
    ) -> None:
        if not checked:
            return
        fields = {
            "phase": phase,
            "ready": int(ready),
            "phase_ready": f"{phase}:{int(ready)}",
            "scan_write": scan_write,
            "reset_hold": reset_hold,
            "inflight_kind": inflight_kind,
        }
        self._sample(self.groups["dta.reset"], fields)

    def sample_read(
        self,
        *,
        checked: bool,
        port: int,
        way: int,
        set_idx: int,
        pattern: str,
    ) -> None:
        if not checked:
            return
        fields = {
            "port": int(port),
            "way": int(way),
            "port_way": f"p{int(port)}_w{int(way)}",
            "set_region": set_region(int(set_idx)),
            "pattern": pattern,
        }
        self._sample(self.groups["dta.read"], fields)

    def sample_write(
        self,
        *,
        checked: bool,
        way_mask: int,
        tag_shape: str,
        set_idx: int,
        visibility: str = "all_ports",
        updated_ways: tuple[int, ...] = (),
        ecc_property: str | None = None,
    ) -> None:
        if not checked:
            return
        mask = int(way_mask) & 0xF
        base: dict[str, Any] = {
            "way_mask": mask,
            "way_mask_class": mask_class(mask),
            "tag_shape": tag_shape,
            "set_region": set_region(int(set_idx)),
            "visibility": visibility,
            "ecc_property": ecc_property,
        }
        if updated_ways:
            for way in updated_ways:
                self._sample(
                    self.groups["dta.write"],
                    {
                        **base,
                        "mask_class_way": f"{mask_class(mask)}:w{int(way)}",
                    },
                )
            return
        self._sample(
            self.groups["dta.write"],
            {**base, "mask_class_way": None},
        )

    def sample_conflict(
        self,
        *,
        checked: bool,
        operation: str,
        ready: int,
        read_accepted: bool,
    ) -> None:
        if not checked:
            return
        fields = {
            "operation": operation,
            "ready": int(ready),
            "read_accepted": int(bool(read_accepted)),
            "operation_ready": f"{operation}:{int(ready)}",
        }
        self._sample(self.groups["dta.conflict"], fields)

    def sample_mbist(
        self,
        *,
        checked: bool,
        array: int,
        operation: str,
        be_mask: int = 0,
        all_broadcast: int = 0,
        outdata_select: str = "selected_bank",
        addr_path: str = "addr_rd_low",
        read_latency: str | None = None,
        visibility: str | None = None,
        conflict_kind: str | None = None,
    ) -> None:
        if not checked:
            return
        fields = {
            "array": int(array),
            "operation": operation,
            "array_operation": f"0x{int(array):02x}:{operation}",
            "be_mask": int(be_mask) & 0x3,
            "all_broadcast": int(bool(all_broadcast)),
            "outdata_select": outdata_select,
            "addr_path": addr_path,
            "read_latency": read_latency,
            "visibility": visibility,
            "conflict_kind": conflict_kind,
        }
        self._sample(self.groups["dta.mbist"], fields)

    def sample_selftest(self, *, sample: str) -> None:
        """Sample the auxiliary group; never part of formal DUT credit."""
        self._sample(self.selftest_group, {"selftest_sample": sample})


def _classify_tag_shape(tag: int) -> str:
    """Classify a real 36-bit tag into one coverpoint shape class."""
    if tag == 0:
        return "zero"
    popcount = tag.bit_count()
    if popcount == 1:
        return "single_bit"
    if tag == (1 << TAG_BITS) - 1:
        return "all_ones"
    bits = [(tag >> bit) & 1 for bit in range(TAG_BITS)]
    if all(bits[bit] != bits[bit - 1] for bit in range(1, TAG_BITS)):
        return "alternating"
    if popcount <= 4:
        return "sparse"
    if popcount <= 15:
        return "multi_bit"
    if popcount <= 27:
        return "random"
    return "dense"


def set_region(set_idx: int) -> str:
    """Classify an 8-bit set index into the verification boundary regions."""
    if set_idx == 0:
        return "zero"
    if 1 <= set_idx <= 15:
        return "low"
    if set_idx == 255:
        return "max"
    if 248 <= set_idx <= 254:
        return "high"
    return "mid"


def mask_class(way_mask: int) -> str:
    count = bin(int(way_mask) & 0xF).count("1")
    return {0: "zero", 1: "single", 2: "double", 3: "triple", 4: "all"}[count]


def instantiate_formal_groups() -> dict[str, Any]:
    """Instantiate the five formal groups for `Execution(coverage=[...])`."""
    return {
        name: definition.instantiate(name)
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


__all__ = [
    "AUX_GROUP_DEFS",
    "COVERAGE_CHECKS",
    "CoverageRecorder",
    "DTA_CONFLICT",
    "DTA_MBIST",
    "DTA_READ",
    "DTA_RESET",
    "DTA_SELFTEST",
    "DTA_WRITE",
    "FORMAL_GROUP_DEFS",
    "instantiate_formal_groups",
    "mask_class",
    "set_region",
]
