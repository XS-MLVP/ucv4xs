"""Port Bundle bindings and clocked transaction environment for TlbStorageWrapper_2.

The bindings map transaction fields to real native DUT pins. Every leaf is
checked against the actual pin metadata (existence, direction, and whether one
pin is claimed by two drivers). Pin widths are recorded from the live ports;
specification widths are kept separately so an output-width discrepancy never
blocks initialization of an otherwise usable binding.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import (
    Bundle,
    BundleValue,
    Driver,
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution


class BundleBindingError(ValueError):
    """Raised when a declared field does not match a real DUT port."""


# Widths required by TlbStorageWrapper_2/component_spec.md (port table).
SPEC_WIDTHS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_sfence_valid": 1,
    "io_sfence_bits_rs1": 1,
    "io_sfence_bits_rs2": 1,
    "io_sfence_bits_addr": 50,
    "io_sfence_bits_id": 16,
    "io_sfence_bits_hv": 1,
    "io_sfence_bits_hg": 1,
    "io_csr_satp_asid": 16,
    "io_csr_vsatp_asid": 16,
    "io_csr_hgatp_vmid": 16,
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_pfRefresh_enable": 1,
    "io_multiHit": 1,
    "io_r_req_0_valid": 1,
    "io_r_req_0_bits_vpn": 38,
    "io_r_req_0_bits_s2xlate": 2,
    "io_r_req_0_bits_fromHwPrefetch": 1,
    "io_r_req_1_valid": 1,
    "io_r_req_1_bits_vpn": 38,
    "io_r_req_1_bits_s2xlate": 2,
    "io_r_req_1_bits_fromHwPrefetch": 1,
    "io_w_valid": 1,
    "io_w_bits_data_s2xlate": 2,
    "io_w_bits_data_s1_entry_tag": 35,
    "io_w_bits_data_s1_entry_asid": 16,
    "io_w_bits_data_s1_entry_vmid": 14,
    "io_w_bits_data_s1_entry_n": 1,
    "io_w_bits_data_s1_entry_pbmt": 2,
    "io_w_bits_data_s1_entry_perm_d": 1,
    "io_w_bits_data_s1_entry_perm_a": 1,
    "io_w_bits_data_s1_entry_perm_g": 1,
    "io_w_bits_data_s1_entry_perm_u": 1,
    "io_w_bits_data_s1_entry_perm_x": 1,
    "io_w_bits_data_s1_entry_perm_w": 1,
    "io_w_bits_data_s1_entry_perm_r": 1,
    "io_w_bits_data_s1_entry_level": 2,
    "io_w_bits_data_s1_entry_v": 1,
    "io_w_bits_data_s1_entry_ppn": 41,
    "io_w_bits_data_s2_entry_tag": 38,
    "io_w_bits_data_s2_entry_vmid": 14,
    "io_w_bits_data_s2_entry_n": 1,
    "io_w_bits_data_s2_entry_pbmt": 2,
    "io_w_bits_data_s2_entry_ppn": 38,
    "io_w_bits_data_s2_entry_perm_d": 1,
    "io_w_bits_data_s2_entry_perm_a": 1,
    "io_w_bits_data_s2_entry_perm_x": 1,
    "io_w_bits_data_s2_entry_perm_w": 1,
    "io_w_bits_data_s2_entry_perm_r": 1,
    "io_w_bits_data_s2_entry_level": 2,
    "io_w_bits_data_s2_gpf": 1,
    "io_w_bits_data_s2_gaf": 1,
    "io_w_bits_data_fromHwPrefetch": 1,
    "io_pfClear": 1,
}

for _port in range(8):
    SPEC_WIDTHS[f"io_w_bits_data_s1_ppn_low_{_port}"] = 3
    SPEC_WIDTHS[f"io_w_bits_data_s1_valididx_{_port}"] = 1
    SPEC_WIDTHS[f"io_w_bits_data_s1_pteidx_{_port}"] = 1

for _lane in (0, 1):
    _prefix = f"io_r_resp_{_lane}_bits_"
    SPEC_WIDTHS[_prefix + "hit"] = 1
    SPEC_WIDTHS[_prefix + "ppn_0"] = 36
    SPEC_WIDTHS[_prefix + "pbmt_0"] = 2
    SPEC_WIDTHS[_prefix + "g_pbmt_0"] = 2
    SPEC_WIDTHS[_prefix + "s2xlate_0"] = 2
    for _bit in ("pf", "af", "v", "d", "a", "u", "x", "w", "r"):
        SPEC_WIDTHS[f"{_prefix}perm_0_{_bit}"] = 1
    for _bit in ("pf", "af", "d", "a", "x", "w", "r"):
        SPEC_WIDTHS[f"{_prefix}g_perm_0_{_bit}"] = 1


def _pin_metadata(dut: Any, name: str, label: str):
    """Resolve one real pin and return its width and direction."""
    try:
        pin = getattr(dut, name)
    except AttributeError as exc:
        raise BundleBindingError(
            f"{label}: field maps to missing DUT port {name!r}"
        ) from exc
    if not hasattr(pin, "mWidth"):
        raise BundleBindingError(
            f"{label}: DUT attribute {name!r} is not a native signal"
        )
    is_in = bool(pin.IsInIO())
    is_out = bool(pin.IsOutIO())
    if is_in == is_out:
        raise BundleBindingError(
            f"{label}: port {name!r} has ambiguous direction "
            f"(in={is_in}, out={is_out})"
        )
    # Picker stores scalar ports as XData(0) (mWidth == 0 means one bit).
    width = int(pin.mWidth)
    if width == 0:
        width = 1
    return pin, width, "in" if is_in else "out"


def _walk_ports(schema: Mapping[str, Any], prefix: str = ""):
    for key, value in schema.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, Mapping):
            yield from _walk_ports(value, path)
        else:
            yield path, value


def _bind_checked(
    dut: Any,
    schema: Mapping[str, Any],
    *,
    expect_direction: str,
    label: str,
    claimed: dict[str, str],
) -> tuple[Bundle, dict[str, int]]:
    """Validate every schema leaf against live pin metadata and bind it."""
    widths: dict[str, int] = {}
    for path, name in _walk_ports(schema):
        if not isinstance(name, str):
            raise BundleBindingError(
                f"{label}[{path}]: expected a port name, got {type(name).__name__}"
            )
        _, width, direction = _pin_metadata(dut, name, f"{label}[{path}]")
        if direction != expect_direction:
            raise BundleBindingError(
                f"{label}[{path}]: port {name!r} is {direction}, "
                f"expected {expect_direction}"
            )
        previous = claimed.get(name)
        if previous is not None and previous != label:
            raise BundleBindingError(
                f"drive conflict: port {name!r} claimed by both "
                f"{previous!r} and {label!r}"
            )
        claimed[name] = label
        widths[name] = width
    return Bundle.bind(dut, schema, path=label), widths


def _transfer_schema(lane: int) -> dict[str, Any]:
    p = f"io_r_req_{lane}_bits_"
    return {
        "valid": f"io_r_req_{lane}_valid",
        "bits": {
            "vpn": p + "vpn",
            "s2xlate": p + "s2xlate",
            "fromHwPrefetch": p + "fromHwPrefetch",
        },
    }


def _response_schema(lane: int) -> dict[str, Any]:
    p = f"io_r_resp_{lane}_bits_"
    return {
        "hit": p + "hit",
        "ppn_0": p + "ppn_0",
        "pbmt_0": p + "pbmt_0",
        "g_pbmt_0": p + "g_pbmt_0",
        "s2xlate_0": p + "s2xlate_0",
        "perm_0": {
            bit: f"{p}perm_0_{bit}"
            for bit in ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
        },
        "g_perm_0": {
            bit: f"{p}g_perm_0_{bit}"
            for bit in ("pf", "af", "d", "a", "x", "w", "r")
        },
    }


def _write_schema() -> dict[str, Any]:
    s1 = "io_w_bits_data_s1_"
    s2 = "io_w_bits_data_s2_"
    return {
        "valid": "io_w_valid",
        "data": {
            "s2xlate": "io_w_bits_data_s2xlate",
            "fromHwPrefetch": "io_w_bits_data_fromHwPrefetch",
            "s1": {
                "entry": {
                    "tag": s1 + "entry_tag",
                    "asid": s1 + "entry_asid",
                    "vmid": s1 + "entry_vmid",
                    "n": s1 + "entry_n",
                    "pbmt": s1 + "entry_pbmt",
                    "perm": {
                        bit: f"{s1}entry_perm_{bit}"
                        for bit in ("d", "a", "g", "u", "x", "w", "r")
                    },
                    "level": s1 + "entry_level",
                    "v": s1 + "entry_v",
                    "ppn": s1 + "entry_ppn",
                },
                **{f"ppn_low_{idx}": f"{s1}ppn_low_{idx}" for idx in range(8)},
                **{f"valididx_{idx}": f"{s1}valididx_{idx}" for idx in range(8)},
                **{f"pteidx_{idx}": f"{s1}pteidx_{idx}" for idx in range(8)},
                "pf": s1 + "pf",
                "af": s1 + "af",
            },
            "s2": {
                "entry": {
                    "tag": s2 + "entry_tag",
                    "vmid": s2 + "entry_vmid",
                    "n": s2 + "entry_n",
                    "pbmt": s2 + "entry_pbmt",
                    "ppn": s2 + "entry_ppn",
                    "perm": {
                        bit: f"{s2}entry_perm_{bit}"
                        for bit in ("d", "a", "x", "w", "r")
                    },
                    "level": s2 + "entry_level",
                },
                "gpf": s2 + "gpf",
                "gaf": s2 + "gaf",
            },
        },
        "pfClear": "io_pfClear",
    }


class TlbStoragePorts:
    """Direction- and ownership-checked Bundle view of the real DUT ports."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.claimed: dict[str, str] = {}
        self.widths: dict[str, int] = {}
        self.pins: dict[str, Any] = {}
        self.schemas: dict[str, Mapping[str, Any]] = {}
        self.spec_widths = SPEC_WIDTHS

        self.control, _ = self._bind({"reset": "reset"}, "in", "control")
        self.sfence, _ = self._bind(
            {
                "valid": "io_sfence_valid",
                "bits": {
                    "rs1": "io_sfence_bits_rs1",
                    "rs2": "io_sfence_bits_rs2",
                    "addr": "io_sfence_bits_addr",
                    "id": "io_sfence_bits_id",
                    "hv": "io_sfence_bits_hv",
                    "hg": "io_sfence_bits_hg",
                },
            },
            "in",
            "sfence",
        )
        self.csr, _ = self._bind(
            {
                "satp_asid": "io_csr_satp_asid",
                "vsatp_asid": "io_csr_vsatp_asid",
                "hgatp_vmid": "io_csr_hgatp_vmid",
                "mbmc": {
                    "BME": "io_csr_mbmc_BME",
                    "CMODE": "io_csr_mbmc_CMODE",
                },
                "priv_fenceVirt": "io_csr_priv_fenceVirt",
                "pfRefresh_enable": "io_csr_pfRefresh_enable",
            },
            "in",
            "csr",
        )
        self.read_req = [
            self._bind(_transfer_schema(lane), "in", f"read_req_{lane}")[0]
            for lane in (0, 1)
        ]
        self.write, _ = self._bind(_write_schema(), "in", "write")
        self.outputs, _ = self._bind(
            {
                "multi_hit": "io_multiHit",
                "r_resp_0": _response_schema(0),
                "r_resp_1": _response_schema(1),
            },
            "out",
            "outputs",
        )
        self.reset = self.control.reset

    def _bind(self, schema, direction, label):
        self.schemas[label] = schema
        for _, name in _walk_ports(schema):
            self.pins[name] = getattr(self.dut, name)
        bundle, widths = _bind_checked(
            self.dut,
            schema,
            expect_direction=direction,
            label=label,
            claimed=self.claimed,
        )
        self.widths.update(widths)
        return bundle, widths

    def set_immediate_inputs(self) -> None:
        """Clocked inputs are driven in the low phase and must be immediate writes."""
        for name, label in self.claimed.items():
            if label != "outputs":
                self.pins[name].AsImmWrite()

    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        """Return ports whose live width differs from the specification table."""
        mismatches = {}
        for name, width in self.widths.items():
            expected = self.spec_widths.get(name)
            if expected is not None and expected != width:
                mismatches[name] = (expected, width)
        return mismatches

    def check_widths(self, ut_check) -> None:
        """Compare live readable width with the specified width for all ports."""
        missing = sorted(set(self.spec_widths) - set(self.widths) - {"clock"})
        mismatches = self.width_mismatches()
        deviations = {
            name: {"spec": spec, "port": port}
            for name, (spec, port) in mismatches.items()
        }
        deviations.update(
            {name: {"spec": self.spec_widths[name], "port": "missing"}
             for name in missing}
        )
        ut_check("M-PORT-WIDTH", expected={}, actual=deviations)


# ---------------------------------------------------------------------------
# Transaction payload builders
# ---------------------------------------------------------------------------

_S1_PERM_BITS = ("d", "a", "g", "u", "x", "w", "r")
_S2_PERM_BITS = ("d", "a", "x", "w", "r")
_PERM_BITS = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
_G_PERM_BITS = ("pf", "af", "d", "a", "x", "w", "r")


def default_read_payload() -> dict[str, Any]:
    return {
        "valid": 0,
        "bits": {"vpn": 0, "s2xlate": 0, "fromHwPrefetch": 0},
    }


def default_sfence_payload() -> dict[str, Any]:
    return {
        "valid": 0,
        "bits": {"rs1": 0, "rs2": 0, "addr": 0, "id": 0, "hv": 0, "hg": 0},
    }


def default_csr_payload() -> dict[str, Any]:
    return {
        "satp_asid": 0,
        "vsatp_asid": 0,
        "hgatp_vmid": 0,
        "mbmc": {"BME": 0, "CMODE": 0},
        "priv_fenceVirt": 0,
        "pfRefresh_enable": 0,
    }


def minimal_legal_sector_write() -> dict[str, Any]:
    """Return the minimal legal 4KiB leaf write from the confirmed CK-SECTOR row."""
    return {
        "tag": 0x2468,
        "asid": 3,
        "vmid": 0,
        "v": 1,
        "level": 0,
        "perm_r": 1,
        "perm_a": 1,
        "ppn": 0x34560 >> 3,
        "valididx": 1 << 2,
        "ppn_low": {2: 5},
    }


def default_write_payload() -> dict[str, Any]:
    return {
        "valid": 0,
        "data": {
            "s2xlate": 0,
            "fromHwPrefetch": 0,
            "s1": {
                "entry": {
                    "tag": 0,
                    "asid": 0,
                    "vmid": 0,
                    "n": 0,
                    "pbmt": 0,
                    "perm": {bit: 0 for bit in _S1_PERM_BITS},
                    "level": 0,
                    "v": 0,
                    "ppn": 0,
                },
                **{f"ppn_low_{idx}": 0 for idx in range(8)},
                **{f"valididx_{idx}": 0 for idx in range(8)},
                **{f"pteidx_{idx}": 0 for idx in range(8)},
                "pf": 0,
                "af": 0,
            },
            "s2": {
                "entry": {
                    "tag": 0,
                    "vmid": 0,
                    "n": 0,
                    "pbmt": 0,
                    "ppn": 0,
                    "perm": {bit: 0 for bit in _S2_PERM_BITS},
                    "level": 0,
                },
                "gpf": 0,
                "gaf": 0,
            },
        },
        "pfClear": 0,
    }


def _fill_eight(target: dict[str, Any], name: str, value: Any) -> None:
    if value is None:
        return
    if isinstance(value, int):
        if name not in ("valididx", "pteidx"):
            raise ValueError(
                f"{name} must be an 8-entry mapping or sequence, not a plain int"
            )
        if not 0 <= value < (1 << 8):
            raise ValueError(f"{name} bitmask out of range: {value!r}")
        for idx in range(8):
            target[f"{name}_{idx}"] = (value >> idx) & 1
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            idx = int(key)
            if not 0 <= idx < 8:
                raise ValueError(f"{name} index out of range: {key!r}")
            target[f"{name}_{idx}"] = int(item)
        return
    items = list(value)
    if len(items) > 8:
        raise ValueError(f"{name} accepts at most 8 entries, got {len(items)}")
    for idx, item in enumerate(items):
        target[f"{name}_{idx}"] = int(item)


def make_read_payload(
    *, vpn: int = 0, s2xlate: int = 0, from_hw_prefetch: int = 0, valid: int = 1
) -> dict[str, Any]:
    return {
        "valid": int(bool(valid)),
        "bits": {
            "vpn": int(vpn),
            "s2xlate": int(s2xlate),
            "fromHwPrefetch": int(bool(from_hw_prefetch)),
        },
    }


def make_sfence_payload(
    *,
    rs1: int = 0,
    rs2: int = 0,
    addr: int = 0,
    id: int = 0,
    hv: int = 0,
    hg: int = 0,
    valid: int = 1,
) -> dict[str, Any]:
    return {
        "valid": int(bool(valid)),
        "bits": {
            "rs1": int(bool(rs1)),
            "rs2": int(bool(rs2)),
            "addr": int(addr),
            "id": int(id),
            "hv": int(bool(hv)),
            "hg": int(bool(hg)),
        },
    }


def make_write_payload(
    *,
    s1: Mapping[str, Any] | None = None,
    s2: Mapping[str, Any] | None = None,
    s2xlate: int = 0,
    from_hw_prefetch: int = 0,
    pf_clear: int = 0,
    valid: int = 1,
) -> dict[str, Any]:
    """Build a full write-port payload; omitted fields are explicitly zero."""
    payload = default_write_payload()
    payload["valid"] = int(bool(valid))
    payload["data"]["s2xlate"] = int(s2xlate)
    payload["data"]["fromHwPrefetch"] = int(bool(from_hw_prefetch))
    payload["pfClear"] = int(bool(pf_clear))

    if s1:
        allowed = {
            "tag", "asid", "vmid", "n", "pbmt", "level", "v", "ppn",
            "pf", "af", "ppn_low", "valididx", "pteidx",
        } | {f"perm_{bit}" for bit in _S1_PERM_BITS}
        unknown = set(s1) - allowed
        if unknown:
            raise ValueError(f"unknown s1 write fields: {sorted(unknown)}")
        entry = payload["data"]["s1"]["entry"]
        for key in ("tag", "asid", "vmid", "n", "pbmt", "level", "v", "ppn"):
            if key in s1:
                entry[key] = int(s1[key])
        for bit in _S1_PERM_BITS:
            key = f"perm_{bit}"
            if key in s1:
                entry["perm"][bit] = int(bool(s1[key]))
        if "pf" in s1:
            payload["data"]["s1"]["pf"] = int(bool(s1["pf"]))
        if "af" in s1:
            payload["data"]["s1"]["af"] = int(bool(s1["af"]))
        _fill_eight(payload["data"]["s1"], "ppn_low", s1.get("ppn_low"))
        _fill_eight(payload["data"]["s1"], "valididx", s1.get("valididx"))
        _fill_eight(payload["data"]["s1"], "pteidx", s1.get("pteidx"))

    if s2:
        allowed = {
            "tag", "vmid", "n", "pbmt", "ppn", "level", "gpf", "gaf",
        } | {f"perm_{bit}" for bit in _S2_PERM_BITS}
        unknown = set(s2) - allowed
        if unknown:
            raise ValueError(f"unknown s2 write fields: {sorted(unknown)}")
        entry = payload["data"]["s2"]["entry"]
        for key in ("tag", "vmid", "n", "pbmt", "ppn", "level"):
            if key in s2:
                entry[key] = int(s2[key])
        for bit in _S2_PERM_BITS:
            key = f"perm_{bit}"
            if key in s2:
                entry["perm"][bit] = int(bool(s2[key]))
        if "gpf" in s2:
            payload["data"]["s2"]["gpf"] = int(bool(s2["gpf"]))
        if "gaf" in s2:
            payload["data"]["s2"]["gaf"] = int(bool(s2["gaf"]))
    return payload


def _check_payload(
    payload: Mapping[str, Any],
    schema: Mapping[str, Any],
    widths: Mapping[str, int],
    *,
    label: str,
    prefix: str = "",
) -> None:
    if not isinstance(payload, Mapping):
        raise BundleBindingError(f"{label}[{prefix or '<root>'}]: expected a mapping")
    extra = set(payload) - set(schema)
    if extra:
        raise BundleBindingError(
            f"{label}[{prefix or '<root>'}]: unknown fields {sorted(extra)}"
        )
    missing = set(schema) - set(payload)
    if missing:
        raise BundleBindingError(
            f"{label}[{prefix or '<root>'}]: missing fields {sorted(missing)}"
        )
    for key, node in schema.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(node, Mapping):
            _check_payload(payload[key], node, widths, label=label, prefix=path)
            continue
        value = payload[key]
        if not isinstance(value, int) or isinstance(value, bool):
            raise BundleBindingError(
                f"{label}[{path}]: expected int value, got {value!r}"
            )
        width = widths[node]
        if not 0 <= value < (1 << width):
            raise BundleBindingError(
                f"{label}[{path}]: value {value:#x} does not fit "
                f"port {node!r} width {width}"
            )


# ---------------------------------------------------------------------------
# Independent spec oracle (only confirmed component_spec behavior)
# ---------------------------------------------------------------------------

MASK36 = (1 << 36) - 1


class OracleDomainError(ValueError):
    """The query/write is outside the independently confirmed oracle domain."""


def _zero_perm() -> dict[str, int]:
    return {bit: 0 for bit in _PERM_BITS}


def _zero_g_perm() -> dict[str, int]:
    return {bit: 0 for bit in _G_PERM_BITS}


class TlbStorageOracle:
    """Independent logical model derived from component_spec.md confirmed rows.

    The model keeps written entries by identity; it does not model internal
    physical way routing. Inputs that require the unconfirmed replacement-tree
    route (more than 48 live entries, ambiguous duplicate matches, open
    prefetch/CSR semantics, or s2xlate encodings outside the 0/1 context used
    by FC-ID) raise OracleDomainError instead of guessing.  In the confirmed
    FC-ID virtual-mode context (request s2xlate=1), ASID is compared against
    vsatp_asid and VMID participates in matching against hgatp_vmid.
    """

    def __init__(self):
        self.entries: list[dict[str, Any]] = []
        self._overflow = False

    def reset(self) -> None:
        self.entries.clear()
        self._overflow = False

    def apply_write(self, payload: Mapping[str, Any]) -> None:
        if not payload["valid"]:
            return
        data = payload["data"]
        if data["fromHwPrefetch"] or payload["pfClear"]:
            raise OracleDomainError("prefetch write/clear semantics are open")
        if data["s2xlate"] not in (0, 1):
            raise OracleDomainError("s2xlate write semantics are open")
        s2_entry = data["s2"]["entry"]
        if any(s2_entry[key] for key in ("tag", "vmid", "n", "pbmt", "ppn", "level")):
            raise OracleDomainError("S2 entry semantics are open")
        if any(s2_entry["perm"].values()) or data["s2"]["gpf"] or data["s2"]["gaf"]:
            raise OracleDomainError("S2 entry semantics are open")
        if data["s1"]["pf"]:
            raise OracleDomainError("prefetch write semantics are open")
        if len(self.entries) >= 48:
            self._overflow = True
            return
        entry = deepcopy(data["s1"])
        entry["_s2xlate"] = int(data["s2xlate"])
        self.entries.append(entry)

    def apply_sfence(self, payload: Mapping[str, Any]) -> None:
        if not payload["valid"]:
            return
        bits = payload["bits"]
        ordinary_global = (
            bits["rs1"] == 1
            and bits["rs2"] == 1
            and bits["hv"] == 0
            and bits["hg"] == 0
        )
        if not ordinary_global:
            raise OracleDomainError("only ordinary global sfence is confirmed")
        self.entries.clear()

    def _matches(self, entry: Mapping[str, Any], vpn: int,
                 csr: Mapping[str, Any], s2xlate: int = 0) -> bool:
        if int(entry.get("_s2xlate", 0)) != int(s2xlate):
            return False
        if not entry["entry"]["v"]:
            return False
        if s2xlate and entry["entry"]["vmid"] != int(csr["hgatp_vmid"]):
            return False
        if not entry["entry"]["perm"]["g"]:
            asid = int(csr["vsatp_asid"]) if s2xlate else int(csr["satp_asid"])
            if entry["entry"]["asid"] != asid:
                return False
        level = entry["entry"]["level"]
        n_flag = entry["entry"]["n"]
        tag = entry["entry"]["tag"]
        idx = vpn & 0x7
        if n_flag == 1 and level == 0:
            if (tag >> 1) != (vpn >> 4):
                return False
            return bool(entry[f"valididx_{idx}"])
        if n_flag != 0:
            raise OracleDomainError("N!=0 on non-zero level is open")
        if level == 0:
            if (vpn >> 3) != tag:
                return False
            return bool(entry[f"valididx_{idx}"])
        if level in (1, 2, 3):
            offset_bits = 9 * level
            aligned_vpn = (tag << 3) & ((1 << 38) - 1)
            if (aligned_vpn >> offset_bits) != (vpn >> offset_bits):
                return False
            return bool(entry[f"valididx_{idx}"])
        raise OracleDomainError(f"level={level} is out of confirmed domain")

    def _compose_ppn(self, entry: Mapping[str, Any], vpn: int) -> int:
        level = entry["entry"]["level"]
        n_flag = entry["entry"]["n"]
        base = (int(entry["entry"]["ppn"]) << 3) & MASK36
        if n_flag == 1 and level == 0:
            return ((base & ~0xF) | (vpn & 0xF)) & MASK36
        if level == 0:
            idx = vpn & 0x7
            low = int(entry[f"ppn_low_{idx}"]) & 0x7
            return ((base & ~0x7) | low) & MASK36
        if level in (1, 2, 3):
            offset_bits = 9 * level
            mask = (1 << offset_bits) - 1
            return ((base & ~mask) | (vpn & mask)) & MASK36
        raise OracleDomainError(f"level={level} is out of confirmed domain")

    def predict_read(
        self,
        *,
        vpn: int,
        csr: Mapping[str, Any],
        s2xlate: int = 0,
        from_hw_prefetch: int = 0,
    ) -> dict[str, Any]:
        if s2xlate not in (0, 1):
            raise OracleDomainError("s2xlate read semantics are open")
        if from_hw_prefetch:
            raise OracleDomainError("fromHwPrefetch read semantics are open")
        if csr["mbmc"]["BME"] or csr["mbmc"]["CMODE"]:
            raise OracleDomainError("mbmc CSR semantics are open")
        if csr["priv_fenceVirt"] or csr["pfRefresh_enable"]:
            raise OracleDomainError("CSR control semantics are open")
        if self._overflow:
            raise OracleDomainError(
                "writes exceeded 48 live entries; replacement tree model is open"
            )
        matches = [
            entry
            for entry in self.entries
            if self._matches(entry, vpn, csr, s2xlate)
        ]
        if len(matches) > 1:
            raise OracleDomainError(
                "multiple entries match one query; multiHit semantics are open"
            )
        if not matches:
            return {
                "hit": 0,
                "ppn_0": 0,
                "pbmt_0": 0,
                "perm_0": _zero_perm(),
            }
        entry = matches[0]
        e = entry["entry"]
        return {
            "hit": 1,
            "ppn_0": self._compose_ppn(entry, vpn),
            "pbmt_0": int(e["pbmt"]),
            "perm_0": {
                "pf": int(entry["pf"]),
                "af": int(entry["af"]),
                "v": int(e["v"]),
                "d": int(e["perm"]["d"]),
                "a": int(e["perm"]["a"]),
                "u": int(e["perm"]["u"]),
                "x": int(e["perm"]["x"]),
                "w": int(e["perm"]["w"]),
                "r": int(e["perm"]["r"]),
            },
        }


# ---------------------------------------------------------------------------
# Response snapshot and clocked environment
# ---------------------------------------------------------------------------


def _child(value: Any, key: str) -> Any:
    try:
        return value[key]
    except (KeyError, TypeError):
        return getattr(value, key)


def _logic_int(value: Any) -> int:
    return int(value.as_int())


@dataclass(frozen=True)
class ResponseSnapshot:
    """Immutable response snapshot of one read lane for one sampled edge.

    ``sampled_widths`` records the live readable width of every sampled field
    from this binding. Independent expected values keep the specification width
    (for example 36-bit PPN); the snapshot never narrows the spec requirement.
    """

    lane: int
    tick: int
    hit: int
    ppn_0: int
    pbmt_0: int
    g_pbmt_0: int
    s2xlate_0: int
    perm_0: Mapping[str, int]
    g_perm_0: Mapping[str, int]
    multi_hit: int
    sampled_widths: Mapping[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "lane": self.lane,
            "tick": self.tick,
            "hit": self.hit,
            "ppn_0": self.ppn_0,
            "pbmt_0": self.pbmt_0,
            "g_pbmt_0": self.g_pbmt_0,
            "s2xlate_0": self.s2xlate_0,
            "perm_0": dict(self.perm_0),
            "g_perm_0": dict(self.g_perm_0),
            "multi_hit": self.multi_hit,
            "sampled_widths": dict(self.sampled_widths),
        }


@dataclass
class CycleResult:
    """One sampled rising edge: which lanes were requested and what was seen."""

    tick: int
    requested: frozenset[int]
    responses: dict[int, ResponseSnapshot]
    observed: dict[int, ResponseSnapshot]
    multi_hit: int
    csr: Mapping[str, Any]

    @property
    def accepted(self) -> frozenset[int]:
        """Lanes whose request was sampled (accepted) on this rising edge."""
        return self.requested

    def response(self, lane: int) -> ResponseSnapshot:
        if lane not in self.requested:
            raise KeyError(
                f"lane {lane} was not requested on tick {self.tick}; "
                "bubble outputs are not valid responses"
            )
        return self.responses[lane]

    def raw_lane(self, lane: int) -> ResponseSnapshot:
        return self.observed[lane]


class TlbStorageDriver(Driver):
    """Single-owner driver for the synchronous cycle of TlbStorageWrapper_2.

    The write port, both read ports, sfence, csr and reset are sampled on the
    same rising edge and have no ready handshake. The standard single-channel
    templates cannot drive an atomic multi-channel cycle, so this driver owns
    the input Bundles, validates every full payload, applies it in the
    falling-edge drive window, and releases the cycle to the monitor.
    """

    def __init__(self, ports: TlbStoragePorts):
        self.ports = ports

    async def send(self, request: Mapping[str, Any]):
        """Send one cycle request through the same atomic input driver path."""
        if not isinstance(request, Mapping):
            raise ValueError("driver send expects a cycle mapping")
        self.drive(
            control_payload=request.get("control", {"reset": 0}),
            sfence_payload=request.get("sfence", default_sfence_payload()),
            csr_payload=request.get("csr", default_csr_payload()),
            read0_payload=request.get("read0", default_read_payload()),
            read1_payload=request.get("read1", default_read_payload()),
            write_payload=request.get("write", default_write_payload()),
        )
        return request

    def close(self) -> None:
        return None

    def drive(
        self,
        *,
        control_payload: Mapping[str, Any],
        sfence_payload: Mapping[str, Any],
        csr_payload: Mapping[str, Any],
        read0_payload: Mapping[str, Any],
        read1_payload: Mapping[str, Any],
        write_payload: Mapping[str, Any],
    ) -> None:
        self.ports.control.drive(dict(control_payload))
        self.ports.sfence.drive(dict(sfence_payload))
        self.ports.csr.drive(dict(csr_payload))
        self.ports.read_req[0].drive(dict(read0_payload))
        self.ports.read_req[1].drive(dict(read1_payload))
        self.ports.write.drive(dict(write_payload))


def make_execution(backend: Any, monitor: SamplingMonitor) -> Execution:
    """Build the single Execution that owns backend advancement and monitor."""
    return ucagent_execution(backend, monitors=[monitor])


class TlbStorageEnv:
    """Clocked transaction environment for TlbStorageWrapper_2.

    The environment owns one SamplingMonitor on RisingEdge(clock), drives every
    input Bundle in the falling-edge window, returns immutable snapshots for the
    sampled rising edge, and keeps the independent logical oracle beside the
    input history. Execution is owned by the root fixture.
    """

    def __init__(self, dut: Any, *, ut_check=None, coverage=None):
        self.dut = dut
        self.ports = TlbStoragePorts(dut)
        self.ports.set_immediate_inputs()
        self._response_widths = {
            lane: {
                path: self.ports.widths[name]
                for path, name in _walk_ports(_response_schema(lane))
            }
            for lane in (0, 1)
        }
        self.clock = dut.clock
        self.driver = TlbStorageDriver(self.ports)
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=lambda event: self.ports.outputs.sample(),
            delivery="latest",
            capacity=1,
        )
        self.scoreboard = Scoreboard("TlbStorageWrapper_2")
        self.ut_check = ut_check
        self.coverage = coverage
        self.oracle = TlbStorageOracle()
        self._csr = default_csr_payload()
        self._started = False
        self._cycle_index = 0
        self._pending = 0
        self._last_result: CycleResult | None = None
        self.execution: Execution | None = None

    def attach_execution(self, execution: Any) -> None:
        self.execution = execution

    @property
    def csr_state(self) -> dict[str, Any]:
        return deepcopy(self._csr)

    @property
    def outstanding(self) -> int:
        """Accepted read requests whose response has not been consumed yet."""
        return self._pending

    def response(self, result: CycleResult, lane: int) -> ResponseSnapshot:
        """Return the response only for a lane accepted on that sampled edge."""
        return result.response(lane)

    def configure_csr(
        self,
        *,
        satp_asid: int | None = None,
        vsatp_asid: int | None = None,
        hgatp_vmid: int | None = None,
        mbmc_BME: int | None = None,
        mbmc_CMODE: int | None = None,
        priv_fenceVirt: int | None = None,
        pfRefresh_enable: int | None = None,
    ) -> dict[str, Any]:
        if satp_asid is not None:
            self._csr["satp_asid"] = int(satp_asid)
        if vsatp_asid is not None:
            self._csr["vsatp_asid"] = int(vsatp_asid)
        if hgatp_vmid is not None:
            self._csr["hgatp_vmid"] = int(hgatp_vmid)
        if mbmc_BME is not None:
            self._csr["mbmc"]["BME"] = int(bool(mbmc_BME))
        if mbmc_CMODE is not None:
            self._csr["mbmc"]["CMODE"] = int(bool(mbmc_CMODE))
        if priv_fenceVirt is not None:
            self._csr["priv_fenceVirt"] = int(bool(priv_fenceVirt))
        if pfRefresh_enable is not None:
            self._csr["pfRefresh_enable"] = int(bool(pfRefresh_enable))
        return self.csr_state

    def _read_payload(self, request: Mapping[str, Any] | None) -> dict[str, Any]:
        if request is None:
            return default_read_payload()
        if not isinstance(request, Mapping):
            raise ValueError(f"read request must be a mapping, got {request!r}")
        if "bits" in request:
            unknown_top = set(request) - {"valid", "bits"}
            if unknown_top:
                raise ValueError(
                    f"unknown read request fields: {sorted(unknown_top)}"
                )
            bits = request["bits"]
            if not isinstance(bits, Mapping):
                raise ValueError(f"read bits must be a mapping, got {bits!r}")
            allowed_bits = {"vpn", "s2xlate", "fromHwPrefetch"}
            unknown_bits = set(bits) - allowed_bits
            if unknown_bits:
                raise ValueError(
                    f"unknown read bits fields: {sorted(unknown_bits)}"
                )
            missing_bits = allowed_bits - set(bits)
            if missing_bits:
                raise ValueError(
                    f"missing read bits fields: {sorted(missing_bits)}"
                )
            base = default_read_payload()
            base["valid"] = int(bool(request.get("valid", 1)))
            base["bits"].update(bits)
            return base
        allowed = {"valid", "vpn", "s2xlate", "fromHwPrefetch", "from_hw_prefetch"}
        unknown = set(request) - allowed
        if unknown:
            raise ValueError(f"unknown read request fields: {sorted(unknown)}")
        return make_read_payload(
            vpn=request.get("vpn", 0),
            s2xlate=request.get("s2xlate", 0),
            from_hw_prefetch=request.get(
                "fromHwPrefetch", request.get("from_hw_prefetch", 0)
            ),
            valid=request.get("valid", 1),
        )

    def _sfence_payload(self, request: Mapping[str, Any] | None) -> dict[str, Any]:
        if request is None:
            return default_sfence_payload()
        if "bits" in request:
            unknown_top = set(request) - {"valid", "bits"}
            if unknown_top:
                raise ValueError(f"unknown sfence fields: {sorted(unknown_top)}")
            bits = request["bits"]
            if not isinstance(bits, Mapping):
                raise ValueError(f"sfence bits must be a mapping, got {bits!r}")
            allowed_bits = {"rs1", "rs2", "addr", "id", "hv", "hg"}
            unknown_bits = set(bits) - allowed_bits
            if unknown_bits:
                raise ValueError(
                    f"unknown sfence bits fields: {sorted(unknown_bits)}"
                )
            return make_sfence_payload(
                rs1=bits.get("rs1", 0),
                rs2=bits.get("rs2", 0),
                addr=bits.get("addr", 0),
                id=bits.get("id", 0),
                hv=bits.get("hv", 0),
                hg=bits.get("hg", 0),
                valid=request.get("valid", 1),
            )
        allowed = {"valid", "rs1", "rs2", "addr", "id", "hv", "hg"}
        unknown = set(request) - allowed
        if unknown:
            raise ValueError(f"unknown sfence fields: {sorted(unknown)}")
        return make_sfence_payload(
            rs1=request.get("rs1", 0),
            rs2=request.get("rs2", 0),
            addr=request.get("addr", 0),
            id=request.get("id", 0),
            hv=request.get("hv", 0),
            hg=request.get("hg", 0),
            valid=request.get("valid", 1),
        )

    def _write_payload(self, request: Mapping[str, Any] | None) -> dict[str, Any]:
        if request is None:
            return default_write_payload()
        if not isinstance(request, Mapping):
            raise ValueError(f"write request must be a mapping, got {request!r}")
        if "data" in request:
            return deepcopy(dict(request))
        return make_write_payload(**request)

    def _drive_cycle(
        self,
        *,
        read0: Mapping[str, Any] | None,
        read1: Mapping[str, Any] | None,
        write: Mapping[str, Any] | None,
        sfence: Mapping[str, Any] | None,
        csr_override: Mapping[str, Any] | None,
        reset_level: int,
    ) -> dict[str, Any]:
        read0_payload = self._read_payload(read0)
        read1_payload = self._read_payload(read1)
        write_payload = self._write_payload(write)
        sfence_payload = self._sfence_payload(sfence)
        csr_payload = deepcopy(self._csr)
        if csr_override:
            for key in ("satp_asid", "vsatp_asid", "hgatp_vmid",
                        "priv_fenceVirt", "pfRefresh_enable"):
                if key in csr_override:
                    csr_payload[key] = int(csr_override[key])
            if "mbmc" in csr_override:
                csr_payload["mbmc"].update(csr_override["mbmc"])
            for nested in ("BME", "CMODE"):
                key = f"mbmc_{nested}"
                if key in csr_override:
                    csr_payload["mbmc"][nested] = int(bool(csr_override[key]))

        if reset_level:
            if write_payload["valid"] or read0_payload["valid"] or read1_payload["valid"]:
                raise ValueError("do not drive transactions while reset is asserted")
            if sfence_payload["valid"]:
                raise ValueError("do not drive sfence while reset is asserted")
        if write_payload["valid"] and sfence_payload["valid"]:
            raise ValueError("write and sfence in the same cycle are out of contract")

        control_payload = {"reset": int(bool(reset_level))}
        _check_payload(control_payload, self.ports.schemas["control"],
                       self.ports.widths, label="control")
        _check_payload(sfence_payload, self.ports.schemas["sfence"],
                       self.ports.widths, label="sfence")
        _check_payload(csr_payload, self.ports.schemas["csr"],
                       self.ports.widths, label="csr")
        _check_payload(read0_payload, self.ports.schemas["read_req_0"],
                       self.ports.widths, label="read_req_0")
        _check_payload(read1_payload, self.ports.schemas["read_req_1"],
                       self.ports.widths, label="read_req_1")
        _check_payload(write_payload, self.ports.schemas["write"],
                       self.ports.widths, label="write")

        self.driver.drive(
            control_payload=control_payload,
            sfence_payload=sfence_payload,
            csr_payload=csr_payload,
            read0_payload=read0_payload,
            read1_payload=read1_payload,
            write_payload=write_payload,
        )
        return {
            "read0": read0_payload,
            "read1": read1_payload,
            "write": write_payload,
            "sfence": sfence_payload,
            "csr": deepcopy(csr_payload),
        }

    def _extract_response(self, snapshot: BundleValue, lane: int, tick: int,
                          multi_hit: int) -> ResponseSnapshot:
        node = _child(snapshot, f"r_resp_{lane}")
        perm = _child(node, "perm_0")
        g_perm = _child(node, "g_perm_0")
        return ResponseSnapshot(
            lane=lane,
            tick=tick,
            hit=_logic_int(_child(node, "hit")),
            ppn_0=_logic_int(_child(node, "ppn_0")),
            pbmt_0=_logic_int(_child(node, "pbmt_0")),
            g_pbmt_0=_logic_int(_child(node, "g_pbmt_0")),
            s2xlate_0=_logic_int(_child(node, "s2xlate_0")),
            perm_0={bit: _logic_int(_child(perm, bit)) for bit in _PERM_BITS},
            g_perm_0={
                bit: _logic_int(_child(g_perm, bit)) for bit in _G_PERM_BITS
            },
            multi_hit=multi_hit,
            sampled_widths=dict(self._response_widths[lane]),
        )

    async def _cycle(
        self,
        *,
        read0: Mapping[str, Any] | None = None,
        read1: Mapping[str, Any] | None = None,
        write: Mapping[str, Any] | None = None,
        sfence: Mapping[str, Any] | None = None,
        csr_override: Mapping[str, Any] | None = None,
        reset_level: int = 0,
        apply_oracle: bool = True,
    ) -> CycleResult:
        if self._started:
            await FallingEdge(self.clock)
        else:
            self._started = True
        actions = self._drive_cycle(
            read0=read0,
            read1=read1,
            write=write,
            sfence=sfence,
            csr_override=csr_override,
            reset_level=reset_level,
        )
        requested = frozenset(
            lane
            for lane, payload in ((0, actions["read0"]), (1, actions["read1"]))
            if payload["valid"]
        )
        self._pending += len(requested)
        event = await RisingEdge(self.clock)
        tick = int(getattr(event, "tick", self._cycle_index))
        self._cycle_index += 1
        snapshot = self.ports.outputs.sample()
        multi_hit = _logic_int(_child(snapshot, "multi_hit"))
        observed = {
            lane: self._extract_response(snapshot, lane, tick, multi_hit)
            for lane in (0, 1)
        }
        responses = {lane: observed[lane] for lane in requested}
        result = CycleResult(
            tick=tick,
            requested=requested,
            responses=responses,
            observed=observed,
            multi_hit=multi_hit,
            csr=deepcopy(actions["csr"]),
        )
        self._pending -= len(requested)

        # Update independent input history on the sampled edge.
        if apply_oracle:
            if reset_level:
                self.oracle.reset()
            else:
                if actions["write"]["valid"]:
                    self.oracle.apply_write(actions["write"])
                if actions["sfence"]["valid"]:
                    self.oracle.apply_sfence(actions["sfence"])
        self._last_result = result
        return result

    async def reset(self) -> CycleResult:
        """Apply two sampled reset cycles, release reset and settle one edge."""
        self.oracle.reset()
        result = None
        for _ in range(2):
            result = await self._cycle(reset_level=1)
        result = await self._cycle(reset_level=0)
        return result

    async def cycle(
        self,
        *,
        read0: Mapping[str, Any] | None = None,
        read1: Mapping[str, Any] | None = None,
        write: Mapping[str, Any] | None = None,
        sfence: Mapping[str, Any] | None = None,
        csr: Mapping[str, Any] | None = None,
    ) -> CycleResult:
        """Drive selected channels for one sampled edge and return snapshots."""
        return await self._cycle(
            read0=read0,
            read1=read1,
            write=write,
            sfence=sfence,
            csr_override=csr,
        )

    async def stimulus_cycle(
        self,
        *,
        read0: Mapping[str, Any] | None = None,
        read1: Mapping[str, Any] | None = None,
        write: Mapping[str, Any] | None = None,
        sfence: Mapping[str, Any] | None = None,
        csr: Mapping[str, Any] | None = None,
    ) -> CycleResult:
        """Drive trial stimulus without updating the confirmed-domain oracle."""
        return await self._cycle(
            read0=read0,
            read1=read1,
            write=write,
            sfence=sfence,
            csr_override=csr,
            apply_oracle=False,
        )

    async def idle(self, cycles: int = 1) -> CycleResult | None:
        result = None
        for _ in range(int(cycles)):
            result = await self._cycle()
        return result

    async def write(
        self,
        *,
        s1: Mapping[str, Any] | None = None,
        s2: Mapping[str, Any] | None = None,
        s2xlate: int = 0,
        from_hw_prefetch: int = 0,
        pf_clear: int = 0,
    ) -> CycleResult:
        payload = make_write_payload(
            s1=s1,
            s2=s2,
            s2xlate=s2xlate,
            from_hw_prefetch=from_hw_prefetch,
            pf_clear=pf_clear,
        )
        return await self._cycle(write=payload)

    async def read(
        self,
        lane: int = 0,
        *,
        vpn: int = 0,
        s2xlate: int = 0,
        from_hw_prefetch: int = 0,
    ) -> ResponseSnapshot:
        if lane not in (0, 1):
            raise ValueError(f"lane must be 0 or 1, got {lane}")
        request = {
            "vpn": vpn,
            "s2xlate": s2xlate,
            "fromHwPrefetch": from_hw_prefetch,
        }
        kwargs = {"read0": request} if lane == 0 else {"read1": request}
        result = await self._cycle(**kwargs)
        return result.response(lane)

    async def read_pair(
        self,
        request0: Mapping[str, Any] | None = None,
        request1: Mapping[str, Any] | None = None,
    ) -> CycleResult:
        return await self._cycle(read0=request0, read1=request1)

    async def sfence(
        self,
        *,
        rs1: int = 1,
        rs2: int = 1,
        addr: int = 0,
        id: int = 0,
        hv: int = 0,
        hg: int = 0,
        read0: Mapping[str, Any] | None = None,
        read1: Mapping[str, Any] | None = None,
    ) -> CycleResult:
        payload = make_sfence_payload(
            rs1=rs1, rs2=rs2, addr=addr, id=id, hv=hv, hg=hg
        )
        return await self._cycle(sfence=payload, read0=read0, read1=read1)

    def predict(self, *, vpn: int, csr: Mapping[str, Any] | None = None,
                s2xlate: int = 0, from_hw_prefetch: int = 0) -> dict[str, Any]:
        return self.oracle.predict_read(
            vpn=vpn,
            csr=self._csr if csr is None else csr,
            s2xlate=s2xlate,
            from_hw_prefetch=from_hw_prefetch,
        )

    def check(self, cell_id: str, *, expected: Any, actual: Any) -> None:
        """Run the matrix-associated comparison through the ut_check fixture."""
        if self.ut_check is not None:
            self.ut_check(cell_id, expected=expected, actual=actual)
            return
        self.scoreboard.check(expected=expected, actual=actual)

    async def finish(self) -> None:
        if self._pending:
            raise RuntimeError(f"{self._pending} read responses are still outstanding")
        if self.coverage is not None:
            self.coverage.report()
