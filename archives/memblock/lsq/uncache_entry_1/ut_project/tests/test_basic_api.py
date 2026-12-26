"""Basic API functional scenario on the real UncacheEntry_1 DUT.

One active scenario from the verification specification: S-ISSUE-NC / FC-ISSUE /
CK-ISSUE-NC / M-ISSUE-NC-NOWAIT.  A legal NC request must issue on the next
clock edge regardless of a pendingPtr age relation, then complete the minimal
legal transaction with bounded waiting and no outstanding obligations.

The test exercises both independent age-relation classes (allowed and
disallowed for an MMIO request) so the CK-ISSUE-NC pending_relation bins and
the pending_relation x issue_phase cross are backed by real compared DUT
observations.
"""

import pytest

from ut_project import coverage as cov
from ut_project.env import (
    expected_exception_payload,
    expected_out_payload,
    expected_uncache_req_bits,
)


def _legal_nc_payload():
    return {
        "kind": "nc",
        "rob_idx_value": 0x35,
        "rob_idx_flag": 0,
        "rob_idx_is_former": 0,
        "lq_idx_value": 77,
        "lq_idx_flag": 1,
        "vaddr": 0x2_ABCD_EF01,
        "fullva": 0x1122_3344_5566_7788,
        "paddr": 0x1234_5678_9ABC,
        "gpaddr": 0x8877_6655_4433_2211,
        "mask": 0xC3A5,
        "mem_back_type_mm": 1,
        "is_hyper": 1,
        "is_for_vs_non_leaf_pte": 1,
        "reserved_exc": 0b1011_0100,
    }


def _age_allowed(rob_idx_value, rob_idx_flag, rob_idx_is_former,
                 pending_value, pending_flag, pending_is_former):
    """Independent candidate RobPtr age model for pendingPtr issue permission."""
    same_flag = rob_idx_flag == pending_flag
    same_val = rob_idx_value == pending_value
    flag_term = bool(rob_idx_flag ^ pending_flag ^ int(rob_idx_value < pending_value))
    former_term = bool(
        same_flag
        and same_val
        and (
            (rob_idx_is_former and not pending_is_former)
            or (rob_idx_is_former == pending_is_former)
        )
    )
    return flag_term or former_term


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-NC")
@pytest.mark.asyncio
async def test_basic_api_nc_issue_nowait(env, ut_check):
    """S-ISSUE-NC: a legal NC request issues on the next edge despite pendingPtr."""
    cases = [
        # expected_relation, pending value/flag/former, data, error, nderr
        ("disallowed", 0x34, 0, 0, 0x0123_4567_89AB_CDEF, 1, 0),
        ("allowed", 0x40, 0, 0, 0x89AB_CDEF_0123_4567, 0, 1),
    ]
    for case_idx, (expected_relation, pending_value, pending_flag,
                   pending_former, data, error, nderr) in enumerate(cases):
        request = env.make_request(_legal_nc_payload())
        relation = "allowed" if _age_allowed(
            request.rob_idx_value, request.rob_idx_flag, request.rob_idx_is_former,
            pending_value, pending_flag, pending_former,
        ) else "disallowed"
        assert relation == expected_relation

        reset = await env.reset()
        assert reset.released["io_allocated"] == 0
        assert reset.released["io_uncache_req_valid"] == 0
        assert reset.released["io_mmioSelect"] == 0

        # Disallowed/allowed pendingPtr age for MMIO: NC must still issue next edge.
        env.set_pending_ptr(value=pending_value, flag=pending_flag, is_former=pending_former)

        handle = await env.issue_request(request, uid=f"api-nc-{case_idx + 1}")
        assert handle.offered and handle.accepted
        assert handle.accept_frame is not None
        assert handle.accept_frame["io_allocated"] == 1
        assert handle.accept_frame["io_uncache_req_valid"] == 0

        # First contract response: the very next edge presents the bus request.
        frame = await env.wait_request_valid(handle, timeout_cycles=1)
        req_expected = expected_uncache_req_bits(request)
        ut_check(
            "M-ISSUE-NC-NOWAIT",
            expected={
                "io_allocated": 1,
                "io_mmioSelect": 0,
                "io_uncache_req_valid": 1,
                **req_expected,
            },
            actual={
                "io_allocated": int(frame["io_allocated"]),
                "io_mmioSelect": int(frame["io_mmioSelect"]),
                "io_uncache_req_valid": int(frame["io_uncache_req_valid"]),
                **{name: frame[name] for name in req_expected},
            },
        )
        cov.sample_issue_nc(relation, "next_cycle", matched=True)

        handshake = await env.handshake_request(handle, timeout_cycles=1)
        assert handle.request_handshaked
        assert handshake["io_uncache_req_valid"] == 1
        assert handle.request_handshake_post["io_uncache_req_valid"] == 0
        assert handle.request_handshake_post["io_allocated"] == 1

        id_frame = await env.offer_id_resp(sid=0xB, mid=1)
        assert id_frame["io_slaveId_valid"] == 1
        assert id_frame["io_slaveId_bits"] == 0xB
        assert id_frame["io_allocated"] == 1

        await env.offer_response(data=data, error=error, nderr=nderr)
        wakeup = await env.wait_wakeup(handle, timeout_cycles=1)
        assert wakeup["io_ncWakeup_valid"] == 1
        assert wakeup["io_mmioWakeup_valid"] == 0
        assert wakeup["io_allocated"] == 1
        assert wakeup["io_mmioSelect"] == 0
        assert (wakeup["io_ncWakeup_bits_flag"], wakeup["io_ncWakeup_bits_value"]) == (
            request.lq_idx_flag,
            request.lq_idx_value,
        )

        await env.handshake_wakeup(handle, timeout_cycles=1)
        response = await env.wait_out(handle, timeout_cycles=1)
        assert response.widths_match_spec()
        out_expected = expected_out_payload(request, data, error, nderr)
        assert {
            name: response.out_frame[name] for name in out_expected
        } == out_expected

        await env.handshake_out(handle, timeout_cycles=1)
        assert handle.out_consumed and handle.completed
        writeback = handle.writeback_post
        assert writeback["io_allocated"] == 0
        assert writeback["io_slaveId_valid"] == 0
        assert writeback["io_ncOut_valid"] == 0
        assert writeback["io_exception_valid"] == 1

        exception = await env.wait_exception(handle, timeout_cycles=1)
        exc_expected = expected_exception_payload(request, error, nderr)
        assert {
            name: exception[name] for name in exc_expected
        } == exc_expected

        idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        assert handle.finished
        assert idle["io_exception_valid"] == 0
        assert idle["io_allocated"] == 0
        assert idle["io_uncache_req_valid"] == 0
