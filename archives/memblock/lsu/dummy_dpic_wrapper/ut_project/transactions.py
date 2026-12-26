"""Transaction and immutable observation types for DummyDPICWrapper_LrScEvent.

The DUT has only input ports and no output ports. LrScRequest describes the
per-edge input stimulus; InputEdgeObservation is the immutable snapshot of all
physical input pins captured by the input monitor at a clock rising edge. It is
NOT a DPI-call or output observation (those are unavailable in the current
build; see env.dpi_observation_available).

Transaction API semantics (verification spec section 8):
- Request issue: LrScRequest fields are validated at construction and driven
  through env.offer()/env.exchange() by the single request driver before the
  clock rising edge.
- Acceptance/sampling: the DUT has no ready/valid handshake. "accepted" in
  EdgeExchange only means the rising edge was reached and the input monitor
  captured the six physical input pins; it creates no wait/response obligation.
- Response: none. The DUT has no output ports and v_difftest_LrScEvent returns
  void; the current build has no DIFFTEST DPI branch and no stub observation.
- Completion: env.finish() reconciles offered vs observed edges only; it never
  manufactures responses, reset, or extra clock cycles.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

LRSC_REQUEST_FIELDS = (
    "io_valid",
    "io_bits_valid",
    "io_bits_success",
    "io_bits_coreid",
)


def _require_bit(value: object, name: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"{name} must be 0/1, got {value!r}")


def _require_coreid(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"io_bits_coreid must be an 8-bit integer, got {type(value).__name__}"
        )
    if not 0 <= value <= 0xFF:
        raise ValueError(f"io_bits_coreid must be in 0..255, got {value!r}")
    return value


@dataclass(frozen=True, slots=True)
class LrScRequest:
    """One rising-edge request driven before the clock edge.

    Fields cover the request/driver-owned input ports. reset is controlled by
    env.reset_driver and passed explicitly to env.offer()/env.exchange();
    clock is advanced by the single Execution backend and is not part of the
    request.
    """

    io_valid: int
    io_bits_valid: int
    io_bits_success: int
    io_bits_coreid: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "io_valid", _require_bit(self.io_valid, "io_valid"))
        object.__setattr__(
            self,
            "io_bits_valid",
            _require_bit(self.io_bits_valid, "io_bits_valid"),
        )
        object.__setattr__(
            self,
            "io_bits_success",
            _require_bit(self.io_bits_success, "io_bits_success"),
        )
        object.__setattr__(
            self, "io_bits_coreid", _require_coreid(self.io_bits_coreid)
        )

    @classmethod
    def from_mapping(cls, fields: Mapping[str, object]) -> "LrScRequest":
        """Build a request from an exact field mapping.

        Unknown keys and missing required fields are rejected with the exact
        offending names instead of being ignored or filled with defaults.
        """

        if not isinstance(fields, Mapping):
            raise TypeError(
                f"LrScRequest fields must be a mapping, got {type(fields).__name__}"
            )
        present = set(fields)
        required = set(LRSC_REQUEST_FIELDS)
        unknown = sorted(present - required)
        missing = sorted(required - present)
        if unknown or missing:
            raise ValueError(
                f"LrScRequest field mismatch: unknown={unknown}, missing={missing}"
            )
        return cls(
            io_valid=fields["io_valid"],
            io_bits_valid=fields["io_bits_valid"],
            io_bits_success=fields["io_bits_success"],
            io_bits_coreid=fields["io_bits_coreid"],
        )

    def pin_values(self) -> dict[str, int]:
        return {
            "io_valid": self.io_valid,
            "io_bits_valid": self.io_bits_valid,
            "io_bits_success": self.io_bits_success,
            "io_bits_coreid": self.io_bits_coreid,
        }


@dataclass(frozen=True, slots=True)
class InputEdgeObservation:
    """Immutable snapshot of the six physical input pins at one rising edge."""

    tick: int
    phase: str
    clock: int
    reset: int
    io_valid: int
    io_bits_valid: int
    io_bits_success: int
    io_bits_coreid: int

    def pin_values(self) -> dict[str, int]:
        return {
            "clock": self.clock,
            "reset": self.reset,
            "io_valid": self.io_valid,
            "io_bits_valid": self.io_bits_valid,
            "io_bits_success": self.io_bits_success,
            "io_bits_coreid": self.io_bits_coreid,
        }


@dataclass(frozen=True, slots=True)
class EdgeExchange:
    """Result of issue plus rising-edge sampling for one offered request.

    Attribute semantics (not a ready/valid handshake):
    - issued: the request was driven before the rising edge through the single
      request driver.
    - accepted: the rising edge was reached and the input monitor captured the
      input snapshot. This is edge sampling, NOT handshake acceptance and does
      not create a wait/response obligation.
    - response: always None for this DUT (no output port, void DPI, and no DPI
      observation path in the current build).
    - settled: the offered edge and observed snapshot were reconciled by the
      environment chain checker and the pending obligation was cleared.
    """

    request: LrScRequest
    reset: int
    observation: InputEdgeObservation
    issued: bool = True
    accepted: bool = True
    response: object = None
    settled: bool = True
