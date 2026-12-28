import pytest

from suites.backend.ctrl.testbenches.h_perf_counter.checker import Pending
from suites.backend.ctrl.testbenches.h_perf_counter.transactions import Event
from suites.backend.ctrl.testbenches.h_perf_counter.model import predict


@pytest.mark.selftest
@pytest.mark.envcheck
def test_observation():
    event = Event(1, (63,) + (0,) * 25)
    assert predict(event) == 63
    snapshots = []

    class Capture:
        def sample(self, word, actual, first):
            snapshots.append((word, actual, first))

    def replay(values):
        pending = Pending()
        pending.accept(1, event)
        pending.accept(2, Event())
        for edge, value in enumerate(values, 4):
            pending.compare(edge, value, None, None, Capture())
        pending.finish(2)

    replay([63, 0])
    assert snapshots == [(1, 63, True), (0, 0, False)]
    with pytest.raises(AssertionError) as flipped:
        replay([31, 0])
    assert flipped.value.args[0] == (4, event, 63, 31)
    assert snapshots[-1] == (1, 31, True)
    with pytest.raises(AssertionError) as reordered:
        replay([0, 63])
    assert reordered.value.args[0] == (4, event, 63, 0)
    with pytest.raises(AssertionError) as missing:
        replay([63])
    assert missing.value.args[0][0] == 1
