"""Port bundle wrapper and transaction environment for the PMP DUT.

The wrapper only maps the real generated Picker pins to Toffee Bundles.  It
keeps the specification widths separate from the widths reported by the
current binding so a truncated output never becomes an initialisation
precondition, and it rejects missing pins or pins with the wrong direction.

The environment owns one Execution over the DUT clock backend, one CSR write
driver, one rising-edge table monitor bound through a Scoreboard, and the
reset pin.  Expected tables are supplied by an independent model/answer; this
module never derives expected values from DUT outputs.

The public transaction API separates four events that are distinct on this
DUT (no ready, no response port): ``offer_write`` only offers the request;
``PMPWriteHandle.wait_accepted`` waits for the rising-edge input acceptance;
``PMPWriteHandle.wait_response`` returns the commit-edge ``PMPResponse`` with
the widths sampled in this run; and ``finish`` performs the end-of-test
transaction conservation check.  The minimal legal transaction is one
``PMPWrite`` with a 12-bit address and 64-bit data sampled on a rising edge;
unknown or missing request/expected fields are rejected at the boundary.
"""

import asyncio
from collections import deque
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from toffee import (
    AsyncSingleCycleDriver,
    Bundle,
    ClockCycles,
    CombStable,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
    as_xdata,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution

from suites.memblock.mmu.testbenches.pmp.env.ucagent.coverage_tracker import PMPCoverageTracker

PMP_TABLE_SIZE = 32

PMP_FIELDS = ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask")
PMA_FIELDS = (
    "cfg_c",
    "cfg_atomic",
    "cfg_a",
    "cfg_x",
    "cfg_w",
    "cfg_r",
    "addr",
    "mask",
)

# Specification widths from PMP/component_spec.md (not from the built package).
INPUT_SPEC_WIDTHS = {
    "clock": 1,
    "reset": 1,
    "csr_valid": 1,
    "csr_addr": 12,
    "csr_data": 64,
}

INPUT_PORT_MAP = {
    "clock": "clock",
    "reset": "reset",
    "csr_valid": "io_distributeCsr_w_valid",
    "csr_addr": "io_distributeCsr_w_bits_addr",
    "csr_data": "io_distributeCsr_w_bits_data",
}


def _output_field_width(field):
    if field in ("cfg_l", "cfg_x", "cfg_w", "cfg_r", "cfg_c", "cfg_atomic"):
        return 1
    if field == "cfg_a":
        return 2
    if field == "addr":
        return 46
    if field == "mask":
        return 48
    raise KeyError(f"unknown PMP/PMA output field: {field}")


def output_port_map():
    """Return the full mapping of observable fields to generated pin names."""
    mapping = {}
    for index in range(PMP_TABLE_SIZE):
        for field in PMP_FIELDS:
            mapping[f"pmp_{index}_{field}"] = f"io_pmp_{index}_{field}"
        for field in PMA_FIELDS:
            mapping[f"pma_{index}_{field}"] = f"io_pma_{index}_{field}"
    return mapping


OUTPUT_PORT_MAP = output_port_map()

SPEC_OUTPUT_WIDTHS = {
    **{
        f"pmp_{index}_{field}": _output_field_width(field)
        for index in range(PMP_TABLE_SIZE)
        for field in PMP_FIELDS
    },
    **{
        f"pma_{index}_{field}": _output_field_width(field)
        for index in range(PMP_TABLE_SIZE)
        for field in PMA_FIELDS
    },
}


def _checked_signal(dut, port_name, expected_direction):
    if not hasattr(dut, port_name):
        raise AttributeError(f"PMP DUT is missing required port {port_name!r}")
    signal = as_xdata(getattr(dut, port_name))
    xdata_cls = type(signal)
    actual_direction = signal.mIOType
    if expected_direction == "in" and actual_direction != xdata_cls.In:
        raise ValueError(
            f"port {port_name!r} must be an input, got direction {actual_direction!r}"
        )
    if expected_direction == "out" and actual_direction != xdata_cls.Out:
        raise ValueError(
            f"port {port_name!r} must be an output, got direction {actual_direction!r}"
        )
    return signal


class PMPPortBundle:
    """Own input and output Bundles for one real PMP DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        for port_name in INPUT_PORT_MAP.values():
            _checked_signal(dut, port_name, "in")
        for port_name in OUTPUT_PORT_MAP.values():
            _checked_signal(dut, port_name, "out")
        self.inputs = Bundle.bind(dut, INPUT_PORT_MAP)
        self.outputs = Bundle.bind(dut, OUTPUT_PORT_MAP)
        self._input_owner = None

    def claim_inputs(self, owner):
        """Record the single owner allowed to drive the PMP input channel."""
        if self._input_owner is not None and self._input_owner != owner:
            raise RuntimeError(
                f"PMP inputs already owned by {self._input_owner!r}, "
                f"refusing second owner {owner!r}"
            )
        self._input_owner = owner
        return self.inputs

    def release_inputs(self, owner):
        if self._input_owner == owner:
            self._input_owner = None

    def sample_outputs(self):
        """Return one immutable snapshot of every observable PMP/PMA field."""
        return self.outputs.sample()

    def output_widths(self):
        """Return the currently readable width of every observable output."""
        snapshot = self.sample_outputs()
        return {name: snapshot[name].width for name in OUTPUT_PORT_MAP}

    def width_differences(self):
        """Report fields whose readable width differs from the specification."""
        actual = self.output_widths()
        return {
            name: (SPEC_OUTPUT_WIDTHS[name], width)
            for name, width in actual.items()
            if width != SPEC_OUTPUT_WIDTHS[name]
        }


def bind_pmp_ports(dut):
    """Bind one real DUT using the registered PMP port maps."""
    return PMPPortBundle(dut)


@dataclass(frozen=True)
class PMPWrite:
    """One valid CSR write sampled on a rising clock edge.

    This is the minimal legal transaction of the PMP CSR interface: a 12-bit
    address and a 64-bit data word sampled at rising edge n with ``valid=1``;
    the commit or discard happens at edge n+1.  The DUT has no ready,
    response, error or readback port, so acceptance and response are observed
    separately by the environment.
    """

    FIELDS = ("addr", "data")

    addr: int
    data: int

    def __post_init__(self):
        if type(self.addr) is not int or not 0 <= self.addr < (1 << 12):
            raise ValueError(f"CSR address must be a 12-bit integer, got {self.addr!r}")
        if type(self.data) is not int or not 0 <= self.data < (1 << 64):
            raise ValueError(f"CSR data must be a 64-bit integer, got {self.data!r}")

    @classmethod
    def from_mapping(cls, fields):
        """Build a request from an exact field mapping, rejecting unknown/missing keys."""
        if not isinstance(fields, Mapping):
            raise TypeError(f"write request fields must be a mapping, got {type(fields)!r}")
        keys = set(fields)
        required = set(cls.FIELDS)
        missing = sorted(required - keys)
        if missing:
            raise KeyError(f"write request is missing fields: {missing}")
        extra = sorted(keys - required, key=repr)
        if extra:
            raise KeyError(f"write request has unknown fields: {extra}")
        return cls(addr=fields["addr"], data=fields["data"])

    def to_mapping(self):
        return {"addr": self.addr, "data": self.data}


class PMPTableState:
    """Immutable readable values and widths of every observable table field."""

    __slots__ = ("values", "widths")

    def __init__(self, values, widths):
        self.values = MappingProxyType(dict(values))
        self.widths = MappingProxyType(dict(widths))

    def __getitem__(self, name):
        return self.values[name]

    def __eq__(self, other):
        return (
            isinstance(other, PMPTableState)
            and self.values == other.values
            and self.widths == other.widths
        )

    def as_dict(self):
        return dict(self.values)


def capture_table_state(bundle_snapshot):
    """Capture all fields from one immutable Bundle snapshot.

    X/Z values raise through ``as_int(strict=True)`` instead of becoming zero.
    """
    values = {}
    widths = {}
    for name in OUTPUT_PORT_MAP:
        word = bundle_snapshot[name]
        widths[name] = word.width
        values[name] = word.as_int()
    return PMPTableState(values, widths)


def normalize_expected(expected):
    """Validate a complete expected table keyed by observable field names."""
    if isinstance(expected, PMPTableState):
        expected = expected.values
    if not isinstance(expected, Mapping):
        raise TypeError(f"expected table must be a mapping, got {type(expected)!r}")
    expected_keys = set(expected)
    required_keys = set(OUTPUT_PORT_MAP)
    missing = sorted(required_keys - expected_keys)
    if missing:
        raise KeyError(f"expected table is missing {len(missing)} fields: {missing[:8]}")
    extra = sorted(expected_keys - required_keys)
    if extra:
        raise KeyError(f"expected table has unknown fields: {extra[:8]}")
    normalized = {}
    for name in OUTPUT_PORT_MAP:
        width = SPEC_OUTPUT_WIDTHS[name]
        value = expected[name]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(
                f"expected {name} must be an unsigned {width}-bit integer, "
                f"got {value!r}"
            )
        normalized[name] = value
    return normalized


def visible_table(expected, actual_state):
    """Project expected/actual onto the bits currently readable on this binding.

    Truncated fields are returned separately so the transaction comparison can
    proceed on visible bits while the width failure remains explicit.
    """
    if not isinstance(actual_state, PMPTableState):
        raise TypeError(f"actual table must be PMPTableState, got {type(actual_state)!r}")
    exp = normalize_expected(expected)
    expected_visible = {}
    actual_visible = {}
    truncated = {}
    widened = {}
    for name in OUTPUT_PORT_MAP:
        spec_width = SPEC_OUTPUT_WIDTHS[name]
        if name not in actual_state.widths or name not in actual_state.values:
            raise KeyError(f"actual table is missing field {name!r}")
        actual_width = actual_state.widths[name]
        if actual_width <= 0:
            truncated[name] = (spec_width, actual_width)
            expected_visible[name] = 0
            actual_visible[name] = 0
            continue
        width = min(spec_width, actual_width)
        mask = (1 << width) - 1
        expected_visible[name] = exp[name] & mask
        actual_visible[name] = actual_state.values[name] & mask
        if actual_width < spec_width:
            truncated[name] = (spec_width, actual_width)
        elif actual_width > spec_width:
            widened[name] = (spec_width, actual_width)
    return expected_visible, actual_visible, truncated, widened


def compare_table_states(expected, actual_state, marker="pmp_table"):
    """Compare one full table snapshot using Toffee Scoreboard semantics."""
    expected_visible, actual_visible, truncated, widened = visible_table(
        expected, actual_state
    )
    Scoreboard(marker).check(expected=expected_visible, actual=actual_visible)
    return truncated, widened


@dataclass(frozen=True)
class PMPAccepted:
    """Acceptance record for one offered CSR write.

    Acceptance means the DUT sampled the stable valid write payload on a
    rising clock edge.  It is distinct from offering the request and from the
    commit-edge table response.
    """

    request: PMPWrite
    addr: int
    data: int
    tick: int | None = None


@dataclass(frozen=True)
class PMPResponse:
    """Immutable commit-edge table response with this run's sampled widths.

    ``widths`` records the readable width of every field in this sampling.
    Independent expectations stay at specification precision and are validated
    by ``normalize_expected``/``visible_table`` when compared.
    """

    request: PMPWrite
    state: PMPTableState

    @property
    def values(self):
        return self.state.values

    @property
    def widths(self):
        return self.state.widths

    def as_dict(self):
        return self.state.as_dict()

    def value(self, name):
        return self.state.values[name]

    def width(self, name):
        return self.state.widths[name]

    def width_differences(self):
        """Report sampled widths that differ from the specification widths."""
        return {
            name: (SPEC_OUTPUT_WIDTHS[name], self.state.widths[name])
            for name in OUTPUT_PORT_MAP
            if self.state.widths[name] != SPEC_OUTPUT_WIDTHS[name]
        }


class PMPWriteHandle:
    """Lifecycle handle separating offer, acceptance, response and finish.

    ``PMPEnv.offer_write`` returns this handle immediately after the request is
    offered to the driver queue.  ``wait_accepted`` resolves when the DUT
    accepts the write on its sampling edge; ``wait_response`` resolves at the
    commit edge with a ``PMPResponse``; ``PMPEnv.finish`` is the separate
    end-of-test transaction conservation check.
    """

    def __init__(self, request, accepted_future):
        self.request = request
        self._accepted_future = accepted_future
        self._transfer = None
        self._accepted = None

    @property
    def accepted(self):
        """Awaitable resolved with ``PMPAccepted`` once the input is accepted."""
        return self._accepted_future

    @property
    def transfer(self):
        """The Toffee response transfer resolved at the commit edge."""
        return self._transfer

    def bind_transfer(self, transfer):
        self._transfer = transfer

    def is_accepted(self):
        return self._accepted_future.done() and not self._accepted_future.cancelled()

    def mark_accepted(self, accepted):
        self._accepted = accepted
        if not self._accepted_future.done():
            self._accepted_future.set_result(accepted)

    def fail_accepted(self, error):
        if not self._accepted_future.done():
            self._accepted_future.set_exception(error)

    async def wait_accepted(self):
        """Wait only for input acceptance, never for the table response."""
        if self._accepted is not None:
            return self._accepted
        return await self._accepted_future

    async def wait_response(self):
        """Wait for the commit-edge response snapshot."""
        if self._transfer is None:
            raise RuntimeError("write handle has no bound response transfer")
        state = await self._transfer
        if isinstance(state, PMPResponse):
            return state
        if not isinstance(state, PMPTableState):
            raise TypeError(f"unexpected response state type: {type(state)!r}")
        return PMPResponse(self.request, state)


class PMPEnv:
    """Transaction environment for one real PMP DUT instance."""

    def __init__(
        self,
        dut,
        *,
        coverage=None,
        ut_check=None,
        capacity=1024,
        coverage_sampling=True,
    ):
        self.dut = dut
        self.ports = bind_pmp_ports(dut)
        self.coverage = coverage
        self._check = ut_check
        self._capacity = capacity
        self.backend = None
        self.execution = None
        self.driver = None
        self.monitor = None
        self.scoreboard = None
        self.csr_bus = None
        self._exec_cm = None
        self._started = False
        self._sample_callback = None
        self._pending_acceptances = deque()
        self._accepted_count = 0
        self.last_truncated = {}
        self.last_widened = {}
        self.output_widths = dict(self.ports.output_widths())
        self._reset_level = 0
        self._last_wait_falling = False
        self._tracker = None
        if coverage is not None and coverage_sampling:
            groups = coverage.as_dict() if hasattr(coverage, "as_dict") else coverage
            self._tracker = PMPCoverageTracker(groups)

    def set_sample_callback(self, callback):
        """Install one synchronous observer called with every monitor snapshot."""
        self._sample_callback = callback

    @staticmethod
    def _encode_write(request):
        return {"valid": 1, "addr": request.addr, "data": request.data}

    def _record_acceptance(self, event, snapshot=None):
        """Pair one rising-edge valid input sample with the oldest offer."""
        if snapshot is None:
            snapshot = self.csr_bus.sample()
        valid = snapshot["valid"].as_int()
        if valid == 0:
            return
        if valid != 1:
            raise ValueError(f"CSR valid must be 0 or 1, sampled {valid!r}")
        addr = snapshot["addr"].as_int()
        data = snapshot["data"].as_int()
        if not self._pending_acceptances:
            raise RuntimeError(
                f"DUT accepted CSR write addr=0x{addr:03X} data=0x{data:016X} "
                "without an offered PMPWriteHandle"
            )
        handle = self._pending_acceptances.popleft()
        if (addr, data) != (handle.request.addr, handle.request.data):
            error = AssertionError(
                f"accepted CSR payload addr=0x{addr:03X} data=0x{data:016X} "
                f"differs from offered {handle.request}"
            )
            handle.fail_accepted(error)
            raise error
        tick = getattr(event, "tick", None)
        handle.mark_accepted(PMPAccepted(handle.request, addr, data, tick))
        self._accepted_count += 1

    def _capture_outputs(self, event):
        bus = None
        if event is not None:
            self._last_wait_falling = False
            bus = self.csr_bus.sample()
            self._record_acceptance(event, bus)
        state = capture_table_state(self.ports.sample_outputs())
        if self._tracker is not None and event is not None:
            self._tracker.on_rising_edge(bus, state, self._reset_level)
        if self._sample_callback is not None:
            self._sample_callback(state)
        return state

    async def start(self):
        """Create and enter the single Execution that advances the clock."""
        if self._started:
            raise RuntimeError("PMPEnv is already started")
        self.ports.claim_inputs("PMPEnv.csr_driver")
        self.dut.reset.Set(0)
        self._reset_level = 0
        self.csr_bus = Bundle(
            valid=self.dut.io_distributeCsr_w_valid,
            addr=self.dut.io_distributeCsr_w_bits_addr,
            data=self.dut.io_distributeCsr_w_bits_data,
        )
        for pin in self.csr_bus.values():
            pin.AsImmWrite()
        self.dut.reset.AsImmWrite()
        self.driver = AsyncSingleCycleDriver(
            self.dut.clock,
            self.csr_bus,
            idle={"valid": 0, "addr": 0, "data": 0},
            encoder=self._encode_write,
            name="pmp_csr_write",
            capacity=16,
        )
        self.monitor = SamplingMonitor(
            RisingEdge(self.dut.clock),
            capture=self._capture_outputs,
            capacity=self._capacity,
        )
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        try:
            self._exec_cm = ucagent_execution(self.backend, drivers=[self.driver])
            self.execution = await self._exec_cm.__aenter__()
            self.scoreboard = Scoreboard(
                "pmp_table", compare=lambda expected, actual: None
            ).bind(
                self.execution,
                driver=self.driver,
                monitor=self.monitor,
                clock=self.dut.clock,
                response_timeout_cycles=16,
                latency_cycles=1,
                sampled=True,
            )
            self._started = True
        except Exception:
            await self._teardown_resources()
            raise
        return self

    async def _teardown_resources(self):
        if self._exec_cm is not None:
            try:
                await self._exec_cm.__aexit__(None, None, None)
            finally:
                self._exec_cm = None
                self.execution = None
        if self.backend is not None:
            try:
                self.backend.close()
            finally:
                self.backend = None
        self.ports.release_inputs("PMPEnv.csr_driver")

    async def close(self):
        if not self._started:
            return
        self._started = False
        self.driver = None
        self.monitor = None
        self.scoreboard = None
        await self._teardown_resources()

    def sample_state(self):
        """Read one immutable snapshot of all table fields now."""
        return self._capture_outputs(None)

    def check_widths(self, marker="M-WIDTH"):
        """Compare this binding's readable widths with the specification."""
        actual = {name: self.sample_state().widths[name] for name in OUTPUT_PORT_MAP}
        expected = dict(SPEC_OUTPUT_WIDTHS)
        if self._check is not None:
            self._check(marker, expected=expected, actual=actual)
        else:
            Scoreboard(marker).check(expected=expected, actual=actual)
        return actual

    def compare(self, expected, actual_state=None, marker="pmp_table"):
        """Compare without recording a matrix comparison (useful for selftests)."""
        if actual_state is None:
            actual_state = self.sample_state()
        truncated, widened = compare_table_states(
            expected, actual_state, marker=marker
        )
        self.last_truncated = truncated
        self.last_widened = widened
        return actual_state

    def check_table(self, marker, expected, actual_state=None):
        """Compare one full table snapshot against the independent expectation."""
        if actual_state is None:
            actual_state = self.sample_state()
        expected_visible, actual_visible, truncated, widened = visible_table(
            expected, actual_state
        )
        self.last_truncated = truncated
        self.last_widened = widened
        if self._check is not None:
            self._check(marker, expected=expected_visible, actual=actual_visible)
        else:
            Scoreboard(marker).check(expected=expected_visible, actual=actual_visible)
        return actual_state

    def offer_request(self, request):
        """Offer one validated request and return its handle immediately."""
        if not self._started:
            raise RuntimeError("PMPEnv is not started")
        if not isinstance(request, PMPWrite):
            raise TypeError(f"request must be PMPWrite, got {type(request)!r}")
        loop = asyncio.get_running_loop()
        accepted_future = loop.create_future()
        handle = PMPWriteHandle(request, accepted_future)
        self._pending_acceptances.append(handle)
        try:
            transfer = self.scoreboard.submit(request, expected=request)
        except Exception:
            self._pending_acceptances.remove(handle)
            raise
        handle.bind_transfer(transfer)
        return handle

    def offer_write(self, addr, data):
        """Offer one CSR write; returns before acceptance and before response."""
        return self.offer_request(PMPWrite(addr=addr, data=data))

    def offer_fields(self, fields):
        """Offer one write built from an exact mapping (unknown/missing rejected)."""
        return self.offer_request(PMPWrite.from_mapping(fields))

    def submit_write(self, addr, data):
        """Queue one CSR write; returns its request and response transfer."""
        handle = self.offer_write(addr, data)
        return handle.request, handle.transfer

    async def write(self, addr, data, *, expected, marker):
        """Offer one write, wait for acceptance and response, then compare."""
        handle = self.offer_write(addr, data)
        await handle.wait_accepted()
        response = await handle.wait_response()
        self.check_table(marker, expected, response.state)
        return response

    async def write_fields(self, fields, *, expected, marker):
        """Offer a mapping request, wait for acceptance and response, then compare."""
        handle = self.offer_fields(fields)
        await handle.wait_accepted()
        response = await handle.wait_response()
        self.check_table(marker, expected, response.state)
        return response

    def check_response(self, response, expected, marker="pmp_table"):
        """Compare one PMPResponse against an independent specification table."""
        if not isinstance(response, PMPResponse):
            raise TypeError(f"response must be PMPResponse, got {type(response)!r}")
        self.check_table(marker, expected, response.state)
        return response

    async def finish(self, timeout_cycles=32, observe_cycles=2):
        """Verify transaction conservation after all queued writes."""
        if not self._started:
            raise RuntimeError("PMPEnv is not started")
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise ValueError(
                f"timeout_cycles must be a non-negative integer, got {timeout_cycles!r}"
            )
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(
                f"observe_cycles must be a non-negative integer, got {observe_cycles!r}"
            )
        return await self.scoreboard.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )

    @property
    def accepted_count(self):
        """Number of offered writes accepted on a rising clock edge so far."""
        return self._accepted_count

    async def wait_rising(self, cycles=1):
        if type(cycles) is not int or cycles < 0:
            raise ValueError(f"cycles must be a non-negative integer, got {cycles!r}")
        await ClockCycles(self.dut.clock, cycles)

    async def wait_falling(self):
        await FallingEdge(self.dut.clock)
        self._last_wait_falling = True

    async def settle_async(self):
        """Evaluate asynchronous pin changes without advancing the clock."""
        await CombStable()

    async def set_reset(self, level, *, settle=True):
        """Drive the asynchronous reset pin; optionally settle before the edge."""
        if not isinstance(level, (int, bool)) or int(level) not in (0, 1):
            raise ValueError(f"reset level must be 0 or 1, got {level!r}")
        previous = self._reset_level
        new_level = int(bool(level))
        self.dut.reset.Set(new_level)
        self._reset_level = new_level
        if settle:
            await self.settle_async()
        state = self.sample_state()
        if self._tracker is not None and new_level != previous:
            if new_level == 1:
                wait_falling = self._last_wait_falling
                self._last_wait_falling = False
                self._tracker.on_reset_asserted(
                    state, wait_falling=wait_falling
                )
            else:
                self._tracker.on_reset_released()
        return state

    async def reset_values(self, *, cycles=2):
        """Assert reset asynchronously, hold across edges, then release."""
        if type(cycles) is not int or cycles < 0:
            raise ValueError(f"cycles must be a non-negative integer, got {cycles!r}")
        await self.set_reset(1)
        if cycles:
            await ClockCycles(self.dut.clock, cycles)
        return await self.set_reset(0)
