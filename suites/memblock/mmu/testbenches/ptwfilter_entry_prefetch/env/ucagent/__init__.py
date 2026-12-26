"""Port bundle wrapper for PTWFilterEntry_3.

This module owns the physical port mapping of the real generated DUT package
``DUTPTWFilterEntry_3``.  It binds every exported pin exactly once to a named
field and validates the real port metadata before any transaction runs.

Ownership rules
---------------
* ``clock`` is owned by the Execution clock backend (``XCommClockBackend``);
  it is recorded here but never placed in a driven Bundle.
* Every other exported input pin is bound once in ``inputs`` through
  ``Bundle.bind``.  Missing or unknown fields are rejected instead of being
  filled with zero.
* Every exported output pin is bound once in ``outputs`` and is never driven.

Width handling
--------------
The actual exported widths are read from the generated pin metadata and
recorded in ``input_widths``/``output_widths``.  ``SPEC_WIDTHS`` keeps the
independent specification widths for the port-width test; construction does
not reject a compliant wider implementation and does not treat the current
exported width as the specification requirement.
"""

from contextlib import asynccontextmanager
from dataclasses import dataclass

from toffee import (
    Bundle,
    ClockCycles,
    CombStable,
    Execution,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.checker import compare_cycle_outputs, compare_port_widths
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.coverage import FunctionalCoverageSampler
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.model import ExpectedCycle, LANE_GROUPS, PTWFilterEntry3Model
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import (
    Csr,
    CycleInputs,
    CycleOutputs,
    FinishReport,
    IssueObservation,
    RequestOffer,
    Response,
    ResponseObservation,
    TlbRequest,
)


CLOCK_PORT = "clock"

# Transaction field name -> exported DUT port name.  Order follows the RTL
# port declaration so a diff against the package is easy to review.
INPUT_FIELD_PORTS = {
    "reset": "reset",
    "csr_satp_asid": "io_csr_satp_asid",
    "csr_vsatp_asid": "io_csr_vsatp_asid",
    "csr_hgatp_vmid": "io_csr_hgatp_vmid",
    "tlb_req_0_valid": "io_tlb_req_0_valid",
    "tlb_req_0_bits_vpn": "io_tlb_req_0_bits_vpn",
    "tlb_req_0_bits_s2xlate": "io_tlb_req_0_bits_s2xlate",
    "tlb_req_0_bits_getGpa": "io_tlb_req_0_bits_getGpa",
    "tlb_req_0_bits_fromHwPrefetch": "io_tlb_req_0_bits_fromHwPrefetch",
    "tlb_req_1_valid": "io_tlb_req_1_valid",
    "tlb_req_1_bits_vpn": "io_tlb_req_1_bits_vpn",
    "tlb_req_1_bits_s2xlate": "io_tlb_req_1_bits_s2xlate",
    "tlb_req_1_bits_getGpa": "io_tlb_req_1_bits_getGpa",
    "tlb_req_1_bits_fromHwPrefetch": "io_tlb_req_1_bits_fromHwPrefetch",
    "tlb_req_2_valid": "io_tlb_req_2_valid",
    "tlb_req_2_bits_vpn": "io_tlb_req_2_bits_vpn",
    "tlb_req_2_bits_s2xlate": "io_tlb_req_2_bits_s2xlate",
    "tlb_req_2_bits_getGpa": "io_tlb_req_2_bits_getGpa",
    "tlb_req_2_bits_fromHwPrefetch": "io_tlb_req_2_bits_fromHwPrefetch",
    "ptw_req_0_ready": "io_ptw_req_0_ready",
    "ptw_resp_valid": "io_ptw_resp_valid",
    "ptw_resp_bits_s2xlate": "io_ptw_resp_bits_s2xlate",
    "ptw_resp_bits_s1_entry_tag": "io_ptw_resp_bits_s1_entry_tag",
    "ptw_resp_bits_s1_entry_asid": "io_ptw_resp_bits_s1_entry_asid",
    "ptw_resp_bits_s1_entry_vmid": "io_ptw_resp_bits_s1_entry_vmid",
    "ptw_resp_bits_s1_entry_n": "io_ptw_resp_bits_s1_entry_n",
    "ptw_resp_bits_s1_entry_perm_g": "io_ptw_resp_bits_s1_entry_perm_g",
    "ptw_resp_bits_s1_entry_level": "io_ptw_resp_bits_s1_entry_level",
    "ptw_resp_bits_s1_addr_low": "io_ptw_resp_bits_s1_addr_low",
    "ptw_resp_bits_s1_valididx_0": "io_ptw_resp_bits_s1_valididx_0",
    "ptw_resp_bits_s1_valididx_1": "io_ptw_resp_bits_s1_valididx_1",
    "ptw_resp_bits_s1_valididx_2": "io_ptw_resp_bits_s1_valididx_2",
    "ptw_resp_bits_s1_valididx_3": "io_ptw_resp_bits_s1_valididx_3",
    "ptw_resp_bits_s1_valididx_4": "io_ptw_resp_bits_s1_valididx_4",
    "ptw_resp_bits_s1_valididx_5": "io_ptw_resp_bits_s1_valididx_5",
    "ptw_resp_bits_s1_valididx_6": "io_ptw_resp_bits_s1_valididx_6",
    "ptw_resp_bits_s1_valididx_7": "io_ptw_resp_bits_s1_valididx_7",
    "ptw_resp_bits_s2_entry_tag": "io_ptw_resp_bits_s2_entry_tag",
    "ptw_resp_bits_s2_entry_vmid": "io_ptw_resp_bits_s2_entry_vmid",
    "ptw_resp_bits_s2_entry_n": "io_ptw_resp_bits_s2_entry_n",
    "ptw_resp_bits_s2_entry_level": "io_ptw_resp_bits_s2_entry_level",
    "flush": "io_flush",
}

OUTPUT_FIELD_PORTS = {
    "ptw_req_0_valid": "io_ptw_req_0_valid",
    "ptw_req_0_bits_vpn": "io_ptw_req_0_bits_vpn",
    "ptw_req_0_bits_s2xlate": "io_ptw_req_0_bits_s2xlate",
    "refill": "io_refill",
    "getGpa": "io_getGpa",
    "fromHwPrefetch": "io_fromHwPrefetch",
}

# Independent specification widths from
# docs/spec/design/PTWFilterEntry_3.md#端口、时钟复位与可观察接口 and the RTL
# declaration.  Used only by the independent port-width check, not as an
# initialization precondition.
SPEC_WIDTHS = {
    "clock": 1,
    "reset": 1,
    "io_csr_satp_asid": 16,
    "io_csr_vsatp_asid": 16,
    "io_csr_hgatp_vmid": 16,
    "io_tlb_req_0_valid": 1,
    "io_tlb_req_0_bits_vpn": 38,
    "io_tlb_req_0_bits_s2xlate": 2,
    "io_tlb_req_0_bits_getGpa": 1,
    "io_tlb_req_0_bits_fromHwPrefetch": 1,
    "io_tlb_req_1_valid": 1,
    "io_tlb_req_1_bits_vpn": 38,
    "io_tlb_req_1_bits_s2xlate": 2,
    "io_tlb_req_1_bits_getGpa": 1,
    "io_tlb_req_1_bits_fromHwPrefetch": 1,
    "io_tlb_req_2_valid": 1,
    "io_tlb_req_2_bits_vpn": 38,
    "io_tlb_req_2_bits_s2xlate": 2,
    "io_tlb_req_2_bits_getGpa": 1,
    "io_tlb_req_2_bits_fromHwPrefetch": 1,
    "io_ptw_req_0_ready": 1,
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_perm_g": 1,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_addr_low": 3,
    "io_ptw_resp_bits_s1_valididx_0": 1,
    "io_ptw_resp_bits_s1_valididx_1": 1,
    "io_ptw_resp_bits_s1_valididx_2": 1,
    "io_ptw_resp_bits_s1_valididx_3": 1,
    "io_ptw_resp_bits_s1_valididx_4": 1,
    "io_ptw_resp_bits_s1_valididx_5": 1,
    "io_ptw_resp_bits_s1_valididx_6": 1,
    "io_ptw_resp_bits_s1_valididx_7": 1,
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_flush": 1,
    "io_refill": 1,
    "io_getGpa": 1,
    "io_fromHwPrefetch": 1,
}

TLB_REQ_FIELDS = tuple(
    f"tlb_req_{lane}_{name}"
    for lane in range(3)
    for name in ("valid", "bits_vpn", "bits_s2xlate", "bits_getGpa", "bits_fromHwPrefetch")
)


class PortBindingError(RuntimeError):
    """Raised when the real exported ports do not match the declared binding."""


def _pin_width(pin):
    width = int(pin.W())
    raw = int(pin.mWidth)
    return max(width, raw, 1)


def validate_exported_ports(dut):
    """Validate presence, direction, ownership and return actual metadata.

    Raises ``PortBindingError`` for a missing field, an unexpected extra pin,
    a direction mismatch, an inout pin used as a single-direction channel, or
    a pin claimed by more than one owner.
    """
    xport = dut.xport
    exported = {name: xport.Get(name) for name in xport.GetKeys()}

    declared = set(INPUT_FIELD_PORTS.values()) | set(OUTPUT_FIELD_PORTS.values()) | {CLOCK_PORT}
    missing = sorted(declared - set(exported))
    if missing:
        raise PortBindingError(f"declared ports missing from DUT export: {missing}")
    unbound = sorted(set(exported) - declared)
    if unbound:
        raise PortBindingError(f"exported DUT ports not bound by the wrapper: {unbound}")

    driven_ports = list(INPUT_FIELD_PORTS.values())
    if len(driven_ports) != len(set(driven_ports)):
        raise PortBindingError("input fields map to the same port more than once")
    if len(OUTPUT_FIELD_PORTS.values()) != len(set(OUTPUT_FIELD_PORTS.values())):
        raise PortBindingError("output fields map to the same port more than once")
    overlap = set(driven_ports) & set(OUTPUT_FIELD_PORTS.values())
    if overlap:
        raise PortBindingError(f"ports bound as both input and output: {sorted(overlap)}")
    if CLOCK_PORT in driven_ports or CLOCK_PORT in OUTPUT_FIELD_PORTS.values():
        raise PortBindingError("clock must be owned by the Execution backend only")

    metadata = {}
    for name, pin in exported.items():
        is_in = bool(pin.IsInIO())
        is_out = bool(pin.IsOutIO())
        if is_in and is_out:
            direction = "inout"
        elif is_in:
            direction = "input"
        elif is_out:
            direction = "output"
        else:
            direction = "unknown"
        metadata[name] = {"direction": direction, "width": _pin_width(pin)}

    for name in driven_ports:
        if metadata[name]["direction"] != "input":
            raise PortBindingError(
                f"port {name} declared as input but actual direction is {metadata[name]['direction']}"
            )
    for name in OUTPUT_FIELD_PORTS.values():
        if metadata[name]["direction"] != "output":
            raise PortBindingError(
                f"port {name} declared as output but actual direction is {metadata[name]['direction']}"
            )
    if metadata[CLOCK_PORT]["direction"] != "input":
        raise PortBindingError(
            f"clock direction is {metadata[CLOCK_PORT]['direction']}, expected input"
        )
    return metadata


class PTWFilterEntry3Bundle:
    """Bind the real DUT pins once and expose named input/output bundles."""

    def __init__(self, dut):
        self.dut = dut
        self.metadata = validate_exported_ports(dut)
        self.inputs = Bundle.bind(dut, dict(INPUT_FIELD_PORTS))
        self.outputs = Bundle.bind(dut, dict(OUTPUT_FIELD_PORTS))
        self.clock_pin = dut.clock
        self.input_widths = {
            field: self.metadata[port]["width"]
            for field, port in INPUT_FIELD_PORTS.items()
        }
        self.output_widths = {
            field: self.metadata[port]["width"]
            for field, port in OUTPUT_FIELD_PORTS.items()
        }
        self.clock_width = self.metadata[CLOCK_PORT]["width"]

    def drive_inputs(self, values):
        """Drive a complete input field set; missing or unknown fields fail."""
        missing = sorted(set(INPUT_FIELD_PORTS) - set(values))
        extra = sorted(set(values) - set(INPUT_FIELD_PORTS))
        if missing or extra:
            raise PortBindingError(
                f"incomplete input drive: missing={missing}, unknown={extra}"
            )
        self.inputs.drive(values)

    def sample_outputs(self):
        """Return one immutable snapshot of all bound output pins."""
        return self.outputs.sample()

    def spec_width_mismatches(self):
        """Return port-width differences against the specification table."""
        mismatches = {}
        for port, spec_width in SPEC_WIDTHS.items():
            actual = self.metadata[port]["width"]
            if actual != spec_width:
                mismatches[port] = {"expected": spec_width, "actual": actual}
        return mismatches

@dataclass(frozen=True)
class ResetObservation:
    """Asynchronous reset-time and release-idle output snapshots."""

    during_reset: CycleOutputs
    idle: CycleOutputs


@dataclass(frozen=True)
class CycleResult:
    """Observed and expected result for one rising-edge cycle."""

    cycle: int
    inputs: CycleInputs
    expected: ExpectedCycle
    actual: CycleOutputs

    @property
    def issue_fired(self):
        return bool(self.actual.ptw_req_valid and self.inputs.ready)

    @property
    def issued_key(self):
        if not self.issue_fired:
            return None
        return (self.actual.ptw_req_vpn, self.actual.ptw_req_s2xlate)

    @property
    def response_hit(self):
        return bool(self.inputs.response.valid and self.actual.refill)


class PTWFilterEntry3Env:
    """Cycle-accurate transaction environment for one registered DUT.

    Toffee's ``XCommClockBackend`` and ``Execution`` own the single time
    advancer.  Inputs are driven immediately (``AsImmWrite``) before each
    rising edge, combinational outputs are sampled pre-edge after
    ``CombStable``, and the independent model is committed after the edge.
    """

    def __init__(self, dut, *, check=None, track_functional_coverage=True):
        self.dut = dut
        self.bundle = PTWFilterEntry3Bundle(dut)
        self.model = PTWFilterEntry3Model()
        self.check = check
        self._coverage = (
            FunctionalCoverageSampler()
            if track_functional_coverage
            else None
        )
        self._scoreboard = Scoreboard("PTWFilterEntry_3.cycle")
        self._width_scoreboard = Scoreboard("PTWFilterEntry_3.width")
        self._backend = None
        self._execution = None
        self._active = False
        self.cycle = 0
        self.last_result = None
        self.history = []
        self.csr = Csr()
        self._accepted_total = 0
        self._released_total = 0
        self._cancelled_total = 0
        self._response_beats = 0
        self._refill_total = 0
        self.coverage_sampler = None
        for pin in self.bundle.inputs.values():
            pin.AsImmWrite()

    @asynccontextmanager
    async def session(self):
        """Start one backend/Execution scope for this test's DUT."""
        if self._active:
            raise RuntimeError("environment session is already active")
        self.dut.InitClock("clock")
        backend = XCommClockBackend(self.dut.GetXClock())
        self._backend = backend
        try:
            async with Execution(backend) as execution:
                self._execution = execution
                self._active = True
                try:
                    self.bundle.drive_inputs(self._port_values(CycleInputs()))
                    await CombStable()
                    yield self
                finally:
                    self._active = False
                    self._execution = None
        finally:
            self._backend = None
            backend.close()

    def _port_values(self, inputs):
        values = {
            "reset": inputs.reset,
            "csr_satp_asid": inputs.csr.satp_asid,
            "csr_vsatp_asid": inputs.csr.vsatp_asid,
            "csr_hgatp_vmid": inputs.csr.hgatp_vmid,
            "ptw_req_0_ready": inputs.ready,
            "flush": inputs.flush,
        }
        for lane, req in enumerate(inputs.tlb_requests()):
            values[f"tlb_req_{lane}_valid"] = req.valid
            values[f"tlb_req_{lane}_bits_vpn"] = req.vpn
            values[f"tlb_req_{lane}_bits_s2xlate"] = req.s2xlate
            values[f"tlb_req_{lane}_bits_getGpa"] = req.getGpa
            values[f"tlb_req_{lane}_bits_fromHwPrefetch"] = req.fromHwPrefetch
        resp = inputs.response
        values["ptw_resp_valid"] = resp.valid
        values["ptw_resp_bits_s2xlate"] = resp.s2xlate
        values["ptw_resp_bits_s1_entry_tag"] = resp.s1_entry_tag
        values["ptw_resp_bits_s1_entry_asid"] = resp.s1_entry_asid
        values["ptw_resp_bits_s1_entry_vmid"] = resp.s1_entry_vmid
        values["ptw_resp_bits_s1_entry_n"] = resp.s1_entry_n
        values["ptw_resp_bits_s1_entry_perm_g"] = resp.s1_entry_perm_g
        values["ptw_resp_bits_s1_entry_level"] = resp.s1_entry_level
        values["ptw_resp_bits_s1_addr_low"] = resp.s1_addr_low
        for bit in range(8):
            values[f"ptw_resp_bits_s1_valididx_{bit}"] = (
                resp.s1_valididx >> bit
            ) & 1
        values["ptw_resp_bits_s2_entry_tag"] = resp.s2_entry_tag
        values["ptw_resp_bits_s2_entry_vmid"] = resp.s2_entry_vmid
        values["ptw_resp_bits_s2_entry_n"] = resp.s2_entry_n
        values["ptw_resp_bits_s2_entry_level"] = resp.s2_entry_level
        return values

    def _sample(self):
        snap = self.bundle.sample_outputs()
        widths = {}

        def read(port_name, field_name):
            word = snap[field_name]
            widths[port_name] = word.width
            if word.width != self.bundle.output_widths[field_name]:
                raise RuntimeError(
                    f"output width changed during sampling for {port_name}: "
                    f"snapshot={word.width} "
                    f"binding={self.bundle.output_widths[field_name]}"
                )
            return word.as_int()

        return CycleOutputs(
            ptw_req_valid=read("io_ptw_req_0_valid", "ptw_req_0_valid"),
            ptw_req_vpn=read("io_ptw_req_0_bits_vpn", "ptw_req_0_bits_vpn"),
            ptw_req_s2xlate=read(
                "io_ptw_req_0_bits_s2xlate", "ptw_req_0_bits_s2xlate"
            ),
            refill=read("io_refill", "refill"),
            getGpa=read("io_getGpa", "getGpa"),
            fromHwPrefetch=read("io_fromHwPrefetch", "fromHwPrefetch"),
            widths=widths,
        )

    async def reset(self):
        """Assert asynchronous reset, then release with one idle cycle."""
        if not self._active:
            raise RuntimeError("environment session is not active")
        pre_valid = sum(1 for flag in self.model.valid if flag)
        pre_keys = {
            (self.model.vpn[i], self.model.s2xlate[i])
            for i in range(16)
            if self.model.valid[i]
        }
        self._cancelled_total += pre_valid
        self.model.reset()
        self.bundle.drive_inputs(self._port_values(CycleInputs(reset=1)))
        await CombStable()
        during_reset = self._sample()
        self._scoreboard.check(
            expected={"io_ptw_req_0_valid": 0, "io_refill": 0},
            actual={
                "io_ptw_req_0_valid": during_reset.ptw_req_valid,
                "io_refill": during_reset.refill,
            },
        )
        await ClockCycles(self.dut.clock, 1)
        self.bundle.drive_inputs(self._port_values(CycleInputs(reset=0)))
        await CombStable()
        idle = self._sample()
        self._scoreboard.check(
            expected={"io_ptw_req_0_valid": 0, "io_refill": 0},
            actual={
                "io_ptw_req_0_valid": idle.ptw_req_valid,
                "io_refill": idle.refill,
            },
        )
        if self._coverage is not None:
            self._coverage.on_reset(
                pre_valid=pre_valid,
                pre_keys=pre_keys,
                during_reset=during_reset,
                idle=idle,
            )
        await ClockCycles(self.dut.clock, 1)
        self.model.reset()
        self.cycle += 2
        return ResetObservation(during_reset=during_reset, idle=idle)

    async def step(self, inputs=None, **kwargs):
        """Drive one cycle, compare pre-edge outputs, then commit the edge."""
        if not self._active:
            raise RuntimeError("environment session is not active")
        if inputs is None:
            inputs = CycleInputs(**kwargs)
        elif kwargs:
            raise TypeError("pass either a CycleInputs object or keyword fields")
        if not isinstance(inputs, CycleInputs):
            raise TypeError("inputs must be a CycleInputs instance")
        pre_valid = sum(1 for flag in self.model.valid if flag)
        self.bundle.drive_inputs(self._port_values(inputs))
        await CombStable()
        actual = self._sample()
        if inputs.reset:
            self.model.reset()
        expected = self.model.predict(inputs)
        if self._coverage is not None:
            self._coverage.sample_cycle(
                model=self.model,
                inputs=inputs,
                expected=expected,
                actual=actual,
            )
        compare_cycle_outputs(
            expected, actual, scoreboard=self._scoreboard
        )
        await ClockCycles(self.dut.clock, 1)
        if inputs.reset:
            self._cancelled_total += pre_valid
        else:
            self._released_total += len(expected.matched_slots)
            if inputs.flush:
                self._cancelled_total += max(
                    0, pre_valid - len(expected.matched_slots)
                )
            else:
                self._accepted_total += len(expected.allocations)
        if inputs.response.valid:
            self._response_beats += 1
        if expected.refill:
            self._refill_total += 1
        self.model.commit(inputs, expected)
        self.cycle += 1
        result = CycleResult(
            cycle=self.cycle,
            inputs=inputs,
            expected=expected,
            actual=actual,
        )
        self.last_result = result
        self.history.append(result)
        if self.coverage_sampler is not None:
            self.coverage_sampler(result)
        return result

    # ------------------------------------------------------------------
    # Stable public transaction API (tests never drive raw pins)
    # ------------------------------------------------------------------
    @staticmethod
    def _coerce_csr(csr):
        if isinstance(csr, Csr):
            return csr
        return Csr.from_mapping(csr)

    @staticmethod
    def _coerce_request(request):
        if isinstance(request, TlbRequest):
            return request
        return TlbRequest.from_mapping(request)

    @staticmethod
    def _coerce_response(response):
        if isinstance(response, Response):
            return response
        return Response.from_mapping(response)

    @staticmethod
    def _require_bit(name, value):
        if type(value) is not int or value not in (0, 1):
            raise ValueError(f"{name} must be 0 or 1, got {value!r}")

    @staticmethod
    def _validate_lane(lane):
        if type(lane) is not int or lane not in (0, 1, 2):
            raise ValueError(f"lane must be 0, 1 or 2, got {lane!r}")

    def _require_active_api(self):
        if not self._active:
            raise RuntimeError("environment session is not active")

    def _resolve_csr(self, csr):
        return self.csr if csr is None else self._coerce_csr(csr)

    def set_csr(self, csr):
        """Set the stable CSR value used by later public API beats."""
        self.csr = self._coerce_csr(csr)
        return self.csr

    def _suppression_reason(self, lane, request, response, csr, flush):
        if not request.valid:
            return "invalid"
        if flush:
            return "flush"
        key = (request.vpn, request.s2xlate)
        occupied = {
            (self.model.vpn[i], self.model.s2xlate[i])
            for i in range(16)
            if self.model.valid[i]
        }
        if key in occupied:
            return "duplicate"
        if response.valid and self.model.input_matches_response(
            request, response, csr
        ):
            return "response_suppressed"
        if all(self.model.valid[i] for i in LANE_GROUPS[lane]):
            return "group_full"
        return "suppressed"

    async def send_request(
        self, lane, request, *, csr=None, ready=0, flush=0, response=None
    ):
        """Emit one TLB request beat and report acceptance separately.

        ``emitted`` is true when ``request.valid`` was placed on the sampled
        edge.  ``accepted`` is the independent model decision that the entry
        was allocated on that edge.  Acceptance does not mean the request has
        been consumed by PTW or that a response has returned.
        """
        self._require_active_api()
        self._validate_lane(lane)
        req = self._coerce_request(request)
        resp = Response() if response is None else self._coerce_response(response)
        csr_value = self._resolve_csr(csr)
        self._require_bit("ready", ready)
        self._require_bit("flush", flush)
        kwargs = {
            "csr": csr_value,
            "ready": ready,
            "flush": flush,
            "response": resp,
        }
        kwargs[f"tlb_req_{lane}"] = req
        reason = self._suppression_reason(lane, req, resp, csr_value, flush)
        result = await self.step(CycleInputs(**kwargs))
        accepted = bool(
            req.valid
            and not flush
            and any(alloc.lane == lane for alloc in result.expected.allocations)
        )
        return RequestOffer(
            lane=lane,
            request=req,
            cycle=result.cycle,
            emitted=bool(req.valid),
            accepted=accepted,
            suppression=None if accepted else reason,
            result=result,
        )

    async def deliver_response(self, response, *, csr=None, ready=0, flush=0):
        """Deliver one PTW response beat and capture the sampled outputs.

        The returned observation records the widths actually sampled in this
        snapshot (``sampled_widths``) and the independent specification widths
        retained for expected values (``spec_widths``).
        """
        self._require_active_api()
        resp = self._coerce_response(response)
        csr_value = self._resolve_csr(csr)
        self._require_bit("ready", ready)
        self._require_bit("flush", flush)
        result = await self.step(
            CycleInputs(
                csr=csr_value, ready=ready, flush=flush, response=resp
            )
        )
        sampled = dict(result.actual.widths)
        spec = {port: SPEC_WIDTHS[port] for port in sampled}
        return ResponseObservation(
            response=resp,
            cycle=result.cycle,
            refill=result.actual.refill,
            getGpa=result.actual.getGpa,
            fromHwPrefetch=result.actual.fromHwPrefetch,
            sampled_widths=sampled,
            spec_widths=spec,
            result=result,
        )

    async def wait_issue(self, *, ready=1, timeout_cycles=8, csr=None):
        """Wait for one real PTW request handshake within a bounded window.

        Returns the first rising edge where the DUT's ``io_ptw_req_0_valid``
        and the driven ``ready`` are both true, recording the observed key.
        """
        self._require_active_api()
        self._require_bit("ready", ready)
        if type(timeout_cycles) is not int or timeout_cycles <= 0:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        csr_value = self._resolve_csr(csr)
        for _ in range(timeout_cycles):
            result = await self.step(CycleInputs(csr=csr_value, ready=ready))
            if result.issue_fired:
                return IssueObservation(
                    key=result.issued_key,
                    cycle=result.cycle,
                    result=result,
                )
        raise TimeoutError(
            f"no PTW request handshake within {timeout_cycles} cycles"
        )

    async def finish(self, *, observe_cycles=1, require_drained=False):
        """Run bounded idle observation and reconcile transaction obligations.

        Nothing is auto-injected to clear outstanding entries: idle cycles keep
        requests/responses low and ``ready=0``.  The report reconciles accepted
        entries against released, cancelled and still-outstanding entries from
        the independent history, and ``require_drained`` optionally fails when
        entries remain occupied.
        """
        self._require_active_api()
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(
                f"observe_cycles must be a non-negative int, got {observe_cycles!r}"
            )
        for _ in range(observe_cycles):
            await self.step(CycleInputs(csr=self.csr))
        outstanding_keys = tuple(
            (self.model.vpn[i], self.model.s2xlate[i])
            for i in range(16)
            if self.model.valid[i]
        )
        outstanding = len(outstanding_keys)
        accounted = self._released_total + self._cancelled_total + outstanding
        residual = self._accepted_total - accounted
        self._scoreboard.check(
            expected={"conservation_residual": 0},
            actual={"conservation_residual": residual},
        )
        if require_drained:
            self._scoreboard.check(
                expected={"outstanding": 0},
                actual={"outstanding": outstanding},
            )
        issued_total = sum(1 for result in self.history if result.issue_fired)
        return FinishReport(
            accepted_total=self._accepted_total,
            issued_total=issued_total,
            response_beats=self._response_beats,
            refill_total=self._refill_total,
            released_total=self._released_total,
            cancelled_total=self._cancelled_total,
            outstanding=outstanding,
            outstanding_keys=outstanding_keys,
            conserved=residual == 0,
        )

    def port_widths(self):
        return {
            port: info["width"]
            for port, info in self.bundle.metadata.items()
        }

    def check_widths(self):
        """Compare actual exported widths against the specification table."""
        return compare_port_widths(
            SPEC_WIDTHS,
            self.port_widths(),
            scoreboard=self._width_scoreboard,
        )
