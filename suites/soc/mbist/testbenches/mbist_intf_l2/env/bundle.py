"""Bind the 22 public Picker ports of the MbistIntfL2 leaf."""

from contextlib import contextmanager
from dataclasses import dataclass
from weakref import WeakKeyDictionary

from toffee import Bundle


@dataclass(frozen=True)
class PortPair:
    field: str
    width: int
    input: str
    output: str


# Design spec P-SELECT, P-WRITE, P-READ and P-RETURN.
PORTS = (
    PortPair("array", 7, "mbist_array", "toPipeline_0_array"),
    PortPair("all", 1, "mbist_all", "toPipeline_0_all"),
    PortPair("req", 1, "mbist_req", "toPipeline_0_req"),
    PortPair("writeen", 1, "mbist_writeen", "toPipeline_0_writeen"),
    PortPair("be", 64, "mbist_be", "toPipeline_0_be"),
    PortPair("addr", 13, "mbist_addr", "toPipeline_0_addr"),
    PortPair("indata", 256, "mbist_indata", "toPipeline_0_indata"),
    PortPair("readen", 1, "mbist_readen", "toPipeline_0_readen"),
    PortPair("addr_rd", 13, "mbist_addr_rd", "toPipeline_0_addr_rd"),
    PortPair("ack", 1, "toPipeline_0_ack", "mbist_ack"),
    PortPair("outdata", 256, "toPipeline_0_outdata", "mbist_outdata"),
)


class PortBindingError(ValueError):
    """The native public port set differs from the accepted leaf contract."""


class PortClaimError(RuntimeError):
    """A second driver tried to acquire the leaf's input ports."""


class MbistPortBundle:
    """Validate the native XPort and keep all writes under one driver claim."""

    _owners = WeakKeyDictionary()

    def __init__(self, dut):
        self._dut = dut
        xport = dut.GetXPort()
        expected = {name for pair in PORTS for name in (pair.input, pair.output)}
        actual = set(xport.GetKeys())
        if actual != expected:
            raise PortBindingError(
                f"MbistIntfL2 port set: missing={sorted(expected - actual)}, "
                f"unexpected={sorted(actual - expected)}"
            )

        identities = {}
        for pair in PORTS:
            self._validate_port(xport, pair.input, pair.width, True, identities)
            self._validate_port(xport, pair.output, pair.width, False, identities)

        self._inputs = Bundle.bind(
            dut, {pair.field: pair.input for pair in PORTS}, path="mbist_intf_l2.inputs"
        )
        self._outputs = Bundle.bind(
            dut, {pair.field: pair.output for pair in PORTS}, path="mbist_intf_l2.outputs"
        )

    @staticmethod
    def _validate_port(xport, name, width, is_input, identities):
        pin = xport.Get(name)
        if pin is None:
            raise PortBindingError(f"missing native port {name}")
        # Picker represents an SV scalar with native width zero.
        actual_width = pin.mWidth or 1
        if actual_width != width:
            raise PortBindingError(f"{name}: expected width {width}, got {actual_width}")
        direction = pin.In if is_input else pin.Out
        if pin.mIOType != direction:
            label = "input" if is_input else "output"
            raise PortBindingError(f"{name}: expected {label} direction, got {pin.mIOType}")
        identity = int(pin.CSelf())
        if identity in identities:
            raise PortBindingError(f"{name}: native pin already bound as {identities[identity]}")
        identities[identity] = name

    @contextmanager
    def claim_inputs(self, owner):
        """Acquire all input pins together, including the two return-side inputs."""
        if self._dut in self._owners:
            raise PortClaimError(
                f"MbistIntfL2 input ports already claimed by {self._owners[self._dut]}"
            )
        self._owners[self._dut] = owner
        try:
            yield self._inputs
        finally:
            del self._owners[self._dut]

    @staticmethod
    def _read_binary(bundle):
        sample = {}
        for field, logic in bundle.sample().items():
            if logic.x_mask:
                raise ValueError(f"{bundle.path}.{field}: unknown bits {logic.x_mask:#x}")
            sample[field] = logic.value
        return sample

    def read_inputs(self):
        """Read back all driven levels through native input pins."""
        return self._read_binary(self._inputs)

    def read_outputs(self):
        """Read the corresponding native output pins."""
        return self._read_binary(self._outputs)
