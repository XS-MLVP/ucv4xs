"""Bind the current Picker export once using its XPort and XData metadata."""

from dataclasses import dataclass
from types import MappingProxyType

@dataclass(frozen=True, slots=True)
class Pin:
    physical: str
    direction: str
    width: int


TX_PREFIX = "io_txreq_bits_"
TX_WIDTHS = MappingProxyType({
    "qos": 4,
    "tgtID": 11,
    "txnID": 12,
    "opcode": 7,
    "size": 3,
    "addr": 48,
    "likelyshared": 1,
    "allowRetry": 1,
    "order": 2,
    "pCrdType": 4,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 1,
    "memAttr_ewa": 1,
    "snpAttr": 1,
    "expCompAck": 1,
})
PORTS = MappingProxyType({
    "clock": Pin("clock", "input", 1),
    "reset": Pin("reset", "input", 1),
    "hint_addr": Pin("io_recv_addr", "input", 64),
    "hint_valid": Pin("io_recv_addr_valid", "input", 1),
    "hint_enable": Pin("io_recv_pf_en", "input", 1),
    "tx_ready": Pin("io_txreq_ready", "input", 1),
    "tx_valid": Pin("io_txreq_valid", "output", 1),
    **{field: Pin(TX_PREFIX + field, "output", width)
       for field, width in TX_WIDTHS.items()},
    "rsp_ready": Pin("io_rxrsp_ready", "output", 1),
    "rsp_valid": Pin("io_rxrsp_valid", "input", 1),
    "rsp_id": Pin("io_rxrsp_bits_txnID", "input", 12),
})
DRIVEN = tuple(
    alias for alias, desc in PORTS.items()
    if alias != "clock" and desc.direction == "input"
)


class PortMap:
    """Validate the entire physical port set before exposing logical fields."""

    def __init__(self, dut, *, bind):
        xport = dut.GetXPort()
        bound = {}
        handles = {}
        for alias, desc in PORTS.items():
            if not xport.Has(desc.physical):
                raise ValueError(f"missing required DUT pin {desc.physical}")
            pin = xport[desc.physical]
            key = int(pin.this)
            if key in handles:
                raise ValueError(f"DUT pins {handles[key]} and {desc.physical} alias")
            handles[key] = desc.physical
            # Picker represents scalar XData with width zero in the wrapper.
            width = int(pin.mWidth) or 1
            direction = pin.In if desc.direction == "input" else pin.Out
            if width != desc.width or pin.mIOType != direction:
                raise ValueError(
                    f"DUT pin {desc.physical}: expected {desc.direction}[{desc.width}], "
                    f"got Picker direction={pin.mIOType}, width={width}"
                )
            bound[alias] = pin
        if xport.PortCount() != len(PORTS):
            raise ValueError(
                f"DUT export has {xport.PortCount()} pins, expected {len(PORTS)}"
            )
        self._bundle = bind()
        self._bound = MappingProxyType({alias: self._bundle[alias] for alias in bound})

    def read(self, alias):
        """Return a plain integer for immutable monitor snapshots."""
        return int(self._bound[alias].value)

    def drive_pins(self):
        """Resolve the seven transaction/reset inputs for the sole Driver."""
        return {alias: self._bound[alias] for alias in DRIVEN}
