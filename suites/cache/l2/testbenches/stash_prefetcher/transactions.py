"""Leaf stimulus and receipts. UID and epoch are test identities."""

from collections.abc import Mapping
from dataclasses import dataclass


def uint(name, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer")


def bit(name, value):
    if type(value) is not bool:
        raise ValueError(f"{name} must be bool")


def unique_uids(name, values):
    for uid in values:
        uint(name, uid, 64)
    if len(set(values)) != len(values):
        raise ValueError(f"{name}s must be unique")


@dataclass(frozen=True, slots=True)
class Hint:
    """Plan for one input edge, including deliberate leaf-level diagnostics."""

    addr: int
    uid: int | None = None
    valid: bool = True
    enabled: bool = True
    expected_id: int | None = None
    expected_addr: int | None = None

    def __post_init__(self):
        uint("hint address", self.addr, 64)
        bit("hint valid", self.valid)
        bit("hint enable", self.enabled)
        if self.uid is not None:
            uint("UID", self.uid, 64)
        elif self.valid and self.enabled:
            raise ValueError("a qualifying hint requires a planned UID")
        if self.expected_id is not None:
            uint("expected request ID", self.expected_id, 12)
        if self.expected_addr is not None:
            uint("expected request address", self.expected_addr, 48)

    def validate_representative(self):
        """Admit the documented aligned leaf sample with a full expected ID."""
        if not (self.valid and self.enabled):
            raise ValueError("offer requires a valid and enabled hint")
        uint("representative address", self.addr, 48)
        if self.addr % 64:
            raise ValueError("representative address must be 64-byte aligned")
        if self.expected_id is None or self.expected_id >= 16:
            raise ValueError("offer requires an expected leaf ID in [0, 15]")
        if self.expected_addr is not None and self.expected_addr != self.addr:
            raise ValueError("representative expected address must equal the planned address")


@dataclass(frozen=True, slots=True)
class SampledHint:
    """Qualified hint observed at the leaf input, which has no ready pin."""

    uid: int
    epoch: int
    cycle: int
    addr: int


@dataclass(frozen=True, slots=True)
class Accepted:
    """Checked transfer on the TxReq valid/ready rising edge."""

    uid: int
    epoch: int
    generation: int
    cycle: int
    txn_id: int
    fields: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class ResponseProbe:
    """An explicit leaf diagnostic with no permission to consume a UID."""

    txn_id: int
    valid: bool = False

    def __post_init__(self):
        uint("probe ID", self.txn_id, 12)
        bit("probe valid", self.valid)


@dataclass(frozen=True, slots=True)
class Cycle:
    """All simultaneous drive roles and any predeclared restrictions."""

    hint: Hint | None = None
    tx_ready: bool = True
    response: Accepted | ResponseProbe | None = None
    accept_uid: int | None = None
    forbid_tx: bool = False
    candidate_drops: tuple[int, ...] = ()

    def __post_init__(self):
        bit("request ready", self.tx_ready)
        bit("forbid request", self.forbid_tx)
        if self.hint is not None and not isinstance(self.hint, Hint):
            raise TypeError("hint must be Hint")
        if self.response is not None and not isinstance(self.response, (Accepted, ResponseProbe)):
            raise TypeError("response must be a checked Accepted receipt or a ResponseProbe")
        if self.accept_uid is not None:
            uint("expected accepting UID", self.accept_uid, 64)
            if not self.tx_ready or self.forbid_tx:
                raise ValueError("expected request acceptance requires TX permission")
        if not isinstance(self.candidate_drops, tuple):
            raise TypeError("candidate drop UIDs must be a tuple")
        unique_uids("candidate drop UID", self.candidate_drops)
        if self.accept_uid is not None and self.accept_uid in self.candidate_drops:
            raise ValueError("the same UID cannot be accepted and dropped")

    @property
    def response_id(self):
        return 0 if self.response is None else self.response.txn_id

    @property
    def response_valid(self):
        if isinstance(self.response, ResponseProbe):
            return self.response.valid
        return self.response is not None
