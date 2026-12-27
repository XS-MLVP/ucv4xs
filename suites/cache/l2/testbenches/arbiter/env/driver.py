"""Owner of the writable leaves in a validated arbiter binding."""

from toffee import SignalDriver

from suites.cache.l2.testbenches.arbiter.transactions import InputFrame


class ArbiterInputDriver(SignalDriver):
    """Claim all 16 producer channels and the consumer's ready together."""

    def __init__(self, binding):
        self._binding = binding
        super().__init__(binding.inputs, name="arbiter input owner")

    async def send(self, frame):
        """Write one complete frame at the current tick without advancing time."""
        if not isinstance(frame, InputFrame):
            raise TypeError("arbiter input owner requires an InputFrame")
        self._claim()
        values = (
            *(value for lane, payload in enumerate(frame.lane_payloads)
              for value in ((frame.valid_mask >> lane) & 1, *payload)),
            frame.ready,
        )
        for pin, value in zip(self._binding.inputs, values, strict=True):
            pin.AsImmWrite()
            pin.value = value
