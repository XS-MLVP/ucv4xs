"""Basic transaction API tests on the real MissTrack DUT."""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-QUERY-MISS")
async def test_basic_empty_table_query_candidate(uca_miss_track_env, ut_check):
    """Empty-table S0 query returns candidate 1 in the next-cycle sample."""
    outcome = await uca_miss_track_env.query(0x1000, lane=0, context="api empty query")
    uca_miss_track_env.check("M-QUERY-MISS-EMPTY", expected=outcome.expected, actual=outcome.actual)


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-QUERY-UNIQUE")
async def test_basic_install_then_unique_hit(uca_miss_track_env, ut_check):
    """Install a single-way line, then observe io_spec=0 for the same vline."""
    va = 0x4000
    await uca_miss_track_env.install_event(va, way=0x1, context="api install")
    outcome = await uca_miss_track_env.query(va, lane=0, context="api unique query")
    uca_miss_track_env.check("M-QUERY-UNIQUE-HIT", expected=outcome.expected, actual=outcome.actual)
