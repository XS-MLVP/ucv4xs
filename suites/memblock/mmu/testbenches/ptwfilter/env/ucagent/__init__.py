"""PTWFilter test environment port-binding layer.

The DUT data inputs and observable outputs are bound separately to the real
compiled pins.  Declared field widths come from the confirmed design
specification (``docs/spec/design/PTWFilter.md``) and are checked against the
real DUT metadata by ``Bundle.bind`` at construction time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import Bundle, Execution, FallingEdge, Field, RisingEdge, XCommClockBackend

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.checker import PTWFilterChecker, read_output_snapshot
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.coverage import PTWFilterCoverage, create_coverage
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.model import CycleExpectation, PTWFilterReferenceModel
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import (
    PAYLOAD_WIDTHS,
    CycleInput,
    FlushEvents,
    PTWFilterSnapshot,
)


CLOCK_PORT = "clock"

INPUT_WIDTHS = {
    "reset": 1,
    "io_sfence_valid": 1,
    "io_csr_satp_asid": 16,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_asid": 16,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_vmid": 16,
    "io_csr_hgatp_changed": 1,
    "io_csr_priv_virtChanged": 1,
    "io_tlb_req_0_valid": 1,
    "io_tlb_req_0_bits_vpn": 38,
    "io_tlb_req_0_bits_s2xlate": 2,
    "io_tlb_req_0_bits_getGpa": 1,
    "io_ptw_req_0_ready": 1,
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_pbmt": 2,
    "io_ptw_resp_bits_s1_entry_perm_d": 1,
    "io_ptw_resp_bits_s1_entry_perm_a": 1,
    "io_ptw_resp_bits_s1_entry_perm_g": 1,
    "io_ptw_resp_bits_s1_entry_perm_u": 1,
    "io_ptw_resp_bits_s1_entry_perm_x": 1,
    "io_ptw_resp_bits_s1_entry_perm_w": 1,
    "io_ptw_resp_bits_s1_entry_perm_r": 1,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_entry_v": 1,
    "io_ptw_resp_bits_s1_entry_ppn": 41,
    "io_ptw_resp_bits_s1_addr_low": 3,
    "io_ptw_resp_bits_s1_ppn_low_0": 3,
    "io_ptw_resp_bits_s1_ppn_low_1": 3,
    "io_ptw_resp_bits_s1_ppn_low_2": 3,
    "io_ptw_resp_bits_s1_ppn_low_3": 3,
    "io_ptw_resp_bits_s1_ppn_low_4": 3,
    "io_ptw_resp_bits_s1_ppn_low_5": 3,
    "io_ptw_resp_bits_s1_ppn_low_6": 3,
    "io_ptw_resp_bits_s1_ppn_low_7": 3,
    "io_ptw_resp_bits_s1_valididx_0": 1,
    "io_ptw_resp_bits_s1_valididx_1": 1,
    "io_ptw_resp_bits_s1_valididx_2": 1,
    "io_ptw_resp_bits_s1_valididx_3": 1,
    "io_ptw_resp_bits_s1_valididx_4": 1,
    "io_ptw_resp_bits_s1_valididx_5": 1,
    "io_ptw_resp_bits_s1_valididx_6": 1,
    "io_ptw_resp_bits_s1_valididx_7": 1,
    "io_ptw_resp_bits_s1_pteidx_0": 1,
    "io_ptw_resp_bits_s1_pteidx_1": 1,
    "io_ptw_resp_bits_s1_pteidx_2": 1,
    "io_ptw_resp_bits_s1_pteidx_3": 1,
    "io_ptw_resp_bits_s1_pteidx_4": 1,
    "io_ptw_resp_bits_s1_pteidx_5": 1,
    "io_ptw_resp_bits_s1_pteidx_6": 1,
    "io_ptw_resp_bits_s1_pteidx_7": 1,
    "io_ptw_resp_bits_s1_pf": 1,
    "io_ptw_resp_bits_s1_af": 1,
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_pbmt": 2,
    "io_ptw_resp_bits_s2_entry_ppn": 38,
    "io_ptw_resp_bits_s2_entry_perm_d": 1,
    "io_ptw_resp_bits_s2_entry_perm_a": 1,
    "io_ptw_resp_bits_s2_entry_perm_x": 1,
    "io_ptw_resp_bits_s2_entry_perm_w": 1,
    "io_ptw_resp_bits_s2_entry_perm_r": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_ptw_resp_bits_s2_gpf": 1,
    "io_ptw_resp_bits_s2_gaf": 1,
}

OUTPUT_WIDTHS = {
    "io_tlb_resp_valid": 1,
    "io_tlb_resp_bits_data_s2xlate": 2,
    "io_tlb_resp_bits_data_s1_entry_tag": 35,
    "io_tlb_resp_bits_data_s1_entry_asid": 16,
    "io_tlb_resp_bits_data_s1_entry_vmid": 14,
    "io_tlb_resp_bits_data_s1_entry_n": 1,
    "io_tlb_resp_bits_data_s1_entry_pbmt": 2,
    "io_tlb_resp_bits_data_s1_entry_perm_d": 1,
    "io_tlb_resp_bits_data_s1_entry_perm_a": 1,
    "io_tlb_resp_bits_data_s1_entry_perm_g": 1,
    "io_tlb_resp_bits_data_s1_entry_perm_u": 1,
    "io_tlb_resp_bits_data_s1_entry_perm_x": 1,
    "io_tlb_resp_bits_data_s1_entry_perm_w": 1,
    "io_tlb_resp_bits_data_s1_entry_perm_r": 1,
    "io_tlb_resp_bits_data_s1_entry_level": 2,
    "io_tlb_resp_bits_data_s1_entry_v": 1,
    "io_tlb_resp_bits_data_s1_entry_ppn": 41,
    "io_tlb_resp_bits_data_s1_addr_low": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_0": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_1": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_2": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_3": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_4": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_5": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_6": 3,
    "io_tlb_resp_bits_data_s1_ppn_low_7": 3,
    "io_tlb_resp_bits_data_s1_valididx_0": 1,
    "io_tlb_resp_bits_data_s1_valididx_1": 1,
    "io_tlb_resp_bits_data_s1_valididx_2": 1,
    "io_tlb_resp_bits_data_s1_valididx_3": 1,
    "io_tlb_resp_bits_data_s1_valididx_4": 1,
    "io_tlb_resp_bits_data_s1_valididx_5": 1,
    "io_tlb_resp_bits_data_s1_valididx_6": 1,
    "io_tlb_resp_bits_data_s1_valididx_7": 1,
    "io_tlb_resp_bits_data_s1_pteidx_0": 1,
    "io_tlb_resp_bits_data_s1_pteidx_1": 1,
    "io_tlb_resp_bits_data_s1_pteidx_2": 1,
    "io_tlb_resp_bits_data_s1_pteidx_3": 1,
    "io_tlb_resp_bits_data_s1_pteidx_4": 1,
    "io_tlb_resp_bits_data_s1_pteidx_5": 1,
    "io_tlb_resp_bits_data_s1_pteidx_6": 1,
    "io_tlb_resp_bits_data_s1_pteidx_7": 1,
    "io_tlb_resp_bits_data_s1_pf": 1,
    "io_tlb_resp_bits_data_s1_af": 1,
    "io_tlb_resp_bits_data_s2_entry_tag": 38,
    "io_tlb_resp_bits_data_s2_entry_vmid": 14,
    "io_tlb_resp_bits_data_s2_entry_n": 1,
    "io_tlb_resp_bits_data_s2_entry_pbmt": 2,
    "io_tlb_resp_bits_data_s2_entry_ppn": 38,
    "io_tlb_resp_bits_data_s2_entry_perm_d": 1,
    "io_tlb_resp_bits_data_s2_entry_perm_a": 1,
    "io_tlb_resp_bits_data_s2_entry_perm_x": 1,
    "io_tlb_resp_bits_data_s2_entry_perm_w": 1,
    "io_tlb_resp_bits_data_s2_entry_perm_r": 1,
    "io_tlb_resp_bits_data_s2_entry_level": 2,
    "io_tlb_resp_bits_data_s2_gpf": 1,
    "io_tlb_resp_bits_data_s2_gaf": 1,
    "io_tlb_resp_bits_data_getGpa": 1,
    "io_tlb_resp_bits_data_fromHwPrefetch": 1,
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
}

INPUT_FIELDS = {
    name: Field(name, width=width) for name, width in INPUT_WIDTHS.items()
}
OUTPUT_FIELDS = {
    name: Field(name, width=width) for name, width in OUTPUT_WIDTHS.items()
}


def _check_direction(pin, name: str, *, is_input: bool) -> None:
    """Reject a pin whose compiled direction disagrees with our ownership."""
    expected = type(pin).In if is_input else type(pin).Out
    actual = pin.mIOType
    if actual != expected:
        role = "input" if is_input else "output"
        raise ValueError(
            f"PTWFilter port {name!r} must be a DUT {role}, "
            f"but compiled direction metadata is {actual!r}"
        )


class PTWFilterBindings:
    """Single-owner bound views of all PTWFilter data ports for one DUT."""

    def __init__(self, dut) -> None:
        self.dut = dut
        for name in INPUT_WIDTHS:
            _check_direction(getattr(dut, name), name, is_input=True)
        for name in OUTPUT_WIDTHS:
            _check_direction(getattr(dut, name), name, is_input=False)
        self.clock = getattr(dut, CLOCK_PORT)
        _check_direction(self.clock, CLOCK_PORT, is_input=True)
        self.inputs = Bundle.bind(dut, INPUT_FIELDS, path="inputs")
        self.outputs = Bundle.bind(dut, OUTPUT_FIELDS, path="outputs")


def bind_ptwfilter(dut) -> PTWFilterBindings:
    """Bind the DUT's real ports once for an environment or test."""
    return PTWFilterBindings(dut)


@dataclass(frozen=True)
class CycleResult:
    """Outcome of one driven and sampled cycle.

    The four test-facing notions are kept distinct:

    - offered request: ``cycle_input.ask`` / ``cycle_input.walk_ready`` /
      ``cycle_input.reply_valid`` are the values driven for this cycle.
    - accepted: only ``walk valid && ready`` at the rising edge counts, exposed
      as ``walk_accepted``; allocation acceptance is inferred as
      ``allocation_outcome`` (the DUT has no ask-accept port).
    - returned response: ``response_valid`` and ``snapshot`` hold the fill
      sampled from the DUT at the contract phase, compared against the
      independent ``expectation``.
    - completion: owned by :meth:`PTWFilterEnv.finish`, never implied by a
      single cycle or by the driver returning.
    """

    cycle_index: int
    cycle_input: CycleInput
    expectation: CycleExpectation
    snapshot: PTWFilterSnapshot
    raw_snapshot: Any
    raw_inputs: Any
    observation: Any

    @property
    def request_offered(self) -> bool:
        return self.cycle_input.ask is not None

    @property
    def walk_accepted(self) -> bool:
        return self.observation.send_event == "accept"

    @property
    def allocation_outcome(self) -> str:
        return self.expectation.allocation_outcome

    @property
    def response_valid(self) -> bool:
        return self.snapshot.fill_valid == 1


class PTWFilterEnv:
    """Single-owner PTWFilter environment driven cycle by cycle.

    Tests never touch physical pins and never advance ``Execution`` directly.
    All timing (driving before the falling edge, sampling at the contract
    phase, advancing the rising edge) belongs to this class.  ``step`` is the
    only offer/observe method and ``finish`` reports remaining obligations.
    """

    def __init__(self, dut, *, check=None, ut_check=None, coverage: PTWFilterCoverage | None = None) -> None:
        self.dut = dut
        self.bindings = bind_ptwfilter(dut)
        self.inputs = self.bindings.inputs
        self.outputs = self.bindings.outputs
        self.clock = self.bindings.clock
        self.ut_check = ut_check if ut_check is not None else check
        self.coverage = coverage if coverage is not None else create_coverage("PTWFilter")
        self.checker = PTWFilterChecker(ut_check=self.ut_check, coverage=self.coverage)
        self.model = PTWFilterReferenceModel()
        self.history: dict[str, Any] = self._new_history()
        self.cycle_index = 0
        self._backend = None
        self._execution = None
        self._input_names = tuple(INPUT_WIDTHS)
        self._reply_input_names = tuple(
            f"io_ptw_resp_bits_{name}" for name in PAYLOAD_WIDTHS
        )
        self.last_snapshot: PTWFilterSnapshot | None = None
        self.last_raw_snapshot: Any = None
        self.last_raw_inputs: Any = None
        self.last_observation: Any = None
        self.last_result: CycleResult | None = None
        for pin in self.inputs.values():
            pin.AsImmWrite()

    @staticmethod
    def _new_history() -> dict[str, Any]:
        return {
            "prev_reset": 0,
            "prev_compare_valid": 0,
            "prev_flush_clear": 0,
            "wait_payload": None,
            "wait_candidate_idx": None,
        }

    async def __aenter__(self) -> "PTWFilterEnv":
        self.dut.InitClock(CLOCK_PORT)
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        self._drive_inputs(CycleInput())
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            execution = self._execution
            self._execution = None
            backend = self._backend
            self._backend = None
            if backend is not None:
                backend.close()
            _ = execution

    def _input_values(self, cycle_input: CycleInput) -> dict[str, int]:
        ask = cycle_input.ask
        values = {name: 0 for name in INPUT_WIDTHS}
        values["reset"] = cycle_input.reset
        values["io_sfence_valid"] = cycle_input.events.sfence
        values["io_csr_satp_asid"] = cycle_input.ctx.satp_asid
        values["io_csr_satp_changed"] = cycle_input.events.satp_changed
        values["io_csr_vsatp_asid"] = cycle_input.ctx.vsatp_asid
        values["io_csr_vsatp_changed"] = cycle_input.events.vsatp_changed
        values["io_csr_hgatp_vmid"] = cycle_input.ctx.hgatp_vmid
        values["io_csr_hgatp_changed"] = cycle_input.events.hgatp_changed
        values["io_csr_priv_virtChanged"] = cycle_input.events.priv_virt_changed
        values["io_tlb_req_0_valid"] = int(ask is not None)
        ask_data = ask if ask is not None else cycle_input.ask_data
        if ask_data is not None:
            values["io_tlb_req_0_bits_vpn"] = ask_data.vpn
            values["io_tlb_req_0_bits_s2xlate"] = ask_data.s2xlate
            values["io_tlb_req_0_bits_getGpa"] = ask_data.get_gpa
        values["io_ptw_req_0_ready"] = cycle_input.walk_ready
        values["io_ptw_resp_valid"] = cycle_input.reply_valid
        reply = cycle_input.reply.as_dict()
        for name, value in reply.items():
            values[f"io_ptw_resp_bits_{name}"] = value
        return values

    def _drive_inputs(self, cycle_input: CycleInput) -> None:
        self.inputs.drive(self._input_values(cycle_input))

    def _sample_input_known(self) -> tuple[bool, Any]:
        snapshot = self.inputs.sample()
        known = True
        for name in self._input_names:
            value = snapshot[name]
            try:
                value.as_int()
            except Exception:
                known = False
                break
        if known:
            for name in self._reply_input_names:
                value = snapshot[name]
                try:
                    value.as_int()
                except Exception:
                    known = False
                    break
        return known, snapshot

    async def reset(self, cycles: int = 3, events: FlushEvents | None = None) -> None:
        if cycles < 0:
            raise ValueError("reset cycles must be non-negative")
        flush_events = events if events is not None else FlushEvents()
        reset_input = CycleInput(reset=1, events=flush_events)
        self.model.apply_async_reset()
        self._drive_inputs(reset_input)
        for _ in range(cycles):
            await RisingEdge(self.clock)
            expectation = self.model.evaluate_cycle(reset_input)
            self.model.commit_cycle(reset_input, expectation)
        if cycles >= 2:
            self.model.delay_known = True
        if flush_events.any() == 0 and cycles >= 2:
            self.model.mark_chain_drained()
        self._drive_inputs(CycleInput())
        self.history = self._new_history()

    async def step(
        self,
        cycle_input: CycleInput,
        *,
        compare: bool = True,
        check_id: str | None = None,
    ) -> CycleResult:
        if not isinstance(cycle_input, CycleInput):
            raise TypeError("step requires a CycleInput instance")
        in_flight_before_async = self.model.any_in_flight()
        if cycle_input.reset:
            self.model.apply_async_reset()
        expectation = self.model.evaluate_cycle(cycle_input)
        flush_chain_drained = bool(
            self.model.delay_known
            and self.model.delay0 == 0
            and self.model.delay1 == 0
        )
        delay_known = self.model.delay_known

        self._drive_inputs(cycle_input)
        await FallingEdge(self.clock)
        inputs_known, raw_inputs = self._sample_input_known()
        snapshot, raw_outputs = read_output_snapshot(self.outputs)
        observation = self.checker.build_observation(
            cycle_index=self.cycle_index,
            cycle_input=cycle_input,
            expectation=expectation,
            snapshot=snapshot,
            history=self.history,
            in_flight_before_async=in_flight_before_async,
            delay_known=delay_known,
            inputs_known=inputs_known,
            flush_chain_drained=flush_chain_drained,
        )
        self.last_snapshot = snapshot
        self.last_raw_snapshot = raw_outputs
        self.last_raw_inputs = raw_inputs
        self.last_observation = observation
        self.last_result = CycleResult(
            cycle_index=self.cycle_index,
            cycle_input=cycle_input,
            expectation=expectation,
            snapshot=snapshot,
            raw_snapshot=raw_outputs,
            raw_inputs=raw_inputs,
            observation=observation,
        )
        self.checker.sample_coverage(observation)
        if compare:
            self.checker.compare_cycle(expectation, snapshot)
            if check_id is not None and self.ut_check is not None:
                self.ut_check(
                    check_id,
                    expected={
                        "walk_valid": expectation.walk.valid,
                        "walk_vpn": expectation.walk.vpn if expectation.walk.valid else None,
                        "walk_s2xlate": expectation.walk.s2xlate if expectation.walk.valid else None,
                        "fill_valid": expectation.fill.valid,
                        "fill_getGpa": expectation.fill.get_gpa if expectation.fill.valid else None,
                        "fill_payload": expectation.fill.payload.as_dict() if expectation.fill.valid else None,
                    },
                    actual={
                        "walk_valid": snapshot.walk_valid,
                        "walk_vpn": snapshot.walk_vpn if expectation.walk.valid else None,
                        "walk_s2xlate": snapshot.walk_s2xlate if expectation.walk.valid else None,
                        "fill_valid": snapshot.fill_valid,
                        "fill_getGpa": snapshot.fill_get_gpa if expectation.fill.valid else None,
                        "fill_payload": dict(snapshot.fill_payload) if expectation.fill.valid else None,
                    },
                )
        await RisingEdge(self.clock)
        self.model.commit_cycle(cycle_input, expectation)
        self.checker.update_history(
            self.history, cycle_input, expectation, snapshot, observation
        )
        result = self.last_result
        self.cycle_index += 1
        return result

    async def run_cycles(self, cycle_inputs) -> list[CycleResult]:
        results = []
        for cycle_input in cycle_inputs:
            results.append(await self.step(cycle_input))
        return results

    def check_widths(self) -> None:
        if self.last_snapshot is None:
            snapshot, _ = read_output_snapshot(self.outputs)
            self.last_snapshot = snapshot
        self.checker.check_widths(self.last_snapshot)

    def width_issues(self) -> dict[str, tuple[int, int]]:
        from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.checker import OUTPUT_SPEC_WIDTHS

        snapshot = self.last_snapshot
        if snapshot is None:
            snapshot, _ = read_output_snapshot(self.outputs)
        issues = {}
        for port, expected in OUTPUT_SPEC_WIDTHS.items():
            actual = snapshot.widths.get(port)
            if actual != expected:
                issues[port] = (expected, -1 if actual is None else actual)
        return issues

    async def finish(self) -> dict[str, int]:
        """Report remaining obligations without stepping, resetting, or injecting replies."""
        outstanding = sum(1 for slot in self.model.slots if slot.valid)
        return {
            "cycles": self.cycle_index,
            "outstanding_slots": outstanding,
            "resp_valid": int(self.model.resp_valid),
            "width_issues": len(self.width_issues()),
        }
