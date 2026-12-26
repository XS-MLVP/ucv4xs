"""Toffee Bundle port mapping and unique ownership validation for Uncache.

Every exported DUT port is declared exactly once with its direction, width and
unique owner.  Missing, unexpected, width-mismatched, direction-mismatched or
conflicting-claim ports raise BundleBindingError; no port is silently
zero-filled or defaulted.  Reuse the generated Toffee wrapper's real ports and
the design specification's port table instead of widening the exported
interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_width

IN = "in"
OUT = "out"


class BundleBindingError(ValueError):
    """Raised when DUT ports and the declared Bundle contract disagree."""


@dataclass(frozen=True)
class PortSpec:
    """Declared width, direction and unique owner of one physical DUT port."""

    width: int
    direction: str
    owner: str


PORT_SPECS: dict[str, PortSpec] = {}


def _declare(name: str, width: int, direction: str, owner: str) -> None:
    if name in PORT_SPECS:
        raise BundleBindingError(f"duplicate port declaration: {name}")
    if direction not in (IN, OUT):
        raise BundleBindingError(f"invalid direction for {name}: {direction!r}")
    if not owner:
        raise BundleBindingError(f"port {name} needs an explicit owner")
    PORT_SPECS[name] = PortSpec(width=width, direction=direction, owner=owner)


# Clock and reset (clock is owned by the Execution backend, reset by its driver).
_declare("clock", 1, IN, "execution.clock")
_declare("reset", 1, IN, "driver.reset")

# Control levels.
_declare("io_enableOutstanding", 1, IN, "driver.control")
_declare("io_flush_valid", 1, IN, "driver.control")
_declare("io_flush_empty", 1, OUT, "monitor.control")

# TL client A channel (DUT outputs plus the downstream ready input).
_declare("auto_client_out_a_ready", 1, IN, "driver.tl_a_ready")
_declare("auto_client_out_a_valid", 1, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_opcode", 4, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_size", 2, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_source", 4, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_address", 48, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_user_memPageType_NC", 1, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_user_memBackType_MM", 1, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_mask", 8, OUT, "monitor.tl_a")
_declare("auto_client_out_a_bits_data", 64, OUT, "monitor.tl_a")

# TL client D channel (DUT inputs; no exported d_ready pin).
_declare("auto_client_out_d_valid", 1, IN, "driver.tl_d")
_declare("auto_client_out_d_bits_source", 4, IN, "driver.tl_d")
_declare("auto_client_out_d_bits_denied", 1, IN, "driver.tl_d")
_declare("auto_client_out_d_bits_data", 64, IN, "driver.tl_d")
_declare("auto_client_out_d_bits_corrupt", 1, IN, "driver.tl_d")

# LSQ request channel.
_declare("io_lsq_req_valid", 1, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_cmd", 5, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_addr", 48, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_vaddr", 50, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_data", 64, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_mask", 8, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_id", 7, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_nc", 1, IN, "driver.lsq_req")
_declare("io_lsq_req_bits_memBackTypeMM", 1, IN, "driver.lsq_req")
_declare("io_lsq_req_ready", 1, OUT, "monitor.lsq_req")

# LSQ idResp channel.
_declare("io_lsq_idResp_valid", 1, OUT, "monitor.lsq_idresp")
_declare("io_lsq_idResp_bits_mid", 7, OUT, "monitor.lsq_idresp")
_declare("io_lsq_idResp_bits_sid", 4, OUT, "monitor.lsq_idresp")
_declare("io_lsq_idResp_bits_is2lq", 1, OUT, "monitor.lsq_idresp")

# LSQ response channel.
_declare("io_lsq_resp_ready", 1, IN, "driver.lsq_resp_ready")
_declare("io_lsq_resp_valid", 1, OUT, "monitor.lsq_resp")
_declare("io_lsq_resp_bits_data", 64, OUT, "monitor.lsq_resp")
_declare("io_lsq_resp_bits_id", 4, OUT, "monitor.lsq_resp")
_declare("io_lsq_resp_bits_is2lq", 1, OUT, "monitor.lsq_resp")
_declare("io_lsq_resp_bits_error", 1, OUT, "monitor.lsq_resp")
_declare("io_lsq_resp_bits_nderr", 1, OUT, "monitor.lsq_resp")

# Forward ports 0..2.
for _port in range(3):
    _prefix = f"io_forward_{_port}_"
    _driver_owner = f"driver.forward_{_port}"
    _monitor_owner = f"monitor.forward_{_port}"
    _declare(_prefix + "s0Req_valid", 1, IN, _driver_owner)
    _declare(_prefix + "s0Req_bits_vaddr", 50, IN, _driver_owner)
    _declare(_prefix + "s1Req_paddr", 48, IN, _driver_owner)
    _declare(_prefix + "s1Kill", 1, IN, _driver_owner)
    _declare(_prefix + "s2Resp_valid", 1, OUT, _monitor_owner)
    for _byte in range(16):
        _declare(_prefix + f"s2Resp_bits_forwardMask_{_byte}", 1, OUT, _monitor_owner)
        _declare(_prefix + f"s2Resp_bits_forwardData_{_byte}", 8, OUT, _monitor_owner)
    _declare(_prefix + "s2Resp_bits_matchInvalid", 1, OUT, _monitor_owner)

# WFI and RERI.
_declare("io_wfi_wfiReq", 1, IN, "driver.wfi")
_declare("io_wfi_wfiSafe", 1, OUT, "monitor.wfi")
_declare("io_reriError_valid", 1, OUT, "monitor.reri")
_declare("io_reriError_bits_errorPaddr", 48, OUT, "monitor.reri")
_declare("io_reriError_bits_severity", 2, OUT, "monitor.reri")
_declare("io_reriError_bits_errorSource", 1, OUT, "monitor.reri")


def _f(name: str) -> Field:
    spec = PORT_SPECS.get(name)
    if spec is None:
        raise BundleBindingError(f"schema references undeclared port: {name}")
    return Field(name, width=spec.width)


def _forward_schema(port: int) -> dict[str, Any]:
    prefix = f"io_forward_{port}_"
    return {
        "s0_req": {
            "valid": _f(prefix + "s0Req_valid"),
            "vaddr": _f(prefix + "s0Req_bits_vaddr"),
        },
        "s1_req": {
            "paddr": _f(prefix + "s1Req_paddr"),
            "kill": _f(prefix + "s1Kill"),
        },
        "s2_resp": {
            "valid": _f(prefix + "s2Resp_valid"),
            "forward_mask": [
                _f(prefix + f"s2Resp_bits_forwardMask_{index}") for index in range(16)
            ],
            "forward_data": [
                _f(prefix + f"s2Resp_bits_forwardData_{index}") for index in range(16)
            ],
            "match_invalid": _f(prefix + "s2Resp_bits_matchInvalid"),
        },
    }


BUNDLE_SCHEMA: dict[str, Any] = {
    "clock": _f("clock"),
    "reset": _f("reset"),
    "control": {
        "enable_outstanding": _f("io_enableOutstanding"),
        "flush_valid": _f("io_flush_valid"),
        "flush_empty": _f("io_flush_empty"),
    },
    "tl_a": {
        "ready": _f("auto_client_out_a_ready"),
        "valid": _f("auto_client_out_a_valid"),
        "bits": {
            "opcode": _f("auto_client_out_a_bits_opcode"),
            "size": _f("auto_client_out_a_bits_size"),
            "source": _f("auto_client_out_a_bits_source"),
            "address": _f("auto_client_out_a_bits_address"),
            "nc": _f("auto_client_out_a_bits_user_memPageType_NC"),
            "mm": _f("auto_client_out_a_bits_user_memBackType_MM"),
            "mask": _f("auto_client_out_a_bits_mask"),
            "data": _f("auto_client_out_a_bits_data"),
        },
    },
    "tl_d": {
        "valid": _f("auto_client_out_d_valid"),
        "bits": {
            "source": _f("auto_client_out_d_bits_source"),
            "denied": _f("auto_client_out_d_bits_denied"),
            "data": _f("auto_client_out_d_bits_data"),
            "corrupt": _f("auto_client_out_d_bits_corrupt"),
        },
    },
    "lsq_req": {
        "valid": _f("io_lsq_req_valid"),
        "ready": _f("io_lsq_req_ready"),
        "bits": {
            "cmd": _f("io_lsq_req_bits_cmd"),
            "addr": _f("io_lsq_req_bits_addr"),
            "vaddr": _f("io_lsq_req_bits_vaddr"),
            "data": _f("io_lsq_req_bits_data"),
            "mask": _f("io_lsq_req_bits_mask"),
            "id": _f("io_lsq_req_bits_id"),
            "nc": _f("io_lsq_req_bits_nc"),
            "memBackTypeMM": _f("io_lsq_req_bits_memBackTypeMM"),
        },
    },
    "lsq_idresp": {
        "valid": _f("io_lsq_idResp_valid"),
        "bits": {
            "mid": _f("io_lsq_idResp_bits_mid"),
            "sid": _f("io_lsq_idResp_bits_sid"),
            "is2lq": _f("io_lsq_idResp_bits_is2lq"),
        },
    },
    "lsq_resp": {
        "valid": _f("io_lsq_resp_valid"),
        "ready": _f("io_lsq_resp_ready"),
        "bits": {
            "data": _f("io_lsq_resp_bits_data"),
            "id": _f("io_lsq_resp_bits_id"),
            "is2lq": _f("io_lsq_resp_bits_is2lq"),
            "error": _f("io_lsq_resp_bits_error"),
            "nderr": _f("io_lsq_resp_bits_nderr"),
        },
    },
    "forward": [_forward_schema(port) for port in range(3)],
    "wfi": {
        "req": _f("io_wfi_wfiReq"),
        "safe": _f("io_wfi_wfiSafe"),
    },
    "reri": {
        "valid": _f("io_reriError_valid"),
        "bits": {
            "error_paddr": _f("io_reriError_bits_errorPaddr"),
            "severity": _f("io_reriError_bits_severity"),
            "error_source": _f("io_reriError_bits_errorSource"),
        },
    },
}


def _iter_field_sources(node: Any, path: str = "") -> Iterable[tuple[str, str]]:
    if isinstance(node, Field):
        yield path, node.source
    elif isinstance(node, Mapping):
        for key, child in node.items():
            child_path = f"{path}.{key}" if path else str(key)
            yield from _iter_field_sources(child, child_path)
    elif isinstance(node, (list, tuple)):
        for index, child in enumerate(node):
            yield from _iter_field_sources(child, f"{path}[{index}]")


def _validate_schema(schema: Mapping[str, Any]) -> None:
    seen: dict[str, str] = {}
    for path, source in _iter_field_sources(schema):
        if source not in PORT_SPECS:
            raise BundleBindingError(f"schema path {path} references undeclared port {source}")
        if source in seen:
            raise BundleBindingError(
                f"duplicate schema claim for {source}: {seen[source]} and {path}"
            )
        seen[source] = path
    missing = sorted(set(PORT_SPECS) - set(seen))
    if missing:
        raise BundleBindingError(f"schema omits declared DUT ports: {missing[:12]}")
    extra = sorted(set(seen) - set(PORT_SPECS))
    if extra:
        raise BundleBindingError(f"schema has undeclared ports: {extra[:12]}")


def _claims_from_specs(direction: str) -> dict[str, tuple[str, ...]]:
    grouped: dict[str, list[str]] = {}
    for name, spec in PORT_SPECS.items():
        if spec.direction == direction:
            grouped.setdefault(spec.owner, []).append(name)
    return {owner: tuple(names) for owner, names in grouped.items()}


DRIVER_CLAIMS = _claims_from_specs(IN)
OBSERVER_CLAIMS = _claims_from_specs(OUT)


def validate_claims(
    claims: Mapping[str, Iterable[str]], *, direction: str = IN
) -> None:
    """Validate unique ownership of every port of one direction.

    Unknown ports, wrong-direction claims, duplicate claims by two owners and
    unclaimed ports are all rejected instead of being silently ignored.
    """

    seen: dict[str, str] = {}
    expected = {
        name for name, spec in PORT_SPECS.items() if spec.direction == direction
    }
    for owner, names in claims.items():
        if not owner:
            raise BundleBindingError("claim owner name cannot be empty")
        for name in names:
            spec = PORT_SPECS.get(name)
            if spec is None:
                raise BundleBindingError(f"{owner} claims undeclared port {name}")
            if spec.direction != direction:
                raise BundleBindingError(
                    f"{owner} cannot claim {spec.direction} port {name} as {direction}"
                )
            if name in seen:
                raise BundleBindingError(
                    f"claim conflict for {name}: {seen[name]} and {owner}"
                )
            seen[name] = owner
    missing = sorted(expected - set(seen))
    if missing:
        raise BundleBindingError(
            f"missing {direction} claim for DUT ports: {missing[:12]}"
        )


def actual_dut_ports(dut: Any) -> dict[str, Any]:
    """Return the real exported XData ports of the generated DUT wrapper."""

    ports: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if callable(getattr(value, "IsOutIO", None)) and callable(
            getattr(value, "W", None)
        ):
            ports[name] = value
    return ports


def validate_port_contract(dut: Any) -> dict[str, Any]:
    """Check every real exported port against the declared Bundle contract."""

    actual = actual_dut_ports(dut)
    declared = set(PORT_SPECS)
    actual_names = set(actual)
    missing = sorted(declared - actual_names)
    if missing:
        raise BundleBindingError(f"missing declared DUT ports: {missing[:12]}")
    unexpected = sorted(actual_names - declared)
    if unexpected:
        raise BundleBindingError(f"unmapped exported DUT ports: {unexpected[:12]}")
    for name, spec in PORT_SPECS.items():
        signal = actual[name]
        width = signal_width(signal)
        if width != spec.width:
            raise BundleBindingError(
                f"port {name} width mismatch: declared={spec.width}, actual={width}"
            )
        is_in = bool(signal.IsInIO())
        is_out = bool(signal.IsOutIO())
        if spec.direction == IN and not (is_in and not is_out):
            raise BundleBindingError(
                f"port {name} direction mismatch: declared=in, "
                f"actual in={is_in} out={is_out}"
            )
        if spec.direction == OUT and not (is_out and not is_in):
            raise BundleBindingError(
                f"port {name} direction mismatch: declared=out, "
                f"actual in={is_in} out={is_out}"
            )
    validate_claims(DRIVER_CLAIMS, direction=IN)
    validate_claims(OBSERVER_CLAIMS, direction=OUT)
    return actual


def bind_uncache_bundle(dut: Any) -> Bundle:
    """Bind all real Uncache ports through one validated Toffee Bundle."""

    actual = validate_port_contract(dut)
    try:
        bundle = Bundle.bind(dut, BUNDLE_SCHEMA, path="uncache")
    except BundleBindingError:
        raise
    except Exception as error:
        raise BundleBindingError(f"Bundle.bind failed: {error}") from error
    leaf_ids = {id(signal) for _, signal in bundle.leaves()}
    actual_ids = {id(signal) for signal in actual.values()}
    if leaf_ids != actual_ids:
        raise BundleBindingError(
            "bound Bundle leaves do not cover the real exported DUT ports"
        )
    return bundle


_validate_schema(BUNDLE_SCHEMA)
validate_claims(DRIVER_CLAIMS, direction=IN)
validate_claims(OBSERVER_CLAIMS, direction=OUT)
