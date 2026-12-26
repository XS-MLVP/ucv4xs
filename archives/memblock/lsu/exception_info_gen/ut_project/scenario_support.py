"""Shared independent-expectation helpers for scenario tests.

Only computes expected values from legal input requests and the documented
inferred model; never reads DUT state to form expectations.
"""

from __future__ import annotations

from ut_project.model import compute_exception_vaddr, effective_payload, need_flush
from ut_project.ports import PORT_CONSTANT_FIELDS
from ut_project.transactions import Csr, CycleInput, MASK64, Redirect, Request


def req(
    port: int,
    *,
    robIdx,
    exceptionVec: int = 0,
    vaddr: int = 0,
    gpaddr: int = 0,
    vaNeedExt: int = 0,
    isHyper: int = 0,
    isForVSnonLeafPTE: int = 0,
    valid: int = 1,
) -> Request:
    const = PORT_CONSTANT_FIELDS[port]
    return Request(
        port=port,
        robIdx=robIdx,
        exceptionVec=exceptionVec,
        vaddr=vaddr,
        vaNeedExt=None if "vaNeedExt" in const else vaNeedExt,
        isHyper=None if "isHyper" in const else isHyper,
        gpaddr=None if "gpaddr" in const else gpaddr,
        isForVSnonLeafPTE=None if "isForVSnonLeafPTE" in const else isForVSnonLeafPTE,
        valid=valid,
    )


def out(snapshot) -> dict:
    return {
        "vaddr": int(snapshot.vaddr),
        "gpaddr": int(snapshot.gpaddr),
        "isForVSnonLeafPTE": int(snapshot.isForVSnonLeafPTE),
    }


def expected_payload(payload, csr: Csr | None = None) -> dict:
    csr = csr or Csr()
    return {
        "vaddr": compute_exception_vaddr(csr, payload),
        "gpaddr": payload.gpaddr & MASK64,
        "isForVSnonLeafPTE": int(payload.isForVSnonLeafPTE),
    }


def expected_request(request: Request, csr: Csr | None = None) -> dict:
    return expected_payload(effective_payload(request), csr)


async def single_sample(
    env,
    request: Request,
    *,
    csr: Csr | None = None,
    redirect: Redirect | None = None,
    observe_cycles: int = 0,
):
    """Issue one validated request at T1; return (acceptance, T3 snapshot)."""
    csr = csr or Csr()
    redirect = redirect or Redirect()
    handle = env.issue_request(request, csr=csr, redirect=redirect)
    acc = await env.wait_accepted(handle)
    if acc.accepted:
        rec = await env.wait_response(handle, observe_cycles=observe_cycles)
        return acc, rec.actual
    await env.idle(1)
    t3 = await env.idle(1)
    return acc, t3


async def baseline(env, request: Request, *, csr: Csr | None = None):
    """Load a known candidate and assert its T3 response matches the model."""
    csr = csr or Csr()
    acc, snapshot = await single_sample(env, request, csr=csr)
    assert acc.accepted is True, acc
    exp = expected_request(request, csr)
    assert out(snapshot) == exp, (out(snapshot), exp)
    return effective_payload(request)


def parity(robIdx):
    return (robIdx.flag, robIdx.value, robIdx.isFormer)


def older(a, b) -> bool:
    from ut_project.model import rob_is_older
    return rob_is_older(a, b)


def flushed(cand, redirect: Redirect) -> bool:
    return need_flush(cand, redirect)


async def concurrent_t3(env, requests, csr: Csr | None = None):
    """Drive same-cycle requests at T1, then idle T2/T3/T4; return (t3, t4)."""
    csr = csr or Csr()
    idle = CycleInput(requests=(), redirect=Redirect(), csr=csr)
    await env.drive_cycle(CycleInput(requests=tuple(requests), redirect=Redirect(), csr=csr))
    await env.drive_cycle(idle)
    t3 = await env.drive_cycle(idle)
    t4 = await env.drive_cycle(idle)
    return t3, t4
