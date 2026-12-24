"""Toffee Bundle port mapping and single-owner claims for RedirectGenerator.

This module binds the actual exported ports of this round's BuildToffeeDUT
package (dut.RedirectGenerator). It is the single place that translates the
physical pin names into logical channel bundles. Tests and drivers must go
through these bundles instead of poking dut.io_* attributes directly.

Contract enforced here (see docs/spec/verification/package-layout.md and
Guide_Doc/ut-environment.md):

* every expected port must exist on the real DUT (missing field -> error);
* the port direction must match the producer/consumer role (wrong direction ->
  error);
* the bit width must match the exported width (mismatch -> error, no truncation);
* each physical port has exactly one owner bundle (duplicate claim -> error);
* a drive must provide a complete field mapping; toffee.Bundle.drive raises
  on missing/extra keys, so partial payloads are never silently zero-filled.

The DUT has no ready/ack handshake: the EXU redirect, load-replay and ROB flush
channels are single-cycle inputs, and stage2Redirect is the one-cycle registered
observable output.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import Dict, Iterable, Mapping, Tuple

from toffee import Bundle, Field
from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('redirect_generator')

__all__ = [
    "PortSpec",
    "PortMappingError",
    "MissingPortError",
    "UnexpectedPortError",
    "DirectionMismatchError",
    "WidthMismatchError",
    "DuplicatePortClaimError",
    "IncompleteOwnershipError",
    "PortOwnership",
    "CLOCK_RESET_PORTS",
    "EXU_REDIRECT_PORTS",
    "LOAD_REPLAY_PORTS",
    "ROB_FLUSH_PORTS",
    "STAGE2_REDIRECT_PORTS",
    "ALL_INPUT_PORTS",
    "ALL_OUTPUT_PORTS",
    "ALL_PORTS",
    "PORT_OWNERS",
    "PortBundles",
    "bind_redirect_bundles",
    "assert_exported_port_set",
    "physical_port_names",
]

IN = "in"
OUT = "out"

_DIR_MAP = {
    str(xsp.XData.In): IN,
    str(xsp.XData.Out): OUT,
}


class PortMappingError(RuntimeError):
    """Base class for bundle/ownership contract violations."""


class MissingPortError(PortMappingError):
    """An expected physical port is absent from the real DUT."""


class UnexpectedPortError(PortMappingError):
    """The DUT exports a port that this contract did not declare."""


class DirectionMismatchError(PortMappingError):
    """A physical port direction does not match its declared role."""


class WidthMismatchError(PortMappingError):
    """A physical port width does not match the declared logical width."""


class DuplicatePortClaimError(PortMappingError):
    """The same physical port was claimed by more than one owner."""


class IncompleteOwnershipError(PortMappingError):
    """The ownership table does not cover every exported port exactly once."""


@dataclass(frozen=True)
class PortSpec:
    """A physical port owned by exactly one bundle.

    name is the DUT wrapper attribute (io_oldestExuRedirect_valid ...).
    width is the logical bit width taken from the RTL declaration; scalar
    ports are 1 bit even though XData.mWidth reports 0 for scalars.
    """

    name: str
    width: int
    direction: str


def _specs(direction: str, table: Mapping[str, int]) -> Tuple[PortSpec, ...]:
    return tuple(PortSpec(name, width, direction) for name, width in table.items())


# --- Actual exported port tables (RTL RedirectGenerator.sv lines 46-128) -----

CLOCK_RESET_PORTS: Tuple[PortSpec, ...] = _specs(
    IN,
    {
        "clock": 1,
        "reset": 1,
    },
)

EXU_REDIRECT_PORTS: Tuple[PortSpec, ...] = _specs(
    IN,
    {
        "io_oldestExuRedirect_valid": 1,
        "io_oldestExuRedirect_bits_ftqIdx_flag": 1,
        "io_oldestExuRedirect_bits_ftqIdx_value": 6,
        "io_oldestExuRedirect_bits_canTrain": 1,
        "io_oldestExuRedirect_bits_pc": 51,
        "io_oldestExuRedirect_bits_taken": 1,
        "io_oldestExuRedirect_bits_ftqOffset": 5,
        "io_oldestExuRedirect_bits_isRVC": 1,
        "io_oldestExuRedirect_bits_attribute_branchType": 2,
        "io_oldestExuRedirect_bits_attribute_rasAction": 2,
        "io_oldestExuRedirect_bits_target": 51,
        "io_oldestExuRedirect_bits_level": 1,
        "io_oldestExuRedirect_bits_backendIGPF": 1,
        "io_oldestExuRedirect_bits_backendIPF": 1,
        "io_oldestExuRedirect_bits_backendIAF": 1,
        "io_oldestExuRedirect_bits_robIdx_flag": 1,
        "io_oldestExuRedirect_bits_robIdx_value": 8,
        "io_oldestExuRedirect_bits_robIdx_isFormer": 1,
        "io_oldestExuRedirect_bits_interrupt": 1,
        "io_oldestExuRedirect_bits_isMisPred": 1,
        "io_oldestExuRedirect_bits_fullTarget": 64,
        "io_oldestExuRedirect_bits_satpFlush": 1,
        "io_oldestExuRedirect_bits_stFtqIdx_flag": 1,
        "io_oldestExuRedirect_bits_stFtqIdx_value": 6,
        "io_oldestExuRedirect_bits_stFtqOffset": 5,
        "io_oldestExuRedirect_bits_stIsRVC": 1,
        "io_oldestExuRedirect_bits_debugIsCtrl": 1,
    },
)

LOAD_REPLAY_PORTS: Tuple[PortSpec, ...] = _specs(
    IN,
    {
        "io_loadReplay_valid": 1,
        "io_loadReplay_bits_ftqIdx_flag": 1,
        "io_loadReplay_bits_ftqIdx_value": 6,
        "io_loadReplay_bits_pc": 51,
        "io_loadReplay_bits_ftqOffset": 5,
        "io_loadReplay_bits_isRVC": 1,
        "io_loadReplay_bits_target": 51,
        "io_loadReplay_bits_level": 1,
        "io_loadReplay_bits_robIdx_flag": 1,
        "io_loadReplay_bits_robIdx_value": 8,
        "io_loadReplay_bits_robIdx_isFormer": 1,
        "io_loadReplay_bits_stFtqIdx_flag": 1,
        "io_loadReplay_bits_stFtqIdx_value": 6,
        "io_loadReplay_bits_stFtqOffset": 5,
        "io_loadReplay_bits_stIsRVC": 1,
    },
)

ROB_FLUSH_PORTS: Tuple[PortSpec, ...] = _specs(
    IN,
    {
        "io_robFlush_valid": 1,
        "io_robFlush_bits_level": 1,
        "io_robFlush_bits_robIdx_flag": 1,
        "io_robFlush_bits_robIdx_value": 8,
        "io_robFlush_bits_robIdx_isFormer": 1,
    },
)

STAGE2_REDIRECT_PORTS: Tuple[PortSpec, ...] = _specs(
    OUT,
    {
        "io_stage2Redirect_valid": 1,
        "io_stage2Redirect_bits_ftqIdx_flag": 1,
        "io_stage2Redirect_bits_ftqIdx_value": 6,
        "io_stage2Redirect_bits_canTrain": 1,
        "io_stage2Redirect_bits_pc": 51,
        "io_stage2Redirect_bits_taken": 1,
        "io_stage2Redirect_bits_ftqOffset": 5,
        "io_stage2Redirect_bits_isRVC": 1,
        "io_stage2Redirect_bits_attribute_branchType": 2,
        "io_stage2Redirect_bits_attribute_rasAction": 2,
        "io_stage2Redirect_bits_target": 51,
        "io_stage2Redirect_bits_level": 1,
        "io_stage2Redirect_bits_backendIGPF": 1,
        "io_stage2Redirect_bits_backendIPF": 1,
        "io_stage2Redirect_bits_backendIAF": 1,
        "io_stage2Redirect_bits_robIdx_flag": 1,
        "io_stage2Redirect_bits_robIdx_value": 8,
        "io_stage2Redirect_bits_robIdx_isFormer": 1,
        "io_stage2Redirect_bits_interrupt": 1,
        "io_stage2Redirect_bits_isMisPred": 1,
        "io_stage2Redirect_bits_isFromLoad": 1,
        "io_stage2Redirect_bits_fullTarget": 64,
        "io_stage2Redirect_bits_satpFlush": 1,
        "io_stage2Redirect_bits_stFtqIdx_flag": 1,
        "io_stage2Redirect_bits_stFtqIdx_value": 6,
        "io_stage2Redirect_bits_stFtqOffset": 5,
        "io_stage2Redirect_bits_stIsRVC": 1,
        "io_stage2Redirect_bits_debugIsCtrl": 1,
        "io_stage2Redirect_bits_debugIsMemVio": 1,
    },
)

ALL_INPUT_PORTS: Tuple[PortSpec, ...] = (
    CLOCK_RESET_PORTS + EXU_REDIRECT_PORTS + LOAD_REPLAY_PORTS + ROB_FLUSH_PORTS
)
ALL_OUTPUT_PORTS: Tuple[PortSpec, ...] = STAGE2_REDIRECT_PORTS
ALL_PORTS: Tuple[PortSpec, ...] = ALL_INPUT_PORTS + ALL_OUTPUT_PORTS

# Owner name -> declared ports. Every physical port belongs to exactly one owner.
PORT_OWNERS: Dict[str, Tuple[PortSpec, ...]] = {
    "execution.clock_reset": CLOCK_RESET_PORTS,
    "exu_redirect_source": EXU_REDIRECT_PORTS,
    "load_replay_source": LOAD_REPLAY_PORTS,
    "rob_flush_source": ROB_FLUSH_PORTS,
    "stage2_redirect_sink": STAGE2_REDIRECT_PORTS,
}


def physical_port_names(specs: Iterable[PortSpec]) -> Tuple[str, ...]:
    return tuple(spec.name for spec in specs)


def _logical_width(node: object) -> int:
    """Return the logical bit width of an XData scalar (1-bit reports mWidth=0)."""
    raw = int(getattr(node, "mWidth", 0))
    return raw if raw > 1 else 1


def _node_direction(node: object) -> str:
    raw = str(getattr(node, "mIOType", ""))
    try:
        return _DIR_MAP[raw]
    except KeyError as error:  # pragma: no cover - malformed generated package
        raise PortMappingError(f"unknown port direction {raw!r}") from error


def _dut_xdata_names(dut: object) -> Tuple[str, ...]:
    names = []
    for attr in dir(dut):
        if attr.startswith("_"):
            continue
        try:
            node = getattr(dut, attr)
        except Exception:  # pragma: no cover - generated wrapper edge
            continue
        if type(node).__name__ == "XData":
            names.append(attr)
    return tuple(names)


def assert_exported_port_set(dut: object) -> None:
    """Fail if the real DUT's XData pins differ from the declared contract."""
    actual = set(_dut_xdata_names(dut))
    expected = set(physical_port_names(ALL_PORTS))
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    if missing:
        raise MissingPortError(
            "RedirectGenerator DUT is missing declared ports: " + ", ".join(missing)
        )
    if unexpected:
        raise UnexpectedPortError(
            "RedirectGenerator DUT exports undeclared ports (extend the contract "
            "deliberately, do not ignore): " + ", ".join(unexpected)
        )


class PortOwnership:
    """Single-owner claim table over the actual physical ports."""

    def __init__(self, expected: Iterable[PortSpec] = ALL_PORTS) -> None:
        self._expected = {spec.name: spec for spec in expected}
        self._owners: Dict[str, str] = {}

    def claim(self, owner: str, specs: Iterable[PortSpec]) -> None:
        for spec in specs:
            if spec.name in self._owners:
                raise DuplicatePortClaimError(
                    f"port {spec.name!r} already claimed by "
                    f"{self._owners[spec.name]!r}, cannot also claim for {owner!r}"
                )
            self._owners[spec.name] = owner

    def owner_of(self, port: str) -> str:
        try:
            return self._owners[port]
        except KeyError as error:
            raise IncompleteOwnershipError(f"port {port!r} has no owner") from error

    def verify_complete(self) -> None:
        missing = sorted(set(self._expected) - set(self._owners))
        unexpected = sorted(set(self._owners) - set(self._expected))
        if missing:
            raise IncompleteOwnershipError(
                "unclaimed physical ports: " + ", ".join(missing)
            )
        if unexpected:
            raise IncompleteOwnershipError(
                "claims for unknown ports: " + ", ".join(unexpected)
            )


def _check_port(dut: object, spec: PortSpec) -> None:
    if not hasattr(dut, spec.name):
        raise MissingPortError(f"missing physical port {spec.name!r}")
    node = getattr(dut, spec.name)
    actual_dir = _node_direction(node)
    if actual_dir != spec.direction:
        raise DirectionMismatchError(
            f"port {spec.name!r} declared {spec.direction} but DUT exports {actual_dir}"
        )
    actual_width = _logical_width(node)
    if actual_width != spec.width:
        raise WidthMismatchError(
            f"port {spec.name!r} declared width {spec.width} but DUT exports "
            f"{actual_width}; do not truncate or zero-extend silently"
        )


def _bind_owner(dut: object, owner: str, specs: Tuple[PortSpec, ...]) -> Bundle:
    for spec in specs:
        _check_port(dut, spec)
    schema = {spec.name: Field(spec.name, width=spec.width) for spec in specs}
    return Bundle.bind(dut, schema, path=f"redirect.{owner}")


@dataclass
class PortBundles:
    """All channel bundles plus the ownership table that backs them."""

    clock_reset: Bundle
    exu_redirect: Bundle
    load_replay: Bundle
    rob_flush: Bundle
    stage2_redirect: Bundle
    ownership: PortOwnership = dc_field(default_factory=PortOwnership)

    @property
    def input_bundles(self) -> Dict[str, Bundle]:
        return {
            "exu_redirect": self.exu_redirect,
            "load_replay": self.load_replay,
            "rob_flush": self.rob_flush,
        }

    @property
    def output_bundles(self) -> Dict[str, Bundle]:
        return {"stage2_redirect": self.stage2_redirect}


def bind_redirect_bundles(dut: object) -> PortBundles:
    """Validate and bind every physical port of the real DUT exactly once."""
    assert_exported_port_set(dut)
    ownership = PortOwnership()
    bundles = PortBundles(
        clock_reset=_bind_owner(dut, "execution.clock_reset", CLOCK_RESET_PORTS),
        exu_redirect=_bind_owner(dut, "exu_redirect_source", EXU_REDIRECT_PORTS),
        load_replay=_bind_owner(dut, "load_replay_source", LOAD_REPLAY_PORTS),
        rob_flush=_bind_owner(dut, "rob_flush_source", ROB_FLUSH_PORTS),
        stage2_redirect=_bind_owner(dut, "stage2_redirect_sink", STAGE2_REDIRECT_PORTS),
        ownership=ownership,
    )
    for owner, specs in PORT_OWNERS.items():
        ownership.claim(owner, specs)
    ownership.verify_complete()
    return bundles
