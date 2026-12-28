"""IssueQueueStdMoud_1 environment built on the real Picker DUT."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from toffee import (
    Bundle,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    XCommClockBackend,
)

from suites.backend.int_region.testbenches.iq_std_moud_1.coverage import IssueQueueCoverage, create_coverage
from suites.backend.int_region.testbenches.iq_std_moud_1.env.bundle import IssueQueueInputs, IssueQueueOutputs
from suites.backend.int_region.testbenches.iq_std_moud_1.transactions import FU_MOU, FU_STU, MicroOp


def _declared_ports(dut: Any) -> Bundle:
    """Explicit DUT-port declaration visible to the environment checker."""
    return Bundle.bind(
        dut,
        {
            "reset": Field("reset", width=1),
            "io_flush_valid": Field("io_flush_valid", width=1),
            "io_flush_bits_level": Field("io_flush_bits_level", width=1),
            "io_flush_bits_robIdx_flag": Field(
                "io_flush_bits_robIdx_flag", width=1
            ),
            "io_flush_bits_robIdx_value": Field(
                "io_flush_bits_robIdx_value", width=8
            ),
            "io_flush_bits_robIdx_isFormer": Field(
                "io_flush_bits_robIdx_isFormer", width=1
            ),
            "io_enq_0_valid": Field("io_enq_0_valid", width=1),
            "io_enq_0_bits_fuType": Field("io_enq_0_bits_fuType", width=32),
            "io_enq_0_bits_robIdx_value": Field(
                "io_enq_0_bits_robIdx_value", width=8
            ),
            "io_enq_0_bits_srcState_0": Field(
                "io_enq_0_bits_srcState_0", width=1
            ),
            "io_enq_1_valid": Field("io_enq_1_valid", width=1),
            "io_enq_1_bits_fuType": Field("io_enq_1_bits_fuType", width=32),
            "io_enq_1_bits_robIdx_value": Field(
                "io_enq_1_bits_robIdx_value", width=8
            ),
            "io_enq_1_bits_srcState_0": Field(
                "io_enq_1_bits_srcState_0", width=1
            ),
            "io_og0Resp_0_failed": Field("io_og0Resp_0_failed", width=1),
            "io_s0Resp_0_failed": Field("io_s0Resp_0_failed", width=1),
            "io_s1Resp_0_failed": Field("io_s1Resp_0_failed", width=1),
            "io_s1Resp_0_finalSuccess": Field(
                "io_s1Resp_0_finalSuccess", width=1
            ),
            "io_wakeupFromWB_0_valid": Field(
                "io_wakeupFromWB_0_valid", width=1
            ),
            "io_wakeupFromWB_0_bits_rfWen": Field(
                "io_wakeupFromWB_0_bits_rfWen", width=1
            ),
            "io_wakeupFromWB_0_bits_pdest": Field(
                "io_wakeupFromWB_0_bits_pdest", width=8
            ),
            "io_ldCancel_0_ld2Cancel": Field(
                "io_ldCancel_0_ld2Cancel", width=1
            ),
            "io_ldCancel_1_ld2Cancel": Field(
                "io_ldCancel_1_ld2Cancel", width=1
            ),
            "io_ldCancel_2_ld2Cancel": Field(
                "io_ldCancel_2_ld2Cancel", width=1
            ),
            "io_enq_0_ready": Field("io_enq_0_ready", width=1),
            "io_wakeupToLRQ_0_valid": Field(
                "io_wakeupToLRQ_0_valid", width=1
            ),
            "io_wakeupToLRQ_0_bits_sqIdx_value": Field(
                "io_wakeupToLRQ_0_bits_sqIdx_value", width=6
            ),
            "io_deqDelay_0_valid": Field("io_deqDelay_0_valid", width=1),
            "io_deqDelay_0_bits_rcIdx_0": Field(
                "io_deqDelay_0_bits_rcIdx_0", width=6
            ),
            "io_deqDelay_0_bits_fuType": Field(
                "io_deqDelay_0_bits_fuType", width=32
            ),
            "io_deqDelay_0_bits_robIdx_flag": Field(
                "io_deqDelay_0_bits_robIdx_flag", width=1
            ),
            "io_deqDelay_0_bits_robIdx_value": Field(
                "io_deqDelay_0_bits_robIdx_value", width=8
            ),
            "io_deqDelay_0_bits_robIdx_isFormer": Field(
                "io_deqDelay_0_bits_robIdx_isFormer", width=1
            ),
            "io_deqDelay_0_bits_chanelIdx": Field(
                "io_deqDelay_0_bits_chanelIdx", width=3
            ),
            "io_deqDelay_0_bits_dataSources_0_value": Field(
                "io_deqDelay_0_bits_dataSources_0_value", width=4
            ),
            "io_deqDelay_0_bits_loadDependency_0": Field(
                "io_deqDelay_0_bits_loadDependency_0", width=2
            ),
            "io_deqOg1Payload_0_isRVC": Field(
                "io_deqOg1Payload_0_isRVC", width=1
            ),
            "io_deqOg1Payload_0_fuOpType": Field(
                "io_deqOg1Payload_0_fuOpType", width=12
            ),
            "io_deqOg1Payload_0_psrc_0": Field(
                "io_deqOg1Payload_0_psrc_0", width=8
            ),
            "io_deqOg1Payload_0_sqIdx_value": Field(
                "io_deqOg1Payload_0_sqIdx_value", width=6
            ),
        },
    )


@dataclass(frozen=True)
class CycleEvent:
    cycle: int
    inputs: dict[str, int]
    pre: dict[str, int]
    post: dict[str, int]

    @property
    def deq_valid(self) -> int:
        """Return the post-edge dequeue valid state."""
        return self.post["io_deqDelay_0_valid"]

    @property
    def lrq_valid(self) -> int:
        """Return the post-edge LRQ wakeup valid state."""
        return self.post["io_wakeupToLRQ_0_valid"]

    @property
    def enq_ready(self) -> int:
        """Return the post-edge shared enqueue-ready state."""
        return self.post["io_enq_0_ready"]


@dataclass(frozen=True)
class OfferResult:
    accepted_0: bool
    accepted_1: bool
    event: CycleEvent


@dataclass(frozen=True)
class IssueObservation:
    cycle: int
    payload: dict[str, int]
    op: MicroOp | None
    event: CycleEvent

    @property
    def rob_flag(self) -> int:
        """Return the observed ROB flag bit."""
        return self.payload["io_deqDelay_0_bits_robIdx_flag"]

    @property
    def lrq_wakeup(self) -> int:
        """Return the observed LRQ wakeup valid bit."""
        return self.payload["io_wakeupToLRQ_0_valid"]


class IssueQueueEnv:
    """Single-owner transaction environment for the real DUT."""

    def __init__(self, dut: Any, coverage: IssueQueueCoverage | None = None):
        self.dut = dut
        self.port_view = _declared_ports(dut)
        self.inputs = IssueQueueInputs(dut)
        self.outputs = IssueQueueOutputs(dut)
        self.coverage = coverage or create_coverage()
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(dut)
        self.cycle = 0
        self.events: list[CycleEvent] = []
        self.accepted: list[MicroOp] = []
        self.issues: list[IssueObservation] = []
        self.completed: list[MicroOp] = []
        self._by_identity: dict[tuple[int, int, int], MicroOp] = {}

    @asynccontextmanager
    async def execution(self):
        """Own the one Execution that advances this DUT environment."""
        async with Execution(self.backend):
            yield self

    def close(self) -> None:
        """Close the backend after the Execution context has exited."""
        self.backend.close()

    @property
    def last_event(self) -> CycleEvent:
        if not self.events:
            raise RuntimeError("no DUT cycle has been executed")
        return self.events[-1]

    def _record_event(
        self,
        updates: dict[str, int],
        pre: dict[str, int],
        post: dict[str, int],
    ) -> CycleEvent:
        event = CycleEvent(
            cycle=self.cycle,
            inputs=dict(updates),
            pre=pre,
            post=post,
        )
        self.cycle += 1
        self.events.append(event)

        ready = bool(pre["io_enq_0_ready"])
        flush = bool(updates.get("io_flush_valid", 0))
        valid_0 = bool(updates.get("io_enq_0_valid", 0))
        valid_1 = bool(updates.get("io_enq_1_valid", 0))
        accepted_count = int(ready and not flush) * (int(valid_0) + int(valid_1))
        if not valid_0 and not valid_1:
            block_reason = 0
        elif accepted_count:
            block_reason = 0
        elif flush:
            block_reason = 1
        else:
            block_reason = 2
        self.coverage.sample_admit(
            reset_state=0 if updates.get("reset", 0) else 1,
            accept_width=accepted_count,
            block_reason=block_reason,
            occupancy=1 if len(self._by_identity) >= 16 else 0,
        )

        if post["io_deqDelay_0_valid"]:
            identity = (
                post["io_deqDelay_0_bits_robIdx_flag"],
                post["io_deqDelay_0_bits_robIdx_value"],
                post["io_deqDelay_0_bits_robIdx_isFormer"],
            )
            observation = IssueObservation(
                cycle=event.cycle,
                payload=dict(post),
                op=self._by_identity.get(identity),
                event=event,
            )
            self.issues.append(observation)
        return event

    async def step(self, cycles: int = 1, **updates: int) -> list[CycleEvent]:
        """Drive one complete falling-edge/rising-edge cycle per iteration."""
        if cycles < 1:
            raise ValueError("cycles must be positive")
        result: list[CycleEvent] = []
        for _ in range(cycles):
            await FallingEdge(self.dut.clock)
            self.inputs.drive(**updates)
            pre = self.outputs.sample()
            await RisingEdge(self.dut.clock)
            post = self.outputs.sample()
            result.append(self._record_event(self.inputs.current(), pre, post))
        return result

    async def reset(self, reset_cycles: int = 2) -> list[CycleEvent]:
        events = await self.step(cycles=reset_cycles, reset=1)
        for _ in range(4):
            events.extend(await self.step(cycles=1, reset=0))
            if events[-1].post["io_enq_0_ready"]:
                return events
        return events

    async def offer(
        self,
        op0: MicroOp | None = None,
        op1: MicroOp | None = None,
        flush: int = 0,
        **extra: int,
    ) -> OfferResult:
        if op0 is None and op1 is None:
            raise ValueError("offer requires at least one operation")
        updates: dict[str, int] = {}
        if op0 is not None:
            updates.update(op0.to_inputs(0))
        if op1 is not None:
            updates.update(op1.to_inputs(1))
        if flush:
            updates["io_flush_valid"] = int(bool(flush))
        updates.update(extra)
        event = (await self.step(cycles=1, **updates))[0]
        ready = bool(event.pre["io_enq_0_ready"])
        flush_active = bool(updates.get("io_flush_valid", 0))
        accepted_0 = op0 is not None and ready and not flush_active
        accepted_1 = op1 is not None and ready and not flush_active
        if accepted_0 and op0 is not None:
            self.accepted.append(op0)
            self._by_identity[op0.identity] = op0
        if accepted_1 and op1 is not None:
            self.accepted.append(op1)
            self._by_identity[op1.identity] = op1
        return OfferResult(accepted_0, accepted_1, event)

    async def idle(self, cycles: int = 1, **updates: int) -> list[CycleEvent]:
        return await self.step(cycles=cycles, **updates)

    async def wakeup_wb(
        self,
        pdest: int,
        rf_wen: int = 1,
        **extra: int,
    ) -> CycleEvent:
        updates = {
            "io_wakeupFromWB_0_valid": 1,
            "io_wakeupFromWB_0_bits_rfWen": rf_wen,
            "io_wakeupFromWB_0_bits_pdest": pdest,
        }
        updates.update(extra)
        return (await self.step(cycles=1, **updates))[0]

    def wakeup_wb_overrides(self, pdest: int, rf_wen: int = 1) -> dict[str, int]:
        """Build the semantic WB wakeup input overrides for one cycle."""
        return {
            "io_wakeupFromWB_0_valid": 1,
            "io_wakeupFromWB_0_bits_rfWen": int(bool(rf_wen)),
            "io_wakeupFromWB_0_bits_pdest": pdest & 0xFF,
        }

    def wakeup_iq_overrides(
        self,
        slot: int,
        pdest: int,
        rf_wen: int = 1,
        rc_dest: int = 0,
    ) -> dict[str, int]:
        """Build the semantic immediate IQ wakeup overrides for one slot."""
        if not 0 <= slot <= 8:
            raise ValueError(f"IQ wakeup slot {slot} outside 0..8")
        updates = {
            f"io_wakeupFromIQ_{slot}_bits_rfWen": int(bool(rf_wen)),
            f"io_wakeupFromIQ_{slot}_bits_pdest": pdest & 0xFF,
            f"io_wakeupFromIQ_{slot}_bits_rcDest": rc_dest & 0x3F,
        }
        if slot <= 5:
            updates[f"io_wakeupFromIQ_{slot}_bits_is0Lat"] = 0
        return updates

    def wakeup_batch_overrides(self, ops: list[MicroOp]) -> dict[str, int]:
        """Build one legal batch wakeup cycle for up to ten transactions."""
        if not ops or len(ops) > 10:
            raise ValueError("wake batch must contain 1..10 operations")
        updates: dict[str, int] = {}
        for slot, op in enumerate(ops[:9]):
            updates.update(self.wakeup_iq_overrides(slot, op.psrc))
        if len(ops) == 10:
            updates.update(self.wakeup_wb_overrides(ops[9].psrc))
        return updates

    async def wakeup_iq(
        self,
        slot: int,
        pdest: int,
        rf_wen: int = 1,
        **extra: int,
    ) -> CycleEvent:
        if not 0 <= slot <= 8:
            raise ValueError(f"IQ wakeup slot {slot} outside 0..8")
        updates = {
            f"io_wakeupFromIQ_{slot}_bits_rfWen": rf_wen,
            f"io_wakeupFromIQ_{slot}_bits_pdest": pdest,
            f"io_wakeupFromIQ_{slot}_bits_rcDest": 0,
        }
        if slot <= 5:
            updates[f"io_wakeupFromIQ_{slot}_bits_is0Lat"] = 0
        updates.update(extra)
        return (await self.step(cycles=1, **updates))[0]

    async def wakeup_iq_delayed(
        self,
        slot: int,
        pdest: int,
        rf_wen: int = 1,
        rc_dest: int = 0,
        **extra: int,
    ) -> CycleEvent:
        if slot != 0:
            raise ValueError("only delayed IQ slot 0 is bound in this testbench")
        updates = {
            "io_wakeupFromIQDelayed_0_bits_rfWen": rf_wen,
            "io_wakeupFromIQDelayed_0_bits_pdest": pdest,
            "io_wakeupFromIQDelayed_0_bits_rcDest": rc_dest,
            "io_wakeupFromIQDelayed_0_bits_is0Lat": 0,
        }
        updates.update(extra)
        return (await self.step(cycles=1, **updates))[0]

    async def respond(
        self,
        *,
        og0_failed: int = 0,
        s0_failed: int = 0,
        s1_failed: int = 0,
        final_success: int = 0,
        **extra: int,
    ) -> CycleEvent:
        updates = {
            "io_og0Resp_0_failed": og0_failed,
            "io_s0Resp_0_failed": s0_failed,
            "io_s1Resp_0_failed": s1_failed,
            "io_s1Resp_0_finalSuccess": final_success,
        }
        updates.update(extra)
        event = (await self.step(cycles=1, **updates))[0]
        if final_success and self.issues:
            op = self.issues[-1].op
            if op is not None and op.identity in self._by_identity:
                del self._by_identity[op.identity]
                self.completed.append(op)
        return event

    async def flush_entry(
        self,
        op: MicroOp,
        *,
        level: int = 1,
        **extra: int,
    ) -> CycleEvent:
        updates = {
            "io_flush_valid": 1,
            "io_flush_bits_level": level,
            "io_flush_bits_robIdx_flag": op.rob_flag,
            "io_flush_bits_robIdx_value": op.rob_idx,
            "io_flush_bits_robIdx_isFormer": op.rob_is_former,
        }
        updates.update(extra)
        event = (await self.step(cycles=1, **updates))[0]
        if level and op.identity in self._by_identity:
            del self._by_identity[op.identity]
        return event

    async def cancel_load(self, index: int, **extra: int) -> CycleEvent:
        if index not in (0, 1, 2):
            raise ValueError(f"load cancel index {index} outside 0..2")
        updates = {f"io_ldCancel_{index}_ld2Cancel": 1}
        updates.update(extra)
        return (await self.step(cycles=1, **updates))[0]

    async def send(
        self,
        op0: MicroOp | None = None,
        op1: MicroOp | None = None,
        flush: int = 0,
        **extra: int,
    ) -> OfferResult:
        """Public request API: distinguish offered from actually accepted."""
        return await self.offer(op0, op1, flush=flush, **extra)

    async def receive(
        self,
        timeout_cycles: int = 20,
        **updates: int,
    ) -> IssueObservation:
        """Public response API: return the first issue or fail on timeout."""
        issue = await self.wait_for_issue(timeout_cycles=timeout_cycles, **updates)
        if issue is None:
            raise TimeoutError(
                f"no issue observed within {timeout_cycles} cycles"
            )
        return issue

    async def finish(
        self,
        observe_cycles: int = 2,
        **updates: int,
    ) -> list[CycleEvent]:
        """Bounded end-of-scenario observation; never resets or fabricates work."""
        return await self.step(cycles=observe_cycles, **updates)

    async def sweep_control_inputs(self) -> list[CycleEvent]:
        """Toggle every exported control input while the queue is empty."""
        values = {name: 1 for name in self.inputs.control_names}
        events = await self.step(cycles=1, **values)
        events.extend(await self.step(cycles=1))
        return events

    async def sweep_enq_payload_inputs(self) -> list[CycleEvent]:
        """Toggle legal payload fields with both valid inputs held low."""
        common = dict(
            rob_idx=0xFF,
            rob_flag=1,
            rob_is_former=1,
            channel=7,
            fu_op_type=0xFFF,
            psrc=0xFF,
            src_type=1,
            src_state=1,
            load_dep_0=3,
            load_dep_1=3,
            load_dep_2=3,
            use_reg_cache=1,
            reg_cache_idx=0x3F,
            is_rvc=1,
            sq_idx_first=1,
            sq_idx_second=1,
            sq_idx=0x3F,
        )
        op0 = MicroOp(fu_type=FU_STU, **common)
        op1 = MicroOp(fu_type=FU_MOU, **common)
        values = {}
        values.update(op0.to_inputs(0))
        values.update(op1.to_inputs(1))
        values["io_enq_0_valid"] = 0
        values["io_enq_1_valid"] = 0
        events = await self.step(cycles=1, **values)
        events.extend(await self.step(cycles=1))
        return events

    async def wait_for_issue(
        self,
        timeout_cycles: int = 20,
        **updates: int,
    ) -> IssueObservation | None:
        before = len(self.issues)
        for _ in range(timeout_cycles):
            await self.step(cycles=1, **updates)
            if len(self.issues) > before:
                return self.issues[-1]
        return None

    async def collect_issues(
        self,
        cycles: int,
        **updates: int,
    ) -> list[IssueObservation]:
        before = len(self.issues)
        await self.step(cycles=cycles, **updates)
        return list(self.issues[before:])

    def observed_fu_kind(self, observation: IssueObservation) -> int:
        return 1 if observation.payload["io_deqDelay_0_bits_fuType"] == FU_MOU else 0
