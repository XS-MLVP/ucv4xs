"""PTW ToffeeUT test environment.

Responsibilities
----------------
* Bind every exported PTW port to a named ``Bundle`` using the Picker port
  metadata and verify width/direction against the real ``XData`` pins.
* Enforce single ownership of every DUT input pin (backend owns ``clock``;
  control owns reset/CSR/flush; the request driver owns REQ; each mock owns
  its own ready/response pins).
* Advance one clocked ``Execution`` (``XCommClockBackend(dut.GetXClock())``)
  and service the peripheral mocks on every cycle; tests never touch raw pins
  or call extra DUT steps inside the Execution.
* Expose a stable transaction API that separates the four events: offering a
  request (``offer_request``/``present_request``), acceptance
  (``wait_accepted``/``send_request``), receiving a response or LL handoff
  (``receive_response``/``wait_response``/``receive_ll``/``wait_ll``) and
  closing the ledger (``finish``).  Responses carry the width actually sampled
  for every read port while independent expectations keep spec precision.
"""

from __future__ import annotations

import json
from contextlib import AsyncExitStack
from typing import Any, Callable, Iterable

from toffee import (
    Bundle,
    ClockCycles,
    DriveStable,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.ptw.env.ucagent.mocks import (
    H_RESP_PINS,
    MockBitmap,
    MockH,
    MockLLConsumer,
    MockMem,
    MockPmp,
    MockRespConsumer,
)
from suites.memblock.mmu.testbenches.ptw.env.ucagent.coverage_monitor import PtwCoverageMonitor
from suites.memblock.mmu.testbenches.ptw.transactions import (
    RESP_PORT_SPEC_WIDTHS,
    HResponse,
    LlTransfer,
    PtwRequest,
    PtwResponse,
    RequestAcceptance,
    RequestOffer,
)


class PtwPortError(RuntimeError):
    """Raised when the exported ports do not match metadata/ownership."""


def _iter_metadata_leaves(node: Any, path: tuple[str, ...] = ()):
    """Yield ``(path, leaf)`` for Picker port metadata leaves.

    Picker may attach extra nested leaves to a leaf (for example ``ppn.low``
    for the separate ``ppn_low`` port), so recurse into non-metadata keys.
    """
    if not isinstance(node, dict):
        return
    meta_keys = {"High", "Low", "Pin", "_", "Layout", "Unpacked"}
    if node.get("_") is True:
        yield path, node
        for key, value in node.items():
            if key not in meta_keys and isinstance(value, dict):
                yield from _iter_metadata_leaves(value, path + (key,))
        return
    for key, value in node.items():
        yield from _iter_metadata_leaves(value, path + (key,))


def load_port_schema(dut: Any) -> dict[str, dict[str, Any]]:
    """Return flat port name -> {direction, width, pin} validated on the DUT."""
    metadata = json.loads(dut.xcfg.Metadata("ports"))
    schema: dict[str, dict[str, Any]] = {}
    for path, leaf in _iter_metadata_leaves(metadata):
        flat = "_".join(path)
        if flat in schema:
            raise PtwPortError(f"duplicate port metadata for {flat}")
        high = leaf.get("High", -1)
        low = leaf.get("Low", 0)
        width = max(1, high - low + 1) if high >= 0 else 1
        direction = leaf.get("Pin")
        if direction not in ("input", "output", "inout"):
            raise PtwPortError(f"port {flat} has unknown metadata direction {direction!r}")
        pin = getattr(dut, flat, None)
        if pin is None or not hasattr(pin, "IsInIO") or not hasattr(pin, "W"):
            raise PtwPortError(f"port metadata {flat} has no matching DUT pin")
        actual_width = max(1, pin.W())
        if actual_width != width:
            raise PtwPortError(
                f"port {flat} width mismatch: metadata {width}, actual {actual_width}"
            )
        is_in, is_out, is_bi = pin.IsInIO(), pin.IsOutIO(), pin.IsBiIO()
        if direction == "input" and not (is_in and not is_out and not is_bi):
            raise PtwPortError(f"port {flat} metadata says input but pin is not input-only")
        if direction == "output" and not (is_out and not is_in and not is_bi):
            raise PtwPortError(f"port {flat} metadata says output but pin is not output-only")
        schema[flat] = {"direction": direction, "width": width, "pin": pin}

    # Every real pin on the DUT must be covered by the metadata.
    real_pins = set()
    for attr in dir(dut):
        if attr.startswith("_"):
            continue
        try:
            value = getattr(dut, attr)
        except Exception:
            continue
        if hasattr(value, "IsInIO") and hasattr(value, "W"):
            real_pins.add(attr)
    missing = real_pins - set(schema)
    if missing:
        raise PtwPortError(f"real DUT pins missing from port metadata: {sorted(missing)}")
    return schema


MEM_INPUT_PINS = (
    "io_mem_req_ready",
    "io_mem_resp_valid",
    "io_mem_resp_bits",
    "io_mem_mask",
)
H_INPUT_PINS = (
    "io_hptw_req_ready",
    "io_hptw_resp_valid",
    *H_RESP_PINS,
)
PMP_INPUT_PINS = ("io_pmp_resp_ld", "io_pmp_resp_mmio")
BM_INPUT_PINS = (
    "io_bitmap_req_ready",
    "io_bitmap_resp_valid",
    "io_bitmap_resp_bits_cf",
)
LL_INPUT_PINS = ("io_llptw_ready",)
RESP_INPUT_PINS = ("io_resp_ready",)


def _owner_for_input(name: str) -> str:
    if name == "clock":
        return "backend"
    if name in MEM_INPUT_PINS:
        return "mem"
    if name in H_INPUT_PINS:
        return "h"
    if name in PMP_INPUT_PINS:
        return "pmp"
    if name in BM_INPUT_PINS:
        return "bitmap"
    if name in LL_INPUT_PINS:
        return "ll"
    if name in RESP_INPUT_PINS:
        return "resp"
    if name == "reset" or name == "io_sfence_valid" or name.startswith("io_csr_"):
        return "control"
    if name == "io_req_valid" or name.startswith("io_req_bits_"):
        return "req"
    raise PtwPortError(f"DUT input pin {name!r} has no declared owner")


def _bind_bundle(dut: Any, schema: dict[str, dict[str, Any]], names: Iterable[str]) -> Bundle:
    fields = {name: Field(name, width=schema[name]["width"]) for name in names}
    if not fields:
        raise PtwPortError("cannot bind an empty port group")
    return Bundle.bind(dut, fields)


class PtwEnv:
    """Clocked PTW environment with mock peripherals and observation logs.

    Toffee ``Bundle``/``Field``/``Execution``/``XCommClockBackend`` and
    ``Scoreboard`` are reused.  PTW has six concurrent responder channels
    (MEM, H, PMP, BM, LL, RESP) that must react on the same cycle the DUT
    presents a request, so the single cycle loop here services all mocks on
    every edge instead of composing per-channel Drivers that would each try
    to own clock advancement.  The loop still has exactly one advancing
    ``Execution`` and records immutable snapshots before updating state.
    """

    def __init__(
        self,
        dut: Any,
        *,
        ut_check: Callable[..., Any] | None = None,
        coverage: Any = None,
        mem: MockMem | None = None,
        h: MockH | None = None,
        bitmap: MockBitmap | None = None,
        pmp: MockPmp | None = None,
        ll: MockLLConsumer | None = None,
        resp: MockRespConsumer | None = None,
    ) -> None:
        self.dut = dut
        self.ut_check = ut_check
        self.coverage = coverage
        self.coverage_monitor = (
            PtwCoverageMonitor(groups=coverage) if coverage is not False else None
        )
        self.schema = load_port_schema(dut)

        inputs: dict[str, str] = {
            name: info["direction"]
            for name, info in self.schema.items()
            if info["direction"] == "input"
        }
        outputs: dict[str, str] = {
            name: info["direction"]
            for name, info in self.schema.items()
            if info["direction"] == "output"
        }

        self.group_names: dict[str, list[str]] = {}
        self.owner_of: dict[str, str] = {}
        for name in inputs:
            owner = _owner_for_input(name)
            if name in self.owner_of:
                raise PtwPortError(f"pin {name} claimed by both {self.owner_of[name]} and {owner}")
            self.owner_of[name] = owner
            self.group_names.setdefault(owner, []).append(name)
        if self.group_names.get("backend") != ["clock"]:
            raise PtwPortError("clock pin must be owned solely by the backend")
        for owner in ("mem", "h", "pmp", "bitmap", "ll", "resp", "control", "req"):
            if owner not in self.group_names:
                raise PtwPortError(f"input ownership group {owner!r} is empty")

        self.input_bundles: dict[str, Bundle] = {
            owner: _bind_bundle(dut, self.schema, names)
            for owner, names in self.group_names.items()
            if owner != "backend"
        }
        for bundle in self.input_bundles.values():
            for pin in bundle.values():
                pin.AsImmWrite()
        self.outputs = _bind_bundle(dut, self.schema, outputs)
        self.output_names = list(outputs)
        self.mock_live = _bind_bundle(
            dut,
            self.schema,
            ("io_mem_req_bits_addr", "io_pmp_req_bits_addr"),
        )

        self.mem = mem or MockMem()
        self.h = h or MockH()
        self.bitmap = bitmap or MockBitmap()
        self.pmp = pmp or MockPmp()
        self.ll = ll or MockLLConsumer()
        self.resp = resp or MockRespConsumer()
        self.mocks = {
            "mem": self.mem,
            "h": self.h,
            "bitmap": self.bitmap,
            "pmp": self.pmp,
            "ll": self.ll,
            "resp": self.resp,
        }
        for owner, mock in self.mocks.items():
            if set(mock.owned_pins) != set(self.group_names[owner]):
                raise PtwPortError(
                    f"mock {owner} owns {sorted(mock.owned_pins)} but env ownership group is "
                    f"{sorted(self.group_names[owner])}"
                )

        self.control: dict[str, int] = {name: 0 for name in self.group_names["control"]}
        self.pending_request: PtwRequest | None = None
        self.pending_offer: RequestOffer | None = None
        self._next_request_uid = 1
        self.edge_index = 0
        self.last_pre: Any = None
        self.last_live: Any = None
        self.trace: list[dict[str, int]] = []

        self.req_offers: list[RequestOffer] = []
        self.req_accepts: list[RequestAcceptance] = []
        self.outstanding: list[RequestAcceptance] = []
        self.unmatched_deliveries: list[dict[str, Any]] = []
        self.responses: list[dict[str, Any]] = []
        self.ll_transfers: list[dict[str, Any]] = []
        self.mem_requests: list[dict[str, Any]] = []
        self.mem_responses: list[dict[str, Any]] = []
        self.h_requests: list[dict[str, Any]] = []
        self.h_responses: list[dict[str, Any]] = []
        self.bitmap_requests: list[dict[str, Any]] = []
        self.bitmap_responses: list[dict[str, Any]] = []
        self._unread_responses: list[PtwResponse] = []
        self._unread_ll: list[LlTransfer] = []

        self._stack: AsyncExitStack | None = None
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self._scoreboard = Scoreboard("ptw")

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self) -> "PtwEnv":
        if not getattr(self.dut, "_ptw_env_clock_registered", False):
            self.dut.InitClock("clock")
            self.dut._ptw_env_clock_registered = True
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self._stack = AsyncExitStack()
        await self._stack.__aenter__()
        self.execution = await self._stack.enter_async_context(Execution(self.backend))
        self._drive_idle()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if self._stack is not None:
                await self._stack.__aexit__(exc_type, exc, tb)
        finally:
            if self.backend is not None:
                self.backend.close()
            self._stack = None
            self.backend = None
            self.execution = None

    def _idle_values(self, owner: str) -> dict[str, int]:
        return {name: 0 for name in self.group_names[owner]}

    def _drive_idle(self) -> None:
        for owner, bundle in self.input_bundles.items():
            bundle.drive(self._idle_values(owner))

    def _drive_all(self, driven: dict[str, dict[str, int]]) -> None:
        for owner, values in driven.items():
            self.input_bundles[owner].drive(values)

    def _clear_transient_mock_state(self) -> None:
        for mock in self.mocks.values():
            for attr in ("pending", "extra_responses"):
                queue = getattr(mock, attr, None)
                if queue is not None:
                    queue.clear()
            if hasattr(mock, "_driving_resp"):
                mock._driving_resp = None
            if hasattr(mock, "held_bits"):
                mock.held_bits = 0
            if hasattr(mock, "held_cf"):
                mock.held_cf = 0
            if hasattr(mock, "held_response"):
                mock.held_response = HResponse()

    async def reset(self, *, cycles: int = 2) -> None:
        """Assert asynchronous reset, release it, and restore idle inputs."""
        self._clear_transient_mock_state()
        self.pending_request = None
        self.pending_offer = None
        self.outstanding.clear()
        self.unmatched_deliveries.clear()
        self._unread_responses.clear()
        self._unread_ll.clear()
        self.control["reset"] = 1
        self._drive_all(
            {
                "control": dict(self.control),
                "req": self._idle_values("req"),
                "mem": self._idle_values("mem"),
                "h": self._idle_values("h"),
                "bitmap": self._idle_values("bitmap"),
                "pmp": self._idle_values("pmp"),
                "ll": {"io_llptw_ready": 1},
                "resp": {"io_resp_ready": 1},
            }
        )
        await ClockCycles(self.dut.clock, cycles)
        self.control["reset"] = 0
        self._drive_all(
            {
                "control": dict(self.control),
                "req": self._idle_values("req"),
                "mem": self._idle_values("mem"),
                "h": self._idle_values("h"),
                "bitmap": self._idle_values("bitmap"),
                "pmp": self._idle_values("pmp"),
                "ll": {"io_llptw_ready": 1},
                "resp": {"io_resp_ready": 1},
            }
        )
        await ClockCycles(self.dut.clock, 1)
        self.edge_index = 0
        self.last_live = self.outputs.sample()
        self.last_pre = self.last_live
        if self.coverage_monitor is not None:
            self.coverage_monitor.note_reset()

    # -- control helpers ---------------------------------------------------
    def _check_pin_value(self, name: str, value: int) -> int:
        if name not in self.control:
            raise KeyError(f"unknown control pin {name!r}")
        width = self.schema[name]["width"]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int) or value < 0 or value >= (1 << width):
            raise ValueError(f"{name} must fit in {width} bits, got {value!r}")
        return value

    def set_control(self, **values: int) -> None:
        checked = {name: self._check_pin_value(name, value) for name, value in values.items()}
        self.control.update(checked)

    def set_csr(
        self,
        *,
        satp_mode: int = 0,
        satp_asid: int = 0,
        satp_ppn: int = 0,
        vsatp_mode: int = 0,
        vsatp_asid: int = 0,
        vsatp_ppn: int = 0,
        hgatp_mode: int = 0,
        hgatp_vmid: int = 0,
        bme: int = 0,
        cmode: int = 0,
        mpbmte: int = 0,
        hpbmte: int = 0,
    ) -> None:
        named = {
            "io_csr_satp_mode": satp_mode,
            "io_csr_satp_asid": satp_asid,
            "io_csr_satp_ppn": satp_ppn,
            "io_csr_vsatp_mode": vsatp_mode,
            "io_csr_vsatp_asid": vsatp_asid,
            "io_csr_vsatp_ppn": vsatp_ppn,
            "io_csr_hgatp_mode": hgatp_mode,
            "io_csr_hgatp_vmid": hgatp_vmid,
            "io_csr_mbmc_BME": bme,
            "io_csr_mbmc_CMODE": cmode,
            "io_csr_mPBMTE": mpbmte,
            "io_csr_hPBMTE": hpbmte,
        }
        self.control.update(
            {name: self._check_pin_value(name, value) for name, value in named.items()}
        )

    def set_flush(self, kind: str) -> None:
        pins = {
            "sfence": "io_sfence_valid",
            "satp": "io_csr_satp_changed",
            "vsatp": "io_csr_vsatp_changed",
            "hgatp": "io_csr_hgatp_changed",
            "priv_virt": "io_csr_priv_virtChanged",
        }
        if kind == "combined":
            for pin in pins.values():
                self.control[pin] = 1
        elif kind in pins:
            self.control[pins[kind]] = 1
        else:
            raise KeyError(f"unknown flush kind {kind!r}")
        for name in pins.values():
            if name not in self.control:
                raise KeyError(name)

    def clear_flush(self) -> None:
        for pin in (
            "io_sfence_valid",
            "io_csr_satp_changed",
            "io_csr_vsatp_changed",
            "io_csr_hgatp_changed",
            "io_csr_priv_virtChanged",
        ):
            self.control[pin] = 0

    # -- cycle loop --------------------------------------------------------
    def _collect_drives(self, live: Any) -> dict[str, dict[str, int]]:
        driven: dict[str, dict[str, int]] = {}
        driven["control"] = dict(self.control)
        if self.pending_request is not None:
            req_values = self.pending_request.encode()
            req_values["io_req_valid"] = 1
        else:
            req_values = self._idle_values("req")
            req_values["io_req_valid"] = 0
        driven["req"] = req_values
        for owner, mock in self.mocks.items():
            driven[owner] = mock.collect(self, live, self.edge_index)
        return driven

    def _record_trace(self, pre: Any, driven: dict[str, dict[str, int]]) -> None:
        def out(name: str) -> int:
            return pre[name].as_int()

        def inp(owner: str, name: str) -> int:
            return int(driven[owner].get(name, 0))

        self.trace.append(
            {
                "edge": self.edge_index,
                "req_ready": out("io_req_ready"),
                "req_valid": inp("req", "io_req_valid"),
                "resp_valid": out("io_resp_valid"),
                "resp_ready": inp("resp", "io_resp_ready"),
                "llptw_valid": out("io_llptw_valid"),
                "llptw_ready": inp("ll", "io_llptw_ready"),
                "mem_req_valid": out("io_mem_req_valid"),
                "mem_req_ready": inp("mem", "io_mem_req_ready"),
                "mem_resp_valid": inp("mem", "io_mem_resp_valid"),
                "mem_mask": inp("mem", "io_mem_mask"),
                "hptw_req_valid": out("io_hptw_req_valid"),
                "hptw_req_ready": inp("h", "io_hptw_req_ready"),
                "hptw_resp_valid": inp("h", "io_hptw_resp_valid"),
                "bitmap_req_valid": out("io_bitmap_req_valid"),
                "bitmap_req_ready": inp("bitmap", "io_bitmap_req_ready"),
                "bitmap_resp_valid": inp("bitmap", "io_bitmap_resp_valid"),
                "bitmap_resp_ready": out("io_bitmap_resp_ready"),
                "pmp_addr": out("io_pmp_req_bits_addr"),
                "mem_addr": out("io_mem_req_bits_addr"),
                "hptw_req_source": out("io_hptw_req_bits_source"),
                "hptw_req_gvpn": out("io_hptw_req_bits_gvpn"),
                "llptw_vpn": out("io_llptw_bits_req_info_vpn"),
                "llptw_source": out("io_llptw_bits_req_info_source"),
                "llptw_s2xlate": out("io_llptw_bits_req_info_s2xlate"),
                "bitmap_req_bmppn": out("io_bitmap_req_bits_bmppn"),
                "bitmap_req_vpn": out("io_bitmap_req_bits_vpn"),
                "bitmap_req_level": out("io_bitmap_req_bits_level"),
                "bitmap_req_s2xlate": out("io_bitmap_req_bits_s2xlate"),
                "bitmap_req_n": out("io_bitmap_req_bits_n"),
                "bitmap_resp_cf": inp("bitmap", "io_bitmap_resp_bits_cf"),
                "pmp_ld": inp("pmp", "io_pmp_resp_ld"),
                "pmp_mmio": inp("pmp", "io_pmp_resp_mmio"),
                "refill_level": out("io_refill_level"),
                "refill_vpn": out("io_refill_req_info_vpn"),
                "refill_s2xlate": out("io_refill_req_info_s2xlate"),
                "refill_source": out("io_refill_req_info_source"),
                "perf": [out(f"io_perf_{index}_value") for index in range(7)],
            }
        )

    def _log_counts(self) -> dict[str, int]:
        return {
            "req_accepts": len(self.req_accepts),
            "responses": len(self.responses),
            "ll_transfers": len(self.ll_transfers),
            "mem_requests": len(self.mem_requests),
            "mem_responses": len(self.mem_responses),
            "h_requests": len(self.h_requests),
            "h_responses": len(self.h_responses),
            "bitmap_requests": len(self.bitmap_requests),
            "bitmap_responses": len(self.bitmap_responses),
        }

    async def step(self, cycles: int = 1) -> None:
        """Advance ``cycles`` clocked cycles while servicing all mocks."""
        if self.execution is None:
            raise RuntimeError("PtwEnv must be entered with 'async with env'")
        for _ in range(cycles):
            await FallingEdge(self.dut.clock)
            live = self.mock_live.sample()
            driven = self._collect_drives(live)
            self._drive_all(driven)
            await DriveStable(self.dut.clock)
            pre = self.outputs.sample()
            counts_before = self._log_counts()
            await RisingEdge(self.dut.clock)
            self._commit(pre, driven, self.edge_index)
            self.last_live = live
            self.last_pre = pre
            self._record_trace(pre, driven)
            if self.coverage_monitor is not None:
                self.coverage_monitor.observe(
                    self, pre, driven, self.edge_index, counts_before
                )
            self.edge_index += 1

    def _commit(self, pre: Any, driven: dict[str, dict[str, int]], edge_index: int) -> None:
        req_driven = driven["req"]
        if req_driven["io_req_valid"] and pre["io_req_ready"].as_int():
            req = self.pending_request
            offer = self.pending_offer
            if req is None or offer is None:
                raise RuntimeError("REQ accepted without a pending transaction")
            accept = RequestAcceptance(
                uid=offer.uid,
                request=req,
                offer_edge=offer.offer_edge,
                accept_edge=edge_index,
            )
            self.req_accepts.append(accept)
            self.outstanding.append(accept)
            self.pending_request = None
            self.pending_offer = None
        for owner, mock in self.mocks.items():
            mock.commit(self, pre, driven[owner], edge_index)

    # -- observation log hooks --------------------------------------------
    def log_mem_request(self, edge: int, req: Any, data: int) -> None:
        self.mem_requests.append({"edge": edge, "addr": req.addr, "data": data})

    def log_mem_response(self, edge: int, data: int, addr: int | None) -> None:
        self.mem_responses.append({"edge": edge, "data": data, "addr": addr})

    def log_h_request(self, edge: int, req: Any) -> None:
        self.h_requests.append({"edge": edge, "source": req.source, "gvpn": req.gvpn})

    def log_h_response(self, edge: int, resp: HResponse) -> None:
        self.h_responses.append({"edge": edge, "response": resp})

    def log_bitmap_request(self, edge: int, req: Any) -> None:
        self.bitmap_requests.append(
            {
                "edge": edge,
                "bmppn": req.bmppn,
                "vpn": req.vpn,
                "level": req.level,
                "s2xlate": req.s2xlate,
                "n": req.n,
            }
        )

    def log_bitmap_response(self, edge: int, cf: int) -> None:
        self.bitmap_responses.append({"edge": edge, "cf": cf})

    def _settle_outstanding(
        self, kind: str, source: int, s2xlate: int, *, edge: int, vpn: int | None = None
    ) -> None:
        for index, accept in enumerate(self.outstanding):
            req = accept.request
            if req.source == source and req.s2xlate == s2xlate:
                self.outstanding.pop(index)
                return
        self.unmatched_deliveries.append(
            {"kind": kind, "source": source, "s2xlate": s2xlate, "vpn": vpn, "edge": edge}
        )

    def log_response(self, edge: int, resp: PtwResponse) -> None:
        resp.sampled_edge = edge
        self._settle_outstanding("resp", resp.source, resp.s2xlate, edge=edge)
        self.responses.append({"edge": edge, "response": resp})
        self._unread_responses.append(resp)

    def log_ll_transfer(self, edge: int, transfer: LlTransfer) -> None:
        self._settle_outstanding(
            "ll", transfer.source, transfer.s2xlate, edge=edge, vpn=transfer.vpn
        )
        self.ll_transfers.append({"edge": edge, "transfer": transfer})
        self._unread_ll.append(transfer)

    # -- transaction API ---------------------------------------------------
    def _validate_request(self, request: PtwRequest) -> PtwRequest:
        if not isinstance(request, PtwRequest):
            raise TypeError("request must be a PtwRequest")
        return request.validate()

    def offer_request(self, request: PtwRequest) -> RequestOffer:
        """Present a REQ offer (valid/payload) without waiting for acceptance."""
        self._validate_request(request)
        if self.pending_request is not None or self.pending_offer is not None:
            raise RuntimeError("a REQ transaction is already offered/pending")
        offer = RequestOffer(uid=self._next_request_uid, request=request, offer_edge=self.edge_index)
        self._next_request_uid += 1
        self.pending_request = request
        self.pending_offer = offer
        self.req_offers.append(offer)
        return offer

    def queue_request(self, request: PtwRequest) -> PtwRequest:
        """Backward-compatible offer alias returning the request object."""
        self.offer_request(request)
        return request

    async def present_request(self, request: PtwRequest) -> PtwRequest:
        """Drive REQ valid/payload without waiting for acceptance."""
        return self.queue_request(request)

    async def wait_accepted(self, *, timeout_cycles: int = 100) -> RequestAcceptance:
        """Step until the offered REQ is accepted (accept != response)."""
        if self.pending_offer is None:
            raise RuntimeError("no offered REQ transaction is waiting for acceptance")
        offer_uid = self.pending_offer.uid
        start = self.edge_index
        target = len(self.req_accepts)
        while len(self.req_accepts) == target:
            if self.edge_index - start >= timeout_cycles:
                raise TimeoutError(
                    f"REQ was not accepted within {timeout_cycles} cycles "
                    f"(ready={self.last_pre['io_req_ready'].as_int() if self.last_pre is not None else None})"
                )
            await self.step()
        accept = self.req_accepts[-1]
        if accept.uid != offer_uid:
            raise RuntimeError(
                f"accepted request uid {accept.uid} does not match offered uid {offer_uid}"
            )
        return accept

    async def send_request(self, request: PtwRequest, *, timeout_cycles: int = 100) -> RequestAcceptance:
        """Offer a request and step until the DUT accepts it (not the response)."""
        self.offer_request(request)
        return await self.wait_accepted(timeout_cycles=timeout_cycles)

    async def wait_for(
        self,
        predicate: Callable[["PtwEnv"], bool],
        *,
        timeout_cycles: int = 200,
        name: str = "condition",
    ) -> None:
        start = self.edge_index
        while not predicate(self):
            if self.edge_index - start >= timeout_cycles:
                raise TimeoutError(f"{name} not observed within {timeout_cycles} cycles")
            await self.step()

    async def receive_response(self, *, timeout_cycles: int = 200) -> PtwResponse:
        """Return the next RESP handshake (stepping the clock as needed)."""
        start = self.edge_index
        while not self._unread_responses:
            if self.edge_index - start >= timeout_cycles:
                raise TimeoutError(f"no RESP within {timeout_cycles} cycles")
            await self.step()
        return self._unread_responses.pop(0)

    async def wait_response(self, *, timeout_cycles: int = 200) -> PtwResponse:
        """Explicit alias for waiting on the RESP completion."""
        return await self.receive_response(timeout_cycles=timeout_cycles)

    async def receive_ll(self, *, timeout_cycles: int = 200) -> LlTransfer:
        """Return the next LL handoff (stepping the clock as needed)."""
        start = self.edge_index
        while not self._unread_ll:
            if self.edge_index - start >= timeout_cycles:
                raise TimeoutError(f"no LLPTW handoff within {timeout_cycles} cycles")
            await self.step()
        return self._unread_ll.pop(0)

    async def wait_ll(self, *, timeout_cycles: int = 200) -> LlTransfer:
        """Explicit alias for waiting on the LLPTW handoff."""
        return await self.receive_ll(timeout_cycles=timeout_cycles)

    def cancel_outstanding(self) -> None:
        """Drop local completion obligations after a reset/flush cancellation."""
        self.outstanding.clear()
        self.unmatched_deliveries.clear()
        self._unread_responses.clear()
        self._unread_ll.clear()

    async def finish(self, *, observe_cycles: int = 0) -> None:
        """Check transaction conservation before a test exits."""
        if observe_cycles:
            await self.step(observe_cycles)
        if self.pending_request is not None:
            raise RuntimeError("REQ transaction is still pending at finish")
        if self.outstanding:
            raise RuntimeError(
                f"{len(self.outstanding)} accepted request(s) have no RESP/LL completion at finish"
            )
        if self.unmatched_deliveries:
            raise RuntimeError(
                f"{len(self.unmatched_deliveries)} delivery(ies) without an accepted request at finish"
            )
        if self._unread_responses:
            raise RuntimeError(
                f"{len(self._unread_responses)} unread RESP transaction(s) at finish"
            )
        if self._unread_ll:
            raise RuntimeError(f"{len(self._unread_ll)} unread LL transaction(s) at finish")

    # -- comparison path ---------------------------------------------------
    def check(self, matrix_id: str, *, expected: Any, actual: Any) -> None:
        """Compare a DUT observation against an independent expectation."""
        if self.ut_check is not None:
            self.ut_check(matrix_id, expected=expected, actual=actual)
        else:
            self._scoreboard.check(expected=expected, actual=actual)

    def expected_response_widths(self) -> dict[str, int]:
        """Specification precision of every sampled response port."""
        return dict(RESP_PORT_SPEC_WIDTHS)

    def response_width_mismatches(self, response: PtwResponse) -> dict[str, tuple[int, int]]:
        """Return ports where this response's sampled width differs from spec."""
        return response.width_mismatches()

    def check_response_widths(self, matrix_id: str, response: PtwResponse) -> None:
        """Compare sampled response widths against specification precision."""
        self.check(
            matrix_id,
            expected=self.expected_response_widths(),
            actual=dict(response.sampled_widths),
        )

    def output_value(self, name: str, *, live: bool = False) -> int:
        snapshot = self.outputs.sample() if live else self.last_pre
        if snapshot is None:
            raise RuntimeError("no cycle has been sampled yet")
        return snapshot[name].as_int()

    def sample_widths(self) -> dict[str, int]:
        """Read the currently bound width of every sampled output leaf."""
        snapshot = self.outputs.sample()
        return {name: snapshot[name].width for name in self.output_names}

    def check_sampled_widths(self) -> dict[str, tuple[int, int]]:
        """Return output leaves whose sampled width differs from this binding."""
        widths = self.sample_widths()
        return {
            name: (self.schema[name]["width"], width)
            for name, width in widths.items()
            if width != self.schema[name]["width"]
        }


__all__ = [
    "PtwEnv",
    "PtwPortError",
    "load_port_schema",
    "RequestOffer",
    "RequestAcceptance",
    "MockMem",
    "MockH",
    "MockBitmap",
    "MockPmp",
    "MockLLConsumer",
    "MockRespConsumer",
]
