"""Check the local L2Cache return oracle against fixed input histories."""

import pytest

from ..transactions import Feedback

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# S-RETURN-OLD in the verification spec, public-292ba8ef6 / DefaultConfig.
# These values characterize a scheduled return at the local port cut.
WIDE = (1 << 201) | 0xA7
NARROW_1 = (1 << 147) | 0xB9
NARROW_2 = (1 << 147) | 0xC3
NARROW_3 = (1 << 147) | 0xDA
NARROW_4 = (1 << 147) | 0xED
NARROW_MASK = (1 << 148) - 1
PEERS = (
    Feedback(0, WIDE),
    Feedback(0, NARROW_1),
    Feedback(0, NARROW_2),
    Feedback(0, NARROW_3),
    Feedback(0, NARROW_4),
)


def assert_answer(value, expected, label):
    assert value == expected, f'{label}: expected {expected:#066x}, got {value:#066x}'


def reject_wrong_answer(value, expected, rule):
    with pytest.raises(AssertionError, match=rule) as mismatch:
        assert_answer(value, expected, rule)
    print(f'Rejected {mismatch.value}')


def test_zero_feedback(reference_model):
    actual = reference_model(previous_lane=0, feedback=(Feedback(0, 0),) * 5)
    assert_answer(actual, 0, 'all-zero feedback')
    print(f'Accepted all-zero feedback: {actual:#066x}')


@pytest.mark.parametrize(
    ('previous_lane', 'new_lane', 'expected'),
    [(0, 1, WIDE), (1, 0, NARROW_1)],
    ids=['0-to-1', '1-to-0'],
)
def test_edge_uses_previous_lane(reference_model, previous_lane, new_lane, expected):
    actual = reference_model(previous_lane=previous_lane, feedback=PEERS)
    assert_answer(actual, expected, f'old physical lane {previous_lane}')
    print(f'Accepted old physical lane {previous_lane}: {actual:#066x}')
    reject_wrong_answer(PEERS[new_lane].outdata, expected, f'new physical lane {new_lane}')


@pytest.mark.parametrize(
    ('lane', 'expected'),
    [(1, NARROW_1), (2, NARROW_2), (3, NARROW_3), (4, NARROW_4)],
    ids=['lane1', 'lane2', 'lane3', 'lane4'],
)
def test_narrow_feedback_zero_extends(reference_model, lane, expected):
    true_input = PEERS[lane].outdata
    actual = reference_model(previous_lane=lane, feedback=PEERS)
    assert_answer(actual, expected, 'zero extension')
    assert actual >> 148 == 0
    print(f'Accepted lane {lane} with bits 255:148 zero: {actual:#066x}')

    sign_extended = true_input + ((1 << 256) - (1 << 148))
    reject_wrong_answer(sign_extended, expected, '148-bit sign extension')

    stale_high_bits = WIDE & ~NARROW_MASK
    reject_wrong_answer(stale_high_bits | true_input, expected, 'stale wide high bits')


def test_wide_feedback_keeps_bit_255(reference_model):
    wide_input = (1 << 255) | 0xD2
    peers = (Feedback(0, wide_input), *PEERS[1:])
    actual = reference_model(previous_lane=0, feedback=peers)
    assert_answer(actual, wide_input, 'full 256-bit feedback')
    print(f'Accepted lane 0 with bit 255 set: {actual:#066x}')

    reject_wrong_answer(wide_input & NARROW_MASK, wide_input, 'truncation to 148 bits')
    reject_wrong_answer(wide_input & ((1 << 255) - 1), wide_input, 'truncation to 255 bits')
