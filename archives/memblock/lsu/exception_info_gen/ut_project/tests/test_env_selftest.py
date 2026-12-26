"""Environment self-checks: known-good/known-bad samples and sampling path.

These tests validate the verification harness itself (comparison chain, width
reporting, coverage sampling entry and lifecycle).  They do not count as DUT
functional coverage and do not modify RTL.
"""

from __future__ import annotations

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from ut_project.checker import ExceptionInfoGenChecker
from ut_project.transactions import (
    Csr,
    CycleInput,
    ExpectedOutput,
    OutputSnapshot,
    Redirect,
    Request,
    RobPtr,
)

# Auxiliary self-check coverage group: capture=False so it never mixes into
# formal DUT functional coverage.
AUX_ENVCHECK_COVERAGE = CoverGroupDef(
    "env_selftest_aux",
    (
        CoverPointDef(
            "sample",
            {
                "known_good": Bin.values("known_good"),
                "known_bad": Bin.values("known_bad"),
            },
            description="[SELFTEST] auxiliary envcheck coverage sampling control",
        ),
    ),
)


def _controlled_actual(vaddr: int, gpaddr: int, pte: int, widths=None) -> OutputSnapshot:
    return OutputSnapshot(
        vaddr=vaddr,
        gpaddr=gpaddr,
        isForVSnonLeafPTE=pte,
        widths=dict(widths or {"vaddr": 64, "gpaddr": 64, "isForVSnonLeafPTE": 1}),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_known_good_and_single_field_errors():
    """Known-good sample passes; each single-field deviation fails at that field."""
    checker = ExceptionInfoGenChecker(ut_check=None)
    expected = ExpectedOutput(
        vaddr=0x1122334455667788,
        gpaddr=0x8877665544332211,
        isForVSnonLeafPTE=1,
    )
    good = _controlled_actual(0x1122334455667788, 0x8877665544332211, 1)
    checker.check_output(expected, good, context={"selftest": "positive"})

    # Derive each negative from the positive observation by changing one field.
    cases = (
        ("vaddr", _controlled_actual(expected.vaddr ^ 1, expected.gpaddr, expected.isForVSnonLeafPTE)),
        ("gpaddr", _controlled_actual(expected.vaddr, expected.gpaddr ^ 1, expected.isForVSnonLeafPTE)),
        ("isForVSnonLeafPTE", _controlled_actual(expected.vaddr, expected.gpaddr, 0)),
    )
    for field, bad_actual in cases:
        with pytest.raises(ScoreboardMismatch) as exc:
            checker.check_output(expected, bad_actual, context={"selftest": field})
        assert field in str(exc.value), f"first error did not name {field}: {exc.value}"


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_width_crop_and_restored_bit_control():
    """Controlled width snapshots: compliant width passes, crop/restored-bit error fails."""
    checker = ExceptionInfoGenChecker(ut_check=None)
    spec = {"vaddr": 64, "gpaddr": 64, "isForVSnonLeafPTE": 1}
    checker.check_widths(spec, spec, context={"selftest": "width-compliant"})

    with pytest.raises(ScoreboardMismatch) as exc:
        checker.check_widths(
            {"vaddr": 48, "gpaddr": 64, "isForVSnonLeafPTE": 1},
            spec,
            context={"selftest": "width-cropped"},
        )
    assert "vaddr" in str(exc.value)

    # Restored spec-width snapshot passes the same width path.
    checker.check_widths(spec, spec, context={"selftest": "width-restored"})

    # Flip only the restored high bit while low bits stay equal: the same
    # functional comparison path must report the vaddr field mismatch.
    low = 0x0000_0000_0000_1234
    expected = ExpectedOutput(vaddr=(1 << 63) | low, gpaddr=0, isForVSnonLeafPTE=0)
    actual = _controlled_actual(low, 0, 0)
    with pytest.raises(ScoreboardMismatch) as exc:
        checker.check_output(expected, actual, context={"selftest": "restored-bit-error"})
    assert "vaddr" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_known_good_and_bad(env):
    """Real DUT env: known-good direct-pass transaction and single-field negatives."""
    await env.reset()
    csr = Csr()
    request = Request(
        port=0,
        robIdx=RobPtr(flag=0, value=10, isFormer=0),
        exceptionVec=1 << 3,
        vaddr=0x1122334455667788,
        vaNeedExt=0,
        isHyper=0,
        gpaddr=0x8877665544332211,
        isForVSnonLeafPTE=1,
    )
    # Cycle 1: input sampled into s1. Cycle 2/3: fixed 3-stage pipeline fills.
    await env.drive_cycle(CycleInput(requests=(request,), csr=csr))
    await env.idle(1)
    out_at_t3 = await env.idle(1)

    expected_tuple = (0x1122334455667788, 0x8877665544332211, 1)
    assert out_at_t3.as_tuple() == expected_tuple
    model_expected = env.expected_output(csr)
    assert model_expected is not None
    assert model_expected.as_tuple() == expected_tuple

    # Hold cycle keeps the current exception and compares against the same model.
    out_hold = await env.idle(1)
    assert out_hold.as_tuple() == expected_tuple

    # Contract-allowed CSR variation with vaNeedExt=0 leaves the output unchanged.
    varied = await env.apply_csr(Csr(satp_mode=9, vsatp_mode=8, hgatp_mode=9, priv_virt=1, priv_dmode=1))
    assert varied.as_tuple() == expected_tuple

    # Derive each negative observation from the positive snapshot by changing one field.
    negatives = (
        ("vaddr", OutputSnapshot(expected_tuple[0] ^ 1, expected_tuple[1], expected_tuple[2], widths=out_hold.widths)),
        ("gpaddr", OutputSnapshot(expected_tuple[0], expected_tuple[1] ^ 1, expected_tuple[2], widths=out_hold.widths)),
        ("isForVSnonLeafPTE", OutputSnapshot(expected_tuple[0], expected_tuple[1], 0, widths=out_hold.widths)),
    )
    for field, bad_actual in negatives:
        with pytest.raises(ScoreboardMismatch) as exc:
            env.checker.check_output(model_expected, bad_actual, context={"selftest": field})
        assert field in str(exc.value)

    # Width check against the real binding/spec passes and reports no mismatch.
    assert env.check_widths() == {}

    # finish does not advance the clock, reset, or fabricate responses.
    cycles_before = env.model.cycle_count
    status = await env.finish(timeout_cycles=1, observe_cycles=0)
    assert status["outstanding"] == 0
    assert status["compared"] >= 1
    assert env.model.cycle_count == cycles_before
    with pytest.raises(ValueError):
        await env.finish(timeout_cycles=1, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_combinational_csr_known_answer(env):
    """Real DUT env: CSR combinational path and known address-extension answers."""
    await env.reset()
    # vaddr has bit38=1 and low payload; vaNeedExt=1 forces extension path.
    vaddr = (1 << 38) | 0x1234
    request = Request(
        port=1,
        robIdx=RobPtr(flag=0, value=20, isFormer=0),
        exceptionVec=1 << 5,
        vaddr=vaddr,
        vaNeedExt=1,
        isHyper=0,
        gpaddr=0x00000000000000A5,
        isForVSnonLeafPTE=0,
    )
    base_csr = Csr(satp_mode=8, vsatp_mode=0, hgatp_mode=0, priv_virt=0, priv_dmode=0)
    await env.drive_cycle(CycleInput(requests=(request,), csr=base_csr))
    await env.idle(1)
    out_t3 = await env.idle(1)

    # Independent hand-calculated Sv39 sign extension of bit38=1.
    sv39_expected = 0xFFFFFFC000001234
    assert out_t3.vaddr == sv39_expected
    assert out_t3.gpaddr == 0xA5
    assert out_t3.isForVSnonLeafPTE == 0

    # Change CSR combinationally without a clock edge: Sv48 sign-extends bit47=0.
    out_sv48 = await env.apply_csr(
        Csr(satp_mode=9, vsatp_mode=0, hgatp_mode=0, priv_virt=0, priv_dmode=0)
    )
    assert out_sv48.vaddr == 0x0000004000001234
    assert out_sv48.gpaddr == 0xA5
    assert out_sv48.isForVSnonLeafPTE == 0

    # Virtual path vsatp=8 selects Sv39 sign extension even with priv_virt=1.
    out_virt = await env.apply_csr(
        Csr(satp_mode=0, vsatp_mode=8, hgatp_mode=0, priv_virt=1, priv_dmode=0)
    )
    assert out_virt.vaddr == sv39_expected
    assert out_virt.gpaddr == 0xA5
    assert out_virt.isForVSnonLeafPTE == 0

    # One-field negative observation derived from out_virt still fails at vaddr.
    bad_virt = OutputSnapshot(
        sv39_expected ^ (1 << 63), 0xA5, 0, widths=out_virt.widths, tick=out_virt.tick
    )
    expected_virt = env.expected_output(
        Csr(satp_mode=0, vsatp_mode=8, hgatp_mode=0, priv_virt=1, priv_dmode=0)
    )
    assert expected_virt is not None
    with pytest.raises(ScoreboardMismatch) as exc:
        env.checker.check_output(
            expected_virt,
            bad_virt,
            context={"selftest": "combinational-vaddr-error"},
        )
    assert "vaddr" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_sampling_entry(env):
    """Auxiliary capture=False group counts locally; formal entry rejects missing fields."""
    assert len(env.coverage.groups) == 10
    aux = AUX_ENVCHECK_COVERAGE.instantiate("env.selftest", capture=False)
    aux.sample({"sample": "known_good"})
    report = aux.report()
    counts = report["points"][0]["counts"]
    assert counts["known_good"] == 1
    assert counts["known_bad"] == 0
    with pytest.raises(ValueError):
        env.sample_coverage("FG-IN_EI-IN-ADMIT", {"req_port": "req_0"})
