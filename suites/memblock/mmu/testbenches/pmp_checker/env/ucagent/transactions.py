"""Transaction data, validation and lifecycle for the PMPChecker DUT.

PMPChecker is a pure combinational checker with no clock, reset or valid/ready
handshake.  One transaction is one stable input group::

    Request + EnvironmentConfig -> combinational evaluation -> Response

The four lifecycle events are kept distinct:

* ``issued``: the caller submitted a validated transaction description;
* ``accepted``: the environment wrote every input pin and the combinational
  network settled (PMPChecker has no handshake, so acceptance is the stable
  application of the input group, not a ready/valid fire);
* ``responded``: the environment sampled all five outputs together once and
  returned an immutable :class:`Response` recording the sampled widths;
* ``finished``: the environment verified that every issued transaction was
  accepted and produced exactly one response, with no outstanding work.

Expected values retain the specification precision from ``component_spec.md``
(48-bit request address, 46-bit entry address, 48-bit mask, one bit per
response); the sampled port widths are recorded on the actual response instead
of shrinking the expectation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Optional

PMP_COUNT = 32
PMA_COUNT = 32
REQUEST_ADDR_WIDTH = 48
REQUEST_CMD_WIDTH = 3
ENTRY_ADDR_WIDTH = 46
ENTRY_MASK_WIDTH = 48

PMP_ENTRY_FIELDS = {
    "cfg_l": 1,
    "cfg_a": 2,
    "cfg_x": 1,
    "cfg_w": 1,
    "cfg_r": 1,
    "addr": ENTRY_ADDR_WIDTH,
    "mask": ENTRY_MASK_WIDTH,
}

PMA_ENTRY_FIELDS = {
    "cfg_c": 1,
    "cfg_atomic": 1,
    "cfg_a": 2,
    "cfg_x": 1,
    "cfg_w": 1,
    "cfg_r": 1,
    "addr": ENTRY_ADDR_WIDTH,
    "mask": ENTRY_MASK_WIDTH,
}

RESPONSE_NAMES = ("ld", "st", "instr", "mmio", "atomic")
RESPONSE_WIDTHS = {name: 1 for name in RESPONSE_NAMES}
SPEC_RESPONSE_WIDTHS = tuple(RESPONSE_WIDTHS[name] for name in RESPONSE_NAMES)


def _check_int(name, value, width):
    if type(value) is not int:
        raise ValueError(f"{name} must be int, got {value!r}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit {width} bits")


def validate_fields(mapping, required_fields, *, label="mapping"):
    """Validate an exact field set and reject unknown or missing fields."""
    if not isinstance(mapping, Mapping):
        raise TypeError(f"{label} must be a mapping")
    keys = set(mapping)
    required = set(required_fields)
    missing = sorted(required - keys)
    unknown = sorted(keys - required)
    if missing or unknown:
        raise ValueError(
            f"{label} field mismatch: missing={missing} unknown={unknown}"
        )
    return dict(mapping)


@dataclass(frozen=True)
class PMPEntry:
    """One PMP table entry (fields from component_spec.md appendix A)."""

    cfg_l: int = 0
    cfg_a: int = 0
    cfg_x: int = 0
    cfg_w: int = 0
    cfg_r: int = 0
    addr: int = 0
    mask: int = 0

    def __post_init__(self):
        for name, width in PMP_ENTRY_FIELDS.items():
            _check_int(name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping, *, index=None):
        label = "PMPEntry" if index is None else f"pmp[{index}]"
        data = validate_fields(mapping, PMP_ENTRY_FIELDS, label=label)
        return cls(**data)


@dataclass(frozen=True)
class PMAEntry:
    """One PMA table entry (fields from component_spec.md appendix A)."""

    cfg_c: int = 0
    cfg_atomic: int = 0
    cfg_a: int = 0
    cfg_x: int = 0
    cfg_w: int = 0
    cfg_r: int = 0
    addr: int = 0
    mask: int = 0

    def __post_init__(self):
        for name, width in PMA_ENTRY_FIELDS.items():
            _check_int(name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping, *, index=None):
        label = "PMAEntry" if index is None else f"pma[{index}]"
        data = validate_fields(mapping, PMA_ENTRY_FIELDS, label=label)
        return cls(**data)


@dataclass(frozen=True)
class EnvironmentConfig:
    """The complete ENV side of one stable input group."""

    mode: int = 0
    debug: int = 0
    pmp: tuple = field(
        default_factory=lambda: tuple(PMPEntry() for _ in range(PMP_COUNT))
    )
    pma: tuple = field(
        default_factory=lambda: tuple(PMAEntry() for _ in range(PMA_COUNT))
    )

    def __post_init__(self):
        _check_int("mode", self.mode, 2)
        _check_int("debug", self.debug, 1)
        pmp = tuple(self.pmp)
        pma = tuple(self.pma)
        if len(pmp) != PMP_COUNT or len(pma) != PMA_COUNT:
            raise ValueError("PMP and PMA tables must each have exactly 32 entries")
        if any(not isinstance(entry, PMPEntry) for entry in pmp):
            raise TypeError("pmp must contain PMPEntry objects")
        if any(not isinstance(entry, PMAEntry) for entry in pma):
            raise TypeError("pma must contain PMAEntry objects")
        object.__setattr__(self, "pmp", pmp)
        object.__setattr__(self, "pma", pma)

    @classmethod
    def from_mapping(cls, mapping):
        data = validate_fields(
            mapping, ("mode", "debug", "pmp", "pma"), label="EnvironmentConfig"
        )
        pmp = tuple(
            PMPEntry.from_mapping(entry, index=index)
            if isinstance(entry, Mapping)
            else entry
            for index, entry in enumerate(data["pmp"])
        )
        pma = tuple(
            PMAEntry.from_mapping(entry, index=index)
            if isinstance(entry, Mapping)
            else entry
            for index, entry in enumerate(data["pma"])
        )
        return cls(
            mode=data["mode"], debug=data["debug"], pmp=pmp, pma=pma
        )


@dataclass(frozen=True)
class Request:
    """The complete REQ side of one stable input group."""

    addr: int = 0
    cmd: int = 0

    def __post_init__(self):
        _check_int("addr", self.addr, REQUEST_ADDR_WIDTH)
        _check_int("cmd", self.cmd, REQUEST_CMD_WIDTH)

    @classmethod
    def from_mapping(cls, mapping):
        data = validate_fields(mapping, ("addr", "cmd"), label="Request")
        return cls(addr=data["addr"], cmd=data["cmd"])


@dataclass(frozen=True)
class Response:
    """The five response bits sampled together plus this run's sampled widths."""

    ld: int
    st: int
    instr: int
    mmio: int
    atomic: int
    widths: tuple = SPEC_RESPONSE_WIDTHS

    def __post_init__(self):
        for name in RESPONSE_NAMES:
            _check_int(name, getattr(self, name), 1)
        widths = tuple(self.widths)
        if len(widths) != len(RESPONSE_NAMES):
            raise ValueError(
                "widths must contain one sampled width per response field"
            )
        for name, width in zip(RESPONSE_NAMES, widths):
            if type(width) is not int or width < 0:
                raise ValueError(
                    f"sampled width for {name!r} must be a non-negative int, "
                    f"got {width!r}"
                )
        object.__setattr__(self, "widths", widths)

    def as_tuple(self):
        return tuple(int(getattr(self, name)) for name in RESPONSE_NAMES)

    def as_dict(self):
        return {name: int(getattr(self, name)) for name in RESPONSE_NAMES}

    def widths_dict(self):
        return dict(zip(RESPONSE_NAMES, self.widths))

    @property
    def sampled_widths(self):
        return self.widths


class TransactionStateError(RuntimeError):
    """Raised when the four transaction lifecycle events occur out of order."""


@dataclass
class Transaction:
    """One stable input group and its issued/accepted/responded/finished state."""

    request: Request
    config: EnvironmentConfig
    issued: bool = True
    accepted: bool = False
    responded: bool = False
    finished: bool = False
    response: Optional[Response] = None
    expected: Optional[dict] = None
    state: Optional[dict] = None

    def mark_accepted(self):
        if not self.issued or self.accepted:
            raise TransactionStateError(
                "transaction must be issued exactly once before acceptance"
            )
        self.accepted = True
        return self

    def mark_responded(self, response):
        if not isinstance(response, Response):
            raise TypeError("response must be a Response")
        if not self.accepted:
            raise TransactionStateError(
                "cannot return a response before request acceptance"
            )
        if self.responded:
            raise TransactionStateError(
                "one stable input group produces exactly one response"
            )
        self.response = response
        self.responded = True
        return self

    def mark_finished(self):
        if not self.accepted:
            raise TransactionStateError(
                "cannot finish before request acceptance"
            )
        if not self.responded:
            raise TransactionStateError(
                "cannot finish before response is returned"
            )
        self.finished = True
        return self

    @property
    def outstanding(self):
        return self.issued and not self.finished

    @property
    def awaiting_response(self):
        return self.accepted and not self.responded

    def expected_tuple(self):
        if self.expected is None:
            raise TransactionStateError("no independent expectation recorded")
        return tuple(int(self.expected[name]) for name in RESPONSE_NAMES)

    def check(self, ut_check, matrix_id):
        """Compare the returned response against the independent expectation."""
        if not self.responded or self.response is None:
            raise TransactionStateError("no response available for comparison")
        if ut_check is None:
            raise RuntimeError("ut_check fixture is required for comparison")
        ut_check(
            matrix_id,
            expected=self.expected_tuple(),
            actual=self.response.as_tuple(),
        )
        return self


@dataclass(frozen=True)
class FinishReport:
    """Conservation summary returned by the environment's finish check."""

    issued: int
    accepted: int
    responded: int
    finished: int
    outstanding: int
    ok: bool


def build_config(mode=0, debug=0, pmp_overrides=None, pma_overrides=None):
    """Build a 32-entry environment config with explicit index overrides."""
    pmp = [PMPEntry() for _ in range(PMP_COUNT)]
    pma = [PMAEntry() for _ in range(PMA_COUNT)]
    for index, entry in (pmp_overrides or {}).items():
        if type(index) is not int or not 0 <= index < PMP_COUNT:
            raise ValueError(f"PMP override index out of range: {index!r}")
        if not isinstance(entry, PMPEntry):
            raise TypeError("pmp_overrides must contain PMPEntry objects")
        pmp[index] = entry
    for index, entry in (pma_overrides or {}).items():
        if type(index) is not int or not 0 <= index < PMA_COUNT:
            raise ValueError(f"PMA override index out of range: {index!r}")
        if not isinstance(entry, PMAEntry):
            raise TypeError("pma_overrides must contain PMAEntry objects")
        pma[index] = entry
    return EnvironmentConfig(mode=mode, debug=debug, pmp=tuple(pmp), pma=tuple(pma))


MINIMAL_REQUEST = Request(addr=0, cmd=0)
MINIMAL_CONFIG = EnvironmentConfig()
MINIMAL_EXPECTED = Response(ld=1, st=0, instr=0, mmio=1, atomic=0)


def minimal_transaction():
    """Return the minimal legal request/config pair for basic API tests.

    With all 32 PMP/PMA entries disabled (cfg_a=0), mode=0 (H=0) and cmd=0,
    P-MATCH gives PMP default R/W/X=H=0 and PMA miss all-zero C/T=0; P-RESP
    then gives ld=~R=1, st=0, instr=0, mmio=~C=1, atomic=T=0.  This fixed
    answer is an independent criterion that does not need the reference model.
    """
    return MINIMAL_REQUEST, MINIMAL_CONFIG


__all__ = [
    "EnvironmentConfig",
    "FinishReport",
    "MINIMAL_CONFIG",
    "MINIMAL_EXPECTED",
    "MINIMAL_REQUEST",
    "PMAEntry",
    "PMA_ENTRY_FIELDS",
    "PMA_COUNT",
    "PMPEntry",
    "PMP_ENTRY_FIELDS",
    "PMP_COUNT",
    "RESPONSE_NAMES",
    "RESPONSE_WIDTHS",
    "Response",
    "Request",
    "SPEC_RESPONSE_WIDTHS",
    "Transaction",
    "TransactionStateError",
    "build_config",
    "minimal_transaction",
    "validate_fields",
]
