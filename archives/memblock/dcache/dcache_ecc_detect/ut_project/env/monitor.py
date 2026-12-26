"""Single-consumer output monitor for the combinational DCacheEccDetect.

After the driver has applied one stable input vector and the combinational
DUT has settled, the monitor captures all three exported outputs in one
immutable snapshot and samples the functional coverage groups from that same
snapshot. Output pins are never driven by the monitor, and no live re-read is
performed later to create a different comparison value. The caller (agent)
passes the returned immutable response into the independent checker, so
comparison and coverage share the same snapshot.

Toffee SamplingMonitor's generic capture hook concept is retained, but this
DUT has no clock edge: the valid sampling phase is the post-input-stable
combinational window (RefreshComb/settle), so the monitor implements the
single-window, all-channel snapshot contract directly.
"""

from dataclasses import dataclass
from typing import Optional

from coverage import CoverageSnapshot, sample_snapshot
from transactions import DetectRequest, DetectResponse

try:  # Align component identity with Toffee monitor where available.
    from toffee import SamplingMonitor as _ToffeeSamplingMonitor
except Exception:  # pragma: no cover
    _ToffeeSamplingMonitor = object


@dataclass
class MonitorStats:
    captured: int = 0
    sampled: int = 0


class DCacheEccDetectMonitor(_ToffeeSamplingMonitor):
    """Exclusive observer for io_errorMask, io_correctable, io_uncorrectable."""

    OUTPUT_PORTS = ("io_errorMask", "io_correctable", "io_uncorrectable")

    def __init__(
        self,
        bundle,
        coverage_groups=None,
        owner: str = "dcache_ecc_detect.monitor",
    ):
        if not getattr(bundle, "bound", False):
            raise ValueError("DCacheEccDetectMonitor requires a bound Bundle")
        self.bundle = bundle
        self.coverage_groups = coverage_groups
        self.owner = owner
        # Exclusive claims reject a second observer on the same Bundle.
        self.claims = bundle.claim_outputs(owner)
        self.stats = MonitorStats()
        self._closed = False

    def capture_outputs(self, request: DetectRequest) -> DetectResponse:
        """Capture the real output pins in one post-settle snapshot."""
        if self._closed:
            raise RuntimeError("monitor is closed")
        values = self.bundle.output_snapshot(owner=self.owner, require_claim=True)
        actual = DetectResponse(
            request=request,
            error_mask=values["io_errorMask"],
            correctable=values["io_correctable"],
            uncorrectable=values["io_uncorrectable"],
        )
        self.stats.captured += 1
        return actual

    def sample_coverage(self, request: DetectRequest, actual: DetectResponse) -> None:
        """Sample functional coverage from the already-captured snapshot."""
        if self.coverage_groups is None:
            return
        snapshot = CoverageSnapshot(
            io_valid=self.bundle.read_input("io_valid"),
            io_encoded=self.bundle.read_input("io_encoded"),
            io_correctable=actual.correctable,
            io_uncorrectable=actual.uncorrectable,
            io_error_mask=actual.error_mask,
            stimulus_error_domain=request.stimulus_error_domain,
            single_error_bit=request.single_error_bit,
            history_phase=request.history_phase,
            flip_count_parity=request.flip_count_parity,
        )
        sample_snapshot(self.coverage_groups, snapshot)
        self.stats.sampled += 1

    def capture(self, request: DetectRequest) -> DetectResponse:
        """Capture one real snapshot and sample coverage on that same snapshot."""
        actual = self.capture_outputs(request)
        self.sample_coverage(request, actual)
        return actual

    def close(self) -> None:
        self._closed = True
