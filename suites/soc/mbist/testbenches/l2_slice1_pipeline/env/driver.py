"""Exclusive owner of the 14 reset, command, and feedback input pins."""

from dataclasses import fields

from toffee import SignalDriver

from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, DriveRecord, Inputs
from .bundle import DRIVEN_PORTS


def _encode(inputs):
    return {
        "reset": inputs.reset,
        **{f"mbist_{field.name}": getattr(inputs.command, field.name)
           for field in fields(Command)},
        "toNextPipeline_0_ack": inputs.lane0.ack,
        "toNextPipeline_0_outdata": inputs.lane0.data,
        "toNextPipeline_1_ack": inputs.lane1.ack,
        "toNextPipeline_1_outdata": inputs.lane1.data,
    }


class Drive(SignalDriver):
    """Place a complete level transaction at clock low.

    These levels persist until the next transaction. There is no ready/valid
    acceptance event. The Agent asks Execution to settle and advance them.
    """

    def __init__(self, bundle):
        self._owner = bundle.claim("drive", *DRIVEN_PORTS)
        try:
            super().__init__(self._owner.signals(), name="l2_slice1_pipeline.drive")
        except BaseException:
            self._owner.close()
            raise
        self._placed = _encode(Inputs())
        self._modes = []
        self._closed = False

    async def __aenter__(self):
        await super().__aenter__()
        try:
            for name in DRIVEN_PORTS:
                pin = self._owner.pin(name)
                self._modes.append((pin, pin.GetWriteMode()))
                pin.AsImmWrite()
        except BaseException:
            self.close()
            raise
        return self

    @property
    def reset_level(self):
        return self._placed["reset"]

    async def send(self, inputs, *, rising=False):
        values = _encode(inputs)
        record = DriveRecord(values if rising else self._placed, values)
        for name in DRIVEN_PORTS:
            self._owner.pin(name).value = values[name]
        self._placed = values
        return record

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            for pin, mode in reversed(self._modes):
                pin.SetWriteMode(mode)
        finally:
            self._modes.clear()
            try:
                super().close()
            finally:
                self._owner.close()
