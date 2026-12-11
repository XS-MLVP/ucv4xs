"""Exact physical boundary for the registered BusErrorUnit export."""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle


@dataclass(frozen=True)
class Port:
    field: str
    name: str
    width: int
    direction: str
    owner: str


REPORT_SOURCES = ("icache", "dcache", "uncache", "l2")
PORTS = (
    Port("clock", "clock", 1, "in", "clock"),
    Port("reset", "reset", 1, "in", "drive"),
    Port("a.ready", "auto_in_a_ready", 1, "out", "dut"),
    Port("a.valid", "auto_in_a_valid", 1, "in", "drive"),
    Port("a.opcode", "auto_in_a_bits_opcode", 4, "in", "drive"),
    Port("a.size", "auto_in_a_bits_size", 2, "in", "drive"),
    Port("a.source", "auto_in_a_bits_source", 5, "in", "drive"),
    Port("a.address", "auto_in_a_bits_address", 30, "in", "drive"),
    Port("a.mask", "auto_in_a_bits_mask", 8, "in", "drive"),
    Port("a.data", "auto_in_a_bits_data", 64, "in", "drive"),
    Port("d.ready", "auto_in_d_ready", 1, "in", "drive"),
    Port("d.valid", "auto_in_d_valid", 1, "out", "dut"),
    Port("d.opcode", "auto_in_d_bits_opcode", 4, "out", "dut"),
    Port("d.size", "auto_in_d_bits_size", 2, "out", "dut"),
    Port("d.source", "auto_in_d_bits_source", 5, "out", "dut"),
    Port("d.data", "auto_in_d_bits_data", 64, "out", "dut"),
    Port("irq_global", "auto_int_out_0", 1, "out", "dut"),
    *(Port(f"{source}.{kind}", f"io_errors_{source}_ecc_error_{kind}", width, "in", "drive")
      for source in REPORT_SOURCES for kind, width in (("valid", 1), ("bits", 48))),
    Port("irq_local", "io_interrupt", 1, "out", "dut"),
)
DRIVEN = tuple(port.field for port in PORTS if port.owner == "drive")


class PortContractError(ValueError):
    """An export or drive claim disagrees with the fixture contract."""


def verify_export(dut, ports=PORTS):
    names = {port.name for port in ports}
    fields = {port.field for port in ports}
    if len(names) != len(ports) or len(fields) != len(ports):
        raise PortContractError("duplicate physical port or logical field")
    exported = set(dut.GetXPort().GetKeys())
    if exported != names:
        raise PortContractError(f"export mismatch: missing={sorted(names - exported)}, extra={sorted(exported - names)}")
    pins = {}
    addresses = set()
    for port in ports:
        pin = getattr(dut, port.name, None)
        if pin is None:
            raise PortContractError(f"missing field {port.field}: {port.name}")
        # XData describes a scalar with mWidth=0, and packed vectors by bit count.
        width = 1 if pin.mWidth == 0 else pin.mWidth
        if width != port.width:
            raise PortContractError(f"{port.name} width: expected {port.width}, got {width}")
        direction = pin.In if port.direction == "in" else pin.Out
        if pin.mIOType != direction:
            raise PortContractError(f"{port.name} direction: expected {port.direction}, got {pin.mIOType}")
        address = int(pin.this)
        if address in addresses:
            raise PortContractError(f"duplicate native pin: {port.name}")
        addresses.add(address)
        pins[port.field] = pin
    return MappingProxyType(pins)


class BusErrorBundle:
    """Bind the exact Picker export and serialize the input lease per DUT.

    Bundle provides the live view and immutable sampling. Native XData
    metadata supplements it with exact export and ownership checks.
    """

    def __init__(self, dut):
        verified = verify_export(dut)
        schema = {}
        for port in PORTS:
            channel, dot, leaf = port.field.partition(".")
            if dot:
                schema.setdefault(channel, {})[leaf] = port.name
            else:
                schema[channel] = port.name
        bundle = Bundle.bind(dut, schema, path="bus_error_unit")
        self._paths = {field: tuple(field.split(".")) for field in verified}
        for field, pin in verified.items():
            if self._lookup(bundle, self._paths[field]) is not pin:
                raise PortContractError(f"bundle bound to the wrong pin: {field}")
        self._pins = verified
        self._sample = bundle.compile_sampler()
        self._native_dut = dut

    @staticmethod
    def _lookup(tree, path):
        for name in path:
            tree = tree[name]
        return tree

    def sample(self):
        values = self._sample()
        result = {}
        for field, path in self._paths.items():
            value = self._lookup(values, path)
            if value.x_mask:
                raise PortContractError(f"unknown bits in physical sample: {field}")
            result[field] = value.value
        return result

    def claim(self, owner, fields=DRIVEN):
        fields = tuple(fields)
        if len(set(fields)) != len(fields):
            raise PortContractError("duplicate drive field")
        if set(fields) != set(DRIVEN):
            raise PortContractError("driver must claim exactly the non-clock inputs")
        if getattr(self._native_dut, "_beu_drive_lease", None) is not None:
            raise PortContractError("non-clock inputs already claimed")
        self._native_dut._beu_drive_lease = (self, owner)
        return MappingProxyType({field: self._pins[field] for field in fields})

    def release(self, owner):
        lease = getattr(self._native_dut, "_beu_drive_lease", None)
        if lease is None or lease[0] is not self or lease[1] is not owner:
            raise PortContractError("cannot release another driver's claim")
        del self._native_dut._beu_drive_lease
