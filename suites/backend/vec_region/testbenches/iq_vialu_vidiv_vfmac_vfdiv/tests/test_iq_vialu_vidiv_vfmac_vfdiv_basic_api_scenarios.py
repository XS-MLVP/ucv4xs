"""Real-DUT basic transaction-API functional scenarios.

Unlike ``test_basic_api.py`` (``selftest``), these cases carry verification
scenario IDs and are functional candidates.  Each case drives the published
transaction API only, checks actual acceptance, reads the first
contract-defined issue event without polling for a favourable sample, compares
every issued identity field against an independent expectation derived from the
enqueue request, and settles the entry with a bounded response or flush.  No
case drives raw pins or advances the clock outside the environment API.
"""

import pytest

pytestmark = [pytest.mark.api]


def _entry(env, **overrides):
    baseline = {
        "fuType": 0x0,
        "opcode": 0x21,
        "robIdx_flag": 0,
        "robIdx_value": 5,
        "robIdx_isFormer": 0,
        "uopIdx": 2,
        "psrc_0": 11,
        "psrc_1": 12,
        "psrc_2": 13,
        "pdest": 9,
        "pdestV0": 3,
        "latency": 1,
        "srcType_0": 1,
        "srcType_1": 2,
        "srcType_2": 4,
        "selImm": 7,
        "imm": 0x1F,
    }
    baseline.update(overrides)
    return env.make_entry(**baseline)


async def _quiet_with_entry(env, cycles, expected_valid_num):
    for _ in range(cycles):
        observation = await env.idle()
        env.checker.expect_no_issue(observation)
        env.checker.expect_capacity_signals(observation, expected_valid_num)
    return observation


@pytest.mark.parametrize("channel", [0, 1])
@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_api_scn_enq_single_channel(iq_vialu_vidiv_vfmac_vfdiv__env, channel):
    """Accept on either enqueue channel, then read the first issue event."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    reset = await env.reset()
    env.checker.expect_reset_empty(reset)
    env.checker.expect_capacity_signals(reset, 0)

    entry = _entry(
        env,
        robIdx_value=0x11 + channel,
        pdest=0x21 + channel,
        opcode=0x31 + channel,
    )
    request = {f"entry{channel}": entry}
    outcome = await env.enqueue_transaction(**request)
    assert outcome.valid_num_before == 0
    assert outcome.valid_num_after == 1
    assert outcome.occupancy_delta == 1

    first_issue = outcome.post
    assert first_issue.issue_valid == 1, "accepted entry is the first issue candidate"
    env.checker.expect_issue_from_entry(first_issue, entry)
    env.checker.expect_capacity_signals(first_issue, 1)
    env.sample_transaction_coverage("enq", {"S-ENQ-SINGLE": f"enq{channel}"})

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)
    await _quiet_with_entry(env, 2, 0)


@pytest.mark.scenario("S-ENQ-DUAL")
async def test_api_scn_enq_dual_identities(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Two same-edge entries are both accepted and never swap identities."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    first = _entry(env, robIdx_value=3, uopIdx=1, pdest=4, opcode=0x31)
    second = _entry(env, robIdx_value=9, uopIdx=5, pdest=6, opcode=0x41)

    outcome = await env.enqueue_transaction(entry0=first, entry1=second)
    assert outcome.valid_num_before == 0
    assert outcome.valid_num_after == 2
    assert outcome.occupancy_delta == 2

    first_issue = outcome.post
    assert first_issue.issue_valid == 1
    matched = [entry for entry in (first, second)
               if env.checker.issue_matches_entry(first_issue, entry)]
    assert len(matched) == 1, "the issue identity must match exactly one entry"
    issued_entry = matched[0]
    remaining_entry = second if issued_entry is first else first
    env.checker.expect_issue_from_entry(first_issue, issued_entry)

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 1)
    remaining_issue = None
    for snapshot in (cleared.pre, cleared.post):
        if snapshot.issue_valid == 1:
            remaining_issue = snapshot
            break
    assert remaining_issue is not None, "the remaining entry must become the candidate"
    env.checker.expect_issue_from_entry(remaining_issue, remaining_entry)

    done = await env.respond_transaction(is1_success=1)
    env.checker.expect_capacity_signals(done.post, 0)
    env.checker.expect_no_issue(done.post)
    env.sample_transaction_coverage("enq", {"S-ENQ-DUAL": "dual"})


@pytest.mark.scenario("S-ENQ-FLUSH-BLOCK")
async def test_api_scn_enq_flush_blocks_same_edge(iq_vialu_vidiv_vfmac_vfdiv__env):
    """An enqueue offered on a flushing edge is driven but not accepted."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry0 = _entry(env, robIdx_value=0x51, pdest=0x61, opcode=0x33)
    entry1 = _entry(env, robIdx_value=0x52, pdest=0x62, opcode=0x34)

    enqueue = env.build_enqueue_request(entry0=entry0, entry1=entry1)
    flush = {
        "flush__valid": 1,
        "flush__level": 0,
        "flush__robIdx_flag": 0,
        "flush__robIdx_value": 0,
        "flush__robIdx_isFormer": 0,
    }
    blocked = await env.step_result({**enqueue, **flush})
    assert blocked.pre.valid_num == 0
    assert blocked.post.valid_num == 0
    env.checker.expect_no_issue(blocked.post)
    env.sample_transaction_coverage("enq", {"S-ENQ-FLUSH-BLOCK": "blocked"})
    await _quiet_with_entry(env, 2, 0)

    accepted = await env.enqueue_transaction(entry0=entry0, entry1=entry1)
    assert accepted.occupancy_delta == 2
    assert accepted.valid_num_after == 2
    assert accepted.post.issue_valid == 1
    env.checker.expect_capacity_signals(accepted.post, 2)


@pytest.mark.scenario("S-ENQ-PAYLOAD-MAP")
async def test_api_scn_enq_payload_mapping(iq_vialu_vidiv_vfmac_vfdiv__env):
    """imm[4:0], srcType[2:0] ren and selImm route to the issue payload."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(
        env,
        srcType_0=5,
        srcType_1=3,
        srcType_2=6,
        imm=0x1D,
        selImm=0x9,
        psrcV0=0x12,
        psrcVl=0x03,
    )
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.occupancy_delta == 1
    assert outcome.post.issue_valid == 1

    expected = {
        "imm": entry["imm"] & 0x1F,
        "immType": entry["selImm"] & 0xF,
        "gpRen_0": (entry["srcType_0"] >> 0) & 1,
        "gpRen_1": (entry["srcType_1"] >> 0) & 1,
        "gpRen_2": (entry["srcType_2"] >> 0) & 1,
        "fpRen_0": (entry["srcType_0"] >> 1) & 1,
        "fpRen_1": (entry["srcType_1"] >> 1) & 1,
        "fpRen_2": (entry["srcType_2"] >> 1) & 1,
        "vpRen_0": (entry["srcType_0"] >> 2) & 1,
        "vpRen_1": (entry["srcType_1"] >> 2) & 1,
        "vpRen_2": (entry["srcType_2"] >> 2) & 1,
    }
    env.checker.expect_issue_identity(outcome.post, expected)
    for payload_bin in ("gp_ren", "fp_ren", "vp_ren", "imm_low5", "imm_type"):
        env.sample_transaction_coverage(
            "enq", {"S-ENQ-PAYLOAD-MAP": payload_bin}
        )

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-ISSUE-IDENTITY")
async def test_api_scn_issue_identity_fields(iq_vialu_vidiv_vfmac_vfdiv__env):
    """A single candidate issues its own full identity, not another slot's."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(
        env,
        fuType=0x00800000,
        opcode=0x2AB,
        robIdx_flag=1,
        robIdx_value=0x5A,
        robIdx_isFormer=1,
        uopIdx=3,
        psrc_0=0x31,
        psrc_1=0x32,
        psrc_2=0x33,
        pdest=0x44,
        pdestV0=0x15,
        latency=3,
        srcType_0=7,
        srcType_1=2,
        srcType_2=1,
        selImm=0xC,
        imm=0x0A,
    )
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.occupancy_delta == 1
    assert outcome.post.issue_valid == 1
    env.checker.expect_issue_from_entry(outcome.post, entry)
    env.checker.expect_busy(
        outcome.post,
        write_enable=0,
        fu_type=entry["fuType"],
        latency=entry["latency"],
    )
    env.sample_transaction_coverage("issue", {"S-ISSUE-IDENTITY": "identity"})

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-RESP-IS0-SUCCESS")
async def test_api_scn_resp_is0_success_completes(iq_vialu_vidiv_vfmac_vfdiv__env):
    """The first is0 success removes the just-issued entry exactly once."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0x71, pdest=0x72, opcode=0x35)
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.post.issue_valid == 1
    env.checker.expect_issue_from_entry(outcome.post, entry)

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)
    await _quiet_with_entry(env, 3, 0)
    env.sample_transaction_coverage("resp", {"S-RESP-IS0-SUCCESS": "is0_success"})


@pytest.mark.scenario("S-RESP-IS0-FAIL")
async def test_api_scn_resp_is0_fail_reissues(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Fail keeps the entry and only clears issued, so it issues again."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0x73, pdest=0x74, opcode=0x36)
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.post.issue_valid == 1
    env.checker.expect_issue_from_entry(outcome.post, entry)

    failed = await env.respond_transaction(is0_fail=1)
    env.checker.expect_capacity_signals(failed.post, 1)
    assert failed.post.issue_valid == 1, "fail must leave the entry re-issuable"
    env.checker.expect_issue_from_entry(failed.post, entry)
    env.sample_transaction_coverage("resp", {"S-RESP-IS0-FAIL": "is0_fail"})

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-RESP-IS1-SUCCESS")
async def test_api_scn_resp_is1_success_completes(iq_vialu_vidiv_vfmac_vfdiv__env):
    """is1 matches the slot one cycle after is0 and still deletes once."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0x75, pdest=0x76, opcode=0x37)
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.post.issue_valid == 1
    env.checker.expect_issue_from_entry(outcome.post, entry)

    one_cycle = await env.idle()
    env.checker.expect_no_issue(one_cycle)
    env.checker.expect_capacity_signals(one_cycle, 1)

    cleared = await env.respond_transaction(is1_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)
    await _quiet_with_entry(env, 2, 0)
    env.sample_transaction_coverage("resp", {"S-RESP-IS1-SUCCESS": "is1_success"})


@pytest.mark.scenario("S-RESP-MISSING")
async def test_api_scn_resp_missing_keeps_entry(iq_vialu_vidiv_vfmac_vfdiv__env):
    """A missing response neither times out nor re-issues; flush settles it."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0x77, pdest=0x78, opcode=0x38)
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.post.issue_valid == 1
    env.checker.expect_issue_from_entry(outcome.post, entry)

    await _quiet_with_entry(env, 4, 1)
    env.sample_transaction_coverage("resp", {"S-RESP-MISSING": "missing"})
    flushed = await env.flush(
        level=1,
        robIdx_flag=entry["robIdx_flag"],
        robIdx_value=entry["robIdx_value"],
        robIdx_isFormer=entry["robIdx_isFormer"],
    )
    env.checker.expect_capacity_signals(flushed, 0)
    env.checker.expect_no_issue(flushed)
    await _quiet_with_entry(env, 2, 0)
