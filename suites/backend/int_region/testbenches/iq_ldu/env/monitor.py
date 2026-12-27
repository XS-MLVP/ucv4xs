"""Passive public-output sampling for IssueQueueLdu."""

from suites.backend.int_region.testbenches.iq_ldu.transactions import OutputSnapshot


class OutputMonitor:
    """Capture all bound public outputs into one immutable snapshot."""

    def __init__(self, outputs) -> None:
        self._outputs = outputs

    def capture(self) -> OutputSnapshot:
        sampled = self._outputs.sample()
        raw = sampled.as_dict()
        values: dict[str, int] = {}
        for name, value in raw.items():
            if isinstance(value, (int, bool)):
                values[name] = int(value)
            elif hasattr(value, "as_int"):
                values[name] = value.as_int()
            elif hasattr(value, "U"):
                values[name] = int(value.U())
            else:
                raise TypeError(
                    f"unsupported sampled value for {name}: {type(value)!r}"
                )
        return OutputSnapshot(values)
