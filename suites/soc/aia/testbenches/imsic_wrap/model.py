from dataclasses import replace

from .transactions import Snapshot, Transfer


def delivery(slot, identity):
    output = "machine" if slot == 0 else "supervisor" if slot == 1 else "guest"
    return Snapshot(pending=1 << slot, **{output: (identity << 16) | identity})


def single_message(slot, identity):
    word, offset = divmod(identity, 64)
    mask = 1 << offset
    idle = Snapshot()
    delivered = delivery(slot, identity)
    yield Transfer(reset=True), idle
    yield Transfer(slot, 0x70, 1), Snapshot(read_valid=1)
    yield Transfer(slot, 0xC0 + 2 * word, mask), Snapshot(read_valid=1)
    for edge in range(1, 7):
        expected = delivered if edge >= 5 else idle
        yield Transfer(slot, identity=identity), replace(expected, ack=int(edge >= 4))
    for edge in range(1, 5):
        yield Transfer(slot), replace(delivered, ack=int(edge < 4))
    yield Transfer(slot, 0x80 + 2 * word), replace(delivered, read_valid=1, data=mask)
    yield Transfer(slot, claim=True), idle
    yield Transfer(slot, 0x80 + 2 * word), Snapshot(read_valid=1)
