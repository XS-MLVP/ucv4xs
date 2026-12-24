"""Upstream producer stand-in for the legal ingress domain.

This is a Mock only in the sense used by the environment stage: it is the
producer that feeds ingress, not a replacement DUT.  It never writes an egress
pin and never fabricates ingress ready (ready is a DUT output).

Legal-domain obligations from the verification spec:

* input valid/bits may be asserted per lane but must be held unchanged while
  the lane is not accepted (SC-ACCEPT-EMPTY / SC-ACCEPT-BLOCKED);
* the all-fire request is an environment obligation, so a high request is only
  produced when all eight egress lanes are valid and ready
  (RQ-ALLFIRE-ENV / O10);
* an illegal high is surfaced as `IllegalAllFireError` and is never counted as
  a DUT PASS or FAIL (SC-ALLFIRE-ILLEGAL-PROBE).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Tuple

from .model import all_fire_is_legal
from .transactions import (
    LANES,
    EnvContractError,
    IllegalAllFireError,
    Payload,
    check_payload_shape,
    require_lane,
)


class MockContractError(EnvContractError):
    """The producer request violates the hold/identity contract."""


@dataclass(frozen=True, slots=True)
class Offered:
    uid: int
    lane: int
    bits: Payload


@dataclass
class UpstreamMock:
    """Holds per-lane requests until the DUT accepts them."""

    lane_fields: Tuple[Tuple[str, ...], ...]
    _pending: Dict[int, Offered] = field(default_factory=dict)
    _next_uid: int = 0
    offered: List[Offered] = field(default_factory=list)
    accepted: List[Offered] = field(default_factory=list)
    cancelled: List[Offered] = field(default_factory=list)

    def offer(self, lane: int, bits: Mapping[str, int], uid: int | None = None) -> Offered:
        lane = require_lane(lane)
        if lane in self._pending:
            raise MockContractError(
                f"lane {lane} already holds uid {self._pending[lane].uid}; "
                "the producer must keep it stable until accepted"
            )
        payload = check_payload_shape(
            self.lane_fields[lane], lane, bits, error_cls=MockContractError
        )
        if uid is None:
            uid = self._next_uid
        self._next_uid = max(self._next_uid, int(uid) + 1)
        record = Offered(uid=int(uid), lane=lane, bits=payload)
        self._pending[lane] = record
        self.offered.append(record)
        return record

    def pending(self, lane: int) -> Offered | None:
        return self._pending.get(lane)

    @property
    def pending_mask(self) -> int:
        return sum(1 << lane for lane in self._pending)

    def pending_mask_lanes(self) -> Tuple[int, ...]:
        """Return the lane indices that still hold an unaccepted request."""
        return tuple(sorted(self._pending))

    @property
    def outstanding(self) -> Tuple[Offered, ...]:
        return tuple(self._pending[lane] for lane in sorted(self._pending))

    def clear(self) -> None:
        self._pending.clear()

    def drop(self, lane: int, reason: str = "") -> Offered | None:
        """Remove a request only on an explicit, contract-allowed cancel."""
        record = self._pending.pop(lane, None)
        if record is not None:
            self.cancelled.append(record)
        return record

    def vectors(self) -> Tuple[Tuple[int, ...], Tuple[Payload, ...]]:
        """Return the legal in_valid/in_bits to drive for the next edge."""
        valid: List[int] = []
        bits: List[Payload] = []
        for lane in range(LANES):
            record = self._pending.get(lane)
            if record is None:
                valid.append(0)
                bits.append({name: 0 for name in self.lane_fields[lane]})
            else:
                valid.append(1)
                bits.append(dict(record.bits))
        return tuple(valid), tuple(bits)

    def on_edge(self, accepted_lanes: Tuple[int, ...]) -> None:
        """Retire exactly the lanes whose valid & ready fired on this edge."""
        for lane in accepted_lanes:
            if not (0 <= lane < LANES):
                raise MockContractError(f"accepted lane {lane} is out of range")
            record = self._pending.get(lane)
            if record is None:
                raise MockContractError(
                    f"lane {lane} reported accepted without an outstanding request"
                )
            del self._pending[lane]
            self.accepted.append(record)

    @staticmethod
    def all_fire_request(desired: int, out_valid_mask: int, out_ready_mask: int) -> int:
        """Return the legal all-fire level, or raise for an illegal request."""
        desired = int(desired) & 1
        if not desired:
            return 0
        if not all_fire_is_legal(1, out_valid_mask, out_ready_mask):
            raise IllegalAllFireError(
                "io_outAllFire=1 requires all 8 egress lanes valid&ready; "
                f"valid=0x{int(out_valid_mask) & 0xFF:02x} "
                f"ready=0x{int(out_ready_mask) & 0xFF:02x}"
            )
        return 1
