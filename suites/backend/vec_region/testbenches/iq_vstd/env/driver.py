"""Single writer for the real IssueQueueVstd input pins.

The driver owns every exported input pin except the clock, which belongs to
the XCommClockBackend. It writes through the validated Bundle, so it cannot
touch an output, an undeclared pin or a second owner.
"""

from __future__ import annotations

from toffee import RisingEdge, SignalDriver


class IssueQueueDriver(SignalDriver):
    """Own and drive all non-clock input pins of IssueQueueVstd."""

    def __init__(self, bundle, clock=None):
        self.bundle = bundle
        self.clock = clock if clock is not None else bundle.field("clock", "clock")
        signals = []
        for channel in bundle.input_channels():
            if channel == "clock":
                continue
            signals.extend(bundle.signals(channel).values())
        signals.append(bundle.field("clock", "reset"))
        super().__init__(signals, name="IssueQueueVstdDriver")

    def idle_fields(self):
        fields = {}
        for channel, keys in self.bundle.input_channels().items():
            if channel == "clock":
                fields[channel] = {"reset": 0}
            else:
                fields[channel] = {key: 0 for key in keys}
        return fields

    def idle(self):
        for channel, values in self.idle_fields().items():
            self.bundle.write(channel, **values)

    def clear_enq(self, port):
        self.bundle.write("enq%d" % port, valid=0)

    def clear_flush(self):
        self.bundle.write("flush", valid=0)

    def clear_response(self):
        self.bundle.write("resp", **{key: 0 for key in self.bundle.channel("resp")})

    def clear_wakeup(self, kind, index):
        channel = "wakeup_%s_%d" % (kind, index)
        values = {"wen": 0}
        if kind != "gp":
            values["delay"] = 0
        self.bundle.write(channel, **values)

    def apply(self, command):
        for channel, values in command.items():
            self.bundle.write(channel, **values)

    def set_reset(self, value):
        self.bundle.write("clock", reset=int(value))

    def send(self, command):
        self.apply(command)
        return RisingEdge(self.clock)
