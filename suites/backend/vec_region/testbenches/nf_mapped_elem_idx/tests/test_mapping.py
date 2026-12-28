import pytest


@pytest.mark.api
@pytest.mark.scenario("S-MAP")
async def test_api(nf_mapped_elem_idx_env):
    env = nf_mapped_elem_idx_env
    async def exercise(bus):
        result = await bus.evaluate(0, 1)
        assert result.widths == (8,) * 16
        assert result.ranges[-1] == (112, 128)

    await env.run(exercise)


@pytest.mark.scenario("S-MAP")
async def test_domain(nf_mapped_elem_idx_env):
    """Check all one-hot ranges by expansion at settle, revisit pressure pairs."""
    env = nf_mapped_elem_idx_env
    async def exercise(bus):
        seen = {}
        for nf in range(8):
            for oh in range(16):
                pressure = oh not in (1, 2, 4, 8)
                seen[nf, oh] = await bus.evaluate(nf, oh, pressure=pressure)
        for nf, oh in sorted(seen, key=lambda pair: pair[::-1], reverse=True):
            pressure = oh not in (1, 2, 4, 8)
            assert await bus.evaluate(nf, oh, pressure=pressure) == seen[nf, oh]
        for pair in [(0, 1), (7, 8), (0, 1)]:
            assert await bus.evaluate(*pair) == seen[pair]

    await env.run(exercise)
