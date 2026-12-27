"""Strict port binding for the Picker export of TXREQ.

Widths and directions are relative to the leaf RTL. Clock ownership stays
with native initialization, then the single Toffee Execution.
"""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle

from suites.cache.l2.dut.txreq import xsp


@dataclass(frozen=True)
class Port:
    name: str
    width: int
    direction: int


PIPE_FIELDS = {
    "tgtID": 11, "srcID": 11, "txnID": 12, "opcode": 7, "addr": 48,
    "likelyshared": 1, "allowRetry": 1, "pCrdType": 4,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 1,
    "memAttr_ewa": 1, "expCompAck": 1,
}
MSHR_FIELDS = {
    "qos": 4, "tgtID": 11, "txnID": 12, "opcode": 7, "size": 3, "addr": 48,
    "likelyshared": 1, "allowRetry": 1, "order": 2, "pCrdType": 4,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 1,
    "memAttr_ewa": 1, "snpAttr": 1, "expCompAck": 1,
}
OUT_FIELDS = {
    "qos": 4, "txnID": 12, "returnNID": 11, "stashNIDValid": 1,
    "returnTxnID": 12, "opcode": 7, "addr": 48, "ns": 1, "likelyshared": 1,
    "allowRetry": 1, "order": 2, "pCrdType": 4, "memAttr_allocate": 1,
    "memAttr_cacheable": 1, "memAttr_device": 1, "memAttr_ewa": 1,
    "snpAttr": 1, "lpIDWithPadding": 8, "snoopMe": 1, "expCompAck": 1,
    "tagOp": 2, "traceTag": 1, "mpam_perfMonGroup": 1, "mpam_partID": 9,
    "mpam_mpamNS": 1, "rsvdc": 4,
}
SLOT_FIELDS = {"valid": 1, "bits_txChannel": 3, "bits_mshrTask": 1}
SLOTS = tuple(f"io_pipeStatusVec_{slot}" for slot in range(1, 5))

_IN, _OUT = xsp.XData.In, xsp.XData.Out


def _fields(prefix, fields, direction):
    return tuple(Port(f"{prefix}_{field}", width, direction) for field, width in fields.items())


PORTS = (
    Port("clock", 1, _IN),
    Port("reset", 1, _IN),
    Port("io_pipeReq_valid", 1, _IN),
    *_fields("io_pipeReq_bits", PIPE_FIELDS, _IN),
    Port("io_mshrReq_valid", 1, _IN),
    Port("io_mshrReq_ready", 1, _OUT),
    *_fields("io_mshrReq_bits", MSHR_FIELDS, _IN),
    Port("io_out_valid", 1, _OUT),
    Port("io_out_ready", 1, _IN),
    *_fields("io_out_bits", OUT_FIELDS, _OUT),
    *(port for prefix in SLOTS for port in _fields(prefix, SLOT_FIELDS, _IN)),
    Port("io_toReqArb_blockMSHRReqEntrance", 1, _OUT),
    Port("io_sliceId", 2, _IN),
)

DRIVEN = {port.name: port.width for port in PORTS
          if port.direction == _IN and port.name != "clock"}


class TxreqBundle(Bundle):
    """Validate all ports before use and allow one writer per native instance."""

    def __init__(self, dut):
        bound = self._bind_ports(dut)
        super().__init__(bound, path="txreq")
        self._pins = MappingProxyType(bound)
        self._dut = dut

    @staticmethod
    def _bind_ports(dut):
        bound = {}
        identities = set()
        for port in PORTS:
            if port.name in bound:
                raise ValueError(f"duplicate TXREQ port declaration: {port.name}")
            try:
                pin = getattr(dut, port.name)
            except AttributeError as exc:
                raise ValueError(f"missing TXREQ port: {port.name}") from exc
            if not isinstance(pin, xsp.XData):
                raise ValueError(f"TXREQ port {port.name} is not native XData")
            width = pin.W() or 1  # Picker exports single-bit signals as scalar XData(0).
            if width != port.width:
                raise ValueError(f"TXREQ port {port.name}: expected {port.width} bits, got {width}")
            if pin.mIOType != port.direction:
                raise ValueError(f"TXREQ port {port.name}: wrong direction")
            identity = int(pin.this) if hasattr(pin, "this") else id(pin)
            if identity in identities:
                raise ValueError(f"duplicate native TXREQ pin binding: {port.name}")
            identities.add(identity)
            bound[port.name] = pin
        return bound

    def read(self, name):
        return int(self._pins[name].value)

    def drive_signals(self):
        return tuple(self._pins[name] for name in DRIVEN)

    def claim_driver(self, owner):
        if getattr(self._dut, "_txreq_driver_owner", None) is not None:
            raise RuntimeError("TXREQ driven inputs already claimed")
        self._dut._txreq_driver_owner = owner
        for name in DRIVEN:
            self._pins[name].AsImmWrite()
        return self._drive

    def _drive(self, values):
        for name, value in values.items():
            if name not in DRIVEN:
                raise ValueError(f"TXREQ driver cannot write {name}")
            if not isinstance(value, int) or not 0 <= value < 1 << DRIVEN[name]:
                raise ValueError(f"TXREQ value {value!r} exceeds port {name}")
        for name, value in values.items():
            self._pins[name].value = value
