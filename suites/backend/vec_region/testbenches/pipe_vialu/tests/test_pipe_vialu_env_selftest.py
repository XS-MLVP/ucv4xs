"""Environment self-checks: bundle contract, reset/sampling chain and checker.

These verify the *verification facility*, not IssuePipeVialu functional
correctness.  No scenario from ``docs/spec/verification`` is claimed as passing
here; the one legal uop in ``test_env_legal_control_single_uop`` only proves that
Driver -> SamplingMonitor -> ledger -> checker are wired to the real DUT.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu.env import (
    CheckpointError,
    Ex0Sample,
    IssuePipeChecker,
    StimulusDomainError,
    TransactionLedger,
    Uop,
)
from suites.backend.vec_region.testbenches.pipe_vialu.env.bundle import (
    BundleContractError,
    DECLARED_INPUT_COUNT,
    DECLARED_OUTPUT_COUNT,
    DECLARED_TOTAL_COUNT,
    build_bundles,
    claim_pairs,
    validate_claim_pairs,
    validate_port_map,
)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_bundle_maps_all_215_exported_ports(pipe_vialu__native_dut):
    native_dut = pipe_vialu__native_dut
    from toffee import Bundle, Field

    assert (DECLARED_INPUT_COUNT, DECLARED_OUTPUT_COUNT, DECLARED_TOTAL_COUNT) == (
        124,
        90,
        214,
    )
    validate_port_map(native_dut)
    bundles = build_bundles(native_dut)
    assert len(list(bundles.all_pins.keys())) == 214
    assert len(list(bundles.inputs.keys())) == 123  # clock is owned by the backend
    assert len(list(bundles.outputs.keys())) == 90

    claims = validate_claim_pairs(claim_pairs())
    owners = list(claims.values())
    assert owners.count("clock_backend") == 1
    assert owners.count("driver") == 123
    assert owners.count("monitor") == 90

    # A duplicate claim, a missing claim and a wrong owner must all be refused.
    with pytest.raises(BundleContractError):
        validate_claim_pairs(claim_pairs() + (("reset", "driver"),))
    with pytest.raises(BundleContractError):
        validate_claim_pairs(
            tuple((name, owner) for name, owner in claim_pairs() if name != "in_vxrm")
        )
    with pytest.raises(BundleContractError):
        validate_claim_pairs(
            tuple(
                (name, "monitor" if name == "reset" else owner)
                for name, owner in claim_pairs()
            )
        )

    # Missing fields and width mismatches are refused, never zero-filled.
    with pytest.raises(Exception):
        Bundle.bind(native_dut, {"not_a_real_port": Field("not_a_real_port", 1)})
    with pytest.raises(Exception):
        Bundle.bind(native_dut, {"in_vxrm": Field("in_vxrm", 3)})


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_reset_releases_idle_outputs(pipe_vialu__env):
    env = pipe_vialu__env
    snapshot = await env.reset()
    assert snapshot.is_idle()
    env.check_constant_zero()
    summary = await env.finish(observe_cycles=2)
    assert summary["offered"] == 0
    assert summary["accepted"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_receive_timeout_is_not_a_pass(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    assert await env.receive(timeout_cycles=3) is None
    summary = await env.finish(observe_cycles=1)
    assert summary["offered"] == 0
    assert summary["completed"] == 0


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_legal_control_single_uop(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    uop = Uop(robIdx_value=0x5A, uopIdx=2, chanelIdx=1, pdest=0x10, latency=0)
    offer = await env.offer(uop)
    assert offer["accepted"] is True
    snapshot = await env.receive(timeout_cycles=12)
    assert snapshot is not None
    assert snapshot.ex0_identity() == (0, 0x5A, 0, 2)
    summary = await env.finish(observe_cycles=2)
    assert summary["offered"] == 1
    assert summary["accepted"] == 1
    assert summary["completed"] == 1
    assert summary["cancelled"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_finish_detects_unsettled_offer(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    await env.offer(Uop(robIdx_value=0x22, uopIdx=1))
    with pytest.raises(CheckpointError) as caught:
        await env.finish(observe_cycles=1)
    assert caught.value.checkpoint == "C-EXEC-WB"
    assert "outstanding" in caught.value.detail


@pytest.mark.selftest
def test_checker_rejects_wrong_field():
    checker = IssuePipeChecker()
    with pytest.raises(CheckpointError) as caught:
        checker.check_fields(
            {"pdest": 0x10}, {"pdest": 0x11}, checkpoint="C-EXEC-WB", label="pdest"
        )
    assert caught.value.checkpoint == "C-EXEC-WB"


@pytest.mark.selftest
def test_checker_rejects_wrong_identity():
    checker = IssuePipeChecker()
    uop = Uop(robIdx_value=0x5A, uopIdx=2)
    sample = Ex0Sample(
        robIdx_flag=0,
        robIdx_value=0x5B,
        robIdx_isFormer=0,
        uopIdx=2,
        latency=0,
        vpWen=0,
        v0Wen=0,
        pdest=0,
        pdestV0=0,
        src_0=0,
        src_1=0,
        src_2=0,
    )
    with pytest.raises(CheckpointError) as caught:
        checker.check_ex0_identity(uop, sample, checkpoint="C-INGRESS")
    assert caught.value.checkpoint == "C-INGRESS"


@pytest.mark.selftest
@pytest.mark.parametrize(
    "kind",
    ["dropped_response", "duplicate_response", "zero_accept", "accept_without_complete"],
)
def test_ledger_detects_single_error(kind):
    checker = IssuePipeChecker()
    ledger = TransactionLedger()
    uop = Uop(robIdx_value=0x10, uopIdx=0)

    if kind == "zero_accept":
        ledger.record_offer(uop, accepted=False, cancelled=False, expected_accept=True)
    else:
        ledger.record_offer(uop, accepted=True, cancelled=False, expected_accept=True)

    if kind == "duplicate_response":
        assert ledger.record_completion(uop.identity()) == "ok"
        assert ledger.record_completion(uop.identity()) == "duplicate"

    # dropped_response and accept_without_complete both leave the obligation open
    with pytest.raises(CheckpointError) as caught:
        checker.check_ledger(ledger, checkpoint="C-EXEC-WB")
    assert caught.value.checkpoint == "C-EXEC-WB"


@pytest.mark.selftest
def test_uop_rejects_illegal_domain_before_drive():
    """Unknown/missing/over-width/illegal-encoding requests fail admission.

    These are facility admission checks, not DUT functional results.
    """

    # Unknown producer field: refused by the dataclass constructor.
    with pytest.raises(TypeError):
        Uop(not_a_producer_field=1)
    # Missing required identity via the legal factory.
    with pytest.raises(TypeError):
        Uop.legal(uopIdx=0)
    # Over-width producer field.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=0x100)
    # Illegal vsew element-width encoding.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=1, uopIdx=0, vtype_vsew=5)
    # gp/fp/vp mutual exclusion on one source.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=1, uopIdx=0, gpRen_0=1, vpRen_0=1)
    # Latency outside the four pipeline stages.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=1, uopIdx=0, latency=5)

    # A deliberate out-of-domain probe is admitted but stays labelled.
    probe = Uop(robIdx_value=1, uopIdx=0, gpRen_0=1, vpRen_0=1, probe=True)
    assert probe.probe is True

    # A minimal legal request with an explicit identity passes.
    legal = Uop.legal(robIdx_value=0x5A, uopIdx=2)
    assert legal.identity() == (0, 0x5A, 0, 2)
    assert legal.validate_domain() is None


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_offer_result_separates_emission_response_completion(pipe_vialu__env):
    """Offer reports emission/accept, not a completion; receive/finish separate it."""

    env = pipe_vialu__env
    await env.reset()
    result = await env.offer(Uop.legal(robIdx_value=0x31, uopIdx=1, latency=0))
    assert result.presented is True
    assert result.accepted is True
    assert result.cancelled is False
    assert result.is0_fail == 0
    assert env.counts["completed"] == 0

    snapshot = await env.receive(timeout_cycles=12)
    assert snapshot is not None
    assert snapshot.ex0_valid == 1

    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_offer_refuses_out_of_domain_without_driving(pipe_vialu__env):
    """An out-of-domain request is refused before any pin write."""

    env = pipe_vialu__env
    await env.reset()
    # Construction itself refuses the illegal mutual-exclusion combination.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=1, uopIdx=0, gpRen_0=1, vpRen_0=1)
    # A non-Uop object is also refused at the offer entry.
    with pytest.raises(StimulusDomainError):
        await env.offer({"robIdx_value": 1, "uopIdx": 0})
    summary = await env.finish(observe_cycles=1)
    assert summary["offered"] == 0
