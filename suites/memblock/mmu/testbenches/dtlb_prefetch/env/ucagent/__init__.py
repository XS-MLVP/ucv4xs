"""TLB_3 transaction environment: port binding, driving, sampling and checks.

The environment is the only layer that touches physical pins.  Tests describe
queries, fills, configuration and control events through the transaction
objects in :mod:`suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions` and consume immutable
:class:`CycleSnapshot` objects sampled after a rising clock edge.

Port metadata is validated against the generated DUT package at bind time:

* every port required by the specification must exist;
* input/output direction must match the generated pin metadata;
* one bundle wrapper (one owner) binds each DUT instance;
* each input channel can be claimed by only one component.

Output widths are recorded from the actual bound pins rather than hard-coded as
an initialization prerequisite.  A separate port check compares the recorded
widths with the specification so a trimmed output is reported independently.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from toffee import (
    Bundle,
    CombStable,
    Execution,
    FallingEdge,
    RisingEdge,
    XCommClockBackend,
)

import xspcomm as _xsp
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.agent import TLB3Agent
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.cov_tracker import TLB3CoverageTracker
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.driver import TLB3Driver
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.monitor import TLB3Monitor
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import (
    Config,
    CycleSnapshot,
    Fence,
    Fill,
    LANES,
    Pending,
    Query,
    Redirect,
    normalize_queries,
    queries_from_mapping,
)

try:  # coverage is optional when a stage only checks the binding layer
    from suites.memblock.mmu.testbenches.dtlb_prefetch import coverage as _coverage
except Exception:  # pragma: no cover - coverage module is part of the project
    _coverage = None


class PortBindingError(RuntimeError):
    """Raised when a required port is missing, misdirected or claimed twice."""


# ---------------------------------------------------------------------------
# Specification port tables (TLB_3/component_spec.md appendix A)
# ---------------------------------------------------------------------------

INPUT_PORT_SPECS: Dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_sfence_valid": 1,
    "io_sfence_bits_rs1": 1,
    "io_sfence_bits_rs2": 1,
    "io_sfence_bits_addr": 50,
    "io_sfence_bits_id": 16,
    "io_sfence_bits_hv": 1,
    "io_sfence_bits_hg": 1,
    "io_csr_satp_mode": 4,
    "io_csr_satp_asid": 16,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_mode": 4,
    "io_csr_vsatp_asid": 16,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_mode": 4,
    "io_csr_hgatp_vmid": 16,
    "io_csr_hgatp_changed": 1,
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_mxr": 1,
    "io_csr_priv_sum": 1,
    "io_csr_priv_vmxr": 1,
    "io_csr_priv_vsum": 1,
    "io_csr_priv_virt": 1,
    "io_csr_priv_virtChanged": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_priv_spvp": 1,
    "io_csr_priv_imode": 2,
    "io_csr_priv_dmode": 2,
    "io_csr_pfRefresh_enable": 1,
    "io_csr_pmm_mseccfg": 2,
    "io_csr_pmm_menvcfg": 2,
    "io_csr_pmm_henvcfg": 2,
    "io_csr_pmm_hstatus": 2,
    "io_csr_pmm_senvcfg": 2,
    **{
        f"io_requestor_{lane}_{field}": width
        for lane in LANES
        for field, width in (
            ("req_valid", 1),
            ("req_bits_vaddr", 50),
            ("req_bits_fromHwPrefetch", 1),
        )
    },
    "io_redirect_valid": 1,
    "io_redirect_bits_level": 1,
    "io_redirect_bits_robIdx_flag": 1,
    "io_redirect_bits_robIdx_value": 8,
    "io_redirect_bits_robIdx_isFormer": 1,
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
    **{f"io_ptw_resp_bits_s1_ppn_low_{i}": 3 for i in range(8)},
    **{f"io_ptw_resp_bits_s1_valididx_{i}": 1 for i in range(8)},
    **{f"io_ptw_resp_bits_s1_pteidx_{i}": 1 for i in range(8)},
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
    "io_ptw_resp_bits_getGpa": 1,
    "io_ptw_resp_bits_fromHwPrefetch": 1,
    "io_pmp_0_valid": 1,
    "io_pmp_0_bits_addr": 48,
    "io_pmp_1_valid": 1,
    "io_pmp_1_bits_addr": 48,
    "io_pmp_2_valid": 1,
    "io_pmp_2_bits_addr": 48,
    "io_pmpMode_0": 2,
    "io_pmpMode_1": 2,
    "io_pmpMode_2": 2,
    "io_robPendingPtr_flag": 1,
    "io_robPendingPtr_value": 8,
    "io_robPendingPtr_isFormer": 1,
}

# ``io_pmp_*`` and ``io_pmpMode_*`` are outputs, so remove the copies that
# were introduced above while building the shared flat table.
for _name in list(INPUT_PORT_SPECS):
    if _name.startswith("io_pmp_") or _name.startswith("io_pmpMode_"):
        del INPUT_PORT_SPECS[_name]

OUTPUT_PORT_SPECS: Dict[str, int] = {
    **{
        f"io_requestor_{lane}_{field}": width
        for lane in LANES
        for field, width in (
            ("resp_valid", 1),
            ("resp_bits_paddr_0", 48),
            ("resp_bits_pbmt_0", 2),
            ("resp_bits_miss", 1),
            ("resp_bits_excp_0_gpf_ld", 1),
            ("resp_bits_excp_0_pf_ld", 1),
            ("resp_bits_excp_0_af_ld", 1),
        )
    },
    **{
        f"io_ptw_req_{lane}_{field}": width
        for lane in LANES
        for field, width in (
            ("valid", 1),
            ("bits_vpn", 38),
            ("bits_s2xlate", 2),
            ("bits_getGpa", 1),
            ("bits_fromHwPrefetch", 1),
        )
    },
    **{
        f"io_pmp_{lane}_valid": 1 for lane in LANES
    },
    **{
        f"io_pmp_{lane}_bits_addr": 48 for lane in LANES
    },
    **{
        f"io_pmpMode_{lane}": 2 for lane in LANES
    },
}

assert len(INPUT_PORT_SPECS) == 112, len(INPUT_PORT_SPECS)
assert len(OUTPUT_PORT_SPECS) == 45, len(OUTPUT_PORT_SPECS)

#: The clock pin is owned by the Execution/clock backend, not by the bundle
#: driver; it is still validated for existence and direction.
CLOCK_PORT = "clock"

#: Inputs driven by the transaction environment (all inputs except clock).
DRIVEN_INPUT_PORTS: Tuple[str, ...] = tuple(
    name for name in INPUT_PORT_SPECS if name != CLOCK_PORT
)


class _Ownership:
    """Per-DUT ownership record preventing duplicate binding/driving."""

    def __init__(self) -> None:
        self.bundle_owner: Optional[str] = None
        self.claims: Dict[str, str] = {}


def _ownership(dut: Any) -> _Ownership:
    record = getattr(dut, "_tlb3_port_ownership", None)
    if record is None:
        record = _Ownership()
        setattr(dut, "_tlb3_port_ownership", record)
    return record


def _pin_metadata(dut: Any, port: str) -> Tuple[Any, int, int]:
    try:
        pin = getattr(dut, port)
    except AttributeError as exc:
        raise PortBindingError(f"required port '{port}' is missing from the DUT") from exc
    for attr in ("mIOType", "mWidth", "mName"):
        if not hasattr(pin, attr):
            raise PortBindingError(
                f"port '{port}' lacks required metadata attribute '{attr}'"
            )
    # xspcomm's XData reports mWidth=0 and W()=0 for single-bit pins while
    # sampled LogicValue.width is 1; wider pins report their full width.
    raw_width = int(pin.W()) if hasattr(pin, "W") else int(pin.mWidth)
    width = max(1, raw_width)
    return pin, width, int(pin.mIOType)


class TLB3Bundle:
    """Bind all TLB_3 input/output ports to real DUT pins.

    Direction, existence, metadata and ownership are validated at construction
    time.  Actual widths are recorded (not assumed) so that a trimmed output is
    reported by :meth:`width_mismatches` instead of becoming an initialization
    failure or a hard-coded assumption.
    """

    def __init__(self, dut: Any, *, owner: str = "env") -> None:
        self.dut = dut
        self.owner = owner
        self._ownership = _ownership(dut)
        if self._ownership.bundle_owner is not None:
            raise PortBindingError(
                f"DUT ports already bound by '{self._ownership.bundle_owner}'; "
                f"second owner '{owner}' would drive the same pins"
            )
        self._ownership.bundle_owner = owner

        self.actual_widths: Dict[str, int] = {}
        self.metadata: Dict[str, Dict[str, Any]] = {}

        # Validate every specification port before binding anything.
        for name, spec_width in INPUT_PORT_SPECS.items():
            expected = int(_xsp.IOType_Input)
            self._check_port(name, spec_width, expected)
        for name, spec_width in OUTPUT_PORT_SPECS.items():
            expected = int(_xsp.IOType_Output)
            self._check_port(name, spec_width, expected)

        input_schema = {name: name for name in DRIVEN_INPUT_PORTS}
        output_schema = {name: name for name in OUTPUT_PORT_SPECS}
        self.inputs = Bundle.bind(dut, input_schema, path="tlb3.inputs")
        self.outputs = Bundle.bind(dut, output_schema, path="tlb3.outputs")
        # Inputs are prepared on the falling edge; commit them immediately so
        # they are stable before the next rising edge samples the DUT.
        for pin in self.inputs.values():
            pin.AsImmWrite()

        # Claim the driven inputs for the environment driver.  The clock is
        # claimed by the backend.
        self.claim("clock_backend", [CLOCK_PORT])
        self.claim("env.driver", DRIVEN_INPUT_PORTS)

    def _check_port(self, name: str, spec_width: int, expected_io: int) -> None:
        pin, actual_width, actual_io = _pin_metadata(self.dut, name)
        if actual_io != expected_io:
            direction = "input" if expected_io == int(_xsp.IOType_Input) else "output"
            raise PortBindingError(
                f"port '{name}' direction mismatch: expected {direction}, "
                f"metadata mIOType={actual_io}"
            )
        self.actual_widths[name] = actual_width
        self.metadata[name] = {
            "width": actual_width,
            "spec_width": spec_width,
            "io_type": actual_io,
            "name": str(getattr(pin, "mName", name)),
        }

    def claim(self, owner: str, ports: Iterable[str]) -> None:
        for port in ports:
            previous = self._ownership.claims.get(port)
            if previous is not None and previous != owner:
                raise PortBindingError(
                    f"drive conflict on input '{port}': already owned by '{previous}', "
                    f"cannot be claimed by '{owner}'"
                )
            self._ownership.claims[port] = owner

    def width_mismatches(self) -> List[Dict[str, Any]]:
        """Return specification vs actual width mismatches without mutating state."""
        mismatches = []
        for name, spec_width in {**INPUT_PORT_SPECS, **OUTPUT_PORT_SPECS}.items():
            actual = self.actual_widths.get(name)
            if actual != spec_width:
                mismatches.append(
                    {"port": name, "spec_width": spec_width, "actual_width": actual}
                )
        return mismatches

    def direction_of(self, port: str) -> str:
        io_type = self.metadata[port]["io_type"]
        if io_type == int(_xsp.IOType_Input):
            return "input"
        if io_type == int(_xsp.IOType_Output):
            return "output"
        return f"other({io_type})"


class TLB3Env:
    """Own the TLB_3 transaction environment for one native DUT instance."""

    def __init__(
        self,
        dut: Any,
        *,
        ut_check: Any = None,
        enable_coverage: bool = True,
    ) -> None:
        self.dut = dut
        self.check = ut_check
        self.enable_coverage = enable_coverage
        self.bundle = TLB3Bundle(dut, owner="env")
        self.inputs = self.bundle.inputs
        self.outputs = self.bundle.outputs
        self.config = Config()
        self.pending = Pending()
        self.edge_count = 0
        self.last_reset_edge: Optional[int] = None
        self.history: List[CycleSnapshot] = []
        self.coverage_groups: Dict[str, Any] = {}
        self._cov_tracker: Optional[TLB3CoverageTracker] = None
        self._backend: Optional[XCommClockBackend] = None
        self._execution: Optional[Execution] = None
        self._started = False
        self._driver = TLB3Driver(self.bundle, clock=dut.clock)
        self._monitor = TLB3Monitor(self.outputs, OUTPUT_PORT_SPECS)
        self.agent = TLB3Agent(self)

    # -- lifecycle ---------------------------------------------------------
    async def start(self) -> "TLB3Env":
        if self._started:
            return self
        if not getattr(self.dut, "_tlb3_clock_initialized", False):
            self.dut.InitClock("clock")
            setattr(self.dut, "_tlb3_clock_initialized", True)
        self._backend = XCommClockBackend(self.dut.GetXClock())
        coverage = []
        if self.enable_coverage and _coverage is not None:
            self.coverage_groups = _coverage.instantiate_coverage_groups()
            _coverage.bind_pipe_coverage(
                self.coverage_groups["COV-PIPE"], self.dut, self._backend.clock
            )
            coverage = [self.coverage_groups["COV-PIPE"]]
            self._cov_tracker = TLB3CoverageTracker(self.coverage_groups, _coverage)
        self._execution = Execution(self._backend, coverage=coverage)
        await self._execution.__aenter__()
        self._started = True
        return self

    async def close(self) -> None:
        if not self._started:
            return
        try:
            if self._execution is not None:
                await self._execution.__aexit__(None, None, None)
        finally:
            if self._backend is not None:
                self._backend.close()
            self._execution = None
            self._backend = None
            self._started = False

    # -- input composition -------------------------------------------------
    def _compose_inputs(
        self,
        *,
        queries: Optional[Iterable[Query]] = None,
        fill: Optional[Fill] = None,
        fence: Optional[Fence] = None,
        redirect: Optional[Redirect] = None,
        cfg: Optional[Config] = None,
        pending: Optional[Pending] = None,
        reset: int = 0,
    ) -> Dict[str, int]:
        if cfg is not None:
            if not isinstance(cfg, Config):
                raise TypeError(f"cfg must be a Config, got {type(cfg).__name__}")
            self.config = cfg
        if pending is not None:
            if not isinstance(pending, Pending):
                raise TypeError(f"pending must be a Pending, got {type(pending).__name__}")
            self.pending = pending
        if fill is not None and not isinstance(fill, Fill):
            raise TypeError(f"fill must be a Fill, got {type(fill).__name__}")
        if fence is not None and not isinstance(fence, Fence):
            raise TypeError(f"fence must be a Fence, got {type(fence).__name__}")
        if redirect is not None and not isinstance(redirect, Redirect):
            raise TypeError(f"redirect must be a Redirect, got {type(redirect).__name__}")
        fields: Dict[str, int] = {}
        fields.update(self.config.as_port_values())
        fields.update(self.pending.as_port_values())
        fields["reset"] = int(reset)

        for lane in LANES:
            fields[f"io_requestor_{lane}_req_valid"] = 0
            fields[f"io_requestor_{lane}_req_bits_vaddr"] = 0
            fields[f"io_requestor_{lane}_req_bits_fromHwPrefetch"] = 0
        for query in normalize_queries(queries or ()):
            fields.update(query.as_port_values())

        fields.update(Fill().as_port_values())
        if fill is not None:
            fields.update(fill.as_port_values())

        fields.update((fence or Fence()).as_port_values())
        fields.update((redirect or Redirect()).as_port_values())
        return fields

    # -- cycle primitives --------------------------------------------------
    async def _drive_and_edge(self, fields: Mapping[str, int]) -> CycleSnapshot:
        if not self._started:
            raise RuntimeError("environment is not started; call await env.start() first")
        await self._driver.drive_cycle(fields)
        self.edge_count += 1
        snapshot = self._monitor.sample(self.edge_count)
        self.history.append(snapshot)
        return snapshot

    async def _step_raw(
        self,
        *,
        queries: Optional[Iterable[Query]] = None,
        fill: Optional[Fill] = None,
        fence: Optional[Fence] = None,
        redirect: Optional[Redirect] = None,
        cfg: Optional[Config] = None,
        pending: Optional[Pending] = None,
    ) -> CycleSnapshot:
        fields = self._compose_inputs(
            queries=queries,
            fill=fill,
            fence=fence,
            redirect=redirect,
            cfg=cfg,
            pending=pending,
        )
        snapshot = await self._drive_and_edge(fields)
        if self._cov_tracker is not None:
            self._cov_tracker.observe(
                queries=tuple(normalize_queries(queries or ())),
                fill=fill,
                fence=fence,
                redirect=redirect,
                cfg=self.config,
                pending=self.pending,
                snapshot=snapshot,
            )
        return snapshot

    async def step(
        self,
        *,
        queries: Optional[Iterable[Query]] = None,
        fill: Optional[Fill] = None,
        fence: Optional[Fence] = None,
        redirect: Optional[Redirect] = None,
        cfg: Optional[Config] = None,
        pending: Optional[Pending] = None,
    ) -> CycleSnapshot:
        """Drive one cycle of inputs and return the response sampled after the edge."""
        return await self.agent.step(
            queries=queries,
            fill=fill,
            fence=fence,
            redirect=redirect,
            cfg=cfg,
            pending=pending,
        )

    async def _reset_raw(
        self,
        cfg: Optional[Config] = None,
        *,
        warmup_cycles: int = 2,
        hold_cycles: int = 2,
    ) -> None:
        """Apply the high-active asynchronous reset, then warm the delay chains.

        ``cfg`` (or the current configuration when omitted) is held stable while
        reset is high and for at least ``warmup_cycles`` edges after release so
        the reset-free two-stage configuration/fence delay chains are drained.
        """
        if warmup_cycles < 2:
            raise ValueError("warmup_cycles must be at least 2 to drain two-stage delays")
        if hold_cycles < 1:
            raise ValueError("hold_cycles must be at least 1")
        if cfg is not None:
            self.config = cfg
        if self._cov_tracker is not None:
            self._cov_tracker.on_reset(self.config)
        # Hold reset high across at least one rising edge while cfg is stable.
        for _ in range(hold_cycles):
            fields = self._compose_inputs(reset=1)
            await self._drive_and_edge(fields)
        # Release reset before a rising edge and keep stable cfg/fence-invalid.
        for _ in range(warmup_cycles):
            fields = self._compose_inputs(reset=0)
            await self._drive_and_edge(fields)
        self.last_reset_edge = self.edge_count

    async def reset(
        self,
        cfg: Optional[Config] = None,
        *,
        warmup_cycles: int = 2,
        hold_cycles: int = 2,
    ) -> None:
        await self.agent.reset(cfg, warmup_cycles=warmup_cycles, hold_cycles=hold_cycles)

    async def async_reset_probe(self) -> CycleSnapshot:
        """Assert the high-active asynchronous reset without a clock edge.

        Drives ``reset=1`` immediately between sampling edges and returns the
        combinatorially updated outputs so asynchronous cancellation of valid
        state can be observed directly.
        """
        fields = self._compose_inputs(reset=1)
        self.inputs.drive(fields)
        await CombStable()
        snapshot = self._monitor.sample(self.edge_count)
        if self._cov_tracker is not None:
            self._cov_tracker.on_reset(self.config)
        return snapshot

    async def response_cycle_fill_probe(self, fill: Fill) -> CycleSnapshot:
        """Sample combinational outputs during a response cycle with a live fill.

        The previous edge's response is still held in the registered request
        outputs.  A fill for the upcoming edge is established in the low phase
        and combinational outputs are sampled before the rising edge; the fill
        is then clocked normally so the stimulus remains a legal single-cycle
        fill transaction.
        """
        await FallingEdge(self.dut.clock)
        self.inputs.drive(self._compose_inputs(fill=fill))
        await CombStable()
        snapshot = self._monitor.sample(self.edge_count)
        if self._cov_tracker is not None:
            self._cov_tracker.observe_probe(
                fill=fill,
                cfg=self.config,
                pending=self.pending,
                snapshot=snapshot,
            )
        await RisingEdge(self.dut.clock)
        self.edge_count += 1
        post_snapshot = self._monitor.sample(self.edge_count)
        self.history.append(post_snapshot)
        if self._cov_tracker is not None:
            self._cov_tracker.observe(
                queries=(),
                fill=fill,
                fence=None,
                redirect=None,
                cfg=self.config,
                pending=self.pending,
                snapshot=post_snapshot,
            )
        return snapshot

    async def idle(self, cycles: int = 1) -> CycleSnapshot:
        return await self.agent.idle(cycles)

    async def set_config(self, cfg: Config, *, settle_cycles: int = 2) -> None:
        await self.agent.set_config(cfg, settle_cycles=settle_cycles)

    async def send_query(
        self,
        lane: int,
        vaddr: int,
        from_hw_prefetch: int = 0,
        **kwargs: Any,
    ) -> CycleSnapshot:
        return await self.agent.send_query(
            lane, vaddr, from_hw_prefetch=from_hw_prefetch, **kwargs
        )

    async def send_queries(self, mapping: Mapping[int, Any], **kwargs: Any) -> CycleSnapshot:
        return await self.agent.send_queries(mapping, **kwargs)

    def offer_query(
        self,
        lane: int,
        vaddr: int,
        from_hw_prefetch: int = 0,
    ):
        return self.agent.offer_query(
            lane, vaddr, from_hw_prefetch=from_hw_prefetch
        )

    def offer_query_mapping(self, fields: Mapping[str, Any]):
        return self.agent.offer_query_mapping(fields)

    def offer_queries(self, mapping: Mapping[int, Any]):
        return self.agent.offer_queries(mapping)

    async def accept(self, *offers, **kwargs: Any):
        return await self.agent.accept(*offers, **kwargs)

    def response(self, target: Any):
        return self.agent.response(target)

    async def finish(self, *, timeout_cycles: int = 1, observe_cycles: int = 1) -> None:
        await self.agent.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )

    # -- checks ------------------------------------------------------------
    def width_mismatches(self) -> List[Dict[str, Any]]:
        return self.bundle.width_mismatches()

    def check_ports(self, tag: str = "M-WIDTH") -> List[Dict[str, Any]]:
        """Compare recorded port widths with the specification via ``ut_check``."""
        mismatches = self.width_mismatches()
        if self.check is not None:
            expected = {name: width for name, width in INPUT_PORT_SPECS.items()}
            expected.update(OUTPUT_PORT_SPECS)
            actual = {name: self.bundle.actual_widths[name] for name in expected}
            self.check(tag, expected=expected, actual=actual)
        return mismatches

    def check_fields(self, tag: str, expected: Any, actual: Any) -> None:
        if self.check is None:
            raise RuntimeError("ut_check fixture was not supplied to the environment")
        self.check(tag, expected=expected, actual=actual)


__all__ = [
    "DRIVEN_INPUT_PORTS",
    "INPUT_PORT_SPECS",
    "OUTPUT_PORT_SPECS",
    "PortBindingError",
    "TLB3Bundle",
    "TLB3Env",
]
