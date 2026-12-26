import random

import pytest

from suites.memblock.dcache.testbenches.duplicated_tag_array.model.ucagent import TagMemoryModel


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-VISIBILITY")
async def test_random_legal_write_read_visibility(uca_duplicated_tag_array_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    for _ in range(6):
        idx = rng.randrange(256)
        way_en = rng.randrange(16)
        tag = rng.getrandbits(36)
        await uca_duplicated_tag_array_env.write(idx, way_en, tag)
        model.write(idx, way_en, tag)
    for _ in range(6):
        port = rng.randrange(4)
        idx = rng.randrange(256)
        result = await uca_duplicated_tag_array_env.read(port, idx)
        ut_check("M-WRITE-VISIBLE", expected=list(model.read(idx)), actual=list(result.words))


@pytest.mark.random
@pytest.mark.scenario("S-READ-CONSIST")
async def test_random_legal_replica_reads(uca_duplicated_tag_array_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    for _ in range(6):
        idx = rng.randrange(256)
        way_en = rng.randrange(16)
        tag = rng.getrandbits(36)
        await uca_duplicated_tag_array_env.write(idx, way_en, tag)
        model.write(idx, way_en, tag)
    for _ in range(4):
        idx = rng.randrange(256)
        results = await uca_duplicated_tag_array_env.read_ports([(0, idx), (1, idx), (2, idx), (3, idx)])
        expected = [list(model.read(idx)) for _ in range(4)]
        actual = [list(result.words) for result in results]
        ut_check("M-READ-PORT-EQUAL", expected=expected, actual=actual)
