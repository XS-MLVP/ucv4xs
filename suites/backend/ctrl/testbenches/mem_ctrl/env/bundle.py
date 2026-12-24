"""MemCtrl physical-port map, direction/width claims and unique ownership.

This module is the single source of truth for the exact pins exported by the
current native MemCtrl DUT (89 inputs, 64 outputs, 153 total).  It binds those
pins through a Toffee :class:`Bundle` and refuses to invent, silently
zero-fill, alias or double-own a port.

Rules enforced here:

* Every declared port must exist on the real DUT with the exported width and
  direction.  A missing or unknown physical port raises instead of being
  skipped or padded with zeros.
* Each physical name is declared exactly once.  Module import fails if the
  manifest contains a duplicate, so a port cannot be represented by two
  fields or claimed by two owners.
* :class:`PortOwnership` rejects unknown names, duplicate claims inside one
  claim and conflicting claims between owners.  `assert_complete()` rejects
  any exported port left unclaimed.

The exported spelling is preserved verbatim, including the intentional
`io_mdpFoldPcVecVld_*` (valid) and `io_mdpFlodPcVec_*` (address) forms.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, Iterable, Iterator, Mapping, Optional, Sequence, Tuple

from toffee import Bundle, Field


__all__ = [
    "BundleBindingError",
    "OwnershipError",
    "PortOwnership",
    "PortSpec",
    "PORT_SPECS",
    "PORT_INDEX",
    "CHANNELS",
    "MemCtrlBundle",
]


class BundleBindingError(RuntimeError):
    """A real exported port is missing, unknown, or has a wrong claim."""


class OwnershipError(RuntimeError):
    """A physical port would be unowned, double-owned or unknown."""


@dataclass(frozen=True)
class PortSpec:
    """One exported physical pin and the claim made about it."""

    name: str
    width: int
    direction: str
    channel: str

    def __post_init__(self) -> None:
        if self.direction not in ("input", "output"):
            raise ValueError(
                f"{self.name}: direction must be 'input' or 'output', "
                f"got {self.direction!r}"
            )
        if self.width <= 0:
            raise ValueError(f"{self.name}: width must be positive, got {self.width}")
        if not self.channel:
            raise ValueError(f"{self.name}: channel must not be empty")

    @property
    def is_input(self) -> bool:
        return self.direction == "input"

    @property
    def is_output(self) -> bool:
        return self.direction == "output"


# Exact export order follows dut/MemCtrl/__init__.py: all inputs first (including
# the clock/reset global pins), then all outputs.  Widths are the generated
# xspcomm widths, not re-derived from the design specification.
PORT_SPECS: Tuple[PortSpec, ...] = (
    PortSpec("clock", 1, "input", "clock_reset"),
    PortSpec("reset", 1, "input", "clock_reset"),
    PortSpec("io_sqRedirectPtr_valid", 1, "input", "sq_redirect_ptr"),
    PortSpec("io_sqRedirectPtr_bits_first_flag", 1, "input", "sq_redirect_ptr"),
    PortSpec("io_sqRedirectPtr_bits_second_flag", 1, "input", "sq_redirect_ptr"),
    PortSpec("io_sqRedirectPtr_bits_value", 6, "input", "sq_redirect_ptr"),
    PortSpec("io_csrCtrl_lvpredDisable", 1, "input", "csr_ctrl"),
    PortSpec("io_csrCtrl_noSpecLoad", 1, "input", "csr_ctrl"),
    PortSpec("io_csrCtrl_storesetWaitStore", 1, "input", "csr_ctrl"),
    PortSpec("io_csrCtrl_lvpredTimeout", 5, "input", "csr_ctrl"),
    PortSpec("io_stIn_0_valid", 1, "input", "store_input_0"),
    PortSpec("io_stIn_0_bits_sqIdx_first_flag", 1, "input", "store_input_0"),
    PortSpec("io_stIn_0_bits_sqIdx_second_flag", 1, "input", "store_input_0"),
    PortSpec("io_stIn_0_bits_sqIdx_value", 6, "input", "store_input_0"),
    PortSpec("io_stIn_0_bits_ssid", 6, "input", "store_input_0"),
    PortSpec("io_stIn_0_bits_storeSetHit", 1, "input", "store_input_0"),
    PortSpec("io_stIn_1_valid", 1, "input", "store_input_1"),
    PortSpec("io_stIn_1_bits_sqIdx_first_flag", 1, "input", "store_input_1"),
    PortSpec("io_stIn_1_bits_sqIdx_second_flag", 1, "input", "store_input_1"),
    PortSpec("io_stIn_1_bits_sqIdx_value", 6, "input", "store_input_1"),
    PortSpec("io_stIn_1_bits_ssid", 6, "input", "store_input_1"),
    PortSpec("io_stIn_1_bits_storeSetHit", 1, "input", "store_input_1"),
    PortSpec("io_memPredUpdate_valid", 1, "input", "mem_pred_update"),
    PortSpec("io_memPredUpdate_ldpc", 10, "input", "mem_pred_update"),
    PortSpec("io_memPredUpdate_stpc", 10, "input", "mem_pred_update"),
    PortSpec("io_mdpFoldPcVecVld_0", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_1", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_2", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_3", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_4", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_5", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_6", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFoldPcVecVld_7", 1, "input", "mdp_fold_valid"),
    PortSpec("io_mdpFlodPcVec_0", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_1", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_2", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_3", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_4", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_5", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_6", 10, "input", "mdp_fold_addr"),
    PortSpec("io_mdpFlodPcVec_7", 10, "input", "mdp_fold_addr"),
    PortSpec("io_dispatchLFSTio_req_0_valid", 1, "input", "dispatch_req_0"),
    PortSpec("io_dispatchLFSTio_req_0_bits_isstore", 1, "input", "dispatch_req_0"),
    PortSpec("io_dispatchLFSTio_req_0_bits_ssid", 6, "input", "dispatch_req_0"),
    PortSpec("io_dispatchLFSTio_req_0_bits_sqIdx_first_flag", 1, "input", "dispatch_req_0"),
    PortSpec("io_dispatchLFSTio_req_0_bits_sqIdx_second_flag", 1, "input", "dispatch_req_0"),
    PortSpec("io_dispatchLFSTio_req_0_bits_sqIdx_value", 6, "input", "dispatch_req_0"),
    PortSpec("io_dispatchLFSTio_req_1_valid", 1, "input", "dispatch_req_1"),
    PortSpec("io_dispatchLFSTio_req_1_bits_isstore", 1, "input", "dispatch_req_1"),
    PortSpec("io_dispatchLFSTio_req_1_bits_ssid", 6, "input", "dispatch_req_1"),
    PortSpec("io_dispatchLFSTio_req_1_bits_sqIdx_first_flag", 1, "input", "dispatch_req_1"),
    PortSpec("io_dispatchLFSTio_req_1_bits_sqIdx_second_flag", 1, "input", "dispatch_req_1"),
    PortSpec("io_dispatchLFSTio_req_1_bits_sqIdx_value", 6, "input", "dispatch_req_1"),
    PortSpec("io_dispatchLFSTio_req_2_valid", 1, "input", "dispatch_req_2"),
    PortSpec("io_dispatchLFSTio_req_2_bits_isstore", 1, "input", "dispatch_req_2"),
    PortSpec("io_dispatchLFSTio_req_2_bits_ssid", 6, "input", "dispatch_req_2"),
    PortSpec("io_dispatchLFSTio_req_2_bits_sqIdx_first_flag", 1, "input", "dispatch_req_2"),
    PortSpec("io_dispatchLFSTio_req_2_bits_sqIdx_second_flag", 1, "input", "dispatch_req_2"),
    PortSpec("io_dispatchLFSTio_req_2_bits_sqIdx_value", 6, "input", "dispatch_req_2"),
    PortSpec("io_dispatchLFSTio_req_3_valid", 1, "input", "dispatch_req_3"),
    PortSpec("io_dispatchLFSTio_req_3_bits_isstore", 1, "input", "dispatch_req_3"),
    PortSpec("io_dispatchLFSTio_req_3_bits_ssid", 6, "input", "dispatch_req_3"),
    PortSpec("io_dispatchLFSTio_req_3_bits_sqIdx_first_flag", 1, "input", "dispatch_req_3"),
    PortSpec("io_dispatchLFSTio_req_3_bits_sqIdx_second_flag", 1, "input", "dispatch_req_3"),
    PortSpec("io_dispatchLFSTio_req_3_bits_sqIdx_value", 6, "input", "dispatch_req_3"),
    PortSpec("io_dispatchLFSTio_req_4_valid", 1, "input", "dispatch_req_4"),
    PortSpec("io_dispatchLFSTio_req_4_bits_isstore", 1, "input", "dispatch_req_4"),
    PortSpec("io_dispatchLFSTio_req_4_bits_ssid", 6, "input", "dispatch_req_4"),
    PortSpec("io_dispatchLFSTio_req_4_bits_sqIdx_first_flag", 1, "input", "dispatch_req_4"),
    PortSpec("io_dispatchLFSTio_req_4_bits_sqIdx_second_flag", 1, "input", "dispatch_req_4"),
    PortSpec("io_dispatchLFSTio_req_4_bits_sqIdx_value", 6, "input", "dispatch_req_4"),
    PortSpec("io_dispatchLFSTio_req_5_valid", 1, "input", "dispatch_req_5"),
    PortSpec("io_dispatchLFSTio_req_5_bits_isstore", 1, "input", "dispatch_req_5"),
    PortSpec("io_dispatchLFSTio_req_5_bits_ssid", 6, "input", "dispatch_req_5"),
    PortSpec("io_dispatchLFSTio_req_5_bits_sqIdx_first_flag", 1, "input", "dispatch_req_5"),
    PortSpec("io_dispatchLFSTio_req_5_bits_sqIdx_second_flag", 1, "input", "dispatch_req_5"),
    PortSpec("io_dispatchLFSTio_req_5_bits_sqIdx_value", 6, "input", "dispatch_req_5"),
    PortSpec("io_dispatchLFSTio_req_6_valid", 1, "input", "dispatch_req_6"),
    PortSpec("io_dispatchLFSTio_req_6_bits_isstore", 1, "input", "dispatch_req_6"),
    PortSpec("io_dispatchLFSTio_req_6_bits_ssid", 6, "input", "dispatch_req_6"),
    PortSpec("io_dispatchLFSTio_req_6_bits_sqIdx_first_flag", 1, "input", "dispatch_req_6"),
    PortSpec("io_dispatchLFSTio_req_6_bits_sqIdx_second_flag", 1, "input", "dispatch_req_6"),
    PortSpec("io_dispatchLFSTio_req_6_bits_sqIdx_value", 6, "input", "dispatch_req_6"),
    PortSpec("io_dispatchLFSTio_req_7_valid", 1, "input", "dispatch_req_7"),
    PortSpec("io_dispatchLFSTio_req_7_bits_isstore", 1, "input", "dispatch_req_7"),
    PortSpec("io_dispatchLFSTio_req_7_bits_ssid", 6, "input", "dispatch_req_7"),
    PortSpec("io_dispatchLFSTio_req_7_bits_sqIdx_first_flag", 1, "input", "dispatch_req_7"),
    PortSpec("io_dispatchLFSTio_req_7_bits_sqIdx_second_flag", 1, "input", "dispatch_req_7"),
    PortSpec("io_dispatchLFSTio_req_7_bits_sqIdx_value", 6, "input", "dispatch_req_7"),
    PortSpec("io_dispatchLFSTio_resp_0_bits_shouldWait", 1, "output", "dispatch_resp_0"),
    PortSpec("io_dispatchLFSTio_resp_0_bits_strictShouldWait", 1, "output", "dispatch_resp_0"),
    PortSpec("io_dispatchLFSTio_resp_0_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_0"),
    PortSpec("io_dispatchLFSTio_resp_0_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_0"),
    PortSpec("io_dispatchLFSTio_resp_0_bits_sqIdx_value", 6, "output", "dispatch_resp_0"),
    PortSpec("io_dispatchLFSTio_resp_1_bits_shouldWait", 1, "output", "dispatch_resp_1"),
    PortSpec("io_dispatchLFSTio_resp_1_bits_strictShouldWait", 1, "output", "dispatch_resp_1"),
    PortSpec("io_dispatchLFSTio_resp_1_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_1"),
    PortSpec("io_dispatchLFSTio_resp_1_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_1"),
    PortSpec("io_dispatchLFSTio_resp_1_bits_sqIdx_value", 6, "output", "dispatch_resp_1"),
    PortSpec("io_dispatchLFSTio_resp_2_bits_shouldWait", 1, "output", "dispatch_resp_2"),
    PortSpec("io_dispatchLFSTio_resp_2_bits_strictShouldWait", 1, "output", "dispatch_resp_2"),
    PortSpec("io_dispatchLFSTio_resp_2_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_2"),
    PortSpec("io_dispatchLFSTio_resp_2_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_2"),
    PortSpec("io_dispatchLFSTio_resp_2_bits_sqIdx_value", 6, "output", "dispatch_resp_2"),
    PortSpec("io_dispatchLFSTio_resp_3_bits_shouldWait", 1, "output", "dispatch_resp_3"),
    PortSpec("io_dispatchLFSTio_resp_3_bits_strictShouldWait", 1, "output", "dispatch_resp_3"),
    PortSpec("io_dispatchLFSTio_resp_3_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_3"),
    PortSpec("io_dispatchLFSTio_resp_3_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_3"),
    PortSpec("io_dispatchLFSTio_resp_3_bits_sqIdx_value", 6, "output", "dispatch_resp_3"),
    PortSpec("io_dispatchLFSTio_resp_4_bits_shouldWait", 1, "output", "dispatch_resp_4"),
    PortSpec("io_dispatchLFSTio_resp_4_bits_strictShouldWait", 1, "output", "dispatch_resp_4"),
    PortSpec("io_dispatchLFSTio_resp_4_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_4"),
    PortSpec("io_dispatchLFSTio_resp_4_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_4"),
    PortSpec("io_dispatchLFSTio_resp_4_bits_sqIdx_value", 6, "output", "dispatch_resp_4"),
    PortSpec("io_dispatchLFSTio_resp_5_bits_shouldWait", 1, "output", "dispatch_resp_5"),
    PortSpec("io_dispatchLFSTio_resp_5_bits_strictShouldWait", 1, "output", "dispatch_resp_5"),
    PortSpec("io_dispatchLFSTio_resp_5_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_5"),
    PortSpec("io_dispatchLFSTio_resp_5_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_5"),
    PortSpec("io_dispatchLFSTio_resp_5_bits_sqIdx_value", 6, "output", "dispatch_resp_5"),
    PortSpec("io_dispatchLFSTio_resp_6_bits_shouldWait", 1, "output", "dispatch_resp_6"),
    PortSpec("io_dispatchLFSTio_resp_6_bits_strictShouldWait", 1, "output", "dispatch_resp_6"),
    PortSpec("io_dispatchLFSTio_resp_6_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_6"),
    PortSpec("io_dispatchLFSTio_resp_6_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_6"),
    PortSpec("io_dispatchLFSTio_resp_6_bits_sqIdx_value", 6, "output", "dispatch_resp_6"),
    PortSpec("io_dispatchLFSTio_resp_7_bits_shouldWait", 1, "output", "dispatch_resp_7"),
    PortSpec("io_dispatchLFSTio_resp_7_bits_strictShouldWait", 1, "output", "dispatch_resp_7"),
    PortSpec("io_dispatchLFSTio_resp_7_bits_sqIdx_first_flag", 1, "output", "dispatch_resp_7"),
    PortSpec("io_dispatchLFSTio_resp_7_bits_sqIdx_second_flag", 1, "output", "dispatch_resp_7"),
    PortSpec("io_dispatchLFSTio_resp_7_bits_sqIdx_value", 6, "output", "dispatch_resp_7"),
    PortSpec("io_ssit2Rename_0_valid", 1, "output", "ssit2rename_0"),
    PortSpec("io_ssit2Rename_0_ssid", 6, "output", "ssit2rename_0"),
    PortSpec("io_ssit2Rename_0_strict", 1, "output", "ssit2rename_0"),
    PortSpec("io_ssit2Rename_1_valid", 1, "output", "ssit2rename_1"),
    PortSpec("io_ssit2Rename_1_ssid", 6, "output", "ssit2rename_1"),
    PortSpec("io_ssit2Rename_1_strict", 1, "output", "ssit2rename_1"),
    PortSpec("io_ssit2Rename_2_valid", 1, "output", "ssit2rename_2"),
    PortSpec("io_ssit2Rename_2_ssid", 6, "output", "ssit2rename_2"),
    PortSpec("io_ssit2Rename_2_strict", 1, "output", "ssit2rename_2"),
    PortSpec("io_ssit2Rename_3_valid", 1, "output", "ssit2rename_3"),
    PortSpec("io_ssit2Rename_3_ssid", 6, "output", "ssit2rename_3"),
    PortSpec("io_ssit2Rename_3_strict", 1, "output", "ssit2rename_3"),
    PortSpec("io_ssit2Rename_4_valid", 1, "output", "ssit2rename_4"),
    PortSpec("io_ssit2Rename_4_ssid", 6, "output", "ssit2rename_4"),
    PortSpec("io_ssit2Rename_4_strict", 1, "output", "ssit2rename_4"),
    PortSpec("io_ssit2Rename_5_valid", 1, "output", "ssit2rename_5"),
    PortSpec("io_ssit2Rename_5_ssid", 6, "output", "ssit2rename_5"),
    PortSpec("io_ssit2Rename_5_strict", 1, "output", "ssit2rename_5"),
    PortSpec("io_ssit2Rename_6_valid", 1, "output", "ssit2rename_6"),
    PortSpec("io_ssit2Rename_6_ssid", 6, "output", "ssit2rename_6"),
    PortSpec("io_ssit2Rename_6_strict", 1, "output", "ssit2rename_6"),
    PortSpec("io_ssit2Rename_7_valid", 1, "output", "ssit2rename_7"),
    PortSpec("io_ssit2Rename_7_ssid", 6, "output", "ssit2rename_7"),
    PortSpec("io_ssit2Rename_7_strict", 1, "output", "ssit2rename_7"),
)


def _build_index(specs: Sequence[PortSpec]) -> "Mapping[str, PortSpec]":
    index: Dict[str, PortSpec] = {}
    for spec in specs:
        if spec.name in index:
            raise RuntimeError(
                f"duplicate physical port {spec.name!r} in the MemCtrl manifest; "
                "one port must have exactly one owner"
            )
        index[spec.name] = spec
    return MappingProxyType(index)


PORT_INDEX = _build_index(PORT_SPECS)


def _build_channels(
    specs: Sequence[PortSpec],
) -> "Mapping[str, Tuple[PortSpec, ...]]":
    order: list[str] = []
    groups: Dict[str, list[PortSpec]] = {}
    for spec in specs:
        if spec.channel not in groups:
            groups[spec.channel] = []
            order.append(spec.channel)
        groups[spec.channel].append(spec)
    return MappingProxyType({name: tuple(groups[name]) for name in order})


CHANNELS = _build_channels(PORT_SPECS)


def input_specs() -> Tuple[PortSpec, ...]:
    return tuple(spec for spec in PORT_SPECS if spec.is_input)


def output_specs() -> Tuple[PortSpec, ...]:
    return tuple(spec for spec in PORT_SPECS if spec.is_output)


class PortOwnership:
    """Registry that gives every physical port exactly one claimant.

    The Bundle stage registers one claim per logical channel.  Later driver
    stages may use the same registry to claim concrete input channels; a second
    claimant for the same pin is rejected rather than silently overwriting the
    first driver.
    """

    def __init__(self, specs: Sequence[PortSpec] = PORT_SPECS) -> None:
        self._specs: "Mapping[str, PortSpec]" = _build_index(specs)
        self._owners: Dict[str, str] = {}

    def claim(self, owner: str, names: Iterable[str]) -> None:
        if not owner:
            raise OwnershipError("owner must be a non-empty name")
        claimed: list[str] = []
        seen: set[str] = set()
        for name in names:
            if name not in self._specs:
                raise OwnershipError(f"{owner}: unknown physical port {name!r}")
            if name in seen:
                raise OwnershipError(
                    f"{owner}: physical port {name!r} appears twice in one claim"
                )
            existing = self._owners.get(name)
            if existing is not None and existing != owner:
                raise OwnershipError(
                    f"physical port {name!r} already owned by {existing!r}; "
                    f"refusing conflicting claim by {owner!r}"
                )
            seen.add(name)
            claimed.append(name)
        if not claimed:
            raise OwnershipError(f"{owner}: empty claim")
        for name in claimed:
            self._owners[name] = owner

    def release(self, owner: str) -> None:
        self._owners = {
            name: holder for name, holder in self._owners.items() if holder != owner
        }

    def owner_of(self, name: str) -> Optional[str]:
        if name not in self._specs:
            raise OwnershipError(f"unknown physical port {name!r}")
        return self._owners.get(name)

    def claimed_names(self) -> Tuple[str, ...]:
        return tuple(self._owners)

    def unclaimed_names(self) -> Tuple[str, ...]:
        return tuple(name for name in self._specs if name not in self._owners)

    def assert_complete(self) -> None:
        unclaimed = self.unclaimed_names()
        if unclaimed:
            raise OwnershipError(
                "no owner for exported port(s): " + ", ".join(unclaimed)
            )

    def __len__(self) -> int:
        return len(self._owners)


def _iter_xdata_pins(root: object) -> Iterator[Tuple[str, object]]:
    """Yield the real pin attributes of the exported DUT wrapper.

    The generated wrapper stores one XData per pin plus a few non-pin helpers
    (xclock, xport, xcfg, ...).  Pins are recognised by the XData width and
    direction protocol so the manifest can be checked for unclaimed/unknown
    entries without embedding a second copy of every name.
    """

    for name, value in vars(root).items():
        if name.startswith("_"):
            continue
        width = getattr(value, "W", None)
        is_in = getattr(value, "IsInIO", None)
        is_out = getattr(value, "IsOutIO", None)
        if callable(width) and callable(is_in) and callable(is_out):
            yield name, value


def _check_port(name: str, port: object, spec: PortSpec) -> None:
    width = getattr(port, "W", None)
    if not callable(width):
        raise BundleBindingError(f"{name}: bound object has no callable W()")
    actual_width = int(width())
    # The generated wrapper encodes one-bit XData as XData(0); W() reports 0
    # for that single-bit leaf while multi-bit leaves report their bit count.
    if actual_width == 0:
        actual_width = 1
    if actual_width != spec.width:
        raise BundleBindingError(
            f"{name}: declared width {spec.width}, exported width {actual_width}"
        )

    is_in = bool(port.IsInIO())
    is_out = bool(port.IsOutIO())
    if is_in == is_out:
        raise BundleBindingError(
            f"{name}: direction is ambiguous (IsInIO={is_in}, IsOutIO={is_out})"
        )
    actual_direction = "input" if is_in else "output"
    if actual_direction != spec.direction:
        raise BundleBindingError(
            f"{name}: declared direction {spec.direction!r}, "
            f"exported direction {actual_direction!r}"
        )


def validate_export(root: object) -> "Mapping[str, object]":
    """Validate every declared port against the real DUT and return the pins."""

    pins = dict(_iter_xdata_pins(root))
    declared = set(PORT_INDEX)
    missing = sorted(declared - set(pins))
    unknown = sorted(set(pins) - declared)
    if missing:
        raise BundleBindingError(
            "real DUT is missing declared port(s): " + ", ".join(missing)
        )
    if unknown:
        raise BundleBindingError(
            "real DUT exports unclaimed port(s): " + ", ".join(unknown)
        )
    for spec in PORT_SPECS:
        _check_port(spec.name, pins[spec.name], spec)
    return MappingProxyType(pins)


class MemCtrlBundle(Bundle):
    """Toffee Bundle whose fields are exactly the exported MemCtrl pins.

    Build through :meth:`from_dut`: it validates the live DUT first, then calls
    `Bundle.bind` with one explicit :class:`Field` per physical port.  A missing
    pin, an extra pin, a width mismatch or a direction mismatch fails
    immediately; nothing is defaulted to zero.
    """

    @classmethod
    def schema_for(cls, root: object) -> "Mapping[str, Field]":
        """Return the explicit port-name -> Field(source, width) binding schema."""

        pins = validate_export(root)
        return {
            spec.name: Field(pins[spec.name], spec.width) for spec in PORT_SPECS
        }

    @classmethod
    def from_dut(
        cls, root: object, ownership: Optional[PortOwnership] = None
    ) -> "MemCtrlBundle":
        """Validate, bind and register one claim per logical channel."""

        schema = cls.schema_for(root)
        bundle = cls.bind(root, schema)
        registry = ownership if ownership is not None else PortOwnership()
        for channel, channel_specs in CHANNELS.items():
            registry.claim(channel, (spec.name for spec in channel_specs))
        registry.assert_complete()
        return bundle

    # Explicit alias used by the environment fixture in later stages.
    build = from_dut

    def channel_names(self, channel: str) -> Tuple[str, ...]:
        try:
            return tuple(spec.name for spec in CHANNELS[channel])
        except KeyError as exc:
            raise KeyError(f"unknown MemCtrl channel {channel!r}") from exc
