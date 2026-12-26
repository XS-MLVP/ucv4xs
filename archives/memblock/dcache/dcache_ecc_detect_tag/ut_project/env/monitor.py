"""Same-evaluation sampling monitor for all five real DUT ports."""

from __future__ import annotations

from dataclasses import dataclass

from toffee import CombStable, SamplingMonitor

from env.bundle import DCacheEccBundle


@dataclass(frozen=True, slots=True)
class EccPortSnapshot:
    """Immutable snapshot of all five exported ports at one CombStable event."""

    tick: int
    valid: int
    encoded: int
    error_mask: int
    correctable: int
    uncorrectable: int

    def as_input_pairs(self) -> dict[str, int]:
        return {"io_valid": self.valid, "io_encoded": self.encoded}

    def as_output_pairs(self) -> dict[str, int]:
        return {
            "io_errorMask": self.error_mask,
            "io_correctable": self.correctable,
            "io_uncorrectable": self.uncorrectable,
        }


def make_ecc_monitor(
    bundle: DCacheEccBundle, *, capacity: int = 64
) -> SamplingMonitor[EccPortSnapshot]:
    """Create a SamplingMonitor capturing all real ports synchronously.

    The trigger is CombStable, matching the purely combinational DUT contract.
    The monitor never drives pins; capture() reads Bundle.sample() once and
    builds an immutable snapshot so comparison and coverage consume the exact
    same observation.
    """

    def capture(event) -> EccPortSnapshot:
        snapshot = bundle.sample_snapshot()
        return EccPortSnapshot(
            tick=int(getattr(event, "tick", 0)),
            valid=snapshot["io_valid"],
            encoded=snapshot["io_encoded"],
            error_mask=snapshot["io_errorMask"],
            correctable=snapshot["io_correctable"],
            uncorrectable=snapshot["io_uncorrectable"],
        )

    return SamplingMonitor(
        CombStable(),
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )
