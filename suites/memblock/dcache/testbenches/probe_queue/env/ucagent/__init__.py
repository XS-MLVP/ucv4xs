"""ProbeQueue verification environment package."""

from toffee import ClockCycles, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.memblock.dcache.testbenches.probe_queue.coverage.ucagent import ProbeQueueCoverage
from suites.memblock.dcache.testbenches.probe_queue.transactions.ucagent import (
    EvictRequest,
    MainPipeRequest,
    PipeResponse,
    ProbeRequest,
)

from .bundle import INPUT_PORTS, OUTPUT_PORTS, ProbeQueueBundle

__all__ = [
    "INPUT_PORTS",
    "OUTPUT_PORTS",
    "ProbeQueueBundle",
    "ProbeQueueEnv",
    "CycleSnapshot",
    "ProbeRequest",
    "EvictRequest",
    "PipeResponse",
    "MainPipeRequest",
]


class CycleSnapshot:
    """Immutable same-edge input/output snapshot captured by the environment."""

    def __init__(self, inputs, outputs):
        self.inputs = inputs
        self.outputs = outputs

    def input(self, name):
        return self.inputs[name].as_int()

    def output(self, name):
        return self.outputs[name].as_int()


class ProbeQueueEnv:
    """One ProbeQueue test environment owning one Execution and its backend."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self.bundle = ProbeQueueBundle(dut)
        for pin in self.bundle.inputs.values():
            pin.AsImmWrite()
        self.coverage = ProbeQueueCoverage()
        self.backend = None
        self.execution = None
        self._entered = False
        self._idle_inputs = {name: 0 for name in INPUT_PORTS}
        self.last_snapshot = None
        self.accepted_probe_count = 0
        self.accepted_evict_count = 0
        self.pipe_req_count = 0
        self.pipe_resp_count = 0

    async def __aenter__(self):
        if self._entered:
            raise RuntimeError("ProbeQueueEnv Execution is already active")
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            self.backend,
            default_sample=RisingEdge(self.dut.clock),
        )
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, tb)
        finally:
            self.execution = None
            self._entered = False
            if self.backend is not None:
                self.backend.close()
                self.backend = None

    def close(self):
        """Release backend resources on any path after the test body."""
        if self.backend is not None:
            try:
                self.backend.close()
            finally:
                self.backend = None
        self.execution = None
        self._entered = False

    def _require_entered(self):
        if not self._entered:
            raise RuntimeError("use 'async with env:' before advancing ProbeQueue")

    def _drive_inputs(self, **updates):
        unknown = set(updates) - set(INPUT_PORTS)
        if unknown:
            raise TypeError(f"unknown input field(s): {sorted(unknown)}")
        values = dict(self._idle_inputs)
        values.update(updates)
        self.bundle.inputs.drive(values)

    def snapshot(self):
        """Capture all input and output channels at the current stable phase."""
        self._require_entered()
        snap = CycleSnapshot(
            inputs=self.bundle.inputs.sample(),
            outputs=self.bundle.outputs.sample(),
        )
        self.last_snapshot = snap
        return snap

    def check(self, checkpoint_id, *, expected, actual):
        """Compare an observed result through the shared Toffee checker."""
        if self.ut_check is None:
            raise RuntimeError("ProbeQueueEnv was created without ut_check")
        return self.ut_check(checkpoint_id, expected=expected, actual=actual)

    def sample_probe_fields(self, snapshot):
        """Sample observed probe request fields after their comparison passes."""
        req = MainPipeRequest.from_output(snapshot)
        alias = (req.vaddr >> 12) & 0x3
        encoding = (
            "probe"
            if (
                req.local_evict == 0
                and req.cmd == 0
                and req.local_evict_tag == 0
                and req.local_evict_clean_only == 0
                and req.local_evict_way_en == 0
            )
            else "other"
        )
        return self.coverage.sample_fields(
            param=req.probe_param,
            alias=alias,
            need_data=req.probe_need_data,
            entry_id=req.request_id & 0x7,
            encoding=encoding,
        )

    async def reset(self, *, hold_cycles=2, release_cycles=1):
        """Apply asynchronous reset and return the post-release snapshot."""
        self._require_entered()
        await FallingEdge(self.dut.clock)
        self._drive_inputs(reset=1)
        await ClockCycles(self.dut.clock, hold_cycles)
        await FallingEdge(self.dut.clock)
        self._drive_inputs(reset=0)
        await ClockCycles(self.dut.clock, release_cycles)
        return self.snapshot()

    async def cycle(self, **inputs):
        """Drive inputs before the next rising edge and capture that edge."""
        self._require_entered()
        await FallingEdge(self.dut.clock)
        self._drive_inputs(**inputs)
        await RisingEdge(self.dut.clock)
        snap = self.snapshot()
        if snap.output("pipe_req_valid") == 1:
            self.pipe_req_count += 1
        return snap

    async def step(self, **inputs):
        """Return (pre-edge, post-edge) snapshots around one rising edge."""
        self._require_entered()
        await FallingEdge(self.dut.clock)
        self._drive_inputs(**inputs)
        before = self.snapshot()
        if before.input("probe_valid") == 1 and before.output("probe_ready") == 1:
            self.accepted_probe_count += 1
        if (
            before.input("tag_evict_valid") == 1
            and before.output("tag_evict_ready") == 1
        ):
            self.accepted_evict_count += 1
        if (
            before.input("data_evict_valid") == 1
            and before.output("data_evict_ready") == 1
        ):
            self.accepted_evict_count += 1
        if before.input("pipe_resp_valid") == 1:
            self.pipe_resp_count += 1
        await RisingEdge(self.dut.clock)
        after = self.snapshot()
        if after.output("pipe_req_valid") == 1:
            self.pipe_req_count += 1
        return before, after

    async def handshake_pipe_req(self, *, timeout_cycles=16, inputs=None):
        """Drive ready and return the pre-edge snapshot of one real handshake."""
        self._require_entered()
        fields = dict(inputs or {})
        fields["pipe_req_ready"] = 1
        for _ in range(timeout_cycles):
            before, after = await self.step(**fields)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                return before, after
        raise TimeoutError(
            f"pipe_req handshake was not observed within {timeout_cycles} cycles"
        )

    async def offer_probe(
        self,
        request=None,
        *,
        param=None,
        address=None,
        data=None,
        timeout_cycles=16,
    ):
        """Hold one probe request until accepted, then return its accept edge."""
        self._require_entered()
        if request is None:
            if param is None or address is None or data is None:
                raise TypeError("offer_probe requires param, address and data")
            request = ProbeRequest(param=param, address=address, data=data)
        elif param is not None or address is not None or data is not None:
            raise TypeError("pass either a ProbeRequest or its fields, not both")
        elif not isinstance(request, ProbeRequest):
            raise TypeError("request must be a ProbeRequest")
        for _ in range(timeout_cycles):
            await FallingEdge(self.dut.clock)
            self._drive_inputs(
                probe_valid=1,
                probe_param=request.param,
                probe_address=request.address,
                probe_data=request.data,
            )
            pre = self.snapshot()
            if pre.output("probe_ready") == 1:
                self.coverage.sample_accept("fire")
                await RisingEdge(self.dut.clock)
                snap = self.snapshot()
                self.accepted_probe_count += 1
                await FallingEdge(self.dut.clock)
                self._drive_inputs()
                return snap
            await RisingEdge(self.dut.clock)
        raise TimeoutError(
            f"probe request was not accepted within {timeout_cycles} cycles"
        )

    async def offer_evict(
        self,
        request=None,
        *,
        kind=None,
        addr=None,
        vaddr=None,
        way_en=None,
        clean_only=0,
        probe=0,
        probe_id=0,
        timeout_cycles=16,
    ):
        """Hold one local tag/data eviction request until accepted."""
        self._require_entered()
        if request is None:
            if kind is None or addr is None or vaddr is None or way_en is None:
                raise TypeError("offer_evict requires kind, addr, vaddr and way_en")
            request = EvictRequest(
                kind=kind,
                addr=addr,
                vaddr=vaddr,
                way_en=way_en,
                clean_only=clean_only,
                probe=probe,
                probe_id=probe_id,
            )
        elif any(value is not None for value in (kind, addr, vaddr, way_en)):
            raise TypeError("pass either an EvictRequest or its fields, not both")
        elif not isinstance(request, EvictRequest):
            raise TypeError("request must be an EvictRequest")
        prefix = "tag" if request.kind == "tag" else "data"
        for _ in range(timeout_cycles):
            await FallingEdge(self.dut.clock)
            self._drive_inputs(
                **{
                    f"{prefix}_evict_valid": 1,
                    f"{prefix}_evict_addr": request.addr,
                    f"{prefix}_evict_vaddr": request.vaddr,
                    f"{prefix}_evict_way_en": request.way_en,
                    f"{prefix}_evict_clean_only": request.clean_only,
                    f"{prefix}_evict_probe": request.probe,
                    f"{prefix}_evict_probe_id": request.probe_id,
                }
            )
            pre = self.snapshot()
            if pre.output(f"{prefix}_evict_ready") == 1:
                await RisingEdge(self.dut.clock)
                snap = self.snapshot()
                self.accepted_evict_count += 1
                await FallingEdge(self.dut.clock)
                self._drive_inputs()
                return snap
            await RisingEdge(self.dut.clock)
        raise TimeoutError(
            f"{request.kind} eviction request was not accepted within {timeout_cycles} cycles"
        )

    async def offer_tag_evict(self, request=None, **fields):
        """Offer one tag eviction request."""
        if request is None and "kind" not in fields:
            fields["kind"] = "tag"
        return await self.offer_evict(request, **fields)

    async def offer_data_evict(self, request=None, **fields):
        """Offer one data eviction request."""
        if request is None and "kind" not in fields:
            fields["kind"] = "data"
        return await self.offer_evict(request, **fields)

    async def set_lrsc_block(self, *, bits, valid=1):
        """Drive one cycle of the external LR/SC lock-block summary."""
        if type(bits) is not int or not 0 <= bits < 256:
            raise ValueError(f"lrsc block bits out of range: {bits!r}")
        if type(valid) is not int or not 0 <= valid < 2:
            raise ValueError(f"lrsc block valid out of range: {valid!r}")
        return await self.cycle(
            lrsc_locked_block_valid=valid,
            lrsc_locked_block_bits=bits,
        )

    async def pulse_update_resv(self):
        """Pulse update_resv_set for one edge, then return to idle."""
        snap = await self.cycle(update_resv_set=1)
        await self.cycle()
        return snap

    async def pulse_evict_done(self, *, bits):
        """Pulse evict_done for one edge, then return to idle."""
        if type(bits) is not int or not 0 <= bits < 256:
            raise ValueError(f"evict done bits out of range: {bits!r}")
        snap = await self.cycle(evict_done_valid=1, evict_done_bits=bits)
        await self.cycle()
        return snap

    async def wait_pipe_req(self, *, timeout_cycles=16):
        """Observe the first rising-edge snapshot with pipe_req_valid asserted."""
        self._require_entered()
        snap = self.snapshot()
        if snap.output("pipe_req_valid") == 1:
            self.pipe_req_count += 1
            return snap
        for _ in range(timeout_cycles):
            await RisingEdge(self.dut.clock)
            snap = self.snapshot()
            if snap.output("pipe_req_valid") == 1:
                self.pipe_req_count += 1
                return snap
        raise TimeoutError(
            f"pipe_req_valid was not observed within {timeout_cycles} cycles"
        )

    async def pulse_pipe_resp(
        self,
        response=None,
        *,
        response_id=None,
        replay=None,
        pipe_req_ready=0,
    ):
        """Drive one MainPipe response pulse for the specified low-3-bit id."""
        self._require_entered()
        if response is None:
            if response_id is None:
                raise TypeError("pulse_pipe_resp requires response_id")
            response = PipeResponse(
                response_id=response_id,
                replay=0 if replay is None else replay,
            )
        elif response_id is not None or replay is not None:
            raise TypeError("pass either a PipeResponse or its fields, not both")
        elif not isinstance(response, PipeResponse):
            raise TypeError("response must be a PipeResponse")
        if type(pipe_req_ready) is not int or not 0 <= pipe_req_ready < 2:
            raise ValueError(f"pipe_req_ready out of range: {pipe_req_ready!r}")
        await FallingEdge(self.dut.clock)
        self._drive_inputs(
            pipe_resp_valid=1,
            pipe_resp_id=response.response_id,
            pipe_resp_replay=response.replay,
            pipe_req_ready=pipe_req_ready,
        )
        await RisingEdge(self.dut.clock)
        snap = self.snapshot()
        self.pipe_resp_count += 1
        await FallingEdge(self.dut.clock)
        self._drive_inputs()
        return snap

    async def finish(self, *, observe_cycles=0):
        """Finish observation without injecting reset or unsolicited responses."""
        self._require_entered()
        if observe_cycles:
            await ClockCycles(self.dut.clock, observe_cycles)
        return self.snapshot()
