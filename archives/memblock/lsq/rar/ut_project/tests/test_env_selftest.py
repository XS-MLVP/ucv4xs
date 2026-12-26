"""Environment facility self-checks for LoadQueueRAR (envcheck).

These tests verify the environment chain itself: Bundle port contract and
unique ownership, same-edge immutable snapshot sampling, independent model
comparison, and completion obligations.  They are marked selftest/envcheck and
do not count as DUT functional scenario credit.
"""

from __future__ import annotations

import dataclasses

import pytest
from toffee import ScoreboardMismatch

from checker import IncompleteObligationError, LoadQueueRARChecker
from env import (
    BundleContractError,
    DirectionError,
    LoadQueueRARBundle,
    LoadQueueRAREnv,
    MissingPortError,
    OutputSnapshot,
    OwnershipError,
    PortOwnership,
    UnknownPortError,
    WidthError,
    create_env,
)
from env.bundle import (
    DRIVER_OWNERS,
    INPUT_PORTS,
    OUTPUT_PORTS,
    PORT_SPECS,
    MONITOR_OWNER,
    RESET_OWNER,
    QUERY_OWNER,
    REDIRECT_OWNER,
    RELEASE_OWNER,
    LDWBPTR_OWNER,
)
from model import ExpectedOutputs, LoadQueueRARModel, partial_paddr_hash
from transactions import (
    CycleInputs,
    LqPtr,
    QueryRequest,
    Redirect,
    Release,
    RobPtr,
    TransactionError,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


class _FakeSignal:
    def __init__(self, width: int, direction: str) -> None:
        self._width = width
        self._direction = direction

    def W(self) -> int:
        return 0 if self._width == 1 else self._width

    def IsInIO(self) -> bool:
        return self._direction == "input"

    def IsOutIO(self) -> bool:
        return self._direction == "output"


class _FakePort:
    def __init__(self, keys) -> None:
        self._keys = list(keys)

    def GetKeys(self):
        return list(self._keys)


class _FakeDut:
    def __init__(self, signals, keys) -> None:
        self._signals = dict(signals)
        self._keys = list(keys)

    def GetXPort(self):
        return _FakePort(self._keys)

    def __getattr__(self, name):
        try:
            return self._signals[name]
        except KeyError as error:
            raise AttributeError(name) from error


def test_bundle_contract_and_ownership_controls(native_dut):
    bundle = LoadQueueRARBundle.from_dut(native_dut)
    assert isinstance(bundle, LoadQueueRARBundle)
    assert len(bundle) == len(PORT_SPECS) == 56
    assert tuple(bundle) == tuple(PORT_SPECS)
    sampled = bundle.sample()
    assert sampled["reset"].as_int() in (0, 1)

    ownership = PortOwnership(bundle)
    claims = {}
    for owner in DRIVER_OWNERS:
        claims[owner] = ownership.claim_owned(owner)
    assert set(ownership.claims) == set(INPUT_PORTS) - {"clock"}
    monitor_view = ownership.observe(MONITOR_OWNER, OUTPUT_PORTS)
    assert len(monitor_view) == len(OUTPUT_PORTS)
    ownership.assert_all_claimed()

    with pytest.raises(OwnershipError):
        ownership.claim(RESET_OWNER, ["reset"])
    with pytest.raises(OwnershipError):
        ownership.claim(QUERY_OWNER, ["reset"])
    with pytest.raises(OwnershipError):
        ownership.claim(QUERY_OWNER, ["io_query_0_req_ready"])
    with pytest.raises(OwnershipError):
        ownership.claim("execution", ["clock"])
    with pytest.raises(OwnershipError):
        ownership.observe(MONITOR_OWNER, ["io_lqFull"])
    with pytest.raises(UnknownPortError):
        ownership.claim(RESET_OWNER, ["not_a_real_port"])
    ownership.release_all()
    assert not ownership.claims

    keys = list(native_dut.GetXPort().GetKeys())
    signals = {name: getattr(native_dut, name) for name in PORT_SPECS}

    with pytest.raises(MissingPortError):
        missing = dict(signals)
        missing.pop("io_lqFull")
        LoadQueueRARBundle.from_dut(
            _FakeDut(missing, [k for k in keys if k != "io_lqFull"])
        )
    with pytest.raises(UnknownPortError):
        LoadQueueRARBundle.from_dut(_FakeDut(signals, keys + ["io_new_port"]))
    with pytest.raises(WidthError):
        wrong_width = dict(signals)
        wrong_width["io_query_0_req_bits_paddr"] = _FakeSignal(47, "input")
        LoadQueueRARBundle.from_dut(_FakeDut(wrong_width, keys))
    with pytest.raises(DirectionError):
        wrong_direction = dict(signals)
        wrong_direction["io_query_0_req_valid"] = _FakeSignal(1, "output")
        LoadQueueRARBundle.from_dut(_FakeDut(wrong_direction, keys))

    # Independent hash oracle: low 6 cacheline bits are ignored and high bits fold.
    assert partial_paddr_hash(0x123456) == partial_paddr_hash(0x123456 ^ 0x3F)
    assert partial_paddr_hash(0x123456) != partial_paddr_hash(0x123456 ^ (1 << 6))
    assert partial_paddr_hash((1 << 47) | 0x40) != partial_paddr_hash(0x40)

    # Transaction boundary rejects illegal encodings.
    with pytest.raises(TransactionError):
        RobPtr(0, 160, 0)
    with pytest.raises(TransactionError):
        LqPtr(0, 120)
    with pytest.raises(TransactionError):
        QueryRequest(RobPtr(0, 1, 0), LqPtr(0, 1), 1 << 48)


async def test_env_reset_query_response_and_nuke_flow(env):
    reset_snapshot = await env.reset(assert_cycles=2, warmup_cycles=4)
    assert reset_snapshot.outputs.lq_full == 0
    assert env.model.pending_responses() == 0
    assert env.model.free_count == 6

    request = QueryRequest(
        rob=RobPtr(flag=0, value=10, is_former=0),
        lq=LqPtr(flag=0, value=5),
        paddr=0x123450,
        data_valid=1,
        nc=1,
    )
    snapshot0 = await env.step(CycleInputs(queries=(request, None, None)))
    assert snapshot0.outputs.req_ready == (1, 1, 1)
    assert snapshot0.outputs.resp_valid == (0, 0, 0)
    assert env.checker.pending_responses() == 1

    snapshot1 = await env.step(env.idle_cycle())
    assert snapshot1.outputs.resp_valid == (1, 0, 0)
    assert snapshot1.outputs.resp_nuke[0] == 0

    probe = QueryRequest(
        rob=RobPtr(flag=0, value=5, is_former=0),
        lq=LqPtr(flag=0, value=0),
        paddr=0x123450,
        data_valid=0,
        nc=0,
    )
    snapshot2 = await env.step(
        CycleInputs(queries=(probe, None, None), ld_wb_ptr=LqPtr(0, 0))
    )
    assert snapshot2.outputs.req_ready[0] == 1
    snapshot3 = await env.step(env.idle_cycle())
    assert snapshot3.outputs.resp_valid == (1, 0, 0)
    assert snapshot3.outputs.resp_nuke[0] == 1

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.cycles_checked >= 10


async def test_checker_negative_controls_and_dont_care(env):
    checker = LoadQueueRARChecker()
    expected = ExpectedOutputs(
        req_ready=(1, 1, 1),
        resp_valid=(0, 0, 0),
        resp_nuke=(0, 0, 0),
        lq_full=0,
        perf0=0,
        perf1=0,
    )
    actual = OutputSnapshot(
        req_ready=(1, 1, 1),
        resp_valid=(0, 0, 0),
        resp_nuke=(1, 1, 1),  # invalid-response payload is don't-care
        lq_full=0,
        perf0=0,
        perf1=0,
    )
    checker.compare(expected, actual, cycle=0)
    assert checker.scoreboard.status.passed == 1

    with pytest.raises(ScoreboardMismatch):
        checker.compare(
            expected,
            dataclasses.replace(actual, req_ready=(0, 1, 1)),
            cycle=1,
        )
    with pytest.raises(ScoreboardMismatch):
        checker.compare(
            expected,
            dataclasses.replace(actual, resp_valid=(1, 0, 0)),
            cycle=2,
        )
    with pytest.raises(ScoreboardMismatch):
        checker.compare(
            expected,
            dataclasses.replace(actual, perf0=0b100000),
            cycle=3,
        )
    assert checker.scoreboard.status.failed == 3


async def test_finish_obligation_negative_control(env):
    await env.reset()
    request = QueryRequest(
        rob=RobPtr(0, 7, 0),
        lq=LqPtr(0, 3),
        paddr=0x200000,
        data_valid=0,
        nc=1,
    )
    await env.step(CycleInputs(queries=(request, None, None)))
    assert env.checker.pending_responses() == 1
    with pytest.raises(IncompleteObligationError):
        await env.finish(timeout_cycles=0, observe_cycles=0)
    assert env.checker.pending_responses() == 1
    summary = await env.finish(timeout_cycles=4, observe_cycles=1)
    assert summary.pending_responses == 0


async def test_same_cycle_snapshot_and_immutability(env):
    await env.reset()
    request0 = QueryRequest(
        rob=RobPtr(0, 20, 1),
        lq=LqPtr(0, 4),
        paddr=0x300040,
        data_valid=1,
        nc=0,
    )
    request2 = QueryRequest(
        rob=RobPtr(0, 30, 0),
        lq=LqPtr(0, 8),
        paddr=0x400080,
        data_valid=1,
        nc=1,
    )
    cycle = CycleInputs(
        queries=(request0, None, request2),
        revoke_last=(1, 0, 0),
        revoke_last_last=(0, 1, 0),
        redirect=Redirect(level=0, rob=RobPtr(0, 50, 0)),
        release=Release(paddr=0x300040),
        ld_wb_ptr=LqPtr(0, 1),
    )
    snapshot = await env.step(cycle)
    assert snapshot.inputs == cycle
    assert len(snapshot.raw_inputs) == len(INPUT_PORTS)
    assert len(snapshot.raw_outputs) == len(OUTPUT_PORTS)
    assert set(snapshot.raw_outputs) == set(OUTPUT_PORTS)
    with pytest.raises(TypeError):
        snapshot.raw_outputs["io_lqFull"] = 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        snapshot.outputs.lq_full = 1
    await env.finish(timeout_cycles=4, observe_cycles=1)
