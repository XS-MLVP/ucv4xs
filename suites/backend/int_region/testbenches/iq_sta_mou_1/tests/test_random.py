"""Replayable constrained-random payload combinations."""

from __future__ import annotations

import random

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou_1.transactions import EnqueueTransaction, MOU_FU_TYPE, STU_FU_TYPE


def _actual_seed(request) -> int:
    for name, value in request.node.user_properties:
        if name == "toffee_ut_seed":
            return int(value)
    raise AssertionError("native_dut fixture did not register toffee_ut_seed")


def _random_txn(rng: random.Random, index: int, fu_type: int, rob: int, pdest: int, sq: int):
    return EnqueueTransaction(
        channel=index & 1,
        rob_value=rob,
        chanel_idx=rng.randrange(8),
        ftq_ptr_value=rng.randrange(64),
        ftq_offset=rng.randrange(32),
        src_type=rng.randrange(16),
        fu_type=fu_type,
        fu_op_type=rng.randrange(1 << 12),
        rf_wen=rng.randrange(2),
        sel_imm=rng.randrange(16),
        imm=rng.randrange(1 << 32),
        is_rvc=rng.randrange(2),
        vtype_illegal=rng.randrange(2),
        vtype_vma=rng.randrange(2),
        vtype_vta=rng.randrange(2),
        vtype_vsew=rng.randrange(8),
        vtype_vlmul=rng.randrange(8),
        psrc_0=rng.randrange(256),
        psrc_vl=rng.randrange(32),
        pdest=pdest,
        store_set_hit=rng.randrange(2),
        ssid=rng.randrange(64),
        src_state_0=1,
        src_load_dependency_0=0,
        src_load_dependency_1=0,
        src_load_dependency_2=0,
        use_reg_cache=rng.randrange(2),
        reg_cache_idx=rng.randrange(64),
        src_state_v0=1,
        src_state_vl=1,
        sq_idx_first_flag=rng.randrange(2),
        sq_idx_second_flag=rng.randrange(2),
        sq_idx_value=sq,
    )


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD")
async def test_random_stu_mou_payload_combinations(iq_sta_mou_1_env, iq_sta_mou_1_check, request):
    """Replay four legal Stu/Mou field combinations under the fixture seed."""
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    seed = _actual_seed(request)
    rng = random.Random(seed)
    robs = rng.sample(range(256), 4)
    pdests = rng.sample(range(256), 4)
    sq_values = rng.sample(range(64), 4)
    types = [STU_FU_TYPE, MOU_FU_TYPE, rng.choice([STU_FU_TYPE, MOU_FU_TYPE]), rng.choice([STU_FU_TYPE, MOU_FU_TYPE])]
    txns = [
        _random_txn(rng, index, types[index], robs[index], pdests[index], sq_values[index])
        for index in range(4)
    ]

    await env.reset()
    await env.offer_dual(txns[0], txns[1])
    await env.offer_dual(txns[2], txns[3])
    responses = [await env.receive_deq(timeout_cycles=12) for _ in range(4)]
    by_identity = {response.transaction.identity: response for response in responses}
    assert set(by_identity) == {txn.identity for txn in txns}
    for txn in txns:
        env.check_deq(by_identity[txn.identity].observation, txn)

    stu_response = next(response for response in responses if response.transaction.fu_type == STU_FU_TYPE)
    mou_response = next(response for response in responses if response.transaction.fu_type == MOU_FU_TYPE)
    ut_check(
        "M-PAYLOAD-STU",
        expected={
            "identity": stu_response.transaction.identity,
            "payload": stu_response.transaction.expected_og1_payload(),
        },
        actual={
            "identity": stu_response.transaction.identity,
            "payload": stu_response.observation.og1_payload,
        },
    )
    ut_check(
        "M-PAYLOAD-MOU",
        expected={
            "identity": mou_response.transaction.identity,
            "payload": mou_response.transaction.expected_og1_payload(),
        },
        actual={
            "identity": mou_response.transaction.identity,
            "payload": mou_response.observation.og1_payload,
        },
    )
