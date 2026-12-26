"""Basic transaction API functional tests against the real LoadUnitS3 DUT.

These cases drive legal transactions through the stable env API
(request -> issue -> accept -> complete / submit / finish), read the first
contract response at the contract-defined cycle, compare against independent
hand-derived expectations, and settle all obligations.  Every rule used here is
inferred/open from ut_project/docs/spec/design/LoadUnitS3.md and the active
scenarios of ut_project/docs/spec/verification/LoadUnitS3.md (derive mode, no
owner-signed confirmed specification); open conflicts (trigger==1 in
s3Exception, specialModeRequest/specialModeEligible) are deliberately not
asserted.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.api


def _assert_comb(result, expected):
    for name, value in expected.items():
        actual = result.comb_output(name)
        assert actual == value, f"{name}: expected {value:#x}, observed {actual:#x}"


def _assert_edge(result, expected):
    for name, value in expected.items():
        actual = result.edge_outputs[name]
        assert actual == value, f"{name}: expected {value:#x}, observed {actual:#x}"


# ---------------------------------------------------------------------------
# G-DOMAIN / R-DOMAIN-001
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-DOMAIN-RESET")
async def test_api_domain_reset_and_first_legal_pipein(env):
    """R-DOMAIN-001 / C-DOMAIN: async reset, idle hold, first legal pipeIn."""
    await env.reset()
    idle = await env.submit(env.request())
    assert idle.state == "idle"
    assert idle.idle_cycle is True
    assert idle.pipe_out_valid == 0

    request = env.minimal_legal_request("writeback")
    result = await env.submit(request)
    assert result.accepted is True
    assert result.state == "cancelled"
    assert result.pipe_out_valid == 0
    # First legal pipeIn capture registers head bits even though pipeOutValid=0.
    assert result.edge_outputs["io_pipeOut_bits_entrance"] == 0x05
    assert result.edge_outputs["io_pipeOut_bits_vaddr"] == 0x1234
    assert result.edge_outputs["io_pipeOut_bits_fullva"] == 0x5678
    assert result.edge_outputs["io_pipeOut_bits_mask"] == 0x00F0
    assert result.edge_outputs["io_pipeOut_bits_paddr"] == 0x0020
    assert result.edge_outputs["io_pipeOut_bits_hasException"] == 0
    env.check_expectation(result, env.minimal_legal_expectation("writeback"))
    status = await env.finish()
    assert status["pipeout"]["outstanding"] == 0
    assert status["api"]["outstanding"] == 0


@pytest.mark.scenario("S3-DOMAIN-IFACE")
async def test_api_domain_iface_valid_only_shape_and_idle(env):
    """R-DOMAIN-001 / C-DOMAIN: valid-only shape, comb propagation, idle tail."""
    await env.reset()
    for forbidden in ("io_pipeIn_ready", "io_pipeOut_ready", "io_lqWrite_ready"):
        assert forbidden not in env.bundle.spec_by_name
    assert "io_fastReplay_ready" in env.bundle.spec_by_name

    base = env.minimal_legal_request("writeback")
    expectation = env.minimal_legal_expectation("writeback")
    # fastReplay_ready must not perturb unrelated writeback outputs.
    r0 = await env.submit(env.request(base=base, fast_replay_ready=0))
    env.check_expectation(r0, expectation)
    r1 = await env.submit(env.request(base=base, fast_replay_ready=1))
    env.check_expectation(r1, expectation)
    assert r0.comb_output("io_ldout_toRob_valid") == r1.comb_output("io_ldout_toRob_valid") == 1
    assert r0.pipe_out_valid == r1.pipe_out_valid == 0

    idle = await env.submit(env.request())
    assert idle.state == "idle"
    assert idle.pipe_out_valid == 0
    assert idle.comb_output("io_ldout_toRob_valid") == 0
    await env.finish()


# ---------------------------------------------------------------------------
# G-CANCEL / R-CANCEL-001
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-CANCEL-WRITEBACK")
async def test_api_cancel_writeback_four_combinations(env):
    """R-CANCEL-001 / C-CANCEL: unalignHead x unalignTailValid writeback suppression."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    suppressed = (
        "io_ldout_toRob_valid",
        "io_vldout_toRob_valid",
        "io_ldout_toIntRf_valid",
        "io_ldout_toFpRf_valid",
        "io_vldout_toVecRf_valid",
        "io_vldout_toV0Rf_valid",
        "io_lqWrite_valid",
        "io_rollback_valid",
        "io_lqWrite_bits_updateAddrValid",
    )
    for head, tail, cancel_t in ((0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 1)):
        request = env.request(
            base=base, pipe_in={"unalignHead": head}, unalign_tail_valid=tail
        )
        result = await env.submit(request)
        if cancel_t:
            assert result.state == "completed"
            assert result.pipe_out_valid == 1
            for name in suppressed:
                assert result.comb_output(name) == 0, name
            assert result.comb_output("io_cancel") == 1
            env.check_expectation(result, env.minimal_legal_expectation("pipe_out"))
        else:
            assert result.state == "cancelled"
            assert result.pipe_out_valid == 0
            assert result.comb_output("io_ldout_toRob_valid") == 1
            assert result.comb_output("io_lqWrite_valid") == 1
            assert result.comb_output("io_lqWrite_bits_updateAddrValid") == 1
            assert result.comb_output("io_cancel") == 0

    # cancel_T=1 with concat hasException=1 and active rollback precondition:
    # all writeback/rollback outputs are suppressed while pipeOut completes.
    rollback_on = env.request(
        base=base,
        pipe_in={"unalignHead": 1, "matchInvalid": 1},
        unalign_tail_valid=1,
        unalign_concat={"valid": 1, "hasException": 1, "shouldWakeup": 1},
        rar_nuke={"valid": 1, "nuke": 1},
        csr_ctrl={"ldldVioCheckEnable": 1},
    )
    rc = await env.submit(rollback_on)
    assert rc.state == "completed"
    assert rc.pipe_out_valid == 1
    assert rc.comb_output("io_cancel") == 1
    assert rc.comb_output("io_ldout_toRob_valid") == 0
    assert rc.comb_output("io_vldout_toRob_valid") == 0
    assert rc.comb_output("io_ldout_toIntRf_valid") == 0
    assert rc.comb_output("io_ldout_toFpRf_valid") == 0
    assert rc.comb_output("io_vldout_toVecRf_valid") == 0
    assert rc.comb_output("io_vldout_toV0Rf_valid") == 0
    assert rc.comb_output("io_lqWrite_valid") == 0
    assert rc.comb_output("io_rollback_valid") == 0
    assert rc.comb_output("io_lqWrite_bits_updateAddrValid") == 0
    assert rc.pipe_out_field("io_pipeOut_bits_matchInvalid") == 1
    assert rc.pipe_out_field("io_pipeOut_bits_headAlwaysWriteback") == 1
    assert rc.pipe_out_field("io_pipeOut_bits_writebackDependOnTail") == 0

    # pipeIn_valid=0 idle control: combinational cancel_T has no side effects.
    idle_cancel = env.request(
        base=base, pipe_in={"valid": 0, "unalignHead": 1}, unalign_tail_valid=1
    )
    ri = await env.submit(idle_cancel)
    assert ri.state == "idle"
    assert ri.pipe_out_valid == 0
    assert ri.comb_output("io_cancel") == 0
    assert ri.comb_output("io_ldout_toRob_valid") == 0
    assert ri.comb_output("io_lqWrite_valid") == 0
    assert ri.comb_output("io_rollback_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-CANCEL-SIGNAL")
async def test_api_cancel_signal_formula(env):
    """R-CANCEL-001 / C-CANCEL: io_cancel = valid & (cancel_T | ~wakeup & instrType[0])."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    cases = (
        (1, 0b001, 0, 0),
        (0, 0b001, 0, 1),
        (0, 0b010, 0, 0),
        (1, 0b001, 1, 1),
    )
    for wakeup, instr_type, cancel_t, expected_cancel in cases:
        overrides = {
            "pipe_in": {
                "shouldWakeup": wakeup,
                "accessType_instrType": instr_type,
            }
        }
        if cancel_t:
            overrides["pipe_in"]["unalignHead"] = 1
            overrides["unalign_tail_valid"] = 1
        request = env.request(base=base, **overrides)
        result = await env.submit(request)
        assert result.comb_output("io_cancel") == expected_cancel, (
            wakeup,
            instr_type,
            cancel_t,
        )
        assert result.pipe_out_valid == (1 if cancel_t else 0)
        if not cancel_t:
            assert result.state == "cancelled"

    # shouldWakeup merge with concat.shouldWakeup (concat valid=1).
    for concat_wakeup, expected_cancel, expected_rf in ((0, 1, 0), (1, 0, 1)):
        merged = env.request(
            base=base,
            pipe_in={"shouldWakeup": 1, "accessType_instrType": 0b001},
            unalign_concat={"valid": 1, "shouldWakeup": concat_wakeup},
        )
        rm = await env.submit(merged)
        assert rm.comb_output("io_cancel") == expected_cancel, concat_wakeup
        assert rm.pipe_out_valid == 0
        assert rm.comb_output("io_ldout_toIntRf_valid") == expected_rf, concat_wakeup
        assert rm.comb_output("io_ldout_toFpRf_valid") == expected_rf, concat_wakeup
        assert rm.comb_output("io_vldout_toV0Rf_valid") == expected_rf, concat_wakeup
    await env.finish()


# ---------------------------------------------------------------------------
# G-REG / R-REG-001
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-REG-VALID")
async def test_api_register_valid_sequence_and_reset(env):
    """R-REG-001 / C-REG: pipeOutValid = ~(kill | ~cancel_T) & pipeIn_valid at edge."""
    await env.reset()
    base = env.minimal_legal_request("writeback")

    r = await env.submit(base)
    assert r.pipe_out_valid == 0
    assert r.state == "cancelled"

    req_po = env.request(base=base, pipe_in={"unalignHead": 1}, unalign_tail_valid=1)
    r = await env.submit(req_po)
    assert r.pipe_out_valid == 1
    assert r.state == "completed"

    req_kill = env.request(
        base=base,
        pipe_in={"unalignHead": 1},
        unalign_tail_valid=1,
        redirect={
            "valid": 1,
            "level": 1,
            "robIdx_flag": 1,
            "robIdx_value": 0x34,
            "robIdx_isFormer": 0,
        },
    )
    r = await env.submit(req_kill)
    assert r.pipe_out_valid == 0
    assert r.state == "cancelled"

    r = await env.submit(env.request())
    assert r.state == "idle"
    assert r.pipe_out_valid == 0

    await env.reset()
    r = await env.submit(req_po)
    assert r.pipe_out_valid == 1
    r = await env.submit(env.request())
    assert r.pipe_out_valid == 0
    await env.finish()


@pytest.mark.scenario("S3-REG-BITS")
async def test_api_register_bits_head_update_hold_and_kill(env):
    """R-REG-001 / C-REG: pipeOutBits register head+s3 fields; hold on idle; update on kill."""
    await env.reset()
    head = {
        "valid": 1,
        "entrance": 0x11,
        "vaddr": 0x1234,
        "fullva": 0x5678,
        "mask": 0x00F0,
        "paddr": 0x0020,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 0,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
        "cause_5": 1,
        "causeOrR": 1,
        "matchInvalid": 1,
        "unalignHead": 1,
    }
    req = env.request(pipe_in=head, unalign_tail_valid=1)
    r = await env.submit(req)
    assert r.pipe_out_valid == 1
    assert r.pipe_out_field("io_pipeOut_bits_entrance") == 0x11
    assert r.pipe_out_field("io_pipeOut_bits_vaddr") == 0x1234
    assert r.pipe_out_field("io_pipeOut_bits_cause_5") == 1
    assert r.pipe_out_field("io_pipeOut_bits_causeOrR") == 1
    assert r.pipe_out_field("io_pipeOut_bits_shouldWakeup") == 1
    assert r.pipe_out_field("io_pipeOut_bits_matchInvalid") == 1
    assert r.pipe_out_field("io_pipeOut_bits_headAlwaysWriteback") == 1
    assert r.pipe_out_field("io_pipeOut_bits_writebackDependOnTail") == 0

    # Idle cycle keeps the previously captured head bits.
    idle = await env.submit(env.request())
    assert idle.pipe_out_valid == 0
    assert idle.edge_outputs["io_pipeOut_bits_entrance"] == 0x11
    assert idle.edge_outputs["io_pipeOut_bits_vaddr"] == 0x1234

    # kill=1 with cancel_T=1 suppresses valid but still updates bits.
    head2 = dict(head)
    head2.update({"entrance": 0x22, "vaddr": 0x4567, "cause_5": 0, "causeOrR": 0, "matchInvalid": 0})
    req2 = env.request(
        pipe_in=head2,
        unalign_tail_valid=1,
        redirect={
            "valid": 1,
            "level": 1,
            "robIdx_flag": 1,
            "robIdx_value": 0x34,
            "robIdx_isFormer": 0,
        },
    )
    r2 = await env.submit(req2)
    assert r2.pipe_out_valid == 0
    assert r2.edge_outputs["io_pipeOut_bits_entrance"] == 0x22
    assert r2.edge_outputs["io_pipeOut_bits_vaddr"] == 0x4567
    assert r2.edge_outputs["io_pipeOut_bits_cause_5"] == 0
    assert r2.edge_outputs["io_pipeOut_bits_causeOrR"] == 0

    # cancel_T=0 (tailValid=0) still updates bits at the edge while valid=0.
    head3 = {
        "valid": 1,
        "entrance": 0x33,
        "accessType_instrType": 0b001,
        "vaddr": 0x7777,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x35,
        "uop_robIdx_isFormer": 0,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
        "cause_5": 1,
        "causeOrR": 1,
    }
    r3 = await env.submit(env.request(pipe_in=head3))
    assert r3.pipe_out_valid == 0
    assert r3.edge_outputs["io_pipeOut_bits_entrance"] == 0x33
    assert r3.edge_outputs["io_pipeOut_bits_vaddr"] == 0x7777
    assert r3.edge_outputs["io_pipeOut_bits_cause_5"] == 1
    assert r3.edge_outputs["io_pipeOut_bits_causeOrR"] == 1
    assert r3.edge_outputs["io_pipeOut_bits_hasException"] == 0
    assert r3.edge_outputs["io_pipeOut_bits_headAlwaysWriteback"] == 0
    assert r3.edge_outputs["io_pipeOut_bits_writebackDependOnTail"] == 1

    # reset clears pipeOutValid only and must not clear registered pipeOutBits.
    await env.reset()
    idle = await env.submit(env.request())
    assert idle.pipe_out_valid == 0
    assert idle.edge_outputs["io_pipeOut_bits_entrance"] == 0x33
    assert idle.edge_outputs["io_pipeOut_bits_vaddr"] == 0x7777
    assert idle.edge_outputs["io_pipeOut_bits_cause_5"] == 1
    assert idle.edge_outputs["io_pipeOut_bits_causeOrR"] == 1
    await env.finish()


# ---------------------------------------------------------------------------
# G-KILL / R-KILL-001
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-KILL-PAIR")
async def test_api_kill_pair_hit_miss_and_writeback_control(env):
    """R-KILL-001 / C-KILL: kill suppresses fastReplay and pipeOut but not same-cycle writeback."""
    await env.reset()
    base = env.request(
        pipe_in={
            "valid": 1,
            "entrance": 0x05,
            "vaddr": 0x1234,
            "uop_robIdx_flag": 1,
            "uop_robIdx_value": 0x34,
            "uop_robIdx_isFormer": 0,
            "shouldFastReplay": 1,
            "shouldWriteback": 1,
            "shouldWakeup": 1,
            "uop_rfWen": 1,
            "uop_pdest": 0xA5,
            "unalignHead": 1,
        },
        unalign_tail_valid=1,
        fast_replay_ready=1,
    )
    redirect_hit = {
        "valid": 1,
        "level": 1,
        "robIdx_flag": 1,
        "robIdx_value": 0x34,
        "robIdx_isFormer": 0,
    }
    redirect_miss = dict(redirect_hit, level=0)

    r_hit = await env.submit(env.request(base=base, redirect=redirect_hit))
    assert r_hit.comb_output("io_fastReplay_valid") == 0
    assert r_hit.pipe_out_valid == 0
    assert r_hit.state == "cancelled"

    r_miss = await env.submit(env.request(base=base, redirect=redirect_miss))
    assert r_miss.comb_output("io_fastReplay_valid") == 1
    assert r_miss.fast_replay_accepted is True
    assert r_miss.pipe_out_valid == 1
    assert r_miss.state == "completed"

    # Boundary pairs for the independent kill formula (level=0 ring/isFormer terms).
    kill_boundaries = (
        # redirect (flag, value, isFormer, level), expected_kill
        ((0, 0x34, 0, 0), True),   # flag xor term
        ((1, 0x33, 0, 0), True),   # pipe.value > redirect.value term
        ((1, 0x35, 0, 0), False),  # value less: no ring term
        ((1, 0x34, 1, 0), True),   # pipe.isFormer=0 and redirect.isFormer=1
    )
    for (rflag, rvalue, risformer, rlevel), exp_kill in kill_boundaries:
        redirect_b = {
            "valid": 1,
            "level": rlevel,
            "robIdx_flag": rflag,
            "robIdx_value": rvalue,
            "robIdx_isFormer": risformer,
        }
        rb = await env.submit(env.request(base=base, redirect=redirect_b))
        assert rb.comb_output("io_fastReplay_valid") == (0 if exp_kill else 1), redirect_b
        assert rb.pipe_out_valid == (0 if exp_kill else 1), redirect_b
        assert rb.state == ("cancelled" if exp_kill else "completed")

    # Same-cycle writeback is not suppressed by kill (fastReplay disabled here).
    wb_base = env.request(
        base=base,
        pipe_in={"unalignHead": 0, "shouldFastReplay": 0},
        unalign_tail_valid=0,
    )
    r_wb = await env.submit(env.request(base=wb_base, redirect=redirect_hit))
    assert r_wb.comb_output("io_ldout_toRob_valid") == 1
    assert r_wb.comb_output("io_lqWrite_valid") == 1
    assert r_wb.comb_output("io_ldout_toIntRf_valid") == 1
    assert r_wb.pipe_out_valid == 0

    # Isolated kill contexts: fastReplay-only request (cancel_T=0) vs
    # pipeOut-only request (shouldFastReplay=0), with miss/hit paired controls.
    fast_only_base = env.request(
        base=base,
        pipe_in={"unalignHead": 0, "shouldFastReplay": 1},
        unalign_tail_valid=0,
        fast_replay_ready=0,
    )
    r_fast_only_miss = await env.submit(
        env.request(base=fast_only_base, redirect=redirect_miss)
    )
    assert r_fast_only_miss.comb_output("io_fastReplay_valid") == 1
    assert r_fast_only_miss.fast_replay_accepted is False
    assert r_fast_only_miss.comb_output("io_lqWrite_valid") == 1
    assert r_fast_only_miss.comb_output("io_ldout_toRob_valid") == 1
    assert r_fast_only_miss.pipe_out_valid == 0
    r_fast_only_hit = await env.submit(
        env.request(base=fast_only_base, redirect=redirect_hit)
    )
    assert r_fast_only_hit.comb_output("io_fastReplay_valid") == 0
    assert r_fast_only_hit.comb_output("io_lqWrite_valid") == 1
    assert r_fast_only_hit.comb_output("io_ldout_toRob_valid") == 1
    assert r_fast_only_hit.comb_output("io_ldout_toIntRf_valid") == 1
    assert r_fast_only_hit.pipe_out_valid == 0

    pipeout_only_base = env.request(
        base=base,
        pipe_in={"unalignHead": 1, "shouldFastReplay": 0},
        unalign_tail_valid=1,
        fast_replay_ready=0,
    )
    r_po_only_miss = await env.submit(
        env.request(base=pipeout_only_base, redirect=redirect_miss)
    )
    assert r_po_only_miss.comb_output("io_fastReplay_valid") == 0
    assert r_po_only_miss.pipe_out_valid == 1
    assert r_po_only_miss.state == "completed"
    r_po_only_hit = await env.submit(
        env.request(base=pipeout_only_base, redirect=redirect_hit)
    )
    assert r_po_only_hit.comb_output("io_fastReplay_valid") == 0
    assert r_po_only_hit.pipe_out_valid == 0
    assert r_po_only_hit.state == "cancelled"

    r_idle = await env.submit(env.request())
    assert r_idle.state == "idle"
    assert r_idle.pipe_out_valid == 0
    await env.finish()


# ---------------------------------------------------------------------------
# G-CONCAT / R-CONCAT-001
# ---------------------------------------------------------------------------


def _concat_head():
    return {
        "valid": 1,
        "entrance": 0x05,
        "vaddr": 0x1234,
        "fullva": 0x1111,
        "mask": 0x00F0,
        "paddr": 0x0000,
        "gpaddr": 0x2222,
        "isForVSnonLeafPTE": 0,
        "tlbException_vaNeedExt": 0,
        "tlbException_isHyper": 0,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 0,
        "uop_exceptionVec_5": 1,
        "uop_exceptionVec_19": 0,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
        "cause_1": 1,
        "tlbId": 0x3,
        "tlbFull": 0,
        "mshrId": 0x5,
        "replayQueueIdx": 0x11,
        "handledByMSHR": 0,
    }


def _concat_tail(has_exception, cause_or_r):
    return {
        "valid": 1,
        "entrance": 0x22,
        "vaddr": 0x4567,
        "fullva": 0x8888,
        "mask": 0x0F00,
        "paddr": 0x0120,
        "gpaddr": 0x9999,
        "isForVSnonLeafPTE": 1,
        "tlbException_vaNeedExt": 1,
        "uop_exceptionVec_5": 0,
        "uop_exceptionVec_19": 1,
        "uop_trigger": 0x5,
        "hasException": has_exception,
        "causeOrR": cause_or_r,
        "cause_0": 1,
        "cause_6": 1,
        "shouldWakeup": 1,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
        "matchInvalid": 0,
        "shouldRarViolation": 0,
        "handledByMSHR": 1,
        "mshrId": 0xA,
        "tlbId": 0x7,
        "tlbFull": 1,
        "replayQueueIdx": 0x2A,
    }


@pytest.mark.scenario("S3-CONCAT-FIELDS")
async def test_api_concat_fields_four_combinations(env):
    """R-CONCAT-001 / C-CONCAT: hasException and causeOrR select tail independently."""
    await env.reset()
    for has_exception in (0, 1):
        for cause_or_r in (0, 1):
            tail = _concat_tail(has_exception, cause_or_r)
            tail.update(
                {
                    "uop_exceptionVec_23": 1,
                    "uop_exceptionVec_21": 1,
                    "uop_exceptionVec_15": 1,
                    "uop_exceptionVec_13": 1,
                    "uop_exceptionVec_7": 1,
                    "uop_exceptionVec_6": 1,
                    "uop_exceptionVec_4": 1,
                    "uop_exceptionVec_3": 1,
                }
            )
            request = env.request(pipe_in=_concat_head(), unalign_concat=tail)
            result = await env.submit(request)
            assert result.comb_output("io_ldout_toRob_valid") == 1
            assert result.comb_output("io_lqWrite_valid") == 1
            tail_exc = has_exception
            expected = {
                "io_ldout_toRob_bits_exceptionVec_5": 0 if tail_exc else 1,
                "io_ldout_toRob_bits_exceptionVec_19": 1 if tail_exc else 0,
                "io_ldout_toRob_bits_trigger": 0x5 if tail_exc else 0,
                "io_lqWrite_bits_fullva": 0x8888 if tail_exc else 0x1111,
                "io_lqWrite_bits_gpaddr": 0x9999 if tail_exc else 0x2222,
                "io_lqWrite_bits_isForVSnonLeafPTE": 1 if tail_exc else 0,
                "io_lqWrite_bits_vaddr": 0x4567,
                "io_lqWrite_bits_mask": 0x0F00,
                "io_lqWrite_bits_paddr": 0x0120,
                "io_lqWrite_bits_schedIndex": 0x2A,
                "io_lqWrite_bits_handledByMSHR": 1,
                "io_lqWrite_bits_rep_info_mshr_id": 0xA,
                "io_lqWrite_bits_rep_info_last_beat": 1,
                "io_lqWrite_bits_rep_info_need_rep": cause_or_r,
                "io_lqWrite_bits_rep_info_rep_from_unalign_head": cause_or_r,
                "io_lqWrite_bits_rep_info_cause_0": 1 if cause_or_r else 0,
                "io_lqWrite_bits_rep_info_cause_1": 0 if cause_or_r else 1,
                "io_lqWrite_bits_rep_info_cause_6": 0,
                "io_lqWrite_bits_rep_info_cause_7": 0,
                "io_lqWrite_bits_rep_info_cause_12": 0,
                "io_lqWrite_bits_rep_info_tlb_id": 0x7 if cause_or_r else 0x3,
                "io_lqWrite_bits_rep_info_tlb_full": 1 if cause_or_r else 0,
                "io_exceptionInfo_valid": 1,
                "io_exceptionInfo_bits_vaNeedExt": 1 if tail_exc else 0,
                "io_exceptionInfo_bits_isHyper": 0,
            }
            for bit in (23, 21, 15, 13, 7, 6, 4, 3):
                expected[f"io_ldout_toRob_bits_exceptionVec_{bit}"] = (
                    1 if tail_exc else 0
                )
            _assert_comb(result, expected)

    # concat_valid=0 control: tail exception/causeOrR values must not leak.
    tail_off = dict(_concat_tail(1, 1), valid=0)
    r_off = await env.submit(
        env.request(pipe_in=_concat_head(), unalign_concat=tail_off)
    )
    assert r_off.comb_output("io_ldout_toRob_valid") == 1
    assert r_off.comb_output("io_lqWrite_valid") == 1
    _assert_comb(
        r_off,
        {
            "io_ldout_toRob_bits_exceptionVec_5": 1,
            "io_ldout_toRob_bits_exceptionVec_19": 0,
            "io_ldout_toRob_bits_trigger": 0,
            "io_lqWrite_bits_fullva": 0x1111,
            "io_lqWrite_bits_gpaddr": 0x2222,
            "io_lqWrite_bits_isForVSnonLeafPTE": 0,
            "io_lqWrite_bits_vaddr": 0x1234,
            "io_lqWrite_bits_mask": 0x00F0,
            "io_lqWrite_bits_paddr": 0x0000,
            "io_lqWrite_bits_schedIndex": 0x11,
            "io_lqWrite_bits_handledByMSHR": 0,
            "io_lqWrite_bits_rep_info_mshr_id": 0x5,
            "io_lqWrite_bits_rep_info_last_beat": 0,
            "io_lqWrite_bits_rep_info_need_rep": 0,
            "io_lqWrite_bits_rep_info_rep_from_unalign_head": 0,
            "io_lqWrite_bits_rep_info_cause_0": 0,
            "io_lqWrite_bits_rep_info_cause_1": 1,
            "io_exceptionInfo_valid": 1,
            "io_exceptionInfo_bits_vaNeedExt": 0,
        },
    )
    await env.finish()


@pytest.mark.scenario("S3-CONCAT-PIPEOUT")
async def test_api_concat_pipeout_uses_head_only(env):
    """R-CONCAT-001 / C-CONCAT: registered pipeOut keeps head+s3 fields, never tail."""
    await env.reset()
    head = _concat_head()
    head["unalignHead"] = 1
    tail = _concat_tail(1, 1)
    request = env.request(pipe_in=head, unalign_concat=tail, unalign_tail_valid=1)
    result = await env.submit(request)
    assert result.pipe_out_valid == 1
    assert result.state == "completed"
    assert result.pipe_out_field("io_pipeOut_bits_entrance") == 0x05
    assert result.pipe_out_field("io_pipeOut_bits_vaddr") == 0x1234
    assert result.pipe_out_field("io_pipeOut_bits_fullva") == 0x1111
    assert result.pipe_out_field("io_pipeOut_bits_mask") == 0x00F0
    assert result.pipe_out_field("io_pipeOut_bits_paddr") == 0x0000
    assert result.pipe_out_field("io_pipeOut_bits_gpaddr") == 0x2222
    # Tail exception must not leak into head pipeOut fields.
    assert result.pipe_out_field("io_pipeOut_bits_uop_exceptionVec_5") == 1
    assert result.pipe_out_field("io_pipeOut_bits_uop_exceptionVec_19") == 0
    assert result.pipe_out_field("io_pipeOut_bits_uop_trigger") == 0
    assert result.pipe_out_field("io_pipeOut_bits_causeOrR") == 0
    assert result.pipe_out_field("io_pipeOut_bits_hasException") == 1
    assert result.pipe_out_field("io_pipeOut_bits_shouldWakeup") == 1

    # cancel_T=0 (tail_valid=0): bits still update from head; tail values never leak.
    head2 = dict(head)
    head2.update(
        {
            "entrance": 0x33,
            "vaddr": 0x7777,
            "fullva": 0x2222,
            "mask": 0x0F00,
            "paddr": 0x0100,
            "gpaddr": 0x3333,
            "uop_exceptionVec_5": 0,
            "uop_exceptionVec_19": 0,
            "uop_trigger": 0,
            "unalignHead": 0,
        }
    )
    tail2 = _concat_tail(1, 1)
    tail2.update(
        {
            "entrance": 0x44,
            "vaddr": 0x9999,
            "fullva": 0xA1A1,
            "mask": 0x00FF,
            "paddr": 0x0200,
            "gpaddr": 0xB2B2,
        }
    )
    r2 = await env.submit(
        env.request(pipe_in=head2, unalign_concat=tail2, unalign_tail_valid=0)
    )
    assert r2.pipe_out_valid == 0
    assert r2.edge_outputs["io_pipeOut_bits_entrance"] == 0x33
    assert r2.edge_outputs["io_pipeOut_bits_vaddr"] == 0x7777
    assert r2.edge_outputs["io_pipeOut_bits_fullva"] == 0x2222
    assert r2.edge_outputs["io_pipeOut_bits_mask"] == 0x0F00
    assert r2.edge_outputs["io_pipeOut_bits_paddr"] == 0x0100
    assert r2.edge_outputs["io_pipeOut_bits_gpaddr"] == 0x3333
    assert r2.edge_outputs["io_pipeOut_bits_uop_exceptionVec_5"] == 0
    assert r2.edge_outputs["io_pipeOut_bits_uop_exceptionVec_19"] == 0
    assert r2.edge_outputs["io_pipeOut_bits_uop_trigger"] == 0
    assert r2.edge_outputs["io_pipeOut_bits_causeOrR"] == 0
    assert r2.edge_outputs["io_pipeOut_bits_hasException"] == 0

    # kill=1 still updates pipeOut bits at the edge (cancel_T=1, pipeOutValid=0).
    head3 = dict(head)
    head3.update(
        {
            "entrance": 0x44,
            "vaddr": 0x8888,
            "fullva": 0x4444,
            "mask": 0x0F11,
            "paddr": 0x0120,
            "gpaddr": 0x5555,
            "unalignHead": 1,
        }
    )
    redirect_hit = {
        "valid": 1,
        "level": 1,
        "robIdx_flag": 1,
        "robIdx_value": 0x34,
        "robIdx_isFormer": 0,
    }
    r3 = await env.submit(
        env.request(
            pipe_in=head3,
            unalign_concat=tail2,
            unalign_tail_valid=1,
            redirect=redirect_hit,
        )
    )
    assert r3.pipe_out_valid == 0
    assert r3.edge_outputs["io_pipeOut_bits_entrance"] == 0x44
    assert r3.edge_outputs["io_pipeOut_bits_vaddr"] == 0x8888
    assert r3.edge_outputs["io_pipeOut_bits_fullva"] == 0x4444
    assert r3.edge_outputs["io_pipeOut_bits_mask"] == 0x0F11
    assert r3.edge_outputs["io_pipeOut_bits_paddr"] == 0x0120
    assert r3.edge_outputs["io_pipeOut_bits_gpaddr"] == 0x5555
    assert r3.edge_outputs["io_pipeOut_bits_uop_exceptionVec_5"] == 1
    assert r3.edge_outputs["io_pipeOut_bits_hasException"] == 1
    assert r3.edge_outputs["io_pipeOut_bits_writebackDependOnTail"] == 0

    # Idle control holds the previously registered head bits.
    idle = await env.submit(env.request())
    assert idle.pipe_out_valid == 0
    assert idle.edge_outputs["io_pipeOut_bits_entrance"] == 0x44
    assert idle.edge_outputs["io_pipeOut_bits_vaddr"] == 0x8888
    assert idle.edge_outputs["io_pipeOut_bits_fullva"] == 0x4444
    await env.finish()


# ---------------------------------------------------------------------------
# G-WB / R-WB-001
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-WB-ARM")
async def test_api_wb_arm_matrix(env):
    """R-WB-001 / C-WB: shouldWriteback x vecWen x cancel_T writeback arming."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    for should_wb in (0, 1):
        for vec_wen in (0, 1):
            for cancel_t in (0, 1):
                overrides = {
                    "pipe_in": {
                        "shouldWriteback": should_wb,
                        "uop_vecWen": vec_wen,
                    }
                }
                if cancel_t:
                    overrides["pipe_in"]["unalignHead"] = 1
                    overrides["unalign_tail_valid"] = 1
                request = env.request(base=base, **overrides)
                result = await env.submit(request)
                ldout = should_wb and not vec_wen and not cancel_t
                vldout = should_wb and vec_wen and not cancel_t
                assert result.comb_output("io_ldout_toRob_valid") == int(ldout)
                assert result.comb_output("io_vldout_toRob_valid") == int(vldout)
                assert result.comb_output("io_lqWrite_bits_updateAddrValid") == int(
                    ldout or vldout
                )
                assert not (ldout and vldout)
                # RF write valid is independent of shouldWriteback.
                assert result.comb_output("io_ldout_toIntRf_valid") == int(not cancel_t)
                assert result.pipe_out_valid == (1 if cancel_t else 0)

    # Concat-dependent arming: headAlwaysWriteback / writebackDependOnTail.
    concat_wb_cases = (
        # head_wb, concat_valid, head_always, depend_tail, vec_wen, expected_wb
        (0, 1, 1, 0, 0, 1),
        (0, 1, 0, 1, 0, 0),
        (1, 1, 0, 0, 0, 0),
        (1, 0, 0, 0, 0, 1),
        (0, 1, 1, 0, 1, 1),
    )
    for (
        head_wb,
        concat_valid,
        head_always,
        depend_tail,
        vec_wen,
        expected_wb,
    ) in concat_wb_cases:
        request = env.request(
            base=base,
            pipe_in={"shouldWriteback": head_wb, "uop_vecWen": vec_wen},
            unalign_concat={
                "valid": concat_valid,
                "headAlwaysWriteback": head_always,
                "writebackDependOnTail": depend_tail,
                "shouldWakeup": 1,
                "hasException": 0,
            },
        )
        result = await env.submit(request)
        assert result.comb_output("io_ldout_toRob_valid") == int(
            expected_wb and not vec_wen
        ), (head_wb, concat_valid, head_always, depend_tail, vec_wen)
        assert result.comb_output("io_vldout_toRob_valid") == int(
            expected_wb and vec_wen
        ), (head_wb, concat_valid, head_always, depend_tail, vec_wen)
        assert result.comb_output("io_lqWrite_bits_updateAddrValid") == expected_wb

    # dcache fault forces writeback and suppresses wakeup; eccReplay suppresses writeback.
    forced = await env.submit(
        env.request(
            base=base,
            pipe_in={"shouldWriteback": 0, "troubleMaker": 1, "shouldWakeup": 1},
            dcache={"Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert forced.comb_output("io_ldout_toRob_valid") == 1
    assert forced.comb_output("io_lqWrite_bits_updateAddrValid") == 1
    assert forced.comb_output("io_ldout_toIntRf_valid") == 0

    ecc = await env.submit(
        env.request(
            base=base,
            pipe_in={"shouldWriteback": 1, "troubleMaker": 1},
            dcache={"Replay": 1},
        )
    )
    assert ecc.comb_output("io_ldout_toRob_valid") == 0
    assert ecc.comb_output("io_vldout_toRob_valid") == 0
    assert ecc.comb_output("io_lqWrite_bits_updateAddrValid") == 0
    assert ecc.comb_output("io_lqWrite_valid") == 1
    assert ecc.comb_output("io_ldout_toIntRf_valid") == 0

    # concat.shouldWakeup=0 suppresses RF wakes while writeback stays armed.
    no_wake = await env.submit(
        env.request(
            base=base,
            pipe_in={"shouldWakeup": 1, "shouldWriteback": 1},
            unalign_concat={
                "valid": 1,
                "shouldWakeup": 0,
                "headAlwaysWriteback": 0,
                "writebackDependOnTail": 1,
            },
        )
    )
    assert no_wake.comb_output("io_ldout_toRob_valid") == 1
    assert no_wake.comb_output("io_ldout_toIntRf_valid") == 0
    assert no_wake.comb_output("io_ldout_toFpRf_valid") == 0
    assert no_wake.comb_output("io_vldout_toV0Rf_valid") == 0

    # Head s3Exception source drives pipeOut corrected fields.
    s3_exc = await env.submit(
        env.request(
            base=base,
            pipe_in={"unalignHead": 1, "uop_exceptionVec_5": 1},
            unalign_tail_valid=1,
        )
    )
    assert s3_exc.pipe_out_valid == 1
    assert s3_exc.pipe_out_field("io_pipeOut_bits_hasException") == 1
    assert s3_exc.pipe_out_field("io_pipeOut_bits_headAlwaysWriteback") == 1
    assert s3_exc.pipe_out_field("io_pipeOut_bits_writebackDependOnTail") == 0
    await env.finish()


@pytest.mark.scenario("S3-WB-DEBUGINFO")
async def test_api_wb_debuginfo_matrix(env):
    """R-WB-001 / C-WB: isMMIO/isNCIO from uncacheReplay x ncReplay x pmp_mmio."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    for uncache in (0, 1):
        for nc_replay in (0, 1):
            for pmp_mmio in (0, 1):
                request = env.request(
                    base=base,
                    pipe_in={
                        "uncacheReplay": uncache,
                        "ncReplay": nc_replay,
                        "pmp_mmio": pmp_mmio,
                        "uop_robIdx_value": 0x77,
                    },
                )
                result = await env.submit(request)
                assert result.comb_output("io_ldout_toRob_valid") == 1
                assert result.comb_output("io_vldout_toRob_valid") == 0
                assert result.comb_output("io_ldout_toRob_bits_debugInfo_isMMIO") == int(
                    uncache and not nc_replay
                )
                assert result.comb_output("io_ldout_toRob_bits_debugInfo_isNCIO") == int(
                    uncache and nc_replay and pmp_mmio
                )
                assert result.comb_output("io_ldout_toRob_bits_robIdx_value") == 0x77
                assert result.comb_output("io_lqWrite_bits_uop_robIdx_value") == 0x77

    # vecWen=1 selects vldout (debugInfo is exported only on ldout).
    vld = await env.submit(
        env.request(
            base=base,
            pipe_in={
                "uncacheReplay": 1,
                "ncReplay": 1,
                "pmp_mmio": 1,
                "uop_robIdx_value": 0x77,
                "uop_vecWen": 1,
            },
        )
    )
    assert vld.comb_output("io_ldout_toRob_valid") == 0
    assert vld.comb_output("io_vldout_toRob_valid") == 1
    assert vld.comb_output("io_vldout_toRob_bits_robIdx_value") == 0x77
    assert vld.comb_output("io_lqWrite_bits_uop_robIdx_value") == 0x77

    # No writeback armed: no pseudo writeback transaction even with MMIO fields set.
    inv = await env.submit(
        env.request(
            base=base,
            pipe_in={
                "shouldWriteback": 0,
                "uncacheReplay": 1,
                "ncReplay": 0,
                "pmp_mmio": 1,
            },
        )
    )
    assert inv.comb_output("io_ldout_toRob_valid") == 0
    assert inv.comb_output("io_vldout_toRob_valid") == 0
    assert inv.comb_output("io_ldout_toRob_bits_debugInfo_isMMIO") == 1

    # Head and tail carry different exceptionVec/trigger values; merged values win.
    tail = {
        "valid": 1,
        "hasException": 1,
        "causeOrR": 0,
        "shouldWakeup": 1,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
        "uop_exceptionVec_5": 1,
        "uop_exceptionVec_19": 0,
        "uop_trigger": 0x5,
    }
    merged = await env.submit(
        env.request(
            base=base,
            pipe_in={
                "uop_robIdx_value": 0x77,
                "uop_exceptionVec_5": 0,
                "uop_exceptionVec_19": 1,
                "uop_trigger": 0,
            },
            unalign_concat=tail,
        )
    )
    assert merged.comb_output("io_ldout_toRob_valid") == 1
    assert merged.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 1
    assert merged.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0
    assert merged.comb_output("io_ldout_toRob_bits_trigger") == 0x5
    assert merged.comb_output("io_ldout_toRob_bits_robIdx_value") == 0x77
    await env.finish()


# ---------------------------------------------------------------------------
# G-RFW / R-RFW-001
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-RFW-ENABLE")
async def test_api_rfw_enable_matrix(env):
    """R-RFW-001 / C-RFW: four RF write enables independent of shouldWriteback."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    combos = (
        (1, 0, 0, 0),
        (0, 1, 0, 0),
        (0, 0, 1, 0),
        (0, 0, 0, 1),
        (1, 1, 1, 1),
    )
    for rf, fp, v0, vec in combos:
        request = env.request(
            base=base,
            pipe_in={
                "shouldWriteback": 0,
                "shouldWakeup": 1,
                "uop_rfWen": rf,
                "uop_fpWen": fp,
                "uop_v0Wen": v0,
                "uop_vecWen": vec,
            },
        )
        result = await env.submit(request)
        assert result.comb_output("io_ldout_toRob_valid") == 0
        assert result.comb_output("io_ldout_toIntRf_valid") == rf
        assert result.comb_output("io_ldout_toFpRf_valid") == fp
        assert result.comb_output("io_vldout_toVecRf_valid") == vec
        assert result.comb_output("io_vldS3WakeUp_wen") == vec
        assert result.comb_output("io_vldout_toV0Rf_valid") == v0
    # shouldWakeup=0 and cancel_T=1 both suppress all RF writes.
    for overrides in (
        {"pipe_in": {"shouldWakeup": 0}},
        {"pipe_in": {"unalignHead": 1}, "unalign_tail_valid": 1},
    ):
        request = env.request(base=base, **overrides)
        result = await env.submit(request)
        for name in (
            "io_ldout_toIntRf_valid",
            "io_ldout_toFpRf_valid",
            "io_vldout_toVecRf_valid",
            "io_vldout_toV0Rf_valid",
            "io_vldS3WakeUp_wen",
        ):
            assert result.comb_output(name) == 0, name

    # concat.shouldWakeup merge, dcacheFault and eccReplay all suppress RF writes.
    suppress_cases = (
        {
            "pipe_in": {"shouldWakeup": 1},
            "unalign_concat": {"valid": 1, "shouldWakeup": 0},
        },
        {
            "pipe_in": {"troubleMaker": 1, "shouldWakeup": 1},
            "dcache": {"Denied": 1},
            "csr_ctrl": {"cacheErrorEnable": 1},
        },
        {
            "pipe_in": {"troubleMaker": 1, "shouldWakeup": 1},
            "dcache": {"Replay": 1},
        },
    )
    for overrides in suppress_cases:
        request = env.request(base=base, **overrides)
        result = await env.submit(request)
        for name in (
            "io_ldout_toIntRf_valid",
            "io_ldout_toFpRf_valid",
            "io_vldout_toVecRf_valid",
            "io_vldout_toV0Rf_valid",
            "io_vldS3WakeUp_wen",
        ):
            assert result.comb_output(name) == 0, (overrides, name)
    await env.finish()


@pytest.mark.scenario("S3-RFW-PDEST")
async def test_api_rfw_pdest_width_and_wakeup_truncation(env):
    """R-RFW-001 / C-RFW: 8-bit pdest pass-through vs 7-bit vldS3WakeUp_pdest."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    for pdest in (0x00, 0x7F, 0x80, 0xA5):
        request = env.request(
            base=base,
            pipe_in={
                "uop_pdest": pdest,
                "uop_rfWen": 1,
                "uop_fpWen": 1,
                "uop_v0Wen": 1,
                "uop_vecWen": 1,
            },
        )
        result = await env.submit(request)
        assert result.comb_output("io_ldout_toIntRf_bits_pdest") == pdest
        assert result.comb_output("io_ldout_toFpRf_bits_pdest") == pdest
        assert result.comb_output("io_vldout_pdest") == pdest
        assert result.comb_output("io_vldS3WakeUp_pdest") == (pdest & 0x7F)
        assert result.comb_output("io_lqWrite_bits_uop_pdest") == pdest

    # Accepted fastReplay also carries the same 8-bit head pdest.
    replay = env.request(
        base=base,
        pipe_in={"uop_pdest": 0x80, "shouldFastReplay": 1},
        fast_replay_ready=1,
    )
    r = await env.submit(replay)
    assert r.comb_output("io_fastReplay_valid") == 1
    assert r.comb_output("io_fastReplay_bits_uop_pdest") == 0x80
    assert r.comb_output("io_lqWrite_valid") == 0
    await env.finish()


# ---------------------------------------------------------------------------
# G-LQ / G-REPLAY / R-LQ-001, R-LQ-002, R-REPLAY-001
# ---------------------------------------------------------------------------


def _replay_base(env, **overrides):
    base = env.minimal_legal_request("writeback")
    pipe = {"shouldFastReplay": 1}
    pipe.update(overrides.pop("pipe_in", {}))
    return env.request(base=base, pipe_in=pipe, **overrides)


@pytest.mark.scenario("S3-LQ-VALID")
async def test_api_lq_valid_accept_backpressure_and_gates(env):
    """R-LQ-001 / C-LQ-1: accepted fastReplay skips LQ; other conditions write LQ."""
    await env.reset()
    # (label, overrides, fast_replay_valid, lq_write_valid)
    cases = (
        ("accepted", {"fast_replay_ready": 1}, 1, 0),
        ("backpressured", {"fast_replay_ready": 0}, 1, 1),
        (
            "no_grant",
            {
                "pipe_in": {"rrBankConflictFastReplay": 1, "rrBankConflictFastReplayGrant": 0},
                "fast_replay_ready": 1,
            },
            0,
            1,
        ),
        (
            "marker_and_grant",
            {
                "pipe_in": {"rrBankConflictFastReplay": 1, "rrBankConflictFastReplayGrant": 1},
                "fast_replay_ready": 1,
            },
            1,
            0,
        ),
        (
            "no_should_fast_replay",
            {"pipe_in": {"shouldFastReplay": 0}, "fast_replay_ready": 1},
            0,
            1,
        ),
        (
            "cancel_t",
            {
                "pipe_in": {"unalignHead": 1},
                "unalign_tail_valid": 1,
                "fast_replay_ready": 1,
            },
            1,
            0,
        ),
        (
            "head_exception",
            {"pipe_in": {"uop_exceptionVec_5": 1}, "fast_replay_ready": 1},
            0,
            1,
        ),
        (
            "concat_exception",
            {
                "unalign_concat": {"valid": 1, "hasException": 1, "shouldWakeup": 1},
                "fast_replay_ready": 1,
            },
            0,
            1,
        ),
        (
            "ecc_replay",
            {"dcache": {"Replay": 1}, "pipe_in": {"troubleMaker": 1}, "fast_replay_ready": 1},
            0,
            1,
        ),
    )
    for label, overrides, expected_fr, expected_lq in cases:
        request = _replay_base(env, **overrides)
        result = await env.submit(request)
        assert result.comb_output("io_fastReplay_valid") == expected_fr, label
        assert result.comb_output("io_lqWrite_valid") == expected_lq, label
        assert result.comb_output("io_lqWrite_bits_updateAddrValid") == int(
            result.comb_output("io_ldout_toRob_valid")
            or result.comb_output("io_vldout_toRob_valid")
        ), label
    # pipeIn_valid=0 produces neither fastReplay nor LQ write.
    idle = env.request(base=env.minimal_legal_request("writeback"), pipe_in={"valid": 0})
    r_idle = await env.submit(idle)
    assert r_idle.comb_output("io_fastReplay_valid") == 0
    assert r_idle.comb_output("io_lqWrite_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-REPLAY-ACCEPT")
async def test_api_replay_accept_and_suppression(env):
    """R-REPLAY-001 / C-REPLAY: valid/ready acceptance, grant and kill/exception/ecc gating."""
    await env.reset()
    redirect_hit = {
        "valid": 1,
        "level": 1,
        "robIdx_flag": 1,
        "robIdx_value": 0x34,
        "robIdx_isFormer": 0,
    }
    accepted = await env.submit(_replay_base(env, fast_replay_ready=1))
    assert accepted.comb_output("io_fastReplay_valid") == 1
    assert accepted.fast_replay_accepted is True
    assert accepted.comb_output("io_lqWrite_valid") == 0

    backpressured = await env.submit(_replay_base(env, fast_replay_ready=0))
    assert backpressured.comb_output("io_fastReplay_valid") == 1
    assert backpressured.fast_replay_accepted is False
    assert backpressured.comb_output("io_lqWrite_valid") == 1

    no_grant = await env.submit(
        _replay_base(
            env,
            fast_replay_ready=1,
            pipe_in={"rrBankConflictFastReplay": 1, "rrBankConflictFastReplayGrant": 0},
        )
    )
    assert no_grant.comb_output("io_fastReplay_valid") == 0
    assert no_grant.comb_output("io_lqWrite_valid") == 1

    killed = await env.submit(
        _replay_base(env, fast_replay_ready=1, redirect=redirect_hit)
    )
    assert killed.comb_output("io_fastReplay_valid") == 0

    concat_exc = await env.submit(
        _replay_base(
            env,
            fast_replay_ready=1,
            unalign_concat={"valid": 1, "hasException": 1, "shouldWakeup": 1},
        )
    )
    assert concat_exc.comb_output("io_fastReplay_valid") == 0

    ecc = await env.submit(
        _replay_base(
            env,
            fast_replay_ready=1,
            dcache={"Replay": 1},
            pipe_in={"troubleMaker": 1},
        )
    )
    assert ecc.comb_output("io_fastReplay_valid") == 0

    s3_exc = await env.submit(
        _replay_base(env, fast_replay_ready=1, pipe_in={"uop_exceptionVec_5": 1})
    )
    assert s3_exc.comb_output("io_fastReplay_valid") == 0
    assert s3_exc.comb_output("io_lqWrite_valid") == 1

    no_intent = await env.submit(
        _replay_base(env, fast_replay_ready=1, pipe_in={"shouldFastReplay": 0})
    )
    assert no_intent.comb_output("io_fastReplay_valid") == 0
    assert no_intent.comb_output("io_lqWrite_valid") == 1

    idle = await env.submit(
        _replay_base(env, fast_replay_ready=0, pipe_in={"valid": 0})
    )
    assert idle.state == "idle"
    assert idle.comb_output("io_fastReplay_valid") == 0
    assert idle.comb_output("io_lqWrite_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-REPLAY-PAYLOAD")
async def test_api_replay_payload_from_head_only(env):
    """R-REPLAY-001 / C-REPLAY: exported fastReplay subset passes head fields only."""
    await env.reset()
    head = {
        "valid": 1,
        "entrance": 0x11,
        "accessType_instrType": 0b101,
        "accessType_pftType": 0b10,
        "accessType_pftCoh": 1,
        "uop_isRVC": 1,
        "uop_ftqPtr_flag": 1,
        "uop_ftqPtr_value": 0x2A,
        "uop_ftqOffset": 0x15,
        "uop_fuOpType": 0x123,
        "uop_rfWen": 1,
        "uop_fpWen": 1,
        "uop_vecWen": 0,
        "uop_v0Wen": 1,
        "uop_pdest": 0x80,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 1,
        "uop_storeSetHit": 1,
        "uop_waitSqIdx_first_flag": 1,
        "uop_waitSqIdx_second_flag": 0,
        "uop_waitSqIdx_value": 0x11,
        "uop_loadWaitBit": 1,
        "uop_loadWaitStrict": 1,
        "uop_lqIdx_flag": 1,
        "uop_lqIdx_value": 0x55,
        "uop_sqIdx_first_flag": 1,
        "uop_sqIdx_second_flag": 1,
        "uop_sqIdx_value": 0x22,
        "vaddr": 0x1234,
        "fullva": 0x5678,
        "size": 0b101,
        "mask": 0x00F0,
        "paddr": 0x0120,
        "mshrId": 0xA,
        "replayQueueIdx": 0x2A,
        "uncacheReplay": 0,
        "ncReplay": 0,
        "shouldFastReplay": 1,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
    }
    tail = {
        "valid": 1,
        "entrance": 0x22,
        "vaddr": 0x4567,
        "fullva": 0x8888,
        "mask": 0x0F00,
        "paddr": 0x0100,
        "mshrId": 0x5,
        "replayQueueIdx": 0x11,
        "shouldWakeup": 1,
        "hasException": 0,
        "causeOrR": 0,
    }
    request = env.request(
        pipe_in=head, unalign_concat=tail, fast_replay_ready=1
    )
    result = await env.submit(request)
    assert result.comb_output("io_fastReplay_valid") == 1
    assert result.fast_replay_accepted is True
    assert result.comb_output("io_lqWrite_valid") == 0
    expected = {
        "io_fastReplay_bits_entrance": 0x11,
        "io_fastReplay_bits_accessType_instrType": 0b101,
        "io_fastReplay_bits_accessType_pftType": 0b10,
        "io_fastReplay_bits_accessType_pftCoh": 1,
        "io_fastReplay_bits_uop_exceptionVec_23": 0,
        "io_fastReplay_bits_uop_exceptionVec_19": 0,
        "io_fastReplay_bits_uop_exceptionVec_15": 0,
        "io_fastReplay_bits_uop_exceptionVec_7": 0,
        "io_fastReplay_bits_uop_exceptionVec_6": 0,
        "io_fastReplay_bits_uop_isRVC": 1,
        "io_fastReplay_bits_uop_ftqPtr_flag": 1,
        "io_fastReplay_bits_uop_ftqPtr_value": 0x2A,
        "io_fastReplay_bits_uop_ftqOffset": 0x15,
        "io_fastReplay_bits_uop_fuOpType": 0x123,
        "io_fastReplay_bits_uop_rfWen": 1,
        "io_fastReplay_bits_uop_fpWen": 1,
        "io_fastReplay_bits_uop_vecWen": 0,
        "io_fastReplay_bits_uop_v0Wen": 1,
        "io_fastReplay_bits_uop_pdest": 0x80,
        "io_fastReplay_bits_uop_robIdx_flag": 1,
        "io_fastReplay_bits_uop_robIdx_value": 0x34,
        "io_fastReplay_bits_uop_robIdx_isFormer": 1,
        "io_fastReplay_bits_uop_storeSetHit": 1,
        "io_fastReplay_bits_uop_waitSqIdx_first_flag": 1,
        "io_fastReplay_bits_uop_waitSqIdx_second_flag": 0,
        "io_fastReplay_bits_uop_waitSqIdx_value": 0x11,
        "io_fastReplay_bits_uop_loadWaitBit": 1,
        "io_fastReplay_bits_uop_loadWaitStrict": 1,
        "io_fastReplay_bits_uop_lqIdx_flag": 1,
        "io_fastReplay_bits_uop_lqIdx_value": 0x55,
        "io_fastReplay_bits_uop_sqIdx_first_flag": 1,
        "io_fastReplay_bits_uop_sqIdx_second_flag": 1,
        "io_fastReplay_bits_uop_sqIdx_value": 0x22,
        "io_fastReplay_bits_vaddr": 0x1234,
        "io_fastReplay_bits_fullva": 0x5678,
        "io_fastReplay_bits_size": 0b101,
        "io_fastReplay_bits_mask": 0x00F0,
        "io_fastReplay_bits_paddr": 0x0120,
        "io_fastReplay_bits_mshrId": 0xA,
        "io_fastReplay_bits_replayQueueIdx": 0x2A,
        "io_fastReplay_bits_uncacheReplay": 0,
        "io_fastReplay_bits_ncReplay": 0,
    }
    _assert_comb(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-LQ-ADDR-SELECT")
async def test_api_lq_addr_select_and_head_only_fields(env):
    """R-LQ-001 / C-LQ-1: vaddr/mask/paddr from concat; isHyper always head; mshr/sched select."""
    await env.reset()
    head = {
        "valid": 1,
        "entrance": 0x05,
        "vaddr": 0x1234,
        "mask": 0x00F0,
        "paddr": 0x0020,
        "fullva": 0x1111,
        "gpaddr": 0x2222,
        "isForVSnonLeafPTE": 0,
        "tlbException_isHyper": 1,
        "tlbException_vaNeedExt": 0,
        "nc": 0,
        "mmio": 1,
        "pmp_mmio": 1,
        "accessType_instrType": 0b010,
        "size": 0b011,
        "uncacheReplay": 1,
        "ncReplay": 1,
        "handledByMSHR": 0,
        "mshrId": 0x5,
        "replayQueueIdx": 0x11,
        "tlbId": 0x3,
        "tlbFull": 0,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 0,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
    }
    for concat_valid in (0, 1):
        for has_exception in (0, 1):
            for cause_6 in (0, 1):
                tail = {
                    "valid": concat_valid,
                    "entrance": 0x0A,
                    "vaddr": 0x4567,
                    "mask": 0x0F00,
                    "paddr": 0x0100,
                    "fullva": 0x8888,
                    "gpaddr": 0x9999,
                    "isForVSnonLeafPTE": 1,
                    "hasException": has_exception,
                    "causeOrR": 0,
                    "cause_6": cause_6,
                    "shouldWakeup": 1,
                    "headAlwaysWriteback": 0,
                    "writebackDependOnTail": 1,
                    "handledByMSHR": 1,
                    "mshrId": 0xA,
                    "replayQueueIdx": 0x2A,
                    "tlbId": 0x7,
                    "tlbFull": 1,
                }
                request = env.request(pipe_in=head, unalign_concat=tail)
                result = await env.submit(request)
                assert result.comb_output("io_lqWrite_valid") == 1
                tail_exc = bool(concat_valid and has_exception)
                tail_addr = bool(concat_valid)
                mshr_tail = bool(concat_valid and cause_6)
                expected = {
                    "io_lqWrite_bits_vaddr": 0x4567 if tail_addr else 0x1234,
                    "io_lqWrite_bits_mask": 0x0F00 if tail_addr else 0x00F0,
                    "io_lqWrite_bits_paddr": 0x0100 if tail_addr else 0x0020,
                    "io_lqWrite_bits_fullva": 0x8888 if tail_exc else 0x1111,
                    "io_lqWrite_bits_gpaddr": 0x9999 if tail_exc else 0x2222,
                    "io_lqWrite_bits_isForVSnonLeafPTE": 1 if tail_exc else 0,
                    "io_lqWrite_bits_isHyper": 1,
                    "io_lqWrite_bits_isvec": 1,
                    "io_lqWrite_bits_alignedType": 0b011,
                    "io_lqWrite_bits_memBackTypeMM": 0,
                    "io_lqWrite_bits_nc": 1,
                    "io_lqWrite_bits_mmio": 1,
                    "io_lqWrite_bits_isLoadReplay": 1 if concat_valid else 0,
                    "io_lqWrite_bits_schedIndex": 0x2A if concat_valid else 0x11,
                    "io_lqWrite_bits_handledByMSHR": 1 if mshr_tail else 0,
                    "io_lqWrite_bits_rep_info_mshr_id": 0xA if mshr_tail else 0x5,
                    "io_lqWrite_bits_rep_info_tlb_id": 0x3,
                    "io_lqWrite_bits_rep_info_tlb_full": 0,
                    "io_lqWrite_bits_rep_info_last_beat": 0 if concat_valid else 1,
                    "io_lqWrite_bits_rep_info_need_rep": 0,
                    "io_lqWrite_bits_rep_info_rep_from_unalign_head": 0,
                }
                _assert_comb(result, expected)

    # OBS-13: concat input exports no tlbException_isHyper; E=1 still uses head.
    assert "io_unalignConcat_bits_tlbException_isHyper" not in env.bundle.spec_by_name
    head_hyper0 = dict(head, tlbException_isHyper=0)
    tail_exc = {
        "valid": 1,
        "entrance": 0x0A,
        "vaddr": 0x4567,
        "mask": 0x0F00,
        "paddr": 0x0100,
        "fullva": 0x8888,
        "gpaddr": 0x9999,
        "isForVSnonLeafPTE": 1,
        "hasException": 1,
        "causeOrR": 0,
        "cause_6": 0,
        "shouldWakeup": 1,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
        "handledByMSHR": 0,
        "mshrId": 0xA,
        "replayQueueIdx": 0x2A,
        "tlbId": 0x7,
        "tlbFull": 1,
    }
    r_h0 = await env.submit(env.request(pipe_in=head_hyper0, unalign_concat=tail_exc))
    assert r_h0.comb_output("io_lqWrite_valid") == 1
    assert r_h0.comb_output("io_lqWrite_bits_isHyper") == 0
    assert r_h0.comb_output("io_lqWrite_bits_fullva") == 0x8888
    assert r_h0.comb_output("io_lqWrite_bits_isForVSnonLeafPTE") == 1
    assert r_h0.comb_output("io_lqWrite_bits_schedIndex") == 0x2A
    await env.finish()


@pytest.mark.scenario("S3-LQ-UOP-HEAD")
async def test_api_lq_uop_fields_from_head_and_update_addr_valid(env):
    """R-LQ-001 / C-LQ-1: LQ uop fields come from head; invalid/cancel cycles do not write LQ."""
    await env.reset()
    uop = {
        "uop_isRVC": 1,
        "uop_ftqPtr_flag": 1,
        "uop_ftqPtr_value": 0x2A,
        "uop_ftqOffset": 0x15,
        "uop_fuOpType": 0x123,
        "uop_rfWen": 1,
        "uop_fpWen": 1,
        "uop_vecWen": 0,
        "uop_v0Wen": 1,
        "uop_pdest": 0xA5,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 1,
        "uop_storeSetHit": 1,
        "uop_waitSqIdx_first_flag": 1,
        "uop_waitSqIdx_second_flag": 0,
        "uop_waitSqIdx_value": 0x11,
        "uop_loadWaitBit": 1,
        "uop_loadWaitStrict": 1,
        "uop_lqIdx_flag": 1,
        "uop_lqIdx_value": 0x55,
        "uop_sqIdx_first_flag": 1,
        "uop_sqIdx_second_flag": 1,
        "uop_sqIdx_value": 0x22,
    }
    head = {
        "valid": 1,
        "entrance": 0x05,
        "vaddr": 0x1234,
        "tlbException_isHyper": 1,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
    }
    head.update(uop)
    tail = {
        "valid": 1,
        "entrance": 0x22,
        "vaddr": 0x4567,
        "hasException": 0,
        "causeOrR": 0,
        "shouldWakeup": 1,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
    }
    result = await env.submit(env.request(pipe_in=head, unalign_concat=tail))
    assert result.comb_output("io_lqWrite_valid") == 1
    assert result.comb_output("io_lqWrite_bits_updateAddrValid") == 1
    assert result.comb_output("io_lqWrite_bits_isHyper") == 1
    expected = {
        "io_lqWrite_bits_uop_isRVC": 1,
        "io_lqWrite_bits_uop_ftqPtr_flag": 1,
        "io_lqWrite_bits_uop_ftqPtr_value": 0x2A,
        "io_lqWrite_bits_uop_ftqOffset": 0x15,
        "io_lqWrite_bits_uop_fuOpType": 0x123,
        "io_lqWrite_bits_uop_rfWen": 1,
        "io_lqWrite_bits_uop_fpWen": 1,
        "io_lqWrite_bits_uop_vecWen": 0,
        "io_lqWrite_bits_uop_v0Wen": 1,
        "io_lqWrite_bits_uop_pdest": 0xA5,
        "io_lqWrite_bits_uop_robIdx_flag": 1,
        "io_lqWrite_bits_uop_robIdx_value": 0x34,
        "io_lqWrite_bits_uop_robIdx_isFormer": 1,
        "io_lqWrite_bits_uop_storeSetHit": 1,
        "io_lqWrite_bits_uop_waitSqIdx_first_flag": 1,
        "io_lqWrite_bits_uop_waitSqIdx_second_flag": 0,
        "io_lqWrite_bits_uop_waitSqIdx_value": 0x11,
        "io_lqWrite_bits_uop_loadWaitBit": 1,
        "io_lqWrite_bits_uop_loadWaitStrict": 1,
        "io_lqWrite_bits_uop_lqIdx_flag": 1,
        "io_lqWrite_bits_uop_lqIdx_value": 0x55,
        "io_lqWrite_bits_uop_sqIdx_first_flag": 1,
        "io_lqWrite_bits_uop_sqIdx_second_flag": 1,
        "io_lqWrite_bits_uop_sqIdx_value": 0x22,
    }
    _assert_comb(result, expected)

    # shouldWriteback=0 keeps LQ write but clears updateAddrValid.
    no_wb = env.request(
        pipe_in={**head, "shouldWriteback": 0}, unalign_concat=tail
    )
    r_nwb = await env.submit(no_wb)
    assert r_nwb.comb_output("io_lqWrite_valid") == 1
    assert r_nwb.comb_output("io_lqWrite_bits_updateAddrValid") == 0
    assert r_nwb.comb_output("io_ldout_toRob_valid") == 0

    # cancel_T=1 invalidates the LQ write entirely.
    cancel_req = env.request(
        pipe_in={**head, "unalignHead": 1},
        unalign_concat=tail,
        unalign_tail_valid=1,
    )
    r_cancel = await env.submit(cancel_req)
    assert r_cancel.comb_output("io_lqWrite_valid") == 0
    assert r_cancel.comb_output("io_lqWrite_bits_updateAddrValid") == 0
    await env.finish()


@pytest.mark.scenario("S3-LQ-CAUSE-PRIORITY")
async def test_api_lq_cause_priority_and_ecc_injection(env):
    """R-LQ-002 / C-LQ-2: one-hot cause priority, useS4HeadReplay, bit7/12 constant 0."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    # (head causes, concat, expected_winner_bit, expected_need_rep, expected_rep_from)
    cases = (
        ({"cause_0": 1, "cause_5": 1}, None, 0, 0, 0),
        ({"cause_4": 1, "cause_11": 1}, None, 4, 0, 0),
        ({"cause_6": 1, "cause_8": 1}, None, 6, 0, 0),
        ({"cause_11": 1}, None, 11, 0, 0),
        ({}, None, None, 0, 0),
        (
            {"cause_0": 1},
            {"valid": 1, "causeOrR": 1, "cause_2": 1, "shouldWakeup": 1},
            2,
            1,
            1,
        ),
        (
            {"cause_0": 1},
            {"valid": 1, "causeOrR": 1, "cause_5": 1, "shouldWakeup": 1},
            5,
            1,
            1,
        ),
        (
            {"cause_0": 1},
            {"valid": 1, "causeOrR": 1, "cause_6": 1, "shouldWakeup": 1},
            6,
            1,
            1,
        ),
        (
            {"cause_2": 1},
            {"valid": 1, "causeOrR": 0, "cause_5": 1, "shouldWakeup": 1},
            2,
            0,
            0,
        ),
        (
            {"cause_0": 1},
            {"valid": 0, "causeOrR": 1, "cause_3": 1, "shouldWakeup": 1},
            0,
            0,
            0,
        ),
    )
    for head_causes, concat, winner, need_rep, rep_from in cases:
        overrides = {"pipe_in": dict(head_causes)}
        if concat is not None:
            overrides["unalign_concat"] = concat
        result = await env.submit(env.request(base=base, **overrides))
        assert result.comb_output("io_lqWrite_valid") == 1
        for bit in range(13):
            expected = 1 if bit == winner else 0
            assert result.comb_output(f"io_lqWrite_bits_rep_info_cause_{bit}") == expected, (
                head_causes,
                concat,
                bit,
            )
        assert result.comb_output("io_lqWrite_bits_rep_info_need_rep") == need_rep
        assert result.comb_output("io_lqWrite_bits_rep_info_rep_from_unalign_head") == rep_from

    # Every legal single cause bit selects its own one-hot output bit.
    for bit in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        result = await env.submit(env.request(base=base, pipe_in={f"cause_{bit}": 1}))
        assert result.comb_output("io_lqWrite_valid") == 1
        for out_bit in range(13):
            assert result.comb_output(
                f"io_lqWrite_bits_rep_info_cause_{out_bit}"
            ) == (1 if out_bit == bit else 0), (bit, out_bit)
        assert result.comb_output("io_lqWrite_bits_rep_info_need_rep") == 0
        assert result.comb_output("io_lqWrite_bits_rep_info_rep_from_unalign_head") == 0

    # Priority chain 0>1>2>3>4>5>6>8>9>10>11 for adjacent conflicts.
    priority_pairs = (
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 4),
        (4, 5),
        (5, 6),
        (6, 8),
        (8, 9),
        (9, 10),
        (10, 11),
    )
    for winner, loser in priority_pairs:
        result = await env.submit(
            env.request(base=base, pipe_in={f"cause_{winner}": 1, f"cause_{loser}": 1})
        )
        assert result.comb_output("io_lqWrite_valid") == 1
        assert result.comb_output(
            f"io_lqWrite_bits_rep_info_cause_{winner}"
        ) == 1, (winner, loser)
        assert result.comb_output(
            f"io_lqWrite_bits_rep_info_cause_{loser}"
        ) == 0, (winner, loser)

    # eccReplay injects head cause_5 and causeOrR into rep_info.
    ecc = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1},
            dcache={"Replay": 1},
        )
    )
    assert ecc.comb_output("io_lqWrite_valid") == 1
    assert ecc.comb_output("io_lqWrite_bits_rep_info_cause_5") == 1
    assert ecc.comb_output("io_lqWrite_bits_rep_info_need_rep") == 1
    assert ecc.comb_output("io_lqWrite_bits_rep_info_rep_from_unalign_head") == 0
    await env.finish()


@pytest.mark.scenario("S3-LQ-REPINFO")
async def test_api_lq_repinfo_selection(env):
    """R-LQ-002 / C-LQ-2: need_rep/last_beat/mshr/tlb/sched selection conditions."""
    await env.reset()
    head = {
        "valid": 1,
        "entrance": 0x05,
        "vaddr": 0x1234,
        "paddr": 0x0020,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 0,
        "mshrId": 0x5,
        "replayQueueIdx": 0x11,
        "tlbId": 0x3,
        "tlbFull": 0,
        "handledByMSHR": 0,
        "dataInvalidSqIdx_first_flag": 1,
        "dataInvalidSqIdx_second_flag": 0,
        "dataInvalidSqIdx_value": 0x15,
        "addrInvalidSqIdx_first_flag": 0,
        "addrInvalidSqIdx_second_flag": 1,
        "addrInvalidSqIdx_value": 0x2A,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
    }
    cases = (
        (0, 0, 0),
        (1, 1, 0),
        (1, 0, 1),
        (1, 1, 1),
    )
    for concat_valid, cause_or_r, cause_6 in cases:
        tail = {
            "valid": concat_valid,
            "entrance": 0x22,
            "paddr": 0x0100,
            "causeOrR": cause_or_r,
            "cause_6": cause_6,
            "shouldWakeup": 1,
            "hasException": 0,
            "headAlwaysWriteback": 0,
            "writebackDependOnTail": 1,
            "mshrId": 0xA,
            "replayQueueIdx": 0x2A,
            "tlbId": 0x7,
            "tlbFull": 1,
            "handledByMSHR": 1,
        }
        result = await env.submit(env.request(pipe_in=head, unalign_concat=tail))
        assert result.comb_output("io_lqWrite_valid") == 1
        use_s4 = bool(concat_valid and cause_or_r)
        mshr_tail = bool(concat_valid and cause_6)
        expected = {
            "io_lqWrite_bits_rep_info_need_rep": 1 if use_s4 else 0,
            "io_lqWrite_bits_rep_info_last_beat": 0 if concat_valid else 1,
            "io_lqWrite_bits_rep_info_mshr_id": 0xA if mshr_tail else 0x5,
            "io_lqWrite_bits_rep_info_tlb_id": 0x7 if use_s4 else 0x3,
            "io_lqWrite_bits_rep_info_tlb_full": 1 if use_s4 else 0,
            "io_lqWrite_bits_rep_info_rep_from_unalign_head": 1 if use_s4 else 0,
            "io_lqWrite_bits_handledByMSHR": 1 if mshr_tail else 0,
            "io_lqWrite_bits_schedIndex": 0x2A if concat_valid else 0x11,
            "io_lqWrite_bits_rep_info_data_inv_sq_idx_first_flag": 1,
            "io_lqWrite_bits_rep_info_data_inv_sq_idx_second_flag": 0,
            "io_lqWrite_bits_rep_info_data_inv_sq_idx_value": 0x15,
            "io_lqWrite_bits_rep_info_addr_inv_sq_idx_first_flag": 0,
            "io_lqWrite_bits_rep_info_addr_inv_sq_idx_second_flag": 1,
            "io_lqWrite_bits_rep_info_addr_inv_sq_idx_value": 0x2A,
        }
        _assert_comb(result, expected)

    # eccReplay injection with concat absent still drives rep_info/head fields.
    ecc_head = dict(head)
    ecc_head["troubleMaker"] = 1
    r_ecc = await env.submit(env.request(pipe_in=ecc_head, dcache={"Replay": 1}))
    assert r_ecc.comb_output("io_lqWrite_valid") == 1
    assert r_ecc.comb_output("io_lqWrite_bits_rep_info_cause_5") == 1
    assert r_ecc.comb_output("io_lqWrite_bits_rep_info_need_rep") == 1
    assert r_ecc.comb_output("io_lqWrite_bits_rep_info_last_beat") == 1
    assert r_ecc.comb_output("io_lqWrite_bits_rep_info_mshr_id") == 0x5
    assert r_ecc.comb_output("io_lqWrite_bits_rep_info_rep_from_unalign_head") == 0
    await env.finish()


# ---------------------------------------------------------------------------
# G-REVOKE / G-ROLLBACK / G-EXCINFO / G-FAULT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-REVOKE-ENCODE")
async def test_api_revoke_encode_combinations(env):
    """R-REVOKE-001 / C-REVOKE: two-level revoke boolean formulas and concat gating."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    # (head_causeOrR, concat, expected_last_cycle, expected_last_last_cycle)
    cases = (
        (0, {"valid": 1, "hasException": 0, "causeOrR": 0}, 0, 0),
        (1, {"valid": 1, "hasException": 0, "causeOrR": 0}, 1, 1),
        (0, {"valid": 1, "hasException": 1, "causeOrR": 0}, 1, 0),
        (1, {"valid": 1, "hasException": 1, "causeOrR": 0}, 1, 0),
        (1, {"valid": 0, "hasException": 1, "causeOrR": 1}, 1, 0),
        (0, {"valid": 1, "hasException": 0, "causeOrR": 1}, 1, 0),
    )
    for head_cause_or_r, concat, last_cycle, last_last_cycle in cases:
        request = env.request(
            base=base,
            pipe_in={"causeOrR": head_cause_or_r},
            unalign_concat=concat,
        )
        result = await env.submit(request)
        assert result.comb_output("io_revokeLastCycle") == last_cycle, (
            head_cause_or_r,
            concat,
        )
        assert result.comb_output("io_revokeLastLastCycle") == last_last_cycle, (
            head_cause_or_r,
            concat,
        )
    # pipeIn_valid=0 does not gate revoke formula (inferred contract).
    invalid_req = env.request(
        base=base,
        pipe_in={"valid": 0, "causeOrR": 1},
        unalign_concat={"valid": 0, "hasException": 0, "causeOrR": 0},
    )
    r_invalid = await env.submit(invalid_req)
    assert r_invalid.comb_output("io_revokeLastCycle") == 1
    assert r_invalid.comb_output("io_revokeLastLastCycle") == 0

    # s3Revoke sources: head exception bit, dcache fault, eccReplay.
    s3_sources = (
        {"pipe_in": {"uop_exceptionVec_5": 1}},
        {
            "pipe_in": {"troubleMaker": 1},
            "dcache": {"Denied": 1},
            "csr_ctrl": {"cacheErrorEnable": 1},
        },
        {"pipe_in": {"troubleMaker": 1}, "dcache": {"Replay": 1}},
    )
    for overrides in s3_sources:
        request = env.request(base=base, **overrides)
        result = await env.submit(request)
        assert result.comb_output("io_revokeLastCycle") == 1, overrides
        assert result.comb_output("io_revokeLastLastCycle") == 0, overrides
    await env.finish()


def _rollback_head(**overrides):
    head = {
        "valid": 1,
        "entrance": 0x05,
        "vaddr": 0x1234,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 1,
        "uop_ftqPtr_flag": 1,
        "uop_ftqPtr_value": 0x2A,
        "uop_ftqOffset": 0x15,
        "uop_isRVC": 1,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
    }
    head.update(overrides)
    return head


@pytest.mark.scenario("S3-ROLLBACK-TRIGGER")
async def test_api_rollback_trigger_and_exception_mask(env):
    """R-ROLLBACK-001 / C-ROLLBACK: s3 trigger/mask, concat-side independence, cancel_T."""
    await env.reset()
    rar_on = {
        "rar_nuke": {"valid": 1, "nuke": 1},
        "csr_ctrl": {"ldldVioCheckEnable": 1},
    }
    # rar violation triggers rollback with level=0.
    r = await env.submit(env.request(pipe_in=_rollback_head(), **rar_on))
    assert r.comb_output("io_rollback_valid") == 1
    assert r.comb_output("io_rollback_bits_level") == 0

    # csr disable or nuke=0 removes s3 trigger.
    r = await env.submit(
        env.request(
            pipe_in=_rollback_head(),
            rar_nuke={"valid": 1, "nuke": 1},
            csr_ctrl={"ldldVioCheckEnable": 0},
        )
    )
    assert r.comb_output("io_rollback_valid") == 0
    r = await env.submit(
        env.request(
            pipe_in=_rollback_head(),
            rar_nuke={"valid": 1, "nuke": 0},
            csr_ctrl={"ldldVioCheckEnable": 1},
        )
    )
    assert r.comb_output("io_rollback_valid") == 0

    # s3Exception masks both s3RarViolation and s3MatchInvalid.
    r = await env.submit(
        env.request(
            pipe_in=_rollback_head(uop_exceptionVec_5=1, matchInvalid=1),
            **rar_on,
        )
    )
    assert r.comb_output("io_rollback_valid") == 0

    # concat-side matchInvalid is not masked by s3Exception and sets level=1.
    concat_mi = {"valid": 1, "matchInvalid": 1, "hasException": 0, "causeOrR": 0, "shouldWakeup": 1}
    r = await env.submit(
        env.request(
            pipe_in=_rollback_head(uop_exceptionVec_5=1),
            unalign_concat=concat_mi,
        )
    )
    assert r.comb_output("io_rollback_valid") == 1
    assert r.comb_output("io_rollback_bits_level") == 1

    # concat-side shouldRarViolation also independent of s3Exception; level=0.
    concat_rar = {
        "valid": 1,
        "shouldRarViolation": 1,
        "matchInvalid": 0,
        "hasException": 0,
        "causeOrR": 0,
        "shouldWakeup": 1,
    }
    r = await env.submit(
        env.request(
            pipe_in=_rollback_head(uop_exceptionVec_5=1),
            unalign_concat=concat_rar,
        )
    )
    assert r.comb_output("io_rollback_valid") == 1
    assert r.comb_output("io_rollback_bits_level") == 0

    # cancel_T suppresses rollback_valid.
    r = await env.submit(
        env.request(
            pipe_in=_rollback_head(unalignHead=1),
            unalign_tail_valid=1,
            **rar_on,
        )
    )
    assert r.comb_output("io_rollback_valid") == 0

    # Head s3MatchInvalid path (no s3Exception) triggers level=1 rollback.
    r = await env.submit(env.request(pipe_in=_rollback_head(matchInvalid=1)))
    assert r.comb_output("io_rollback_valid") == 1
    assert r.comb_output("io_rollback_bits_level") == 1

    # s3Exception masks head matchInvalid as well.
    r = await env.submit(
        env.request(pipe_in=_rollback_head(uop_exceptionVec_5=1, matchInvalid=1))
    )
    assert r.comb_output("io_rollback_valid") == 0

    # pipeIn_valid=0 gates rollback off even with an active RAR condition.
    r = await env.submit(env.request(pipe_in={"valid": 0}, **rar_on))
    assert r.state == "idle"
    assert r.comb_output("io_rollback_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-ROLLBACK-LEVEL-PAYLOAD")
async def test_api_rollback_level_and_head_payload(env):
    """R-ROLLBACK-001 / C-ROLLBACK: level=matchInvalid; payload from head only."""
    await env.reset()
    head = _rollback_head()
    concat_other = {
        "valid": 1,
        "shouldRarViolation": 1,
        "matchInvalid": 1,
        "hasException": 0,
        "causeOrR": 0,
        "shouldWakeup": 1,
        "entrance": 0x22,
        "uop_trigger": 0x5,
    }
    r = await env.submit(env.request(pipe_in=head, unalign_concat=concat_other))
    assert r.comb_output("io_rollback_valid") == 1
    assert r.comb_output("io_rollback_bits_level") == 1
    expected = {
        "io_rollback_bits_ftqIdx_flag": 1,
        "io_rollback_bits_ftqIdx_value": 0x2A,
        "io_rollback_bits_ftqOffset": 0x15,
        "io_rollback_bits_isRVC": 1,
        "io_rollback_bits_robIdx_flag": 1,
        "io_rollback_bits_robIdx_value": 0x34,
        "io_rollback_bits_robIdx_isFormer": 1,
    }
    _assert_comb(r, expected)

    # Only RAR violation: level=0, same head payload.
    r = await env.submit(
        env.request(
            pipe_in=head,
            rar_nuke={"valid": 1, "nuke": 1},
            csr_ctrl={"ldldVioCheckEnable": 1},
        )
    )
    assert r.comb_output("io_rollback_valid") == 1
    assert r.comb_output("io_rollback_bits_level") == 0
    _assert_comb(r, expected)

    # No trigger: no rollback transaction.
    r = await env.submit(env.request(pipe_in=head))
    assert r.comb_output("io_rollback_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-EXCINFO-VALID")
async def test_api_excinfo_valid_mmio_exclusion(env):
    """R-EXCINFO-001 / C-EXCINFO: valid = ldoutValid & ~(uncacheReplay & ~ncReplay)."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    for uncache in (0, 1):
        for nc_replay in (0, 1):
            for pmp_mmio in (0, 1):
                request = env.request(
                    base=base,
                    pipe_in={
                        "uncacheReplay": uncache,
                        "ncReplay": nc_replay,
                        "pmp_mmio": pmp_mmio,
                    },
                )
                result = await env.submit(request)
                assert result.comb_output("io_ldout_toRob_valid") == 1
                expected_valid = int(not (uncache and not nc_replay))
                assert result.comb_output("io_exceptionInfo_valid") == expected_valid

    # Invalid ldout cases force exceptionInfo_valid=0 even for non-MMIO inputs.
    invalid_cases = (
        {"pipe_in": {"shouldWriteback": 0}},
        {"pipe_in": {"uop_vecWen": 1}},
        {"pipe_in": {"unalignHead": 1}, "unalign_tail_valid": 1},
    )
    for overrides in invalid_cases:
        request = env.request(base=base, **overrides)
        result = await env.submit(request)
        assert result.comb_output("io_exceptionInfo_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-EXCINFO-FIELDS")
async def test_api_excinfo_fields_head_tail_selection(env):
    """R-EXCINFO-001 / C-EXCINFO: vaNeedExt tail only with E; isHyper always head."""
    await env.reset()
    head = {
        "valid": 1,
        "entrance": 0x05,
        "vaddr": 0x1234,
        "fullva": 0x1111,
        "gpaddr": 0x2222,
        "isForVSnonLeafPTE": 0,
        "tlbException_vaNeedExt": 0,
        "tlbException_isHyper": 1,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 1,
        "uop_exceptionVec_5": 1,
        "uop_exceptionVec_19": 0,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
    }
    tail = {
        "valid": 1,
        "entrance": 0x22,
        "fullva": 0x8888,
        "gpaddr": 0x9999,
        "isForVSnonLeafPTE": 1,
        "tlbException_vaNeedExt": 1,
        "uop_exceptionVec_5": 0,
        "uop_exceptionVec_19": 1,
        "uop_trigger": 0x5,
        "shouldWakeup": 1,
        "hasException": 1,
        "causeOrR": 0,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
    }
    # concat_valid=0 control: all fields come from head.
    r0 = await env.submit(env.request(pipe_in=head))
    assert r0.comb_output("io_exceptionInfo_valid") == 1
    _assert_comb(
        r0,
        {
            "io_exceptionInfo_bits_exceptionVec_5": 1,
            "io_exceptionInfo_bits_exceptionVec_19": 0,
            "io_exceptionInfo_bits_vaddr": 0x1111,
            "io_exceptionInfo_bits_gpaddr": 0x2222,
            "io_exceptionInfo_bits_isForVSnonLeafPTE": 0,
            "io_exceptionInfo_bits_vaNeedExt": 0,
            "io_exceptionInfo_bits_isHyper": 1,
        },
    )

    # OBS-13: tail input has no isHyper port; head isHyper=0 stays 0 under E=1.
    assert "io_unalignConcat_bits_tlbException_isHyper" not in env.bundle.spec_by_name
    head_h0 = dict(head, tlbException_isHyper=0)
    r_h0 = await env.submit(env.request(pipe_in=head_h0, unalign_concat=tail))
    assert r_h0.comb_output("io_exceptionInfo_valid") == 1
    assert r_h0.comb_output("io_exceptionInfo_bits_isHyper") == 0
    assert r_h0.comb_output("io_exceptionInfo_bits_vaNeedExt") == 1
    assert r_h0.comb_output("io_exceptionInfo_bits_vaddr") == 0x8888

    r = await env.submit(env.request(pipe_in=head, unalign_concat=tail))
    assert r.comb_output("io_ldout_toRob_valid") == 1
    assert r.comb_output("io_exceptionInfo_valid") == 1
    expected = {
        "io_exceptionInfo_bits_robIdx_flag": 1,
        "io_exceptionInfo_bits_robIdx_value": 0x34,
        "io_exceptionInfo_bits_robIdx_isFormer": 1,
        "io_exceptionInfo_bits_exceptionVec_5": 0,
        "io_exceptionInfo_bits_exceptionVec_19": 1,
        "io_exceptionInfo_bits_vaddr": 0x8888,
        "io_exceptionInfo_bits_gpaddr": 0x9999,
        "io_exceptionInfo_bits_isForVSnonLeafPTE": 1,
        "io_exceptionInfo_bits_vaNeedExt": 1,
        "io_exceptionInfo_bits_isHyper": 1,
    }
    _assert_comb(r, expected)

    # concat valid but hasException=0: tail vaNeedExt/exceptionVec not selected; isHyper still head.
    tail_no_exc = dict(tail, hasException=0)
    r = await env.submit(env.request(pipe_in=head, unalign_concat=tail_no_exc))
    assert r.comb_output("io_exceptionInfo_valid") == 1
    expected_head = {
        "io_exceptionInfo_bits_exceptionVec_5": 1,
        "io_exceptionInfo_bits_exceptionVec_19": 0,
        "io_exceptionInfo_bits_vaddr": 0x1111,
        "io_exceptionInfo_bits_gpaddr": 0x2222,
        "io_exceptionInfo_bits_isForVSnonLeafPTE": 0,
        "io_exceptionInfo_bits_vaNeedExt": 0,
        "io_exceptionInfo_bits_isHyper": 1,
    }
    _assert_comb(r, expected_head)

    # cancel_T=1 invalidates ldout, so exceptionInfo is not a valid transaction.
    r = await env.submit(
        env.request(
            pipe_in=dict(head, unalignHead=1),
            unalign_concat=tail,
            unalign_tail_valid=1,
        )
    )
    assert r.comb_output("io_exceptionInfo_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-FAULT-DCACHE")
async def test_api_fault_dcache_priority_and_gating(env):
    """R-FAULT-001 / C-FAULT: cacheErrorEnable&troubleMaker gating, denied>corrupt, wakeup/wb."""
    await env.reset()
    base = env.minimal_legal_request("writeback")

    # Gate off: cacheErrorEnable=0 or troubleMaker=0 must not create fault.
    for gate in (
        {"dcache": {"Denied": 1}},
        {"pipe_in": {"troubleMaker": 1}, "dcache": {"Denied": 1}, "csr_ctrl": {"cacheErrorEnable": 0}},
        {"csr_ctrl": {"cacheErrorEnable": 1}, "dcache": {"Denied": 1}},
    ):
        result = await env.submit(env.request(base=base, **gate))
        assert result.comb_output("io_ldout_toRob_valid") == 1
        assert result.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 0
        assert result.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0
        assert result.comb_output("io_ldout_toIntRf_valid") == 1

    # denied=1 forces exceptionVec_5, suppresses wakeup, forces writeback even shouldWriteback=0.
    denied = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1, "shouldWriteback": 0, "shouldWakeup": 1},
            dcache={"Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert denied.comb_output("io_ldout_toRob_valid") == 1
    assert denied.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 1
    assert denied.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0
    assert denied.comb_output("io_ldout_toIntRf_valid") == 0

    # denied wins over corrupt when both asserted same cycle.
    both = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1, "uop_exceptionVec_19": 1},
            dcache={"Denied": 1, "Corrupt": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert both.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 1
    assert both.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0

    # corrupt alone sets exceptionVec_19 and not exceptionVec_5.
    corrupt = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1},
            dcache={"Corrupt": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert corrupt.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 0
    assert corrupt.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 1

    # error also contributes to corrupt.
    err = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1},
            dcache={"Error": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert err.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 1

    # Existing exception plus corrupt: both corrected bits set when denied=0.
    exc_corrupt = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1, "uop_exceptionVec_5": 1},
            dcache={"Corrupt": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert exc_corrupt.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 1
    assert exc_corrupt.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 1
    assert exc_corrupt.comb_output("io_ldout_toIntRf_valid") == 0

    # pipeOut carries corrected exception bits, shouldWakeup=0 and headAlwaysWriteback=1.
    po = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1, "unalignHead": 1, "shouldWakeup": 1},
            unalign_tail_valid=1,
            dcache={"Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert po.pipe_out_valid == 1
    assert po.pipe_out_field("io_pipeOut_bits_uop_exceptionVec_5") == 1
    assert po.pipe_out_field("io_pipeOut_bits_uop_exceptionVec_19") == 0
    assert po.pipe_out_field("io_pipeOut_bits_hasException") == 1
    assert po.pipe_out_field("io_pipeOut_bits_shouldWakeup") == 0
    assert po.pipe_out_field("io_pipeOut_bits_headAlwaysWriteback") == 1
    assert po.pipe_out_field("io_pipeOut_bits_writebackDependOnTail") == 0
    await env.finish()


@pytest.mark.scenario("S3-FAULT-ECC")
async def test_api_fault_ecc_replay_injection_and_exception_gate(env):
    """R-FAULT-001 / C-FAULT: eccReplay injection and ~exception gating incl concat head exception."""
    await env.reset()
    base = env.minimal_legal_request("writeback")

    # eccReplay=1: wakeup/writeback cleared, cause_5/causeOrR injected, revoke set.
    r = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1},
            dcache={"Replay": 1},
        )
    )
    assert r.comb_output("io_lqWrite_valid") == 1
    assert r.comb_output("io_ldout_toRob_valid") == 0
    assert r.comb_output("io_ldout_toIntRf_valid") == 0
    assert r.comb_output("io_lqWrite_bits_rep_info_cause_5") == 1
    assert r.comb_output("io_lqWrite_bits_rep_info_need_rep") == 1
    assert r.comb_output("io_revokeLastCycle") == 1

    # With shouldFastReplay=1 and ready=1, eccReplay still suppresses fastReplay.
    r = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1, "shouldFastReplay": 1},
            dcache={"Replay": 1},
            fast_replay_ready=1,
        )
    )
    assert r.comb_output("io_fastReplay_valid") == 0
    assert r.comb_output("io_lqWrite_valid") == 1

    # concat head exception gates eccReplay off even with troubleMaker&dcacheReplay.
    concat_exc = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1},
            dcache={"Replay": 1},
            unalign_concat={
                "valid": 1,
                "hasException": 1,
                "causeOrR": 0,
                "shouldWakeup": 1,
                "headAlwaysWriteback": 0,
                "writebackDependOnTail": 1,
            },
        )
    )
    assert concat_exc.comb_output("io_ldout_toRob_valid") == 1
    assert concat_exc.comb_output("io_lqWrite_valid") == 1
    assert concat_exc.comb_output("io_lqWrite_bits_rep_info_cause_5") == 0
    assert concat_exc.comb_output("io_lqWrite_bits_rep_info_need_rep") == 0
    assert concat_exc.comb_output("io_fastReplay_valid") == 0

    # s3Exception (head exception bit) gates eccReplay off.
    s3_exc_gate = await env.submit(
        env.request(
            base=base,
            pipe_in={
                "troubleMaker": 1,
                "shouldFastReplay": 1,
                "uop_exceptionVec_5": 1,
            },
            dcache={"Replay": 1},
            fast_replay_ready=1,
        )
    )
    assert s3_exc_gate.comb_output("io_lqWrite_bits_rep_info_cause_5") == 0
    assert s3_exc_gate.comb_output("io_lqWrite_bits_rep_info_need_rep") == 0
    assert s3_exc_gate.comb_output("io_fastReplay_valid") == 0
    assert s3_exc_gate.comb_output("io_lqWrite_valid") == 1
    assert s3_exc_gate.comb_output("io_ldout_toRob_valid") == 1
    assert s3_exc_gate.comb_output("io_ldout_toIntRf_valid") == 1

    # dcache fault also gates eccReplay off.
    fault_gate = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1},
            dcache={"Replay": 1, "Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert fault_gate.comb_output("io_lqWrite_bits_rep_info_cause_5") == 0
    assert fault_gate.comb_output("io_lqWrite_bits_rep_info_need_rep") == 0
    assert fault_gate.comb_output("io_lqWrite_valid") == 1
    assert fault_gate.comb_output("io_ldout_toRob_valid") == 1
    assert fault_gate.comb_output("io_ldout_toIntRf_valid") == 0

    # troubleMaker=0 control: no injection.
    r = await env.submit(
        env.request(base=base, dcache={"Replay": 1})
    )
    assert r.comb_output("io_ldout_toRob_valid") == 1
    assert r.comb_output("io_ldout_toIntRf_valid") == 1
    assert r.comb_output("io_lqWrite_bits_rep_info_cause_5") == 0
    assert r.comb_output("io_lqWrite_bits_rep_info_need_rep") == 0

    # pipeOut captures corrected cause_5/causeOrR and gated wakeup/writeback fields.
    po = await env.submit(
        env.request(
            base=base,
            pipe_in={"troubleMaker": 1, "unalignHead": 1},
            unalign_tail_valid=1,
            dcache={"Replay": 1},
        )
    )
    assert po.pipe_out_valid == 1
    assert po.pipe_out_field("io_pipeOut_bits_cause_5") == 1
    assert po.pipe_out_field("io_pipeOut_bits_causeOrR") == 1
    assert po.pipe_out_field("io_pipeOut_bits_shouldWakeup") == 0
    assert po.pipe_out_field("io_pipeOut_bits_writebackDependOnTail") == 0
    assert po.pipe_out_field("io_pipeOut_bits_hasException") == 0
    await env.finish()
