"""Public transaction environment for TLBFA.

The environment binds real DUT ports, drives one request per rising edge
through the single driver, captures a rising-edge snapshot from the single
monitor, compares it against the independent reference model and samples
functional coverage on the same consumption path.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import Execution, XCommClockBackend

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent import coverage as cov
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.checker import TLBFAChecker
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.model import (
    ExpectedOutputs,
    StepInfo,
    TLBFAReferenceModel,
)
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    Context,
    CycleRequest,
    FillRequest,
    G_PERM_FIELDS,
    LookupRequest,
    OUTPUT_WIDTHS,
    PERM_FIELDS,
    SfenceRequest,
)

from .bundle import BoundPorts, SAMPLE_GROUPS, bind_ports
from .driver import TLBFADriver
from .monitor import DecodedSnapshot, TLBFAMonitor

NA = cov.NA


@dataclass(frozen=True)
class CoverageSample:
    kind: str
    snapshot: dict


@dataclass(frozen=True)
class Response:
    """Responded transaction: sampled actual values, widths and independent expected.

    ``actual`` and ``sampled_widths`` describe what the DUT actually returned
    in this run.  ``expected`` and ``spec_widths`` retain the specification
    precision independently, so a narrow sampled port is still reported as a
    width failure instead of silently shrinking the expected contract.
    """

    index: int
    tick: int | None
    request: CycleRequest
    expected: ExpectedOutputs
    actual: dict[str, int]
    sampled_widths: dict[str, int]
    spec_widths: dict[str, int]
    info: StepInfo
    units: dict[str, str] | None = None

    @property
    def hit(self) -> int:
        return self.actual["hit"]

    @property
    def multi_hit(self) -> int:
        return self.actual["multi_hit"]

    @property
    def touch_valid(self) -> int:
        return self.actual["touch_valid"]

    @property
    def touch_bits(self) -> int:
        return self.actual["touch_bits"]

    @property
    def ppn(self) -> int:
        return self.actual["ppn"]

    @property
    def width_mismatches(self) -> dict[str, tuple[int | None, int]]:
        return {
            field: (self.sampled_widths.get(field), spec_width)
            for field, spec_width in self.spec_widths.items()
            if self.sampled_widths.get(field) != spec_width
        }

    def value(self, field: str) -> int:
        return self.actual[field]

    def sampled_width(self, field: str) -> int | None:
        return self.sampled_widths.get(field)

    def spec_width(self, field: str) -> int:
        return self.spec_widths[field]


@dataclass(frozen=True)
class CycleObservation:
    """One completed rising-edge transaction cycle."""

    response: Response

    @property
    def index(self) -> int:
        return self.response.index

    @property
    def tick(self) -> int | None:
        return self.response.tick

    @property
    def request(self) -> CycleRequest:
        return self.response.request

    @property
    def expected(self) -> ExpectedOutputs:
        return self.response.expected

    @property
    def actual(self) -> dict[str, int]:
        return self.response.actual

    @property
    def info(self) -> StepInfo:
        return self.response.info

    @property
    def sampled_widths(self) -> dict[str, int]:
        return self.response.sampled_widths

    @property
    def hit(self) -> int:
        return self.actual["hit"]

    @property
    def multi_hit(self) -> int:
        return self.actual["multi_hit"]

    @property
    def touch_valid(self) -> int:
        return self.actual["touch_valid"]

    @property
    def touch_bits(self) -> int:
        return self.actual["touch_bits"]

    @property
    def ppn(self) -> int:
        return self.actual["ppn"]


class OfferedTransaction:
    """A request presented at the falling drive window, before acceptance.

    The four public stages are kept distinct:

    - offered: ``env.offer(...)`` drove the validated request at the falling
      edge; the DUT has not sampled it yet;
    - accepted: ``await tx.accept()`` reaches the rising sampling edge, captures
      the monitor snapshot and confirms the held input fields;
    - responded: ``tx.response()`` builds the immutable :class:`Response` from
      that snapshot, runs the independent model, coverage and checker once;
    - finish: ``await env.finish(...)`` refuses unresolved outstanding
      transactions and optionally observes idle cycles for silence.
    """

    def __init__(self, env, index: int, request: CycleRequest, *, units=None, check=True):
        self._env = env
        self.index = index
        self.request = request
        self.units = units
        self.check = check
        self.state = "offered"
        self._snapshot = None
        self._response: Response | None = None

    @property
    def offered(self) -> bool:
        return True

    @property
    def accepted(self) -> bool:
        return self.state in ("accepted", "responded")

    @property
    def responded(self) -> bool:
        return self.state == "responded"

    async def accept(self) -> "OfferedTransaction":
        if self.state != "offered":
            raise RuntimeError(
                f"transaction {self.index} cannot accept from state {self.state!r}"
            )
        event = await self._env.driver.await_rising()
        snap = await self._env._wait_record(event)
        self._env._verify_sampled_inputs(self.request, snap.inputs)
        self._snapshot = snap
        self.state = "accepted"
        return self

    def response(self) -> Response:
        if self.state == "offered":
            raise RuntimeError(
                f"transaction {self.index} was offered but not accepted at a rising edge"
            )
        if self.state == "responded":
            return self._response
        if self.state != "accepted":
            raise RuntimeError(
                f"transaction {self.index} cannot respond from state {self.state!r}"
            )
        snap = self._snapshot
        expected, info = self._env.model.step(self.request)
        self._env._sample_cycle_coverage(self.request, expected, info, snap.outputs)
        if self.check:
            self._env.checker.check_cycle(
                expected,
                snap.outputs,
                units=self.units,
                sampled_widths=snap.widths,
            )
        response = Response(
            index=self.index,
            tick=snap.tick,
            request=self.request,
            expected=expected,
            actual=dict(snap.outputs),
            sampled_widths=dict(snap.widths),
            spec_widths=dict(OUTPUT_WIDTHS),
            info=info,
            units=self.units,
        )
        self._response = response
        self.state = "responded"
        self._env._complete_transaction(self)
        return response


def _asid_vmid_classification(entry, mode: int, ctx: Context) -> tuple[str, str]:
    if mode == 2:
        asid = "skipped_mode2"
    elif entry.perm_g:
        asid = "skipped_global"
    else:
        expected_asid = ctx.vsatp_asid if mode != 0 else ctx.satp_asid
        asid = "matched" if entry.asid == expected_asid else "mismatched"

    if mode == 0:
        vmid = "skipped_mode0"
    else:
        low = ctx.hgatp_vmid & 0x3FFF
        high = ctx.hgatp_vmid >> 14
        if entry.vmid == low and high == 0:
            vmid = "matched"
        elif entry.vmid == low and high != 0:
            vmid = "mismatched_highbits"
        else:
            vmid = "mismatched_stored"
    return asid, vmid


def _ppn_concat_classification(entry) -> str:
    if entry.level == 0:
        return "level0_n" if entry.n else "level0_plain"
    return f"level{entry.level}"


def _fill_transform_snapshot(fill: FillRequest) -> dict:
    mode = fill.s2xlate
    snapshot = {
        "fill_mode": mode,
        "way_index": fill.wayIdx,
        "mode2_s2_level": NA,
        "mode2_s2_n": NA,
        "mode2_subentry": NA,
        "mode3_inner_level_case": "not_applicable",
        "mode3_n_combine": "not_applicable",
    }
    if mode == 2:
        snapshot["mode2_s2_level"] = fill.s2_entry_level
        snapshot["mode2_s2_n"] = fill.s2_entry_n
        snapshot["mode2_subentry"] = fill.s2_entry_tag & 0x7
    if mode == 3:
        if fill.s1_pf:
            case = "s1_pf_override"
        elif fill.s1_af:
            case = "s1_af_override"
        else:
            s1_rwx_v = bool(
                fill.s1_entry_v
                and (fill.s1_entry_perm_r or fill.s1_entry_perm_x or fill.s1_entry_perm_w)
            )
            s2_fault = bool(fill.s2_gpf or fill.s2_gaf)
            if s2_fault and not s1_rwx_v:
                case = "s2_fault_override"
            else:
                case = "min_level"
        snapshot["mode3_inner_level_case"] = case
        s1n = fill.s1_entry_n
        s2n = fill.s2_entry_n
        combined = (
            (s1n & s2n)
            | (s1n & int(fill.s2_entry_level != 0))
            | (s2n & int(fill.s1_entry_level != 0))
        )
        snapshot["mode3_n_combine"] = "n_combined_1" if combined else "n_combined_0"
    return snapshot


def _touch_snapshot(req: CycleRequest, info: StepInfo, actual: dict[str, int]) -> dict:
    write_valid = int(bool(req.fill.valid))
    if actual["touch_valid"]:
        touch_source = "write_touch" if req.fill.valid else "read_touch"
    else:
        touch_source = "no_touch"

    rv = bool(req.lookup.valid)
    wv = bool(req.fill.valid)
    if wv and rv:
        scenario = (
            "concurrent_same_way"
            if info.write_way_matches_read
            else "concurrent_diff_way"
        )
    elif wv:
        scenario = "write_only"
    elif rv:
        scenario = "read_hit_only" if actual["hit"] else "read_miss_no_touch"
    else:
        scenario = "idle"

    way_range = actual["touch_bits"] if actual["touch_valid"] else NA
    return {
        "write_valid": write_valid,
        "touch_source": touch_source,
        "touch_scenario": scenario,
        "touch_way_range": way_range,
    }


class TLBFAEnv:
    """Transaction environment exposing one rising-edge cycle API."""

    def __init__(self, dut, ut_check=None, *, record_coverage: bool = True):
        self.dut = dut
        self.ut_check = ut_check
        self.record_coverage = bool(record_coverage)
        self.ports: BoundPorts = bind_ports(dut)
        self.driver: TLBFADriver | None = None
        self.monitor: TLBFAMonitor | None = None
        self.backend = None
        self.execution = None
        self._execution_cm = None
        self._monitor_cm = None
        self.model = TLBFAReferenceModel()
        self.checker = TLBFAChecker(ut_check)
        self.current_context = Context()
        self.pf_clear_level = 0
        self.cycle_index = 0
        self.coverage_trace: list[CoverageSample] = []
        self._prev_read_valid = 0
        self._prev_context = self.current_context.as_dict()
        self._session_active = False
        self._pending: OfferedTransaction | None = None
        self._post_reset_probe_pending = False
        self._post_reset_hit_pending = False
        self._post_reset_refill_seen = False

    # ------------------------------------------------------------------
    # session lifecycle
    # ------------------------------------------------------------------
    async def open(self):
        if self._session_active:
            raise RuntimeError("TLBFAEnv session is already open")
        self.dut.InitClock("clock")
        self.driver = TLBFADriver(self.dut, self.ports)
        self.monitor = TLBFAMonitor(self.dut, self.ports)
        self.driver.preload(CycleRequest.idle(Context(), 0), reset=1)
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self._execution_cm = Execution(self.backend)
        self.execution = await self._execution_cm.__aenter__()
        self._monitor_cm = self.monitor.start(self.execution)
        await self._monitor_cm.__aenter__()
        self._session_active = True
        await self.reset()

    async def close(self):
        if not self._session_active:
            return
        self._session_active = False
        try:
            if self._monitor_cm is not None:
                await self._monitor_cm.__aexit__(None, None, None)
        finally:
            try:
                if self._execution_cm is not None:
                    await self._execution_cm.__aexit__(None, None, None)
            finally:
                if self.backend is not None:
                    self.backend.close()

    async def __aenter__(self):
        await self.open()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()

    # ------------------------------------------------------------------
    # low-level edge/monitor alignment
    # ------------------------------------------------------------------
    async def _wait_record(self, event) -> DecodedSnapshot:
        target_tick = getattr(event, "tick", None)
        while True:
            snap = await self.monitor.recv_decoded()
            if target_tick is None or snap.tick is None:
                return snap
            if snap.tick == target_tick:
                return snap
            if snap.tick > target_tick:
                raise RuntimeError(
                    f"monitor tick {snap.tick} is ahead of awaited rising tick {target_tick}"
                )
            # Discard stale records from initial/pre-history edges.

    async def _drain_edge(self, event):
        await self._wait_record(event)

    @staticmethod
    def _verify_sampled_inputs(req: CycleRequest, sampled: dict[str, dict[str, int]]):
        expected = TLBFADriver.encode(req, reset=0)
        for group in SAMPLE_GROUPS:
            actual_group = sampled.get(group, {})
            for field, value in expected[group].items():
                if actual_group.get(field) != value:
                    raise RuntimeError(
                        f"driven input mismatch at {group}.{field}: "
                        f"expected {value}, sampled {actual_group.get(field)}"
                    )

    # ------------------------------------------------------------------
    # coverage sampling helpers
    # ------------------------------------------------------------------
    def _record(self, kind: str, snapshot: dict):
        self.coverage_trace.append(CoverageSample(kind=kind, snapshot=dict(snapshot)))
        if self.record_coverage:
            cov.SAMPLE_ENTRIES[kind](snapshot)

    def _input_snapshot(self, req: CycleRequest) -> dict:
        rv = int(bool(req.lookup.valid))
        wv = int(bool(req.fill.valid))
        fv = int(bool(req.sfence.valid))
        return {
            "read_req": rv,
            "write_req": wv,
            "fence_req": fv,
            "cycle_operation": cov.encode_cycle_operation(rv, wv, fv),
            "read_sequence": cov.classify_read_sequence(rv, self._prev_read_valid),
            "context_transition": cov.classify_context_transition(
                self._prev_context, req.context.as_dict()
            ),
            "pfclear_level": int(req.pf_clear),
        }

    def _lookup_snapshot(
        self, req: CycleRequest, expected: ExpectedOutputs, info: StepInfo, actual: dict[str, int]
    ) -> dict:
        mode = req.lookup.s2xlate
        if actual["hit"]:
            result = "hit"
        elif actual["multi_hit"]:
            result = "multihit"
        elif info.reject_mask:
            result = "rejected"
        else:
            result = "miss"

        level = NA
        n_bit = NA
        subentry = NA
        ppn_concat = "not_applicable"
        if expected.read_valid and expected.hit and actual["hit"] and info.matched_way is not None:
            entry = self.model.entries[info.matched_way]
            level = entry.level
            n_bit = entry.n
            subentry = req.lookup.vpn & 0x7
            ppn_concat = _ppn_concat_classification(entry)

        base_ways = info.base_candidate_ways
        if base_ways and info.matched_way is not None and info.matched_way in base_ways:
            chosen = info.matched_way
        elif base_ways:
            chosen = base_ways[0]
        else:
            chosen = None
        if chosen is None:
            asid_match = "no_candidate"
            vmid_match = "no_candidate"
        else:
            asid_match, vmid_match = _asid_vmid_classification(
                self.model.entries[chosen], mode, req.context
            )

        return {
            "mode": mode,
            "result": result,
            "level": level,
            "n_bit": n_bit,
            "subentry": subentry,
            "asid_match": asid_match,
            "vmid_match": vmid_match,
            "ppn_concat": ppn_concat,
        }

    def _clear_event_fields(
        self, req: CycleRequest, info: StepInfo, actual: dict[int, int]
    ) -> tuple[dict, list[str], bool]:
        ctx = req.context
        sf = req.sfence
        refresh_enabled = bool(ctx.pfRefresh_enable)
        pf_clear = int(req.pf_clear)

        if refresh_enabled:
            refresh_config = "enabled_pfclear_high" if pf_clear else "enabled_pfclear_low"
        else:
            refresh_config = "disabled"

        if req.sfence.valid:
            if sf.hg:
                priority = "hg"
            elif sf.hv:
                priority = "hv"
            else:
                priority = "normal"
            rs2 = int(sf.rs2)
            if priority == "normal":
                if sf.rs1:
                    branch = "rs1"
                elif ctx.priv_fenceVirt:
                    branch = "fencevirt"
                elif ctx.mbmc_BME and not ctx.mbmc_CMODE:
                    branch = "bme_ncmode"
                else:
                    branch = "address"
            else:
                branch = "not_applicable"
        else:
            priority = "none"
            rs2 = NA
            branch = "not_applicable"

        if info.d_s1_pf_mask:
            fault_d = "non_zero_s1_pf"
        elif info.d_s2_gpf_mask:
            fault_d = "mode23_s2_gpf"
        elif info.af_only_mask:
            fault_d = "af_only"
        else:
            fault_d = "no_fault"

        hw_reject = info.d_mask & info.from_hw_mask
        if hw_reject:
            reject_source = "hw_prefetch"
        elif info.redirect_clear_mask:
            reject_source = "refresh_pfclear"
        else:
            reject_source = "none"

        wmask = (
            (1 << req.fill.wayIdx)
            if (req.fill.valid and req.fill.wayIdx < 48)
            else 0
        )
        if req.sfence.valid and req.fill.valid:
            concurrency = "fence_plus_write"
        elif refresh_enabled and pf_clear and req.lookup.valid:
            concurrency = "fault_refresh_plus_read"
        elif info.mh_clear_mask and req.fill.valid:
            concurrency = "multihit_plus_write"
        elif refresh_enabled and pf_clear and req.fill.valid and (info.d_mask & wmask):
            concurrency = "refresh_plus_sameway_write"
        else:
            concurrency = "none"

        effects: list[str] = []
        if info.multihit_cleared_mask:
            effects.append("multihit_cleared")
        if info.fence_cleared_mask:
            if priority == "hg":
                effects.append("hg_cleared")
            elif priority == "hv":
                effects.append("hv_cleared")
            elif priority == "normal":
                effects.append("normal_cleared")
        if info.ordinary_cleared_mask:
            effects.append("refresh_cleared")
        if info.fault_rejected:
            effects.append("fault_rejected")
        if info.write_protected_mask:
            effects.append("write_protected_preserve")

        has_event = bool(
            req.sfence.valid
            or (refresh_enabled and pf_clear)
            or info.mh_clear_mask
            or actual.get("multi_hit", 0)
            or (
                req.lookup.valid
                and (info.d_mask or info.af_only_mask or info.fault_rejected)
            )
        )
        base = {
            "fault_d": fault_d,
            "reject_source": reject_source,
            "refresh_config": refresh_config,
            "sfence_priority": priority,
            "normal_ignore_branch": branch,
            "sfence_rs2": rs2,
            "clear_effect": "control_preserved",
            "reset_recovery": "not_applicable",
            "concurrency_kind": concurrency,
        }
        return base, effects, has_event

    def _reset_coverage_snapshot(self) -> dict:
        ctx = self.current_context
        sf = SfenceRequest(valid=0)
        pf_clear = self.pf_clear_level
        if ctx.pfRefresh_enable:
            refresh_config = "enabled_pfclear_high" if pf_clear else "enabled_pfclear_low"
        else:
            refresh_config = "disabled"
        d_s1 = False
        d_s2 = False
        af_only = False
        for e in self.model.entries:
            d_i = ((e.mode != 2) and bool(e.perm_pf)) or (
                (e.mode in (2, 3)) and bool(e.g_perm_pf)
            )
            if d_i:
                if e.perm_pf:
                    d_s1 = True
                if e.g_perm_pf:
                    d_s2 = True
            elif e.perm_af or e.g_perm_af:
                af_only = True
        if d_s1:
            fault_d = "non_zero_s1_pf"
        elif d_s2:
            fault_d = "mode23_s2_gpf"
        elif af_only:
            fault_d = "af_only"
        else:
            fault_d = "no_fault"
        return {
            "fault_d": fault_d,
            "reject_source": "none",
            "refresh_config": refresh_config,
            "sfence_priority": "none",
            "normal_ignore_branch": "not_applicable",
            "sfence_rs2": NA,
            "clear_effect": "reset_cleared",
            "reset_recovery": "not_applicable",
            "concurrency_kind": "none",
        }

    def _sample_cycle_coverage(
        self, req: CycleRequest, expected: ExpectedOutputs, info: StepInfo, actual: dict[str, int]
    ):
        self._record("input_sample", self._input_snapshot(req))
        if req.lookup.valid:
            self._record(
                "lookup_result",
                self._lookup_snapshot(req, expected, info, actual),
            )
        if req.fill.valid and req.fill.wayIdx < 48:
            self._record("fill_transform", _fill_transform_snapshot(req.fill))
        self._record("touch_notify", _touch_snapshot(req, info, actual))

        base, effects, has_event = self._clear_event_fields(req, info, actual)
        if has_event or effects:
            chosen_effects = effects if effects else ["control_preserved"]
            for effect in chosen_effects:
                snap = dict(base)
                snap["clear_effect"] = effect
                self._record("invalidate_clear", snap)

        # reset recovery tracking (probe miss then refill hit)
        rv = bool(req.lookup.valid)
        wv = bool(req.fill.valid)
        if self._post_reset_probe_pending and rv and not wv:
            self._post_reset_probe_pending = False
            if actual["hit"] == 0 and actual["multi_hit"] == 0:
                snap = dict(base)
                if effects:
                    snap["clear_effect"] = effects[0]
                snap["reset_recovery"] = "post_reset_probe_miss"
                self._record("invalidate_clear", snap)
                self._post_reset_hit_pending = True
                self._post_reset_refill_seen = False
        if self._post_reset_hit_pending:
            if wv and req.fill.wayIdx < 48:
                self._post_reset_refill_seen = True
            if self._post_reset_refill_seen and rv and actual["hit"] == 1:
                snap = dict(base)
                if effects:
                    snap["clear_effect"] = effects[0]
                snap["reset_recovery"] = "refill_then_hit"
                self._record("invalidate_clear", snap)
                self._post_reset_hit_pending = False
                self._post_reset_refill_seen = False

    # ------------------------------------------------------------------
    # public transaction API
    # ------------------------------------------------------------------
    async def reset(self, *, context: Context | None = None):
        if not self._session_active:
            raise RuntimeError("TLBFAEnv session is not open")
        if self._pending is not None and self._pending.state in ("offered", "accepted"):
            raise RuntimeError(
                f"cannot reset while transaction {self._pending.index} is "
                f"{self._pending.state!r}"
            )
        if context is not None and not isinstance(context, Context):
            raise TypeError("context must be a Context instance")
        self._pending = None
        reset_snapshot = self._reset_coverage_snapshot()
        idle_ctx = context or Context()
        idle = CycleRequest.idle(idle_ctx, pf_clear=0)
        # Keep reset asserted across a rising edge while all valids are 0,
        # then release it in the falling drive window and leave one idle edge.
        self.driver.preload(idle, reset=1)
        await self.driver.drive_at_fall(idle, reset=1)
        ev = await self.driver.await_rising()
        await self._drain_edge(ev)
        await self.driver.drive_at_fall(idle, reset=0)
        ev = await self.driver.await_rising()
        await self._drain_edge(ev)

        self.model.reset()
        self.current_context = context or Context()
        self.pf_clear_level = 0
        self._prev_read_valid = 0
        self._prev_context = self.current_context.as_dict()
        self.cycle_index = 0
        self._post_reset_probe_pending = True
        self._post_reset_hit_pending = False
        self._post_reset_refill_seen = False
        self._record("invalidate_clear", reset_snapshot)

    def set_context(self, context: Context | None = None, **changes) -> Context:
        if context is not None and changes:
            raise TypeError("provide either a Context or keyword changes, not both")
        if context is not None:
            self.current_context = context
        elif changes:
            self.current_context = self.current_context.replace(**changes)
        return self.current_context

    def _complete_transaction(self, tx: OfferedTransaction):
        self.cycle_index += 1
        self._prev_read_valid = int(bool(tx.request.lookup.valid))
        self._prev_context = tx.request.context.as_dict()

    async def offer(
        self,
        *,
        lookup: LookupRequest | None = None,
        fill: FillRequest | None = None,
        sfence: SfenceRequest | None = None,
        context: Context | None = None,
        pf_clear: int | None = None,
        units: dict[str, str] | None = None,
        check: bool = True,
    ) -> OfferedTransaction:
        """Validate a request and present it at the next falling drive window.

        All illegal types, ranges, unknown fields and missing fields are
        rejected before any pin is driven or clock edge is advanced.  The
        returned handle records the offered stage; acceptance happens only when
        ``await tx.accept()`` reaches the rising sampling edge.
        """
        if not self._session_active:
            raise RuntimeError("TLBFAEnv session is not open")
        if self._pending is not None and self._pending.state in ("offered", "accepted"):
            raise RuntimeError(
                f"transaction {self._pending.index} is {self._pending.state!r}; "
                "accept and produce its response before offering the next request"
            )

        new_context = self.current_context
        if context is not None:
            if not isinstance(context, Context):
                raise TypeError("context must be a Context instance")
            new_context = context

        new_pf_clear = self.pf_clear_level
        if pf_clear is not None:
            if isinstance(pf_clear, bool):
                pf_value = int(pf_clear)
            elif isinstance(pf_clear, int):
                pf_value = pf_clear
            else:
                raise TypeError("pf_clear must be 0 or 1")
            if pf_value not in (0, 1):
                raise ValueError("pf_clear must be 0 or 1")
            new_pf_clear = pf_value

        lookup_req = lookup if lookup is not None else LookupRequest(valid=0)
        fill_req = fill if fill is not None else FillRequest(valid=0)
        sfence_req = sfence if sfence is not None else SfenceRequest(valid=0)
        if not isinstance(lookup_req, LookupRequest):
            raise TypeError("lookup must be a LookupRequest")
        if not isinstance(fill_req, FillRequest):
            raise TypeError("fill must be a FillRequest")
        if not isinstance(sfence_req, SfenceRequest):
            raise TypeError("sfence must be a SfenceRequest")

        req = CycleRequest(
            lookup=lookup_req,
            fill=fill_req,
            sfence=sfence_req,
            context=new_context,
            pf_clear=new_pf_clear,
        )
        self.current_context = new_context
        self.pf_clear_level = new_pf_clear
        tx = OfferedTransaction(
            self, self.cycle_index, req, units=units, check=check
        )
        await self.driver.drive_at_fall(req, reset=0)
        self._pending = tx
        return tx

    async def cycle(
        self,
        *,
        lookup: LookupRequest | None = None,
        fill: FillRequest | None = None,
        sfence: SfenceRequest | None = None,
        context: Context | None = None,
        pf_clear: int | None = None,
        units: dict[str, str] | None = None,
        check: bool = True,
    ) -> CycleObservation:
        tx = await self.offer(
            lookup=lookup,
            fill=fill,
            sfence=sfence,
            context=context,
            pf_clear=pf_clear,
            units=units,
            check=check,
        )
        await tx.accept()
        response = tx.response()
        return CycleObservation(response=response)

    async def lookup(
        self,
        vpn: int,
        s2xlate: int = 0,
        *,
        context: Context | None = None,
        pf_clear: int | None = None,
        units: dict[str, str] | None = None,
        check: bool = True,
    ) -> CycleObservation:
        req = LookupRequest(valid=1, vpn=vpn, s2xlate=s2xlate)
        return await self.cycle(
            lookup=req,
            fill=FillRequest(valid=0),
            sfence=SfenceRequest(valid=0),
            context=context,
            pf_clear=pf_clear,
            units=units,
            check=check,
        )

    async def fill(
        self,
        request: FillRequest | None = None,
        *,
        units: dict[str, str] | None = None,
        check: bool = True,
        **kwargs,
    ) -> CycleObservation:
        if request is not None and kwargs:
            raise TypeError("provide either a FillRequest or keyword fields, not both")
        req = request if request is not None else FillRequest(**kwargs)
        return await self.cycle(
            lookup=LookupRequest(valid=0),
            fill=req,
            sfence=SfenceRequest(valid=0),
            units=units,
            check=check,
        )

    async def maintenance(
        self,
        sfence: SfenceRequest | None = None,
        *,
        pf_clear: int | None = None,
        lookup: LookupRequest | None = None,
        fill: FillRequest | None = None,
        context: Context | None = None,
        units: dict[str, str] | None = None,
        check: bool = True,
        **sfence_kwargs,
    ) -> CycleObservation:
        if sfence is not None and sfence_kwargs:
            raise TypeError("provide either an SfenceRequest or keyword fields, not both")
        sf_req = sfence if sfence is not None else SfenceRequest(**sfence_kwargs)
        return await self.cycle(
            lookup=lookup,
            fill=fill,
            sfence=sf_req,
            context=context,
            pf_clear=pf_clear,
            units=units,
            check=check,
        )

    async def idle(self, cycles: int = 1, *, units: dict[str, str] | None = None):
        observations = []
        for _ in range(cycles):
            observations.append(
                await self.cycle(
                    lookup=LookupRequest(valid=0),
                    fill=FillRequest(valid=0),
                    sfence=SfenceRequest(valid=0),
                    units=units,
                )
            )
        return observations

    async def finish(self, *, observe_cycles: int = 0, timeout_cycles=None) -> None:
        """Settle the environment after all lookups have been consumed.

        The DUT has fixed one-cycle latency and no outstanding queue; optional
        observe cycles verify idle touch/conflict silence after the last
        transaction.  ``timeout_cycles`` is accepted for interface symmetry.
        An offered-but-not-accepted or accepted-but-not-responded transaction is
        an unresolved obligation and refuses finish instead of auto-completing.
        """
        if self._pending is not None and self._pending.state in ("offered", "accepted"):
            raise RuntimeError(
                f"cannot finish: transaction {self._pending.index} is "
                f"{self._pending.state!r}; every accepted request needs a response"
            )
        if self._session_active and observe_cycles:
            await self.idle(observe_cycles)
        self._pending = None
