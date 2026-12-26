"""Toffee Bundle port mapping and ownership for the real DuplicatedTagArray DUT.

The mapping is derived from the generated native wrapper
`ut_project/dut/DuplicatedTagArray/__init__.py` and the port table in
`ut_project/docs/spec/design/DuplicatedTagArray.md` section 2.2.  Every
exported port must appear exactly once with its real direction and width;
missing fields, extra fields, width mismatches, direction mismatches,
duplicate driver claims and ownership conflicts raise explicit errors instead
of silently filling defaults.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle
from toffee.data import Field


class BundlePortError(ValueError):
    """Base error for real DUT port mapping/ownership failures."""


class MissingPortError(BundlePortError):
    """An expected real DUT port is absent from the native wrapper."""


class UnexpectedPortError(BundlePortError):
    """The native wrapper exports a port not declared by this mapping."""


class PortWidthError(BundlePortError):
    """The exported port width differs from the design contract."""


class PortDirectionError(BundlePortError):
    """The exported port direction differs from the design contract."""


class OwnershipConflictError(BundlePortError):
    """A port was claimed by an owner other than its declared owner."""


class DuplicateDriverError(OwnershipConflictError):
    """The same input port was claimed more than once."""


@dataclass(frozen=True)
class PortSpec:
    """One real exported DUT port with its contract metadata."""

    name: str
    direction: str  # "in" or "out"
    width: int
    owner: str
    channel: str


def _build_port_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = [
        PortSpec("clock", "in", 1, "execution_clock", "clock_reset"),
        PortSpec("reset", "in", 1, "reset_controller", "clock_reset"),
    ]

    # Four read request channels.  Only port 3 exports a ready signal.
    for port in range(4):
        specs.extend(
            (
                PortSpec(
                    f"io_read_{port}_valid",
                    "in",
                    1,
                    "functional_read_driver",
                    f"read_request_{port}",
                ),
                PortSpec(
                    f"io_read_{port}_bits_idx",
                    "in",
                    8,
                    "functional_read_driver",
                    f"read_request_{port}",
                ),
            )
        )
    specs.append(
        PortSpec(
            "io_read_3_ready",
            "out",
            1,
            "read_response_monitor",
            "read_response_3",
        )
    )

    # Sixteen response words: four read ports x four ways, each 43-bit codeword.
    for port in range(4):
        for way in range(4):
            specs.append(
                PortSpec(
                    f"io_resp_{port}_{way}",
                    "out",
                    43,
                    "read_response_monitor",
                    f"read_response_{port}",
                )
            )

    # Shared functional write port (no exported ready and no vaddr field).
    specs.extend(
        (
            PortSpec(
                "io_write_valid",
                "in",
                1,
                "functional_write_driver",
                "write_request",
            ),
            PortSpec(
                "io_write_bits_idx",
                "in",
                8,
                "functional_write_driver",
                "write_request",
            ),
            PortSpec(
                "io_write_bits_way_en",
                "in",
                4,
                "functional_write_driver",
                "write_request",
            ),
            PortSpec(
                "io_write_bits_tag",
                "in",
                36,
                "functional_write_driver",
                "write_request",
            ),
        )
    )

    # MBIST/DFT request and response channel.  The legal array domain is
    # 0x20..0x27; this mapping only records the exported fields, not a
    # widened or narrowed interface.
    specs.extend(
        (
            PortSpec(
                "boreChildrenBd_bore_array",
                "in",
                6,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_all",
                "in",
                1,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_req",
                "in",
                1,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_ack",
                "out",
                1,
                "mbist_response_monitor",
                "mbist_response",
            ),
            PortSpec(
                "boreChildrenBd_bore_writeen",
                "in",
                1,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_be",
                "in",
                2,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_addr",
                "in",
                9,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_indata",
                "in",
                86,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_readen",
                "in",
                1,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_addr_rd",
                "in",
                9,
                "mbist_driver",
                "mbist_request",
            ),
            PortSpec(
                "boreChildrenBd_bore_outdata",
                "out",
                86,
                "mbist_response_monitor",
                "mbist_response",
            ),
        )
    )

    # Per-SRAM-bank DFT/clock-control inputs.  Functional mode keeps these
    # at zero; they are mapped as real inputs so they are not silently
    # dropped or filled in by a default.
    dft_suffixes = (
        "ram_hold",
        "ram_bypass",
        "ram_bp_clken",
        "ram_aux_clk",
        "ram_aux_ckbp",
        "ram_mcp_hold",
        "cgen",
    )
    for bank in range(8):
        for suffix in dft_suffixes:
            name = (
                f"sigFromSrams_bore_{suffix}"
                if bank == 0
                else f"sigFromSrams_bore_{bank}_{suffix}"
            )
            specs.append(
                PortSpec(
                    name,
                    "in",
                    1,
                    "dft_tieoff_driver",
                    f"dft_bank_{bank}",
                )
            )

    return tuple(specs)


PORT_SPECS: tuple[PortSpec, ...] = _build_port_specs()
PORT_SPECS_BY_NAME: Mapping[str, PortSpec] = {
    spec.name: spec for spec in PORT_SPECS
}
EXPECTED_PORT_NAMES = frozenset(PORT_SPECS_BY_NAME)

if len(PORT_SPECS_BY_NAME) != len(PORT_SPECS):
    raise BundlePortError("duplicate port names in DuplicatedTagArray mapping")


def _actual_port_names(dut: Any) -> set[str]:
    """Return the real exported top-level port names of the native DUT."""
    xport = None
    get_xport = getattr(dut, "GetXPort", None)
    if callable(get_xport):
        xport = get_xport()
    if xport is None:
        xport = getattr(dut, "xport", None)
    if xport is not None:
        get_keys = getattr(xport, "GetKeys", None)
        if callable(get_keys):
            return {str(key) for key in get_keys()}
        names = getattr(xport, "port_list", None)
        if names is not None:
            return {str(name) for name in names}
    return {
        name
        for name in dir(dut)
        if not name.startswith("_")
        and hasattr(getattr(dut, name), "IsInIO")
        and hasattr(getattr(dut, name), "IsOutIO")
    }


def _signal_width(signal: Any) -> int:
    width_getter = getattr(signal, "W", None)
    if callable(width_getter):
        width = int(width_getter())
    else:
        width = int(getattr(signal, "width"))
    # Generated xspcomm XData uses width 0 for scalar 1-bit signals.
    return 1 if width == 0 else width


def _signal_direction(signal: Any) -> str:
    is_in = getattr(signal, "IsInIO", None)
    is_out = getattr(signal, "IsOutIO", None)
    in_value = bool(is_in()) if callable(is_in) else False
    out_value = bool(is_out()) if callable(is_out) else False
    if in_value and not out_value:
        return "in"
    if out_value and not in_value:
        return "out"
    raise PortDirectionError(
        "DUT port direction is neither uniquely input nor uniquely output"
    )


def validate_dut_ports(dut: Any) -> Mapping[str, Any]:
    """Validate every exported DUT port against the declared port table.

    Missing/extra fields, width mismatches and direction mismatches all raise
    a specific BundlePortError.  No field is silently zero-filled or added.
    """
    actual_names = _actual_port_names(dut)
    missing = sorted(EXPECTED_PORT_NAMES - actual_names)
    if missing:
        raise MissingPortError(
            "missing real DUT port(s): " + ", ".join(missing)
        )
    unexpected = sorted(actual_names - EXPECTED_PORT_NAMES)
    if unexpected:
        raise UnexpectedPortError(
            "unexpected real DUT port(s) not in design mapping: "
            + ", ".join(unexpected)
        )

    resolved: dict[str, Any] = {}
    for spec in PORT_SPECS:
        signal = getattr(dut, spec.name)
        actual_width = _signal_width(signal)
        if actual_width != spec.width:
            raise PortWidthError(
                f"port {spec.name} width mismatch: "
                f"expected={spec.width}, actual={actual_width}"
            )
        actual_direction = _signal_direction(signal)
        if actual_direction != spec.direction:
            raise PortDirectionError(
                f"port {spec.name} direction mismatch: "
                f"expected={spec.direction}, actual={actual_direction}"
            )
        resolved[spec.name] = signal
    return resolved


class PortOwnership:
    """Unique owner claims for the mapped input ports.

    Each input port has exactly one declared owner.  A driver claims its
    ports before driving them; a second claim of the same port (even by the
    same owner) is rejected, and a claim by a different owner is an
    ownership conflict.  Output ports are monitor-owned and cannot be
    claimed as driver-owned inputs.
    """

    def __init__(self) -> None:
        self._claimed: dict[str, str] = {}

    @property
    def claimed(self) -> Mapping[str, str]:
        return dict(self._claimed)

    def claim(self, owner: str, names: Iterable[str]) -> None:
        claimed_names = tuple(names)
        if not claimed_names:
            raise BundlePortError(
                f"owner {owner!r} must claim at least one input port"
            )
        seen_in_batch: set[str] = set()
        for name in claimed_names:
            if name not in PORT_SPECS_BY_NAME:
                raise MissingPortError(
                    f"cannot claim unknown port {name!r} for owner {owner!r}"
                )
            if name in seen_in_batch:
                raise DuplicateDriverError(
                    f"duplicate claim of port {name} within {owner} batch"
                )
            seen_in_batch.add(name)
            spec = PORT_SPECS_BY_NAME[name]
            if spec.direction != "in":
                raise PortDirectionError(
                    f"owner {owner!r} cannot drive output port {name}"
                )
            if spec.owner != owner:
                raise OwnershipConflictError(
                    f"port {name} is declared to owner {spec.owner!r}, "
                    f"not {owner!r}"
                )
            existing = self._claimed.get(name)
            if existing is not None:
                raise DuplicateDriverError(
                    f"duplicate driver claim for port {name}: "
                    f"already claimed by {existing!r}, then {owner!r}"
                )
            self._claimed[name] = owner

    def claim_owner(self, owner: str) -> None:
        """Claim every input port declared to the given owner."""
        names = [
            spec.name
            for spec in PORT_SPECS
            if spec.owner == owner and spec.direction == "in"
        ]
        if not names:
            raise BundlePortError(f"no input ports declared for owner {owner!r}")
        self.claim(owner, names)

    def missing_inputs(self) -> tuple[str, ...]:
        return tuple(
            spec.name
            for spec in PORT_SPECS
            if spec.direction == "in" and spec.name not in self._claimed
        )

    def validate_complete(self) -> None:
        missing = self.missing_inputs()
        if missing:
            raise MissingPortError(
                "input port(s) have no unique driver claim: "
                + ", ".join(missing)
            )


class DuplicatedTagArrayBundle(Bundle):
    """Bound Toffee Bundle for all real DuplicatedTagArray ports."""

    def __init__(
        self,
        fields: Any = None,
        /,
        *,
        path: str = "dut",
        **named_fields: Any,
    ) -> None:
        super().__init__(fields, path=path, **named_fields)
        self.ownership = PortOwnership()

    @classmethod
    def from_dut(cls, dut: Any) -> "DuplicatedTagArrayBundle":
        validate_dut_ports(dut)
        schema = {
            spec.name: Field(spec.name, spec.width) for spec in PORT_SPECS
        }
        bundle = cls.bind(dut, schema, path="dut")
        return bundle

    # Friendly alias used by environment code and self-checks.
    bind_dut = from_dut

    def claim(self, owner: str, names: Iterable[str]) -> None:
        self.ownership.claim(owner, names)

    def claim_owner(self, owner: str) -> None:
        self.ownership.claim_owner(owner)

    def validate_ownership(self) -> None:
        self.ownership.validate_complete()


__all__ = [
    "BundlePortError",
    "DuplicateDriverError",
    "DuplicatedTagArrayBundle",
    "EXPECTED_PORT_NAMES",
    "MissingPortError",
    "OwnershipConflictError",
    "PORT_SPECS",
    "PORT_SPECS_BY_NAME",
    "PortDirectionError",
    "PortOwnership",
    "PortSpec",
    "PortWidthError",
    "UnexpectedPortError",
    "validate_dut_ports",
]
