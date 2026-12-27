import pytest
from suites.backend.ctrl.testbenches.perf_events_module.transactions import Write


async def close(env, expected, count):
    await Write(0, 0, 0).send(env, expected)
    env.finish(count + 1)


@pytest.mark.scenario("S-RESET")
async def test_reset(perf_events_module_env, perf_events_module_check):
    env = perf_events_module_env
    ut_check = perf_events_module_check
    await Write(0, 1, 7).send(env, 7)
    value = await Write(1, 1, 2**64 - 1).send(env, 0)
    ut_check("M-RESET-0", expected=0, actual=value)
    released = await Write(0, 0, 1).send(env, 0)
    ut_check("M-RESET-1", expected=0, actual=released)
    await close(env, 0, 3)


@pytest.mark.scenario("S-DATA")
async def test_data(perf_events_module_env, perf_events_module_check):
    env = perf_events_module_env
    ut_check = perf_events_module_check
    words = [0, (63 << 58) | (2**40 - 1)]
    words.extend(1 << i for i in range(64) if i < 40 or i >= 58)
    for word in words:
        result = await Write(0, 1, word).send(env, word)
        ut_check("M-DATA-0", expected=word % 2**40, actual=result % 2**40)
        ut_check("M-DATA-1", expected=word >> 58, actual=result >> 58)
    await close(env, words[-1], len(words))


@pytest.mark.scenario("S-MASK")
async def test_mask(perf_events_module_env, perf_events_module_check):
    env = perf_events_module_env
    ut_check = perf_events_module_check
    neighbor = (1 << 58) | (4 << 50)
    for reserved in range(8):
        result = await Write(0, 1, neighbor | reserved << 55).send(env, neighbor)
        ut_check("M-MASK-0", expected=0, actual=(result >> 55) & 7)
        ut_check("M-MASK-1", expected=neighbor, actual=result)
    await close(env, neighbor, 8)


def pack(fields):
    return sum(code << (40 + 5 * slot) for slot, code in enumerate(fields))


@pytest.mark.scenario("S-OP")
async def test_op(perf_events_module_env, perf_events_module_check):
    env = perf_events_module_env
    ut_check = perf_events_module_check
    previous = [1, 2, 4]
    await Write(0, 1, pack(previous)).send(env, pack(previous))
    patterns = [[4 if mask & (1 << i) else (3, 31, 5)[i] for i in range(3)]
                for mask in range(8)]
    patterns.extend([n, (n+1)%32, (n+2)%32] for n in range(32))
    for index, fields in enumerate(patterns, 1):
        for slot, code in enumerate(fields):
            if code in {0, 1, 2, 4}:
                previous[slot] = code
        expected = pack(previous) | index
        result = await Write(0, 1, pack(fields) | index).send(env, expected)
        for slot, code in enumerate(fields):
            actual = result >> (40 + 5 * slot) & 31
            if code in {0, 1, 2, 4}:
                ut_check("M-OP-0", expected=code, actual=actual)
            else:
                ut_check("M-OP-1", expected=previous[slot], actual=actual)
    await close(env, expected, len(patterns) + 1)


@pytest.mark.parametrize("perf_events_module_env", ["cold"], indirect=True)
@pytest.mark.scenario("S-RESET")
async def test_cold(perf_events_module_env, perf_events_module_check):
    """Start unreset with no clock, then check reset and write suppression."""
    env = perf_events_module_env
    ut_check = perf_events_module_check
    first = await Write(0, 0, 0).send(env, 0)
    ut_check("M-RESET-0", expected=0, actual=first)
    await Write(0, 1, 42).send(env, 42)
    actual = await Write(1, 1, 3).send(env, 0)
    ut_check("M-RESET-1", expected=0, actual=actual)
    await close(env, 0, 3)
