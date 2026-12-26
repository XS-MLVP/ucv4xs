"""Environment facility positive/negative self-checks for VirtualStoreQueue.

All tests here are marked selftest + envcheck and do not count as DUT functional
credit. They verify the Bundle/ownership contract, the legal reset/dispatch/idle
control path, checkpoint-labelled single-error detection, auxiliary capture=False
coverage isolation, and bounded completion/input boundary behavior.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

import coverage as coverage_model
from checker import CheckerContractError
from env import (
    BundleContractError,
    DirectionError,
    IllegalStimulusError,
    MissingPortError,
    OwnershipError,
    PORT_SPECS,
    PORT_SPECS_BY_NAME,
    PortOwnership,
    WidthMismatchError,
    bind_dut_bundles,
    drive_channel_exact,
    verify_dut_port_inventory,
)
from transactions import (
    DispatchLane,
    DispatchRequest,
    OutputSnapshot,
    PhysicalPtr,
    RedirectRequest,
    RobIdx,
    TransactionContractError,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_bundle_port_contract_and_ownership(native_dut):
    bundles = bind_dut_bundles(native_dut)
    assert len(bundles.inventory) == 104
    inputs = [name for name, (direction, _) in bundles.inventory.items() if direction == "input"]
    outputs = [name for name, (direction, _) in bundles.inventory.items() if direction == "output"]
    assert len(inputs) == 85
    assert len(outputs) == 19
    assert len(bundles.ownership.claims) == 104
    assert bundles.ownership.owner_of("io_enq_req_0_valid") == "dispatch_producer"
    assert bundles.ownership.owner_of("io_redirect_valid") == "rob_producer"
    assert bundles.ownership.owner_of("io_fromRob_robHeadPtr_flag") == "rob_producer"
    assert bundles.ownership.owner_of("io_fromPhysicalQueue_deqPtr_value") == "psq_consumer"
    assert bundles.ownership.owner_of("reset") == "env_reset_controller"
    assert bundles.ownership.owner_of("clock") == "execution_backend"
    assert bundles.ownership.owner_of("io_empty") == "output_monitor"
    assert bundles.control.reset is native_dut.reset
    assert bundles.control.clock is native_dut.clock

    # Single-error control: a required port absent from the generated package.
    fake = replace(PORT_SPECS_BY_NAME["io_empty"], name="io_missing_port")
    with pytest.raises(MissingPortError):
        verify_dut_port_inventory(native_dut, PORT_SPECS + (fake,))

    # Single-error control: declared width mismatch.
    wrong_width = replace(PORT_SPECS_BY_NAME["io_empty"], width=2)
    specs_wrong_width = tuple(
        wrong_width if spec.name == "io_empty" else spec for spec in PORT_SPECS
    )
    with pytest.raises(WidthMismatchError):
        verify_dut_port_inventory(native_dut, specs_wrong_width)

    # Single-error control: declared direction mismatch.
    wrong_direction = replace(PORT_SPECS_BY_NAME["io_empty"], direction="input")
    specs_wrong_direction = tuple(
        wrong_direction if spec.name == "io_empty" else spec for spec in PORT_SPECS
    )
    with pytest.raises(DirectionError):
        verify_dut_port_inventory(native_dut, specs_wrong_direction)

    # Single-error control: duplicate/conflicting ownership claim.
    ownership = PortOwnership(PORT_SPECS)
    ownership.claim("dispatch_producer", ["io_enq_req_0_valid"])
    with pytest.raises(OwnershipError):
        ownership.claim("rob_producer", ["io_enq_req_0_valid"])
    with pytest.raises(OwnershipError):
        ownership.claim("dispatch_producer", ["io_enq_req_0_valid"])
    with pytest.raises(OwnershipError):
        ownership.claim("dispatch_producer", ["not_a_real_port"])
    with pytest.raises(OwnershipError):
        ownership.verify_complete()

    # Single-error control: missing/extra drive keys are rejected, never zero-filled.
    with pytest.raises(BundleContractError):
        drive_channel_exact(bundles.redirect, {"valid": 0})
    with pytest.raises(BundleContractError):
        drive_channel_exact(
            bundles.redirect,
            {
                "valid": 0,
                "level": 0,
                "robIdx": {"flag": 0, "value": 0, "isFormer": 0},
                "unexpected": 1,
            },
        )
    # Driving DUT outputs through the output Bundle is rejected by Toffee.
    with pytest.raises(BundleContractError):
        drive_channel_exact(bundles.outputs, bundles.outputs.sample())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_control_and_auxiliary_coverage(env):
    reset_snapshot = await env.reset()
    assert reset_snapshot.empty == 1
    assert reset_snapshot.sq_recover_stall == 0
    assert reset_snapshot.redirect_ptr_valid == 0
    assert reset_snapshot.enq_ptr.as_int() == 0

    lane0 = DispatchLane(
        valid=1,
        need_alloc=1,
        rob_idx=RobIdx(0, 0x12, 0),
        num_ls_elem=1,
        req_end_ptr=PhysicalPtr(0, 0, 5),
    )
    request = DispatchRequest.from_lanes([lane0] + [DispatchLane.idle()] * 7)
    dispatch_snapshot = await env.dispatch(request)
    assert dispatch_snapshot.empty == 0
    assert dispatch_snapshot.enq_ptr.as_int() == 5
    assert dispatch_snapshot.sq_recover_stall == 0
    assert dispatch_snapshot.redirect_ptr_valid == 0

    idle_snapshot = await env.idle(1)
    assert idle_snapshot.empty == 0
    assert idle_snapshot.enq_ptr.as_int() == 5

    # Auxiliary capture=False group: local sampling/report is isolated from the
    # managed formal functional-coverage JSON.
    aux_group = coverage_model.build_selftest_group()
    aux_group.sample({"sentinel": 1 if dispatch_snapshot.empty == 0 else 0})
    report = aux_group.report()
    sentinel = next(item for item in report["points"] if item["name"] == "sentinel")
    assert sentinel["counts"].get("one") == 1
    assert report["collection_complete"] is True

    # Formal groups are wired in the same comparison consumption path; G-EMPTY
    # is the single bound passive group passed to Execution.
    assert set(env.coverage_groups) == set(coverage_model.FORMAL_GROUP_DEFS) - {"G-EMPTY"}
    assert env.empty_coverage_group.definition.name == "G-EMPTY"

    records = env.checker.records
    assert records and all(record.passed for record in records)
    checkpoints = {record.checkpoint for record in records}
    assert {"C-RESET-ASYNC", "C-ADMIT-ORDER", "C-ENDPTR-TAIL", "C-EMPTY"} <= checkpoints

    summary = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["checker"]["passed"] >= 6
    assert summary["model"]["accepted"] == 1
    assert summary["model"]["outstanding_entries"] == 1
    assert summary["last_snapshot"]["empty"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_transaction_api_emission_acceptance_response_and_finish(env):
    reset_snapshot = await env.reset()
    assert reset_snapshot.empty == 1

    lane0 = DispatchLane(
        valid=1,
        need_alloc=1,
        rob_idx=RobIdx(0, 0x21, 0),
        num_ls_elem=1,
        req_end_ptr=PhysicalPtr(0, 0, 7),
    )
    gated = DispatchLane(
        valid=1,
        need_alloc=0,
        rob_idx=RobIdx(0, 0x22, 0),
        num_ls_elem=1,
        req_end_ptr=PhysicalPtr(0, 0, 8),
    )
    silent = DispatchLane(
        valid=0,
        need_alloc=1,
        rob_idx=RobIdx(0, 0x23, 0),
        num_ls_elem=1,
        req_end_ptr=PhysicalPtr(0, 0, 9),
    )
    request = DispatchRequest.from_lanes(
        [lane0, gated, silent] + [DispatchLane.idle()] * 5
    )
    outcome = await env.dispatch_with_outcome(request)
    assert outcome.request is request
    assert outcome.accepted_lanes == ((0, lane0),)
    assert outcome.response.empty == 0
    assert outcome.response.enq_ptr.as_int() == 7
    assert outcome.event_tick is not None

    # Finish is a terminal check only: it does not clear the accepted entry.
    summary = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 1
    assert summary["model"]["outstanding_entries"] == 1
    assert summary["last_snapshot"]["empty"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_single_error_controls_at_promised_checkpoints(env):
    snapshot = await env.reset()
    assert snapshot.empty == 1

    with pytest.raises(ScoreboardMismatch) as enq_error:
        env.checker.check(
            "C-ENDPTR-TAIL",
            {"enq_ptr": PhysicalPtr(0, 0, 6)},
            snapshot,
        )
    assert enq_error.value.name == "C-ENDPTR-TAIL"
    assert "enq_ptr" in str(enq_error.value)

    with pytest.raises(ScoreboardMismatch) as empty_error:
        env.checker.check("C-EMPTY", {"empty": 0}, snapshot)
    assert empty_error.value.name == "C-EMPTY"
    assert "empty" in str(empty_error.value)

    with pytest.raises(ScoreboardMismatch) as reset_error:
        env.checker.check("C-RESET-ASYNC", {"redirect_ptr_valid": 1}, snapshot)
    assert reset_error.value.name == "C-RESET-ASYNC"
    assert "redirect_ptr_valid" in str(reset_error.value)

    # Unmodeled/open fields cannot be silently checked under a checkpoint plan.
    with pytest.raises(CheckerContractError):
        env.checker.check_plan(
            [("C-ADMIT-ORDER", ("retired_ptr",))],
            {"empty": 1},
            snapshot,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_input_and_completion_boundaries(env):
    await env.reset()
    with pytest.raises(IllegalStimulusError):
        await env.dispatch("not-a-dispatch-request")
    with pytest.raises(IllegalStimulusError):
        await env.idle(0)
    with pytest.raises(IllegalStimulusError):
        await env.finish(timeout_cycles=0)
    with pytest.raises(IllegalStimulusError):
        await env.finish(observe_cycles=-1)
    with pytest.raises(IllegalStimulusError):
        await env.redirect("not-a-redirect-request")

    with pytest.raises(TransactionContractError):
        RobIdx(2, 0, 0)
    with pytest.raises(TransactionContractError):
        PhysicalPtr(0, 0, 64)
    with pytest.raises(TransactionContractError):
        DispatchRequest.from_lanes([DispatchLane.idle()] * 9)
    with pytest.raises(TransactionContractError):
        DispatchRequest.from_lanes([DispatchLane.idle()] * 7)
    with pytest.raises(TransactionContractError):
        DispatchRequest.from_lanes([None] * 8)
    with pytest.raises(TypeError):
        DispatchLane(valid=1, need_alloc=1, rob_idx=RobIdx(0, 0, 0))
    with pytest.raises(TypeError):
        DispatchLane(
            valid=1,
            need_alloc=1,
            rob_idx=RobIdx(0, 0, 0),
            num_ls_elem=0,
            req_end_ptr=PhysicalPtr(0, 0, 0),
            unexpected=1,
        )
    with pytest.raises(TransactionContractError):
        RedirectRequest(valid=0, level=0, rob_idx="bad")
    with pytest.raises(TransactionContractError):
        OutputSnapshot(
            redirect_ptr_valid=2,
            redirect_ptr=PhysicalPtr(0, 0, 0),
            precommit_ptr_valid=0,
            precommit_ptr=PhysicalPtr(0, 0, 0),
            retired_ptr=PhysicalPtr(0, 0, 0),
            enq_ptr=PhysicalPtr(0, 0, 0),
            head_rob_idx=RobIdx(0, 0, 0),
            sq_recover_stall=0,
            empty=1,
        )
