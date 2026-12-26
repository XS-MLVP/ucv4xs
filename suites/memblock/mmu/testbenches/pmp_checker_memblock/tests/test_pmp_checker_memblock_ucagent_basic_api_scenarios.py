"""Real-DUT basic API functional scenarios for PMPChecker_9.

Each scenario goes through the public transaction API (offer/accept/
wait_response or send), uses fixed answers derived from the provided
component specification as the independent oracle, and settles every
obligation through finish().
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import PMPCheckerRequest
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import MASK48, PMAEntry, PMPEntry, make_pma_table, make_pmp_table


def resp(*, ld=0, st=0, instr=0, mmio=0):
    return {
        "io_resp_ld": ld,
        "io_resp_st": st,
        "io_resp_instr": instr,
        "io_resp_mmio": mmio,
    }


def pma_allow_all(**overrides):
    fields = {
        "cfg_a": 2,
        "cfg_c": 1,
        "cfg_atomic": 1,
        "cfg_x": 1,
        "cfg_w": 1,
        "cfg_r": 1,
        "mask": MASK48,
    }
    fields.update(overrides)
    return make_pma_table({0: PMAEntry(**fields)})


def pmp_entry(**overrides):
    fields = {"cfg_a": 2, "mask": MASK48}
    fields.update(overrides)
    return PMPEntry(**fields)


@pytest.mark.api
@pytest.mark.scenario("SC-SAMPLE-ACCEPT")
@pytest.mark.scenario("SC-SAMPLE-HOLD")
@pytest.mark.asyncio
async def test_basic_transaction_offer_accept_response_finish(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    request = PMPCheckerRequest(addr=0x0, cmd=0, mode=0, debug=0)
    first_expected = resp(ld=1, mmio=1)

    handle = env.offer(
        request,
        matrix_id="M-SAMPLE-ACCEPT",
        expected=first_expected,
    )
    assert handle.state == "offered"
    assert handle.accepted is False and handle.responded is False
    assert (env.offered_count, env.accepted_count, env.responded_count) == (1, 0, 0)

    accepted = await env.accept(handle)
    assert accepted is handle
    assert handle.state == "accepted"
    assert handle.accepted is True and handle.responded is False
    assert handle.accepted_cycle == env.cycles

    response = await env.wait_response(handle)
    assert handle.state == "responded" and handle.responded is True
    assert response.actual == first_expected
    assert response.expected == first_expected
    assert response.accepted_cycle == handle.accepted_cycle
    assert response.widths == response.spec_widths == {name: 1 for name in first_expected}
    assert (env.offered_count, env.accepted_count, env.responded_count) == (1, 1, 1)

    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    pma = pma_allow_all()
    allowed = await env.send(
        PMPCheckerRequest(addr=0x1000, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma),
        matrix_id="M-SAMPLE-HOLD-SEQ",
        expected=resp(),
    )
    assert allowed.actual == resp()

    held = await env.idle(
        addr=0x2000,
        cmd=1,
        mode=3,
        debug=1,
        pmp=make_pmp_table(),
        pma=make_pma_table(),
        matrix_id="M-SAMPLE-HOLD-NORETRO",
    )
    assert held.actual == held.expected == resp()

    updated = await env.send(
        PMPCheckerRequest(addr=0x0, cmd=1, mode=0, debug=0),
        matrix_id="M-SAMPLE-HOLD-SEQ",
        expected=resp(st=1, mmio=1),
    )
    assert updated.actual == resp(st=1, mmio=1)

    summary = await env.finish(timeout_cycles=1, observe_cycles=2)
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (3, 3, 3)
    assert summary.observed_hold_cycles == 2


@pytest.mark.api
@pytest.mark.scenario("SC-DECODE-CMD")
@pytest.mark.scenario("SC-DECODE-MMIO")
@pytest.mark.asyncio
async def test_decode_commands_mmio_and_atomic_dependency(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp_allow = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    pma_allow = pma_allow_all()

    for cmd in range(8):
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=pmp_allow, pma=pma_allow
            ),
            matrix_id="M-DECODE-CMD",
            expected=resp(),
        )
        assert result.actual == resp()

    pmp_restricted = make_pmp_table({0: pmp_entry(cfg_x=0, cfg_w=1, cfg_r=0)})
    pma_restricted = pma_allow_all(cfg_c=0, cfg_atomic=0, cfg_x=0, cfg_w=1, cfg_r=1)
    expected_restricted = {
        0: resp(ld=1, mmio=1),
        1: resp(mmio=1),
        2: resp(instr=1, mmio=1),
        3: resp(mmio=1),
        4: resp(ld=1, mmio=1),
        5: resp(st=1, mmio=1),
        6: resp(instr=1, mmio=1),
        7: resp(ld=1, instr=1, mmio=1),
    }
    for cmd, expected in expected_restricted.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000,
                cmd=cmd,
                mode=0,
                debug=0,
                pmp=pmp_restricted,
                pma=pma_restricted,
            ),
            matrix_id="M-DECODE-MMIO",
            expected=expected,
        )
        assert result.actual == expected

    pma_atomic = pma_allow_all(cfg_c=1, cfg_atomic=1, cfg_x=1, cfg_w=1, cfg_r=0)
    for cmd, expected in {4: resp(ld=1), 5: resp(), 7: resp(ld=1)}.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=pmp_allow, pma=pma_atomic
            ),
            matrix_id="M-DECODE-ATOMIC",
            expected=expected,
        )
        assert result.actual == expected

    for cmd, expected in {4: resp(ld=1, mmio=1), 5: resp(st=1, mmio=1)}.items():
        result = await env.send(
            PMPCheckerRequest(addr=0x1000, cmd=cmd, mode=0, debug=0),
            matrix_id="M-DECODE-ATOMIC",
            expected=expected,
        )
        assert result.actual == expected

    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-DECODE-TABLES")
@pytest.mark.asyncio
async def test_decode_combined_table_hit_and_miss_outcomes(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp_restricted = make_pmp_table(
        {0: pmp_entry(cfg_x=1, cfg_w=0, cfg_r=1)}
    )
    pma_restricted = pma_allow_all(cfg_x=0, cfg_w=1, cfg_r=1)
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000,
            cmd=7,
            mode=0,
            debug=0,
            pmp=pmp_restricted,
            pma=pma_restricted,
        ),
        matrix_id="M-DECODE-TABLES",
        expected=resp(instr=1),
    )
    assert result.actual == resp(instr=1)
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000,
            cmd=1,
            mode=0,
            debug=0,
            pmp=pmp_restricted,
            pma=pma_restricted,
        ),
        matrix_id="M-DECODE-TABLES",
        expected=resp(st=1),
    )
    assert result.actual == resp(st=1)

    pmp_allow = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=2, debug=0, pmp=pmp_allow, pma=make_pma_table()
        ),
        matrix_id="M-DECODE-TABLES",
        expected=resp(ld=1, mmio=1),
    )
    assert result.actual == resp(ld=1, mmio=1)

    pma_hit = pma_allow_all(cfg_c=1, cfg_atomic=1, cfg_x=1, cfg_w=0, cfg_r=1)
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=1, mode=2, debug=0, pmp=make_pmp_table(), pma=pma_hit
        ),
        matrix_id="M-DECODE-TABLES",
        expected=resp(st=1),
    )
    assert result.actual == resp(st=1)
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=make_pmp_table(), pma=pma_hit
        ),
        matrix_id="M-DECODE-TABLES",
        expected=resp(ld=1),
    )
    assert result.actual == resp(ld=1)

    result = await env.send(
        PMPCheckerRequest(addr=0x1000, cmd=0, mode=0, debug=0),
        matrix_id="M-DECODE-TABLES",
        expected=resp(ld=1, mmio=1),
    )
    assert result.actual == resp(ld=1, mmio=1)
    result = await env.send(
        PMPCheckerRequest(addr=0x1000, cmd=0, mode=2, debug=0),
        matrix_id="M-DECODE-TABLES",
        expected=resp(ld=1, mmio=1),
    )
    assert result.actual == resp(ld=1, mmio=1)

    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-MODE0")
@pytest.mark.asyncio
async def test_match_mode0_disabled_entries_never_hit(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table({0: pmp_entry(cfg_a=0, cfg_x=1, cfg_w=1, cfg_r=1)})
    pma = pma_allow_all(cfg_a=0)
    for addr in (0x1000, 0x38020000):
        result = await env.send(
            PMPCheckerRequest(
                addr=addr, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma
            ),
            matrix_id="M-MATCH-MODE0",
            expected=resp(ld=1, mmio=1),
        )
        assert result.actual == resp(ld=1, mmio=1)
    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-RANGE")
@pytest.mark.asyncio
async def test_match_range_lower_disabled_predecessor_and_empty_interval(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()

    def cfg_addr(boundary):
        assert boundary % 0x1000 == 0
        return boundary >> 2

    pmp = make_pmp_table(
        {
            0: pmp_entry(cfg_a=1, cfg_x=1, cfg_w=1, cfg_r=1, addr=cfg_addr(0x3000)),
            1: pmp_entry(cfg_a=1, cfg_x=1, cfg_w=1, cfg_r=1, addr=cfg_addr(0x5000)),
            2: pmp_entry(cfg_a=0, cfg_x=0, cfg_w=0, cfg_r=0, addr=cfg_addr(0x6000)),
            3: pmp_entry(cfg_a=1, cfg_x=1, cfg_w=1, cfg_r=1, addr=cfg_addr(0x7000)),
            4: pmp_entry(cfg_a=1, cfg_x=1, cfg_w=1, cfg_r=1, addr=cfg_addr(0x6000)),
        }
    )
    pma = pma_allow_all()
    cases = {
        0x0000: resp(),
        0x2FFF: resp(),
        0x3000: resp(),
        0x4FFF: resp(),
        0x5500: resp(ld=1),
        0x6000: resp(),
        0x6FFF: resp(),
        0x7000: resp(ld=1),
        0x7100: resp(ld=1),
    }
    for addr, expected in cases.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=addr, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma
            ),
            matrix_id="M-MATCH-RANGE-LOWER"
            if addr != 0x7100
            else "M-MATCH-RANGE-EMPTY",
            expected=expected,
        )
        assert result.actual == expected
    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-MASK")
@pytest.mark.asyncio
async def test_match_masks_low_bits_and_config_address_alignment(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pma = pma_allow_all()

    partial = make_pmp_table(
        {
            0: pmp_entry(
                cfg_a=2,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=0xFFF,
                addr=(0x1000 >> 2) | 0x3FF,
            ),
            1: pmp_entry(
                cfg_a=2,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=MASK48 ^ 0xFFF,
                addr=0x2000 >> 2,
            ),
            2: pmp_entry(
                cfg_a=2,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=0,
                addr=(0x3000 >> 2) | 0x155,
            ),
        }
    )
    cases = {
        0x1ABC: resp(),
        0x1000: resp(),
        0x2ABC: resp(ld=1),
        0x2000: resp(),
        0x2001: resp(ld=1),
        0x3000: resp(),
        0x3001: resp(ld=1),
        0x000F: resp(ld=1),
    }
    for addr, expected in cases.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=addr, cmd=0, mode=0, debug=0, pmp=partial, pma=pma
            ),
            matrix_id="M-MATCH-MASK",
            expected=expected,
        )
        assert result.actual == expected

    partial_mode3 = make_pmp_table(
        {
            0: pmp_entry(
                cfg_a=3,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=0xFFF,
                addr=(0x1000 >> 2) | 0x3FF,
            )
        }
    )
    for addr, expected in {0x1ABC: resp(), 0x2ABC: resp(ld=1)}.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=addr, cmd=0, mode=0, debug=0, pmp=partial_mode3, pma=pma
            ),
            matrix_id="M-MATCH-MASK",
            expected=expected,
        )
        assert result.actual == expected

    all_ones = make_pmp_table(
        {0: pmp_entry(cfg_a=3, cfg_x=1, cfg_w=1, cfg_r=1, mask=MASK48)}
    )
    for addr, debug, expected in (
        (0xDEADBEEF, 0, resp()),
        (0x38020000, 0, resp(ld=1, mmio=1)),
        (0x38020000, 1, resp()),
    ):
        result = await env.send(
            PMPCheckerRequest(
                addr=addr, cmd=0, mode=0, debug=debug, pmp=all_ones, pma=pma
            ),
            matrix_id="M-MATCH-MASK",
            expected=expected,
        )
        assert result.actual == expected

    aligned_pair = make_pmp_table(
        {
            0: pmp_entry(
                cfg_a=2,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=0xFFF,
                addr=0x1000 >> 2,
            )
        }
    )
    for table in (partial, aligned_pair):
        for addr, expected in {
            0x1ABC: resp(),
            0x1000: resp(),
            0x2ABC: resp(ld=1),
        }.items():
            result = await env.send(
                PMPCheckerRequest(
                    addr=addr, cmd=0, mode=0, debug=0, pmp=table, pma=pma
                ),
                matrix_id="M-MATCH-ALIGN",
                expected=expected,
            )
            assert result.actual == expected

    mask_zero = make_pmp_table(
        {
            0: pmp_entry(
                cfg_a=2,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=0,
                addr=0x4000 >> 2,
            )
        }
    )
    for addr, expected in {0x4000: resp(), 0x4001: resp(ld=1)}.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=addr, cmd=0, mode=0, debug=0, pmp=mask_zero, pma=pma
            ),
            matrix_id="M-MATCH-MASK",
            expected=expected,
        )
        assert result.actual == expected
    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-DEBUG")
@pytest.mark.asyncio
async def test_match_debug_window_points_and_debug_gate(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    pma = pma_allow_all()
    points = (0x3801FFFF, 0x38020000, 0x38020FFF, 0x38021000)
    for addr in points:
        for debug in (0, 1):
            blocked = 0x38020000 <= addr < 0x38021000 and debug == 0
            expected = resp(ld=1, mmio=1) if blocked else resp()
            result = await env.send(
                PMPCheckerRequest(
                    addr=addr, cmd=0, mode=0, debug=debug, pmp=pmp, pma=pma
                ),
                matrix_id="M-MATCH-DEBUG",
                expected=expected,
            )
            assert result.actual == expected

    for addr in (0x38020000, 0x38020FFF):
        result = await env.send(
            PMPCheckerRequest(
                addr=addr,
                cmd=0,
                mode=0,
                debug=1,
                pmp=make_pmp_table(),
                pma=make_pma_table(),
            ),
            matrix_id="M-MATCH-DEBUG",
            expected=resp(ld=1, mmio=1),
        )
        assert result.actual == resp(ld=1, mmio=1)
    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-PRIORITY")
@pytest.mark.asyncio
async def test_match_priority_three_symbols_and_locked_hit(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pma = pma_allow_all()

    pmp_overlap = make_pmp_table(
        {
            0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1),
            31: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=0),
        }
    )
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=pmp_overlap, pma=pma
        ),
        matrix_id="M-MATCH-PRIORITY",
        expected=resp(),
    )
    assert result.actual == resp()

    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    pma_overlap = make_pma_table(
        {
            0: pma_allow_all()[0],
            31: pma_allow_all(cfg_c=0, cfg_atomic=0)[0],
        }
    )
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma_overlap
        ),
        matrix_id="M-MATCH-PRIORITY",
        expected=resp(),
    )
    assert result.actual == resp()

    pmp_locked = make_pmp_table(
        {
            5: pmp_entry(
                cfg_a=2,
                cfg_l=1,
                cfg_x=0,
                cfg_w=0,
                cfg_r=0,
                mask=MASK48,
            )
        }
    )
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=2, debug=0, pmp=pmp_locked, pma=pma
        ),
        matrix_id="M-MATCH-LOCKHIT",
        expected=resp(ld=1),
    )
    assert result.actual == resp(ld=1)
    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-MODE0")
@pytest.mark.scenario("SC-PROMOTE-MODE0")
@pytest.mark.asyncio
async def test_mode_low_bit_does_not_change_outputs(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table(
        {
            0: pmp_entry(
                cfg_l=0, cfg_x=0, cfg_w=1, cfg_r=0, mask=MASK48
            )
        }
    )
    pma = pma_allow_all()
    outputs = {}
    for mode in range(4):
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=0, mode=mode, debug=0, pmp=pmp, pma=pma
            ),
            matrix_id="M-PROMOTE-MODE0",
            expected=resp(ld=1) if mode < 2 else resp(),
        )
        outputs[mode] = result.actual
    assert outputs[0] == outputs[1] == resp(ld=1)
    assert outputs[2] == outputs[3] == resp()
    await env.finish(timeout_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("SC-PROMOTE-MODE-LOCK")
@pytest.mark.scenario("SC-PROMOTE-DEFAULT")
@pytest.mark.scenario("SC-PROMOTE-NOBYPASS")
@pytest.mark.asyncio
async def test_promote_lock_default_and_pma_no_bypass(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pma = pma_allow_all()

    unlocked = make_pmp_table(
        {0: pmp_entry(cfg_l=0, cfg_x=0, cfg_w=0, cfg_r=0, mask=MASK48)}
    )
    for cmd in (0, 1, 2):
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=2, debug=0, pmp=unlocked, pma=pma
            ),
            matrix_id="M-PROMOTE-MODE1-UNLOCK",
            expected=resp(),
        )
        assert result.actual == resp()

    locked_mixed = make_pmp_table(
        {0: pmp_entry(cfg_l=1, cfg_x=0, cfg_w=0, cfg_r=1, mask=MASK48)}
    )
    for cmd, expected in {
        0: resp(),
        1: resp(st=1),
        2: resp(instr=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=2, debug=0, pmp=locked_mixed, pma=pma
            ),
            matrix_id="M-PROMOTE-LOCKED",
            expected=expected,
        )
        assert result.actual == expected

    locked_read_only = make_pmp_table(
        {0: pmp_entry(cfg_l=1, cfg_x=1, cfg_w=1, cfg_r=0, mask=MASK48)}
    )
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=locked_read_only, pma=pma
        ),
        matrix_id="M-PROMOTE-LOCKED",
        expected=resp(ld=1),
    )
    assert result.actual == resp(ld=1)

    for cmd, expected in {
        0: resp(ld=1),
        1: resp(st=1),
        2: resp(instr=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=unlocked, pma=pma
            ),
            matrix_id="M-PROMOTE-MODE1-ZERO",
            expected=expected,
        )
        assert result.actual == expected

    for cmd in (0, 1, 2):
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=2, debug=0, pmp=make_pmp_table(), pma=pma
            ),
            matrix_id="M-PROMOTE-DEFAULT",
            expected=resp(),
        )
        assert result.actual == resp()
    for cmd, expected in {
        0: resp(ld=1),
        1: resp(st=1),
        2: resp(instr=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=make_pmp_table(), pma=pma
            ),
            matrix_id="M-PROMOTE-DEFAULT",
            expected=expected,
        )
        assert result.actual == expected

    pma_limited = pma_allow_all(cfg_c=1, cfg_atomic=1, cfg_x=0, cfg_w=1, cfg_r=0)
    for cmd, expected in {
        0: resp(ld=1),
        1: resp(),
        2: resp(instr=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000,
                cmd=cmd,
                mode=2,
                debug=0,
                pmp=unlocked,
                pma=pma_limited,
            ),
            matrix_id="M-PROMOTE-NOBYPASS",
            expected=expected,
        )
        assert result.actual == expected
    await env.finish(timeout_cycles=1)
