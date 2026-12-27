"""Seeded random payload combinations for IssueQueueStaMou."""
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou.transactions import FU_MOU, FU_STU, IssueEntry


def _random_entry(
    rng,
    uid,
    *,
    src_state=1,
    psrc=None,
    pdest=None,
    rf_wen=None,
    src_type=None,
    src_state_v0=None,
    src_state_vl=None,
):
    return IssueEntry(
        uid=uid,
        fu_type=rng.choice([FU_STU, FU_MOU]),
        src_state=src_state,
        psrc=rng.randrange(1, 0x80) if psrc is None else psrc,
        pdest=rng.randrange(0, 0x100) if pdest is None else pdest,
        rf_wen=rng.randrange(0, 2) if rf_wen is None else rf_wen,
        rob_idx_flag=rng.randrange(0, 2),
        rob_idx_is_former=rng.randrange(0, 2),
        ftq_ptr_flag=rng.randrange(0, 2),
        ftq_ptr_value=rng.randrange(0, 64),
        ftq_offset=rng.randrange(0, 32),
        is_rvc=rng.randrange(0, 2),
        src_type=rng.choice([0, 1, 2, 4]) if src_type is None else src_type,
        fu_op_type=rng.randrange(0, 1 << 12),
        sel_imm=rng.randrange(0, 16),
        imm=rng.randrange(0, 1 << 32),
        vtype_illegal=rng.randrange(0, 2),
        vtype_vma=rng.randrange(0, 2),
        vtype_vta=rng.randrange(0, 2),
        vtype_vsew=rng.randrange(0, 8),
        vtype_vlmul=rng.randrange(0, 8),
        channel_idx=rng.randrange(0, 8),
        psrc_vl=rng.randrange(0, 32),
        store_set_hit=rng.randrange(0, 2),
        ssid=rng.randrange(0, 64),
        src_load_dep_0=0,
        src_load_dep_1=0,
        src_load_dep_2=0,
        use_reg_cache=rng.randrange(0, 2),
        reg_cache_idx=rng.randrange(0, 64),
        src_state_v0=rng.randrange(0, 2) if src_state_v0 is None else src_state_v0,
        src_state_vl=rng.randrange(0, 2) if src_state_vl is None else src_state_vl,
        sq_idx_first_flag=rng.randrange(0, 2),
        sq_idx_second_flag=rng.randrange(0, 2),
        sq_idx_value=rng.randrange(0, 64),
    )


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD")
async def test_random_payload_fields(iq_sta_mou_env, iq_sta_mou_check, request):
    """Replay legal random payload combinations under the task seed."""
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    for offset in range(24):
        await env.reset()
        entry = _random_entry(rng, uid=(0xB0 + offset) & 0xFF)
        await env.offer(entry, port=offset & 1)
        response = await env.receive(timeout_cycles=16)
        env.coverage.sample_accept(
            accepted_count=1,
            payload_kind=0 if entry.fu_type == FU_STU else 1,
        )
        env.coverage.sample_eligibility(
            source_ready=True,
            fu_supported=True,
            wakeup_match=False,
        )
        expected = entry.expected_dequeue()
        actual = {key: response.output[key] for key in expected}
        ut_check("M-PAYLOAD", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD")
async def test_random_full_queue_payload_roundtrip(iq_sta_mou_env, iq_sta_mou_check, request):
    """Fill every queue slot with varied payloads and audit all dequeue results."""
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed ^ 0x5A5A)
    await env.reset()
    entries = []
    for offset in range(15):
        entry = _random_entry(
            rng,
            uid=0xD0 + offset,
            src_state=0,
            psrc=0x7A,
            pdest=0x7A,
            rf_wen=1,
            src_type=1,
            src_state_v0=1,
            src_state_vl=1,
        )
        await env.offer(entry, port=offset & 1)
        entries.append(entry)

    wakeup = {
        "wb_wakeup_valid": 1,
        "wb_wakeup_rfwen": 1,
        "wb_wakeup_pdest": 0x7A,
        "s2_resp_final_success": 1,
    }
    final_entry = IssueEntry(
        uid=0xDF,
        fu_type=FU_STU,
        src_state=0,
        psrc=0x7A,
        pdest=0x7A,
        rf_wen=1,
    )
    await env.offer(final_entry, port=0, timeout_cycles=60, control=wakeup)
    entries.append(final_entry)
    await env.step(control=wakeup)
    await env.idle(cycles=40, control={"s2_resp_final_success": 1})

    expected_by_uid = {
        entry.uid: entry.expected_dequeue()
        for entry in entries
    }
    actual_by_uid = {}
    for view in env.dequeued_views():
        uid = view.deq_rob_idx_value
        if uid in actual_by_uid:
            actual_by_uid[f"{uid}:duplicate"] = view.output
        expected_fields = expected_by_uid.get(uid, {})
        actual_by_uid[uid] = {
            key: view.output[key]
            for key in expected_fields
        }

    ut_check("M-PAYLOAD", expected=expected_by_uid, actual=actual_by_uid)
    await env.finish(cycles=2)
