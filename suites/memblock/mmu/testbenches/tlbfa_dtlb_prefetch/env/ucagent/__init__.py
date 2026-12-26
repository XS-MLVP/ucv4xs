"""Port bindings and clocked transaction environment for TLBFA_3.

The module binds every pin of the generated ``TLBFA_3`` package from its live
port metadata.  A single cycle driver owns all non-clock input pins, a single
sampling monitor captures all output channels on the same rising edge, and a
scoreboard performs exact comparisons against independent expected values.

Widths are read from the live bound ports and recorded; they are not fixed as a
bind-time precondition.  The generated response PPN port is narrower than the
memory-side PPN field (``OB-PPN-WIDTH``), so an implementation that restores a
wider specification width must bind and compare through this same path.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from toffee import (
    AsyncDriver,
    Bundle,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution

from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.coverage import DIAGNOSTIC_SAMPLE_ENTRIES, SAMPLE_ENTRIES


DIRECTION_INPUT = "input"
DIRECTION_OUTPUT = "output"

RESPONSE_FIELD_PATHS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("hit", ("hit",)),
    ("ppn_0", ("ppn_0",)),
    ("pbmt_0", ("pbmt_0",)),
    ("g_pbmt_0", ("g_pbmt_0",)),
    ("perm_0_pf", ("perm_0", "pf")),
    ("perm_0_af", ("perm_0", "af")),
    ("perm_0_v", ("perm_0", "v")),
    ("perm_0_d", ("perm_0", "d")),
    ("perm_0_a", ("perm_0", "a")),
    ("perm_0_u", ("perm_0", "u")),
    ("perm_0_x", ("perm_0", "x")),
    ("perm_0_w", ("perm_0", "w")),
    ("perm_0_r", ("perm_0", "r")),
    ("g_perm_0_pf", ("g_perm_0", "pf")),
    ("g_perm_0_af", ("g_perm_0", "af")),
    ("g_perm_0_d", ("g_perm_0", "d")),
    ("g_perm_0_a", ("g_perm_0", "a")),
    ("g_perm_0_x", ("g_perm_0", "x")),
    ("g_perm_0_w", ("g_perm_0", "w")),
    ("g_perm_0_r", ("g_perm_0", "r")),
)

RESPONSE_FIELD_NAMES = tuple(name for name, _ in RESPONSE_FIELD_PATHS)


class PortBindingError(RuntimeError):
    """Raised when actual DUT ports do not match the declared wiring."""


class EnvironmentProtocolError(RuntimeError):
    """Raised when observed interaction violates the environment contract."""


class EnvironmentIncompleteError(RuntimeError):
    """Raised when accepted transactions remain without completed responses."""


def _zero_payload(schema: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in schema.items():
        if isinstance(value, Mapping):
            result[key] = _zero_payload(value)
        else:
            result[key] = 0
    return result


def _merge_payload(
    base: dict[str, Any],
    override: Mapping[str, Any] | None,
    prefix: str = "",
) -> None:
    if override is None:
        return
    if not isinstance(override, Mapping):
        raise ValueError(
            f"{prefix or 'payload'} must be a mapping, got {type(override).__name__}"
        )
    for key, value in override.items():
        if key not in base:
            raise ValueError(f"unknown field {prefix}{key}")
        if isinstance(base[key], Mapping):
            if not isinstance(value, Mapping):
                raise ValueError(f"field {prefix}{key} must be a mapping")
            _merge_payload(base[key], value, f"{prefix}{key}.")
        else:
            if not isinstance(value, int):
                raise ValueError(f"field {prefix}{key} must be an integer, got {value!r}")
            base[key] = int(value)


def _schema_path(schema: Any, path: tuple[str, ...]) -> str:
    value = schema
    for key in path:
        value = value[key]
    return value


def _value_at(value: Any, path: tuple[str, ...]) -> Any:
    current = value
    for key in path:
        try:
            current = current[key]
        except (KeyError, TypeError):
            current = getattr(current, key)
    return current


def _iter_leaves(schema: Mapping[str, Any], prefix: str = "") -> Iterator[tuple[str, Any]]:
    for key, value in schema.items():
        path = f"{prefix}{key}"
        if isinstance(value, Mapping):
            yield from _iter_leaves(value, f"{path}.")
        else:
            yield path, value


def _resolve_pin(dut: Any, port_name: str) -> Any:
    try:
        pin = getattr(dut, port_name)
    except AttributeError as exc:
        raise PortBindingError(
            f"missing DUT port {port_name!r}; the generated interface does not "
            "provide a field required by the TLBFA_3 environment wiring"
        ) from exc
    if pin is None:
        raise PortBindingError(f"DUT port {port_name!r} resolved to None")
    return pin


def _pin_direction(pin: Any, port_name: str) -> str:
    io_type = getattr(pin, "mIOType", None)
    if io_type is None:
        raise PortBindingError(f"DUT port {port_name!r} has no mIOType metadata")
    input_type = getattr(pin, "In", None)
    output_type = getattr(pin, "Out", None)
    if input_type is not None and io_type == input_type:
        return DIRECTION_INPUT
    if output_type is not None and io_type == output_type:
        return DIRECTION_OUTPUT
    raise PortBindingError(
        f"DUT port {port_name!r} has unsupported direction metadata {io_type!r}; "
        "only plain input and output ports can be bound by this environment"
    )


def _pin_width(pin: Any, port_name: str) -> int:
    width = getattr(pin, "mWidth", None)
    if not isinstance(width, int):
        width_method = getattr(pin, "W", None)
        if callable(width_method):
            width = width_method()
    if not isinstance(width, int) or width < 0:
        raise PortBindingError(
            f"DUT port {port_name!r} has invalid width metadata {width!r}"
        )
    if width == 0:
        return 1
    return width


def _control_schema() -> dict[str, Any]:
    return {
        "clock": "clock",
        "reset": "reset",
    }


def _sfence_schema() -> dict[str, Any]:
    return {
        "valid": "io_sfence_valid",
        "bits": {
            "rs1": "io_sfence_bits_rs1",
            "rs2": "io_sfence_bits_rs2",
            "addr": "io_sfence_bits_addr",
            "id": "io_sfence_bits_id",
            "hv": "io_sfence_bits_hv",
            "hg": "io_sfence_bits_hg",
        },
    }


def _csr_schema() -> dict[str, Any]:
    return {
        "satp_asid": "io_csr_satp_asid",
        "vsatp_asid": "io_csr_vsatp_asid",
        "hgatp_vmid": "io_csr_hgatp_vmid",
        "mbmc_BME": "io_csr_mbmc_BME",
        "mbmc_CMODE": "io_csr_mbmc_CMODE",
        "priv_fenceVirt": "io_csr_priv_fenceVirt",
        "pfRefresh_enable": "io_csr_pfRefresh_enable",
    }


def _read_request_schema(route: int) -> dict[str, Any]:
    return {
        "valid": f"io_r_req_{route}_valid",
        "bits": {
            "vpn": f"io_r_req_{route}_bits_vpn",
            "s2xlate": f"io_r_req_{route}_bits_s2xlate",
            "fromHwPrefetch": f"io_r_req_{route}_bits_fromHwPrefetch",
        },
    }


def _read_response_schema(route: int) -> dict[str, Any]:
    prefix = f"io_r_resp_{route}_bits_"
    return {
        "hit": f"{prefix}hit",
        "ppn_0": f"{prefix}ppn_0",
        "pbmt_0": f"{prefix}pbmt_0",
        "g_pbmt_0": f"{prefix}g_pbmt_0",
        "perm_0": {
            "pf": f"{prefix}perm_0_pf",
            "af": f"{prefix}perm_0_af",
            "v": f"{prefix}perm_0_v",
            "d": f"{prefix}perm_0_d",
            "a": f"{prefix}perm_0_a",
            "u": f"{prefix}perm_0_u",
            "x": f"{prefix}perm_0_x",
            "w": f"{prefix}perm_0_w",
            "r": f"{prefix}perm_0_r",
        },
        "g_perm_0": {
            "pf": f"{prefix}g_perm_0_pf",
            "af": f"{prefix}g_perm_0_af",
            "d": f"{prefix}g_perm_0_d",
            "a": f"{prefix}g_perm_0_a",
            "x": f"{prefix}g_perm_0_x",
            "w": f"{prefix}g_perm_0_w",
            "r": f"{prefix}g_perm_0_r",
        },
    }


def _write_schema() -> dict[str, Any]:
    return {
        "valid": "io_w_valid",
        "bits": {
            "wayIdx": "io_w_bits_wayIdx",
            "data": {
                "s2xlate": "io_w_bits_data_s2xlate",
                "s1": {
                    "entry": {
                        "tag": "io_w_bits_data_s1_entry_tag",
                        "asid": "io_w_bits_data_s1_entry_asid",
                        "vmid": "io_w_bits_data_s1_entry_vmid",
                        "n": "io_w_bits_data_s1_entry_n",
                        "pbmt": "io_w_bits_data_s1_entry_pbmt",
                        "perm": {
                            "d": "io_w_bits_data_s1_entry_perm_d",
                            "a": "io_w_bits_data_s1_entry_perm_a",
                            "g": "io_w_bits_data_s1_entry_perm_g",
                            "u": "io_w_bits_data_s1_entry_perm_u",
                            "x": "io_w_bits_data_s1_entry_perm_x",
                            "w": "io_w_bits_data_s1_entry_perm_w",
                            "r": "io_w_bits_data_s1_entry_perm_r",
                        },
                        "level": "io_w_bits_data_s1_entry_level",
                        "v": "io_w_bits_data_s1_entry_v",
                        "ppn": "io_w_bits_data_s1_entry_ppn",
                    },
                    "ppn_low": {
                        f"ppn_low_{index}": f"io_w_bits_data_s1_ppn_low_{index}"
                        for index in range(8)
                    },
                    "valididx": {
                        f"valididx_{index}": f"io_w_bits_data_s1_valididx_{index}"
                        for index in range(8)
                    },
                    "pteidx": {
                        f"pteidx_{index}": f"io_w_bits_data_s1_pteidx_{index}"
                        for index in range(8)
                    },
                    "pf": "io_w_bits_data_s1_pf",
                    "af": "io_w_bits_data_s1_af",
                },
                "s2": {
                    "entry": {
                        "tag": "io_w_bits_data_s2_entry_tag",
                        "vmid": "io_w_bits_data_s2_entry_vmid",
                        "n": "io_w_bits_data_s2_entry_n",
                        "pbmt": "io_w_bits_data_s2_entry_pbmt",
                        "ppn": "io_w_bits_data_s2_entry_ppn",
                        "perm": {
                            "d": "io_w_bits_data_s2_entry_perm_d",
                            "a": "io_w_bits_data_s2_entry_perm_a",
                            "x": "io_w_bits_data_s2_entry_perm_x",
                            "w": "io_w_bits_data_s2_entry_perm_w",
                            "r": "io_w_bits_data_s2_entry_perm_r",
                        },
                        "level": "io_w_bits_data_s2_entry_level",
                    },
                    "gpf": "io_w_bits_data_s2_gpf",
                    "gaf": "io_w_bits_data_s2_gaf",
                },
                "fromHwPrefetch": "io_w_bits_data_fromHwPrefetch",
            },
        },
    }


def _pf_clear_schema() -> dict[str, Any]:
    return {"pfClear": "io_pfClear"}


def _multi_hit_schema() -> dict[str, Any]:
    return {"multiHit": "io_multiHit"}


def _access_touch_schema(route: int) -> dict[str, Any]:
    return {
        "valid": f"io_access_{route}_touch_ways_valid",
        "bits": f"io_access_{route}_touch_ways_bits",
    }


class TLBFA_3PortMap:
    """Own the live TLBFA_3 pin bindings grouped by channel."""

    def __init__(self, dut: Any):
        self.dut = dut
        self._owners: dict[str, str] = {}
        self._widths: dict[str, int] = {}
        self._directions: dict[str, str] = {}
        self._pins: dict[str, Any] = {}

        self.control = self._bind("control", _control_schema(), DIRECTION_INPUT)
        self.sfence = self._bind("sfence", _sfence_schema(), DIRECTION_INPUT)
        self.csr = self._bind("csr", _csr_schema(), DIRECTION_INPUT)
        self.read_req = tuple(
            self._bind(f"read_req_{route}", _read_request_schema(route), DIRECTION_INPUT)
            for route in range(3)
        )
        self.write = self._bind("write", _write_schema(), DIRECTION_INPUT)
        self.pf_clear = self._bind("pf_clear", _pf_clear_schema(), DIRECTION_INPUT)
        self.multi_hit = self._bind("multi_hit", _multi_hit_schema(), DIRECTION_OUTPUT)
        self.read_resp = tuple(
            self._bind(f"read_resp_{route}", _read_response_schema(route), DIRECTION_OUTPUT)
            for route in range(3)
        )
        self.access_touch = tuple(
            self._bind(f"access_touch_{route}", _access_touch_schema(route), DIRECTION_OUTPUT)
            for route in range(3)
        )

    def _bind(
        self,
        owner: str,
        schema: dict[str, Any],
        expected_direction: str,
    ) -> Bundle:
        for path, port_name in _iter_leaves(schema):
            if not isinstance(port_name, str):
                raise PortBindingError(
                    f"bundle field {path!r} in {owner!r} must name a DUT port, "
                    f"got {port_name!r}"
                )
            if port_name in self._owners:
                raise PortBindingError(
                    f"port ownership conflict for {port_name!r}: already bound to "
                    f"{self._owners[port_name]!r}, cannot bind again to {owner!r}"
                )
            pin = _resolve_pin(self.dut, port_name)
            actual_direction = _pin_direction(pin, port_name)
            if actual_direction != expected_direction:
                raise PortBindingError(
                    f"direction mismatch for {port_name!r} in {owner!r}: "
                    f"declared {expected_direction}, actual {actual_direction}"
                )
            width = _pin_width(pin, port_name)
            self._owners[port_name] = owner
            self._widths[port_name] = width
            self._directions[port_name] = actual_direction
            self._pins[port_name] = pin
        return Bundle.bind(self.dut, schema)

    @property
    def port_names(self) -> tuple[str, ...]:
        """All DUT pins owned by this port map."""
        return tuple(self._owners)

    @property
    def widths(self) -> dict[str, int]:
        """Live width metadata recorded for every bound pin."""
        return dict(self._widths)

    @property
    def directions(self) -> dict[str, str]:
        """Live direction metadata recorded for every bound pin."""
        return dict(self._directions)

    @property
    def owners(self) -> dict[str, str]:
        """Bundle owner of every bound pin."""
        return dict(self._owners)

    def width_of(self, port_name: str) -> int:
        return self._widths[port_name]

    def owner_of(self, port_name: str) -> str:
        return self._owners[port_name]

    def pin_of(self, port_name: str) -> Any:
        return self._pins[port_name]


def bind_ports(dut: Any) -> TLBFA_3PortMap:
    """Bind every TLBFA_3 port through metadata-checked Bundle groups."""
    return TLBFA_3PortMap(dut)


@dataclass
class CycleRequest:
    """Complete one-cycle input plan; defaults drive idle values on every input."""

    reset: int = 0
    sfence: dict[str, Any] = field(default_factory=lambda: _zero_payload(_sfence_schema()))
    csr: dict[str, Any] = field(default_factory=lambda: _zero_payload(_csr_schema()))
    read_req: list[dict[str, Any]] = field(
        default_factory=lambda: [
            _zero_payload(_read_request_schema(route)) for route in range(3)
        ]
    )
    write: dict[str, Any] = field(default_factory=lambda: _zero_payload(_write_schema()))
    pf_clear: dict[str, Any] = field(default_factory=lambda: _zero_payload(_pf_clear_schema()))

    def payload(self) -> dict[str, Any]:
        return {
            "reset": {"reset": self.reset},
            "sfence": self.sfence,
            "csr": self.csr,
            "read_req_0": self.read_req[0],
            "read_req_1": self.read_req[1],
            "read_req_2": self.read_req[2],
            "write": self.write,
            "pf_clear": self.pf_clear,
        }


@dataclass
class CycleResult:
    """Immutable observations captured on the same rising edge as acceptance."""

    cycle_index: int
    request: CycleRequest
    accepted_event: Any
    observation_event: Any
    raw: dict[str, Any]
    active_routes: tuple[int, ...]
    coverage_errors: list[BaseException] = field(default_factory=list)

    def response_raw(self, route: int) -> Any:
        return self.raw[f"read_resp_{route}"]

    def response_with_widths(self, route: int) -> tuple[dict[str, int], dict[str, int]]:
        return decode_read_response(self.response_raw(route))

    def response(self, route: int) -> dict[str, int]:
        return self.response_with_widths(route)[0]

    def touch_with_widths(self, route: int) -> tuple[dict[str, int], dict[str, int]]:
        return decode_touch(self.raw[f"access_touch_{route}"])

    def touch(self, route: int) -> dict[str, int]:
        return self.touch_with_widths(route)[0]

    def multi_hit(self) -> int:
        return decode_multi_hit(self.raw["multi_hit"])


@dataclass
class AcceptedCycle:
    """One driven input cycle whose response snapshot is captured on the next edge."""

    cycle_index: int
    request: CycleRequest
    accepted_event: Any
    observation_event: Any
    raw: dict[str, Any]
    active_routes: tuple[int, ...]


@dataclass
class CycleStep:
    """Result of advancing exactly one rising edge."""

    completed: CycleResult | None
    accepted: AcceptedCycle


def decode_read_response(raw: Any) -> tuple[dict[str, int], dict[str, int]]:
    values: dict[str, int] = {}
    widths: dict[str, int] = {}
    for name, path in RESPONSE_FIELD_PATHS:
        leaf = _value_at(raw, path)
        try:
            values[name] = leaf.as_int()
        except Exception as exc:
            raise ValueError(f"response field {name!r} contains unknown bits: {exc}") from exc
        widths[name] = int(leaf.width)
    return values, widths


def decode_touch(raw: Any) -> tuple[dict[str, int], dict[str, int]]:
    values: dict[str, int] = {}
    widths: dict[str, int] = {}
    for name in ("valid", "bits"):
        leaf = _value_at(raw, (name,))
        try:
            values[name] = leaf.as_int()
        except Exception as exc:
            raise ValueError(f"touch field {name!r} contains unknown bits: {exc}") from exc
        widths[name] = int(leaf.width)
    return values, widths


def decode_multi_hit(raw: Any) -> int:
    leaf = _value_at(raw, ("multiHit",))
    try:
        return leaf.as_int()
    except Exception as exc:
        raise ValueError(f"multiHit contains unknown bits: {exc}") from exc


class TLBFA_3CycleDriver(AsyncDriver):
    """Drive all non-clock inputs on falling edges and report rising acceptance."""

    def __init__(self, clock: Any, bundles: dict[str, Bundle], pins: tuple[Any, ...]):
        self.clock = clock
        self.bundles = bundles
        super().__init__(pins, name="tlbfa3_cycle")

    async def _drive_one(self, request: CycleRequest | Mapping[str, Any]) -> Any:
        payload = request.payload() if isinstance(request, CycleRequest) else request
        await FallingEdge(self.clock)
        for name, bundle in self.bundles.items():
            bundle.drive(payload[name])
        return await RisingEdge(self.clock)


class TLBFA_3Env:
    """Clocked transaction environment with bound ports, sampling and checking."""

    def __init__(
        self,
        dut: Any,
        ut_check: Any | None = None,
        *,
        coverage_classifier: Any | None = None,
    ):
        self.dut = dut
        self.ut_check = ut_check
        self.clock = dut.clock
        self.ports = bind_ports(dut)
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.coverage_classifier = coverage_classifier
        self.scoreboard = Scoreboard("tlbfa_3")

        driver_bundles = {
            "reset": Bundle(reset=dut.reset),
            "sfence": self.ports.sfence,
            "csr": self.ports.csr,
            "read_req_0": self.ports.read_req[0],
            "read_req_1": self.ports.read_req[1],
            "read_req_2": self.ports.read_req[2],
            "write": self.ports.write,
            "pf_clear": self.ports.pf_clear,
        }
        input_pins = tuple(
            self.ports.pin_of(port_name)
            for port_name in self.ports.port_names
            if self.ports.directions[port_name] == DIRECTION_INPUT and port_name != "clock"
        )
        self.driver = TLBFA_3CycleDriver(self.clock, driver_bundles, input_pins)
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=self._capture_outputs,
            capacity=256,
        )

        self._response_port_names = tuple(
            {
                name: _schema_path(_read_response_schema(route), path)
                for name, path in RESPONSE_FIELD_PATHS
            }
            for route in range(3)
        )
        self._execution: Any | None = None
        self._backend_closed = False
        self._cycle_index = 0
        self._records: list[CycleResult] = []
        self._pending_accepted: AcceptedCycle | None = None
        self.coverage_errors: list[BaseException] = []
        self.last_result: CycleResult | None = None
        self.ledger = {
            "offered": 0,
            "accepted": 0,
            "completed": 0,
            "cancelled": 0,
            "per_route": {
                route: {"offered": 0, "accepted": 0, "completed": 0}
                for route in range(3)
            },
        }

    def _capture_outputs(self, event: Any) -> dict[str, Any]:
        snapshot: dict[str, Any] = {"multi_hit": self.ports.multi_hit.sample()}
        for route in range(3):
            snapshot[f"read_resp_{route}"] = self.ports.read_resp[route].sample()
            snapshot[f"access_touch_{route}"] = self.ports.access_touch[route].sample()
        return snapshot

    async def start(self) -> "TLBFA_3Env":
        if self._execution is not None:
            raise EnvironmentProtocolError("environment is already started")
        context = ucagent_execution(self.backend, drivers=[self.driver], monitors=[self.monitor])
        await context.__aenter__()
        self._execution = context
        try:
            await self.reset()
        except BaseException:
            await self.close()
            raise
        return self

    async def close(self) -> None:
        context = self._execution
        self._execution = None
        errors: list[BaseException] = []
        if context is not None:
            try:
                await context.__aexit__(None, None, None)
            except BaseException as exc:
                errors.append(exc)
        if not self._backend_closed:
            self._backend_closed = True
            try:
                self.backend.close()
            except BaseException as exc:
                errors.append(exc)
        if errors:
            raise errors[0]

    async def __aenter__(self) -> "TLBFA_3Env":
        return await self.start()

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    def _require_started(self) -> None:
        if self._execution is None:
            raise EnvironmentProtocolError("environment is not started")

    def _validate_against_schema(
        self,
        payload: Any,
        schema: Mapping[str, Any],
        prefix: str,
    ) -> None:
        if isinstance(schema, Mapping):
            if not isinstance(payload, Mapping):
                raise ValueError(f"{prefix} must be a mapping")
            missing = set(schema) - set(payload)
            extra = set(payload) - set(schema)
            if missing or extra:
                raise ValueError(
                    f"{prefix} fields mismatch: missing={sorted(missing)}, extra={sorted(extra)}"
                )
            for key, child_schema in schema.items():
                self._validate_against_schema(payload[key], child_schema, f"{prefix}{key}.")
            return
        if type(payload) is not int:
            raise ValueError(f"{prefix} must be an integer, got {payload!r}")
        width = self.ports.width_of(schema)
        if not 0 <= payload < (1 << width):
            raise ValueError(f"{prefix} value {payload} does not fit in {width} bits")

    def _validate_cycle_request(self, request: CycleRequest) -> None:
        if type(request.reset) is not int or request.reset not in (0, 1):
            raise ValueError(f"reset must be 0 or 1, got {request.reset!r}")
        self._validate_against_schema(request.sfence, _sfence_schema(), "sfence.")
        self._validate_against_schema(request.csr, _csr_schema(), "csr.")
        for route in range(3):
            self._validate_against_schema(
                request.read_req[route],
                _read_request_schema(route),
                f"read_req_{route}.",
            )
        self._validate_against_schema(request.write, _write_schema(), "write.")
        self._validate_against_schema(request.pf_clear, _pf_clear_schema(), "pf_clear.")

    def _verify_output_widths(self, raw: Mapping[str, Any]) -> None:
        for route in range(3):
            raw_resp = raw[f"read_resp_{route}"]
            for name, path in RESPONSE_FIELD_PATHS:
                leaf = _value_at(raw_resp, path)
                port_name = self._response_port_names[route][name]
                expected = self.ports.width_of(port_name)
                actual = int(leaf.width)
                if actual != expected:
                    raise EnvironmentProtocolError(
                        f"sampled width {actual} for {port_name!r} does not match bound width {expected}"
                    )
            raw_touch = raw[f"access_touch_{route}"]
            for field_name, suffix in (("valid", "valid"), ("bits", "bits")):
                leaf = _value_at(raw_touch, (field_name,))
                port_name = f"io_access_{route}_touch_ways_{suffix}"
                expected = self.ports.width_of(port_name)
                actual = int(leaf.width)
                if actual != expected:
                    raise EnvironmentProtocolError(
                        f"sampled width {actual} for {port_name!r} does not match bound width {expected}"
                    )
        multi_leaf = _value_at(raw["multi_hit"], ("multiHit",))
        expected = self.ports.width_of("io_multiHit")
        actual = int(multi_leaf.width)
        if actual != expected:
            raise EnvironmentProtocolError(
                f"sampled width {actual} for 'io_multiHit' does not match bound width {expected}"
            )

    def _run_coverage_hook(self, result: CycleResult) -> None:
        if self.coverage_classifier is None:
            return
        try:
            samples = self.coverage_classifier(result)
        except Exception as exc:
            result.coverage_errors.append(exc)
            self.coverage_errors.append(exc)
            return
        if not samples:
            return
        for item in samples:
            try:
                if isinstance(item, Mapping):
                    fields = dict(item)
                    checkpoint = fields.pop("checkpoint")
                    self.sample_coverage(str(checkpoint), **fields)
                elif isinstance(item, tuple) and len(item) == 2:
                    checkpoint, fields = item
                    self.sample_coverage(str(checkpoint), **dict(fields))
                else:
                    raise TypeError(f"unsupported coverage sample item {item!r}")
            except Exception as exc:
                result.coverage_errors.append(exc)
                self.coverage_errors.append(exc)

    async def _advance_cycle(
        self,
        request: CycleRequest,
    ) -> tuple[CycleResult | None, AcceptedCycle]:
        self._require_started()
        self._validate_cycle_request(request)
        active_routes = tuple(
            route for route in range(3) if request.read_req[route]["valid"] != 0
        )
        self.ledger["offered"] += len(active_routes)
        for route in active_routes:
            self.ledger["per_route"][route]["offered"] += 1

        accepted_event = await self.driver.send(request)
        self.ledger["accepted"] += len(active_routes)
        for route in active_routes:
            self.ledger["per_route"][route]["accepted"] += 1

        accepted_tick = getattr(accepted_event, "tick", None)
        while True:
            transfer = await self.monitor.recv()
            observation_event = getattr(transfer, "event", None)
            observed_tick = getattr(observation_event, "tick", None)
            if accepted_tick is None or observed_tick is None:
                break
            if observed_tick == accepted_tick:
                break
            if observed_tick > accepted_tick:
                raise EnvironmentProtocolError(
                    f"observation tick {observed_tick} is later than acceptance tick {accepted_tick}"
                )

        raw = transfer.value
        self._verify_output_widths(raw)
        self._cycle_index += 1
        accepted_cycle = AcceptedCycle(
            cycle_index=self._cycle_index,
            request=request,
            accepted_event=accepted_event,
            observation_event=observation_event,
            raw=raw,
            active_routes=active_routes,
        )

        pending_prev = self._pending_accepted
        completed: CycleResult | None = None
        if pending_prev is not None and pending_prev.active_routes:
            completed = CycleResult(
                cycle_index=pending_prev.cycle_index,
                request=pending_prev.request,
                accepted_event=pending_prev.accepted_event,
                observation_event=observation_event,
                raw=raw,
                active_routes=pending_prev.active_routes,
            )
            self.ledger["completed"] += len(pending_prev.active_routes)
            for route in pending_prev.active_routes:
                self.ledger["per_route"][route]["completed"] += 1
            self._records.append(completed)
            self.last_result = completed
            self._run_coverage_hook(completed)

        self._pending_accepted = accepted_cycle
        return completed, accepted_cycle

    def read_request(
        self,
        route: int,
        vpn: int,
        *,
        s2xlate: int = 0,
        from_hw_prefetch: int = 0,
    ) -> dict[str, Any]:
        if route not in (0, 1, 2):
            raise ValueError(f"route must be 0, 1 or 2, got {route!r}")
        payload = _zero_payload(_read_request_schema(route))
        payload["valid"] = 1
        payload["bits"]["vpn"] = int(vpn)
        payload["bits"]["s2xlate"] = int(s2xlate)
        payload["bits"]["fromHwPrefetch"] = int(from_hw_prefetch)
        return payload

    def write_payload(
        self,
        way_idx: int,
        *,
        s2xlate: int = 0,
        s1: Mapping[str, Any] | None = None,
        s2: Mapping[str, Any] | None = None,
        from_hw_prefetch: int = 0,
    ) -> dict[str, Any]:
        payload = _zero_payload(_write_schema())
        payload["valid"] = 1
        payload["bits"]["wayIdx"] = int(way_idx)
        payload["bits"]["data"]["s2xlate"] = int(s2xlate)
        payload["bits"]["data"]["fromHwPrefetch"] = int(from_hw_prefetch)
        _merge_payload(payload["bits"]["data"]["s1"], s1, "write.bits.data.s1.")
        _merge_payload(payload["bits"]["data"]["s2"], s2, "write.bits.data.s2.")
        return payload

    def sfence_payload(
        self,
        *,
        valid: int = 1,
        rs1: int = 1,
        rs2: int = 1,
        addr: int = 0,
        id: int = 0,
        hv: int = 0,
        hg: int = 0,
    ) -> dict[str, Any]:
        payload = _zero_payload(_sfence_schema())
        payload["valid"] = int(valid)
        payload["bits"].update(
            {
                "rs1": int(rs1),
                "rs2": int(rs2),
                "addr": int(addr),
                "id": int(id),
                "hv": int(hv),
                "hg": int(hg),
            }
        )
        return payload

    def csr_payload(self, /, **fields: Any) -> dict[str, Any]:
        payload = _zero_payload(_csr_schema())
        _merge_payload(payload, fields, "csr.")
        return payload

    def pf_clear_payload(self, value: int = 1) -> dict[str, Any]:
        return {"pfClear": int(value)}

    def make_cycle(
        self,
        *,
        reset: int = 0,
        reads: Mapping[int, Mapping[str, Any]]
        | list[Mapping[str, Any] | None]
        | tuple[Mapping[str, Any] | None, ...]
        | None = None,
        write: Mapping[str, Any] | None = None,
        sfence: Mapping[str, Any] | None = None,
        csr: Mapping[str, Any] | None = None,
        pf_clear: Mapping[str, Any] | None = None,
    ) -> CycleRequest:
        request = CycleRequest(reset=int(reset))
        if reads is not None:
            items = reads.items() if isinstance(reads, Mapping) else enumerate(reads)
            for route, spec in items:
                if spec is None:
                    continue
                if route not in (0, 1, 2):
                    raise ValueError(f"route must be 0, 1 or 2, got {route!r}")
                if not isinstance(spec, Mapping):
                    raise ValueError(f"read request for route {route} must be a mapping")
                if "valid" in spec or "bits" in spec:
                    override = spec
                else:
                    override = {
                        "valid": spec.get("valid", 1),
                        "bits": {key: value for key, value in spec.items() if key != "valid"},
                    }
                _merge_payload(request.read_req[route], override, f"read_req_{route}.")
        if write is not None:
            _merge_payload(request.write, write, "write.")
        if sfence is not None:
            _merge_payload(request.sfence, sfence, "sfence.")
        if csr is not None:
            _merge_payload(request.csr, csr, "csr.")
        if pf_clear is not None:
            _merge_payload(request.pf_clear, pf_clear, "pf_clear.")
        return request

    async def step(
        self,
        *,
        reset: int = 0,
        reads: Mapping[int, Mapping[str, Any]]
        | list[Mapping[str, Any] | None]
        | tuple[Mapping[str, Any] | None, ...]
        | None = None,
        write: Mapping[str, Any] | None = None,
        sfence: Mapping[str, Any] | None = None,
        csr: Mapping[str, Any] | None = None,
        pf_clear: Mapping[str, Any] | None = None,
    ) -> CycleStep:
        request = self.make_cycle(
            reset=reset,
            reads=reads,
            write=write,
            sfence=sfence,
            csr=csr,
            pf_clear=pf_clear,
        )
        completed, accepted = await self._advance_cycle(request)
        return CycleStep(completed=completed, accepted=accepted)

    async def _blocking_cycle(self, request: CycleRequest) -> CycleResult:
        _, accepted = await self._advance_cycle(request)
        completed, next_accepted = await self._advance_cycle(CycleRequest())
        if accepted.active_routes:
            if completed is None or completed.cycle_index != accepted.cycle_index:
                raise EnvironmentProtocolError(
                    "response completion does not correspond to the issued request cycle"
                )
            return completed
        return CycleResult(
            cycle_index=accepted.cycle_index,
            request=request,
            accepted_event=accepted.accepted_event,
            observation_event=next_accepted.observation_event,
            raw=next_accepted.raw,
            active_routes=(),
        )

    async def cycle(
        self,
        *,
        reset: int = 0,
        reads: Mapping[int, Mapping[str, Any]]
        | list[Mapping[str, Any] | None]
        | tuple[Mapping[str, Any] | None, ...]
        | None = None,
        write: Mapping[str, Any] | None = None,
        sfence: Mapping[str, Any] | None = None,
        csr: Mapping[str, Any] | None = None,
        pf_clear: Mapping[str, Any] | None = None,
    ) -> CycleResult:
        request = self.make_cycle(
            reset=reset,
            reads=reads,
            write=write,
            sfence=sfence,
            csr=csr,
            pf_clear=pf_clear,
        )
        return await self._blocking_cycle(request)

    async def reset(self) -> AcceptedCycle:
        self._require_started()
        outstanding = self.ledger["accepted"] - self.ledger["completed"]
        if outstanding:
            raise EnvironmentIncompleteError(
                f"cannot reset with {outstanding} accepted read transactions outstanding"
            )
        _, accepted = await self._advance_cycle(CycleRequest(reset=1))
        _, released = await self._advance_cycle(CycleRequest(reset=0))
        return released

    async def write(
        self,
        way_idx: int,
        *,
        s2xlate: int = 0,
        s1: Mapping[str, Any] | None = None,
        s2: Mapping[str, Any] | None = None,
        from_hw_prefetch: int = 0,
        **cycle_kwargs: Any,
    ) -> AcceptedCycle:
        payload = self.write_payload(
            way_idx,
            s2xlate=s2xlate,
            s1=s1,
            s2=s2,
            from_hw_prefetch=from_hw_prefetch,
        )
        request = self.make_cycle(write=payload, **cycle_kwargs)
        _, accepted = await self._advance_cycle(request)
        return accepted

    async def read(
        self,
        route: int,
        vpn: int,
        *,
        s2xlate: int = 0,
        from_hw_prefetch: int = 0,
        **cycle_kwargs: Any,
    ) -> CycleResult:
        payload = self.read_request(
            route,
            vpn,
            s2xlate=s2xlate,
            from_hw_prefetch=from_hw_prefetch,
        )
        return await self.cycle(reads={route: payload}, **cycle_kwargs)

    async def fence(
        self,
        *,
        rs1: int = 1,
        rs2: int = 1,
        addr: int = 0,
        id: int = 0,
        hv: int = 0,
        hg: int = 0,
        **cycle_kwargs: Any,
    ) -> AcceptedCycle:
        payload = self.sfence_payload(
            valid=1,
            rs1=rs1,
            rs2=rs2,
            addr=addr,
            id=id,
            hv=hv,
            hg=hg,
        )
        request = self.make_cycle(sfence=payload, **cycle_kwargs)
        _, accepted = await self._advance_cycle(request)
        return accepted

    async def idle(self, cycles: int = 1) -> list[CycleStep]:
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        results = []
        for _ in range(cycles):
            completed, accepted = await self._advance_cycle(CycleRequest())
            results.append(CycleStep(completed=completed, accepted=accepted))
        return results

    def compare_values(
        self,
        expected: Any,
        actual: Any,
        *,
        matrix_id: str | None = None,
        label: str = "tlbfa_3",
    ) -> None:
        if matrix_id is not None and self.ut_check is not None:
            self.ut_check(matrix_id, expected=expected, actual=actual)
            return
        Scoreboard(matrix_id or label).check(expected=expected, actual=actual)

    def check_response(
        self,
        result: CycleResult,
        route: int,
        expected: Mapping[str, int],
        *,
        matrix_id: str | None = None,
    ) -> None:
        if route not in result.active_routes:
            raise EnvironmentProtocolError(
                f"route {route} had no valid read request in cycle {result.cycle_index}"
            )
        if set(expected) != set(RESPONSE_FIELD_NAMES):
            missing = sorted(set(RESPONSE_FIELD_NAMES) - set(expected))
            extra = sorted(set(expected) - set(RESPONSE_FIELD_NAMES))
            raise ValueError(
                f"expected response fields must match the full response schema: "
                f"missing={missing}, extra={extra}"
            )
        actual = result.response(route)
        self.compare_values(
            expected,
            actual,
            matrix_id=matrix_id,
            label=f"tlbfa_3.read_resp_{route}",
        )

    def check_touch(
        self,
        result: CycleResult,
        route: int,
        expected: Mapping[str, int],
        *,
        matrix_id: str | None = None,
    ) -> None:
        if set(expected) != {"valid", "bits"}:
            raise ValueError("expected touch fields must be exactly {'valid', 'bits'}")
        actual = result.touch(route)
        self.compare_values(
            expected,
            actual,
            matrix_id=matrix_id,
            label=f"tlbfa_3.access_touch_{route}",
        )

    def check_multi_hit(
        self,
        result: CycleResult,
        expected: int,
        *,
        matrix_id: str | None = None,
    ) -> None:
        actual = result.multi_hit()
        self.compare_values(
            expected,
            actual,
            matrix_id=matrix_id,
            label="tlbfa_3.multi_hit",
        )

    def sample_coverage(self, checkpoint: str, **fields: Any) -> Any:
        sampler = SAMPLE_ENTRIES.get(checkpoint)
        if sampler is None:
            sampler = DIAGNOSTIC_SAMPLE_ENTRIES.get(checkpoint)
        if sampler is None:
            raise KeyError(f"unknown coverage checkpoint {checkpoint!r}")
        return sampler(**fields)

    async def finish(
        self,
        *,
        timeout_cycles: int = 0,
        observe_cycles: int = 0,
    ) -> dict[str, Any]:
        self._require_started()
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("timeout_cycles and observe_cycles must be non-negative")
        cycles_used = 0
        outstanding = self.ledger["accepted"] - self.ledger["completed"]
        while outstanding > 0 and cycles_used < timeout_cycles:
            await self._advance_cycle(CycleRequest())
            cycles_used += 1
            outstanding = self.ledger["accepted"] - self.ledger["completed"]
        if outstanding > 0:
            raise EnvironmentIncompleteError(
                f"{outstanding} accepted read transactions have no completed response "
                f"within timeout_cycles={timeout_cycles}"
            )
        for _ in range(observe_cycles):
            await self._advance_cycle(CycleRequest())
        outstanding = self.ledger["accepted"] - self.ledger["completed"]
        status = {
            key: value
            for key, value in self.ledger.items()
            if key != "per_route"
        }
        status["outstanding"] = outstanding
        status["per_route"] = {
            route: dict(counts) for route, counts in self.ledger["per_route"].items()
        }
        return status


__all__ = [
    "CycleRequest",
    "CycleResult",
    "DIRECTION_INPUT",
    "DIRECTION_OUTPUT",
    "EnvironmentIncompleteError",
    "EnvironmentProtocolError",
    "PortBindingError",
    "RESPONSE_FIELD_NAMES",
    "RESPONSE_FIELD_PATHS",
    "TLBFA_3CycleDriver",
    "TLBFA_3Env",
    "TLBFA_3PortMap",
    "bind_ports",
    "decode_multi_hit",
    "decode_read_response",
    "decode_touch",
]
