"""Same-edge sampling monitor for the PipeGroupConnect environment.

Observation contract (design/verification 观察精度与采样约定):

* capture every ingress and egress lane once after the single clock advance;
* payload is only meaningful while feedback valid is high; the monitor still
  captures it, and the checker gates the comparison;
* control levels are sampled on the same edge as the handshakes.

The monitor uses the Toffee Bundle sampler (`Bundle.sample()`) so the
immutable snapshot is produced by the framework rather than by a second manual
poll of the pins.
"""
from __future__ import annotations

from typing import Tuple

from .transactions import LANES, CycleSnapshot, Payload


def _fields_of(bits_bundle) -> Tuple[str, ...]:
    return tuple(bits_bundle.fields)


class PipeMonitor:
    """Captures one immutable `CycleSnapshot` per rising edge."""

    def __init__(self, dut, bundle) -> None:
        self.dut = dut
        self.bundle = bundle
        self.ingress_fields = tuple(
            _fields_of(bundle["ingress"][lane]["bits"]) for lane in range(LANES)
        )
        self.egress_fields = tuple(
            _fields_of(bundle["egress"][lane]["bits"]) for lane in range(LANES)
        )

    def sample(self) -> CycleSnapshot:
        # Evaluate combinational assignments (canAcc -> ingress ready) before
        # reading the same-edge values.
        self.dut.RefreshComb()

        control = self.bundle["control"].sample().as_dict()
        ingress = [
            self.bundle["ingress"][lane].sample().as_dict() for lane in range(LANES)
        ]
        egress = [
            self.bundle["egress"][lane].sample().as_dict() for lane in range(LANES)
        ]
        return CycleSnapshot(
            reset=int(control["reset"]) & 1,
            flush=int(control["flush"]) & 1,
            out_all_fire=int(control["out_all_fire"]) & 1,
            in_valid=tuple(int(channel["valid"]) & 1 for channel in ingress),
            in_bits=tuple(
                {name: int(value) for name, value in channel["bits"].items()}
                for channel in ingress
            ),
            in_ready=tuple(int(channel["ready"]) & 1 for channel in ingress),
            out_ready=tuple(int(channel["ready"]) & 1 for channel in egress),
            out_valid=tuple(int(channel["valid"]) & 1 for channel in egress),
            out_bits=tuple(
                {name: int(value) for name, value in channel["bits"].items()}
                for channel in egress
            ),
        )
