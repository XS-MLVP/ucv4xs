"""Bind the three RXDAT channels to the registered Picker export."""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle

from suites.cache.l2.dut.rxdat import xsp


@dataclass(frozen=True)
class Port:
    field: str
    pin: str
    width: int


@dataclass(frozen=True, slots=True)
class ExportedPort:
    """Observed native metadata, safely exposed without a pin handle."""

    channel: str
    name: str
    direction: str
    width: int
    native_width: int


# The names, directions and unsigned widths are the captured declaration in
# inputs/rtl/RXDAT.sv:3-28 and inputs/rtl2spec/evidence/ports.csv.
# RTL directions are relative to RXDAT: io_out is its ingress.
INGRESS = (
    Port("valid", "io_out_valid", 1),
    Port("txn_id", "io_out_bits_txnID", 12),
    Port("home_nid", "io_out_bits_homeNID", 11),
    Port("opcode", "io_out_bits_opcode", 4),
    Port("resp_err", "io_out_bits_respErr", 2),
    Port("resp", "io_out_bits_resp", 3),
    Port("db_id", "io_out_bits_dbID", 12),
    Port("data_id", "io_out_bits_dataID", 2),
    Port("trace_tag", "io_out_bits_traceTag", 1),
    Port("data", "io_out_bits_data", 256),
    Port("data_check", "io_out_bits_dataCheck", 32),
    Port("poison", "io_out_bits_poison", 4),
)
RESPONSE = (
    Port("valid", "io_in_valid", 1),
    Port("mshr_id", "io_in_mshrId", 8),
    Port("last", "io_in_respInfo_last", 1),
    Port("corrupt", "io_in_respInfo_corrupt", 1),
    Port("opcode", "io_in_respInfo_chiOpcode", 7),
    Port("home_nid", "io_in_respInfo_homeNID", 11),
    Port("db_id", "io_in_respInfo_dbID", 12),
    Port("resp", "io_in_respInfo_resp", 3),
    Port("resp_err", "io_in_respInfo_respErr", 2),
    Port("trace_tag", "io_in_respInfo_traceTag", 1),
)
REFILL = (
    Port("valid", "io_refillBufWrite_valid", 1),
    Port("mshr_id", "io_refillBufWrite_bits_id", 8),
    Port("data", "io_refillBufWrite_bits_data_data", 512),
    Port("beat_mask", "io_refillBufWrite_bits_beatMask", 2),
)


class RxdatBundle:
    """Validate native metadata and grant exactly one ingress write capability."""

    _attachment = "_rxdat_environment_bundle"

    def __init__(self, dut):
        if getattr(dut, self._attachment, None) is not None:
            raise RuntimeError("RXDAT already has a bound Bundle")
        self._dut = dut
        self._driver = None
        self._closed = False
        seen_names = set()
        seen_handles = set()
        audit = []

        def bind(channel, ports, direction, direction_name):
            pins = {}
            for port in ports:
                pin = getattr(dut, port.pin, None)
                if not isinstance(pin, xsp.XData):
                    raise ValueError(f"RXDAT missing native port {port.pin}")
                handle = int(pin.this)
                if port.pin in seen_names or handle in seen_handles or port.field in pins:
                    raise ValueError(f"RXDAT duplicate port binding {port.pin}")
                seen_names.add(port.pin)
                seen_handles.add(handle)
                # Picker encodes a scalar with native storage width zero.
                width = pin.mWidth or 1
                if width != port.width or pin.mIOType != direction:
                    raise ValueError(
                        f"RXDAT {port.pin} expected width/direction {port.width}/{direction}, "
                        f"observed {width}/{pin.mIOType}"
                    )
                pins[port.field] = pin
                audit.append(ExportedPort(channel, port.pin, direction_name, width, pin.mWidth))
            return MappingProxyType(pins)

        ingress = bind("ingress", INGRESS, xsp.XData.In, "input")
        response = bind("response", RESPONSE, xsp.XData.Out, "output")
        refill = bind("refill", REFILL, xsp.XData.Out, "output")
        unexpected = {
            name for name, value in vars(dut).items()
            if name.startswith("io_") and isinstance(value, xsp.XData) and name not in seen_names
        }
        if unexpected:
            raise ValueError(f"RXDAT unexpected native ports: {sorted(unexpected)}")

        self._bundle = Bundle.bind(dut, {port.pin: port.pin for port in (*INGRESS, *RESPONSE, *REFILL)})
        self._ingress = self._bound_channel(INGRESS, ingress)
        self._response = self._bound_channel(RESPONSE, response)
        self._refill = self._bound_channel(REFILL, refill)
        self.port_audit = tuple(audit)
        setattr(dut, self._attachment, self)

    def _bound_channel(self, ports, validated):
        pins = {}
        for port in ports:
            pin = getattr(self._bundle, port.pin)
            if not isinstance(pin, xsp.XData) or int(pin.this) != int(validated[port.field].this):
                raise ValueError(f"Toffee Bundle resolved a different native port for {port.pin}")
            pins[port.field] = pin
        return MappingProxyType(pins)

    def claim_ingress(self, owner):
        """Return the native input map to the sole driver."""
        self._require_open()
        if owner is None or self._driver is not None:
            raise RuntimeError("RXDAT ingress driver claim conflict")
        self._driver = owner
        return self._ingress

    def read_channels(self):
        """Read all three channels synchronously without yielding or driving."""
        self._require_open()
        return tuple(
            {field: pin.value for field, pin in channel.items()}
            for channel in (self._ingress, self._response, self._refill)
        )

    def close(self):
        if not self._closed:
            self._closed = True
            self._driver = None
            delattr(self._dut, self._attachment)

    def _require_open(self):
        if self._closed:
            raise RuntimeError("RXDAT Bundle is closed")
