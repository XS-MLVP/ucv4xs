from copy import deepcopy

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent import (
    _channel_shape,
    _field_category,
    _shape,
    _valid_pattern,
    zero_bits,
    zero_stimulus,
)


SHAPE_DEF = CoverGroupDef(
    "selftest_shape",
    (
        CoverPointDef(
            "shape",
            {
                "zero": Bin.values("zero"),
                "ones": Bin.values("ones"),
                "walking": Bin.values("walking"),
                "random": Bin.values("random"),
            },
        ),
    ),
)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_positive_control(uca_miss_ready_gen_env):
    stimulus = zero_stimulus()
    stimulus["ch0"]["in_valid"] = 1
    stimulus["ch0"]["queryMQ_ready"] = 1
    stimulus["ch0"]["in_bits"]["addr"] = (1 << 47) | 0x5A5A
    actual = await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-001")
    assert actual == uca_miss_ready_gen_env._expected(stimulus)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_negative_control(uca_miss_ready_gen_env):
    stimulus = zero_stimulus()
    stimulus["ch0"]["in_valid"] = 1
    stimulus["ch0"]["queryMQ_ready"] = 1
    stimulus["ch0"]["in_bits"]["store_data"] = 1 << 300
    expected = uca_miss_ready_gen_env._expected(stimulus)
    uca_miss_ready_gen_env.compare(deepcopy(expected), expected, "M-001")
    wrong = deepcopy(expected)
    wrong["ch0"]["queryMQ_bits"]["store_data"] ^= 1 << 300
    with pytest.raises(ScoreboardMismatch, match="M-001"):
        uca_miss_ready_gen_env.compare(wrong, expected, "M-001")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_rejects_missing_field(uca_miss_ready_gen_env):
    stimulus = zero_stimulus()
    del stimulus["ch0"]["in_bits"]["store_data"]
    with pytest.raises(ValueError):
        uca_miss_ready_gen_env._validate(stimulus)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_classification_and_local_sampling():
    assert _shape(0, 512) == "zero"
    assert _shape((1 << 512) - 1, 512) == "ones"
    assert _shape(1 << 300, 512) == "walking"
    assert _shape(3, 512) == "random"
    assert _valid_pattern([0, 0, 0, 0]) == "none"
    assert _valid_pattern([1, 0, 0, 0]) == "single"
    assert _valid_pattern([1, 1, 0, 0]) == "multi"
    assert _valid_pattern([1, 1, 1, 1]) == "all_four"
    assert _field_category(0, "store_data") == "ch0_store_data"
    assert _field_category(1, "isSpecMiss") == "ch123_isSpecMiss"
    zero = zero_bits(0)
    assert _channel_shape(zero) == "zero"
    ones = {name: (1 << width) - 1 for name, width in env_bits(0).items()}
    assert _channel_shape(ones) == "ones"
    walking = zero_bits(0)
    walking["store_data"] = 1 << 400
    assert _channel_shape(walking) == "walking"
    random = zero_bits(0)
    random["store_data"] = 3
    assert _channel_shape(random) == "random"

    aux = SHAPE_DEF.instantiate("selftest.shape", capture=False)
    for value in (0, (1 << 512) - 1, 1 << 300, 3):
        aux.sample({"shape": _shape(value, 512)})
    aux.assert_coverage(100.0)


def env_bits(channel):
    from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent.bundle import channel_bits

    return channel_bits(channel)
