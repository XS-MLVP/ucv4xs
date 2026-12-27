"""Shared helpers for the real-DUT verification scenario tests (stage 14).

Every scenario drives legal requests through the public transaction API /
cycle-input model, predicts the expected pre-edge output snapshot with the
independent ``ResponseUnitModel`` (a pure Python state machine derived from the
verification specification) or the spec-level expectation builders in
``ut_project.env.api``, compares it through ``env.compare_snapshot`` ->
``ut_check`` and records the planned matrix outcome for functional coverage
only after the real DUT comparison ran.

Snapshot timing matches ``ResponseUnitEnv.step``: a cycle's snapshot is the
pre-edge output view presented during the cycle that just ended.  The register
effect of the inputs driven on that edge is visible in the *following* cycle's
snapshot.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from suites.cache.llc.testbenches.response_unit.coverage import sample_matrix_outcome
from suites.cache.llc.testbenches.response_unit.env import (
    AllocS4,
    AllocS6,
    Bypass0,
    Bypass1,
    CycleInputs,
    OutputSnapshot,
    ReadyLevels,
    ResponseUnitModel,
    RnRxdat,
    RnRxrsp,
    SnRxdat,
    SnRxrsp,
    Task,
)

__all__ = [
    "ScenarioHarness",
    "alloc_request",
    "assert_respinfo_slot",
    "bypass0",
    "bypass1",
    "compack_release",
    "drain_active_slots",
    "make_task",
    "preload_read_slot_old_data",
    "rn_dat",
    "rn_rsp",
    "s4",
    "s6",
    "sn_dat",
    "sn_rsp",
    "wait_release",
]


def make_task(txn_id: int, *, opcode: int = 0x00, **overrides: int) -> Task:
    """Build a complete, legal 31-field task with distinguishable defaults."""
    fields: dict[str, int] = dict(
        set=0x123,
        bank=1,
        tag=0x456,
        off=0x12,
        size=3,
        refillTask=1,
        bufID=0xA,
        reqID=txn_id,
        replSnp=0,
        snpVec_0=0,
        tgtID=0x111,
        srcID=0x222,
        txnID=txn_id,
        homeNID=0x333,
        dbID=0x444,
        fwdNID=0x555,
        fwdTxnID=0x666,
        chiOpcode=opcode,
        resp=0b011,
        fwdState=0b101,
        pCrdType=0xA,
        retToSrc=0,
        doNotGoToSD=0,
        expCompAck=1,
        allowRetry=0,
        order=2,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=0,
        memAttr_ewa=0,
        snpAttr=0,
    )
    fields.update(overrides)
    return Task(**fields)


def alloc_request(
    response_unit_env: Any,
    kind: str,
    task: Task,
    *,
    dat: int = 0,
    snp: int = 0,
    compack: int = 0,
    comp: int = 0,
    is_miss: int = 0,
    data_0: int = 0,
    data_1: int = 0,
):
    """Validate one alloc request and return ``(Request, CycleInputs)``."""
    if kind == "alloc_s4":
        req = response_unit_env.request(
            "alloc_s4",
            state_w_datRsp=dat,
            state_w_snpRsp=snp,
            state_w_compack=compack,
            state_w_comp=comp,
            is_miss=is_miss,
            task=asdict(task),
        )
    elif kind == "alloc_s6":
        req = response_unit_env.request(
            "alloc_s6",
            state_w_snpRsp=snp,
            data_0=data_0,
            data_1=data_1,
            task=asdict(task),
        )
    else:
        raise ValueError(f"unsupported alloc kind {kind!r}")
    return req, req.to_cycle_inputs()


def s4(
    task: Task,
    *,
    dat: int = 0,
    snp: int = 0,
    compack: int = 0,
    comp: int = 0,
    is_miss: int = 0,
) -> AllocS4:
    return AllocS4(
        task=task,
        state_w_datRsp=dat,
        state_w_snpRsp=snp,
        state_w_compack=compack,
        state_w_comp=comp,
        is_miss=is_miss,
    )


def s6(task: Task, *, snp: int = 0, data_0: int = 0, data_1: int = 0) -> AllocS6:
    return AllocS6(task=task, state_w_snpRsp=snp, data_0=data_0, data_1=data_1)


def sn_dat(txn: int, data: int, *, data_id: int = 0, opcode: int = 0x04) -> SnRxdat:
    return SnRxdat(txnID=txn, opcode=opcode, dataID=data_id, data=data)


def sn_rsp(txn: int, *, opcode: int = 0x04) -> SnRxrsp:
    return SnRxrsp(txnID=txn, opcode=opcode)


def bypass0(txn: int, data: int, *, opcode: int = 0x04) -> Bypass0:
    return Bypass0(txnID=txn, opcode=opcode, data=data)


def bypass1(
    txn: int, data: int, *, data_id: int = 0, opcode: int = 0x04
) -> Bypass1:
    return Bypass1(txnID=txn, opcode=opcode, dataID=data_id, data=data)


def rn_dat(
    txn: int,
    data: int,
    *,
    data_id: int = 0,
    opcode: int = 0x01,
    resp: int = 0,
    src: int = 0,
) -> RnRxdat:
    return RnRxdat(
        txnID=txn,
        opcode=opcode,
        resp=resp,
        srcID=src,
        dataID=data_id,
        data=data,
    )


def rn_rsp(txn: int, *, opcode: int = 0x01, src: int = 0) -> RnRxrsp:
    return RnRxrsp(txnID=txn, opcode=opcode, srcID=src)


def assert_respinfo_slot(snapshot: OutputSnapshot, slot: int, expected: Any) -> None:
    """Compare one slot's full respInfo view against a spec-level expectation."""
    actual = snapshot.respinfo.slot(slot)
    actual_fields = {name: getattr(actual, name) for name in expected.as_dict()}
    assert actual_fields == expected.as_dict(), (
        f"slot {slot} respInfo mismatch: expected {expected.as_dict()} "
        f"actual {actual_fields}"
    )


class ScenarioHarness:
    """Lock-step real DUT driver and independent model predictor."""

    def __init__(self, response_unit_env: Any) -> None:
        self.env = response_unit_env
        self.model = ResponseUnitModel()
        self.coverage = response_unit_env.coverage

    async def reset(self) -> None:
        active = [
            index for index, slot in enumerate(self.model.slots) if slot.valid
        ]
        if active:
            raise AssertionError(
                "reset() would discard active slots "
                f"{active}; complete them with drain_active_slots() first"
            )
        await self.env.reset()
        self.model.reset()

    async def cycle(self, inputs: CycleInputs | None = None, *, matrix_id=None, outcome="default"):
        """Drive one rising edge; optionally compare the pre-edge snapshot.

        The returned ``(expected, actual)`` snapshots describe the outputs
        presented during the cycle that just ended (before the driven inputs
        take register effect).
        """
        inputs = inputs if inputs is not None else CycleInputs()
        expected = self.model.step(inputs)
        result = await self.env.step(inputs)
        actual = result.outputs
        if matrix_id is not None:
            self.compare(matrix_id, expected, actual, outcome=outcome)
        return expected, actual

    def compare(
        self,
        matrix_id: str,
        expected: OutputSnapshot,
        actual: OutputSnapshot,
        *,
        outcome: str = "default",
    ) -> None:
        """Compare one real DUT snapshot against the model and sample coverage."""
        self.env.compare_snapshot(matrix_id, expected=expected, actual=actual)
        sample_matrix_outcome(self.coverage, matrix_id, outcome)

    async def async_reset(
        self,
        *,
        concurrent_inputs: CycleInputs | None = None,
        cycles: int = 2,
    ):
        """Assert active-high reset asynchronously and observe during/after.

        Unlike ``env.reset()`` this also allows driving concurrent inputs (and
        ready) while reset stays high, to observe that reset wins.  Returns
        ``(during_snapshot, after_release_snapshot)``.
        """
        from toffee import FallingEdge, RisingEdge

        await FallingEdge(self.env.clock)
        self.env.driver.drive_reset(1)
        self.env.driver.drive(
            concurrent_inputs if concurrent_inputs is not None else CycleInputs()
        )
        for _ in range(max(1, cycles)):
            await RisingEdge(self.env.clock)
        during = await self.env.observe()
        await FallingEdge(self.env.clock)
        self.env.driver.drive_reset(0)
        self.env.driver.drive(CycleInputs())
        await RisingEdge(self.env.clock)
        after = await self.env.observe()
        self.model.reset()
        self.env._last_snapshot = after
        return during, after


async def wait_release(
    h: ScenarioHarness,
    slot: int,
    *,
    timeout_cycles: int = 4,
) -> OutputSnapshot:
    """Observe ``slot`` invalid for two consecutive snapshots (bounded).

    The first invalid snapshot is the combinational ``will_free`` suppression
    and the second confirms the slot register was cleared (FC-ALLOC-FREE).
    """
    consecutive = 0
    last: OutputSnapshot | None = None
    for _ in range(timeout_cycles):
        _, last = await h.cycle()
        if last.respinfo.slot(slot).valid == 0:
            consecutive += 1
            if consecutive >= 2:
                return last
        else:
            consecutive = 0
    raise AssertionError(
        f"slot {slot} was not observed released within {timeout_cycles} cycles; "
        f"last respInfo valid mask=0x{(last or h.env._last_snapshot).respinfo.valid_mask:x}"
    )


async def drain_active_slots(
    h: ScenarioHarness,
    *,
    matrix_id: str = "M-ALLOC-FREE-CLEAR",
    max_cycles: int = 256,
) -> OutputSnapshot:
    """Complete and release every active slot through legal public inputs.

    The independent model selects the remaining completion events; every DUT
    snapshot is compared before the next event is driven.  Resetting an active
    slot is intentionally forbidden because in-flight reset cancellation is an
    open system contract.
    """

    if max_cycles < 1:
        raise ValueError("max_cycles must be >= 1")

    cycles = 0

    async def checked(inputs: CycleInputs | None = None) -> OutputSnapshot:
        nonlocal cycles
        if cycles >= max_cycles:
            raise AssertionError(
                f"active slots were not drained within {max_cycles} cycles"
            )
        expected, actual = await h.cycle(inputs)
        h.compare(matrix_id, expected, actual)
        cycles += 1
        return actual

    def active_indices() -> list[int]:
        return [
            index for index, slot in enumerate(h.model.slots) if slot.valid
        ]

    if not active_indices():
        return h.env._last_snapshot

    # Fill the externally reachable completion state before draining outputs.
    for index in list(active_indices()):
        state = h.model.slots[index]
        if not state.valid:
            continue
        req_id = state.task.reqID
        if not state.state_w_datRsp:
            await checked(
                CycleInputs(bypass0=bypass0(req_id, 0, opcode=0x04))
            )
            state = h.model.slots[index]
        if state.valid and not state.state_w_snpRsp:
            await checked(
                CycleInputs(rnRxrsp=rn_rsp(req_id, opcode=0x01, src=0))
            )
            state = h.model.slots[index]
        if state.valid and not state.state_w_comp:
            await checked(
                CycleInputs(snRxrsp=sn_rsp(req_id, opcode=0x04))
            )

    # A snoop update may have made slots urgent-eligible; consume every one.
    for _ in range(20):
        if not any(
            slot.valid and not slot.state_s_urgentRead
            for slot in h.model.slots
        ):
            break
        await checked(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    else:
        raise AssertionError("urgentRead did not drain all eligible slots")

    # Handshake txrsp/txdat until every active slot has recorded s_comp.
    for _ in range(40):
        if not any(
            slot.valid and not slot.state_s_comp for slot in h.model.slots
        ):
            break
        await checked(
            CycleInputs(ready=ReadyLevels(txrsp=1, txdat=1))
        )
    else:
        raise AssertionError("tx outputs did not set s_comp on all active slots")

    # Close compack on every still-active slot.
    for index in range(16):
        state = h.model.slots[index]
        if state.valid and not state.state_w_compack:
            await checked(
                CycleInputs(
                    rnRxrsp=rn_rsp(state.task.reqID, opcode=0x02)
                )
            )

    # Observe the combinational will_free suppression and the following
    # cleared-register snapshot, then confirm no ghost slot remains.
    for _ in range(40):
        if not active_indices():
            break
        await checked()
    else:
        raise AssertionError("will_free did not clear all active slots")

    final = await checked()
    if active_indices() or final.respinfo.valid_mask != 0:
        raise AssertionError(
            "drain_active_slots left active state: "
            f"model={active_indices()} "
            f"dut_mask=0x{final.respinfo.valid_mask:x}"
        )
    return final


async def preload_read_slot_old_data(
    h: ScenarioHarness,
    req_id: int,
    old_0: int,
    old_1: int,
) -> None:
    """Load then release slot 0 via s6 so the freed slot retains two old beats.

    The s6 read allocation forces txdat eligibility, the txdat handshake sets
    ``s_comp`` and the RN completion acknowledgement sets ``w_compack`` so the
    six completion bits close and the slot register clears.  The release keeps
    the two data beats and the non-``w_datRsp`` state bits as stale contents.
    The caller then reallocates slot 0 with s4 (which writes no data beats) to
    observe the retained beats.  The whole flow is bounded and lock-step with
    the independent model.
    """
    await h.reset()
    task = make_task(req_id, opcode=0x07, txnID=req_id, snpVec_0=1)
    await h.cycle(
        CycleInputs(s6=s6(task, snp=1, data_0=old_0, data_1=old_1))
    )
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(req_id, opcode=0x02)))
    await wait_release(h, 0, timeout_cycles=4)


async def compack_release(
    h: ScenarioHarness,
    req_id: int,
    slot: int,
    *,
    timeout_cycles: int = 4,
) -> OutputSnapshot:
    """Drive the accepted completion acknowledgement and confirm release."""
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(req_id, opcode=0x02)))
    return await wait_release(h, slot, timeout_cycles=timeout_cycles)
