"""Port bundles for the real CtrlBlock/DecodeStage DUT.

This module is the single source of truth for the DUT port names, widths,
directions and driver ownership used by the transaction environment.  Binding a
bundle never fills a missing port with zero: a missing port, a width mismatch, a
direction mismatch or a second driver claiming the same port fails loudly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Tuple

from toffee import Bundle, Field


class PortBindingError(ValueError):
    """Base class for all port-contract violations."""


class MissingPortError(PortBindingError):
    """A declared field has no corresponding port on the real DUT."""


class WidthMismatchError(PortBindingError):
    """The exported port width differs from the accepted contract width."""


class DirectionMismatchError(PortBindingError):
    """The exported port direction contradicts the declared role."""


class ClaimConflictError(PortBindingError):
    """Two logical drivers claim the same physical port."""


class UnknownFieldError(PortBindingError):
    """A drive request contains a field that the bundle does not declare."""


class IncompleteDriveError(PortBindingError):
    """A drive request omits a declared field."""


def signal_width(signal) -> int:
    """Return the accepted contract width of an exported XData pin."""
    width = int(signal.W())
    return 1 if width == 0 else width


def signal_direction(signal) -> str:
    """Return the exported direction of an XData pin."""
    if signal.IsOutIO():
        return "out"
    if signal.IsInIO():
        return "in"
    if signal.IsBiIO():
        return "inout"
    return "unknown"


@dataclass(frozen=True)
class PortSpec:
    """One declared leaf field of a channel bundle."""

    port: str
    width: int
    direction: str


def _bits(
    prefix: str,
    fields: Iterable[Tuple[str, int]],
    direction: str,
) -> Dict[str, PortSpec]:
    return {
        f"bits_{name}": PortSpec(f"{prefix}_bits_{name}", width, direction)
        for name, width in fields
    }


MOP_BITS: Tuple[Tuple[str, int], ...] = (
    ("foldpc", 10),
    ("exceptionVec_20", 1),
    ("exceptionVec_19", 1),
    ("exceptionVec_12", 1),
    ("exceptionVec_2", 1),
    ("exceptionVec_1", 1),
    ("satpFlushFirstFetchFault", 1),
    ("isFetchMalAddr", 1),
    ("trigger", 4),
    ("isRVC", 1),
    ("predTaken", 1),
    ("crossPageIPFFix", 1),
    ("ftqPtr_flag", 1),
    ("ftqPtr_value", 6),
    ("ftqOffset", 5),
    ("vtype_illegal", 1),
    ("vtype_vma", 1),
    ("vtype_vta", 1),
    ("vtype_vsew", 3),
    ("vtype_vlmul", 3),
    ("specvtype_illegal", 1),
    ("specvtype_vma", 1),
    ("specvtype_vta", 1),
    ("specvtype_vsew", 3),
    ("specvtype_vlmul", 3),
    ("instr", 32),
)

UOP_BITS: Tuple[Tuple[str, int], ...] = (
    ("foldpc", 10),
    ("exceptionVec_22", 1),
    ("exceptionVec_20", 1),
    ("exceptionVec_19", 1),
    ("exceptionVec_12", 1),
    ("exceptionVec_3", 1),
    ("exceptionVec_2", 1),
    ("exceptionVec_1", 1),
    ("satpFlushFirstFetchFault", 1),
    ("isFetchMalAddr", 1),
    ("trigger", 4),
    ("isRVC", 1),
    ("predTaken", 1),
    ("crossPageIPFFix", 1),
    ("ftqPtr_flag", 1),
    ("ftqPtr_value", 6),
    ("ftqOffset", 5),
    ("instr", 32),
    ("commitType", 2),
    ("srcType_0", 4),
    ("srcType_1", 4),
    ("srcType_2", 4),
    ("vlRen", 1),
    ("v0Ren", 1),
    ("lsrc_0", 6),
    ("lsrc_1", 6),
    ("lsrc_2", 6),
    ("ldest", 6),
    ("fuType", 32),
    ("fuOpType", 12),
    ("src12Rev", 1),
    ("rfWen", 1),
    ("fpWen", 1),
    ("vecWen", 1),
    ("v0Wen", 1),
    ("vlWen", 1),
    ("waitForward", 1),
    ("blockBackward", 1),
    ("flushPipe", 1),
    ("simple", 1),
    ("selImm", 4),
    ("imm", 32),
    ("frm", 3),
    ("vm", 1),
    ("vtype_illegal", 1),
    ("vtype_vma", 1),
    ("vtype_vta", 1),
    ("vtype_vsew", 3),
    ("vtype_vlmul", 3),
    ("oldVType_illegal", 1),
    ("oldVType_vma", 1),
    ("oldVType_vta", 1),
    ("oldVType_vsew", 3),
    ("oldVType_vlmul", 3),
    ("fflagsWen", 1),
    ("vxsatWen", 1),
    ("dirtyVs", 1),
    ("isMove", 1),
    ("uopIdx", 3),
    ("isVset", 1),
    ("firstUop", 1),
    ("lastUop", 1),
    ("isJ", 1),
    ("isJr", 1),
    ("numWB", 5),
    ("latency", 3),
)

CSR_INPUTS: Tuple[Tuple[str, int], ...] = (
    ("illegalInst_sfenceVMA", 1),
    ("illegalInst_sfencePart", 1),
    ("illegalInst_hfenceGVMA", 1),
    ("illegalInst_hfenceVVMA", 1),
    ("illegalInst_hlsv", 1),
    ("illegalInst_fsIsOff", 1),
    ("illegalInst_vsIsOff", 1),
    ("illegalInst_wfi", 1),
    ("illegalInst_wrs_nto", 1),
    ("illegalInst_frm", 1),
    ("illegalInst_cboZ", 1),
    ("illegalInst_cboCF", 1),
    ("illegalInst_cboI", 1),
    ("virtualInst_sfenceVMA", 1),
    ("virtualInst_sfencePart", 1),
    ("virtualInst_hfence", 1),
    ("virtualInst_hlsv", 1),
    ("virtualInst_wfi", 1),
    ("virtualInst_wrs_nto", 1),
    ("virtualInst_cboZ", 1),
    ("virtualInst_cboCF", 1),
    ("virtualInst_cboI", 1),
    ("special_cboI2F", 1),
    ("custom_high_density_rob_compression_enable", 1),
)

RAT_FIELDS: Tuple[Tuple[str, int, str, int], ...] = (
    ("intRat", 0, "hold", 1),
    ("intRat", 0, "addr", 5),
    ("intRat", 1, "hold", 1),
    ("intRat", 1, "addr", 5),
    ("fpRat", 0, "hold", 1),
    ("fpRat", 0, "addr", 5),
    ("fpRat", 1, "hold", 1),
    ("fpRat", 1, "addr", 5),
    ("fpRat", 2, "hold", 1),
    ("fpRat", 2, "addr", 5),
    ("vecRat", 0, "hold", 1),
    ("vecRat", 0, "addr", 6),
    ("vecRat", 1, "hold", 1),
    ("vecRat", 1, "addr", 6),
    ("vecRat", 2, "hold", 1),
    ("vecRat", 2, "addr", 6),
)


def mop_request_schema(index: int) -> Dict[str, PortSpec]:
    schema = {"valid": PortSpec(f"in_mop_{index}_valid", 1, "in")}
    schema.update(_bits(f"in_mop_{index}", MOP_BITS, "in"))
    return schema


def mop_ready_schema(index: int) -> Dict[str, PortSpec]:
    return {"ready": PortSpec(f"in_mop_{index}_ready", 1, "out")}


def uop_response_schema(index: int) -> Dict[str, PortSpec]:
    schema = {"valid": PortSpec(f"out_uop_{index}_valid", 1, "out")}
    schema.update(_bits(f"out_uop_{index}", UOP_BITS, "out"))
    for family, rat_index, leaf, width in RAT_FIELDS:
        field = f"{family}_{rat_index}_{leaf}"
        schema[field] = PortSpec(f"out_{family}_{index}_{rat_index}_{leaf}", width, "out")
    return schema


def uop_ready_schema(index: int) -> Dict[str, PortSpec]:
    return {"ready": PortSpec(f"out_uop_{index}_ready", 1, "in")}


def clock_schema() -> Dict[str, PortSpec]:
    return {"clock": PortSpec("clock", 1, "in")}


def control_schema() -> Dict[str, PortSpec]:
    return {
        "reset": PortSpec("reset", 1, "in"),
        "redirect_valid": PortSpec("in_redirect_valid", 1, "in"),
    }


_CSR_PORT_OVERRIDES: Mapping[str, str] = {
    "illegalInst_wrs_nto": "in_fromCSR_illegalInst_wrsNto",
    "virtualInst_wrs_nto": "in_fromCSR_virtualInst_wrsNto",
    "custom_high_density_rob_compression_enable": "in_fromCSR_custom_highDensityRobCompressionEnable",
}


def csr_schema() -> Dict[str, PortSpec]:
    schema = {
        f"csr_{name}": PortSpec(
            _CSR_PORT_OVERRIDES.get(name, f"in_fromCSR_{name}"), width, "in"
        )
        for name, width in CSR_INPUTS
    }
    schema["vstart"] = PortSpec("in_vstart", 7, "in")
    return schema


def stall_input_schema() -> Dict[str, PortSpec]:
    return {
        f"reason_{index}": PortSpec(f"stallReason_in_reason_{index}", 7, "in")
        for index in range(8)
    }


def stall_output_schema() -> Dict[str, PortSpec]:
    return {
        f"reason_{index}": PortSpec(f"stallReason_out_reason_{index}", 7, "out")
        for index in range(8)
    }


def trap_schema() -> Dict[str, PortSpec]:
    return {
        "valid": PortSpec("out_toCSR_trapInstInfo_valid", 1, "out"),
        "bits_instr": PortSpec("out_toCSR_trapInstInfo_bits_instr", 32, "out"),
        "bits_ftqPtr_flag": PortSpec("out_toCSR_trapInstInfo_bits_ftqPtr_flag", 1, "out"),
        "bits_ftqPtr_value": PortSpec("out_toCSR_trapInstInfo_bits_ftqPtr_value", 6, "out"),
        "bits_ftqOffset": PortSpec("out_toCSR_trapInstInfo_bits_ftqOffset", 5, "out"),
    }


class PortOwnership:
    """Tracks which logical owner drives each physical port."""

    def __init__(self) -> None:
        self._owners: Dict[str, str] = {}

    def claim(self, owner: str, specs: Iterable[PortSpec]) -> None:
        if not owner:
            raise ClaimConflictError("driver claim requires a non-empty owner name")
        conflicts = [
            (spec.port, self._owners[spec.port])
            for spec in specs
            if spec.port in self._owners and self._owners[spec.port] != owner
        ]
        if conflicts:
            detail = ", ".join(f"{port}<-{prev}" for port, prev in conflicts)
            raise ClaimConflictError(
                f"owner {owner!r} conflicts with existing claim(s): {detail}"
            )
        for spec in specs:
            self._owners[spec.port] = owner

    def owner_of(self, port: str) -> str | None:
        return self._owners.get(port)

    def snapshot(self) -> Mapping[str, str]:
        return dict(self._owners)


class BoundPortBundle:
    """A validated bundle bound to real DUT leaves with an explicit role."""

    def __init__(
        self,
        name: str,
        role: str,
        specs: Mapping[str, PortSpec],
        bundle: Bundle,
        owner: str | None = None,
    ) -> None:
        self.name = name
        self.role = role
        self.specs = dict(specs)
        self.bundle = bundle
        self.owner = owner

    def __getitem__(self, field: str):
        return self.bundle[field]

    def __iter__(self):
        return iter(self.bundle)

    def __len__(self) -> int:
        return len(self.bundle)

    def sample(self):
        return self.bundle.sample()

    def drive(self, values: Mapping[str, int]) -> None:
        if self.role != "drive":
            raise PortBindingError(f"{self.name} has role {self.role!r}; it cannot be driven")
        declared = set(self.specs)
        supplied = set(values)
        unknown = supplied - declared
        missing = declared - supplied
        if unknown:
            raise UnknownFieldError(
                f"{self.name} drive request has unknown fields: {sorted(unknown)}"
            )
        if missing:
            raise IncompleteDriveError(
                f"{self.name} drive request is missing fields: {sorted(missing)}"
            )
        self.bundle.drive(values)


class DecodeStageBundles:
    """Complete, validated bundle set for one real DecodeStage instance."""

    def __init__(self, dut, ownership: PortOwnership | None = None) -> None:
        self.dut = dut
        self.ownership = ownership or PortOwnership()
        self.mop_request: Dict[int, BoundPortBundle] = {}
        self.mop_ready: Dict[int, BoundPortBundle] = {}
        self.uop_response: Dict[int, BoundPortBundle] = {}
        self.uop_ready: Dict[int, BoundPortBundle] = {}
        self.stall_in: BoundPortBundle | None = None
        self.stall_out: BoundPortBundle | None = None
        self.trap: BoundPortBundle
        self.clock: BoundPortBundle
        self.control: BoundPortBundle
        self.csr: BoundPortBundle
        self._build()

    def _validate_leaf(self, bundle_name: str, field: str, spec: PortSpec, role: str) -> None:
        if not hasattr(self.dut, spec.port):
            raise MissingPortError(
                f"{bundle_name}.{field}: missing exported port {spec.port!r}"
            )
        signal = getattr(self.dut, spec.port)
        actual_width = signal_width(signal)
        if actual_width != spec.width:
            raise WidthMismatchError(
                f"{bundle_name}.{field}: {spec.port} width expected={spec.width} "
                f"actual={actual_width}"
            )
        actual_direction = signal_direction(signal)
        if actual_direction != spec.direction:
            raise DirectionMismatchError(
                f"{bundle_name}.{field}: {spec.port} direction expected={spec.direction} "
                f"actual={actual_direction}"
            )
        expected_by_role = {"drive": "in", "observe": "out", "clock": "in"}[role]
        if spec.direction != expected_by_role:
            raise DirectionMismatchError(
                f"{bundle_name}.{field}: role {role!r} requires {expected_by_role} "
                f"but declaration says {spec.direction}"
            )

    def _bind(
        self,
        name: str,
        role: str,
        schema: Mapping[str, PortSpec],
        owner: str | None = None,
    ) -> BoundPortBundle:
        if not schema:
            raise PortBindingError(f"{name} requires at least one declared field")
        for field, spec in schema.items():
            self._validate_leaf(name, field, spec, role)
        if role == "drive":
            if not owner:
                raise ClaimConflictError(f"{name} is a driven bundle and needs an owner")
            self.ownership.claim(owner, schema.values())
        bundle = Bundle.bind(
            self.dut,
            {field: Field(spec.port, spec.width) for field, spec in schema.items()},
            path=name,
        )
        return BoundPortBundle(name, role, schema, bundle, owner)

    def _build(self) -> None:
        for index in range(8):
            self.mop_request[index] = self._bind(
                f"mop{index}.request",
                "drive",
                mop_request_schema(index),
                owner=f"upstream.mop{index}",
            )
            self.mop_ready[index] = self._bind(
                f"mop{index}.ready",
                "observe",
                mop_ready_schema(index),
            )
            self.uop_response[index] = self._bind(
                f"uop{index}.response",
                "observe",
                uop_response_schema(index),
            )
            self.uop_ready[index] = self._bind(
                f"uop{index}.ready",
                "drive",
                uop_ready_schema(index),
                owner=f"rename.uop{index}",
            )
        self.clock = self._bind("clock", "clock", clock_schema())
        self.control = self._bind("control", "drive", control_schema(), owner="execution.control")
        self.csr = self._bind("csr", "drive", csr_schema(), owner="csr.config")
        if hasattr(self.dut, "stallReason_in_reason_0"):
            self.stall_in = self._bind("stall.in", "drive", stall_input_schema(), owner="stall.source")
            self.stall_out = self._bind("stall.out", "observe", stall_output_schema())
        self.trap = self._bind("trap", "observe", trap_schema())

    def all_bundles(self) -> Tuple[BoundPortBundle, ...]:
        bundles = [
            self.clock,
            self.control,
            self.csr,
            self.trap,
        ]
        if self.stall_in is not None:
            bundles.append(self.stall_in)
        if self.stall_out is not None:
            bundles.append(self.stall_out)
        for index in range(8):
            bundles.extend(
                (
                    self.mop_request[index],
                    self.mop_ready[index],
                    self.uop_response[index],
                    self.uop_ready[index],
                )
            )
        return tuple(bundles)

    def port_inventory(self) -> Mapping[str, str]:
        inventory: Dict[str, str] = {}
        for bundle in self.all_bundles():
            for spec in bundle.specs.values():
                if spec.port in inventory:
                    raise PortBindingError(
                        f"port {spec.port} is mapped by both {inventory[spec.port]} "
                        f"and {bundle.name}"
                    )
                inventory[spec.port] = bundle.name
        return inventory

    def validate(self) -> Mapping[str, str]:
        for bundle in self.all_bundles():
            for field, spec in bundle.specs.items():
                self._validate_leaf(bundle.name, field, spec, bundle.role)
        return self.port_inventory()


def build_decode_stage_bundles(dut, ownership: PortOwnership | None = None) -> DecodeStageBundles:
    return DecodeStageBundles(dut, ownership)
