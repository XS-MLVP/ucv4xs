"""VlRegFile transaction environment and Bundle port mapping.

The module owns the mapping from transaction-level fields to the real native
VlRegFile pins so that tests never touch raw ports directly. It declares the
exact exported interface of the frozen ``VlRegFile`` top (15 ports) as a real
Toffee ``Bundle`` (``toffee.Bundle.bind`` over ``toffee.Field`` leaves), then
validates the live native DUT against that declaration before any transaction is
allowed.

Bundle contract:

- The mapping is a real ``toffee.Bundle`` whose ``Field`` leaves point at the
  actual DUT ports and carry their declared bit widths; Toffee re-checks each
  width when the bundle is bound.
- A field missing from the real DUT is a hard error (never silently zero-filled).
- A field whose exported direction or width disagrees with the spec is a hard
  error.
- Every field has exactly one owner, and the driving input pins are partitioned
  into disjoint per-channel owner groups (clock is owned by the timing backend).
  A duplicate source, a second owner claiming the same pin (duplicate driver /
  claim conflict) or an overlap between driver and monitor groups is a hard
  error.

The mapping reuses the already-correct bindings ``READ_PORT_COUNT=4``,
``REG_COUNT=32``, ``ADDR_WIDTH=5``, ``DATA_WIDTH=8`` and the names
``io_readPorts_*``, ``io_writePorts_0_*``, ``io_debug_rports_0_*``. It does not
copy a shared implementation or expand the exported interface. Widths follow the
native metadata convention: a 1-bit port reports ``mWidth=0`` while wider ports
report their bit count; direction follows ``mIOType`` (``In``/``Out``).

The single timed ``Execution`` assembly (backend, drivers, monitors, checker)
is registered in the environment stage; this module only defines the legal field
encoding, the Bundle mapping and the pin ownership.
"""

from toffee import (
    Bundle,
    ClockCycles,
    Field,
    RisingEdge,
    SamplingMonitor,
    SyncDriver,
)

READ_PORT_COUNT = 4
REG_COUNT = 32
ADDR_WIDTH = 5
DATA_WIDTH = 8
ADDR_MASK = (1 << ADDR_WIDTH) - 1
DATA_MASK = (1 << DATA_WIDTH) - 1

IN = "in"
OUT = "out"

_MISSING = object()


class BundleError(RuntimeError):
    """Raised when the real DUT violates the declared Bundle contract."""


PHASE_EMITTED = "emitted"
PHASE_ACCEPTED = "accepted"
PHASE_RESPONDED = "responded"
PHASE_SETTLED = "settled"

TRANSACTION_WRITE = "write"
TRANSACTION_READ = "read"
TRANSACTION_DEBUG = "debug"

API_REQUIRED_FIELDS = {
    TRANSACTION_WRITE: ("addr", "data"),
    TRANSACTION_READ: ("port", "addr"),
    TRANSACTION_DEBUG: ("addr",),
}


def check_bit(name, value):
    """Validate a single-bit control field without coercing truthiness."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise BundleError(
        "field {!r} must be 0 or 1, got {!r}".format(name, value)
    )


def check_int_range(name, value, low, high):
    """Reject non-integers and out-of-domain values instead of truncating."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise BundleError(
            "field {!r} must be an integer, got {!r}".format(name, value)
        )
    if value < low or value > high:
        raise BundleError(
            "field {!r}={} outside legal domain {}..{}".format(
                name, value, low, high
            )
        )
    return value


def check_port(port):
    if isinstance(port, bool) or not isinstance(port, int):
        raise BundleError(
            "read port must be an integer, got {!r}".format(port)
        )
    if not 0 <= port < READ_PORT_COUNT:
        raise BundleError(
            "read port {} outside legal domain 0..{}".format(
                port, READ_PORT_COUNT - 1
            )
        )
    return port


def check_addr(addr):
    return check_int_range("addr", addr, 0, ADDR_MASK)


def check_data(data):
    return check_int_range("data", data, 0, DATA_MASK)


def validate_request_fields(kind, fields):
    """Validate transaction kind plus required/unknown fields at the API edge."""
    if kind not in API_REQUIRED_FIELDS:
        raise BundleError(
            "unknown transaction kind {!r}; legal kinds are {}".format(
                kind, ", ".join(sorted(API_REQUIRED_FIELDS))
            )
        )
    required = API_REQUIRED_FIELDS[kind]
    fields = dict(fields)
    unknown = set(fields) - set(required)
    missing = [name for name in required if name not in fields]
    if unknown:
        raise BundleError(
            "unknown field(s) for {} transaction: {}".format(
                kind, ", ".join(sorted(unknown))
            )
        )
    if missing:
        raise BundleError(
            "missing required field(s) for {} transaction: {}".format(
                kind, ", ".join(missing)
            )
        )
    return fields


class PortSpec:
    """One declared DUT field: name, direction, bit width and sole owner."""

    __slots__ = ("name", "direction", "width", "owner")

    def __init__(self, name, direction, width, owner):
        if direction not in (IN, OUT):
            raise BundleError(
                "invalid direction {!r} for port {!r}".format(direction, name)
            )
        if not isinstance(width, int) or width <= 0:
            raise BundleError(
                "invalid width {!r} for port {!r}".format(width, name)
            )
        self.name = name
        self.direction = direction
        self.width = width
        self.owner = owner

    @property
    def expected_mwidth(self):
        """Native ``mWidth`` for this field (1-bit ports report 0)."""
        return 0 if self.width == 1 else self.width

    def __repr__(self):
        return "PortSpec({!r}, {!r}, {}, {!r})".format(
            self.name, self.direction, self.width, self.owner
        )


def _port_specs():
    specs = [
        PortSpec("clock", IN, 1, "clock"),
        PortSpec("reset", IN, 1, "reset"),
    ]
    for index in range(READ_PORT_COUNT):
        specs.append(
            PortSpec(
                "io_readPorts_{}_addr".format(index),
                IN,
                ADDR_WIDTH,
                "read_port_{}".format(index),
            )
        )
        specs.append(
            PortSpec(
                "io_readPorts_{}_data".format(index),
                OUT,
                DATA_WIDTH,
                "read_port_{}_monitor".format(index),
            )
        )
    specs.extend(
        [
            PortSpec("io_writePorts_0_wen", IN, 1, "write_port_0"),
            PortSpec("io_writePorts_0_addr", IN, ADDR_WIDTH, "write_port_0"),
            PortSpec("io_writePorts_0_data", IN, DATA_WIDTH, "write_port_0"),
            PortSpec("io_debug_rports_0_addr", IN, ADDR_WIDTH, "debug_port_0"),
            PortSpec("io_debug_rports_0_data", OUT, DATA_WIDTH, "debug_port_0_monitor"),
        ]
    )
    return tuple(specs)


PORT_SPECS = _port_specs()
PORT_SPECS_BY_NAME = {spec.name: spec for spec in PORT_SPECS}


# Each driven input pin belongs to exactly one per-channel driver owner. The
# clock is owned by the timing backend, not an env driver.
DRIVER_GROUPS = {
    "reset": ("reset",),
    "write_port_0": (
        "io_writePorts_0_wen",
        "io_writePorts_0_addr",
        "io_writePorts_0_data",
    ),
    "debug_port_0": ("io_debug_rports_0_addr",),
}
for _index in range(READ_PORT_COUNT):
    DRIVER_GROUPS["read_port_{}".format(_index)] = (
        "io_readPorts_{}_addr".format(_index),
    )

# Each observed output pin belongs to exactly one monitor owner.
MONITOR_GROUPS = {}
for _index in range(READ_PORT_COUNT):
    MONITOR_GROUPS["read_port_{}_monitor".format(_index)] = (
        "io_readPorts_{}_data".format(_index),
    )
MONITOR_GROUPS["debug_port_0_monitor"] = ("io_debug_rports_0_data",)


def _flatten_groups(groups):
    seen = {}
    for owner, fields in groups.items():
        for field in fields:
            if field in seen:
                raise BundleError(
                    "duplicate owner for {!r}: {!r} and {!r}".format(
                        field, seen[field], owner
                    )
                )
            if field not in PORT_SPECS_BY_NAME:
                raise BundleError(
                    "owner {!r} references undeclared field {!r}".format(
                        owner, field
                    )
                )
            seen[field] = owner
    return seen


def _check_ownership():
    drivers = _flatten_groups(DRIVER_GROUPS)
    monitors = _flatten_groups(MONITOR_GROUPS)
    overlap = set(drivers) & set(monitors)
    if overlap:
        raise BundleError(
            "field(s) owned by both a driver and a monitor: {}".format(
                ", ".join(sorted(overlap))
            )
        )
    expected_in = {spec.name for spec in PORT_SPECS if spec.direction == IN}
    expected_out = {spec.name for spec in PORT_SPECS if spec.direction == OUT}
    if set(drivers) | {"clock"} != expected_in:
        raise BundleError(
            "driver ownership does not cover exactly the input fields "
            "(excluding backend-owned clock)"
        )
    if set(monitors) != expected_out:
        raise BundleError(
            "monitor ownership does not cover exactly the output fields"
        )
    return drivers, monitors


DRIVER_OWNERS, MONITOR_OWNERS = _check_ownership()


def build_field_schema():
    """Return the Toffee ``Bundle.bind`` schema name -> ``Field`` leaf."""
    return {
        spec.name: Field(spec.name, spec.width)
        for spec in PORT_SPECS
    }


def _validate_pin(spec, pin):
    """Return a list of human-readable defects for one real exported pin."""
    defects = []
    observed_width = int(getattr(pin, "mWidth", -1))
    if observed_width != spec.expected_mwidth:
        defects.append(
            "width {} != expected {} (1-bit ports report mWidth 0)".format(
                observed_width, spec.expected_mwidth
            )
        )
    io_type = getattr(pin, "mIOType", None)
    in_type = getattr(pin, "In", None)
    out_type = getattr(pin, "Out", None)
    if io_type is None or (in_type is None and out_type is None):
        defects.append("pin exposes no native direction metadata (mIOType)")
    else:
        expected_type = in_type if spec.direction == IN else out_type
        if int(io_type) != int(expected_type):
            defects.append(
                "direction mIOType={} != declared {} ({})".format(
                    io_type, spec.direction, expected_type
                )
            )
    return defects


class VlRegFileBundle:
    """Validated Toffee Bundle over the real 15-port VlRegFile interface."""

    def __init__(self, dut):
        self.dut = dut
        missing = []
        defective = []
        for spec in PORT_SPECS:
            pin = getattr(dut, spec.name, _MISSING)
            if pin is _MISSING or pin is None:
                missing.append(spec.name)
                continue
            defects = _validate_pin(spec, pin)
            if defects:
                defective.append(
                    "{}: {}".format(spec.name, "; ".join(defects))
                )
        if missing:
            raise BundleError(
                "real DUT is missing declared field(s): {}. "
                "Refusing to zero-fill absent fields.".format(", ".join(missing))
            )
        if defective:
            raise BundleError(
                "real DUT field direction/width mismatch: {}".format(
                    " | ".join(defective)
                )
            )

        schema = build_field_schema()
        if len(schema) != len(PORT_SPECS):
            raise BundleError("Bundle schema lost unique field names")
        self.native = Bundle.bind(dut, schema, path="vlregfile")
        if len(self.native) != len(PORT_SPECS):
            raise BundleError(
                "bound Bundle has {} fields, expected {}".format(
                    len(self.native), len(PORT_SPECS)
                )
            )
        source_paths = list(schema)
        if len(set(source_paths)) != len(source_paths):
            raise BundleError("Bundle schema has duplicate source paths")
        self._pins = {
            spec.name: self.native[spec.name] for spec in PORT_SPECS
        }
        self._owners = {
            spec.name: spec.owner for spec in PORT_SPECS
        }

    def __contains__(self, name):
        return name in self._pins

    def __len__(self):
        return len(self._pins)

    def spec(self, name):
        try:
            return PORT_SPECS_BY_NAME[name]
        except KeyError:
            raise BundleError(
                "unknown Bundle field {!r}; declared fields are {}".format(
                    name, ", ".join(spec.name for spec in PORT_SPECS)
                )
            )

    def owner(self, name):
        self.spec(name)
        return self._owners[name]

    def claim(self, name, owner):
        """Claim a field for its sole owner; reject duplicate drivers."""
        self.spec(name)
        current = self._owners.get(name)
        if current is None:
            raise BundleError(
                "field {!r} is not bound on the real DUT".format(name)
            )
        if owner != current:
            raise BundleError(
                "driver claim conflict on {!r}: sole owner is {!r}, "
                "second driver {!r} rejected".format(name, current, owner)
            )
        return self._pins[name]

    def write_input(self, name, owner, value):
        spec = self.spec(name)
        if spec.direction != IN:
            raise BundleError(
                "field {!r} is an output and cannot be driven".format(name)
            )
        pin = self.claim(name, owner)
        encode = int(value)
        if encode < 0 or encode > (1 << spec.width) - 1:
            raise BundleError(
                "value {!r} does not fit {} bits of {!r}".format(
                    value, spec.width, name
                )
            )
        pin.value = encode
        return encode

    def read_output(self, name, owner):
        spec = self.spec(name)
        if spec.direction != OUT:
            raise BundleError(
                "field {!r} is an input and cannot be sampled".format(name)
            )
        pin = self.claim(name, owner)
        return int(pin.value)

    def pin_ref(self, name):
        """Return the native leaf for an already validated field."""
        self.spec(name)
        return self._pins[name]

    def sample(self):
        """Return one immutable Toffee ``BundleValue`` snapshot of all 15 ports."""
        return self.native.sample()


INPUT_DRIVEN_FIELDS = tuple(
    spec.name
    for spec in PORT_SPECS
    if spec.direction == IN and spec.name != "clock"
)


def _value_int(value):
    """Return the integer payload of a native/LogicValue sample."""
    return int(getattr(value, "value", value))


class DriveRequest:
    """One level-drive request: full input levels held for ``cycles`` edges."""

    __slots__ = ("fields", "cycles")

    def __init__(self, fields, cycles=1):
        self.fields = {name: int(value) for name, value in dict(fields).items()}
        self.cycles = int(cycles)
        if self.cycles <= 0:
            raise BundleError("DriveRequest cycles must be positive")
        allowed = set(INPUT_DRIVEN_FIELDS)
        unknown = set(self.fields) - allowed
        if unknown:
            raise BundleError(
                "DriveRequest cannot drive field(s): {}".format(
                    ", ".join(sorted(unknown))
                )
            )
        for name, value in self.fields.items():
            spec = PORT_SPECS_BY_NAME[name]
            if value < 0 or value > (1 << spec.width) - 1:
                raise BundleError(
                    "DriveRequest value {!r} does not fit {} bits of {!r}".format(
                        value, spec.width, name
                    )
                )

    def __repr__(self):
        return "DriveRequest(fields={!r}, cycles={})".format(
            self.fields, self.cycles
        )


class VlRegFileInputDriver(SyncDriver):
    """Sole level driver for every input pin except the backend-owned clock.

    The driver owns the reset, read-address, write and debug-address pins and
    keeps their levels across ``send`` calls (no automatic idle write). A
    ``DriveRequest`` stages the complete level set and then awaits exactly the
    requested number of rising edges, so a multi-cycle hold is expressed without
    a second value source on the same pin.
    """

    def __init__(self, clock, bundle):
        self.clock = clock
        self.bundle = bundle
        super().__init__(
            [bundle.pin_ref(name) for name in INPUT_DRIVEN_FIELDS],
            name="vlregfile_input_driver",
        )

    def stage(self, fields):
        allowed = set(INPUT_DRIVEN_FIELDS)
        unknown = set(fields) - allowed
        if unknown:
            raise BundleError(
                "driver cannot stage field(s): {}".format(
                    ", ".join(sorted(unknown))
                )
            )
        for name, value in fields.items():
            self.bundle.write_input(name, self.bundle.owner(name), value)

    async def _drive_one(self, request):
        self.stage(request.fields)
        return await ClockCycles(self.clock, request.cycles)


class Transaction:
    """One VlRegFile transaction with explicit lifecycle phases.

    ``emitted``   - request staged through the transaction API; no edge consumed.
    ``accepted``  - the sampling rising edge (read/write) consumed.
    ``responded`` - the contract-phase output observed and recorded.
    ``settled``   - no further obligation; a write releases ``wen`` here.
    """

    __slots__ = (
        "kind",
        "port",
        "addr",
        "data",
        "phase",
        "accepted_snapshot",
        "response",
    )

    def __init__(self, kind, port=None, addr=None, data=None):
        self.kind = kind
        self.port = port
        self.addr = addr
        self.data = data
        self.phase = PHASE_EMITTED
        self.accepted_snapshot = None
        self.response = None

    def __repr__(self):
        return (
            "Transaction(kind={!r}, port={!r}, addr={!r}, data={!r}, "
            "phase={!r})"
        ).format(self.kind, self.port, self.addr, self.data, self.phase)


class VlRegFileEnv:
    """Transaction-level facade over one real native DUT instance."""

    def __init__(self, dut, backend=None, execution=None):
        self.dut = dut
        self.bundle = VlRegFileBundle(dut)
        self.backend = backend
        self.execution = execution
        get_clock = getattr(dut, "GetXClock", None)
        self.clock = get_clock() if callable(get_clock) else getattr(dut, "clock", None)
        self.driver = VlRegFileInputDriver(self.clock, self.bundle)
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=self._capture_snapshot,
            delivery="latest",
            capacity=1,
        )
        self._levels = {name: 0 for name in INPUT_DRIVEN_FIELDS}
        self.read_addr = [
            self.bundle.pin_ref("io_readPorts_{}_addr".format(index))
            for index in range(READ_PORT_COUNT)
        ]
        self.read_data = [
            self.bundle.pin_ref("io_readPorts_{}_data".format(index))
            for index in range(READ_PORT_COUNT)
        ]
        self.write_wen = self.bundle.pin_ref("io_writePorts_0_wen")
        self.write_addr = self.bundle.pin_ref("io_writePorts_0_addr")
        self.write_data = self.bundle.pin_ref("io_writePorts_0_data")
        self.debug_addr = self.bundle.pin_ref("io_debug_rports_0_addr")
        self.debug_data = self.bundle.pin_ref("io_debug_rports_0_data")

    def _capture_snapshot(self, event):
        """Synchronous immutable snapshot used by the sampling monitor."""
        return self.bundle.sample()

    def build_execution(self, include_transaction=True):
        """Build the single Execution (driver + monitor + coverage) over this env.

        The unique input driver holds levels across cycles; the ``SamplingMonitor``
        captures an immutable full-pin ``BundleValue`` on each rising edge
        (``delivery="latest"`` so it never overflows); the formal direct coverage
        groups are sampled from the same Execution. Comparisons use the
        independent ``checker.VlRegFileChecker`` (Scoreboard), which never reads
        DUT internal memory.
        """
        if self.backend is None:
            raise RuntimeError("backend is required to build the execution")
        import suites.backend.vec_region.testbenches.vl_reg_file.coverage as coverage_model

        self.execution = coverage_model.build_functional_execution(
            self.backend,
            self.dut,
            self.clock,
            include_transaction=include_transaction,
            drivers=(self.driver,),
            monitors=(self.monitor,),
        )
        return self.execution

    async def __aenter__(self):
        """Enter the single Execution that owns the driver, monitor and coverage."""
        execution = self.execution
        if execution is None:
            execution = self.build_execution()
        await execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        execution = self.execution
        if execution is not None:
            await execution.__aexit__(exc_type, exc, traceback)

    async def next_sample(self):
        """Await the latest immutable rising-edge snapshot from the monitor."""
        transfer = await self.monitor.recv()
        return transfer.value

    def _check_value(self, name, value):
        spec = PORT_SPECS_BY_NAME[name]
        value = int(value)
        if value < 0 or value > (1 << spec.width) - 1:
            raise BundleError(
                "value {!r} does not fit {} bits of {!r}".format(
                    value, spec.width, name
                )
            )
        return value

    def snapshot(self):
        """Immutable snapshot of all 15 ports (Toffee ``BundleValue``)."""
        return self.bundle.sample()

    def set_reset(self, asserted):
        self._levels["reset"] = check_bit("reset", asserted)

    def set_read_addr(self, port, addr):
        port = check_port(port)
        self._levels["io_readPorts_{}_addr".format(port)] = check_addr(addr)

    def set_write(self, wen, addr, data):
        self._levels["io_writePorts_0_wen"] = check_bit(
            "io_writePorts_0_wen", wen
        )
        self._levels["io_writePorts_0_addr"] = check_addr(addr)
        self._levels["io_writePorts_0_data"] = check_data(data)

    def set_debug_addr(self, addr):
        self._levels["io_debug_rports_0_addr"] = check_addr(addr)

    async def commit(self, cycles=1):
        """Stage the current input levels and advance ``cycles`` rising edges."""
        if self.execution is None:
            raise RuntimeError("env execution is not active")
        await self.driver.send(DriveRequest(dict(self._levels), cycles))
        return self.snapshot()

    # ---- transaction API: request emission (stage/drive) ----------------
    def stage(self, fields):
        """Stage a partial level update through the unique driver boundary."""
        if not isinstance(fields, dict):
            raise BundleError("stage expects a mapping of field -> value")
        if not fields:
            raise BundleError("stage needs at least one field")
        DriveRequest(dict(fields), 1)
        self.driver.stage(fields)
        for name, value in fields.items():
            self._levels[name] = int(value)
        return dict(fields)

    drive = stage

    def emit(self, kind, **fields):
        """Emit one typed request after validating kind and field presence."""
        fields = validate_request_fields(kind, fields)
        if kind == TRANSACTION_WRITE:
            return self.emit_write(fields["addr"], fields["data"])
        if kind == TRANSACTION_READ:
            return self.emit_read(fields["port"], fields["addr"])
        return self.emit_debug(fields["addr"])

    def emit_write(self, addr, data):
        addr = check_addr(addr)
        data = check_data(data)
        self._levels["io_writePorts_0_wen"] = 1
        self._levels["io_writePorts_0_addr"] = addr
        self._levels["io_writePorts_0_data"] = data
        return Transaction(TRANSACTION_WRITE, addr=addr, data=data)

    def emit_read(self, port, addr):
        port = check_port(port)
        addr = check_addr(addr)
        self._levels["io_readPorts_{}_addr".format(port)] = addr
        return Transaction(TRANSACTION_READ, port=port, addr=addr)

    def emit_debug(self, addr):
        addr = check_addr(addr)
        self._levels["io_debug_rports_0_addr"] = addr
        return Transaction(TRANSACTION_DEBUG, addr=addr)

    # ---- transaction API: acceptance / response / settlement ----------
    def _require_phase(self, txn, phase, action):
        if not isinstance(txn, Transaction):
            raise BundleError(
                "{} expects a Transaction, got {!r}".format(action, txn)
            )
        if txn.phase != phase:
            raise BundleError(
                "cannot {} a {} transaction in phase {!r}; expected {!r}".format(
                    action, txn.kind, txn.phase, phase
                )
            )

    async def accept(self, txn):
        """Consume the DUT sampling edge that accepts this request."""
        self._require_phase(txn, PHASE_EMITTED, "accept")
        txn.accepted_snapshot = await self.commit(1)
        txn.phase = PHASE_ACCEPTED
        return txn

    async def observe(self, txn):
        """Observe the response at the contract phase, not by polling."""
        self._require_phase(txn, PHASE_ACCEPTED, "observe")
        if txn.kind == TRANSACTION_WRITE:
            txn.response = None
        elif txn.kind == TRANSACTION_READ:
            snapshot = await self.commit(1)
            txn.response = _value_int(
                snapshot["io_readPorts_{}_data".format(txn.port)]
            )
        else:
            txn.response = _value_int(
                txn.accepted_snapshot["io_debug_rports_0_data"]
            )
        txn.phase = PHASE_RESPONDED
        return txn.response

    def settle(self, txn):
        """Close the transaction and release any write obligation."""
        self._require_phase(txn, PHASE_RESPONDED, "settle")
        if txn.kind == TRANSACTION_WRITE:
            self._levels["io_writePorts_0_wen"] = 0
        txn.phase = PHASE_SETTLED
        return txn

    async def execute_write(self, addr, data):
        txn = self.emit_write(addr, data)
        try:
            await self.accept(txn)
            await self.observe(txn)
            self.settle(txn)
        except Exception:
            self._levels["io_writePorts_0_wen"] = 0
            raise
        return txn

    async def execute_read(self, port, addr):
        txn = self.emit_read(port, addr)
        await self.accept(txn)
        await self.observe(txn)
        self.settle(txn)
        return txn

    async def execute_debug(self, addr):
        txn = self.emit_debug(addr)
        await self.accept(txn)
        await self.observe(txn)
        self.settle(txn)
        return txn

    async def write(self, addr, data, cycles=1):
        """Drive one legal write at a rising edge, then release wen."""
        self.set_write(1, addr, data)
        try:
            return await self.commit(cycles)
        finally:
            self.set_write(0, addr, data)

    async def select_read(self, port, addr, cycles=2):
        """Sample ``addr`` at a rising edge and observe the one-cycle read data.

        The native trigger resolves at the rising-stable phase before the newly
        clocked address register is reflected through the combinational select,
        so a second evaluated edge (with the same held address) is used to read
        the settled data. Holds the address across both edges, so the sampled
        address is the same and the one-cycle contract is preserved.
        """
        self.set_read_addr(port, addr)
        return await self.commit(cycles)

    async def read_port(self, port, addr, cycles=2):
        snapshot = await self.select_read(port, addr, cycles)
        return _value_int(snapshot["io_readPorts_{}_data".format(port)])

    async def debug(self, addr):
        """Combinational debug read of ``mem[addr]``.

        The address is staged before one clock evaluation so the native model
        re-evaluates the combinational debug path; no storage changes because
        ``wen`` is held at its current (idle after a write) level.
        """
        self.set_debug_addr(addr)
        if self.execution is None:
            raise RuntimeError("env execution is not active")
        await self.commit(1)
        return _value_int(self.snapshot()["io_debug_rports_0_data"])

    # Synchronous pin-level helpers kept for structural/selftest use.
    def drive_read_addr(self, port, addr):
        self.set_read_addr(port, addr)

    def read_port_data(self, port):
        port = check_port(port)
        return self.bundle.read_output(
            "io_readPorts_{}_data".format(port),
            "read_port_{}_monitor".format(port),
        )

    def drive_write(self, wen, addr, data):
        self.set_write(wen, addr, data)

    def drive_debug_addr(self, addr):
        self.set_debug_addr(addr)

    def read_debug_data(self):
        return self.bundle.read_output(
            "io_debug_rports_0_data", "debug_port_0_monitor"
        )


MINIMAL_LEGAL_TRANSACTIONS = (
    {
        "id": "API-WRITE-READBACK",
        "kind": TRANSACTION_WRITE,
        "fields": {"addr": 0x00, "data": 0xA5},
        "requirements": ("REQ-WRITE-DATA", "REQ-ADDR-BOUNDARY"),
        "scenarios": ("S-WRITE-ALL32", "S-ADDR-BOUNDARY"),
        "independent_expected": (
            "the independent 32x8 write history records mem[addr]=data; the "
            "later read/debug observation must equal that history, never a "
            "DUT-internal memory read"
        ),
    },
    {
        "id": "API-DEBUG-COMB",
        "kind": TRANSACTION_DEBUG,
        "fields": {"addr": 0x10},
        "requirements": ("REQ-DEBUG-COMB",),
        "scenarios": ("S-DEBUG-COMB",),
        "independent_expected": (
            "debug.data equals the write-history entry for addr at the "
            "combinational settle phase"
        ),
    },
    {
        "id": "API-RESET-MEM0-ONLY",
        "kind": "reset",
        "fields": {"reset": 1},
        "requirements": ("REQ-RESET-PARTIAL",),
        "scenarios": ("S-RESET-PARTIAL",),
        "independent_expected": (
            "the documented partial-reset rule clears only mem_0; mem_1..31 "
            "keep the write-history value"
        ),
    },
    {
        "id": "API-UNKNOWN-ENTRY",
        "kind": TRANSACTION_READ,
        "fields": {"port": 0, "addr": 0x1F},
        "requirements": ("REQ-UNINIT",),
        "scenarios": ("S-UNINIT",),
        "independent_expected": (
            "none; an unwritten entry stays unknown and is never compared"
        ),
    },
)


Env = VlRegFileEnv

__all__ = [
    "READ_PORT_COUNT",
    "REG_COUNT",
    "ADDR_WIDTH",
    "DATA_WIDTH",
    "ADDR_MASK",
    "DATA_MASK",
    "INPUT_DRIVEN_FIELDS",
    "API_REQUIRED_FIELDS",
    "MINIMAL_LEGAL_TRANSACTIONS",
    "PHASE_EMITTED",
    "PHASE_ACCEPTED",
    "PHASE_RESPONDED",
    "PHASE_SETTLED",
    "TRANSACTION_WRITE",
    "TRANSACTION_READ",
    "TRANSACTION_DEBUG",
    "BundleError",
    "PortSpec",
    "PORT_SPECS",
    "PORT_SPECS_BY_NAME",
    "DRIVER_GROUPS",
    "MONITOR_GROUPS",
    "DRIVER_OWNERS",
    "MONITOR_OWNERS",
    "build_field_schema",
    "check_bit",
    "check_port",
    "check_addr",
    "check_data",
    "validate_request_fields",
    "VlRegFileBundle",
    "DriveRequest",
    "VlRegFileInputDriver",
    "Transaction",
    "VlRegFileEnv",
    "Env",
]
