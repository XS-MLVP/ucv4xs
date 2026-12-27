"""Drive source, target, MSHR slots and reset under one Toffee claim."""

from dataclasses import asdict

from toffee import CombStable, SignalDriver

from suites.cache.l2.testbenches.rxsnp.transactions import DriveFrame

from .bundle import SOURCE_FIELDS


def source_payload(snoop):
    if snoop is None:
        return {name: 0 for name in SOURCE_FIELDS}
    return {
        **snoop.attributes,
        "addr": snoop.wire_address,
        "opcode": snoop.opcode,
        "src_id": snoop.src_id,
        "txn_id": snoop.txn_id,
    }


class RxsnpDriver(SignalDriver[DriveFrame]):
    """Apply one complete low-phase drive image and keep the clock contract."""

    def __init__(self, ports):
        super().__init__(ports.driven, name="rxsnp-inputs")
        self._ports = ports
        self._driven_frame = None

    async def send(self, request):
        if not isinstance(request, DriveFrame):
            raise TypeError("RXSNP driver requires a validated DriveFrame")
        if request == self._driven_frame:
            return await CombStable(self._ports.control.clock)

        ports = self._ports
        payload = source_payload(request.snoop or request.inactive_payload)
        if payload.keys() != ports.source.payload.keys():
            raise ValueError("source transaction fields differ from the bound payload")
        slots = tuple(asdict(state) for state in request.slots)
        for index, (signals, values) in enumerate(zip(ports.slots, slots, strict=True)):
            if values.keys() != signals.keys():
                raise ValueError(f"MSHR slot {index} fields differ from the bound payload")

        for pin in ports.driven:
            if not pin.IsImmWrite():
                pin.AsImmWrite()

        ports.control.reset.value = int(request.reset)
        ports.source.valid.value = int(request.snoop is not None)
        ports.source.payload.drive(payload)
        ports.target.ready.value = int(request.ready)
        for signals, values in zip(ports.slots, slots, strict=True):
            signals.drive(values)

        self._driven_frame = request
        return await CombStable(ports.control.clock)
