"""Replay the independent single-slot producer samples on real RTL."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mshr_ctl.checker import CleanProbeChecker
from suites.cache.l2.testbenches.mshr_ctl.model import expected_clean_probe
from suites.cache.l2.testbenches.mshr_ctl.transactions import CleanProbeReplay


@pytest.mark.parametrize("timing", ["fast", "slow"])
@pytest.mark.parametrize("projection", ["inner", "outer"])
def test_clean_probe(mshr_ctl_clean_probe, timing, projection):
    mshr_ctl_clean_probe.run(CleanProbeReplay(timing, projection))


@pytest.mark.parametrize("timing", ["fast", "slow"])
def test_clean_probe_stalled_public_delivery(mshr_ctl_clean_probe, timing):
    mshr_ctl_clean_probe.run(CleanProbeReplay(timing, "inner", stall_probe=True))


@pytest.mark.modelcheck
def test_clean_probe_stall_checker_controls():
    replay = CleanProbeReplay("fast", "inner", stall_probe=True)
    checker = CleanProbeChecker(replay)
    blocked = expected_clean_probe(replay, 1098)
    ready, *payload = blocked.probe_send
    checker._compare_probe(1097, expected_clean_probe(replay, 1097))
    with pytest.raises(AssertionError, match="C withheld"):
        checker.before_response(replay.ack_edge)
    with pytest.raises(AssertionError, match="consumer permission"):
        checker._compare_probe(1098, blocked)
    blocked = replace(blocked, probe_send=(0, *payload))
    checker._compare_probe(1098, blocked)
    with pytest.raises(AssertionError, match="disappeared"):
        checker._compare_probe(1099, replace(blocked, probe_send=None))
    checker._compare_probe(1099, blocked)
    accepted = replace(blocked, probe_send=(ready, *payload))
    with pytest.raises(AssertionError, match="public B payload"):
        checker._compare_probe(1100, replace(accepted, probe_send=(1, 6, 1, 0x20080100, 0)))
    checker._compare_probe(1100, accepted)
    checker.before_response(replay.ack_edge)
    with pytest.raises(AssertionError, match="duplicate public B"):
        checker._compare_probe(1101, accepted)


@pytest.mark.modelcheck
def test_clean_probe_checker_controls():
    replay = CleanProbeReplay("fast", "inner")
    checker = CleanProbeChecker(replay)
    mutations = {
        1096: ("allocation", (0, 8200, 12, 64)),  # stale source from generation 1
        1097: ("probe_enqueue", None),             # omitted internal transfer
        1098: ("probe_send", None),                # enqueue mistaken for delivery
        1103: ("cmo_wait", (1, 0, 1, 3)),          # update before the ack edge
        1122: ("active_line", (0, 8200, 0, 1)),    # missing retirement
    }
    for edge in range(12, replay.length):
        expected = expected_clean_probe(replay, edge)
        if edge in mutations:
            field, value = mutations[edge]
            with pytest.raises(AssertionError, match=f"edge {edge} {field}"):
                checker.compare(edge, replace(expected, **{field: value}))
        checker.compare(edge, expected)
    checker.finish()
