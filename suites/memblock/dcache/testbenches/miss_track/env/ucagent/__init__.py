"""Real-DUT environment for MissTrack on the current public-9b0eeb0a5 interface.

The environment owns the executable cycle transaction path: map request fields to
public ports, step the clock through Toffee's Execution backend, update the
independent software model, observe all public io_spec outputs as immutable
samples, and sample formal coverage on the same observation path.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional, Sequence, Tuple

from toffee import CombStable, FallingEdge, RisingEdge, SamplingMonitor

from suites.memblock.dcache.testbenches.miss_track.coverage.ucagent import MissTrackCoverage
from suites.memblock.dcache.testbenches.miss_track.env.ucagent.bundle import MissTrackBundle
from suites.memblock.dcache.testbenches.miss_track.model.ucagent import (
    CycleInfo,
    MissTrackModel,
    index_of,
    src_vline_of,
    way_is_single,
)
from suites.memblock.dcache.testbenches.miss_track.transactions.ucagent import (
    CycleOutput,
    CycleRequest,
    Install,
    Invalidate,
    LaneInput,
    S2Train,
)


@dataclass(frozen=True)
class CycleOutcome:
    """Immutable result of one clock cycle on the real DUT."""

    cycle: int
    request: CycleRequest
    expected: Tuple[int, int, int]
    actual: Tuple[int, int, int]
    output: CycleOutput
    info: CycleInfo


def _index_hi(vaddr: int) -> int:
    hi = 0
    for bit in range(12, 48, 2):
        hi ^= (vaddr >> bit) & 0x3
    return hi & 0x3


class MissTrackEnv:
    """Cycle-accurate port environment and independent comparison support."""

    def __init__(self, dut, coverage: Optional[MissTrackCoverage] = None,
                 ut_check=None) -> None:
        self.dut = dut
        self.bundle = MissTrackBundle(dut)
        self.coverage = coverage
        self.ut_check = ut_check
        self.model = MissTrackModel()
        self.cycles = 0
        self.monitor: SamplingMonitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=lambda event: self.bundle.sample(cycle=self.cycles),
            capacity=16,
        )
        self._monitor_attached = False
        self._prev_observed_sampled = [False, False, False]
        self._seen_bubble = [False, False, False]

    def attach_monitor(self, monitor: Optional[SamplingMonitor] = None) -> None:
        """Enable the Execution-managed rising-edge output sampler."""
        if monitor is not None:
            self.monitor = monitor
        self._monitor_attached = True

    # ------------------------------------------------------------ checking
    def check(self, ids: str | Iterable[str], expected, actual) -> None:
        """Compare one observed value against the independent expected value."""
        if self.ut_check is None:
            raise RuntimeError("ut_check fixture was not supplied to the environment")
        if isinstance(ids, str):
            ids = [ids]
        for mid in ids:
            self.ut_check(mid, expected=expected, actual=actual)

    # ------------------------------------------------------------ clocking
    async def reset(self, *, record_coverage: bool = False) -> Tuple[int, int, int]:
        """Asynchronously assert reset, then deassert and settle one idle edge."""
        had_entries = any(e.valid for e in self.model.entries)
        await FallingEdge(self.dut.clock)
        self.bundle.drive(CycleRequest(), reset=True)
        self.model.reset_state()
        self._prev_observed_sampled = [False, False, False]
        self._seen_bubble = [False, False, False]
        await RisingEdge(self.dut.clock)
        if self._monitor_attached:
            await self.monitor.recv()
        await FallingEdge(self.dut.clock)
        self.bundle.drive(CycleRequest(), reset=False)
        await RisingEdge(self.dut.clock)
        if self._monitor_attached:
            got = (await self.monitor.recv()).value.as_tuple()
        else:
            got = self.bundle.sample(cycle=self.cycles).as_tuple()
        self.cycles += 1
        if self.coverage is not None and record_coverage:
            self.coverage.sample_query(reset="reset_spec")
            if had_entries:
                self.coverage.sample_query(reset="reset_table")
        return got

    async def cycle(self, request: CycleRequest = CycleRequest(), *,
                    context: str = "cycle") -> CycleOutcome:
        """Drive one legal cycle, advance one rising edge, sample all outputs."""
        expected, info = self.model.step(request)
        await FallingEdge(self.dut.clock)
        self.bundle.drive(request)
        await CombStable()
        output = self.bundle.sample(cycle=self.cycles)
        await RisingEdge(self.dut.clock)
        if self._monitor_attached:
            await self.monitor.recv()
        actual = output.as_tuple()
        if self.coverage is not None:
            self._sample_coverage(request, info, actual)
        outcome = CycleOutcome(
            cycle=self.cycles,
            request=request,
            expected=expected,
            actual=actual,
            output=output,
            info=info,
        )
        self.cycles += 1
        return outcome

    # ------------------------------------------------------- coverage path
    def _sample_coverage(self, request: CycleRequest, info: CycleInfo,
                         actual: Tuple[int, int, int]) -> None:
        cov = self.coverage
        if cov is None:
            return

        # Observed output in this cycle comes from the S1 registers captured at
        # the previous rising edge (gated by current io_clear).
        for lane in range(3):
            kind = info.query_kinds[lane]
            value = actual[lane]
            sampled = bool(info.observed_sampled[lane])
            prev_sampled = self._prev_observed_sampled[lane]
            if sampled:
                cov.sample_query(lane=lane)
                if kind == "unique" and value == 0:
                    cov.sample_query(query_unique="unique_hit")
                elif kind == "miss" and value == 1:
                    cov.sample_query(
                        query_miss="other_miss" if info.observed_pre_has_entry[lane]
                        else "empty_miss"
                    )
                elif kind == "multi" and value == 1:
                    cov.sample_query(query_multi="multi_candidate")
                if self._seen_bubble[lane]:
                    cov.sample_query(query_bubble="resume_after_bubble")
                    self._seen_bubble[lane] = False
            else:
                if prev_sampled and value == 0:
                    cov.sample_query(query_bubble="bubble_zero")
                    self._seen_bubble[lane] = True
            self._prev_observed_sampled[lane] = sampled

        # Event / arbitration / table classification.
        if info.multi_way_install:
            cov.sample_events(install="install_multi")
        if info.events[0].valid and (info.chosen == 0 or info.matched_existing[0]):
            cov.sample_events(install="install_single")
        if request.install.valid and way_is_single(request.install.way) and request.invalidate.valid:
            if info.install_suppressed_by_invalidate:
                cov.sample_events(install_inv="install_inv_suppressed")
            elif info.events[0].valid and (info.chosen == 0 or info.matched_existing[0]):
                cov.sample_events(install_inv="install_inv_allowed")

        for lane, lane_input in enumerate(request.lanes):
            if not lane_input.s2_valid:
                continue
            if not way_is_single(lane_input.s2_way):
                cov.sample_events(s2train="train_multi")
            elif not info.events[lane + 1].valid:
                cov.sample_events(s2train="train_suppressed")
            elif info.canonical[lane + 1] and (
                info.chosen == lane + 1 or info.matched_existing[lane + 1]
            ):
                cov.sample_events(s2train="train_basic")
                cov.sample_maintenance(clear_supp="clear_next_train_control")

        # Way encoding coverage from observed event/invalidate way masks.
        way_values = []
        if request.install.valid:
            way_values.append(request.install.way)
        for lane_input in request.lanes:
            if lane_input.s2_valid:
                way_values.append(lane_input.s2_way)
        if request.invalidate.valid:
            way_values.append(request.invalidate.way)
        for way in way_values:
            if way_is_single(way):
                bit = {1: 0, 2: 1, 4: 2, 8: 3}[way]
                cov.sample_events(way_encode=f"way{bit}")
            else:
                cov.sample_events(way_encode="way_multi")

        if any(info.shadowed[j] and info.events[j].valid for j in range(4)):
            cov.sample_events(event_merge="merge_same_key")
        if any(info.matched_existing[j] for j in range(4)):
            cov.sample_events(event_merge="merge_existing_update")
        if info.candidate_indices and not request.clear:
            cov.sample_events(event_arb="arb_one_insert")
        if len(info.candidate_indices) > 1 and not request.clear:
            cov.sample_events(event_arb="arb_drop")
            cov.sample_events(arb_order="arb_rotate")

        # Maintenance coverage.
        if request.invalidate.valid:
            if info.invalidate_hit_count > 0:
                cov.sample_maintenance(invalidate="invalidate_hit")
            else:
                cov.sample_maintenance(invalidate="invalidate_miss")
        if request.clear:
            cov.sample_maintenance(clear="clear_empty")
            if all(v == 0 for v in actual):
                cov.sample_maintenance(clear="clear_suppressed")
            if info.clear_no_insert:
                cov.sample_maintenance(clear="clear_no_insert")
        if info.suppressed_by_previous_clear and any(
            lane_input.s2_valid and way_is_single(lane_input.s2_way)
            for lane_input in request.lanes
        ):
            cov.sample_maintenance(clear_supp="clear_next_train_suppressed")

        # Table index / replacement coverage.
        effective_vaddrs = []
        if info.events[0].valid:
            effective_vaddrs.append(request.install.vaddr)
        for lane, lane_input in enumerate(request.lanes):
            if info.events[lane + 1].valid:
                effective_vaddrs.append(lane_input.s2_vaddr)
        for vaddr in effective_vaddrs:
            if _index_hi(vaddr) == 0:
                cov.sample_table(index="index_low")
            else:
                cov.sample_table(index="index_xor")
        if info.inserted:
            if info.full_victim:
                cov.sample_table(replace="replace_full")
                if info.ptr_reset_pending_before:
                    cov.sample_table(replace="replace_ptr_reset")
            else:
                cov.sample_table(replace="replace_empty")

    # ------------------------------------------------------- convenience
    async def install_event(self, vaddr: int, way: int = 0x1, *,
                            context: str = "install", **kwargs) -> CycleOutcome:
        return await self.cycle(
            CycleRequest(install=Install(valid=True, vaddr=vaddr, way=way)),
            context=context, **kwargs,
        )

    async def train_event(self, lane: int, vaddr: int, way: int = 0x1, *,
                          context: str = "s2train", **kwargs) -> CycleOutcome:
        lanes = [LaneInput() for _ in range(3)]
        lanes[lane] = LaneInput(s2_valid=True, s2_vaddr=vaddr, s2_way=way)
        return await self.cycle(
            CycleRequest(lanes=tuple(lanes)), context=context, **kwargs,
        )

    async def invalidate_event(self, idx: int, way: int = 0xF, *,
                               context: str = "invalidate", **kwargs) -> CycleOutcome:
        return await self.cycle(
            CycleRequest(invalidate=Invalidate(valid=True, idx=idx, way=way)),
            context=context, **kwargs,
        )

    async def clear_event(self, *, context: str = "clear", **kwargs) -> CycleOutcome:
        return await self.cycle(CycleRequest(clear=True), context=context, **kwargs)

    async def query(self, vaddr: int, lane: int = 0, *, clear: bool = False,
                    context: str = "query", **kwargs) -> CycleOutcome:
        """Issue S0 query in one cycle, then return the next-cycle S1 observation."""
        lanes = [LaneInput() for _ in range(3)]
        lanes[lane] = LaneInput(s0_valid=True, s0_vaddr=vaddr)
        await self.cycle(
            CycleRequest(lanes=tuple(lanes)),
            context=f"{context} s0", **kwargs,
        )
        return await self.cycle(
            CycleRequest(clear=clear),
            context=f"{context} s1", **kwargs,
        )

    async def idle(self, *, context: str = "idle", **kwargs) -> CycleOutcome:
        return await self.cycle(CycleRequest(), context=context, **kwargs)
