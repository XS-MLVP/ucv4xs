"""Paired positive/negative self-checks that evaluate the ResponseUnit environment.

Each pair shares the same inputs, independent expected answer and comparison
path.  The compliant sample must pass first; a derived counterexample that
changes exactly one constrained observation (timing, ownership, a restored top
bit or a valid field) must fail at the target comparison point while the
self-check itself passes.  Nothing here is DUT functional coverage credit.
"""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.cache.llc.testbenches.response_unit.env import (
    AllocS4,
    Bypass0,
    CycleInputs,
    OutputSnapshot,
    ReadyLevels,
    RespInfoOut,
    RespInfoSnapshot,
    ResponseUnitEnv,
    Task,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)


_EVAL_COVERAGE = CoverGroupDef(
    "env_eval_probe",
    (
        CoverPointDef(
            "expected_domain",
            {"valid": Bin.values("valid"), "invalid": Bin.values("invalid")},
            description="[CK-TXDAT-QUALIFY] selftest-only expected response class",
        ),
        CoverPointDef(
            "observed_domain",
            {"valid": Bin.values("valid"), "invalid": Bin.values("invalid")},
            description="[CK-TXDAT-QUALIFY] selftest-only observed response class",
        ),
        CoverPointDef(
            "comparison",
            {"pass": Bin.values("pass"), "fail": Bin.values("fail")},
            description="[CK-TXDAT-FIELDS] selftest-only comparison outcome",
        ),
    ),
)


def _read_task(txn: int = 0x33, *, set_: int = 0x123, tag: int = 0x456) -> Task:
    return Task(
        set=set_,
        bank=1,
        tag=tag,
        off=0x12,
        size=3,
        bufID=0xA,
        reqID=txn,
        tgtID=0x111,
        srcID=0x222,
        txnID=txn,
        homeNID=0x333,
        dbID=0x444,
        fwdNID=0x555,
        fwdTxnID=0x666,
        chiOpcode=0x07,
    )


def _expected_after_bypass(txn: int = 0x33, data: int = 0xD00D) -> OutputSnapshot:
    """Spec-derived expectation for one s4 read allocation plus bypass0 data."""
    loaded = RespInfoOut(
        valid=1,
        set=0x123,
        tag=0x456,
        opcode=0x07,
        reqID=0x33,
        w_snpRsp=1,
        w_compdata=1,
        w_compack=0,
        is_miss=0,
    )
    slots = (loaded,) + tuple(RespInfoOut() for _ in range(15))
    return OutputSnapshot(
        cycle=0,
        txrsp=TxrspOut(),
        txdat=TxdatOut(
            valid=1,
            tgtID=0x111,
            srcID=0x222,
            txnID=txn,
            homeNID=0x333,
            dbID=0x444,
            resp=0,
            fwdState=0,
            data_0=data,
            data_1=0,
        ),
        urgentRead=UrgentOut(),
        respinfo=RespInfoSnapshot(slots=slots, slot_widths=tuple({} for _ in range(16))),
        widths={},
    )


def _expected_two_slots() -> OutputSnapshot:
    """Spec-derived expectation for two consecutive s4 allocations."""
    slot0 = RespInfoOut(
        valid=1, set=0x1, tag=0x11, opcode=0x07, reqID=0x21,
        w_snpRsp=0, w_compdata=0, w_compack=0, is_miss=0,
    )
    slot1 = RespInfoOut(
        valid=1, set=0x2, tag=0x22, opcode=0x07, reqID=0x22,
        w_snpRsp=0, w_compdata=0, w_compack=0, is_miss=0,
    )
    slots = (slot0, slot1) + tuple(RespInfoOut() for _ in range(14))
    return OutputSnapshot(
        cycle=0,
        txrsp=TxrspOut(),
        txdat=TxdatOut(),
        urgentRead=UrgentOut(),
        respinfo=RespInfoSnapshot(slots=slots, slot_widths=tuple({} for _ in range(16))),
        widths={},
    )


class _WidthOverrideXcfg:
    def __init__(self, real, pin, width):
        self._real = real
        self._pin = pin
        self._width = width

    def GetSignalNames(self):
        return self._real.GetSignalNames()

    def At(self, name):
        cfg = self._real.At(name)
        if cfg is not None and name.endswith("." + self._pin):
            return SimpleNamespace(rtl_width=self._width)
        return cfg


class _WidthOverrideDut:
    def __init__(self, real, pin, width):
        self._real = real
        self.xcfg = _WidthOverrideXcfg(real.xcfg, pin, width)

    def __getattr__(self, name):
        return getattr(self._real, name)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_sampling_first_valid_response_with_timing_control(response_unit_env):
    """The first valid txdat response is sampled at the contract edge; a one-cycle shift fails."""
    await response_unit_env.reset()
    task = _read_task()
    response_unit_env.add_obligation("txdat:0x33", "read data response for txn 0x33")

    await response_unit_env.step(CycleInputs(s4=AllocS4(task=task, state_w_snpRsp=1)))
    loaded = await response_unit_env.step(
        CycleInputs(bypass0=Bypass0(txnID=0x33, opcode=0x4, data=0xD00D))
    )
    after = await response_unit_env.step(CycleInputs())
    assert loaded.outputs.txdat.valid == 0
    assert after.outputs.txdat.valid == 1

    expected = _expected_after_bypass()
    # compliant sample: first valid response appears on the first edge that can show it
    first_valid = next(r for r in response_unit_env.history if r.outputs.txdat.valid)
    assert first_valid.cycle == after.cycle
    assert first_valid.outputs.txdat == expected.txdat
    response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=expected, actual=after.outputs)

    # timing control: same inputs and expected, observation shifted one cycle earlier
    with pytest.raises(ScoreboardMismatch, match="M-TXDAT-FIELDS"):
        response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=expected, actual=loaded.outputs)

    handshake = await response_unit_env.step(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert handshake.txdat_fire is not None
    assert handshake.txdat_fire.txnID == 0x33
    response_unit_env.satisfy("txdat:0x33")
    final = await response_unit_env.finish(timeout_cycles=4, observe_cycles=1, ready=ReadyLevels())
    assert final.txdat.valid == 0
    assert response_unit_env.outstanding == {}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_identity_swap_keeps_total_but_fails_and_allowed_payload_passes(response_unit_env):
    """Same response count with swapped ownership fails; don't-care invalid payload passes."""
    await response_unit_env.reset()
    await response_unit_env.step(CycleInputs(s4=AllocS4(task=_read_task(0x21, set_=0x1, tag=0x11))))
    await response_unit_env.step(CycleInputs(s4=AllocS4(task=_read_task(0x22, set_=0x2, tag=0x22))))
    held = await response_unit_env.step(CycleInputs())
    actual = held.outputs
    assert actual.respinfo.valid_mask == 0b11

    expected = _expected_two_slots()
    response_unit_env.compare_snapshot("M-INFO-FIELDS", expected=expected, actual=actual)

    # owned-by-the-wrong-slot counterexample: same two valid slots, total unchanged
    swapped_slots = (
        actual.respinfo.slots[1],
        actual.respinfo.slots[0],
    ) + actual.respinfo.slots[2:]
    swapped = replace(
        actual,
        respinfo=replace(actual.respinfo, slots=swapped_slots),
    )
    with pytest.raises(ScoreboardMismatch, match="M-INFO-FIELDS"):
        response_unit_env.compare_snapshot("M-INFO-FIELDS", expected=expected, actual=swapped)

    # contract-allowed variation: payload of an invalid slot is don't-care and must pass
    noisy_slot = RespInfoOut(
        valid=0, set=0x1FFF, tag=0x7FFFFFF, opcode=0x7F, reqID=0xFFF,
        w_snpRsp=1, w_compdata=1, w_compack=1, is_miss=1,
    )
    noisy_slots = expected.respinfo.slots[:5] + (noisy_slot,) + expected.respinfo.slots[6:]
    noisy_expected = replace(
        expected,
        respinfo=replace(expected.respinfo, slots=noisy_slots),
    )
    response_unit_env.compare_snapshot("M-INFO-FIELDS", expected=noisy_expected, actual=actual)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_restored_top_bit_is_compared_by_the_same_path(response_unit_env):
    """At spec width the top bit of a field is compared; flipping only that bit fails."""
    assert response_unit_env.width_gaps() == []
    spec_expected = _expected_after_bypass(txn=0x833)  # bit 11 of the 12-bit txnID set
    legal = replace(spec_expected, cycle=5)
    response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=spec_expected, actual=legal)

    restored_bit_flipped = replace(
        legal, txdat=replace(legal.txdat, txnID=0x033)  # only bit 11 cleared
    )
    with pytest.raises(ScoreboardMismatch, match="M-TXDAT-FIELDS"):
        response_unit_env.compare_snapshot(
            "M-TXDAT-FIELDS", expected=spec_expected, actual=restored_bit_flipped
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_narrowed_binding_reports_gap_and_masks_only_readable_bits(response_unit_native_dut, response_unit_ut_check):
    """A controlled 11-bit binding reports the missing bit separately but compares readable bits."""
    narrowed = ResponseUnitEnv(
        _WidthOverrideDut(response_unit_native_dut, "io_txdat_bits_task_txnID", 11),
        ut_check=response_unit_ut_check,
    )
    gaps = narrowed.width_gaps()
    assert [(g["pin"], g["spec_width"], g["actual_width"]) for g in gaps] == [
        ("io_txdat_bits_task_txnID", 12, 11)
    ]

    spec_expected = _expected_after_bypass(txn=0x833)
    readable_same = replace(
        spec_expected, txdat=replace(spec_expected.txdat, txnID=0x033)
    )
    # only the unreadable top bit differs: reported as gap, readable bits pass
    narrowed.compare_snapshot(
        "M-TXDAT-FIELDS", expected=spec_expected, actual=readable_same
    )

    readable_diff = replace(
        spec_expected, txdat=replace(spec_expected.txdat, txnID=0x032)
    )
    with pytest.raises(ScoreboardMismatch, match="M-TXDAT-FIELDS"):
        narrowed.compare_snapshot(
            "M-TXDAT-FIELDS", expected=spec_expected, actual=readable_diff
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_coverage_hits_and_comparison_outcomes_are_separate(response_unit_env, response_unit_ut_check):
    """Expected/observed buckets and the comparison result are recorded independently."""
    group = _EVAL_COVERAGE.instantiate("response_unit.env_eval_probe", capture=False)
    await response_unit_env.reset()
    task = _read_task()
    await response_unit_env.step(CycleInputs(s4=AllocS4(task=task, state_w_snpRsp=1)))
    await response_unit_env.step(CycleInputs(bypass0=Bypass0(txnID=0x33, opcode=0x4, data=0xD00D)))
    after = await response_unit_env.step(CycleInputs())
    actual = after.outputs
    expected = _expected_after_bypass()

    response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=expected, actual=actual)
    group.sample(
        {
            "expected_domain": "valid",
            "observed_domain": "valid",
            "comparison": "pass",
        }
    )

    # single-field counterexample: response missing at the compared edge
    bad = replace(actual, txdat=replace(actual.txdat, valid=0))
    with pytest.raises(ScoreboardMismatch, match="M-TXDAT-FIELDS"):
        response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=expected, actual=bad)
    group.sample(
        {
            "expected_domain": "valid",
            "observed_domain": "invalid",
            "comparison": "fail",
        }
    )

    report = group.report()
    assert report["samples"] == 2
    counts = {point["name"]: point["counts"] for point in report["points"]}
    assert counts["expected_domain"] == {"valid": 2, "invalid": 0}
    assert counts["observed_domain"] == {"valid": 1, "invalid": 1}
    assert counts["comparison"] == {"pass": 1, "fail": 1}
    assert report["collection_complete"] is True
    assert report["sampling_backend"] == "manual"
