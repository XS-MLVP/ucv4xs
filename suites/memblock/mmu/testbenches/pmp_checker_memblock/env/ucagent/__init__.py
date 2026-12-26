"""Port binding and transaction environment for PMPChecker_9.

The DUT exposes 491 ports: 487 inputs (clock, reset, mode/debug, 32 PMP and
32 PMA entries, valid/address/cmd) and four combinational result outputs.
Every input and output is bound with explicit Field widths so a change in the
compiled port metadata is reported instead of silently padded or truncated.

The environment owns the only write path to the input pins, advances the
single Toffee ``Execution`` for the real clocked DUT, samples all four outputs
in one immutable snapshot after the accepted rising edge, updates the
independent reference model from the driven inputs, and compares the result
through the checker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import (
    Bundle,
    CombStable,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.pmp_checker_memblock.checker import PMPCheckerChecker
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import (
    MASK48,
    PMAEntry,
    PMPEntry,
    PMPCheckerQuery,
    PMPReferenceModel,
    boundary48,
    make_pma_table,
    make_pmp_table,
    validate_int,
)

PMP_COUNT = 32
PMA_COUNT = 32

PMP_FIELD_WIDTHS = {
    "cfg_l": 1,
    "cfg_a": 2,
    "cfg_x": 1,
    "cfg_w": 1,
    "cfg_r": 1,
    "addr": 46,
    "mask": 48,
}

PMA_FIELD_WIDTHS = {
    "cfg_c": 1,
    "cfg_atomic": 1,
    "cfg_a": 2,
    "cfg_x": 1,
    "cfg_w": 1,
    "cfg_r": 1,
    "addr": 46,
    "mask": 48,
}

REQUEST_FIELD_WIDTHS = {
    "reset": 1,
    "mode": 2,
    "debug": 1,
    "valid": 1,
    "addr": 48,
    "cmd": 3,
}

OUTPUT_FIELD_WIDTHS = {
    "io_resp_ld": 1,
    "io_resp_st": 1,
    "io_resp_instr": 1,
    "io_resp_mmio": 1,
}

EXPECTED_DRIVEN_INPUT_PINS = 486
EXPECTED_OUTPUT_PINS = 4
EXPECTED_TOTAL_PORTS = 491

DEBUG_WINDOW_POINTS = (0x3801FFFF, 0x38020000, 0x38020FFF, 0x38021000)

REQUEST_ALLOWED_FIELDS = frozenset({"addr", "cmd", "mode", "debug", "pmp", "pma"})
REQUEST_REQUIRED_FIELDS = frozenset({"addr", "cmd"})
RESPONSE_FIELD_KEYS = tuple(OUTPUT_FIELD_WIDTHS)


def _normalize_pmp_table(value) -> tuple[PMPEntry, ...]:
    if value is None:
        return make_pmp_table()
    if isinstance(value, Mapping):
        return make_pmp_table(value)
    if isinstance(value, (tuple, list)):
        table = tuple(value)
        if len(table) != PMP_COUNT or any(
            not isinstance(entry, PMPEntry) for entry in table
        ):
            raise ValueError(f"pmp must contain exactly {PMP_COUNT} PMPEntry values")
        return table
    raise TypeError(
        f"pmp must be a mapping, a sequence of {PMP_COUNT} PMPEntry values, or None"
    )


def _normalize_pma_table(value) -> tuple[PMAEntry, ...]:
    if value is None:
        return make_pma_table()
    if isinstance(value, Mapping):
        return make_pma_table(value)
    if isinstance(value, (tuple, list)):
        table = tuple(value)
        if len(table) != PMA_COUNT or any(
            not isinstance(entry, PMAEntry) for entry in table
        ):
            raise ValueError(f"pma must contain exactly {PMA_COUNT} PMAEntry values")
        return table
    raise TypeError(
        f"pma must be a mapping, a sequence of {PMA_COUNT} PMAEntry values, or None"
    )


def _validate_response_fields(name: str, mapping) -> dict[str, int]:
    if not isinstance(mapping, Mapping):
        raise TypeError(f"{name} must be a mapping, got {type(mapping).__name__}")
    keys = set(mapping)
    unknown = sorted(keys - set(RESPONSE_FIELD_KEYS))
    missing = sorted(set(RESPONSE_FIELD_KEYS) - keys)
    if unknown or missing:
        raise ValueError(f"invalid {name} fields: unknown={unknown}, missing={missing}")
    for key in RESPONSE_FIELD_KEYS:
        validate_int(f"{name}.{key}", mapping[key], width=OUTPUT_FIELD_WIDTHS[key])
    return {key: mapping[key] for key in RESPONSE_FIELD_KEYS}


@dataclass(frozen=True)
class PMPCheckerRequest:
    """Validated request payload offered to the PMPChecker_9 transaction API."""

    addr: int
    cmd: int
    mode: int = 0
    debug: int = 0
    pmp: tuple[PMPEntry, ...] = field(default_factory=lambda: make_pmp_table())
    pma: tuple[PMAEntry, ...] = field(default_factory=lambda: make_pma_table())

    def __post_init__(self) -> None:
        validate_int("request.addr", self.addr, width=48)
        validate_int("request.cmd", self.cmd, width=3)
        validate_int("request.mode", self.mode, width=2)
        validate_int("request.debug", self.debug, width=1)
        object.__setattr__(self, "pmp", _normalize_pmp_table(self.pmp))
        object.__setattr__(self, "pma", _normalize_pma_table(self.pma))

    @classmethod
    def from_mapping(cls, fields, *, context: str = "request") -> "PMPCheckerRequest":
        """Build a request from a mapping, rejecting unknown or missing fields."""
        if not isinstance(fields, Mapping):
            raise TypeError(
                f"{context} fields must be a mapping, got {type(fields).__name__}"
            )
        keys = set(fields)
        unknown = sorted(keys - REQUEST_ALLOWED_FIELDS)
        missing = sorted(REQUEST_REQUIRED_FIELDS - keys)
        if unknown or missing:
            raise ValueError(
                f"invalid {context} fields: unknown={unknown}, missing={missing}"
            )
        return cls(**dict(fields))


@dataclass
class TransactionHandle:
    """Lifecycle record distinguishing offered, accepted and responded states."""

    request: PMPCheckerRequest
    matrix_id: str = "M-SAMPLE-ACCEPT"
    expected_override: dict[str, int] | None = None
    compare: bool = True
    sample_coverage: bool = True
    state: str = "offered"
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    accepted: bool = False
    responded: bool = False
    response: "StepResult | None" = None
    snapshot: Any = field(default=None, repr=False)
    _actual: dict[str, int] | None = field(default=None, repr=False)
    _widths: dict[str, int] | None = field(default=None, repr=False)
    _expected: dict[str, int] | None = field(default=None, repr=False)


@dataclass(frozen=True)
class FinishSummary:
    """Settled transaction obligations reported by ``finish``."""

    offered: int
    accepted: int
    responded: int
    outstanding: int
    cycles: int
    observed_hold_cycles: int = 0


def _port_name(group: str, index: int | None, field: str) -> str:
    if group in ("pmp", "pma"):
        return f"io_check_env_{group}_{index}_{field}"
    return {
        "reset": "reset",
        "mode": "io_check_env_mode",
        "debug": "io_check_env_debug",
        "valid": "io_req_valid",
        "addr": "io_req_bits_addr",
        "cmd": "io_req_bits_cmd",
    }[field]


def build_input_schema() -> dict[str, Field]:
    """Map transaction field names to the real DUT input ports and widths."""
    schema: dict[str, Field] = {}
    for field, width in REQUEST_FIELD_WIDTHS.items():
        schema[field] = Field(_port_name("req", None, field), width=width)
    for index in range(PMP_COUNT):
        for field, width in PMP_FIELD_WIDTHS.items():
            key = f"pmp_{index}_{field}"
            schema[key] = Field(_port_name("pmp", index, field), width=width)
    for index in range(PMA_COUNT):
        for field, width in PMA_FIELD_WIDTHS.items():
            key = f"pma_{index}_{field}"
            schema[key] = Field(_port_name("pma", index, field), width=width)
    return schema


def build_output_schema() -> dict[str, Field]:
    """Map output names to the real four response ports and their widths."""
    return {
        name: Field(name, width=width)
        for name, width in OUTPUT_FIELD_WIDTHS.items()
    }


class PMPCheckerPorts:
    """Bind and validate every real PMPChecker_9 port exactly once."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.clock = Bundle.bind(dut, {"clock": Field("clock", width=1)})
        self.inputs = Bundle.bind(dut, build_input_schema())
        self.outputs = Bundle.bind(dut, build_output_schema())
        self._validate()

    def _validate(self) -> None:
        input_leaves = list(self.inputs.leaves())
        output_leaves = list(self.outputs.leaves())
        clock_leaves = list(self.clock.leaves())
        if len(input_leaves) != EXPECTED_DRIVEN_INPUT_PINS:
            raise AssertionError(
                f"bound {len(input_leaves)} driven inputs, expected {EXPECTED_DRIVEN_INPUT_PINS}"
            )
        if len(output_leaves) != EXPECTED_OUTPUT_PINS:
            raise AssertionError(
                f"bound {len(output_leaves)} outputs, expected {EXPECTED_OUTPUT_PINS}"
            )
        total = len(input_leaves) + len(output_leaves) + len(clock_leaves)
        if total != EXPECTED_TOTAL_PORTS:
            raise AssertionError(f"bound {total} ports, expected {EXPECTED_TOTAL_PORTS}")

        for path, pin in ((self._leaf_path(leaf), self._leaf_pin(leaf)) for leaf in input_leaves):
            if not pin.IsInIO() or pin.IsOutIO():
                raise AssertionError(f"input field {path} is not an input-only port")
        for path, pin in ((self._leaf_path(leaf), self._leaf_pin(leaf)) for leaf in output_leaves):
            if not pin.IsOutIO() or pin.IsInIO():
                raise AssertionError(f"output field {path} is not an output-only port")
        clock_path = self._leaf_path(clock_leaves[0])
        clock_pin = self._leaf_pin(clock_leaves[0])
        if not clock_pin.IsInIO() or clock_pin.IsOutIO():
            raise AssertionError(f"clock field {clock_path} is not an input-only port")
        clock_snapshot = self.clock.sample()
        if clock_snapshot["clock"].width != 1:
            raise AssertionError(f"clock port width {clock_snapshot['clock'].width} != 1")
        for leaf in input_leaves:
            self._leaf_pin(leaf).AsImmWrite()

    @staticmethod
    def _leaf_pin(leaf):
        if hasattr(leaf, "value"):
            return leaf.value
        if isinstance(leaf, tuple):
            return leaf[-1]
        return leaf

    @staticmethod
    def _leaf_path(leaf) -> str:
        if hasattr(leaf, "path"):
            return leaf.path
        if isinstance(leaf, tuple):
            return str(leaf[0])
        return getattr(leaf, "name", str(leaf))

    def sample_outputs(self) -> dict[str, int]:
        """Read all four result outputs in one immutable snapshot."""
        snapshot = self.outputs.sample()
        return {
            name: snapshot[name].as_int()
            for name in OUTPUT_FIELD_WIDTHS
        }


@dataclass
class StepResult:
    actual: dict[str, int]
    expected: dict[str, int] | None
    snapshot: Any
    valid: int
    reset: int
    matrix_id: str | None
    widths: dict[str, int] = field(default_factory=dict)
    spec_widths: dict[str, int] = field(
        default_factory=lambda: dict(OUTPUT_FIELD_WIDTHS)
    )
    offered: bool = False
    accepted: bool = False
    responded: bool = False
    accepted_cycle: int | None = None


def _range_relation(table, idx, entry, addr):
    """Return the range boundary relation exercised by this address."""
    upper = boundary48(entry.addr)
    lower = boundary48(table[idx - 1].addr) if idx > 0 else 0
    prev = table[idx - 1] if idx > 0 else None
    if lower >= upper:
        return "empty_interval"
    if addr == upper:
        return "upper_endpoint"
    if idx > 0 and prev.cfg_a == 0:
        if lower <= addr < upper:
            return "disabled_lower"
        return None
    if idx == 0:
        if addr < upper:
            return "i0_below"
        return None
    if addr == lower:
        return "lower_endpoint"
    if lower < addr < upper:
        return "interior"
    return None


def _edge_entry_classification(table, idx, entry, addr, *, hit):
    match_mode = entry.cfg_a
    cfg_align = "low10_nonzero" if (entry.addr & 0x3FF) != 0 else "low10_zero"
    range_case = "not_applicable"
    mask_case = "not_applicable"
    if entry.cfg_a == 1:
        if hit:
            if idx > 0 and table[idx - 1].cfg_a == 0:
                range_case = "disabled_lower"
            elif idx == 0:
                range_case = "i0_below"
            elif addr == boundary48(table[idx - 1].addr):
                range_case = "lower_endpoint"
            else:
                range_case = "interior"
        else:
            relation = _range_relation(table, idx, entry, addr)
            if relation in ("upper_endpoint", "empty_interval"):
                range_case = relation
    elif entry.cfg_a in (2, 3):
        if entry.mask == 0:
            mask_case = "mask_zero"
        elif (entry.mask & MASK48) == MASK48:
            mask_case = "mask_all_ones"
        else:
            mask_case = "mask_partial"
    return match_mode, range_case, mask_case, cfg_align


class PMPCheckerEnv:
    """Own the single simulation driver/monitor/comparison path."""

    def __init__(
        self,
        dut,
        *,
        ut_check=None,
        coverage=None,
    ) -> None:
        self.dut = dut
        self.ports = PMPCheckerPorts(dut)
        self.model = PMPReferenceModel()
        self.checker = PMPCheckerChecker(ut_check)
        self.coverage = coverage
        self._backend = None
        self._execution = None
        self._active = False
        self._last_payload: dict[str, int] | None = None
        self._last_policy: tuple | None = None
        self._prev_valid_edge: int | None = None
        self._reset_state: str | None = None
        self._cycles = 0
        self._offered = 0
        self._accepted = 0
        self._responded = 0
        self._pending_offer: TransactionHandle | None = None
        self._pending_accepted: TransactionHandle | None = None

    async def __aenter__(self) -> "PMPCheckerEnv":
        if self._active:
            raise RuntimeError("PMPCheckerEnv execution is already active")
        self.dut.InitClock("clock")
        backend = XCommClockBackend(self.dut)
        self._backend = backend
        execution = Execution(backend)
        self._execution = execution
        await execution.__aenter__()
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            self._active = False
            self._execution = None
            if self._backend is not None:
                self._backend.close()
                self._backend = None
        return None

    def _require_active(self) -> None:
        if not self._active or self._execution is None:
            raise RuntimeError("PMPCheckerEnv must be entered before driving the DUT")

    def _require_no_pending(self, action: str) -> None:
        if self._pending_offer is not None:
            raise RuntimeError(
                f"cannot {action} while an offered request has not been accepted"
            )
        if self._pending_accepted is not None:
            raise RuntimeError(
                f"cannot {action} while an accepted request has no response consumer"
            )

    @property
    def offered_count(self) -> int:
        return self._offered

    @property
    def accepted_count(self) -> int:
        return self._accepted

    @property
    def responded_count(self) -> int:
        return self._responded

    @property
    def outstanding_count(self) -> int:
        return self._offered - self._responded

    @property
    def cycles(self) -> int:
        return self._cycles

    @staticmethod
    def _coerce_pmp(pmp) -> tuple[PMPEntry, ...]:
        return _normalize_pmp_table(pmp)

    @staticmethod
    def _coerce_pma(pma) -> tuple[PMAEntry, ...]:
        return _normalize_pma_table(pma)

    def _build_payload(
        self,
        *,
        valid: int,
        reset: int,
        addr: int,
        cmd: int,
        mode: int,
        debug: int,
        pmp,
        pma,
    ) -> dict[str, int]:
        payload: dict[str, int] = {
            "reset": reset,
            "mode": mode,
            "debug": debug,
            "valid": valid,
            "addr": addr,
            "cmd": cmd,
        }
        for index, entry in enumerate(pmp):
            for field in PMP_FIELD_WIDTHS:
                payload[f"pmp_{index}_{field}"] = getattr(entry, field)
        for index, entry in enumerate(pma):
            for field in PMA_FIELD_WIDTHS:
                payload[f"pma_{index}_{field}"] = getattr(entry, field)
        return payload

    def _policy_key(self, payload: Mapping[str, int]) -> tuple:
        return tuple(
            (key, value)
            for key, value in payload.items()
            if key not in ("reset", "valid")
        )

    def _drive(self, payload: Mapping[str, int]) -> None:
        self.ports.inputs.drive(dict(payload))
        self._last_payload = dict(payload)

    def _sample(self) -> tuple[Any, dict[str, int], dict[str, int]]:
        snapshot = self.ports.outputs.sample()
        actual = {
            name: snapshot[name].as_int()
            for name in OUTPUT_FIELD_WIDTHS
        }
        widths = {
            name: snapshot[name].width
            for name in OUTPUT_FIELD_WIDTHS
        }
        return snapshot, actual, widths

    def _check_output_widths(self, widths: Mapping[str, int]) -> None:
        mismatched = {
            name: (widths[name], OUTPUT_FIELD_WIDTHS[name])
            for name in OUTPUT_FIELD_WIDTHS
            if widths[name] != OUTPUT_FIELD_WIDTHS[name]
        }
        if mismatched:
            raise AssertionError(
                f"output sampling width mismatch (actual, expected): {mismatched}"
            )

    def _compare(
        self,
        matrix_id: str | None,
        *,
        expected: dict[str, int] | None,
        actual: dict[str, int],
        compare: bool,
        snapshot: Any,
        valid: int,
        reset: int,
        widths: Mapping[str, int],
        offered: bool = False,
        accepted: bool = False,
        responded: bool = True,
        accepted_cycle: int | None = None,
    ) -> StepResult:
        if compare:
            if expected is None:
                raise AssertionError(
                    f"{matrix_id}: independent model has no defined initial cmd/attributes; "
                    "compare only after a valid sampled query"
                )
            effective_id = matrix_id or "M-SAMPLE-ACCEPT"
            self.checker.compare(effective_id, expected=expected, actual=actual)
        return StepResult(
            actual=actual,
            expected=expected,
            snapshot=snapshot,
            valid=valid,
            reset=reset,
            matrix_id=matrix_id,
            widths=dict(widths),
            spec_widths=dict(OUTPUT_FIELD_WIDTHS),
            offered=offered,
            accepted=accepted,
            responded=responded,
            accepted_cycle=accepted_cycle,
        )

    @staticmethod
    def _select_edge_table(query, table, hit_index):
        """Pick the table entry that best explains the boundary under test."""
        if hit_index is not None:
            return (table, hit_index, table[hit_index], True)
        empty_candidate = None
        first_active = None
        for idx, entry in enumerate(table):
            if entry.cfg_a == 0:
                continue
            if first_active is None:
                first_active = (table, idx, entry, False)
            if entry.cfg_a != 1:
                continue
            upper = boundary48(entry.addr)
            lower = boundary48(table[idx - 1].addr) if idx > 0 else 0
            if query.addr == upper:
                return (table, idx, entry, False)
            if lower >= upper and empty_candidate is None:
                empty_candidate = (table, idx, entry, False)
        if empty_candidate is not None:
            return empty_candidate
        return first_active

    def _edge_coverage(
        self, query: PMPCheckerQuery, actual: dict[str, int]
    ) -> None:
        if self.coverage is None:
            return
        classification = self.model.last_match_classification()
        self.coverage.sample_accepted(
            cmd=query.cmd,
            table_hits=classification["table_hits"],
            resp_mmio=actual["io_resp_mmio"],
            pma_atomic=classification["pma_atomic"],
            pmp_hit=classification["pmp_hit"],
            pmp_lock=classification["pmp_lock"],
            mode_high=(query.mode >> 1) & 1,
            mode_low=query.mode & 1,
        )

        computed_pmp = self.model.last_computed_pmp_hits
        computed_pma = self.model.last_computed_pma_hits
        pmp_index = next((i for i, h in enumerate(computed_pmp) if h), None)
        pma_index = next((i for i, h in enumerate(computed_pma) if h), None)

        chosen = self._select_edge_table(query, query.pmp, pmp_index)
        if chosen is None:
            chosen = self._select_edge_table(query, query.pma, pma_index)
        if chosen is None:
            match_mode = 0
            range_case = "not_applicable"
            mask_case = "not_applicable"
            cfg_align = "low10_zero"
        else:
            table, idx, entry, hit = chosen
            match_mode, range_case, mask_case, cfg_align = _edge_entry_classification(
                table, idx, entry, query.addr, hit=hit
            )
        if computed_pmp[0] and computed_pmp[31]:
            priority_case = "idx0_31_overlap"
        elif pmp_index is not None and pma_index is not None and pmp_index != pma_index:
            priority_case = "pmp_pma_diff_index"
        elif pmp_index is not None and query.pmp[pmp_index].cfg_l == 1:
            priority_case = "locked_item_hit"
        else:
            priority_case = "none"

        self.coverage.sample_edge(
            window_point=query.addr,
            debug=query.debug,
            match_mode=match_mode,
            range_case=range_case,
            mask_case=mask_case,
            cfg_align=cfg_align,
            priority_case=priority_case,
        )

    def _cycle_coverage(
        self,
        *,
        payload: Mapping[str, int],
        valid: int,
        reset: int,
        query: PMPCheckerQuery | None,
        actual: dict[str, int] | None,
    ) -> None:
        if self.coverage is None:
            return
        if reset == 0:
            if self._reset_state == "pending":
                self.coverage.sample_reset(
                    reset=0,
                    valid=valid,
                    reset_event=(
                        "release_idle" if valid == 0 else "immediate_recovery"
                    ),
                )
                self._reset_state = "idle_seen" if valid == 0 else None
            elif self._reset_state == "idle_seen" and valid == 1:
                self.coverage.sample_reset(
                    reset=0,
                    valid=valid,
                    reset_event="delayed_recovery",
                )
                self._reset_state = None
            policy = self._policy_key(payload)
            policy_changed = 0
            if self._last_policy is not None and policy != self._last_policy:
                policy_changed = 1
            history = (
                "consecutive"
                if valid == 1 and self._prev_valid_edge == 1
                else "after_idle"
                if valid == 1
                else "idle_hold"
            )
            self.coverage.sample_cycle(
                valid=valid, history=history, policy_changed=policy_changed
            )
            self._last_policy = policy
            self._prev_valid_edge = valid
            if valid == 1 and query is not None and actual is not None:
                self._edge_coverage(query, actual)
        else:
            self._prev_valid_edge = None
            self._reset_state = "pending"
            self.coverage.sample_reset(
                reset=1,
                valid=valid,
                reset_event="same_edge" if valid == 1 else "during_reset",
            )


    async def step(
        self,
        *,
        valid: int,
        reset: int = 0,
        addr: int = 0,
        cmd: int = 0,
        mode: int = 0,
        debug: int = 0,
        pmp=None,
        pma=None,
        matrix_id: str | None = None,
        compare: bool = True,
        sample_coverage: bool = True,
    ) -> StepResult:
        """Drive one clocked cycle ending in a rising edge and check outputs."""
        self._require_active()
        self._require_no_pending("advance a raw step")
        validate_int("valid", valid, width=1)
        validate_int("reset", reset, width=1)
        validate_int("addr", addr, width=48)
        validate_int("cmd", cmd, width=3)
        validate_int("mode", mode, width=2)
        validate_int("debug", debug, width=1)
        pmp_table = self._coerce_pmp(pmp)
        pma_table = self._coerce_pma(pma)
        query = (
            PMPCheckerQuery(
                addr=addr,
                cmd=cmd,
                mode=mode,
                debug=debug,
                pmp=pmp_table,
                pma=pma_table,
            )
            if valid == 1
            else None
        )
        payload = self._build_payload(
            valid=valid,
            reset=reset,
            addr=addr,
            cmd=cmd,
            mode=mode,
            debug=debug,
            pmp=pmp_table,
            pma=pma_table,
        )
        self._drive(payload)
        if reset == 1:
            self.model.reset_async()
        await RisingEdge(self.dut.clock)
        self._cycles += 1
        self.model.clock_edge(query=query, reset=reset)
        snapshot, actual, widths = self._sample()
        self._check_output_widths(widths)
        expected = self.model.expected_outputs()
        if sample_coverage:
            self._cycle_coverage(
                payload=payload,
                valid=valid,
                reset=reset,
                query=query,
                actual=actual,
            )
        accepted = valid == 1 and reset == 0
        return self._compare(
            matrix_id,
            expected=expected,
            actual=actual,
            compare=compare,
            snapshot=snapshot,
            valid=valid,
            reset=reset,
            widths=widths,
            offered=False,
            accepted=accepted,
            responded=True,
            accepted_cycle=self._cycles if accepted else None,
        )

    def offer(
        self,
        request: "PMPCheckerRequest | Mapping[str, Any]",
        *,
        matrix_id: str = "M-SAMPLE-ACCEPT",
        compare: bool = True,
        sample_coverage: bool = True,
        expected: Mapping[str, int] | None = None,
    ) -> TransactionHandle:
        """Validate and drive a request as offered; acceptance needs a rising edge."""
        self._require_active()
        self._require_no_pending("offer a request")
        if isinstance(request, PMPCheckerRequest):
            normalized = request
        elif isinstance(request, Mapping):
            normalized = PMPCheckerRequest.from_mapping(request)
        else:
            raise TypeError(
                "request must be a PMPCheckerRequest or mapping, "
                f"got {type(request).__name__}"
            )
        expected_override = (
            _validate_response_fields("expected", expected)
            if expected is not None
            else None
        )
        payload = self._build_payload(
            valid=1,
            reset=0,
            addr=normalized.addr,
            cmd=normalized.cmd,
            mode=normalized.mode,
            debug=normalized.debug,
            pmp=normalized.pmp,
            pma=normalized.pma,
        )
        self._drive(payload)
        handle = TransactionHandle(
            request=normalized,
            matrix_id=matrix_id,
            expected_override=expected_override,
            compare=compare,
            sample_coverage=sample_coverage,
            state="offered",
            offered_cycle=self._cycles,
        )
        self._pending_offer = handle
        self._offered += 1
        return handle

    async def accept(
        self,
        handle: TransactionHandle,
        *,
        timeout_cycles: int = 1,
    ) -> TransactionHandle:
        """Advance the acceptance edge for the currently offered request."""
        self._require_active()
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"handle must be a TransactionHandle, got {type(handle).__name__}"
            )
        if self._pending_offer is not handle or handle.state != "offered":
            raise RuntimeError("accept() requires the currently offered request handle")
        request = handle.request
        query = PMPCheckerQuery(
            addr=request.addr,
            cmd=request.cmd,
            mode=request.mode,
            debug=request.debug,
            pmp=request.pmp,
            pma=request.pma,
        )
        payload = self._last_payload
        await RisingEdge(self.dut.clock)
        self._cycles += 1
        self.model.clock_edge(query=query, reset=0)
        snapshot, actual, widths = self._sample()
        self._check_output_widths(widths)
        expected = self.model.expected_outputs()
        if handle.sample_coverage:
            self._cycle_coverage(
                payload=payload,
                valid=1,
                reset=0,
                query=query,
                actual=actual,
            )
        handle.state = "accepted"
        handle.accepted = True
        handle.accepted_cycle = self._cycles
        handle.snapshot = snapshot
        handle._actual = actual
        handle._widths = widths
        handle._expected = expected
        self._pending_offer = None
        self._pending_accepted = handle
        self._accepted += 1
        return handle

    async def wait_response(
        self,
        handle: TransactionHandle,
        *,
        timeout_cycles: int = 1,
    ) -> StepResult:
        """Return the sampled response for an accepted request and compare it."""
        self._require_active()
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"handle must be a TransactionHandle, got {type(handle).__name__}"
            )
        if self._pending_accepted is not handle or handle.state != "accepted":
            raise RuntimeError(
                "wait_response() requires an accepted request whose response is pending"
            )
        expected = (
            handle.expected_override
            if handle.expected_override is not None
            else handle._expected
        )
        result = StepResult(
            actual=dict(handle._actual),
            expected=dict(expected) if expected is not None else None,
            snapshot=handle.snapshot,
            valid=1,
            reset=0,
            matrix_id=handle.matrix_id,
            widths=dict(handle._widths),
            spec_widths=dict(OUTPUT_FIELD_WIDTHS),
            offered=True,
            accepted=True,
            responded=True,
            accepted_cycle=handle.accepted_cycle,
        )
        handle.response = result
        handle.state = "responded"
        handle.responded = True
        self._pending_accepted = None
        self._responded += 1
        if handle.compare:
            if expected is None:
                raise AssertionError(
                    f"{handle.matrix_id}: independent model has no defined initial "
                    "cmd/attributes; compare only after a valid sampled query"
                )
            effective_id = handle.matrix_id or "M-SAMPLE-ACCEPT"
            self.checker.compare(
                effective_id,
                expected=result.expected,
                actual=result.actual,
            )
        return result

    async def send(
        self,
        request: "PMPCheckerRequest | Mapping[str, Any]",
        *,
        matrix_id: str = "M-SAMPLE-ACCEPT",
        compare: bool = True,
        sample_coverage: bool = True,
        expected: Mapping[str, int] | None = None,
        timeout_cycles: int = 1,
    ) -> StepResult:
        """Offer, accept and return the response for one request in one call."""
        handle = self.offer(
            request,
            matrix_id=matrix_id,
            compare=compare,
            sample_coverage=sample_coverage,
            expected=expected,
        )
        await self.accept(handle, timeout_cycles=timeout_cycles)
        return await self.wait_response(handle, timeout_cycles=timeout_cycles)

    async def query(
        self,
        *,
        addr: int,
        cmd: int,
        mode: int = 0,
        debug: int = 0,
        pmp=None,
        pma=None,
        matrix_id: str = "M-SAMPLE-ACCEPT",
        compare: bool = True,
        sample_coverage: bool = True,
    ) -> StepResult:
        """Drive one legal valid query at the next rising edge."""
        request = PMPCheckerRequest(
            addr=addr,
            cmd=cmd,
            mode=mode,
            debug=debug,
            pmp=pmp,
            pma=pma,
        )
        return await self.send(
            request,
            matrix_id=matrix_id,
            compare=compare,
            sample_coverage=sample_coverage,
        )

    async def idle(
        self,
        *,
        addr: int = 0,
        cmd: int = 0,
        mode: int = 0,
        debug: int = 0,
        pmp=None,
        pma=None,
        matrix_id: str = "M-SAMPLE-HOLD-IDLE",
        compare: bool = True,
        sample_coverage: bool = True,
    ) -> StepResult:
        """Drive one invalid cycle with possibly changed payload/config."""
        return await self.step(
            valid=0,
            reset=0,
            addr=addr,
            cmd=cmd,
            mode=mode,
            debug=debug,
            pmp=pmp,
            pma=pma,
            matrix_id=matrix_id,
            compare=compare,
            sample_coverage=sample_coverage,
        )

    async def finish(
        self,
        *,
        timeout_cycles: int = 0,
        observe_cycles: int = 0,
    ) -> FinishSummary:
        """Verify every offered request was accepted and responded, without replay."""
        self._require_active()
        for name, value in (
            ("timeout_cycles", timeout_cycles),
            ("observe_cycles", observe_cycles),
        ):
            if type(value) is not int or value < 0:
                raise ValueError(
                    f"{name} must be a non-negative int, got {value!r}"
                )
        outstanding = self._offered - self._responded
        if (
            self._pending_offer is not None
            or self._pending_accepted is not None
            or outstanding != 0
            or self._accepted != self._offered
        ):
            raise AssertionError(
                "unsettled transaction obligations: "
                f"offered={self._offered}, accepted={self._accepted}, "
                f"responded={self._responded}, outstanding={outstanding}, "
                f"pending_offer={self._pending_offer is not None}, "
                f"pending_response={self._pending_accepted is not None}"
            )
        observed = 0
        if observe_cycles:
            if self._last_payload is None:
                raise RuntimeError(
                    "cannot observe hold cycles before any accepted query"
                )
            for _ in range(observe_cycles):
                payload = dict(self._last_payload)
                payload["valid"] = 0
                payload["reset"] = 0
                self._drive(payload)
                await RisingEdge(self.dut.clock)
                self._cycles += 1
                self.model.clock_edge(query=None, reset=0)
                snapshot, actual, widths = self._sample()
                self._check_output_widths(widths)
                expected = self.model.expected_outputs()
                if self.coverage is not None:
                    self._cycle_coverage(
                        payload=payload,
                        valid=0,
                        reset=0,
                        query=None,
                        actual=actual,
                    )
                self._compare(
                    "M-SAMPLE-HOLD-IDLE",
                    expected=expected,
                    actual=actual,
                    compare=expected is not None,
                    snapshot=snapshot,
                    valid=0,
                    reset=0,
                    widths=widths,
                    offered=False,
                    accepted=False,
                    responded=True,
                    accepted_cycle=None,
                )
                observed += 1
        return FinishSummary(
            offered=self._offered,
            accepted=self._accepted,
            responded=self._responded,
            outstanding=0,
            cycles=self._cycles,
            observed_hold_cycles=observed,
        )

    async def reset(self, *, sample_coverage: bool = True) -> None:
        """Apply a clocked reset and leave reset deasserted for the next step."""
        self._require_active()
        self._require_no_pending("apply reset")
        pmp = make_pmp_table()
        pma = make_pma_table()
        payload = self._build_payload(
            valid=0, reset=1, addr=0, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma
        )
        self._drive(payload)
        self.model.reset_async()
        await RisingEdge(self.dut.clock)
        self._cycles += 1
        if sample_coverage:
            self._cycle_coverage(
                payload=payload,
                valid=0,
                reset=1,
                query=None,
                actual=None,
            )
        payload["reset"] = 0
        self._drive(payload)
        self._last_policy = None
        self._prev_valid_edge = None

    async def assert_reset_async(
        self,
        *,
        sample_coverage: bool = True,
    ) -> StepResult:
        """Assert async reset between edges, check the cleared level, then release.

        The clock stays low: reset is raised after a falling edge and released
        before the next rising edge, so no clocked write is involved.
        """
        self._require_active()
        self._require_no_pending("assert async reset")
        await FallingEdge(self.dut.clock)
        if self._last_payload is None:
            baseline = self._build_payload(
                valid=0,
                reset=0,
                addr=0,
                cmd=0,
                mode=0,
                debug=0,
                pmp=make_pmp_table(),
                pma=make_pma_table(),
            )
        else:
            baseline = dict(self._last_payload)
        payload = dict(baseline)
        payload["reset"] = 1
        payload["valid"] = 0
        self._drive(payload)
        self.model.reset_async()
        await CombStable()
        snapshot, actual, widths = self._sample()
        self._check_output_widths(widths)
        expected = self.model.expected_outputs()
        if sample_coverage and self.coverage is not None:
            self._reset_state = "pending"
            self.coverage.sample_reset(
                reset=1, valid=0, reset_event="between_edges"
            )
        result = self._compare(
            "M-RESET-ASYNC",
            expected=expected,
            actual=actual,
            compare=expected is not None,
            snapshot=snapshot,
            valid=0,
            reset=1,
            widths=widths,
            offered=False,
            accepted=False,
            responded=True,
            accepted_cycle=None,
        )
        payload["reset"] = 0
        self._drive(payload)
        await CombStable()
        self._last_policy = None
        self._prev_valid_edge = None
        return result
