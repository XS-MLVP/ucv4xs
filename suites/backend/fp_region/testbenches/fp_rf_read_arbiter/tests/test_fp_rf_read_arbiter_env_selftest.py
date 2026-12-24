"""Environment facility self-checks: positive and single-error controls.

These nodes exercise the real driver/monitor/checker chain on the real DUT but
are marked ``selftest`` and ``envcheck``: their results are not DUT functional
coverage or scenario credit.  The single-error controls inject exactly one bad
field into a genuine sampled snapshot and require the checker to reject it at
the expected checkpoint.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.env.bundle import PortClaimError, bind_interface
from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.env.checker import CheckerMismatch
from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import ReadRequest


class _InjectedFault:
    """Delegate to a real snapshot and corrupt exactly one field."""

    def __init__(self, base, *, kind, channel, field, value):
        self._base = base
        self._kind = kind
        self._channel = channel
        self._field = field
        self._value = value

    @property
    def tick(self):
        return self._base.tick

    def input_fields(self, channel):
        fields = self._base.input_fields(channel)
        if self._kind == "input" and channel == self._channel:
            fields[self._field] = self._value
        return fields

    def output_fields(self, channel):
        fields = self._base.output_fields(channel)
        if self._kind == "output" and channel == self._channel:
            fields[self._field] = self._value
        return fields

    def input_ready(self, channel):
        if self._kind == "ready" and channel == self._channel:
            return self._value
        return self._base.input_ready(channel)


def _request(**overrides):
    fields = dict(
        valid=1,
        addr=0x00,
        robIdx_flag=1,
        robIdx_value=0xFF,
        robIdx_isFormer=1,
        chanelIdx=7,
        issueValid=1,
    )
    fields.update(overrides)
    return ReadRequest(**fields)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_passthrough_control(fp_rf_read_arbiter__env):
    """A legal request is captured, compared and settled without false errors."""
    env = fp_rf_read_arbiter__env
    request = _request(addr=0x00, chanelIdx=7)
    snapshot = await env.step({"io_in_13_0_0": request})

    assert snapshot.tick > 0
    assert snapshot.output_fields("0") == request.as_fields()
    assert snapshot.input_ready("13_0_0") == 1

    idle = await env.step({})
    assert idle.output_fields("0")["valid"] == 0

    summary = env.finish()
    assert summary["cycles"] == 2
    assert summary["pass_checked"] == 2 * 12
    assert summary["unused_ready_checked"] == 2 * 35


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_wrong_output_payload(fp_rf_read_arbiter__env):
    """A single wrong output payload must fail at the pass-through checkpoint."""
    env = fp_rf_read_arbiter__env
    request = _request(addr=0x5A, chanelIdx=5)
    snapshot = await env.step({"13_0_0": request})
    actual = snapshot.output_fields("0")["addr"]

    faulty = _InjectedFault(
        snapshot, kind="output", channel="0", field="addr", value=actual ^ 0xFF
    )
    with pytest.raises(CheckerMismatch) as excinfo:
        env.checker.check_cycle(env.offered, faulty)

    message = str(excinfo.value)
    assert "pass route" in message
    assert "addr" in message
    assert f"tick={snapshot.tick}" in message
    assert f"expected={request.addr}" in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_wrong_input_readback(fp_rf_read_arbiter__env):
    """A single mismatched driven field must fail at the input-readback checkpoint."""
    env = fp_rf_read_arbiter__env
    request = _request(addr=0x5A, chanelIdx=5)
    snapshot = await env.step({"13_0_0": request})
    offered_addr = env.offered["13_0_0"]["addr"]

    faulty = _InjectedFault(
        snapshot,
        kind="input",
        channel="13_0_0",
        field="addr",
        value=(offered_addr ^ 0x01) & 0xFF,
    )
    with pytest.raises(CheckerMismatch) as excinfo:
        env.checker.check_cycle(env.offered, faulty)

    message = str(excinfo.value)
    assert "input drive mismatch" in message
    assert "in_13_0_0.addr" in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_duplicate_binding(fp_rf_read_arbiter__env):
    """A second interface binding on the same DUT must be refused."""
    env = fp_rf_read_arbiter__env
    with pytest.raises(PortClaimError) as excinfo:
        bind_interface(env.dut)
    assert "already has a bound interface" in str(excinfo.value)
