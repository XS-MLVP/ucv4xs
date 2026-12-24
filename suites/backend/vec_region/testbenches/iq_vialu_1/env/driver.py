"""Unique input driver for the IssueQueueVialu_1 environment."""

from __future__ import annotations

from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import (
    BusyRead,
    EnqUop,
    FlushRequest,
    MissingFieldError,
    Wakeup,
    WritebackResponse,
)


DATA_CHANNELS = ("enq0", "enq1", "flush", "response", "busy_read", "wakeup")


class IssueQueueDriver:
    """Set every data input from one place and keep undriven cycles idle."""

    def __init__(self, ports):
        self.ports = ports
        self._claims: dict[str, str] = {}
        self._prepare_inputs(ports)

    @staticmethod
    def _prepare_inputs(ports) -> None:
        bundles = [ports.enq0, ports.enq1, ports.flush, ports.response, ports.busy_read]
        for bundle in bundles:
            for _, leaf in bundle.leaves():
                leaf.AsImmWrite()
        for group in ports.wakeup:
            for entry in ports.wakeup[group]:
                for _, leaf in entry.leaves():
                    leaf.AsImmWrite()

    def _write(self, owner: str, bundle, values: dict[str, int]) -> None:
        expected = {name for name, _ in bundle.items()}
        provided = set(values)
        missing = expected - provided
        unknown = provided - expected
        if missing:
            raise MissingFieldError(
                f"{owner}: transaction is missing fields {sorted(missing)}; "
                "they are not zero-filled"
            )
        if unknown:
            raise MissingFieldError(
                f"{owner}: transaction has fields not exported by the DUT "
                f"{sorted(unknown)}"
            )
        for name, value in values.items():
            if name in self._claims:
                raise ValueError(
                    f"pin group {owner}.{name} already driven by {self._claims[name]}"
                )
            self._claims[f"{owner}.{name}"] = owner
            bundle[name].value = int(value)

    def idle(self) -> None:
        self._claims.clear()
        for enq in (self.ports.enq0, self.ports.enq1):
            for _, leaf in enq.leaves():
                leaf.value = 0
        for name in ("flush", "response", "busy_read"):
            for _, leaf in getattr(self.ports, name).leaves():
                leaf.value = 0
        for group in self.ports.wakeup:
            for entry in self.ports.wakeup[group]:
                for _, leaf in entry.leaves():
                    leaf.value = 0

    def drive_enq(self, port: int, uop: EnqUop) -> None:
        bundle = self.ports.enq0 if port == 0 else self.ports.enq1
        self._write(f"enq{port}", bundle, uop.enq_fields())

    def drive_flush(self, flush: FlushRequest) -> None:
        self._write("flush", self.ports.flush, flush.flush_fields())

    def drive_response(self, response: WritebackResponse) -> None:
        self._write("response", self.ports.response, response.response_fields())

    def drive_busy_read(self, busy: BusyRead) -> None:
        self._write(
            "busy_read",
            self.ports.busy_read,
            {"vpWbFuBusyTableRead_0": busy.vp, "v0WbFuBusyTableRead_0": busy.v0},
        )

    def drive_wakeup(self, wakeups: tuple[Wakeup, ...]) -> None:
        for wakeup in wakeups:
            entries = self.ports.wakeup[wakeup.group]
            if wakeup.index >= len(entries):
                raise ValueError(
                    f"wakeup lane {wakeup.group}[{wakeup.index}] does not exist"
                )
            entry = entries[wakeup.index]
            values = {"wen": wakeup.wen, "pdest": wakeup.pdest}
            if "delay" in entry:
                values["delay"] = wakeup.delay
            self._write(
                f"wakeup.{wakeup.group}[{wakeup.index}]", entry, values
            )
