"""Toffee environment for the fixed IssueQueueStdMoud DUT."""

from copy import deepcopy
from dataclasses import dataclass

from toffee import ClockCycles, Execution, XCommClockBackend

from suites.backend.int_region.testbenches.iq_std_moud.coverage import sample_enqueue, sample_identity, sample_issue
from suites.backend.int_region.testbenches.iq_std_moud.transactions import IssueRequest

from .bundle import bind_ports, idle_inputs


def _merge(base, updates):
    merged = deepcopy(base)
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read(snapshot, *path: str) -> int:
    value = snapshot
    for key in path:
        value = value[key]
    return value.as_int()


@dataclass(frozen=True)
class CycleTrace:
    """Immutable input and output snapshots around one rising clock edge."""

    inputs: object
    pre: object
    post: object
    accepted_mask: int


class IssueQueueEnv:
    """Own the bound ports, one Execution, and transaction-level interactions."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs, self.outputs = bind_ports(dut)
        for _, pin in self.inputs.leaves():
            pin.AsImmWrite()
        self.backend = None
        self.execution = None
        self._state = idle_inputs()
        self.accepted = []
        self.history = []
        self.deq_traces = []

    async def __aenter__(self):
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut)
        self.execution = Execution(self.backend)
        await self.execution.__aenter__()
        self._state = idle_inputs()
        self.drive(self._state)
        sample_identity(self.dut.GetSimulator() == "verilator")
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            await self.execution.__aexit__(exc_type, exc, tb)
        finally:
            self.backend.close()
            self.backend = None
            self.execution = None
        return False

    def drive(self, values):
        """Drive the supplied nested values through the bound input ports."""
        self.inputs.drive(values)

    def sample(self):
        """Return one immutable snapshot of all bound output ports."""
        return self.outputs.sample()

    async def step(self, cycles: int = 1):
        """Advance the active Execution by whole DUT clock cycles."""
        await ClockCycles(self.dut.clock, cycles)

    @property
    def ready(self) -> int:
        return _read(self.sample(), "ready")

    def native_identity(self) -> dict[str, str]:
        """Return the registered native DUT class and simulator identity."""
        return {
            "class": type(self.dut).__name__,
            "simulator": self.dut.GetSimulator(),
        }

    async def cycle(self, updates=None):
        """Drive current state, capture before/after one edge, and update coverage."""
        if updates is not None:
            self._state = _merge(self._state, updates)
        self.drive(self._state)
        driven = self.inputs.sample()
        pre = self.sample()
        ready = _read(pre, "ready")
        accepted_mask = 0
        if ready:
            accepted_mask |= int(bool(self._state["enq0"]["valid"]))
            accepted_mask |= int(bool(self._state["enq1"]["valid"])) << 1
        await self.step(1)
        post = self.sample()
        trace = CycleTrace(
            inputs=driven,
            pre=pre,
            post=post,
            accepted_mask=accepted_mask,
        )
        self.history.append(trace)
        if _read(post, "deq", "valid"):
            self.deq_traces.append(trace)
        sample_enqueue(ready, accepted_mask)
        return trace

    async def pulse(self, updates):
        """Apply nested inputs for exactly one rising edge, then restore state."""
        previous = deepcopy(self._state)
        try:
            return await self.cycle(updates)
        finally:
            self._state = previous

    async def reset(self, cycles: int = 2):
        """Apply reset over the requested edges and return after ready recovers."""
        self._state = idle_inputs()
        self._state["reset"] = 1
        await self.cycle()
        if cycles > 1:
            await self.cycle()
        self._state = idle_inputs()
        await self.cycle()
        return await self.cycle()

    async def offer(self, request: IssueRequest, timeout_cycles: int = 32):
        """Present one request until the shared ready accepts it."""
        if request.port == 0:
            self._state["enq0"] = request.to_payload(True)
            self._state["enq1"] = idle_inputs()["enq1"]
            wanted = 0b01
        else:
            self._state["enq1"] = request.to_payload(True)
            self._state["enq0"] = idle_inputs()["enq0"]
            wanted = 0b10
        for _ in range(timeout_cycles):
            trace = await self.cycle()
            if trace.accepted_mask & wanted:
                self._state["enq0"]["valid"] = 0
                self._state["enq1"]["valid"] = 0
                self.accepted.append(request)
                return trace
        raise TimeoutError(f"enqueue port {request.port} was not ready in {timeout_cycles} cycles")

    async def attempt_enqueue(self, request: IssueRequest):
        """Offer one request for a single edge, accepted or not, then clear valid."""
        self._state["enq0"] = request.to_payload(request.port == 0)
        self._state["enq1"] = request.to_payload(request.port == 1)
        trace = await self.cycle()
        self._state["enq0"]["valid"] = 0
        self._state["enq1"]["valid"] = 0
        if trace.accepted_mask:
            self.accepted.append(request)
        return trace

    async def offer_pair(self, first: IssueRequest, second: IssueRequest, timeout_cycles: int = 32):
        """Present one request on each enqueue port and require both accepts."""
        if first.port != 0 or second.port != 1:
            raise ValueError("offer_pair requires port 0 followed by port 1")
        self._state["enq0"] = first.to_payload(True)
        self._state["enq1"] = second.to_payload(True)
        for _ in range(timeout_cycles):
            trace = await self.cycle()
            if trace.accepted_mask == 0b11:
                self._state["enq0"]["valid"] = 0
                self._state["enq1"]["valid"] = 0
                self.accepted.extend((first, second))
                return trace
        raise TimeoutError(f"dual enqueue was not ready in {timeout_cycles} cycles")

    async def wakeup(
        self,
        pdest: int,
        *,
        rf: bool = True,
        fp: bool = False,
        rc_dest: int = 0,
        source_index: int = 0,
        cycles: int = 1,
    ):
        """Pulse a matching direct IQ wakeup for the requested number of edges."""
        if not 0 <= source_index <= 8:
            raise ValueError("direct integer wakeup source_index must be in [0, 8]")
        trace = None
        for _ in range(cycles):
            if source_index == 0:
                update = {
                    "wakeup_iq0": {
                        "rf_wen": int(rf),
                        "pdest": pdest,
                        "load_dep_0": 0,
                        "load_dep_1": 0,
                        "load_dep_2": 0,
                        "is_0_lat": 0,
                        "rc_dest": rc_dest,
                    },
                    "wakeup_wb": {"valid": 0, "rf_wen": 0, "pdest": 0},
                }
            else:
                fields = {
                    "rf_wen": int(rf),
                    "pdest": pdest,
                    "rc_dest": rc_dest,
                }
                if not 6 <= source_index <= 8:
                    fields["is_0_lat"] = 0
                update = {
                    "background_wakeups": {
                        "iq": {f"iq{source_index}": fields}
                    }
                }
            trace = await self.pulse(update)
        return trace

    async def wakeup_delayed(
        self,
        pdest: int,
        *,
        rf: bool = True,
        fp: bool = False,
        rc_dest: int = 0,
        cycles: int = 1,
    ):
        """Pulse the dedicated delayed IQ wakeup input for the requested edges."""
        trace = None
        for _ in range(cycles):
            trace = await self.pulse(
                {
                    "background_wakeups": {
                        "delayed": {
                            "iq0": {
                                "rf_wen": int(rf),
                                "pdest": pdest,
                                "load_dep_0": 0,
                                "load_dep_1": 0,
                                "load_dep_2": 0,
                                "is_0_lat": 0,
                                "rc_dest": rc_dest,
                            }
                        }
                    }
                }
            )
        return trace

    async def pulse_background_wakeups(self, high: bool):
        """Toggle one legal, unmatched wakeup broadcast shape for one edge."""
        full = 0xFF if high else 0x00
        rc = 0x3F if high else 0x00
        dep = 0x3 if high else 0x00

        def fill(group):
            values = {}
            for name in group:
                if name in ("rf_wen", "fp_wen", "valid", "is_0_lat"):
                    values[name] = int(high)
                elif name == "pdest":
                    values[name] = full
                elif name == "rc_dest":
                    values[name] = rc
                else:
                    values[name] = dep
            return values

        background = self._state["background_wakeups"]
        payload = {
            "iq": {
                key: fill(fields)
                for key, fields in background["iq"].items()
            },
            "delayed": {
                key: fill(fields)
                for key, fields in background["delayed"].items()
            },
        }
        return await self.pulse(
            {
                "background_wakeups": payload,
                "wakeup_iq0": {
                    "rf_wen": int(high),
                    "pdest": full,
                    "load_dep_0": dep,
                    "load_dep_1": dep,
                    "load_dep_2": dep,
                    "is_0_lat": int(high),
                    "rc_dest": rc,
                },
                "wakeup_wb": {
                    "valid": int(high),
                    "rf_wen": int(high),
                    "pdest": full,
                },
            }
        )

    async def pulse_unmatched_controls(self):
        """Exercise unmatched flush/cancel pins from an empty queue."""
        zeros = {name: 0 for name in self._state["cancels"]}
        for name in self._state["cancels"]:
            await self.pulse({"cancels": {name: 1}})
            await self.pulse({"cancels": zeros})
        await self.pulse(
            {
                "flush": {
                    "valid": 1,
                    "level": 1,
                    "rob_flag": 1,
                    "rob_value": 0xFF,
                    "rob_former": 1,
                }
            }
        )
        return await self.pulse(
            {
                "flush": {
                    "valid": 0,
                    "level": 0,
                    "rob_flag": 0,
                    "rob_value": 0,
                    "rob_former": 0,
                }
            }
        )

    async def response(self, *, failed: bool = False, final_success: bool = False, cycles: int = 1):
        """Drive a terminal or failed response for the selected number of edges."""
        trace = None
        for _ in range(cycles):
            trace = await self.pulse(
                {
                    "response": {
                        "og0_failed": int(failed),
                        "s0_failed": int(failed),
                        "s1_failed": int(failed),
                        "s1_final_success": int(final_success),
                    }
                }
            )
        return trace

    async def flush(self, rob_flag: int, rob_value: int, rob_former: int = 0, level: int = 1):
        """Pulse one redirect for exactly one rising edge."""
        return await self.pulse(
            {
                "flush": {
                    "valid": 1,
                    "level": level,
                    "rob_flag": rob_flag,
                    "rob_value": rob_value,
                    "rob_former": rob_former,
                }
            }
        )

    async def cancel(self, **values):
        """Pulse selected cancellation input names for one rising edge."""
        return await self.pulse({"cancels": values})

    async def idle_cycles(self, cycles: int):
        """Advance idle cycles and return after-edge snapshots."""
        traces = []
        for _ in range(cycles):
            traces.append(await self.cycle())
        return traces

    def mark(self) -> int:
        """Return a cursor into the continuously observed deq stream."""
        return len(self.deq_traces)

    async def wait_deq_since(self, cursor: int, expected: int = 1, timeout_cycles: int = 32):
        """Wait for expected new valid deq events from a previously marked cursor."""
        for _ in range(timeout_cycles):
            if len(self.deq_traces) - cursor >= expected:
                break
            await self.cycle()
        return self.deq_traces[cursor : cursor + expected]

    async def collect_deq(self, expected: int = 1, timeout_cycles: int = 32, idle_after: int = 0):
        """Collect valid deq snapshots without borrowing the expected value."""
        cursor = self.mark()
        traces = await self.wait_deq_since(cursor, expected, timeout_cycles)
        observed = [trace.post for trace in traces]
        for _ in range(idle_after):
            await self.cycle()
        return observed

    @staticmethod
    def deq_fields(snapshot):
        """Decode a valid deq snapshot as plain integers."""
        return {
            "fu_type": _read(snapshot, "deq", "fu_type"),
            "rob_flag": _read(snapshot, "deq", "rob_flag"),
            "rob_value": _read(snapshot, "deq", "rob_value"),
            "rob_former": _read(snapshot, "deq", "rob_former"),
            "channel": _read(snapshot, "deq", "channel"),
            "rc_idx": _read(snapshot, "deq", "rc_idx"),
            "fu_op_type": _read(snapshot, "deq_og1", "fu_op_type"),
            "is_rvc": _read(snapshot, "deq_og1", "is_rvc"),
            "psrc": _read(snapshot, "deq_og1", "psrc"),
            "sq_first": _read(snapshot, "deq_og1", "sq_first"),
            "sq_second": _read(snapshot, "deq_og1", "sq_second"),
            "sq_value": _read(snapshot, "deq_og1", "sq_value"),
            "data_source": _read(snapshot, "deq", "data_source"),
            "exu_source": _read(snapshot, "deq", "exu_source"),
            "rf_bank_0": _read(snapshot, "deq", "rf_bank_0"),
            "rf_bank_1": _read(snapshot, "deq", "rf_bank_1"),
            "rf_bank_2": _read(snapshot, "deq", "rf_bank_2"),
            "rf_bank_3": _read(snapshot, "deq", "rf_bank_3"),
            "fp_read": _read(snapshot, "deq", "fp_read"),
            "load_dep": (
                _read(snapshot, "deq", "load_dep_0"),
                _read(snapshot, "deq", "load_dep_1"),
                _read(snapshot, "deq", "load_dep_2"),
            ),
            "lrq_valid": _read(snapshot, "lrq", "valid"),
            "lrq_sq_first": _read(snapshot, "lrq", "sq_first"),
            "lrq_sq_second": _read(snapshot, "lrq", "sq_second"),
            "lrq_sq_value": _read(snapshot, "lrq", "sq_value"),
        }

    @staticmethod
    def depth(traces) -> list:
        """Return deq snapshots from traces, preserving cycle order."""
        return [trace.post for trace in traces if _read(trace.post, "deq", "valid")]


def record_issue_coverage(fields, *, source_origin, order_decision):
    """Sample coverage after the caller has classified and compared one deq."""
    fu_type = 17 if fields["fu_type"] == (1 << 17) else 18
    sample_issue(
        fu_type,
        source_origin,
        order_decision,
        fields["data_source"],
        fields["lrq_valid"],
    )
