import pytest
from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.transactions import OffsetAPI


@pytest.mark.api
@pytest.mark.scenario("S-BYTE")
def test_wrap(get_e8_offset_in_vreg_env):
    env = get_e8_offset_in_vreg_env
    api = OffsetAPI(env)
    api.send(4, 3, 12)
    api.send(4, 4, 0)
    assert env.output_width == 4
    api.finish(2)


@pytest.mark.scenario("S-BYTE")
def test_slots(get_e8_offset_in_vreg_env, get_e8_offset_in_vreg_check):
    """独热全索引按槽起点逐笔比较，复送后共513次。"""
    env = get_e8_offset_in_vreg_env
    ut_check = get_e8_offset_in_vreg_check
    from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.model import position

    api = OffsetAPI(env)
    vectors = [(w, i) for i in range(128) for w in (1, 2, 4, 8)]
    for width, index in vectors + vectors[:1]:
        expected = position(width, index)
        actual = api.send(width, index, expected)
        ut_check("M-BYTE", expected=expected, actual=actual)
    api.finish(513)


@pytest.mark.scenario("S-PROBE")
def test_replay(get_e8_offset_in_vreg_env, get_e8_offset_in_vreg_check):
    """零选与多选仅压力测试，逆序核对1536对稳定结果。"""
    env = get_e8_offset_in_vreg_env
    ut_check = get_e8_offset_in_vreg_check
    api = OffsetAPI(env)
    first = {(m, i): api.send(m, i, None)
             for i in range(128) for m in range(16) if m.bit_count() != 1}
    for (mask, index), expected in reversed(first.items()):
        actual = api.send(mask, index, expected)
        ut_check("M-REPLAY", expected=expected, actual=actual)
    api.finish(3072)
