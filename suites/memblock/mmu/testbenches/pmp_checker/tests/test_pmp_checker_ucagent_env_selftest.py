"""Environment self-checks for the PMPChecker combinational test environment.

These tests verify port widths, sampling, independent comparison and the
driver/coverage plumbing with hand-computed answers and single-field negative
controls.  They are marked selftest/envcheck and do not count as DUT
functional coverage.
"""

from dataclasses import replace

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.mmu.testbenches.pmp_checker.checker import check_response, response_tuple
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import PMAEntry, PMPEntry, Request, build_config
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.bundle import input_widths
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.coverage_adapter import (
    _mask_labels,
    _pmp_labels,
    _priority_labels,
    _range_labels,
    _window_position,
)
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.driver import DriverError, PMPDriver


def _simple_config():
    """PMP[0] range [0, 0x1000) r=1,w=0,x=1; PMA[0] range [0, 0x2000) r=1,w=1,x=0,c=1,atomic=1."""
    return build_config(
        mode=0,
        debug=0,
        pmp_overrides={0: PMPEntry(cfg_a=1, addr=1 << 10, cfg_r=1, cfg_x=1)},
        pma_overrides={
            0: PMAEntry(
                cfg_a=1,
                addr=2 << 10,
                cfg_r=1,
                cfg_w=1,
                cfg_c=1,
                cfg_atomic=1,
            )
        },
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_port_widths_match_spec(uca_pmp_checker_env):
    """Specification widths are reachable through the same binding path."""
    env = uca_pmp_checker_env
    expected_in, expected_out = env.spec_widths()
    actual_in, actual_out = env.port_widths()
    assert actual_in == expected_in, {
        name: (actual_in[name], expected_in[name])
        for name in expected_in
        if actual_in[name] != expected_in[name]
    }
    assert actual_out == expected_out, {
        name: (actual_out[name], expected_out[name])
        for name in expected_out
        if actual_out[name] != expected_out[name]
    }
    env.bind_spec_widths()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_and_single_bit_negative(uca_pmp_checker_env, ut_check):
    """A hand-computed legal group passes; flipping one observed bit fails."""
    env = uca_pmp_checker_env
    config = _simple_config()
    request = Request(addr=0x0F00, cmd=0)
    evaluation = await env.evaluate(request, config, sample_coverage=False)
    # Hand-computed from P-MATCH/P-RESP:
    # PMP hit [0,0x1000) r=1,w=0,x=1 -> R_pmp=1,W_pmp=0,X_pmp=1
    # PMA hit [0,0x2000) r=1,w=1,x=0,c=1,t=1 -> R=1,W=0,X=0,C=1,T=1
    # cmd0: ld=~R=0, st=0, instr=0, mmio=~C=0, atomic=T=1
    assert evaluation.actual.as_tuple() == (0, 0, 0, 0, 1)
    assert evaluation.expected == {
        "ld": 0,
        "st": 0,
        "instr": 0,
        "mmio": 0,
        "atomic": 1,
    }
    evaluation.check(ut_check, "M-PMP-BYPASS")

    # Negative control: copy the compliant snapshot and flip exactly one field.
    wrong = replace(evaluation.actual, atomic=0)
    with pytest.raises(ScoreboardMismatch, match="M-PMP-BYPASS"):
        check_response(
            ut_check,
            "M-PMP-BYPASS",
            mode=config.mode,
            debug=config.debug,
            pmp=config.pmp,
            pma=config.pma,
            addr=request.addr,
            cmd=request.cmd,
            actual=wrong,
        )

    # Second control: keep actual, pass a one-bit-wrong expected directly.
    with pytest.raises(ScoreboardMismatch, match="M-PMP-BYPASS"):
        ut_check(
            "M-PMP-BYPASS",
            expected=(0, 0, 0, 1, 1),
            actual=response_tuple(evaluation.actual),
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_window_gate_hand_answers(uca_pmp_checker_env):
    """Window gating and outside-window recovery match hand-computed values."""
    env = uca_pmp_checker_env
    config = build_config(
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_a=2,
                addr=0,
                mask=0xFFFFFFFFFFFF,
                cfg_r=1,
                cfg_w=1,
                cfg_x=1,
            )
        },
        pma_overrides={
            0: PMAEntry(
                cfg_a=2,
                addr=0,
                mask=0xFFFFFFFFFFFF,
                cfg_c=1,
                cfg_atomic=1,
                cfg_r=1,
                cfg_w=1,
                cfg_x=1,
            )
        },
    )
    # In window debug=0 -> both tables empty; H=0 -> PMP default R/W/X=0,
    # PMA all 0 -> mmio=1, atomic=0, cmd0 ld=1.
    ev_in = await env.evaluate(
        Request(addr=0x38020000, cmd=0), config, sample_coverage=False
    )
    assert ev_in.actual.as_tuple() == (1, 0, 0, 1, 0)
    # Outside window debug=0 -> configured hit: C=1,T=1,R=W=X=1.
    ev_out = await env.evaluate(
        Request(addr=0x3801FFFF, cmd=0), config, sample_coverage=False
    )
    assert ev_out.actual.as_tuple() == (0, 0, 0, 0, 1)
    assert _window_position(0x38020000) == "in_low"
    assert _window_position(0x38020FFF) == "in_high"
    assert _window_position(0x3801FFFF) == "below"
    assert _window_position(0x38021000) == "above"


@pytest.mark.selftest
@pytest.mark.envcheck
def test_driver_boundary_controls():
    """Duplicate claim, incomplete drive and out-of-range values fail early."""
    widths = input_widths()

    class _Pin:
        def __init__(self):
            self.immediate = False

        def AsImmWrite(self):
            self.immediate = True

    class _Bundle:
        def __init__(self):
            self.pins = {name: _Pin() for name in widths}
            self.driven = None

        def values(self):
            return list(self.pins.values())

        def drive(self, values):
            self.driven = dict(values)

    bundle = _Bundle()
    driver = PMPDriver(bundle)
    driver.claim("env")
    assert all(pin.immediate for pin in bundle.pins.values())
    with pytest.raises(DriverError):
        driver.claim("second")
    complete = {name: 0 for name in widths}
    driver.drive(complete)
    assert bundle.driven == complete
    incomplete = dict(complete)
    incomplete.pop("req_addr")
    with pytest.raises(DriverError):
        driver.drive(incomplete)
    out_of_range = dict(complete)
    out_of_range["req_cmd"] = 8
    with pytest.raises(DriverError):
        driver.drive(out_of_range)
    with pytest.raises(DriverError):
        driver.release("other")
    driver.release("env")
    with pytest.raises(DriverError):
        driver.drive(complete)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_classifier_labels_and_local_group():
    """Classifier labels are correct and an isolated covergroup records hits."""
    config = _simple_config()
    from suites.memblock.mmu.testbenches.pmp_checker.model import compute_state

    state = compute_state(
        config.mode,
        config.debug,
        config.pmp,
        config.pma,
        0x0F00,
        0,
    )
    assert "first_item_zero_lower" in _range_labels(0x0F00, config.pmp)
    assert "first_item_zero_lower" in _range_labels(0x0F00, config.pma)
    assert "pmp_miss" not in _pmp_labels(config, state)
    assert "no_hit_default" not in _priority_labels(config, state)
    assert _mask_labels(0x0F00, config.pmp) == set()

    seen = CoverGroupDef(
        "envcheck_window",
        (
            CoverPointDef(
                "pos",
                {
                    "below": Bin.values("below"),
                    "in_low": Bin.values("in_low"),
                    "in_high": Bin.values("in_high"),
                    "above": Bin.values("above"),
                },
            ),
        ),
    ).instantiate("envcheck.window", capture=False)
    for addr in (0x3801FFFF, 0x38020000, 0x38020FFF, 0x38021000):
        seen.sample({"pos": _window_position(addr)})
    report = seen.report()
    assert report, "auxiliary covergroup report must not be empty"
    assert not seen.uncovered(), "all four isolated window bins must be hit"
    assert seen.coverage == pytest.approx(100.0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_and_lifecycle():
    """Unknown/missing fields and illegal ranges fail; lifecycle order is enforced."""
    from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import (
        MINIMAL_CONFIG,
        MINIMAL_EXPECTED,
        MINIMAL_REQUEST,
        EnvironmentConfig,
        Transaction,
        TransactionStateError,
        minimal_transaction,
    )
    from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.transactions import (
        PMA_ENTRY_FIELDS,
        PMP_ENTRY_FIELDS,
        PMAEntry,
        PMPEntry,
        Response,
    )

    request, config = minimal_transaction()
    assert request == MINIMAL_REQUEST
    assert config == MINIMAL_CONFIG
    assert (request.addr, request.cmd) == (0, 0)
    assert MINIMAL_EXPECTED.as_tuple() == (1, 0, 0, 1, 0)
    assert MINIMAL_EXPECTED.widths == (1, 1, 1, 1, 1)

    with pytest.raises(ValueError):
        Request.from_mapping({"addr": 0})
    with pytest.raises(ValueError):
        Request.from_mapping({"addr": 0, "cmd": 0, "extra": 1})
    with pytest.raises(ValueError):
        Request.from_mapping({"addr": 1 << 48, "cmd": 0})
    with pytest.raises(ValueError):
        Request.from_mapping({"addr": 0, "cmd": 8})
    with pytest.raises(ValueError):
        PMPEntry.from_mapping({"cfg_l": 0})
    pmp_fields = {name: 0 for name in PMP_ENTRY_FIELDS}
    with pytest.raises(ValueError):
        PMPEntry.from_mapping({**pmp_fields, "unknown": 0})
    pma_fields = {name: 0 for name in PMA_ENTRY_FIELDS}
    with pytest.raises(ValueError):
        PMAEntry.from_mapping({**pma_fields, "unknown": 0})
    with pytest.raises(ValueError):
        EnvironmentConfig.from_mapping({"mode": 0, "debug": 0, "pmp": (), "pma": ()})
    with pytest.raises(ValueError):
        EnvironmentConfig.from_mapping(
            {
                "mode": 0,
                "debug": 0,
                "pmp": [PMPEntry() for _ in range(32)],
                "pma": [PMAEntry() for _ in range(32)],
                "extra": 1,
            }
        )
    with pytest.raises(TypeError):
        Request.from_mapping([0, 0])

    tx = Transaction(request=request, config=config)
    assert tx.issued and not tx.accepted and not tx.responded and not tx.finished
    with pytest.raises(TransactionStateError):
        tx.mark_responded(Response(0, 0, 0, 0, 0))
    tx.mark_accepted()
    assert tx.accepted and tx.awaiting_response
    with pytest.raises(TransactionStateError):
        tx.mark_finished()
    tx.mark_responded(Response(1, 0, 0, 1, 0, widths=(1, 1, 1, 1, 1)))
    with pytest.raises(TransactionStateError):
        tx.mark_responded(Response(1, 0, 0, 1, 0))
    tx.mark_finished()
    assert tx.finished and not tx.outstanding
    assert tx.response.sampled_widths == (1, 1, 1, 1, 1)
