"""Integrated execution environment for IssueQueueAluCsrFenceLinkBrhNjmp."""

from contextlib import AsyncExitStack

from toffee import (
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.coverage import QueueCoverageSampler
from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.env.bundle import (
    OUTPUT_PORT_NAMES,
    bind_inputs,
    bind_outputs,
    idle_inputs,
)
from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.transactions import (
    CycleSnapshot,
    DeqResponse,
    EnqueueAcceptance,
    EnqTransaction,
)


class IssueQueueEnv:
    """Own one Execution, all input pins, and the per-edge output monitor."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        self.coverage = QueueCoverageSampler()
        self.scoreboard = Scoreboard("issue_queue")
        self.backend = None
        self.execution = None
        self.monitor = None
        self._stack = None
        self._cycle = 0
        self._last_outputs = {name: 0 for name in OUTPUT_PORT_NAMES}
        self.deq_events = []
        self.wakeup_events = []
        self.accepted_events = []
        self.replace_rc_idx = 0

    async def __aenter__(self):
        if self._stack is not None:
            return self
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut)
        self.execution = Execution(self.backend)
        self._stack = AsyncExitStack()
        await self._stack.enter_async_context(self.execution)
        self.monitor = SamplingMonitor(
            RisingEdge(self.dut.clock),
            capture=lambda event: self.outputs.sample(),
            delivery="lossless",
            capacity=4096,
        )
        await self._stack.enter_async_context(self.monitor.start(self.execution))
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.inputs.drive(idle_inputs())
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.aclose()
        return False

    async def aclose(self):
        if self._stack is not None:
            stack = self._stack
            self._stack = None
            await stack.aclose()
        if self.backend is not None:
            self.backend.close()
            self.backend = None

    def close(self):
        """Close only the backend when no async Execution context is active."""
        if self._stack is None and self.backend is not None:
            self.backend.close()
            self.backend = None

    @staticmethod
    def _snapshot_dict(snapshot):
        return {name: snapshot[name].as_int() for name in OUTPUT_PORT_NAMES}

    async def step(self, overrides=None):
        """Drive one full cycle and return pre/post immutable snapshots."""
        if self._stack is None:
            raise RuntimeError("IssueQueueEnv must be entered with 'async with env:'")
        values = idle_inputs()
        values["io_replaceRCIdx_0"] = self.replace_rc_idx
        if overrides:
            unknown = set(overrides) - set(values)
            if unknown:
                raise KeyError(f"unknown input pins: {sorted(unknown)}")
            values.update(overrides)

        await FallingEdge(self.dut.clock)
        self.inputs.drive(values)
        pre = self._snapshot_dict(self.outputs.sample())

        await RisingEdge(self.dut.clock)
        await self.monitor.recv()
        post = self._snapshot_dict(self.outputs.sample())

        self._cycle += 1
        snapshot = CycleSnapshot(
            cycle=self._cycle,
            inputs=dict(values),
            pre_outputs=pre,
            post_outputs=post,
        )
        self._record_events(snapshot)
        self._last_outputs = post
        return snapshot

    def _record_events(self, snapshot):
        if not snapshot.inputs["io_flush_valid"] and snapshot.enq_ready:
            lanes = []
            if snapshot.inputs["io_enq_0_valid"]:
                lanes.append(0)
            if snapshot.inputs["io_enq_1_valid"]:
                lanes.append(1)
            if lanes:
                self.accepted_events.append((snapshot.cycle, tuple(lanes)))

        for port in (0, 1):
            if snapshot.deq_valid(port):
                self.deq_events.append(snapshot.dequeue(port))
        if snapshot.wakeup_valid:
            self.wakeup_events.append(snapshot.wakeup())

    def set_replace_rc_idx(self, index):
        """Set the persistent replaceRCIdx_0 input for subsequent cycles."""
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("replaceRCIdx_0 must be an integer")
        if index < 0 or index > 0x3F:
            raise ValueError("replaceRCIdx_0 outside [0, 63]")
        self.replace_rc_idx = index

    async def reset(self, cycles=2):
        """Apply reset with all other inputs idle, release, and settle."""
        self.deq_events.clear()
        self.wakeup_events.clear()
        self.accepted_events.clear()
        for _ in range(cycles):
            await self.step({"reset": 1})
        await self.step({"reset": 0})
        snapshot = await self.step({})
        self.deq_events.clear()
        self.wakeup_events.clear()
        self.accepted_events.clear()
        return snapshot

    async def idle(self, cycles=1):
        snapshots = []
        for _ in range(cycles):
            snapshots.append(await self.step({}))
        return snapshots

    async def enqueue(self, transaction, lane=0, flush=False, timeout_cycles=20):
        """Offer one enqueue transaction until the shared ready accepts it."""
        if not isinstance(transaction, EnqTransaction):
            raise TypeError("transaction must be an EnqTransaction")
        if lane not in (0, 1):
            raise ValueError("lane must be 0 or 1")
        for _ in range(timeout_cycles):
            overrides = transaction.to_port_values(lane)
            if flush:
                overrides["io_flush_valid"] = 1
            snapshot = await self.step(overrides)
            if flush:
                return snapshot
            if snapshot.enq_ready:
                return snapshot
        raise TimeoutError("enqueue was not accepted within the cycle budget")

    async def offer(self, transaction, lane=0, timeout_cycles=20):
        """Offer one transaction and return explicit acceptance status."""
        snapshot = await self.enqueue(
            transaction,
            lane=lane,
            timeout_cycles=timeout_cycles,
        )
        return EnqueueAcceptance(
            uid=transaction.uid,
            lane=lane,
            cycle=snapshot.cycle,
            accepted=snapshot.enq_ready == 1,
            snapshot=snapshot,
        )

    async def try_offer(self, transaction, lane=0):
        """Drive exactly one offer cycle and report whether it was accepted."""
        if not isinstance(transaction, EnqTransaction):
            raise TypeError("transaction must be an EnqTransaction")
        snapshot = await self.step(transaction.to_port_values(lane))
        accepted = snapshot.enq_ready == 1
        return EnqueueAcceptance(
            uid=transaction.uid,
            lane=lane,
            cycle=snapshot.cycle,
            accepted=accepted,
            snapshot=snapshot,
        )

    async def drive_wb_wakeup(self, pdest, *, rf_wen=True):
        """Drive one WB wakeup event on the configured WB_1 input."""
        return await self.step(self.wb_wakeup_overrides(pdest, rf_wen=rf_wen))

    def wb_wakeup_overrides(self, pdest, *, rf_wen=True, delayed=False):
        """Build input overrides for one immediate or delayed WB wakeup."""
        prefix = "io_wakeupFromWBDelayed_1_" if delayed else "io_wakeupFromWB_1_"
        return {
            f"{prefix}valid": 1,
            f"{prefix}bits_rfWen": int(bool(rf_wen)),
            f"{prefix}bits_pdest": pdest,
        }

    def iq_wakeup_overrides(
        self,
        index,
        pdest,
        *,
        rf_wen=True,
        is0lat=1,
        rc_dest=0,
        load_dependency=(0, 0, 0),
        delayed=False,
    ):
        """Build the real-pin overrides for one IQ wakeup source."""
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or index < 0
            or index > 8
        ):
            raise ValueError("IQ wakeup index must be in [0, 8]")
        if (
            not isinstance(pdest, int)
            or isinstance(pdest, bool)
            or pdest < 0
            or pdest > 0xFF
        ):
            raise ValueError("IQ wakeup pdest outside [0, 255]")
        if (
            not isinstance(rc_dest, int)
            or isinstance(rc_dest, bool)
            or rc_dest < 0
            or rc_dest > 0x3F
        ):
            raise ValueError("IQ wakeup rc_dest outside [0, 63]")
        if len(load_dependency) != 3:
            raise ValueError("load_dependency must contain three values")
        for dep_index, value in enumerate(load_dependency):
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value < 0
                or value > 3
            ):
                raise ValueError(f"load_dependency[{dep_index}] outside [0, 3]")
        prefix = (
            f"io_wakeupFromIQDelayed_{index}_"
            if delayed
            else f"io_wakeupFromIQ_{index}_"
        )
        overrides = {
            f"{prefix}bits_rfWen": int(bool(rf_wen)),
            f"{prefix}bits_pdest": pdest,
            f"{prefix}bits_rcDest": rc_dest,
        }
        if index <= 5:
            overrides[f"{prefix}bits_is0Lat"] = int(bool(is0lat))
            for dep_index, value in enumerate(load_dependency):
                overrides[f"{prefix}bits_loadDependency_{dep_index}"] = value
        return overrides

    async def drive_iq_wakeup(self, index, pdest, **kwargs):
        """Drive one immediate or delayed IQ wakeup source for one cycle."""
        return await self.step(self.iq_wakeup_overrides(index, pdest, **kwargs))

    async def drive_exu_wakeup(self, pdest, *, rf_wen=True):
        """Drive one EXU0 wakeup event on the configured uncertain source."""
        return await self.step(
            {
                "io_wakeupFromExu_0_valid": 1,
                "io_wakeupFromExu_0_bits_rfWen": int(bool(rf_wen)),
                "io_wakeupFromExu_0_bits_pdest": pdest,
            }
        )

    def quiescent_control_overrides(self, step, pattern):
        """Build one legal control-input combination for an empty queue."""
        cancel_inputs = (
            "io_og0Cancel_0",
            "io_og0Cancel_2",
            "io_og0Cancel_4",
            "io_og0Cancel_6",
            "io_og0Cancel_7",
            "io_og0Cancel_8",
            "io_ldCancel_0_ld2Cancel",
            "io_ldCancel_1_ld2Cancel",
            "io_ldCancel_2_ld2Cancel",
        )
        overrides = {
            "io_flush_valid": 1,
            "io_flush_bits_level": step & 1,
            "io_flush_bits_robIdx_flag": (step >> 1) & 1,
            "io_flush_bits_robIdx_value": pattern,
            "io_flush_bits_robIdx_isFormer": (step >> 2) & 1,
            "io_wakeupFromExu_0_valid": 1,
            "io_wakeupFromExu_0_bits_rfWen": step & 1,
            "io_wakeupFromExu_0_bits_pdest": pattern,
        }
        for input_name in cancel_inputs:
            overrides[input_name] = (step + len(input_name)) & 1
        return overrides

    async def enqueue_pair(
        self,
        transaction_0,
        transaction_1,
        timeout_cycles=20,
    ):
        """Offer both lanes together; both share io_enq_0_ready."""
        for _ in range(timeout_cycles):
            overrides = {}
            if transaction_0 is not None:
                overrides.update(transaction_0.to_port_values(0))
            if transaction_1 is not None:
                overrides.update(transaction_1.to_port_values(1))
            snapshot = await self.step(overrides)
            if snapshot.enq_ready:
                return snapshot
        raise TimeoutError("paired enqueue was not accepted within the cycle budget")

    async def wait_deq(self, port, timeout_cycles=20):
        """Wait for the first valid dequeue on the selected port."""
        if port not in (0, 1):
            raise ValueError("port must be 0 or 1")
        for _ in range(timeout_cycles):
            snapshot = await self.step({})
            if snapshot.deq_valid(port):
                return snapshot
        raise TimeoutError(f"port {port} did not dequeue within the cycle budget")

    async def receive(self, port, timeout_cycles=20):
        """Wait for and return one immutable dequeue response record."""
        snapshot = await self.wait_deq(port, timeout_cycles=timeout_cycles)
        return DeqResponse(port=port, cycle=snapshot.cycle, snapshot=snapshot)

    async def finish(self, observe_cycles=0):
        """Observe only the requested idle tail; never reset or repay debt."""
        return [await self.step({}) for _ in range(observe_cycles)]

    async def drive_response(
        self,
        *,
        port,
        og0_failed=False,
        og1_failed=False,
        final_success=False,
    ):
        """Drive one response-cycle combination for the selected deq port."""
        if port not in (0, 1):
            raise ValueError("port must be 0 or 1")
        overrides = {f"io_og0Resp_{port}_failed": int(bool(og0_failed))}
        if port == 0:
            overrides["io_og1Resp_0_failed"] = int(bool(og1_failed))
        overrides[f"io_og1Resp_{port}_finalSuccess"] = int(bool(final_success))
        return await self.step(overrides)

    def compare(self, *, expected, actual, context=None):
        """Run an independent comparison through the Toffee Scoreboard."""
        self.scoreboard.check(expected=expected, actual=actual, context=context)
