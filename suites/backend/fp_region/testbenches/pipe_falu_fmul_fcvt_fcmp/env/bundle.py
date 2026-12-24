"""Channel-to-port Bundle mapping and unique ownership for the DUT.

This module owns one responsibility from the testbench layering: mapping a
logical channel (flush, issue_in, response, writeback, ...) onto the *real*
exported top-level ports of ``IssuePipeFaluFmulFcvtFcmp`` and declaring who
owns each port.  It does not drive, sample or compare the design; those live in
the driver/monitor/checker layers added later.

Design rules (see ``guide_doc/ut_environment.md`` and the package-layout skill):

* A channel is described by real port-name prefixes plus a small set of exact
  names.  Every real port must be assigned to exactly one channel: an unmapped
  port is an error, never silently dropped, and a port claimed by two channels
  is a duplicate-ownership (claim) conflict, never silently merged.
* ``drive`` channels may only contain DUT inputs; ``observe`` channels may only
  contain DUT outputs.  A direction mismatch raises instead of "working anyway".
* Binding goes through :meth:`toffee.Bundle.bind`, so a declared field that is
  missing from the DUT raises (Toffee ``resolve_path``) rather than being
  zero-filled, and a declared width that disagrees raises.
* No expected value is ever read from the DUT here; width checks that need an
  independent source use :data:`SEMANTIC_WIDTHS` from the design/verification
  spec.  The remaining per-field widths are a structural binding captured from
  the baseline native port inventory (fingerprint below) as a drift guard, not
  an independent numeric oracle.  This residual is recorded, not hidden.

Observation limits recorded in the design spec are kept visible in
:data:`OBSERVATION_LIMITS` so no later layer mistakes a physical port for an
identity/behaviour proof.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from toffee import Bundle, Field
from toffee.data import signal_width

#: Roles a channel may have.  ``drive`` ports are DUT inputs owned by the
#: testbench; ``observe`` ports are DUT outputs owned by a monitor.
DRIVE = "drive"
OBSERVE = "observe"


class BundleContractError(RuntimeError):
    """Raised when the declared channel/port contract cannot be honoured."""


@dataclass(frozen=True)
class ChannelSpec:
    """Declared ownership of one logical channel over real DUT ports."""

    name: str
    role: str
    prefixes: tuple[str, ...] = ()
    exact: tuple[str, ...] = ()
    expected_count: int | None = None
    required: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.role not in (DRIVE, OBSERVE):
            raise BundleContractError(
                f"channel {self.name!r} has unknown role {self.role!r}"
            )
        if not self.prefixes and not self.exact:
            raise BundleContractError(
                f"channel {self.name!r} declares no prefixes or exact ports"
            )

    def matches(self, port: str) -> bool:
        if port in self.exact:
            return True
        return any(port.startswith(prefix) for prefix in self.prefixes)


#: The channel contract.  Prefixes are disjoint by construction; the build
#: step re-checks disjointness so a future edit cannot silently double-own a
#: port.  ``expected_count`` freezes the baseline port count per channel so a
#: newly exported field with an already-known prefix still fails loudly instead
#: of silently joining a bundle.
CHANNELS: tuple[ChannelSpec, ...] = (
    ChannelSpec(
        "control",
        DRIVE,
        exact=("clock", "reset"),
        expected_count=2,
        required=("clock", "reset"),
    ),
    ChannelSpec(
        "flush",
        DRIVE,
        prefixes=("in_flush_",),
        expected_count=29,
        required=(
            "in_flush_valid",
            "in_flush_bits_robIdx_flag",
            "in_flush_bits_robIdx_value",
            "in_flush_bits_robIdx_isFormer",
            "in_flush_bits_level",
        ),
    ),
    ChannelSpec(
        "issue_in",
        DRIVE,
        prefixes=("in_is0Next_",),
        expected_count=47,
        required=(
            "in_is0Next_valid",
            "in_is0Next_bits_fuType",
            "in_is0Next_bits_opcode",
            "in_is0Next_bits_robIdx_flag",
            "in_is0Next_bits_robIdx_value",
            "in_is0Next_bits_robIdx_isFormer",
            "in_is0Next_bits_latency",
            "in_is0Next_bits_pdest",
            "in_is0Next_bits_frm",
            "in_is0Next_bits_psrc_0",
            "in_is0Next_bits_psrc_1",
            "in_is0Next_bits_psrc_2",
            "in_is0Next_bits_fpRen_0",
            "in_is0Next_bits_fpRen_1",
            "in_is0Next_bits_fpRen_2",
            "in_is0Next_bits_gpRen_0",
            "in_is0Next_bits_gpRen_1",
            "in_is0Next_bits_gpRen_2",
            "in_is0Next_bits_bypassDelay_0",
            "in_is0Next_bits_bypassDelay_1",
            "in_is0Next_bits_bypassDelay_2",
            "in_is0Next_bits_bypassSource_0_idx",
            "in_is0Next_bits_bypassSource_1_idx",
            "in_is0Next_bits_bypassSource_2_idx",
            "in_is0Next_bits_fmaSrc3Wait",
        ),
    ),
    ChannelSpec(
        "is0RdFail",
        DRIVE,
        exact=("in_is0RdFail",),
        expected_count=1,
        required=("in_is0RdFail",),
    ),
    ChannelSpec(
        "ldCancel",
        DRIVE,
        prefixes=("in_ldCancel_",),
        expected_count=6,
    ),
    ChannelSpec(
        "ex0RespFailLat1",
        DRIVE,
        prefixes=("in_ex0RespFailLat1_",),
        expected_count=4,
    ),
    ChannelSpec(
        "fpWbM2Vec",
        DRIVE,
        prefixes=("in_fpWbM2Vec_",),
        expected_count=35,
    ),
    ChannelSpec(
        "is1FpRdDataNext",
        DRIVE,
        prefixes=("in_is1FpRdDataNext_",),
        expected_count=3,
    ),
    ChannelSpec(
        "fpWb0Next",
        DRIVE,
        prefixes=("in_fpWb0Next_",),
        expected_count=7,
    ),
    ChannelSpec(
        "fpWb0",
        DRIVE,
        prefixes=("in_fpWb0_",),
        expected_count=7,
    ),
    ChannelSpec(
        "frm",
        DRIVE,
        exact=("in_frm",),
        expected_count=1,
        required=("in_frm",),
    ),
    ChannelSpec(
        "busyTableI2F",
        DRIVE,
        exact=("in_busyTableI2F",),
        expected_count=1,
        required=("in_busyTableI2F",),
    ),
    ChannelSpec(
        "response",
        OBSERVE,
        prefixes=(
            "out_is0Resp_",
            "out_is1Resp_",
            "out_ex0Resp_",
            "out_ex1Resp_",
        ),
        exact=("out_ex0RespFailLat1Next",),
        expected_count=21,
        required=(
            "out_is0Resp_success",
            "out_is0Resp_fail",
            "out_ex0Resp_success",
            "out_ex0Resp_fail",
            "out_ex1Resp_success",
            "out_ex0RespFailLat1Next",
        ),
    ),
    ChannelSpec(
        "fp_rd_if",
        OBSERVE,
        prefixes=("out_is0FpRdAddr_",),
        expected_count=18,
        required=(
            "out_is0FpRdAddr_0_ren",
            "out_is0FpRdAddr_0_addr",
            "out_is0FpRdAddr_0_robIdx_value",
            "out_is0FpRdAddr_0_chanelIdx",
        ),
    ),
    ChannelSpec(
        "wakeup",
        OBSERVE,
        prefixes=(
            "out_fpWbM2Wakeup_",
            "out_fpWbM4Wakeup_",
            "out_wakeupF2I_",
        ),
        exact=("out_fpWbM2WakeupIs1Lat", "out_busyTableF2I"),
        expected_count=15,
        required=(
            "out_fpWbM2Wakeup_wen",
            "out_fpWbM2Wakeup_pdest",
            "out_fpWbM4Wakeup_wen",
            "out_wakeupF2I_wen",
            "out_busyTableF2I",
        ),
    ),
    ChannelSpec(
        "ex0",
        OBSERVE,
        prefixes=("out_ex0_",),
        expected_count=34,
        required=(
            "out_ex0_valid",
            "out_ex0_bits_ctrl_fuType",
            "out_ex0_bits_ctrl_latency",
            "out_ex0_bits_ctrl_frm",
            "out_ex0_bits_data_src_0",
            "out_ex0_bits_data_src_1",
            "out_ex0_bits_data_src_2",
        ),
    ),
    ChannelSpec(
        "writeback",
        OBSERVE,
        prefixes=("out_fpWbNext_", "out_gpWbNext_", "out_robWbNext_"),
        expected_count=11,
        required=(
            "out_fpWbNext_wen",
            "out_fpWbNext_pdest",
            "out_fpWbNext_data",
            "out_gpWbNext_wen",
            "out_gpWbNext_pdest",
            "out_gpWbNext_data",
            "out_robWbNext_valid",
            "out_robWbNext_bits_robIdx_flag",
            "out_robWbNext_bits_robIdx_value",
            "out_robWbNext_bits_robIdx_isFormer",
            "out_robWbNext_bits_fflags",
        ),
    ),
)

#: Widths that come from the independent design/verification spec rather than
#: the generated port shape.  A disagreement here is a real contract failure.
SEMANTIC_WIDTHS: dict[str, int] = {
    # issue_in payload (design spec "端口、时钟、复位与责任边界核对")
    "in_is0Next_bits_fuType": 32,
    "in_is0Next_bits_opcode": 12,
    "in_is0Next_bits_robIdx_value": 8,
    "in_is0Next_bits_chanelIdx": 3,
    "in_is0Next_bits_uopIdx": 3,
    "in_is0Next_bits_psrc_0": 8,
    "in_is0Next_bits_psrc_1": 8,
    "in_is0Next_bits_psrc_2": 8,
    "in_is0Next_bits_bypassDelay_0": 2,
    "in_is0Next_bits_bypassDelay_1": 2,
    "in_is0Next_bits_bypassDelay_2": 2,
    "in_is0Next_bits_bypassSource_0_idx": 4,
    "in_is0Next_bits_bypassSource_1_idx": 4,
    "in_is0Next_bits_bypassSource_2_idx": 4,
    "in_is0Next_bits_fmaSrc3Wait": 2,
    "in_is0Next_bits_pdest": 8,
    "in_is0Next_bits_latency": 3,
    "in_is0Next_bits_frm": 3,
    "in_frm": 3,
    "in_busyTableI2F": 3,
    # execution-stage ctrl (design spec "数据通路时序与写回采样")
    "out_ex0_bits_ctrl_fuType": 32,
    "out_ex0_bits_ctrl_opcode": 12,
    "out_ex0_bits_ctrl_latency": 3,
    "out_ex0_bits_ctrl_frm": 3,
    "out_ex0_bits_ctrl_pdest": 8,
    "out_ex0_bits_data_src_0": 64,
    "out_ex0_bits_data_src_1": 64,
    "out_ex0_bits_data_src_2": 64,
    # writeback (design spec O-WB-SPLIT: data 64, pdest 8, fflags 5)
    "out_fpWbNext_data": 64,
    "out_fpWbNext_pdest": 8,
    "out_gpWbNext_data": 64,
    "out_gpWbNext_pdest": 8,
    "out_robWbNext_bits_robIdx_value": 8,
    "out_robWbNext_bits_fflags": 5,
    # read address (design spec O-RDADDR: addr 8, chanelIdx 3)
    "out_is0FpRdAddr_0_addr": 8,
    "out_is0FpRdAddr_1_addr": 8,
    "out_is0FpRdAddr_2_addr": 8,
    "out_is0FpRdAddr_0_chanelIdx": 3,
    "out_is0FpRdAddr_1_chanelIdx": 3,
    "out_is0FpRdAddr_2_chanelIdx": 3,
    # wakeup busy table (design spec G-WAKEUP: 3-bit snapshot)
    "out_busyTableF2I": 3,
}

#: Suffixes that must be exactly one bit wide on any real port.  Control flags
#: are boolean by contract; this is an independent structural check, not a port
#: echo.
ONE_BIT_SUFFIXES = (
    "_valid",
    "_wen",
    "_ren",
    "_fail",
    "_success",
    "_flag",
    "_isFormer",
    "_isRVC",
    "_isLoad",
    "_isMisPred",
    "_isFromLoad",
    "_src12Rev",
    "_v0Wen",
    "_vlWen",
    "_fflagsWen",
    "_fmaSrc3LoadM4",
    "_ld1Cancel",
    "_ld2Cancel",
    "_level",
    "_taken",
    "_canTrain",
    "_interrupt",
    "_satpFlush",
    "_debugIsCtrl",
    "_debugIsMemVio",
    "RespFailLat1Next",
    "WakeupIs1Lat",
)

#: Observation gaps from the design spec that stay open; no bundle may claim to
#: prove them.  Response bits carry no robIdx/pdest (O-RESP-ID); the wakeup
#: loadDependency/isLoad outputs measure constant 0 (O-LOADDEP); writeback is
#: split across fp/gp/rob and registered on the next edge (O-WB-SPLIT/O-WBNEXT);
#: read-address gating is inferred (O-RDADDR).
OBSERVATION_LIMITS: dict[str, str] = {
    "O-RESP-ID": "response bits have no robIdx/pdest; correlate by stage/phase only",
    "O-LOADDEP": "out_fpWb*Wakeup_loadDependency_* / M4 isLoad are constant 0",
    "O-WB-SPLIT": "fp/gp data and rob fflags are separate; join by robIdx same tick",
    "O-WBNEXT": "out_*WbNext is combinational; sampled on the registering edge",
    "O-RDADDR": "source-2 ren gated by fmaSrc3Wait; upstream read protocol inferred",
}

#: SHA-256 of the baseline (name, direction, width) port inventory captured from
#: the accepted native build.  Changing it means the exported interface moved and
#: the channel/width contract must be re-reviewed, not silently re-bound.
EXPECTED_INVENTORY_SHA256 = (
    "bfefab81107caf32958be629255afe86567f5bce26a2c1152c18581336976f94"
)

#: Total real ports (inputs + outputs incl. clock/reset) in the baseline build.
EXPECTED_PORT_COUNT = 242


class Ownership:
    """Unique owner (channel) per real port; duplicate claims raise."""

    def __init__(self) -> None:
        self._owner: dict[str, str] = {}

    def claim(self, channel: str, port: str) -> None:
        existing = self._owner.get(port)
        if existing is not None:
            raise BundleContractError(
                f"claim conflict: port {port!r} already owned by "
                f"{existing!r}, cannot re-claim for {channel!r}"
            )
        self._owner[port] = channel

    def owner(self, port: str) -> str | None:
        return self._owner.get(port)

    def owners(self) -> dict[str, str]:
        return dict(self._owner)


def snapshot_ports(dut) -> dict[str, tuple[str, int]]:
    """Return ``{port: (direction, width)}`` for every real exported leaf."""
    inventory: dict[str, tuple[str, int]] = {}
    for name in dir(dut):
        value = getattr(dut, name, None)
        if value is None or not callable(getattr(value, "IsInIO", None)):
            continue
        if not callable(getattr(value, "IsOutIO", None)):
            continue
        if value.IsInIO():
            direction = "in"
        elif value.IsOutIO():
            direction = "out"
        elif callable(getattr(value, "IsBiIO", None)) and value.IsBiIO():
            direction = "inout"
        else:
            continue
        inventory[name] = (direction, int(signal_width(value)))
    if not inventory:
        raise BundleContractError("no real DUT ports were discovered")
    return inventory


def inventory_fingerprint(inventory: dict[str, tuple[str, int]]) -> str:
    lines = sorted(
        f"{name}|{direction}|{width}"
        for name, (direction, width) in inventory.items()
    )
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _one_bit_expected(port: str) -> bool:
    return (
        port == "clock"
        or port == "reset"
        or port == "in_is0RdFail"
        or port.endswith(ONE_BIT_SUFFIXES)
    )


def assign_channels(inventory: dict[str, tuple[str, int]]):
    """Assign every real port to exactly one channel, or raise."""
    ownership = Ownership()
    per_channel: dict[str, list[str]] = {}

    for port in sorted(inventory):
        matches = [spec.name for spec in CHANNELS if spec.matches(port)]
        if not matches:
            raise BundleContractError(
                f"real port {port!r} is not mapped to any channel; "
                "extend CHANNELS explicitly instead of dropping it"
            )
        if len(matches) > 1:
            raise BundleContractError(
                f"claim conflict: real port {port!r} matched multiple "
                f"channels {matches}"
            )
        channel = matches[0]
        ownership.claim(channel, port)
        per_channel.setdefault(channel, []).append(port)

    for spec in CHANNELS:
        ports = per_channel.get(spec.name, [])
        if spec.expected_count is not None and len(ports) != spec.expected_count:
            raise BundleContractError(
                f"channel {spec.name!r} expects {spec.expected_count} ports but "
                f"the real interface exposes {len(ports)}; re-review ownership"
            )
        missing_required = [n for n in spec.required if n not in ports]
        if missing_required:
            raise BundleContractError(
                f"channel {spec.name!r} is missing required fields "
                f"{missing_required}; refusing to zero-fill"
            )
        expected_dir = "in" if spec.role == DRIVE else "out"
        for port in ports:
            direction, _ = inventory[port]
            if direction != expected_dir:
                raise BundleContractError(
                    f"channel {spec.name!r} is {spec.role} but port {port!r} "
                    f"is a DUT {direction} port"
                )
    return per_channel, ownership


def validate_widths(inventory: dict[str, tuple[str, int]]) -> None:
    for port, expected in SEMANTIC_WIDTHS.items():
        if port not in inventory:
            raise BundleContractError(
                f"semantic-width port {port!r} is absent from the real interface"
            )
        actual = inventory[port][1]
        if actual != expected:
            raise BundleContractError(
                f"width contract violation on {port!r}: spec={expected}, "
                f"real={actual}"
            )
    for port, (_, width) in inventory.items():
        if _one_bit_expected(port) and width != 1:
            raise BundleContractError(
                f"boolean control port {port!r} must be 1 bit, got {width}"
            )


@dataclass
class ChannelBundle:
    """A bound Toffee Bundle plus the metadata needed by its owner layer."""

    spec: ChannelSpec
    bundle: Bundle
    ports: tuple[str, ...]

    @property
    def role(self) -> str:
        return self.spec.role

    def drive(self, values) -> None:
        """Drive every field of this channel; Toffee rejects partial shapes."""
        if self.spec.role != DRIVE:
            raise BundleContractError(
                f"cannot drive observe-only channel {self.spec.name!r}"
            )
        self.bundle.drive(values)

    def sample(self):
        return self.bundle.sample()


@dataclass
class PortBundleSet:
    """All channel bundles plus the unique-ownership ledger."""

    channels: dict[str, ChannelBundle]
    inventory: dict[str, tuple[str, int]]
    ownership: Ownership

    def channel(self, name: str) -> ChannelBundle:
        try:
            return self.channels[name]
        except KeyError as error:
            raise BundleContractError(f"unknown channel {name!r}") from error

    def owner_of(self, port: str) -> str | None:
        return self.ownership.owner(port)

    def fingerprint(self) -> str:
        return inventory_fingerprint(self.inventory)


def build_bundles(dut) -> PortBundleSet:
    """Validate the contract and bind every channel through ``Bundle.bind``."""
    inventory = snapshot_ports(dut)

    if EXPECTED_PORT_COUNT is not None and len(inventory) != EXPECTED_PORT_COUNT:
        raise BundleContractError(
            f"port count drift: expected {EXPECTED_PORT_COUNT}, "
            f"real {len(inventory)}; re-review the channel contract"
        )
    if (
        EXPECTED_INVENTORY_SHA256
        and EXPECTED_INVENTORY_SHA256 != "__FINGERPRINT_PLACEHOLDER__"
    ):
        actual = inventory_fingerprint(inventory)
        if actual != EXPECTED_INVENTORY_SHA256:
            raise BundleContractError(
                "port inventory fingerprint drift: "
                f"expected {EXPECTED_INVENTORY_SHA256}, real {actual}; "
                "re-review names/directions/widths before rebinding"
            )

    per_channel, ownership = assign_channels(inventory)
    validate_widths(inventory)

    channels: dict[str, ChannelBundle] = {}
    for spec in CHANNELS:
        ports = tuple(sorted(per_channel.get(spec.name, ())))
        schema = {
            port: Field(port, inventory[port][1])
            for port in ports
        }
        bundle = Bundle.bind(dut, schema, path=f"dut.{spec.name}")
        channels[spec.name] = ChannelBundle(spec=spec, bundle=bundle, ports=ports)
    return PortBundleSet(channels=channels, inventory=inventory, ownership=ownership)


def channel_names() -> tuple[str, ...]:
    return tuple(spec.name for spec in CHANNELS)
