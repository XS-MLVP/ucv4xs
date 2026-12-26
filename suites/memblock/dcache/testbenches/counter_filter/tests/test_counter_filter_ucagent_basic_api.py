import pytest

from suites.memblock.dcache.testbenches.counter_filter.env.ucagent import LoadRequest, QueryRequest


@pytest.mark.api
@pytest.mark.scenario("S-RESET-EMPTY")
async def test_basic_reset_enqueue_query_api(uca_counter_filter_env):
    await uca_counter_filter_env.reset()
    assert uca_counter_filter_env.check_widths() == (1, 1, 1)
    empty = await uca_counter_filter_env.query(
        [QueryRequest(0x5A, 2), QueryRequest(0x00, 0, False), QueryRequest(0xFF, 3)],
        matrix_id="M-RESET-EMPTY",
        reset_mode="long_reset",
    )
    assert empty.hits == (0, 0, 0)
    accepted = await uca_counter_filter_env.enqueue([LoadRequest(0x5A, 2)])
    assert accepted.occupancy == 1
    hit = await uca_counter_filter_env.query(
        [QueryRequest(0x5A, 2), QueryRequest(0x5A, 3), QueryRequest(0x5A, 2, False)],
        matrix_id="M-RESET-EMPTY",
    )
    assert hit.hits == (1, 0, 0)
    await uca_counter_filter_env.drain(4)
    miss = await uca_counter_filter_env.query([QueryRequest(0x5A, 2)], matrix_id="M-RESET-EMPTY")
    assert miss.hits == (0, 0, 0)
    assert await uca_counter_filter_env.finish() == 0


@pytest.mark.api
@pytest.mark.scenario("S-QUERY-PORTS")
async def test_basic_query_ports_api(uca_counter_filter_env):
    await uca_counter_filter_env.reset()
    await uca_counter_filter_env.enqueue(
        [LoadRequest(0x20, 0), LoadRequest(0x21, 1), LoadRequest(0x22, 2)]
    )
    hits = await uca_counter_filter_env.query(
        [QueryRequest(0x20, 0), QueryRequest(0x21, 1), QueryRequest(0x22, 2)],
        matrix_id="M-QUERY-INDEPENDENT",
    )
    assert hits.hits == (1, 1, 1)
    mixed = await uca_counter_filter_env.query(
        [QueryRequest(0x20, 0), QueryRequest(0x99, 3), QueryRequest(0x21, 1, False)],
        matrix_id="M-QUERY-INVALID",
    )
    assert mixed.hits == (1, 0, 0)
    await uca_counter_filter_env.drain(4)
    assert await uca_counter_filter_env.finish() == 0
