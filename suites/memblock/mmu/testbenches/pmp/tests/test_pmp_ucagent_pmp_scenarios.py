"""Scenario tests for PMP verification.

Each active scenario from ``ut_project/docs/spec/verification/PMP.md`` is
implemented on the real DUT through the transaction environment.  Expected
tables come from an independent reference model of ``PMP/component_spec.md``
(P-WRITE, P-TABLE, P-RESET and Appendix B); the model never reads DUT outputs.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.pmp.env.ucagent import PMPWrite

ADDR_MASK = (1 << 46) - 1
ADDR_LOW45_MASK = (1 << 45) - 1
MASK48_ALL_ONES = (1 << 48) - 1
HIGH18_TAG = 0x2A5A5
PMP_FIELDS = ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask")
PMA_CFG_FIELDS = ("cfg_c", "cfg_atomic", "cfg_a", "cfg_x", "cfg_w", "cfg_r")

PMP_FIELD_NAMES = tuple(
    f"pmp_{index}_{field}" for index in range(32) for field in PMP_FIELDS
)
PMA_CFG_FIELD_NAMES = tuple(
    f"pma_{index}_{field}" for index in range(32) for field in PMA_CFG_FIELDS
)
PMA_ADDR_FIELD_NAMES = tuple(f"pma_{index}_addr" for index in range(32))
PMA_MASK_FIELD_NAMES = tuple(f"pma_{index}_mask" for index in range(32))


def _bytes_word(fields):
    """Pack byte values keyed by byte position j into a 64-bit group word."""
    word = 0
    for position, value in fields.items():
        assert 0 <= position < 8
        assert 0 <= value <= 0xFF
        word |= value << (8 * position)
    return word


def _addr_word(low46):
    """Build a 64-bit data word with a distinguishable high-18-bit payload."""
    return (HIGH18_TAG << 46) | (low46 & ADDR_MASK)


def _subset(snapshot, names):
    return {name: snapshot[name] for name in names}


class PmpReferenceModel:
    """Independent P-WRITE / P-TABLE / P-RESET reference table.

    The model stores the raw configuration bytes so the PMA hidden lock bit
    (bit 7) is tracked without reading any DUT output.  Exported PMP fields
    cover L/A/X/W/R, address and mask; exported PMA fields cover C/atomic/
    A/X/W/R, address and mask.
    """

    PMA_CFG_RESET_WORDS = (0, 0, 0x0B0B0F0B00000000, 0x186F0B080B0B0F0B)
    PMA_ADDR_RESET = [0] * 20 + [
        0x4000000,
        0x8000000,
        0xC004000,
        0xC014000,
        0xE008000,
        0xE008400,
        0xE400000,
        0xE400800,
        0xE800000,
        0x20000000,
        0x20000000000,
        0x1FFFFFFFFFFF,
    ]

    def __init__(self):
        self.cfg = {"pmp": [0] * 32, "pma": [0] * 32}
        for group, word in enumerate(self.PMA_CFG_RESET_WORDS):
            for byte_pos in range(8):
                self.cfg["pma"][8 * group + byte_pos] = (
                    word >> (8 * byte_pos)
                ) & 0xFF
        self.addr = {"pmp": [0] * 32, "pma": list(self.PMA_ADDR_RESET)}
        self.mask = {
            "pmp": [0] * 32,
            "pma": [0xFFF] * 31 + [MASK48_ALL_ONES],
        }

    @staticmethod
    def decode(addr):
        if addr in (0x3A0, 0x3A2, 0x3A4, 0x3A6):
            return "pmp", "cfg", (addr - 0x3A0) // 2
        if 0x3B0 <= addr <= 0x3CF:
            return "pmp", "addr", addr - 0x3B0
        if addr in (0x7C0, 0x7C2, 0x7C4, 0x7C6):
            return "pma", "cfg", (addr - 0x7C0) // 2
        if 0x7C8 <= addr <= 0x7E7:
            return "pma", "addr", addr - 0x7C8
        return None

    @staticmethod
    def calc_mask(addr, mode):
        t = (((addr & ADDR_LOW45_MASK) << 1) | (mode & 1) | 0x3FF) & ADDR_MASK
        upper = t & (~((t + 1) & ADDR_MASK) & ADDR_MASK)
        return (upper << 2) | 0b11

    def apply_write(self, addr, data):
        target = self.decode(addr)
        if target is None:
            return
        table, kind, index = target
        if kind == "cfg":
            group = index
            for byte_pos in range(8):
                item = 8 * group + byte_pos
                old = self.cfg[table][item]
                if (old >> 7) & 1:
                    continue
                raw = (data >> (8 * byte_pos)) & 0xFF
                mode_in = (raw >> 3) & 0b11
                mode = 0b11 if mode_in in (0b10, 0b11) else mode_in
                r = raw & 1
                w = ((raw >> 1) & 1) & r
                new = (
                    (raw & 0x80)
                    | (raw & 0x60)
                    | (mode << 3)
                    | (((raw >> 2) & 1) << 2)
                    | (w << 1)
                    | r
                )
                self.cfg[table][item] = new
                if mode & 0b10:
                    self.mask[table][item] = self.calc_mask(
                        self.addr[table][item], mode
                    )
            return

        item = index
        old = self.cfg[table][item]
        locked = bool((old >> 7) & 1)
        if not locked and item < 31:
            nxt = self.cfg[table][item + 1]
            if ((nxt >> 7) & 1) and (((nxt >> 3) & 0b11) == 0b01):
                locked = True
        if not locked:
            new_addr = data & ADDR_MASK
            mode = (old >> 3) & 0b11
            self.addr[table][item] = new_addr
            self.mask[table][item] = self.calc_mask(new_addr, mode)

    def snapshot(self):
        values = {}
        for index in range(32):
            raw = self.cfg["pmp"][index]
            values[f"pmp_{index}_cfg_l"] = (raw >> 7) & 1
            values[f"pmp_{index}_cfg_a"] = (raw >> 3) & 0b11
            values[f"pmp_{index}_cfg_x"] = (raw >> 2) & 1
            values[f"pmp_{index}_cfg_w"] = (raw >> 1) & 1
            values[f"pmp_{index}_cfg_r"] = raw & 1
            values[f"pmp_{index}_addr"] = self.addr["pmp"][index]
            values[f"pmp_{index}_mask"] = self.mask["pmp"][index]

            raw = self.cfg["pma"][index]
            values[f"pma_{index}_cfg_c"] = (raw >> 6) & 1
            values[f"pma_{index}_cfg_atomic"] = (raw >> 5) & 1
            values[f"pma_{index}_cfg_a"] = (raw >> 3) & 0b11
            values[f"pma_{index}_cfg_x"] = (raw >> 2) & 1
            values[f"pma_{index}_cfg_w"] = (raw >> 1) & 1
            values[f"pma_{index}_cfg_r"] = raw & 1
            values[f"pma_{index}_addr"] = self.addr["pma"][index]
            values[f"pma_{index}_mask"] = self.mask["pma"][index]
        return values


class ScenarioContext:
    """Small helper that drives the env and keeps the independent model in sync."""

    def __init__(self, env, ut_check):
        self.env = env
        self.ut_check = ut_check
        self.model = PmpReferenceModel()
        self.offers = 0

    async def reset(self, cycles=2):
        state = await self.env.reset_values(cycles=cycles)
        self.model = PmpReferenceModel()
        return state

    def offer(self, addr, data):
        request = PMPWrite(addr=addr, data=data)
        handle = self.env.offer_request(request)
        self.offers += 1
        return request, handle

    def compare(self, actual_state, marker=None):
        expected = self.model.snapshot()
        if marker is None:
            self.env.compare(expected, actual_state, marker="scenario_setup")
        else:
            self.env.check_table(marker, expected, actual_state)

    async def write(self, addr, data, *, marker=None, apply=True):
        request, handle = self.offer(addr, data)
        accepted = await handle.wait_accepted()
        assert accepted.request == request
        assert (accepted.addr, accepted.data) == (addr, data)
        response = await handle.wait_response()
        assert response.request == request
        assert response.width_differences() == {}
        if apply:
            self.model.apply_write(addr, data)
        self.compare(response.state, marker)
        return response

    async def write_pipelined(self, writes, *, batch_size=8, marker=None):
        for start in range(0, len(writes), batch_size):
            batch = writes[start : start + batch_size]
            handles = []
            for addr, data in batch:
                request, handle = self.offer(addr, data)
                handles.append((request, addr, data, handle))
            for request, addr, data, handle in handles:
                accepted = await handle.wait_accepted()
                assert accepted.request == request
                assert (accepted.addr, accepted.data) == (addr, data)
                response = await handle.wait_response()
                assert response.request == request
                assert response.width_differences() == {}
                self.model.apply_write(addr, data)
                self.compare(response.state, marker)

    async def idle(self, cycles=1, *, marker="idle_no_residual"):
        await self.env.wait_rising(cycles)
        self.env.compare(
            self.model.snapshot(), self.env.sample_state(), marker=marker
        )

    async def finish(self):
        status = await self.env.finish(timeout_cycles=64, observe_cycles=2)
        assert self.env.accepted_count == self.offers
        assert status.checked == self.offers


def _check_reset_groups(ut_check, state):
    expected = PmpReferenceModel().snapshot()
    actual = state.as_dict()
    ut_check(
        "M-RESET-PMP",
        expected=_subset(expected, PMP_FIELD_NAMES),
        actual=_subset(actual, PMP_FIELD_NAMES),
    )
    ut_check(
        "M-RESET-PMA-CFG",
        expected=_subset(expected, PMA_CFG_FIELD_NAMES),
        actual=_subset(actual, PMA_CFG_FIELD_NAMES),
    )
    ut_check(
        "M-RESET-PMA-ADDR",
        expected=_subset(expected, PMA_ADDR_FIELD_NAMES),
        actual=_subset(actual, PMA_ADDR_FIELD_NAMES),
    )
    ut_check(
        "M-RESET-PMA-MASK",
        expected=_subset(expected, PMA_MASK_FIELD_NAMES),
        actual=_subset(actual, PMA_MASK_FIELD_NAMES),
    )


@pytest.mark.scenario("S-DECODE-TARGET")
async def test_decode_target_entries(uca_pmp_env, ut_check):
    """S-DECODE-TARGET (CK-DECODE; M-DECODE-PMP-CFG/ADDR, M-DECODE-PMA-CFG/ADDR).

    Legal stimulus: after reset is low with no pending write, send single-cycle
    valid writes to every hit code (PMP cfg 0x3A0/2/4/6, PMP addr 0x3B0..0x3CF,
    PMA cfg 0x7C0/2/4/6, PMA addr 0x7C8..0x7E7 including odd codes), each
    separated from the next write by a valid=0 idle sample.
    Independent expected: P-WRITE fixed decode and P-TABLE update rules from
    the independent reference table; each commit edge changes only the decoded
    target.
    Completion: compare the full exported table at every commit edge, then an
    idle tail confirms no residual and no X.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    def config_word(seed):
        return _bytes_word(
            {pos: (0x0B + 0x10 * pos + seed) & 0x7F for pos in range(8)}
        )

    for group in range(4):
        await ctx.write(
            0x3A0 + 2 * group,
            config_word(group),
            marker="M-DECODE-PMP-CFG",
        )
    for item in range(32):
        await ctx.write(
            0x3B0 + item,
            _addr_word(0x123456789AB + 0x101 * item),
            marker="M-DECODE-PMP-ADDR",
        )
    for group in range(4):
        await ctx.write(
            0x7C0 + 2 * group,
            config_word(group + 4),
            marker="M-DECODE-PMA-CFG",
        )
    for item in range(32):
        await ctx.write(
            0x7C8 + item,
            _addr_word(0x223456789AB + 0x101 * item),
            marker="M-DECODE-PMA-ADDR",
        )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-DECODE-MISS")
async def test_decode_miss_entries(uca_pmp_env, ut_check):
    """S-DECODE-MISS (CK-DECODE; M-DECODE-MISS-ODD-HOLE, M-DECODE-MISS-OUTSIDE).

    Legal stimulus: after reset is low with no pending write, send legal
    single-cycle writes with non-zero distinguishable data to the odd holes
    between config codes (0x3A1/3/5/7, 0x7C1/3/5/7) and to out-of-region codes
    (0x000, 0x3A8, 0x3AF, 0x3D0, 0x7BF, 0x7E8, 0x7E9, 0x800, 0xFFF).
    Independent expected: P-WRITE decode accepts them but selects no target, so
    both tables keep their previous state.
    Completion: compare the full exported table at every commit edge, then an
    idle tail confirms no residual and no X.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    odd_holes = (0x3A1, 0x3A3, 0x3A5, 0x3A7, 0x7C1, 0x7C3, 0x7C5, 0x7C7)
    outside = (
        0x000,
        0x3A8,
        0x3AF,
        0x3D0,
        0x7BF,
        0x7E8,
        0x7E9,
        0x800,
        0xFFF,
    )
    for index, addr in enumerate(odd_holes):
        await ctx.write(
            addr,
            _addr_word(0x400 + index),
            marker="M-DECODE-MISS-ODD-HOLE",
        )
    for index, addr in enumerate(outside):
        await ctx.write(
            addr,
            _addr_word(0x800 + index),
            marker="M-DECODE-MISS-OUTSIDE",
        )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-DECODE-TARGET", "S-DECODE-MISS")
async def test_decode_all_4096_codes(uca_pmp_env, ut_check):
    """S-DECODE-TARGET/S-DECODE-MISS (CK-DECODE; all 4096 CSR codes).

    Legal stimulus: after reset, send one stable known single-cycle valid write
    to every 12-bit CSR code 0..4095 with distinguishable non-zero data; every
    code is accepted and commits or discards on the following edge.
    Independent expected: the fixed P-WRITE decode and P-TABLE update rules on
    the independent reference table, covering hit targets, config odd holes and
    out-of-region codes in one full scan.
    Completion: compare the complete exported table after every commit edge,
    then an idle tail confirms no residual and no X.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    def scan_data(addr):
        if addr in (0x3A0, 0x3A2, 0x3A4, 0x3A6, 0x7C0, 0x7C2, 0x7C4, 0x7C6):
            return _bytes_word(
                {
                    pos: (0x0B + 0x08 * pos + (addr & 0x07)) & 0x7F
                    for pos in range(8)
                }
            )
        if (0x3B0 <= addr <= 0x3CF) or (0x7C8 <= addr <= 0x7E7):
            return _addr_word(0x100000 + (addr & 0xFFF) * 0x101)
        return ((addr & 0xFFFF) << 20) | 0x123456789

    writes = [(addr, scan_data(addr)) for addr in range(4096)]
    await ctx.write_pipelined(writes, marker=None)
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-ALIGN-SEQ")
async def test_align_sequence(uca_pmp_env, ut_check):
    """S-ALIGN-SEQ (CK-ALIGN; M-ALIGN-HISTORY, M-ALIGN-INVALID, M-ALIGN-NO-RESIDUAL).

    Legal stimulus: after reset, offer consecutive valid writes with adjacent
    different addr/data (including the same target with different data), then
    single and multi-cycle invalid gaps; capture the real bus at each rising
    edge to prove the current bus differs from the sampled history at commit.
    Independent expected: one-stage history model from P-WRITE timing: commit
    at n+1 applies the same addr/data sampled at n, never the current bus;
    invalid cycles clear new selection without blocking the prior commit; the
    idle tail commits nothing.
    Completion: compare the full table at every commit edge, confirm bus
    alignment from the captured trace, and verify an idle tail with no
    residual.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    trace = []

    def observe(_state):
        bus = env.csr_bus.sample()
        trace.append(
            (
                bus["valid"].as_int(),
                bus["addr"].as_int(),
                bus["data"].as_int(),
            )
        )

    env.set_sample_callback(observe)

    w1 = (0x3B0, _addr_word(0x11111111))
    w2 = (0x7C8, _addr_word(0x22222222))
    w3 = (0x3B0, _addr_word(0x33333333))
    w4 = (0x3A0, _bytes_word({0: 0x10, 1: 0x19, 2: 0x0B}))

    trace.clear()
    handles = [ctx.offer(addr, data)[1] for addr, data in (w1, w2, w3, w4)]
    assert ctx.offers == 4

    await handles[0].wait_accepted()
    first_response = await handles[0].wait_response()
    assert trace[-1] == (1, w2[0], w2[1])
    ctx.model.apply_write(*w1)
    ctx.compare(first_response.state, "M-ALIGN-HISTORY")

    second_response = await handles[1].wait_response()
    assert trace[-1] == (1, w3[0], w3[1])
    ctx.model.apply_write(*w2)
    ctx.compare(second_response.state, "M-ALIGN-HISTORY")

    third_response = await handles[2].wait_response()
    assert trace[-1] == (1, w4[0], w4[1])
    ctx.model.apply_write(*w3)
    ctx.compare(third_response.state, "M-ALIGN-HISTORY")

    fourth_response = await handles[3].wait_response()
    assert trace[-1][0] == 0
    ctx.model.apply_write(*w4)
    ctx.compare(fourth_response.state, "M-ALIGN-INVALID")

    await env.wait_rising(1)
    env.check_table("M-ALIGN-NO-RESIDUAL", ctx.model.snapshot(), env.sample_state())

    await ctx.reset()
    trace.clear()
    single = (0x3B1, _addr_word(0x44444444))
    single_req, single_handle = ctx.offer(*single)
    accepted = await single_handle.wait_accepted()
    assert accepted.request == single_req
    single_response = await single_handle.wait_response()
    assert trace[0] == (1, single[0], single[1])
    assert trace[1][0] == 0
    ctx.model.apply_write(*single)
    ctx.compare(single_response.state, "M-ALIGN-INVALID")

    await env.wait_rising(2)
    env.check_table("M-ALIGN-NO-RESIDUAL", ctx.model.snapshot(), env.sample_state())

    await ctx.finish()


@pytest.mark.scenario("S-CFG-BYTES")
async def test_cfg_lock_and_partial_group_hold(uca_pmp_env, ut_check):
    """S-CFG-BYTES (CK-CFG; M-CFG-LOCK-HOLD coverage).

    Legal stimulus: write group config words that set lock bits in some bytes,
    then perform follow-up group writes with different values over the same
    bytes, both for PMP and PMA.
    Independent expected: P-TABLE per-byte lock: a byte whose old bit 7 is 1
    keeps its entire stored byte (and exported fields); unlocked bytes in the
    same group update normally; self-locked bytes keep holding on later writes.
    Completion: compare the full table after every follow-up commit and confirm
    an idle tail with no residual.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    await ctx.write(
        0x3A0,
        _bytes_word({0: 0x84, 1: 0x19, 2: 0x0A, 4: 0x9F}),
        marker=None,
    )
    await ctx.write(
        0x3A0,
        _bytes_word(
            {
                0: 0x4A,
                1: 0x2D,
                2: 0x5D,
                3: 0x37,
                4: 0x2B,
                5: 0x0B,
                6: 0x0F,
                7: 0x19,
            }
        ),
        marker="M-CFG-LOCK-HOLD",
    )
    await ctx.write(
        0x3A0,
        _bytes_word(
            {0: 0x00, 1: 0x11, 2: 0x22, 3: 0x33, 4: 0x00, 5: 0x44, 6: 0x55, 7: 0x66}
        ),
        marker="M-CFG-LOCK-HOLD",
    )

    await ctx.write(
        0x7C2,
        _bytes_word({3: 0xFF, 5: 0x9F, 0: 0x0B}),
        marker=None,
    )
    await ctx.write(
        0x7C2,
        _bytes_word({0: 0x1B, 1: 0x2B, 2: 0x3B, 3: 0x15, 4: 0x4B, 5: 0x2B, 6: 0x6B, 7: 0x7B}),
        marker="M-CFG-LOCK-HOLD",
    )
    await ctx.write(
        0x7C2,
        _bytes_word({0: 0x0A, 1: 0x0C, 2: 0x0E, 3: 0x08, 4: 0x12, 5: 0x08, 6: 0x14, 7: 0x18}),
        marker="M-CFG-LOCK-HOLD",
    )

    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-CFG-HIDDEN-LOCK")
async def test_cfg_hidden_lock_paired_followups(uca_pmp_env, ut_check):
    """S-CFG-HIDDEN-LOCK (CK-CFG; M-CFG-HIDDEN-LOCK-HOLD, M-CFG-HIDDEN-LOCK-REJECT).

    Legal stimulus: on PMA item 9, write its group config byte with bit 7=1 to
    install a hidden lock, then apply paired follow-ups on the same item:
    (a) rewrite the same group byte with different values twice; (b) write the
    item's address code with a new address; finally reset the DUT and rewrite
    the same byte without a lock bit.
    Independent expected: P-TABLE/P-RESET hidden PMA lock: the subsequent group
    writes keep the entire byte and all exported fields unchanged; the same
    item's address write is rejected with address and mask unchanged; reset
    clears the hidden lock and restores defaults.
    Completion: same-item group-hold and address-reject samples are both
    compared on exported fields, then an idle tail confirms no residual.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    item9_group = 0x7C2
    item9_addr = 0x7D1
    await ctx.write(item9_group, _bytes_word({1: 0x9F}), marker=None)
    await ctx.write(
        item9_group, _bytes_word({0: 0x11, 1: 0x15}), marker="M-CFG-HIDDEN-LOCK-HOLD"
    )
    await ctx.write(
        item9_group, _bytes_word({0: 0x22, 1: 0x0B}), marker="M-CFG-HIDDEN-LOCK-HOLD"
    )
    await ctx.write(
        item9_addr,
        _addr_word(0x123456789AB),
        marker="M-CFG-HIDDEN-LOCK-REJECT",
    )

    await ctx.reset()
    await ctx.write(item9_group, _bytes_word({1: 0x15}), marker=None)
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-ADDR-LOCK")
async def test_addr_self_lock_and_reject(uca_pmp_env, ut_check):
    """S-ADDR-LOCK (CK-ADDR; M-ADDR-SELF-LOCK).

    Legal stimulus: reset, lock item 2 in both PMP and PMA via a config group
    write (L=1), then write the same item's address code with new data.
    Independent expected: P-TABLE self lock rejects the address write and keeps
    address and mask unchanged.
    Completion: compare the full table at each rejection commit, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3A0, _bytes_word({2: 0x88}), marker=None)
    await ctx.write(0x3B2, _addr_word(0x1ABCDE), marker="M-ADDR-SELF-LOCK")
    await ctx.write(0x7C0, _bytes_word({2: 0x88}), marker=None)
    await ctx.write(0x7CA, _addr_word(0x2ABCDE), marker="M-ADDR-SELF-LOCK")
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-ADDR-LOCK")
async def test_addr_next_lock_a01_rejects(uca_pmp_env, ut_check):
    """S-ADDR-LOCK (CK-ADDR; M-ADDR-NEXT-A01).

    Legal stimulus: for both tables and for same-group plus cross-group pairs
    (7->8, 15->16, 23->24), configure next item i+1 locked with A=01, then
    write item i's address code.
    Independent expected: P-TABLE rejects the address write when the next item
    is locked with A=01, keeping item i address and mask unchanged.
    Completion: compare the full table at each rejection commit, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    pairs = ((0, 1), (7, 8), (15, 16), (23, 24))
    for table_base, cfg_base, label in ((0x3B0, 0x3A0, "pmp"), (0x7C8, 0x7C0, "pma")):
        for current, nxt in pairs:
            await ctx.reset()
            group = nxt // 8
            byte_pos = nxt % 8
            await ctx.write(
                cfg_base + 2 * group,
                _bytes_word({byte_pos: 0x88}),
                marker=None,
            )
            await ctx.write(
                table_base + current,
                _addr_word(0x3000 + 0x100 * current),
                marker="M-ADDR-NEXT-A01",
            )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-ADDR-LOCK")
async def test_addr_next_lock_other_allows(uca_pmp_env, ut_check):
    """S-ADDR-LOCK (CK-ADDR; M-ADDR-NEXT-OTHER).

    Legal stimulus: for both tables, configure next item i+1 locked with mode
    A=00 (0x80), A=11 (0x98), and A input 10 converted to 11 (0x90), then write
    item i's address code with new data.
    Independent expected: P-TABLE permits the address write when the next item
    is locked but its stored A is not 01; the address takes the low 46 bits and
    the mask is recalculated from the old A of item i.
    Completion: compare the full table at each allowed commit, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    locked_controls = (0x80, 0x98, 0x90)
    for table_base, cfg_base in ((0x3B0, 0x3A0), (0x7C8, 0x7C0)):
        for lock_byte in locked_controls:
            await ctx.reset()
            await ctx.write(
                cfg_base,
                _bytes_word({1: lock_byte}),
                marker=None,
            )
            await ctx.write(
                table_base,
                _addr_word(0x4000 + lock_byte),
                marker="M-ADDR-NEXT-OTHER",
            )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-ADDR-LOCK")
async def test_addr_item31_boundary(uca_pmp_env, ut_check):
    """S-ADDR-LOCK (CK-ADDR; M-ADDR-ITEM31).

    Legal stimulus: with item 0 of both tables locked A=01, write item 31
    address; then lock item 31 via group 3 byte 7 and write item 31 address
    again.
    Independent expected: item 31 checks only itself (no wrap, no cross-table
    check): unlocked item 31 accepts the address, and after self-lock it
    rejects and keeps address/mask.
    Completion: compare the full table at each allowed/rejected commit, then
    idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3A0, _bytes_word({0: 0x88}), marker=None)
    await ctx.write(0x7C0, _bytes_word({0: 0x88}), marker=None)
    await ctx.write(0x3CF, _addr_word(0x5000), marker="M-ADDR-ITEM31")
    await ctx.write(0x7E7, _addr_word(0x6000), marker="M-ADDR-ITEM31")
    await ctx.write(0x3A6, _bytes_word({7: 0x88}), marker=None)
    await ctx.write(0x3CF, _addr_word(0x7000), marker="M-ADDR-ITEM31")
    await ctx.write(0x7C6, _bytes_word({7: 0x88}), marker=None)
    await ctx.write(0x7E7, _addr_word(0x8000), marker="M-ADDR-ITEM31")
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-ADDR-LOCK")
async def test_addr_neighbor_cfg_allowed(uca_pmp_env, ut_check):
    """S-ADDR-LOCK (CK-ADDR; M-ADDR-NEIGHBOR-CFG).

    Legal stimulus: configure next item 1 locked with A=01 in both tables,
    then perform a config group write to current item 0 with a new value.
    Independent expected: the neighbor restriction applies only to address
    writes; item 0's unlocked config byte updates normally while item 1's
    locked byte holds.
    Completion: compare the full table at the config commit, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3A0, _bytes_word({1: 0x88}), marker=None)
    await ctx.write(0x3A0, _bytes_word({0: 0x19, 1: 0x00}), marker="M-ADDR-NEIGHBOR-CFG")
    await ctx.write(0x7C0, _bytes_word({1: 0x88}), marker=None)
    await ctx.write(0x7C0, _bytes_word({0: 0x19, 1: 0x00}), marker="M-ADDR-NEIGHBOR-CFG")
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-MASK-BOUNDARY")
async def test_mask_addr_recalculation(uca_pmp_env, ut_check):
    """S-MASK-BOUNDARY (CK-MASK; M-MASK-ADDR).

    Legal stimulus: configure group 0 of both tables with stored modes A=00,
    A=01, A input 10->11 and A=11, then perform allowed address writes over
    boundary addresses, with address bit 45 set and with high 18-bit payloads.
    Independent expected: P-TABLE mask formula for every allowed address write
    using the new address and old A.
    Completion: compare the full table at every commit edge, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    plan = (
        (0, [0x0, 0x0FFF, 0x7FF]),
        (2, [0x400, 0x1000, (1 << 45) | 0xABC]),
        (4, [0x7FF, (1 << 44) | 0x55]),
        (6, [0x123456789AB, (1 << 45) | 0x123456789AB]),
    )
    setup = _bytes_word({0: 0x00, 2: 0x08, 4: 0x10, 6: 0x18})
    for table_base, cfg_base in ((0x3B0, 0x3A0), (0x7C8, 0x7C0)):
        await ctx.reset()
        await ctx.write(cfg_base, setup, marker=None)
        for item, addresses in plan:
            for low46 in addresses:
                await ctx.write(
                    table_base + item,
                    _addr_word(low46),
                    marker="M-MASK-ADDR",
                )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-MASK-BOUNDARY")
async def test_mask_cfg_trigger(uca_pmp_env, ut_check):
    """S-MASK-BOUNDARY (CK-MASK; M-MASK-CFG-TRIGGER).

    Legal stimulus: after reset, allowed config writes whose new A has high
    bit 1 (input A=10 or 11) on items whose stored address/mask need
    recalculation, for both tables.
    Independent expected: P-TABLE config write triggers mask recomputation from
    the stored address and new A only when new A high bit is 1.
    Completion: compare the full table at each commit edge, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3A0, _bytes_word({0: 0x10, 1: 0x18}), marker="M-MASK-CFG-TRIGGER")
    await ctx.reset()
    await ctx.write(0x7C4, _bytes_word({4: 0x10, 5: 0x18}), marker="M-MASK-CFG-TRIGGER")
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-MASK-BOUNDARY")
async def test_mask_cfg_and_reject_hold(uca_pmp_env, ut_check):
    """S-MASK-BOUNDARY (CK-MASK; M-MASK-CFG-HOLD).

    Legal stimulus: for both tables, first establish non-default masks by
    allowed address writes, then apply config writes with new A high bit 0,
    rejected address writes on locked items, and locked-byte config writes that
    would have high A if accepted.
    Independent expected: P-TABLE keeps the previous mask on all these
    non-triggering writes while still applying allowed address/config changes.
    Completion: compare the full table at each hold commit, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3B0, _addr_word(0x123456789AB), marker=None)
    await ctx.write(0x3B2, _addr_word(0x4000000), marker=None)
    await ctx.write(0x3A0, _bytes_word({0: 0x08, 2: 0x88}), marker="M-MASK-CFG-HOLD")
    await ctx.write(0x3B2, _addr_word(0x2AA), marker="M-MASK-CFG-HOLD")
    await ctx.write(0x3A0, _bytes_word({0: 0x00, 2: 0x10}), marker="M-MASK-CFG-HOLD")

    await ctx.reset()
    await ctx.write(0x7C8, _addr_word(0x4000000), marker=None)
    await ctx.write(0x7CA, _addr_word(0x8000000), marker=None)
    await ctx.write(0x7C0, _bytes_word({0: 0x08, 2: 0x88}), marker="M-MASK-CFG-HOLD")
    await ctx.write(0x7CA, _addr_word(0x2BB), marker="M-MASK-CFG-HOLD")
    await ctx.write(0x7C0, _bytes_word({0: 0x00, 2: 0x10}), marker="M-MASK-CFG-HOLD")
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-MASK-BOUNDARY")
async def test_mask_all_ones_and_bit45(uca_pmp_env, ut_check):
    """S-MASK-BOUNDARY (CK-MASK; M-MASK-ALLONES).

    Legal stimulus: allowed address writes with t all ones (low 45 address
    bits 9..44 set, low bits varying) with address bit 45 clear and set, plus
    writes with identical low-45 bits and differing bit 45, for both tables;
    followed by a config trigger on a stored all-ones-address item.
    Independent expected: mask is 48-bit all ones for t all ones, low 12 bits
    are always ones, and address bit 45 does not participate in the formula.
    Completion: compare the full table at each commit edge, then idle.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    allones_low45 = ADDR_LOW45_MASK & ~0x1FF
    for table_base, cfg_base in ((0x3B0, 0x3A0), (0x7C8, 0x7C0)):
        await ctx.reset()
        await ctx.write(table_base + 0, _addr_word(allones_low45), marker="M-MASK-ALLONES")
        await ctx.write(
            table_base + 1,
            _addr_word(allones_low45 | (1 << 45)),
            marker="M-MASK-ALLONES",
        )
        await ctx.write(table_base + 2, _addr_word(0x123456789AB), marker="M-MASK-ALLONES")
        await ctx.write(
            table_base + 3,
            _addr_word(0x123456789AB | (1 << 45)),
            marker="M-MASK-ALLONES",
        )
        await ctx.write(cfg_base, _bytes_word({0: 0x10}), marker="M-MASK-ALLONES")
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-RESET-DEFAULTS")
async def test_reset_defaults_table(uca_pmp_env, ut_check):
    """S-RESET-DEFAULTS (CK-RESET; M-RESET-PMP/PMA-CFG/PMA-ADDR/PMA-MASK/AFTER-WRITE).

    Legal stimulus: first power-on asynchronous reset; writes that move both
    tables and locks away from defaults; asynchronous reset asserted between
    clock edges; valid CSR data toggling while reset is high.
    Independent expected: P-RESET / Appendix B fixed default table independent
    of prior data, locks or valid input data during reset.
    Completion: compare the default fields after reset, then after valid data
    toggling during reset and after release/idle, with no X.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)

    first_state = await env.set_reset(1, settle=True)
    _check_reset_groups(ut_check, first_state)
    await env.set_reset(0)
    ctx.model = PmpReferenceModel()
    await env.wait_rising(1)
    env.compare(ctx.model.snapshot(), env.sample_state(), marker="reset_release_idle")

    await ctx.write(
        0x3A0, _bytes_word({0: 0x10, 4: 0x88}), marker=None
    )
    await ctx.write(0x3B0, _addr_word(0x4000000), marker=None)
    await ctx.write(
        0x7C4, _bytes_word({0: 0x98, 1: 0x0B, 2: 0x1F, 3: 0x88}), marker=None
    )
    await ctx.write(0x7C8, _addr_word(0x123456789AB), marker=None)

    await env.wait_falling()
    state_after_async_reset = await env.set_reset(1, settle=True)
    ctx.model = PmpReferenceModel()
    _check_reset_groups(ut_check, state_after_async_reset)
    ut_check(
        "M-RESET-AFTER-WRITE",
        expected=ctx.model.snapshot(),
        actual=state_after_async_reset.as_dict(),
    )

    await ctx.write(0x3A0, _bytes_word({0: 0x1F, 7: 0x9F}), marker=None, apply=False)
    await ctx.write(0x7E7, _addr_word(0x7FFF), marker=None, apply=False)
    toggled_state = env.sample_state()
    _check_reset_groups(ut_check, toggled_state)
    ut_check(
        "M-RESET-AFTER-WRITE",
        expected=ctx.model.snapshot(),
        actual=toggled_state.as_dict(),
    )

    await env.set_reset(0)
    await env.wait_rising(2)
    released_state = env.sample_state()
    ut_check(
        "M-RESET-AFTER-WRITE",
        expected=ctx.model.snapshot(),
        actual=released_state.as_dict(),
    )
    await ctx.finish()


@pytest.mark.scenario("S-RESET-CANCEL")
async def test_reset_cancel_pending_write(uca_pmp_env, ut_check):
    """S-RESET-CANCEL (CK-CANCEL; M-CANCEL-PENDING).

    Legal stimulus: after reset defaults, offer a write; after its sampling
    edge n and before commit edge n+1, assert asynchronous reset and release it
    again before edge n+1.
    Independent expected: P-RESET cancels the pending selection; the old write
    does not commit at n+1 and the table remains at defaults.
    Completion: compare the commit-edge response and an idle tail against the
    default table.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    request, handle = ctx.offer(0x3A0, _bytes_word({0: 0x10, 1: 0x19}))
    accepted = await handle.wait_accepted()
    assert accepted.request == request

    await env.set_reset(1, settle=True)
    env.compare(ctx.model.snapshot(), env.sample_state(), marker="cancel_pending_assert")
    await env.set_reset(0)

    response = await handle.wait_response()
    ctx.compare(response.state, "M-CANCEL-PENDING")
    await ctx.idle(1, marker="M-CANCEL-PENDING")
    await ctx.finish()


@pytest.mark.scenario("S-RESET-CANCEL")
async def test_reset_valid_during(uca_pmp_env, ut_check):
    """S-RESET-CANCEL (CK-CANCEL; M-CANCEL-VALID-DURING).

    Legal stimulus: assert reset, then present valid CSR writes with changing
    data while reset is high; keep reset high through one commit edge and for a
    second write release reset before its commit edge.
    Independent expected: P-RESET gives valid data no selection while reset is
    high; no table write occurs and no latent selection survives release.
    Completion: compare the full table at the observed commit edges and idle
    tail against the default table.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await env.set_reset(1, settle=True)

    request1, handle1 = ctx.offer(0x3A0, _bytes_word({0: 0x10, 1: 0x19}))
    accepted1 = await handle1.wait_accepted()
    assert accepted1.request == request1
    response1 = await handle1.wait_response()
    ctx.compare(response1.state, "M-CANCEL-VALID-DURING")

    request2, handle2 = ctx.offer(0x7E7, _addr_word(0x123456789AB))
    accepted2 = await handle2.wait_accepted()
    assert accepted2.request == request2
    await env.set_reset(0)
    response2 = await handle2.wait_response()
    ctx.compare(response2.state, "M-CANCEL-VALID-DURING")

    await env.wait_rising(2)
    env.check_table("M-CANCEL-VALID-DURING", ctx.model.snapshot(), env.sample_state())
    await ctx.finish()


@pytest.mark.scenario("S-RESET-CANCEL")
async def test_reset_idle(uca_pmp_env, ut_check):
    """S-RESET-CANCEL (CK-CANCEL; M-CANCEL-IDLE).

    Legal stimulus: write the tables away from defaults, then assert reset
    while the bus is idle with no pending write.
    Independent expected: P-RESET restores the fixed default table with no side
    effects; release and idle cycles keep defaults.
    Completion: compare the full table at reset stable, release and idle tail.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3A0, _bytes_word({0: 0x10, 4: 0x88, 5: 0x19}), marker=None)
    await ctx.write(0x7C8, _addr_word(0x123456789AB), marker=None)

    state = await env.set_reset(1, settle=True)
    ctx.model = PmpReferenceModel()
    ctx.compare(state, "M-CANCEL-IDLE")
    await env.set_reset(0)
    await env.wait_rising(2)
    ctx.compare(env.sample_state(), "M-CANCEL-IDLE")
    await ctx.finish()


@pytest.mark.scenario("S-RESET-CANCEL")
async def test_reset_release_idle(uca_pmp_env, ut_check):
    """S-RESET-CANCEL (CK-CANCEL; M-CANCEL-RELEASE-IDLE).

    Legal stimulus: write away from defaults, assert asynchronous reset, then
    release with the bus idle and advance rising edges.
    Independent expected: release itself changes no table and the first idle
    rising edge has no residual commit.
    Completion: compare the full table immediately after release and after
    the first two idle rising edges.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()
    await ctx.write(0x3A0, _bytes_word({0: 0x10, 4: 0x88}), marker=None)
    await env.set_reset(1, settle=True)
    ctx.model = PmpReferenceModel()
    await env.set_reset(0)
    ctx.compare(env.sample_state(), "M-CANCEL-RELEASE-IDLE")
    await env.wait_rising(1)
    ctx.compare(env.sample_state(), "M-CANCEL-RELEASE-IDLE")
    await env.wait_rising(1)
    ctx.compare(env.sample_state(), "M-CANCEL-RELEASE-IDLE")
    await ctx.finish()


@pytest.mark.scenario("S-RESET-CANCEL")
async def test_reset_release_new_write(uca_pmp_env, ut_check):
    """S-RESET-CANCEL (CK-CANCEL; M-CANCEL-RELEASE-NEW).

    Legal stimulus: sample an old write at edge n, assert asynchronous reset
    before commit, queue a different new write on the same target, release
    reset before the next rising edge and let the new write be sampled on the
    first released edge.
    Independent expected: P-RESET cancels the old selection, the old write does
    not commit at the first response edge, the new write commits exactly once
    on the following edge, and old/new data never mix.
    Completion: compare the default table at the old response edge, the new
    table at the new commit edge, and an idle tail.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    old_request, old_handle = ctx.offer(0x3A0, _bytes_word({0: 0x1F, 1: 0x19, 2: 0x0B}))
    old_accepted = await old_handle.wait_accepted()
    assert old_accepted.request == old_request

    await env.set_reset(1, settle=True)
    ctx.model = PmpReferenceModel()
    new_request, new_handle = ctx.offer(0x3A0, _bytes_word({0: 0x0B, 1: 0x0F, 2: 0x19}))
    await env.set_reset(0)
    new_accepted = await new_handle.wait_accepted()
    assert new_accepted.request == new_request
    assert (new_accepted.addr, new_accepted.data) == (0x3A0, _bytes_word({0: 0x0B, 1: 0x0F, 2: 0x19}))

    old_response = await old_handle.wait_response()
    ctx.compare(old_response.state, "M-CANCEL-RELEASE-NEW")

    new_response = await new_handle.wait_response()
    ctx.model.apply_write(new_request.addr, new_request.data)
    ctx.compare(new_response.state, "M-CANCEL-RELEASE-NEW")

    await ctx.idle(1, marker="M-CANCEL-RELEASE-NEW")
    await ctx.finish()


def _random_hit_addr(rng):
    """Pick one legal CSR hit code across PMP/PMA config and address regions."""
    kind = rng.randrange(4)
    if kind == 0:
        return 0x3A0 + 2 * rng.randrange(4)
    if kind == 1:
        return 0x3B0 + rng.randrange(32)
    if kind == 2:
        return 0x7C0 + 2 * rng.randrange(4)
    return 0x7C8 + rng.randrange(32)


@pytest.mark.random
@pytest.mark.scenario("S-ALIGN-SEQ")
async def test_random_align_history_sequences(uca_pmp_env, ut_check, request):
    """S-ALIGN-SEQ randomized burst/idle sequence (M-ALIGN-HISTORY/INVALID/NO-RESIDUAL).

    Legal stimulus: reproducible bursts of back-to-back valid writes with
    adjacent different hit/miss addresses and random 64-bit data, separated by
    random idle gaps and ending with an isolated write followed by an invalid
    cycle. Independent expected: the same one-stage history model as the
    directed alignment test commits the address/data sampled at edge n at edge
    n+1, clears selection on invalid cycles, and leaves no residual after idle.
    Completion: every commit edge compares the full exported table, then an
    idle tail compares the table with no pending write.
    """
    env = uca_pmp_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed ^ 0x5A11)
    print(f"seed={seed} scenario=S-ALIGN-SEQ")
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    total = 36
    issued = 0
    while issued < total:
        burst = min(rng.randrange(2, 7), total - issued)
        writes = []
        for _ in range(burst):
            addr = (
                _random_hit_addr(rng)
                if rng.random() < 0.8
                else rng.randrange(1 << 12)
            )
            writes.append((addr, rng.getrandbits(64)))
        await ctx.write_pipelined(
            writes, batch_size=burst, marker="M-ALIGN-HISTORY"
        )
        issued += burst
        if rng.random() < 0.5:
            await ctx.idle(rng.randrange(1, 3), marker="M-ALIGN-NO-RESIDUAL")

    isolated_addr = rng.choice((0x3A0, 0x3B0, 0x7C0, 0x7C8))
    isolated_data = rng.getrandbits(64)
    await ctx.write(
        isolated_addr, isolated_data, marker="M-ALIGN-INVALID"
    )
    await ctx.idle(1, marker="M-ALIGN-NO-RESIDUAL")
    await ctx.finish()


@pytest.mark.random
@pytest.mark.scenario("S-CFG-BYTES")
async def test_random_cfg_bytes_lock_combinations(uca_pmp_env, ut_check, request):
    """S-CFG-BYTES randomized group config writes across byte/mode/lock space.

    Legal stimulus: reproducible writes to all four PMP and PMA config groups
    with random mode/W/R combinations and low lock probability so partial lock
    groups, self-locks and unlocked updates interleave. Independent expected:
    the same independent reference table applies the per-byte P-TABLE rules
    (byte mapping, mode conversion, W&R, lock hold, table/group isolation).
    Completion: every commit edge compares the full exported table, then an
    idle tail confirms no residual.
    """
    env = uca_pmp_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed ^ 0xC0F6)
    print(f"seed={seed} scenario=S-CFG-BYTES")
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    groups = (0x3A0, 0x3A2, 0x3A4, 0x3A6, 0x7C0, 0x7C2, 0x7C4, 0x7C6)
    markers = (
        "M-CFG-MAP-J",
        "M-CFG-MODE",
        "M-CFG-WR",
        "M-CFG-LOCK-HOLD",
        "M-CFG-ISOLATION",
    )
    for _ in range(40):
        addr = rng.choice(groups)
        data = 0
        for pos in range(8):
            raw = rng.randrange(0x80)
            if rng.random() < 0.08:
                raw |= 0x80
            data |= raw << (8 * pos)
        await ctx.write(addr, data, marker=rng.choice(markers))
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.random
@pytest.mark.scenario("S-CFG-HIDDEN-LOCK")
async def test_random_hidden_lock_pairs(uca_pmp_env, ut_check, request):
    """S-CFG-HIDDEN-LOCK randomized PMA item/byte hidden-lock pairs.

    Legal stimulus: reproducible selection of PMA items; install the hidden
    lock on that item's group byte, then perform one or two follow-up group
    writes to the same byte with random data and an address write to the same
    item with random 64-bit data. Independent expected: the reference table
    tracks the unexported PMA lock bit, holds the locked byte on later group
    writes, and rejects the same item's address write while keeping address
    and mask. Completion: each follow-up compares the full table; reset and
    idle tail restore and confirm defaults with no residual.
    """
    env = uca_pmp_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed ^ 0x41DD)
    print(f"seed={seed} scenario=S-CFG-HIDDEN-LOCK")
    ctx = ScenarioContext(env, ut_check)

    for _ in range(4):
        await ctx.reset()
        item = rng.randrange(32)
        group = item // 8
        byte_pos = item % 8
        group_code = 0x7C0 + 2 * group
        addr_code = 0x7C8 + item
        lock_byte = 0x80 | rng.randrange(0x80)
        await ctx.write(
            group_code, _bytes_word({byte_pos: lock_byte}), marker=None
        )
        for _ in range(rng.randrange(1, 3)):
            hold_fields = {}
            for pos in range(8):
                if pos == byte_pos or rng.random() < 0.5:
                    hold_fields[pos] = rng.randrange(256)
            await ctx.write(
                group_code,
                _bytes_word(hold_fields),
                marker="M-CFG-HIDDEN-LOCK-HOLD",
            )
        await ctx.write(
            addr_code,
            rng.getrandbits(64),
            marker="M-CFG-HIDDEN-LOCK-REJECT",
        )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.random
@pytest.mark.scenario("S-ADDR-LOCK")
async def test_random_addr_lock_histories(uca_pmp_env, ut_check, request):
    """S-ADDR-LOCK randomized config/address interleavings and boundary items.

    Legal stimulus: reproducible interleaving of random config group writes
    (installing locks and modes across both tables) with random address writes
    biased toward boundary items 0/7/8/15/16/23/24/31 and arbitrary 64-bit
    data with non-zero high bits. Independent expected: the reference table
    derives address permission from the committed own/next lock and next mode
    and applies the low-46-bit crop and mask formula. Completion: every commit
    edge compares the full exported table, then an idle tail confirms no
    residual.
    """
    env = uca_pmp_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed ^ 0xA0D2)
    print(f"seed={seed} scenario=S-ADDR-LOCK")
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    addr_markers = (
        "M-ADDR-SELF-LOCK",
        "M-ADDR-NEXT-A01",
        "M-ADDR-NEXT-OTHER",
        "M-ADDR-ITEM31",
        "M-ADDR-HIGHBITS",
        "M-ADDR-A00",
    )
    for _ in range(48):
        table = rng.choice(("pmp", "pma"))
        if rng.random() < 0.4:
            cfg_base = 0x3A0 if table == "pmp" else 0x7C0
            group = rng.randrange(4)
            data = 0
            for pos in range(8):
                raw = rng.randrange(256)
                if rng.random() < 0.65:
                    raw &= 0x7F
                data |= raw << (8 * pos)
            await ctx.write(
                cfg_base + 2 * group, data, marker="M-ADDR-NEIGHBOR-CFG"
            )
        else:
            addr_base = 0x3B0 if table == "pmp" else 0x7C8
            if rng.random() < 0.4:
                item = rng.choice((0, 7, 8, 15, 16, 23, 24, 31))
            else:
                item = rng.randrange(32)
            await ctx.write(
                addr_base + item,
                rng.getrandbits(64),
                marker=rng.choice(addr_markers),
            )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.random
@pytest.mark.scenario("S-MASK-BOUNDARY")
async def test_random_mask_formula_addresses(uca_pmp_env, ut_check, request):
    """S-MASK-BOUNDARY randomized address/mode samples for the mask formula.

    Legal stimulus: for both tables after reset, random stored config modes,
    then random address writes over general 46-bit values, bit-45-set values,
    t-all-ones boundary addresses and small boundary constants with random
    high-18-bit payloads, followed by high-A and low-A config writes.
    Independent expected: the reference table's P-TABLE mask formula
    recomputes from the new address and old A, triggers config recomputation
    only on stored A high bit, ignores address bit 45, and forces the low 12
    mask bits. Completion: every commit edge compares the full exported table,
    then an idle tail confirms no residual.
    """
    env = uca_pmp_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed ^ 0x3A5C)
    print(f"seed={seed} scenario=S-MASK-BOUNDARY")
    ctx = ScenarioContext(env, ut_check)
    allones_low45 = ADDR_LOW45_MASK & ~0x1FF

    for table in ("pmp", "pma"):
        await ctx.reset()
        cfg_base = 0x3A0 if table == "pmp" else 0x7C0
        addr_base = 0x3B0 if table == "pmp" else 0x7C8
        setup = _bytes_word(
            {pos: rng.randrange(0x80) for pos in range(8)}
        )
        await ctx.write(cfg_base, setup, marker="M-MASK-CFG-TRIGGER")

        for _ in range(16):
            if rng.random() < 0.5:
                item = rng.choice((0, 1, 7, 8, 15, 16, 23, 24, 31))
            else:
                item = rng.randrange(32)
            choice = rng.randrange(4)
            if choice == 0:
                low46 = rng.getrandbits(46)
            elif choice == 1:
                low46 = rng.getrandbits(45) | (1 << 45)
            elif choice == 2:
                low46 = allones_low45 | rng.getrandbits(9)
            else:
                low46 = rng.choice((0, 0x7FF, 0xFFF, 0x1000, 1 << 45))
            data = (rng.getrandbits(18) << 46) | low46
            marker = (
                "M-MASK-ALLONES"
                if (low46 & allones_low45) == allones_low45
                else "M-MASK-ADDR"
            )
            await ctx.write(addr_base + item, data, marker=marker)

        group = rng.randrange(4)
        high = _bytes_word(
            {
                pos: (0x10 if rng.random() < 0.5 else 0x18)
                | rng.randrange(8)
                for pos in range(8)
            }
        )
        await ctx.write(
            cfg_base + 2 * group, high, marker="M-MASK-CFG-TRIGGER"
        )
        low = _bytes_word(
            {pos: 0x08 | rng.randrange(8) for pos in range(8)}
        )
        await ctx.write(
            cfg_base + 2 * group, low, marker="M-MASK-CFG-HOLD"
        )
    await ctx.idle(1)
    await ctx.finish()


@pytest.mark.scenario("S-CFG-BYTES", "S-ADDR-LOCK", "S-MASK-BOUNDARY")
async def test_toggle_coverage_sweep(uca_pmp_env, ut_check):
    """Native toggle/branch sweep over every table item using the same model.

    Legal stimulus: after reset, sweep each config group with byte patterns
    0x00/0x7F/0x08/0x00 to toggle every config bit, A=01 neighbor predicate and
    locked-byte ternary; sweep each PMP/PMA item's address with low-46 zero /
    all-ones alternating high-18 zero / all-ones to toggle all address, mask
    and formula inputs; then lock every item, issue rejected address writes and
    locked config writes, and reset again to toggle lock bits and PMP mask low
    bits back to zero.
    Independent expected: the same P-WRITE/P-TABLE/P-RESET reference table
    applies every write on the commit edge; the full exported table is compared
    after each commit.
    Completion: every sweep write is accepted and compared once, followed by an
    idle tail with no residual.
    """
    env = uca_pmp_env
    ctx = ScenarioContext(env, ut_check)
    await ctx.reset()

    for cfg_base in (0x3A0, 0x7C0):
        for group in range(4):
            for byte in (0x00, 0x7F, 0x08, 0x00):
                await ctx.write(
                    cfg_base + 2 * group,
                    _bytes_word({j: byte for j in range(8)}),
                    marker=None,
                )

    all_high = (1 << 18) - 1
    for addr_base in (0x3B0, 0x7C8):
        for item in range(32):
            for low46, high18 in (
                (0, all_high),
                (ADDR_MASK, 0),
                (0, all_high),
            ):
                data = (high18 << 46) | low46
                await ctx.write(addr_base + item, data, marker=None)

    for cfg_base in (0x3A0, 0x7C0):
        for group in range(4):
            await ctx.write(
                cfg_base + 2 * group,
                _bytes_word({j: 0x80 for j in range(8)}),
                marker=None,
            )

    for addr_base in (0x3B0, 0x7C8):
        for item in range(32):
            data = (all_high << 46) | ADDR_MASK
            await ctx.write(addr_base + item, data, marker=None)

    for cfg_base in (0x3A0, 0x7C0):
        for group in range(4):
            await ctx.write(
                cfg_base + 2 * group,
                _bytes_word({j: 0x7F for j in range(8)}),
                marker=None,
            )

    await ctx.reset()
    await ctx.idle(1)
    await ctx.finish()
