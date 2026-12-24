"""Environment facility self-checks: positive chain + single-error controls.

Marked ``selftest`` and ``envcheck``: these validate the interaction/comparison
chain itself, not DUT functional correctness, and never count as hardware pass.

* legal control: one request is driven, sampled at a posedge, compared against
  the independent expected ex0, and its obligation is settled by ``finish``;
* wrong-expected control: a single corrupted expected field must be rejected at
  the ex0 comparison checkpoint (the first error is the field mismatch, not a
  setup/cleanup error);
* unsettled-obligation control: an offered UID that never reaches ex0 must be
  reported by ``finish`` instead of silently passing.
"""

import pathlib

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.checker import CheckerError
from suites.backend.vec_region.testbenches.pipe_vstd.transactions import IssueRequest

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

_PROJECT = pathlib.Path(__file__).resolve().parents[1]
_EVIDENCE = _PROJECT / "results" / "envcheck-negative-evidence.txt"


def _legal_request(uid: int) -> IssueRequest:
    return IssueRequest.minimal(
        uid=uid,
        opcode=0x120 + uid,
        robIdx_value=0x30 + uid,
        chanelIdx=1,
        uopIdx=2,
        psrc=0xA5,
        pdest=0x40 + uid,
    )


def _record(label: str, message: str) -> None:
    with open(_EVIDENCE, "a", encoding="utf-8") as handle:
        handle.write(f"[{label}] {message}\n")


async def test_envcheck_legal_chain_passes(pipe_vstd__env):
    env = pipe_vstd__env
    env.set_raw_vp_data(0x0F1E2D3C4B5A6978)
    request = _legal_request(1)
    await env.send(request)
    summary = await env.finish(timeout_cycles=20, observe_cycles=2)

    assert summary["checked_ex0"] >= 1
    assert summary["outstanding"] == 0
    assert summary["delivered_uids"] == (1,)
    assert env.monitor.samples > 0
    # Same-edge snapshot carries every output channel bundle.
    assert set(env.monitor.latest) == set(env.ports.output_bundles)


async def test_envcheck_wrong_expected_detected_at_ex0(pipe_vstd__env):
    env = pipe_vstd__env
    request = _legal_request(21)
    await env.send(request)
    corrupted = (request.opcode ^ 0x1) & 0xFFF
    env.model.tamper_head("ctrl_opcode", corrupted)

    with pytest.raises(CheckerError) as excinfo:
        await env.finish(timeout_cycles=20, observe_cycles=0)
    message = str(excinfo.value)
    _record("wrong_expected/uid21", message)
    assert "field=ctrl_opcode" in message
    assert "uid=21" in message
    # The first reported error is the comparison mismatch, not a secondary
    # completion/setup error masking it.
    assert "never reached ex0" not in message
    assert "cycle" in message


async def test_envcheck_unsettled_obligation_detected(pipe_vstd__env):
    env = pipe_vstd__env
    env.checker.submit(IssueRequest.minimal(uid=99), raw_data=0)
    with pytest.raises(CheckerError) as excinfo:
        await env.finish(timeout_cycles=4, observe_cycles=0)
    message = str(excinfo.value)
    _record("unsettled/uid99", message)
    assert "never reached ex0" in message
    assert "uid=99" in message
