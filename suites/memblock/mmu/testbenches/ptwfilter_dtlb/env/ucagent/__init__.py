"""PTWFilter_1 transaction environment.

This module binds all 191 real DUT ports through ``Bundle.bind`` with explicit
``Field`` widths and verifies direction, width and full port coverage against
the generated Picker package. It owns exactly one driver for the input pins
(clock is owned by the Execution backend), one output monitor and one run-scoped
coverage instance. Every transaction is sampled on a rising edge: the returned
snapshot is the pre-edge output state and the applied inputs are the values
sampled by that edge.
"""

import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from toffee import (
    Bundle,
    CombStable,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.coverage import create_coverage
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.driver import PTWFilterDriver
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.monitor import PTWFilterMonitor
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import (
    CtxInput,
    CycleInputs,
    CycleSnapshot,
    FILL_DATA_FIELD_WIDTHS,
    LANE_COUNT,
    REPLY_FIELD_WIDTHS,
    RESPONSE_CHANNELS,
    RESPONSE_SPEC_WIDTHS,
    QuietWindow,
    Reply,
    ReplyReceipt,
    Response,
    SubmitReceipt,
    SubmitRequest,
    WalkAcceptance,
)

EXPECTED_PORT_COUNT = 191

_PORT_PATTERN = re.compile(
    r"self\.([A-Za-z_]\w*)\s*=\s*xsp\.XData\((\d+),\s*xsp\.XData\.(In|Out)\)"
)


def _submit_schema() -> Dict[str, Any]:
    schema: Dict[str, Any] = {}
    for lane in range(LANE_COUNT):
        schema[f"lane{lane}"] = {
            "valid": Field(f"io_tlb_req_{lane}_valid", width=1),
            "vpn": Field(f"io_tlb_req_{lane}_bits_vpn", width=38),
            "s2xlate": Field(f"io_tlb_req_{lane}_bits_s2xlate", width=2),
            "getGpa": Field(f"io_tlb_req_{lane}_bits_getGpa", width=1),
            "fromHwPrefetch": Field(
                f"io_tlb_req_{lane}_bits_fromHwPrefetch", width=1
            ),
        }
    return schema


def _reply_input_schema() -> Dict[str, Any]:
    schema: Dict[str, Any] = {"valid": Field("io_ptw_resp_valid", width=1)}
    for name, width in REPLY_FIELD_WIDTHS.items():
        if name == "valid":
            continue
        schema[name] = Field(f"io_ptw_resp_bits_{name}", width=width)
    return schema


def _fill_data_schema() -> Dict[str, Any]:
    return {
        name: Field(f"io_tlb_resp_bits_data_{name}", width=width)
        for name, width in FILL_DATA_FIELD_WIDTHS.items()
    }


def _input_schema(include_clock: bool = True) -> Dict[str, Any]:
    schema: Dict[str, Any] = {
        "reset": Field("reset", width=1),
        "ctx": {
            "sfence_valid": Field("io_sfence_valid", width=1),
            "satp_asid": Field("io_csr_satp_asid", width=16),
            "satp_changed": Field("io_csr_satp_changed", width=1),
            "vsatp_asid": Field("io_csr_vsatp_asid", width=16),
            "vsatp_changed": Field("io_csr_vsatp_changed", width=1),
            "hgatp_vmid": Field("io_csr_hgatp_vmid", width=16),
            "hgatp_changed": Field("io_csr_hgatp_changed", width=1),
            "priv_virt_changed": Field("io_csr_priv_virtChanged", width=1),
        },
        "submit": _submit_schema(),
        "walk": {"ready": Field("io_ptw_req_0_ready", width=1)},
        "reply": _reply_input_schema(),
    }
    if include_clock:
        schema["clock"] = Field("clock", width=1)
    return schema


def _output_schema() -> Dict[str, Any]:
    return {
        "fill": {
            "valid": Field("io_tlb_resp_valid", width=1),
            "data": _fill_data_schema(),
            "vector": {
                "a": Field("io_tlb_resp_bits_vector_0", width=1),
                "b": Field("io_tlb_resp_bits_vector_4", width=1),
                "c": Field("io_tlb_resp_bits_vector_6", width=1),
            },
            "getGpa": {
                "a": Field("io_tlb_resp_bits_getGpa_0", width=1),
                "b": Field("io_tlb_resp_bits_getGpa_4", width=1),
                "c": Field("io_tlb_resp_bits_getGpa_6", width=1),
            },
        },
        "walk": {
            "valid": Field("io_ptw_req_0_valid", width=1),
            "vpn": Field("io_ptw_req_0_bits_vpn", width=38),
            "s2xlate": Field("io_ptw_req_0_bits_s2xlate", width=2),
        },
        "hint": {
            "req0": {
                "id": Field("io_hint_req_0_id", width=4),
                "full": Field("io_hint_req_0_full", width=1),
            },
            "req1": {
                "id": Field("io_hint_req_1_id", width=4),
                "full": Field("io_hint_req_1_full", width=1),
            },
            "req2": {
                "id": Field("io_hint_req_2_id", width=4),
                "full": Field("io_hint_req_2_full", width=1),
            },
            "resp": {
                "valid": Field("io_hint_resp_valid", width=1),
                "id": Field("io_hint_resp_bits_id", width=4),
                "replay_all": Field("io_hint_resp_bits_replay_all", width=1),
            },
            "fast": {
                "valid": Field("io_fastHint_valid", width=1),
                "id": Field("io_fastHint_bits_id", width=4),
            },
        },
    }


def _iter_fields(schema: Dict[str, Any], direction: str) -> Iterable[Tuple[str, int, str]]:
    for key, value in schema.items():
        if isinstance(value, dict):
            yield from _iter_fields(value, direction)
        else:
            yield value.source, value.width, direction


def _parse_package_ports(dut) -> Dict[str, Tuple[int, str]]:
    module = sys.modules.get(type(dut).__module__)
    path = getattr(module, "__file__", None)
    if not path:
        raise RuntimeError(
            f"cannot locate generated Picker source for {type(dut).__name__}"
        )
    text = Path(path).read_text(encoding="utf-8")
    found: Dict[str, Tuple[int, str]] = {}
    for match in _PORT_PATTERN.finditer(text):
        name, raw_width, direction = match.groups()
        width = int(raw_width) if int(raw_width) > 0 else 1
        found[name] = (width, direction)
    return found


def verify_port_metadata(dut) -> Dict[str, Tuple[int, str]]:
    """Check width, direction and complete ownership metadata against the package."""
    found = _parse_package_ports(dut)
    expected: Dict[str, Tuple[int, str]] = {}
    for source, width, direction in _iter_fields(_input_schema(True), "In"):
        expected[source] = (width, direction)
    for source, width, direction in _iter_fields(_output_schema(), "Out"):
        expected[source] = (width, direction)

    missing = sorted(set(expected) - set(found))
    extra = sorted(set(found) - set(expected))
    if missing or extra:
        raise ValueError(
            f"port set mismatch: missing={missing} unexpected={extra}"
        )
    mismatches = [
        f"{name}: expected={expected[name]} package={found[name]}"
        for name in sorted(expected)
        if expected[name] != found[name]
    ]
    if mismatches:
        raise ValueError("port metadata mismatch: " + "; ".join(mismatches))
    if len(found) != EXPECTED_PORT_COUNT:
        raise ValueError(
            f"expected {EXPECTED_PORT_COUNT} ports, package exposes {len(found)}"
        )
    return found


def build_input_bundle(dut) -> Bundle:
    """Bind every driven input (clock stays with the Execution backend)."""
    return Bundle.bind(dut, _input_schema(include_clock=False), path="ptwfilter.inputs")


def build_output_bundle(dut) -> Bundle:
    """Bind every observable output through explicit Field metadata."""
    return Bundle.bind(dut, _output_schema(), path="ptwfilter.outputs")


_FILL_VECTOR_PATHS = {"vector_0": "a", "vector_4": "b", "vector_6": "c"}
_FILL_GPA_PATHS = {"getGpa_0": "a", "getGpa_4": "b", "getGpa_6": "c"}

_RESPONSE_WIDTH_KEYS: Dict[str, Dict[str, str]] = {
    "walk": {
        "valid": "walk.valid",
        "vpn": "walk.vpn",
        "s2xlate": "walk.s2xlate",
    },
    "fill": {
        "valid": "fill.valid",
        "vector_0": "fill.vector.a",
        "vector_4": "fill.vector.b",
        "vector_6": "fill.vector.c",
        "getGpa_0": "fill.getGpa.a",
        "getGpa_4": "fill.getGpa.b",
        "getGpa_6": "fill.getGpa.c",
        **{name: f"fill.data.{name}" for name in FILL_DATA_FIELD_WIDTHS},
    },
    "hint_resp": {
        "valid": "hint.resp.valid",
        "id": "hint.resp.id",
        "replay_all": "hint.resp.replay_all",
    },
    "fast_hint": {
        "valid": "hint.fast.valid",
        "id": "hint.fast.id",
    },
}

if {
    channel: set(fields) for channel, fields in _RESPONSE_WIDTH_KEYS.items()
} != {channel: set(fields) for channel, fields in RESPONSE_SPEC_WIDTHS.items()}:
    raise RuntimeError("response snapshot field mapping does not match specification")


def _snapshot_response_value(snapshot: CycleSnapshot, channel: str, field: str) -> int:
    if channel == "walk":
        return getattr(snapshot.walk, field)
    if channel == "fill":
        if field == "valid":
            return snapshot.fill.valid
        if field in _FILL_VECTOR_PATHS:
            return getattr(snapshot.fill, f"vector_{_FILL_VECTOR_PATHS[field]}")
        if field in _FILL_GPA_PATHS:
            return getattr(snapshot.fill, f"get_gpa_{_FILL_GPA_PATHS[field]}")
        return snapshot.fill.data[field]
    if channel == "hint_resp":
        return {
            "valid": snapshot.hint.resp_valid,
            "id": snapshot.hint.resp_id,
            "replay_all": snapshot.hint.resp_replay_all,
        }[field]
    if channel == "fast_hint":
        return {
            "valid": snapshot.hint.fast_valid,
            "id": snapshot.hint.fast_id,
        }[field]
    raise ValueError(f"unknown response channel {channel!r}")


class PTWFilterEnv:
    """Cycle-accurate transaction environment for one real PTWFilter_1 DUT."""

    def __init__(self, dut, coverage=None, ut_check=None) -> None:
        self.dut = dut
        self.clock = dut.clock
        self.port_metadata = verify_port_metadata(dut)
        self.inputs = build_input_bundle(dut)
        self.outputs = build_output_bundle(dut)
        self.driver = PTWFilterDriver(dut, self.inputs, self.clock)
        self.monitor = PTWFilterMonitor(self.outputs)
        self.coverage = coverage if coverage is not None else create_coverage()
        self.functional_sampling_enabled = True
        self.check = ut_check
        self._backend = None
        self._execution = None
        self._started = False
        self.cycle = 0
        self.history: List[CycleSnapshot] = []
        self.last_snapshot: Optional[CycleSnapshot] = None
        self._prior_hit = "no_prior_hit"
        self._live_ids = {"satp_asid": 0, "vsatp_asid": 0, "hgatp_vmid": 0}

    def probe_duplicate_input_driver(self) -> None:
        """Try to open a second input driver for the same DUT."""
        second = PTWFilterDriver(self.dut, self.inputs, self.clock, name="second")
        second.close()

    def probe_input_bundle_shape(self, values: dict) -> None:
        """Submit a diagnostic payload to the input driver for shape checking."""
        self.driver.drive(values)

    async def start(self) -> None:
        if self._started:
            raise RuntimeError("environment already started")
        self.dut.InitClock("clock")
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        self._started = True

    async def aclose(self) -> None:
        if not self._started:
            self.driver.close()
            return
        try:
            await self._execution.__aexit__(None, None, None)
        finally:
            self._backend.close()
            self.driver.close()
            self._started = False

    def _require_started(self) -> None:
        if not self._started:
            raise RuntimeError("environment is not started; use async with env.run()")

    async def reset(self, clean_cycles: int = 2) -> None:
        """Async reset with events low and at least two clean rising edges."""
        self._require_started()
        if clean_cycles < 2:
            raise ValueError("reset requires at least two clean rising edges")
        self.driver.drive(CycleInputs(reset=1).to_bundle_values())
        for _ in range(2):
            await RisingEdge(self.clock)
            await FallingEdge(self.clock)
        self.driver.drive(CycleInputs(reset=0).to_bundle_values())
        for _ in range(clean_cycles):
            await RisingEdge(self.clock)
            await FallingEdge(self.clock)
        self.cycle = 0
        self.history.clear()
        self.last_snapshot = None
        self._prior_hit = "no_prior_hit"
        self._live_ids = {"satp_asid": 0, "vsatp_asid": 0, "hgatp_vmid": 0}
        self.monitor.reset()
        if self.functional_sampling_enabled:
            self.coverage.sample_env_reset("quiet_hold")
            self.coverage.sample_env_reset("two_clean_edges")

    def _sample_input_coverage(self, inputs: CycleInputs) -> None:
        if not self.functional_sampling_enabled:
            return
        prior = self._prior_hit
        for request in inputs.submits:
            self.coverage.sample_in_submit(request.lane, request.mode)
            self.coverage.sample_env_legal("submit", prior)
        if inputs.reply is not None and inputs.reply.valid:
            self.coverage.sample_env_legal("reply", prior)
        if inputs.ctx.has_event:
            self.coverage.sample_env_legal("ctx", prior)
        if inputs.walk_ready:
            self.coverage.sample_env_legal("walk_ready", prior)

    def _update_prior_hit(self, snapshot: CycleSnapshot) -> None:
        if (
            snapshot.fill.valid
            or snapshot.walk.valid
            or snapshot.hint.resp_valid
            or snapshot.hint.fast_valid
        ):
            self._prior_hit = "after_hit"

    async def step(self, inputs: CycleInputs) -> CycleSnapshot:
        """Apply inputs for one rising edge and return that edge's pre-edge snapshot."""
        self._require_started()
        if not isinstance(inputs, CycleInputs):
            raise TypeError("inputs must be a CycleInputs instance")
        self.driver.drive_cycle(inputs)
        await CombStable()
        snapshot = self.monitor.capture(self.cycle, inputs)
        self._sample_input_coverage(inputs)
        self._update_prior_hit(snapshot)
        await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        self.last_snapshot = snapshot
        self.history.append(snapshot)
        self.cycle += 1
        return snapshot

    async def apply(
        self,
        *,
        submits: Iterable[SubmitRequest] = (),
        reply: Optional[Reply] = None,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> CycleSnapshot:
        """Convenience transaction entry for one cycle."""
        return await self.step(
            CycleInputs(
                submits=tuple(submits),
                reply=reply,
                ctx=ctx if ctx is not None else CtxInput(),
                walk_ready=walk_ready,
            )
        )

    async def idle(self, cycles: int = 1) -> List[CycleSnapshot]:
        """Advance with all events and business inputs low."""
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        snapshots = []
        for _ in range(cycles):
            snapshots.append(await self.step(CycleInputs()))
        return snapshots

    async def finish(self, observe_cycles: int = 2) -> List[CycleSnapshot]:
        """Run an idle observation window without injecting new work."""
        return await self.idle(observe_cycles)

    @staticmethod
    def _require_bit(name: str, value: int) -> int:
        if type(value) is not int or value not in (0, 1):
            raise ValueError(f"{name} must be 0 or 1, got {value!r}")
        return value

    def live_context(self) -> CtxInput:
        """Return the current live identifiers with all event pulses low."""
        return CtxInput(
            satp_asid=self._live_ids["satp_asid"],
            vsatp_asid=self._live_ids["vsatp_asid"],
            hgatp_vmid=self._live_ids["hgatp_vmid"],
        )

    def set_context(self, ctx: CtxInput) -> None:
        """Persist live CSR identifiers; event pulses must be sent explicitly."""
        if not isinstance(ctx, CtxInput):
            raise TypeError("ctx must be a CtxInput instance")
        if ctx.has_event:
            raise ValueError(
                "set_context changes live identifiers only; use pulse_ctx_event for events"
            )
        self._live_ids = {
            "satp_asid": ctx.satp_asid,
            "vsatp_asid": ctx.vsatp_asid,
            "hgatp_vmid": ctx.hgatp_vmid,
        }

    def _resolve_ctx(self, ctx: Optional[CtxInput]) -> CtxInput:
        if ctx is None:
            return self.live_context()
        if not isinstance(ctx, CtxInput):
            raise TypeError("ctx must be a CtxInput instance or None")
        self._live_ids = {
            "satp_asid": ctx.satp_asid,
            "vsatp_asid": ctx.vsatp_asid,
            "hgatp_vmid": ctx.hgatp_vmid,
        }
        return ctx

    def response(self, channel: str, snapshot: CycleSnapshot) -> Response:
        """Decode one response channel from a snapshot with its sampled widths."""
        if channel not in RESPONSE_CHANNELS:
            raise ValueError(
                f"unknown response channel {channel!r}; expected one of {RESPONSE_CHANNELS}"
            )
        if not isinstance(snapshot, CycleSnapshot):
            raise TypeError("snapshot must be a CycleSnapshot")
        values: Dict[str, int] = {}
        widths: Dict[str, int] = {}
        for field_name, width_key in _RESPONSE_WIDTH_KEYS[channel].items():
            values[field_name] = _snapshot_response_value(snapshot, channel, field_name)
            if width_key not in snapshot.widths:
                raise RuntimeError(
                    f"snapshot is missing sampled width for {channel}.{field_name}"
                )
            widths[field_name] = snapshot.widths[width_key]
        return Response(
            channel=channel,
            cycle=snapshot.cycle,
            values=values,
            widths=widths,
            snapshot=snapshot,
        )

    async def pulse_ctx_event(
        self,
        *,
        sfence_valid: int = 0,
        satp_changed: int = 0,
        vsatp_changed: int = 0,
        hgatp_changed: int = 0,
        priv_virt_changed: int = 0,
        walk_ready: int = 0,
    ) -> CycleSnapshot:
        """Drive one control-plane event edge while keeping live identifiers."""
        ctx = CtxInput(
            satp_asid=self._live_ids["satp_asid"],
            vsatp_asid=self._live_ids["vsatp_asid"],
            hgatp_vmid=self._live_ids["hgatp_vmid"],
            sfence_valid=sfence_valid,
            satp_changed=satp_changed,
            vsatp_changed=vsatp_changed,
            hgatp_changed=hgatp_changed,
            priv_virt_changed=priv_virt_changed,
        )
        self._require_bit("walk_ready", walk_ready)
        return await self.step(CycleInputs(ctx=ctx, walk_ready=walk_ready))

    @staticmethod
    def _normalize_requests(requests: Iterable[SubmitRequest]) -> Tuple[SubmitRequest, ...]:
        if isinstance(requests, SubmitRequest):
            raise TypeError("submit_many expects an iterable of SubmitRequest, not one request")
        try:
            items = tuple(requests)
        except TypeError as exc:
            raise TypeError("requests must be iterable") from exc
        if not items:
            raise ValueError("at least one SubmitRequest is required")
        for item in items:
            if not isinstance(item, SubmitRequest):
                raise TypeError(
                    f"submit requests must be SubmitRequest instances, got {type(item).__name__}"
                )
        return items

    async def submit(
        self,
        request: SubmitRequest,
        *,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> SubmitReceipt:
        """Issue one TLB submit on the next edge; submit has no ready signal."""
        if not isinstance(request, SubmitRequest):
            raise TypeError("request must be a SubmitRequest instance")
        self._require_bit("walk_ready", walk_ready)
        snapshot = await self.step(
            CycleInputs(
                submits=(request,),
                ctx=self._resolve_ctx(ctx),
                walk_ready=walk_ready,
            )
        )
        return SubmitReceipt(request=request, cycle=snapshot.cycle, snapshot=snapshot)

    async def submit_many(
        self,
        requests: Iterable[SubmitRequest],
        *,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> Tuple[SubmitReceipt, ...]:
        """Issue one or more unique-lane submits on the same edge."""
        items = self._normalize_requests(requests)
        self._require_bit("walk_ready", walk_ready)
        snapshot = await self.step(
            CycleInputs(
                submits=items,
                ctx=self._resolve_ctx(ctx),
                walk_ready=walk_ready,
            )
        )
        return tuple(
            SubmitReceipt(request=item, cycle=snapshot.cycle, snapshot=snapshot)
            for item in items
        )

    async def send_reply(
        self,
        reply: Reply,
        *,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> ReplyReceipt:
        """Issue one active PTW reply sampled on edge r; fill arrives at r+1."""
        if not isinstance(reply, Reply):
            raise TypeError("reply must be a Reply instance")
        if reply.valid != 1:
            raise ValueError("send_reply requires an active reply (valid=1)")
        self._require_bit("walk_ready", walk_ready)
        snapshot = await self.step(
            CycleInputs(
                reply=reply,
                ctx=self._resolve_ctx(ctx),
                walk_ready=walk_ready,
            )
        )
        return ReplyReceipt(reply=reply, cycle=snapshot.cycle, snapshot=snapshot)

    async def offer_walk(self, *, ctx: Optional[CtxInput] = None) -> Response:
        """Observe the combinational walk candidate without accepting it."""
        snapshot = await self.step(CycleInputs(ctx=self._resolve_ctx(ctx), walk_ready=0))
        return self.response("walk", snapshot)

    async def accept_walk(
        self,
        *,
        ctx: Optional[CtxInput] = None,
        ready: int = 1,
    ) -> WalkAcceptance:
        """Present walk_ready on one edge and report offered versus accepted."""
        self._require_bit("ready", ready)
        snapshot = await self.step(
            CycleInputs(ctx=self._resolve_ctx(ctx), walk_ready=ready)
        )
        walk = self.response("walk", snapshot)
        offered = walk.values["valid"]
        return WalkAcceptance(
            cycle=snapshot.cycle,
            offered=offered,
            ready=ready,
            accepted=offered & ready,
            vpn=walk.values["vpn"],
            s2xlate=walk.values["s2xlate"],
            widths=dict(walk.widths),
            snapshot=snapshot,
        )

    async def wait_response(
        self,
        channel: str = "fill",
        *,
        idle_cycles: int = 1,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> Response:
        """Advance the fixed response latency with idle inputs and decode one channel."""
        if channel not in RESPONSE_CHANNELS:
            raise ValueError(
                f"unknown response channel {channel!r}; expected one of {RESPONSE_CHANNELS}"
            )
        if type(idle_cycles) is not int or idle_cycles < 1:
            raise ValueError(f"idle_cycles must be a positive int, got {idle_cycles!r}")
        self._require_bit("walk_ready", walk_ready)
        if ctx is not None:
            if not isinstance(ctx, CtxInput):
                raise TypeError("ctx must be a CtxInput instance or None")
            if ctx.has_event:
                raise ValueError(
                    "wait_response cannot hold event pulses across cycles; "
                    "use pulse_ctx_event for a single-cycle event"
                )
        cycle_ctx = self._resolve_ctx(ctx)
        snapshot: Optional[CycleSnapshot] = None
        for _ in range(idle_cycles):
            snapshot = await self.step(
                CycleInputs(ctx=cycle_ctx, walk_ready=walk_ready)
            )
        if snapshot is None:
            raise RuntimeError("wait_response did not advance any cycle")
        return self.response(channel, snapshot)

    async def wait_fill(self, *, ctx: Optional[CtxInput] = None) -> Response:
        """Wait the contracted one-cycle reply-to-fill latency."""
        return await self.wait_response("fill", idle_cycles=1, ctx=ctx)

    async def wait_fast_hint(self, *, ctx: Optional[CtxInput] = None) -> Response:
        """Wait the contracted one-cycle reply-to-fast-hint latency."""
        return await self.wait_response("fast_hint", idle_cycles=1, ctx=ctx)

    async def wait_hint_resp(self, *, ctx: Optional[CtxInput] = None) -> Response:
        """Wait the contracted two-cycle reply-to-normal-hint latency."""
        return await self.wait_response("hint_resp", idle_cycles=2, ctx=ctx)

    async def finish_quiet(
        self,
        observe_cycles: int = 2,
        *,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> QuietWindow:
        """Observe a bounded idle window and return its response indicators."""
        if type(observe_cycles) is not int or observe_cycles < 1:
            raise ValueError(
                f"observe_cycles must be a positive int, got {observe_cycles!r}"
            )
        self._require_bit("walk_ready", walk_ready)
        if ctx is not None:
            if not isinstance(ctx, CtxInput):
                raise TypeError("ctx must be a CtxInput instance or None")
            if ctx.has_event:
                raise ValueError("finish_quiet keeps context live without event pulses")
        cycle_ctx = self._resolve_ctx(ctx)
        snapshots = []
        for _ in range(observe_cycles):
            snapshots.append(
                await self.step(CycleInputs(ctx=cycle_ctx, walk_ready=walk_ready))
            )
        return QuietWindow(tuple(snapshots))

    async def finish_check(
        self,
        matrix_id: str,
        checker,
        *,
        observe_cycles: int = 2,
        ctx: Optional[CtxInput] = None,
        walk_ready: int = 0,
    ) -> QuietWindow:
        """Observe an idle window and compare each edge's valid indicators to quiet."""
        if not isinstance(matrix_id, str) or not matrix_id:
            raise ValueError("matrix_id must be a non-empty string")
        check_quiet = getattr(checker, "check_quiet", None)
        if not callable(check_quiet):
            raise TypeError("checker must provide check_quiet(matrix_id, snapshot, ...)")
        window = await self.finish_quiet(
            observe_cycles, ctx=ctx, walk_ready=walk_ready
        )
        for snapshot in window.snapshots:
            check_quiet(matrix_id, snapshot)
        return window


__all__ = [
    "EXPECTED_PORT_COUNT",
    "PTWFilterEnv",
    "build_input_bundle",
    "build_output_bundle",
    "verify_port_metadata",
]
