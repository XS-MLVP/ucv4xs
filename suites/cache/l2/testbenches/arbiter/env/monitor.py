"""Capture the complete public interface at the clockless settled phase."""

from toffee import CombStable, SamplingMonitor

from suites.cache.l2.testbenches.arbiter.coverage import FIELD_WIDTHS, SettledObservation


class ArbiterMonitor(SamplingMonitor):
    """Record all channels, including idle and stalled samples."""

    def __init__(self, binding):
        self._ingress = binding.bundle.ingress
        self._egress = binding.bundle.egress
        self._sequence = 0
        self._series = 0
        super().__init__(CombStable(), capture=self._capture_settled,
                         delivery="lossless", capacity=1)

    def select_series(self, series):
        """Attach the scenario's series label before the next settlement."""
        self._series = series

    def _capture_settled(self, _event):
        def payload(channel):
            return tuple(int(channel[name].value) for name, _ in FIELD_WIDTHS)

        sample = SettledObservation(
            sequence=self._sequence,
            series=self._series,
            settled=True,
            valid_mask=sum(int(channel.valid.value) << lane
                           for lane, channel in enumerate(self._ingress)),
            ready=int(self._egress.ready.value),
            lane_payloads=tuple(payload(channel) for channel in self._ingress),
            ingress_ready_mask=sum(int(channel.ready.value) << lane
                                   for lane, channel in enumerate(self._ingress)),
            out_valid=int(self._egress.valid.value),
            out_payload=payload(self._egress),
        )
        self._sequence += 1
        return sample
