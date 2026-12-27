"""Cycle-accurate transaction environment for IssueQueueAluI2fBrhNjmp."""

from copy import deepcopy
from typing import Any, Dict, List, Mapping, Optional

from toffee import DriveStable, FallingEdge, RisingEdge

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.env.bundle import (
    INPUT_GROUPS,
    OUTPUT_GROUPS,
    PORT_SCHEMAS,
    DutBundles,
    bind_dut,
)
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.coverage import (
    sample_enq_accept,
    sample_enq_backpressure,
    sample_enq_flush_gate,
    sample_enq_shared_ready,
    sample_enq_transition,
    sample_issue_dual,
    sample_issue_futype_split,
    sample_reset,
)
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.model import ReferenceModel
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import (
    FU_BRH,
    FU_I2F,
    FU_KIND_BY_VALUE,
    FU_NJMP,
    FU_ALU,
    CycleSnapshot,
    IssueRequest,
)


def _idle_group(group: str) -> Dict[str, int]:
    return {key: 0 for key in PORT_SCHEMAS[group]}


def _idle_inputs() -> Dict[str, Dict[str, int]]:
    return {group: _idle_group(group) for group in INPUT_GROUPS}


def _merge_group(
    target: Dict[str, int],
    updates: Mapping[str, Any],
    group: str,
    *,
    allow_unknown: bool = False,
) -> None:
    schema = PORT_SCHEMAS[group]
    unknown = sorted(set(updates) - set(schema))
    if unknown and not allow_unknown:
        raise KeyError(f"unknown fields for {group}: {unknown}")
    for key, value in updates.items():
        if key not in schema:
            continue
        if type(value) is not int:
            raise TypeError(f"{group}.{key} must be int, got {type(value).__name__}")
        target[key] = int(value)


def _merge_enq(
    target: Dict[str, int],
    request: Any,
    group: str,
) -> None:
    if request is None:
        return
    if isinstance(request, IssueRequest):
        updates = request.to_enq_fields()
    elif isinstance(request, Mapping):
        updates = dict(request)
        updates.setdefault("valid", 1)
    else:
        raise TypeError(
            f"{group} must be IssueRequest or mapping, got {type(request).__name__}"
        )
    _merge_group(target, updates, group)


def _merge_iq_wakeup(
    target: Dict[str, int],
    updates: Optional[Mapping[str, Any]],
    group: str,
) -> None:
    if not updates:
        return
    schema = PORT_SCHEMAS[group]
    if all(isinstance(key, int) or (isinstance(key, str) and key.isdigit()) for key in updates):
        for source, fields in updates.items():
            source = int(source)
            if not 0 <= source <= 8:
                raise ValueError(f"{group} source index out of range: {source}")
            if not isinstance(fields, Mapping):
                raise TypeError(f"{group}.src{source} must be a mapping")
            for suffix, value in fields.items():
                key = f"src{source}_{suffix}"
                if key not in schema:
                    raise KeyError(f"unknown field {key!r} for {group}")
                if type(value) is not int:
                    raise TypeError(f"{group}.{key} must be int")
                target[key] = int(value)
        return
    _merge_group(target, updates, group)


def _to_int(value: Any, label: str) -> int:
    if isinstance(value, int):
        return value
    if hasattr(value, "as_int"):
        try:
            return int(value.as_int())
        except Exception as exc:
            raise ValueError(f"output {label} is not a known integer value: {exc}") from exc
    raise TypeError(f"output {label} has unsupported type {type(value).__name__}")


class IssueQueueEnv:
    """Drive one real IssueQueueAluI2fBrhNjmp instance cycle by cycle."""

    def __init__(self, dut, execution, ut_check=None):
        self.dut = dut
        self.clock = dut.GetXClock()
        self.clock_pin = dut.clock
        self.execution = execution
        self.ut_check = ut_check
        self.bundles: DutBundles = bind_dut(dut)
        # Commit inputs in the falling-edge window so they are stable at the next rising edge.
        for group in INPUT_GROUPS:
            for pin in PORT_SCHEMAS[group].values():
                getattr(dut, pin).AsImmWrite()
        self.cycle = 0
        self.history: List[CycleSnapshot] = []
        self.model = ReferenceModel()
        self.deq_log: Dict[int, List[Dict[str, Any]]] = {0: [], 1: []}
        self.wakeup_log: List[Dict[str, Any]] = []
        self._rejected_enq: Dict[int, tuple] = {}
        self._enq_burst_count = 0

    def _sample_outputs(self) -> Dict[str, int]:
        outputs: Dict[str, int] = {}
        for group in OUTPUT_GROUPS:
            bundle = getattr(self.bundles, group)
            sampled = bundle.sample().as_dict()
            for key, value in sampled.items():
                label = f"{group}.{key}"
                outputs[label] = _to_int(value, label)
        return outputs

    @staticmethod
    def _enq_kind(snapshot: CycleSnapshot, port: int) -> Optional[str]:
        return FU_KIND_BY_VALUE.get(snapshot.input(f"enq{port}", "fuType"))

    @staticmethod
    def _enq_identity(snapshot: CycleSnapshot, port: int) -> tuple:
        group = f"enq{port}"
        return (
            snapshot.input(group, "robIdx_value"),
            snapshot.input(group, "robIdx_flag"),
            snapshot.input(group, "robIdx_isFormer"),
            snapshot.input(group, "fuType"),
        )

    def _sample_cycle_coverage(
        self,
        snapshot: CycleSnapshot,
        *,
        outstanding_before: int,
    ) -> None:
        enq_valid = {
            port: bool(snapshot.input(f"enq{port}", "valid"))
            for port in (0, 1)
        }
        flush_valid = bool(snapshot.input("control", "flush_valid"))
        accepted_ports = [port for port in (0, 1) if snapshot.accepted(port)]

        if any(enq_valid.values()):
            if all(enq_valid.values()):
                request_mode = "both"
            elif enq_valid[0]:
                request_mode = "port0"
            else:
                request_mode = "port1"
            sample_enq_shared_ready(
                request_mode,
                "high" if snapshot.pre_enq_ready else "low",
            )

        for port in (0, 1):
            if not enq_valid[port]:
                self._rejected_enq.pop(port, None)
                continue
            kind = self._enq_kind(snapshot, port)
            if kind is None:
                continue
            identity = self._enq_identity(snapshot, port)
            accepted = port in accepted_ports

            if flush_valid:
                sample_enq_flush_gate("flush_blocks_enq", kind)
            elif accepted:
                sample_enq_flush_gate("flush_low_accepts_enq", kind)

            if accepted:
                sample_enq_accept(f"port{port}", kind)
                if self._rejected_enq.get(port) == identity:
                    sample_enq_backpressure("hold_valid", kind)
                    sample_enq_backpressure("accept_after_resume", kind)
                self._rejected_enq.pop(port, None)
            elif not snapshot.pre_enq_ready:
                sample_enq_backpressure("reject_while_valid", kind)
                if self._rejected_enq.get(port) == identity:
                    sample_enq_backpressure("hold_valid", kind)
                self._rejected_enq[port] = identity
            else:
                self._rejected_enq.pop(port, None)

        accepted_total = len(accepted_ports)
        if accepted_total:
            self._enq_burst_count += accepted_total
            if self._enq_burst_count == 1:
                burst = "one"
            elif self._enq_burst_count == 2:
                burst = "two"
            else:
                burst = "above_two"
            for offset, port in enumerate(accepted_ports):
                occupied = outstanding_before + offset
                if occupied == 0:
                    path = "enq_only"
                elif occupied < 8:
                    path = "through_simple"
                else:
                    path = "through_complex"
                sample_enq_transition(burst, path)
        else:
            self._enq_burst_count = 0

        for port in (0, 1):
            if not getattr(snapshot, f"deq{port}_valid"):
                continue
            kind = snapshot.deq_fields(port).get("fuType", 0)
            if port == 0 and kind == FU_ALU:
                sample_issue_futype_split("deq0_alu", "deq0")
            elif port == 0 and kind == FU_I2F:
                sample_issue_futype_split("deq0_i2f", "deq0")
            elif port == 1 and kind == FU_BRH:
                sample_issue_futype_split("deq1_brh", "deq1")
            elif port == 1 and kind == FU_NJMP:
                sample_issue_futype_split("deq1_njmp", "deq1")

        if snapshot.deq0_valid and snapshot.deq1_valid:
            sample_issue_dual("both_ports_same_cycle")
        elif snapshot.deq0_valid:
            sample_issue_dual("only_deq0")
        elif snapshot.deq1_valid:
            sample_issue_dual("only_deq1")

    def _build_inputs(
        self,
        *,
        reset: Optional[int] = None,
        flush: Optional[Mapping[str, Any]] = None,
        enq0: Any = None,
        enq1: Any = None,
        responses: Optional[Mapping[str, int]] = None,
        busy_read: Any = None,
        wakeup_from_wb: Optional[Mapping[str, int]] = None,
        wakeup_from_iq: Optional[Mapping[str, Any]] = None,
        wakeup_from_wb_delayed: Optional[Mapping[str, int]] = None,
        wakeup_from_iq_delayed: Optional[Mapping[str, Any]] = None,
        cancel: Optional[Mapping[str, int]] = None,
    ) -> Dict[str, Dict[str, int]]:
        inputs = _idle_inputs()
        if reset is not None:
            if reset not in (0, 1):
                raise ValueError(f"reset must be 0 or 1, got {reset!r}")
            inputs["control"]["reset"] = reset
        if flush:
            normalized = dict(flush)
            aliases = {
                "valid": "flush_valid",
                "level": "flush_level",
                "robIdx_flag": "flush_robIdx_flag",
                "robIdx_value": "flush_robIdx_value",
                "robIdx_isFormer": "flush_robIdx_isFormer",
            }
            for alias, target in aliases.items():
                if alias in normalized:
                    normalized[target] = normalized.pop(alias)
            _merge_group(inputs["control"], normalized, "control")

        _merge_enq(inputs["enq0"], enq0, "enq0")
        _merge_enq(inputs["enq1"], enq1, "enq1")

        if responses:
            _merge_group(inputs["responses"], responses, "responses")
        if busy_read is not None:
            if type(busy_read) is int:
                inputs["busy_read"]["fpWbBusyTable"] = busy_read
            elif isinstance(busy_read, Mapping):
                _merge_group(inputs["busy_read"], busy_read, "busy_read")
            else:
                raise TypeError("busy_read must be int or mapping")
        if wakeup_from_wb:
            _merge_group(inputs["wakeup_from_wb"], wakeup_from_wb, "wakeup_from_wb")
        _merge_iq_wakeup(inputs["wakeup_from_iq"], wakeup_from_iq, "wakeup_from_iq")
        if wakeup_from_wb_delayed:
            _merge_group(
                inputs["wakeup_from_wb_delayed"],
                wakeup_from_wb_delayed,
                "wakeup_from_wb_delayed",
            )
        _merge_iq_wakeup(
            inputs["wakeup_from_iq_delayed"],
            wakeup_from_iq_delayed,
            "wakeup_from_iq_delayed",
        )
        if cancel:
            _merge_group(inputs["cancel"], cancel, "cancel")
        return inputs

    def _drive_inputs(self, inputs: Dict[str, Dict[str, int]]) -> None:
        for group in INPUT_GROUPS:
            getattr(self.bundles, group).drive(inputs[group])

    async def step(
        self,
        *,
        reset: Optional[int] = None,
        flush: Optional[Mapping[str, Any]] = None,
        enq0: Any = None,
        enq1: Any = None,
        responses: Optional[Mapping[str, int]] = None,
        busy_read: Any = None,
        wakeup_from_wb: Optional[Mapping[str, int]] = None,
        wakeup_from_iq: Optional[Mapping[str, Any]] = None,
        wakeup_from_wb_delayed: Optional[Mapping[str, int]] = None,
        wakeup_from_iq_delayed: Optional[Mapping[str, Any]] = None,
        cancel: Optional[Mapping[str, int]] = None,
    ) -> CycleSnapshot:
        """Drive all inputs at the falling edge and sample after the rising edge."""
        inputs = self._build_inputs(
            reset=reset,
            flush=flush,
            enq0=enq0,
            enq1=enq1,
            responses=responses,
            busy_read=busy_read,
            wakeup_from_wb=wakeup_from_wb,
            wakeup_from_iq=wakeup_from_iq,
            wakeup_from_wb_delayed=wakeup_from_wb_delayed,
            wakeup_from_iq_delayed=wakeup_from_iq_delayed,
            cancel=cancel,
        )
        await FallingEdge(self.clock_pin)
        self._drive_inputs(inputs)
        await DriveStable(self.clock_pin)
        pre_ready = _to_int(
            self.bundles.enq_status.sample()["enq_0_ready"],
            "enq_status.enq_0_ready",
        )
        await RisingEdge(self.clock_pin)
        self.cycle += 1
        outputs = self._sample_outputs()
        snapshot = CycleSnapshot(
            cycle=self.cycle,
            pre_enq_ready=pre_ready,
            inputs=deepcopy(inputs),
            outputs=outputs,
        )
        self.history.append(snapshot)
        outstanding_before = len(self.model.outstanding)
        self.model.apply_cycle_inputs(snapshot)
        self._sample_cycle_coverage(
            snapshot,
            outstanding_before=outstanding_before,
        )
        for port in (0, 1):
            if snapshot.input("responses", f"og0Resp_{port}_failed"):
                self.model.apply_og0_failed(port, at_cycle=snapshot.cycle)
            if snapshot.input("responses", f"og1Resp_{port}_finalSuccess"):
                self.model.apply_og1_final_success(port, at_cycle=snapshot.cycle)
            if getattr(snapshot, f"deq{port}_valid"):
                self.deq_log[port].append(snapshot.deq_observation(port))
        wakeup = snapshot.wakeup_fields()
        if wakeup.get("valid", 0):
            self.wakeup_log.append({"cycle": snapshot.cycle, **wakeup})
        return snapshot

    async def idle(self, cycles: int = 1) -> List[CycleSnapshot]:
        snapshots = []
        for _ in range(cycles):
            snapshots.append(await self.step())
        return snapshots

    async def reset(self, cycles: int = 2, timeout_cycles: int = 8) -> List[CycleSnapshot]:
        snapshots = []
        self.model.reset()
        self._rejected_enq.clear()
        self._enq_burst_count = 0
        for _ in range(cycles):
            snapshots.append(await self.step(reset=1))
        for _ in range(timeout_cycles):
            snap = await self.step(reset=0)
            snapshots.append(snap)
            if snap.enq_ready:
                if all(s.deq0_valid == 0 and s.deq1_valid == 0 for s in snapshots):
                    sample_reset("idle_state_zero")
                sample_reset("enq_ready_sequence")
                return snapshots
        raise TimeoutError(
            f"enq_ready did not become 1 within {timeout_cycles} cycles after reset"
        )

    async def enqueue(
        self,
        port: int,
        request: IssueRequest,
        *,
        timeout_cycles: int = 50,
        flush: Optional[Mapping[str, Any]] = None,
    ) -> CycleSnapshot:
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port {port}")
        group = f"enq{port}"
        for _ in range(timeout_cycles):
            snap = await self.step(**{group: request}, flush=flush)
            if snap.accepted(port):
                return snap
        raise TimeoutError(
            f"enqueue on port {port} was not accepted within {timeout_cycles} cycles "
            f"(last ready={self.history[-1].pre_enq_ready})"
        )

    async def enqueue_both(
        self,
        request0: IssueRequest,
        request1: IssueRequest,
        *,
        timeout_cycles: int = 50,
        flush: Optional[Mapping[str, Any]] = None,
    ) -> CycleSnapshot:
        for _ in range(timeout_cycles):
            snap = await self.step(enq0=request0, enq1=request1, flush=flush)
            if snap.accepted(0) and snap.accepted(1):
                return snap
        raise TimeoutError(
            f"both enqueue ports not accepted within {timeout_cycles} cycles"
        )

    async def send(
        self,
        request: IssueRequest,
        *,
        port: int = 0,
        timeout_cycles: int = 50,
        flush: Optional[Mapping[str, Any]] = None,
    ) -> CycleSnapshot:
        """Offer one request and return only after the DUT accepts it."""
        return await self.enqueue(
            port, request, timeout_cycles=timeout_cycles, flush=flush
        )

    async def offer(
        self,
        request: IssueRequest,
        *,
        port: int = 0,
        timeout_cycles: int = 50,
        flush: Optional[Mapping[str, Any]] = None,
    ) -> CycleSnapshot:
        """Alias for send(): accepted request, not yet a response."""
        return await self.send(
            request, port=port, timeout_cycles=timeout_cycles, flush=flush
        )

    async def receive(
        self,
        port: int,
        *,
        timeout_cycles: int = 50,
        **stimulus,
    ) -> Dict[str, Any]:
        """Wait for the first legal dequeue response on the given port."""
        observations = await self.wait_for_deq(
            port, count=1, timeout_cycles=timeout_cycles, **stimulus
        )
        return observations[0]

    async def offer_and_receive(
        self,
        request: IssueRequest,
        *,
        enq_port: int = 0,
        port: Optional[int] = None,
        timeout_cycles: int = 50,
        **stimulus,
    ) -> tuple[CycleSnapshot, Dict[str, Any]]:
        """Offer a request, wait for acceptance, then wait for its dequeue beat."""
        deq_port = request.deq_port if port is None else port
        accepted = await self.send(
            request, port=enq_port, timeout_cycles=timeout_cycles
        )
        response = await self.receive(
            deq_port, timeout_cycles=timeout_cycles, **stimulus
        )
        return accepted, response

    async def pulse_flush(
        self,
        rob_idx: int,
        *,
        rob_flag: int = 0,
        rob_is_former: int = 0,
        level: int = 1,
        **stimulus,
    ) -> CycleSnapshot:
        return await self.step(
            flush={
                "valid": 1,
                "level": level,
                "robIdx_flag": rob_flag,
                "robIdx_value": rob_idx,
                "robIdx_isFormer": rob_is_former,
            },
            **stimulus,
        )

    async def pulse_wakeup_iq(
        self,
        source: int,
        pdest: int,
        *,
        rf_wen: int = 1,
        fields: Optional[Mapping[str, int]] = None,
        delayed: bool = False,
        **stimulus,
    ) -> CycleSnapshot:
        if not 0 <= source <= 8:
            raise ValueError(f"IQ wakeup source out of range: {source}")
        update = {"rfWen": int(rf_wen), "pdest": int(pdest)}
        if fields:
            update.update(fields)
        key = "wakeup_from_iq_delayed" if delayed else "wakeup_from_iq"
        return await self.step(**{key: {source: update}}, **stimulus)

    async def pulse_wakeup_wb(
        self,
        pdest: int,
        *,
        rf_wen: int = 1,
        valid: int = 1,
        delayed: bool = False,
        **stimulus,
    ) -> CycleSnapshot:
        update = {
            "valid": int(valid),
            "rfWen": int(rf_wen),
            "pdest": int(pdest),
        }
        key = "wakeup_from_wb_delayed" if delayed else "wakeup_from_wb"
        return await self.step(**{key: update}, **stimulus)

    async def set_busy_read(self, value: int, **stimulus) -> CycleSnapshot:
        return await self.step(busy_read=int(value), **stimulus)

    async def pulse_ld_cancel(self, index: int = 0, **stimulus) -> CycleSnapshot:
        if index not in (0, 1, 2):
            raise ValueError(f"ldCancel index out of range: {index}")
        return await self.step(
            cancel={f"ldCancel_{index}_ld2Cancel": 1}, **stimulus
        )

    async def pulse_og0_cancel(self, bit: int = 0, **stimulus) -> CycleSnapshot:
        if bit not in (0, 2, 4, 6, 7, 8):
            raise ValueError(f"og0Cancel bit is not connected: {bit}")
        return await self.step(cancel={f"og0Cancel_{bit}": 1}, **stimulus)

    async def pulse_og0_failed(
        self, port: int, *, fu_type: int = 0, **stimulus
    ) -> CycleSnapshot:
        if port not in (0, 1):
            raise ValueError(f"invalid response port {port}")
        updates = {f"og0Resp_{port}_failed": 1}
        if port == 0:
            updates["og0Resp_0_fuType"] = int(fu_type)
        return await self.step(responses=updates, **stimulus)

    async def pulse_og1_final_success(
        self, port: int, **stimulus
    ) -> CycleSnapshot:
        if port not in (0, 1):
            raise ValueError(f"invalid response port {port}")
        return await self.step(
            responses={f"og1Resp_{port}_finalSuccess": 1}, **stimulus
        )

    def finish(self, expected_outstanding: Optional[int] = 0) -> Dict[str, int]:
        """Check ledger obligations without resetting or fabricating responses."""
        outstanding = len(self.model.outstanding)
        if expected_outstanding is not None and outstanding != expected_outstanding:
            raise AssertionError(
                f"finish found {outstanding} outstanding entries, "
                f"expected {expected_outstanding}"
            )
        return {
            "accepted": len(self.model.accepted),
            "issued": sum(entry.attempts for entry in self.model.entries),
            "completed": len(self.model.completed),
            "cancelled": len(self.model.cancelled),
            "outstanding": outstanding,
            "deq0_beats": len(self.deq_log[0]),
            "deq1_beats": len(self.deq_log[1]),
            "wakeup_beats": len(self.wakeup_log),
        }

    async def wait_for_deq(
        self,
        port: int,
        *,
        count: int = 1,
        timeout_cycles: int = 50,
        **stimulus,
    ) -> List[Dict[str, Any]]:
        if port not in (0, 1):
            raise ValueError(f"invalid deq port {port}")
        observations: List[Dict[str, Any]] = []
        for _ in range(timeout_cycles):
            snap = await self.step(**stimulus)
            if getattr(snap, f"deq{port}_valid"):
                observations.append(snap.deq_observation(port))
            if len(observations) >= count:
                return observations
        raise TimeoutError(
            f"deq{port} did not produce {count} valid beats within {timeout_cycles} cycles"
        )
