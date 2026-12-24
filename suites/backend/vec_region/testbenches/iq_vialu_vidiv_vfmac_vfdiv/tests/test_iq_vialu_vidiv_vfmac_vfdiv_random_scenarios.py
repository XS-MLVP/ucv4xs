"""Constrained-random functional cases for the active IssueQueue scenarios.

Every draw comes from :class:`random.Random` seeded exclusively from the run
seed the root fixture passes to the native DUT.  The tests take the project
``native_seed`` fixture, assert it equals ``getattr(env, "dut").ut_run_seed`` and derive a
per-case stream from it, so a signed run receipt plus the nodeid reproduces the
exact input history.  Each case still builds its expected value from the
enqueue request, the acceptance/age history, the ROB circular order, the
response-slot phase or the published capacity/busy formula; no case reads DUT
internal state or derives expected from the observed output.
"""

import random

import pytest

pytestmark = [pytest.mark.random]


FILL_PSRC = 0x22
STASH_PSRC = 0x33


def _run_seed(env, native_seed):
    """Return the seed actually handed to the native DUT for this case."""
    dut_seed = getattr(getattr(env, "dut"), "ut_run_seed", None)
    assert isinstance(native_seed, int) and native_seed > 0
    assert dut_seed == native_seed, (
        "native DUT seed must match the project seed fixture: "
        f"dut={dut_seed!r} fixture={native_seed!r}"
    )
    return native_seed


def _rng(env, native_seed, salt):
    return random.Random((_run_seed(env, native_seed) ^ (salt * 0x9E3779B1)) & 0x7FFFFFFF)


def _rand_entry(env, rng, **overrides):
    """Build one complete legal payload from constrained random field draws."""
    values = {
        "fuType": rng.randrange(0x1000),
        "opcode": rng.randrange(0x1000),
        "robIdx_flag": rng.randrange(2),
        "robIdx_value": rng.randrange(256),
        "robIdx_isFormer": rng.randrange(2),
        "uopIdx": rng.randrange(8),
        "psrc_0": rng.randrange(256),
        "psrc_1": rng.randrange(256),
        "psrc_2": rng.randrange(256),
        "pdest": rng.randrange(256),
        "pdestV0": rng.randrange(32),
        "latency": rng.randrange(1, 8),
        "srcType_0": rng.randrange(8),
        "srcType_1": rng.randrange(8),
        "srcType_2": rng.randrange(8),
        "selImm": rng.randrange(16),
        "imm": rng.randrange(32),
    }
    values.update(overrides)
    return env.make_entry(**values)


def _blocked_entry(env, rng, psrc, **overrides):
    values = {"srcState_0": 0, "psrc_0": psrc, "srcType_0": 1}
    values.update(overrides)
    return _rand_entry(env, rng, **values)


async def _fill_fast(env, rng, count, *, base, psrc=FILL_PSRC):
    """Accept ``count`` source-blocked entries and let them transfer to fast."""
    entries = []
    for index in range(count):
        entry = _blocked_entry(
            env,
            rng,
            psrc,
            robIdx_flag=0,
            robIdx_isFormer=0,
            robIdx_value=(base + index) & 0xFF,
            uopIdx=index % 8,
            pdest=(base + 0x40 + index) & 0xFF,
            opcode=(0x100 + index) & 0xFFF,
            latency=1 + index % 7,
        )
        outcome = await env.enqueue_transaction(entry0=entry)
        assert outcome.occupancy_delta == 1
        env.checker.expect_no_issue(outcome.post)
        entries.append(entry)
    return entries


async def _issue_single(env, rng):
    entry = _rand_entry(env, rng)
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.occupancy_delta == 1
    assert outcome.post.issue_valid == 1
    env.checker.expect_issue_from_entry(outcome.post, entry)
    return entry


async def _release(env, *psrcs):
    request = None
    for index, psrc in enumerate(psrcs):
        request = env.build_wakeup_request("gp", index, psrc, other=request)
    return await env.cycle(request)


async def _drain_unordered(env, observation, expected_entries):
    remaining = list(expected_entries)
    while remaining:
        assert observation.issue_valid == 1, "expected a candidate to issue"
        matched = [
            entry
            for entry in remaining
            if env.checker.issue_matches_entry(observation, entry)
        ]
        assert len(matched) == 1, "issued identity must match exactly one remaining entry"
        remaining.remove(matched[0])
        observation = await env.cycle(env.build_response_request(is0_success=1))
    env.checker.expect_no_issue(observation)
    settled = await env.cycle(None)
    assert settled.valid_num == 0
    return observation


@pytest.mark.scenario("S-ENQ-DUAL")
async def test_random_enq_dual_identity(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-ENQ-DUAL: random same-edge identities are both accepted and never swap."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 1)
    await env.reset()
    first = _rand_entry(env, rng)
    second = _rand_entry(
        env,
        rng,
        robIdx_value=(first["robIdx_value"] + 1 + rng.randrange(255)) & 0xFF,
        pdest=(first["pdest"] + 1 + rng.randrange(255)) & 0xFF,
        uopIdx=(first["uopIdx"] + 1) % 8,
        opcode=(first["opcode"] + 1) & 0xFFF,
    )

    outcome = await env.enqueue_transaction(entry0=first, entry1=second)
    assert outcome.valid_num_before == 0
    assert outcome.valid_num_after == 2
    assert outcome.occupancy_delta == 2

    first_issue = outcome.post
    assert first_issue.issue_valid == 1
    matched = [
        entry
        for entry in (first, second)
        if env.checker.issue_matches_entry(first_issue, entry)
    ]
    assert len(matched) == 1, "the issue identity must match exactly one accepted entry"
    issued = matched[0]
    remaining = second if issued is first else first
    env.checker.expect_issue_from_entry(first_issue, issued)

    cleared = await env.respond_transaction(is0_success=1)
    remaining_issue = next(
        (snapshot for snapshot in (cleared.pre, cleared.post) if snapshot.issue_valid == 1),
        None,
    )
    assert remaining_issue is not None, "the remaining entry must become the candidate"
    env.checker.expect_issue_from_entry(remaining_issue, remaining)

    done = await env.respond_transaction(is1_success=1)
    env.checker.expect_capacity_signals(done.post, 0)
    env.checker.expect_no_issue(done.post)


@pytest.mark.scenario("S-ENQ-PAYLOAD-MAP")
async def test_random_payload_route(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-ENQ-PAYLOAD-MAP: random ren/imm/immType routing matches the declared map."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 2)
    await env.reset()
    entry = _rand_entry(
        env,
        rng,
        v0Ren=rng.randrange(2),
        vlRen=rng.randrange(2),
        psrcV0=rng.randrange(32),
        psrcVl=rng.randrange(32),
    )
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.occupancy_delta == 1
    assert outcome.post.issue_valid == 1

    expected = {
        "imm": entry["imm"] & 0x1F,
        "immType": entry["selImm"] & 0xF,
        "v0Ren": entry["v0Ren"] & 1,
        "psrcV0": entry["psrcV0"],
        "vlRen": entry["vlRen"] & 1,
        "psrcVl": entry["psrcVl"],
    }
    identity = {
        "imm": expected["imm"],
        "immType": expected["immType"],
        "psrcV0_valid": expected["v0Ren"],
        "psrcV0_bits": expected["psrcV0"],
        "psrcVl_valid": expected["vlRen"],
        "psrcVl_bits": expected["psrcVl"],
    }
    for index in range(3):
        src_type = entry[f"srcType_{index}"]
        identity[f"gpRen_{index}"] = (src_type >> 0) & 1
        identity[f"fpRen_{index}"] = (src_type >> 1) & 1
        identity[f"vpRen_{index}"] = (src_type >> 2) & 1
    env.checker.expect_issue_identity(outcome.post, identity)

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-XFER-TWO-FREE")
async def test_random_xfer_two_free(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-XFER-TWO-FREE: random free-slot count transfers both staging entries."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 3)
    await env.reset()
    count = rng.randrange(0, 7)
    fill = await _fill_fast(env, rng, count, base=rng.randrange(0x00, 0x60))
    await env.idle()

    first = _blocked_entry(
        env,
        rng,
        STASH_PSRC,
        robIdx_flag=0,
        robIdx_isFormer=0,
        robIdx_value=0xF0,
        uopIdx=0,
        pdest=0xE0,
        opcode=0x700,
        latency=1,
    )
    second = _blocked_entry(
        env,
        rng,
        STASH_PSRC,
        robIdx_flag=0,
        robIdx_isFormer=0,
        robIdx_value=0xF1,
        uopIdx=1,
        pdest=0xE1,
        opcode=0x701,
        latency=2,
    )
    queued = await env.enqueue_transaction(entry0=first, entry1=second)
    assert queued.post.valid_num == count + 2
    env.checker.expect_capacity(queued.post, 2, count)
    assert queued.post.can_accept == 1, "free fast slots still accept at the enqueue edge"

    stable = await env.idle()
    env.checker.expect_capacity(stable, 0, count + 2)
    env.checker.expect_no_issue(stable)

    observation = await _release(env, FILL_PSRC, STASH_PSRC)
    await _drain_unordered(env, observation, fill + [first, second])


@pytest.mark.scenario("S-ISSUE-AGE-FAST")
async def test_random_issue_age_fast(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-ISSUE-AGE-FAST: the oldest fast candidate wins a random-sized group."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 4)
    await env.reset()
    count = rng.randrange(2, 5)
    entries = await _fill_fast(env, rng, count, base=rng.randrange(0x00, 0x50))

    observation = await _release(env, FILL_PSRC)
    for entry in entries:
        assert env.checker.issue_matches_entry(observation, entry), (
            "accepted order must be the oldest-first issue order"
        )
        observation = await env.cycle(env.build_response_request(is0_success=1))
    env.checker.expect_no_issue(observation)
    settled = await env.cycle(None)
    assert settled.valid_num == 0


@pytest.mark.scenario("S-RESP-IS0-SUCCESS")
async def test_random_resp_is0_success(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-RESP-IS0-SUCCESS: is0 success deletes the randomly chosen entry once."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 5)
    await env.reset()
    await _issue_single(env, rng)

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)
    quiet = await env.idle(2)
    env.checker.expect_capacity_signals(quiet, 0)
    env.checker.expect_no_issue(quiet)


@pytest.mark.scenario("S-RESP-IS0-FAIL")
async def test_random_resp_is0_fail(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-RESP-IS0-FAIL: is0 fail clears issued and the same identity re-issues."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 6)
    await env.reset()
    entry = await _issue_single(env, rng)

    failed = await env.respond_transaction(is0_fail=1)
    assert failed.post.valid_num == 1
    assert failed.post.issue_valid == 1
    env.checker.expect_issue_from_entry(failed.post, entry)

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-RESP-IS1-SUCCESS")
async def test_random_resp_is1_success(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-RESP-IS1-SUCCESS: is1 success matches the slot one cycle after is0."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 7)
    await env.reset()
    await _issue_single(env, rng)

    one_cycle = await env.idle()
    env.checker.expect_no_issue(one_cycle)
    env.checker.expect_capacity_signals(one_cycle, 1)

    cleared = await env.respond_transaction(is1_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-RESP-IS1-FAIL")
async def test_random_resp_is1_fail(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-RESP-IS1-FAIL: is1 fail keeps the entry and it re-issues unchanged."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 8)
    await env.reset()
    entry = await _issue_single(env, rng)

    await env.idle()
    failed = await env.respond_transaction(is1_fail=1)
    assert failed.post.valid_num == 1
    assert failed.post.issue_valid == 1
    env.checker.expect_issue_from_entry(failed.post, entry)

    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 0)
    env.checker.expect_no_issue(cleared.post)


@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_random_wakeup_match(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-WAKEUP-MATCH: random source/pdest wakeups ready the matching candidate."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 9)
    await env.reset()
    sources = ["gp", "fp", "vp", "v0", "vl"]
    rng.shuffle(sources)

    for index, source in enumerate(sources):
        overrides = {
            "robIdx_flag": 0,
            "robIdx_value": 0x80 + index,
            "robIdx_isFormer": 0,
            "uopIdx": index % 8,
            "pdest": 0x10 + index * 3,
            "opcode": 0x200 + index,
        }
        if source in ("gp", "fp", "vp"):
            width = 7 if source == "vp" else 8
            pdest = rng.randrange(1, (1 << width) - 1)
            latency = rng.randrange(1, 8)
            overrides.update(
                {
                    "srcState_0": 0,
                    "psrc_0": pdest,
                    "srcType_0": {"gp": 1, "fp": 2, "vp": 4}[source],
                    "vpWen": 1,
                    "latency": latency,
                }
            )
            entry = _rand_entry(env, rng, **overrides)
            queued = await env.enqueue_transaction(entry0=entry)
            env.checker.expect_no_issue(queued.post)

            delay = rng.randrange(1, 4) if source in ("fp", "vp") else 0
            limit = {"gp": 9, "fp": 7, "vp": 7}[source]
            wake = env.build_wakeup_request(
                source, rng.randrange(limit), pdest, delay=delay
            )
            busy = {"busy_in__vp_read": 1 << (latency + 4)}
            held = await env.cycle({**wake, **busy})
            env.checker.expect_no_issue(held)
            woke = await env.cycle(None)
        else:
            pdest = rng.randrange(1, 31)
            if source == "v0":
                overrides.update({"srcStateV0": 0, "v0Ren": 1, "psrcV0": pdest})
                wake = env.build_wakeup_request(
                    source, rng.randrange(7), pdest
                )
            else:
                overrides.update({"srcStateVl": 0, "vlRen": 1, "psrcVl": pdest})
                wake = env.build_wakeup_request(source, 0, pdest)
            entry = _rand_entry(env, rng, **overrides)
            queued = await env.enqueue_transaction(entry0=entry)
            env.checker.expect_no_issue(queued.post)
            woke = await env.cycle(wake)

        assert woke.issue_valid == 1
        env.checker.expect_issue_from_entry(woke, entry)
        cleared = await env.respond_transaction(is0_success=1)
        assert cleared.post.valid_num == 0


def _is_younger(entry, flush_flag, flush_value):
    different_bank = int(entry["robIdx_flag"]) != int(flush_flag)
    greater = int(entry["robIdx_value"]) > int(flush_value)
    return bool(different_bank ^ greater)


@pytest.mark.scenario("S-FLUSH-YOUNGER")
async def test_random_flush_younger(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-FLUSH-YOUNGER: a random ROB split deletes exactly the strictly younger set."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 10)
    await env.reset()
    flush_flag = rng.randrange(2)
    flush_value = rng.randrange(40, 216)
    count = rng.randrange(2, 5)
    entries = []
    for index in range(count):
        want_younger = index % 2 == 0
        entry_flag = rng.randrange(2)
        if entry_flag == flush_flag:
            low, high = (flush_value + 1, 255) if want_younger else (0, flush_value - 1)
        else:
            low, high = (0, flush_value - 1) if want_younger else (flush_value + 1, 255)
        value = rng.randrange(low, high + 1)
        entry = _blocked_entry(
            env,
            rng,
            FILL_PSRC,
            robIdx_flag=entry_flag,
            robIdx_value=value,
            robIdx_isFormer=0,
            uopIdx=index % 8,
            pdest=0x80 + index,
            opcode=0x300 + index,
            latency=1 + index % 7,
        )
        await env.enqueue_transaction(entry0=entry)
        entries.append(entry)
    await env.idle()

    flushed = await env.flush(
        level=0,
        robIdx_flag=flush_flag,
        robIdx_value=flush_value,
        robIdx_isFormer=0,
    )
    survivors = [
        entry for entry in entries if not _is_younger(entry, flush_flag, flush_value)
    ]
    env.checker.expect_capacity_signals(flushed, len(survivors))
    env.checker.expect_no_issue(flushed)

    observation = await _release(env, FILL_PSRC)
    await _drain_unordered(env, observation, survivors)


@pytest.mark.scenario("S-CAP-VALIDNUM")
async def test_random_capacity_combo(iq_vialu_vidiv_vfmac_vfdiv__env, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """S-CAP-VALIDNUM: random legal stash/fast mixes match the occupancy formula."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    rng = _rng(env, native_seed, 11)
    await env.reset()
    fast_count = rng.randrange(0, 14)
    stash_count = 0 if fast_count == 13 else rng.choice((0, 1, 2))
    fill = await _fill_fast(env, rng, fast_count, base=rng.randrange(0x00, 0x50))
    await env.idle()

    staged = []
    if stash_count:
        staged = [
            _blocked_entry(
                env,
                rng,
                STASH_PSRC,
                robIdx_flag=0,
                robIdx_isFormer=0,
                robIdx_value=0xE0 + index,
                uopIdx=index,
                pdest=0xC0 + index,
                opcode=0x500 + index,
                latency=1 + index,
            )
            for index in range(stash_count)
        ]
        queued = await env.enqueue_transaction(
            entry0=staged[0],
            entry1=staged[1] if stash_count == 2 else None,
        )
        assert queued.post.valid_num == fast_count + stash_count
        env.checker.expect_capacity(queued.post, stash_count, fast_count)
        settled = await env.idle()
        env.checker.expect_capacity(settled, 0, fast_count + stash_count)
    else:
        settled = await env.idle()
        env.checker.expect_capacity(settled, 0, fast_count)

    psrcs = (FILL_PSRC,) if not staged else (FILL_PSRC, STASH_PSRC)
    observation = await _release(env, *psrcs)
    await _drain_unordered(env, observation, fill + staged)
