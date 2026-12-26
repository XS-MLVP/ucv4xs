"""Transaction records and legal-value validation for InstrUncacheBuffer.

The DUT has no transaction tags: identity is assigned by the environment in
offer order and travels only through the independent ledger.  The A and D
channels preserve order, so the monitor matches each observed output to the
oldest accepted expectation; it never derives identity from returned data.

Widths follow the real exported ports in `env/bundle.py`.  Constructors reject
out-of-range encodings so illegal values cannot silently wrap into the DUT.
"""

from dataclasses import dataclass
from typing import Any


def _require_int(name: str, value: Any, width: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name} must fit in {width} unsigned bits, got {value!r}")


@dataclass(frozen=True)
class ARequest:
    """One upstream A request offered at auto_in_a."""

    uid: int
    address: int
    user_memPageType_NC: int = 0
    user_memBackType_MM: int = 0

    def __post_init__(self) -> None:
        if type(self.uid) is not int or self.uid < 0:
            raise ValueError(f"A uid must be a non-negative int, got {self.uid!r}")
        _require_int("A address", self.address, 48)
        _require_int("A user_memPageType_NC", self.user_memPageType_NC, 1)
        _require_int("A user_memBackType_MM", self.user_memBackType_MM, 1)

    def to_drive_fields(self) -> dict[str, Any]:
        return {
            "valid": 1,
            "bits": {
                "address": self.address,
                "user_memPageType_NC": self.user_memPageType_NC,
                "user_memBackType_MM": self.user_memBackType_MM,
            },
        }

    @staticmethod
    def idle_fields() -> dict[str, Any]:
        return {
            "valid": 0,
            "bits": {
                "address": 0,
                "user_memPageType_NC": 0,
                "user_memBackType_MM": 0,
            },
        }

    def expectation(self) -> "AExpectation":
        # R-A-FIELDS (inferred): exported address/user pass through and the
        # generated top level exports constant param=0 and corrupt=0.
        return AExpectation(
            uid=self.uid,
            address=self.address,
            user_memPageType_NC=self.user_memPageType_NC,
            user_memBackType_MM=self.user_memBackType_MM,
            param=0,
            corrupt=0,
        )


@dataclass(frozen=True)
class AExpectation:
    """Independent expected observable A output fields for one accepted uid."""

    uid: int
    address: int
    user_memPageType_NC: int
    user_memBackType_MM: int
    param: int
    corrupt: int

    def payload(self) -> dict[str, int]:
        return {
            "address": self.address,
            "user_memPageType_NC": self.user_memPageType_NC,
            "user_memBackType_MM": self.user_memBackType_MM,
            "param": self.param,
            "corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class AObservation:
    """Observed exported A output fields at one delivery handshake."""

    address: int
    user_memPageType_NC: int
    user_memBackType_MM: int
    param: int
    corrupt: int

    def payload(self) -> dict[str, int]:
        return {
            "address": self.address,
            "user_memPageType_NC": self.user_memPageType_NC,
            "user_memBackType_MM": self.user_memBackType_MM,
            "param": self.param,
            "corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class ADelivery:
    """Completed A delivery matched to the oldest accepted uid."""

    uid: int
    address: int
    user_memPageType_NC: int
    user_memBackType_MM: int
    param: int
    corrupt: int
    tick: int
    latency_cycles: int
    wait_cycles: int
    delivery_count: int


@dataclass(frozen=True)
class DRequest:
    """One downstream D response offered at auto_out_d."""

    did: int
    source: int
    denied: int
    data: int
    corrupt: int
    opcode: int = 0
    param: int = 0
    size: int = 0
    sink: int = 0

    def __post_init__(self) -> None:
        if type(self.did) is not int or self.did < 0:
            raise ValueError(f"D did must be a non-negative int, got {self.did!r}")
        _require_int("D source", self.source, 1)
        _require_int("D denied", self.denied, 1)
        _require_int("D data", self.data, 64)
        _require_int("D corrupt", self.corrupt, 1)
        _require_int("D opcode", self.opcode, 4)
        _require_int("D param", self.param, 2)
        _require_int("D size", self.size, 2)
        _require_int("D sink", self.sink, 1)

    def to_drive_fields(self) -> dict[str, Any]:
        return {
            "valid": 1,
            "bits": {
                "opcode": self.opcode,
                "param": self.param,
                "size": self.size,
                "source": self.source,
                "sink": self.sink,
                "denied": self.denied,
                "data": self.data,
                "corrupt": self.corrupt,
            },
        }

    @staticmethod
    def idle_fields() -> dict[str, Any]:
        return {
            "valid": 0,
            "bits": {
                "opcode": 0,
                "param": 0,
                "size": 0,
                "source": 0,
                "sink": 0,
                "denied": 0,
                "data": 0,
                "corrupt": 0,
            },
        }

    def expectation(self) -> "DExpectation":
        # R-D-FIELDS (inferred): exported source/denied/data/corrupt pass
        # through; unexported opcode/param/size/sink stay an observation gap.
        return DExpectation(
            did=self.did,
            source=self.source,
            denied=self.denied,
            data=self.data,
            corrupt=self.corrupt,
        )


@dataclass(frozen=True)
class DExpectation:
    """Independent expected observable D output fields for one accepted did."""

    did: int
    source: int
    denied: int
    data: int
    corrupt: int

    def payload(self) -> dict[str, int]:
        return {
            "source": self.source,
            "denied": self.denied,
            "data": self.data,
            "corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class DObservation:
    """Observed exported D output fields at one implicit delivery cycle."""

    source: int
    denied: int
    data: int
    corrupt: int

    def payload(self) -> dict[str, int]:
        return {
            "source": self.source,
            "denied": self.denied,
            "data": self.data,
            "corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class DDelivery:
    """Completed D delivery matched to the oldest accepted did."""

    did: int
    source: int
    denied: int
    data: int
    corrupt: int
    tick: int
    latency_cycles: int
    accept_run: int
    delivery_count: int
