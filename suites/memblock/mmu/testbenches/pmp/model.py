"""DefaultConfig map from system/SoC.scala and the PMP/PMA programming contract."""


TOR_LIMITS = (
    (0x10000000, "rw"),
    (0x20000000, "rwx"),
    (0x30010000, "rw"),
    (0x30050000, "rw"),
    (0x38020000, "rw"),
    (0x38021000, "rwx"),
    (0x39000000, "rw"),
    (0x39002000, "rw"),
    (0x3A000000, ""),
    (0x80000000, "rw"),
    (0x80000000000, "rwxca"),
)


def pma_reset() -> list[dict]:
    entries = [dict(c=0, atomic=0, a=0, x=0, w=0, r=0, addr=0, mask=0xFFF)
               for _ in range(31 - len(TOR_LIMITS))]
    for limit, flags in TOR_LIMITS:
        entries.append(dict(c=int("c" in flags), atomic=int("a" in flags), a=1,
                            x=int("x" in flags), w=int("w" in flags), r=int("r" in flags),
                            addr=limit // 4, mask=0xFFF))
    entries.append(dict(c=0, atomic=0, a=3, x=0, w=0, r=0, addr=(1 << 45) - 1, mask=(1 << 48) - 1))
    return entries


def match_mask(address: int) -> int:
    size = 4096
    while size < 1 << 48 and address & (size >> 3):
        size *= 2
    return size - 1


class PmpModel:
    def __init__(self) -> None:
        self.entries = {
            "pmp": [dict(l=0, a=0, x=0, w=0, r=0, addr=0, mask=0) for _ in range(32)],
            "pma": pma_reset(),
        }
        self.locked = {table: set() for table in self.entries}

    def write_cfg(self, table: str, base_index: int, data: int) -> None:
        for index, raw in enumerate(data.to_bytes(8, "little"), start=base_index):
            if index in self.locked[table]:
                continue
            entry = self.entries[table][index]
            mode = (0, 1, 3, 3)[(raw >> 3) & 3]
            entry.update(a=mode, x=(raw >> 2) & 1, w=int(raw & 3 == 3), r=raw & 1)
            if raw & 0x80:
                self.locked[table].add(index)
            if table == "pmp":
                entry["l"] = raw >> 7
            else:
                entry.update(c=(raw >> 6) & 1, atomic=(raw >> 5) & 1)
            if mode == 3:
                entry["mask"] = match_mask(entry["addr"])

    def write_addr(self, table: str, index: int, data: int) -> None:
        locked = self.locked[table]
        if index in locked or (index + 1 in locked and self.entries[table][index + 1]["a"] == 1):
            return
        entry = self.entries[table][index]
        entry["addr"] = data & ((1 << 46) - 1)
        entry["mask"] = match_mask(entry["addr"])

    def snapshot(self, table: str) -> list[dict]:
        return [dict(entry) for entry in self.entries[table]]
