"""Environment self-checks with paired good/bad controls.

These checks live outside DUT scenario credit and verify that the environment
drives the real DUT, captures one immutable per-edge snapshot for all channels,
compares independently supplied expectations, and rejects single-field errors
at the intended comparison point.  They also validate the public transaction
API's construction rules and its separate issue/accept/response/finish stages.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent import (
    CsrContext,
    ExpectedPort,
    ReadRequest,
    SECTOR_EXPECTED_PPN,
    SECTOR_HIT_VPN,
    SECTOR_LEAF_TAG,
    SECTOR_MISS_VPN,
    SfenceRequest,
    WriteEntry,
    expected_cold_response,
    expected_minimal_leaf,
    minimal_leaf_context,
    minimal_leaf_write,
)
from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent.checker import compare_cycle, make_check
from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent.transactions import (
    CycleResponse,
    G_PERM_0_FIELDS,
    PERM_0_FIELDS,
    PortResponse,
)


def _field_widths(ppn_width=36):
    widths = {
        "hit": 1,
        "ppn_0": ppn_width,
        "pbmt_0": 2,
        "g_pbmt_0": 2,
    }
    widths.update({f"perm_0_{name}": 1 for name in PERM_0_FIELDS})
    widths.update({f"g_perm_0_{name}": 1 for name in G_PERM_0_FIELDS})
    return widths


def _port(hit, ppn=0, ppn_width=36):
    return PortResponse(
        hit=hit,
        ppn_0=ppn,
        ppn_width=ppn_width,
        pbmt_0=0,
        g_pbmt_0=0,
        perm_0={name: 0 for name in PERM_0_FIELDS},
        g_perm_0={name: 0 for name in G_PERM_0_FIELDS},
        field_widths=_field_widths(ppn_width),
    )


def _cycle(*ports, multi_hit=0):
    return CycleResponse(tick=1, snapshot=None, ports=tuple(ports), multi_hit=multi_hit)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_public_api_validation_controls():
    """Legal minimal transactions are accepted; missing, unknown and illegal fields fail."""
    context = minimal_leaf_context()
    assert context.satp_asid == 3
    entry = minimal_leaf_write()
    pins = entry.pin_fields()
    assert entry.s1_tag == SECTOR_LEAF_TAG
    assert pins["io_w_bits_data_s1_valididx_2"] == 1
    assert pins["io_w_bits_data_s1_ppn_low_2"] == 5
    assert expected_cold_response() == ExpectedPort(hit=0)
    assert expected_minimal_leaf(SECTOR_HIT_VPN) == ExpectedPort(
        hit=1, ppn_0=SECTOR_EXPECTED_PPN
    )
    assert expected_minimal_leaf(SECTOR_MISS_VPN) == ExpectedPort(hit=0)
    assert expected_minimal_leaf(0x12340) == ExpectedPort(hit=0)
    assert SfenceRequest.plain_global().is_plain_global

    with pytest.raises(TypeError):
        WriteEntry()
    with pytest.raises(TypeError):
        ReadRequest()
    with pytest.raises(TypeError):
        SfenceRequest()
    with pytest.raises(TypeError):
        ReadRequest(vpn=0, unknown=1)
    with pytest.raises(TypeError):
        WriteEntry(
            s1_tag=0,
            s1_asid=0,
            s1_level=0,
            s1_n=0,
            s1_v=1,
            s1_ppn=0,
            s1_ppn_low=(0,) * 8,
            s1_valididx=(0,) * 8,
            bogus=1,
        )
    with pytest.raises(ValueError):
        ReadRequest(vpn=1 << 38)
    with pytest.raises(ValueError):
        ReadRequest(vpn=-1)
    with pytest.raises(ValueError):
        ReadRequest(vpn=True)
    with pytest.raises(ValueError):
        CsrContext(satp_asid=1 << 16)
    with pytest.raises(ValueError):
        ExpectedPort(hit=1, perm_0={"bogus": 1})
    with pytest.raises(ValueError):
        WriteEntry(
            s1_tag=0x1,
            s1_asid=0,
            s1_level=1,
            s1_n=0,
            s1_v=1,
            s1_ppn=0,
            s1_ppn_low=(0,) * 8,
            s1_valididx=(0,) * 8,
        )
    WriteEntry(
        s1_tag=0x40,
        s1_asid=0,
        s1_level=1,
        s1_n=0,
        s1_v=1,
        s1_ppn=0,
        s1_ppn_low=(0,) * 8,
        s1_valididx=(0,) * 8,
    )
    with pytest.raises(ValueError):
        WriteEntry(
            s1_tag=0x40,
            s1_asid=0,
            s1_level=1,
            s1_n=1,
            s1_v=1,
            s1_ppn=0,
            s1_ppn_low=(0,) * 8,
            s1_valididx=(0,) * 8,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_comparator_good_and_bad_controls():
    """The same comparison path accepts good samples and rejects one-field errors."""
    check = make_check()
    p0 = _port(1, ppn=0x34565)
    p1 = _port(0, ppn=0x12345)  # residue payload on a miss cycle is ignored
    p2 = _port(0)
    good = _cycle(p0, p1, p2)
    expected = {
        0: ExpectedPort(hit=1, ppn_0=0x34565),
        1: ExpectedPort(hit=0),
        2: ExpectedPort(hit=0),
    }
    compare_cycle(expected, good, check, label_prefix="ENV.")

    # Contract allows arbitrary payload on a miss cycle; it must not be consumed.
    compare_cycle({1: ExpectedPort(hit=0, ppn_0=0x1)}, good, check, label_prefix="MISS.")

    with pytest.raises(ScoreboardMismatch, match=r"P0\.hit"):
        compare_cycle(expected, _cycle(replace(p0, hit=0), p1, p2), check, label_prefix="ENV.")

    with pytest.raises(ScoreboardMismatch, match=r"P0\.ppn_0"):
        wrong_value = replace(p0, ppn_0=p0.ppn_0 ^ 1)
        compare_cycle(expected, _cycle(wrong_value, p1, p2), check, label_prefix="ENV.")

    # Same total number of hits, but the hit belongs to the wrong port.
    with pytest.raises(ScoreboardMismatch, match=r"P0\.hit"):
        swapped = _cycle(replace(p0, hit=0), replace(p1, hit=1), p2)
        compare_cycle(expected, swapped, check, label_prefix="ENV.")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_comparator_width_controls():
    """Restored-width samples compare all bits; trimmed width stays a separate miss."""
    check = make_check()
    p1 = _port(0)
    p2 = _port(0)
    restored = _port(1, ppn=0x34565, ppn_width=36)
    expected = {0: ExpectedPort(hit=1, ppn_0=0x34565)}
    compare_cycle(expected, _cycle(restored, p1, p2), check, label_prefix="RESTORED.")

    with pytest.raises(ScoreboardMismatch, match=r"P0\.ppn_0"):
        flip_restored_bit = replace(restored, ppn_0=0x34565 | (1 << 35))
        compare_cycle(
            expected,
            _cycle(flip_restored_bit, p1, p2),
            check,
            label_prefix="RESTORED.",
        )

    trimmed = _port(1, ppn=0x34565, ppn_width=24)
    with pytest.raises(ScoreboardMismatch, match=r"P0\.ppn_width"):
        compare_cycle(expected, _cycle(trimmed, p1, p2), check, label_prefix="TRIM.")


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_good_and_bad_controls(uca_wrapper_dtlb_prefetch_env):
    """Drive real DUT through reset, write and multi-port read with paired controls."""
    env = uca_wrapper_dtlb_prefetch_env
    check = make_check()
    await env.reset()

    cold = await env.cycle(reads={0: ReadRequest(vpn=0x12342)})
    compare_cycle({0: ExpectedPort(hit=0)}, cold, check, label_prefix="COLD.")
    with pytest.raises(ScoreboardMismatch, match=r"P0\.hit"):
        compare_cycle({0: ExpectedPort(hit=1)}, cold, check, label_prefix="COLD.")

    env.set_context(satp_asid=3)
    entry = WriteEntry(
        s2xlate=0,
        s1_tag=0x2468,
        s1_asid=3,
        s1_level=0,
        s1_n=0,
        s1_v=1,
        s1_ppn=0x34560 >> 3,
        s1_ppn_low=(0, 0, 5, 0, 0, 0, 0, 0),
        s1_valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        s1_perm_r=1,
        s1_perm_a=1,
        s1_perm_x=1,
    )
    await env.write(entry)
    await env.cycle()
    response = await env.cycle(
        reads={
            0: ReadRequest(vpn=0x12342),
            1: ReadRequest(vpn=0x12343),
        }
    )
    expected = {
        0: ExpectedPort(hit=1, ppn_0=0x34565),
        1: ExpectedPort(hit=0),
    }
    compare_cycle(expected, response, check, label_prefix="SECTOR.")
    with pytest.raises(ScoreboardMismatch, match=r"P0\.ppn_0"):
        compare_cycle(
            {0: ExpectedPort(hit=1, ppn_0=0x34565 ^ 1), 1: ExpectedPort(hit=0)},
            response,
            check,
            label_prefix="SECTOR.",
        )
    with pytest.raises(ScoreboardMismatch, match=r"P0\.hit"):
        compare_cycle(
            {0: ExpectedPort(hit=0), 1: ExpectedPort(hit=0)},
            response,
            check,
            label_prefix="SECTOR.",
        )

    summary = await env.finish()
    assert summary["cycles"] == summary["responses"]
    assert summary["cycles"] >= 4


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_issue_response_finish_protocol(uca_wrapper_dtlb_prefetch_env):
    """Separate offer, acceptance, response and finish stages on the real DUT."""
    env = uca_wrapper_dtlb_prefetch_env
    await env.reset()
    accepted = await env.issue(reads={0: ReadRequest(vpn=SECTOR_HIT_VPN)})
    assert accepted.accepted is True
    assert accepted.read_ports == (0,)
    assert env.pending_count == 1
    with pytest.raises(RuntimeError):
        await env.cycle()
    response = await env.response(
        accepted,
        expected={0: expected_cold_response()},
        matrix_prefix="API.",
    )
    assert response.tick == accepted.tick
    assert env.pending_count == 0
    summary = await env.finish()
    assert summary["outstanding"] == 0
    assert summary["cycles"] == summary["responses"]
