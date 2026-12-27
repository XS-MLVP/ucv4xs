"""Paired environment self-checks for the real Picker DUT.

These tests verify the verification environment itself: strict port binding,
same-edge sampling, handshake/accounting, bounded finish, and comparator
negative controls.  They are marked ``selftest`` and ``envcheck`` and do not
count as DUT functional-scenario credit.
"""

from __future__ import annotations

from copy import deepcopy
from types import MappingProxyType

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.cache.l2.testbenches.v_best_offset_prefetch.env import (
    INPUT_WIDTHS,
    OUTPUT_WIDTHS,
    OutputDelivery,
    PortBindingError,
    PortSnapshot,
    TlbResponse,
    TrainingRequest,
    TransactionPhase,
    idle_inputs,
)


def _payload(tag: int, set_index: int) -> dict[str, int]:
    return {
        "io_req_bits_tag": tag,
        "io_req_bits_set": set_index,
        "io_req_bits_vaddr": 0x123456789AB,
        "io_req_bits_needT": 1,
        "io_req_bits_source": 0x5A,
        "io_req_bits_cdpPfDepth": 0,
    }


def _delivery(v_best_offset_prefetch_env, cycle: int, payload: dict[str, int]) -> OutputDelivery:
    return OutputDelivery(
        epoch=v_best_offset_prefetch_env.epoch,
        cycle=cycle,
        payload=MappingProxyType(payload),
        snapshot=v_best_offset_prefetch_env.last_snapshot,
    )


class _UnknownLogic:
    width = 1

    def as_int(self) -> int:
        raise ValueError("injected X/Z value")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_rejects_unknown_or_missing_fields_before_drive(v_best_offset_prefetch_env):
    """Strict transaction boundaries reject malformed payloads without edges."""

    writes_before = v_best_offset_prefetch_env.driver.write_count
    cycle_before = v_best_offset_prefetch_env.cycle

    training_fields = {
        "tag": 0x13579BDF,
        "set_index": 0x155,
        "need_t": 1,
        "source": 0xA5,
        "vaddr": 0x123456789AB,
    }
    request = TrainingRequest.from_mapping(training_fields)
    assert request.as_inputs() == {
        "io_train_bits_tag": training_fields["tag"],
        "io_train_bits_set": training_fields["set_index"],
        "io_train_bits_needT": training_fields["need_t"],
        "io_train_bits_source": training_fields["source"],
        "io_train_bits_vaddr": training_fields["vaddr"],
    }
    with pytest.raises(PortBindingError, match="unknown training request"):
        await v_best_offset_prefetch_env.offer_training(
            {**training_fields, "unexpected": 0},
            timeout_cycles=1,
        )
    with pytest.raises(PortBindingError, match="missing training request"):
        await v_best_offset_prefetch_env.offer_training(
            {key: value for key, value in training_fields.items() if key != "vaddr"},
            timeout_cycles=1,
        )
    with pytest.raises(PortBindingError, match="does not fit"):
        TrainingRequest(**{**training_fields, "tag": 1 << 32})

    tlb_fields = {
        "paddr": 0x123456780000,
        "pbmt": 0,
        "miss": 0,
        "gpf_ld": 0,
        "pf_ld": 0,
        "af_ld": 0,
        "pmp_ld": 0,
        "pmp_mmio": 0,
    }
    response = TlbResponse.from_mapping(tlb_fields)
    assert response.as_inputs() == {
        "io_tlb_req_resp_valid": 1,
        "io_tlb_req_resp_bits_paddr_0": tlb_fields["paddr"],
        "io_tlb_req_resp_bits_pbmt": tlb_fields["pbmt"],
        "io_tlb_req_resp_bits_miss": tlb_fields["miss"],
        "io_tlb_req_resp_bits_excp_0_gpf_ld": tlb_fields["gpf_ld"],
        "io_tlb_req_resp_bits_excp_0_pf_ld": tlb_fields["pf_ld"],
        "io_tlb_req_resp_bits_excp_0_af_ld": tlb_fields["af_ld"],
        "io_tlb_req_pmp_resp_ld": tlb_fields["pmp_ld"],
        "io_tlb_req_pmp_resp_mmio": tlb_fields["pmp_mmio"],
    }
    with pytest.raises(PortBindingError, match="unknown TLB response"):
        await v_best_offset_prefetch_env.send_tlb_response({**tlb_fields, "unexpected": 0})
    with pytest.raises(PortBindingError, match="missing TLB response"):
        await v_best_offset_prefetch_env.send_tlb_response(
            {key: value for key, value in tlb_fields.items() if key != "pbmt"}
        )
    with pytest.raises(PortBindingError, match="provide either"):
        await v_best_offset_prefetch_env.send_tlb_response(response, paddr=0)
    with pytest.raises(PortBindingError, match="unknown TLB response"):
        await v_best_offset_prefetch_env.send_tlb_response(not_a_field=0)
    with pytest.raises(PortBindingError, match="missing TLB response"):
        await v_best_offset_prefetch_env.send_tlb_response(paddr=0)

    assert v_best_offset_prefetch_env.driver.write_count == writes_before
    assert v_best_offset_prefetch_env.cycle == cycle_before


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_dut_binding_reset_and_bounded_finish(v_best_offset_prefetch_env):
    """Sample the real DUT, verify every width, reset, and finish without debt clearing."""

    actual_inputs, actual_outputs = v_best_offset_prefetch_env.ports.widths()
    Scoreboard("env.port_widths.input").check(
        expected=dict(INPUT_WIDTHS),
        actual=actual_inputs,
    )
    Scoreboard("env.port_widths.output").check(
        expected=dict(OUTPUT_WIDTHS),
        actual=actual_outputs,
    )

    with pytest.raises(ScoreboardMismatch, match="env.port_widths.output"):
        wrong = dict(actual_outputs)
        wrong["io_req_bits_vaddr"] = 43
        Scoreboard("env.port_widths.output").check(
            expected=dict(OUTPUT_WIDTHS),
            actual=wrong,
        )

    snapshot = await v_best_offset_prefetch_env.reset(hold_cycles=1, scan_cycles=0)
    Scoreboard("env.reset.quiet").check(
        expected={
            "io_tlb_req_req_valid": 0,
            "io_req_valid": 0,
        },
        actual={
            "io_tlb_req_req_valid": v_best_offset_prefetch_env.decode_output(
                snapshot, "io_tlb_req_req_valid"
            ),
            "io_req_valid": v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid"),
        },
    )

    cycle_before_finish = v_best_offset_prefetch_env.cycle
    summary = await v_best_offset_prefetch_env.finish(
        observe_cycles=1,
        expect_output_quiet=True,
    )
    assert summary.reset_count == 1
    assert summary.trainings_accepted == 0
    assert summary.tlb_requests_seen == 0
    assert summary.outputs_delivered == 0
    assert summary.cycles == cycle_before_finish + 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_dut_training_handshake_and_input_guards(v_best_offset_prefetch_env):
    """Drive one legal training transaction and reject invalid input ownership."""

    await v_best_offset_prefetch_env.reset(hold_cycles=1, scan_cycles=0)

    with pytest.raises(PortBindingError, match="clock"):
        v_best_offset_prefetch_env.ports.drive({"clock": 1})
    with pytest.raises(PortBindingError, match="unknown input"):
        v_best_offset_prefetch_env.ports.drive({"not_a_dut_port": 0})
    with pytest.raises(PortBindingError, match="missing"):
        v_best_offset_prefetch_env.ports.drive_all({})
    with pytest.raises(PortBindingError, match="does not fit"):
        await v_best_offset_prefetch_env.step(1, io_train_bits_tag=1 << 32)

    request = TrainingRequest(
        tag=0x13579BDF,
        set_index=0x155,
        need_t=1,
        source=0xA5,
        vaddr=0x123456789AB,
    )
    offers_before = len(v_best_offset_prefetch_env.session_training_offers())
    acceptances_before = len(v_best_offset_prefetch_env.session_trainings())
    accepted = await v_best_offset_prefetch_env.offer_training(request, timeout_cycles=8)
    offers = v_best_offset_prefetch_env.session_training_offers()
    acceptances = v_best_offset_prefetch_env.session_trainings()
    assert len(offers) == offers_before + 1
    assert len(acceptances) == acceptances_before + 1
    offer = offers[-1]
    assert offer.request == accepted.request == request
    assert offer.phase is TransactionPhase.TRAINING_OFFERED
    assert accepted.phase is TransactionPhase.TRAINING_ACCEPTED
    assert offer.phase is not accepted.phase
    assert offer.cycle <= accepted.cycle
    assert accepted.epoch == v_best_offset_prefetch_env.epoch
    assert v_best_offset_prefetch_env.decode_output(accepted.snapshot, "io_train_ready") == 1

    summary = await v_best_offset_prefetch_env.finish(observe_cycles=0)
    assert summary.phase is TransactionPhase.RUN_ENDED
    assert summary.trainings_offered == 1
    assert summary.trainings_accepted == 1
    assert summary.outputs_delivered == 0
    assert summary.reset_count == 1
    assert v_best_offset_prefetch_env.session_training_offers() == offers
    assert v_best_offset_prefetch_env.session_trainings() == acceptances == [accepted]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_output_sequence_comparison_positive_and_single_fault_controls(v_best_offset_prefetch_env):
    """Accept a compliant sequence and reject field, order, and missing-item faults."""

    await v_best_offset_prefetch_env.reset(hold_cycles=1, scan_cycles=0)
    expected = [_payload(0x10203040, 0x155), _payload(0x50607080, 0x2AA)]
    good = [
        _delivery(v_best_offset_prefetch_env, v_best_offset_prefetch_env.cycle + 1, expected[0]),
        _delivery(v_best_offset_prefetch_env, v_best_offset_prefetch_env.cycle + 2, expected[1]),
    ]
    assert all(
        item.phase is TransactionPhase.OUTPUT_DELIVERED for item in good
    )
    assert TransactionPhase.OUTPUT_DELIVERED is not TransactionPhase.RUN_ENDED

    v_best_offset_prefetch_env.check_output_sequence("M-REQ-OUTPUT-FAIRNESS", expected, good)

    wrong_field = deepcopy(expected)
    wrong_field[1]["io_req_bits_source"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-REQ-OUTPUT-FAIRNESS"):
        v_best_offset_prefetch_env.check_output_sequence(
            "M-REQ-OUTPUT-FAIRNESS",
            expected,
            [
                _delivery(v_best_offset_prefetch_env, v_best_offset_prefetch_env.cycle + 1, wrong_field[0]),
                _delivery(v_best_offset_prefetch_env, v_best_offset_prefetch_env.cycle + 2, wrong_field[1]),
            ],
        )

    with pytest.raises(ScoreboardMismatch, match="M-REQ-OUTPUT-FAIRNESS"):
        v_best_offset_prefetch_env.check_output_sequence(
            "M-REQ-OUTPUT-FAIRNESS",
            expected,
            [good[1], good[0]],
        )

    with pytest.raises(ScoreboardMismatch, match="M-REQ-OUTPUT-FAIRNESS"):
        v_best_offset_prefetch_env.check_output_sequence(
            "M-REQ-OUTPUT-FAIRNESS",
            expected,
            [good[0]],
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_unknown_output_is_rejected_not_zero_filled(v_best_offset_prefetch_env):
    """X/Z decoding must fail explicitly through the environment decode path."""

    snapshot = PortSnapshot(
        MappingProxyType({"io_req_valid": _UnknownLogic()})
    )
    with pytest.raises(PortBindingError, match="unknown"):
        v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_managed_driver_monitor_lifecycle(v_best_offset_prefetch_env):
    """Registered components own edge work and reject reuse after shutdown."""

    assert v_best_offset_prefetch_env.monitor.started
    assert not v_best_offset_prefetch_env.driver.closed
    assert not v_best_offset_prefetch_env.monitor.closed
    writes_before = v_best_offset_prefetch_env.driver.write_count
    samples_before = v_best_offset_prefetch_env.monitor.sample_count

    await v_best_offset_prefetch_env.reset(hold_cycles=1, scan_cycles=0)
    assert v_best_offset_prefetch_env.driver.write_count == writes_before + 2
    assert v_best_offset_prefetch_env.monitor.sample_count == samples_before + 2

    await v_best_offset_prefetch_env.finish(observe_cycles=0)
    assert v_best_offset_prefetch_env.driver.write_count == writes_before + 3
    assert v_best_offset_prefetch_env.monitor.sample_count == samples_before + 3

    v_best_offset_prefetch_env.driver.close()
    v_best_offset_prefetch_env.driver.close()
    assert v_best_offset_prefetch_env.driver.closed
    with pytest.raises(RuntimeError, match="driver is closed"):
        v_best_offset_prefetch_env.driver.drive_now(idle_inputs())

    await v_best_offset_prefetch_env.monitor.aclose()
    await v_best_offset_prefetch_env.monitor.aclose()
    assert v_best_offset_prefetch_env.monitor.closed
    with pytest.raises(RuntimeError, match="monitor is closed"):
        await v_best_offset_prefetch_env.monitor.next_rising()
