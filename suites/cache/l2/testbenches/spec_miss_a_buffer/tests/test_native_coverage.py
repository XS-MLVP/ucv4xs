"""Controlled ordinary A histories for native payload coverage."""

from dataclasses import dataclass, replace
from itertools import product

import pytest

from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import Enqueue, Offer, Payload, Reservation


DDR_START = 0x80000000
DDR_END = 0x80000000000
PMA_HIGH_START = 1 << 43
PMA_HIGH_END = 1 << 48
BLOCK_BYTES = 64
CMO_QUEUE_GRANULE = 16
CMO_ADDRESS = 0x80200000
PA_BITS = (*range(24, 31), *range(32, 43))
DELIVERY_BUDGET = 8


def _dcache_mode1_alias(virtual_address):
    """Compute the locked DCache alias over VA[47:12] bit lanes."""
    vpn = (virtual_address & ((1 << 48) - 1)) >> 12
    even_lane = 0x555555555
    low = (vpn & even_lane).bit_count() % 2
    high = (vpn & (even_lane << 1)).bit_count() % 2
    return (high << 1) | low


def _ordinary(uid, payload):
    return Offer(uid, Enqueue(payload, False, True, Reservation(0, 0)))


async def _accept(spec_miss_a_buffer_env, offer):
    result = await spec_miss_a_buffer_env.cycle(offer=offer, ready=False, must_accept=True)
    assert result.sample.enq_fire and result.accepted == offer.uid
    assert result.sample.enq == offer.enq
    assert result.delivered is None


async def _hold(spec_miss_a_buffer_env, expected):
    for _ in range(DELIVERY_BUDGET):
        result = await spec_miss_a_buffer_env.cycle(ready=False)
        assert not result.sample.deq_fire and result.delivered is None
        if result.sample.deq is not None:
            assert result.sample.deq == expected.enq.payload
            return
    pytest.fail(f"{expected.uid}: no valid payload within the observation budget")


async def _deliver(spec_miss_a_buffer_env, expected):
    for _ in range(DELIVERY_BUDGET):
        result = await spec_miss_a_buffer_env.cycle(ready=True)
        if result.sample.deq_fire:
            assert result.delivered == expected.uid
            assert result.sample.deq == expected.enq.payload
            assert spec_miss_a_buffer_env.status(expected.uid) == "delivered"
            return
    pytest.fail(f"{expected.uid}: no delivery within the observation budget")


def _cmo_acquire(uid):
    # Fixed ordinary prior access in both 076/279 node bindings, tick 2125.
    return _ordinary(uid, Payload(6, 1, 6, 64, CMO_ADDRESS, 3, 0, 33587200, True, False))


@dataclass
class CmoLine:
    """Modeled peer for the known clean/flush histories at the A-only boundary.

    flush-diff-parent.md:9 and clean-diff-parent.md:11 constrain the dirty T
    history and release. MissQueue.scala:375–434 requires the CBO response and
    LSQ retirement before the CMO unit can be used again. The peer's state here
    is a stimulus precondition. Only the A handshakes are observed in RTL.
    """

    permission: str = "N"
    dirty: bool = False
    release_pending: bool = False
    cmo_pending: bool = False
    released_line: bool = False

    def grant_t_and_store(self, acquire):
        payload = acquire.enq.payload
        assert self.permission == "N" and not self.cmo_pending
        assert (payload.address, payload.source, payload.param) == (CMO_ADDRESS, 64, 1)
        # Model two GrantData(T) beats and GrantAck before the local writes.
        self.permission = "T"
        self.dirty = True
        self.released_line = False

    def release_data(self):
        assert self.permission == "T" and self.dirty and not self.release_pending
        # Model the two C-channel ReleaseData beats with TtoN on this line.
        self.release_pending = True

    def release_ack(self):
        assert self.release_pending
        self.permission = "N"
        self.dirty = False
        self.release_pending = False
        self.released_line = True

    def issue_cbo(self, uid, opcode, *, effective_address=CMO_ADDRESS):
        assert (self.permission, self.dirty, self.release_pending) == ("N", False, False)
        assert self.released_line and not self.cmo_pending and opcode in (12, 13)
        assert CMO_ADDRESS <= effective_address < CMO_ADDRESS + BLOCK_BYTES
        self.cmo_pending = True
        # The authorized Bare effective address selects a whole Zicbom block.
        # NewStoreUnit.scala:154–182,434–435 and DeqModule.sv:671–674 give
        # the independent producer mapping from that address to the CMO request.
        request_address = effective_address - effective_address % CMO_QUEUE_GRANULE
        # MissQueue.scala:417–422 uses MSHR count + 1 = 17. Fabric source
        # prefix is 0x40. Same selected CMO route and fills as binding tick 2187.
        return _ordinary(uid, Payload(opcode, 0, 6, 81, request_address, 0, 0, 0, False, False))

    def retire_cbo(self, response_source):
        # Model CBOAck and LSQ consumption before a new ordinary history.
        assert self.cmo_pending and response_source == 81
        self.cmo_pending = False


async def _release_acquired_line(spec_miss_a_buffer_env, peer, offer):
    assert spec_miss_a_buffer_env.status(offer.uid) == "delivered"
    peer.grant_t_and_store(offer)
    peer.release_data()
    await spec_miss_a_buffer_env.cycle(ready=True)
    peer.release_ack()


async def _check_single(spec_miss_a_buffer_env, offer):
    await _accept(spec_miss_a_buffer_env, offer)
    await _hold(spec_miss_a_buffer_env, offer)
    await _deliver(spec_miss_a_buffer_env, offer)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD")
async def test_clean_flush_after_release_ack(spec_miss_a_buffer_env):
    peer = CmoLine()
    for name, opcode in (("clean", 12), ("flush", 13)):
        acquire = _cmo_acquire(f"{name}-acquire")
        await _check_single(spec_miss_a_buffer_env, acquire)
        await _release_acquired_line(spec_miss_a_buffer_env, peer, acquire)
        await _check_single(spec_miss_a_buffer_env, peer.issue_cbo(name, opcode))
        peer.retire_cbo(81)
    # Restore the low opcode/source bits through another real write of the
    # head entry. Idle input changes cannot give that storage transition.
    acquire = _cmo_acquire("next-acquire")
    await _check_single(spec_miss_a_buffer_env, acquire)
    await _release_acquired_line(spec_miss_a_buffer_env, peer, acquire)
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@dataclass(frozen=True)
class DdrReadGrant:
    """Explicit leaf stimulus authorization for a translated cacheable block."""

    address: int
    slice_id: int
    instruction: bool

    def __post_init__(self):
        # SoC.scala:57–62 and PMA.scala:143,164–172. Only this controlled
        # domain is used. This grant does not evaluate translation or PMP.
        assert DDR_START <= self.address <= DDR_END - BLOCK_BYTES
        assert self.address % BLOCK_BYTES == 0
        assert (self.address >> 6) & 3 == self.slice_id

    def offer(self, uid):
        if self.instruction:
            # Cold executable mapping, idle MSHR 0, no fence/flush/WFI.
            # XSTile.scala:63–76 binds L1I after both DCache inputs.
            # Fabric SV:728,734–737,1638–1669 maps input 2 and its complete A.
            # ICacheMshr.scala:97–119, Edges.scala:477–491, BusKeyField.scala:27.
            payload = Payload(4, 0, 6, 0x90, self.address, 1, 0, 0, False, False)
        else:
            # Cold mapped data load (NtoB), free normal MSHR 0 and no other
            # DCache request. Preserve the offset inside the modeled VA page.
            # MissQueue.scala:302–341 and locked Fabric SV:715–726,777–796.
            channel = self.slice_id & 1
            source = 0 if channel else 0x40
            vaddr = (self.address & 0xFFF) >> 6
            payload = Payload(6, 0, 6, source, self.address, 2, 0, vaddr, True, False)
        return _ordinary(uid, payload)


async def _check_ordinary_pair(spec_miss_a_buffer_env, head, tail):
    # The two upstream clients can have independent misses on different
    # blocks. Backpressure holds both requests at the same leaf.
    assert head.enq.payload.address != tail.enq.payload.address
    assert head.enq.payload.source != tail.enq.payload.source
    await _accept(spec_miss_a_buffer_env, head)
    await _hold(spec_miss_a_buffer_env, head)
    await _accept(spec_miss_a_buffer_env, tail)
    await _hold(spec_miss_a_buffer_env, head)
    await _deliver(spec_miss_a_buffer_env, head)
    await _hold(spec_miss_a_buffer_env, tail)
    await _deliver(spec_miss_a_buffer_env, tail)
    idle = await spec_miss_a_buffer_env.cycle(ready=True)
    assert idle.sample.deq is None and idle.delivered is None


@pytest.mark.parametrize("spec_miss_a_buffer_env", range(4), indirect=True, ids=[f"slice-{i}" for i in range(4)])
@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_cacheable_ddr_bits_and_distinct_clients(spec_miss_a_buffer_env, request):
    slice_id = request.node.callspec.params["spec_miss_a_buffer_env"]
    base = DDR_START + 0x100 + slice_id * BLOCK_BYTES
    # Walking physical bits expose dropped, swapped, or aliased address bits.
    # Also test a different lower set and a block at the upper DDR boundary,
    # while each pair keeps the slice and independent source identities legal.
    addresses = (
        *(base | (1 << bit) for bit in PA_BITS),
        base + 0x200,
        DDR_END - 4 * BLOCK_BYTES + slice_id * BLOCK_BYTES,
    )
    # PA31 can be clear above 4 GiB. Compare two blocks that differ only
    # in PA31 so a hard-coded copy of the DDR base bit cannot pass.
    above_four_gib = (1 << 32) | (base & 0xFFF)
    blocks = tuple((base, address) for address in addresses) + (
        (above_four_gib, above_four_gib | (1 << 31)),
    )
    for index, (low_address, high_address) in enumerate(blocks):
        for high_first, high_fetch in product((False, True), repeat=2):
            uid = f"{index}-{high_first}-{high_fetch}"
            low = DdrReadGrant(low_address, slice_id, instruction=not high_fetch).offer(f"low-{uid}")
            high = DdrReadGrant(high_address, slice_id, instruction=high_fetch).offer(f"high-{uid}")
            head, tail = (high, low) if high_first else (low, high)
            await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
            # Before the next pair the modeled peers settle AccessAckData or
            # GrantData/GrantAck, then evict the clean local lines as needed.
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_clean_flush_tail_after_independent_fetch(spec_miss_a_buffer_env):
    peer = CmoLine()
    # The ICache miss may wait independently on a different executable block
    # in the same slice. Only that Get is live when the ordinary DCache A
    # arrives. Each pair uses a different ICache block.
    for index, (name, opcode) in enumerate((("clean", 12), ("flush", 13))):
        acquire = _cmo_acquire(f"{name}-acquire")
        before = DdrReadGrant(DDR_START + (2 * index + 1) * 0x100, 0, True)
        await _check_ordinary_pair(spec_miss_a_buffer_env, before.offer(f"{name}-fetch-before"), acquire)
        await _release_acquired_line(spec_miss_a_buffer_env, peer, acquire)
        cmo = peer.issue_cbo(name, opcode)
        after = DdrReadGrant(DDR_START + (2 * index + 2) * 0x100, 0, True)
        await _check_ordinary_pair(spec_miss_a_buffer_env, after.offer(f"{name}-fetch-after"), cmo)
        peer.retire_cbo(81)
    acquire = _cmo_acquire("next-acquire")
    fetch = DdrReadGrant(DDR_START + 0x500, 0, True)
    await _check_ordinary_pair(spec_miss_a_buffer_env, fetch.offer("next-fetch"), acquire)
    await _release_acquired_line(spec_miss_a_buffer_env, peer, acquire)
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_clean_flush_block_offsets_through_both_slots(spec_miss_a_buffer_env):
    peer = CmoLine()
    # Every byte offset is in the same authorized read/write DDR line, with
    # Clean/Flush enabled, no translation or cacheability fault, and the LSQ
    # head committed after the store buffer drained. Only the resulting A
    # transaction is driven into this DUT.
    offsets = (0, 0x13, 0, 0x23, 0, 0x33, 0)
    for opcode, offset_index, cmo_first in product((12, 13), range(len(offsets)), (False, True)):
        offset = offsets[offset_index]
        uid = f"offset-{opcode}-{offset_index}-{cmo_first}"
        acquire = _cmo_acquire(f"{uid}-acquire")
        await _check_single(spec_miss_a_buffer_env, acquire)
        await _release_acquired_line(spec_miss_a_buffer_env, peer, acquire)

        cmo = peer.issue_cbo(uid, opcode, effective_address=CMO_ADDRESS + offset)
        ordinal = (opcode - 12) * len(offsets) * 2 + offset_index * 2 + int(cmo_first) + 1
        fetch_address = CMO_ADDRESS + ordinal * 4 * BLOCK_BYTES
        fetch = DdrReadGrant(fetch_address, 0, instruction=True).offer(f"{uid}-fetch")
        # The independent cold fetch and the CBO are on distinct blocks in
        # slice 0. Model AccessAckData and CBOAck before the next history.
        head, tail = (cmo, fetch) if cmo_first else (fetch, cmo)
        await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
        peer.retire_cbo(cmo.enq.payload.source)
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@dataclass
class InstructionMshr:
    """Modeled ICache fetch MSHR 0 and its AccessAckData completion."""

    pending: Offer | None = None

    def miss(self, uid, pc, physical_address):
        # The caller models a cold executable mapping with no fence, flush,
        # or WFI. Translation preserves the 4 KiB page offset.
        assert self.pending is None and pc % 4096 == physical_address % 4096
        block_address = physical_address & -BLOCK_BYTES
        grant = DdrReadGrant(block_address, 0, instruction=True)
        # ICacheMshr.scala:67–73,97–119. The set index is PC[13:6],
        # so only its upper two bits travel with the Get as the alias tag.
        virtual_set = (pc // BLOCK_BYTES) % 256
        offer = grant.offer(uid)
        payload = replace(offer.enq.payload, alias=virtual_set >> 6)
        # Fabric SV:1663–1667 carries alias and supplies zero for ICache vaddr.
        self.pending = _ordinary(uid, payload)
        return self.pending

    def accept_data(self, spec_miss_a_buffer_env, offer):
        assert self.pending == offer and spec_miss_a_buffer_env.status(offer.uid) == "delivered"
        # Model the matching AccessAckData beats outside the A-only DUT.
        self.pending = None


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_bare_icache_alias_through_both_slots(spec_miss_a_buffer_env):
    instruction_mshr = InstructionMshr()
    data_peer = CmoLine()
    alias_values = (0, 1, 0, 2, 0, 3, 0)
    for index, alias in enumerate(alias_values):
        for fetch_first in (True, False):
            ordinal = 2 * index + int(fetch_first)
            # Each instruction block is cold and distinct. Keep the same
            # page offset and slice while varying VA[13:12] independently.
            pc = DDR_START + 0x100000 + ordinal * 0x4000 + alias * 0x1000 + 0x100
            fetch = instruction_mshr.miss(f"icache-{ordinal}", pc, pc)
            assert fetch.enq.payload.alias == alias
            assert fetch.enq.payload.vaddr == 0
            # The second client uses the fixed, observed ordinary Acquire.
            data = _cmo_acquire(f"dcache-{ordinal}")
            head, tail = (fetch, data) if fetch_first else (data, fetch)
            await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
            instruction_mshr.accept_data(spec_miss_a_buffer_env, fetch)
            await _release_acquired_line(spec_miss_a_buffer_env, data_peer, data)
    assert instruction_mshr.pending is None
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@dataclass(frozen=True)
class Sv48ReadPage:
    """One modeled valid, accessed, supervisor-readable 4 KiB leaf PTE."""

    virtual_page: int
    physical_page: int

    def __post_init__(self):
        # Nonvirtualized Sv48 with pointer masking disabled.
        # VA[63:47] must be either all zero or all one.
        assert self.virtual_page >> 47 in (0, (1 << 17) - 1)
        assert self.virtual_page % 4096 == self.physical_page % 4096 == 0
        assert DDR_START <= self.physical_page <= DDR_END - 4096

    def acquire(self, uid, offset):
        assert 0 <= offset < 4096 and offset % BLOCK_BYTES == 0
        virtual_address = self.virtual_page + offset
        grant = DdrReadGrant(self.physical_page + offset, 0, instruction=False)
        offer = grant.offer(uid)
        # L1Cache.scala:81–92 and DCacheWrapper.scala:308–318 select
        # mode 1. Each alias bit is parity across its bit lane in VA[47:12].
        # The normal load carries VA[49:6] through LoadPipe and MissQueue.
        # VA[49:48] is sign-extended metadata outside the alias calculation.
        block_vaddr = (virtual_address & ((1 << 50) - 1)) // BLOCK_BYTES
        payload = replace(
            offer.enq.payload,
            alias=_dcache_mode1_alias(virtual_address),
            vaddr=block_vaddr,
        )
        return _ordinary(uid, payload)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_sv48_dcache_vaddr_through_both_slots(spec_miss_a_buffer_env):
    instruction_mshr = InstructionMshr()
    virtual_pages = (*(1 << bit for bit in range(12, 47)), 0)
    for index, virtual_page in enumerate(virtual_pages):
        # A distinct physical frame per virtual page. The two requests
        # below use distinct lines within that frame at identical VA/PA offsets.
        mapping = Sv48ReadPage(virtual_page, DDR_START + 0x400000 + index * 4096)
        for fetch_first in (False, True):
            ordinal = 2 * index + int(fetch_first)
            offset = (1 + int(fetch_first)) * 0x100
            data = mapping.acquire(f"sv48-data-{ordinal}", offset)
            expected_alias = 0 if not virtual_page else 1 << ((virtual_page.bit_length() - 1) % 2)
            assert data.enq.payload.alias == expected_alias
            fetch_pc = DDR_START + 0x200000 + ordinal * 0x4000 + 0x100
            # A distinct identity-mapped, executable supervisor leaf PTE
            # in the same Sv48 address space supplies the companion fetch.
            fetch = instruction_mshr.miss(f"sv48-fetch-{ordinal}", fetch_pc, fetch_pc)
            head, tail = (fetch, data) if fetch_first else (data, fetch)
            await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
            instruction_mshr.accept_data(spec_miss_a_buffer_env, fetch)
            # Model the matching GrantData(B) and GrantAck for the cold
            # DCache line after its real A delivery, before MSHR 0 is reused.
            assert spec_miss_a_buffer_env.status(data.uid) == "delivered"
    assert instruction_mshr.pending is None
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_sv48_canonical_halves_through_both_slots(spec_miss_a_buffer_env):
    # The modeled SATP translations are separate readable, accessed S-mode
    # PTEs with matching offsets and permitted DDR frames. A cold data
    # line misses without a speculative reservation. A separate executable
    # translation can provide an independent same-slice ICache miss.
    pages = (
        (Sv48ReadPage(0x0000000001002000, DDR_START + 0xA00000), 0x40080, 3),
        (Sv48ReadPage(0xFFFF800001002000, DDR_START + 0xA01000), 0xE0000040080, 1),
    )
    instruction_mshr = InstructionMshr()
    # The final low-half miss overwrites the previous high-half tail.
    # Every pair uses cold lines and settles before MSHR reuse.
    histories = ((False, False), (False, True), (True, False), (True, True), (True, False))
    for index, (fetch_first, high_half) in enumerate(histories):
        mapping, page_field, alias = pages[high_half]
        offset = (index + 1) * 0x100
        data = mapping.acquire(f"canonical-data-{index}", offset)
        assert data.enq.payload.vaddr == page_field + offset // BLOCK_BYTES
        assert data.enq.payload.alias == alias
        pc = DDR_START + 0xB00100 + index * 4096
        fetch = instruction_mshr.miss(f"canonical-fetch-{index}", pc, pc)
        head, tail = (fetch, data) if fetch_first else (data, fetch)
        await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
        instruction_mshr.accept_data(spec_miss_a_buffer_env, fetch)
        # Model the DCache GrantData(B)/GrantAck before the next cold miss.
        assert spec_miss_a_buffer_env.status(data.uid) == "delivered"

    assert instruction_mshr.pending is None
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@dataclass(frozen=True)
class PmaConfiguredSv48Page:
    """One S-mode Sv48 leaf after legal M-mode PMP/PMA CSR configuration.

    The reset PMA fallback is deny-only, but PMP.scala:83-137,300-365 uses
    PMPReadWriteMethodBare to make the PMP/PMA CSRs writable while unlocked.
    CSR.scala:429-433 distributes a legal CSR write, and MemBlock.scala:764-775
    connects that stream to PMP. Generated PMP.sv:1388-1423,2637,3392-3393
    shows that index 31 is the all-48-bit NAPOT fallback (L=0, cfg 0x18) and
    its merged configuration word is CSR 0x7C6. Replacing only its high byte
    with 0x5F grants C/R/W/X; PMAEntryModule.scala:45-93 confirms the unlocked
    write/readback path. An M-mode 48-bit NAPOT PMP rule with R/W/X then
    permits the S-mode load or fetch. PMP.scala:403-459,562-610 applies PMP
    and always applies PMA; LoadUnitS2.sv:409-423 keeps a permitted cacheable
    access on the normal DCache miss path. The locked load-sv48-upper review
    supplies the independent canonical VA and leaf-permission precondition.
    """

    virtual_page: int
    physical_page: int
    executable: bool = False

    def __post_init__(self):
        assert type(self.executable) is bool
        assert self.virtual_page % 4096 == self.physical_page % 4096 == 0
        assert self.virtual_page >> 47 in (0, (1 << 17) - 1)
        assert PMA_HIGH_START <= self.physical_page <= PMA_HIGH_END - 4096
        # PMP.scala:187-199 maps the 48-bit NAPOT range to this address.
        assert (((1 << 47) - 1) >> 2) == 0x1FFFFFFFFFFF
        # The fallback config is unlocked before and after the modeled write.
        assert 0x18 & 0x80 == 0
        assert 0x5F == 0x18 | 0x40 | 0x04 | 0x02 | 0x01
        # V|R|A for a read leaf, or V|R|X|A for an executable leaf.
        assert self.leaf_pte in (0x43, 0x47)

    @property
    def leaf_pte(self):
        return 0x47 if self.executable else 0x43

    def offer(self, uid, offset):
        assert 0 <= offset < 4096 and offset % BLOCK_BYTES == 0
        virtual_address = self.virtual_page + offset
        physical_address = self.physical_page + offset
        assert PMA_HIGH_START <= physical_address <= PMA_HIGH_END - BLOCK_BYTES
        assert (physical_address >> 6) & 3 == 0
        if self.executable:
            # ICacheMshr.scala:67-73,97-119 and the locked parent bind
            # alias=PC[13:12], source=0x90, reqSource=1 and vaddr=0.
            alias = ((virtual_address // BLOCK_BYTES) % 256) >> 6
            payload = Payload(
                4, 0, 6, 0x90, physical_address, 1, alias, 0, False, False,
            )
        else:
            # The normal DCache load preserves VA[49:6] through LoadPipe and
            # MissQueue after the modeled Sv48 translation.
            block_vaddr = (virtual_address & ((1 << 50) - 1)) // BLOCK_BYTES
            payload = Payload(
                6, 0, 6, 0x40, physical_address, 2,
                _dcache_mode1_alias(virtual_address), block_vaddr, True, False,
            )
        return _ordinary(uid, payload)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_pma_configured_high_pa_through_both_slots(spec_miss_a_buffer_env):
    # Both pages lie in [2^43, 2^48), the unlocked fallback configured above.
    # Their PA[47:43] values are 10000 and 01111, so adjacent histories toggle
    # every high physical-address bit in both directions.
    page_bit47 = 1 << 47
    page_lower_high = (1 << 47) - (1 << 43)
    data_bit47 = PmaConfiguredSv48Page(
        0x0000000030002000, page_bit47, executable=False,
    )
    data_lower_high = PmaConfiguredSv48Page(
        0x0000000040002000, page_lower_high, executable=False,
    )
    fetch_bit47 = PmaConfiguredSv48Page(
        0x0000000050002000, page_bit47, executable=True,
    )
    fetch_lower_high = PmaConfiguredSv48Page(
        0x0000000060002000, page_lower_high, executable=True,
    )
    histories = (
        (data_bit47, fetch_lower_high),
        (data_lower_high, fetch_bit47),
        (data_bit47, fetch_lower_high),
    )
    for index, (head_page, tail_page) in enumerate(histories):
        head = head_page.offer(f"pma-high-head-{index}", 0x100)
        tail = tail_page.offer(f"pma-high-tail-{index}", 0x100)
        await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@dataclass
class Sv48PtwWalk:
    """Cold, supervisor, single-stage walk with two populated DDR table pages."""

    # SATP=Sv48, VPN[3]=35 and VPN[2]=68. The selected valid nonleaf
    # points to the second dedicated table page. Its readable, accessed
    # leaf maps a 1 GiB page at an aligned DDR address.
    virtual_address: int = (35 << 39) | (68 << 30) | 0x1000
    table_page: int = 0x80600000
    level: int = 3
    pending: Offer | None = None

    def _word_address(self):
        index = (self.virtual_address >> (12 + 9 * self.level)) & 0x1FF
        return self.table_page + 8 * index

    def miss(self, uid):
        # Cold L1/L2 translation entries and no stage-2, bitmap jump, flush
        # or WFI. The PMP/PMA prehistory permits reads of these table pages.
        # A prior Get with the same ID must have completed in the peer.
        assert self.level >= 2 and self.pending is None
        assert self.table_page in (0x80600000, 0x80601000)
        assert DDR_START <= self.table_page <= DDR_END - 4096
        word = self._word_address()
        line, offset = divmod(word, BLOCK_BYTES)
        assert offset and offset % 8 == 0
        address = line * BLOCK_BYTES
        assert (address >> 6) & 3 == 0
        # PageTableWalker.scala:318–321, L2TLB.scala:558–566, and
        # Fabric SV:729,737,1638–1676. The parent truncates 0x86 to
        # the original local ID 6 on the modeled D return.
        self.pending = _ordinary(uid, Payload(4, 0, 6, 0x86, address, 7, 0, 0, False, False))
        return self.pending

    def complete_modeled_read(self, spec_miss_a_buffer_env, offer):
        assert self.pending == offer and spec_miss_a_buffer_env.status(offer.uid) == "delivered"
        # The peer supplies AccessAckData on the outstanding ID and selects
        # the addressed 8-byte PTE. The real leaf only carries channel A.
        assert (offer.enq.payload.source, offer.enq.payload.source & 0xF) == (0x86, 6)
        ptes = {
            0x80600118: ((0x80601000 >> 12) << 10) | 0x1,
            0x80601220: ((0xC0000000 >> 12) << 10) | 0x43,
        }
        pte = ptes[self._word_address()]
        self.pending = None
        page = (pte >> 10) << 12
        if self.level == 3:
            assert pte & 0xF == 0x1
            self.table_page = page
            self.level = 2
            return None
        assert pte & 0xFF == 0x43 and page % (1 << 30) == 0
        self.level = 1
        return page + (self.virtual_address & ((1 << 30) - 1))


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD")
async def test_sv48_ptw_fsm_get_single_slot(spec_miss_a_buffer_env):
    walk = Sv48PtwWalk()
    root = walk.miss("ptw-root")
    assert root.enq.payload.address == 0x80600100
    await _check_single(spec_miss_a_buffer_env, root)
    assert walk.complete_modeled_read(spec_miss_a_buffer_env, root) is None

    next_table = walk.miss("ptw-next")
    assert next_table.enq.payload.address == 0x80601200
    await _check_single(spec_miss_a_buffer_env, next_table)
    assert walk.complete_modeled_read(spec_miss_a_buffer_env, next_table) == 0xC0001000
    assert walk.pending is None
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@pytest.mark.scenario("S-ENQUEUE", "S-HEAD", "S-COMPACT")
async def test_sv48_ptw_fsm_get_with_independent_icache(spec_miss_a_buffer_env):
    walk = Sv48PtwWalk()
    instruction_mshr = InstructionMshr()
    # The data walk misses while the instruction stream already has a
    # separate executable translation. Each ICache line remains cold.
    for index, (table_line, translation) in enumerate(
        ((0x80600100, None), (0x80601200, 0xC0001000))
    ):
        ptw = walk.miss(f"ptw-{index}")
        assert ptw.enq.payload.address == table_line
        pc = DDR_START + 0x800100 + index * 4096
        fetch = instruction_mshr.miss(f"fetch-{index}", pc, pc)
        head, tail = (fetch, ptw) if index == 0 else (ptw, fetch)
        await _check_ordinary_pair(spec_miss_a_buffer_env, head, tail)
        instruction_mshr.accept_data(spec_miss_a_buffer_env, fetch)
        assert walk.complete_modeled_read(spec_miss_a_buffer_env, ptw) == translation

    assert walk.pending is None and instruction_mshr.pending is None
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "field,mask", [("source", 0x10), ("address", 1 << 42), ("alias", 1), ("alias", 2)]
)
async def test_ordinary_payload_checker_rejects_changed_field(spec_miss_a_buffer_env, field, mask):
    offer = DdrReadGrant(DDR_START | (1 << 42), 0, instruction=True).offer("fetch")
    await _accept(spec_miss_a_buffer_env, offer)
    await _hold(spec_miss_a_buffer_env, offer)

    def change_capture(capture):
        sample = capture.cycle
        assert sample.deq == offer.enq.payload and sample.deq_fire
        actual = replace(sample.deq, **{field: getattr(sample.deq, field) ^ mask})
        return replace(capture, cycle=replace(sample, deq=actual))

    spec_miss_a_buffer_env.inject_capture_for_selftest(change_capture)
    with pytest.raises(AssertionError, match=rf"(?s)spec_miss_a_buffer\.payload.*{field}"):
        await spec_miss_a_buffer_env.cycle(ready=True)
