"""Environment self-checks with known-correct and known-wrong samples."""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent import OutputSnapshot


def make_tag(tag25, group, byte_sel=0, low3=0):
    """Build a 36-bit query/fill tag: [35:11]=tag25, [10:6]=group, [5:3]=byte."""
    return (tag25 << 11) | (group << 6) | (byte_sel << 3) | low3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fill_query_known_answer(uca_bitmapcache_env, ut_check):
    """A known fill then matching query returns the independently computed byte."""
    env = uca_bitmapcache_env
    await env.reset()
    tag25 = 0x12345
    group = 0
    byte_sel = 2
    data = 0x0807060504030201
    await env.fill(make_tag(tag25, group), data)
    await env.offer_query(0x5A, make_tag(tag25, group, byte_sel=byte_sel))
    reply = await env.receive_reply()
    expected = (1, (data >> (byte_sel * 8)) & 0xFF, 0x5A)
    actual = (reply.hit, reply.cfs, reply.order)
    ut_check("M-MATCH-HIT", expected=expected, actual=actual)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_comparison_rejects_wrong_answer(uca_bitmapcache_env, ut_check):
    """The comparison chain accepts the correct sample and rejects a wrong byte."""
    env = uca_bitmapcache_env
    await env.reset()
    tag25 = 0x0ABCD
    group = 3
    byte_sel = 1
    data = 0x1122334455667788
    await env.fill(make_tag(tag25, group, byte_sel=byte_sel), data)
    await env.offer_query(0x11, make_tag(tag25, group, byte_sel=byte_sel))
    reply = await env.receive_reply()
    correct = (1, (data >> (byte_sel * 8)) & 0xFF, 0x11)
    actual = (reply.hit, reply.cfs, reply.order)
    ut_check("M-MATCH-HIT", expected=correct, actual=actual)
    wrong = (1, correct[1] ^ 0xFF, 0x11)
    with pytest.raises(ScoreboardMismatch, match="M-MATCH-HIT"):
        ut_check("M-MATCH-HIT", expected=wrong, actual=actual)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_two_replies_same_total_wrong_attribution(uca_bitmapcache_env, ut_check):
    """Two pipelined replies pass in order; swapping attribution fails at item 0."""
    env = uca_bitmapcache_env
    await env.reset()
    tag_a = make_tag(0x11111, group=1, byte_sel=0)
    tag_b = make_tag(0x22222, group=2, byte_sel=0)
    data_a = 0xAAAAAAAAAAAAAAAA
    data_b = 0x5555555555555555
    await env.fill(tag_a, data_a)
    await env.fill(tag_b, data_b)
    await env.offer_query(0xA1, tag_a, hold_valid=True)
    await env.offer_query(0xA2, tag_b)
    reply_a = await env.receive_reply()
    reply_b = await env.receive_reply()
    expected = [
        (1, data_a & 0xFF, 0xA1),
        (1, data_b & 0xFF, 0xA2),
    ]
    actual = [
        (reply_a.hit, reply_a.cfs, reply_a.order),
        (reply_b.hit, reply_b.cfs, reply_b.order),
    ]
    ut_check("M-PIPE-LATENCY", expected=expected, actual=actual)
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-LATENCY"):
        ut_check("M-PIPE-LATENCY", expected=list(reversed(expected)), actual=actual)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_byte_select_all8_and_tag20_ignored(uca_bitmapcache_env, ut_check):
    """All eight bytes are independently observed; tag[2:0] does not change cfs."""
    env = uca_bitmapcache_env
    await env.reset()
    tag25 = 0x1F00D
    group = 5
    data = 0x8877665544332211
    await env.fill(make_tag(tag25, group), data)
    for byte_sel in range(8):
        order = 0x30 + byte_sel
        await env.offer_query(
            order,
            make_tag(tag25, group, byte_sel=byte_sel, low3=byte_sel),
        )
        reply = await env.receive_reply()
        expected = (1, (data >> (8 * byte_sel)) & 0xFF, order)
        actual = (reply.hit, reply.cfs, reply.order)
        ut_check("M-BS-ALL8", expected=expected, actual=actual)
    replies = []
    for low3 in (0, 3, 7):
        order = 0x50 + low3
        await env.offer_query(
            order, make_tag(tag25, group, byte_sel=4, low3=low3)
        )
        replies.append(await env.receive_reply())
    expected_cfs = (data >> 32) & 0xFF
    actual_cfs = [reply.cfs for reply in replies]
    ut_check("M-BS-TAG2-0", expected=[expected_cfs] * 3, actual=actual_cfs)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_does_not_clear_outstanding(uca_bitmapcache_env, ut_check):
    """finish refuses to synthesize/flush debt; the real reply is still required."""
    env = uca_bitmapcache_env
    await env.reset()
    tag = make_tag(0x0CAFE, group=7, byte_sel=0)
    data = 0x0102030405060708
    await env.fill(tag, data)
    await env.offer_query(0x77, tag)
    assert env.inflight == 1
    with pytest.raises(TimeoutError, match="accepted obligation"):
        await env.finish(timeout_cycles=0, observe_cycles=0)
    reply = await env.receive_reply()
    expected = (1, data & 0xFF, 0x77)
    ut_check(
        "M-MATCH-HIT",
        expected=expected,
        actual=(reply.hit, reply.cfs, reply.order),
    )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_port_widths_match_specification(uca_bitmapcache_env):
    """The independent port-width check compares every port to the spec width."""
    env = uca_bitmapcache_env
    report = env.width_report
    assert report is not None
    assert report["ok"], report["missing"]
    Scoreboard("ENV-PORT-WIDTH").check(
        expected=report["expected"], actual=report["actual"]
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_controlled_90bit_snapshot_comparison(uca_bitmapcache_env, ut_check):
    """A controlled full-width snapshot passes; flipping the restored bit fails."""
    env = uca_bitmapcache_env
    value = (1 << 89) | 0x0123456789ABCDEF
    snapshot = OutputSnapshot(
        tick=0,
        io_req_ready=0,
        io_resp_valid=0,
        io_resp_bits_hit=0,
        io_resp_bits_cfs=0,
        io_resp_bits_order=0,
        bore_ack=0,
        bore_outdata=value,
    )
    env.check(
        "M-FS-PACK",
        expected={"bore_outdata": value},
        actual={"bore_outdata": snapshot.bore_outdata},
    )
    restored_bit_flipped = value ^ (1 << 89)
    with pytest.raises(ScoreboardMismatch, match="M-FS-PACK"):
        env.check(
            "M-FS-PACK",
            expected={"bore_outdata": restored_bit_flipped},
            actual={"bore_outdata": snapshot.bore_outdata},
        )
