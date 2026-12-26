"""Port Bundle wrapper for the BitmapCache DUT.

Every exported BitmapCache port is bound once, grouped by channel, and tagged
with the specification direction and width from
``docs/spec/design/BitmapCache.md`` and ``BitmapCache/component_spec.md``
Appendix A.  Construction verifies that the port exists, that the live Picker
``XData`` direction matches the specification, and that no port is bound or
driven twice.  Missing ports, direction mismatches and drive conflicts raise
``PortBindingError`` instead of being filled with zeros.

Specification widths are validated by the independent port-width check
(``check_widths``), not frozen into the binding: outputs are bound as live
signals so a clipped implementation still binds and a restored full-width
implementation is observed through the same path without re-initialization.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from toffee import (
    Bundle,
    CombStable,
    DriveStable,
    Execution,
    Field,
    RisingEdge,
    Scoreboard,
    XCommClockBackend,
)

__all__ = [
    "PORT_TABLE",
    "INPUT_PORTS",
    "OUTPUT_PORTS",
    "CHANNELS",
    "SPEC_REPLY_WIDTHS",
    "PortBindingError",
    "MissingPortError",
    "DirectionMismatchError",
    "OwnershipError",
    "TransactionFieldError",
    "ReplyWidthError",
    "BitmapCachePorts",
    "QueryRequest",
    "FillRequest",
    "ExpectedReply",
    "Acceptance",
    "Reply",
    "OutputSnapshot",
    "BitmapCacheEnv",
]


class PortBindingError(RuntimeError):
    """Raised when a port is missing, misdirected or multiply driven."""


class MissingPortError(PortBindingError):
    """Raised when a declared port is absent from the real DUT."""


class DirectionMismatchError(PortBindingError):
    """Raised when the live DUT pin direction differs from the specification."""


class OwnershipError(PortBindingError):
    """Raised when an input port is claimed by more than one driver."""


class TransactionFieldError(ValueError):
    """Raised when a transaction carries unknown or missing fields."""


class ReplyWidthError(ValueError):
    """Raised when the sampled reply width differs from specification precision."""


SPEC_REPLY_WIDTHS = {"hit": 1, "cfs": 8, "order": 8}


def _require_int(name, value, width, *, context):
    """Validate an integer field against an unsigned bit width."""
    if type(value) is not int:
        raise TypeError(
            f"{context} field {name!r} expects int, got {type(value).__name__}"
        )
    if not 0 <= value < (1 << width):
        raise ValueError(
            f"{context} field {name!r} value {value!r} outside {width}-bit range"
        )
    return value


def _require_cycles(name, value, *, minimum=0):
    """Validate a non-negative (or bounded) integer cycle budget."""
    if type(value) is not int:
        raise TypeError(f"{name} expects int, got {type(value).__name__}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value!r}")
    return value


def _require_flag(name, value, *, context):
    """Validate a 0/1 flag, accepting bool and int encodings."""
    if type(value) is bool:
        return int(value)
    if type(value) is int and value in (0, 1):
        return value
    raise TypeError(f"{context} field {name!r} expects 0/1 or bool, got {value!r}")


def _require_fields(fields, required, context):
    """Reject unknown and missing transaction fields instead of defaulting."""
    if not isinstance(fields, Mapping):
        raise TransactionFieldError(
            f"{context} fields must be a mapping, got {type(fields).__name__}"
        )
    keys = set(fields)
    required_set = set(required)
    unknown = sorted(keys - required_set)
    if unknown:
        raise TransactionFieldError(f"{context} has unknown field(s): {unknown}")
    missing = sorted(required_set - keys)
    if missing:
        raise TransactionFieldError(f"{context} missing required field(s): {missing}")
    return fields


@dataclass(frozen=True)
class QueryRequest:
    """Query intent presented on io_req_*; acceptance is a separate event."""

    order: int
    tag: int

    def __post_init__(self):
        _require_int("order", self.order, 8, context="query")
        _require_int("tag", self.tag, 36, context="query")

    @classmethod
    def from_fields(cls, fields):
        """Build from a mapping, rejecting unknown and missing fields."""
        fields = _require_fields(fields, ("order", "tag"), "query")
        return cls(order=fields["order"], tag=fields["tag"])


@dataclass(frozen=True)
class FillRequest:
    """Fill payload written on io_refill_* at a rising edge with valid high."""

    tag: int
    data: int

    def __post_init__(self):
        _require_int("tag", self.tag, 36, context="fill")
        _require_int("data", self.data, 64, context="fill")

    @classmethod
    def from_fields(cls, fields):
        """Build from a mapping, rejecting unknown and missing fields."""
        fields = _require_fields(fields, ("tag", "data"), "fill")
        return cls(tag=fields["tag"], data=fields["data"])


@dataclass(frozen=True)
class ExpectedReply:
    """Independent expected response kept at specification precision."""

    hit: int
    cfs: int
    order: int

    def __post_init__(self):
        _require_int("hit", self.hit, SPEC_REPLY_WIDTHS["hit"], context="expected reply")
        _require_int("cfs", self.cfs, SPEC_REPLY_WIDTHS["cfs"], context="expected reply")
        _require_int("order", self.order, SPEC_REPLY_WIDTHS["order"], context="expected reply")

    @property
    def values(self):
        """Return the comparable ``(hit, cfs, order)`` tuple."""
        return (self.hit, self.cfs, self.order)

    @property
    def spec_widths(self):
        """Return the specification-precision widths of the expected fields."""
        return dict(SPEC_REPLY_WIDTHS)


# (port, direction, spec_width, channel)
# Direction and width follow BitmapCache/component_spec.md Appendix A and the
# RTL top-level port declaration of BitmapCache.sv (67 ports).
PORT_TABLE = (
    # sys
    ("clock", "in", 1, "sys"),
    ("reset", "in", 1, "sys"),
    # invalidate
    ("io_sfence_valid", "in", 1, "invalidate"),
    ("io_csr_satp_changed", "in", 1, "invalidate"),
    ("io_csr_vsatp_changed", "in", 1, "invalidate"),
    ("io_csr_hgatp_changed", "in", 1, "invalidate"),
    ("io_csr_mbmc_BCLEAR", "in", 1, "invalidate"),
    ("io_csr_priv_virtChanged", "in", 1, "invalidate"),
    # query
    ("io_req_ready", "out", 1, "query"),
    ("io_req_valid", "in", 1, "query"),
    ("io_req_bits_order", "in", 8, "query"),
    ("io_req_bits_tag", "in", 36, "query"),
    # reply
    ("io_resp_ready", "in", 1, "reply"),
    ("io_resp_valid", "out", 1, "reply"),
    ("io_resp_bits_hit", "out", 1, "reply"),
    ("io_resp_bits_cfs_0", "out", 1, "reply"),
    ("io_resp_bits_cfs_1", "out", 1, "reply"),
    ("io_resp_bits_cfs_2", "out", 1, "reply"),
    ("io_resp_bits_cfs_3", "out", 1, "reply"),
    ("io_resp_bits_cfs_4", "out", 1, "reply"),
    ("io_resp_bits_cfs_5", "out", 1, "reply"),
    ("io_resp_bits_cfs_6", "out", 1, "reply"),
    ("io_resp_bits_cfs_7", "out", 1, "reply"),
    ("io_resp_bits_order", "out", 8, "reply"),
    # fill
    ("io_refill_valid", "in", 1, "fill"),
    ("io_refill_bits_tag", "in", 36, "fill"),
    ("io_refill_bits_data", "in", 64, "fill"),
    # bist
    ("boreChildrenBd_bore_array", "in", 6, "bist"),
    ("boreChildrenBd_bore_all", "in", 1, "bist"),
    ("boreChildrenBd_bore_req", "in", 1, "bist"),
    ("boreChildrenBd_bore_ack", "out", 1, "bist"),
    ("boreChildrenBd_bore_writeen", "in", 1, "bist"),
    ("boreChildrenBd_bore_be", "in", 2, "bist"),
    ("boreChildrenBd_bore_addr", "in", 6, "bist"),
    ("boreChildrenBd_bore_indata", "in", 90, "bist"),
    ("boreChildrenBd_bore_readen", "in", 1, "bist"),
    ("boreChildrenBd_bore_addr_rd", "in", 6, "bist"),
    ("boreChildrenBd_bore_outdata", "out", 90, "bist"),
    # dft: four SRAM slices, each with hold/bypass/bp_clken/aux_clk/aux_ckbp/
    # mcp_hold/cgen, plus the top-level cg_bore_cgen.
    ("sigFromSrams_bore_ram_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_ram_bypass", "in", 1, "dft"),
    ("sigFromSrams_bore_ram_bp_clken", "in", 1, "dft"),
    ("sigFromSrams_bore_ram_aux_clk", "in", 1, "dft"),
    ("sigFromSrams_bore_ram_aux_ckbp", "in", 1, "dft"),
    ("sigFromSrams_bore_ram_mcp_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_cgen", "in", 1, "dft"),
    ("sigFromSrams_bore_1_ram_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_1_ram_bypass", "in", 1, "dft"),
    ("sigFromSrams_bore_1_ram_bp_clken", "in", 1, "dft"),
    ("sigFromSrams_bore_1_ram_aux_clk", "in", 1, "dft"),
    ("sigFromSrams_bore_1_ram_aux_ckbp", "in", 1, "dft"),
    ("sigFromSrams_bore_1_ram_mcp_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_1_cgen", "in", 1, "dft"),
    ("sigFromSrams_bore_2_ram_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_2_ram_bypass", "in", 1, "dft"),
    ("sigFromSrams_bore_2_ram_bp_clken", "in", 1, "dft"),
    ("sigFromSrams_bore_2_ram_aux_clk", "in", 1, "dft"),
    ("sigFromSrams_bore_2_ram_aux_ckbp", "in", 1, "dft"),
    ("sigFromSrams_bore_2_ram_mcp_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_2_cgen", "in", 1, "dft"),
    ("sigFromSrams_bore_3_ram_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_3_ram_bypass", "in", 1, "dft"),
    ("sigFromSrams_bore_3_ram_bp_clken", "in", 1, "dft"),
    ("sigFromSrams_bore_3_ram_aux_clk", "in", 1, "dft"),
    ("sigFromSrams_bore_3_ram_aux_ckbp", "in", 1, "dft"),
    ("sigFromSrams_bore_3_ram_mcp_hold", "in", 1, "dft"),
    ("sigFromSrams_bore_3_cgen", "in", 1, "dft"),
    ("cg_bore_cgen", "in", 1, "dft"),
)

INPUT_PORTS = {port: width for port, direction, width, _ in PORT_TABLE if direction == "in"}
OUTPUT_PORTS = {port: width for port, direction, width, _ in PORT_TABLE if direction == "out"}

CHANNELS = {}
for _port, _direction, _width, _channel in PORT_TABLE:
    CHANNELS.setdefault(_channel, {"in": [], "out": []})[_direction].append(_port)


def _pin_direction(pin):
    """Return ``"in"``/``"out"``/``"bidir"`` from the live Picker XData."""
    is_in = getattr(pin, "IsInIO", None)
    is_out = getattr(pin, "IsOutIO", None)
    if callable(is_in) and callable(is_out):
        if is_in():
            return "in"
        if is_out():
            return "out"
        return "bidir"
    raise PortBindingError(
        f"cannot determine direction for {pin!r}: missing IsInIO/IsOutIO metadata"
    )


def _logical_width(raw_width):
    """Normalize Picker's scalar width encoding: 1-bit pins report 0."""
    return 1 if raw_width == 0 else raw_width


class BitmapCachePorts:
    """Bind BitmapCache inputs and outputs and enforce single-driver ownership.

    Attributes
    ----------
    inputs:
        ``Bundle`` of every input port keyed by its real port name.
    outputs:
        ``Bundle`` of every output port keyed by its real port name.  Bound as
        live signals so widths are read from the DUT, not frozen.
    """

    def __init__(self, dut):
        self.dut = dut
        names = [port for port, _, _, _ in PORT_TABLE]
        if len(names) != len(set(names)):
            raise PortBindingError("duplicate port declared in PORT_TABLE")
        self._pins = {}
        self._owners = {}
        self._check_live_ports()
        self.inputs = Bundle.bind(
            dut, {name: Field(name) for name in INPUT_PORTS}
        )
        self.outputs = Bundle(
            **{name: self._pins[name] for name in OUTPUT_PORTS}
        )

    def _check_live_ports(self):
        """Verify presence and direction of every declared port."""
        for port, direction, _width, _channel in PORT_TABLE:
            pin = getattr(self.dut, port, None)
            if pin is None:
                raise MissingPortError(f"declared BitmapCache port missing: {port!r}")
            actual = _pin_direction(pin)
            if actual != direction:
                raise DirectionMismatchError(
                    f"port {port!r} is {actual!r} on the DUT, expected {direction!r}"
                )
            self._pins[port] = pin

    # -- ownership ---------------------------------------------------------
    def claim_driver(self, owner, fields):
        """Claim input fields for one driver; duplicate claims raise."""
        for field in fields:
            if field not in INPUT_PORTS:
                raise OwnershipError(
                    f"cannot claim {field!r} for {owner!r}: not a declared input port"
                )
            previous = self._owners.get(field)
            if previous is not None and previous != owner:
                raise OwnershipError(
                    f"port {field!r} already claimed by {previous!r}, refused for {owner!r}"
                )
            self._owners[field] = owner

    def release_driver(self, owner):
        """Release every input field claimed by ``owner``."""
        for field in [k for k, v in self._owners.items() if v == owner]:
            del self._owners[field]

    def owner_of(self, field):
        """Return the current driver owner for an input field, or ``None``."""
        return self._owners.get(field)

    # -- driving / sampling ------------------------------------------------
    def drive(self, owner, values):
        """Drive a complete input mapping through one claimed owner."""
        unknown = set(values) - set(INPUT_PORTS)
        if unknown:
            raise MissingPortError(f"unknown input field(s): {sorted(unknown)}")
        self.claim_driver(owner, values)
        self.inputs.drive(values)

    def set_input(self, owner, field, value):
        """Drive a single input field through one claimed owner."""
        if field not in INPUT_PORTS:
            raise MissingPortError(f"unknown input field: {field!r}")
        self.claim_driver(owner, (field,))
        getattr(self.inputs, field).value = value

    def sample(self):
        """Return an immutable snapshot of every output port."""
        return self.outputs.sample()

    # -- independent port-width check -------------------------------------
    def check_widths(self):
        """Compare live port widths with the specification widths.

        Returns a report dict with ``expected``, ``actual`` and ``missing``
        entries.  Clipped ports are reported as missing bits, never treated as
        a changed specification.
        """
        snapshot = self.outputs.sample()
        actual = {}
        for port in OUTPUT_PORTS:
            actual[port] = _logical_width(snapshot[port].width)
        for port in INPUT_PORTS:
            pin = self._pins[port]
            raw_width = pin.W() if callable(getattr(pin, "W", None)) else pin.mWidth
            actual[port] = _logical_width(raw_width)
        expected = dict(INPUT_PORTS)
        expected.update(OUTPUT_PORTS)
        missing = [
            (port, expected[port], actual[port])
            for port in expected
            if actual[port] != expected[port]
        ]
        return {
            "expected": expected,
            "actual": actual,
            "missing": missing,
            "ok": not missing,
        }


FLUSH_INPUTS = (
    "io_sfence_valid",
    "io_csr_satp_changed",
    "io_csr_vsatp_changed",
    "io_csr_hgatp_changed",
    "io_csr_priv_virtChanged",
)


@dataclass(frozen=True)
class Reply:
    """Immutable response payload with the widths actually sampled."""

    hit: int
    cfs: int
    order: int
    tick: int
    hit_width: int = SPEC_REPLY_WIDTHS["hit"]
    cfs_width: int = SPEC_REPLY_WIDTHS["cfs"]
    order_width: int = SPEC_REPLY_WIDTHS["order"]

    @property
    def cfs_bits(self):
        """Return the eight byte-select bits ``(cfs_0, ..., cfs_7)``."""
        return tuple((self.cfs >> i) & 1 for i in range(8))

    @property
    def widths(self):
        """Return the sampled widths of the three reply fields."""
        return {
            "hit": self.hit_width,
            "cfs": self.cfs_width,
            "order": self.order_width,
        }

    @property
    def spec_widths(self):
        """Return the specification-precision widths of the reply fields."""
        return dict(SPEC_REPLY_WIDTHS)

    def width_matches_spec(self):
        """Return whether this sampled reply covers the full specification width."""
        return self.widths == self.spec_widths


@dataclass(frozen=True)
class OutputSnapshot:
    """Complete output snapshot captured at one main rising edge."""

    tick: int
    io_req_ready: int
    io_resp_valid: int
    io_resp_bits_hit: int
    io_resp_bits_cfs: int
    io_resp_bits_order: int
    bore_ack: int
    bore_outdata: int
    hit_width: int = SPEC_REPLY_WIDTHS["hit"]
    cfs_width: int = SPEC_REPLY_WIDTHS["cfs"]
    order_width: int = SPEC_REPLY_WIDTHS["order"]

    @property
    def request_ready(self) -> int:
        """Request-ready state sampled on this edge."""
        return self.io_req_ready

    @property
    def response_valid(self) -> int:
        """Response-valid state sampled on this edge."""
        return self.io_resp_valid

    @property
    def reply(self):
        """Return the response payload carried by this snapshot."""
        return Reply(
            hit=self.io_resp_bits_hit,
            cfs=self.io_resp_bits_cfs,
            order=self.io_resp_bits_order,
            tick=self.tick,
            hit_width=self.hit_width,
            cfs_width=self.cfs_width,
            order_width=self.order_width,
        )

    @property
    def reply_widths(self):
        """Return the sampled reply widths carried by this snapshot."""
        return {
            "hit": self.hit_width,
            "cfs": self.cfs_width,
            "order": self.order_width,
        }

    def as_dict(self):
        """Return the observable outputs keyed by their contract names."""
        return {
            "io_req_ready": self.io_req_ready,
            "io_resp_valid": self.io_resp_valid,
            "io_resp_bits_hit": self.io_resp_bits_hit,
            "io_resp_bits_cfs": self.io_resp_bits_cfs,
            "io_resp_bits_order": self.io_resp_bits_order,
            "bore_ack": self.bore_ack,
            "bore_outdata": self.bore_outdata,
        }


@dataclass(frozen=True)
class Acceptance:
    """Record of the rising edge that accepted one query request."""

    request: QueryRequest
    tick: int
    snapshot: OutputSnapshot


class BitmapCacheEnv:
    """Transaction environment owning one BitmapCache DUT and one Execution.

    The environment owns the single clocked ``Execution`` backed by
    ``XCommClockBackend(dut.GetXClock())`` and the single driver claim on every
    input port.  ``cycle`` drives inputs in the low-phase window, settles
    combinational logic, takes one complete immutable snapshot of all outputs
    just before the main rising edge (the handshake point), then commits the
    edge.  That pre-edge snapshot is the observation used for acceptance,
    response consumption, flush/reset effects and test responses.

    Public transaction events are kept distinct:

    * send request: ``send_query``/``issue_query`` or ``fill`` drive the pins
      without claiming acceptance (``fill`` has no ready signal and is applied
      on every valid rising edge);
    * accepted: ``wait_accept``/``offer_query`` advances cycles until
      ``io_req_valid && io_req_ready`` at a rising edge and returns the
      acceptance tick (``env.accepted`` counts accepted queries);
    * response returned: ``wait_response`` observes the first ``io_resp_valid``
      snapshot (``ready=0`` keeps it unconsumed, ``ready=1`` consumes it at the
      same edge), while ``receive_reply`` consumes the first valid response and
      returns an immutable ``Reply`` with the widths actually sampled;
    * finished: ``finish`` drains accepted obligations within the budget and
      rejects any stray response without synthesizing replies or clearing debt.

    The ready/valid handshake of BitmapCache is coupled to fill, flush and
    reset controls and needs the combinational pre-edge values; Toffee's
    edge-triggered SamplingMonitor cannot observe that point, so this class
    keeps an explicit cycle-synchronized driver/sampler while reusing Bundle,
    Execution, XCommClockBackend, Scoreboard and the ``ut_check`` fixture.
    """

    def __init__(self, dut, *, ut_check=None, coverage=None, owner="env"):
        self.dut = dut
        self.ut_check = ut_check
        self.coverage = coverage
        self.owner = owner
        self.ports = BitmapCachePorts(dut)
        self._inputs = {name: 0 for name in INPUT_PORTS}
        self._backend = None
        self._execution = None
        self._started = False
        self.tick = 0
        self.width_report = None
        self.last_inputs = {}
        self._pending_request = None
        self.issued = 0
        self.accepted = 0
        self.consumed = 0
        self.cancelled = 0
        self.inflight = 0

    # -- lifecycle ---------------------------------------------------------
    async def start(self):
        """Bind the clock, register the single driver and enter Execution."""
        if self._started:
            return self
        self.width_report = self.ports.check_widths()
        self.dut.InitClock("clock")
        for pin in self.ports.inputs.values():
            pin.AsImmWrite()
        self.ports.claim_driver(self.owner, tuple(INPUT_PORTS))
        self._inputs["reset"] = 1
        self._write_inputs()
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        self._started = True
        self.tick = 0
        await RisingEdge(self.dut.clock)
        return self

    async def close(self):
        """Exit Execution first, then close the backend."""
        if self._execution is not None:
            execution = self._execution
            self._execution = None
            await execution.__aexit__(None, None, None)
        if self._backend is not None:
            backend = self._backend
            self._backend = None
            backend.close()
        self._started = False
        self.ports.release_driver(self.owner)

    # -- input management --------------------------------------------------
    def _validate_value(self, name, value):
        _require_int(name, value, INPUT_PORTS[name], context="input")

    def set_inputs(self, **updates):
        """Update persistent input levels; unknown fields raise."""
        unknown = set(updates) - set(INPUT_PORTS)
        if unknown:
            raise MissingPortError(f"unknown input field(s): {sorted(unknown)}")
        for name, value in updates.items():
            self._validate_value(name, value)
            self._inputs[name] = value

    def clear_inputs(self, *, keep=()):
        """Return every input except ``keep`` to its idle zero level."""
        keep_set = set(keep)
        for name in INPUT_PORTS:
            if name not in keep_set:
                self._inputs[name] = 0

    def _write_inputs(self):
        for name, value in self._inputs.items():
            self.ports.set_input(self.owner, name, value)

    # -- sampling ----------------------------------------------------------
    def _sample_outputs(self, tick):
        raw = self.ports.sample()
        cfs = 0
        cfs_width = 0
        for i in range(8):
            leaf = raw[f"io_resp_bits_cfs_{i}"]
            cfs |= (leaf.as_int() & 1) << i
            cfs_width += leaf.width
        return OutputSnapshot(
            tick=tick,
            io_req_ready=raw["io_req_ready"].as_int() & 1,
            io_resp_valid=raw["io_resp_valid"].as_int() & 1,
            io_resp_bits_hit=raw["io_resp_bits_hit"].as_int() & 1,
            io_resp_bits_cfs=cfs,
            io_resp_bits_order=raw["io_resp_bits_order"].as_int() & 0xFF,
            bore_ack=raw["boreChildrenBd_bore_ack"].as_int() & 1,
            bore_outdata=raw["boreChildrenBd_bore_outdata"].as_int(),
            hit_width=raw["io_resp_bits_hit"].width,
            cfs_width=cfs_width,
            order_width=raw["io_resp_bits_order"].width,
        )

    def _update_ledger(self, snapshot):
        """Track accepted/consumed/cancelled obligations for finish()."""
        inputs = self._inputs
        resp_ready = inputs["io_resp_ready"]
        if snapshot.io_resp_valid and resp_ready:
            self.consumed += 1
            if self.inflight > 0:
                self.inflight -= 1
        flush = any(inputs[name] for name in FLUSH_INPUTS)
        if inputs["reset"] or flush:
            self.cancelled += self.inflight
            self.inflight = 0
        elif inputs["io_req_valid"] and snapshot.io_req_ready:
            self.accepted += 1
            self.inflight += 1

    async def cycle(self, **updates):
        """Drive one main clock cycle and return its pre-edge output snapshot."""
        if not self._started:
            raise RuntimeError("BitmapCacheEnv.start() must be called before cycle()")
        await DriveStable(self.dut.clock)
        if updates:
            self.set_inputs(**updates)
        self._write_inputs()
        await CombStable()
        snapshot = self._sample_outputs(self.tick)
        self.last_inputs = dict(self._inputs)
        await RisingEdge(self.dut.clock)
        self._update_ledger(snapshot)
        self.tick += 1
        return snapshot

    # -- transaction API ---------------------------------------------------
    async def reset(self, *, hold_cycles=2, release_cycles=1):
        """Assert asynchronous reset, hold it across edges, then release."""
        _require_cycles("hold_cycles", hold_cycles, minimum=1)
        _require_cycles("release_cycles", release_cycles, minimum=0)
        self.clear_inputs()
        self._pending_request = None
        self.set_inputs(reset=1)
        snapshots = []
        for _ in range(hold_cycles):
            snapshots.append(await self.cycle())
        self.set_inputs(reset=0)
        for _ in range(release_cycles):
            snapshots.append(await self.cycle())
        return snapshots

    def send_query(self, order, tag):
        """Send (present) one query request without advancing the clock.

        This is the "request issued" event; acceptance is observed separately
        by ``wait_accept``/``offer_query``.  Unknown or missing fields are
        rejected by ``QueryRequest.from_fields``; direct arguments are range
        checked here.
        """
        if self._pending_request is not None:
            raise RuntimeError(
                "previous query request is still awaiting acceptance; "
                "call wait_accept() before sending another"
            )
        request = QueryRequest(order=order, tag=tag)
        self.set_inputs(
            io_req_valid=1,
            io_req_bits_order=request.order,
            io_req_bits_tag=request.tag,
        )
        self.issued += 1
        self._pending_request = request
        return request

    issue_query = send_query

    async def wait_accept(
        self, request=None, *, timeout_cycles=32, hold_valid=False
    ):
        """Wait for the rising edge that accepts the presented query.

        Returns an immutable ``Acceptance`` carrying the request, acceptance
        tick and pre-edge snapshot.  ``hold_valid=True`` keeps ``io_req_valid``
        asserted after acceptance so a following request can be issued
        back-to-back; otherwise valid is dropped immediately.
        """
        _require_cycles("timeout_cycles", timeout_cycles, minimum=1)
        if self._pending_request is None:
            raise RuntimeError("no query request has been issued")
        if request is None:
            request = self._pending_request
        elif not isinstance(request, QueryRequest):
            raise TransactionFieldError(
                f"request must be QueryRequest, got {type(request).__name__}"
            )
        elif request != self._pending_request:
            raise RuntimeError(
                "request does not match the currently presented query"
            )
        for _ in range(timeout_cycles):
            snapshot = await self.cycle()
            if snapshot.io_req_ready:
                if not hold_valid:
                    self.set_inputs(io_req_valid=0)
                self._pending_request = None
                return Acceptance(
                    request=request, tick=snapshot.tick, snapshot=snapshot
                )
        self.set_inputs(io_req_valid=0)
        self._pending_request = None
        raise TimeoutError(
            f"query order={request.order} tag={request.tag:#x} "
            f"not accepted in {timeout_cycles} cycles"
        )

    async def offer_query(
        self, order, tag, *, timeout_cycles=32, hold_valid=False
    ):
        """Send one query and wait for the rising edge that accepts it."""
        request = self.send_query(order, tag)
        acceptance = await self.wait_accept(
            request, timeout_cycles=timeout_cycles, hold_valid=hold_valid
        )
        return acceptance.tick

    async def wait_response(self, *, timeout_cycles=32, ready=True):
        """Wait for the first valid response and return its full snapshot.

        ``ready=True`` consumes the response at the same rising edge (counted
        in ``env.consumed``); ``ready=False`` only observes the presented
        valid response without consuming it.
        """
        _require_cycles("timeout_cycles", timeout_cycles, minimum=1)
        ready_flag = _require_flag("ready", ready, context="wait_response")
        self.set_inputs(io_resp_ready=ready_flag)
        for _ in range(timeout_cycles):
            snapshot = await self.cycle()
            if snapshot.io_resp_valid:
                return snapshot
        raise TimeoutError(
            f"no valid response observed within {timeout_cycles} cycles"
        )

    async def receive_reply(self, *, timeout_cycles=32):
        """Consume the first valid response and return its immutable Reply."""
        snapshot = await self.wait_response(
            timeout_cycles=timeout_cycles, ready=True
        )
        return snapshot.reply

    async def backpressure(self, cycles, *, ready=0):
        """Hold io_resp_ready at ``ready`` for ``cycles`` and return snapshots."""
        _require_cycles("cycles", cycles, minimum=0)
        ready_flag = _require_flag("ready", ready, context="backpressure")
        self.set_inputs(io_resp_ready=ready_flag)
        snapshots = []
        for _ in range(cycles):
            snapshots.append(await self.cycle())
        return snapshots

    async def fill(self, tag, data, *, cycles=1):
        """Drive one fill write for ``cycles`` edges and return last snapshot.

        Fill has no ready/completion output; ``io_refill_valid`` is sampled on
        each rising edge.  Callers must observe the effect through a later
        query or bist read-back.
        """
        request = FillRequest(tag=tag, data=data)
        _require_cycles("cycles", cycles, minimum=1)
        self.set_inputs(
            io_refill_valid=1,
            io_refill_bits_tag=request.tag,
            io_refill_bits_data=request.data,
        )
        last = None
        for _ in range(cycles):
            last = await self.cycle()
        self.set_inputs(io_refill_valid=0)
        return last

    async def pulse(self, **signals):
        """Drive the given control signals high for one rising edge, then low."""
        if not signals:
            raise TransactionFieldError("pulse requires at least one control field")
        self.set_inputs(**signals)
        snapshot = await self.cycle()
        for name in signals:
            self._inputs[name] = 0
        return snapshot

    async def finish(self, *, timeout_cycles=32, observe_cycles=2):
        """Drain outstanding obligations, then observe idle cycles.

        Does not reset, flush or synthesize responses.  Raises if accepted
        obligations remain after the budget or a stray response appears.
        """
        _require_cycles("timeout_cycles", timeout_cycles, minimum=0)
        _require_cycles("observe_cycles", observe_cycles, minimum=0)
        self.set_inputs(
            io_req_valid=0,
            io_refill_valid=0,
            io_resp_ready=1,
        )
        self._pending_request = None
        drained = 0
        while self.inflight > 0 and drained < timeout_cycles:
            await self.cycle()
            drained += 1
        if self.inflight != 0:
            raise TimeoutError(
                f"{self.inflight} accepted obligation(s) not completed within "
                f"{timeout_cycles} cycles"
            )
        observed = []
        for _ in range(observe_cycles):
            snapshot = await self.cycle()
            observed.append(snapshot)
            if snapshot.io_resp_valid:
                raise AssertionError(
                    f"unexpected response after drain at tick {snapshot.tick}: "
                    f"hit={snapshot.io_resp_bits_hit} "
                    f"cfs={snapshot.io_resp_bits_cfs:#x} "
                    f"order={snapshot.io_resp_bits_order:#x}"
                )
        return {
            "issued": self.issued,
            "accepted": self.accepted,
            "consumed": self.consumed,
            "cancelled": self.cancelled,
            "inflight": self.inflight,
            "observed": observed,
        }

    # -- functional coverage ----------------------------------------------
    def cov_sample(self, group_key, *, metadata=None, **fields):
        """Sample a formal functional coverage group when enabled."""
        if self.coverage is None:
            return None
        return self.coverage.record(group_key, metadata=metadata, **fields)

    # -- comparison --------------------------------------------------------
    def check(self, matrix_id, *, expected, actual):
        """Compare expected against actual through ut_check/Scoreboard."""
        if self.ut_check is not None:
            self.ut_check(matrix_id, expected=expected, actual=actual)
        else:
            Scoreboard(matrix_id).check(expected=expected, actual=actual)

    def check_reply(self, matrix_id, *, expected, snapshot):
        """Compare an expected reply at spec precision to a sampled reply.

        ``expected`` may be an ``ExpectedReply`` or a ``(hit, cfs, order)``
        tuple; it is validated against specification widths.  The sampled
        reply keeps its own measured widths, and any width shortfall raises
        ``ReplyWidthError`` instead of being folded into the expected value.
        """
        if isinstance(expected, ExpectedReply):
            exp = expected
        else:
            if not isinstance(expected, (tuple, list)):
                raise TransactionFieldError(
                    "expected reply must be ExpectedReply or (hit, cfs, order)"
                )
            if len(expected) != 3:
                raise TransactionFieldError(
                    "expected reply must contain exactly hit, cfs, order"
                )
            exp = ExpectedReply(*expected)
        reply = snapshot.reply if isinstance(snapshot, OutputSnapshot) else snapshot
        if not isinstance(reply, Reply):
            raise TransactionFieldError(
                f"snapshot must provide a Reply, got {type(snapshot).__name__}"
            )
        self.check(
            matrix_id,
            expected=exp.values,
            actual=(reply.hit, reply.cfs, reply.order),
        )
        if reply.widths != exp.spec_widths:
            raise ReplyWidthError(
                f"{matrix_id}: sampled reply widths {reply.widths} differ from "
                f"specification widths {exp.spec_widths}"
            )
        return reply
