from itertools import product

from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import Command, Returns, TARGETS


def tagged_returns(tag, ack=0):
    return Returns(ack, tuple((1 << (target.data_bits - 1)) | (tag << 5) | index
                              for index, target in enumerate(TARGETS)))


async def test_smoke(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    cycle = mbist_pipe_frontend.cycle
    first = await cycle(Command(221, request=True, read=True, read_address=1023))
    assert first.children[10].read_address == 1023 and first.ack == 0
    second = await cycle(Command(221, request=True), tagged_returns(1, 1 << 10))
    assert second.data == (1 << 111) | 42 and second.ack == 1
    assert second.children[10].read_address == 1023 and not second.children[10].read
    third = await cycle(Command(), tagged_returns(2, 1 << 10))
    assert third.data == second.data and third.ack == 0


async def test_all_routes_and_widths(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    for array, write in product(range(246), (False, True)):
        pattern = array + 1
        command = Command(array, request=True, read=not write, write=write,
                          address=1023 - array, read_address=512 + array,
                          mask=(1 << 76) - pattern, data=(1 << 192) - pattern * 391)
        await mbist_pipe_frontend.cycle(command, tagged_returns(pattern, 1 << (array % 15)))
    mbist_pipe_frontend.require_all_routes()


async def test_transition_between_registered_and_direct(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    cycle = mbist_pipe_frontend.cycle
    await cycle(Command(2, request=True, read=True))
    direct = Command(245, request=True, read=True)
    mixed = await cycle(direct, tagged_returns(4))
    assert mixed.data == (1 << 137) | (1 << 191) | 159
    current = await cycle(direct, tagged_returns(5))
    assert current.data == (1 << 191) | 190
    await cycle(Command(0, request=True), tagged_returns(6))
    await cycle(Command(0, request=True), tagged_returns(7))
    await mbist_pipe_frontend.reset()
    await cycle(Command(0, request=True))


async def test_request_and_ack_matrix(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    for request, ack in product((False, True), (0, 32767, *(1 << index for index in range(15)))):
        result = await mbist_pipe_frontend.cycle(Command(230, request=request), Returns(ack))
        assert result.ack == int(request and bool(ack))


async def test_isolated_response_patterns(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    for index, target in enumerate(TARGETS):
        command = Command(target.arrays.start, request=True, read=True)
        await mbist_pipe_frontend.cycle(command)
        full = (1 << target.data_bits) - 1
        for pattern in (full, 0, full // 3, (full // 3) << 1):
            returns = [0] * len(TARGETS)
            returns[index] = pattern
            observed = await mbist_pipe_frontend.cycle(command, Returns(data=tuple(returns)))
            assert observed.data == pattern


async def test_broadcast_walk_and_clear(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    for bit in range(192):
        await mbist_pipe_frontend.cycle(Command(245, request=True, broadcast=True, write=True,
                                               address=1 << (bit % 10), read_address=1023,
                                               mask=1 << (bit % 76), data=1 << bit))
    for array in (170, 85, 0):
        await mbist_pipe_frontend.cycle(Command(array, request=True, broadcast=True, write=True))
    await mbist_pipe_frontend.cycle(Command(245, request=True))
    await mbist_pipe_frontend.cycle(Command())


async def test_unmapped_and_control_stress(mbist_pipe_frontend):
    await mbist_pipe_frontend.reset()
    await mbist_pipe_frontend.cycle(Command(12, request=True, write=True, address=511, data=31))
    for array in range(246, 256):
        await mbist_pipe_frontend.cycle(Command(array, request=True, read=True), tagged_returns(array))
    for controls in product((False, True), repeat=4):
        await mbist_pipe_frontend.cycle(Command(255, *controls, address=1023, data=42), tagged_returns(3))
    await mbist_pipe_frontend.cycle(Command(0, request=True, read=True))
