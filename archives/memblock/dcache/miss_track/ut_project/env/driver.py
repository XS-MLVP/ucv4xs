"""Cycle input driver for the real MissTrack DUT pins.

One composite AsyncSingleCycleDriver owns all non-clock input pins (including
the asynchronous reset pin for the reset_controller logical owner).  The
channel-level owners in env.bundle are claimed by the environment before the
driver starts, so every real pin has exactly one driver owner and no test
touches physical pin names.
"""

from __future__ import annotations

from toffee import AsyncSingleCycleDriver, Bundle

from env.bundle import PORT_NAMES, PORT_SPECS
from transactions import CycleInput

EVENT_INPUT_PORTS: tuple[str, ...] = tuple(
    spec.name
    for spec in PORT_SPECS.values()
    if spec.direction == "in" and spec.name not in ("clock", "reset")
)


def _zero_inputs(previous=None) -> dict:
    del previous
    return {
        "reset": 0,
        "loads": tuple(
            {
                "s0": {"valid": 0, "vaddr": 0},
                "s2": {"valid": 0, "bits": {"vaddr": 0, "way": 0}},
            }
            for _ in range(3)
        ),
        "install": {"valid": 0, "bits": {"vaddr": 0, "way": 0}},
        "invalidate": {"valid": 0, "bits": {"idx": 0, "way": 0}},
        "clear": 0,
    }


def encode_cycle_input(cycle: CycleInput) -> dict:
    if not isinstance(cycle, CycleInput):
        raise TypeError(f"driver request must be CycleInput, got {type(cycle).__name__}")
    return {
        "reset": cycle.reset,
        "loads": tuple(
            {
                "s0": {
                    "valid": cycle.s0_valid[lane],
                    "vaddr": cycle.s0_vaddr[lane],
                },
                "s2": {
                    "valid": cycle.s2_valid[lane],
                    "bits": {
                        "vaddr": cycle.s2_vaddr[lane],
                        "way": cycle.s2_way[lane],
                    },
                },
            }
            for lane in range(3)
        ),
        "install": {
            "valid": cycle.install_valid,
            "bits": {
                "vaddr": cycle.install_vaddr,
                "way": cycle.install_way,
            },
        },
        "invalidate": {
            "valid": cycle.invalidate_valid,
            "bits": {
                "idx": cycle.invalidate_idx,
                "way": cycle.invalidate_way,
            },
        },
        "clear": cycle.clear,
    }


def build_input_bundle(bundle) -> Bundle:
    """Build a nested Toffee Bundle view over real input pins only."""
    return Bundle(
        {
            "reset": bundle.reset,
            "loads": tuple(
                {
                    "s0": {
                        "valid": bundle.loads[lane].s0.valid,
                        "vaddr": bundle.loads[lane].s0.vaddr,
                    },
                    "s2": {
                        "valid": bundle.loads[lane].s2.valid,
                        "bits": {
                            "vaddr": bundle.loads[lane].s2.bits.vaddr,
                            "way": bundle.loads[lane].s2.bits.way,
                        },
                    },
                }
                for lane in range(3)
            ),
            "install": {
                "valid": bundle.install.valid,
                "bits": {
                    "vaddr": bundle.install.bits.vaddr,
                    "way": bundle.install.bits.way,
                },
            },
            "invalidate": {
                "valid": bundle.invalidate.valid,
                "bits": {
                    "idx": bundle.invalidate.bits.idx,
                    "way": bundle.invalidate.bits.way,
                },
            },
            "clear": bundle.clear,
        },
        path="misstrack.input",
    )


class MissTrackInputDriver(AsyncSingleCycleDriver):
    """Drive one complete CycleInput snapshot per rising clock edge."""

    def __init__(self, bundle, *, name: str = "misstrack_input"):
        self.bundle = bundle
        self.input_bundle = build_input_bundle(bundle)
        super().__init__(
            bundle.clock,
            self.input_bundle,
            idle=_zero_inputs,
            name=name,
            encoder=encode_cycle_input,
        )
