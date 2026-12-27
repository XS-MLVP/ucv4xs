"""Validate and bind the current CDPPrefetcher top-level interface."""

from dataclasses import dataclass
from types import MappingProxyType
from weakref import WeakKeyDictionary

from toffee import Bundle, as_xdata


class PortBindingError(RuntimeError):
    """The native export disagrees with the CDP interface contract."""


class PortClaimError(RuntimeError):
    """A CDP driver ownership boundary was violated."""


@dataclass(frozen=True)
class Port:
    channel: str
    field: str
    native_name: str
    width: int
    direction: str


def _interface():
    def group(channel, prefix, direction, fields):
        for field, (suffix, width) in fields.items():
            yield Port(channel, field, prefix + suffix, width, direction)

    yield from group("control", "", "In", {
        "clock": ("clock", 1), "reset": ("reset", 1), "enable": ("io_enable", 1),
    })
    for lane in range(4):
        yield from group(f"detect{lane}", f"io_l2DetectTriggers_{lane}_", "In", {
            "valid": ("valid", 1), "data": ("bits_data", 512),
            "depth": ("bits_pfDepth", 2), "pf_source": ("bits_pfSource", 4),
            "hit": ("bits_isHit", 1),
        })
    for channel, prefix in (("vpn", "io_vpnTrain_"), ("filter", "io_filterTrain_")):
        yield from group(channel, prefix, "In", {
            "valid": ("valid", 1), "tag": ("bits_tag", 32), "set": ("bits_set", 10),
            "need_t": ("bits_needT", 1), "source": ("bits_source", 8),
            "vaddr": ("bits_vaddr", 44), "hit": ("bits_hit", 1),
            "prefetched": ("bits_prefetched", 1), "pf_source": ("bits_pfsource", 4),
            "req_source": ("bits_reqsource", 5), "evict_tag": ("bits_evict_tag", 32),
            "evict_set": ("bits_evict_set", 10), "vpn_valid": ("bits_cdp_vpn_train_valid", 1),
            "filter_hit": ("bits_cdp_filter_train_hit", 1),
            "filter_evict": ("bits_cdp_filter_train_evict", 1),
            "is_cdp": ("bits_is_cdp_train", 1), "is_other": ("bits_is_other_train", 1),
        })
    yield from group("tlb_request", "io_tlbReq_req_", "In", {"ready": ("ready", 1)})
    yield from group("tlb_request", "io_tlbReq_req_", "Out", {
        "valid": ("valid", 1), "vaddr": ("bits_vaddr", 50),
        "prefetch": ("bits_isPrefetch", 1),
    })
    yield from group("tlb_response", "io_tlbReq_resp_", "In", {
        "valid": ("valid", 1), "paddr": ("bits_paddr_0", 48), "pbmt": ("bits_pbmt", 2),
        "miss": ("bits_miss", 1), "gpf": ("bits_excp_0_gpf_ld", 1),
        "pf": ("bits_excp_0_pf_ld", 1), "af": ("bits_excp_0_af_ld", 1),
    })
    yield from group("pmp", "io_tlbReq_pmp_resp_", "In", {
        "ld": ("ld", 1), "mmio": ("mmio", 1),
    })
    yield from group("l2", "io_pftReq_", "In", {"ready": ("ready", 1)})
    yield from group("l2", "io_pftReq_", "Out", {
        "valid": ("valid", 1), "tag": ("bits_tag", 32), "set": ("bits_set", 10),
        "vaddr": ("bits_vaddr", 44), "need_t": ("bits_needT", 1),
        "source": ("bits_source", 8), "pf_source": ("bits_pfSource", 5),
        "depth": ("bits_cdpPfDepth", 2),
    })
    for bank, (suffix, data_width, array_width) in enumerate(
        (("", 100, 4), ("_1", 256, 4), ("_2", 256, 5))
    ):
        prefix = f"boreChildrenBd_bore{suffix}_"
        yield from group(f"mbist{bank}", prefix, "In", {
            "addr": ("addr", 7), "addr_rd": ("addr_rd", 7), "wdata": ("wdata", data_width),
            "wmask": ("wmask", 4), "re": ("re", 1), "we": ("we", 1),
            "ack": ("ack", 1), "selected": ("selectedOH", 1), "array": ("array", array_width),
        })
        yield from group(f"mbist{bank}", prefix, "Out", {"rdata": ("rdata", data_width)})
        yield from group(f"sram{bank}", f"sigFromSrams_bore{suffix}_", "In", {
            field: (field, 1) for field in (
                "ram_hold", "ram_bypass", "ram_bp_clken", "ram_aux_clk",
                "ram_aux_ckbp", "ram_mcp_hold", "cgen",
            )
        })


PORTS = tuple(_interface())
CLOCK = ("control", "clock")


class CDPBundle:
    """Check the generated XPort contract and reserve one writer per native DUT.

    XData carries the actual native width and direction. The claim covers every
    non-clock input together, including persistent levels and inactive payloads.
    The fixture's Execution backend owns clock.
    """

    _claims = WeakKeyDictionary()

    def __init__(self, dut):
        self._dut = dut
        xport = dut.GetXPort()
        exported = set(xport.GetKeys())
        expected = {port.native_name for port in PORTS}
        if missing := expected - exported:
            raise PortBindingError(f"Missing native pins: {', '.join(sorted(missing))}")
        if extra := exported - expected:
            raise PortBindingError(f"Unreviewed native pins: {', '.join(sorted(extra))}")

        pins = {}
        inputs = {}
        schema = {}
        for port in PORTS:
            pin = getattr(dut, port.native_name, None)
            if pin is None:
                raise PortBindingError(f"Missing native attribute: {port.native_name}")
            key = port.channel, port.field
            if key in pins:
                raise PortBindingError(f"Duplicate logical binding: {key}")
            # Picker represents scalar XData with width 0 and vector widths in bits.
            actual_width = max(1, pin.mWidth)
            if actual_width != port.width or pin.mIOType != getattr(pin, port.direction):
                raise PortBindingError(
                    f"{port.native_name}: expected {port.direction}/{port.width} bits, "
                    f"got direction={pin.mIOType}, width={actual_width}"
                )
            pins[key] = pin
            schema.setdefault(port.channel, {})[port.field] = port.native_name
            if port.direction == "In" and key != CLOCK:
                inputs[key] = port.width
        self._bundle = Bundle.bind(dut, schema, path="cdp_prefetcher")
        self._pins = MappingProxyType({
            key: as_xdata(self._bundle[key[0]][key[1]]) for key in pins
        })
        self.input_widths = MappingProxyType(inputs)

    def input_signals(self):
        return tuple(self._pins[key] for key in self.input_widths)

    def claim(self):
        if self._dut in self._claims:
            raise PortClaimError("CDP native inputs already have a driver")
        owner = object()
        self._claims[self._dut] = owner
        return owner

    def release(self, owner):
        self._verify_owner(owner)
        del self._claims[self._dut]

    def _verify_owner(self, owner):
        if owner is None or self._claims.get(self._dut) is not owner:
            raise PortClaimError("CDP native input claim is absent or belongs to another driver")

    def write(self, owner, levels):
        self._verify_owner(owner)
        for key, value in levels.items():
            width = self.input_widths.get(key)
            if width is None:
                raise PortClaimError(f"CDP driver cannot write {key}")
            if not isinstance(value, int) or not 0 <= value < (1 << width):
                raise ValueError(f"{key}: value must fit unsigned {width} bits")
        for key, value in levels.items():
            self._pins[key].ImmSet(value)

    def sample(self, fields):
        return tuple(self._pins[key].value for key in fields)
