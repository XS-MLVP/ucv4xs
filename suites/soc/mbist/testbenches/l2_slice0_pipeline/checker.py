"""Discharge explicit observation obligations before crediting functional bins."""

from toffee import Scoreboard, ScoreboardMismatch

from .coverage import ComparedSnapshot, FunctionalCoverage, INPUTS, OUTPUTS, REQUIRED_OUTPUTS
from .model import LeafModel
from .transactions import Command, LeafObservation, Payload, Phase


class ObservationError(AssertionError):
    """A sample had the wrong phase, identity or field set."""


class IncompleteObservations(ObservationError):
    """At least one scheduled leaf observation never compared successfully."""


def _decode_child(outputs, route: int) -> Command:
    prefix = f"toNextPipeline_{route}_"
    return Command(
        array=outputs[prefix + "array"],
        broadcast=outputs[prefix + "all"],
        request=outputs[prefix + "req"],
        write_enable=outputs[prefix + "writeen"],
        read_enable=outputs[prefix + "readen"],
        payload=Payload(
            write_address=outputs[prefix + "addr"],
            read_address=outputs[prefix + "addr_rd"],
            byte_enable=outputs[prefix + "be"],
            write_data=outputs[prefix + "indata"],
        ),
    )


class LeafChecker:
    """Check accepted pin levels and the first complete sample for each phase.

    Keys identify bench observations. The public leaf has no target-accept,
    commit or upstream-consume event to use as a product obligation.
    """

    def __init__(self, *, capture: bool, model=None):
        self._model = LeafModel() if model is None else model
        self._scoreboard = Scoreboard("l2_slice0_pipeline leaf comparison")
        self.coverage = FunctionalCoverage(capture=capture)
        self._outstanding = set()
        self._latest_occurrence = 0
        self._word_defined = False

    def expect(self, *identities):
        occurrences = [identity.occurrence for identity in identities]
        next_occurrences = list(
            range(
                self._latest_occurrence + 1,
                self._latest_occurrence + 1 + len(identities),
            )
        )
        if not identities or occurrences != next_occurrences:
            raise ObservationError(
                f"duplicate or out-of-order obligations {identities!r}"
            )
        self._outstanding.update(identities)
        self._latest_occurrence = occurrences[-1]

    def observe(self, identity, driven, sample, *, before=None) -> LeafObservation:
        if identity not in self._outstanding:
            raise ObservationError(f"unexpected or duplicate observation {identity!r}")
        first = min(self._outstanding, key=lambda item: item.occurrence)
        if identity != first:
            raise ObservationError(
                f"out-of-order observation {identity!r}, next is {first!r}"
            )
        edge = identity.phase is Phase.EDGE
        if (
            sample.clock != int(edge)
            or (before is not None) != edge
            or (edge and before.clock != 0)
        ):
            raise ObservationError(
                f"{identity!r}: unexpected clock/observation phase "
                f"(clock={sample.clock})"
            )
        if sample.inputs.keys() != INPUTS or sample.outputs.keys() != OUTPUTS:
            raise ObservationError(f"{identity!r}: sample did not include all leaf pins")

        observed_inputs = before.inputs if edge else sample.inputs
        drive_levels = dict(driven)
        try:
            self._scoreboard.check(
                expected=drive_levels, actual=dict(observed_inputs)
            )
            if edge:
                self._scoreboard.check(
                    expected=drive_levels, actual=dict(sample.inputs)
                )

            # Check the prediction's field set independently of the predicted
            # values. The first active edge defines the read word, including an
            # empty-route zero.
            word_defined = self._word_defined or (
                edge
                and (
                    drive_levels["mbist_all"]
                    or (
                        drive_levels["mbist_req"]
                        and 0x11 <= drive_levels["mbist_array"] <= 0x22
                    )
                )
            )
            compared = OUTPUTS if word_defined else REQUIRED_OUTPUTS
            expected = self._model.predict(identity.phase, drive_levels)
            if expected.keys() != compared:
                raise ObservationError(
                    f"{identity!r}: unexpected model fields "
                    f"{sorted(expected.keys() ^ compared)}"
                )
            self._scoreboard.check(
                expected=expected,
                actual={name: sample.outputs[name] for name in expected},
            )
        except ScoreboardMismatch as error:
            error.add_note(f"leaf observation {identity!r}")
            raise

        self._word_defined = bool(word_defined)
        self._outstanding.remove(identity)
        if identity.phase is not Phase.BEFORE_EDGE:
            self.coverage.sample_compared(
                ComparedSnapshot(
                    identity.coverage_key,
                    identity.edge,
                    identity.phase.value,
                    observed_inputs,
                    sample.outputs,
                    compared,
                )
            )
        return LeafObservation(
            identity,
            _decode_child(sample.outputs, 0),
            _decode_child(sample.outputs, 1),
            sample.outputs["mbist_ack"],
            sample.outputs["mbist_outdata"] if word_defined else None,
        )

    def finish(self):
        if self._outstanding:
            pending = sorted(self._outstanding, key=lambda item: item.occurrence)
            raise IncompleteObservations(f"unsettled leaf observations: {pending!r}")


__all__ = [
    "IncompleteObservations",
    "LeafChecker",
    "ObservationError",
]
