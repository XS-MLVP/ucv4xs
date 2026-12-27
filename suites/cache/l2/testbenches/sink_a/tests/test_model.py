"""Fixed abstract protocol samples for the independent A model.

These samples qualify protocol accounting only. They contain no SinkA payload
vectors and do not establish legal producer encodings at the physical cut.
"""

import pytest

from suites.cache.l2.testbenches.sink_a.model import ABeatObservation, AProtocolModelError


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


def sample(valid, ready, identity=None, *, fire=False, accepted_identity=None):
    return ABeatObservation(valid, ready, identity, fire, accepted_identity)


def test_four_valid_ready_sampling_classes(sink_a_a_beat_model):
    assert sink_a_a_beat_model.observe(sample(False, False)) is None
    assert sink_a_a_beat_model.observe(sample(False, True)) is None
    assert sink_a_a_beat_model.observe(sample(True, False, "X")) is None
    assert sink_a_a_beat_model.accepted_identities == ()
    assert sink_a_a_beat_model.observe(sample(True, True, "Y", fire=True, accepted_identity="Y")) == "Y"

    assert sink_a_a_beat_model.accepted_identities == ("Y",)


def test_repeated_wait_then_one_acceptance(sink_a_a_beat_model):
    assert sink_a_a_beat_model.observe(sample(True, False, "X")) is None
    assert sink_a_a_beat_model.observe(sample(True, False, "X")) is None
    assert sink_a_a_beat_model.accepted_identities == ()
    assert sink_a_a_beat_model.observe(sample(True, True, "X", fire=True, accepted_identity="X")) == "X"

    assert sink_a_a_beat_model.accepted_identities == ("X",)


def test_withdrawal_records_zero_acceptances(sink_a_a_beat_model):
    assert sink_a_a_beat_model.observe(sample(True, False, "X")) is None
    assert sink_a_a_beat_model.observe(sample(False, True)) is None

    assert sink_a_a_beat_model.accepted_identities == ()


def test_replacement_accepts_only_new_identity_y(sink_a_a_beat_model):
    assert sink_a_a_beat_model.observe(sample(True, False, "X")) is None
    assert sink_a_a_beat_model.observe(sample(True, False, "Y")) is None
    assert sink_a_a_beat_model.accepted_identities == ()
    assert sink_a_a_beat_model.observe(sample(True, True, "Y", fire=True, accepted_identity="Y")) == "Y"

    assert sink_a_a_beat_model.accepted_identities == ("Y",)


@pytest.mark.parametrize(
    "history,accepted_before_fault,diagnostic",
    [
        (
            (sample(True, False, "X", fire=True, accepted_identity="X"),),
            (),
            "A handshake fact: expected False, observed True",
        ),
        (
            (
                sample(True, False, "X"),
                sample(True, True, "Y", fire=True, accepted_identity="X"),
            ),
            (),
            "accepted input identity: expected 'Y', observed 'X'",
        ),
        (
            (
                sample(True, False, "X"),
                sample(False, True),
                sample(True, True, "X", fire=True, accepted_identity="X"),
            ),
            (),
            "stale A identity accepted after withdrawal: X",
        ),
        (
            (
                sample(True, True, "Y", fire=True, accepted_identity="Y"),
                sample(True, True, "Y", fire=True, accepted_identity="Y"),
            ),
            ("Y",),
            "duplicate A acceptance for Y",
        ),
    ],
    ids=["premature-count", "stale-identity", "stale-after-withdrawal",
         "duplicate-acceptance"],
)
def test_representative_accounting_faults_are_rejected(
    sink_a_a_beat_model, history, accepted_before_fault, diagnostic,
):
    for observation in history[:-1]:
        sink_a_a_beat_model.observe(observation)
    assert sink_a_a_beat_model.accepted_identities == accepted_before_fault

    with pytest.raises(AProtocolModelError) as error:
        sink_a_a_beat_model.observe(history[-1])

    assert str(error.value) == diagnostic
    assert sink_a_a_beat_model.accepted_identities == accepted_before_fault
