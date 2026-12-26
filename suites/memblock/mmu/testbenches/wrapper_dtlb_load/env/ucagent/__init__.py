"""Toffee test environment for TlbStorageWrapper_1.

Responsibilities (package-layout):
- bundle: bind every input/output port group from the actual Picker package
  attributes, checking direction and ownership at construction. Missing
  fields and duplicate bindings raise. Output fields that are not exported
  (currently read port 3 two-stage fields, OBS-P3-S2 / R-07) are recorded
  as clipped instead of silently defaulted; when a later RTL exports them
  the same binding path picks them up automatically.
- driver: a single owner writes the complete input Bundle at the
  falling-edge drive window for each contract cycle.
- monitor: one SamplingMonitor captures the full output Bundle at every
  rising edge (the response beat for the request sampled at that edge).
- comparison: independent expected values are supplied by the caller and
  compared through the framework ut_check (Toffee Scoreboard) using the
  same immutable snapshot that is used for coverage.
- coverage: the same snapshot is forwarded to the coverage.py sample entry
  points on the single consumption path.

Port timing contract (docs/spec/design/TlbStorageWrapper_1.md):
- Requests, writes, sfence and CSR context are sampled at posedge clock.
- The response for a read request sampled at edge E is observed on the
  output pins right after E (the next beat); there is no response valid or
  backpressure.  Only ports whose request valid was 1 at E own a response.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any, Optional

from toffee import (
    Bundle,
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.wrapper_dtlb_load import coverage as coverage_model

__all__ = [
    "TlbStorageEnv",
    "TlbStorageDriver",
    "Beat",
    "RequestHandle",
    "Acceptance",
    "Response",
    "FinishReport",
    "OutstandingTransactionError",
    "compare_read",
    "compare_fields",
    "minimal_read_request",
    "empty_table_expectation",
    "MINIMAL_READ_PORT",
    "MINIMAL_READ_REQUEST",
    "MINIMAL_WRITE_ENTRY",
    "EXPECTED_EMPTY_TABLE_MISS",
    "EXPECTED_SECTOR_HIT",
    "READ_PORTS",
    "READ_REQ_WIDTHS",
    "WRITE_WIDTHS",
    "SFENCE_WIDTHS",
    "CONTEXT_WIDTHS",
    "CONTEXT_PINS",
    "SINGLE_STAGE_RESPONSE_FIELDS",
    "TWO_STAGE_RESPONSE_FIELDS",
    "RESPONSE_FIELD_WIDTHS",
]

READ_PORTS = 4

# Input widths from TlbStorageWrapper_1/component_spec.md port table.
READ_REQ_WIDTHS = {"vpn": 38, "s2xlate": 2, "fromHwPrefetch": 1}

WRITE_WIDTHS = {
    "s2xlate": 2,
    "s1_entry_tag": 35,
    "s1_entry_asid": 16,
    "s1_entry_vmid": 14,
    "s1_entry_n": 1,
    "s1_entry_pbmt": 2,
    "s1_entry_perm_d": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_perm_g": 1,
    "s1_entry_perm_u": 1,
    "s1_entry_perm_x": 1,
    "s1_entry_perm_w": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_level": 2,
    "s1_entry_v": 1,
    "s1_entry_ppn": 41,
    **{f"s1_ppn_low_{i}": 3 for i in range(8)},
    **{f"s1_valididx_{i}": 1 for i in range(8)},
    **{f"s1_pteidx_{i}": 1 for i in range(8)},
    "s1_pf": 1,
    "s1_af": 1,
    "s2_entry_tag": 38,
    "s2_entry_vmid": 14,
    "s2_entry_n": 1,
    "s2_entry_pbmt": 2,
    "s2_entry_ppn": 38,
    "s2_entry_perm_d": 1,
    "s2_entry_perm_a": 1,
    "s2_entry_perm_x": 1,
    "s2_entry_perm_w": 1,
    "s2_entry_perm_r": 1,
    "s2_entry_level": 2,
    "s2_gpf": 1,
    "s2_gaf": 1,
    "fromHwPrefetch": 1,
}

SFENCE_WIDTHS = {"rs1": 1, "rs2": 1, "addr": 50, "id": 16, "hv": 1, "hg": 1}

CONTEXT_PINS = {
    "satp_asid": "io_csr_satp_asid",
    "vsatp_asid": "io_csr_vsatp_asid",
    "hgatp_vmid": "io_csr_hgatp_vmid",
    "mbmc_BME": "io_csr_mbmc_BME",
    "mbmc_CMODE": "io_csr_mbmc_CMODE",
    "priv_fenceVirt": "io_csr_priv_fenceVirt",
    "pfRefresh_enable": "io_csr_pfRefresh_enable",
}

CONTEXT_WIDTHS = {
    "satp_asid": 16,
    "vsatp_asid": 16,
    "hgatp_vmid": 16,
    "mbmc_BME": 1,
    "mbmc_CMODE": 1,
    "priv_fenceVirt": 1,
    "pfRefresh_enable": 1,
}

SINGLE_STAGE_RESPONSE_FIELDS = (
    "hit",
    "ppn_0",
    "pbmt_0",
    "g_pbmt_0",
    "perm_0_pf",
    "perm_0_af",
    "perm_0_v",
    "perm_0_d",
    "perm_0_a",
    "perm_0_u",
    "perm_0_x",
    "perm_0_w",
    "perm_0_r",
    "g_perm_0_pf",
    "g_perm_0_af",
    "g_perm_0_d",
    "g_perm_0_a",
    "g_perm_0_x",
    "g_perm_0_w",
    "g_perm_0_r",
)

TWO_STAGE_RESPONSE_FIELDS = (
    "ppn_1",
    "pbmt_1",
    "g_pbmt_1",
    "perm_1_pf",
    "perm_1_af",
    "perm_1_v",
    "perm_1_d",
    "perm_1_a",
    "perm_1_u",
    "perm_1_x",
    "perm_1_w",
    "perm_1_r",
    "g_perm_1_pf",
    "g_perm_1_af",
    "g_perm_1_d",
    "g_perm_1_a",
    "g_perm_1_x",
    "g_perm_1_w",
    "g_perm_1_r",
    "s2xlate_0",
)

RESPONSE_FIELD_WIDTHS = {
    "hit": 1,
    "ppn_0": 36,
    "ppn_1": 36,
    "pbmt_0": 2,
    "pbmt_1": 2,
    "g_pbmt_0": 2,
    "g_pbmt_1": 2,
    "s2xlate_0": 2,
}
for _stage in (0, 1):
    for _name in ("pf", "af", "v", "d", "a", "u", "x", "w", "r"):
        RESPONSE_FIELD_WIDTHS[f"perm_{_stage}_{_name}"] = 1
    for _name in ("pf", "af", "d", "a", "x", "w", "r"):
        RESPONSE_FIELD_WIDTHS[f"g_perm_{_stage}_{_name}"] = 1


def _input_schema() -> dict[str, str]:
    """Map transaction keys to real DUT input port names."""
    schema: dict[str, str] = {"reset": "reset"}
    for port in range(READ_PORTS):
        schema[f"r{port}_valid"] = f"io_r_req_{port}_valid"
        for name in READ_REQ_WIDTHS:
            schema[f"r{port}_{name}"] = f"io_r_req_{port}_bits_{name}"
    schema["w_valid"] = "io_w_valid"
    for name in WRITE_WIDTHS:
        schema[f"w_{name}"] = f"io_w_bits_data_{name}"
    schema["sfence_valid"] = "io_sfence_valid"
    for name in SFENCE_WIDTHS:
        schema[f"sfence_{name}"] = f"io_sfence_bits_{name}"
    schema["pf_clear"] = "io_pfClear"
    for name, pin in CONTEXT_PINS.items():
        schema[f"csr_{name}"] = pin
    return schema


def _validate_schema(dut, schema: Mapping[str, str], *, expect_input: bool) -> set[str]:
    """Verify port existence, actual direction and single ownership."""
    seen: set[str] = set()
    for key, pin_name in schema.items():
        if pin_name in seen:
            raise ValueError(
                f"drive conflict: port {pin_name!r} bound more than once "
                f"(field {key!r})"
            )
        seen.add(pin_name)
        try:
            pin = getattr(dut, pin_name)
        except AttributeError as exc:
            raise ValueError(
                f"missing port {pin_name!r} required by field {key!r}"
            ) from exc
        is_in = bool(pin.IsInIO())
        is_out = bool(pin.IsOutIO())
        if expect_input and not is_in:
            raise ValueError(
                f"port {pin_name!r} must be an input (in={is_in}, out={is_out})"
            )
        if not expect_input and not is_out:
            raise ValueError(
                f"port {pin_name!r} must be an output (in={is_in}, out={is_out})"
            )
    return seen


@dataclass(frozen=True)
class Beat:
    """One contract beat: driven inputs and the sampled output snapshot."""

    cycle: int
    tick: Any
    snapshot: Any
    request_mask: int
    reads: Mapping[int, Mapping[str, int]]
    write: Optional[Mapping[str, int]]
    sfence: Optional[Mapping[str, int]]
    reset: int
    pf_clear: int
    response_fields: Mapping[int, tuple[str, ...]]

    def field(self, name: str) -> int:
        return self.snapshot[name].as_int()

    def hit(self, port: int) -> int:
        return self.snapshot[f"r{port}_hit"].as_int()

    def ppn0(self, port: int) -> int:
        return self.snapshot[f"r{port}_ppn_0"].as_int()

    def multi_hit(self) -> int:
        return self.snapshot["multiHit"].as_int()

    def active_ports(self) -> list[int]:
        return [p for p in range(READ_PORTS) if self.request_mask & (1 << p)]

    def response(self, port: int) -> dict[str, int]:
        return {
            name: self.snapshot[f"r{port}_{name}"].as_int()
            for name in self.response_fields[port]
        }


def compare_read(
    ut_check,
    matrix_id: str,
    *,
    expected_hit: int,
    actual_hit: int,
    expected_ppn0: Optional[int] = None,
    actual_ppn0: Optional[int] = None,
) -> None:
    """Compare hit (and optional PPN) through the framework ut_check.

    The expected values must come from an independent oracle, never from
    the observed output.  When ``expected_ppn0`` is None only the hit bit
    is compared, so undefined miss data is never treated as a criterion.
    """
    expected_hit = int(expected_hit)
    actual_hit = int(actual_hit)
    if expected_ppn0 is None:
        ut_check(matrix_id, expected=expected_hit, actual=actual_hit)
        return
    ut_check(
        matrix_id,
        expected=(expected_hit, int(expected_ppn0)),
        actual=(actual_hit, int(actual_ppn0)),
    )


def compare_fields(
    ut_check,
    matrix_id: str,
    *,
    expected: Mapping[str, int],
    actual: Mapping[str, int],
) -> None:
    """Compare a named field mapping through the same ut_check path.

    Field order is normalised by name, so mapping insertion order is a
    contract-allowed variation.  A single differing field or bit is
    reported at this comparison point.
    """
    names = tuple(sorted(expected))
    if set(actual) != set(names):
        raise ValueError(
            f"field set mismatch: expected {list(names)}, actual {sorted(actual)}"
        )
    expected_items = tuple((name, int(expected[name])) for name in names)
    actual_items = tuple((name, int(actual[name])) for name in names)
    ut_check(matrix_id, expected=expected_items, actual=actual_items)


MINIMAL_READ_PORT = 0
MINIMAL_READ_REQUEST = {"vpn": 0x12342, "s2xlate": 0, "fromHwPrefetch": 0}
MINIMAL_WRITE_ENTRY = {
    "s2xlate": 0,
    "s1_entry_tag": 0x2468,
    "s1_entry_asid": 3,
    "s1_entry_level": 0,
    "s1_entry_v": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_ppn": 0x34560 >> 3,
    "s1_valididx_2": 1,
    "s1_ppn_low_2": 5,
}
EXPECTED_EMPTY_TABLE_MISS = {"hit": 0}
EXPECTED_SECTOR_HIT = {"hit": 1, "ppn_0": 0x34565}


def minimal_read_request(
    port: int = MINIMAL_READ_PORT, vpn: int = 0x12342
) -> dict[int, dict[str, int]]:
    """Build the minimal legal read transaction on an empty-table state."""
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port < READ_PORTS:
        raise ValueError(f"invalid read port {port!r}")
    vpn_width = READ_REQ_WIDTHS["vpn"]
    if isinstance(vpn, bool) or not isinstance(vpn, int) or not 0 <= vpn < (1 << vpn_width):
        raise ValueError(f"vpn={vpn!r} out of {vpn_width}-bit range")
    return {port: {"vpn": vpn, "s2xlate": 0, "fromHwPrefetch": 0}}


def empty_table_expectation(ports) -> dict[int, dict[str, int]]:
    """Independent property expectation: empty table after reset misses."""
    result: dict[int, dict[str, int]] = {}
    for port in ports:
        if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port < READ_PORTS:
            raise ValueError(f"invalid read port {port!r}")
        result[port] = dict(EXPECTED_EMPTY_TABLE_MISS)
    return result


@dataclass
class RequestHandle:
    """Handle for one issued request in the public transaction API."""

    seq: int
    cycle: int
    reads: Mapping[int, Mapping[str, int]]
    write: Optional[Mapping[str, int]]
    sfence: Optional[Mapping[str, int]]
    pf_clear: int
    reset: int
    context: Mapping[str, int]
    coverage_hook: Optional[Callable[[Beat], None]] = None
    state: str = "issued"
    beat: Optional[Beat] = None
    accepted_tick: Any = None
    accepted_cycle: Optional[int] = None

    @property
    def request_mask(self) -> int:
        mask = 0
        for port, req in self.reads.items():
            if req["valid"]:
                mask |= 1 << port
        return mask

    @property
    def active_ports(self) -> tuple[int, ...]:
        return tuple(p for p in range(READ_PORTS) if self.request_mask & (1 << p))


@dataclass(frozen=True)
class Acceptance:
    """Result of the acceptance event (request sampled at a rising edge)."""

    handle: RequestHandle
    cycle: int
    tick: Any
    request_mask: int
    active_ports: tuple[int, ...]


@dataclass(frozen=True)
class Response:
    """Immutable response record sampled at the acceptance edge."""

    handle: RequestHandle
    beat: Beat
    ports: tuple[int, ...]
    sampled_widths: Mapping[int, Mapping[str, int]]
    clipped_fields: Mapping[int, tuple[str, ...]]
    spec_widths: Mapping[str, int]

    def _require_port(self, port: int) -> None:
        if port not in self.ports:
            raise ValueError(
                f"port {port} had no valid request; bubble output is not a response"
            )

    def hit(self, port: int) -> int:
        self._require_port(port)
        return self.beat.hit(port)

    def multi_hit(self) -> int:
        return self.beat.multi_hit()

    def field(self, port: int, name: str) -> int:
        self._require_port(port)
        if name in self.clipped_fields.get(port, ()):
            raise KeyError(
                f"response field {name!r} for port {port} is clipped in this binding"
            )
        if name not in self.beat.response_fields[port]:
            raise KeyError(f"unknown response field {name!r} for port {port}")
        return self.beat.snapshot[f"r{port}_{name}"].as_int()

    def fields(self, port: int) -> dict[str, int]:
        self._require_port(port)
        return {
            name: self.beat.snapshot[f"r{port}_{name}"].as_int()
            for name in self.beat.response_fields[port]
        }

    def width(self, port: int, name: str) -> int:
        self._require_port(port)
        if name in self.clipped_fields.get(port, ()):
            raise KeyError(
                f"response field {name!r} for port {port} is clipped in this binding"
            )
        if name not in self.sampled_widths[port]:
            raise KeyError(f"unknown response field {name!r} for port {port}")
        return self.sampled_widths[port][name]

    def width_mismatches(self) -> dict[tuple[int, str], dict[str, int]]:
        mismatches = {}
        for port in self.ports:
            for name, actual in self.sampled_widths[port].items():
                expected = self.spec_widths[name]
                if actual != expected:
                    mismatches[(port, name)] = {
                        "expected": expected,
                        "actual": actual,
                    }
        return mismatches


@dataclass(frozen=True)
class FinishReport:
    """Counts verified by the finish event."""

    issued: int
    accepted: int
    responded: int
    outstanding_issued: int
    outstanding_accepted: int


class OutstandingTransactionError(RuntimeError):
    """Raised by finish() when issued/accepted obligations remain open."""


class TlbStorageDriver:
    """Single owner of every TlbStorageWrapper_1 input pin except clock."""

    def __init__(self, clock, inputs: Bundle) -> None:
        self.clock = clock
        self.inputs = inputs

    async def drive(self, payload: Mapping[str, int], *, at_drive_window: bool) -> None:
        if not at_drive_window:
            await FallingEdge(self.clock)
        self.inputs.drive(payload)


class TlbStorageEnv:
    """Transaction-level environment around one registered native DUT."""

    def __init__(
        self, dut, ut_check, *, coverage=None, sample_coverage: bool = True
    ) -> None:
        self.dut = dut
        self._ut_check = ut_check
        self._coverage = coverage if coverage is not None else coverage_model
        self._sample_coverage = bool(sample_coverage)
        self._context = {name: 0 for name in CONTEXT_WIDTHS}
        self._cycle = 0
        self._last_beat: Optional[Beat] = None
        self._backend = None
        self._execution = None
        self._monitor = None
        self._stack: Optional[AsyncExitStack] = None
        self._at_drive_window = False
        self._seq = 0
        self._issued_count = 0
        self._accepted_count = 0
        self._responded_count = 0
        self._pending_issue: Optional[RequestHandle] = None
        self._accepted_pending: list[RequestHandle] = []

        self._input_schema = _input_schema()
        input_pins = _validate_schema(self.dut, self._input_schema, expect_input=True)
        self._output_schema, self.response_fields, self.clipped_response_fields = (
            self._build_output_schema()
        )
        output_pins = _validate_schema(
            self.dut, self._output_schema, expect_input=False
        )
        overlap = input_pins & output_pins
        if overlap:
            raise ValueError(
                f"input/output binding overlap: {sorted(overlap)}"
            )

        self.inputs = Bundle.bind(self.dut, self._input_schema, path="inputs")
        self.outputs = Bundle.bind(self.dut, self._output_schema, path="outputs")
        # Drive inputs immediately at the falling-edge drive window so the
        # DUT samples the new values at the following rising edge.
        for pin_name in self._input_schema.values():
            getattr(self.dut, pin_name).AsImmWrite()
        self._driver = TlbStorageDriver(self.dut.clock, self.inputs)

    # ------------------------------------------------------------------
    # Binding
    # ------------------------------------------------------------------
    def _build_output_schema(
        self,
    ) -> tuple[dict[str, str], dict[int, tuple[str, ...]], dict[int, tuple[str, ...]]]:
        schema: dict[str, str] = {"multiHit": "io_multiHit"}
        bound_fields: dict[int, tuple[str, ...]] = {}
        clipped: dict[int, tuple[str, ...]] = {}
        for port in range(READ_PORTS):
            names: list[str] = []
            missing_two_stage: list[str] = []
            for name in SINGLE_STAGE_RESPONSE_FIELDS:
                pin_name = f"io_r_resp_{port}_bits_{name}"
                if not hasattr(self.dut, pin_name):
                    raise ValueError(
                        f"missing response port {pin_name!r} (port {port} field {name})"
                    )
                schema[f"r{port}_{name}"] = pin_name
                names.append(name)
            for name in TWO_STAGE_RESPONSE_FIELDS:
                pin_name = f"io_r_resp_{port}_bits_{name}"
                if hasattr(self.dut, pin_name):
                    schema[f"r{port}_{name}"] = pin_name
                    names.append(name)
                elif port == 3:
                    # Known observation gap OBS-P3-S2 / R-07: read port 3
                    # does not export the two-stage result fields.  Keep it
                    # recorded, not defaulted to zero.  If a later RTL
                    # exports them the branch above binds them automatically.
                    missing_two_stage.append(name)
                else:
                    raise ValueError(
                        f"missing response port {pin_name!r} (port {port} field {name})"
                    )
            bound_fields[port] = tuple(names)
            if missing_two_stage:
                clipped[port] = tuple(missing_two_stage)
        return schema, bound_fields, clipped

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def open(self) -> None:
        if self._stack is not None:
            raise RuntimeError("TlbStorageEnv is already open")
        self._cycle = 0
        self._seq = 0
        self._issued_count = 0
        self._accepted_count = 0
        self._responded_count = 0
        self._pending_issue = None
        self._accepted_pending.clear()
        self._last_beat = None
        xclock = self.dut.GetXClock()
        if not xclock.HasClockPin(self.dut.clock):
            self.dut.InitClock("clock")
        backend = XCommClockBackend(xclock)
        stack = AsyncExitStack()
        try:
            execution = Execution(backend)
            await stack.enter_async_context(execution)
            await FallingEdge(self.dut.clock)
            monitor = SamplingMonitor(
                RisingEdge(self.dut.clock),
                capture=self._capture_outputs,
                delivery="lossless",
                capacity=64,
            )
            await stack.enter_async_context(monitor.start(execution))
        except BaseException:
            try:
                await stack.aclose()
            finally:
                backend.close()
            raise
        self._backend = backend
        self._execution = execution
        self._monitor = monitor
        self._stack = stack
        self._at_drive_window = True

    async def close(self) -> None:
        stack = self._stack
        backend = self._backend
        self._stack = None
        self._backend = None
        self._execution = None
        self._monitor = None
        self._at_drive_window = False
        self._pending_issue = None
        self._accepted_pending.clear()
        try:
            if stack is not None:
                await stack.aclose()
        finally:
            if backend is not None:
                backend.close()

    def _capture_outputs(self, event):
        return self.outputs.sample()

    # ------------------------------------------------------------------
    # Stimulus normalization / legal-domain checks
    # ------------------------------------------------------------------
    @staticmethod
    def _check_bits(name: str, value: Any, width: int) -> int:
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise TypeError(f"{name} must be an integer, got {value!r}")
        if not 0 <= value < (1 << width):
            raise ValueError(f"{name}={value!r} out of {width}-bit range")
        return value

    def _normalize_reads(self, reads) -> dict[int, dict[str, int]]:
        normalized = {
            port: {"valid": 0, "vpn": 0, "s2xlate": 0, "fromHwPrefetch": 0}
            for port in range(READ_PORTS)
        }
        if reads is None:
            return normalized
        if isinstance(reads, Mapping):
            items = list(reads.items())
        elif isinstance(reads, (list, tuple)):
            items = [(port, req) for port, req in enumerate(reads) if req is not None]
        else:
            raise TypeError("reads must be a mapping or a sequence of requests")
        for port, req in items:
            if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port < READ_PORTS:
                raise ValueError(f"invalid read port {port!r}")
            if not isinstance(req, Mapping):
                raise TypeError(f"read request for port {port} must be a mapping")
            unknown = set(req) - {"valid", "vpn", "s2xlate", "fromHwPrefetch"}
            if unknown:
                raise ValueError(
                    f"unknown read request fields for port {port}: {sorted(unknown)}"
                )
            valid = self._check_bits(f"r{port}.valid", req.get("valid", 1), 1)
            if valid and "vpn" not in req:
                raise ValueError(f"read request for port {port} requires vpn when valid")
            vpn = self._check_bits(f"r{port}.vpn", req.get("vpn", 0), READ_REQ_WIDTHS["vpn"])
            s2x = self._check_bits(
                f"r{port}.s2xlate", req.get("s2xlate", 0), READ_REQ_WIDTHS["s2xlate"]
            )
            hwpf = self._check_bits(
                f"r{port}.fromHwPrefetch",
                req.get("fromHwPrefetch", 0),
                READ_REQ_WIDTHS["fromHwPrefetch"],
            )
            normalized[port] = {
                "valid": valid,
                "vpn": vpn,
                "s2xlate": s2x,
                "fromHwPrefetch": hwpf,
            }
        return normalized

    def _normalize_write(self, write) -> dict[str, int]:
        if not isinstance(write, Mapping):
            raise TypeError("write must be a mapping")
        unknown = set(write) - (set(WRITE_WIDTHS) | {"valid"})
        if unknown:
            raise ValueError(f"unknown write fields: {sorted(unknown)}")
        normalized = {
            "valid": self._check_bits("write.valid", write.get("valid", 1), 1)
        }
        for name, width in WRITE_WIDTHS.items():
            normalized[name] = self._check_bits(
                f"write.{name}", write.get(name, 0), width
            )
        return normalized

    def _normalize_sfence(self, sfence) -> dict[str, int]:
        if not isinstance(sfence, Mapping):
            raise TypeError("sfence must be a mapping")
        unknown = set(sfence) - (set(SFENCE_WIDTHS) | {"valid"})
        if unknown:
            raise ValueError(f"unknown sfence fields: {sorted(unknown)}")
        normalized = {
            "valid": self._check_bits("sfence.valid", sfence.get("valid", 1), 1)
        }
        for name, width in SFENCE_WIDTHS.items():
            normalized[name] = self._check_bits(
                f"sfence.{name}", sfence.get(name, 0), width
            )
        return normalized

    def set_context(self, **fields) -> "TlbStorageEnv":
        for name, value in fields.items():
            if name not in CONTEXT_WIDTHS:
                raise ValueError(
                    f"unknown context field {name!r}; allowed {sorted(CONTEXT_WIDTHS)}"
                )
            self._context[name] = self._check_bits(
                f"csr.{name}", value, CONTEXT_WIDTHS[name]
            )
        return self

    def _build_payload(
        self,
        reads: Mapping[int, Mapping[str, int]],
        write: Optional[Mapping[str, int]],
        sfence: Optional[Mapping[str, int]],
        pf_clear: int,
        reset: int,
    ) -> dict[str, int]:
        payload = {key: 0 for key in self._input_schema}
        for name, value in self._context.items():
            payload[f"csr_{name}"] = value
        payload["reset"] = reset
        payload["pf_clear"] = pf_clear
        for port, req in reads.items():
            payload[f"r{port}_valid"] = req["valid"]
            payload[f"r{port}_vpn"] = req["vpn"]
            payload[f"r{port}_s2xlate"] = req["s2xlate"]
            payload[f"r{port}_fromHwPrefetch"] = req["fromHwPrefetch"]
        if write is not None:
            payload["w_valid"] = write["valid"]
            for name in WRITE_WIDTHS:
                payload[f"w_{name}"] = write[name]
        if sfence is not None:
            payload["sfence_valid"] = sfence["valid"]
            for name in SFENCE_WIDTHS:
                payload[f"sfence_{name}"] = sfence[name]
        return payload

    # ------------------------------------------------------------------
    # Public transaction API: four distinct events
    #   issue_request -> wait_accept -> wait_response -> finish
    # ------------------------------------------------------------------
    async def issue_request(
        self,
        *,
        reads=None,
        write=None,
        sfence=None,
        pf_clear: int = 0,
        reset: int = 0,
        coverage_hook: Optional[Callable[[Beat], None]] = None,
    ) -> RequestHandle:
        """Drive one complete input beat at the falling-edge drive window.

        This is the issue event only: the DUT has not yet sampled the request.
        Returns a handle in state ``issued``. A second request cannot be issued
        until the previous one is accepted.
        """
        if self._stack is None:
            raise RuntimeError(
                "TlbStorageEnv is not open; use the env fixture or call open()"
            )
        if self._pending_issue is not None:
            raise RuntimeError(
                "a request is already issued and not accepted; "
                "call wait_accept() before issuing the next request"
            )
        if write is not None and sfence is not None:
            raise ValueError(
                "legal domain: write and sfence must not be driven in the same cycle"
            )
        normalized_reads = self._normalize_reads(reads)
        normalized_write = None if write is None else self._normalize_write(write)
        normalized_sfence = None if sfence is None else self._normalize_sfence(sfence)
        pf_clear = self._check_bits("pf_clear", pf_clear, 1)
        reset = self._check_bits("reset", reset, 1)

        payload = self._build_payload(
            normalized_reads, normalized_write, normalized_sfence, pf_clear, reset
        )
        await self._driver.drive(payload, at_drive_window=self._at_drive_window)
        self._at_drive_window = False
        self._seq += 1
        self._issued_count += 1
        handle = RequestHandle(
            seq=self._seq,
            cycle=self._cycle,
            reads=normalized_reads,
            write=normalized_write,
            sfence=normalized_sfence,
            pf_clear=pf_clear,
            reset=reset,
            context=dict(self._context),
            coverage_hook=coverage_hook,
        )
        self._pending_issue = handle
        return handle

    async def wait_accept(self, handle: Optional[RequestHandle] = None) -> Acceptance:
        """Advance to the rising edge that samples the issued request.

        Acceptance is the sampling event only; the response is returned by
        ``wait_response`` from the snapshot captured at this same edge.
        """
        if self._stack is None:
            raise RuntimeError(
                "TlbStorageEnv is not open; use the env fixture or call open()"
            )
        pending = self._pending_issue
        if handle is None:
            if pending is None:
                raise RuntimeError("no issued request waiting for acceptance")
            handle = pending
        if handle is not pending:
            if handle.state == "accepted":
                raise RuntimeError("request was already accepted")
            if handle.state == "responded":
                raise RuntimeError("request was already accepted and responded")
            raise RuntimeError("handle does not match the currently issued request")

        record = await self._monitor.recv()
        self._pending_issue = None
        self._cycle += 1
        beat = self._make_beat(handle, record)
        handle.beat = beat
        handle.accepted_tick = record.event.tick
        handle.accepted_cycle = self._cycle
        handle.state = "accepted"
        self._accepted_count += 1
        self._accepted_pending.append(handle)
        return Acceptance(
            handle=handle,
            cycle=self._cycle,
            tick=record.event.tick,
            request_mask=beat.request_mask,
            active_ports=tuple(beat.active_ports()),
        )

    async def wait_response(self, handle: Optional[RequestHandle] = None) -> Response:
        """Return the immutable response record of an accepted request.

        The response records the actual sampled width of every bound field;
        only ports whose request valid was 1 own a response, so bubble data is
        never exposed as a response.
        """
        if self._stack is None:
            raise RuntimeError(
                "TlbStorageEnv is not open; use the env fixture or call open()"
            )
        if handle is None:
            if not self._accepted_pending:
                raise RuntimeError("no accepted request waiting for a response")
            handle = self._accepted_pending[0]
        if handle.state == "issued":
            raise RuntimeError(
                "request is issued but not accepted; call wait_accept() first"
            )
        if handle.state == "responded":
            raise RuntimeError("response for this request was already consumed")
        if handle not in self._accepted_pending:
            raise RuntimeError("handle is not awaiting a response")
        self._accepted_pending.remove(handle)
        handle.state = "responded"
        self._responded_count += 1
        beat = handle.beat
        if beat is None:
            raise RuntimeError("accepted request has no captured beat")
        active = tuple(beat.active_ports())
        sampled_widths = {
            port: {
                name: beat.snapshot[f"r{port}_{name}"].width
                for name in beat.response_fields[port]
            }
            for port in active
        }
        clipped = {
            port: tuple(self.clipped_response_fields.get(port, ())) for port in active
        }
        return Response(
            handle=handle,
            beat=beat,
            ports=active,
            sampled_widths=sampled_widths,
            clipped_fields=clipped,
            spec_widths=dict(RESPONSE_FIELD_WIDTHS),
        )

    async def finish(self) -> FinishReport:
        """Verify all issued requests were accepted and all responses consumed.

        No implicit response generation, reset or cleanup is performed here.
        """
        if self._stack is None:
            raise RuntimeError(
                "TlbStorageEnv is not open; use the env fixture or call open()"
            )
        outstanding_issued = 1 if self._pending_issue is not None else 0
        outstanding_accepted = len(self._accepted_pending)
        report = FinishReport(
            issued=self._issued_count,
            accepted=self._accepted_count,
            responded=self._responded_count,
            outstanding_issued=outstanding_issued,
            outstanding_accepted=outstanding_accepted,
        )
        if (
            outstanding_issued
            or outstanding_accepted
            or self._issued_count != self._accepted_count
            or self._accepted_count != self._responded_count
        ):
            raise OutstandingTransactionError(
                "outstanding transactions at finish: "
                f"issued={self._issued_count}, accepted={self._accepted_count}, "
                f"responded={self._responded_count}, "
                f"issued-not-accepted={outstanding_issued}, "
                f"accepted-not-responded={outstanding_accepted}"
            )
        return report

    def _make_beat(self, handle: RequestHandle, record) -> Beat:
        request_mask = 0
        for port, req in handle.reads.items():
            if req["valid"]:
                request_mask |= 1 << port
        beat = Beat(
            cycle=self._cycle,
            tick=record.event.tick,
            snapshot=record.value,
            request_mask=request_mask,
            reads=handle.reads,
            write=handle.write,
            sfence=handle.sfence,
            reset=handle.reset,
            pf_clear=handle.pf_clear,
            response_fields=self.response_fields,
        )
        self._sample_beat_coverage(beat)
        if handle.coverage_hook is not None:
            handle.coverage_hook(beat)
        self._last_beat = beat
        return beat

    def check_response(
        self,
        matrix_id: str,
        response: Response,
        expected: Mapping[int, Mapping[str, int]],
    ) -> dict[str, list[tuple[int, str]]]:
        """Compare spec-precision expected fields against one Response.

        Expected values are validated against the specification width of each
        field (not the narrower sampled width). Bound fields are compared as
        ``(value, width)`` through ``ut_check`` so a clipped sampled width is
        a real mismatch; fields clipped from the current binding (R-07) are
        returned as unverified instead of defaulted or silently shrunk.
        """
        if not isinstance(response, Response):
            raise TypeError("response must be a Response from wait_response()")
        if not isinstance(expected, Mapping) or not expected:
            raise ValueError("expected must be a non-empty mapping of port -> fields")
        compared: list[tuple[int, str]] = []
        unverified: list[tuple[int, str]] = []
        for port, fields in expected.items():
            if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port < READ_PORTS:
                raise ValueError(f"invalid expected port {port!r}")
            if port not in response.ports:
                raise ValueError(
                    f"port {port} had no valid request in this response; "
                    "bubble output is not a response"
                )
            if not isinstance(fields, Mapping) or not fields:
                raise ValueError(
                    f"expected fields for port {port} must be a non-empty mapping"
                )
            for name, value in fields.items():
                if name in response.clipped_fields.get(port, ()):
                    unverified.append((port, name))
                    continue
                if name not in response.beat.response_fields[port]:
                    raise ValueError(f"unknown response field {name!r} for port {port}")
                spec_width = RESPONSE_FIELD_WIDTHS[name]
                expected_value = self._check_bits(
                    f"expected[{port}].{name}", value, spec_width
                )
                actual_width = response.sampled_widths[port][name]
                actual_value = response.beat.snapshot[f"r{port}_{name}"].as_int()
                self._ut_check(
                    matrix_id,
                    expected=(expected_value, spec_width),
                    actual=(actual_value, actual_width),
                )
                compared.append((port, name))
        return {"compared": compared, "unverified": unverified}

    async def step(
        self,
        *,
        reads=None,
        write=None,
        sfence=None,
        pf_clear: int = 0,
        reset: int = 0,
        coverage_hook: Optional[Callable[[Beat], None]] = None,
    ) -> Beat:
        """Convenience wrapper for issue -> accept -> response on one beat."""
        handle = await self.issue_request(
            reads=reads,
            write=write,
            sfence=sfence,
            pf_clear=pf_clear,
            reset=reset,
            coverage_hook=coverage_hook,
        )
        await self.wait_accept(handle)
        response = await self.wait_response(handle)
        return response.beat

    issue = issue_request
    accept = wait_accept
    response = wait_response

    async def reset(self, cycles: int = 1) -> Beat:
        if cycles < 1:
            raise ValueError("cycles must be >= 1")
        for _ in range(cycles):
            await self.step(reset=1)
        return await self.step(reset=0)

    async def write(self, entry, *, pf_clear: int = 0, coverage_hook=None) -> Beat:
        return await self.step(
            write=entry, pf_clear=pf_clear, coverage_hook=coverage_hook
        )

    async def read(
        self,
        requests,
        *,
        write=None,
        sfence=None,
        pf_clear: int = 0,
        coverage_hook=None,
    ) -> Beat:
        return await self.step(
            reads=requests,
            write=write,
            sfence=sfence,
            pf_clear=pf_clear,
            coverage_hook=coverage_hook,
        )

    async def sfence(
        self,
        *,
        rs1: int = 1,
        rs2: int = 1,
        addr: int = 0,
        id: int = 0,
        hv: int = 0,
        hg: int = 0,
        reads=None,
        coverage_hook=None,
    ) -> Beat:
        return await self.step(
            reads=reads,
            sfence={
                "rs1": rs1,
                "rs2": rs2,
                "addr": addr,
                "id": id,
                "hv": hv,
                "hg": hg,
            },
            coverage_hook=coverage_hook,
        )

    # ------------------------------------------------------------------
    # Comparison / coverage / widths
    # ------------------------------------------------------------------
    def _sample_beat_coverage(self, beat: Beat) -> None:
        """Sample FG-COLD from the same response snapshot used for checks."""
        if not self._sample_coverage:
            return
        mask = beat.request_mask
        if mask == 0:
            self._coverage.sample_cold(0, 0)
            return
        for port in beat.active_ports():
            self._coverage.sample_cold(mask, beat.hit(port))

    def check(self, matrix_id: str, *, expected, actual):
        return self._ut_check(matrix_id, expected=expected, actual=actual)

    def check_read(
        self,
        matrix_id: str,
        beat: Beat,
        port: int,
        *,
        expected_hit: int,
        expected_ppn0: Optional[int] = None,
    ) -> None:
        compare_read(
            self._ut_check,
            matrix_id,
            expected_hit=expected_hit,
            actual_hit=beat.hit(port),
            expected_ppn0=expected_ppn0,
            actual_ppn0=beat.ppn0(port) if expected_ppn0 is not None else None,
        )

    def response_widths(self, snapshot=None) -> dict[int, dict[str, int]]:
        snap = snapshot if snapshot is not None else self._last_beat.snapshot
        return {
            port: {
                name: snap[f"r{port}_{name}"].width
                for name in self.response_fields[port]
            }
            for port in range(READ_PORTS)
        }

    def width_mismatches(self, snapshot=None) -> dict[tuple[int, str], dict[str, int]]:
        widths = self.response_widths(snapshot)
        mismatches = {}
        for port, fields in widths.items():
            for name, actual in fields.items():
                expected = RESPONSE_FIELD_WIDTHS[name]
                if actual != expected:
                    mismatches[(port, name)] = {
                        "expected": expected,
                        "actual": actual,
                    }
        return mismatches

    @property
    def cycle(self) -> int:
        return self._cycle

    @property
    def last_beat(self) -> Optional[Beat]:
        return self._last_beat
