from itertools import product

from suites.soc.aia.testbenches.imsic_wrap.transactions import Snapshot, Transfer


async def test_smoke(imsic_wrap):
    await imsic_wrap.route(8, 255)


async def test_msi_route_and_latency(imsic_wrap):
    for slot, identity in product(range(9), (1, 2, 4, 8, 16, 32, 64, 128, 255)):
        await imsic_wrap.route(slot, identity)
    imsic_wrap.require_matrix()


async def test_csr_bus_order_and_isolation(imsic_wrap):
    step = imsic_wrap.step
    await step(Transfer(reset=True), Snapshot())
    for slot in range(9):
        await step(Transfer(slot, 0x72, 1 << slot), Snapshot(read_valid=1))
    for slot in reversed(range(9)):
        await step(Transfer(slot, 0x72), Snapshot(read_valid=1, data=1 << slot))
    await step(Transfer(reset=True), Snapshot())
    for bit in range(64):
        await step(Transfer(1, 0x72, 1 << bit, opcode=2), Snapshot(read_valid=1))
        await step(Transfer(1, 0x72, 1 << bit, opcode=3), Snapshot(read_valid=1, data=1 << bit))
    await step(Transfer(1, 0x72, 15, opcode=0), Snapshot(read_valid=1, illegal=1))
    await step(Transfer(1, 0x72), Snapshot(read_valid=1))
    await step(Transfer(1, 0x81), Snapshot(read_valid=1, illegal=1))
    await step(Transfer(), Snapshot())


async def test_reset_during_message(imsic_wrap):
    step = imsic_wrap.step
    for reset_after in range(1, 6):
        await step(Transfer(reset=True), Snapshot())
        for edge in range(1, reset_after + 1):
            await step(Transfer(3, identity=63), Snapshot(ack=int(edge >= 4)))
        await step(Transfer(reset=True), Snapshot())
        for _ in range(6):
            await step(Transfer(), Snapshot())
        await step(Transfer(3, 0x80), Snapshot(read_valid=1))


async def test_guest_selection_without_extra_cycle(imsic_wrap):
    step = imsic_wrap.step
    await step(Transfer(reset=True), Snapshot())
    for slot, identity in ((2, 3), (8, 7)):
        await step(Transfer(slot, 0x80, 1 << identity), Snapshot(read_valid=1))
        await step(Transfer(slot, 0xC0, 1 << identity), Snapshot(read_valid=1, guest=identity * 65537))
    for slot, wanted in ((2, 0x30003), (8, 0x70007), (0, 0), (2, 0x30003)):
        await step(Transfer(slot), Snapshot(guest=wanted))
    await step(Transfer(2, claim=True), Snapshot())
    await step(Transfer(8), Snapshot(guest=0x70007))
