"""Transaction API and independent-criterion self-checks (no scenario credit).

These tests verify the stable transaction boundary added in the basic API
implementation stage: legal-domain validation, rejection of unknown/missing
fields, separation of emission/acceptance/response/completion, and the minimal
input-derived expectations for later basic API functional tests.  They are
marked `selftest`/`envcheck` and do not replace the scenario suite.
"""

import copy
from dataclasses import FrozenInstanceError

import pytest

from env.bundle import BundleBindingError, bind_bundles, default_channel_specs
from env.checker import MDP_TRAIN_REQUIRED_FIELDS, ROLLBACK_REQUIRED_FIELDS
from expectations import (
    expected_mdp_train_from_inputs,
    expected_mdp_train_none,
    expected_rollback_from_inputs,
    expected_rollback_none,
    minimal_api_expectation,
)
from transactions import (
    FtqPtr,
    QueryRequest,
    RedirectRequest,
    RobIdx,
    SqPtr,
    StoreRequest,
    minimal_query,
    minimal_sq_ptr,
    minimal_store,
)


def _assert_mapping_shape(mapping, schema, path="root"):
    assert isinstance(mapping, dict), f"{path}: expected dict"
    assert set(mapping) == set(schema), (
        f"{path}: mapping keys {sorted(mapping)} != schema keys {sorted(schema)}"
    )
    for name, child in schema.items():
        if isinstance(child, dict):
            _assert_mapping_shape(mapping[name], child, f"{path}.{name}")
        else:
            assert type(mapping[name]) is int, f"{path}.{name}: expected int"


@pytest.mark.selftest
def test_transaction_validation_legal_domain_and_missing_unknown_fields():
    query = minimal_query()
    store = minimal_store()
    sq_ptr = minimal_sq_ptr()
    assert sq_ptr == SqPtr(0, 0, 0)
    assert query.data_valid == 1 and query.paddr != 0 and query.mask != 0
    assert query.sq_idx.value > sq_ptr.value
    assert store.rob_idx.value < query.rob_idx.value
    assert store.paddr == query.paddr and store.mask & query.mask
    assert store.tlb_miss == 0 and store.wlineflag == 0

    specs = default_channel_specs()
    _assert_mapping_shape(query.to_bundle_mapping(), specs["query_0_in"])
    _assert_mapping_shape(store.to_bundle_mapping(), specs["storeIn_0"])
    _assert_mapping_shape(
        RedirectRequest(level=1, rob_idx=RobIdx(0, 1, 0)).to_bundle_mapping(),
        specs["redirect"],
    )

    # Out-of-range widths and illegal flags are rejected at construction.
    with pytest.raises(ValueError, match="robIdx.value"):
        RobIdx(0, 256, 0)
    with pytest.raises(ValueError, match="robIdx.flag"):
        RobIdx(2, 0, 0)
    with pytest.raises(ValueError, match="robIdx.isFormer"):
        RobIdx(0, 0, 2)
    with pytest.raises(ValueError, match="query.paddr"):
        minimal_query(paddr=1 << 48)
    with pytest.raises(ValueError, match="query.mask"):
        minimal_query(mask=1 << 16)
    with pytest.raises(ValueError, match="query.ftq_offset"):
        minimal_query(ftq_offset=32)
    with pytest.raises(ValueError, match="store.tlb_miss"):
        minimal_store(tlb_miss=2)
    with pytest.raises(ValueError, match="store.wlineflag"):
        minimal_store(wlineflag=3)
    with pytest.raises(ValueError, match="ftqPtr.value"):
        FtqPtr(0, 64)
    with pytest.raises(ValueError, match="sqPtr.value"):
        SqPtr(0, 0, 64)
    with pytest.raises(ValueError, match="redirect.level"):
        RedirectRequest(level=2, rob_idx=RobIdx(0, 0, 0))
    with pytest.raises(TypeError, match="must be int"):
        minimal_query(paddr="0x1000")

    # Missing required fields and unknown fields are rejected by dataclasses.
    with pytest.raises(TypeError):
        QueryRequest(rob_idx=RobIdx(0, 5, 0), paddr=0x1000)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        QueryRequest(  # type: ignore[call-arg]
            rob_idx=RobIdx(0, 5, 0),
            paddr=0x1000,
            sq_idx=SqPtr(0, 0, 3),
            data_valid=1,
            mask=0xF,
            is_rvc=0,
            ftq_ptr=FtqPtr(0, 1),
            ftq_offset=2,
            bogus=0,
        )
    with pytest.raises(TypeError):
        minimal_store(bogus=1)  # type: ignore[call-arg]

    # Transactions are immutable values.
    with pytest.raises(FrozenInstanceError):
        query.paddr = 0  # type: ignore[misc]


@pytest.mark.selftest
def test_bundle_drive_rejects_missing_unknown_and_out_of_range(native_dut):
    bound = bind_bundles(native_dut)
    assert bound.claim_driver("query_0_in") == "query_0_in"
    valid = minimal_query().to_bundle_mapping()
    bound.drive("query_0_in", valid)

    missing = copy.deepcopy(valid)
    del missing["req_bits"]["robIdx"]["value"]
    with pytest.raises(BundleBindingError, match="missing"):
        bound.drive("query_0_in", missing)

    unknown = copy.deepcopy(valid)
    unknown["bogus"] = 1
    with pytest.raises(BundleBindingError, match="unknown"):
        bound.drive("query_0_in", unknown)

    nested_unknown = copy.deepcopy(valid)
    nested_unknown["req_bits"]["robIdx"]["bogus"] = 0
    with pytest.raises(BundleBindingError, match="unknown"):
        bound.drive("query_0_in", nested_unknown)

    out_of_range = copy.deepcopy(valid)
    out_of_range["req_bits"]["paddr"] = 1 << 48
    with pytest.raises(BundleBindingError, match="out of range"):
        bound.drive("query_0_in", out_of_range)

    wrong_type = copy.deepcopy(valid)
    wrong_type["req_bits"]["mask"] = True
    with pytest.raises(BundleBindingError, match="expected int"):
        bound.drive("query_0_in", wrong_type)

    with pytest.raises(BundleBindingError, match="unknown bundle owner"):
        bound.validate_mapping("no_such_owner", {})
    bound.release_driver("query_0_in")


@pytest.mark.selftest
def test_expectations_are_input_derived_and_discriminating():
    query = minimal_query()
    store = minimal_store()
    expectation = minimal_api_expectation(query, store)

    assert expectation.query_accepted is True
    assert expectation.rollback_port0 == expected_rollback_from_inputs(query, store)
    assert expectation.rollback_port1 == expected_rollback_none() == {"valid": 0}
    assert expectation.mdp_train == expected_mdp_train_from_inputs(query, store)
    assert expected_mdp_train_none() == {"valid": 0}
    assert set(expectation.rollback_port0) == set(ROLLBACK_REQUIRED_FIELDS)
    assert set(expectation.mdp_train) == set(MDP_TRAIN_REQUIRED_FIELDS)

    # Every exported field must follow the input transaction, not a constant.
    changed_query = minimal_query(
        rob_idx=RobIdx(1, 9, 1),
        ftq_ptr=FtqPtr(1, 7),
        ftq_offset=11,
        is_rvc=1,
    )
    changed_store = minimal_store(
        ftq_ptr=FtqPtr(1, 5),
        ftq_offset=13,
        is_rvc=0,
    )
    changed = minimal_api_expectation(changed_query, changed_store)
    assert changed.rollback_port0["robIdx_flag"] == 1
    assert changed.rollback_port0["robIdx_value"] == 9
    assert changed.rollback_port0["robIdx_isFormer"] == 1
    assert changed.rollback_port0["ftqIdx_flag"] == 1
    assert changed.rollback_port0["ftqIdx_value"] == 7
    assert changed.rollback_port0["ftqOffset"] == 11
    assert changed.rollback_port0["isRVC"] == 1
    assert changed.rollback_port0["stFtqIdx_flag"] == 1
    assert changed.rollback_port0["stFtqIdx_value"] == 5
    assert changed.rollback_port0["stFtqOffset"] == 13
    assert changed.rollback_port0["stIsRVC"] == 0
    assert changed.mdp_train["ftqIdx_value"] == 7
    assert changed.mdp_train["ftqOffset"] == 11
    assert changed.mdp_train["stFtqIdx_value"] == 5
    assert changed.mdp_train["stFtqOffset"] == 13
    assert changed.rollback_port0 != expectation.rollback_port0

    with pytest.raises(TypeError):
        expected_rollback_from_inputs({}, store)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        expected_mdp_train_from_inputs(query, {})  # type: ignore[arg-type]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_emission_acceptance_response_completion(env):
    reset_result = await env.reset()
    assert reset_result.reset_cycles == 6
    assert reset_result.warmup_cycles == 4
    assert reset_result.tick >= reset_result.deassert_tick

    sq_ptr = minimal_sq_ptr()
    sq_update = await env.set_st_addr_ready_sq_ptr(sq_ptr)
    assert sq_update.value == sq_ptr
    assert sq_update.emitted_tick >= reset_result.tick

    await env.expect_no_rollback(2)

    query = minimal_query()
    store = minimal_store()
    expectation = minimal_api_expectation(query, store)

    offer = await env.offer_query(0, query)
    assert offer.offered is True and offer.accepted is True
    assert offer.request is query
    assert offer.offered_tick <= offer.accepted_tick
    assert offer.acceptance_snapshot_tick == offer.accepted_tick
    assert offer.wait_cycles is not None and offer.wait_cycles >= 0

    # CAM write latency (numWDelay=2 inferred) before the store probe.
    await env.wait_cycles(3)
    emission = await env.send_store(0, store)
    assert emission.port == 0 and emission.request is store
    assert emission.emitted_tick > offer.accepted_tick

    snapshot = await env.receive_rollback(0, timeout_cycles=12)
    assert snapshot.tick >= emission.emitted_tick
    assert snapshot.rollback[0].valid == 1
    assert snapshot.rollback[1].valid == 0
    assert snapshot.mdp_train.valid == 1

    env.checker.check_rollback(0, expectation.rollback_port0, snapshot.rollback[0])
    env.checker.check_rollback(1, expectation.rollback_port1, snapshot.rollback[1])
    mdp_snapshot = await env.receive_mdp_train(timeout_cycles=12)
    assert mdp_snapshot.tick == snapshot.tick
    env.checker.check_mdp_train(expectation.mdp_train, mdp_snapshot.mdp_train)

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 1
    assert completion.checked_rollbacks == 1
    assert completion.observed_mdp_train == 1
    assert completion.checked_mdp_train == 1
    assert completion.scoreboard.failed == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_bounded_response_and_input_validation(env):
    query = minimal_query()
    store = minimal_store()
    with pytest.raises(ValueError, match="query lane"):
        await env.offer_query(3, query)
    with pytest.raises(TypeError, match="QueryRequest"):
        await env.offer_query(0, {})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="store port"):
        await env.send_store(2, store)
    with pytest.raises(TypeError, match="StoreRequest"):
        await env.send_store(0, {})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="RedirectRequest"):
        await env.send_redirect({})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="SqPtr"):
        await env.set_st_addr_ready_sq_ptr({})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="cycles"):
        await env.wait_cycles(-1)
    with pytest.raises(ValueError, match="rollback port"):
        await env.receive_rollback(2)
    with pytest.raises(ValueError, match="timeout_cycles"):
        await env.receive_rollback(0, timeout_cycles=0)
    with pytest.raises(ValueError, match="timeout_cycles"):
        await env.finish(timeout_cycles=0)

    await env.reset()
    await env.set_st_addr_ready_sq_ptr(minimal_sq_ptr())
    await env.expect_no_rollback(2)
    # No matching store was sent, so the response wait must be bounded.
    with pytest.raises(TimeoutError, match="no rollback on port 0"):
        await env.receive_rollback(0, timeout_cycles=2)
    completion = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0
