"""Compare native snapshots with the input-side TXREQ model."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.txreq.coverage import Observation, Source
from suites.cache.l2.testbenches.txreq.model import TxreqModel
from suites.cache.l2.testbenches.txreq.transactions import Cycle, Delivery, RequestStatus, Uid


class TxreqChecker(TxreqModel):
    def __init__(self):
        super().__init__()
        self._comparison = Scoreboard("txreq")

    def compare(self, name, expected, actual):
        try:
            self._comparison.check(expected=expected, actual=actual)
        except AssertionError as exc:
            raise AssertionError(f"TXREQ {name}: expected {expected!r}, observed {actual!r}") from exc

    def check_window(self, frame, observed, expected):
        tag = f"edge {observed.edge}"
        self.compare(f"{tag} driven controls",
                     (frame.reset, frame.ready, frame.slice_id, frame.slots),
                     (observed.reset, observed.out_ready, observed.slice_id, observed.slots))
        for name, req in (("pipe", frame.pipe), ("mshr", frame.mshr)):
            self.compare(f"{tag} {name} valid", req is not None, getattr(observed, f"{name}_valid"))
            if req is not None:
                self.compare(f"{tag} {name} ingress {req.uid}", req.bits,
                             getattr(observed, f"{name}_payload"))
            else:
                bits = getattr(frame, f"invalid_{name}_bits")
                if bits is not None:
                    self.compare(f"{tag} {name} invalid input bits", bits,
                                 getattr(observed, f"invalid_{name}_bits"))
        if frame.expected_block is not None:
            self.compare(f"{tag} block", frame.expected_block, observed.block)
        if frame.expected_mshr_ready is not None:
            self.compare(f"{tag} MSHR ready", frame.expected_mshr_ready, observed.mshr_ready)
        self.check_head(tag, observed, expected)

    def check_head(self, tag, observed, expected):
        self.compare(f"{tag} out.valid", expected is not None, observed.out_valid)
        if expected is not None:
            for field, value in expected.items():
                self.compare(f"{tag} {self.head_uid} out.{field}", value, observed.out_payload[field])

    def commit_edge(self, frame: Cycle, observed: Observation) -> Delivery | None:
        # The environment supplies the edge label to the monitor. Handshake
        # levels and payload are the sampled values and only enter comparisons.
        tag = f"edge {observed.edge}"
        self.compare(f"{tag} MSHR acceptance", frame.mshr_accept, observed.accepts_mshr)
        self.compare(f"{tag} output delivery", self.delivery_due(frame) is not None, observed.delivers)
        uid = self.advance(frame, observed.edge)
        if uid is None:
            return None
        assert observed.out_payload is not None
        return Delivery(uid, observed.edge, observed.out_payload)

    def check_convergence(self, results, uid, status):
        """Check the release contract independently of whether a bin matches.

        check_window and check_head have already compared the request and
        each valid presentation to answers frozen before the edge.
        """
        self.compare("release UID history", RequestStatus(2, None, 2, 3, None, None), status)
        self.require_finished()
        self.compare("release UID", Uid(0, Source.MSHR, 0), uid)
        self.compare("release window length", 5, len(results))
        slice_id = 0  # Fixed slices_0 experiment, independent of pin readback.
        for edge, result in enumerate(results, start=1):
            launch, service = edge == 2, edge == 3
            for phase, sample, valid in (
                ("before", result.before, service), ("after", result.after, launch)
            ):
                self.compare(
                    f"release edge {edge} {phase}",
                    (edge, False, False, False, slice_id, False, True, launch, edge >= 3, valid),
                    (sample.edge, sample.reset, sample.pipe_valid, any(s.valid for s in sample.slots),
                     sample.slice_id, sample.block, sample.mshr_ready, sample.mshr_valid,
                     sample.out_ready, sample.out_valid),
                )
            self.compare(f"release edge {edge} offer", uid if launch else None,
                         result.mshr_offered)
            self.compare(f"release edge {edge} acceptance", uid if launch else None,
                         result.mshr_accepted)
            self.compare(f"release edge {edge} delivery", uid if service else None,
                         result.delivery.uid if result.delivery else None)
        # Extra stability property across phases. Both valid samples must
        # also pass their own comparisons against the frozen input answer.
        self.compare("release held payload", True,
                     results[1].after.out_payload == results[2].delivery.payload)

    def reset_window(self, frame: Cycle, observed: Observation) -> None:
        """Commit the planned reset after its observed withdrawal has been checked."""
        self.apply_window(frame, observed.edge)
