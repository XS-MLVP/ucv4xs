import pytest

from suites.soc.aia.testbenches.imsic.transactions import Access


def csr(slot, address, operation=None, data=0):
    return Access(address, 3 if slot == 0 else 1, slot >= 2, max(0, slot - 1), operation, data)


async def test_smoke(imsic):
    await imsic.cycle(Access(reset=True))
    await imsic.cycle(csr(0, 0x70, 1, 1))
    await imsic.cycle(csr(0, 0xC0, 1, 0x48))
    await imsic.notify(0, 6)
    assert (await imsic.cycle(csr(0, 0x80))).data == 0x40
    result = await imsic.cycle(csr(0, 0x80, 2, 8))
    assert result.top == (0x30003, 0, 0) and result.pending == 1
    assert (await imsic.cycle(Access(claims=1))).top[0] == 0x60006
    assert (await imsic.cycle(Access(claims=1))).pending == 0


async def test_indirect_csr_matrix(imsic):
    await imsic.cycle(Access(reset=True))
    for slot in range(9):
        for address in (0x70, 0x72, 0x80, 0x82, 0x84, 0x86, 0xC0, 0xC2, 0xC4, 0xC6):
            await imsic.cycle(csr(slot, address, 1, (1 << 64) - 1))
            readback = await imsic.cycle(csr(slot, address))
            assert readback.data == (1 if address == 0x70 else (1 << 64) - 1 - int(address in (0x80, 0xC0)))
            await imsic.cycle(csr(slot, address, 3, 0xAAAA_AAAA_AAAA_AAAA))
            await imsic.cycle(csr(slot, address, 2, 1 << (slot + 1)))
            await imsic.cycle(csr(slot, address))
            await imsic.cycle(csr(slot, address, 1, 0))
    imsic.require_matrix()


@pytest.mark.parametrize("slot", range(9))
async def test_file_routing_and_word_boundaries(imsic, slot):
    await imsic.cycle(Access(reset=True))
    await imsic.cycle(csr(slot, 0x70, 1, 1))
    for identity in (1, 63, 64, 127, 128, 191, 192, 255):
        offset = 2 * (identity // 64)
        mask = 1 << (identity % 64)
        await imsic.cycle(csr(slot, 0xC0 + offset, 2, mask))
        await imsic.notify(slot, identity)
        result = await imsic.cycle(csr(slot, 0x80 + offset))
        assert result.data == mask and result.pending == 1 << slot
        assert result.top[min(slot, 2)] == (identity << 16) | identity
        claimed = await imsic.cycle(Access(guest=max(slot - 1, 0), claims=1 << min(slot, 2)))
        assert claimed.pending == 0
        assert (await imsic.cycle(csr(slot, 0x80 + offset))).data == 0


async def test_threshold_priority_and_delivery(imsic):
    await imsic.cycle(Access(reset=True))
    for address, mask in ((0x80, 32), (0x86, 1 << 63), (0xC6, 1 << 63), (0xC0, 32)):
        await imsic.cycle(csr(1, address, 1, mask))
    result = await imsic.cycle(csr(1, 0x70))
    assert result.top[1] == 0x50005 and result.pending == 0
    await imsic.cycle(csr(1, 0x70, 2, 1))
    for threshold, delivered in ((1, 0), (4, 0), (5, 0), (6, 2), (256, 2), (0, 2)):
        assert (await imsic.cycle(csr(1, 0x72, 1, threshold))).pending == delivered
    assert (await imsic.cycle(Access(claims=2))).top[1] == 0xFF00FF
    await imsic.cycle(Access(reset=True))
    assert (await imsic.cycle(csr(1, 0x86))).data == 0


async def test_guest_isolation_and_parallel_claim(imsic):
    await imsic.cycle(Access(reset=True))
    for slot in range(9):
        for address, data in ((0x70, 1), (0x80, 2 << slot), (0xC0, 2 << slot)):
            await imsic.cycle(csr(slot, address, 1, data))
    result = await imsic.cycle(Access(guest=7))
    assert result.pending == 511 and result.top == (0x10001, 0x20002, 0x90009)
    assert (await imsic.cycle(Access(guest=7, claims=7))).pending == 252
    for guest in range(1, 7):
        assert (await imsic.cycle(Access(guest=guest))).top[2] == (guest + 2) * 65537
        await imsic.cycle(Access(guest=guest, claims=4))


async def test_illegal_access_preserves_files(imsic):
    await imsic.cycle(Access(reset=True))
    await imsic.cycle(csr(0, 0x72, 1, 17))
    for privilege, virtual, guest in ((0, False, 0), (2, False, 0), (3, True, 1), (1, True, 0),
                                      (1, True, 8), (1, True, 63), (0, True, 1)):
        result = await imsic.cycle(Access(0x72, privilege, virtual, guest, 1, 99))
        assert result.illegal and result.valid and not result.data
    for address in range(0x81, 0x100, 2):
        assert (await imsic.cycle(csr(0, address, 1, 99))).illegal
    assert (await imsic.cycle(csr(0, 0x72, 0, 99))).illegal
    for slot in range(9):
        assert (await imsic.cycle(csr(slot, 0x72))).data == (17 if slot == 0 else 0)


async def test_held_message_is_only_captured_once(imsic):
    await imsic.cycle(Access(reset=True))
    await imsic.cycle(csr(0, 0xC0, 1, 4))
    trace = [await imsic.cycle(Access(message=2)) for _ in range(6)]
    assert [response.ack for response in trace] == [0, 0, 0, 1, 1, 1]
    assert [response.top[0] for response in trace] == [0, 0, 0, 0, 0x20002, 0x20002]
    await imsic.cycle(Access(message=2, claims=1))
    assert (await imsic.cycle(Access(message=2))).top[0] == 0
    for _ in range(4):
        await imsic.cycle()
    await imsic.notify(0, 2)
    assert (await imsic.cycle()).top[0] == 0x20002


async def test_full_priority_drain(imsic):
    await imsic.cycle(Access(reset=True))
    for slot in range(9):
        await imsic.cycle(csr(slot, 0x70, 1, 1))
        for base in (0x80, 0xC0):
            for offset in range(0, 8, 2):
                await imsic.cycle(csr(slot, base + offset, 1, (1 << 64) - 1))
        guest = max(0, slot - 1)
        output = min(slot, 2)
        result = await imsic.cycle(Access(guest=guest))
        for identity in range(1, 256):
            assert result.top[output] == (identity << 16) | identity
            assert result.pending == 1 << slot
            result = await imsic.cycle(Access(guest=guest, claims=1 << output))
        assert not result.pending and not result.top[output]


async def test_message_and_claim_word_priority(imsic):
    await imsic.cycle(Access(reset=True))
    await imsic.cycle(csr(0, 0x80, 1, 2))
    await imsic.cycle(csr(0, 0xC0, 1, 6))
    for _ in range(4):
        await imsic.cycle(Access(message=2))
    first = await imsic.cycle(Access(0x80, operation=1, data=8, message=2))
    assert first.data == 2
    second = await imsic.cycle(Access(0x80, claims=1, message=2))
    assert second.data == 6 and second.top[0] == 0x20002
    for _ in range(4):
        await imsic.cycle()
    assert (await imsic.cycle(csr(0, 0x80))).data == 4
