"""Environment positive/negative self-checks (harness only, not DUT credit).

Each negative control injects exactly one error through the same observation
and comparison path the real run uses, and asserts the checker rejects it at the
intended point. The legal control must pass. These checks validate the
interaction/comparison chain; they do not prove DUT behaviour.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.env.checker import CheckerError, IndependentChecker, Snapshot

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

FALU_FU_TYPE = 1 << 11


def _record_offer(checker: IndependentChecker, **over):
    cfg = dict(
        rob_flag=0,
        rob_value=7,
        rob_is_former=0,
        fu_type=FALU_FU_TYPE,
        opcode=0,
        latency=1,
        frm=0,
        live_frm=0,
        pdest=5,
        fp_wen=1,
        gp_wen=0,
        fp_ren=(1, 1, 1),
        bypass_delay=(0, 0, 0),
        bypass_source=(0, 0, 0),
        fp_rd_data=(0x10, 0x20, 0x30),
        fp_wb_next=(0xA0, 0xA1, 0xA2),
        fp_wb0=(0xB0, 0xB1, 0xB2),
    )
    cfg.update(over)
    offer = checker.record_offer(**cfg)
    checker.mark_accepted(offer)
    return offer


def _ex0(offer, **over):
    d = {
        "out_ex0_valid": 1,
        "out_ex0_bits_ctrl_robIdx_flag": offer.rob_flag,
        "out_ex0_bits_ctrl_robIdx_value": offer.rob_value,
        "out_ex0_bits_ctrl_robIdx_isFormer": offer.rob_is_former,
        "out_ex0_bits_ctrl_fuType": offer.fu_type,
        "out_ex0_bits_ctrl_opcode": offer.opcode,
        "out_ex0_bits_ctrl_latency": offer.latency,
        "out_ex0_bits_ctrl_pdest": offer.pdest,
        "out_ex0_bits_ctrl_frm": offer.expected_frm(),
    }
    for index in range(3):
        d[f"out_ex0_bits_bypassCtrl_fpRen_{index}"] = offer.fp_ren[index]
        d[f"out_ex0_bits_bypassCtrl_bypassDelay_{index}"] = offer.bypass_delay[index]
        d[f"out_ex0_bits_bypassCtrl_bypassSource_{index}_idx"] = (
            offer.bypass_source[index]
        )
        d[f"out_ex0_bits_data_src_{index}"] = offer.fp_rd_data[index]
    d.update(over)
    return d


def _wb(offer, **over):
    d = {
        "out_robWbNext_valid": 1,
        "out_robWbNext_bits_robIdx_flag": offer.rob_flag,
        "out_robWbNext_bits_robIdx_value": offer.rob_value,
        "out_robWbNext_bits_robIdx_isFormer": offer.rob_is_former,
        "out_fpWbNext_wen": offer.fp_wen,
        "out_gpWbNext_wen": offer.gp_wen,
    }
    d.update(over)
    return d


def _snap(ex0=None, wb=None, resp=None):
    return Snapshot(
        tick=0,
        channels={
            "ex0": ex0 if ex0 is not None else {},
            "writeback": wb if wb is not None else {},
            "response": resp if resp is not None else {},
            "fp_rd_if": {},
            "wakeup": {},
        },
    )


def test_legal_control_completes_once():
    """Legal ex0 + writeback snapshot completes exactly once."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    checker.observe(_snap(ex0=_ex0(offer)))
    checker.observe(_snap(wb=_wb(offer)))
    report = checker.finalize()
    assert (report.offers, report.ex0_checked, report.writeback_checked) == (1, 1, 1)


def test_wrong_dispatch_field_rejected():
    """A wrong ex0 dispatch field is rejected with the field name."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    bad = _ex0(offer, out_ex0_bits_ctrl_fuType=offer.fu_type ^ 1)
    with pytest.raises(CheckerError, match="fuType"):
        checker.observe(_snap(ex0=bad))


def test_wrong_data_src_rejected():
    """A wrong ex0 data_src is rejected (RF-read port mismatch)."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    bad = _ex0(offer, out_ex0_bits_data_src_1=offer.fp_rd_data[1] ^ 0xFF)
    with pytest.raises(CheckerError, match="data_src"):
        checker.observe(_snap(ex0=bad))


def test_wrong_bypass_control_rejected():
    """A wrong latched bypass control is rejected."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    bad = _ex0(offer, out_ex0_bits_bypassCtrl_bypassDelay_2=1)
    with pytest.raises(CheckerError, match="bypassCtrl"):
        checker.observe(_snap(ex0=bad))


def test_duplicate_writeback_rejected():
    """A second writeback for the same robIdx has no outstanding obligation."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    checker.observe(_snap(ex0=_ex0(offer)))
    checker.observe(_snap(wb=_wb(offer)))
    with pytest.raises(CheckerError, match="no outstanding offered request"):
        checker.observe(_snap(wb=_wb(offer)))


def test_writeback_without_offer_rejected():
    """A writeback for an unoffered robIdx is rejected."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    orphan = _wb(offer, out_robWbNext_bits_robIdx_value=offer.rob_value + 1)
    with pytest.raises(CheckerError, match="no outstanding offered request"):
        checker.observe(_snap(wb=orphan))


def test_missing_writeback_fails_completion():
    """An accepted request that never writes back fails finalize (no debt pay)."""
    checker = IndependentChecker()
    offer = _record_offer(checker)
    checker.observe(_snap(ex0=_ex0(offer)))
    with pytest.raises(CheckerError, match="never completed writeback"):
        checker.finalize()


def test_missing_ex0_fails_completion():
    """An offered request that never reaches ex0 fails finalize (no zero accept)."""
    checker = IndependentChecker()
    _record_offer(checker)
    with pytest.raises(CheckerError, match="never reached ex0"):
        checker.finalize()


async def test_duplicate_issue_driver_claim_rejected(pipe_falu_fmul_fcvt_fcmp__env):
    """A second driver claiming issue_in signals is a claim conflict."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    from toffee import SyncSingleCycleDriver

    issue = env.bundles.channel("issue_in")
    duplicate = SyncSingleCycleDriver(
        clock=env.dut.clock,
        bits=issue.bundle,
        idle={port: 0 for port in issue.ports},
        name="duplicate_issue_in",
    )
    with pytest.raises(Exception) as info:
        async with duplicate:
            pass
    # Toffee's reactor rejects a second owner of the same real signals.
    assert "already have a driver" in str(info.value).lower()


def test_level_driver_rejects_unknown_field(pipe_falu_fmul_fcvt_fcmp__env):
    """The level driver refuses an undeclared field instead of zero-filling."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    with pytest.raises(KeyError):
        env.set_levels("frm", {"in_not_a_real_field": 1})
