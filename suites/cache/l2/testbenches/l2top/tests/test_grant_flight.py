"""Exercise the TileLink GrantAck ownership window on the registered L2Top."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_grant_flight
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.cache_stream import GrantFlightMonitor
from .test_chi_coherence_replay import bound_outer_projection
from .test_serial_cache_data_paths import _templates


CASES = {
    "flight0": (
        False,
        "1ffac5b6cb2c1d6ad9bffe35d08b81c6f1d1767ea09cdb0f1bf9fe60688f9b1a",
        "77b4b776c5fe8a98e63dc7dba3036b2e369b6800b6a64f9807549128f2060412",
    ),
    "flight1": (
        True,
        "50556770c34fb153777403266fc39a3773087fcc4b76d5db3e1ef247cf2d3a87",
        "081306d0d83720bcee37af21ccd9ca788fc1da2aab84608f56a0396d5fc103a3",
    ),
}


@pytest.mark.parametrize("variant", CASES)
def test_grant_flight(l2top_reset_asserted_before_first_eval, record_property, variant):
    delayed, vector_sha, fst_sha = CASES[variant]
    edges = 1922
    changes = bound_outer_projection(
        "grant-flight-16-20261222", variant, vector_sha, fst_sha, edges, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = GrantFlightMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()

    def check(tl, slots):
        return check_grant_flight(tl, monitor.chi, monitor.routes, slots, _templates(), delayed=delayed)

    peak = check(monitor.tl, monitor.slots)
    tl = monitor.tl.copy()
    index = next(i for i, (_, _, channel, _) in enumerate(tl) if channel == "e")
    edge, lane, channel, (sink,) = tl[index]
    tl[index] = (edge, lane, channel, (sink ^ 1,))
    with pytest.raises(AssertionError, match="GrantAck sink"):
        check(tl, monitor.slots)

    slots = monitor.slots.copy()
    index = next(i for i, (_, _, insert, _) in enumerate(slots) if insert is not None)
    edge, occupied, (slot, source, set_index, tag), ack = slots[index]
    slots[index] = (edge, occupied, (slot ^ 1, source, set_index, tag), ack)
    with pytest.raises(AssertionError, match="allocation identity"):
        check(monitor.tl, slots)

    record_property("grant_peak", peak)
    print(f"{variant}: 17 grants, 34 GrantData beats, 17 E, 16 CHI fills, peak {peak}, all slots cleared")
