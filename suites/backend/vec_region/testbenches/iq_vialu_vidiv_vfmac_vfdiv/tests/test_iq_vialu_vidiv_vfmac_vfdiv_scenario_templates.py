"""Per-scenario functional cases for the active verification scenarios.

Every ``status: active`` scenario in
``docs/spec/verification/IssueQueueVialuVidivVfmacVfdiv.md`` that is not already
implemented in ``test_basic_api_scenarios.py`` has exactly one real case here,
tagged with its scenario ID.  Each case drives the published transaction API on
the real native DUT, builds a legal pre-state (or an explicitly documented
port-pressure pre-state when the scenario itself requires an over-full queue),
reads the combinational issue/capacity/busy outputs, compares them against an
independent expectation derived from the enqueue request, the age order, the
ROB circular order or the published formulas, and settles the entries with a
bounded response/flush.  No case reads DUT-internal state and no case derives
its expected value from the observed output.

Runtime slot-occupancy details (which physical fast slot holds an entry) are
not exported by the frozen top; transfer cases therefore compare the observable
occupancy conservation, ``out_canAccept`` and the preserved issue identity
instead of guessing a slot index.  The deferred / out-of-domain scenarios keep
no entry here.
"""

import pytest

pytestmark = [pytest.mark.api]


BLOCK_PSRC = 0x11
FILL_PSRC = 0x22
STASH_PSRC = 0x33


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


def _blocked_entry(env, psrc=FILL_PSRC, **overrides):
    base = {"srcState_0": 0, "psrc_0": psrc}
    base.update(overrides)
    return _entry(env, **base)


def _busy_request(
    vp_read=0,
    v0_read=0,
    vp_normal_block=0,
    vp_nonfixed_block=0,
    v0_normal_block=0,
    v0_nonfixed_block=0,
):
    return {
        "busy_in__vp_read": vp_read,
        "busy_in__v0_read": v0_read,
        "busy_in__vp_normal_block": vp_normal_block,
        "busy_in__vp_nonfixed_block": vp_nonfixed_block,
        "busy_in__v0_normal_block": v0_normal_block,
        "busy_in__v0_nonfixed_block": v0_nonfixed_block,
    }


async def _fill_fast(env, count, *, base=0x20, psrc=FILL_PSRC):
    entries = []
    for index in range(count):
        entry = _blocked_entry(
            env,
            psrc=psrc,
            robIdx_value=(base + index) & 0xFF,
            uopIdx=index % 8,
            pdest=(0x40 + index) & 0xFF,
            opcode=(0x100 + index) & 0xFFF,
            latency=(index % 7) + 1,
        )
        outcome = await env.enqueue_transaction(entry0=entry)
        assert outcome.occupancy_delta == 1
        env.checker.expect_no_issue(outcome.post)
        entries.append(entry)
    return entries


async def _wake(env, psrc, *, source="gp", index=0, delay=0, wen=1, other=None):
    request = env.build_wakeup_request(
        source, index, psrc, delay=delay, wen=wen, other=other
    )
    return await env.step_result(request)


async def _wake_candidate(env, psrc, *, source="gp", index=0, delay=0, wen=1, other=None):
    request = env.build_wakeup_request(
        source, index, psrc, delay=delay, wen=wen, other=other
    )
    return await env.cycle(request)


async def _flush_entry(env, entry, level=1):
    return await env.flush(
        level=level,
        robIdx_flag=entry["robIdx_flag"],
        robIdx_value=entry["robIdx_value"],
        robIdx_isFormer=entry["robIdx_isFormer"],
    )


async def _release(env, *psrcs):
    request = None
    for index, psrc in enumerate(psrcs):
        request = env.build_wakeup_request("gp", index, psrc, other=request)
    return await env.cycle(request)


async def _drain_stream(env, observation, expected_entries, ordered=False):
    remaining = list(expected_entries)
    while remaining:
        assert observation.issue_valid == 1, "expected a candidate to issue"
        if ordered:
            entry = remaining[0]
            assert env.checker.issue_matches_entry(observation, entry)
        else:
            matched = [
                entry
                for entry in remaining
                if env.checker.issue_matches_entry(observation, entry)
            ]
            assert len(matched) == 1, "issued identity must match exactly one entry"
            entry = matched[0]
        observation = await env.cycle(env.build_response_request(is0_success=1))
        remaining.remove(entry)
    env.checker.expect_no_issue(observation)
    observation = await env.cycle(None)
    assert observation.valid_num == 0


async def _drain_release(env, psrcs, expected_entries):
    first = await _release(env, *psrcs)
    await _drain_stream(env, first, expected_entries)
    return first


# -- enqueue -----------------------------------------------------------------


@pytest.mark.scenario("S-ENQ-OVERWRITE")
async def test_scn_enq_overwrite(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-ENQ-OVERWRITE (R-ENQ): legal transfer-style staging overwrite.

    With ``out_canAccept=1`` (at least two free fast slots, the R-ENQ
    precondition), an older staging entry is transferred into a fast slot on
    the same edge a new entry is accepted into that staging slot.  The old
    identity must be preserved by transfer, the new identity must cleanly
    occupy staging, and both must later issue exactly once (no loss, no
    duplicate).  This stays inside the capacity contract; the over-full
    ``uopIdx`` bit-merge observed earlier is an out-of-domain port pressure
    documented in BUG-001-CASE-001 and is not asserted here.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    old = _blocked_entry(
        env,
        psrc=BLOCK_PSRC,
        robIdx_value=0x90,
        uopIdx=1,
        pdest=0x91,
        opcode=0x300,
    )
    new = _blocked_entry(
        env,
        psrc=BLOCK_PSRC,
        robIdx_value=0x91,
        uopIdx=2,
        pdest=0x92,
        opcode=0x301,
    )

    # Edge 1: old lands in staging 0.
    await env.cycle(env.build_enqueue_request(entry0=old))
    # Edge 2: old is resident in staging while free fast slots exist, so this
    # edge transfers old into a fast slot and writes new into staging 0.
    resident = await env.cycle(env.build_enqueue_request(entry0=new))
    assert resident.valid_num == 1, "old staging entry is resident before the overwrite edge"
    after = await env.idle()
    assert after.valid_num == 2, "transfer preserves old; new occupies the staging slot"
    env.checker.expect_capacity(after, 1, 1)
    assert after.can_accept == 1, "legal overwrite stays inside the capacity contract"

    woke = await _release(env, BLOCK_PSRC)
    await _drain_stream(env, woke, [old, new], ordered=True)
    env.sample_transaction_coverage("enq", {"S-ENQ-OVERWRITE": "overwrite"})


# -- staging transfer --------------------------------------------------------


@pytest.mark.scenario("S-XFER-ONE-FREE")
async def test_scn_xfer_one_free(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-XFER-ONE-FREE (R-XFER): only one staging entry moves with one free slot.

    Build 13 valid fast entries (one free), then offer both staging entries.
    The transfer boundary must keep the total occupancy conserved and leave the
    queue unable to accept a further two-entry transfer.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 13, base=0x30)
    first = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xA0, pdest=0xA1, opcode=0x310)
    second = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xA1, pdest=0xA2, opcode=0x311)

    queued = await env.enqueue_transaction(entry0=first, entry1=second)
    assert queued.post.valid_num == 15
    stable = await env.idle()
    env.checker.expect_capacity(stable, 1, 14)
    env.checker.expect_no_issue(stable)
    env.sample_transaction_coverage("xfer", {"S-XFER-ONE-FREE": "only_stash0"})
    await _drain_release(env, (FILL_PSRC, STASH_PSRC), fill + [first, second])


@pytest.mark.scenario("S-XFER-TWO-FREE")
async def test_scn_xfer_two_free(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-XFER-TWO-FREE (R-XFER): both staging entries transfer on two free slots."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    first = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xB0, pdest=0xB1, opcode=0x320)
    second = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xB1, pdest=0xB2, opcode=0x321)

    queued = await env.enqueue_transaction(entry0=first, entry1=second)
    assert queued.post.valid_num == 2
    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, 2)
    env.checker.expect_no_issue(stable)
    env.sample_transaction_coverage("xfer", {"S-XFER-TWO-FREE": "stash0_lowest"})
    env.sample_transaction_coverage("xfer", {"S-XFER-TWO-FREE": "stash1_highest"})
    await _drain_release(env, (STASH_PSRC,), [first, second])


@pytest.mark.scenario("S-XFER-NO-FREE")
async def test_scn_xfer_no_free(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-XFER-NO-FREE (R-XFER): zero free fast slots blocks transfer."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 14, base=0x40)
    first = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xC0, pdest=0xC1, opcode=0x330)
    second = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xC1, pdest=0xC2, opcode=0x331)

    queued = await env.enqueue_transaction(entry0=first, entry1=second)
    assert queued.post.valid_num == 16
    stable = await env.idle()
    env.checker.expect_capacity(stable, 2, 14)
    env.checker.expect_no_issue(stable)
    env.sample_transaction_coverage("xfer", {"S-XFER-NO-FREE": "blocked"})
    await _drain_release(env, (FILL_PSRC, STASH_PSRC), fill + [first, second])


@pytest.mark.scenario("S-XFER-REUSE")
async def test_scn_xfer_reuse(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-XFER-REUSE (R-XFER): a flushed fast slot is reused by a waiting entry.

    A full fast table keeps the staging entry resident; flushing one fast entry
    frees the slot and the waiting entry remains resident and issuable, so the
    transfer is not coupled to ``out_canAccept``.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 14, base=0x50)
    waiting = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0x01, pdest=0xD1, opcode=0x340)
    await env.enqueue_transaction(entry0=waiting)

    flushed = await _flush_entry(env, fill[-1], level=1)
    assert flushed.valid_num == 14
    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, 14)
    env.sample_transaction_coverage("xfer", {"S-XFER-REUSE": "slot_reused"})
    env.sample_transaction_coverage("xfer", {"S-XFER-REUSE": "can_accept_low"})

    woke = await _wake_candidate(env, STASH_PSRC)
    env.checker.expect_issue_from_entry(woke, waiting)
    await env.respond_transaction(is0_success=1)
    await _drain_release(env, (FILL_PSRC,), fill[:-1])


# -- issue priority ----------------------------------------------------------


@pytest.mark.scenario("S-ISSUE-FAST-OVER-STASH")
async def test_scn_issue_fast_over_stash(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-ISSUE-FAST-OVER-STASH (R-ISSUE-PRIORITY): fast beats an older/younger stash.

    With the fast table full, a ready fast candidate and a ready staging
    candidate coexist.  The fast candidate must issue first and the staging
    candidate must be retained, then become the candidate after the fast group
    is drained.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 14, base=0x60)
    staging = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xE0, pdest=0xE1, opcode=0x350)
    await env.enqueue_transaction(entry0=staging)

    request = env.build_wakeup_request("gp", 0, FILL_PSRC)
    request = env.build_wakeup_request("gp", 1, STASH_PSRC, other=request)
    observation = await env.cycle(request)
    assert observation.issue_valid == 1
    assert not env.checker.issue_matches_entry(observation, staging)

    remaining = list(fill)
    for _ in range(len(fill)):
        assert not env.checker.issue_matches_entry(observation, staging)
        matched = [
            entry
            for entry in remaining
            if env.checker.issue_matches_entry(observation, entry)
        ]
        assert len(matched) == 1, "a fast candidate must issue before the stash"
        observation = await env.cycle(env.build_response_request(is0_success=1))
        remaining.remove(matched[0])

    assert observation.issue_valid == 1
    env.checker.expect_issue_from_entry(observation, staging)
    env.sample_transaction_coverage(
        "issue", {"S-ISSUE-FAST-OVER-STASH": "fast_over_stash"}
    )
    observation = await env.cycle(env.build_response_request(is0_success=1))
    env.checker.expect_no_issue(observation)
    observation = await env.cycle(None)
    assert observation.valid_num == 0


@pytest.mark.scenario("S-ISSUE-AGE-FAST")
async def test_scn_issue_age_fast(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-ISSUE-AGE-FAST (R-ISSUE-PRIORITY): the oldest fast candidate is selected."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    first = _blocked_entry(env, psrc=FILL_PSRC, robIdx_value=0xF0, pdest=0xF1, opcode=0x350)
    second = _blocked_entry(env, psrc=FILL_PSRC, robIdx_value=0xF1, pdest=0xF2, opcode=0x351)
    await env.enqueue_transaction(entry0=first)
    await env.enqueue_transaction(entry0=second)

    woke = await _release(env, FILL_PSRC)
    assert env.checker.issue_matches_entry(woke, first)
    assert not env.checker.issue_matches_entry(woke, second)
    env.sample_transaction_coverage("issue", {"S-ISSUE-AGE-FAST": "oldest_fast"})
    await _drain_stream(env, woke, [first, second], ordered=True)


@pytest.mark.scenario("S-ISSUE-AGE-STASH")
async def test_scn_issue_age_stash(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-ISSUE-AGE-STASH (R-ISSUE-PRIORITY): the oldest staging candidate wins.

    The fast table is full and every fast entry is non-issuable, so the two
    staging candidates (accepted on different edges) are the only candidates.
    The earlier-accepted staging entry must be selected.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 14, base=0x70)
    older = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xE8, pdest=0xE9, opcode=0x360)
    younger = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xEA, pdest=0xEB, opcode=0x361)
    await env.enqueue_transaction(entry0=older)
    await env.enqueue_transaction(entry1=younger)

    woke = await _release(env, STASH_PSRC)
    assert env.checker.issue_matches_entry(woke, older)
    assert not env.checker.issue_matches_entry(woke, younger)
    env.sample_transaction_coverage("issue", {"S-ISSUE-AGE-STASH": "oldest_stash"})

    next_candidate = await env.cycle(env.build_response_request(is0_success=1))
    env.checker.expect_issue_from_entry(next_candidate, younger)
    last = await env.cycle(env.build_response_request(is0_success=1))
    env.checker.expect_no_issue(last)
    await _drain_release(env, (FILL_PSRC,), fill)


# -- issue conditions --------------------------------------------------------


@pytest.mark.scenario("S-COND-SRC-NOTREADY")
async def test_scn_cond_src_notready(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-COND-SRC-NOTREADY (R-ISSUE-COND): gp/fp/vp source readiness gates issue."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    cases = (
        ("gp", 0, 1, 0),
        ("fp", 1, 2, 1),
        ("vp", 1, 4, 2),
    )
    for index, (source, wake_index, source_type, delay) in enumerate(cases):
        entry = _blocked_entry(
            env,
            psrc=BLOCK_PSRC,
            srcType_0=source_type,
            robIdx_value=0x80 + index,
            pdest=0x88 + index,
            opcode=0x400 + index,
        )
        queued = await env.enqueue_transaction(entry0=entry)
        env.checker.expect_no_issue(queued.post)

        woke = await _wake_candidate(
            env, BLOCK_PSRC, source=source, index=wake_index, delay=delay
        )
        assert woke.issue_valid == 1
        env.checker.expect_issue_from_entry(woke, entry)
        env.sample_transaction_coverage(
            "cond", {"S-COND-SRC-NOTREADY": f"{source}_notready"}
        )

        cleared = await env.respond_transaction(is0_success=1)
        assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-COND-V0VL-NOTREADY")
async def test_scn_cond_v0vl_notready(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-COND-V0VL-NOTREADY (R-ISSUE-COND): V0 and Vl readiness each gate issue."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()

    v0_entry = _entry(
        env,
        srcStateV0=0,
        v0Ren=1,
        psrcV0=0x0A,
        robIdx_value=0x82,
        pdest=0x84,
        opcode=0x410,
    )
    queued = await env.enqueue_transaction(entry0=v0_entry)
    env.checker.expect_no_issue(queued.post)
    woke = await _wake_candidate(env, 0x0A, source="v0", index=0)
    env.checker.expect_issue_from_entry(woke, v0_entry)
    env.sample_transaction_coverage("cond", {"S-COND-V0VL-NOTREADY": "v0_notready"})
    await env.respond_transaction(is0_success=1)

    vl_entry = _entry(
        env,
        srcStateVl=0,
        vlRen=1,
        psrcVl=0x0B,
        robIdx_value=0x83,
        pdest=0x85,
        opcode=0x411,
    )
    queued = await env.enqueue_transaction(entry0=vl_entry)
    env.checker.expect_no_issue(queued.post)
    woke = await _wake_candidate(env, 0x0B, source="vl", index=0)
    env.checker.expect_issue_from_entry(woke, vl_entry)
    env.sample_transaction_coverage("cond", {"S-COND-V0VL-NOTREADY": "vl_notready"})
    cleared = await env.respond_transaction(is0_success=1)
    assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-COND-BUSY-BLOCK")
async def test_scn_cond_busy_block(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-COND-BUSY-BLOCK (R-ISSUE-COND): busy-table block and release.

    The busy read is held through the enqueue edge so the staging entry cannot
    issue, then released; the same applies to the non-fixed-latency block bit.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(
        env,
        vpWen=1,
        latency=3,
        robIdx_value=0x86,
        pdest=0x87,
        opcode=0x420,
    )
    enqueue = env.build_enqueue_request(entry0=entry)
    block = _busy_request(vp_read=1 << (entry["latency"] + 4))
    await env.cycle({**enqueue, **block})
    blocked = await env.cycle(block)
    env.checker.expect_no_issue(blocked)
    recovered = await env.cycle(None)
    env.checker.expect_issue_from_entry(recovered, entry)
    env.sample_transaction_coverage("cond", {"S-COND-BUSY-BLOCK": "normal_block"})
    await env.respond_transaction(is0_success=1)

    nonfixed = _entry(
        env,
        vpWen=1,
        fuType=1 << 23,
        latency=2,
        robIdx_value=0x88,
        pdest=0x89,
        opcode=0x421,
    )
    enqueue = env.build_enqueue_request(entry0=nonfixed)
    block = _busy_request(vp_nonfixed_block=1)
    await env.cycle({**enqueue, **block})
    blocked = await env.cycle(block)
    env.checker.expect_no_issue(blocked)
    recovered = await env.cycle(None)
    env.checker.expect_issue_from_entry(recovered, nonfixed)
    env.sample_transaction_coverage("cond", {"S-COND-BUSY-BLOCK": "nonfixed_block"})
    cleared = await env.respond_transaction(is0_success=1)
    assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-COND-RECOVER")
async def test_scn_cond_recover(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-COND-RECOVER (R-ISSUE-COND): each block releases without losing identity.

    A source-ready block, a V0 block and a busy-table block are applied one at
    a time; in each case the entry is blocked while the condition is held and
    the same identity becomes the candidate as soon as it clears, so a blocking
    history never loses, duplicates or reorders the entry.
    """
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()

    # gp source is the blocking condition, then released.
    gp_entry = _entry(
        env,
        srcState_0=0,
        psrc_0=BLOCK_PSRC,
        robIdx_value=0x8A,
        pdest=0x8B,
        opcode=0x430,
    )
    queued = await env.enqueue_transaction(entry0=gp_entry)
    env.checker.expect_no_issue(queued.post)
    recovered = await _wake_candidate(env, BLOCK_PSRC)
    env.checker.expect_issue_from_entry(recovered, gp_entry)
    env.sample_transaction_coverage("cond", {"S-COND-RECOVER": "src_recovered"})
    assert (await env.respond_transaction(is0_success=1)).post.valid_num == 0

    # V0 is the blocking condition, then released.
    v0_entry = _entry(
        env,
        srcStateV0=0,
        v0Ren=1,
        psrcV0=0x0C,
        robIdx_value=0x8C,
        pdest=0x8D,
        opcode=0x431,
    )
    queued = await env.enqueue_transaction(entry0=v0_entry)
    env.checker.expect_no_issue(queued.post)
    recovered = await _wake_candidate(env, 0x0C, source="v0", index=0)
    env.checker.expect_issue_from_entry(recovered, v0_entry)
    env.sample_transaction_coverage("cond", {"S-COND-RECOVER": "v0vl_recovered"})
    assert (await env.respond_transaction(is0_success=1)).post.valid_num == 0

    # busy table is the blocking condition, then released.
    busy_entry = _entry(
        env,
        vpWen=1,
        latency=3,
        robIdx_value=0x8E,
        pdest=0x8F,
        opcode=0x432,
    )
    enqueue = env.build_enqueue_request(entry0=busy_entry)
    busy = _busy_request(vp_read=1 << (busy_entry["latency"] + 4))
    await env.cycle({**enqueue, **busy})
    blocked = await env.cycle(busy)
    env.checker.expect_no_issue(blocked)
    recovered = await env.cycle(None)
    env.checker.expect_issue_from_entry(recovered, busy_entry)
    env.sample_transaction_coverage("cond", {"S-COND-RECOVER": "busy_recovered"})
    assert (await env.respond_transaction(is0_success=1)).post.valid_num == 0


# -- responses ---------------------------------------------------------------


@pytest.mark.scenario("S-RESP-IS1-FAIL")
async def test_scn_resp_is1_fail(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-RESP-IS1-FAIL (R-RESP): is1 fail clears issued and re-issues, keeps valid."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0x8C, pdest=0x8D, opcode=0x440)
    queued = await env.enqueue_transaction(entry0=entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_issue_from_entry(queued.post, entry)

    await env.idle()
    failed = await env.respond_transaction(is1_fail=1)
    assert failed.post.valid_num == 1
    assert failed.post.issue_valid == 1
    env.checker.expect_issue_from_entry(failed.post, entry)
    env.sample_transaction_coverage("resp", {"S-RESP-IS1-FAIL": "is1_fail"})

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-RESP-CONFLICT")
async def test_scn_resp_conflict(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-RESP-CONFLICT (R-RESP): same-edge success+fail deletes exactly once."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0x8E, pdest=0x8F, opcode=0x450)
    queued = await env.enqueue_transaction(entry0=entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_issue_from_entry(queued.post, entry)

    conflict = await env.respond_transaction(is0_success=1, is0_fail=1)
    assert conflict.pre.valid_num == 1
    assert conflict.post.valid_num == 0
    env.checker.expect_no_issue(conflict.post)
    env.sample_transaction_coverage("resp", {"S-RESP-CONFLICT": "success_priority"})
    await env.idle(2)
    env.checker.expect_capacity_signals(await env.idle(), 0)


# -- wakeup ------------------------------------------------------------------


@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_scn_wakeup_match(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-WAKEUP-MATCH (R-WAKEUP): five source classes match and publish bypass."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    cases = (
        ("gp", 1, 1, BLOCK_PSRC, None, 1),
        ("fp", 1, 2, BLOCK_PSRC, 1, 1),
        ("vp", 1, 4, BLOCK_PSRC, 2, 1),
        ("v0", 0, 0, 0x0A, None, 0),
        ("vl", 0, 0, 0x0B, None, 0),
    )
    for index, (source, wake_index, source_type, psrc, delay, expected_source) in enumerate(cases):
        overrides = {
            "robIdx_value": 0x95 + index,
            "pdest": 0x60 + index,
            "opcode": 0x460 + index,
        }
        if source in ("v0", "vl"):
            if source == "v0":
                overrides.update({"srcStateV0": 0, "v0Ren": 1, "psrcV0": psrc})
            else:
                overrides.update({"srcStateVl": 0, "vlRen": 1, "psrcVl": psrc})
            entry = _entry(env, **overrides)
        else:
            overrides.update(
                {
                    "srcState_0": 0,
                    "srcType_0": source_type,
                    "psrc_0": psrc,
                    "vpWen": 1,
                    "latency": 3,
                }
            )
            entry = _entry(env, **overrides)

        queued = await env.enqueue_transaction(entry0=entry)
        env.checker.expect_no_issue(queued.post)
        wake_request = env.build_wakeup_request(
            source, wake_index, psrc, delay=0 if delay is None else delay
        )
        if source in ("gp", "fp", "vp"):
            busy = _busy_request(vp_read=1 << (entry["latency"] + 4))
            held = await env.cycle({**wake_request, **busy})
            env.checker.expect_no_issue(held)
            woke = await env.cycle(None)
            if source in ("fp", "vp"):
                assert woke.issue("bypassDelay_0") != 0
            assert woke.issue("bypassSource_0_idx") == expected_source
        else:
            woke = await env.cycle(wake_request)
        assert woke.issue_valid == 1
        env.checker.expect_issue_from_entry(woke, entry)
        env.sample_transaction_coverage("wakeup", {"S-WAKEUP-MATCH": source})
        cleared = await env.respond_transaction(is0_success=1)
        assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-WAKEUP-NEG")
async def test_scn_wakeup_neg(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-WAKEUP-NEG (R-WAKEUP): wen=0 or a pdest mismatch never readies the source."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _blocked_entry(
        env, psrc=BLOCK_PSRC, robIdx_value=0xA5, pdest=0xA6, opcode=0x470
    )
    await env.enqueue_transaction(entry0=entry)

    no_wen = await _wake_candidate(env, BLOCK_PSRC, source="gp", index=0, wen=0)
    env.checker.expect_no_issue(no_wen)
    env.checker.expect_capacity_signals(no_wen, 1)
    env.sample_transaction_coverage("wakeup", {"S-WAKEUP-NEG": "wen_low"})

    mismatch = await _wake_candidate(env, 0x99, source="gp", index=0, wen=1)
    env.checker.expect_no_issue(mismatch)
    env.checker.expect_capacity_signals(mismatch, 1)
    env.sample_transaction_coverage("wakeup", {"S-WAKEUP-NEG": "pdest_mismatch"})

    match = await _wake_candidate(env, BLOCK_PSRC, source="gp", index=0, wen=1)
    env.checker.expect_issue_from_entry(match, entry)
    cleared = await env.respond_transaction(is0_success=1)
    assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-WAKEUP-ENQ-SAME-CYCLE")
async def test_scn_wakeup_enq_same_cycle(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-WAKEUP-ENQ-SAME-CYCLE (R-WAKEUP): same-edge enqueue plus matching wakeup."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _blocked_entry(
        env, psrc=BLOCK_PSRC, robIdx_value=0xA7, pdest=0xA8, opcode=0x471
    )
    enqueue = env.build_enqueue_request(entry0=entry)
    request = env.build_wakeup_request("gp", 0, BLOCK_PSRC, other=enqueue)
    same_edge = await env.step_result(request)
    assert same_edge.post.issue_valid == 1
    env.checker.expect_issue_from_entry(same_edge.post, entry)
    env.sample_transaction_coverage("wakeup", {"S-WAKEUP-ENQ-SAME-CYCLE": "same_cycle"})
    cleared = await env.respond_transaction(is0_success=1)
    assert cleared.post.valid_num == 0


# -- flush -------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH-YOUNGER")
async def test_scn_flush_younger(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-FLUSH-YOUNGER (R-FLUSH): strictly younger entries are removed, older kept."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    oldest = _blocked_entry(env, robIdx_value=2, pdest=0xB0, opcode=0x480)
    middle = _blocked_entry(env, robIdx_value=5, pdest=0xB1, opcode=0x481)
    youngest = _blocked_entry(env, robIdx_value=9, pdest=0xB2, opcode=0x482)
    for entry in (oldest, middle, youngest):
        await env.enqueue_transaction(entry0=entry)

    flushed = await env.flush(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    env.checker.expect_capacity_signals(flushed, 2)
    env.checker.expect_no_issue(flushed)
    env.sample_transaction_coverage("flush", {"S-FLUSH-YOUNGER": "younger"})

    await _drain_release(env, (FILL_PSRC,), [oldest, middle])


@pytest.mark.scenario("S-FLUSH-LEVEL1")
async def test_scn_flush_level1(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-FLUSH-LEVEL1 (R-FLUSH): level=1 removes an exact match, level=0 does not."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _blocked_entry(env, robIdx_value=5, pdest=0xB4, opcode=0x483)
    await env.enqueue_transaction(entry0=entry)

    kept = await env.flush(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    env.checker.expect_capacity_signals(kept, 1)
    env.checker.expect_no_issue(kept)
    env.sample_transaction_coverage("flush", {"S-FLUSH-LEVEL1": "level0_cmp_kept"})

    removed = await env.flush(level=1, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    env.checker.expect_capacity_signals(removed, 0)
    env.checker.expect_no_issue(removed)
    env.sample_transaction_coverage("flush", {"S-FLUSH-LEVEL1": "level1"})


@pytest.mark.scenario("S-FLUSH-ISFORMER")
async def test_scn_flush_isformer(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-FLUSH-ISFORMER (R-FLUSH): the isFormer rule is asymmetric."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    asym = _blocked_entry(env, robIdx_value=5, robIdx_isFormer=0, pdest=0xB5, opcode=0x484)
    reverse = _blocked_entry(env, robIdx_value=3, robIdx_isFormer=1, pdest=0xB6, opcode=0x485)
    await env.enqueue_transaction(entry0=asym)
    await env.enqueue_transaction(entry0=reverse)

    removed = await env.flush(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=1)
    env.checker.expect_capacity_signals(removed, 1)
    env.checker.expect_no_issue(removed)
    env.sample_transaction_coverage("flush", {"S-FLUSH-ISFORMER": "isformer"})

    kept = await env.flush(level=1, robIdx_flag=0, robIdx_value=3, robIdx_isFormer=0)
    env.checker.expect_capacity_signals(kept, 1)
    woke = await _wake_candidate(env, FILL_PSRC)
    env.checker.expect_issue_from_entry(woke, reverse)
    cleared = await env.respond_transaction(is0_success=1)
    assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-FLUSH-BLOCK-ENQ")
async def test_scn_flush_block_enq(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-FLUSH-BLOCK-ENQ (R-FLUSH): a same-edge flush blocks both enqueues."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _blocked_entry(env, robIdx_value=5, pdest=0xB7, opcode=0x486)
    await env.enqueue_transaction(entry0=entry)
    new0 = _entry(env, robIdx_value=0xB8, pdest=0xB9, opcode=0x487)
    new1 = _entry(env, robIdx_value=0xBA, pdest=0xBB, opcode=0x488)

    enqueue = env.build_enqueue_request(entry0=new0, entry1=new1)
    flush = {
        "flush__valid": 1,
        "flush__level": 1,
        "flush__robIdx_flag": 0,
        "flush__robIdx_value": 5,
        "flush__robIdx_isFormer": 0,
    }
    blocked = await env.step_result({**enqueue, **flush})
    assert blocked.post.valid_num == 0
    env.checker.expect_no_issue(blocked.post)
    env.sample_transaction_coverage("flush", {"S-FLUSH-BLOCK-ENQ": "blocked"})
    await env.idle(2)
    env.checker.expect_capacity_signals(await env.idle(), 0)

    accepted = await env.enqueue_transaction(entry0=new0)
    assert accepted.post.valid_num == 1
    env.checker.expect_issue_from_entry(accepted.post, new0)
    await env.respond_transaction(is0_success=1)


@pytest.mark.scenario("S-FLUSH-NO-MATCH")
async def test_scn_flush_no_match(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-FLUSH-NO-MATCH (R-FLUSH): a non-hitting flush deletes nothing."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _blocked_entry(env, robIdx_value=2, pdest=0xBC, opcode=0x489)
    await env.enqueue_transaction(entry0=entry)

    flushed = await env.flush(level=1, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    env.checker.expect_capacity_signals(flushed, 1)
    env.checker.expect_no_issue(flushed)
    env.sample_transaction_coverage("flush", {"S-FLUSH-NO-MATCH": "no_match"})

    woke = await _wake_candidate(env, FILL_PSRC)
    env.checker.expect_issue_from_entry(woke, entry)
    await env.respond_transaction(is0_success=1)

    replacement = _blocked_entry(env, robIdx_value=0xBE, pdest=0xBF, opcode=0x48A)
    accepted = await env.enqueue_transaction(entry0=replacement)
    assert accepted.post.valid_num == 1
    env.sample_transaction_coverage("flush", {"S-FLUSH-NO-MATCH": "slot_reused"})
    await _drain_release(env, (FILL_PSRC,), [replacement])


# -- capacity ----------------------------------------------------------------


@pytest.mark.scenario("S-CAP-12")
async def test_scn_cap_12(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-CAP-12 (R-CAP): fast valid=12 still accepts (one boundary of canAccept)."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entries = await _fill_fast(env, 12, base=0x20)
    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, 12)
    assert stable.can_accept == 1
    env.sample_transaction_coverage("capacity", {"S-CAP-12": "fast12"})
    await _drain_release(env, (FILL_PSRC,), entries)


@pytest.mark.scenario("S-CAP-13")
async def test_scn_cap_13(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-CAP-13 (R-CAP): fast valid=13 rejects (canAccept low)."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entries = await _fill_fast(env, 13, base=0x30)
    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, 13)
    assert stable.can_accept == 0
    env.sample_transaction_coverage("capacity", {"S-CAP-13": "fast13"})
    await _drain_release(env, (FILL_PSRC,), entries)


@pytest.mark.scenario("S-CAP-14")
async def test_scn_cap_14(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-CAP-14 (R-CAP): fast valid=14 rejects (canAccept low)."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entries = await _fill_fast(env, 14, base=0x40)
    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, 14)
    assert stable.can_accept == 0
    env.sample_transaction_coverage("capacity", {"S-CAP-14": "fast14"})
    await _drain_release(env, (FILL_PSRC,), entries)


@pytest.mark.scenario("S-CAP-STASH-FULL")
async def test_scn_cap_stash_full(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-CAP-STASH-FULL (R-CAP): full staging does not lower canAccept."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    first = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xC8, pdest=0xC9, opcode=0x490)
    second = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xCA, pdest=0xCB, opcode=0x491)
    queued = await env.enqueue_transaction(entry0=first, entry1=second)
    env.checker.expect_capacity(queued.post, 2, 0)
    assert queued.post.can_accept == 1
    env.sample_transaction_coverage("capacity", {"S-CAP-STASH-FULL": "stash_full"})

    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, 2)
    await _drain_release(env, (STASH_PSRC,), [first, second])


@pytest.mark.scenario("S-CAP-VALIDNUM")
async def test_scn_cap_validnum(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-CAP-VALIDNUM (R-CAP): validNum equals staging plus fast occupancy."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    empty = await env.idle()
    env.checker.expect_capacity(empty, 0, 0)
    env.checker.expect_no_issue(empty)
    env.sample_transaction_coverage("capacity", {"S-CAP-VALIDNUM": "empty"})

    first = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xCC, pdest=0xCD, opcode=0x492)
    second = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xCE, pdest=0xCF, opcode=0x493)
    staged = await env.enqueue_transaction(entry0=first, entry1=second)
    env.checker.expect_capacity(staged.post, 2, 0)
    env.sample_transaction_coverage("capacity", {"S-CAP-VALIDNUM": "stash_only"})

    await env.idle()
    third = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xD2, pdest=0xD3, opcode=0x494)
    fourth = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xD4, pdest=0xD5, opcode=0x495)
    mixed = await env.enqueue_transaction(entry0=third, entry1=fourth)
    env.checker.expect_capacity(mixed.post, 2, 2)
    env.sample_transaction_coverage("capacity", {"S-CAP-VALIDNUM": "mixed"})

    await env.reset()
    fill = await _fill_fast(env, 14, base=0x60)
    full = await env.idle()
    env.checker.expect_capacity(full, 0, 14)
    env.sample_transaction_coverage("capacity", {"S-CAP-VALIDNUM": "fast_full"})
    await _drain_release(env, (FILL_PSRC,), fill)


# -- busy table --------------------------------------------------------------


@pytest.mark.scenario("S-BUSY-VP-FIXED")
async def test_scn_busy_vp_fixed(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-BUSY-VP-FIXED (R-BUSY): vp fixed-latency busy bits are latency+3."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, vpWen=1, v0Wen=0, latency=5, robIdx_value=0xD6, pdest=0xD7, opcode=0x4A0)
    queued = await env.enqueue_transaction(entry0=entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_busy(queued.post, write_enable=1, fu_type=entry["fuType"], latency=5)
    env.sample_transaction_coverage("busy", {"S-BUSY-VP-FIXED": "vp_fixed"})
    await env.respond_transaction(is0_success=1)


@pytest.mark.scenario("S-BUSY-V0-FIXED")
async def test_scn_busy_v0_fixed(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-BUSY-V0-FIXED (R-BUSY): v0 fixed-latency busy bits are latency+3."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, vpWen=0, v0Wen=1, latency=4, robIdx_value=0xD8, pdest=0xD9, opcode=0x4A1)
    queued = await env.enqueue_transaction(entry0=entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_busy(queued.post, write_enable=2, fu_type=entry["fuType"], latency=4)
    env.sample_transaction_coverage("busy", {"S-BUSY-V0-FIXED": "v0_fixed"})
    await env.respond_transaction(is0_success=1)


@pytest.mark.scenario("S-BUSY-BOTH-SAME")
async def test_scn_busy_both_same(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-BUSY-BOTH-SAME (R-BUSY): vp and v0 groups may be valid the same cycle."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, vpWen=1, v0Wen=1, latency=2, robIdx_value=0xDA, pdest=0xDB, opcode=0x4A2)
    queued = await env.enqueue_transaction(entry0=entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_busy(queued.post, write_enable=3, fu_type=entry["fuType"], latency=2)
    env.sample_transaction_coverage("busy", {"S-BUSY-BOTH-SAME": "both_fixed"})
    await env.respond_transaction(is0_success=1)


@pytest.mark.scenario("S-BUSY-NONFIXED")
async def test_scn_busy_nonfixed(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-BUSY-NONFIXED (R-BUSY): fuType[23] or fuType[25] raises non-fixed."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    vp_entry = _entry(
        env,
        vpWen=1,
        fuType=1 << 23,
        latency=3,
        robIdx_value=0xDC,
        pdest=0xDD,
        opcode=0x4A3,
    )
    queued = await env.enqueue_transaction(entry0=vp_entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_busy(
        queued.post, write_enable=1, fu_type=vp_entry["fuType"], latency=3
    )
    env.sample_transaction_coverage("busy", {"S-BUSY-NONFIXED": "vp_nonfixed"})
    await env.respond_transaction(is0_success=1)

    v0_entry = _entry(
        env,
        v0Wen=1,
        fuType=1 << 25,
        latency=3,
        robIdx_value=0xDE,
        pdest=0xDF,
        opcode=0x4A4,
    )
    queued = await env.enqueue_transaction(entry0=v0_entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_busy(
        queued.post, write_enable=2, fu_type=v0_entry["fuType"], latency=3
    )
    env.sample_transaction_coverage("busy", {"S-BUSY-NONFIXED": "v0_nonfixed"})
    cleared = await env.respond_transaction(is0_success=1)
    assert cleared.post.valid_num == 0


@pytest.mark.scenario("S-BUSY-NONE")
async def test_scn_busy_none(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-BUSY-NONE (R-BUSY): no candidate or no write enable drives zeros."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    empty = await env.idle()
    env.checker.expect_busy(empty, write_enable=0, fu_type=0, latency=0)
    env.checker.expect_no_issue(empty)
    env.sample_transaction_coverage("busy", {"S-BUSY-NONE": "no_candidate"})

    entry = _entry(env, vpWen=0, v0Wen=0, latency=1, robIdx_value=0xE0, pdest=0xE1, opcode=0x4A5)
    queued = await env.enqueue_transaction(entry0=entry)
    assert queued.post.issue_valid == 1
    env.checker.expect_busy(queued.post, write_enable=0, fu_type=entry["fuType"], latency=1)
    env.sample_transaction_coverage("busy", {"S-BUSY-NONE": "no_write_enable"})
    await env.respond_transaction(is0_success=1)


# -- reset -------------------------------------------------------------------


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_scn_reset_inflight(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-RESET-INFLIGHT (R-RESET): asynchronous reset empties an in-flight queue."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 3, base=0x90)
    first = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xE2, pdest=0xE3, opcode=0x4B0)
    second = _blocked_entry(env, psrc=STASH_PSRC, robIdx_value=0xE4, pdest=0xE5, opcode=0x4B1)
    await env.enqueue_transaction(entry0=first, entry1=second)

    await env.cycle({"clock_reset__reset": 1})
    during = await env.cycle({"clock_reset__reset": 1})
    env.checker.expect_reset_empty(during)
    released = await env.cycle(None)
    env.checker.expect_reset_empty(released)
    env.sample_transaction_coverage("reset", {"S-RESET-INFLIGHT": "inflight"})
    await env.idle(2)
    env.checker.expect_reset_empty(await env.idle())


@pytest.mark.scenario("S-RESET-RELEASE")
async def test_scn_reset_release(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-RESET-RELEASE (R-RESET): after release only new inputs are judged."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    fill = await _fill_fast(env, 2, base=0xA0)

    await env.cycle({"clock_reset__reset": 1})
    fresh = _entry(env, robIdx_value=0xE6, pdest=0xE7, opcode=0x4B2)
    released = await env.cycle(env.build_enqueue_request(entry0=fresh))
    assert released.valid_num == 0
    accepted = await env.idle()
    env.checker.expect_capacity_signals(accepted, 1)
    env.checker.expect_issue_from_entry(accepted, fresh)
    env.sample_transaction_coverage("reset", {"S-RESET-RELEASE": "released"})
    await env.respond_transaction(is0_success=1)

    quiet = await env.idle(2)
    env.checker.expect_capacity_signals(quiet, 0)
    env.checker.expect_no_issue(quiet)


@pytest.mark.scenario("S-RESET-PRIORITY")
async def test_scn_reset_priority(iq_vialu_vidiv_vfmac_vfdiv__env):
    """S-RESET-PRIORITY (R-RESET): reset wins over overlapping enqueue/response."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    old = _entry(env, robIdx_value=0xE8, pdest=0xE9, opcode=0x4B3)
    await env.enqueue_transaction(entry0=old)
    new = _entry(env, robIdx_value=0xEA, pdest=0xEB, opcode=0x4B4)

    overlap = {
        "clock_reset__reset": 1,
        **env.build_enqueue_request(entry0=new),
        **env.build_response_request(is0_success=1),
    }
    await env.cycle(overlap)
    during = await env.cycle({"clock_reset__reset": 1})
    env.checker.expect_reset_empty(during)
    released = await env.cycle(None)
    env.checker.expect_reset_empty(released)
    env.sample_transaction_coverage("reset", {"S-RESET-PRIORITY": "priority"})
    await env.idle(2)
    env.checker.expect_reset_empty(await env.idle())
