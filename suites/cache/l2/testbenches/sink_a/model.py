"""Abstract A-beat acceptance ledger for the SinkA cut point.

The current input inventory provides no independent protocol document, so this
model is an inferred accounting property for model self-check and ledger
reconciliation, not a confirmed protocol oracle.

The model accepts same-window valid, ready, and monitor-reported fire facts,
derives beat acceptance, and reconciles identities assigned by the
pre-registered input history before simulation. It does not predict SinkA
ready, task selection, payload mapping, or any RequestBuffer outcome. Those
remain current-RTL-derived structural comparisons or parent-level open
obligations in checker.py and the verification specification.
"""

from dataclasses import dataclass


class AProtocolModelError(AssertionError):
    """An observed A acceptance fact violates the abstract beat ledger."""


@dataclass(frozen=True)
class ABeatObservation:
    """One stable sampling point for one abstract A beat.

    `identity` is the pre-registered input-side UID. `observed_fire` is the
    monitor-reported A handshake fact. `observed_identity` is the ledger's
    proposed accepted UID and must never be decoded from task actual data.
    """

    valid: bool
    ready: bool
    identity: str | None
    observed_fire: bool
    observed_identity: str | None


class ABeatAcceptanceModel:
    """Account for held, withdrawn, replaced, and accepted pre-registered identities.

    Identity is assigned by the input history before observing the DUT. One
    observe call represents one beat at one stable window. The model has no
    reset, completion, fairness, producer-legality, or post-acceptance burst
    state.
    """

    def __init__(self):
        self._accepted = set()
        self._accepted_order = []
        self._withdrawn = set()
        self._previous_unaccepted = None

    @property
    def accepted_identities(self):
        """Return accepted input identities in their observed order."""
        return tuple(self._accepted_order)

    def observe(self, sample: ABeatObservation):
        """Cross-check monitor facts against the abstract valid-and-ready property.

        Within this model's scope, a beat is accepted only when valid and ready
        are both true at this sampling point. A valid-only or ready-only sample
        adds no acceptance. An unaccepted identity may remain presented,
        disappear, or be replaced at the next sample; whether a producer may
        legally do so is open. Expected fire and expected accepted identity are
        derived from the sample's valid/ready controls and the pre-registered
        UID, never from task actual.
        """
        if type(sample) is not ABeatObservation:
            raise TypeError("sample must be an ABeatObservation")
        if type(sample.valid) is not bool or type(sample.ready) is not bool:
            raise TypeError("valid and ready must be bool")
        if type(sample.observed_fire) is not bool:
            raise TypeError("observed_fire must be bool")
        if sample.valid:
            if not isinstance(sample.identity, str) or not sample.identity:
                raise AProtocolModelError("valid A sample requires an input-side identity")
        elif sample.identity is not None:
            raise AProtocolModelError("invalid A sample cannot carry a presented identity")

        if self._previous_unaccepted is not None:
            prior = self._previous_unaccepted
            if not sample.valid or sample.identity != prior:
                self._withdrawn.add(prior)

        expected_fire = sample.valid and sample.ready
        self._require("A handshake fact", expected_fire, sample.observed_fire)
        expected_identity = sample.identity if expected_fire else None
        self._require("accepted input identity", expected_identity, sample.observed_identity)

        if expected_fire:
            identity = sample.identity
            if identity in self._accepted:
                raise AProtocolModelError(f"duplicate A acceptance for {identity}")
            if identity in self._withdrawn:
                raise AProtocolModelError(f"stale A identity accepted after withdrawal: {identity}")
            self._accepted.add(identity)
            self._accepted_order.append(identity)
            self._previous_unaccepted = None
            return identity

        self._previous_unaccepted = sample.identity if sample.valid else None
        return None

    def _require(self, label, expected, observed):
        if expected != observed:
            raise AProtocolModelError(
                f"{label}: expected {expected!r}, observed {observed!r}"
            )
