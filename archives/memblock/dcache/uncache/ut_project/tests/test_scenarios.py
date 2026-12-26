"""Scenario entry templates for the active Uncache verification scenarios.

Stage 13 (create_test_case_templates): each active scenario in
docs/spec/verification/Uncache.md has one collected pytest entry tagged with
its real scenario ID.  Each docstring records the legal stimulus, independent
expected result/oracle and completion obligation from the verification spec.

S-ACCEPT-SINGLE and S-TLRESP-DATA-NORMAL already have real-DUT API
implementations and scenario markers in tests/test_api_basic.py; they are not
duplicated or rewritten here.

Unimplemented templates keep an explicit failing placeholder so accidental
collection cannot be mistaken for a PASS.  Later batch implementation stages
replace the placeholder with real stimulus, comparison and completion checks.

Deferred/gap scenarios (S-IDRESP-NC-GAP, S-LSQRESP-FIELDS-GAP, S-RESET-IDLE,
S-RESET-INFLIGHT, S-RESET-REQVALID, S-LEGAL-BOUNDARY) and out-of-domain
scenarios (S-TLRESP-OOD-SOURCE, S-LEGAL-OOD-ISOLATED) are not templated as
active functional tests.
"""

import asyncio
import hashlib
import json
from pathlib import Path

import pytest

from env import EnvTimeout
from transactions import (
    ForwardReq,
    LsqReq,
    TlDResp,
    XRD,
    XWR,
    mask_lowest_bit,
    mask_size_code,
)


def _mk(cmd, addr, mask, req_id, data=0, nc=1, mm=0, vaddr=None):
    return LsqReq(
        cmd=cmd,
        addr=addr,
        vaddr=addr if vaddr is None else vaddr,
        data=data,
        mask=mask,
        id=req_id,
        nc=nc,
        memBackTypeMM=mm,
    )


def _a_addr(req):
    lowbit = mask_lowest_bit(req.mask)
    offset = lowbit.bit_length() - 1 if lowbit else 0
    return (req.addr & ~0x7) | offset


async def _issue_id(env, req, timeout=8):
    await env.issue(req, timeout_cycles=timeout)
    return await env.next_idresp(timeout_cycles=timeout)


async def _issue_a(env, req, timeout=8):
    idresp = await _issue_id(env, req, timeout)
    tl_a = await env.next_tl_a(timeout_cycles=timeout)
    return idresp, tl_a


async def _send_d(env, sid, data=0, denied=0, corrupt=0):
    await env.send_tl_d(
        TlDResp(source=sid, denied=denied, data=data, corrupt=corrupt)
    )
    snap = env.last_snapshot()
    assert snap.tl_d_valid == 1 and snap.tl_d_source == sid
    return snap


async def _serve_one(env, sid, data=0, denied=0, corrupt=0, timeout=16):
    await env.send_tl_d(
        TlDResp(source=sid, denied=denied, data=data, corrupt=corrupt)
    )
    resp = await env.next_resp(timeout_cycles=timeout)
    assert resp.id == sid
    return resp


async def _drain(env, *, max_steps=240, data_base=0x1000):
    for _ in range(max_steps):
        counts = env.transaction_counts()
        pending = env.pending_counts()
        if (
            counts["pending"] == 0
            and counts["entries"] == 0
            and counts["inflight"] == 0
            and pending["tl_a"] == 0
            and pending["resp"] == 0
            and pending["idresp"] == 0
        ):
            return
        moved = False
        if env.pending_counts()["tl_a"] > 0:
            a = await env.next_tl_a(timeout_cycles=1)
            await env.send_tl_d(
                TlDResp(
                    source=a.source, denied=0, data=data_base + a.source, corrupt=0
                )
            )
            moved = True
        if env.pending_counts()["resp"] > 0:
            await env.next_resp(timeout_cycles=1)
            moved = True
        if env.pending_counts()["idresp"] > 0:
            await env.next_idresp(timeout_cycles=1)
            moved = True
        if not moved:
            await env.wait_cycles(1)
    raise AssertionError("drain loop did not settle")


@pytest.mark.scenario("S-DUT-IDENTITY")
def test_s_dut_identity(native_dut):
    """S-DUT-IDENTITY (requirement Q-DUT-IDENTITY, static identity scope).

    Stimulus: no dynamic transaction stimulus; statically inspect
    UTProject(action="inspect"), ut_project/results/input_inventory.json and
    the startup-provided Uncache/design__uncache.md binding section.

    Expected/independent oracle: DUT name Uncache, top module Uncache, logical
    identity dcache/uncache, sample instance
    XSTop.core_with_l2.core.memBlock.inner_uncache, registered env/tests entries
    and RTL SHA-256 fingerprints match the inventory and design binding; the
    empty documents list keeps identity basis inferred, not confirmed.

    Completion: every static identity/top/binding/entry/fingerprint item is
    checked against source paths; no simulation is implied and no dynamic
    pass/fail is claimed.
    """
    project = Path(__file__).resolve().parents[1]
    workspace = project.parent
    inventory = json.loads(
        (project / "results/input_inventory.json").read_text()
    )
    workspace_cfg = json.loads((project / "workspace.json").read_text())
    assert inventory["dut"] == "Uncache"
    assert inventory["project"] == "ut_project"
    assert inventory["testbench"] == "uncache"
    assert inventory["document_mode"] == "derive"
    assert inventory["documents"] == {}
    assert inventory["environment"] == "env/__init__.py"
    assert "tests" in inventory["tests"]
    entry = workspace_cfg["duts"]["Uncache"]
    assert workspace_cfg["fixtures"] == "conftest.py"
    assert entry["testbench"] == inventory["testbench"]
    assert entry["environment"] == inventory["environment"]
    assert entry["tests"] == inventory["tests"]
    assert entry["design_spec"] == inventory["design_spec"]
    assert entry["verification_spec"] == inventory["verification_spec"]
    assert (project / "conftest.py").is_file()
    assert (project / inventory["environment"]).is_file()
    assert (project / "tests").is_dir()
    assert (project / "dut/Uncache/__init__.py").is_file()
    for path_text, expected_hash in inventory["rtl"].items():
        assert path_text in inventory["rtl_paths"]
        rtl_path = workspace / path_text
        assert rtl_path.is_file(), path_text
        digest = hashlib.sha256(rtl_path.read_bytes()).hexdigest()
        assert digest == expected_hash, path_text
    design_text = (project / inventory["design_spec"]).read_text()
    assert "dcache/uncache" in design_text
    assert "XSTop.core_with_l2.core.memBlock.inner_uncache" in design_text
    assert "Uncache" in design_text
    assert type(native_dut).__name__ == "DUTUncache"


@pytest.mark.scenario("S-ACCEPT-SKID-BACKPRESSURE")
async def test_s_accept_skid_backpressure(env):
    """S-ACCEPT-SKID-BACKPRESSURE (requirement Q-REQ-ACCEPT).

    Stimulus: fill the 16 entries (or gate e0 by same-block conflict/drain),
    then deliver two legal LSQ requests on consecutive valid cycles; hold the
    second request and its fields while io_lsq_req_ready=0 until entry release
    or gate release restores readiness.

    Expected/independent oracle: ready is low while the skid buffer is occupied
    or flush/drain stops input; only valid && ready rising edges count as
    acceptance; the unaccepted second request has no idResp/resp or side
    effect; each accepted request yields one idResp and one entry resp; full
    16-entry occupancy blocks new allocation until resp handshake release.

    Completion: accept/skid/occupancy status matches the independent capacity-1
    skid and 16-entry model, no request is lost or duplicated, all staged and
    accepted requests settle in a bounded window, and ready gating matches
    actual acceptance events per cycle.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    reqs = [_mk(XRD, 0x4000 + i * 0x100, 0xFF, i + 1) for i in range(16)]
    sids = []
    for req in reqs:
        idr = await _issue_id(env, req, 8)
        assert idr.mid == req.id
        sids.append(idr.sid)
    assert len(set(sids)) == 16
    r16 = _mk(XRD, 0x5000, 0xFF, 17)
    acc_before = env.transaction_counts()
    await env.issue(r16, timeout_cycles=8)
    await env.wait_cycles(2)
    c = env.transaction_counts()
    assert c["accepted"] == acc_before["accepted"] + 1
    assert c["idresp"] == 16 and c["entries"] == 16 and c["pending"] == 1
    assert env.lsq_req_ready() == 0
    r17 = _mk(XRD, 0x5100, 0xFF, 18)
    task = asyncio.create_task(env.issue(r17, timeout_cycles=64))
    await env.wait_cycles(3)
    assert not task.done()
    assert env.transaction_counts()["accepted"] == 17
    assert env.lsq_req_ready() == 0
    a = await env.next_tl_a(timeout_cycles=8)
    await env.send_tl_d(
        TlDResp(source=a.source, denied=0, data=0xAB, corrupt=0)
    )
    await env.next_resp(timeout_cycles=16)
    for _ in range(20):
        if task.done():
            break
        await env.wait_cycles(1)
    assert task.done()
    await task
    id16 = await env.next_idresp(timeout_cycles=8)
    assert id16.mid == 17
    await env.wait_cycles(2)
    c2 = env.transaction_counts()
    assert c2["accepted"] == 18 and c2["pending"] == 1
    assert env.lsq_req_ready() == 0
    await _drain(env, max_steps=400)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 18 and counts["idresp"] == 18
    assert counts["tl_a"] == 18 and counts["tl_d"] == 18
    assert counts["resp"] == 18
    assert counts["entries"] == 0 and counts["pending"] == 0
    assert counts["inflight"] == 0


@pytest.mark.scenario("S-ACCEPT-CONFLICT-REJECT")
async def test_s_accept_conflict_reject(env):
    """S-ACCEPT-CONFLICT-REJECT (requirement Q-REQ-ACCEPT).

    Stimulus: establish an unmergeable same-block entry (inflight/waitReturn
    or different attributes), offer another same-block request and hold it;
    offer a different-block legal request as control; retry the rejected
    request after the conflict entry drains or is released.

    Expected/independent oracle: an unmergeable same-block request is not
    accepted into e0 (no idResp, existing entry unmodified, held in skid or at
    the port); a different-block request with a free entry is accepted; after
    conflict release the retried request is accepted with matching id/sid.

    Completion: rejected request causes no idResp/resp side effect or entry
    rewrite; control and retried requests each have one idResp and one entry
    resp; all accepted requests settle with no extra responses.
    """
    await env.reset()
    old = _mk(XRD, 0x6000, 0xFF, 1)
    sid_old = (await _issue_id(env, old, 8)).sid
    await env.next_tl_a(timeout_cycles=8)
    conflict = _mk(XWR, 0x6000, 0xFF, 2, data=0xDEADBEEF)
    before = env.transaction_counts()
    await env.issue(conflict, timeout_cycles=8)
    await env.wait_cycles(2)
    held = env.transaction_counts()
    assert held["accepted"] == before["accepted"] + 1
    assert held["idresp"] == 1 and held["entries"] == 1
    assert held["pending"] == 1
    assert env.lsq_req_ready() == 0
    assert env.pending_counts()["tl_a"] == 0
    old_resp = await _serve_one(env, sid_old, data=0xCAFEBABE)
    assert old_resp.id == sid_old and old_resp.data == 0xCAFEBABE
    assert old_resp.is2lq == 1
    id2 = await env.next_idresp(timeout_cycles=8)
    assert id2.mid == 2 and id2.is2lq == 0
    a2 = await env.next_tl_a(timeout_cycles=8)
    assert a2.source == id2.sid and a2.opcode == 1
    assert a2.data == conflict.data and a2.address == 0x6000
    resp2 = await _serve_one(env, id2.sid, data=0x1)
    assert resp2.id == id2.sid and resp2.data == conflict.data
    ctl = _mk(XRD, 0x7000, 0xFF, 3)
    sid3 = (await _issue_id(env, ctl, 8)).sid
    a3 = await env.next_tl_a(timeout_cycles=8)
    assert a3.source == sid3 and a3.address == 0x7000
    resp3 = await _serve_one(env, sid3, data=0x2222)
    assert resp3.data == 0x2222
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 3 and counts["idresp"] == 3
    assert counts["tl_a"] == 3 and counts["tl_d"] == 3 and counts["resp"] == 3


@pytest.mark.scenario("S-MERGE-COMPAT")
async def test_s_merge_compat(env):
    """S-MERGE-COMPAT (requirement Q-REQ-MERGE).

    Stimulus: accept a partial-mask load or store entry that is neither
    inflight/waitReturn nor same-cycle A/D source; then offer a second partial
    request with the same 8-byte paddr/vaddr block, same cmd, nc=1 on both
    sides, same memBackTypeMM and a contiguous aligned union mask (for example
    0x01+0x02=0x03 or 0x0F+0xF0=0xFF), covering load and store.

    Expected/independent oracle: the second request merges into the old entry
    without allocating a new sid; one TL A issue carries the union mask, data
    bytes overridden by the new request mask with other bytes preserved, and
    address aligned to the union mask lowest set bit; both requests share one
    sid and one io_lsq_resp return.

    Completion: A issue count is 1, resp count is 1, merged mask/data/address
    matches the independent byte-level merge model, each accepted request has
    one idResp with the same sid, and no extra A/resp appears.
    """
    await env.reset()
    # Load merge: 0x0F + 0xF0 -> 0xFF at block 0x8000.
    env.set_tl_a_ready(0)
    r1 = _mk(XRD, 0x8000, 0x0F, 1)
    r2 = _mk(XRD, 0x8004, 0xF0, 2)
    i1 = await _issue_id(env, r1, 8)
    await env.wait_cycles(1)
    assert env.pending_counts()["tl_a"] == 0
    i2 = await _issue_id(env, r2, 8)
    assert i1.sid == i2.sid and i2.mid == 2
    env.set_tl_a_ready(1)
    a = await env.next_tl_a(timeout_cycles=8)
    assert a.source == i1.sid and a.opcode == 4
    assert a.mask == 0xFF and a.size == 3 and a.address == 0x8000
    await env.wait_cycles(1)
    assert env.pending_counts()["tl_a"] == 0
    resp = await _serve_one(env, i1.sid, data=0x1122334455667788)
    assert resp.id == i1.sid and resp.data == 0x1122334455667788
    # Store merge: 0x01 + 0x02 -> 0x03 at block 0x9000.
    env.set_tl_a_ready(0)
    s1 = _mk(XWR, 0x9000, 0x01, 3, data=0xAA)
    s2 = _mk(XWR, 0x9001, 0x02, 4, data=0xBB00)
    j1 = await _issue_id(env, s1, 8)
    j2 = await _issue_id(env, s2, 8)
    assert j1.sid == j2.sid and j2.mid == 4
    env.set_tl_a_ready(1)
    b = await env.next_tl_a(timeout_cycles=8)
    assert b.source == j1.sid and b.opcode == 1
    assert b.mask == 0x03 and b.size == 1 and b.address == 0x9000
    assert b.data & 0xFFFF == 0xBBAA
    await env.wait_cycles(1)
    assert env.pending_counts()["tl_a"] == 0
    resp2 = await _serve_one(env, j1.sid, data=0xDEAD)
    assert resp2.id == j1.sid and resp2.data == b.data
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.merge_count == 2
    assert env.checker.model.alloc_count == 2
    counts = env.transaction_counts()
    assert counts["accepted"] == 4 and counts["idresp"] == 4
    assert counts["tl_a"] == 2 and counts["resp"] == 2


@pytest.mark.scenario("S-MERGE-INCOMPATIBLE")
async def test_s_merge_incompatible(env):
    """S-MERGE-INCOMPATIBLE (requirement Q-REQ-MERGE).

    Stimulus: against a same-block valid old entry, separately construct
    incompatible attributes: different cmd (load vs store), mismatched nc,
    different memBackTypeMM, non-contiguous union mask (for example 0x05) or
    union outside the restricted popcount set; also offer a different paddr/
    vaddr block request.

    Expected/independent oracle: incompatible same-block requests never
    silently merge; the old entry keeps its mask/data/address.  A request that
    can allocate or is rejected follows the independent merge-decision model
    with no idResp/side effect when rejected; a different-block request gets a
    new entry and independent return, with A issue count matching entries.

    Completion: the independent model reports zero merged incompatible
    combinations, expected allocate/reject outcomes occur, old fields are
    unchanged, each accepted request has idResp and entry resp, and no
    cross-block or attribute-incompatible A merge occurs.
    """
    await env.reset()

    async def run_case(old_req, bad_req):
        env.set_tl_a_ready(0)
        old_id = await _issue_id(env, old_req, 8)
        await env.wait_cycles(1)
        assert env.pending_counts()["tl_a"] == 0
        before = env.transaction_counts()
        await env.issue(bad_req, timeout_cycles=8)
        await env.wait_cycles(2)
        held = env.transaction_counts()
        assert held["accepted"] == before["accepted"] + 1
        assert held["idresp"] == before["idresp"]
        assert held["entries"] == 1
        assert env.lsq_req_ready() == 0
        env.set_tl_a_ready(1)
        old_a = await env.next_tl_a(timeout_cycles=8)
        assert old_a.source == old_id.sid
        assert old_a.mask == old_req.mask
        assert old_a.address == _a_addr(old_req)
        await env.send_tl_d(
            TlDResp(source=old_id.sid, denied=0, data=0x1234, corrupt=0)
        )
        old_resp = await env.next_resp(timeout_cycles=16)
        assert old_resp.id == old_id.sid
        if old_req.cmd == XRD:
            assert old_resp.data == 0x1234
        bad_id = await env.next_idresp(timeout_cycles=8)
        assert bad_id.mid == bad_req.id
        bad_a = await env.next_tl_a(timeout_cycles=8)
        assert bad_a.source == bad_id.sid
        assert bad_a.opcode == (4 if bad_req.cmd == XRD else 1)
        assert bad_a.size == mask_size_code(bad_req.mask)
        assert bad_a.address == _a_addr(bad_req)
        assert bad_a.mask == bad_req.mask
        assert bad_a.nc == bad_req.nc and bad_a.mm == bad_req.memBackTypeMM
        if bad_req.cmd == XWR:
            assert bad_a.data == bad_req.data
        bad_resp = await _serve_one(env, bad_id.sid, data=0x5678)
        if bad_req.cmd == XRD:
            assert bad_resp.data == 0x5678
        else:
            assert bad_resp.data == bad_req.data

    cases = [
        (_mk(XRD, 0xA000, 0x0F, 1, nc=1, mm=0),
         _mk(XWR, 0xA004, 0xF0, 2, data=0xBEEF, nc=1, mm=0)),
        (_mk(XRD, 0xA100, 0x0F, 3, nc=1, mm=0),
         _mk(XRD, 0xA104, 0xF0, 4, nc=0, mm=0)),
        (_mk(XRD, 0xA200, 0x0F, 5, nc=1, mm=0),
         _mk(XRD, 0xA204, 0xF0, 6, nc=1, mm=1)),
        (_mk(XRD, 0xA300, 0x01, 7, nc=1, mm=0),
         _mk(XRD, 0xA302, 0x04, 8, nc=1, mm=0)),
    ]
    for old_req, bad_req in cases:
        await run_case(old_req, bad_req)
    # Different-block control must allocate independently.
    env.set_tl_a_ready(1)
    old = _mk(XRD, 0xC000, 0xFF, 10)
    sid_old = (await _issue_id(env, old)).sid
    await env.next_tl_a(timeout_cycles=8)
    ctl = _mk(XRD, 0xD000, 0xFF, 11)
    sid_ctl = (await _issue_id(env, ctl)).sid
    assert sid_ctl != sid_old
    r_old = await _serve_one(env, sid_old, data=0x10)
    assert r_old.id == sid_old and r_old.data == 0x10
    a_ctl = await env.next_tl_a(timeout_cycles=8)
    assert a_ctl.source == sid_ctl and a_ctl.address == 0xD000
    r_ctl = await _serve_one(env, sid_ctl, data=0x20)
    assert r_ctl.id == sid_ctl and r_ctl.data == 0x20
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.merge_count == 0
    counts = env.transaction_counts()
    assert counts["accepted"] == 10 and counts["idresp"] == 10
    assert counts["resp"] == 10


@pytest.mark.scenario("S-MERGE-BUSY-ALLOC-WAITSAME")
async def test_s_merge_busy_alloc_waitsame(env):
    """S-MERGE-BUSY-ALLOC-WAITSAME (requirement Q-REQ-MERGE).

    Stimulus: establish a same-block old entry in inflight, waitReturn, or
    exactly being issued on TL A or serving as the same-cycle D response
    source; then offer a same-block request whose other merge attributes are
    legal; the TL D model controls response latency/order.

    Expected/independent oracle: a busy or same-cycle-competing old entry is
    not mergeable; the new request allocates a new entry in waitSame, does not
    issue A while waitSame, and becomes issuable only after the old entry's D
    response cycle clears same-block valid entries' waitSame; old data/response
    are unaffected and both entries issue A and return resp exactly once.

    Completion: old entry is unmodified and not reissued before its D, the new
    entry issues once after waitSame clears, both idResp/sid and resp pairs
    reconcile, and no extra responses appear in the bounded window.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    old = _mk(XRD, 0xE000, 0x0F, 1)
    sid_old = (await _issue_id(env, old)).sid
    await env.next_tl_a(timeout_cycles=8)
    new = _mk(XRD, 0xE004, 0xF0, 2)
    sid_new = (await _issue_id(env, new)).sid
    assert sid_new != sid_old
    assert env.checker.model.alloc_count == 2
    assert env.checker.model.merge_count == 0
    await env.wait_cycles(3)
    assert env.pending_counts()["tl_a"] == 0
    await env.send_tl_d(TlDResp(source=sid_old, denied=0, data=0xAAAA, corrupt=0))
    resp_old = await env.next_resp(timeout_cycles=16)
    assert resp_old.id == sid_old and resp_old.data == 0xAAAA
    a_new = await env.next_tl_a(timeout_cycles=8)
    assert a_new.source == sid_new
    assert a_new.mask == 0xF0 and a_new.address == 0xE004
    assert a_new.size == 2
    await env.send_tl_d(TlDResp(source=sid_new, denied=0, data=0xBBBB, corrupt=0))
    resp_new = await env.next_resp(timeout_cycles=16)
    assert resp_new.id == sid_new and resp_new.data == 0xBBBB
    # Phase B: waitReturn old entry held by resp backpressure.
    env.set_lsq_resp_ready(0)
    old2 = _mk(XRD, 0xE100, 0xFF, 3)
    sid2 = (await _issue_id(env, old2)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.send_tl_d(TlDResp(source=sid2, denied=0, data=0xCCCC, corrupt=0))
    await env.wait_cycles(2)
    assert env.last_snapshot().resp_valid == 1
    assert env.last_snapshot().resp_ready == 0
    bad = _mk(XRD, 0xE100, 0xFF, 4)
    before = env.transaction_counts()
    await env.issue(bad, timeout_cycles=8)
    await env.wait_cycles(2)
    held = env.transaction_counts()
    assert held["accepted"] == before["accepted"] + 1
    assert held["idresp"] == before["idresp"]
    assert held["entries"] == 1 and held["pending"] == 1
    assert env.lsq_req_ready() == 0
    env.set_lsq_resp_ready(1)
    r_old2 = await env.next_resp(timeout_cycles=16)
    assert r_old2.id == sid2 and r_old2.data == 0xCCCC
    sid_bad = (await env.next_idresp(timeout_cycles=8)).sid
    await env.next_tl_a(timeout_cycles=8)
    r_bad = await _serve_one(env, sid_bad, data=0xDDDD)
    assert r_bad.data == 0xDDDD
    # Phase C: same-tick contention where the old same-block entry is issued
    # on TL A in the cycle the new request is evaluated at e0 -> alloc waitSame.
    env.set_tl_a_ready(0)
    old3 = _mk(XRD, 0xE200, 0x0F, 5)
    sid_old3 = (await _issue_id(env, old3)).sid
    await env.wait_cycles(1)
    assert env.last_snapshot().tl_a_valid == 1
    new3 = _mk(XRD, 0xE204, 0xF0, 6)
    env.set_tl_a_ready(1)
    await env.issue(new3, timeout_cycles=8)
    a_old3 = await env.next_tl_a(timeout_cycles=8)
    assert a_old3.source == sid_old3 and a_old3.mask == 0x0F
    id_new3 = await env.next_idresp(timeout_cycles=8)
    assert id_new3.mid == 6 and id_new3.sid != sid_old3
    assert env.checker.model.merge_count == 0
    await env.wait_cycles(2)
    assert env.pending_counts()["tl_a"] == 0
    await env.send_tl_d(
        TlDResp(source=sid_old3, denied=0, data=0x3333, corrupt=0)
    )
    a_new3 = await env.next_tl_a(timeout_cycles=8)
    assert a_new3.source == id_new3.sid
    assert a_new3.mask == 0xF0 and a_new3.address == 0xE204 and a_new3.size == 2
    r_old3 = await env.next_resp(timeout_cycles=16)
    assert r_old3.id == sid_old3 and r_old3.data == 0x3333
    await env.send_tl_d(
        TlDResp(source=id_new3.sid, denied=0, data=0x4444, corrupt=0)
    )
    r_new3 = await env.next_resp(timeout_cycles=16)
    assert r_new3.id == id_new3.sid and r_new3.data == 0x4444
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.merge_count == 0
    counts = env.transaction_counts()
    assert counts["accepted"] == 6 and counts["resp"] == 6


@pytest.mark.scenario("S-IDRESP-ALLOC-MERGE")
async def test_s_idresp_alloc_merge(env):
    """S-IDRESP-ALLOC-MERGE (requirement Q-REQ-IDRESP).

    Stimulus: issue multiple legal requests over consecutive cycles with
    distinct mid values, address blocks and mixed load/store cmds, keeping each
    valid/fields until handshake; include at least one request mergeable with
    an existing entry alongside new allocations; the TL model returns legal D.

    Expected/independent oracle: every accepted request produces exactly one
    single-cycle io_lsq_idResp_valid pulse on the next beat with bits_mid equal
    to its id, bits_sid equal to the allocated/merged entry and
    bits_is2lq=(cmd!=XWR); merged requests share one sid matching
    io_lsq_resp_bits_id; unaccepted requests produce no idResp and there is no
    ready handshake or multi-cycle/duplicate idResp.

    Completion: accepted count equals idResp count, per-request mid/sid/is2lq
    matches the independent mapping, entry resp.id equals its sid, and no
    unmatched or duplicate idResp exists (nc field remains under
    S-IDRESP-NC-GAP).
    """
    await env.reset()
    env.set_tl_a_ready(0)
    reqs = [
        _mk(XRD, 0x10000, 0x0F, 1),
        _mk(XWR, 0x11000, 0xFF, 2, data=0x0123456789ABCDEF),
        _mk(XRD, 0x12000, 0xFF, 3),
        _mk(XRD, 0x10004, 0xF0, 4),
    ]
    id_by_mid = {}
    for req in reqs:
        idr = await _issue_id(env, req, 8)
        assert idr.mid == req.id
        assert idr.is2lq == (1 if req.cmd != XWR else 0)
        assert 0 <= idr.sid <= 15
        id_by_mid[req.id] = idr
    assert id_by_mid[4].sid == id_by_mid[1].sid
    assert len({id_by_mid[i].sid for i in (1, 2, 3)}) == 3
    assert env.checker.model.merge_count == 1
    assert env.checker.model.alloc_count == 3
    sid_req = {}
    for req in reqs[:3]:
        sid_req[id_by_mid[req.id].sid] = req
    env.set_tl_a_ready(1)
    served = {}
    resps = {}
    d_data = {}
    for _ in range(120):
        if len(served) == 3 and len(resps) == 3:
            break
        moved = False
        if env.pending_counts()["tl_a"] > 0:
            a = await env.next_tl_a(timeout_cycles=1)
            assert a.source in sid_req and a.source not in served
            req = sid_req[a.source]
            if a.source == id_by_mid[1].sid:
                assert a.opcode == 4 and a.mask == 0xFF
                assert a.size == 3 and a.address == 0x10000
            else:
                assert a.opcode == (4 if req.cmd == XRD else 1)
                assert a.size == mask_size_code(req.mask)
                assert a.address == _a_addr(req)
                assert a.mask == req.mask
                assert a.nc == req.nc and a.mm == req.memBackTypeMM
                if req.cmd == XWR:
                    assert a.data == req.data
            served[a.source] = a
            d_data[a.source] = 0xD000 + a.source
            await env.send_tl_d(
                TlDResp(
                    source=a.source,
                    denied=0,
                    data=d_data[a.source],
                    corrupt=0,
                )
            )
            moved = True
        if env.pending_counts()["resp"] > 0:
            r = await env.next_resp(timeout_cycles=1)
            assert r.id not in resps
            resps[r.id] = r
            moved = True
        if not moved:
            await env.wait_cycles(1)
    assert set(served) == set(sid_req) == set(resps)
    for sid, req in sid_req.items():
        resp = resps[sid]
        exp_data = d_data[sid] if req.cmd == XRD else req.data
        assert resp.data == exp_data
        assert resp.is2lq == (1 if req.cmd == XRD else 0)
        assert resp.error == 0 and resp.nderr == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 4 and counts["idresp"] == 4
    assert counts["tl_a"] == 3 and counts["tl_d"] == 3 and counts["resp"] == 3


@pytest.mark.scenario("S-IDRESP-ALLOC-MERGE")
async def test_idresp_mid_range_extremes(env):
    """S-IDRESP-ALLOC-MERGE: idResp mid covers the 0 and 127 extremes.

    Stimulus: accept a load with id=0 and a store with id=127 at distinct
    blocks while TL A is backpressured, then release and complete both.

    Expected/independent oracle: each accepted request produces exactly one
    idResp with mid equal to the request id, distinct allocated sids, and
    is2lq=(cmd!=XWR); each entry issues once and returns once with matching
    data/id/is2lq and zero error flags.

    Completion: two idResp pulses with mid 0/127, two A issues, two resp
    returns, and empty model state at finish.
    """
    await env.reset()
    env.set_tl_a_ready(0)
    reqs = [
        _mk(XRD, 0x131000, 0xFF, 0),
        _mk(XWR, 0x132000, 0xFF, 127, data=0x0123456789ABCDEF),
    ]
    id_by_mid = {}
    for req in reqs:
        idr = await _issue_id(env, req, 8)
        assert idr.mid == req.id
        assert idr.is2lq == (1 if req.cmd != XWR else 0)
        id_by_mid[req.id] = idr
    assert id_by_mid[0].sid != id_by_mid[127].sid
    env.set_tl_a_ready(1)
    served = {}
    resps = {}
    for _ in range(80):
        if len(served) == 2 and len(resps) == 2:
            break
        moved = False
        if env.pending_counts()["tl_a"] > 0:
            a = await env.next_tl_a(timeout_cycles=1)
            assert a.source not in served
            served[a.source] = a
            await env.send_tl_d(
                TlDResp(source=a.source, denied=0, data=0x5A5A, corrupt=0)
            )
            moved = True
        if env.pending_counts()["resp"] > 0:
            r = await env.next_resp(timeout_cycles=1)
            assert r.id not in resps
            resps[r.id] = r
            moved = True
        if not moved:
            await env.wait_cycles(1)
    assert set(served) == set(resps) == {id_by_mid[0].sid, id_by_mid[127].sid}
    for req in reqs:
        sid = id_by_mid[req.id].sid
        resp = resps[sid]
        assert resp.data == (0x5A5A if req.cmd == XRD else req.data)
        assert resp.is2lq == (1 if req.cmd == XRD else 0)
        assert resp.error == 0 and resp.nderr == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 2 and counts["idresp"] == 2
    assert counts["tl_a"] == 2 and counts["tl_d"] == 2 and counts["resp"] == 2


@pytest.mark.scenario("S-ISSUE-FIELDS")
async def test_s_issue_fields(env):
    """S-ISSUE-FIELDS (requirement Q-TL-ISSUE).

    Stimulus: after reset issue legal single load and single store requests
    spanning different mask popcounts (single byte, half word, full word) and
    NC/MM combinations under io_enableOutstanding=0 and 1; apply TL A ready
    backpressure and release so entries become issuable.

    Expected/independent oracle: each issuable entry handshakes
    auto_client_out_a_valid && ready exactly once with load=Get and store=Put,
    size/address/mask/data derived from request attributes and byte
    coordinates, aligned block address, bits_source equal to sid, matching
    NC/MM user bits; while ready=0 valid and all A bits stay stable; entries
    in inflight/waitSame/waitReturn never reissue.

    Completion: each issuable entry emits exactly once, A fields match the
    independent request-generation model, issued source set maps one-to-one to
    legal D response sources, and no extra A request appears in the bounded
    window or changes under backpressure.
    """
    await env.reset()
    total = 0
    for phase, outstanding in enumerate((0, 1)):
        base = 0x20000 + phase * 0x1000
        reqs = [
            _mk(XRD, base, 0x01, 1 + 4 * phase, nc=0, mm=0),
            _mk(
                XWR,
                base + 0x1000,
                0x03,
                2 + 4 * phase,
                data=0x1122334455667788,
                nc=1,
                mm=0,
            ),
            _mk(XRD, base + 0x2000, 0xFF, 3 + 4 * phase, nc=0, mm=1),
            _mk(
                XWR,
                base + 0x3000,
                0xFF,
                4 + 4 * phase,
                data=0x8877665544332211,
                nc=1,
                mm=1,
            ),
            _mk(
                XWR,
                base + 0x4000,
                0x01,
                5 + 4 * phase,
                data=0x5566778899AABBCC,
                nc=0,
                mm=1,
            ),
        ]
        env.set_enable_outstanding(outstanding)
        env.set_tl_a_ready(0)
        req_by_sid = {}
        for req in reqs:
            idr = await _issue_id(env, req, 8)
            assert idr.mid == req.id
            assert idr.is2lq == (1 if req.cmd != XWR else 0)
            assert idr.sid not in req_by_sid
            req_by_sid[idr.sid] = req
        await env.wait_cycles(2)
        assert env.pending_counts()["tl_a"] == 0
        snap1 = env.last_snapshot()
        assert snap1.tl_a_valid == 1
        stable = (
            snap1.tl_a_opcode,
            snap1.tl_a_size,
            snap1.tl_a_source,
            snap1.tl_a_address,
            snap1.tl_a_nc,
            snap1.tl_a_mm,
            snap1.tl_a_mask,
            snap1.tl_a_data,
        )
        await env.wait_cycles(2)
        snap2 = env.last_snapshot()
        assert snap2.tl_a_valid == 1
        assert (
            snap2.tl_a_opcode,
            snap2.tl_a_size,
            snap2.tl_a_source,
            snap2.tl_a_address,
            snap2.tl_a_nc,
            snap2.tl_a_mm,
            snap2.tl_a_mask,
            snap2.tl_a_data,
        ) == stable
        env.set_tl_a_ready(1)
        served = {}
        resps = {}
        d_data = {}
        for _ in range(160):
            if len(served) == len(req_by_sid) and len(resps) == len(req_by_sid):
                break
            moved = False
            if env.pending_counts()["tl_a"] > 0:
                a = await env.next_tl_a(timeout_cycles=1)
                assert a.source in req_by_sid and a.source not in served
                req = req_by_sid[a.source]
                assert a.opcode == (4 if req.cmd == XRD else 1)
                assert a.size == mask_size_code(req.mask)
                assert a.address == _a_addr(req)
                assert a.mask == req.mask
                assert a.nc == req.nc and a.mm == req.memBackTypeMM
                if req.cmd == XWR:
                    assert a.data == req.data
                served[a.source] = a
                d_data[a.source] = 0xD000 + a.source
                await env.send_tl_d(
                    TlDResp(
                        source=a.source,
                        denied=0,
                        data=d_data[a.source],
                        corrupt=0,
                    )
                )
                moved = True
            if env.pending_counts()["resp"] > 0:
                r = await env.next_resp(timeout_cycles=1)
                assert r.id not in resps
                resps[r.id] = r
                moved = True
            if not moved:
                await env.wait_cycles(1)
        assert set(served) == set(req_by_sid) == set(resps)
        for sid, req in req_by_sid.items():
            resp = resps[sid]
            exp_data = d_data[sid] if req.cmd == XRD else req.data
            assert resp.data == exp_data
            assert resp.is2lq == (1 if req.cmd == XRD else 0)
            assert resp.error == 0 and resp.nderr == 0
        total += len(reqs)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == total and counts["idresp"] == total
    assert counts["tl_a"] == total and counts["tl_d"] == total
    assert counts["resp"] == total


@pytest.mark.scenario("S-ISSUE-SAME-BLOCK-WAIT")
async def test_s_issue_same_block_wait(env):
    """S-ISSUE-SAME-BLOCK-WAIT (requirement Q-TL-ISSUE).

    Stimulus: issue same-block first request A and different-block request C,
    accept A on TL A; then create same-block entry B in waitSame (for example
    old entry busy forcing allocation); observe the A channel with tl_a_ready=1
    before A's D response, return A's legal D response by source, then unblock
    B.

    Expected/independent oracle: before A's D response beat, same-block valid
    non-waitReturn entry B remains waitSame and emits no A request; after A's D
    response clears same-block waitSame, B issues exactly once with
    independently correct fields; C's issue is not blocked by B's same-block
    wait beyond the outstanding mode.

    Completion: B's A issue count is 0 before A's response and exactly 1 after,
    A/B/C each return one resp, and no deadlock or extra A issue occurs.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    sid_a = (await _issue_id(env, _mk(XRD, 0x30000, 0xFF, 1))).sid
    await env.next_tl_a(timeout_cycles=8)
    sid_c = (await _issue_id(env, _mk(XRD, 0x31000, 0xFF, 2))).sid
    a_c = await env.next_tl_a(timeout_cycles=8)
    assert a_c.source == sid_c
    sid_b = (await _issue_id(env, _mk(XRD, 0x30000, 0x0F, 3))).sid
    assert sid_b != sid_a
    await env.wait_cycles(3)
    assert env.pending_counts()["tl_a"] == 0
    assert env.transaction_counts()["tl_a"] == 2
    await env.send_tl_d(TlDResp(source=sid_a, denied=0, data=0xAAA, corrupt=0))
    a_b = await env.next_tl_a(timeout_cycles=8)
    assert a_b.source == sid_b and a_b.mask == 0x0F and a_b.address == 0x30000
    await env.send_tl_d(TlDResp(source=sid_b, denied=0, data=0xBBB, corrupt=0))
    await env.send_tl_d(TlDResp(source=sid_c, denied=0, data=0xCCC, corrupt=0))
    resps = [await env.next_resp(timeout_cycles=16) for _ in range(3)]
    assert {r.id for r in resps} == {sid_a, sid_b, sid_c}
    by_id = {r.id: r for r in resps}
    assert by_id[sid_a].data == 0xAAA
    assert by_id[sid_b].data == 0xBBB
    assert by_id[sid_c].data == 0xCCC
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.tl_a_count == 3


@pytest.mark.scenario("S-ISSUE-STATE-EXCLUDE")
async def test_s_issue_state_exclude(env):
    """S-ISSUE-STATE-EXCLUDE (requirement Q-TL-ISSUE).

    Stimulus: construct an inflight entry awaiting D, a waitReturn entry with
    io_lsq_resp_ready=0 after D, and a waitSame entry; keep auto_client_out_a_ready=1
    in that window while issuing an independent issuable entry D as positive
    control.

    Expected/independent oracle: inflight, waitSame and waitReturn entries
    produce no new A issue; only issuable D issues once by priority order;
    waitReturn is not reissued before io_lsq_resp_valid && ready releases it,
    and A valid fields stay stable.

    Completion: each excluded-state entry has zero duplicate A issues in the
    observation window, control D issues once and settles, and subsequent D/
    resp state transitions reconcile with the independent model.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    sid1 = (await _issue_id(env, _mk(XRD, 0x40000, 0xFF, 1))).sid
    a1 = await env.next_tl_a(timeout_cycles=8)
    assert a1.source == sid1
    sid2 = (await _issue_id(env, _mk(XRD, 0x40000, 0x0F, 2))).sid
    assert sid2 != sid1
    env.set_lsq_resp_ready(0)
    sid3 = (await _issue_id(env, _mk(XRD, 0x41000, 0xFF, 3))).sid
    a3 = await env.next_tl_a(timeout_cycles=8)
    assert a3.source == sid3
    await env.send_tl_d(TlDResp(source=sid3, denied=0, data=0x333, corrupt=0))
    await env.wait_cycles(2)
    assert env.last_snapshot().resp_valid == 1
    assert env.last_snapshot().resp_ready == 0
    sid4 = (await _issue_id(env, _mk(XRD, 0x42000, 0xFF, 4))).sid
    a4 = await env.next_tl_a(timeout_cycles=8)
    assert a4.source == sid4
    await env.wait_cycles(3)
    assert env.pending_counts()["tl_a"] == 0
    assert env.transaction_counts()["tl_a"] == 3
    env.set_lsq_resp_ready(1)
    r3 = await env.next_resp(timeout_cycles=16)
    assert r3.id == sid3 and r3.data == 0x333
    await env.send_tl_d(TlDResp(source=sid1, denied=0, data=0x111, corrupt=0))
    r1 = await env.next_resp(timeout_cycles=16)
    assert r1.id == sid1 and r1.data == 0x111
    a2 = await env.next_tl_a(timeout_cycles=8)
    assert a2.source == sid2 and a2.mask == 0x0F
    await env.send_tl_d(TlDResp(source=sid2, denied=0, data=0x222, corrupt=0))
    await env.send_tl_d(TlDResp(source=sid4, denied=0, data=0x444, corrupt=0))
    r2 = await env.next_resp(timeout_cycles=16)
    assert r2.id == sid2 and r2.data == 0x222
    r4 = await env.next_resp(timeout_cycles=16)
    assert r4.id == sid4 and r4.data == 0x444
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.tl_a_count == 4


@pytest.mark.scenario("S-OUTSTANDING-SERIAL")
async def test_s_outstanding_serial(env):
    """S-OUTSTANDING-SERIAL (requirement Q-OUTSTANDING).

    Stimulus: set io_enableOutstanding=0; issue at least three different-block
    legal requests with handshake while auto_client_out_a_ready=1; the TL D
    model returns single-cycle D responses with legal latency/order and source
    matching issued entries.

    Expected/independent oracle: in serial mode at most one A request is in
    flight at any time; no second A issues before the first D response settles
    the entry, and no early io_lsq_resp appears; subsequent requests complete
    through the serial state progression with inflight returning to zero.

    Completion: every accepted request has one D response attribution and one
    LSQ resp, max inflight count is 1, no loss/duplication or cross-entry
    misattribution occurs, and the bounded observation window has no extra
    requests/responses with final inflight count zero.
    """
    await env.reset()
    env.set_enable_outstanding(0)
    reqs = [
        _mk(XRD, 0x50000, 0xFF, 1),
        _mk(XRD, 0x50100, 0xFF, 2),
        _mk(XRD, 0x50200, 0xFF, 3),
    ]
    sids = []
    for req in reqs:
        sids.append((await _issue_id(env, req, 8)).sid)
    assert len(set(sids)) == 3
    await env.wait_cycles(3)
    assert env.transaction_counts()["tl_a"] == 1
    assert env.transaction_counts()["inflight"] == 1
    assert env.pending_counts()["tl_a"] == 1
    assert env.transaction_counts()["resp"] == 0
    resp_ids = []
    a_sources = []
    for idx in range(3):
        a = await env.next_tl_a(timeout_cycles=8)
        a_sources.append(a.source)
        assert a.source in sids
        await env.wait_cycles(2)
        assert env.transaction_counts()["tl_a"] == idx + 1
        assert env.pending_counts()["tl_a"] == 0
        assert env.transaction_counts()["resp"] == idx
        await env.send_tl_d(
            TlDResp(source=a.source, denied=0, data=0x100 + idx, corrupt=0)
        )
        resp = await env.next_resp(timeout_cycles=16)
        resp_ids.append(resp.id)
        assert resp.data == 0x100 + idx
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert len(set(a_sources)) == 3
    assert set(resp_ids) == set(sids)
    assert env.checker.model.max_inflight == 1


@pytest.mark.scenario("S-OUTSTANDING-CONCURRENT")
async def test_s_outstanding_concurrent(env):
    """S-OUTSTANDING-CONCURRENT (requirement Q-OUTSTANDING).

    Stimulus: set io_enableOutstanding=1; issue at least four different-block
    legal requests (mixed load/store) with auto_client_out_a_ready=1; the TL D
    model returns single-cycle responses with different latency/order and
    source matching currently inflight entries.

    Expected/independent oracle: multiple A requests may be in flight; each D
    response attributes by source to its entry and produces the matching
    io_lsq_resp; each entry returns exactly once with its own data/id/error/
    nderr, the inflight count tracks A/D events and returns to zero, and no
    cross-source data or error crosstalk occurs.

    Completion: issued sources and D response sources correspond one-to-one,
    every accepted request reconciles to one resp per entry, inflight count
    ends at zero, and the bounded window has no extra A/D/resp.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    reqs = [
        _mk(XRD, 0x50000, 0xFF, 1),
        _mk(XWR, 0x50100, 0xFF, 2, data=0x2222222222222222),
        _mk(XRD, 0x50200, 0xFF, 3),
        _mk(XWR, 0x50300, 0xFF, 4, data=0x4444444444444444),
    ]
    sid_by_mid = {}
    for req in reqs:
        sid_by_mid[req.id] = (await _issue_id(env, req, 8)).sid
    sids = list(sid_by_mid.values())
    assert len(set(sids)) == 4
    a_list = [await env.next_tl_a(timeout_cycles=8) for _ in range(4)]
    assert {a.source for a in a_list} == set(sids)
    data_for_sid = {}
    for sid in (sids[2], sids[3], sids[0], sids[1]):
        data_for_sid[sid] = 0xD0000000 + sid
        await env.send_tl_d(
            TlDResp(source=sid, denied=0, data=data_for_sid[sid], corrupt=0)
        )
    resps = [await env.next_resp(timeout_cycles=16) for _ in range(4)]
    assert {r.id for r in resps} == set(sids)
    by_id = {r.id: r for r in resps}
    for req in reqs:
        sid = sid_by_mid[req.id]
        resp = by_id[sid]
        exp_data = data_for_sid[sid] if req.cmd == XRD else req.data
        assert resp.data == exp_data
        assert resp.is2lq == (1 if req.cmd == XRD else 0)
        assert resp.error == 0 and resp.nderr == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.max_inflight >= 2
    counts = env.transaction_counts()
    assert counts["accepted"] == 4 and counts["tl_a"] == 4
    assert counts["tl_d"] == 4 and counts["resp"] == 4


@pytest.mark.scenario("S-TLRESP-ERRORS")
async def test_s_tlresp_errors(env):
    """S-TLRESP-ERRORS (requirement Q-TL-RESP).

    Stimulus: for issued load and store requests, the D model returns all four
    single-cycle denied/corrupt combinations by source:
    denied=1/corrupt=0, denied=0/corrupt=1, denied=1/corrupt=1 and
    denied=0/corrupt=0, with data jitter independent of error bits.

    Expected/independent oracle: denied=1 sets nderr=1; corrupt=1 with
    denied=0 sets derr(error)=1 and nderr=0; denied=1 and corrupt=1 sets
    nderr=1 with error=0 (denied priority); normal sets error=0/nderr=0;
    entries transition inflight to waitReturn and subsequent io_lsq_resp
    error/nderr reflects the truth table without crosstalk.

    Completion: every issued request of each combination has exactly one D
    response and one subsequent resp; error/nderr match the truth table; no
    flag crosstalk, loss or duplicate response occurs and no extra event
    appears in the bounded window.
    """
    await env.reset()
    combos = ((1, 0), (0, 1), (1, 1), (0, 0))
    index = 0
    for cmd in (XRD, XWR):
        for denied, corrupt in combos:
            addr = 0x60000 + index * 0x100
            req = _mk(cmd, addr, 0xFF, 1 + index, data=0x5500 + index)
            sid = (await _issue_id(env, req)).sid
            tl_a = await env.next_tl_a(timeout_cycles=8)
            assert tl_a.source == sid
            assert tl_a.opcode == (4 if cmd == XRD else 1)
            data = 0xA5A50000 + index
            snap = await _send_d(
                env, sid, data=data, denied=denied, corrupt=corrupt
            )
            exp_error = 1 if corrupt and not denied else 0
            exp_nderr = 1 if denied else 0
            if cmd == XWR and (denied or corrupt):
                assert snap.reri_valid == 1
            else:
                assert snap.reri_valid == 0
            resp = await env.next_resp(timeout_cycles=16)
            assert resp.id == sid
            assert resp.is2lq == (1 if cmd == XRD else 0)
            assert resp.error == exp_error and resp.nderr == exp_nderr
            assert resp.data == (data if cmd == XRD else req.data)
            index += 1
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 8 and counts["resp"] == 8


@pytest.mark.scenario("S-TLRESP-WAITSAME-CLEAR")
async def test_s_tlresp_waitsame_clear(env):
    """S-TLRESP-WAITSAME-CLEAR (requirement Q-TL-RESP).

    Stimulus: establish same-block first inflight entry A and waiting entry B
    (allocated in waitSame because A is busy), plus different-block entry C;
    the D model returns one single-cycle D response for A (normal or
    representative error combination) while observing TL A and subsequent
    issuance.

    Expected/independent oracle: A's D beat changes A from inflight to
    waitReturn and clears waitSame on same-block valid entry B; B subsequently
    issues exactly one A with source=B; A and B each return one resp; C is
    unaffected by the same-block wait clear; waitReturn A does not reissue
    before resp handshake release.

    Completion: B's A issue count transitions 0 to 1 only after A's D response
    beat, A/B/C each return one resp, and no stale state or extra request
    remains.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    a = _mk(XRD, 0x70000, 0xFF, 1)
    sid_a = (await _issue_id(env, a)).sid
    await env.next_tl_a(timeout_cycles=8)
    b = _mk(XRD, 0x70000, 0x0F, 2)
    sid_b = (await _issue_id(env, b)).sid
    assert sid_b != sid_a
    c = _mk(XRD, 0x71000, 0xFF, 3)
    sid_c = (await _issue_id(env, c)).sid
    a_c = await env.next_tl_a(timeout_cycles=8)
    assert a_c.source == sid_c
    await env.wait_cycles(2)
    assert env.pending_counts()["tl_a"] == 0
    await env.send_tl_d(TlDResp(source=sid_a, denied=0, data=0x111, corrupt=1))
    a_b = await env.next_tl_a(timeout_cycles=8)
    assert a_b.source == sid_b and a_b.mask == 0x0F and a_b.address == 0x70000
    await env.send_tl_d(TlDResp(source=sid_b, denied=0, data=0x222, corrupt=0))
    await env.send_tl_d(TlDResp(source=sid_c, denied=0, data=0x333, corrupt=0))
    resps = [await env.next_resp(timeout_cycles=16) for _ in range(3)]
    assert {r.id for r in resps} == {sid_a, sid_b, sid_c}
    by_id = {r.id: r for r in resps}
    assert by_id[sid_a].data == 0x111 and by_id[sid_a].error == 1
    assert by_id[sid_a].nderr == 0
    assert by_id[sid_b].data == 0x222
    assert by_id[sid_c].data == 0x333
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.tl_a_count == 3


@pytest.mark.scenario("S-LSQRESP-ORDER-BACKPRESSURE")
async def test_s_lsqresp_order_backpressure(env):
    """S-LSQRESP-ORDER-BACKPRESSURE (requirement Q-LSQ-RESP).

    Stimulus: make multiple entries reach waitReturn through accepted load/
    store requests and matching D responses, covering both is2lq modes and
    normal/denied/corrupt error combinations; hold io_lsq_resp_ready=0 for
    several cycles observing io_lsq_resp_valid, then release ready=1 for
    one-by-one consumption, and issue a new request after release to check
    reuse.

    Expected/independent oracle: resp.valid and bits select waitReturn entries
    by priority; under ready=0 valid and data/id/is2lq/error/nderr remain
    stable; each valid&&ready rising edge consumes one entry with that entry's
    data (load D-updated, store own data), id equal to sid, is2lq=(cmd==XRD),
    error/nderr matching its record; each entry returns once and merged
    requests share one resp.

    Completion: allocated and returned entries reconcile item by item, all
    waitReturn entries handshake once, valid/bits show no jitter during
    backpressure, released entries can be reused with no extra resp, and no
    unmatched resp appears.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    env.set_tl_a_ready(0)
    env.set_lsq_resp_ready(0)
    reqs = [
        _mk(XRD, 0x80000, 0xFF, 1),
        _mk(XWR, 0x81000, 0xFF, 2, data=0x2222222222222222),
        _mk(XRD, 0x82000, 0xFF, 3),
        _mk(XWR, 0x83000, 0xFF, 4, data=0x4444444444444444),
        _mk(XRD, 0x84000, 0x01, 5),
        _mk(XRD, 0x84001, 0x02, 6),
    ]
    sid_by_mid = {}
    for req in reqs:
        idr = await _issue_id(env, req, 8)
        assert idr.mid == req.id
        sid_by_mid[req.id] = idr.sid
    assert sid_by_mid[5] == sid_by_mid[6]
    entry_reqs = {}
    for req in reqs:
        entry_reqs.setdefault(sid_by_mid[req.id], []).append(req)
    assert len(entry_reqs) == 5
    env.set_tl_a_ready(1)
    a_list = [await env.next_tl_a(timeout_cycles=8) for _ in range(5)]
    assert {a.source for a in a_list} == set(entry_reqs)
    assert len({a.source for a in a_list}) == 5
    sid_by_mid_req = {sid_by_mid[r.id]: r for r in reqs[:4]}
    merged_sid = sid_by_mid[5]
    plan = {
        sid_by_mid[1]: (0, 0, 0xD000000000000001),
        sid_by_mid[2]: (1, 0, 0),
        sid_by_mid[3]: (0, 1, 0xD000000000000003),
        sid_by_mid[4]: (1, 1, 0),
        merged_sid: (0, 0, 0xD000000000000005),
    }
    for sid, (denied, corrupt, data) in plan.items():
        await env.send_tl_d(
            TlDResp(source=sid, denied=denied, data=data, corrupt=corrupt)
        )
    await env.wait_cycles(2)
    snap = env.last_snapshot()
    assert snap.resp_valid == 1 and snap.resp_ready == 0
    stable = (
        snap.resp_data,
        snap.resp_id,
        snap.resp_is2lq,
        snap.resp_error,
        snap.resp_nderr,
    )
    await env.wait_cycles(3)
    snap2 = env.last_snapshot()
    assert (
        snap2.resp_data,
        snap2.resp_id,
        snap2.resp_is2lq,
        snap2.resp_error,
        snap2.resp_nderr,
    ) == stable
    env.set_lsq_resp_ready(1)
    resps = [await env.next_resp(timeout_cycles=16) for _ in range(5)]
    assert [r.id for r in resps] == sorted(entry_reqs)
    by_id = {r.id: r for r in resps}
    for sid, (denied, corrupt, data) in plan.items():
        resp = by_id[sid]
        if sid in sid_by_mid_req:
            req = sid_by_mid_req[sid]
            exp_data = data if req.cmd == XRD else req.data
            exp_error = 1 if corrupt and not denied else 0
            exp_nderr = 1 if denied else 0
            assert resp.is2lq == (1 if req.cmd == XRD else 0)
        else:
            exp_data = data
            exp_error = 0
            exp_nderr = 0
            assert resp.is2lq == 1
        assert resp.data == exp_data
        assert resp.error == exp_error and resp.nderr == exp_nderr
    new_req = _mk(XRD, 0x85000, 0xFF, 7)
    new_sid = (await _issue_id(env, new_req)).sid
    await env.next_tl_a(timeout_cycles=8)
    new_resp = await _serve_one(env, new_sid, data=0xEE)
    assert new_resp.data == 0xEE
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.merge_count == 1
    counts = env.transaction_counts()
    assert counts["accepted"] == 7 and counts["idresp"] == 7
    assert counts["tl_a"] == 6 and counts["tl_d"] == 6 and counts["resp"] == 6


@pytest.mark.scenario("S-LSQRESP-REUSE")
async def test_s_lsqresp_reuse(env):
    """S-LSQRESP-REUSE (requirement Q-LSQ-RESP).

    Stimulus: after an entry completes an io_lsq_resp_valid && ready release,
    immediately send a new legal request (same or different block) observing
    idResp and subsequent resp; also observe io_flush_empty when no valid
    entry and skid is unoccupied versus when staging/entries exist.

    Expected/independent oracle: the released sid can be reassigned with new
    idResp and resp.id matching it; the prior entry produces no extra resp and
    its resp count stays 1; the new entry has exactly one idResp and one resp;
    io_flush_empty is true only when no valid entry and skid unoccupied, cycle
    by cycle.

    Completion: old entry has no new resp, new entry has exactly one idResp
    and one resp with correct identity, flush_empty matches the independent
    occupancy model per cycle, and no extra response appears.
    """
    await env.reset()
    await env.wait_cycles(1)
    assert env.flush_empty() == 1
    req1 = _mk(XRD, 0x90000, 0xFF, 1)
    sid1 = (await _issue_id(env, req1)).sid
    await env.wait_cycles(1)
    empty_with_entry = env.flush_empty()
    await env.next_tl_a(timeout_cycles=8)
    resp1 = await _serve_one(env, sid1, data=0x1111)
    assert resp1.id == sid1 and resp1.data == 0x1111
    await env.wait_cycles(1)
    empty_after_release = env.flush_empty()
    assert env.transaction_counts()["resp"] == 1
    req2 = _mk(XRD, 0x90000, 0xFF, 2)
    sid2 = (await _issue_id(env, req2)).sid
    await env.wait_cycles(1)
    empty_with_new_entry = env.flush_empty()
    await env.next_tl_a(timeout_cycles=8)
    resp2 = await _serve_one(env, sid2, data=0x2222)
    assert resp2.id == sid2 and resp2.data == 0x2222
    await env.wait_cycles(1)
    empty_final = env.flush_empty()
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 2 and counts["idresp"] == 2
    assert counts["tl_a"] == 2 and counts["tl_d"] == 2 and counts["resp"] == 2
    assert empty_with_entry == 0
    assert empty_after_release == 1
    assert empty_with_new_entry == 0
    assert empty_final == 1


@pytest.mark.scenario("S-FLUSH-EXPLICIT")
async def test_s_flush_explicit(env):
    """S-FLUSH-EXPLICIT (requirement Q-FLUSH).

    Stimulus: while entries exist (inflight and waitReturn) and another
    request is staged in skid or waiting for e0, raise io_flush_valid before a
    clock edge and hold it; keep offering new LSQ valid requests to probe
    io_lsq_req_ready; observe io_flush_empty, TL A/D and io_lsq_resp until
    empty, then release flush and check automatic release and new request
    recovery.

    Expected/independent oracle: once draining starts, skid stops accepting
    new LSQ requests (ready gated low) while staged request may still enter
    e0; accepted entries continue A/D/resp to completion; combinational
    io_flush_empty is true only with no valid entries and empty skid; after
    empty the drain state auto-clears and new input is accepted; flush neither
    loses nor duplicates accepted responses (in-flight cancellation boundary
    remains S-RESET-INFLIGHT).

    Completion: every accepted staged entry returns resp once in a bounded
    window, no new request is accepted during flush, empty matches occupancy
    per cycle, and after empty a new legal request is accepted and completes.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    a_req = _mk(XRD, 0xA0000, 0xFF, 1)
    sid_a = (await _issue_id(env, a_req)).sid
    await env.next_tl_a(timeout_cycles=8)
    env.set_lsq_resp_ready(0)
    b_req = _mk(XRD, 0xA1000, 0xFF, 2)
    sid_b = (await _issue_id(env, b_req)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.send_tl_d(TlDResp(source=sid_b, denied=0, data=0x22, corrupt=0))
    await env.wait_cycles(2)
    assert env.last_snapshot().resp_valid == 1
    assert env.last_snapshot().resp_ready == 0
    # Incompatible same-block store waits in skid because A is inflight.
    c_req = _mk(XWR, 0xA0000, 0xFF, 3, data=0xC0DE)
    await env.issue(c_req, timeout_cycles=8)
    await env.wait_cycles(2)
    assert env.transaction_counts()["entries"] == 2
    assert env.transaction_counts()["pending"] == 1
    assert env.lsq_req_ready() == 0
    probe_req = _mk(XWR, 0xA2000, 0xFF, 4, data=0x0123456789ABCDEF)
    probe_task = asyncio.create_task(env.issue(probe_req, timeout_cycles=128))
    await env.wait_cycles(2)
    assert not probe_task.done()
    accepted_before = env.transaction_counts()["accepted"]
    assert accepted_before == 3
    env.set_lsq_resp_ready(1)
    env.set_flush(1)
    await env.wait_cycles(1)
    gated_ready = env.lsq_req_ready()
    empty_at_start = env.flush_empty()
    await env.send_tl_d(
        TlDResp(source=sid_a, denied=0, data=0x11, corrupt=0)
    )
    await _drain(env, max_steps=160)
    await env.wait_cycles(1)
    empty_while_flush = env.flush_empty()
    blocked_during_flush = not probe_task.done()
    mid_counts = env.transaction_counts()
    assert mid_counts["accepted"] == 3
    assert mid_counts["idresp"] == 3
    assert mid_counts["resp"] == 3
    env.set_flush(0)
    await env.wait_cycles(1)
    ready_after = env.lsq_req_ready()
    for _ in range(20):
        if probe_task.done():
            break
        await env.wait_cycles(1)
    await probe_task
    probe_id = await env.next_idresp(timeout_cycles=8)
    assert probe_id.mid == 4 and probe_id.is2lq == 0
    probe_a = await env.next_tl_a(timeout_cycles=8)
    assert probe_a.source == probe_id.sid and probe_a.opcode == 1
    assert probe_a.data == probe_req.data
    probe_resp = await _serve_one(env, probe_id.sid, data=0x7777)
    assert probe_resp.id == probe_id.sid and probe_resp.data == probe_req.data
    assert probe_resp.is2lq == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 4 and counts["idresp"] == 4
    assert counts["tl_a"] == 4 and counts["tl_d"] == 4 and counts["resp"] == 4
    assert gated_ready == 0
    assert empty_at_start == 0
    assert empty_while_flush == 1
    assert blocked_during_flush
    assert ready_after == 1


@pytest.mark.scenario("S-FLUSH-TAG-MISMATCH")
async def test_s_flush_tag_mismatch(env):
    """S-FLUSH-TAG-MISMATCH (requirement Q-FLUSH).

    Stimulus: establish at least one valid store entry so the buffer is
    non-empty; on the loadunit interface drive s0Req_valid with a block
    s0Req_vaddr, then s1Req_paddr to a different block with s1Kill=0, and
    observe s2 matchInvalid and subsequent drain; repeat with an empty buffer
    as control.

    Expected/independent oracle: with a non-empty buffer, vaddr/paddr tag
    mismatch sets s2Resp_bits_matchInvalid and triggers drain: new LSQ input
    stops, accepted entries settle, io_flush_empty becomes true per no-valid-
    entries-and-empty-skid condition and auto-clears; with an empty buffer the
    same request creates no phantom entry, does not hang, and leaves later
    normal requests unaffected.

    Completion: matchInvalid beat and drain trigger causality is observed, all
    accepted requests settle, the system recovers accepting new requests after
    empty with no residual drain or deadlock, and the empty-buffer control
    shows no false drain.
    """
    await env.reset()
    # Empty-buffer control: mismatch request must not trigger a phantom drain.
    await env.forward(
        ForwardReq(port=0, vaddr=0xC0000, paddr=0xD0000, kill=0)
    )
    ctrl = await env.next_forward(timeout_cycles=8)
    assert ctrl.match_invalid == 0
    assert ctrl.forward_mask == 0
    await env.wait_cycles(2)
    assert env.flush_empty() == 1
    assert env.lsq_req_ready() == 1
    # Non-empty buffer: inflight store matching vaddr, different paddr.
    store = _mk(XWR, 0xB0000, 0xFF, 1, data=0x0123456789ABCDEF)
    sid = (await _issue_id(env, store)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.forward(
        ForwardReq(port=0, vaddr=0xB0000, paddr=0xC0000, kill=0)
    )
    fwd = await env.next_forward(timeout_cycles=8)
    await env.wait_cycles(2)
    gated_ready = env.lsq_req_ready()
    await env.send_tl_d(TlDResp(source=sid, denied=0, data=0x33, corrupt=0))
    await env.next_resp(timeout_cycles=16)
    await env.wait_cycles(2)
    empty_after = env.flush_empty()
    ready_after = env.lsq_req_ready()
    recovery = _mk(XRD, 0xB1000, 0xFF, 2)
    rsid = (await _issue_id(env, recovery)).sid
    await env.next_tl_a(timeout_cycles=8)
    rresp = await _serve_one(env, rsid, data=0xBEEF)
    assert rresp.data == 0xBEEF
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert fwd.match_invalid == 1
    assert fwd.forward_mask == 0
    assert gated_ready == 0
    assert empty_after == 1
    assert ready_after == 1


@pytest.mark.scenario("S-FORWARD-HIT-PARTIAL")
async def test_s_forward_hit_partial(env):
    """S-FORWARD-HIT-PARTIAL (requirement Q-FORWARD).

    Stimulus: establish one or more valid store entries covering inflight,
    waitReturn and waitSame states and different mask/data bytes; on the
    loadunit interface drive io_forward_0_s0Req_valid with a same-block or
    partially overlapping s0Req_vaddr, then matching s1Req_paddr with
    s1Kill=0; observe s2Resp_valid, forwardMask_0..15, forwardData_0..15 and
    matchInvalid after the two-stage pipeline.

    Expected/independent oracle: s2Resp_valid appears two stages after
    s0Req_valid; forwardMask_0..15 is the hit store mask aligned by paddr into
    the 16-byte window; forwardData bytes where mask=1 equal the independently
    merged store data (old=inflight/waitReturn and new=waitSame state merge
    rules per candidate contract); mask=0 bytes are not used; matchInvalid=0
    and a miss emits no mismatched data.

    Completion: each forward request gets at most one s2Resp in a bounded
    window, mask=1 data bytes and full mask match the byte model, s2Resp
    timing matches the two-stage pipeline, and no residual matchInvalid or
    drain remains.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    # Inflight old store (mask 0x0F) plus waitSame new store (mask 0xF0).
    low = _mk(XWR, 0x160000, 0x0F, 1, data=0x00000000A1B2C3D4)
    high = _mk(XWR, 0x160004, 0xF0, 2, data=0x8877665500000000)
    sid_low = (await _issue_id(env, low)).sid
    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.source == sid_low and tl_a.mask == 0x0F
    sid_high = (await _issue_id(env, high)).sid
    assert sid_high != sid_low
    await env.wait_cycles(2)
    assert env.pending_counts()["tl_a"] == 0
    await env.forward(
        ForwardReq(port=0, vaddr=0x160000, paddr=0x160000, kill=0)
    )
    fwd = await env.next_forward(timeout_cycles=8)
    assert fwd.match_invalid == 0
    assert fwd.forward_mask == 0xFF
    expected_bytes = (0xD4, 0xC3, 0xB2, 0xA1, 0x55, 0x66, 0x77, 0x88)
    assert tuple(fwd.forward_data[:8]) == expected_bytes
    # Old entry data/response are unaffected by waitSame entry.
    resp_low = await _serve_one(env, sid_low, data=0x11)
    assert resp_low.data == low.data
    tl_a_high = await env.next_tl_a(timeout_cycles=8)
    assert tl_a_high.source == sid_high and tl_a_high.mask == 0xF0
    resp_high = await _serve_one(env, sid_high, data=0x22)
    assert resp_high.data == high.data
    # waitReturn store entry forward (held under resp backpressure).
    env.set_lsq_resp_ready(0)
    wr = _mk(XWR, 0x161000, 0x03, 3, data=0x000000000000CCBB)
    sid_wr = (await _issue_id(env, wr)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.send_tl_d(TlDResp(source=sid_wr, denied=0, data=0, corrupt=0))
    await env.wait_cycles(2)
    await env.forward(
        ForwardReq(port=0, vaddr=0x161000, paddr=0x161000, kill=0)
    )
    fwd_wr = await env.next_forward(timeout_cycles=8)
    assert fwd_wr.match_invalid == 0
    assert fwd_wr.forward_mask == 0x03
    assert fwd_wr.forward_data[0] == 0xBB
    assert fwd_wr.forward_data[1] == 0xCC
    env.set_lsq_resp_ready(1)
    resp_wr = await env.next_resp(timeout_cycles=16)
    assert resp_wr.id == sid_wr and resp_wr.data == wr.data
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.transaction_counts()["resp"] == 3


@pytest.mark.scenario("S-FORWARD-MISS")
async def test_s_forward_miss(env):
    """S-FORWARD-MISS (requirement Q-FORWARD).

    Stimulus: with no matching store entry in the buffer (no valid entries or
    vaddr/paddr pointing to a different block/byte range), drive the loadunit
    interface s0Req_valid with s0Req_vaddr, then s1Req_paddr with s1Kill=0;
    observe s2Resp_valid, forwardMask_0..15, forwardData_0..15 and
    matchInvalid on the s2 beat.

    Expected/independent oracle: the request yields one bounded s2 response
    after the two-stage s0->s2 pipeline; with no match forwardMask_0..15 has
    no hit bits (all 0), no valid data byte is emitted, matchInvalid=0, no
    drain is triggered, and no phantom data or entry modification occurs.

    Completion: each miss request has one bounded response with mask all zero
    and matchInvalid=0, no drain or extra output is seen, and buffer entry
    state is unchanged (paired against S-FORWARD-HIT-PARTIAL).
    """
    await env.reset()
    for port in (0, 1, 2):
        await env.forward(
            ForwardReq(
                port=port,
                vaddr=0x150000 + port * 0x1000,
                paddr=0x150000 + port * 0x1000,
                kill=0,
            )
        )
        fwd = await env.next_forward(timeout_cycles=8)
        assert fwd.port == port
        assert fwd.forward_mask == 0
        assert fwd.match_invalid == 0
    assert env.flush_empty() == 1
    assert env.lsq_req_ready() == 1
    store = _mk(XWR, 0x151000, 0xFF, 1, data=0x0102030405060708)
    sid = (await _issue_id(env, store)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.forward(
        ForwardReq(port=0, vaddr=0x150000, paddr=0x150000, kill=0)
    )
    fwd2 = await env.next_forward(timeout_cycles=8)
    assert fwd2.forward_mask == 0
    assert fwd2.match_invalid == 0
    resp = await _serve_one(env, sid, data=0x9999)
    assert resp.data == store.data
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.forward_resp_count == 4


@pytest.mark.scenario("S-FORWARD-TAG-MISMATCH")
async def test_s_forward_tag_mismatch(env):
    """S-FORWARD-TAG-MISMATCH (requirement Q-FORWARD).

    Stimulus: with a valid store entry in the buffer, on the loadunit
    interface drive s0Req_valid and some block s0Req_vaddr, then s1Req_paddr to
    a different block with s1Kill=0; observe s2Resp_bits_matchInvalid,
    forwardMask/Data and subsequent drain state.

    Expected/independent oracle: s2Resp_bits_matchInvalid=1 and the mismatch
    beat does not report mismatched store data as a hit; with a non-empty
    buffer drain is triggered (coupled with S-FLUSH-TAG-MISMATCH); when
    s1Kill=1 the request output and matchInvalid are suppressed per
    S-FORWARD-S1KILL.

    Completion: each mismatch request gets one matchInvalid mark on the s2
    beat, drain eventually reaches empty, no mismatched data is consumed as a
    hit, and no residual drain or hang remains.
    """
    await env.reset()
    store = _mk(XWR, 0x190000, 0xFF, 1, data=0x8877665544332211)
    sid = (await _issue_id(env, store)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.forward(
        ForwardReq(port=0, vaddr=0x190000, paddr=0x191000, kill=0)
    )
    fwd = await env.next_forward(timeout_cycles=8)
    await env.wait_cycles(2)
    drained_req_ready = env.lsq_req_ready()
    await env.send_tl_d(TlDResp(source=sid, denied=0, data=0x55, corrupt=0))
    await env.next_resp(timeout_cycles=16)
    await env.wait_cycles(2)
    empty_after = env.flush_empty()
    ready_after = env.lsq_req_ready()
    recovery = _mk(XRD, 0x192000, 0xFF, 2)
    rsid = (await _issue_id(env, recovery)).sid
    await env.next_tl_a(timeout_cycles=8)
    rresp = await _serve_one(env, rsid, data=0xCAFE)
    assert rresp.data == 0xCAFE
    # Port 2 tag mismatch: same store vaddr, different paddr on port 2.
    store2 = _mk(XWR, 0x193000, 0xFF, 3, data=0x0F1E2D3C4B5A6978)
    sid2 = (await _issue_id(env, store2)).sid
    await env.next_tl_a(timeout_cycles=8)
    await env.forward(
        ForwardReq(port=2, vaddr=0x193000, paddr=0x194000, kill=0)
    )
    fwd2 = await env.next_forward(timeout_cycles=8)
    await env.wait_cycles(2)
    drained2_req_ready = env.lsq_req_ready()
    await env.send_tl_d(TlDResp(source=sid2, denied=0, data=0x66, corrupt=0))
    await env.next_resp(timeout_cycles=16)
    await env.wait_cycles(2)
    empty_after2 = env.flush_empty()
    ready_after2 = env.lsq_req_ready()
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert fwd.match_invalid == 1
    assert fwd.forward_mask == 0
    assert drained_req_ready == 0
    assert empty_after == 1
    assert ready_after == 1
    assert fwd2.port == 2 and fwd2.match_invalid == 1
    assert fwd2.forward_mask == 0
    assert drained2_req_ready == 0
    assert empty_after2 == 1
    assert ready_after2 == 1


@pytest.mark.scenario("S-FORWARD-S1KILL")
async def test_s_forward_s1kill(env):
    """S-FORWARD-S1KILL (requirement Q-FORWARD).

    Stimulus: with a matching valid store entry, inject a forward request
    with io_forward_0_s1Kill=1 on the s1 beat; pair it with the same
    vaddr/paddr/store state and s1Kill=0 as control; observe s2Resp_valid,
    forwardMask/Data and matchInvalid.

    Expected/independent oracle: s1Kill=1 suppresses the request's valid
    forward output (no hit mask/valid data), produces no matchInvalid and
    triggers no drain; the same-condition s1Kill=0 control yields normal hit
    output; kill does not alter store entry state or data.

    Completion: kill sample has no valid s2Resp hit output, no matchInvalid and
    no drain; non-kill control gives one correct output; subsequent entry resp
    is unaffected and no residual state remains.
    """
    await env.reset()
    data = 0x1122334455667788
    store = _mk(XWR, 0x170000, 0xFF, 1, data=data)
    sid = (await _issue_id(env, store)).sid
    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.source == sid
    # Paired kill=1 sample.
    await env.forward(
        ForwardReq(port=0, vaddr=0x170000, paddr=0x170000, kill=1)
    )
    fwd_kill = await env.next_forward(timeout_cycles=8)
    # Paired kill=0 control under the same store state.
    await env.forward(
        ForwardReq(port=0, vaddr=0x170000, paddr=0x170000, kill=0)
    )
    fwd_ok = await env.next_forward(timeout_cycles=8)
    assert fwd_ok.match_invalid == 0
    assert fwd_ok.forward_mask == 0xFF
    for byte in range(8):
        assert fwd_ok.forward_data[byte] == ((data >> (8 * byte)) & 0xFF)
    resp = await _serve_one(env, sid, data=0x1234)
    assert resp.id == sid and resp.data == data
    await env.wait_cycles(2)
    assert env.flush_empty() == 1
    assert env.lsq_req_ready() == 1
    await env.finish(timeout_cycles=16, observe_cycles=2)
    # Spec expectation: s1Kill suppresses hit mask/data and matchInvalid/drain.
    assert fwd_kill.match_invalid == 0
    assert fwd_kill.forward_mask == 0


@pytest.mark.scenario("S-FORWARD-CROSS-MASK")
async def test_s_forward_cross_mask(env):
    """S-FORWARD-CROSS-MASK (requirement Q-FORWARD).

    Stimulus: construct store entries near the low/high 16-byte window edge
    and crossing 8/16-byte boundaries, including partial-byte masks; drive
    the loadunit interface s0/s1 pipeline with matching paddr/vaddr and
    s1Kill=0; observe forwardMask_0..15/forwardData_0..15 on s2.

    Expected/independent oracle: forwardMask/forwardData are shifted/aligned
    correctly by paddr in the 16-byte window; each mask=1 byte corresponds to
    the independent byte-address model's source store byte; shifted-out or
    miss bits are not set; no byte is misaligned, repeated or lost, and a
    same-block non-crossing control distinguishes wrong shifts.

    Completion: representative crossing samples match the model byte by byte,
    each request has at most one bounded response, no false hit or residual
    drain occurs, and paired non-crossing samples stay correct.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    cases = [
        (0x180000, 0xFF, 0x8877665544332211, 0x00FF, 0),
        (0x180008, 0xFF, 0x99AABBCCDDEEFF00, 0xFF00, 8),
        (0x182008, 0x03, 0x000000000000DDEE, 0x0300, 8),
    ]
    for index, (addr, mask, data, exp_mask, base) in enumerate(cases):
        req = _mk(
            XWR,
            addr,
            mask,
            1 + index,
            data=data,
            nc=1,
            mm=0,
            vaddr=addr,
        )
        sid = (await _issue_id(env, req)).sid
        tl_a = await env.next_tl_a(timeout_cycles=8)
        assert tl_a.source == sid and tl_a.mask == mask
        assert tl_a.address == _a_addr(req)
        await env.forward(
            ForwardReq(port=0, vaddr=addr, paddr=addr, kill=0)
        )
        fwd = await env.next_forward(timeout_cycles=8)
        assert fwd.match_invalid == 0
        assert fwd.forward_mask == exp_mask
        for byte in range(mask.bit_count()):
            expected = (data >> (8 * byte)) & 0xFF
            assert fwd.forward_data[base + byte] == expected
        resp = await _serve_one(env, sid, data=0x100 + index)
        assert resp.data == data
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.transaction_counts()["resp"] == 3


@pytest.mark.scenario("S-WFI-IDLE")
async def test_s_wfi_idle(env):
    """S-WFI-IDLE (requirement Q-WFI).

    Stimulus: after reset release, in cycles with no valid entry and no
    in-flight memory request, hold io_wfi_wfiReq=1 for at least two rising
    edges with TL A ready=1, D valid=0, io_lsq_req_valid=0; observe
    io_wfi_wfiSafe.

    Expected/independent oracle: io_wfi_wfiSafe is registered and asserts one
    beat after wfiReq is high and all entries are noPending; it does not assert
    early in the register beat before wfiReq rises; no TL A, D consumption,
    io_lsq_resp or io_lsq_idResp side effect occurs.

    Completion: the observed wfiSafe 0->1 beat matches one-cycle registered
    latency from wfiReq, the idle window has no A/D/resp/idResp event, and
    wfiSafe stays 1 while wfiReq is held.
    """
    await env.reset()
    assert env.wfi_safe() == 0
    env.set_wfi_req(1)
    seen = []
    for _ in range(3):
        await env.wait_cycles(1)
        seen.append(env.wfi_safe())
    assert seen[0] == 0
    assert seen[1] == 1 and seen[2] == 1
    counts = env.transaction_counts()
    assert counts["idresp"] == 0 and counts["tl_a"] == 0
    assert counts["tl_d"] == 0 and counts["resp"] == 0
    env.set_wfi_req(0)
    await env.wait_cycles(1)
    await env.finish(timeout_cycles=8, observe_cycles=2)


@pytest.mark.scenario("S-WFI-PENDING")
async def test_s_wfi_pending(env):
    """S-WFI-PENDING (requirement Q-WFI).

    Stimulus: in three phases place one request into an entry before issue
    (noPending not cleared), issued inflight awaiting D, and D-received
    waitReturn awaiting LSQ resp; drive io_wfi_wfiReq=1 in each phase, then
    complete responses via the TL D model and io_lsq_resp_ready while
    observing io_wfi_wfiSafe and A/D/resp timing.

    Expected/independent oracle: while any incomplete memory transaction
    exists (noPending false or unsettled entry), io_wfi_wfiSafe must remain 0;
    A handshake clears noPending and D response restores it; after all
    transactions settle while wfiReq stays 1, safe asserts with one-cycle
    registered latency and never early through a combinational path.

    Completion: every observation beat with pending work has wfiSafe=0, all
    settled beats satisfy the one-cycle assertion, all requests complete with
    inflight zero, and neither early assert nor permanent non-assert occurs.
    """
    await env.reset()
    env.set_tl_a_ready(0)
    req = _mk(XRD, 0x130000, 0xFF, 1)
    sid = (await _issue_id(env, req)).sid
    env.set_wfi_req(1)
    await env.wait_cycles(2)
    pre_issue_safe = env.wfi_safe()
    env.set_wfi_req(0)
    env.set_tl_a_ready(1)
    await env.next_tl_a(timeout_cycles=8)
    env.set_wfi_req(1)
    await env.wait_cycles(2)
    inflight_safe = env.wfi_safe()
    env.set_wfi_req(0)
    env.set_lsq_resp_ready(0)
    await env.send_tl_d(TlDResp(source=sid, denied=0, data=0xAA, corrupt=0))
    await env.wait_cycles(2)
    env.set_wfi_req(1)
    await env.wait_cycles(2)
    waitreturn_safe = env.wfi_safe()
    env.set_wfi_req(0)
    env.set_lsq_resp_ready(1)
    await env.next_resp(timeout_cycles=16)
    await env.wait_cycles(1)
    env.set_wfi_req(1)
    await env.wait_cycles(2)
    settled_safe = env.wfi_safe()
    env.set_wfi_req(0)
    await env.wait_cycles(1)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert inflight_safe == 0
    assert waitreturn_safe == 0
    assert pre_issue_safe == 0
    assert settled_safe == 1


@pytest.mark.scenario("S-WFI-RELEASE")
async def test_s_wfi_release(env):
    """S-WFI-RELEASE (requirement Q-WFI).

    Stimulus: after io_wfi_wfiSafe=1, drive io_wfi_wfiReq=0 and hold several
    rising edges; then with no incomplete transaction raise wfiReq again while
    observing io_wfi_wfiSafe and whether A/D/resp change.

    Expected/independent oracle: pulling wfiReq low clears io_wfi_wfiSafe to 0
    through the one-cycle registered output; re-raising with no pending work
    asserts it again after one register cycle; release/re-request causes no A
    request, D error or LSQ resp side effect.

    Completion: wfiSafe release/reassert timing matches the independent
    registered model, no extra A/D/resp occurs, and repeated assertion produces
    no glitch or erroneous state.
    """
    await env.reset()
    env.set_wfi_req(1)
    await env.wait_cycles(2)
    assert env.wfi_safe() == 1
    env.set_wfi_req(0)
    await env.wait_cycles(2)
    assert env.wfi_safe() == 0
    env.set_wfi_req(1)
    await env.wait_cycles(2)
    assert env.wfi_safe() == 1
    env.set_wfi_req(0)
    await env.wait_cycles(2)
    assert env.wfi_safe() == 0
    await env.finish(timeout_cycles=8, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 0 and counts["idresp"] == 0
    assert counts["tl_a"] == 0 and counts["resp"] == 0


@pytest.mark.scenario("S-RERI-STORE-ERROR")
async def test_s_reri_store_error(env):
    """S-RERI-STORE-ERROR (requirement Q-RERI).

    Stimulus: accept a store request, issue it on TL A, and return single-cycle
    D responses from the D model for denied=1/corrupt=0, denied=0/corrupt=1 and
    denied=1/corrupt=1 with source matching the in-flight store; on the
    auto_client_out_d_valid rising edge observe io_reriError_valid and
    bits_errorPaddr/severity/errorSource in the same cycle.

    Expected/independent oracle: only store with denied or corrupt raises a
    single-cycle io_reriError_valid in the same D valid beat; bits_errorPaddr is
    the store paddr aligned down to 64 bytes; bits_severity uses the contract
    UEC encoding; bits_errorSource is addressError for denied=1 and dataError
    for denied=0/corrupt=1; each error response yields exactly one same-cycle
    event without delay or repetition.

    Completion: each anomalous store D response has exactly one same-cycle
    io_reriError_valid with model-matching fields, no multi-cycle/duplicate
    event occurs, and subsequent io_lsq_resp error/nderr matches
    S-TLRESP-ERRORS.
    """
    await env.reset()
    combos = ((1, 0), (0, 1), (1, 1))
    for index, (denied, corrupt) in enumerate(combos):
        addr = 0x120000 + index * 0x80
        store = _mk(XWR, addr, 0xFF, 1 + index, data=0x0102030405060708 + index)
        sid = (await _issue_id(env, store)).sid
        tl_a = await env.next_tl_a(timeout_cycles=8)
        assert tl_a.source == sid and tl_a.opcode == 1
        snap = await _send_d(
            env, sid, data=0xABC000 + index, denied=denied, corrupt=corrupt
        )
        assert snap.reri_valid == 1
        assert snap.reri_error_paddr == (addr & ~0x3F)
        assert snap.reri_severity == 3
        assert snap.reri_error_source == (0 if denied else 1)
        resp = await env.next_resp(timeout_cycles=16)
        assert resp.id == sid and resp.data == store.data
        assert resp.error == (1 if corrupt and not denied else 0)
        assert resp.nderr == (1 if denied else 0)
        await env.wait_cycles(1)
        assert env.last_snapshot().reri_valid == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.transaction_counts()["resp"] == 3


@pytest.mark.scenario("S-RERI-NO-EVENT")
async def test_s_reri_no_event(env):
    """S-RERI-NO-EVENT (requirement Q-RERI).

    Stimulus: accept and issue store and load requests; the D model returns a
    normal response (denied=0/corrupt=0) for store and normal, denied=1,
    corrupt=1 and denied=1+corrupt=1 responses for load; observe
    io_reriError_valid on each D valid beat, with an anomalous store as
    positive control.

    Expected/independent oracle: normal store and all load responses never
    assert io_reriError_valid; no extra error event or multi-cycle pulse
    occurs; ungated bits fields are not judged when valid=0; the anomalous
    store positive control asserts valid=1.

    Completion: all negative-control D beats have io_reriError_valid=0, the
    anomalous store control yields exactly one event, and no error-event side
    effect or extra response appears.
    """
    await env.reset()
    events = []

    store = _mk(XWR, 0x121000, 0xFF, 1, data=0x1122334455667788)
    sid = (await _issue_id(env, store)).sid
    await env.next_tl_a(timeout_cycles=8)
    snap = await _send_d(env, sid, data=0xDEADBEEF, denied=0, corrupt=0)
    events.append((1, 0, snap.reri_valid))
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == sid and resp.error == 0 and resp.nderr == 0

    combos = ((0, 0), (1, 0), (0, 1), (1, 1))
    for denied, corrupt in combos:
        load = _mk(
            XRD,
            0x122000 + len(events) * 0x100,
            0xFF,
            2 + len(events),
            data=0,
        )
        sid = (await _issue_id(env, load)).sid
        await env.next_tl_a(timeout_cycles=8)
        snap = await _send_d(
            env, sid, data=0x100 + len(events), denied=denied, corrupt=corrupt
        )
        events.append((denied, corrupt, snap.reri_valid))
        resp = await env.next_resp(timeout_cycles=16)
        assert resp.error == (1 if corrupt and not denied else 0)
        assert resp.nderr == (1 if denied else 0)

    positive = _mk(XWR, 0x12F000, 0xFF, 9, data=0x55AA55AA55AA55AA)
    sid = (await _issue_id(env, positive)).sid
    await env.next_tl_a(timeout_cycles=8)
    snap = await _send_d(env, sid, data=0, denied=1, corrupt=0)
    await env.next_resp(timeout_cycles=16)
    # Wait one idle beat to check the event is single-cycle.
    await env.wait_cycles(1)
    assert env.last_snapshot().reri_valid == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert all(valid == 0 for _, _, valid in events)
    assert snap.reri_valid == 1
    assert snap.reri_error_paddr == (0x12F000 & ~0x3F)
    assert snap.reri_severity == 3
    assert snap.reri_error_source == 0


@pytest.mark.scenario("S-MERGE-COMPAT")
@pytest.mark.scenario("S-FORWARD-HIT-PARTIAL")
@pytest.mark.scenario("S-FORWARD-CROSS-MASK")
async def test_s_all_slots_merge_forward_coverage(env):
    """All 16 buffer slots: merge update, forward candidates and full-width fields.

    Stimulus: reset with enableOutstanding=1 and hold tl_a_ready low while
    filling all 16 entry slots.  Round 1 allocates 16 stores with all-ones
    high address patterns and merges complementary 64-bit data into every
    slot (also exercising slots 1..15 update/merge paths).  After releasing
    tl_a_ready the 16 entries become inflight and a forward sweep matches
    every slot on all three ports, covering f0/f1 tag-match vectors,
    per-slot mask/data candidates, and low/high 8-byte forward windows.
    Round 2 allocates 16 loads with complementary addresses, mask 0x0F and
    vaddr high bits set; round 3 allocates 16 loads with mask 0xF0 and
    cleared vaddr high bits; both complete through D and resp so address,
    data, mask, cmd and vaddr bits toggle in both directions.  A final
    empty-buffer forward sweep toggles the remaining high vaddr/paddr bits.

    Expected/independent oracle: every accepted request has one idResp whose
    mid matches the request id, sid equals the allocated slot 0..15, and
    is2lq=(cmd!=XWR); merged requests share the existing sid.  TL A fields
    are derived from the input request/merge model (opcode, mask, aligned
    address, data).  For round 1 inflight stores, forwardMask is 0xFF00 when
    paddr[3]=1 else 0x00FF and forwardData bytes equal the store data in the
    selected 8-byte half with matchInvalid=0.  For load rounds forwardMask is
    0 and matchInvalid=0.  D error combinations map to resp.error/nderr and
    store error RERI reports paddr aligned down to 64 bytes.  Empty-buffer
    forward requests yield mask=0 and matchInvalid=0.

    Completion: all 16 A requests, D responses and LSQ responses are
    collected per round, every entry is released (flush_empty=1), the final
    finish() checks pending/entries/inflight empty and accepted=idresp,
    idresp=alloc+merge, alloc=resp, and no extra responses remain.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    all_ones_64 = (1 << 64) - 1
    addr_mask_48 = (1 << 48) - 1

    def round_addr(round_no, slot):
        base_block = 0xFFFFFFFFFFF8 ^ (slot << 3)
        if round_no == 1:
            return base_block | 0x7
        if round_no == 2:
            return ((~base_block) & addr_mask_48) & ~0x7
        if round_no == 3:
            return (base_block & ~0x7) | 0x4
        return base_block & ~0x7

    def round_vaddr(round_no, addr):
        if round_no == 2:
            return addr | (3 << 48)
        return addr

    def slot_nc(round_no, slot):
        if round_no == 4 and slot in (1, 8, 9):
            return 0
        return 1

    def slot_mm(round_no, slot):
        if round_no == 2 and slot == 15:
            return 1
        return 0

    for round_no, cmd, mask in (
        (1, XWR, 0xFF),
        (2, XWR, 0x0F),
        (3, XWR, 0xF0),
        (4, XRD, 0xFF),
    ):
        env.set_tl_a_ready(0)
        env.set_lsq_resp_ready(0)
        addrs = {}
        vaddrs = {}
        final_data = {}
        for slot in range(16):
            addr = round_addr(round_no, slot)
            vaddr = round_vaddr(round_no, addr)
            addrs[slot] = addr
            vaddrs[slot] = vaddr
            if round_no in (2, 3):
                alloc_data = all_ones_64 if slot % 4 in (0, 1) else 0
            else:
                alloc_data = 0
            req_id = (round_no * 32 + slot) & 0x7F
            req = _mk(
                cmd,
                addr,
                mask,
                req_id,
                data=alloc_data,
                nc=slot_nc(round_no, slot),
                mm=slot_mm(round_no, slot),
                vaddr=vaddr,
            )
            idr = await _issue_id(env, req)
            assert idr.mid == req_id
            assert idr.sid == slot
            assert idr.is2lq == (1 if cmd == XRD else 0)
        if round_no == 1:
            for port in range(3):
                await env.forward(
                    ForwardReq(
                        port=port,
                        vaddr=addrs[0],
                        paddr=addrs[0],
                        kill=0,
                    )
                )
                fwd = await env.next_forward(timeout_cycles=8)
                assert fwd.match_invalid == 0
                assert fwd.forward_mask == 0
        if round_no == 1:
            for slot in range(16):
                for step, data in ((1, all_ones_64), (2, 0)):
                    req_id = (round_no * 32 + slot + step * 16) & 0x7F
                    req = _mk(
                        XWR,
                        addrs[slot],
                        0xFF,
                        req_id,
                        data=data,
                        vaddr=vaddrs[slot],
                    )
                    idr = await _issue_id(env, req)
                    assert idr.mid == req_id
                    assert idr.sid == slot
            for slot in range(16):
                if slot % 4 in (1, 2):
                    req_id = (round_no * 32 + slot + 48) & 0x7F
                    req = _mk(
                        XWR,
                        addrs[slot],
                        0xFF,
                        req_id,
                        data=all_ones_64,
                        vaddr=vaddrs[slot],
                    )
                    idr = await _issue_id(env, req)
                    assert idr.mid == req_id
                    assert idr.sid == slot
                final_data[slot] = all_ones_64 if slot % 4 in (1, 2) else 0
        elif cmd == XWR:
            for slot in range(16):
                final_data[slot] = all_ones_64 if slot % 4 in (0, 1) else 0
        else:
            for slot in range(16):
                final_data[slot] = 0
        env.set_tl_a_ready(1)
        a_list = [await env.next_tl_a(timeout_cycles=16) for _ in range(16)]
        assert {a.source for a in a_list} == set(range(16))
        low = mask & -mask
        offset = low.bit_length() - 1
        for a in a_list:
            assert a.opcode == (1 if cmd == XWR else 4)
            assert a.mask == mask
            assert a.address == ((addrs[a.source] & ~0x7) | offset)
        if cmd == XWR:
            for port in range(3):
                for slot in range(16):
                    paddr = addrs[slot] & ~0x7
                    await env.forward(
                        ForwardReq(
                            port=port,
                            vaddr=vaddrs[slot],
                            paddr=paddr,
                            kill=0,
                        )
                    )
                    fwd = await env.next_forward(timeout_cycles=8)
                    assert fwd.port == port
                    assert fwd.match_invalid == 0
                    bit3 = (paddr >> 3) & 1
                    exp_mask = ((mask << 8) if bit3 else mask) & 0xFFFF
                    assert fwd.forward_mask == exp_mask
                    byte = 0xFF if final_data[slot] else 0x00
                    if bit3:
                        exp_data = (0,) * 8 + (byte,) * 8
                    else:
                        exp_data = (byte,) * 8 + (0,) * 8
                    assert tuple(fwd.forward_data) == exp_data
        if round_no == 1:
            denied_slots = {0}
            corrupt_slots = {1}
        elif round_no == 2:
            denied_slots = {1, 6, 7}
            corrupt_slots = {13, 14}
        elif round_no == 3:
            denied_slots = set()
            corrupt_slots = {6}
        else:
            denied_slots = set()
            corrupt_slots = set()
        d_data = {
            slot: (all_ones_64 if slot % 2 == 0 else 0) if cmd == XRD else 0
            for slot in range(16)
        }
        for slot in range(16):
            denied = 1 if slot in denied_slots else 0
            corrupt = 1 if slot in corrupt_slots else 0
            await env.send_tl_d(
                TlDResp(
                    source=slot,
                    denied=denied,
                    data=d_data[slot],
                    corrupt=corrupt,
                )
            )
            snap = env.last_snapshot()
            assert snap.tl_d_valid == 1 and snap.tl_d_source == slot
            if cmd == XWR and (denied or corrupt):
                assert snap.reri_valid == 1
                assert snap.reri_error_paddr == ((addrs[slot] & ~0x7) & ~0x3F)
            else:
                assert snap.reri_valid == 0
        env.set_lsq_resp_ready(1)
        resps = [await env.next_resp(timeout_cycles=16) for _ in range(16)]
        assert {r.id for r in resps} == set(range(16))
        by_id = {r.id: r for r in resps}
        for slot in range(16):
            r = by_id[slot]
            denied = 1 if slot in denied_slots else 0
            corrupt = 1 if slot in corrupt_slots else 0
            assert r.is2lq == (1 if cmd == XRD else 0)
            assert r.error == (1 if corrupt and not denied else 0)
            assert r.nderr == (1 if denied else 0)
            assert r.data == (d_data[slot] if cmd == XRD else final_data[slot])
        await env.wait_cycles(2)
        assert env.flush_empty() == 1
    for port in range(3):
        cases = [((1 << 50) - 1, (1 << 48) - 1, 0), (0, 0, 0)]
        if port == 2:
            cases = [(0, 0, 1)] + cases
        for vaddr, paddr, kill in cases:
            await env.forward(
                ForwardReq(port=port, vaddr=vaddr, paddr=paddr, kill=kill)
            )
            fwd = await env.next_forward(timeout_cycles=8)
            assert fwd.match_invalid == 0
            assert fwd.forward_mask == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["pending"] == 0 and counts["entries"] == 0 and counts["inflight"] == 0


@pytest.mark.scenario("S-ACCEPT-SKID-BACKPRESSURE")
async def test_s_skid_occupied_fields_toggle(env):
    """Skid buffer occupancy with complementary request payloads.

    Stimulus: hold tl_a_ready low and fill all 16 entries with loads so the
    next accepted LSQ request is captured in the capacity-1 skid buffer.
    Three episodes feed the skid with an all-ones address/vaddr/data payload,
    then an all-zero payload, then all-ones again; each episode releases
    tl_a_ready and drains all 17 accepted requests through TL D and LSQ resp
    before the next episode.

    Expected/independent oracle: each episode accepts 17 requests with
    one-to-one idResp and resp per entry, the skid request is not lost or
    duplicated while waiting for a free slot, every request settles with its
    own data/opcode fields, and flush_empty returns to 1 after the drain.

    Completion: all three episodes settle (pending/entries/inflight empty,
    accepted=idresp=resp=51), the skid payload registers see complementary
    all-ones/all-zero values in both directions, and finish() reports no
    residual obligations.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    payloads = (
        ((1 << 48) - 8, (1 << 50) - 8, (1 << 64) - 1),
        (0, 0, 0),
        ((1 << 48) - 8, (1 << 50) - 8, (1 << 64) - 1),
    )
    for episode, (skid_addr, skid_vaddr, skid_data) in enumerate(payloads):
        env.set_tl_a_ready(0)
        env.set_lsq_resp_ready(1)
        base = 0x100000 + episode * 0x100000
        for slot in range(16):
            req = _mk(XRD, base + slot * 0x100, 0xFF, slot + 1)
            idr = await _issue_id(env, req)
            assert idr.sid == slot
        extra = _mk(
            XWR,
            skid_addr,
            0xFF,
            20 + episode,
            data=skid_data,
            vaddr=skid_vaddr,
        )
        await env.issue(extra, timeout_cycles=8)
        await env.wait_cycles(2)
        assert env.lsq_req_ready() == 0
        assert env.pending_counts()["lsq_req"] >= 1
        env.set_tl_a_ready(1)
        await _drain(env, max_steps=400)
        await env.wait_cycles(2)
        assert env.flush_empty() == 1
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 51
    assert counts["idresp"] == 51
    assert counts["resp"] == 51
    assert counts["pending"] == 0 and counts["entries"] == 0 and counts["inflight"] == 0



@pytest.mark.scenario("S-MERGE-BUSY-ALLOC-WAITSAME")
@pytest.mark.scenario("S-FORWARD-HIT-PARTIAL")
async def test_s_wait_same_slots_forward_coverage(env):
    """WaitSame slots across all 16 entries with forward idle-tag coverage.

    Stimulus: reset with enableOutstanding=1. Three rounds allocate old stores
    (mask 0x0F) into the lowest free slots and let each issue on TL A so it is
    inflight, then offer same-block stores (mask 0xF0) that must allocate a new
    entry in waitSame instead of merging. Round 1 fills old slots 0..7 and
    waitSame slots 8..15; round 2 old slots 0..2 and waitSame slots 3..5;
    round 3 old slots 0..5 and waitSame slots 6..7. In every round each
    waitSame slot is forwarded on all three ports with matching vaddr/paddr
    before any D response. Then old D responses clear waitSame, new entries
    issue TL A and both sets settle through D and LSQ resp.

    Expected/independent oracle: every old request gets its own slot, every
    same-block new request allocates the next free slot with waitSame (no
    merge, no TL A while waitSame is set), and after the old entry's D response
    clears waitSame the new entry issues one A with its own address/mask and
    returns one resp. The forward output is the byte model union of the
    inflight old store (mask 0x0F, bytes 0..3) and the waitSame new store
    (mask 0xF0, bytes 4..7): forwardMask 0x00FF, matchInvalid=0, and the low
    eight data bytes are old low bytes then new high bytes.

    Completion: all 16 waitSame slots across rounds toggle waitSame and
    idle-tag matches on every port, every entry is released (flush_empty=1),
    and finish() verifies pending/entries/inflight empty and count
    conservation with no extra A or resp events.
    """
    await env.reset()
    env.set_enable_outstanding(1)
    old_data = 0x00000000A1B2C3D4
    new_data = 0x8877665500000000
    expected_low = (0xD4, 0xC3, 0xB2, 0xA1, 0x55, 0x66, 0x77, 0x88)
    expected_data = expected_low + (0,) * 8

    async def run_round(old_count, new_count, base):
        old_reqs = []
        new_reqs = []
        for index in range(old_count):
            addr = base + index * 0x1000
            old_reqs.append(_mk(XWR, addr, 0x0F, 1 + index, data=old_data))
        for index in range(new_count):
            addr = base + index * 0x1000 + 4
            new_reqs.append(
                _mk(XWR, addr, 0xF0, 1 + old_count + index, data=new_data)
            )
        old_sids = []
        for req in old_reqs:
            idr = await _issue_id(env, req)
            old_sids.append(idr.sid)
            a = await env.next_tl_a(timeout_cycles=8)
            assert a.source == idr.sid
            assert a.mask == 0x0F
            assert a.address == req.addr
            assert a.size == 2
        assert old_sids == list(range(old_count))
        new_sids = []
        for req in new_reqs:
            idr = await _issue_id(env, req)
            new_sids.append(idr.sid)
            assert idr.mid == req.id
            assert idr.is2lq == 0
        assert new_sids == list(range(old_count, old_count + new_count))
        await env.wait_cycles(2)
        assert env.pending_counts()["tl_a"] == 0
        # Forward every waitSame slot on all three ports while waitSame holds.
        for req in new_reqs:
            paddr = req.addr & ~0x7
            for port in range(3):
                await env.forward(
                    ForwardReq(port=port, vaddr=req.vaddr, paddr=paddr, kill=0)
                )
                fwd = await env.next_forward(timeout_cycles=8)
                assert fwd.port == port
                assert fwd.match_invalid == 0
                assert fwd.forward_mask == 0x00FF
                assert tuple(fwd.forward_data) == expected_data
        # Old D responses clear waitSame and release the new entries to issue.
        for sid in old_sids:
            await env.send_tl_d(
                TlDResp(source=sid, denied=0, data=0x1111 + sid, corrupt=0)
            )
        new_a = {}
        for _ in range(new_count):
            a = await env.next_tl_a(timeout_cycles=16)
            new_a[a.source] = a
        assert set(new_a) == set(new_sids)
        for sid in new_sids:
            a = new_a[sid]
            assert a.mask == 0xF0
            assert a.size == 2
            assert a.address == (base + (sid - old_count) * 0x1000 + 4)
            await env.send_tl_d(
                TlDResp(source=sid, denied=0, data=0x2222 + sid, corrupt=0)
            )
        resps = {}
        for _ in range(old_count + new_count):
            r = await env.next_resp(timeout_cycles=16)
            resps[r.id] = r
        assert set(resps) == set(old_sids) | set(new_sids)
        for sid in old_sids:
            assert resps[sid].data == old_data
        for sid in new_sids:
            assert resps[sid].data == new_data
        await env.wait_cycles(2)
        assert env.flush_empty() == 1

    await run_round(8, 8, 0x200000)
    await run_round(3, 3, 0x210000)
    await run_round(6, 2, 0x220000)
    for port in range(3):
        await env.forward(ForwardReq(port=port, vaddr=0, paddr=0, kill=0))
        fwd = await env.next_forward(timeout_cycles=8)
        assert fwd.match_invalid == 0
        assert fwd.forward_mask == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 30
    assert counts["idresp"] == 30
    assert counts["resp"] == 30
    assert counts["pending"] == 0 and counts["entries"] == 0 and counts["inflight"] == 0
