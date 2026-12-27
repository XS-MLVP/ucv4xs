import pytest
from toffee import ScoreboardMismatch
from suites.backend.int_region.testbenches.connect_variant_1.model import Slot
from suites.backend.int_region.testbenches.connect_variant_1.transactions import Beat
from suites.backend.int_region.testbenches.connect_variant_1.checker import compare


@pytest.mark.selftest
@pytest.mark.envcheck
def test_identity(connect_variant_1_check):
    """A then B, one retirement per item. Reject stale or missing B."""
    ut_check = connect_variant_1_check
    a, b = (0,) * 17, (1,) * 17
    slot = Slot()
    slot.accept(Beat(a, valid=True))
    slot.accept(Beat(b, valid=True, fire=True))
    assert slot.pending == [b]
    compare(ut_check, "SWAP", slot.pending, 1, b)
    for i in range(17):
        wrong = list(b)
        wrong[i] = 0
        with pytest.raises(ScoreboardMismatch, match="M-SWAP-DATA"):
            compare(ut_check, "SWAP", slot.pending, 1, tuple(wrong))
    with pytest.raises(ScoreboardMismatch, match="M-SWAP-VALID"):
        compare(ut_check, "SWAP", slot.pending, 0, ())
    slot.accept(Beat(flush=True))
    assert not slot.pending
    compare(ut_check, "FLUSH", [], 0, ())
    with pytest.raises(ScoreboardMismatch, match="M-FLUSH-VALID"):
        compare(ut_check, "FLUSH", [], 1, b)
