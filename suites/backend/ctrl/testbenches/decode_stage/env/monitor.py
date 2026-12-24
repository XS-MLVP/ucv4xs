"""Rising-edge monitor producing one immutable snapshot of all relevant channels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from toffee import BundleValue, Monitor, RisingEdge, SamplingMonitor


def _as_int(value) -> int:
    raw = getattr(value, "value", value)
    return int(raw)


@dataclass(frozen=True)
class DecodeSnapshot:
    """Same-edge snapshot of control, ingress, egress, stall and trap channels."""

    tick: int
    phase: str
    reset: int
    redirect_valid: int
    mop_valid: Tuple[int, ...]
    mop_payload: Tuple[BundleValue, ...]
    mop_ready: Tuple[int, ...]
    uop_valid: Tuple[int, ...]
    uop_ready: Tuple[int, ...]
    uop_payload: Tuple[BundleValue, ...]
    trap: BundleValue
    stall_in: Tuple[int, ...]
    stall_out: Tuple[int, ...]
    csr: BundleValue


class DecodeMonitor(Monitor):
    """Lossless per-edge monitor with a non-blocking drain for the environment."""

    def __init__(self, clock, bundles, *, capacity: int = 1024) -> None:
        self.clock = clock
        self.bundles = bundles
        self._pending = 0
        self._sampling = SamplingMonitor(
            RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def start(self, execution):
        self._sampling.start(execution)
        return self

    async def recv(self):
        transfer = await self._sampling.recv()
        self._pending -= 1
        return transfer

    async def drain(self):
        transfers = []
        while self._pending > 0:
            transfers.append(await self.recv())
        return transfers

    async def aclose(self):
        await self._sampling.aclose()

    @property
    def pending(self) -> int:
        return self._pending

    def _capture(self, event):
        self._pending += 1
        return self._snapshot(event)

    def _snapshot(self, event) -> DecodeSnapshot:
        control = self.bundles.control.sample()
        csr = self.bundles.csr.sample()
        trap = self.bundles.trap.sample()
        stall_in = self.bundles.stall_in.sample() if self.bundles.stall_in is not None else None
        stall_out = self.bundles.stall_out.sample() if self.bundles.stall_out is not None else None
        mop_valid = []
        mop_payload = []
        mop_ready = []
        uop_valid = []
        uop_ready = []
        uop_payload = []
        for index in range(8):
            mop_request = self.bundles.mop_request[index].sample()
            mop_valid.append(_as_int(mop_request["valid"]))
            mop_payload.append(mop_request)
            mop_ready.append(_as_int(self.bundles.mop_ready[index].sample()["ready"]))
            response = self.bundles.uop_response[index].sample()
            uop_valid.append(_as_int(response["valid"]))
            uop_payload.append(response)
            uop_ready.append(_as_int(self.bundles.uop_ready[index].sample()["ready"]))
        return DecodeSnapshot(
            tick=int(getattr(event, "tick", -1)),
            phase=str(getattr(event, "phase", "")),
            reset=_as_int(control["reset"]),
            redirect_valid=_as_int(control["redirect_valid"]),
            mop_valid=tuple(mop_valid),
            mop_payload=tuple(mop_payload),
            mop_ready=tuple(mop_ready),
            uop_valid=tuple(uop_valid),
            uop_ready=tuple(uop_ready),
            uop_payload=tuple(uop_payload),
            trap=trap,
            stall_in=(
                tuple(_as_int(stall_in[f"reason_{index}"]) for index in range(8))
                if stall_in is not None
                else ()
            ),
            stall_out=(
                tuple(_as_int(stall_out[f"reason_{index}"]) for index in range(8))
                if stall_out is not None
                else ()
            ),
            csr=csr,
        )
