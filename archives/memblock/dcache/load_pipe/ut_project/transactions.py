"""Transaction types and legal-domain validation for LoadPipe UT.

These types describe the producer/consumer side of the real exported LoadPipe
ports. They do not touch DUT pins and they do not read DUT state. Every field
is range-checked at construction; illegal encodings or inconsistent legal
premises fail loudly instead of being silently normalized to zero.

The ECC encoder below is a legal-stimulus constraint for the 43-bit
`io_tag_resp_*` input: it builds an even-parity SECDED codeword so the tag
array response is in the legal input domain. The error-injection result domains
remain OBS-010 gaps in the verification specification.
"""

from dataclasses import dataclass, field
from typing import Mapping, Tuple


class TransactionError(ValueError):
    """Invalid or out-of-domain transaction field."""


class UnknownTransactionFieldError(TransactionError):
    """Strict mapping contains a field not defined by the transaction schema."""


class MissingTransactionFieldError(TransactionError):
    """Strict mapping omits a required transaction field."""


def _strict_mapping(name: str, data, fields: Tuple[str, ...]):
    if not isinstance(data, Mapping):
        raise TransactionError(
            f"{name} strict constructor requires a mapping, got "
            f"{type(data).__name__}"
        )
    keys = set(data)
    declared = set(fields)
    unknown = sorted(keys - declared)
    if unknown:
        raise UnknownTransactionFieldError(
            f"{name} has unknown field(s): {', '.join(unknown)}"
        )
    missing = sorted(declared - keys)
    if missing:
        raise MissingTransactionFieldError(
            f"{name} missing required field(s): {', '.join(missing)}"
        )
    return data


def _coerce_nested(name: str, value, cls):
    if isinstance(value, cls):
        return value
    if isinstance(value, Mapping):
        return cls.from_mapping(value)
    raise TransactionError(f"{name} must be {cls.__name__} or mapping")


def _uint(name: str, value, width: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TransactionError(f"{name} must be int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise TransactionError(
            f"{name}={value} outside {width}-bit unsigned range [0, {(1 << width) - 1}]"
        )
    return value


def _bits(name: str, values, width: int, length: int) -> Tuple[int, ...]:
    if len(values) != length:
        raise TransactionError(f"{name} requires {length} entries, got {len(values)}")
    return tuple(_uint(f"{name}[{i}]", v, width) for i, v in enumerate(values))


# Parity-check masks of the 43-bit tag SECDED code used by the target array.
# Only used to generate/check legal input codewords (input domain), never to
# derive the architectural hit/miss answer.
_TAG_ECC_MASKS = (
    (0, 0x1556AAAD5B),
    (0, 0x299B33366D),
    (1, 0x20F1E1E3C7),
    (4, 0x8E03FC07F),
    (11, 0x20007FFF),
    (26, 0x83FF),
)


def _ecc_syndrome_and_parity(encoded: int) -> Tuple[int, int]:
    syndrome = 0
    for idx, (base, mask) in enumerate(_TAG_ECC_MASKS):
        parity = 0
        for j in range(mask.bit_length()):
            if (mask >> j) & 1:
                parity ^= (encoded >> (base + j)) & 1
        syndrome |= parity << idx
    overall = bin(encoded & ((1 << 43) - 1)).count("1") & 1
    return syndrome, overall


def tag_ecc_flags(encoded: int) -> Tuple[bool, bool]:
    """Return (correctable, uncorrectable) for a 43-bit encoded tag."""
    encoded = _uint("tag_encoded", encoded, 43)
    syndrome, overall = _ecc_syndrome_and_parity(encoded)
    if overall == 1 and syndrome != 0:
        return True, False
    if overall == 0 and syndrome != 0:
        return False, True
    return False, False


def encode_tag_ecc(tag36: int) -> int:
    """Build a legal 43-bit SECDED codeword carrying a 36-bit tag value."""
    tag36 = _uint("tag36", tag36, 36)
    rows = []
    for base, mask in _TAG_ECC_MASKS:
        coeff = 0
        rhs = 0
        for j in range(mask.bit_length()):
            if (mask >> j) & 1:
                pos = base + j
                if pos < 36:
                    rhs ^= (tag36 >> pos) & 1
                elif pos < 43:
                    coeff ^= 1 << (pos - 36)
                else:
                    raise TransactionError(f"ECC mask exceeds 43 bits at {pos}")
        rows.append([coeff, rhs])
    rows.append([(1 << 7) - 1, bin(tag36).count("1") & 1])

    pivot_row = 0
    pivot_cols = []
    for col in range(7):
        found = None
        for r in range(pivot_row, len(rows)):
            if (rows[r][0] >> col) & 1:
                found = r
                break
        if found is None:
            continue
        rows[pivot_row], rows[found] = rows[found], rows[pivot_row]
        for r in range(len(rows)):
            if r != pivot_row and ((rows[r][0] >> col) & 1):
                rows[r][0] ^= rows[pivot_row][0]
                rows[r][1] ^= rows[pivot_row][1]
        pivot_cols.append((pivot_row, col))
        pivot_row += 1
    for r in range(pivot_row, len(rows)):
        if rows[r][0] == 0 and rows[r][1] != 0:
            raise TransactionError("tag ECC matrix is inconsistent")
    if len(pivot_cols) != 7:
        raise TransactionError("tag ECC matrix is rank-deficient")
    parity = 0
    for r, col in pivot_cols:
        parity |= (rows[r][1] & 1) << col
    encoded = tag36 | (parity << 36)
    correctable, uncorrectable = tag_ecc_flags(encoded)
    if correctable or uncorrectable:
        raise TransactionError("internal ECC encoder produced non-legal codeword")
    return encoded


@dataclass(frozen=True)
class LoadRequest:
    """One S0 LSU request plus its S1 duplicate paddr producer fields."""

    uid: int
    cmd: int
    vaddr: int
    vaddr_dup: int
    mask: int
    instrtype: int
    lqIdx_flag: int
    lqIdx_value: int
    load128Req: int
    paddr_dup_lsu: int
    paddr_dup_dcache: int

    def __post_init__(self):
        object.__setattr__(self, "uid", _uint("uid", self.uid, 32))
        object.__setattr__(self, "cmd", _uint("cmd", self.cmd, 5))
        object.__setattr__(self, "vaddr", _uint("vaddr", self.vaddr, 50))
        object.__setattr__(self, "vaddr_dup", _uint("vaddr_dup", self.vaddr_dup, 50))
        object.__setattr__(self, "mask", _uint("mask", self.mask, 16))
        object.__setattr__(self, "instrtype", _uint("instrtype", self.instrtype, 4))
        object.__setattr__(self, "lqIdx_flag", _uint("lqIdx_flag", self.lqIdx_flag, 1))
        object.__setattr__(
            self, "lqIdx_value", _uint("lqIdx_value", self.lqIdx_value, 7)
        )
        object.__setattr__(self, "load128Req", _uint("load128Req", self.load128Req, 1))
        lsu = _uint("paddr_dup_lsu", self.paddr_dup_lsu, 48)
        dc = _uint("paddr_dup_dcache", self.paddr_dup_dcache, 48)
        object.__setattr__(self, "paddr_dup_lsu", lsu)
        object.__setattr__(self, "paddr_dup_dcache", dc)
        off = self.vaddr & 0xFFF
        if (lsu & 0xFFF) != off or (dc & 0xFFF) != off:
            raise TransactionError(
                "duplicate paddr page offset differs from vaddr page offset "
                f"(vaddr=0x{off:03x}, lsu=0x{lsu & 0xfff:03x}, "
                f"dcache=0x{dc & 0xfff:03x})"
            )
        if self.load128Req:
            if (self.vaddr & 0xF) or (lsu & 0xF) or (dc & 0xF):
                raise TransactionError(
                    "load128Req requires 16B-aligned vaddr and duplicate paddr"
                )

    @classmethod
    def from_mapping(cls, data):
        fields = (
            "uid",
            "cmd",
            "vaddr",
            "vaddr_dup",
            "mask",
            "instrtype",
            "lqIdx_flag",
            "lqIdx_value",
            "load128Req",
            "paddr_dup_lsu",
            "paddr_dup_dcache",
        )
        values = _strict_mapping(cls.__name__, data, fields)
        return cls(**{field: values[field] for field in fields})

    def s0_vaddr(self) -> int:
        return (self.vaddr & ~0xF) if self.load128Req else self.vaddr


@dataclass(frozen=True)
class TagMetaResponse:
    """Per-way S1 tag/meta/extra_meta array response."""

    tag_resp: Tuple[int, ...]
    coh_state: Tuple[int, ...]
    tl_denied: Tuple[int, ...] = (0, 0, 0, 0)
    tl_corrupt: Tuple[int, ...] = (0, 0, 0, 0)
    prefetch: Tuple[int, ...] = (0, 0, 0, 0)

    def __post_init__(self):
        object.__setattr__(self, "tag_resp", _bits("tag_resp", self.tag_resp, 43, 4))
        object.__setattr__(self, "coh_state", _bits("coh_state", self.coh_state, 2, 4))
        object.__setattr__(self, "tl_denied", _bits("tl_denied", self.tl_denied, 1, 4))
        object.__setattr__(self, "tl_corrupt", _bits("tl_corrupt", self.tl_corrupt, 1, 4))
        object.__setattr__(self, "prefetch", _bits("prefetch", self.prefetch, 3, 4))

    @classmethod
    def from_mapping(cls, data):
        fields = ("tag_resp", "coh_state", "tl_denied", "tl_corrupt", "prefetch")
        values = _strict_mapping(cls.__name__, data, fields)
        return cls(**{field: values[field] for field in fields})


@dataclass(frozen=True)
class BankDataResponse:
    """S2 8-bank 16-bit raw data response."""

    raw_data: Tuple[int, ...]

    def __post_init__(self):
        object.__setattr__(self, "raw_data", _bits("raw_data", self.raw_data, 16, 8))

    def packed_128(self) -> int:
        value = 0
        for bank, data in enumerate(self.raw_data):
            value |= data << (16 * bank)
        return value

    @classmethod
    def from_mapping(cls, data):
        values = _strict_mapping(cls.__name__, data, ("raw_data",))
        return cls(**values)


@dataclass(frozen=True)
class S1Response:
    """S1-cycle array response and S1 control inputs for one request."""

    tag_meta: TagMetaResponse
    s1_kill: int = 0
    banked_data_read_ready: int = 1
    specmiss: int = 0
    mshr_full: int = 0

    def __post_init__(self):
        if not isinstance(self.tag_meta, TagMetaResponse):
            raise TransactionError("s1.tag_meta must be TagMetaResponse")
        for name in ("s1_kill", "banked_data_read_ready", "specmiss", "mshr_full"):
            object.__setattr__(self, name, _uint(name, getattr(self, name), 1))

    @classmethod
    def from_mapping(cls, data):
        fields = (
            "tag_meta",
            "s1_kill",
            "banked_data_read_ready",
            "specmiss",
            "mshr_full",
        )
        values = _strict_mapping(cls.__name__, data, fields)
        return cls(
            tag_meta=_coerce_nested(
                f"{cls.__name__}.tag_meta", values["tag_meta"], TagMetaResponse
            ),
            s1_kill=values["s1_kill"],
            banked_data_read_ready=values["banked_data_read_ready"],
            specmiss=values["specmiss"],
            mshr_full=values["mshr_full"],
        )


@dataclass(frozen=True)
class MissControl:
    """MissQueue/WBQ S2 control inputs for one request."""

    miss_req_ready: int = 1
    miss_resp_id: int = 0
    miss_resp_handled: int = 1
    wbq_block_miss_req: int = 0
    occupy_fail: int = 0

    def __post_init__(self):
        for name in (
            "miss_req_ready",
            "miss_resp_handled",
            "wbq_block_miss_req",
            "occupy_fail",
        ):
            object.__setattr__(self, name, _uint(name, getattr(self, name), 1))
        object.__setattr__(
            self, "miss_resp_id", _uint("miss_resp_id", self.miss_resp_id, 4)
        )

    @classmethod
    def from_mapping(cls, data):
        fields = (
            "miss_req_ready",
            "miss_resp_id",
            "miss_resp_handled",
            "wbq_block_miss_req",
            "occupy_fail",
        )
        values = _strict_mapping(cls.__name__, data, fields)
        return cls(**{field: values[field] for field in fields})


@dataclass(frozen=True)
class S2Response:
    """S2-cycle response/control inputs for one request."""

    bank_data: BankDataResponse
    miss: MissControl = field(default_factory=MissControl)
    grant_valid: int = 0
    grant_bits: int = 0
    bank_conflict_slow: int = 0
    rr_bank_conflict_slow: int = 0
    s2_kill: int = 0

    def __post_init__(self):
        if not isinstance(self.bank_data, BankDataResponse):
            raise TransactionError("s2.bank_data must be BankDataResponse")
        if not isinstance(self.miss, MissControl):
            raise TransactionError("s2.miss must be MissControl")
        for name in (
            "grant_valid",
            "bank_conflict_slow",
            "rr_bank_conflict_slow",
            "s2_kill",
        ):
            object.__setattr__(self, name, _uint(name, getattr(self, name), 1))
        object.__setattr__(self, "grant_bits", _uint("grant_bits", self.grant_bits, 4))

    @classmethod
    def from_mapping(cls, data):
        fields = (
            "bank_data",
            "miss",
            "grant_valid",
            "grant_bits",
            "bank_conflict_slow",
            "rr_bank_conflict_slow",
            "s2_kill",
        )
        values = _strict_mapping(cls.__name__, data, fields)
        return cls(
            bank_data=_coerce_nested(
                f"{cls.__name__}.bank_data",
                values["bank_data"],
                BankDataResponse,
            ),
            miss=_coerce_nested(
                f"{cls.__name__}.miss", values["miss"], MissControl
            ),
            grant_valid=values["grant_valid"],
            grant_bits=values["grant_bits"],
            bank_conflict_slow=values["bank_conflict_slow"],
            rr_bank_conflict_slow=values["rr_bank_conflict_slow"],
            s2_kill=values["s2_kill"],
        )


@dataclass(frozen=True)
class S3Delayed:
    """S3 combinational delayed-error inputs."""

    read_correctable_delayed: int = 0
    read_uncorrectable_delayed: int = 0

    def __post_init__(self):
        for name in ("read_correctable_delayed", "read_uncorrectable_delayed"):
            object.__setattr__(self, name, _uint(name, getattr(self, name), 1))

    @classmethod
    def from_mapping(cls, data):
        fields = ("read_correctable_delayed", "read_uncorrectable_delayed")
        values = _strict_mapping(cls.__name__, data, fields)
        return cls(**{field: values[field] for field in fields})
