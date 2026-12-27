"""Exclusive driver for the reset, training and feedback input levels."""

from toffee import CombStable, SignalDriver

from .bundle import INPUT_FIELDS


class PrefetchDriver(SignalDriver):
    """Drive full levels at clock low, including payload on invalid lanes."""

    def __init__(self, bundle):
        bundle.claim(self, *INPUT_FIELDS)
        super().__init__(bundle.drive_signals(self, *INPUT_FIELDS), name="prefetch-inputs")
        self._bundle = bundle

    def _write_low(self, **values):
        if self._bundle.read("clock") != (0,):
            raise AssertionError("producer inputs must be driven with clock low")
        self._bundle.write(self, **values)

    def set_reset(self, asserted):
        self._write_low(reset=int(asserted))

    def stage_feedback(self, frame):
        fields = {"training": frame.training}
        for lane, (valid, latency) in enumerate(zip(frame.valid, frame.latency, strict=True)):
            fields[f"valid_{lane}"] = valid
            fields[f"latency_{lane}"] = latency
        self._write_low(**fields)

    async def send(self, transaction):
        self.stage_feedback(transaction)
        return await CombStable()
