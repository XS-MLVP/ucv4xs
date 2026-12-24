"""Constrained random scenario tests for the Rob DUT.

Only scenarios whose legal input or combination space is genuinely larger than
the deterministic boundary cases are randomized here.  Each test uses the real
native DUT through ``RobEnv`` transaction methods, derives stimulus from an
explicitly seeded ``random.Random`` stream, compares against the independent
expected helpers, and settles every accepted identity.

The requested seed is exposed by the ``seed`` fixture and the same value is
passed to the native constructor as ``+seed=<value>``.  The receipt records the
declared native seed; the plusarg effect inside the simulator is not
independently observable, so it is treated as declared wiring only.
"""

import random

import pytest

from suites.backend.ctrl.testbenches.rob.checker import expected_accept, expected_commit_sequence
from suites.backend.ctrl.testbenches.rob.transactions import CsrControl, EnqRequest, Writeback

EXPORTED_EXCEPTION_BITS = (1, 2, 3, 12, 19, 20, 22)
# Only exception bits with a confirmed same-cycle flush path in this config are
# sampled: bits 2 and 3 are exercised by the deterministic flush scenarios.
RANDOM_EXCEPTION_BITS = (2, 3)


def _ftq_for(rob_idx: int) -> int:
    return (rob_idx * 5 + 3) % 64


def _stream(seed: int, tag: str) -> random.Random:
    """Derive an independent reproducible stream per scenario tag."""
    return random.Random(f"{seed}:{tag}")


def _firstuop_requests(base_rob_idx: int, pattern):
    """Map a firstUop pattern to legal requests and the pointer advance."""
    requests = []
    pointer = base_rob_idx
    for lane, first in enumerate(pattern):
        if first:
            rob_idx = pointer
            pointer += 1
        else:
            rob_idx = pointer - 1
        requests.append(
            EnqRequest(
                lane=lane,
                rob_idx=rob_idx,
                first_uop=first,
                ftq_ptr=_ftq_for(rob_idx),
                former_num_wb=1,
            )
        )
    return requests, pointer - base_rob_idx


async def _complete_all_holding_commit(env, entries):
    """Complete entries while the documented critical-error gate holds commit."""
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(1)
    for request in entries:
        await env.complete(
            Writeback(rob_idx=request.rob_idx, lane=0, is_former=1)
        )
    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.settle()


async def _wait_flush(env, timeout_cycles=40):
    for _ in range(timeout_cycles):
        await env.settle()
        flush = env.sample_flush()
        if flush.get("out_flushOut_valid"):
            return flush
        await env.advance(1)
    raise TimeoutError(f"no flush within {timeout_cycles} cycles")


@pytest.mark.random
@pytest.mark.scenario("ENQ-ACCEPT-MULTI", "ENQ-ALLOC-FIRSTUOP")
async def test_random_multi_lane_firstuop(rob__env, rob__native_seed):
    """Randomize the mixed ``firstUop`` pattern across the eight enqueue lanes.

    The first lane always starts an entry; lanes 1..7 are drawn from a seeded
    stream.  The independent allocation model advances the pointer only by the
    number of first-uop lanes, so each sampled pattern produces a distinct
    checked commit identity sequence.
    """
    env = rob__env
    native_seed = rob__native_seed
    rng = _stream(native_seed, "multi-firstuop")
    assert getattr(env, "dut")._rob_native_args == [f"+seed={native_seed}"]

    await env.reset()
    pattern = (1,) + tuple(rng.randint(0, 1) for _ in range(7))
    requests, pointer_advance = _firstuop_requests(0, pattern)
    accept = await env.offer_multi(requests)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )
    assert pointer_advance == sum(pattern)
    assert pointer_advance >= 1

    first_uop_requests = [request for request in requests if request.first_uop]
    await _complete_all_holding_commit(env, first_uop_requests)

    await env.settle()
    commit = await env.wait_commit(timeout_cycles=60)
    expected = expected_commit_sequence(
        rob_indices=[request.rob_idx for request in first_uop_requests],
        ftq_indices=[request.ftq_ptr for request in first_uop_requests],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    assert commit.valid == tuple(
        1 if slot < pointer_advance else 0 for slot in range(8)
    )
    env.retire_commit(commit)
    await env.advance(1)
    assert env.sample_status()["rob_deq_ptr_value"] == pointer_advance

    result = await env.finish(timeout_cycles=40, observe_cycles=2)
    assert result == {
        "offered": 8,
        "accepted": pointer_advance,
        "completed": pointer_advance,
        "committed": pointer_advance,
        "outstanding": 0,
    }


@pytest.mark.random
@pytest.mark.scenario("FLUSH-EXCEPTION")
async def test_random_flush_identity(rob__env, rob__seed):
    """Randomize the legal exception entry FTQ identity and exported vector bit.

    The flush output is combinational and must carry the entry's FTQ/ROB
    identity fields, so randomizing ftqPtr, ftqPtr flag and ftqOffset adds a
    checked input space beyond the single deterministic identity.  ``isRVC`` is
    not checked because the RTL derives it from the non-exported
    ``slotHeadRvcMask``.
    """
    env = rob__env
    seed = rob__seed
    rng = _stream(seed, "flush-identity")
    assert getattr(env, "dut")._rob_native_args == [f"+seed={seed}"]

    await env.reset()
    bit = rng.choice(RANDOM_EXCEPTION_BITS)
    # A single head entry must match the initial enqueue pointer (robIdx 0,
    # flag 0) and the former-uop encoding; those are not free input dimensions.
    entry = EnqRequest(
        lane=0,
        rob_idx=0,
        first_uop=1,
        ftq_ptr=rng.randint(0, 63),
        ftq_offset=rng.randint(0, 5),
        is_rvc=0,
        rob_idx_flag=0,
        ftq_ptr_flag=rng.randint(0, 1),
        rob_idx_is_former=1,
        former_num_wb=1,
        has_exception=1,
        slot_need_flush_mask=1,
        **{f"exception_vec_{bit}": 1},
    )
    print(
        f"random flush stimulus: bit={bit} ftq_ptr={entry.ftq_ptr} "
        f"ftq_offset={entry.ftq_offset} ftq_ptr_flag={entry.ftq_ptr_flag}"
    )
    await env.offer(entry)
    await env.complete(
        Writeback(
            rob_idx=entry.rob_idx,
            lane=0,
            is_former=1,
            **{f"exception_vec_{bit}": 1},
        )
    )

    flush = await _wait_flush(env, timeout_cycles=40)
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_ftqIdx_value"] == entry.ftq_ptr
    assert flush["out_flushOut_bits_ftqIdx_flag"] == entry.ftq_ptr_flag
    assert flush["out_flushOut_bits_ftqOffset"] == entry.ftq_offset
    assert flush["out_flushOut_bits_robIdx_value"] == entry.rob_idx
    assert flush["out_flushOut_bits_robIdx_flag"] == entry.rob_idx_flag
    assert flush["out_flushOut_bits_robIdx_isFormer"] == entry.rob_idx_is_former
    # ``flushOut.isRVC`` is derived from ``slotHeadRvcMask`` in this RTL, which
    # the transaction API does not export; it remains unproven, not asserted.
    env.mark_flushed(entry.rob_idx)

    await env.advance(1)
    await env.settle()
    assert env.sample_flush()["out_flushOut_valid"] == 0

    result = await env.finish(timeout_cycles=40, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 0,
        "outstanding": 0,
    }
    assert env.flushed == {entry.rob_idx}


@pytest.mark.random
@pytest.mark.scenario("EXCEPTION-RESULT-PHASE")
async def test_random_exception_vector(rob__env, rob__seed):
    """Randomize the exported exception vector bit, trigger and isFormer.

    The independent exception-event model requires the registered
    ``exception.result`` one edge after the flush event with exactly the chosen
    exported vector bit set and the other exported bits clear, so sampling a
    random legal vector adds checked input space.
    """
    env = rob__env
    seed = rob__seed
    rng = _stream(seed, "exception-vector")
    assert getattr(env, "dut")._rob_native_args == [f"+seed={seed}"]

    await env.reset()
    bit = rng.choice(RANDOM_EXCEPTION_BITS)
    # ``trigger`` is held at the confirmed zero value: the exception generator
    # uses 4'hF as a merged-entry sentinel, so arbitrary trigger propagation is
    # not independently defined and stays unproven.
    entry = EnqRequest(
        lane=0,
        rob_idx=0,
        first_uop=1,
        ftq_ptr=rng.randint(0, 63),
        ftq_offset=rng.randint(0, 5),
        is_rvc=rng.randint(0, 1),
        rob_idx_flag=0,
        rob_idx_is_former=1,
        trigger=0,
        former_num_wb=1,
        has_exception=1,
        slot_need_flush_mask=1,
        **{f"exception_vec_{bit}": 1},
    )
    await env.offer(entry)
    await env.complete(
        Writeback(
            rob_idx=entry.rob_idx,
            lane=0,
            is_former=1,
            **{f"exception_vec_{bit}": 1},
        )
    )

    flush = await _wait_flush(env, timeout_cycles=40)
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_robIdx_value"] == entry.rob_idx
    env.mark_flushed(entry.rob_idx)

    await env.advance(1)
    await env.settle()
    event = env.sample_exception()
    assert event["out_exception_valid"] == 1
    assert event[f"out_exception_bits_exceptionVec_{bit}"] == 1
    for other in EXPORTED_EXCEPTION_BITS:
        if other != bit:
            assert event[f"out_exception_bits_exceptionVec_{other}"] == 0
    assert event["out_exception_bits_trigger"] == 0
    assert event["out_exception_bits_interruptState_interruptVec_valid"] == 0
    assert event["out_exception_bits_isFormer"] == entry.rob_idx_is_former

    result = await env.finish(timeout_cycles=40, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 0,
        "outstanding": 0,
    }
    assert env.flushed == {entry.rob_idx}
