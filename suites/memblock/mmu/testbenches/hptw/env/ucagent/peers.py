"""External peer responders for the HPTW interfaces.

These are environment-side generators for the memory, PMP, bitmap and WAY
responses.  They only compute response values; the single pin driver writes
every input pin.  Protocol timing follows HPTW/component_spec.md:
- PMP answers combinationally for the current request address.
- Memory returns D after an accepted M read and holds it until the next read
  accept or the end/cancel of the current request; WAY follows D by one cycle.
- Bitmap accepts B and returns BR, holding BR until the DUT accepts it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional


@dataclass(frozen=True)
class MemoryResponse:
    addr: int
    pte: int
    way: int


class PmpResponder:
    """Combinational PMP policy responder."""

    def __init__(self):
        self._policy: Callable[[int], tuple[int, int]] = lambda addr: (0, 0)

    def set_policy(self, policy: Callable[[int], tuple[int, int]]):
        if not callable(policy):
            raise TypeError("PMP policy must be callable")
        self._policy = policy

    def deny_load(self, start: int, end: int):
        """Deny loads whose address lies in [start, end]."""
        previous = self._policy

        def policy(addr):
            if start <= addr <= end:
                return (1, 0)
            return previous(addr)

        self._policy = policy

    def deny_mmio(self, start: int, end: int):
        """Report MMIO for addresses in [start, end]."""
        previous = self._policy

        def policy(addr):
            if start <= addr <= end:
                return (0, 1)
            return previous(addr)

        self._policy = policy

    def reset(self):
        self._policy = lambda addr: (0, 0)

    def respond(self, addr: int) -> tuple[int, int]:
        ld, mmio = self._policy(addr)
        return (1 if ld else 0, 1 if mmio else 0)


class MemoryResponder:
    """Responds to accepted M reads with D and WAY values."""

    def __init__(self, *, reader=None, way_fn=None, latency: int = 1, req_ready: int = 1):
        if latency < 1:
            raise ValueError("memory response latency must be at least one cycle")
        self.reader = reader or (lambda addr: 0)
        self.way_fn = way_fn or (lambda addr: 0)
        self.latency = latency
        self.req_ready = req_ready
        self._pending = None
        self._held: Optional[MemoryResponse] = None
        self.accepted_reads = []

    def set_reader(self, reader: Callable[[int], int]):
        if not callable(reader):
            raise TypeError("memory reader must be callable")
        self.reader = reader

    def set_way(self, way_fn: Callable[[int], int]):
        if not callable(way_fn):
            raise TypeError("way function must be callable")
        self.way_fn = way_fn

    def set_map(self, mapping: dict, default: int = 0):
        table = dict(mapping)
        self.reader = lambda addr: table.get(addr, default)

    def on_m_handshake(self, addr: int, edge_index: int):
        self._held = None
        self._pending = (edge_index + self.latency, addr)
        self.accepted_reads.append((edge_index, addr))

    def stage(self, upcoming_edge: int):
        if self._pending is not None and self._pending[0] <= upcoming_edge:
            due, addr = self._pending
            self._pending = None
            self._held = MemoryResponse(
                addr=addr, pte=int(self.reader(addr)), way=int(self.way_fn(addr))
            )
        return {
            "req_ready": self.req_ready,
            "resp_valid": 1 if self._held is not None else 0,
            "resp_bits": self._held.pte if self._held is not None else 0,
        }

    def way_value(self) -> int:
        return self._held.way if self._held is not None else 0

    def current_response(self) -> Optional[MemoryResponse]:
        return self._held

    def clear(self):
        self._pending = None
        self._held = None


class BitmapResponder:
    """Accepts B requests and returns BR responses."""

    def __init__(self, *, cf_fn=None, latency: int = 1, req_ready: int = 1):
        if latency < 1:
            raise ValueError("bitmap response latency must be at least one cycle")
        self.cf_fn = cf_fn or (lambda payload: 0)
        self.latency = latency
        self.req_ready = req_ready
        self._pending = None
        self._held = None
        self.accepted_requests = []

    def set_cf(self, cf_fn):
        if callable(cf_fn):
            self.cf_fn = cf_fn
        else:
            value = int(cf_fn)
            self.cf_fn = lambda payload: value

    def on_b_handshake(self, payload: dict, edge_index: int):
        self._held = None
        self._pending = (edge_index + self.latency, int(self.cf_fn(payload)))
        self.accepted_requests.append((edge_index, dict(payload)))

    def stage(self, upcoming_edge: int):
        if self._pending is not None and self._pending[0] <= upcoming_edge:
            _, cf = self._pending
            self._pending = None
            self._held = {"cf": cf}
        return {
            "req_ready": self.req_ready,
            "resp_valid": 1 if self._held is not None else 0,
            "resp_cf": self._held["cf"] if self._held is not None else 0,
        }

    def on_br_handshake(self):
        self._held = None

    def clear(self):
        self._pending = None
        self._held = None
