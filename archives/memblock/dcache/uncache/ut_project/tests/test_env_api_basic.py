"""Real DUT basic transaction API check with formal coverage capture.

This is a real DUT transaction through the root env fixture, not a selftest;
it verifies the public transaction API and the single coverage sampling path.
"""

import pytest

from transactions import LsqReq, TlDResp, XRD


@pytest.mark.api
async def test_basic_load_transaction_api(env):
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
    assert idresp.mid == 7 and idresp.is2lq == 1
    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.source == idresp.sid and tl_a.opcode == 4
    await env.send_tl_d(
        TlDResp(source=idresp.sid, denied=0, data=0xCAFEBABE, corrupt=0)
    )
    resp = await env.next_resp(timeout_cycles=16)
    assert resp.id == idresp.sid and resp.data == 0xCAFEBABE
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.coverage.group("buffer.accept").report()["samples"] >= 1
    assert env.coverage.group("tl.issue").report()["samples"] >= 1
    assert env.coverage.group("lsq.resp").report()["samples"] >= 1
