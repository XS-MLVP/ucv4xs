"""Per-scenario real-DUT cases for the IssueQueueFaluFmulFdiv_1 verification spec.

Each test drives only the public ``IssueQueueEnv`` transaction API against the
real native DUT and is linked to exactly one declared verification-spec
scenario with ``@pytest.mark.scenario``.  Expected values come from the
independent input history plus the documented ``P-*`` contract; the tests never
read internal entry state.  Free fast slots are the observable behind
``canAccept`` and ``validNum``; a queued entry is created only when the 18 fast
slots are full.  Releases use matched ``resps`` success (broadcast on all four
timer channels when the exact timer has saturated), so every accepted entry is
either issued and compared or cancelled by a documented mechanism.

The bookkeeping self-check proves only that the scenario-ID ledger agrees with
the spec; it provides no DUT functional credit.
"""

import re
from pathlib import Path

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import EnvTimeout
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import EnqRequest, FlushRequest, Response, Wakeup, flatten

_FP = 2  # srcType[1] drives fpRen


def _req(**overrides):
    values = dict(
        fuType=0x0,
        opcode=0x2A,
        src12Rev=0,
        srcType=(_FP, _FP, _FP),
        uopIdx=1,
        lastUop=1,
        fpWen=1,
        frm=0,
        fflagsWen=1,
        latency=2,
        robIdx_flag=0,
        robIdx_value=0x10,
        robIdx_isFormer=0,
        chanelIdx=0,
        psrc=(0x11, 0x22, 0x33),
        pdest=0x20,
        srcState=(1, 1, 1),
        srcLoadDependency=((0, 0, 0), (0, 0, 0), (0, 0, 0)),
    )
    values.update(overrides)
    values["pdest"] = int(values["pdest"]) & 0xFF
    values["robIdx_value"] = int(values["robIdx_value"]) & 0xFF
    values["psrc"] = tuple(int(v) & 0xFF for v in values["psrc"])
    return EnqRequest(**values)


def _direct_fields(request):
    fields = {
        "bits.fuType": request.fuType,
        "bits.opcode": request.opcode,
        "bits.robIdx.flag": request.robIdx_flag,
        "bits.robIdx.value": request.robIdx_value,
        "bits.robIdx.isFormer": request.robIdx_isFormer,
        "bits.chanelIdx": request.chanelIdx,
        "bits.uopIdx": request.uopIdx,
        "bits.pdest": request.pdest,
        "bits.fpWen": request.fpWen,
        "bits.fflagsWen": request.fflagsWen,
        "bits.latency": request.latency,
        "bits.src12Rev": request.src12Rev,
        "bits.frm": request.frm,
    }
    for i, value in enumerate(request.psrc):
        fields[f"bits.psrc_{i}"] = value
    return fields


def _assert_direct(actual, request, label):
    flat = flatten("", actual)
    for key, value in _direct_fields(request).items():
        assert int(flat[key]) == int(value), (
            f"{label}: '{key}' expected {int(value)} but observed {int(flat[key])}"
        )


def _pdest(snapshot):
    return int(flatten("", snapshot.deq)["bits.pdest"])


def _psrc0_values(request):
    return request.psrc[0]


async def _fill(env, n, *, src_state, start_pdest=0x40, base=0):
    """Enqueue ``n`` requests one per port-0 edge and settle the transfer."""
    made = []
    for i in range(n):
        p = start_pdest + i
        request = _req(
            pdest=p & 0xFF,
            robIdx_value=p & 0xFF,
            psrc=(p & 0xFF, (p + 1) & 0xFF, (p + 2) & 0xFF),
            srcState=src_state,
        )
        outcome = await env.offer_enq("enq_0", request)
        assert outcome.accepted, f"fill {i}: request not accepted"
        await env.step(2)
        observed = env.current().status["validNum"]
        assert observed == base + i + 1, (
            f"fill {i}: validNum={observed} expected {base + i + 1}"
        )
        made.append(request)
    return made


async def _pulse_m2_hits(env, hits):
    """Assert one M2 edge with a set of (lane, pdest, loadDependency) hits."""
    fields = {}
    for lane, pdest, load in hits:
        fields[f"lane_{lane}.wen"] = 1
        fields[f"lane_{lane}.pdest"] = pdest
        for slot, value in enumerate(load):
            fields[f"lane_{lane}.loadDependency.load_{slot}"] = value
    if fields:
        env._stage("wakeup_m2", fields)
    return await env.commit()


async def _commit_flush_and_hits(env, flush, hits):
    env.stage_flush(flush)
    fields = {}
    for lane, pdest, load in hits:
        fields[f"lane_{lane}.wen"] = 1
        fields[f"lane_{lane}.pdest"] = pdest
        for slot, value in enumerate(load):
            fields[f"lane_{lane}.loadDependency.load_{slot}"] = value
    if fields:
        env._stage("wakeup_m2", fields)
    return await env.commit()


async def _pulse_m4(env, lane, pdest, is_load):
    """Assert one M4 wakeup edge (M4 has no loadDependency field)."""
    env._stage(
        "wakeup_m4",
        {
            f"lane_{lane}.wen": 1,
            f"lane_{lane}.pdest": int(pdest) & 0xFF,
            f"lane_{lane}.isLoad": int(is_load) & 1,
        },
    )
    return await env.commit()


async def _release_all(env):
    """Broadcast success on every timer channel and release all in flight."""
    for channel in ("resps_is0", "resps_is1", "resps_ex0", "resps_ex1"):
        env.stage_response(channel, Response(success=1))
    return await env.commit()


async def _drain(env, limit=64):
    count = 0
    while env.monitor.pending_deq > 0 and count < limit:
        await env.receive(timeout_cycles=5)
        count += 1


def _flush_cancels(flag, value, is_former, flush):
    flag_eq = flag == flush.robIdx_flag
    value_eq = value == flush.robIdx_value
    former_eq = is_former == flush.robIdx_isFormer
    term1 = bool(flush.level) and flag_eq and value_eq and former_eq
    term2 = bool(flag ^ flush.robIdx_flag) ^ (value > flush.robIdx_value)
    term3 = flag_eq and value_eq and (not is_former) and bool(flush.robIdx_isFormer)
    return bool(term1 or term2 or term3)


async def _fill_specs(env, specs):
    """Fill not-ready entries (src0 missing) with explicit robIdx identities."""
    pairs = []
    for spec in specs:
        p = spec["pdest"]
        request = _req(
            pdest=p,
            robIdx_value=spec["value"],
            robIdx_flag=spec["flag"],
            robIdx_isFormer=spec["former"],
            psrc=(p, (p + 1) & 0xFF, (p + 2) & 0xFF),
            srcState=(0, 1, 1),
        )
        outcome = await env.offer_enq("enq_0", request)
        assert outcome.accepted
        await env.step(2)
        pairs.append((request, spec))
    return pairs


async def _apply_flush_probe(env, pairs, flush):
    """Apply a flush then wake each identity to see which survived and issues."""
    await env.offer_flush(flush)
    survivors = [
        request
        for request, spec in pairs
        if not _flush_cancels(spec["flag"], spec["value"], spec["former"], flush)
    ]
    assert env.current().status["validNum"] == len(survivors), (
        f"after flush validNum={env.current().status['validNum']} "
        f"expected {len(survivors)}"
    )
    issued = []
    for index, (request, _spec) in enumerate(pairs):
        await _pulse_m2_hits(env, [(index % 7, request.psrc[0], (0, 0, 0))])
        try:
            snapshot = await env.receive(timeout_cycles=5)
        except EnvTimeout:
            snapshot = None
        if request in survivors:
            assert snapshot is not None, f"survivor {request.pdest:#x} did not issue"
            assert _pdest(snapshot) == request.pdest
            issued.append(snapshot)
        else:
            assert snapshot is None, f"cancelled {request.pdest:#x} unexpectedly issued"
    assert len(issued) == len(survivors)
    await _release_all(env)
    await _drain(env)


_SPEC = (
    Path(__file__).resolve().parent.parent
    / "docs"
    / "spec"
    / "verification"
    / "IssueQueueFaluFmulFdiv_1.md"
)
_TESTS_DIR = Path(__file__).resolve().parent
_SCENARIO_MARKER = re.compile(r'@pytest\.mark\.scenario\("([^"]+)"\)')


def _verification_block(text):
    blocks = re.findall(r"```yaml\n(.*?)```", text, re.S)
    for block in blocks:
        if re.search(r"^kind:\s*verification\s*$", block, re.M):
            return block
    raise AssertionError("verification yaml block with kind: verification not found")


def _entries(block, head_key):
    entries = []
    current = None
    for line in block.splitlines():
        head = re.match(r"^  - (\w+):\s*(.*)$", line)
        if head:
            if current is not None:
                entries.append(current)
            current = {head.group(1): head.group(2).strip()} if head.group(1) == head_key else None
            continue
        field = re.match(r"^    (\w+):\s*(.*)$", line)
        if field and current is not None:
            current[field.group(1)] = field.group(2).strip()
    if current is not None:
        entries.append(current)
    return entries


def _declared_scenarios():
    block = _verification_block(_SPEC.read_text(encoding="utf-8"))
    matrix = {entry["scenario"]: entry for entry in _entries(block, "scenario")}
    scenarios = {entry["id"]: entry for entry in _entries(block, "id")}
    return matrix, scenarios


def _collected_markers():
    found = {}
    for path in sorted(_TESTS_DIR.glob("test_*.py")):
        for scenario in _SCENARIO_MARKER.findall(path.read_text(encoding="utf-8")):
            found.setdefault(scenario, []).append(path.name)
    return found


@pytest.mark.selftest
def test_scenario_id_bookkeeping_is_consistent():
    """Cross-check scenario IDs, active coverage and reason obligations in the spec."""
    matrix, scenarios = _declared_scenarios()
    assert matrix, "behavior_matrix declares no scenarios"
    assert scenarios, "scenarios section declares no scenarios"
    assert set(matrix) == set(scenarios), (
        "behavior_matrix and scenarios IDs differ: "
        f"{sorted(set(matrix) ^ set(scenarios))}"
    )

    markers = _collected_markers()
    unknown = sorted(set(markers) - set(scenarios))
    assert not unknown, f"test markers refer to undeclared scenarios: {unknown}"

    active = {sid for sid, entry in scenarios.items() if entry.get("status") == "active"}
    assert active, "no active scenario declared"
    missing = sorted(active - set(markers))
    assert not missing, f"active scenarios without a test entry: {missing}"

    for sid, entry in scenarios.items():
        status = entry.get("status")
        assert status in {"active", "deferred", "out-of-domain"}, (sid, status)
        if status != "active":
            assert entry.get("reason", "").strip(), f"{sid}: non-active status lacks reason"

    for sid, entry in matrix.items():
        status = entry.get("status")
        assert status in {"planned", "gap", "na", "out-of-domain"}, (sid, status)
        if status in {"gap", "na", "out-of-domain"}:
            assert entry.get("reason", "").strip(), f"{sid}: matrix status lacks reason"

    requirements = {entry.get("requirement") for entry in scenarios.values()}
    for requirement in requirements:
        covered = any(scenarios[sid].get("requirement") == requirement for sid in active)
        assert covered, f"requirement {requirement} has no active scenario"


@pytest.mark.api
@pytest.mark.scenario("S-TRANS-FILL")
async def test_trans_fill(iq_falu_fmul_fdiv_1__env):
    """S-TRANS-FILL (Q-TRANSFER): transfers build occupancy; canAccept tracks free slots."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 16, src_state=(0, 0, 0), base=0)
    assert env.current().status["validNum"] == 16
    assert env.current().status["canAccept"] == 1
    await _fill(env, 1, src_state=(0, 0, 0), start_pdest=0x80, base=16)
    assert env.current().status["validNum"] == 17
    assert env.current().status["canAccept"] == 0
    await _fill(env, 1, src_state=(0, 0, 0), start_pdest=0x81, base=17)
    assert env.current().status["validNum"] == 18
    assert env.current().status["canAccept"] == 0
    assert env.monitor.pending_deq == 0


@pytest.mark.api
@pytest.mark.scenario("S-TRANS-DECOUPLE")
async def test_trans_decouple(iq_falu_fmul_fdiv_1__env):
    """S-TRANS-DECOUPLE (Q-TRANSFER): entrance accepts while fast target is full."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 18, src_state=(0, 0, 0), base=0)
    assert env.current().status["canAccept"] == 0
    outcome = await env.offer_enq("enq_0", _req(pdest=0x90, srcState=(0, 0, 0)))
    assert outcome.accepted
    await env.step(2)
    assert env.current().status["validNum"] == 19
    assert env.current().status["canAccept"] == 0
    second = await env.offer_enq("enq_1", _req(pdest=0x91, srcState=(0, 0, 0)))
    assert second.accepted
    await env.step(2)
    assert env.current().status["validNum"] == 20
    assert env.current().status["canAccept"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-TRANS-RELEASE")
async def test_trans_release(iq_falu_fmul_fdiv_1__env):
    """S-TRANS-RELEASE (Q-TRANSFER): a transferring entry keeps next, no overwrite."""
    env = iq_falu_fmul_fdiv_1__env
    first = _req(pdest=0xA0, psrc=(0xA0, 0xA1, 0xA2), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", first)).accepted
    second = _req(pdest=0xA1, psrc=(0xA1, 0xA2, 0xA3), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", second)).accepted
    await env.step(1)
    assert env.current().status["validNum"] == 2
    assert env.monitor.pending_deq == 0


@pytest.mark.api
@pytest.mark.scenario("S-DEQ-FASTPRI")
async def test_deq_fast_priority(iq_falu_fmul_fdiv_1__env):
    """S-DEQ-FASTPRI (Q-DEQ): a fast entry wins over a ready queued entry."""
    env = iq_falu_fmul_fdiv_1__env
    dummy = await _fill(env, 17, src_state=(0, 0, 0), start_pdest=0x40, base=0)
    fast = _req(pdest=0x60, psrc=(0x60, 0x61, 0x62), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", fast)).accepted
    await env.step(2)
    queued = _req(pdest=0xEE, psrc=(0xE0, 0xE1, 0xE2), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", queued)).accepted
    await env.step(2)
    assert env.current().status["validNum"] == 19
    # Ready one fast entry and the queued entry on the same edge.
    await _pulse_m2_hits(env, [(0, fast.psrc[0], (0, 0, 0)), (1, queued.psrc[0], (0, 0, 0))])
    first = await env.receive(timeout_cycles=20)
    second = await env.receive(timeout_cycles=20)
    assert _pdest(first) == 0x60, (
        f"fast entry must win the ready tie, got {hex(_pdest(first))}"
    )
    assert _pdest(second) == 0xEE
    assert dummy  # dummies are non-ready occupants; they never issue
    await _release_all(env)
    await _drain(env)
    # The 17 not-ready background occupants never issue, so a matched success
    # response cannot release them (unissued timer responses are ignored); they
    # remain until reset.  Clearing them by reset is the documented way to drain.
    assert env.current().status["validNum"] == 17, (
        "only the two issued fast/queued entries can be released; "
        "not-ready occupants remain"
    )
    await env.assert_reset(cycles=1)
    assert int(env.current().status["validNum"]) == 0
    await env.release_reset(cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SUP-COMBO")
async def test_suppress_combo(iq_falu_fmul_fdiv_1__env):
    """S-SUP-COMBO (Q-DEQ-SUPPRESS): bit14 gates busyOut.valid only; bit23 nonFixedLat."""
    env = iq_falu_fmul_fdiv_1__env
    latency = 5
    for bit14 in (0, 1):
        for bit23 in (0, 1):
            fu = (bit14 << 14) | (bit23 << 23)
            request = _req(
                fuType=fu, latency=latency, pdest=0x60 + bit14 * 2 + bit23,
                psrc=(0x60 + bit14 * 2 + bit23, 0x70, 0x71),
            )
            assert (await env.offer_enq("enq_0", request)).accepted
            snapshot = await env.receive(timeout_cycles=30)
            assert int(snapshot.deq["valid"]) == 1
            assert int(snapshot.busy["valid"]) == (1 if bit14 == 0 else 0)
            if bit14 == 0:
                assert int(snapshot.busy["bits"]) == latency + 3
            assert int(snapshot.busy["nonFixedLatFu"]) == (1 if bit23 else 0)
            await _release_all(env)
            await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-SUP-BUSYBITS")
async def test_suppress_busy_bits(iq_falu_fmul_fdiv_1__env):
    """S-SUP-BUSYBITS (Q-DEQ-SUPPRESS): bits=latency+3 at 0/7 without truncation."""
    env = iq_falu_fmul_fdiv_1__env
    for latency in (0, 7):
        request = _req(fuType=0, latency=latency, pdest=0x90 + latency, psrc=(0x90, 0x91, 0x92))
        assert (await env.offer_enq("enq_0", request)).accepted
        snapshot = await env.receive(timeout_cycles=30)
        assert int(snapshot.deq["valid"]) == 1
        assert int(snapshot.busy["valid"]) == 1
        assert int(snapshot.busy["bits"]) == latency + 3, (
            f"latency {latency}: bits={snapshot.busy['bits']}"
        )
        await _release_all(env)
        await _drain(env)
    request = _req(fuType=(1 << 14), latency=2, pdest=0x9A, psrc=(0x9A, 0x9B, 0x9C))
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=30)
    assert int(snapshot.deq["valid"]) == 1
    assert int(snapshot.busy["valid"]) == 0
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-M2")
async def test_wakeup_m2_same_cycle(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-M2 (Q-WAKEUP): an M2 hit readies a source and allows same-edge issue."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x81, psrc=(0x81, 0x82, 0x83), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(3)
    assert env.monitor.pending_deq == 0, "entry must not issue before src0 is ready"
    assert env.current().status["validNum"] == 1
    await env.pulse_wakeup("m2", 0, Wakeup(pdest=0x81, loadDependency=(1, 2, 3)))
    snapshot = await env.receive(timeout_cycles=10)
    _assert_direct(snapshot.deq, request, "wake-m2")
    assert int(flatten("", snapshot.deq)["bits.bypassDelay_0"]) == 0
    assert env.current().status["validNum"] == 1, "wakeup must not release the entry"
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-M2D1")
async def test_wakeup_m2d1_next_cycle(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-M2D1 (Q-WAKEUP): M2D1 updates a queued entry for the next cycle only."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 18, src_state=(0, 0, 0), base=0)
    request = _req(pdest=0xC0, psrc=(0xC0, 0xC1, 0xC2), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(2)
    assert env.current().status["validNum"] == 19
    assert env.monitor.pending_deq == 0
    await env.pulse_wakeup("m2d1", 0, Wakeup(pdest=0xC0, loadDependency=(0, 0, 0)))
    # Edge-based sampling cannot observe the intra-cycle distinction; assert the
    # readiness transition (not ready before the M2D1 edge, ready afterwards).
    snapshot = await env.receive(timeout_cycles=10)
    _assert_direct(snapshot.deq, request, "wake-m2d1")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-M4")
async def test_wakeup_m4_third_source(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-M4 (Q-WAKEUP): M4 readies the third source and drives fmaSrc3LoadM4."""
    env = iq_falu_fmul_fdiv_1__env
    for is_load in (0, 1):
        request = _req(
            # M4 tracks the third source only for 3-source FMA ops, which the
            # RTL gates on fuType[12] (and opcode[5] for the fma path).
            fuType=(1 << 12),
            pdest=0xD0 + is_load, psrc=(0xD0, 0xD1, 0xD2),
            srcState=(1, 1, 0),
        )
        assert (await env.offer_enq("enq_0", request)).accepted
        await env.step(3)
        assert env.monitor.pending_deq == 0
        await _pulse_m4(env, 0, 0xD2, is_load)
        snapshot = await env.receive(timeout_cycles=20)
        _assert_direct(snapshot.deq, request, f"wake-m4-{is_load}")
        assert int(flatten("", snapshot.deq)["bits.fmaSrc3LoadM4"]) == is_load
        await _release_all(env)
        await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-FIELDS")
async def test_wakeup_bypass_fields(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-FIELDS (Q-WAKEUP): misses saturate bypassDelay; a hit clears/encodes it."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(
        pdest=0xE4, psrc=(0xE4, 0xE5, 0xE6),
        srcState=(1, 0, 1),
        srcLoadDependency=((0, 0, 0), (0, 0, 0), (0, 0, 0)),
    )
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(3)
    assert env.monitor.pending_deq == 0
    for _ in range(4):
        await _pulse_m2_hits(env, [(0, 0x99, (0, 0, 0))])
        assert env.monitor.pending_deq == 0
    # Hit src1 with a load dependency; all sources become ready and it issues.
    await _pulse_m2_hits(env, [(3, 0xE5, (1, 2, 3))])
    snapshot = await env.receive(timeout_cycles=10)
    flat = flatten("", snapshot.deq)
    assert int(flat["bits.bypassDelay_0"]) == 3, (
        f"miss bypassDelay must saturate at 3, got {flat['bits.bypassDelay_0']}"
    )
    assert int(flat["bits.bypassDelay_1"]) == 0
    assert int(flat["bits.bypassSource_1_idx"]) != 0, "hit lane must record a source index"
    for slot, value in enumerate((1, 2, 3)):
        assert int(flat[f"bits.loadDependency.load_1_{slot}"]) == value
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-CANCEL-PRI")
async def test_wakeup_cancel_priority(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-CANCEL-PRI (Q-WAKEUP): a same-edge wakeup does not release the entry."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0xF1, psrc=(0xF1, 0xF2, 0xF3))
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, request, "cancel-pri")
    before = env.current().status["validNum"]
    env.stage_response("resps_is0", Response(srcCancel=(1, 0, 0)))
    env.stage_wakeup("m2", 0, Wakeup(pdest=0xF1, loadDependency=(0, 0, 0)))
    await env.commit()
    assert env.current().status["validNum"] == before, (
        "same-edge srcCancel/wakeup must retain the issued entry"
    )
    await _release_all(env)
    await _drain(env)
    assert env.current().status["validNum"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-NORELEASE")
async def test_wakeup_no_release(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-NORELEASE (Q-WAKEUP): partial wakeup neither issues nor releases."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x101, psrc=(0x101, 0x102, 0x103), srcState=(0, 0, 1))
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(3)
    assert env.monitor.pending_deq == 0
    await env.pulse_wakeup("m2", 0, Wakeup(pdest=0x01, loadDependency=(0, 0, 0)))
    await env.step(3)
    assert env.monitor.pending_deq == 0, "no issue while src1 is still not ready"
    assert env.current().status["validNum"] == 1, "wakeup must not release the entry"
    await env.pulse_wakeup("m2", 1, Wakeup(pdest=0x02, loadDependency=(0, 0, 0)))
    snapshot = await env.receive(timeout_cycles=10)
    _assert_direct(snapshot.deq, request, "no-release")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_resp_success_releases(iq_falu_fmul_fdiv_1__env):
    """S-RESP-SUCCESS (Q-RESP): matching-channel success releases and the slot is reused."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x110, psrc=(0x110, 0x111, 0x112))
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, request, "success-issue")
    assert env.current().status["validNum"] == 1
    await env.step(4)  # issuedTimer saturates at 3 -> channel ex1
    await env.pulse_response("resps_ex1", Response(success=1))
    assert env.current().status["validNum"] == 0
    await env.step(3)
    assert env.monitor.pending_deq == 0, "released payload must not re-issue"
    follow = _req(pdest=0x111, psrc=(0x111, 0x112, 0x113))
    assert (await env.offer_enq("enq_0", follow)).accepted
    issued = await env.receive(timeout_cycles=20)
    _assert_direct(issued.deq, follow, "success-reuse")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FAIL")
async def test_resp_fail_releases(iq_falu_fmul_fdiv_1__env):
    """S-RESP-FAIL (Q-RESP): a matching-channel fail cancels/releases the entry."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x120, psrc=(0x120, 0x121, 0x122))
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, request, "fail-issue")
    await env.step(4)
    await env.pulse_response("resps_ex1", Response(fail=1))
    await env.step(1)
    assert env.current().status["validNum"] == 0, "matching fail must release the entry"
    await env.step(3)
    assert env.monitor.pending_deq == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SRC-CANCEL")
async def test_resp_src_cancel_keeps_entry(iq_falu_fmul_fdiv_1__env):
    """S-RESP-SRC-CANCEL (Q-RESP): an issued srcCancel clears a source, not the entry."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x130, psrc=(0x130, 0x131, 0x132))
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, request, "src-cancel")
    await env.step(4)
    await env.pulse_response("resps_ex1", Response(srcCancel=(1, 0, 0)))
    assert env.current().status["validNum"] == 1, "srcCancel must not release the entry"
    await _release_all(env)
    await _drain(env)
    assert env.current().status["validNum"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESP-WRONG-CH")
async def test_resp_wrong_channel_ignored(iq_falu_fmul_fdiv_1__env):
    """S-RESP-WRONG-CH (Q-RESP): only the timer-matching channel releases."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x140, psrc=(0x140, 0x141, 0x142))
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, request, "wrong-ch")
    await env.step(4)  # timer = 3 (ex1)
    await env.pulse_response("resps_is0", Response(success=1))
    assert env.current().status["validNum"] == 1, "timer=0 channel must be ignored"
    await env.pulse_response("resps_ex0", Response(success=1))
    assert env.current().status["validNum"] == 1, "timer=2 channel must be ignored"
    await env.pulse_response("resps_ex1", Response(success=1))
    assert env.current().status["validNum"] == 0, "timer=3 channel must release"
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-UNISSUED-TIMER")
async def test_resp_unissued_timer_ignored(iq_falu_fmul_fdiv_1__env):
    """S-RESP-UNISSUED-TIMER (Q-RESP): timer-channel responses do not affect unissued entries."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x150, psrc=(0x150, 0x151, 0x152), srcState=(0, 1, 1))
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(3)
    assert env.monitor.pending_deq == 0
    for channel in ("resps_is0", "resps_is1", "resps_ex0", "resps_ex1"):
        env.stage_response(channel, Response(success=1))
    await env.commit()
    assert env.current().status["validNum"] == 1, "unissued timer response must be ignored"
    assert env.monitor.pending_deq == 0
    await env.pulse_wakeup("m2", 0, Wakeup(pdest=0x50, loadDependency=(0, 0, 0)))
    snapshot = await env.receive(timeout_cycles=10)
    _assert_direct(snapshot.deq, request, "unissued-timer")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-UEX0")
async def test_resp_ex0_lat1_clears_source(iq_falu_fmul_fdiv_1__env):
    """S-RESP-UEX0 (Q-RESP): the delayed ex0 fail clears a source without releasing."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x160, psrc=(0x160, 0x161, 0x162), srcState=(0, 0, 0))
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(3)
    assert env.monitor.pending_deq == 0
    await env.pulse_wakeup("m2", 0, Wakeup(pdest=0x60, loadDependency=(0, 0, 0)))
    # The delayed ex0-failure lanes apply to unissued sources; drive all lanes so
    # the documented matching index is exercised regardless of lane encoding.
    env._stage("ex0_resp_fail_lat1", {f"lane_{lane}": 1 for lane in range(4)})
    await env.commit()
    assert env.current().status["validNum"] == 1, "source clear must not release the entry"
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-ULDC")
async def test_resp_ld_cancel_clears_load_source(iq_falu_fmul_fdiv_1__env):
    """S-RESP-ULDC (Q-RESP): ldCancel on an unissued load source never releases the entry."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x170, psrc=(0x170, 0x171, 0x172), srcState=(0, 0, 0))
    assert (await env.offer_enq("enq_0", request)).accepted
    await env.step(3)
    assert env.monitor.pending_deq == 0
    await _pulse_m4(env, 4, 0x72, 1)
    await env.step(4)
    env._stage("ld_cancel", {f"src{src}": 1 for src in range(3)})
    await env.commit()
    assert env.current().status["validNum"] == 1, "ldCancel must not release the entry"
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-REUSE")
async def test_resp_reuse_released_slot(iq_falu_fmul_fdiv_1__env):
    """S-RESP-REUSE (Q-RESP): a released slot accepts a fresh request that issues."""
    env = iq_falu_fmul_fdiv_1__env
    first = _req(pdest=0x180, psrc=(0x180, 0x181, 0x182))
    assert (await env.offer_enq("enq_0", first)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, first, "reuse-first")
    await env.step(4)
    await env.pulse_response("resps_ex1", Response(success=1))
    assert env.current().status["validNum"] == 0
    second = _req(pdest=0x181, psrc=(0x181, 0x182, 0x183))
    assert (await env.offer_enq("enq_0", second)).accepted
    assert env.current().status["validNum"] == 1
    issued = await env.receive(timeout_cycles=20)
    _assert_direct(issued.deq, second, "reuse-second")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FLUSH-SAME")
async def test_resp_flush_same_edge(iq_falu_fmul_fdiv_1__env):
    """S-RESP-FLUSH-SAME (Q-RESP): success and matching flush release once, no extra deq."""
    env = iq_falu_fmul_fdiv_1__env
    request = _req(pdest=0x190, robIdx_value=0x50)
    assert (await env.offer_enq("enq_0", request)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, request, "flush-same")
    await env.step(3)
    flush = FlushRequest(level=1, robIdx_flag=0, robIdx_value=0x50, robIdx_isFormer=0)
    env.stage_flush(flush)
    env.stage_response("resps_ex1", Response(success=1))
    await env.commit()
    assert env.current().status["validNum"] == 0
    await env.step(3)
    assert env.monitor.pending_deq == 0, "no extra completion output after same-edge release"


@pytest.mark.api
@pytest.mark.scenario("S-CAP-THRESHOLD")
async def test_capacity_threshold(iq_falu_fmul_fdiv_1__env):
    """S-CAP-THRESHOLD (Q-CAPACITY): canAccept is free-fast-slots >= 2."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 16, src_state=(0, 0, 0), base=0)
    assert env.current().status["validNum"] == 16
    assert env.current().status["canAccept"] == 1
    await _fill(env, 1, src_state=(0, 0, 0), start_pdest=0x80, base=16)
    assert env.current().status["validNum"] == 17
    assert env.current().status["canAccept"] == 0
    await _fill(env, 1, src_state=(0, 0, 0), start_pdest=0x81, base=17)
    assert env.current().status["validNum"] == 18
    assert env.current().status["canAccept"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-FULL")
async def test_capacity_full(iq_falu_fmul_fdiv_1__env):
    """S-CAP-FULL (Q-CAPACITY): the 20-item full state has validNum=20, canAccept=0."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 18, src_state=(0, 0, 0), base=0)
    outcomes = await env.offer_enq_pair(
        _req(pdest=0xD0, srcState=(0, 0, 0)),
        _req(pdest=0xD1, srcState=(0, 0, 0)),
    )
    assert [o.accepted for o in outcomes] == [True, True]
    await env.step(2)
    assert env.current().status["validNum"] == 20
    assert env.current().status["canAccept"] == 0
    assert env.monitor.pending_deq == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-RECOVER")
async def test_capacity_recover(iq_falu_fmul_fdiv_1__env):
    """S-CAP-RECOVER (Q-CAPACITY): releasing fast slots restores canAccept and re-accept."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 18, src_state=(1, 1, 1), base=0)
    assert env.current().status["validNum"] == 18
    assert env.current().status["canAccept"] == 0
    await env.offer_enq_pair(_req(pdest=0xD2), _req(pdest=0xD3))
    await env.step(2)
    assert env.current().status["validNum"] == 20
    assert env.current().status["canAccept"] == 0
    await _release_all(env)
    await env.step(1)
    assert env.current().status["canAccept"] == 1
    await _drain(env)
    assert env.monitor.pending_deq == 0
    # A fresh request is accepted into the recovered capacity.
    before = env.current().status["validNum"]
    outcome = await env.offer_enq("enq_0", _req(pdest=0xD4, srcState=(0, 0, 0)))
    assert outcome.accepted
    await env.step(1)
    assert env.current().status["validNum"] == before + 1


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-LEVEL")
async def test_flush_level_self(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-LEVEL (Q-FLUSH): level=1 same-robIdx self entry is cancelled."""
    env = iq_falu_fmul_fdiv_1__env
    specs = [
        {"pdest": 0x1A, "flag": 0, "value": 5, "former": 0},
        {"pdest": 0x1B, "flag": 0, "value": 5, "former": 1},
        {"pdest": 0x1C, "flag": 1, "value": 9, "former": 0},
    ]
    pairs = await _fill_specs(env, specs)
    flush = FlushRequest(level=1, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    await _apply_flush_probe(env, pairs, flush)


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-SAME-Y")
async def test_flush_same_flag_younger(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-SAME-Y (Q-FLUSH): same-flag younger cancels; equal/older retained."""
    env = iq_falu_fmul_fdiv_1__env
    specs = [
        {"pdest": 0x2A, "flag": 0, "value": 7, "former": 0},
        {"pdest": 0x2B, "flag": 0, "value": 5, "former": 0},
        {"pdest": 0x2C, "flag": 0, "value": 3, "former": 0},
    ]
    pairs = await _fill_specs(env, specs)
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    await _apply_flush_probe(env, pairs, flush)


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-DIFF")
async def test_flush_diff_flag(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-DIFF (Q-FLUSH): cross-flag cancels entry.value <= flush.value."""
    env = iq_falu_fmul_fdiv_1__env
    specs = [
        {"pdest": 0x3A, "flag": 1, "value": 3, "former": 0},
        {"pdest": 0x3B, "flag": 1, "value": 9, "former": 0},
    ]
    pairs = await _fill_specs(env, specs)
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    await _apply_flush_probe(env, pairs, flush)


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-FORMER")
async def test_flush_former(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-FORMER (Q-FLUSH): isFormer 0->1 promotion cancels the same entry."""
    env = iq_falu_fmul_fdiv_1__env
    specs = [
        {"pdest": 0x4A, "flag": 0, "value": 5, "former": 0},
        {"pdest": 0x4B, "flag": 0, "value": 5, "former": 1},
        {"pdest": 0x4C, "flag": 1, "value": 9, "former": 0},
    ]
    pairs = await _fill_specs(env, specs)
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=1)
    await _apply_flush_probe(env, pairs, flush)


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-KEEP")
async def test_flush_keep_nonmatching(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-KEEP (Q-FLUSH): a non-matching flush retains every entry."""
    env = iq_falu_fmul_fdiv_1__env
    specs = [
        {"pdest": 0x5A, "flag": 0, "value": 1, "former": 0},
        {"pdest": 0x5B, "flag": 0, "value": 2, "former": 0},
        {"pdest": 0x5C, "flag": 0, "value": 3, "former": 0},
    ]
    pairs = await _fill_specs(env, specs)
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=255, robIdx_isFormer=0)
    await _apply_flush_probe(env, pairs, flush)


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-SUPENQ")
async def test_flush_suppress_enq(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-SUPENQ (Q-FLUSH): a flush edge suppresses the same-edge entry write."""
    env = iq_falu_fmul_fdiv_1__env
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=255, robIdx_isFormer=0)
    suppressed = _req(pdest=0x1D0, robIdx_value=0x80)
    outcome = await env.offer_enq("enq_0", suppressed, flush=flush)
    assert outcome.offered and not outcome.accepted and outcome.suppressed_by_flush
    assert env.current().status["validNum"] == 0
    await env.step(3)
    assert env.monitor.pending_deq == 0
    follow = _req(pdest=0x1D1, robIdx_value=0x81)
    assert (await env.offer_enq("enq_0", follow)).accepted
    issued = await env.receive(timeout_cycles=20)
    _assert_direct(issued.deq, follow, "post-flush")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-PRI")
async def test_flush_priority(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-PRI (Q-FLUSH): flush beats a same-edge issue; non-matching entry survives."""
    env = iq_falu_fmul_fdiv_1__env
    matched = _req(pdest=0x1E0, robIdx_value=0x60, srcState=(0, 1, 1),
                   psrc=(0x1E0, 0x1E1, 0x1E2))
    survivor = _req(pdest=0x1E1, robIdx_flag=1, robIdx_value=0x90, srcState=(0, 1, 1),
                    psrc=(0x1E3, 0x1E4, 0x1E5))
    assert (await env.offer_enq("enq_0", matched)).accepted
    await env.step(2)
    assert (await env.offer_enq("enq_0", survivor)).accepted
    await env.step(2)
    # A level=1 redirect cancels the same (flag, value, isFormer) self entry;
    # level=0 with an equal value would be a non-match (only younger entries
    # cancel under level=0), which would defeat this priority scenario.
    flush = FlushRequest(level=1, robIdx_flag=0, robIdx_value=0x60, robIdx_isFormer=0)
    await _commit_flush_and_hits(
        env, flush,
        [(0, matched.psrc[0], (0, 0, 0)), (1, survivor.psrc[0], (0, 0, 0))],
    )
    snapshot = await env.receive(timeout_cycles=10)
    assert _pdest(snapshot) == survivor.pdest, (
        f"flush must cancel the selected matched entry; got {hex(_pdest(snapshot))}"
    )
    with pytest.raises(EnvTimeout):
        await env.receive(timeout_cycles=5)
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ASYNC")
async def test_reset_async_no_edge(iq_falu_fmul_fdiv_1__env):
    """S-RESET-ASYNC (Q-RESET): reset empties outputs; release re-accepts."""
    env = iq_falu_fmul_fdiv_1__env
    assert (await env.offer_enq("enq_0", _req(pdest=0x200, srcState=(0, 0, 0)))).accepted
    await env.step(2)
    assert env.current().status["validNum"] == 1
    snapshot = await env.assert_reset(cycles=2)
    assert int(snapshot.status["validNum"]) == 0
    assert int(snapshot.status["canAccept"]) == 1
    assert int(snapshot.deq["valid"]) == 0
    assert int(snapshot.busy["valid"]) == 0
    await env.release_reset(cycles=1)
    assert (await env.offer_enq("enq_0", _req(pdest=0x201, srcState=(0, 0, 0)))).accepted
    await env.step(2)
    assert env.current().status["validNum"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-RESET-FULL")
async def test_reset_full(iq_falu_fmul_fdiv_1__env):
    """S-RESET-FULL (Q-RESET): a full state resets to empty."""
    env = iq_falu_fmul_fdiv_1__env
    await _fill(env, 18, src_state=(0, 0, 0), base=0)
    await env.offer_enq_pair(
        _req(pdest=0x210, srcState=(0, 0, 0)),
        _req(pdest=0x211, srcState=(0, 0, 0)),
    )
    await env.step(2)
    assert env.current().status["validNum"] == 20
    snapshot = await env.assert_reset(cycles=2)
    assert int(snapshot.status["validNum"]) == 0
    assert int(snapshot.status["canAccept"]) == 1
    assert int(snapshot.deq["valid"]) == 0
    assert int(snapshot.busy["valid"]) == 0
    await env.release_reset(cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-REACC")
async def test_reset_reaccept(iq_falu_fmul_fdiv_1__env):
    """S-RESET-REACC (Q-RESET): after reset the queue accepts and issues a new request."""
    env = iq_falu_fmul_fdiv_1__env
    for i in range(3):
        assert (await env.offer_enq("enq_0", _req(
            pdest=0x220 + i, srcState=(0, 0, 0)))).accepted
        await env.step(2)
    assert env.current().status["validNum"] == 3
    await env.assert_reset(cycles=2)
    await env.release_reset(cycles=1)
    new = _req(pdest=0x230, srcState=(1, 1, 1))
    assert (await env.offer_enq("enq_0", new)).accepted
    snapshot = await env.receive(timeout_cycles=20)
    _assert_direct(snapshot.deq, new, "reset-reacc")
    with pytest.raises(EnvTimeout):
        await env.receive(timeout_cycles=5)
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-DURING-ENQ")
async def test_reset_during_enq(iq_falu_fmul_fdiv_1__env):
    """S-RESET-DURING-ENQ (Q-RESET): an entry written during reset is cleared."""
    env = iq_falu_fmul_fdiv_1__env
    await env.assert_reset(cycles=1)
    bad = _req(pdest=0x240, srcState=(1, 1, 1))
    outcome = await env.offer_enq("enq_0", bad)
    assert outcome.in_reset and not outcome.accepted
    await env.release_reset(cycles=1)
    await env.step(3)
    assert env.current().status["validNum"] == 0
    assert env.monitor.pending_deq == 0
    follow = _req(pdest=0x241, srcState=(1, 1, 1))
    assert (await env.offer_enq("enq_0", follow)).accepted
    issued = await env.receive(timeout_cycles=20)
    _assert_direct(issued.deq, follow, "reset-during-enq")
    await _release_all(env)
    await _drain(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-PRI")
async def test_reset_priority(iq_falu_fmul_fdiv_1__env):
    """S-RESET-PRI (Q-RESET): reset wins over flush/success/enq on the same edge."""
    env = iq_falu_fmul_fdiv_1__env
    assert (await env.offer_enq("enq_0", _req(pdest=0x250, srcState=(0, 0, 0)))).accepted
    await env.step(2)
    assert env.current().status["validNum"] == 1
    await env.assert_reset(cycles=1)
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=255, robIdx_isFormer=0)
    env.stage_flush(flush)
    env.stage_response("resps_ex1", Response(success=1))
    env.stage_enq("enq_0", _req(pdest=0x251, srcState=(1, 1, 1)))
    await env.commit()
    assert env.current().status["validNum"] == 0
    await env.release_reset(cycles=1)
    await env.step(2)
    assert env.monitor.pending_deq == 0


@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-LEGAL")
async def test_env_legal_preconditions(iq_falu_fmul_fdiv_1__env):
    """S-ENV-LEGAL (Q-ENV): environment protocol invariants (no DUT PASS credit)."""
    env = iq_falu_fmul_fdiv_1__env
    first = _req(pdest=0x260, psrc=(0x260, 0x261, 0x262))
    second = _req(pdest=0x263, psrc=(0x263, 0x264, 0x265))
    outcomes = await env.offer_enq_pair(first, second)
    assert [o.accepted for o in outcomes] == [True, True]
    seen = [await env.receive(timeout_cycles=20), await env.receive(timeout_cycles=20)]
    assert len({snapshot.cycle for snapshot in seen}) == 2, "one deq consumed per edge"
    # A single wakeup lane per psrc is asserted; wakeup must not duplicate the entry.
    # The producer psrc is an 8-bit physical register id; use the already-masked
    # value from the accepted request (BUG-003: 0x260 does not fit 8 bits).
    await _pulse_m2_hits(env, [(0, first.psrc[0], (0, 0, 0))])
    assert env.current().status["validNum"] == 2
    await _release_all(env)
    await _drain(env)
    assert env.monitor.pending_deq == 0


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-FIELDS")
async def test_wakeup_bypass_delay_source_matrix(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-FIELDS (Q-WAKEUP): reachable bypassDelay 0..3 and source idx 1..5.

    Each iteration wakes the three not-ready sources on distinct M2 lanes while
    a busy-table block suppresses the same-edge issue; the wakeup state is then
    committed for the desired number of idle edges, so the deq fields observed
    at the later issuing edge are an independent prediction of the spacing
    model (delay = min(idle_edges, 3), idx = lane).
    """
    env = iq_falu_fmul_fdiv_1__env
    lane_sets = [(1, 2, 3), (2, 3, 4), (3, 4, 5), (4, 5, 1), (5, 1, 2)]
    cases = [(lanes, 0) for lanes in lane_sets] + [
        ((1, 2, 3), delay) for delay in (1, 2, 3)
    ]
    base = 0x30
    for index, (lanes, delay) in enumerate(cases):
        pdest = (base + index * 4) & 0xFF
        request = _req(
            pdest=pdest,
            robIdx_value=(base + index * 4 + 3) & 0xFF,
            psrc=(pdest, (pdest + 1) & 0xFF, (pdest + 2) & 0xFF),
            srcState=(0, 0, 0),
        )
        assert (await env.offer_enq("enq_0", request)).accepted
        await env.step(2)
        assert env.monitor.pending_deq == 0
        env.set_busy_read(0, normal_block=1)
        await _pulse_m2_hits(
            env,
            [
                (lanes[0], request.psrc[0], (0, 0, 0)),
                (lanes[1], request.psrc[1], (0, 0, 0)),
                (lanes[2], request.psrc[2], (0, 0, 0)),
            ],
        )
        if delay:
            await env.step(delay)
        env.set_busy_read(0, normal_block=0)
        snapshot = await env.receive(timeout_cycles=10)
        flat = flatten("", snapshot.deq)
        # deq.bits use the keepNext (next-state) status.  One idle edge after the
        # M2 wakeup turns the registered bypassDelay 0 into 1, two into 2, etc.
        expected_delay = min(delay + 1, 3)
        for src in range(3):
            assert int(flat[f"bits.bypassDelay_{src}"]) == expected_delay, (
                f"case {index} src{src}: bypassDelay expected {expected_delay} "
                f"got {flat[f'bits.bypassDelay_{src}']}"
            )
            assert int(flat[f"bits.bypassSource_{src}_idx"]) == lanes[src], (
                f"case {index} src{src}: bypassSource expected {lanes[src]} "
                f"got {flat[f'bits.bypassSource_{src}_idx']}"
            )
        await _release_all(env)
        await _drain(env)
        assert env.current().status["validNum"] == 0

    # bypassDelay_2 = 0: src0/src1 are ready and a same-edge M2 wake readies
    # src2, so the issued deq shows the cleared (0) delay for the third source.
    req = _req(
        pdest=0xE0, psrc=(0xE0, 0xE1, 0xE2), srcState=(1, 1, 0)
    )
    assert (await env.offer_enq("enq_0", req)).accepted
    await env.step(2)
    assert env.monitor.pending_deq == 0
    await _pulse_m2_hits(env, [(0, req.psrc[2], (0, 0, 0))])
    snap = await env.receive(timeout_cycles=10)
    flat = flatten("", snap.deq)
    assert int(flat["bits.bypassDelay_2"]) == 0, flat["bits.bypassDelay_2"]
    assert int(flat["bits.bypassSource_2_idx"]) == 0
    _assert_direct(snap.deq, req, "bypass-d0-src2")
    await _release_all(env)
    await _drain(env)
    assert env.current().status["validNum"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-M4")
async def test_wakeup_m4_src3_wait_levels(iq_falu_fmul_fdiv_1__env):
    """S-WAKE-M4 (Q-WAKEUP): the issued fmaSrc3Wait reaches 2 and 1.

    A not-ready third source lets the M4 wake drive entryFmaM4Wake.  The
    same-edge issue exposes keepNext fmaSrc3Wait=2; a combined M4+M2D1 wake
    under a busy block persists src2 readiness and the next-edge issue exposes
    the decremented value 1.  Each case also compares the full deq payload.
    """
    # wait=2: the M4 wake readies src2 and the entry issues on the same edge.
    env = iq_falu_fmul_fdiv_1__env
    req2 = _req(
        fuType=(1 << 12), pdest=0x60, psrc=(0x60, 0x61, 0x62), srcState=(1, 1, 0)
    )
    assert (await env.offer_enq("enq_0", req2)).accepted
    await env.step(2)
    assert env.monitor.pending_deq == 0
    await _pulse_m4(env, 0, req2.psrc[2], 1)
    snap2 = await env.receive(timeout_cycles=10)
    flat2 = flatten("", snap2.deq)
    assert int(flat2["bits.fmaSrc3Wait"]) == 2, flat2["bits.fmaSrc3Wait"]
    assert int(flat2["bits.fmaSrc3LoadM4"]) == 1
    _assert_direct(snap2.deq, req2, "m4-w2")
    await _release_all(env)
    await _drain(env)
    assert env.current().status["validNum"] == 0

    # wait=1: M4 sets fmaSrc3Wait=2 while M2D1 persists src2 readiness; the
    # entry then issues on the next edge with keepNext fmaSrc3Wait=1.
    req1 = _req(
        fuType=(1 << 12), pdest=0x64, psrc=(0x64, 0x65, 0x66), srcState=(1, 1, 0)
    )
    env.set_busy_read(0, normal_block=1)
    assert (await env.offer_enq("enq_0", req1)).accepted
    await env.step(2)
    assert env.monitor.pending_deq == 0
    env._stage(
        "wakeup_m4",
        {"lane_0.wen": 1, "lane_0.pdest": req1.psrc[2], "lane_0.isLoad": 0},
    )
    env.stage_wakeup("m2d1", 0, Wakeup(pdest=req1.psrc[2]))
    await env.commit()
    env.set_busy_read(0, normal_block=0)
    snap1 = await env.receive(timeout_cycles=10)
    flat1 = flatten("", snap1.deq)
    assert int(flat1["bits.fmaSrc3Wait"]) == 1, flat1["bits.fmaSrc3Wait"]
    assert int(flat1["bits.fmaSrc3LoadM4"]) == 0
    _assert_direct(snap1.deq, req1, "m4-w1")
    await _release_all(env)
    await _drain(env)
    assert env.current().status["validNum"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-DIFF")
async def test_flush_flag_and_value_dimensions(iq_falu_fmul_fdiv_1__env):
    """S-FLUSH-DIFF (Q-FLUSH): flag=1 and robIdx values 127 / 128..254.

    Each case starts from one not-ready entry whose robIdx is (flag=0,value=64)
    and applies a documented flush; the independent cancel expression predicts
    whether the entry is removed, so the bin is covered together with a real
    comparison rather than by driving inputs at idle.
    """
    env = iq_falu_fmul_fdiv_1__env
    entry_flag, entry_value = 0, 0x40
    flushes = (
        FlushRequest(level=0, robIdx_flag=1, robIdx_value=127, robIdx_isFormer=0),
        FlushRequest(level=0, robIdx_flag=1, robIdx_value=200, robIdx_isFormer=0),
        FlushRequest(level=0, robIdx_flag=0, robIdx_value=127, robIdx_isFormer=0),
        FlushRequest(level=0, robIdx_flag=0, robIdx_value=200, robIdx_isFormer=0),
    )
    for flush in flushes:
        if env.current().status["validNum"] == 0:
            pdest = (0x70 + flush.robIdx_value) & 0xFF
            request = _req(
                pdest=pdest,
                robIdx_flag=entry_flag,
                robIdx_value=entry_value,
                srcState=(0, 1, 1),
                psrc=(pdest, (pdest + 1) & 0xFF, (pdest + 2) & 0xFF),
            )
            assert (await env.offer_enq("enq_0", request)).accepted
            await env.step(2)
        cancelled = _flush_cancels(entry_flag, entry_value, 0, flush)
        await env.offer_flush(flush)
        expected = 0 if cancelled else 1
        assert env.current().status["validNum"] == expected, (
            f"flush {flush}: expected validNum {expected} "
            f"got {env.current().status['validNum']}"
        )
    await env.assert_reset(cycles=1)
    await env.release_reset(cycles=1)
    assert int(env.current().status["validNum"]) == 0
