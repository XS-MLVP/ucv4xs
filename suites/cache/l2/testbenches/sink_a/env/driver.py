"""Single combinational writer registered with the Toffee Execution."""

from dataclasses import asdict

from toffee import CombStable, SignalDriver

from suites.cache.l2.testbenches.sink_a.transactions import Window

from .bundle import CHANNELS, INPUT_PORTS


class SinkADriver(SignalDriver[Window]):
    def __init__(self, bundle):
        self._bundle = bundle
        self._lease = None
        self._write = None
        super().__init__(bundle.input_signals(), name="sink_a window driver")

    async def __aenter__(self):
        await super().__aenter__()
        lease = self._bundle.claim_inputs(self.name)
        try:
            self._write = lease.__enter__()
        except BaseException:
            super().close()
            raise
        self._lease = lease
        return self

    def close(self):
        try:
            if self._lease is not None:
                self._lease.__exit__(None, None, None)
        finally:
            self._lease = self._write = None
            super().close()

    @staticmethod
    def _payload_values(channel, payload):
        ports = CHANNELS[channel]
        expected = {
            name.removeprefix("bits_"): port
            for name, port in ports.items()
            if name.startswith("bits_")
        }
        fields = asdict(payload)
        missing = expected.keys() - fields.keys()
        extra = fields.keys() - expected.keys()
        if missing or extra:
            raise ValueError(
                f"SinkA {channel} payload: missing {sorted(missing)}, extra {sorted(extra)}"
            )
        return {port.name: fields[name] for name, port in expected.items()}

    async def send(self, transaction):
        if self._write is None:
            raise RuntimeError("SinkA driver has no active input claim")
        # Valid-low channels intentionally drive explicit idle values. An active
        # payload must provide every mapped field; _payload_values rejects gaps.
        values = dict.fromkeys(INPUT_PORTS, 0)
        values[CHANNELS["task"]["ready"].name] = int(transaction.task_ready)
        for channel, offer, inactive_payload in (
            ("a", transaction.a, None),
            ("prefetch", transaction.prefetch, transaction.inactive_prefetch),
        ):
            ports = CHANNELS[channel]
            values[ports["valid"].name] = int(offer is not None)
            payload = offer.payload if offer is not None else inactive_payload
            if payload is not None:
                values.update(self._payload_values(channel, payload))
        self._write(values)
        return await CombStable()
