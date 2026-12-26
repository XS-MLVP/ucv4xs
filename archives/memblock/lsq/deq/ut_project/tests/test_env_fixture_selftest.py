"""Environment fixture lifecycle and simple transaction selftest.

These are infrastructure selftests (envcheck + selftest) on the real native
DUT.  They verify reset/transaction API, single Execution timing, same-cycle
snapshot comparison and obligation settlement; they do not replace the later
DUT functional scenario acceptance.
"""

import pytest

from transactions import DeqInputs


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_reset_and_idle_cycles(env):
    await env.reset()
    assert env.checker.checked_cycles >= 1
    snapshot = env.last_snapshot
    assert snapshot is not None
    assert snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    assert snapshot.outputs["sbuffer_ctrl"]["flush"] == 0
    assert snapshot.outputs["sbuffer_ctrl"]["force_write"] == 0
    counts = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert counts["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_simple_cacheable_store_positive(env):
    await env.reset()
    vaddr = 0x1004
    paddr_high = 0x12
    data = 0x00112233445566778899AABBCCDDEEFF
    byte_mask = 0xFFFF
    inputs = env.inputs.updated(
        rdata0_vaddr=vaddr,
        rdata0_paddr_high=paddr_high,
        rdata0_byte_mask=byte_mask,
        rdata0_data=data,
        rdata0_memory_type=0,
        rdata0_cbo_type=0,
        rdata0_is_hyper=1,
        rdata0_data_valid=1,
        rdata0_addr_valid=1,
        rdata0_vec_inactive=0,
        rdata0_cross16_byte=0,
        rdata0_has_exception=0,
        rdata0_committed=1,
        rdata0_is_cbo=0,
        sbuffer_req0_ready=1,
        sbuffer_req1_ready=1,
        head_rob_flag=1,
        head_rob_value=0x5A,
        head_rob_is_former=0,
    )
    # Edge 1: enqueue into the real EnterSbufferQueue; outputs still pre-edge.
    await env.drive_and_step(inputs, 1)
    snap1 = env.last_snapshot
    assert snap1 is not None
    assert snap1.outputs["sbuffer_req0"]["valid"] == 0
    assert snap1.outputs["counts"]["rdata_move_cnt"] == 1

    # Edge 2: clear committed so no duplicate enqueue; queued entry fires.
    await env.update_inputs(1, rdata0_committed=0, rdata0_data_valid=0,
                            rdata0_addr_valid=0)
    snap2 = env.last_snapshot
    assert snap2 is not None
    req0 = snap2.outputs["sbuffer_req0"]
    assert req0["valid"] == 1
    assert req0["addr"] == ((paddr_high << 12) | (vaddr & 0xFF0))
    assert req0["vaddr"] == (vaddr & ~0xF)
    assert req0["wline"] == 0
    # Left-rotate 128-bit data by 4 bytes and 16-bit mask by 4 bits.
    expected_data = ((data << 32) | (data >> 96)) & ((1 << 128) - 1)
    assert req0["data"] == expected_data
    assert req0["mask"] == 0xFFF0

    # Edge 3: entry consumed; valid returns to zero.
    await env.step(1)
    snap3 = env.last_snapshot
    assert snap3 is not None
    assert snap3.outputs["sbuffer_req0"]["valid"] == 0
    assert snap3.outputs["sbuffer_req1"]["valid"] == 0

    counts = await env.finish(
        timeout_cycles=5, observe_cycles=1,
        require_offer=True, require_accept=True,
    )
    assert counts["offered"] >= 1
    assert counts["accepted"] >= 1
    assert counts["completed"] >= 1
    assert counts["outstanding"] == 0


async def _drive_nc_to_accepted(env):
    """Drive a legal NC request until the request handshake is observed."""
    await env.reset()
    inputs = env.inputs.updated(
        rdata0_vaddr=0x2004,
        rdata0_paddr_high=0x34,
        rdata0_byte_mask=0x0F0F,
        rdata0_data=0x0102030405060708090A0B0C0D0E0F10,
        rdata0_memory_type=0b001,
        rdata0_cbo_type=0,
        rdata0_is_hyper=0,
        rdata0_data_valid=1,
        rdata0_addr_valid=1,
        rdata0_vec_inactive=0,
        rdata0_cross16_byte=0,
        rdata0_has_exception=0,
        rdata0_committed=1,
        rdata0_is_cbo=0,
        uncache_req_ready=1,
        head_rob_flag=1,
        head_rob_value=0x5A,
        head_rob_is_former=0,
        rdata_ptr0_first_flag=1,
        rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x12,
    )
    # Edge 1: state0 -> state1 offer; edge 2: request valid + ready accept.
    await env.drive_and_step(inputs, 1)
    await env.update_inputs(
        1,
        rdata0_committed=0,
        rdata0_data_valid=0,
        rdata0_addr_valid=0,
    )
    snapshot = env.last_snapshot
    assert snapshot is not None
    assert snapshot.outputs["uncache_req"]["valid"] == 1
    return snapshot


def _checked_comparison(env):
    assert env.checker.last_result is not None
    assert env.last_snapshot is not None
    return env.checker.build_comparison(
        env.checker.last_result.outputs,
        env.last_snapshot.outputs,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_wrong_field_rejected_at_comparison(env):
    await _drive_nc_to_accepted(env)
    expected, actual = _checked_comparison(env)
    bad = {channel: dict(fields) for channel, fields in expected.items()}
    bad["uncache_req"]["addr"] ^= 0x4
    from toffee import Scoreboard, ScoreboardMismatch

    board = Scoreboard("envcheck-wrong-field")
    with pytest.raises(ScoreboardMismatch) as exc:
        board.check(
            expected={"uncache_req": bad["uncache_req"]},
            actual={"uncache_req": actual["uncache_req"]},
        )
    assert "uncache_req.addr" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_wrong_identity_rejected_at_comparison(env):
    await _drive_nc_to_accepted(env)
    expected, actual = _checked_comparison(env)
    bad = {channel: dict(fields) for channel, fields in expected.items()}
    bad["uncache_req"]["id"] ^= 0x1
    from toffee import Scoreboard, ScoreboardMismatch

    board = Scoreboard("envcheck-wrong-identity")
    with pytest.raises(ScoreboardMismatch) as exc:
        board.check(
            expected={"uncache_req": bad["uncache_req"]},
            actual={"uncache_req": actual["uncache_req"]},
        )
    assert "uncache_req.id" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_lost_response_remains_outstanding(env):
    from checker import OutstandingObligationError

    await _drive_nc_to_accepted(env)
    assert env.checker.ledger.counts()["accepted"] >= 1
    with pytest.raises(OutstandingObligationError) as exc:
        await env.finish(timeout_cycles=2, observe_cycles=1)
    assert "uncache" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_accept_without_completion_outstanding(env):
    from checker import OutstandingObligationError

    await env.reset()
    inputs = env.inputs.updated(
        rdata0_vaddr=0x3008,
        rdata0_paddr_high=0x56,
        rdata0_byte_mask=0x00FF,
        rdata0_data=0x000000000000000000000000AABBCCDD,
        rdata0_memory_type=0b010,  # MMIO path
        rdata0_data_valid=1,
        rdata0_addr_valid=1,
        rdata0_committed=1,
        rdata0_is_cbo=0,
        uncache_req_ready=1,
        writeback_ready=0,
        head_rob_flag=0,
        head_rob_value=0x33,
    )
    await env.drive_and_step(inputs, 1)  # offer
    await env.update_inputs(
        1,
        rdata0_committed=0,
        rdata0_data_valid=0,
        rdata0_addr_valid=0,
    )  # accept MMIO request -> state3 (req_ready stays 1)
    await env.update_inputs(
        1, uncache_req_ready=0, uncache_resp_valid=1
    )  # resp sampled in state3 -> state4
    await env.update_inputs(1, uncache_resp_valid=0)  # state4 writeback valid
    snap = env.last_snapshot
    assert snap is not None
    assert snap.outputs["writeback"]["valid"] == 1
    assert env.checker.ledger.counts()["accepted"] >= 1
    with pytest.raises(OutstandingObligationError) as exc:
        await env.finish(timeout_cycles=2, observe_cycles=1)
    assert "uncache" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_zero_accept_reported(env):
    from checker import ZeroAcceptError

    await env.reset()
    inputs = env.inputs.updated(
        rdata0_vaddr=0x4000,
        rdata0_paddr_high=0x78,
        rdata0_byte_mask=0xFFFF,
        rdata0_data=0x0123456789ABCDEF,
        rdata0_memory_type=0,
        rdata0_data_valid=1,
        rdata0_addr_valid=1,
        rdata0_committed=1,
        rdata0_is_cbo=0,
        sbuffer_req0_ready=0,
        sbuffer_req1_ready=0,
    )
    await env.drive_and_step(inputs, 1)  # enqueue offer, no downstream accept
    await env.update_inputs(
        1,
        rdata0_committed=0,
        rdata0_data_valid=0,
        rdata0_addr_valid=0,
    )
    assert env.checker.ledger.counts()["offered"] >= 1
    assert env.checker.ledger.counts()["accepted"] == 0
    with pytest.raises(ZeroAcceptError) as exc:
        await env.finish(
            timeout_cycles=1, observe_cycles=0, require_accept=True
        )
    assert "zero accepted" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_duplicate_response_and_completion_rejected():
    from checker import (
        DuplicateCompletionError,
        DuplicateResponseError,
        ObligationLedger,
    )

    ledger = ObligationLedger()
    ledger.offer("uncache-0", "uncache", {"id": 0x12})
    ledger.accept("uncache-0")
    ledger.response("uncache-0", {"corrupt": 0, "denied": 0})
    with pytest.raises(DuplicateResponseError):
        ledger.response("uncache-0")
    ledger.complete("uncache-0", {"path": "mmio_writeback"})
    with pytest.raises(DuplicateCompletionError):
        ledger.complete("uncache-0")
    assert ledger.counts()["completed"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_auxiliary_group_local_sampling(env):
    import coverage

    await env.reset()
    snapshot = env.last_snapshot
    assert snapshot is not None
    sample = coverage.sample_auxiliary_snapshot(env.aux_group, snapshot.raw)
    assert sample is not None
    report = env.aux_group.report()
    assert report["samples"] >= 1
