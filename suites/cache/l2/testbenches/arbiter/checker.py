"""Compare one complete leaf sample and reconcile its observed UID obligations."""

from dataclasses import dataclass

from toffee import Scoreboard

from suites.cache.l2.testbenches.arbiter.coverage import DATA_MODES, CheckedSample, FieldProbe
from suites.cache.l2.testbenches.arbiter.model import ArbiterModel, PlannedSample
from suites.cache.l2.testbenches.arbiter.transactions import FIELD_INDEX, FIELD_WIDTHS, SampleKind, Transfer, lanes_in


def _fields(payload):
    return dict(zip((name for name, _ in FIELD_WIDTHS), payload, strict=True))


@dataclass(frozen=True, slots=True)
class _PreparedSample:
    plan: PlannedSample
    series: int
    field_probe: FieldProbe | None

    @property
    def frame(self):
        return self.plan.frame


class ArbiterChecker:
    """Compare frozen model expectations and track actual leaf handoffs."""

    def __init__(self, *, sample_budget):
        self._model = ArbiterModel(sample_budget=sample_budget)
        self._observed_pending = {}
        self._observed_done = set()

    def require_sample_slot(self):
        self._model.require_sample_slot()

    def prepare(self, frame, *, kind=SampleKind.SNAPSHOT, offers=None, series=0,
                field_probe=None):
        """Freeze and validate authored intent before any write, without advancing."""
        plan = self._model.prepare(frame, kind=kind, offers=offers)
        if type(series) is not int or series < 0:
            raise ValueError("series must be a nonnegative integer")
        if field_probe is not None:
            if type(field_probe) is not FieldProbe:
                raise TypeError("field_probe must be a FieldProbe")
            if type(field_probe.field) is not str or field_probe.field not in FIELD_INDEX:
                raise ValueError("field_probe has an unknown DAT field")
            if type(field_probe.mode) is not str or field_probe.mode not in DATA_MODES:
                raise ValueError("field_probe has an unknown data mode")
        return _PreparedSample(plan, series, field_probe)

    def check(self, frame, observation, *, kind=SampleKind.SNAPSHOT, offers=None,
              consumer_events=None, series=0, field_probe=None):
        """Record-level checker entry for isolated controls, including injected events."""
        prepared = self.prepare(frame, kind=kind, offers=offers, series=series,
                                field_probe=field_probe)
        return self.check_prepared(prepared, observation, consumer_events=consumer_events)

    def check_prepared(self, prepared, observation, *, consumer_events=None):
        """Compare the first settled observation with the frozen input-side plan."""
        plan = prepared.plan
        self._model.require_current(plan)
        if not observation.known():
            raise AssertionError("CK-API expected a complete settled observation")
        if type(observation.sequence) is not int or observation.sequence != plan.sequence:
            raise AssertionError("CK-API missing, duplicate or out-of-order sample")
        if type(observation.series) is not int or observation.series != prepared.series:
            raise AssertionError("CK-API sampled series does not match the authored series")
        frame, kind, expected = plan.frame, plan.kind, plan.leaf
        history = kind is SampleKind.HISTORY
        if not history and consumer_events is not None:
            raise ValueError("independent probes do not carry consumer events")
        actual_accept = lanes_in(observation.valid_mask & observation.ingress_ready_mask)
        out_accept = bool(observation.out_valid and observation.ready)
        receipts = []

        def compare(checkpoint, label, expected, actual):
            Scoreboard(f"{checkpoint} sample {plan.sequence} {label}").check(
                expected=expected, actual=actual,
            )
            if (checkpoint, True) not in receipts:
                receipts.append((checkpoint, True))

        compare("CK-API", "input readback", {
            "valid_mask": frame.valid_mask, "ready": frame.ready,
            "lanes": tuple(map(_fields, frame.lane_payloads)),
        }, {
            "valid_mask": observation.valid_mask, "ready": observation.ready,
            "lanes": tuple(map(_fields, observation.lane_payloads)),
        })
        compare("CK-SELECT", "egress valid", expected.out_valid, observation.out_valid)
        compare("CK-ACCEPT", "simultaneous ingress lanes and egress event",
                (expected.ingress_accepts, expected.egress_accept), (actual_accept, out_accept))
        compare("CK-READY", "ingress ready lanes", expected.ready_lanes,
                lanes_in(observation.ingress_ready_mask))
        compare("CK-EMPTY" if expected.winner is None else "CK-PAYLOAD", "raw egress DAT",
                _fields(expected.out_payload), _fields(observation.out_payload))

        accepted_uid = None
        if history:
            observed_plan = {
                offer.lane: Transfer(offer.lane, offer.uid, observation.lane_payloads[offer.lane])
                for offer in plan.offers
            }
            for lane, held in self._observed_pending.items():
                compare("CK-API", f"held ingress DAT and UID on lane {lane}",
                        held, observed_plan.get(lane))
            observed_events = tuple(Transfer(lane, observed_plan[lane].uid, observation.out_payload)
                                    for lane in actual_accept if out_accept)
            logged = observed_events if consumer_events is None else tuple(consumer_events)
            compare("CK-API", "consumer accounts for each physical transfer", observed_events, logged)
            compare("CK-ACCEPT", "matched leaf handoff", plan.transfers, logged)
            if plan.offers and not frame.ready:
                # The sampler pairs separately checked stalls and tests
                # adjacency, held inputs and the ordered arrival.
                compare("CK-PREEMPT", "stalled visible DAT with no handoff",
                        (expected.out_valid, expected.out_payload, 0, (), False),
                        (observation.out_valid, observation.out_payload,
                         observation.ingress_ready_mask, actual_accept, out_accept))
            self._observed_pending = {lane: offer for lane, offer in observed_plan.items()
                                      if lane not in actual_accept}
            self._observed_done.update(event.uid for event in logged)
            if logged:
                accepted_uid = logged[0].uid

        self._model.commit(plan)
        return CheckedSample(observation, kind, tuple(receipts), accepted_uid, prepared.field_probe)

    def finish(self):
        """Verify the expected and observed drain and idle tail without advancing."""
        if self._observed_pending or self._observed_done != self._model.issued_uids:
            raise AssertionError("CK-API incomplete UID ledger at finish")
        self._model.finish()

    @property
    def finished(self):
        return self._model.finished
