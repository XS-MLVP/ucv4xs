from collections import deque

from .transactions import Access, Response


ADDRESSES = (0x70, 0x72, 0x80, 0x82, 0x84, 0x86, 0xC0, 0xC2, 0xC4, 0xC6)


def selected_file(access):
    if access.virtual:
        if access.privilege == 1 and 1 <= access.guest <= 7:
            return access.guest + 1
        return None
    return {3: 0, 1: 1}.get(access.privilege)


def top_identity(registers):
    threshold = registers[0x72]
    for word in range(4):
        eligible = registers[0x80 + 2 * word] & registers[0xC0 + 2 * word]
        if eligible:
            identity = 64 * word + (eligible & -eligible).bit_length() - 1
            return identity if not threshold or identity < threshold else 0
    return 0


def write(registers, access):
    address = access.address
    old = registers[address]
    value = {1: access.data, 2: old | access.data, 3: old & ~access.data}[access.operation]
    if address == 0x70:
        value &= 1
    if address in (0x80, 0xC0):
        value &= ~1
    registers[address] = value


class InterruptFiles:
    def __init__(self):
        self.reset()

    def reset(self):
        self.files = [dict.fromkeys(ADDRESSES, 0) for _ in range(9)]
        self.requests = deque([None] * 3)
        self.ack = False
        self.arrivals = deque([None, None], maxlen=2)

    def cycle(self, access: Access) -> Response:
        if access.reset:
            self.reset()
            return Response(0, 0, 0, 0, (0, 0, 0), 0)
        index = selected_file(access)
        address = access.address
        valid = address is not None
        illegal = valid and (index is None or (0x80 <= address <= 0xFF and address % 2 == 1))
        data = self.files[index].get(address, 0) if valid and index is not None else 0
        before = [registers.copy() for registers in self.files]
        if valid and not illegal and access.operation and address in ADDRESSES:
            write(self.files[index], access)
        for message in self.arrivals:
            if message is not None:
                destination, identity = divmod(message, 256)
                word = 0x80 + 2 * (identity // 64)
                self.files[destination][word] = before[destination][word] | (1 << (identity % 64))
        guest = access.guest + 1 if 1 <= access.guest <= 7 else None
        for bit, destination in enumerate((0, 1, guest)):
            if destination is not None and access.claims & (1 << bit):
                identity = top_identity(before[destination])
                word = 0x80 + 2 * (identity // 64)
                self.files[destination][word] = before[destination][word] & ~(1 << (identity % 64))
        self.requests.append(access.message)
        sampled = self.requests.popleft()
        self.arrivals.append(sampled if not self.ack else None)
        self.ack = sampled is not None
        tops = [top_identity(registers) for registers in self.files]
        pending = sum(1 << slot for slot, top in enumerate(tops) if top and self.files[slot][0x70])
        shown = (tops[0], tops[1], tops[guest] if guest is not None else 0)
        return Response(int(valid), data, int(illegal or access.operation == 0), pending,
                        tuple(identity * 0x10001 for identity in shown), int(self.ack))
