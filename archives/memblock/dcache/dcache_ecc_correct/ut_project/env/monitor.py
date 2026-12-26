"""Immutable same-tick output observation for DCacheEccCorrect."""

from __future__ import annotations

from dataclasses import dataclass

from toffee import CombStable, RisingEdge, SamplingMonitor

from .bundle import N_BANKS, N_WAYS


@dataclass(frozen=True)
class OutputSnapshot:
    """All exported corrected outputs captured at one committed tick."""

    corrected_tags: tuple[int, ...]
    corrected_data: tuple[int, ...]
    channel: str
    tick: int
    phase: str
    event_kind: str

    def tag_way(self, way: int) -> int:
        return self.corrected_tags[way]

    def data_bank(self, bank: int) -> int:
        return self.corrected_data[bank]


class DCacheEccOutputMonitor:
    """Capture immutable tag and data outputs from Toffee SamplingMonitors."""

    def __init__(self, bundle, *, clock) -> None:
        self._tag_outputs = tuple(bundle["tag_out"]["corrected"])
        self._data_outputs = tuple(bundle["data_out"]["corrected"])
        if len(self._tag_outputs) != N_WAYS or len(self._data_outputs) != N_BANKS:
            raise ValueError("output bundle does not contain all 4 tag ways and 32 banks")
        self._clock = clock
        self.tag_sampling = SamplingMonitor(
            RisingEdge(clock),
            capture=lambda event: self._capture(event, "clock_rise"),
            delivery="lossless",
            capacity=256,
        )
        self.comb_sampling = SamplingMonitor(
            CombStable(),
            capture=lambda event: self._capture(event, "comb_stable"),
            delivery="lossless",
            capacity=256,
        )

    def _capture(self, event, channel: str) -> OutputSnapshot:
        return OutputSnapshot(
            corrected_tags=tuple(int(signal.U()) for signal in self._tag_outputs),
            corrected_data=tuple(int(signal.U()) for signal in self._data_outputs),
            channel=channel,
            tick=int(event.tick),
            phase=str(event.phase),
            event_kind=str(event.kind),
        )

    async def next_tag_snapshot(self) -> OutputSnapshot:
        transfer = await self.tag_sampling.recv()
        return transfer.value

    async def next_comb_snapshot(self) -> OutputSnapshot:
        transfer = await self.comb_sampling.recv()
        return transfer.value

    def pending(self) -> dict[str, int]:
        """Number of already-captured snapshots not yet consumed by the env."""

        return {
            "tag": int(self.tag_sampling._queue.qsize()),
            "comb": int(self.comb_sampling._queue.qsize()),
        }
