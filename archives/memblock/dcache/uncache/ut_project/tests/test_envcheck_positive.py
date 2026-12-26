"""Environment positive controls over the real native Uncache DUT.

Every test is an environment self-check (selftest + envcheck): it verifies the
transaction API, single pre-edge sampling path, independent model checks and
completion obligations.  Formal coverage capture is disabled via env_selftest;
these nodes are not DUT functional coverage credit.
"""

import pytest

from transactions import ForwardReq, LsqReq, TlDResp, XRD, XWR


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_load_full(env_selftest):
    env = env_selftest
    await env.reset()
    req = LsqReq(
        cmd=XRD,
        addr=0x1000,
        vaddr=0x1000,
        data=0x1122334455667788,
        mask=0xFF,
        id=7,
        nc=1,
        memBackTypeMM=0,
    )
    await env.offer(req, timeout_cycles=8)
    idresp = await env.next_idresp(timeout_cycles=8)
    assert idresp.mid == 7
    assert idresp.is2lq == 1
    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.source == idresp.sid
    assert tl_a.opcode == 4
    assert tl_a.size == 3
    assert tl_a.address == 0x1000
    assert tl_a.mask == 0xFF
    await env.send_tl_d(
        TlDResp(source=idresp.sid, denied=0, data=0xCAFEBABE, corrupt=0)
    )
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid
    assert resp.data == 0xCAFEBABE
    assert resp.is2lq == 1
    assert resp.error == 0
    assert resp.nderr == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    report = env.coverage.group("buffer.accept").report()
    assert report["samples"] >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_store_full(env_selftest):
    env = env_selftest
    await env.reset()
    req = LsqReq(
        cmd=XWR,
        addr=0x2000,
        vaddr=0x2000,
        data=0x0123456789ABCDEF,
        mask=0xFF,
        id=3,
        nc=1,
        memBackTypeMM=0,
    )
    await env.offer(req, timeout_cycles=8)
    idresp = await env.next_idresp(timeout_cycles=8)
    assert idresp.mid == 3 and idresp.is2lq == 0
    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.source == idresp.sid
    assert tl_a.opcode == 1 and tl_a.size == 3
    assert tl_a.address == 0x2000 and tl_a.mask == 0xFF
    assert tl_a.data == req.data
    await env.send_tl_d(TlDResp(source=idresp.sid, denied=0, data=0, corrupt=0))
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid and resp.data == req.data
    assert resp.is2lq == 0 and resp.error == 0 and resp.nderr == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_merge_two_loads(env_selftest):
    env = env_selftest
    await env.reset()
    env.set_tl_a_ready(0)
    await env.wait_cycles(1)
    r1 = LsqReq(
        cmd=XRD, addr=0x3000, vaddr=0x3000, data=0, mask=0x0F, id=1, nc=1, memBackTypeMM=0
    )
    r2 = LsqReq(
        cmd=XRD, addr=0x3004, vaddr=0x3004, data=0, mask=0xF0, id=2, nc=1, memBackTypeMM=0
    )
    await env.offer(r1, timeout_cycles=8)
    i1 = await env.next_idresp(timeout_cycles=8)
    assert i1.mid == 1
    await env.offer(r2, timeout_cycles=8)
    i2 = await env.next_idresp(timeout_cycles=8)
    assert i2.mid == 2 and i2.sid == i1.sid
    assert env.checker.model.merge_count == 1
    env.set_tl_a_ready(1)
    await env.wait_cycles(1)
    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.source == i1.sid and tl_a.mask == 0xFF and tl_a.size == 3
    assert tl_a.address == 0x3000
    await env.send_tl_d(
        TlDResp(source=i1.sid, denied=0, data=0x1122334455667788, corrupt=0)
    )
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == i1.sid and resp.data == 0x1122334455667788
    await env.finish(timeout_cycles=16, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_resp_backpressure(env_selftest):
    env = env_selftest
    await env.reset()
    env.set_lsq_resp_ready(0)
    await env.wait_cycles(1)
    req = LsqReq(
        cmd=XRD, addr=0x4000, vaddr=0x4000, data=0, mask=0xFF, id=4, nc=1, memBackTypeMM=0
    )
    await env.offer(req, timeout_cycles=8)
    idresp = await env.next_idresp(timeout_cycles=8)
    await env.next_tl_a(timeout_cycles=8)
    await env.send_tl_d(
        TlDResp(source=idresp.sid, denied=0, data=0xAAAABBBBCCCCDDDD, corrupt=0)
    )
    await env.wait_cycles(3)
    snap = env.last_snapshot()
    assert snap.resp_valid == 1 and snap.resp_ready == 0
    assert snap.resp_id == idresp.sid and snap.resp_data == 0xAAAABBBBCCCCDDDD
    assert env.pending_counts()["resp"] == 0
    env.set_lsq_resp_ready(1)
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid and resp.data == 0xAAAABBBBCCCCDDDD
    await env.finish(timeout_cycles=16, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_store_denied_error(env_selftest):
    env = env_selftest
    await env.reset()
    req = LsqReq(
        cmd=XWR,
        addr=0x4040,
        vaddr=0x4040,
        data=0x55AA55AA55AA55AA,
        mask=0xFF,
        id=5,
        nc=1,
        memBackTypeMM=0,
    )
    await env.offer(req, timeout_cycles=8)
    idresp = await env.next_idresp(timeout_cycles=8)
    await env.next_tl_a(timeout_cycles=8)
    await env.send_tl_d(TlDResp(source=idresp.sid, denied=1, data=0, corrupt=0))
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid and resp.error == 0 and resp.nderr == 1
    await env.finish(timeout_cycles=16, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_wfi_safe(env_selftest):
    env = env_selftest
    await env.reset()
    env.set_wfi_req(1)
    await env.wait_cycles(3)
    assert env.wfi_safe() == 1
    env.set_wfi_req(0)
    await env.wait_cycles(2)
    assert env.wfi_safe() == 0
    await env.finish(timeout_cycles=8, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_forward_hit(env_selftest):
    env = env_selftest
    await env.reset()
    req = LsqReq(
        cmd=XWR,
        addr=0x5000,
        vaddr=0x5000,
        data=0x8877665544332211,
        mask=0xFF,
        id=6,
        nc=1,
        memBackTypeMM=0,
    )
    await env.offer(req, timeout_cycles=8)
    idresp = await env.next_idresp(timeout_cycles=8)
    await env.next_tl_a(timeout_cycles=8)
    await env.forward(ForwardReq(port=0, vaddr=0x5000, paddr=0x5000, kill=0))
    fwd = await env.next_forward(timeout_cycles=8)
    assert fwd.port == 0 and fwd.match_invalid == 0
    assert fwd.forward_mask == 0xFF
    assert tuple(fwd.forward_data[:8]) == (0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88)
    await env.send_tl_d(TlDResp(source=idresp.sid, denied=0, data=0, corrupt=0))
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid
    await env.finish(timeout_cycles=16, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_flush_drain(env_selftest):
    env = env_selftest
    await env.reset()
    req = LsqReq(
        cmd=XRD, addr=0x6000, vaddr=0x6000, data=0, mask=0xFF, id=7, nc=1, memBackTypeMM=0
    )
    await env.offer(req, timeout_cycles=8)
    idresp = await env.next_idresp(timeout_cycles=8)
    await env.next_tl_a(timeout_cycles=8)
    env.set_flush(1)
    await env.wait_cycles(1)
    assert env.flush_empty() == 0
    assert env.lsq_req_ready() == 0
    await env.send_tl_d(TlDResp(source=idresp.sid, denied=0, data=0x1234, corrupt=0))
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid
    await env.wait_cycles(2)
    assert env.flush_empty() == 1
    env.set_flush(0)
    await env.wait_cycles(2)
    assert env.flush_empty() == 1
    await env.finish(timeout_cycles=16, observe_cycles=2)
