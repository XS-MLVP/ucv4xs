"""Targeted dynamic boundary experiment for static candidate S-WRAP-1.

Legal allocations from reset reach the exact wrap boundaries named by
S-WRAP-1:
- headPtr=5 with allocate_count=2 and allocate_count=3 (window read wrap);
- tailPtr=4 with refill_count=2 and refill_count=3 (window write wrap);
- tailPtr=5 with refill_count=2 (window write wrap).

Every cycle is driven through the registered env transaction API and compared
by the independent checker/model; boundary assertions use the independent
ledger StepResult, never DUT internal registers.
"""

import pytest


def _assert_offer(out, prefix):
    assert out.emitted == out.request
    assert out.accepted is True
    assert out.response.valid_prefix == prefix
    assert out.response.valid_slots == prefix
    count = out.request.allocate_count
    assert len(out.accepted_slots) == count
    assert out.accepted_slots == prefix[:count]


async def _drive_sequence(env, counts):
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    outcomes = []
    for count in counts:
        prefix = env.model.expected_offer_prefix()
        out = await env.allocate(count)
        _assert_offer(out, prefix)
        outcomes.append(out)
    return outcomes


@pytest.mark.api
@pytest.mark.scenario("S-WRAP")
async def test_s_wrap_boundary_head5_and_tail4_tail5(env):
    # Sequence A: head=5 count=2, then tail=5 refill=2 with write wrap.
    outs = await _drive_sequence(env, [2, 3, 2, 0])
    o_head5_c2 = outs[2]
    assert o_head5_c2.step.head_before == 5
    assert o_head5_c2.step.head_after == 1
    assert o_head5_c2.step.window_count_before == 3
    assert o_head5_c2.step.window_count_after == 4
    assert o_head5_c2.step.tail_before == 2
    assert o_head5_c2.step.tail_after == 5
    assert o_head5_c2.step.refill_count == 3
    assert o_head5_c2.accepted_slots == (5, 6)
    o_tail5_r2 = outs[3]
    assert o_tail5_r2.step.tail_before == 5
    assert o_tail5_r2.step.tail_after == 1
    assert o_tail5_r2.step.window_count_before == 4
    assert o_tail5_r2.step.refill_count == 2
    assert o_tail5_r2.step.tail_write_wrap is True

    # Sequence B: head=5 count=3.
    outs = await _drive_sequence(env, [2, 3, 3])
    o_head5_c3 = outs[2]
    assert o_head5_c3.step.head_before == 5
    assert o_head5_c3.step.head_after == 2
    assert o_head5_c3.step.window_count_before == 3
    assert o_head5_c3.step.window_count_after == 3
    assert o_head5_c3.step.tail_before == 2
    assert o_head5_c3.step.tail_after == 5
    assert o_head5_c3.step.refill_count == 3
    assert o_head5_c3.accepted_slots == (5, 6, 7)

    # Sequence C: tail=4 refill=2.
    outs = await _drive_sequence(env, [1, 3, 2, 0])
    o_tail4_r2 = outs[3]
    assert o_tail4_r2.step.tail_before == 4
    assert o_tail4_r2.step.tail_after == 0
    assert o_tail4_r2.step.window_count_before == 4
    assert o_tail4_r2.step.window_count_after == 6
    assert o_tail4_r2.step.refill_count == 2
    assert o_tail4_r2.step.tail_write_wrap is False

    # Sequence D: tail=4 refill=3 with write wrap.
    outs = await _drive_sequence(env, [1, 3, 3, 0])
    o_tail4_r3 = outs[3]
    assert o_tail4_r3.step.tail_before == 4
    assert o_tail4_r3.step.tail_after == 1
    assert o_tail4_r3.step.window_count_before == 3
    assert o_tail4_r3.step.window_count_after == 6
    assert o_tail4_r3.step.refill_count == 3
    assert o_tail4_r3.step.tail_write_wrap is True

    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0
    assert summary["cancelled"] == 0
    assert summary["pre_edge_captured"] == summary["pre_edge_consumed"]
    assert summary["cycles_checked"] == summary["cycles_executed"]
