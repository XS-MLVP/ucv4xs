"""Constrained-random functional cases on the real native DUT.

These cases supplement the directed scenario templates where the legal input,
history or combination space is large enough that a few hand-picked samples do
not exercise it: the per-item payload field combinations, the multi-item
enqueue history, the wakeup ``psrc``/``pdest`` value space (including the vp
7-bit and V0/Vl 5-bit widths) and the flush older/middle/younger ordering with
mixed ROB flags.

Every case drives the DUT only through the ``env`` transaction API and compares
each issued item against the caller-owned request expectation
(``expected_issued_fields``); no expected value is read back from the DUT.  The
random stream is derived from the managed run seed (``--toffee-ut-seed``) so a
re-run with the same seed reproduces the same stimulus while a different seed
changes it.  Selection-only cases (multiple simultaneously valid fast items)
leave the matched response window to the single-item response cases, matching
the deferred ``S-RESP-TIMING-MATRIX`` residual; they therefore do not call
``finish_transactions``.
"""

import random

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.env import IssueHandle


def _rng(request, salt):
    seed = request.config.getoption("toffee_ut_seed", default=None)
    base = seed if isinstance(seed, int) else 0
    return random.Random(base ^ salt)


def _vnum(snapshot):
    return int(snapshot.group("status")["validNum"])


def _deq_group(snapshot):
    return snapshot.group("deq_0")


def _deq_valid(snapshot):
    return int(_deq_group(snapshot)["valid"]) == 1


def _deq_key(snapshot):
    group = _deq_group(snapshot)
    return (int(group["robIdx_value"]), int(group["opcode"]))


def _request_key(request):
    payload = request.payload
    return (payload["robIdx_value"], payload["opcode"])


def _issue_handle(snapshot, index):
    return IssueHandle(
        snapshot=snapshot,
        index=index,
        fields={name: int(value) for name, value in _deq_group(snapshot).items()},
    )


def _issues_from(env, start):
    issues = []
    for index in range(start, env.monitor.count):
        snapshot = env.monitor.snapshots[index]
        if _deq_valid(snapshot):
            issues.append(_issue_handle(snapshot, index))
    return issues


async def _drive_until_issue(env, start, overrides, max_settle=8):
    await env.cycle(overrides)
    waited = 0
    while True:
        for index in range(start, env.monitor.count):
            snapshot = env.monitor.snapshots[index]
            if _deq_valid(snapshot):
                return _issue_handle(snapshot, index)
        if waited >= max_settle:
            break
        await env.idle(1)
        waited += 1
    raise AssertionError(
        f"no deq_0.valid within {max_settle} settle cycles after drive "
        f"(validNum={_vnum(env.monitor.last())})"
    )


async def _assert_no_issue(env, overrides, cycles=2, settle=2):
    start = env.monitor.count
    for _ in range(cycles):
        await env.cycle(overrides)
    for _ in range(settle):
        await env.idle(1)
    for index in range(start, env.monitor.count):
        if _deq_valid(env.monitor.snapshots[index]):
            raise AssertionError(
                f"unexpected issue {_deq_key(env.monitor.snapshots[index])} "
                f"at snapshot {index}"
            )
    return start


def _random_payload(rng, slot):
    """Return a legal, ready enqueue payload with a slot-unique identity."""

    src_type = [rng.randrange(0, 8) for _ in range(3)]
    psrc = [rng.randrange(0, 0x80) for _ in range(3)]
    return dict(
        opcode=0x100 + slot,
        robIdx_value=0x10 + slot,
        robIdx_flag=rng.randrange(0, 2),
        robIdx_isFormer=0,
        fuType=rng.randrange(0, 1 << 32),
        srcType_0=src_type[0],
        srcType_1=src_type[1],
        srcType_2=src_type[2],
        psrc_0=psrc[0],
        psrc_1=psrc[1],
        psrc_2=psrc[2],
        psrcV0=rng.randrange(0, 1 << 5),
        psrcVl=rng.randrange(0, 1 << 5),
        v0Ren=rng.randrange(0, 2),
        vlRen=rng.randrange(0, 2),
        pdest=rng.randrange(0, 1 << 8),
        pdestV0=rng.randrange(0, 1 << 5),
        imm=rng.randrange(0, 1 << 32),
        selImm=rng.randrange(0, 1 << 4),
        latency=rng.randrange(0, 1 << 3),
        chanelIdx=rng.randrange(0, 1 << 3),
        uopIdx=rng.randrange(0, 1 << 3),
        gpWen=rng.randrange(0, 2),
        fpWen=rng.randrange(0, 2),
        vpWen=rng.randrange(0, 2),
        v0Wen=rng.randrange(0, 2),
        fflagsWen=rng.randrange(0, 2),
        vxsatWen=rng.randrange(0, 2),
        vm=rng.randrange(0, 2),
        src12Rev=rng.randrange(0, 2),
        frm=rng.randrange(0, 1 << 3),
        vtype_illegal=rng.randrange(0, 2),
        vtype_vma=rng.randrange(0, 2),
        vtype_vta=rng.randrange(0, 2),
        vtype_vsew=rng.randrange(0, 1 << 3),
        vtype_vlmul=rng.randrange(0, 1 << 3),
        srcState_0=1,
        srcState_1=1,
        srcState_2=1,
        srcStateV0=1,
        srcStateVl=1,
    )


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-PAYLOAD-FIELDS")
@pytest.mark.scenario("S-ISSUE-OLDEST-FAST")
@pytest.mark.scenario("S-ISSUE-ONCE")
async def test_random_issue_payload_stream(iq_vialu_vimac_vmove_vfcvt_vfmac__env, request):
    """A random ready payload stream issues in accept order, once, field-exact."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    rng = _rng(request, 0xA11CE)
    await env.reset()
    count = rng.randint(1, 4)
    start = env.monitor.count
    handles = []
    for slot in range(count):
        req = env.make_request(0, **_random_payload(rng, slot))
        (handle,) = await env.offer(req)
        assert handle.accepted is True
        handles.append(handle)
    for _ in range(count + 2):
        await env.idle(1)

    by_key = {_request_key(handle.request): handle for handle in handles}
    accept_order = [key for key in by_key]
    seen = []
    issues = _issues_from(env, start)
    for issue in issues:
        key = (issue.fields["robIdx_value"], issue.fields["opcode"])
        assert key in by_key, f"unexpected issue identity {key}"
        assert key not in seen, f"identity {key} issued more than once"
        seen.append(key)
        handle = by_key[key]
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)

    assert len(seen) == count, f"expected {count} issues, saw {seen}"
    assert seen == accept_order, (
        f"fast items must issue oldest-first: {seen} != {accept_order}"
    )
    assert _vnum(env.monitor.last()) == count


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-DUAL")
@pytest.mark.scenario("S-ENQ-NO-MERGE-LEGAL")
async def test_random_enqueue_dual_no_merge(iq_vialu_vimac_vmove_vfcvt_vfmac__env, request):
    """Random single/dual-port enqueues issue each identity once with its payload."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    rng = _rng(request, 0xB0B)
    await env.reset()
    start = env.monitor.count
    handles = []
    slot = 0
    rounds = rng.randint(2, 3)
    for _ in range(rounds):
        ports = rng.sample([0, 1], rng.randint(1, 2))
        requests = []
        for port in ports:
            requests.append(env.make_request(port, **_random_payload(rng, slot)))
            slot += 1
        accepted = await env.offer(requests)
        assert all(handle.accepted for handle in accepted)
        handles.extend(accepted)
        await env.idle(1)
    for _ in range(len(handles) + 2):
        await env.idle(1)

    by_key = {_request_key(handle.request): handle for handle in handles}
    seen = set()
    for issue in _issues_from(env, start):
        key = (issue.fields["robIdx_value"], issue.fields["opcode"])
        assert key in by_key, f"unexpected issue identity {key}"
        assert key not in seen, f"identity {key} issued more than once (no-merge)"
        seen.add(key)
        handle = by_key[key]
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)

    assert seen == set(by_key), (
        f"missing accepted identities: {set(by_key) - seen}"
    )
    assert _vnum(env.monitor.last()) == len(handles)


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-SAME-CYCLE")
async def test_random_wakeup_same_cycle(iq_vialu_vimac_vmove_vfcvt_vfmac__env, request):
    """Random gp/fp wakeup values ready an item only on a matching pdest."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    rng = _rng(request, 0xC0FFEE)
    for _ in range(3):
        await env.reset()
        kind = rng.choice(["gp", "fp"])
        if kind == "gp":
            index = rng.randrange(0, 9)
            src_type = 0b001
        else:
            index = rng.randrange(0, 7)
            src_type = 0b010
        group = f"wakeup_{kind}_{index}"
        psrc = rng.randrange(0, 1 << 8)
        req = env.make_request(
            0,
            opcode=rng.randrange(0, 1 << 12),
            robIdx_value=rng.randrange(0, 1 << 8),
            srcType_0=src_type,
            psrc_0=psrc,
            srcState_0=0,
        )
        start = env.monitor.count
        (handle,) = await env.offer(req)
        assert handle.accepted is True
        mismatch = (psrc + 1) & 0xFF
        await _assert_no_issue(env, {group: {"wen": 1, "pdest": mismatch}}, cycles=2)
        issue = await _drive_until_issue(env, start, {group: {"wen": 1, "pdest": psrc}})
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        await env.respond_success(handle, channel="is1")
        env.finish_transactions()


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-VP-WIDTH")
async def test_random_wakeup_vp_width(iq_vialu_vimac_vmove_vfcvt_vfmac__env, request):
    """Random vp 7-bit psrc/pdest values match after zero extension; others do not."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    rng = _rng(request, 0x7D7)
    for _ in range(3):
        await env.reset()
        index = rng.randrange(0, 7)
        group = f"wakeup_vp_{index}"
        psrc = rng.randrange(0, 0x80)
        req = env.make_request(
            0,
            opcode=rng.randrange(0, 1 << 12),
            robIdx_value=rng.randrange(0, 1 << 8),
            srcType_2=0b100,
            psrc_2=psrc,
            srcState_2=0,
        )
        start = env.monitor.count
        (handle,) = await env.offer(req)
        assert handle.accepted is True
        mismatch = (psrc + 1) & 0x7F
        if mismatch == psrc:
            mismatch = (psrc + 2) & 0x7F
        await _assert_no_issue(env, {group: {"wen": 1, "pdest": mismatch}}, cycles=2)
        issue = await _drive_until_issue(env, start, {group: {"wen": 1, "pdest": psrc}})
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        await env.respond_success(handle, channel="is1")
        env.finish_transactions()


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-V0-VL")
async def test_random_wakeup_v0_vl(iq_vialu_vimac_vmove_vfcvt_vfmac__env, request):
    """Random V0 and Vl 5-bit matches ready their own source; mismatches do not."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    rng = _rng(request, 0x5A5A)
    for kind in ("v0", "vl"):
        await env.reset()
        psrc = rng.randrange(0, 1 << 5)
        if kind == "v0":
            index = rng.randrange(0, 7)
            group = f"wakeup_v0_{index}"
            fields = {"v0Ren": 1, "psrcV0": psrc, "srcStateV0": 0}
        else:
            group = "wakeup_vl_0"
            fields = {"vlRen": 1, "psrcVl": psrc, "srcStateVl": 0}
        req = env.make_request(
            0,
            opcode=rng.randrange(0, 1 << 12),
            robIdx_value=rng.randrange(0, 1 << 8),
            **fields,
        )
        start = env.monitor.count
        (handle,) = await env.offer(req)
        assert handle.accepted is True
        mismatch = (psrc + 1) & 0x1F
        await _assert_no_issue(env, {group: {"wen": 1, "pdest": mismatch}}, cycles=2)
        issue = await _drive_until_issue(env, start, {group: {"wen": 1, "pdest": psrc}})
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        await env.respond_success(handle, channel="is1")
        env.finish_transactions()


def _survives(item_flag, item_value, target_flag, target_value):
    """Confirmed RQ-FLUSH-SCOPE ordering model, independent of the RTL."""

    if item_flag == target_flag:
        return item_value < target_value
    return item_value > target_value


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-FLAG-DIFF")
async def test_random_flush_scope(iq_vialu_vimac_vmove_vfcvt_vfmac__env, request):
    """A random mixed-flag flush clears the target/younger set, keeps the older set."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    rng = _rng(request, 0xF1C5)
    await env.reset()
    count = rng.randint(2, 4)
    values = rng.sample(range(0, 256), count)
    handles = []
    items = []
    for slot, value in enumerate(values):
        flag = rng.randrange(0, 2)
        req = env.make_request(
            0,
            opcode=0x300 + slot,
            robIdx_value=value,
            robIdx_flag=flag,
            robIdx_isFormer=0,
            srcType_0=0b001,
            psrc_0=0x40 + slot,
            srcState_0=0,
        )
        (handle,) = await env.offer(req)
        assert handle.accepted is True
        handles.append(handle)
        items.append((flag, value, slot))
    await env.idle(2)
    assert _vnum(env.monitor.last()) == count

    candidates = [(flag, value) for flag, value, _ in items]
    rng.shuffle(candidates)
    target = None
    survivors = []
    for flag, value in candidates:
        alive = [
            slot
            for item_flag, item_value, slot in items
            if _survives(item_flag, item_value, flag, value)
        ]
        if 0 < len(alive) < count:
            target = (flag, value)
            survivors = alive
            break
    assert target is not None, "no mixed flush target from distinct ROB values"
    target_flag, target_value = target

    flushed = await env.flush(
        level=1, robIdx_flag=target_flag, robIdx_value=target_value,
        robIdx_isFormer=0,
    )
    observed = _vnum(flushed)
    assert observed == len(survivors), (
        f"flush survivors expected {len(survivors)} {survivors}, got {observed}"
    )

    for slot in survivors:
        handle = handles[slot]
        psrc = int(handle.request.payload["psrc_0"])
        start = env.monitor.count
        issue = await _drive_until_issue(
            env, start, {"wakeup_gp_0": {"wen": 1, "pdest": psrc}}
        )
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        await env.respond_success(handle, channel="is1")
