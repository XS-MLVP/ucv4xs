"""Capture every related channel on the same Toffee stable event."""

from toffee import CombStable, SamplingMonitor

from suites.cache.l2.testbenches.sink_a.transactions import APayload, ChannelSample, PrefetchPayload, TaskPayload, WindowSample


class SinkAMonitor(SamplingMonitor[WindowSample]):
    def __init__(self, bundle):
        self._bundle = bundle
        self._number = 0
        super().__init__(CombStable(), capture=self._capture)

    @property
    def captured_windows(self):
        return self._number

    def _capture(self, _event):
        self._number += 1
        return WindowSample(
            self._number,
            self._sample("a", APayload),
            self._sample("prefetch", PrefetchPayload),
            self._sample("task", TaskPayload),
        )

    def _sample(self, channel, payload_type):
        values = self._bundle.read_channel(channel)
        return ChannelSample(
            bool(values["valid"]),
            bool(values["ready"]),
            payload_type(**{
                name.removeprefix("bits_"): value
                for name, value in values.items()
                if name.startswith("bits_")
            }),
        )
