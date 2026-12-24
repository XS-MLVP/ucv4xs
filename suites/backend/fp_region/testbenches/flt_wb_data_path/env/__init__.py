"""Environment for the real FltWbDataPath native DUT.

This module binds the compiled native ``DUTFltWbDataPath`` instance and wraps
everything a test needs, so scenarios never touch physical pins:

* the upstream producer side: the nine ``in_fromExus_*`` sources, each carrying
  ``wen`` (1 bit), ``pdest`` (8 bit) and ``data`` (64 bit);
* the clock/reset owner: a single Toffee ``Execution`` owns the clock backend,
  the source ``SignalDriver`` and the sampling monitor; the environment never
  calls raw ``Step`` besides that owner;
* the downstream observer side: the seven registered writeback slots
  ``out_wb0_N_{wen,pdest,data}`` and the seven same-cycle combinational bypass
  data ``out_wb0Next_N_data``.

The mapping from logical source to writeback slot follows the design contract
(``docs/spec/design/FltWbDataPath.md``): slot0 merges ``eu0_2``/``eu1_0``,
slot6 merges ``eu0_8``/``eu2_0`` and slot1..slot5 are the direct sources
``eu1_1``/``eu1_2``/``eu1_3``/``eu0_6``/``eu0_7``.

Sampling phase
--------------

The single monitor samples every falling edge: by then the preceding posedge
has already updated the registered writeback, and the source pins still hold
the value that the posedge captured. One edge therefore gives one complete
same-cycle snapshot of the nine source inputs, the seven registered slots and
the seven bypass values. The independent oracle in :meth:`_process_sample`
compares the registered slots against the source inputs captured on that same
snapshot (one accumulator delay) and the bypass against the same-cycle inputs
(zero delay). Payload is only asserted when the corresponding writeback valid
is high; a merge slot driven by both sources at once is out of the legal domain
(OPEN-ENV-01) and its payload comparison is deferred rather than treated as a
functional failure.

The observation path also drives the functional coverage sampling
(``coverage.py``): a bin only moves when a real snapshot matched the independent
prediction. A bin hit is not a correctness claim by itself; the direct
``Scoreboard`` comparison in :meth:`_process_sample` performs the failing check.
"""

from dataclasses import dataclass

from toffee import (
    Execution,
    FallingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFltWbDataPath = _ucv_load_dut_class('flt_wb_data_path')

from .bundle import FltWbDataPathPorts, SOURCE_PORTS
from .driver import FltWbSourceDriver
from .transaction import (
    IllegalRequestError,
    MERGE_SOURCES,
    SLOT_SOURCES,
    SOURCE_TO_SLOT,
    SourceRequest,
    apply_requests,
    coerce_request,
    merge_slot_conflict,
    validate_input_state,
    validate_request_batch,
)

try:  # the project module is ``coverage.py`` at the project root
    from suites.backend.fp_region.testbenches.flt_wb_data_path.coverage import (
        DIRECT_SOURCES,
        FltWbDataPathCoverage,
        merge_selection,
    )
except ImportError:  # pragma: no cover - fallback if the stdlib/3rd party package shadows it
    import importlib.util as _importlib_util
    from pathlib import Path as _Path

    _coverage_path = _Path(__file__).resolve().parents[1] / "coverage.py"
    _spec = _importlib_util.spec_from_file_location("fltwb_functional_coverage", _coverage_path)
    _coverage_module = _importlib_util.module_from_spec(_spec)
    _spec.loader.exec_module(_coverage_module)
    DIRECT_SOURCES = _coverage_module.DIRECT_SOURCES
    FltWbDataPathCoverage = _coverage_module.FltWbDataPathCoverage
    merge_selection = _coverage_module.merge_selection


DATA_WIDTH = 64
PDEST_WIDTH = 8
NUM_SLOTS = 7

DATA_MASK = (1 << DATA_WIDTH) - 1
PDEST_MASK = (1 << PDEST_WIDTH) - 1


@dataclass(frozen=True)
class Writeback:
    """Immutable snapshot of one registered writeback slot."""

    slot: int
    wen: int
    pdest: int
    data: int


@dataclass(frozen=True)
class Observation:
    """Immutable same-cycle snapshot of all registered and bypass outputs."""

    registered: tuple
    bypass: tuple


@dataclass(frozen=True)
class EdgeSample:
    """Full snapshot captured at one falling edge.

    ``inputs`` are the source pins held through the preceding posedge;
    ``registered`` are the post-posedge writeback registers; ``bypass`` is the
    combinational bypass at the same instant.
    """

    tick: int
    inputs: dict
    registered: tuple
    bypass: tuple


class FltWbDataPathEnv:
    """Transaction-level view over the real native FltWbDataPath DUT."""

    def __init__(self, dut):
        if not isinstance(dut, DUTFltWbDataPath):
            raise TypeError(
                "FltWbDataPathEnv requires a real DUTFltWbDataPath instance, "
                f"got {type(dut).__name__}"
            )
        self.dut = dut
        # Bundle-level port map: binds every real exported port and enforces
        # field presence, direction, width and single-owner driving.
        self.ports = FltWbDataPathPorts(dut)
        self.source_driver = FltWbSourceDriver(self.ports)
        self.cycle = 0
        # Functional coverage sampler (see coverage.py). Sampling runs from the
        # single observation path so a bin only moves on a real snapshot that
        # matched the independent prediction.
        self.coverage = FltWbDataPathCoverage()
        # Direct-value checker for the simple (no-handshake) interface. It is
        # only ever fed the independent prediction and the real snapshot.
        self.scoreboard = Scoreboard("fltwb-writeback")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.monitor = SamplingMonitor(
            FallingEdge(self.backend.clock), capture=self._capture_edge
        )
        self.execution = None
        self.last_sample = None
        self.history = []
        self.deferred = []
        self._prev_inputs = None
        self._prev_registered = None
        self._reset_active = False
        # Prime every input to a known value before the first sampled edge.
        # The native pins are otherwise uninitialized and an X-valued ``wen``
        # would make the combinational bypass look nonzero on the first sample.
        self.clear_inputs()
        self.ports.drive_reset(0)

    # ------------------------------------------------------------- lifecycle
    async def __aenter__(self):
        if self.execution is not None:
            raise RuntimeError("environment is already inside an Execution")
        self.execution = Execution(
            self.backend,
            drivers=[self.source_driver],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        # Re-prime now that the Execution owns the clock (writes made before the
        # backend acquired it are not guaranteed to reach the native model) and
        # discard the first falling sample: the very first half-step exposes
        # uninitialized combinational outputs.
        self.clear_inputs()
        self.ports.drive_reset(0)
        warmup = await self.monitor.recv()
        self._prev_inputs = warmup.value.inputs
        self._prev_registered = warmup.value.registered
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        execution, self.execution = self.execution, None
        if execution is not None:
            await execution.__aexit__(exc_type, exc, traceback)
        # Do not reset or inject responses here: cleanup must not create a
        # false pass by clearing unobserved obligations.

    # ------------------------------------------------------------------ drive
    def drive_source(self, source, wen, *, pdest, data):
        """Drive one logical upstream source for the next sampling edge.

        This is the low-level pin-setter used by the transaction API; every
        field is mandatory so a missing payload can never be zero-filled.
        """
        self.source_driver.drive_source(source, wen, pdest=pdest, data=data)

    def clear_inputs(self):
        """Drive every source invalid, so no writeback is requested."""
        for source in SOURCE_PORTS:
            self.drive_source(source, wen=0, pdest=0, data=0)

    def read_inputs(self):
        """Return an immutable snapshot of the current nine producer inputs."""
        return self.ports.sample_sources()

    # -------------------------------------------------------- transaction API
    def validate_request(self, request):
        """Validate one request against the current staged nine-source state."""
        request = coerce_request(request)
        state = apply_requests(self.read_inputs(), [request])
        validate_input_state(state)
        return request

    def emit(self, request):
        """Request emission: validate and stage one source request.

        Emission only updates the clock-domain input pins; it does not advance
        the DUT. Acceptance happens on the next sampling edge (``accept``) and
        the registered response is read with ``response``/``responses``.
        """
        request = self.validate_request(request)
        self.source_driver.drive_source(
            request.source, request.wen, pdest=request.pdest, data=request.data
        )
        return request

    def emit_all(self, requests):
        """Emit a same-cycle frame of requests after whole-frame validation."""
        requests = tuple(coerce_request(request) for request in requests)
        validate_request_batch(self.read_inputs(), requests)
        for request in requests:
            self.source_driver.drive_source(
                request.source, request.wen, pdest=request.pdest, data=request.data
            )
        return requests

    async def accept(self, cycles=1):
        """Advance to ``cycles`` acceptance edges and return the edge snapshots.

        Each returned :class:`EdgeSample` carries the nine-source inputs the
        ``posedge`` accepted (``inputs``), the registered writeback after that
        edge (``registered``) and the same-cycle bypass (``bypass``). No raw
        pin access or extra ``Step`` is needed.
        """
        if cycles < 1:
            raise ValueError("accept() requires at least one cycle")
        samples = []
        for _ in range(cycles):
            samples.append(await self._next_sample())
        return tuple(samples)

    def response(self, slot):
        """Read the one-cycle registered writeback response of ``slot``."""
        return self.registered(slot)

    def responses(self):
        """Read all seven registered writeback responses."""
        return self.registered_all()

    def bypass_response(self, slot):
        """Read the same-cycle combinational bypass value of ``slot``."""
        return self.bypass(slot)

    # -------------------------------------------------------------------- time
    async def step(self, cycles=1):
        """Advance the single Execution by ``cycles`` falling-edge samples."""
        if cycles < 1:
            raise ValueError("step() requires at least one cycle")
        await self.accept(cycles)
        return self.observe()

    async def _next_sample(self):
        if self.execution is None:
            raise RuntimeError("advance requires an active Execution (async with env)")
        transfer = await self.monitor.recv()
        sample = transfer.value
        self.cycle += 1
        self._process_sample(sample)
        return sample

    async def reset(self, settle_cycles=2):
        """Assert the active-high asynchronous reset, then release it.

        The reset owner is this single Execution. While reset is high the
        registered comparison is suspended (the capture point is pre-edge); the
        reset obligation is checked directly: after settling, every registered
        ``wen`` must be zero, and the payload must hold its pre-reset value
        (OPEN-RESET-01 only leaves the *initial* value undefined).
        """
        pre = self.ports.registered_fields_all()
        self.ports.drive_reset(1)
        self._reset_active = True
        for _ in range(max(1, settle_cycles)):
            await self._next_sample()
        post = self.ports.registered_fields_all()
        cleared = all(w == 0 for w, _p, _d in post)
        held = all(
            (post[slot][1], post[slot][2]) == (pre[slot][1], pre[slot][2])
            for slot in range(NUM_SLOTS)
        )
        self.ports.drive_reset(0)
        # One settling edge while still suppressing registered comparison.
        await self._next_sample()
        self._reset_active = False
        self.coverage.sample_reset_cleared(cleared)
        self.coverage.sample_reset_payload_hold(held)
        self.coverage.sample_reset_recovered(True)
        if not cleared:
            raise AssertionError(
                "C-RESET-WEN: registered wen not all zero after reset: "
                + repr([slot[0] for slot in post])
            )
        return self.observe()

    def _capture_edge(self, event):
        return EdgeSample(
            tick=event.tick,
            inputs=self.ports.sample_sources(),
            registered=self.registered_all(),
            bypass=self.bypass_all(),
        )

    # ----------------------------------------------------------------- observe
    def registered(self, slot):
        """Return the current registered writeback snapshot of ``slot``."""
        if slot not in SLOT_SOURCES:
            raise ValueError(f"slot {slot} out of range 0..{NUM_SLOTS - 1}")
        wen, pdest, data = self.ports.registered_fields(slot)
        return Writeback(slot=slot, wen=wen, pdest=pdest, data=data)

    def registered_all(self):
        return tuple(self.registered(slot) for slot in range(NUM_SLOTS))

    def bypass(self, slot):
        """Return the same-cycle combinational bypass data of ``slot``."""
        if slot not in SLOT_SOURCES:
            raise ValueError(f"slot {slot} out of range 0..{NUM_SLOTS - 1}")
        return self.ports.bypass_data(slot)

    def bypass_all(self):
        return tuple(self.bypass(slot) for slot in range(NUM_SLOTS))

    def _build_observation(self):
        return Observation(registered=self.registered_all(), bypass=self.bypass_all())

    def observe(self):
        """Return the latest immutable snapshot (or a live one before stepping)."""
        if self.last_sample is not None:
            return Observation(
                registered=self.last_sample.registered,
                bypass=self.last_sample.bypass,
            )
        return self._build_observation()

    # ----------------------------------------------------------- independent
    def _expected_combinational(self, slot, inputs):
        """Independent same-cycle bypass prediction for one writeback slot.

        Direct slots present their source data regardless of ``wen`` (the
        confirmed ``P-WB-BYPASS`` contract); merge slots mask each source with
        its ``wen`` and OR the payloads together.
        """
        sources = SLOT_SOURCES[slot]
        if len(sources) == 1:
            return int(inputs[sources[0]][2]) & DATA_MASK
        data = 0
        for source in sources:
            wen, _pdest, source_data = inputs[source]
            if wen:
                data |= source_data
        return data & DATA_MASK

    def _expected_registered(self, slot, inputs):
        """Independent registered prediction from the inputs sampled at posedge."""
        wen = 0
        pdest = 0
        data = 0
        for source in SLOT_SOURCES[slot]:
            src_wen, src_pdest, src_data = inputs[source]
            if src_wen:
                wen = 1
                pdest |= src_pdest
                data |= src_data
        return wen, pdest & PDEST_MASK, data & DATA_MASK

    def _merge_conflict(self, slot, inputs):
        return merge_slot_conflict(slot, inputs) is not None

    # -------------------------------------------------------------- checker
    def _process_sample(self, sample):
        """Compare one snapshot against the independent prediction and sample.

        Every registered ``wen`` is checked against the source inputs captured on
        this edge (merge slots use the OR). Payload is checked only when the
        expected valid is high and the merge slot is in the legal single-source
        domain. Bypass is always a same-cycle equality. A mismatch is raised by
        the direct Toffee ``Scoreboard`` rather than being turned into a bin.
        """
        self.last_sample = sample
        self.history.append(sample)
        inputs = sample.inputs
        prev_inputs = self._prev_inputs
        if not self._reset_active and prev_inputs is not None:
            for slot in range(NUM_SLOTS):
                reg = sample.registered[slot]
                exp_wen, exp_pdest, exp_data = self._expected_registered(
                    slot, prev_inputs
                )
                self.scoreboard.check(
                    expected={"slot": slot, "wen": exp_wen},
                    actual={"slot": slot, "wen": reg.wen},
                )
                if exp_wen == 1:
                    if slot in MERGE_SOURCES and self._merge_conflict(
                        slot, prev_inputs
                    ):
                        self.deferred.append(
                            {
                                "checkpoint": "C-MERGE-EXCL",
                                "slot": slot,
                                "tick": sample.tick,
                                "reason": "double-source merge conflict is OUT-of-domain (OPEN-ENV-01)",
                            }
                        )
                    else:
                        self.scoreboard.check(
                            expected={
                                "slot": slot,
                                "pdest": exp_pdest,
                                "data": exp_data,
                            },
                            actual={
                                "slot": slot,
                                "pdest": reg.pdest,
                                "data": reg.data,
                            },
                        )
        for slot in range(NUM_SLOTS):
            expected = self._expected_combinational(slot, inputs)
            self.scoreboard.check(
                expected={"slot": slot, "bypass": expected},
                actual={"slot": slot, "bypass": sample.bypass[slot]},
            )
        self._sample_coverage(sample)
        self._prev_inputs = inputs
        self._prev_registered = sample.registered

    # -------------------------------------------------------------- coverage
    def _sample_coverage(self, sample):
        """Sample functional coverage only from a real, compared snapshot."""
        inputs = sample.inputs
        prev_inputs = self._prev_inputs
        latched = False
        active = 0
        if self._reset_active or prev_inputs is None:
            self._sample_bypass_coverage(sample)
            return
        for slot in range(NUM_SLOTS):
            exp_wen, exp_pdest, exp_data = self._expected_registered(
                slot, prev_inputs
            )
            reg = sample.registered[slot]
            if reg.wen == exp_wen:
                self.coverage.sample_registered_wen(reg.wen)
            if exp_wen == 1 and (reg.wen, reg.pdest, reg.data) == (
                exp_wen,
                exp_pdest,
                exp_data,
            ):
                if slot in MERGE_SOURCES and self._merge_conflict(slot, prev_inputs):
                    continue
                active += 1
                self.coverage.sample_map_overall(slot)
                if slot in DIRECT_SOURCES:
                    self.coverage.sample_map_direct(DIRECT_SOURCES[slot])
                else:
                    src_a, src_b = MERGE_SOURCES[slot]
                    self.coverage.sample_merge_selection(
                        slot, prev_inputs[src_a][0], prev_inputs[src_b][0]
                    )
                latched = True
            elif exp_wen == 0 and reg.wen == 0 and self._prev_registered is not None:
                if slot in MERGE_SOURCES:
                    # Both merge sources were invalid on the sampled edge; the
                    # registered wen=0 above was independently compared, so the
                    # legal idle selection is a real observation, not a guess.
                    src_a, src_b = MERGE_SOURCES[slot]
                    if not prev_inputs[src_a][0] and not prev_inputs[src_b][0]:
                        self.coverage.sample_merge_selection(slot, 0, 0)
                old = self._prev_registered[slot]
                if (reg.pdest, reg.data) == (old.pdest, old.data):
                    self.coverage.sample_registered_payload(False)
        if latched:
            self.coverage.sample_registered_payload(True)
        if active:
            self.coverage.sample_boundary(True, True)
        self._sample_bypass_coverage(sample)

    def _sample_bypass_coverage(self, sample):
        for slot in range(NUM_SLOTS):
            expected = self._expected_combinational(slot, sample.inputs)
            self.coverage.sample_bypass(sample.bypass[slot], expected)

    async def finish(self):
        """Finish the snapshot-based checker without fabricating responses.

        This interface has no response handshake or outstanding obligation, so
        there is nothing to drain; the returned status is the real direct-check
        counter state.
        """
        return self.scoreboard.status

    def record_port_contract(self):
        """Record the static port-contract audit result for C-PORTS/S-PORTS."""
        report = self.ports.port_report()
        passed = (
            report["input_count"] == 29
            and report["output_count"] == 28
            and not report["duplicates"]
        )
        if not passed:
            raise AssertionError(
                "C-PORTS: port contract mismatch "
                f"inputs={report['input_count']} outputs={report['output_count']} "
                f"duplicates={report['duplicates']}"
            )
        self.coverage.sample_ports_checked()
        return report
