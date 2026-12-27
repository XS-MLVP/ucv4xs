"""Minimal real-DUT public transaction API scenarios."""

import pytest

from suites.cache.l2.testbenches.rxsnp.transactions import Snoop


TASK_FIELDS = (
    "src_id",
    "txn_id",
    "fwd_nid",
    "fwd_txn_id",
    "chi_opcode",
    "tag",
    "set",
    "off",
    "ret_to_src",
    "trace_tag",
)

FIRST = Snoop(
    "api-first",
    0x123400,
    0x07,
    0x075,
    0xDEA,
    qos=3,
    fwd_nid=0x123,
    fwd_txn_id=0x456,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=0,
    mpam_perf_mon_group=1,
    mpam_part_id=0x012,
    mpam_mpam_ns=0,
)
FIRST_LITERAL = (0x075, 0xDEA, 0x123, 0x456, 0x07, 4, 0x234, 0, 0, 0)

SECOND = Snoop(
    "api-second",
    0x2A0108,
    0x18,
    0x232,
    0xA0D,
    qos=7,
    fwd_nid=0x2AA,
    fwd_txn_id=0x777,
    ns=1,
    do_not_go_to_sd=0,
    ret_to_src=1,
    trace_tag=1,
    mpam_perf_mon_group=0,
    mpam_part_id=0x155,
    mpam_mpam_ns=1,
)
SECOND_LITERAL = (0x232, 0xA0D, 0x2AA, 0x777, 0x18, 0x0A, 0x201, 8, 1, 1)


def _assert_task_matches(edge, snoop, rxsnp_reference_expected, literal):
    assert edge.task is not None
    expected = rxsnp_reference_expected(snoop)
    assert tuple(getattr(expected, name) for name in TASK_FIELDS) == literal
    assert tuple(edge.task[name] for name in TASK_FIELDS) == literal
    assert (edge.task["hit"], edge.task["slot"]) == (0, 15)
    assert (edge.task["tag_err"], edge.task["data_err"]) == (0, 0)
    assert edge.hit_slots == ()


@pytest.mark.api
@pytest.mark.scenario("S-HANDOFF-EDGE", "S-FIELDS-SAVE")
async def test_public_api_handoff_fields_and_bounded_completion(rxsnp_env, rxsnp_reference_expected):
    async with rxsnp_env:
        empty = await rxsnp_env.step(ready=True)
        assert empty.accepted is None and empty.delivered is None
        assert not empty.source_valid and not empty.target_valid

        rxsnp_env.offer(FIRST)
        accepted = await rxsnp_env.step(ready=False)
        assert accepted.accepted == FIRST.uid
        assert accepted.delivered is None
        assert accepted.pending == ()
        assert accepted.target_ready is False
        assert {"C-HANDOFF", "C-QUEUE", "C-BLOCK"} <= accepted.checks

        rxsnp_env.offer(SECOND)
        first_response = await rxsnp_env.step(ready=True)
        assert first_response.pending == (FIRST.uid,)
        assert (first_response.accepted, first_response.delivered) == (
            SECOND.uid,
            FIRST.uid,
        )
        assert {"C-FIELDS", "C-ADDRESS", "C-RELEASE", "C-ERROR"} <= first_response.checks
        _assert_task_matches(first_response, FIRST, rxsnp_reference_expected, FIRST_LITERAL)

        second_response = await rxsnp_env.step(ready=True)
        assert second_response.accepted is None
        assert second_response.delivered == SECOND.uid
        _assert_task_matches(second_response, SECOND, rxsnp_reference_expected, SECOND_LITERAL)

        terminal = await rxsnp_env.finish(
            timeout_cycles=0,
            observe_cycles=2,
            minimum_accepted=2,
        )
        assert terminal.accepted == (FIRST.uid, SECOND.uid)
        assert terminal.delivered == (FIRST.uid, SECOND.uid)
        assert terminal.cancelled == ()
        assert terminal.quiet_cycles == 2
