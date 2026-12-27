"""Public-port oracle for FC-TOPPASS / CK-SIDE-SAMPLE.

The frozen Tile command alone determines the same-named core-side levels in
one stable window after ordinary reset release. This model is stateless and
never reads DUT observations; window order and completion belong to the
checker history. Source and applicability are recorded in
docs/spec/verification/l2top.md. All current requirements remain inferred/open
because this workspace has no independent interface specification.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES
from suites.cache.l2.testbenches.l2top.transactions import (
    BEU_ACCRUED, BEU_BASE, BEU_CAUSE, BEU_ENABLE, BEU_GLOBAL_MASK, BEU_LOCAL_MASK, BEU_VALUE,
    IrqLevels,
)


def expected_irq_levels(command: IrqLevels) -> dict[str, int]:
    """Return a complete seven-lane prediction from a validated Tile command."""
    if not isinstance(command, IrqLevels):
        raise TypeError("IRQ prediction requires IrqLevels")

    levels = dict.fromkeys(IRQ_LANE_NAMES, 0)
    for lane in command.asserted:
        levels[lane] = 1
    return levels


def expected_irq_widths() -> dict[str, int]:
    """Return the specification precision, independent of a sampled value."""
    return dict.fromkeys(IRQ_LANE_NAMES, 1)



def dcache_store_after_zero_fill():
    """A store of one at the line base changes the low beat of a zero-filled line."""
    line = bytearray(64)
    line[:8] = (1).to_bytes(8, "little")
    return tuple(int.from_bytes(line[offset:offset + 32], "little") for offset in (0, 32))


def expected_access_ack(request, dat):
    """Rocket Edges.scala:826-840 and CompData bits 385:130, low beat first."""
    return dict(opcode=1, param=0, size=request.size, source=request.source,
                denied=0, corrupt=0, data=(dat >> 130) & ((1 << 256) - 1))

@dataclass
class BeuRegisters:
    """Externally injectable BEU error-policy and register-map model."""

    cause: int = 0
    value: int | None = None
    enable: int = 0xF
    global_mask: int = 0
    accrued: int = 0
    local_mask: int = 0

    @staticmethod
    def _offset(address):
        if address >= BEU_BASE:
            if (address >> 6) & 0x3F:
                return None
            offset = address - BEU_BASE
        else:
            offset = address
        return offset if 0 <= offset < 0x40 else None

    def read(self, address):
        offset = self._offset(address)
        if offset is None:
            return 0
        index = (offset >> 3) & 7
        if index in (6, 7):
            return 0
        value = {
            0: self.cause, 1: self.value, 2: self.enable,
            3: self.global_mask, 4: self.accrued, 5: self.local_mask,
        }[index]
        assert value is not None, "Value must be initialized before it is read"
        return value

    def interrupts(self):
        return int(bool(self.global_mask & self.accrued)), int(bool(self.local_mask & self.accrued))

    def advance(self, errors, transfer):
        if errors is None:
            errors = {}
        elif isinstance(errors, int):
            errors = {"icache": errors}
        else:
            errors = dict(errors)

        cause_from_error = self.cause == 0 and any(
            source in errors and self.enable & (1 << bit)
            for source, bit in (("icache", 0), ("dcache", 1), ("uncache", 2), ("l2", 3))
        )
        selected = None
        if cause_from_error:
            for source, bit in (("l2", 3), ("uncache", 2), ("dcache", 1), ("icache", 0)):
                if source in errors and self.enable & (1 << bit):
                    selected = source
                    break

        request = transfer.request_fields() if transfer is not None else None
        write = bool(request is not None and request["opcode"] != 4)
        offset = self._offset(request["address"]) if request is not None else None
        index = None if offset is None else (offset >> 3) & 7
        mask = request["mask"] if request is not None else 0
        data = request["data"] if request is not None else 0

        if write and index == 0 and mask & 1:
            self.cause = data & 3
        elif cause_from_error:
            self.cause = {"icache": 0, "dcache": 1, "uncache": 2, "l2": 3}[selected]

        value_masked = mask & 0x3F if offset is not None else 0
        if write and index == 1 and value_masked:
            if value_masked == 0x3F:
                self.value = data & ((1 << 48) - 1)
            else:
                current = self.value
                assert current is not None, "Partial value write requires a known previous value"
                merged = current
                for byte in range(6):
                    if value_masked & (1 << byte):
                        merged &= ~(0xFF << (8 * byte))
                        merged |= ((data >> (8 * byte)) & 0xFF) << (8 * byte)
                self.value = merged
        elif cause_from_error:
            self.value = errors[selected]

        if write and index == 4 and mask & 1:
            self.accrued = data & 0xF
        else:
            for source, bit in (("icache", 0), ("dcache", 1), ("uncache", 2), ("l2", 3)):
                if source in errors:
                    self.accrued |= 1 << bit

        if write and mask & 1:
            if index == 2:
                self.enable = data & 0xF
            elif index == 3:
                self.global_mask = data & 0xF
            elif index == 5:
                self.local_mask = data & 0xF


def cdp_vpn_page_stream(count):
    """Prescribed 4 KiB VPN-to-PPN map and line within each page."""
    requests = []
    page_map = {}
    for uid in range(count):
        slot = uid % 64
        offset = 64 * slot
        virtual_page = (0x200000000 + (slot << 21)) // 4096 + uid
        physical_page = 0x81000000 // 4096 + uid
        assert virtual_page not in page_map
        page_map[virtual_page] = physical_page
        pa = 4096 * physical_page + offset
        va = 4096 * virtual_page + offset
        assert pa % 4096 == va % 4096 and pa % 64 == va % 64 == 0
        requests.append((pa, va))
    assert len(set(page_map.values())) == count
    return tuple(requests)


def cdp_vpn_training_fields(va):
    """CDP.scala, XSCache a041f075, 53–60, 158–200 and 727–734."""
    def fold(value, width):
        result = 0
        mask = (1 << width) - 1
        while value:
            result ^= value & mask
            value >>= width
        return result

    tag = va >> 25
    return ((va >> 23 & 3) ^ fold(tag, 2),
            (va >> 21 & 3) ^ fold(va >> 23, 2),
            fold(tag, 10))


@dataclass(frozen=True)
class SerialCacheLine:
    """One legal DCache line lifetime in the bounded, serial peer histories."""

    pa: int
    va: int
    fill_dbid: int | None
    writeback_dbid: int | None = None

    @property
    def lane(self):
        return (self.pa >> 6) & 1

    @property
    def slice(self):
        return (self.pa >> 6) & 3

    @property
    def payload(self):
        from hashlib import sha256

        return tuple(
            int.from_bytes(sha256((self.pa + 32 * beat).to_bytes(8, "little")).digest(), "little")
            for beat in range(2)
        )

    @property
    def grant_payload(self):
        return (0, 0) if self.writeback_dbid is not None else self.payload


def cache_hot_read_lines():
    """Two visits to each independently seeded line in six sets per slice."""
    sets = (0, 1023, 341, 682, 511, 512)
    addresses = tuple(
        0x81000000 + ((index // 4) % 8) * 0x40000 + sets[index // 32] * 256 + (index % 4) * 64
        for index in range(192)
    )
    return tuple(
        SerialCacheLine(pa, 0x200000000 + pa - 0x81000000, index + 1 if cold else None)
        for cold in (True, False)
        for index, pa in enumerate(addresses)
    )


def cache_reverse_lines():
    """Descending cold transactions with a virtual-page mapping and wrapping DBIDs."""
    return tuple(
        SerialCacheLine(pa, 0x8000000000 + pa - 0x80000000, (index + 1) % 256)
        for index, pa in enumerate(range(0x811FFFC0, 0x811FFFC0 - 64 * 384, -64))
    )


def cache_copyback_lines(fill_dbid):
    """Four slices of held-T lines, each dirtied by the peer before CBOFlush."""
    return tuple(
        SerialCacheLine(pa, pa, fill_dbid, index + 5)
        for index, pa in enumerate(range(0x80200000, 0x80200000 + 64 * 64, 64))
    )


def recent_request_key(address):
    """Independent recent-request table key from the fixed BOP address rule."""
    line = address // 64
    return (line ^ (line >> 8)) & 0xFF, (line >> 8) & 0xFFF


PREFETCH_VA_BIAS = 0x7F80000000
HOT_GET_ADDRESSES = (0x810B6340, 0x810B6640, 0x810B6540, 0x810B6240)


def prefetch_pressure_history(burst):
    """Independent NtoB history and bounded VBOP targets for the frozen peer."""
    demand_groups = ((0x81000000, 2220),) if burst else (
        (0x81000000, 2216), (0x810B6000, 32), (0x810F7000, 4),
    )
    target_groups = ((0x81022E00, 16),) if burst else (
        (0x81022E00, 16), (0x810B6800, 32), (0x810F7800, 4),
    )

    def addresses(groups):
        return tuple(base + index * 64 for base, count in groups for index in range(count))

    return addresses(demand_groups), addresses(target_groups)



def cdp_unused_eviction_plan(group, conflicts):
    """Derive address and peer data for a controlled, page-crossing CDP history."""
    pointer = 0x8000008fc0
    target = 0x80009000 + (group << 18)
    # Two independent mapped pages, keeping the page offset in each translation.
    va_pages = (pointer & ~0xfff, (pointer + 64) & ~0xfff)
    pa_pages = ((target - 64) & ~0xfff, target & ~0xfff)
    assert len(set(va_pages) | {0x8000004000, 0x8000020000}) == 4
    page_map = dict(zip(va_pages, pa_pages, strict=True))
    virtual = tuple(pointer + 64 * i for i in range(3))
    physical = tuple(page_map[va & ~0xfff] | (va & 0xfff) for va in virtual)
    eviction_reads = tuple(target + (i << 18) for i in range(1, conflicts + 1))
    assert all(((pa ^ target) & 0x3ffff) == 0 and pa != target for pa in eviction_reads)
    return target, dict(zip(virtual, physical, strict=True)), eviction_reads


def cdp_filter_diagonal_plan(*, fixed_group=False):
    """Map same-page prefetches for each slot, with distinct sets or one shared set."""
    stride = 0x1000 if fixed_group else 0x41000
    for slot in range(64):
        target = 0x81000100 + slot * stride
        pointer = 0x8000040100 + slot * 0x1000
        pointer_pa = 0x84000200 + slot * 0x1000
        pointer_va = 0x8000100200 + slot * 0x1000
        page_offset = 0xFFF
        assert pointer_pa & page_offset == pointer_va & page_offset
        assert pointer & page_offset == target & page_offset
        assert (target >> 18 & 63, target >> 12 & 63, target >> 24) == (0 if fixed_group else slot, slot, 129)
        conflicts = tuple(target + (tag << 24) for tag in range(1, 9))
        assert len({pa >> 18 for pa in (target, *conflicts)}) == 9
        assert all((pa ^ target) & 0x3FFFF == 0 for pa in conflicts)
        yield pointer_pa, pointer_va, pointer, target, conflicts
