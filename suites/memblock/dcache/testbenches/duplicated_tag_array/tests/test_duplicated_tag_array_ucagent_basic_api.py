import pytest

from suites.memblock.dcache.testbenches.duplicated_tag_array.model.ucagent import TagMemoryModel


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-VISIBILITY")
async def test_basic_write_read_api(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    tag = 0x123456789
    write_result = await uca_duplicated_tag_array_env.write(0, 0xF, tag)
    model.write(0, 0xF, tag)
    assert write_result.accepted
    assert write_result.completed
    for port in range(4):
        result = await uca_duplicated_tag_array_env.read(port, 0)
        assert result.accepted
        assert result.completed
        ut_check("M-WRITE-VISIBLE", expected=list(model.read(0)), actual=list(result.words))
    assert uca_duplicated_tag_array_env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-READ-CONSIST")
async def test_basic_read_ports_api(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    tag = 0x123456789
    await uca_duplicated_tag_array_env.write(0, 0xF, tag)
    model.write(0, 0xF, tag)
    results = [await uca_duplicated_tag_array_env.read(port, 0) for port in range(4)]
    first = list(results[0].words)
    for result in results[1:]:
        ut_check("M-READ-PORT-EQUAL", expected=first, actual=list(result.words))
    assert uca_duplicated_tag_array_env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_basic_reset_read_api(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    result = await uca_duplicated_tag_array_env.read(0, 0)
    assert result.accepted
    assert result.completed
    ut_check("M-RESET-CLEAR", expected=[0, 0, 0, 0], actual=list(result.words))
    assert uca_duplicated_tag_array_env.finish()
