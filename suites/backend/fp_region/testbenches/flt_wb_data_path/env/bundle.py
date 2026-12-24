"""Bundle-level port map and single-owner driving for the real FltWbDataPath.

The Bundle layer is the one place that knows the physical pin names. It binds
the real exported DUT ports and enforces the interface contract before any
scenario runs:

* every declared field must resolve to a real DUT port (a missing field raises
  ``PortContractError`` instead of being silently zero-filled);
* the exported direction must match the intended role (source/reset are inputs,
  writeback and bypass are outputs);
* the exported width must match the design contract (``wen`` 1 bit, ``pdest`` 8
  bits, ``data`` 64 bits) via Toffee ``Field`` width checks;
* no physical port may be bound twice, and only one owner may claim the source
  leaves (``ClaimConflictError``), so two drivers can never silently drive the
  same input.

The source driver subclasses Toffee ``SignalDriver`` so the framework's active
``Execution`` reactor owns the claim during real runs. This module only binds
and validates; the transaction semantics and the independent comparison live in
``env/__init__.py`` and ``coverage.py``.
"""

from toffee import Bundle, Field

DATA_WIDTH = 64
PDEST_WIDTH = 8
WEN_WIDTH = 1
NUM_SLOTS = 7

# Logical source name -> native input port prefix.
SOURCE_PORTS = {
    "eu0_2": "in_fromExus_0_2_0",
    "eu0_6": "in_fromExus_0_6_0",
    "eu0_7": "in_fromExus_0_7_0",
    "eu0_8": "in_fromExus_0_8_0",
    "eu1_0": "in_fromExus_1_0_0",
    "eu1_1": "in_fromExus_1_1_0",
    "eu1_2": "in_fromExus_1_2_0",
    "eu1_3": "in_fromExus_1_3_0",
    "eu2_0": "in_fromExus_2_0_0",
}

SOURCE_FIELDS = {
    "wen": (WEN_WIDTH, "in"),
    "pdest": (PDEST_WIDTH, "in"),
    "data": (DATA_WIDTH, "in"),
}

# Control pins are not part of the transaction bundle but are still validated so
# the static port contract covers all 29 inputs.
CONTROL_LAYOUT = {
    "clock": ("clock", 1, "in"),
    "reset": ("reset", 1, "in"),
}

INPUT_LAYOUT = {
    source: {
        field: (f"{prefix}_{field}", width, direction)
        for field, (width, direction) in SOURCE_FIELDS.items()
    }
    for source, prefix in SOURCE_PORTS.items()
}

REGISTERED_LAYOUT = {
    f"slot{slot}": {
        "wen": (f"out_wb0_{slot}_wen", WEN_WIDTH, "out"),
        "pdest": (f"out_wb0_{slot}_pdest", PDEST_WIDTH, "out"),
        "data": (f"out_wb0_{slot}_data", DATA_WIDTH, "out"),
    }
    for slot in range(NUM_SLOTS)
}

BYPASS_LAYOUT = {
    f"slot{slot}": {"data": (f"out_wb0Next_{slot}_data", DATA_WIDTH, "out")}
    for slot in range(NUM_SLOTS)
}


class PortContractError(RuntimeError):
    """The real DUT ports do not match the declared interface contract."""


class ClaimConflictError(RuntimeError):
    """More than one owner tried to drive the same input leaf."""


def _direction_of(signal):
    is_out = getattr(signal, "IsOutIO", None)
    if not callable(is_out):
        return None
    return "out" if is_out() else "in"


def _field(dut, port, width, direction, path):
    try:
        signal = getattr(dut, port)
    except AttributeError:
        raise PortContractError(
            f"{path}: missing DUT port {port!r}"
        ) from None
    actual_direction = _direction_of(signal)
    if actual_direction is None:
        raise PortContractError(
            f"{path}: port {port!r} has no direction metadata"
        )
    if actual_direction != direction:
        raise PortContractError(
            f"{path}: port {port!r} direction is {actual_direction!r}, "
            f"expected {direction!r}"
        )
    return Field(signal, width)


def _schema_for(dut, layout, path):
    schema = {}
    for name, spec in layout.items():
        child_path = f"{path}.{name}"
        if isinstance(spec, dict):
            schema[name] = _schema_for(dut, spec, child_path)
        else:
            port, width, direction = spec
            schema[name] = _field(dut, port, width, direction, child_path)
    return schema


def _bind_layout(dut, layout, path):
    try:
        return Bundle.bind(dut, _schema_for(dut, layout, path), path=path)
    except (ValueError, TypeError) as exc:
        raise PortContractError(f"{path}: {exc}") from exc


def _iter_layout_ports(layout):
    for spec in layout.values():
        if isinstance(spec, dict):
            yield from _iter_layout_ports(spec)
        else:
            yield spec[0]


def _duplicate_ports(*layouts):
    seen = set()
    duplicates = []
    for layout in layouts:
        for port in _iter_layout_ports(layout):
            if port in seen:
                duplicates.append(port)
            seen.add(port)
    return tuple(duplicates)


class FltWbDataPathPorts:
    """Toffee Bundle view over every real FltWbDataPath port.

    ``sources`` is the 9-source transaction bundle, ``registered`` and
    ``bypass`` are the observed output bundles, and ``control``/``reset`` expose
    the clock/reset pins for validation and reset driving.
    """

    def __init__(self, dut):
        self.dut = dut
        duplicates = _duplicate_ports(
            CONTROL_LAYOUT, INPUT_LAYOUT, REGISTERED_LAYOUT, BYPASS_LAYOUT
        )
        if duplicates:
            raise PortContractError(
                "duplicate physical port declared in more than one bundle: "
                + ", ".join(sorted(set(duplicates)))
            )
        self.control = _bind_layout(dut, CONTROL_LAYOUT, "control")
        self.reset = Bundle.bind(
            dut, {"reset": _field(dut, "reset", 1, "in", "reset")}, path="reset"
        )
        self.sources = _bind_layout(dut, INPUT_LAYOUT, "sources")
        self.registered = _bind_layout(dut, REGISTERED_LAYOUT, "registered")
        self.bypass = _bind_layout(dut, BYPASS_LAYOUT, "bypass")
        self._leaf_owner = {}

    # ------------------------------------------------------------- ownership
    def source_leaves(self):
        return tuple(leaf for _, leaf in self.sources.leaves())

    def claim_inputs(self, owner):
        for leaf in self.source_leaves():
            current = self._leaf_owner.get(id(leaf))
            if current is not None and current is not owner:
                raise ClaimConflictError(
                    "input leaf already claimed by another owner; "
                    "duplicate drive is not allowed"
                )
        for leaf in self.source_leaves():
            self._leaf_owner[id(leaf)] = owner

    def release_inputs(self, owner):
        for leaf in self.source_leaves():
            if self._leaf_owner.get(id(leaf)) is owner:
                del self._leaf_owner[id(leaf)]

    # ---------------------------------------------------------------- driving
    def drive_source(self, source, wen, pdest=0, data=0):
        try:
            node = self.sources[source]
        except KeyError:
            raise KeyError(
                f"unknown source {source!r}; expected one of {sorted(SOURCE_PORTS)}"
            ) from None
        if pdest < 0 or pdest > (1 << PDEST_WIDTH) - 1:
            raise ValueError(f"pdest {pdest} out of range for {PDEST_WIDTH} bits")
        if data < 0 or data > (1 << DATA_WIDTH) - 1:
            raise ValueError(f"data {data} out of range for {DATA_WIDTH} bits")
        node.drive(
            {
                "wen": 1 if wen else 0,
                "pdest": int(pdest),
                "data": int(data),
            }
        )

    def drive_reset(self, value):
        self.reset.drive({"reset": 1 if value else 0})

    # --------------------------------------------------------------- sampling
    def sample_sources(self):
        snapshot = {}
        for source in SOURCE_PORTS:
            node = self.sources[source]
            snapshot[source] = (
                int(node["wen"].value),
                int(node["pdest"].value),
                int(node["data"].value),
            )
        return snapshot

    def registered_fields(self, slot):
        node = self.registered[f"slot{slot}"]
        return (
            int(node["wen"].value),
            int(node["pdest"].value),
            int(node["data"].value),
        )

    def bypass_data(self, slot):
        return int(self.bypass[f"slot{slot}"]["data"].value)

    def registered_fields_all(self):
        return tuple(self.registered_fields(slot) for slot in range(NUM_SLOTS))

    def bypass_all(self):
        return tuple(self.bypass_data(slot) for slot in range(NUM_SLOTS))

    def port_report(self):
        """Return the static port-contract audit result (name/direction/width)."""
        inputs = tuple(_iter_layout_ports(CONTROL_LAYOUT)) + tuple(
            _iter_layout_ports(INPUT_LAYOUT)
        )
        outputs = tuple(_iter_layout_ports(REGISTERED_LAYOUT)) + tuple(
            _iter_layout_ports(BYPASS_LAYOUT)
        )
        return {
            "inputs": inputs,
            "outputs": outputs,
            "input_count": len(inputs),
            "output_count": len(outputs),
            "duplicates": _duplicate_ports(
                CONTROL_LAYOUT, INPUT_LAYOUT, REGISTERED_LAYOUT, BYPASS_LAYOUT
            ),
        }


class FltWbSourceOwner:
    """Mixin-style helper used by ``env.driver`` to claim the source leaves.

    Kept here (not a Toffee driver) so the bundle layer stays free of driver
    dependencies; the concrete Toffee ``SignalDriver`` lives in ``env/driver.py``.
    """

    def claim(self):
        self.ports.claim_inputs(self)

    def release(self):
        self.ports.release_inputs(self)
