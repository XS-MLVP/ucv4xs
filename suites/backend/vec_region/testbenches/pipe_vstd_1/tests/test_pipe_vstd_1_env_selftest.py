"""Environment self-checks for the IssuePipeVstd_1 transaction chain.

Two groups of positive/negative controls live here:

* port-bundle contract (presence / direction / width / unique ownership);
* environment sampling, comparison and completion paths on the real native DUT.

The negative controls inject exactly one error at a time and assert the checker
raises at the intended checkpoint; the test itself still passes, so the
``envcheck`` category as a whole is green while the comparison is shown to be
non-vacuous.  These checks are infrastructure evidence only and never replace
the later functional DUT scenarios.
"""

from types import MappingProxyType

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd_1.env import (
    CheckerError,
    IDLE_FRAME,
    InputFrame,
    IssuePipeVstd_1Checker,
    IssuePipeVstd_1Env,
    OutputSnapshot,
    Uop,
)
from suites.backend.vec_region.testbenches.pipe_vstd_1.env.bundle import (
    CHANNELS,
    IN,
    OUT,
    ChannelSpec,
    ClaimConflictError,
    DirectionMismatchError,
    DuplicateClaimError,
    IssuePipeVstd_1Bundles,
    MissingPortError,
    PortField,
    PortOwnership,
    WidthMismatchError,
    claimed_ports,
    validate_channel,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _channel(name, direction, port, width, field="valid"):
    return ChannelSpec(name, direction, "probe", MappingProxyType({field: PortField(field, port, width)}))


# ---------------------------------------------------------------------------
# Port bundle contract
# ---------------------------------------------------------------------------
def test_bundle_covers_all_exported_ports(pipe_vstd_1__env):
    """Every exported pin is owned exactly once (97 inputs + 43 outputs)."""
    env = pipe_vstd_1__env
    assert isinstance(env, IssuePipeVstd_1Env)
    assert isinstance(env.bundles, IssuePipeVstd_1Bundles)
    assert len(env.bundles.contract) == 140
    assert sum(1 for _ in env.bundles.input_names) == 8
    assert sum(1 for _ in env.bundles.output_names) == 7
    input_ports = sum(len(channel.fields) for channel in CHANNELS if channel.direction == IN)
    output_ports = sum(len(channel.fields) for channel in CHANNELS if channel.direction == OUT)
    assert (input_ports, output_ports) == (97, 43)


def test_bundle_direction_matches_exported_ports(pipe_vstd_1__env):
    """Input bundles bind only In pins and output bundles bind only Out pins."""
    env = pipe_vstd_1__env
    for name, bundle in env.bundles.inputs.items():
        for leaf, signal in bundle.leaves():
            assert not signal.IsOutIO(), f"{name}.{leaf} unexpectedly drives a DUT output"
    for name, bundle in env.bundles.outputs.items():
        for leaf, signal in bundle.leaves():
            assert signal.IsOutIO(), f"{name}.{leaf} is not an exported output"


def test_missing_port_is_rejected(pipe_vstd_1__dut):
    """A declared field that the DUT does not export must raise, not zero-fill."""
    dut = pipe_vstd_1__dut
    with pytest.raises(MissingPortError):
        validate_channel(dut, _channel("probe", IN, "in_not_exported", 1))


def test_width_conflict_is_rejected(pipe_vstd_1__dut):
    """A declared width that differs from the exported width must raise."""
    dut = pipe_vstd_1__dut
    with pytest.raises(WidthMismatchError):
        validate_channel(dut, _channel("probe", IN, "in_is0Next_bits_fuType", 31))


def test_direction_conflict_is_rejected(pipe_vstd_1__dut):
    """Binding an input pin in an output channel must raise."""
    dut = pipe_vstd_1__dut
    with pytest.raises(DirectionMismatchError):
        validate_channel(dut, _channel("probe", OUT, "in_is0Next_valid", 1))


def test_duplicate_port_claim_is_rejected(monkeypatch):
    """Two channels that claim one physical port are rejected, not merged."""
    import suites.backend.vec_region.testbenches.pipe_vstd_1.env.bundle as bundle_module

    duplicate = (
        _channel("dupe_a", IN, "in_is0Next_valid", 1),
        _channel("dupe_b", IN, "in_is0Next_valid", 1),
    )
    monkeypatch.setattr(bundle_module, "CHANNELS", duplicate)
    with pytest.raises(DuplicateClaimError):
        claimed_ports()


def test_runtime_owner_claim_conflict_is_rejected():
    """A second owner cannot claim a port already owned by another owner."""
    ownership = PortOwnership()
    ownership.claim("driver_a", ["in_is0Next_valid"])
    with pytest.raises(ClaimConflictError):
        ownership.claim("driver_b", ["in_is0Next_valid"])


# ---------------------------------------------------------------------------
# Environment helpers
# ---------------------------------------------------------------------------
def _snapshot_with(snapshot: OutputSnapshot, updates) -> OutputSnapshot:
    raw = {name: dict(fields) for name, fields in snapshot.raw.items()}
    for channel, fields in updates.items():
        raw[channel].update(fields)
    return OutputSnapshot(MappingProxyType({n: MappingProxyType(f) for n, f in raw.items()}))


async def _capture(env, frames):
    captured = []
    for frame in frames:
        await env.driver.cycle(frame, count=1)
        transfer = await env.monitor.recv()
        captured.append((frame, transfer.value))
    return captured


def _offer_frames(uop, trailing_idle=7):
    return [InputFrame(uop=uop)] + [IDLE_FRAME] * trailing_idle


# ---------------------------------------------------------------------------
# Positive controls: legal chain runs and completes
# ---------------------------------------------------------------------------
async def test_env_completes_single_uop(pipe_vstd_1__env):
    """One legal uop is sampled, compared and completed exactly once."""
    env = pipe_vstd_1__env
    uop = Uop(robIdx_value=0x21, opcode=0x0A5, latency=1, fuType=0, vpRen_0=0)
    await env.step(InputFrame(uop=uop))
    await env.idle(7)
    counts = env.finish()
    assert counts == {"offered": 1, "accepted": 1, "completed": 1}
    assert [entry.uop.robIdx_value for entry in env.checker.completed] == [0x21]


async def test_env_back_to_back_preserves_identity_order(pipe_vstd_1__env):
    """Three consecutive uops complete in acceptance order with matching identity."""
    env = pipe_vstd_1__env
    values = (0x22, 0x23, 0x24)
    for value in values:
        await env.step(InputFrame(uop=Uop(robIdx_value=value, opcode=0x100 + value, latency=1)))
    await env.idle(8)
    counts = env.finish()
    assert counts["accepted"] == 3
    assert counts["completed"] == 3
    assert [entry.uop.robIdx_value for entry in env.checker.completed] == list(values)


# ---------------------------------------------------------------------------
# Negative controls: one injected error each, detected at the intent checkpoint
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "field, bad_value, token",
    [
        ("ctrl_robIdx_value", 0x7E, "ctrl_robIdx_value"),
        ("ctrl_opcode", 0x123, "ctrl_opcode"),
        ("ctrl_fuType", (0x0A5 << 20) | 0x0002_0000, "ctrl_fuType"),
        ("bypassCtrl_bypassDelay_0", 3, "bypassCtrl_bypassDelay_0"),
    ],
)
async def test_checker_rejects_single_field_error(pipe_vstd_1__env, field, bad_value, token):
    """A corrupted real ex0 field must be rejected by the independent comparison."""
    env = pipe_vstd_1__env
    uop = Uop(robIdx_value=0x31, opcode=0x0A5, latency=1, fuType=0, vpRen_0=0)
    captured = await _capture(env, _offer_frames(uop))
    ex0_index = next(index for index, (_, snap) in enumerate(captured) if snap.ex0_valid)

    checker = IssuePipeVstd_1Checker()
    with pytest.raises(CheckerError) as excinfo:
        for index, (frame, snap) in enumerate(captured):
            if index == ex0_index:
                snap = _snapshot_with(snap, {"ex0": {field: bad_value}})
            checker.step(frame, snap, index)
    assert token in str(excinfo.value)


async def test_checker_rejects_excess_completion(pipe_vstd_1__env):
    """An observed ex0 with no outstanding accepted uop is a phantom completion."""
    env = pipe_vstd_1__env
    captured = await _capture(env, _offer_frames(Uop(robIdx_value=0x41, latency=1)))
    ex0_snapshot = next(snap for _, snap in captured if snap.ex0_valid)

    checker = IssuePipeVstd_1Checker()
    with pytest.raises(CheckerError) as excinfo:
        checker.step(IDLE_FRAME, ex0_snapshot, 0)
    assert "phantom" in str(excinfo.value) or "excess" in str(excinfo.value)


async def test_checker_rejects_duplicate_completion(pipe_vstd_1__env):
    """Feeding the same real completion twice is rejected after the ledger drains."""
    env = pipe_vstd_1__env
    captured = await _capture(env, _offer_frames(Uop(robIdx_value=0x42, latency=1)))
    ex0_snapshot = next(snap for _, snap in captured if snap.ex0_valid)

    checker = IssuePipeVstd_1Checker()
    for index, (frame, snap) in enumerate(captured):
        checker.step(frame, snap, index)
    with pytest.raises(CheckerError) as excinfo:
        checker.step(IDLE_FRAME, ex0_snapshot, len(captured))
    assert "phantom" in str(excinfo.value) or "excess" in str(excinfo.value)


async def test_checker_rejects_missing_completion(pipe_vstd_1__env):
    """An accepted uop that never reaches ex0 keeps finish failing (no backfill)."""
    env = pipe_vstd_1__env
    captured = await _capture(env, _offer_frames(Uop(robIdx_value=0x51, latency=1), trailing_idle=2))
    checker = IssuePipeVstd_1Checker()
    for index, (frame, snap) in enumerate(captured):
        checker.step(frame, snap, index)
    with pytest.raises(CheckerError) as excinfo:
        checker.finish()
    assert "unfinished" in str(excinfo.value)


async def test_checker_rejects_wrong_writeback_valid(pipe_vstd_1__env):
    """A writeback asserted while ex0/fuSel/latency0 is false is rejected."""
    env = pipe_vstd_1__env
    captured = await _capture(env, _offer_frames(Uop(robIdx_value=0x61, latency=1)))
    idle_index = next(
        index for index, (_, snap) in enumerate(captured)
        if not snap.ex0_valid and snap.rob_wb["valid"] == 0 and snap.sq_wb["valid"] == 0
    )

    checker = IssuePipeVstd_1Checker()
    with pytest.raises(CheckerError) as excinfo:
        for index, (frame, snap) in enumerate(captured):
            if index == idle_index:
                snap = _snapshot_with(snap, {"rob_wb": {"valid": 1}, "sq_wb": {"valid": 1}})
            checker.step(frame, snap, index)
    assert "writeback valid" in str(excinfo.value)
