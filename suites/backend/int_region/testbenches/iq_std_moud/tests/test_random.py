"""Seeded constrained-random payload/order regression for IssueQueueStdMoud."""
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_std_moud.checker import expected_payload, project
from suites.backend.int_region.testbenches.iq_std_moud.env import record_issue_coverage
from suites.backend.int_region.testbenches.iq_std_moud.transactions import IssueRequest, FU_MOU, FU_STU


def _random_request(rng, round_index, index, rob_value):
    src_type = rng.choice((0, 1, 2))
    psrc = 0 if (round_index + index) % 5 == 0 else rng.randrange(1, 256)
    return IssueRequest(
        uid=0x800 + round_index * 4 + index,
        port=index & 1,
        fu_type=FU_STU if (round_index + index) & 1 else FU_MOU,
        fu_op_type=rng.randrange(1 << 12),
        rob_value=rob_value,
        rob_flag=rng.randrange(2),
        rob_former=rng.randrange(2),
        channel=rng.randrange(8),
        psrc=psrc,
        src_type=src_type,
        src_state=1,
        is_rvc=rng.randrange(2),
        reg_cache_idx=rng.randrange(1 << 6),
        sq_first=rng.randrange(2),
        sq_second=rng.randrange(2),
        sq_value=rng.randrange(1 << 6),
        load_dep_0=rng.randrange(4),
        load_dep_1=rng.randrange(4),
        load_dep_2=rng.randrange(4),
    )


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD")
@pytest.mark.scenario("S-ORDER")
async def test_seeded_payload_and_order(iq_std_moud_env, iq_std_moud_check, request):
    """Random legal payloads preserve fields and emerge in acceptance order."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)

    for round_index in range(16):
        await env.reset()
        background_cursor = env.mark()
        if round_index == 0:
            await env.pulse_unmatched_controls()
            assert len(env.deq_traces[background_cursor:]) == 0
            background_cursor = env.mark()
        await env.pulse_background_wakeups(True)
        await env.pulse_background_wakeups(False)
        assert len(env.deq_traces[background_cursor:]) == 0
        requests = [
            _random_request(
                rng,
                round_index,
                index,
                rob_value=((round_index * 0x35) + (index * 0x47)) & 0xFF,
            )
            for index in range(4)
        ]
        cursor = env.mark()
        for item in requests:
            accepted = await env.offer(item)
            assert accepted.accepted_mask == (1 << item.port)

        traces = await env.wait_deq_since(cursor, expected=4, timeout_cycles=30)
        assert len(traces) == 4
        actual_fields = [env.deq_fields(trace.post) for trace in traces]
        expected_ids = [item.identity for item in requests]
        actual_ids = [
            (
                fields["rob_flag"],
                fields["rob_value"],
                fields["rob_former"],
            )
            for fields in actual_fields
        ]
        ut_check("M-ORDER-READY", expected=expected_ids, actual=actual_ids)

        expected_payloads = [
            project(fields, expected_payload(item))
            for fields, item in zip(actual_fields, requests)
        ]
        expected_payload_values = [expected_payload(item) for item in requests]
        ut_check(
            "M-PAYLOAD-FIELDS",
            expected=expected_payload_values,
            actual=expected_payloads,
        )
        for fields in actual_fields:
            record_issue_coverage(fields, source_origin=0, order_decision=0)

        quiet = await env.idle_cycles(2)
        ut_check("M-ORDER-READY", expected=[], actual=env.depth(quiet))
