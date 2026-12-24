"""Passive same-edge sampling for the PipelineConnectPipe environment."""

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import CycleSnapshot


class PipelineMonitor:
    """Read every relevant port once per sampled edge and hand it to the checker."""

    def __init__(self, bundle, checker):
        self.bundle = bundle
        self.checker = checker
        self.bundle.claim("monitor", bundle.output_pin_names())
        self.cycle = 0
        self.last_snapshot = None

    def snapshot(self, offered=None):
        controls = self.bundle.sample_controls()
        in_fields, in_xmask = self.bundle.sample_inputs()
        out_fields, out_xmask = self.bundle.sample_outputs()
        self.cycle += 1
        return CycleSnapshot(
            cycle=self.cycle,
            reset=controls["reset"],
            in_valid=controls["in_valid"],
            in_ready=controls["in_ready"],
            out_valid=controls["out_valid"],
            out_ready=controls["out_ready"],
            right_out_fire=controls["right_out_fire"],
            is_flush=controls["is_flush"],
            in_fields=in_fields,
            in_xmask=in_xmask,
            out_fields=out_fields,
            out_xmask=out_xmask,
            offered=offered,
        )

    def observe(self, offered=None):
        snapshot = self.snapshot(offered)
        self.checker.observe(snapshot)
        self.last_snapshot = snapshot
        return snapshot

    def observe_reset(self, offered=None):
        snapshot = self.snapshot(offered)
        self.checker.observe_reset(snapshot)
        self.last_snapshot = snapshot
        return snapshot


__all__ = ["PipelineMonitor"]
