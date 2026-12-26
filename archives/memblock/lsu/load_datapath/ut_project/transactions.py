"""Transaction types for the LoadUnitDataPath environment.

All values are validated at construction time.  Byte j of a 128-bit data word
is bit range [8j+7:8j] (j=0 is the least significant byte, j=15 the most
significant byte), matching the public DUT port contract in
docs/spec/design/LoadUnitDataPath.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

MASK128 = (1 << 128) - 1
MASK64 = (1 << 64) - 1


def _as_int(value: Any, name: str) -> int:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an integer, got bool")
    if hasattr(value, "as_int"):
        decoded = value.as_int()
    elif hasattr(value, "U"):
        decoded = value.U()
    else:
        decoded = value
    if isinstance(decoded, bool) or not isinstance(decoded, int):
        raise TypeError(
            f"{name} must decode to an integer, got {type(decoded).__name__}"
        )
    return decoded


def _as_bit(value: Any, name: str) -> bool:
    decoded = _as_int(value, name)
    _check_int(decoded, 0, 1, name)
    return bool(decoded)


def _expect_exact_keys(
    value: Any, required: set[str], name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping, got {type(value).__name__}")
    actual = set(value.keys())
    missing = sorted(required - actual)
    extra = sorted(str(key) for key in (actual - required))
    if missing:
        raise ValueError(f"{name} missing field(s): {', '.join(missing)}")
    if extra:
        raise ValueError(f"{name} has unknown field(s): {', '.join(extra)}")
    return value


def _expect_sequence16(value: Any, name: str) -> Sequence[Any]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        raise TypeError(f"{name} must be a 16-element sequence")
    if len(value) != 16:
        raise ValueError(f"{name} must have 16 elements, got {len(value)}")
    return value


def _check_int(value: int, low: int, high: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if not low <= value <= high:
        raise ValueError(f"{name} out of range [{low}, {high}]: {value}")
    return value


def _check_bool(value: bool, name: str) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a bool, got {type(value).__name__}")
    return value


@dataclass(frozen=True, slots=True)
class S1Meta:
    """S1 metadata request driven on io_s1Meta_*."""

    bank_offset: int = 0
    fu_op_type: int = 0
    fp_wen: bool = False
    is_nc_replay: bool = False
    is_mmio_replay: bool = False
    is_unalign_head: bool = False
    valid: bool = True
    scenario: str | None = field(default=None, compare=False, hash=False)

    def __post_init__(self) -> None:
        _check_int(self.bank_offset, 0, 15, "bank_offset")
        _check_int(self.fu_op_type, 0, 0xFFF, "fu_op_type")
        for name in (
            "fp_wen",
            "is_nc_replay",
            "is_mmio_replay",
            "is_unalign_head",
            "valid",
        ):
            _check_bool(getattr(self, name), name)
        if self.scenario is not None and (
            not isinstance(self.scenario, str) or not self.scenario.strip()
        ):
            raise ValueError("scenario must be None or a non-empty string")

    @classmethod
    def idle(cls) -> "S1Meta":
        return cls(valid=False)

    @classmethod
    def from_snapshot(cls, value: Mapping[str, Any], *, scenario: str | None = None) -> "S1Meta":
        node = _expect_exact_keys(value, {"valid", "bits"}, "S1Meta snapshot")
        bits = _expect_exact_keys(
            node["bits"],
            {
                "bank_offset",
                "fu_op_type",
                "fp_wen",
                "is_nc_replay",
                "is_mmio_replay",
                "is_unalign_head",
            },
            "S1Meta snapshot.bits",
        )
        return cls(
            bank_offset=_as_int(bits["bank_offset"], "bank_offset"),
            fu_op_type=_as_int(bits["fu_op_type"], "fu_op_type"),
            fp_wen=_as_bit(bits["fp_wen"], "fp_wen"),
            is_nc_replay=_as_bit(bits["is_nc_replay"], "is_nc_replay"),
            is_mmio_replay=_as_bit(bits["is_mmio_replay"], "is_mmio_replay"),
            is_unalign_head=_as_bit(bits["is_unalign_head"], "is_unalign_head"),
            valid=_as_bit(node["valid"], "valid"),
            scenario=scenario,
        )

    def with_scenario(self, scenario: str | None) -> "S1Meta":
        return replace(self, scenario=scenario)

    def drive_value(self) -> dict[str, Any]:
        return {
            "valid": int(self.valid),
            "bits": {
                "bank_offset": self.bank_offset,
                "fu_op_type": self.fu_op_type,
                "fp_wen": int(self.fp_wen),
                "is_nc_replay": int(self.is_nc_replay),
                "is_mmio_replay": int(self.is_mmio_replay),
                "is_unalign_head": int(self.is_unalign_head),
            },
        }


@dataclass(frozen=True, slots=True)
class ForwardResponse:
    """One byte-mask/data forward response source."""

    mask: int = 0
    data: int = 0

    def __post_init__(self) -> None:
        _check_int(self.mask, 0, 0xFFFF, "forward mask")
        _check_int(self.data, 0, MASK128, "forward data")

    @classmethod
    def from_bytes(cls, mask: int, data: bytes | bytearray) -> "ForwardResponse":
        if len(data) != 16:
            raise ValueError(f"forward data must be 16 bytes, got {len(data)}")
        value = int.from_bytes(bytes(data), "little")
        return cls(mask=mask, data=value)

    def data_bytes(self) -> tuple[int, ...]:
        return tuple((self.data >> (8 * index)) & 0xFF for index in range(16))

    def mask_bits(self) -> tuple[int, ...]:
        return tuple((self.mask >> index) & 1 for index in range(16))

    def drive_value(self) -> dict[str, Any]:
        return {"mask": self.mask_bits(), "data": self.data_bytes()}


@dataclass(frozen=True, slots=True)
class S2Response:
    """S2 response bundle aligned to the transaction in its S2 cycle."""

    sq: ForwardResponse = field(default_factory=ForwardResponse)
    sbuffer: ForwardResponse = field(default_factory=ForwardResponse)
    uncache: ForwardResponse = field(default_factory=ForwardResponse)
    mshr: ForwardResponse = field(default_factory=ForwardResponse)
    tld_valid: bool = False
    tld_data: int = 0
    uncache_bypass: int = 0
    dcache: int = 0

    def __post_init__(self) -> None:
        for name in ("sq", "sbuffer", "uncache", "mshr"):
            if not isinstance(getattr(self, name), ForwardResponse):
                raise TypeError(f"{name} must be ForwardResponse")
        _check_bool(self.tld_valid, "tld_valid")
        _check_int(self.tld_data, 0, MASK128, "tld_data")
        _check_int(self.uncache_bypass, 0, MASK128, "uncache_bypass")
        _check_int(self.dcache, 0, MASK128, "dcache")

    @classmethod
    def idle(cls) -> "S2Response":
        return cls()

    @classmethod
    def from_snapshot(cls, value: Mapping[str, Any]) -> "S2Response":
        node = _expect_exact_keys(
            value, {"forward", "tld", "raw_data"}, "S2Response snapshot"
        )
        forward = _expect_exact_keys(
            node["forward"],
            {"sq", "sbuffer", "uncache", "mshr"},
            "S2Response snapshot.forward",
        )

        def decode_bytes(values: Any, name: str) -> int:
            result = 0
            for index, byte in enumerate(_expect_sequence16(values, name)):
                byte_value = _as_int(byte, f"{name}[{index}]")
                _check_int(byte_value, 0, 0xFF, f"{name}[{index}]")
                result |= byte_value << (8 * index)
            return result

        def decode_forward(item: Any, name: str) -> ForwardResponse:
            channel = _expect_exact_keys(item, {"mask", "data"}, name)
            mask = 0
            for index, bit in enumerate(
                _expect_sequence16(channel["mask"], f"{name}.mask")
            ):
                if _as_bit(bit, f"{name}.mask[{index}]"):
                    mask |= 1 << index
            return ForwardResponse(
                mask=mask,
                data=decode_bytes(channel["data"], f"{name}.data"),
            )

        tld = _expect_exact_keys(
            node["tld"], {"valid", "data"}, "S2Response snapshot.tld"
        )
        raw = _expect_exact_keys(
            node["raw_data"],
            {"uncache_bypass", "dcache"},
            "S2Response snapshot.raw_data",
        )
        return cls(
            sq=decode_forward(forward["sq"], "S2Response snapshot.forward.sq"),
            sbuffer=decode_forward(
                forward["sbuffer"], "S2Response snapshot.forward.sbuffer"
            ),
            uncache=decode_forward(
                forward["uncache"], "S2Response snapshot.forward.uncache"
            ),
            mshr=decode_forward(forward["mshr"], "S2Response snapshot.forward.mshr"),
            tld_valid=_as_bit(tld["valid"], "tld_valid"),
            tld_data=decode_bytes(tld["data"], "S2Response snapshot.tld.data"),
            uncache_bypass=_as_int(raw["uncache_bypass"], "uncache_bypass"),
            dcache=_as_int(raw["dcache"], "dcache"),
        )

    def drive_value(self) -> dict[str, Any]:
        return {
            "forward": {
                "sq": self.sq.drive_value(),
                "sbuffer": self.sbuffer.drive_value(),
                "uncache": self.uncache.drive_value(),
                "mshr": self.mshr.drive_value(),
            },
            "tld": {
                "valid": int(self.tld_valid),
                "data": tuple((self.tld_data >> (8 * index)) & 0xFF for index in range(16)),
            },
            "raw_data": {
                "uncache_bypass": self.uncache_bypass,
                "dcache": self.dcache,
            },
        }


@dataclass(frozen=True, slots=True)
class S3Output:
    """Observed public S3 outputs on a sampled rising edge."""

    shift_data: int
    shift_and_ext_data: int

    def __post_init__(self) -> None:
        _check_int(self.shift_data, 0, MASK128, "shift_data")
        _check_int(self.shift_and_ext_data, 0, MASK128, "shift_and_ext_data")

    @classmethod
    def from_snapshot(cls, value: Mapping[str, Any]) -> "S3Output":
        node = _expect_exact_keys(
            value,
            {"shift_data", "shift_and_ext_data"},
            "S3Output snapshot",
        )
        return cls(
            shift_data=_as_int(node["shift_data"], "shift_data"),
            shift_and_ext_data=_as_int(
                node["shift_and_ext_data"], "shift_and_ext_data"
            ),
        )


@dataclass(frozen=True, slots=True)
class ExpectedOutput:
    """Independent expected S3 outputs for one valid beat."""

    shift_data: int
    shift_and_ext_data: int


@dataclass(frozen=True, slots=True)
class CycleInput:
    """Inputs for one clock cycle (values driven before the rising edge)."""

    reset: bool = False
    s1_meta: S1Meta = field(default_factory=S1Meta.idle)
    s2_response: S2Response = field(default_factory=S2Response.idle)

    def __post_init__(self) -> None:
        _check_bool(self.reset, "reset")
        if not isinstance(self.s1_meta, S1Meta):
            raise TypeError("s1_meta must be S1Meta")
        if not isinstance(self.s2_response, S2Response):
            raise TypeError("s2_response must be S2Response")


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """Immutable same-edge snapshot of all public channels."""

    tick: int
    phase: str
    reset: bool
    s1_meta: S1Meta
    s2_response: S2Response
    s3_output: S3Output

    def __post_init__(self) -> None:
        _check_int(self.tick, 0, 1 << 60, "tick")
        _check_bool(self.reset, "reset")
        if not isinstance(self.s1_meta, S1Meta):
            raise TypeError("s1_meta must be S1Meta")
        if not isinstance(self.s2_response, S2Response):
            raise TypeError("s2_response must be S2Response")
        if not isinstance(self.s3_output, S3Output):
            raise TypeError("s3_output must be S3Output")


@dataclass(frozen=True, slots=True)
class LoadTransaction:
    """One S1 request plus the S2 response aligned to its S2 cycle."""

    meta: S1Meta
    response: S2Response

    def __post_init__(self) -> None:
        if not isinstance(self.meta, S1Meta):
            raise TypeError("meta must be S1Meta")
        if not isinstance(self.response, S2Response):
            raise TypeError("response must be S2Response")
        if not self.meta.valid:
            raise ValueError("a transaction request must have valid=True")

    def with_scenario(self, scenario: str | None) -> "LoadTransaction":
        return LoadTransaction(meta=self.meta.with_scenario(scenario), response=self.response)
