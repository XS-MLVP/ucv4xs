"""Validate and bind the exported StashPrefetcher port schema once."""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Pin:
    """One logical port requirement checked against Picker metadata."""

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
    **{
        field: Pin(TX_PREFIX + field, "output", width)
        for field, width in TX_WIDTHS.items()
    },
    "rsp_ready": Pin("io_rxrsp_ready", "output", 1),
    "rsp_valid": Pin("io_rxrsp_valid", "input", 1),
    "rsp_id": Pin("io_rxrsp_bits_txnID", "input", 12),
})

# Every non-clock input belongs to exactly one declared driver owner.
DRIVEN = tuple(
    alias for alias, descriptor in PORTS.items()
    if alias != "clock" and descriptor.direction == "input"
)


def _validate_schema():
    physical = [descriptor.physical for descriptor in PORTS.values()]
    if len(set(physical)) != len(physical):
        raise RuntimeError("bundle schema maps multiple aliases to one physical pin")
    if len(set(DRIVEN)) != len(DRIVEN):
        raise RuntimeError("bundle schema declares a driver owner more than once")
    if "clock" in DRIVEN:
        raise RuntimeError("bundle schema must not drive the clock pin")
    for alias, descriptor in PORTS.items():
        if descriptor.direction not in ("input", "output"):
            raise RuntimeError(f"bundle pin {alias} has invalid direction {descriptor.direction!r}")
        if descriptor.width < 1:
            raise RuntimeError(f"bundle pin {alias} has invalid width {descriptor.width}")


_validate_schema()


class PortMap:
    """Reject every schema mismatch before exposing logical transaction fields."""

    def __init__(self, dut, *, bind):
        xport = dut.GetXPort()
        handles = {}
        for alias, descriptor in PORTS.items():
            if not xport.Has(descriptor.physical):
                raise ValueError(f"missing required DUT pin {descriptor.physical} for {alias}")
            pin = xport[descriptor.physical]
            handle_name = str(pin.CSelf())
            if not handle_name:
                raise ValueError(
                    f"DUT pin {descriptor.physical}: Picker metadata has no stable pin identity"
                )
            if handle_name in handles:
                raise ValueError(
                    f"DUT pins {handles[handle_name]} and {descriptor.physical} "
                    f"alias underlying XData identity {handle_name}"
                )
            handles[handle_name] = descriptor.physical

            raw_width = int(pin.mWidth)
            if descriptor.width == 1:
                # Picker encodes scalar XData as width 0 in generated wrappers.
                if raw_width not in (0, 1):
                    raise ValueError(
                        f"DUT pin {descriptor.physical}: expected scalar width 1, "
                        f"got metadata width {raw_width}"
                    )
            elif raw_width != descriptor.width:
                raise ValueError(
                    f"DUT pin {descriptor.physical}: expected width {descriptor.width}, "
                    f"got metadata width {raw_width}"
                )

            expected_direction = pin.In if descriptor.direction == "input" else pin.Out
            if pin.mIOType != expected_direction:
                raise ValueError(
                    f"DUT pin {descriptor.physical}: expected {descriptor.direction}, "
                    f"got Picker direction={pin.mIOType}"
                )

        if xport.PortCount() != len(PORTS):
            raise ValueError(
                f"DUT export has {xport.PortCount()} pins, expected {len(PORTS)}"
            )

        bundle = bind()
        bound = {}
        for alias in PORTS:
            try:
                bound[alias] = bundle[alias]
            except (KeyError, IndexError) as error:
                raise ValueError(f"Toffee bundle is missing logical field {alias}") from error
        self._bundle = bundle
        self._bound = MappingProxyType(bound)

    def read(self, alias):
        """Return a plain integer from the named bound field."""
        if alias not in self._bound:
            raise KeyError(f"unknown bundle field {alias}")
        return int(self._bound[alias].value)

    def drive_pins(self):
        """Return the sole owner's pins in declared transaction-input order."""
        return MappingProxyType({alias: self._bound[alias] for alias in DRIVEN})

    def shape(self):
        """Return an immutable description used by schema diagnostics."""
        return tuple(
            (alias, descriptor.physical, descriptor.direction, descriptor.width)
            for alias, descriptor in PORTS.items()
        )
