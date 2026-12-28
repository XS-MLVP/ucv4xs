"""Single-slot observations on the generated RTL."""
import pytest

from suites.backend.int_region.testbenches.connect_variant_4.transactions import Beat, transfer


A = (1, 2, 1, 0, 1, 3, 0x1234, 0xCAFE, 1 << 63, 1, 0x81, 0, 0xFE)
BITS = (32, 12, 1, 1, 1, 3, 64, 64, 64, 1, 8, 1, 8)


@pytest.mark.api
@pytest.mark.scenario("S-LOAD")
async def test_transfer(connect_variant_4_env):
    """One input snapshot must reappear intact at edge one and drain once."""
    env = connect_variant_4_env
    result = await transfer(env, A)
    assert (result.cycle, result.valid, result.data) == (1, 1, A)
    assert result.widths == BITS
    assert env.input_widths == (1,) * 4 + BITS


B = tuple(((1 << w) - 1) ^ v for w, v in zip(BITS, A))


@pytest.mark.scenario("S-RESET")
async def test_reset(connect_variant_4_env):
    """Reset live A between edges and require immediate and persistent invalidity."""
    env = connect_variant_4_env
    await env.run([Beat(A), Beat(reset=True), Beat()])


@pytest.mark.scenario("S-LOAD")
async def test_load(connect_variant_4_env):
    """Consume A with B arriving, require B that edge then drain exactly once."""
    env = connect_variant_4_env
    ones = tuple((1 << width) - 1 for width in BITS)
    zero = (0,) * 13
    await env.run([Beat(A), Beat(B, pop=True), Beat(ones, pop=True),
                   Beat(zero, pop=True), Beat(pop=True), Beat()])


@pytest.mark.scenario("S-HOLD")
async def test_hold(connect_variant_4_env):
    """Change idle inputs twice, require A until consumption and an empty tail."""
    env = connect_variant_4_env
    await env.run([Beat(), Beat(A), Beat(noise=B), Beat(noise=(0,) * 13),
                   Beat(pop=True), Beat()])


@pytest.mark.scenario("S-POP")
async def test_pop(connect_variant_4_env):
    """Consume A alone and require two consecutive empty observations."""
    env = connect_variant_4_env
    await env.run([Beat(A), Beat(pop=True), Beat(), Beat()])


@pytest.mark.scenario("S-FLUSH")
async def test_flush(connect_variant_4_env):
    """Flush A across write and pop controls, require no output or revival."""
    env = connect_variant_4_env
    beats = []
    for pop in (False, True):
        for packet in ((), B):
            beats.extend([Beat(A), Beat(packet, pop=pop, flush=True), Beat()])
    await env.run(beats)


@pytest.mark.scenario("S-RESET")
async def test_delayed_reset(connect_variant_4_env):
    """Start low without consuming power-up data, then reset and check no revival."""
    env = connect_variant_4_env
    await env.run([Beat(), Beat(A), Beat(reset=True), Beat()], delayed_reset=True)
