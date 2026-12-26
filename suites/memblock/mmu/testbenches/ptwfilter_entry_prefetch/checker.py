"""Independent comparison helpers for PTWFilterEntry_3.

Full observed values are always compared before any classification or coverage
step.  On a miss or without a response the two attribute flags are recorded but
not compared because their legal value is an open observation item
(OBS-FLAGS-MISS in docs/spec/design/PTWFilterEntry_3.md).
"""

from toffee import Scoreboard


_CYCLE_SCOREBOARD = Scoreboard("PTWFilterEntry_3.cycle-output")
_WIDTH_SCOREBOARD = Scoreboard("PTWFilterEntry_3.port-width")


def compare_cycle_outputs(expected, actual, *, scoreboard=None):
    """Compare one cycle's pre-edge outputs with the independent expectation.

    ``expected`` is an ``ExpectedCycle`` and ``actual`` is ``CycleOutputs``.
    Returns the compared expected/actual dictionaries for evidence.
    Raises ``ScoreboardMismatch`` at the first decisive difference.
    """
    sb = scoreboard if scoreboard is not None else _CYCLE_SCOREBOARD
    exp = {
        "io_ptw_req_0_valid": expected.ptw_req_valid,
        "io_refill": expected.refill,
    }
    act = {
        "io_ptw_req_0_valid": actual.ptw_req_valid,
        "io_refill": actual.refill,
    }
    if expected.ptw_req_valid:
        exp["io_ptw_req_0_bits_vpn"] = expected.ptw_req_vpn
        exp["io_ptw_req_0_bits_s2xlate"] = expected.ptw_req_s2xlate
        act["io_ptw_req_0_bits_vpn"] = actual.ptw_req_vpn
        act["io_ptw_req_0_bits_s2xlate"] = actual.ptw_req_s2xlate
    if expected.getGpa is not None:
        exp["io_getGpa"] = expected.getGpa
        exp["io_fromHwPrefetch"] = expected.fromHwPrefetch
        act["io_getGpa"] = actual.getGpa
        act["io_fromHwPrefetch"] = actual.fromHwPrefetch
    sb.check(expected=exp, actual=act)
    return exp, act


def compare_port_widths(expected_widths, actual_widths, *, scoreboard=None):
    """Compare specification widths against actual exported/sampled widths."""
    sb = scoreboard if scoreboard is not None else _WIDTH_SCOREBOARD
    exp = dict(expected_widths)
    act = {port: actual_widths[port] for port in expected_widths}
    sb.check(expected=exp, actual=act)
    return exp, act
