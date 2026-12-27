"""CoupledL2 public port binding for the accepted DefaultConfig export."""

from dataclasses import dataclass
from types import MappingProxyType
from weakref import WeakKeyDictionary

from toffee import Bundle


@dataclass(frozen=True)
class Field:
    name: str
    width: int
    direction: str


# These four independent A-channel hints were absent in the old vectors.
KEYWORD_INPUTS = tuple(f"auto_in_{lane}_a_bits_echo_isKeyword" for lane in range(4))


def _public_fields():
    yield Field("clock", 1, "input")
    yield Field("reset", 1, "input")
    for lane in range(4):
        prefix = f"auto_in_{lane}"
        yield from _channel(prefix, "a", "input", (
            ("opcode", 4), ("param", 3), ("size", 3), ("source", 8),
            ("address", 48), ("user_reqSource", 5), ("user_alias", 2),
            ("user_vaddr", 44), ("user_needHint", 1), ("echo_isKeyword", 1), ("corrupt", 1),
        ))
        yield from _channel(prefix, "b", "output", (
            ("opcode", 3), ("param", 2), ("address", 48), ("data", 256),
        ))
        yield from _channel(prefix, "c", "input", (
            ("opcode", 3), ("param", 3), ("size", 3), ("source", 8),
            ("address", 48), ("data", 256), ("corrupt", 1),
        ))
        yield from _channel(prefix, "d", "output", (
            ("opcode", 4), ("param", 2), ("source", 8), ("sink", 8),
            ("denied", 1), ("data", 256), ("echo_isKeyword", 1), ("corrupt", 1),
        ))
        yield from _channel(prefix, "e", "input", (("sink", 8),), ready=False)

    mmio = "auto_mmioBridge_mmio_in"
    yield from _channel(mmio, "a", "input", (
        ("opcode", 4), ("param", 3), ("size", 2), ("source", 5),
        ("address", 48), ("user_memBackType_MM", 1), ("user_memPageType_NC", 1),
        ("mask", 8), ("data", 64), ("corrupt", 1),
    ))
    yield from _channel(mmio, "d", "output", (
        ("opcode", 4), ("param", 2), ("size", 2), ("source", 5),
        ("sink", 1), ("denied", 1), ("data", 64), ("corrupt", 1),
    ))

    for prefix, direction, fields in (
        ("auto_l3_pf_recv_in", "input", (("addr", 64), ("addr_valid", 1), ("pf_en", 1))),
        ("auto_pf_recv_in", "input", (("addr", 64), ("addr_valid", 1), ("pf_source", 5))),
        ("io_pfCtrlFromCore_l2", "input", (
            ("pf_master_en", 1), ("pf_recv_en", 1), ("pbop_en", 1),
            ("vbop_en", 1), ("cdp_en", 1), ("pf_delay_latency", 10),
        )),
        ("io_l2_fdbk_pf_ctrl", "output", (
            ("streamDegree", 2), ("strideDegree", 2), ("bertiDegree", 2), ("smsDegree", 2),
        )),
        ("io_l2_tlb_req", "input", (("pmp_resp_ld", 1), ("pmp_resp_mmio", 1))),
        ("io_dft_ram", "input", tuple((name, 1) for name in (
            "hold", "bypass", "bp_clken", "aux_clk", "aux_ckbp", "mcp_hold",
        ))),
        ("io_lcreditCHI", "input", (
            ("rxsactive", 1), ("syscoack", 1), ("rx_linkactivereq", 1), ("tx_linkactiveack", 1),
        )),
        ("io_lcreditCHI", "output", (
            ("txsactive", 1), ("syscoreq", 1), ("tx_linkactivereq", 1), ("rx_linkactiveack", 1),
        )),
    ):
        for name, width in fields:
            yield Field(f"{prefix}_{name}", width, direction)

    for lane in range(2):
        yield from _channel("io_l2_hint", lane, "output", (
            ("sourceId", 8), ("isKeyword", 1),
        ), ready=False)
    yield from _channel("io_l2_tlb_req", "req", "output", (
        ("vaddr", 50), ("isPrefetch", 1),
    ), ready=False)
    yield from _channel("io_l2_tlb_req", "resp", "input", (
        ("paddr_0", 48), ("pbmt", 2), ("miss", 1),
        ("excp_0_gpf_ld", 1), ("excp_0_pf_ld", 1), ("excp_0_af_ld", 1),
    ), ready=False)

    for side, direction, channels in (
        ("tx", "output", (("req", 162), ("rsp", 73), ("dat", 422))),
        ("rx", "input", (("rsp", 73), ("dat", 422), ("snp", 115))),
    ):
        for channel, width in channels:
            prefix = f"io_lcreditCHI_{side}_{channel}"
            yield Field(f"{prefix}_flitpend", 1, direction)
            yield Field(f"{prefix}_flitv", 1, direction)
            yield Field(f"{prefix}_flit", width, direction)
            yield Field(f"{prefix}_lcrdv", 1, _other(direction))

    yield Field("io_dft_cgen", 1, "input")
    yield Field("io_nodeID", 11, "input")
    yield Field("io_l2Miss", 1, "output")
    yield Field("io_error_valid", 1, "output")
    yield Field("io_error_address", 46, "output")
    for index in range(1, 69):
        if index not in (3, 20, 37, 54):
            yield Field(f"io_perf_{index}_value", 6, "output")


def _other(direction):
    return "output" if direction == "input" else "input"


def _channel(prefix, channel, direction, payload, *, ready=True):
    stem = f"{prefix}_{channel}"
    if ready:
        yield Field(f"{stem}_ready", 1, _other(direction))
    yield Field(f"{stem}_valid", 1, direction)
    for name, width in payload:
        yield Field(f"{stem}_bits_{name}", width, direction)


PUBLIC_FIELDS = tuple(_public_fields())
_BOUND = WeakKeyDictionary()


class CoupledL2Bundle:
    """Strictly bind the native XPort and issue exclusive input write claims."""

    def __init__(self, dut, fields=PUBLIC_FIELDS):
        if dut in _BOUND:
            raise RuntimeError("CoupledL2 already has a bound input owner registry")
        port = dut.GetXPort()
        self._fields = {field.name: field for field in fields}
        if len(self._fields) != len(fields):
            raise ValueError("duplicate field in CoupledL2 bundle")

        expected, actual = self._fields.keys(), set(port.GetKeys())
        if expected != actual:
            raise ValueError(
                f"CoupledL2 ports differ: missing={sorted(expected - actual)}, "
                f"unexpected={sorted(actual - expected)}"
            )

        self._pins = Bundle(
            clock=dut.clock,
            **{
                name: getattr(dut, name)
                for name in expected
                if name != "clock"
            },
            path="coupled_l2",
        )
        identities = set()
        for name, field in self._fields.items():
            pin = self._pins[name]
            identity = pin.CSelf()
            if identity != port[name].CSelf() or identity in identities:
                raise ValueError(f"{name}: native port alias in CoupledL2 bundle")
            identities.add(identity)
            direction = (bool(pin.IsInIO()), bool(pin.IsOutIO()))
            expected_direction = (field.direction == "input", field.direction == "output")
            if direction != expected_direction:
                raise ValueError(f"{name}: expected {field.direction}, got input/output={direction}")
            width = pin.W() or 1  # XData encodes a scalar with W() == 0.
            if width != field.width:
                raise ValueError(f"{name}: expected width {field.width}, got {width}")
        self._sampler = self._pins.compile_sampler()
        self._claims = {"clock": "functional clock backend"}
        _BOUND[dut] = self

    @property
    def metadata(self):
        return MappingProxyType(self._fields)

    def read(self, name):
        return self._pins[name].value

    def capture_values(self):
        return {
            name: signal.value if signal.is_known else None
            for name, signal in self._sampler().items()
        }

    def claim(self, owner, names):
        names = tuple(names)
        if not names or len(set(names)) != len(names):
            raise ValueError("input claim requires nonempty, unique fields")
        for name in names:
            if self._fields[name].direction != "input":
                raise ValueError(f"{name}: cannot drive a DUT output")
            if name in self._claims:
                raise RuntimeError(f"{name}: already claimed by {self._claims[name]}")
        self._claims.update(dict.fromkeys(names, owner))
        return InputClaim(self, frozenset(names))


@dataclass(frozen=True)
class InputClaim:
    """Validate the entire write before touching any port in the group."""

    _bundle: CoupledL2Bundle
    _names: frozenset[str]

    @property
    def signals(self):
        return tuple(self._bundle._pins[name] for name in sorted(self._names))

    def write(self, values):
        for name, value in values.items():
            if name not in self._names:
                raise ValueError(f"{name}: field is outside this input claim")
            width = self._bundle.metadata[name].width
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError(f"{name}: expected unsigned {width}-bit integer")
        for name, value in values.items():
            self._bundle._pins[name].ImmSet(value)
