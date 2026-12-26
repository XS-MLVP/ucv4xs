"""Positive and single-error self-checks for the DuplicatedTagArray environment.

These tests exercise the fixture lifecycle, Bundle ownership, rising-edge
sampling, independent comparison and completion obligations.  They are
marked selftest+envcheck and do not count as DUT functional-scenario credit.
"""

from __future__ import annotations

import pytest
from toffee.scoreboard import ScoreboardMismatch

from checker import CheckerIncompleteError
from env.bundle import (
    DuplicatedTagArrayBundle,
    DuplicateDriverError,
    EXPECTED_PORT_NAMES,
    MissingPortError,
    OwnershipConflictError,
    PortDirectionError,
    UnexpectedPortError,
    validate_dut_ports,
)
from model import encode_tag
from transactions import (
    CycleSnapshot,
    MbistRequest,
    ReadRequest,
    WriteRequest,
)


class _PortKeys:
    def __init__(self, keys):
        self._keys = list(keys)

    def GetKeys(self):
        return list(self._keys)


class _DutProxy:
    """Delegate to the real DUT but expose a chosen top-level key set."""

    def __init__(self, dut, keys):
        self._dut = dut
        self._keys = list(keys)

    def GetXPort(self):
        return _PortKeys(self._keys)

    def __getattr__(self, name):
        return getattr(self._dut, name)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_bundle_binding_and_ownership_errors(native_dut):
    bundle = DuplicatedTagArrayBundle.from_dut(native_dut)
    assert len(bundle.fields) == len(EXPECTED_PORT_NAMES) == 98
    assert bundle.clock is native_dut.clock
    assert bundle.io_read_3_ready is native_dut.io_read_3_ready

    # Missing and unexpected real-port keys are explicit mapping errors.
    missing_proxy = _DutProxy(
        native_dut,
        sorted(EXPECTED_PORT_NAMES - {"io_resp_3_3"}),
    )
    with pytest.raises(MissingPortError, match="io_resp_3_3"):
        validate_dut_ports(missing_proxy)

    unexpected_proxy = _DutProxy(
        native_dut,
        sorted(EXPECTED_PORT_NAMES | {"extra_unexpected_port"}),
    )
    with pytest.raises(UnexpectedPortError, match="extra_unexpected_port"):
        validate_dut_ports(unexpected_proxy)

    # Unique ownership: duplicate claim, wrong owner and driving an output
    # must all be rejected at the ownership boundary.
    bundle.claim_owner("functional_read_driver")
    with pytest.raises(DuplicateDriverError, match="io_read_0_valid"):
        bundle.claim_owner("functional_read_driver")
    with pytest.raises(OwnershipConflictError, match="io_write_valid"):
        bundle.claim("functional_read_driver", ["io_write_valid"])
    with pytest.raises(PortDirectionError, match="io_resp_0_0"):
        bundle.claim("read_response_monitor", ["io_resp_0_0"])
    with pytest.raises(MissingPortError, match="not_a_real_port"):
        bundle.claim("functional_read_driver", ["not_a_real_port"])


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_read_write_and_multiport_snapshot(env):
    tag = 0x123456789
    expected = encode_tag(tag)
    await env.idle(1)
    await env.write(idx=0x5A, way_en=0xF, tag=tag)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=0x5A) for port in range(4)]
    )
    assert set(responses) == {0, 1, 2, 3}
    for port, response in responses.items():
        assert response.port == port
        assert response.idx == 0x5A
        assert response.codewords == (expected, expected, expected, expected)
    assert env.checker.accepted_read_count >= 4

    # Different set returns its own zero rows, not a stale previous response.
    zero = await env.read(port=1, idx=0x00)
    assert zero is not None
    assert zero.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_zero_acceptance_does_not_create_read_credit(env):
    await env.idle(1)
    before = env.checker.accepted_read_count
    checked = await env.step(
        read_requests=[ReadRequest(port=0, idx=0x11)],
        write=WriteRequest(idx=0x11, way_en=0xF, tag=0xABC),
    )
    assert checked.expectation.accepted_reads == ()
    assert checked.read_responses == ()
    # The following idle edge must not turn the rejected read into a response.
    checked_next = await env.step()
    assert checked_next.read_responses == ()
    assert env.checker.accepted_read_count == before
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_wrong_expected_rejected_at_response_checkpoint(env):
    await env.write(idx=0x03, way_en=0xF, tag=0x55)
    # Inject a single wrong expected algorithm; the real DUT response is
    # nonzero, so the next accepted-read comparison must fail at Scoreboard.
    env.checker.model.expected_read_codewords = lambda port, idx: (0, 0, 0, 0)
    with pytest.raises(ScoreboardMismatch) as exc_info:
        await env.read(port=0, idx=0x03)
    assert "expected" in str(exc_info.value).lower()
    assert "actual" in str(exc_info.value).lower()
    assert env.checker.scoreboard.status.failed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_missing_snapshot_field_rejected(env):
    incomplete = CycleSnapshot(cycle=0, raw={"reset": 0})
    with pytest.raises(KeyError, match="missing real DUT field"):
        env.checker.on_snapshot(incomplete)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_mbist_path_and_pending_obligation(env):
    tag = 0x12345
    codeword = encode_tag(tag)
    await env.write(idx=0x01, way_en=0xF, tag=tag)
    low = 0x123456789A
    high = 0xABCDEF0123
    row = (high << 43) | low
    write_req = MbistRequest(
        array=0x20,
        all=False,
        writeen=True,
        readen=False,
        be=0x3,
        addr=0x01,
        addr_rd=0x01,
        indata=row,
    )
    await env.mbist(write_req)
    await env.idle(3)
    resp = await env.read(port=0, idx=0x01)
    assert resp is not None
    assert resp.codewords == (low, high, codeword, codeword)

    read_req = MbistRequest(
        array=0x20,
        all=False,
        writeen=False,
        readen=True,
        be=0,
        addr=0x01,
        addr_rd=0x01,
        indata=0,
    )
    await env.mbist(read_req)
    last = None
    for _ in range(4):
        last = await env.step()
        if last.expectation.outdata_valid:
            break
    assert last is not None and last.expectation.outdata_valid
    assert last.snapshot.mbist_outdata == row

    # A new MBIST request leaves a pending ack/response obligation; finish
    # must reject it rather than silently draining or resetting the DUT.
    await env.mbist(write_req)
    with pytest.raises(CheckerIncompleteError, match="pending"):
        await env.finish()
    await env.idle(3)
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_reset_scan_clears_memory_and_ready(env):
    await env.write(idx=0x22, way_en=0xF, tag=0x777)
    await env.idle(1)
    reset_step = await env.step(reset=True)
    assert reset_step.snapshot.ready == 0
    assert reset_step.expectation.ready == 0
    await env.idle(258)
    cleared = await env.read(port=0, idx=0x22)
    assert cleared is not None
    assert cleared.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)
