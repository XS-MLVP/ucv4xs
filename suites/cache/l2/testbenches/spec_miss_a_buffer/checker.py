"""Compare settled leaf observations with the independent producer model."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.spec_miss_a_buffer.model import CompletionError as CompletionError
from suites.cache.l2.testbenches.spec_miss_a_buffer.model import ReferenceModel
from suites.cache.l2.testbenches.spec_miss_a_buffer.model import StimulusError as StimulusError
from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import EdgeResult, Offer, RoutedCandidate


class CycleChecker:
    """Use the reference model and Toffee scoreboards in the sole cycle consumer."""

    def __init__(self, slice_id, coverage):
        self._model = ReferenceModel(slice_id)
        self.coverage = coverage
        self._checks = {
            name: Scoreboard(f"spec_miss_a_buffer.{name}")
            for name in ("drive", "input_stability", "acceptance", "notice", "delivery", "payload")
        }

    def _check(self, name, expected, actual):
        self._checks[name].check(expected=expected, actual=actual)

    @property
    def edge(self):
        return self._model.edge

    def check_offer(self, offer, attempt):
        if offer is not None and not isinstance(offer, Offer):
            raise StimulusError("offer must be an Offer or None")
        if attempt is not None and not isinstance(attempt, RoutedCandidate):
            raise StimulusError("attempt must be a RoutedCandidate or None")
        held = self._model.held_offer
        if held is not None:
            offered = None if offer is None else (offer.uid, offer.enq.payload)
            self._check("input_stability", held, offered)
        self._model.check_offer(offer, attempt)

    def check_routes(self, offer, remote_accepts, attempt):
        return self._model.check_routes(offer, remote_accepts, attempt)

    def resolve_slots(self, allocations, inactive):
        return self._model.resolve_slots(allocations, inactive)

    def check_payload_reuse(self, offer, resolve, ready, must_accept):
        self._model.check_payload_reuse(offer, resolve, ready, must_accept)

    def _check_drive(self, drive, capture):
        sample = capture.cycle
        self._check("drive", drive.reset, capture.reset)
        self._check("drive", drive.ready, sample.deq_ready)
        self._check("drive", drive.offer is not None, sample.enq is not None)
        if drive.offer is not None:
            # Payload holds even while stalled. Winner metadata is checked on
            # fire. A blocked replay may use the documented no-winner flags.
            self._check("drive", drive.offer.enq.payload, sample.enq.payload)
            if sample.enq_fire:
                self._check("drive", drive.offer.enq, sample.enq)
        self._check("drive", drive.resolve, sample.resolve)
        if sample.edge != self.edge + 1:
            raise AssertionError(f"monitor edge: expected {self.edge + 1}, got {sample.edge}")

    def _check_delivery(self, sample, deliverable):
        if sample.deq is None:
            return None
        self._check("delivery", True, bool(deliverable))
        if len(deliverable) == 1:
            uid, payload = next(iter(deliverable.items()))
        else:
            matches = [
                (uid, payload) for uid, payload in deliverable.items() if payload == sample.deq
            ]
            self._check("delivery", 1, len(matches))
            uid, payload = matches[0]
        self._check("payload", payload, sample.deq)
        return uid if sample.deq_fire else None

    def consume(self, drive, capture, *, must_accept, sustained, remote_accepts, attempt):
        """Compare a complete snapshot before committing any model history."""
        expected = self._model.predict(drive.resolve)
        sample = capture.cycle
        self._check_drive(drive, capture)
        if must_accept is not None:
            self._check("acceptance", must_accept, sample.enq_fire)
        self._check("notice", expected.notice, sample.notice)
        delivered = self._check_delivery(sample, expected.deliverable)

        offer = drive.offer
        if sample.enq_fire and any(
            uid != delivered and payload == offer.enq.payload
            for uid, payload in expected.deliverable.items()
        ):
            raise StimulusError("duplicate live payload would make the outgoing UID ambiguous")

        self.coverage.sample(
            sample, self._model.live_accepts(),
            remote_accepts=self._model.remote_routes,
            unaccepted_candidate=self._model.unaccepted_attempt,
            sustained_drive=sustained or self._model.held_offer is not None,
        )
        accepted = self._model.record_edge(
            offer, expected, enq_fire=sample.enq_fire, delivered=delivered,
            sustained=sustained, remote_accepts=remote_accepts, attempt=attempt,
        )
        return EdgeResult(sample, accepted, delivered, expected.cancelled)

    def consume_reset(self, drive, capture):
        """Record the isolated assertion and explicitly end local reset history."""
        self._check_drive(drive, capture)
        asserted = capture.asserted_reset()
        self.coverage.sample_reset(asserted, self._model.live_accepts())
        self._model.record_reset()
        return asserted

    def withdraw(self, uid):
        self._model.withdraw(uid)

    @property
    def obligations(self):
        return self._model.obligations

    @property
    def resolutions_due(self):
        return self._model.resolutions_due

    def check_complete(self):
        self._model.check_complete()

    def status(self, uid):
        return self._model.status(uid)
