"""Own CoupledL2 input drives and encode authorized public operations."""

from toffee import CombStable, SignalDriver

from ..transactions import (
    L1_REQUEST_FIELDS,
    MMIO_REQUEST_FIELDS,
    L1Request,
    MMIORequest,
)


_L1_A_FIELDS = tuple(name for name, _ in L1_REQUEST_FIELDS)
_MMIO_A_FIELDS = tuple(name for name, _ in MMIO_REQUEST_FIELDS)


class IdleDriver(SignalDriver):
    def __init__(self, bundle):
        # The root fixture hands off quiescent inputs. This driver keeps all
        # producer fields at startup values until an authorized operation.
        names = tuple(
            name for name, field in bundle.metadata.items()
            if field.direction == "input" and name != "clock"
        )
        self._inputs = bundle.claim("idle driver", names)
        super().__init__(self._inputs.signals, name="coupled_l2.idle")

    async def send(self, stimulus):
        """Apply the scheduled levels and await settle at the current phase."""
        self._inputs.write({"reset": stimulus.reset, **self._ready(stimulus.ready)})
        return await CombStable()

    def set_ready(self, markers):
        self._inputs.write(self._ready(markers))

    async def offer_request(self, request, *, extra_writes=None):
        """Drive one complete A-channel offer without advancing an edge."""
        writes = {
            self.request_valid_name(request): 1,
            self.response_ready_name(request): 0,
        }
        for name, value in self._request_values(request).items():
            writes[name] = value
        if extra_writes:
            overlap = writes.keys() & extra_writes.keys()
            if overlap:
                raise ValueError(f"duplicate offer inputs: {sorted(overlap)}")
            writes.update(extra_writes)
        self._inputs.write(writes)
        return await CombStable()

    def write_inputs(self, values):
        """Apply one pre-edge update for another owner behind the env API."""
        self._inputs.write(dict(values))

    def clear_request(self, request):
        """Retire the offer after its rising-edge acceptance."""
        self._inputs.write({self.request_valid_name(request): 0})

    def enable_response(self, request):
        """Permit a previously accepted transaction to handshake its response."""
        self._inputs.write({self.response_ready_name(request): 1})

    @staticmethod
    def request_valid_name(request):
        if isinstance(request, L1Request):
            return f"auto_in_{request.lane}_a_valid"
        if isinstance(request, MMIORequest):
            return "auto_mmioBridge_mmio_in_a_valid"
        raise TypeError(f"unsupported request type: {type(request).__name__}")

    @staticmethod
    def response_ready_name(request):
        if isinstance(request, L1Request):
            return f"auto_in_{request.lane}_d_ready"
        if isinstance(request, MMIORequest):
            return "auto_mmioBridge_mmio_in_d_ready"
        raise TypeError(f"unsupported request type: {type(request).__name__}")

    @staticmethod
    def _request_values(request):
        if isinstance(request, L1Request):
            prefix = f"auto_in_{request.lane}_a_bits_"
            return {prefix + name: getattr(request, name) for name in _L1_A_FIELDS}
        if isinstance(request, MMIORequest):
            prefix = "auto_mmioBridge_mmio_in_a_bits_"
            return {prefix + name: getattr(request, name) for name in _MMIO_A_FIELDS}
        raise TypeError(f"unsupported request type: {type(request).__name__}")

    @staticmethod
    def _ready(markers):
        return {"auto_in_0_b_ready": markers.lane0_probe,
                "auto_in_3_d_ready": markers.lane3_response}
