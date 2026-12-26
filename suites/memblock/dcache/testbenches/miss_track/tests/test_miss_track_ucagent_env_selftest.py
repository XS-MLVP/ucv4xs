"""Environment self-checks: real DUT path, independent model, positive/negative compare."""
from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_query_compare_good_and_bad(uca_miss_track_env, ut_check):
    """A known empty-table query is 1; copying it with one wrong output must fail."""
    outcome = await uca_miss_track_env.query(0x1000, lane=0, context="selftest empty query")
    assert outcome.expected[0] == 1
    assert outcome.actual[0] == 1
    uca_miss_track_env.check("M-QUERY-MISS-EMPTY", expected=1, actual=outcome.actual[0])
    with pytest.raises(ScoreboardMismatch, match="M-QUERY-MISS-EMPTY"):
        uca_miss_track_env.check("M-QUERY-MISS-EMPTY", expected=1, actual=0)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_install_then_query_roundtrip(uca_miss_track_env, ut_check):
    """Install -> query uses the independent model and detects a single-bit error."""
    va, pa_way = 0x4000, 0x1
    await uca_miss_track_env.install_event(va, way=pa_way, context="selftest install")
    outcome = await uca_miss_track_env.query(va, lane=0, context="selftest hit query")
    assert outcome.expected[0] == 0
    assert outcome.actual[0] == 0
    uca_miss_track_env.check("M-QUERY-UNIQUE-HIT", expected=0, actual=outcome.actual[0])
    with pytest.raises(ScoreboardMismatch, match="M-QUERY-UNIQUE-HIT"):
        uca_miss_track_env.check("M-QUERY-UNIQUE-HIT", expected=0, actual=1)
