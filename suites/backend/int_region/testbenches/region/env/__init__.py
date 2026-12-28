"""Region transaction environment over the real Picker-backed DUT."""

from toffee import Execution, RisingEdge, XCommClockBackend

from suites.backend.int_region.testbenches.region.coverage import make_vset_coverage, sample_vset_coverage
from suites.backend.int_region.testbenches.region.transactions import (
    AcceptedVSet,
    VSetRequest,
    VSetResponse,
    idle_dispatch,
)

from .bindings import RegionBundles


class RegionEnv:
    """Drive one VSet request at a time and capture its first real response."""

    def __init__(self, dut, ut_check=None, coverage=None):
        self.dut = dut
        self.bindings = RegionBundles(dut)
        self.check = ut_check
        self.coverage = coverage if coverage is not None else make_vset_coverage()
        self.backend = None
        self.execution = None
        self.cycle = 0
        self.accepted = None
        self._pending_response = None

    async def open(self):
        """Open the sole clock Execution for this DUT instance."""
        if self.execution is not None:
            raise RuntimeError("RegionEnv is already open")
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(self.backend)
        await self.execution.__aenter__()
        self.bindings.control.drive({"reset": 0})
        self.bindings.dispatch_inputs.drive(idle_dispatch())
        self.bindings.register_seed_inputs.drive(
            {
                "valid": 0,
                "pdest": 0,
                "to_int_rf_valid": 0,
                "to_int_rf_bits": 0,
                "to_fp_rf_valid": 0,
                "to_fp_rf_bits": 0,
                "is_from_load_unit": 0,
            }
        )

    async def close(self):
        """Close the Execution and backend; the native_dut fixture owns Finish."""
        execution, backend = self.execution, self.backend
        self.execution = None
        self.backend = None
        if execution is not None:
            await execution.__aexit__(None, None, None)
        if backend is not None:
            backend.close()

    async def tick(self):
        """Advance exactly one DUT clock edge through the managed Execution."""
        if self.execution is None:
            raise RuntimeError("RegionEnv is not open")
        await RisingEdge(self.bindings.clock)
        self.cycle += 1

    async def reset(self, cycles: int = 4):
        """Assert reset, clear request inputs, then release for clean initial state."""
        if cycles <= 0:
            raise ValueError("reset must hold for at least one cycle")
        self.bindings.control.drive({"reset": 1})
        self.bindings.dispatch_inputs.drive(idle_dispatch())
        self.bindings.register_seed_inputs.drive(
            {
                "valid": 0,
                "pdest": 0,
                "to_int_rf_valid": 0,
                "to_int_rf_bits": 0,
                "to_fp_rf_valid": 0,
                "to_fp_rf_bits": 0,
                "is_from_load_unit": 0,
            }
        )
        for _ in range(cycles):
            await self.tick()
        self.bindings.control.drive({"reset": 0})
        await self.tick()
        self.accepted = None
        self._pending_response = None

    def _output_ints(self):
        snapshot = self.bindings.vset_outputs.sample()
        return {name: snapshot[name].as_int() for name in snapshot.keys()}

    def _response(self, values):
        if not (values["exu_valid"] or values["vtype_valid"]):
            return None
        return VSetResponse(
            cycle=self.cycle,
            vtype_valid=values["vtype_valid"],
            vtype_illegal=values["vtype_illegal"],
            vtype_vma=values["vtype_vma"],
            vtype_vta=values["vtype_vta"],
            vtype_vsew=values["vtype_vsew"],
            vtype_vlmul=values["vtype_vlmul"],
            exu_valid=values["exu_valid"],
            pdest=values["pdest"],
            pdest_vl=values["pdest_vl"],
            to_int_rf_valid=values["to_int_rf_valid"],
            to_vl_rf_valid=values["to_vl_rf_valid"],
            to_vl_rf_bits=values["to_vl_rf_bits"],
        )

    async def seed_integer_register(self, preg: int, value: int, settle_cycles: int = 3):
        """Write one physical integer register through Region's real writeback input."""
        if not 0 <= preg <= 0xFF:
            raise ValueError("physical register index must fit eight bits")
        if not 0 <= value < (1 << 64):
            raise ValueError("register value must fit 64 bits")
        self.bindings.register_seed_inputs.drive(
            {
                "valid": 1,
                "pdest": preg,
                "to_int_rf_valid": 1,
                "to_int_rf_bits": value,
                "to_fp_rf_valid": 0,
                "to_fp_rf_bits": 0,
                "is_from_load_unit": 1,
            }
        )
        await self.tick()
        self.bindings.register_seed_inputs.drive(
            {
                "valid": 0,
                "pdest": 0,
                "to_int_rf_valid": 0,
                "to_int_rf_bits": 0,
                "to_fp_rf_valid": 0,
                "to_fp_rf_bits": 0,
                "is_from_load_unit": 0,
            }
        )
        for _ in range(settle_cycles):
            await self.tick()

    async def offer(self, request: VSetRequest, timeout_cycles: int = 32) -> AcceptedVSet:
        """Offer a legal dispatch payload and return only after valid&&ready fire."""
        if self.accepted is not None:
            raise RuntimeError("only one Region transaction may be outstanding")
        self.bindings.dispatch_inputs.drive(request.dispatch_value())
        for _ in range(timeout_cycles):
            ready = self._output_ints()["dispatch_ready"]
            if ready:
                await self.tick()
                self.accepted = AcceptedVSet(request=request, cycle=self.cycle)
                self.bindings.dispatch_inputs.drive(idle_dispatch())
                response = self._response(self._output_ints())
                if response is not None:
                    self._pending_response = response
                return self.accepted
            await self.tick()
        self.bindings.dispatch_inputs.drive(idle_dispatch())
        raise TimeoutError(
            f"dispatch not accepted within {timeout_cycles} cycles for uid={request.uid}"
        )

    async def receive(self, timeout_cycles: int = 64) -> VSetResponse:
        """Return the first valid VSet response in a bounded window."""
        if self.accepted is None:
            raise RuntimeError("receive() requires an accepted transaction")
        if self._pending_response is not None:
            response = self._pending_response
            self._pending_response = None
            return response
        for _ in range(timeout_cycles):
            await self.tick()
            response = self._response(self._output_ints())
            if response is not None:
                return response
        raise TimeoutError(f"no VSet response within {timeout_cycles} cycles")

    async def observe_no_response(self, cycles: int = 2):
        """Consume a bounded quiet window and reject duplicate/late responses."""
        if cycles < 0:
            raise ValueError("observation window cannot be negative")
        extra = []
        for _ in range(cycles):
            await self.tick()
            response = self._response(self._output_ints())
            if response is not None:
                extra.append(response)
        return extra

    async def finish(self, observe_cycles: int = 2):
        """Settle one completed request and reject extra valid responses."""
        if self.accepted is None:
            raise RuntimeError("finish() requires a completed accepted transaction")
        extra = await self.observe_no_response(observe_cycles)
        if extra:
            cycles = ", ".join(str(item.cycle) for item in extra)
            raise AssertionError(f"unexpected extra VSet response(s) at cycles {cycles}")
        self.accepted = None

    async def execute(self, request: VSetRequest, timeout_cycles: int = 64):
        """Submit one request, wait for its first response, then return it."""
        accepted = await self.offer(request)
        response = await self.receive(timeout_cycles=timeout_cycles)
        return accepted, response

    def sample_coverage(self, event: str, value: str):
        """Record one already-observed response classification."""
        sample_vset_coverage(self.coverage, event, value)


__all__ = ["RegionEnv", "RegionBundles"]
