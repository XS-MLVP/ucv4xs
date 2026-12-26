"""Transaction and immutable observation types for NewLoadUnit.

The input transaction carries the full exported ldin payload.  It is validated
at construction (field set, integer type and declared bit width) and never
fills a missing field with zero.  The DUT's legal fuOpType/size/entrance
encoding contract is still open in the design specification; helper
constructors here describe candidate load requests, not a confirmed oracle.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping


LDIN_FIELD_WIDTHS: dict[str, int] = {
    "fuOpType": 12,
    "src_0": 64,
    "imm": 64,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "pdest": 8,
    "rfWen": 1,
    "fpWen": 1,
    "vecWen": 1,
    "v0Wen": 1,
    "isRVC": 1,
    "ftqIdx_flag": 1,
    "ftqIdx_value": 6,
    "ftqOffset": 5,
    "loadWaitBit": 1,
    "waitSqIdx_first_flag": 1,
    "waitSqIdx_second_flag": 1,
    "waitSqIdx_value": 6,
    "storeSetHit": 1,
    "loadWaitStrict": 1,
    "lqIdx_flag": 1,
    "lqIdx_value": 7,
    "sqIdx_first_flag": 1,
    "sqIdx_second_flag": 1,
    "sqIdx_value": 6,
}

LDIN_PAYLOAD_FIELDS: tuple[str, ...] = tuple(LDIN_FIELD_WIDTHS)


def _check_field(name: str, value: Any, width: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit {width} bits")
    return value


@dataclass(frozen=True)
class LdinRequest:
    """One complete ldin input transaction with an environment UID."""

    uid: int
    fuOpType: int
    src_0: int
    imm: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    pdest: int
    rfWen: int
    fpWen: int
    vecWen: int
    v0Wen: int
    isRVC: int
    ftqIdx_flag: int
    ftqIdx_value: int
    ftqOffset: int
    loadWaitBit: int
    waitSqIdx_first_flag: int
    waitSqIdx_second_flag: int
    waitSqIdx_value: int
    storeSetHit: int
    loadWaitStrict: int
    lqIdx_flag: int
    lqIdx_value: int
    sqIdx_first_flag: int
    sqIdx_second_flag: int
    sqIdx_value: int

    def __post_init__(self) -> None:
        if type(self.uid) is not int or self.uid < 0:
            raise ValueError(f"uid must be a non-negative int, got {self.uid!r}")
        for name, width in LDIN_FIELD_WIDTHS.items():
            _check_field(name, getattr(self, name), width)

    @classmethod
    def from_fields(cls, uid: int, fields: Mapping[str, Any]) -> "LdinRequest":
        """Build from an exact payload mapping; reject missing or extra keys."""
        missing = [name for name in LDIN_PAYLOAD_FIELDS if name not in fields]
        extra = [name for name in fields if name not in LDIN_FIELD_WIDTHS]
        if missing or extra:
            raise ValueError(
                f"ldin request field mismatch: missing={missing}, extra={extra}"
            )
        return cls(uid=uid, **{name: fields[name] for name in LDIN_PAYLOAD_FIELDS})

    @classmethod
    def scalar_load(
        cls,
        *,
        uid: int,
        robIdx_value: int,
        pdest: int,
        lqIdx_value: int = 0,
        fuOpType: int = 0,
        src_0: int = 0,
        imm: int = 0,
        rfWen: int = 1,
        fpWen: int = 0,
        vecWen: int = 0,
        v0Wen: int = 0,
    ) -> "LdinRequest":
        """Minimal candidate scalar load transaction with named provenance.

        All 26 exported fields are explicit (no implicit zero fill at the pin
        boundary).  The leading candidate selects an aligned scalar non-vector
        load shape from the verification spec S-WB-01-SCALAR; the producer's
        complete fuOpType/size/entrance encoding contract is still open (R4),
        so this helper is inferred stimulus and not proof of production reach.
        Independent expected criteria come from the input-history identity
        fields (WritebackChecker.expected_from_request), never from DUT output.
        """
        return cls(
            uid=uid,
            fuOpType=fuOpType,
            src_0=src_0,
            imm=imm,
            robIdx_flag=0,
            robIdx_value=robIdx_value,
            robIdx_isFormer=0,
            pdest=pdest,
            rfWen=rfWen,
            fpWen=fpWen,
            vecWen=vecWen,
            v0Wen=v0Wen,
            isRVC=0,
            ftqIdx_flag=0,
            ftqIdx_value=0,
            ftqOffset=0,
            loadWaitBit=0,
            waitSqIdx_first_flag=0,
            waitSqIdx_second_flag=0,
            waitSqIdx_value=0,
            storeSetHit=0,
            loadWaitStrict=0,
            lqIdx_flag=0,
            lqIdx_value=lqIdx_value,
            sqIdx_first_flag=0,
            sqIdx_second_flag=0,
            sqIdx_value=0,
        )

    def payload(self) -> dict[str, int]:
        """Return the exact exported io_ldin_bits_* pin mapping."""
        return {
            f"io_ldin_bits_{name}": getattr(self, name)
            for name in LDIN_PAYLOAD_FIELDS
        }

    def identity(self) -> dict[str, int]:
        """Independent identity fields propagated from input history."""
        return {
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
            "lqIdx_flag": self.lqIdx_flag,
            "lqIdx_value": self.lqIdx_value,
            "pdest": self.pdest,
        }


@dataclass
class PendingRequest:
    """An emitted (offered) request that has not been accepted yet.

    Emission (``env.emit``) registers transaction intent and its independent
    expected criteria.  Acceptance (``env.accept``) drives the request and
    awaits the accepting rising edge.  Response completion (``env.receive``)
    and bounded settlement (``env.finish``) are separate later stages; an
    emitted-but-unaccepted handle stays visible to the ledger as offered.
    """

    request: LdinRequest
    emission_index: int
    accepted: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.request, LdinRequest):
            raise TypeError(
                f"PendingRequest.request must be LdinRequest, got {type(self.request).__name__}"
            )
        if type(self.emission_index) is not int or self.emission_index < 0:
            raise ValueError(
                f"emission_index must be a non-negative int, got {self.emission_index!r}"
            )
        if type(self.accepted) is not bool:
            raise TypeError("accepted flag must be a bool")


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-edge snapshot of every exported DUT pin."""

    tick: int
    values: Mapping[str, int]
    xmask: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))
        object.__setattr__(self, "xmask", MappingProxyType(dict(self.xmask)))

    def __getitem__(self, name: str) -> int:
        return int(self.values[name])

    def get(self, name: str, default: int = 0) -> int:
        return int(self.values.get(name, default))

    def require_known(self, name: str) -> int:
        if self.xmask.get(name, 0) != 0:
            raise ValueError(f"{name} contains unknown X/Z bits at tick {self.tick}")
        return self[name]

    def projection(self, names) -> dict[str, int]:
        return {name: self.require_known(name) for name in names}


WRITEBACK_CHANNEL_FLAGS: tuple[str, ...] = (
    "io_ldout_toRob_valid",
    "io_vldout_toRob_valid",
    "io_lqWrite_valid",
    "io_exceptionInfo_valid",
    "io_cancel",
    "io_ldout_toIntRf_valid",
    "io_ldout_toFpRf_valid",
    "io_vldout_toVecRf_valid",
    "io_vldout_toV0Rf_valid",
    "io_vldS3WakeUp_wen",
)

IDENTITY_FIELDS: tuple[str, ...] = (
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "lqIdx_flag",
    "lqIdx_value",
    "pdest",
)

# Fields required to decode one writeback event from a real snapshot.
WRITEBACK_REQUIRED_FIELDS: tuple[str, ...] = (
    *WRITEBACK_CHANNEL_FLAGS,
    "io_ldout_toRob_bits_robIdx_flag",
    "io_ldout_toRob_bits_robIdx_value",
    "io_ldout_toRob_bits_robIdx_isFormer",
    "io_vldout_toRob_bits_robIdx_flag",
    "io_vldout_toRob_bits_robIdx_value",
    "io_vldout_toRob_bits_robIdx_isFormer",
    "io_lqWrite_bits_uop_robIdx_flag",
    "io_lqWrite_bits_uop_robIdx_value",
    "io_lqWrite_bits_uop_robIdx_isFormer",
    "io_lqWrite_bits_uop_lqIdx_flag",
    "io_lqWrite_bits_uop_lqIdx_value",
    "io_lqWrite_bits_uop_pdest",
    "io_ldout_toIntRf_bits_pdest",
    "io_ldout_toIntRf_bits_data",
    "io_ldout_toFpRf_bits_pdest",
    "io_ldout_toFpRf_bits_data",
    "io_vldout_pdest",
    "io_vldout_toVecRf_bits",
    "io_vldout_toV0Rf_bits",
    "io_exceptionInfo_bits_robIdx_flag",
    "io_exceptionInfo_bits_robIdx_value",
    "io_exceptionInfo_bits_robIdx_isFormer",
)


@dataclass(frozen=True)
class WritebackEvent:
    """Decoded writeback/cancel event from one same-edge snapshot."""

    tick: int
    ldout_toRob_valid: int
    vldout_toRob_valid: int
    lqWrite_valid: int
    exceptionInfo_valid: int
    cancel: int
    intRf_valid: int
    fpRf_valid: int
    vldout_toVecRf_valid: int
    vldout_toV0Rf_valid: int
    vldS3WakeUp_wen: int
    robIdx_flag: int | None
    robIdx_value: int | None
    robIdx_isFormer: int | None
    fields: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "fields", MappingProxyType(dict(self.fields)))

    @property
    def has_completion(self) -> bool:
        return bool(
            self.ldout_toRob_valid
            or self.vldout_toRob_valid
            or self.lqWrite_valid
            or self.exceptionInfo_valid
        )

    @property
    def has_any_event(self) -> bool:
        return bool(
            self.has_completion
            or self.cancel
            or self.intRf_valid
            or self.fpRf_valid
            or self.vldout_toVecRf_valid
            or self.vldout_toV0Rf_valid
            or self.vldS3WakeUp_wen
        )

    @property
    def identity(self) -> tuple[int, int, int] | None:
        if self.robIdx_flag is None:
            return None
        return (self.robIdx_flag, self.robIdx_value, self.robIdx_isFormer)

    @classmethod
    def from_snapshot(cls, snapshot: CycleSnapshot) -> "WritebackEvent":
        for name in WRITEBACK_REQUIRED_FIELDS:
            snapshot.require_known(name)
        if snapshot["io_ldout_toRob_valid"]:
            ridx = (
                snapshot["io_ldout_toRob_bits_robIdx_flag"],
                snapshot["io_ldout_toRob_bits_robIdx_value"],
                snapshot["io_ldout_toRob_bits_robIdx_isFormer"],
            )
        elif snapshot["io_vldout_toRob_valid"]:
            ridx = (
                snapshot["io_vldout_toRob_bits_robIdx_flag"],
                snapshot["io_vldout_toRob_bits_robIdx_value"],
                snapshot["io_vldout_toRob_bits_robIdx_isFormer"],
            )
        elif snapshot["io_lqWrite_valid"]:
            ridx = (
                snapshot["io_lqWrite_bits_uop_robIdx_flag"],
                snapshot["io_lqWrite_bits_uop_robIdx_value"],
                snapshot["io_lqWrite_bits_uop_robIdx_isFormer"],
            )
        elif snapshot["io_exceptionInfo_valid"]:
            ridx = (
                snapshot["io_exceptionInfo_bits_robIdx_flag"],
                snapshot["io_exceptionInfo_bits_robIdx_value"],
                snapshot["io_exceptionInfo_bits_robIdx_isFormer"],
            )
        else:
            ridx = (None, None, None)
        return cls(
            tick=snapshot.tick,
            ldout_toRob_valid=snapshot["io_ldout_toRob_valid"],
            vldout_toRob_valid=snapshot["io_vldout_toRob_valid"],
            lqWrite_valid=snapshot["io_lqWrite_valid"],
            exceptionInfo_valid=snapshot["io_exceptionInfo_valid"],
            cancel=snapshot["io_cancel"],
            intRf_valid=snapshot["io_ldout_toIntRf_valid"],
            fpRf_valid=snapshot["io_ldout_toFpRf_valid"],
            vldout_toVecRf_valid=snapshot["io_vldout_toVecRf_valid"],
            vldout_toV0Rf_valid=snapshot["io_vldout_toV0Rf_valid"],
            vldS3WakeUp_wen=snapshot["io_vldS3WakeUp_wen"],
            robIdx_flag=ridx[0],
            robIdx_value=ridx[1],
            robIdx_isFormer=ridx[2],
            fields=snapshot.values,
        )

    @classmethod
    def from_fields(cls, tick: int, fields: Mapping[str, int]) -> "WritebackEvent":
        """Construct an event from explicit fields (used by checker controls)."""
        for name in WRITEBACK_REQUIRED_FIELDS:
            if name not in fields:
                raise KeyError(f"writeback event missing field: {name}")
        snapshot = CycleSnapshot(tick=tick, values=fields, xmask={})
        return cls.from_snapshot(snapshot)


@dataclass(frozen=True)
class ExpectedWriteback:
    """Expected field subset with its independent oracle provenance."""

    uid: int
    fields: Mapping[str, int]
    oracle: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "fields", MappingProxyType(dict(self.fields)))


__all__ = [
    "CycleSnapshot",
    "ExpectedWriteback",
    "IDENTITY_FIELDS",
    "LDIN_FIELD_WIDTHS",
    "LDIN_PAYLOAD_FIELDS",
    "LdinRequest",
    "PendingRequest",
    "WRITEBACK_CHANNEL_FLAGS",
    "WRITEBACK_REQUIRED_FIELDS",
    "WritebackEvent",
]
