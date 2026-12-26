"""Peripheral stand-ins (mocks) for the PTW environment.

Each mock owns a disjoint set of DUT input pins (see ``owned_pins``) and
reacts to observed DUT requests on the clock edges advanced by ``PtwEnv``.
Mocks only model external protocol behaviour (ready/valid timing and payload
delivery); they never compute the DUT's expected result.
"""

from __future__ import annotations

from collections import deque
from typing import Any, Callable, Iterable

from suites.memblock.mmu.testbenches.ptw.transactions import (
    BitmapRequest,
    HRequest,
    HResponse,
    LlTransfer,
    MemRequest,
    PtwResponse,
)


def _val(snapshot: Any, name: str) -> int:
    return snapshot[name].as_int()


def _policy(value: Any, *args: Any) -> int:
    if callable(value):
        return int(value(*args))
    return int(value)


H_RESP_PINS = (
    "io_hptw_resp_bits_h_resp_entry_tag",
    "io_hptw_resp_bits_h_resp_entry_vmid",
    "io_hptw_resp_bits_h_resp_entry_n",
    "io_hptw_resp_bits_h_resp_entry_pbmt",
    "io_hptw_resp_bits_h_resp_entry_ppn",
    "io_hptw_resp_bits_h_resp_entry_perm_d",
    "io_hptw_resp_bits_h_resp_entry_perm_a",
    "io_hptw_resp_bits_h_resp_entry_perm_x",
    "io_hptw_resp_bits_h_resp_entry_perm_w",
    "io_hptw_resp_bits_h_resp_entry_perm_r",
    "io_hptw_resp_bits_h_resp_entry_level",
    "io_hptw_resp_bits_h_resp_gpf",
    "io_hptw_resp_bits_h_resp_gaf",
)


class MockMem:
    """Memory responder for the DUT MEM request/response channel."""

    owned_pins = (
        "io_mem_req_ready",
        "io_mem_resp_valid",
        "io_mem_resp_bits",
        "io_mem_mask",
    )

    def __init__(
        self,
        *,
        read_fn: Callable[[int], int] | None = None,
        default_data: int = 0,
        latency: int = 1,
        ready_policy: Any = 1,
        mask_policy: Any = 0,
    ) -> None:
        if latency < 1:
            raise ValueError("MEM response latency must be at least 1 cycle")
        self.read_fn = read_fn if read_fn is not None else (lambda _addr: default_data)
        self.latency = latency
        self.ready_policy = ready_policy
        self.mask_policy = mask_policy
        self.pending: deque[dict[str, int]] = deque()
        self.extra_responses: deque[dict[str, int]] = deque()
        self._driving_resp: dict[str, int] | None = None
        self.held_bits = 0

    def set_read_fn(self, read_fn: Callable[[int], int]) -> None:
        self.read_fn = read_fn

    def set_memory(self, mapping: dict[int, int], default: int = 0) -> None:
        self.read_fn = lambda addr: mapping.get(addr, default)

    def inject_response(self, data: int, due_edge: int) -> None:
        """Drive a response at ``due_edge`` even without a matching request."""
        self.extra_responses.append({"due_edge": due_edge, "data": data & ((1 << 64) - 1)})

    def collect(self, env: Any, live: Any, edge_index: int) -> dict[str, int]:
        addr = _val(live, "io_mem_req_bits_addr")
        ready = _policy(self.ready_policy, addr)
        mask = _policy(self.mask_policy, edge_index)
        resp_valid = 0
        self._driving_resp = None
        if self.extra_responses and self.extra_responses[0]["due_edge"] <= edge_index:
            item = self.extra_responses.popleft()
            self._driving_resp = item
            self.held_bits = item["data"]
            resp_valid = 1
        elif self.pending and self.pending[0]["due_edge"] <= edge_index:
            item = self.pending.popleft()
            self._driving_resp = item
            self.held_bits = item["data"]
            resp_valid = 1
        return {
            "io_mem_req_ready": ready,
            "io_mem_resp_valid": resp_valid,
            "io_mem_resp_bits": self.held_bits,
            "io_mem_mask": mask,
        }

    def commit(self, env: Any, pre: Any, driven: dict[str, int], edge_index: int) -> None:
        if _val(pre, "io_mem_req_valid") and driven["io_mem_req_ready"]:
            addr = _val(pre, "io_mem_req_bits_addr")
            data = int(self.read_fn(addr)) & ((1 << 64) - 1)
            req = MemRequest(addr=addr)
            env.log_mem_request(edge_index, req, data)
            self.pending.append(
                {"due_edge": edge_index + self.latency, "data": data, "addr": addr}
            )
        if self._driving_resp is not None:
            item = self._driving_resp
            env.log_mem_response(edge_index, item["data"], item.get("addr"))
            self._driving_resp = None


class MockH:
    """Two-stage (H) translator responder."""

    owned_pins = (
        "io_hptw_req_ready",
        "io_hptw_resp_valid",
        *H_RESP_PINS,
    )

    def __init__(
        self,
        *,
        responses: Iterable[HResponse] | None = None,
        default_response: HResponse | None = None,
        latency: int = 1,
        ready_policy: Any = 1,
    ) -> None:
        if latency < 1:
            raise ValueError("H response latency must be at least 1 cycle")
        self.response_queue: deque[HResponse] = deque(responses or ())
        self.default_response = default_response or HResponse()
        self.latency = latency
        self.ready_policy = ready_policy
        self.pending: deque[dict[str, Any]] = deque()
        self.extra_responses: deque[dict[str, Any]] = deque()
        self._driving_resp: HResponse | None = None
        self.held_response = HResponse()

    def enqueue_response(self, response: HResponse) -> None:
        self.response_queue.append(response)

    def inject_response(self, response: HResponse, due_edge: int) -> None:
        self.extra_responses.append({"due_edge": due_edge, "response": response})

    def collect(self, env: Any, live: Any, edge_index: int) -> dict[str, int]:
        ready = _policy(self.ready_policy, edge_index)
        resp_valid = 0
        self._driving_resp = None
        response = None
        if self.extra_responses and self.extra_responses[0]["due_edge"] <= edge_index:
            response = self.extra_responses.popleft()["response"]
        elif self.pending and self.pending[0]["due_edge"] <= edge_index:
            response = self.pending.popleft()["response"]
        if response is not None:
            self._driving_resp = response
            self.held_response = response
            resp_valid = 1
        result = {
            "io_hptw_req_ready": ready,
            "io_hptw_resp_valid": resp_valid,
        }
        result.update(self.held_response.encode())
        return result

    def commit(self, env: Any, pre: Any, driven: dict[str, int], edge_index: int) -> None:
        if _val(pre, "io_hptw_req_valid") and driven["io_hptw_req_ready"]:
            req = HRequest.from_snapshot(pre)
            env.log_h_request(edge_index, req)
            response = self.response_queue.popleft() if self.response_queue else self.default_response
            self.pending.append(
                {"due_edge": edge_index + self.latency, "response": response}
            )
        if self._driving_resp is not None:
            env.log_h_response(edge_index, self._driving_resp)
            self._driving_resp = None


class MockBitmap:
    """Bitmap checker responder for the DUT BM request/response channel."""

    owned_pins = (
        "io_bitmap_req_ready",
        "io_bitmap_resp_valid",
        "io_bitmap_resp_bits_cf",
    )

    def __init__(
        self,
        *,
        cf_values: Iterable[int] | None = None,
        default_cf: int = 0,
        latency: int = 1,
        ready_policy: Any = 1,
    ) -> None:
        if latency < 1:
            raise ValueError("BM response latency must be at least 1 cycle")
        self.cf_queue: deque[int] = deque(cf_values or ())
        self.default_cf = default_cf
        self.latency = latency
        self.ready_policy = ready_policy
        self.pending: deque[dict[str, Any]] = deque()
        self._driving_resp: dict[str, int] | None = None
        self.held_cf = 0

    def enqueue_cf(self, cf: int) -> None:
        self.cf_queue.append(int(cf) & 1)

    def collect(self, env: Any, live: Any, edge_index: int) -> dict[str, int]:
        ready = _policy(self.ready_policy, edge_index)
        resp_valid = 0
        self._driving_resp = None
        if self.pending and self.pending[0]["due_edge"] <= edge_index:
            item = self.pending[0]
            resp_valid = 1
            self.held_cf = item["cf"]
            self._driving_resp = item
        return {
            "io_bitmap_req_ready": ready,
            "io_bitmap_resp_valid": resp_valid,
            "io_bitmap_resp_bits_cf": self.held_cf,
        }

    def commit(self, env: Any, pre: Any, driven: dict[str, int], edge_index: int) -> None:
        if _val(pre, "io_bitmap_req_valid") and driven["io_bitmap_req_ready"]:
            req = BitmapRequest.from_snapshot(pre)
            env.log_bitmap_request(edge_index, req)
            cf = self.cf_queue.popleft() if self.cf_queue else self.default_cf
            self.pending.append({"due_edge": edge_index + self.latency, "cf": cf})
        if self._driving_resp is not None and _val(pre, "io_bitmap_resp_ready"):
            env.log_bitmap_response(edge_index, self._driving_resp["cf"])
            self.pending.popleft()
            self._driving_resp = None


class MockPmp:
    """Protection checker response source (no handshake)."""

    owned_pins = (
        "io_pmp_resp_ld",
        "io_pmp_resp_mmio",
    )

    def __init__(self, *, ld: int = 0, mmio: int = 0, policy: Callable[[int], tuple[int, int]] | None = None) -> None:
        self.ld = int(ld)
        self.mmio = int(mmio)
        self.policy = policy

    def set_response(self, *, ld: int = 0, mmio: int = 0) -> None:
        self.ld = int(ld)
        self.mmio = int(mmio)
        self.policy = None

    def set_policy(self, policy: Callable[[int], tuple[int, int]]) -> None:
        self.policy = policy

    def collect(self, env: Any, live: Any, edge_index: int) -> dict[str, int]:
        ld, mmio = self.ld, self.mmio
        if self.policy is not None:
            addr = _val(live, "io_pmp_req_bits_addr")
            ld, mmio = self.policy(addr)
        return {
            "io_pmp_resp_ld": int(ld) & 1,
            "io_pmp_resp_mmio": int(mmio) & 1,
        }

    def commit(self, env: Any, pre: Any, driven: dict[str, int], edge_index: int) -> None:
        return None


class MockLLConsumer:
    """LLPTW handoff consumer that controls io_llptw_ready."""

    owned_pins = ("io_llptw_ready",)

    def __init__(self, *, ready_policy: Any = 1) -> None:
        self.ready_policy = ready_policy

    def collect(self, env: Any, live: Any, edge_index: int) -> dict[str, int]:
        return {"io_llptw_ready": _policy(self.ready_policy, edge_index)}

    def commit(self, env: Any, pre: Any, driven: dict[str, int], edge_index: int) -> None:
        if _val(pre, "io_llptw_valid") and driven["io_llptw_ready"]:
            env.log_ll_transfer(edge_index, LlTransfer.from_snapshot(pre))


class MockRespConsumer:
    """Response consumer that controls io_resp_ready."""

    owned_pins = ("io_resp_ready",)

    def __init__(self, *, ready_policy: Any = 1) -> None:
        self.ready_policy = ready_policy

    def collect(self, env: Any, live: Any, edge_index: int) -> dict[str, int]:
        return {"io_resp_ready": _policy(self.ready_policy, edge_index)}

    def commit(self, env: Any, pre: Any, driven: dict[str, int], edge_index: int) -> None:
        if _val(pre, "io_resp_valid") and driven["io_resp_ready"]:
            env.log_response(edge_index, PtwResponse.from_snapshot(pre))
