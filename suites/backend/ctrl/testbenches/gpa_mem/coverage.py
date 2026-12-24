"""GPAMem functional coverage definitions and sampling interface.

Scope of this module
--------------------
This file defines only functional coverage groups, cover points, bins, and the
assembly/sampling interfaces that the later environment and monitor will call.
It intentionally does not create an Execution at import time, does not hold or
step a DUT, does not implement a Driver/Monitor/Scoreboard, and does not run
simulation.  Consequently it makes no claim about bin hits or functional pass:

* no simulation run has been performed from this module;
* there is no coverage.dat produced by this module;
* no bin is reached;
* no scenario is PASS.

The three evidence layers (bin reached, scenario marker, actual field checked)
remain separate and are produced only by later real runs.

Source of truth
---------------
ut_project/docs/spec/design/GPAMem.md (8 behavior groups, 17 requirements,
17 checkpoints, section 6.1 COV targets) and
ut_project/docs/spec/verification/GPAMem.md (25 scenarios: 20 active,
4 deferred, 1 out-of-domain).  Requirement, checkpoint and scenario IDs are
copied verbatim; none are added or rewritten here.

Group ID -> requirement -> checkpoint -> scenario -> observation -> closing
---------------------------------------------------------------------------
The following table is the module-level traceability record.  Every formal
group below carries the same IDs in each cover point description string.

+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| group ID          | requirement IDs             | checkpoint IDs                       | scenario IDs                             | observation port / phase                         | closing standard                         |
+===================+=============================+======================================+==========================================+==================================================+==========================================+
| gpamem.cov_write  | R-WRITE-ENTRY,              | C-WRITE-ENTRY-ACCEPT, C-WRITE-COMMIT,| SC-WRITE-ACCEPT-BOUNDARY,                | io_fromIFU_gpAddrMem_wen/waddr/                  | every bank has >=2 entries read back     |
| (COV-WRITE)       | R-WRITE-COMMIT,             | C-WRITE-ORDER, C-WRITE-OBSERVE       | SC-WRITE-COMMIT-LEDGER,                  | wdata_gpaddr/wdata_isForVSnonLeafPTE at           | equal to the shadow array after T+2;     |
|                   | R-WRITE-ORDER,              |                                      | SC-WRITE-ORDER-OVERWRITE,                | wen=1 rising edge; readback from                 | entry 0/63, bank 0..3, all-0/all-1 data  |
|                   | R-WRITE-OBSERVE             |                                      | SC-WRITE-NO-RESPONSE                     | io_exceptionReadData_* at T+2 (T+1 bypass)       | sampled and compared                     |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| gpamem.cov_read   | R-READ-ACCEPT,              | C-READ-ACCEPT, C-READ-DATA           | SC-READ-ACCEPT-PTR-BOUNDARY,             | io_exceptionReadAddr_valid/bits_ftqPtr_value/    | ftqPtr 0 and 63 plus single and          |
| (COV-READ)        | R-READ-RETURN               |                                      | SC-READ-SINGLE-BACKTOBACK                | bits_ftqOffset/bits_isRVC at valid=1 edge;       | back-to-back reads all hit and compare   |
|                   |                             |                                      |                                          | io_exceptionReadData_* at T+1                    | under the fixed one-cycle delay          |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| gpamem.cov_offset | R-OFFSET-FORMULA            | C-OFFSET-FORMULA                     | SC-OFFSET-FORMULA-MATRIX,                | io_exceptionReadAddr_bits_ftqOffset/bits_isRVC   | all six ftqOffset x isRVC combinations   |
| (COV-OFFSET)      |                             |                                      | SC-OFFSET-UNDERFLOW-WRAP                 | at valid=1 edge; io_exceptionReadData_gpaddr     | plus stored 0/1/max/mid hit; difference  |
|                   |                             |                                      |                                          | at T+1; flag observed separately                 | (out-stored mod 2^56) equals independent |
|                   |                             |                                      |                                          |                                                  | formula; -2 wrap from 0 and 1 covered    |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| gpamem.cov_bypass | R-BYPASS                    | C-BYPASS                             | SC-BYPASS-HIT-SAME-ADDR,                 | io_fromIFU_gpAddrMem_* and                        | same-address hit and both non-hit        |
| (COV-BYPASS)      |                             |                                      | SC-BYPASS-MISS-SAME-BANK,                | io_exceptionReadAddr_* at the same rising edge;  | controls present; T+1 result equals      |
|                   |                             |                                      | SC-BYPASS-MISS-DIFF-BANK,                | io_exceptionReadData_* at T+1; T+2 readback      | wdata only on a 6-bit full-address hit;  |
|                   |                             |                                      | SC-BYPASS-RESET-SUPPRESS                 |                                                  | reset-suppressed sample kept separate    |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| gpamem.cov_bank   | R-BANK                      | C-BANK                               | SC-BANK-PARALLEL-RW,                     | io_fromIFU_gpAddrMem_waddr[5:4]/[3:0] and         | all four banks, address 0/63 and bank    |
| (COV-BANK)        |                             |                                      | SC-BANK-ENTRY-BOUNDARY                   | io_exceptionReadAddr_bits_ftqPtr_value[5:4]/      | entry 0/15 hit; both parallel directions |
|                   |                             |                                      |                                          | [3:0] at accept edge; io_exceptionReadData_*     | exercised; unselected bank read back     |
|                   |                             |                                      |                                          | at T+1 and T+2                                   | unchanged                                |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| gpamem.cov_idle   | R-IDLE                      | C-IDLE                               | SC-IDLE-LENGTHS,                         | io_exceptionReadAddr_valid=0 cycles and          | idle runs of 1/2/3 cycles each hit;       |
| (COV-IDLE)        |                             |                                      | SC-IDLE-WRITE-HOLD                       | io_exceptionReadData_* per cycle                 | first valid read after each run compares |
|                   |                             |                                      |                                          |                                                  | at its own T+1; idle output not counted  |
|                   |                             |                                      |                                          |                                                  | as a transaction                         |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+
| gpamem.cov_reset  | R-RESET-EFFECT,             | C-RESET-EFFECT, C-RESET-WEN-HOLD     | SC-RESET-CANCEL-UNCOMMITTED,             | reset level at rising edge, sampled-              | write-sampled-not-committed and idle     |
| (COV-RESET)       | R-RESET-WEN-HOLD            |                                      | SC-RESET-PRESERVE-COMMITTED,             | uncommitted window and idle-cycle window;        | windows both hit; cancelled write does   |
|                   |                             |                                      | SC-RESET-WEN-HOLD-COMMIT,                | io_exceptionReadData_* after release (T+2)       | not change entry; committed contents     |
|                   |                             |                                      | SC-RESET-WEN-REVOKE-NOCOMMIT             |                                                  | and read context remain                  |
+-------------------+-----------------------------+--------------------------------------+------------------------------------------+--------------------------------------------------+------------------------------------------+

Not in the formal functional coverage target
--------------------------------------------
The open/deferred design items are deliberately not instantiated as formal
groups that could be counted as a PASS requirement.  They are listed in
DEFERRED_OPEN_ITEMS and NON_FORMAL_IDS:

* R-OFFSET-ENCODING / C-OFFSET-ENCODING / SC-OFFSET-ENCODING-DEFERRED
  (deferred, O-PARAM-01; IFU/exception-path encoding spec owns closure);
* R-RESET-UNDEFINED / C-OPEN-RESET / SC-RESET-UNDEFINED-DEFERRED
  (deferred, O-RESET-01; system reset/init spec owns closure);
* R-ENTRY-LIFECYCLE / C-OPEN-LIFECYCLE / SC-ENTRY-LIFECYCLE-DEFERRED
  (deferred, O-ENV-02; IFU/integration owns closure);
* R-RESET-WEN-RELOAD / C-RESET-WEN-RELOAD / SC-RESET-WEN-RELOAD-DEFERRED
  (deferred/inferred, D-RESET-WEN-RELOAD; producer protocol owns closure);
* R-RESET-EDGE-RACE / C-RESET-EDGE-RACE / SC-RESET-EDGE-RACE-OOD
  (out-of-domain, O-RESET-EDGE-01; system reset spec owns closure).

Sampling phases (fixed by the design contract)
----------------------------------------------
* write capture: io_fromIFU_gpAddrMem_wen=1 rising edge (T).
* write commit: array update at T+1; normal readback visible from T+2.
* write bypass: bank combinational select in the T+1 commit window.
* read accept: io_exceptionReadAddr_valid=1 rising edge (T).
* read return: io_exceptionReadData_* at T+1 (no output valid/ready).
* idle: every valid=0 rising edge; output is held/combined, not a new
  transaction.
* reset: async high; the formal active windows are idle-cycle reset and a
  write sampled-but-not-yet-committed window; T+2 readback after release.

There is no ready/valid handshake, no output valid, no busy/done/error port,
and no internal register sampling in this module.  The 12 port names used by
the bind plan match ut_project/dut/GPAMem/__init__.py exactly.

Coverage model semantics (goal / weight / ignore / cross)
--------------------------------------------------------
* goal: every declared formal class bin is required to be hit at least once
  (bin goal = 1).  The formal functional target is "all required class bins
  of the seven groups hit"; no goal is lowered to obtain a green result.
  `not_observed`/control bins stay declared so an out-of-plan or unobserved
  sample is visible, but they describe missing observation rather than a
  behavior to exercise and are excluded from the required COV target.
* weight: uniform weight 1.  No bin is down-weighted; any future
  reduced-weight bin must state its basis here instead of being added
  silently.
* ignore: none.  No bin, cover point or group is ignored or removed.  The
  deferred/out-of-domain IDs are kept out of the formal groups rather than
  added-then-ignored (see DEFERRED_OPEN_ITEMS and NON_FORMAL_IDS).
* cross: no generic CoverPointDef cross is used.  The required
  ftqOffset x isRVC six-cell matrix and the write/read/bank interactions are
  modeled as explicit, fully enumerated derived combination fields
  (offset_combo, write_order_class, bypass_kind, parallel_direction), so the
  finite matrix is visible cell by cell instead of hidden in an unbounded
  cross.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import partial
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# ---------------------------------------------------------------------------
# Real top-level ports (12 total: 10 inputs + 2 outputs).
# ---------------------------------------------------------------------------

GROUP_PREFIX = "gpamem."

PIN_WIDTHS: Dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_fromIFU_gpAddrMem_wen": 1,
    "io_fromIFU_gpAddrMem_waddr": 6,
    "io_fromIFU_gpAddrMem_wdata_gpaddr": 56,
    "io_fromIFU_gpAddrMem_wdata_isForVSnonLeafPTE": 1,
    "io_exceptionReadAddr_valid": 1,
    "io_exceptionReadAddr_bits_ftqPtr_value": 6,
    "io_exceptionReadAddr_bits_ftqOffset": 5,
    "io_exceptionReadAddr_bits_isRVC": 1,
    "io_exceptionReadData_gpaddr": 56,
    "io_exceptionReadData_isForVSnonLeafPTE": 1,
}

#: Attribute names exactly as bound in dut/GPAMem/__init__.py.
PIN_NAMES: Tuple[str, ...] = tuple(PIN_WIDTHS)

WEN = "io_fromIFU_gpAddrMem_wen"
WADDR = "io_fromIFU_gpAddrMem_waddr"
WDATA = "io_fromIFU_gpAddrMem_wdata_gpaddr"
WFLAG = "io_fromIFU_gpAddrMem_wdata_isForVSnonLeafPTE"
RVALID = "io_exceptionReadAddr_valid"
FTPTR = "io_exceptionReadAddr_bits_ftqPtr_value"
FTQOFF = "io_exceptionReadAddr_bits_ftqOffset"
ISRVC = "io_exceptionReadAddr_bits_isRVC"
RDATA = "io_exceptionReadData_gpaddr"
RFLAG = "io_exceptionReadData_isForVSnonLeafPTE"

MAX_GPADDR = (1 << 56) - 1
SIGN_BIT_GPADDR = 1 << 55


def _v(*values: Any) -> Any:
    """Return one Toffee bin covering exactly the supplied values."""
    return Bin.values(*values)


def _cp(
    name: str,
    bins: Mapping[str, Any],
    cov_id: str,
    checkpoints: Sequence[str],
    scenarios: Sequence[str],
    phase: str,
    comparison: str,
) -> CoverPointDef:
    """Build a cover point whose description keeps the exact IDs and phase."""
    description = (
        cov_id + " | " + "/".join(checkpoints) + " | " + "/".join(scenarios)
        + " | field=" + name + " | sample=" + phase + " | compare=" + comparison
    )
    return CoverPointDef(name, dict(bins), description=description)


# ---------------------------------------------------------------------------
# COV-WRITE -- write accept and commit (COV-WRITE).
# ---------------------------------------------------------------------------

COV_WRITE = CoverGroupDef(
    "gpamem.cov_write",
    (
        _cp(
            "write_enable",
            {"wen_0": _v(0), "wen_1": _v(1)},
            "COV-WRITE",
            ("C-WRITE-ENTRY-ACCEPT",),
            ("SC-WRITE-ACCEPT-BOUNDARY",),
            "T: io_fromIFU_gpAddrMem_wen rising edge, wen=1 accepted",
            "env.checker C-WRITE-ENTRY-ACCEPT (accept ledger)",
        ),
        _cp(
            "write_entry",
            {
                "entry_0": _v(0),
                "entry_1": _v(1),
                "entry_15": _v(15),
                "entry_16": _v(16),
                "entry_31": _v(31),
                "entry_32": _v(32),
                "entry_63": _v(63),
            },
            "COV-WRITE",
            ("C-WRITE-ENTRY-ACCEPT", "C-WRITE-COMMIT"),
            ("SC-WRITE-ACCEPT-BOUNDARY",),
            "T: waddr captured with wen=1",
            "env.checker C-WRITE-ENTRY-ACCEPT then T+2 readback",
        ),
        _cp(
            "write_bank",
            {"bank_0": _v(0), "bank_1": _v(1), "bank_2": _v(2), "bank_3": _v(3)},
            "COV-WRITE",
            ("C-WRITE-COMMIT", "C-BANK"),
            ("SC-WRITE-COMMIT-LEDGER", "SC-BANK-ENTRY-BOUNDARY"),
            "T: derived from waddr[5:4]",
            "env.checker C-WRITE-COMMIT (per-bank shadow array)",
        ),
        _cp(
            "write_data_class",
            {
                "all_zero": _v(0),
                "all_one": _v(MAX_GPADDR),
                "max_minus_one": _v(MAX_GPADDR - 1),
                "sign_bit": _v(SIGN_BIT_GPADDR),
                "middle": _v(0x0123456789ABCD & MAX_GPADDR),
            },
            "COV-WRITE",
            ("C-WRITE-COMMIT",),
            ("SC-WRITE-COMMIT-LEDGER",),
            "T: wdata_gpaddr captured with wen=1",
            "env.checker C-WRITE-COMMIT (56-bit full compare)",
        ),
        _cp(
            "write_flag",
            {"flag_0": _v(0), "flag_1": _v(1)},
            "COV-WRITE",
            ("C-WRITE-COMMIT",),
            ("SC-WRITE-COMMIT-LEDGER",),
            "T: wdata_isForVSnonLeafPTE captured with wen=1",
            "env.checker C-WRITE-COMMIT (flag compared separately)",
        ),
        _cp(
            "write_order_class",
            {
                "single_write": _v("single_write"),
                "same_addr_overwrite": _v("same_addr_overwrite"),
                "different_addr": _v("different_addr"),
                "no_write": _v("no_write"),
            },
            "COV-WRITE",
            ("C-WRITE-ORDER",),
            ("SC-WRITE-ORDER-OVERWRITE",),
            "T of each accepted write; class derived from accepted-write history",
            "env.checker C-WRITE-ORDER (last-write-wins vs distinct address hold)",
        ),
        _cp(
            "write_commit_readback",
            {
                "committed_match": _v("committed_match"),
                "committed_mismatch": _v("committed_mismatch"),
                "not_observed": _v("not_observed"),
            },
            "COV-WRITE",
            ("C-WRITE-COMMIT", "C-WRITE-OBSERVE"),
            ("SC-WRITE-COMMIT-LEDGER", "SC-WRITE-NO-RESPONSE"),
            "T+2: io_exceptionReadData_* normal readback",
            "env.checker C-WRITE-COMMIT / C-WRITE-OBSERVE (readback vs shadow)",
        ),
    ),
)

# ---------------------------------------------------------------------------
# COV-READ -- read accept and fixed 1-cycle return (COV-READ).
# ---------------------------------------------------------------------------

COV_READ = CoverGroupDef(
    "gpamem.cov_read",
    (
        _cp(
            "read_valid",
            {"valid_0": _v(0), "valid_1": _v(1)},
            "COV-READ",
            ("C-READ-ACCEPT",),
            ("SC-READ-ACCEPT-PTR-BOUNDARY",),
            "T: io_exceptionReadAddr_valid rising edge",
            "env.checker C-READ-ACCEPT (valid qualifier, no ready)",
        ),
        _cp(
            "read_ptr",
            {
                "ptr_0": _v(0),
                "ptr_1": _v(1),
                "ptr_15": _v(15),
                "ptr_16": _v(16),
                "ptr_31": _v(31),
                "ptr_32": _v(32),
                "ptr_63": _v(63),
            },
            "COV-READ",
            ("C-READ-ACCEPT", "C-READ-DATA"),
            ("SC-READ-ACCEPT-PTR-BOUNDARY",),
            "T: bits_ftqPtr_value latched at valid=1",
            "env.checker C-READ-ACCEPT then T+1 read pairing",
        ),
        _cp(
            "read_mode",
            {"single": _v("single"), "continuous": _v("continuous")},
            "COV-READ",
            ("C-READ-DATA",),
            ("SC-READ-SINGLE-BACKTOBACK",),
            "T: derived from the accepted-read run length (1 vs >=2)",
            "env.checker C-READ-DATA (per-accept T+1 pairing)",
        ),
        _cp(
            "read_latency_class",
            {"t_plus_1": _v("t_plus_1"), "not_t_plus_1": _v("not_t_plus_1")},
            "COV-READ",
            ("C-READ-DATA",),
            ("SC-READ-SINGLE-BACKTOBACK",),
            "T+1: output phase relative to its accepted read",
            "env.checker C-READ-DATA (fixed one-cycle delay)",
        ),
        _cp(
            "read_flag",
            {"flag_0": _v(0), "flag_1": _v(1)},
            "COV-READ",
            ("C-READ-DATA",),
            ("SC-READ-SINGLE-BACKTOBACK",),
            "T+1: io_exceptionReadData_isForVSnonLeafPTE",
            "env.checker C-READ-DATA (flag compared separately)",
        ),
    ),
)

# ---------------------------------------------------------------------------
# COV-OFFSET -- offset formula, six combinations and -2 wrap (COV-OFFSET).
# ---------------------------------------------------------------------------

COV_OFFSET = CoverGroupDef(
    "gpamem.cov_offset",
    (
        _cp(
            "offset_value",
            {
                "off_0": _v(0),
                "off_1": _v(1),
                "off_31": _v(31),
                "off_other": _v(*range(2, 31)),
            },
            "COV-OFFSET",
            ("C-OFFSET-FORMULA",),
            ("SC-OFFSET-FORMULA-MATRIX", "SC-OFFSET-UNDERFLOW-WRAP"),
            "T: bits_ftqOffset latched at valid=1",
            "env.checker C-OFFSET-FORMULA (independent offset formula)",
        ),
        _cp(
            "is_rvc",
            {"rvc_0": _v(0), "rvc_1": _v(1)},
            "COV-OFFSET",
            ("C-OFFSET-FORMULA",),
            ("SC-OFFSET-FORMULA-MATRIX",),
            "T: bits_isRVC latched at valid=1",
            "env.checker C-OFFSET-FORMULA (formula input only)",
        ),
        _cp(
            "offset_combo",
            {
                "off0_rvc0": _v("off0_rvc0"),
                "off0_rvc1": _v("off0_rvc1"),
                "off1_rvc0": _v("off1_rvc0"),
                "off1_rvc1": _v("off1_rvc1"),
                "off31_rvc0": _v("off31_rvc0"),
                "off31_rvc1": _v("off31_rvc1"),
            },
            "COV-OFFSET",
            ("C-OFFSET-FORMULA",),
            ("SC-OFFSET-FORMULA-MATRIX",),
            "T: combined ftqOffset x isRVC class",
            "env.checker C-OFFSET-FORMULA (six required combinations)",
        ),
        _cp(
            "stored_class",
            {
                "zero": _v("zero"),
                "one": _v("one"),
                "max": _v("max"),
                "max_minus_one": _v("max_minus_one"),
                "sign_bit": _v("sign_bit"),
                "middle": _v("middle"),
                "not_observed": _v("not_observed"),
            },
            "COV-OFFSET",
            ("C-OFFSET-FORMULA",),
            ("SC-OFFSET-FORMULA-MATRIX", "SC-OFFSET-UNDERFLOW-WRAP"),
            "T+1: stored value is separately known from the write history",
            "env.checker C-OFFSET-FORMULA (difference out-stored mod 2^56)",
        ),
        _cp(
            "underflow_class",
            {
                "minus2_from_zero": _v("minus2_from_zero"),
                "minus2_from_one": _v("minus2_from_one"),
                "not_underflow": _v("not_underflow"),
            },
            "COV-OFFSET",
            ("C-OFFSET-FORMULA",),
            ("SC-OFFSET-UNDERFLOW-WRAP",),
            "T+1: ftqOffset=0 and isRVC=0 underflow sample",
            "env.checker C-OFFSET-FORMULA (wrap to 2^56-2 / 2^56-1)",
        ),
        _cp(
            "flag_passthrough",
            {
                "match": _v("match"),
                "mismatch": _v("mismatch"),
                "not_observed": _v("not_observed"),
            },
            "COV-OFFSET",
            ("C-OFFSET-FORMULA",),
            ("SC-OFFSET-FORMULA-MATRIX",),
            "T+1: output flag vs stored flag, separately from gpaddr",
            "env.checker C-OFFSET-FORMULA (flag not in the offset sum)",
        ),
    ),
)

# ---------------------------------------------------------------------------
# COV-BYPASS -- same-cycle write bypass and two non-hit controls.
# ---------------------------------------------------------------------------

COV_BYPASS = CoverGroupDef(
    "gpamem.cov_bypass",
    (
        _cp(
            "same_cycle_wen",
            {"wen_0": _v(0), "wen_1": _v(1)},
            "COV-BYPASS",
            ("C-BYPASS",),
            ("SC-BYPASS-HIT-SAME-ADDR", "SC-BYPASS-MISS-SAME-BANK", "SC-BYPASS-MISS-DIFF-BANK"),
            "T: io_fromIFU_gpAddrMem_wen at the common edge",
            "env.checker C-BYPASS (write capture side)",
        ),
        _cp(
            "same_cycle_valid",
            {"valid_0": _v(0), "valid_1": _v(1)},
            "COV-BYPASS",
            ("C-BYPASS",),
            ("SC-BYPASS-HIT-SAME-ADDR", "SC-BYPASS-MISS-SAME-BANK", "SC-BYPASS-MISS-DIFF-BANK"),
            "T: io_exceptionReadAddr_valid at the common edge",
            "env.checker C-BYPASS (read accept side)",
        ),
        _cp(
            "bypass_kind",
            {
                "hit_same_addr": _v("hit_same_addr"),
                "miss_same_bank": _v("miss_same_bank"),
                "miss_diff_bank": _v("miss_diff_bank"),
                "reset_suppressed": _v("reset_suppressed"),
                "not_observed": _v("not_observed"),
            },
            "COV-BYPASS",
            ("C-BYPASS",),
            (
                "SC-BYPASS-HIT-SAME-ADDR",
                "SC-BYPASS-MISS-SAME-BANK",
                "SC-BYPASS-MISS-DIFF-BANK",
                "SC-BYPASS-RESET-SUPPRESS",
            ),
            "T+1 commit window: full 6-bit address comparison",
            "env.checker C-BYPASS (hit and two miss classes judged separately)",
        ),
        _cp(
            "bypass_result_class",
            {
                "uses_wdata": _v("uses_wdata"),
                "uses_old_stored": _v("uses_old_stored"),
                "suppressed_old_stored": _v("suppressed_old_stored"),
                "not_observed": _v("not_observed"),
            },
            "COV-BYPASS",
            ("C-BYPASS",),
            (
                "SC-BYPASS-HIT-SAME-ADDR",
                "SC-BYPASS-MISS-SAME-BANK",
                "SC-BYPASS-MISS-DIFF-BANK",
                "SC-BYPASS-RESET-SUPPRESS",
            ),
            "T+1: io_exceptionReadData_gpaddr/isForVSnonLeafPTE",
            "env.checker C-BYPASS (T+1 value then T+2 commit readback)",
        ),
    ),
)

# ---------------------------------------------------------------------------
# COV-BANK -- 4 banks x 16 entries, address boundaries, parallel RW.
# ---------------------------------------------------------------------------

COV_BANK = CoverGroupDef(
    "gpamem.cov_bank",
    (
        _cp(
            "bank_read_valid",
            {"valid_0": _v(0), "valid_1": _v(1)},
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-PARALLEL-RW",),
            "T: read accept qualifier for parallel read/write",
            "env.checker C-BANK (read side of parallel sample)",
        ),
        _cp(
            "bank_id",
            {"bank_0": _v(0), "bank_1": _v(1), "bank_2": _v(2), "bank_3": _v(3)},
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-PARALLEL-RW", "SC-BANK-ENTRY-BOUNDARY"),
            "T: waddr[5:4] bank select",
            "env.checker C-BANK (per-bank shadow array)",
        ),
        _cp(
            "read_bank_id",
            {"bank_0": _v(0), "bank_1": _v(1), "bank_2": _v(2), "bank_3": _v(3)},
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-PARALLEL-RW",),
            "T: ftqPtr[5:4] bank select",
            "env.checker C-BANK (read bank vs write bank)",
        ),
        _cp(
            "addr_boundary",
            {"addr_0": _v("addr_0"), "addr_63": _v("addr_63"), "interior": _v("interior")},
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-ENTRY-BOUNDARY",),
            "T: write address 0 / 63 / interior",
            "env.checker C-BANK (address boundary readback)",
        ),
        _cp(
            "bank_entry",
            {"entry_0": _v("entry_0"), "entry_15": _v("entry_15"), "interior": _v("interior")},
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-ENTRY-BOUNDARY",),
            "T: waddr[3:0] bank-internal entry boundary",
            "env.checker C-BANK (entry 0 / 15 separately)",
        ),
        _cp(
            "parallel_direction",
            {
                "write_a_read_b": _v("write_a_read_b"),
                "write_b_read_a": _v("write_b_read_a"),
                "not_observed": _v("not_observed"),
            },
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-PARALLEL-RW",),
            "T: both direction of same-cycle write/read",
            "env.checker C-BANK (both directions exercised)",
        ),
        _cp(
            "unselected_bank_preserved",
            {
                "preserved": _v("preserved"),
                "changed": _v("changed"),
                "not_observed": _v("not_observed"),
            },
            "COV-BANK",
            ("C-BANK",),
            ("SC-BANK-PARALLEL-RW", "SC-BANK-ENTRY-BOUNDARY"),
            "T+2: unselected bank readback",
            "env.checker C-BANK (unselected bank must hold)",
        ),
    ),
)

# ---------------------------------------------------------------------------
# COV-IDLE -- 1/2/3 valid=0 cycles and same-address write during hold.
# ---------------------------------------------------------------------------

COV_IDLE = CoverGroupDef(
    "gpamem.cov_idle",
    (
        _cp(
            "idle_valid",
            {"valid_0": _v(0), "valid_1": _v(1)},
            "COV-IDLE",
            ("C-IDLE",),
            ("SC-IDLE-LENGTHS", "SC-IDLE-WRITE-HOLD"),
            "every rising edge: io_exceptionReadAddr_valid",
            "env.checker C-IDLE (valid=0 not registered as a transaction)",
        ),
        _cp(
            "idle_length",
            {
                "len_1": _v("len_1"),
                "len_2": _v("len_2"),
                "len_3": _v("len_3"),
                "none": _v("none"),
            },
            "COV-IDLE",
            ("C-IDLE",),
            ("SC-IDLE-LENGTHS",),
            "each valid=0 rising edge: run length class",
            "env.checker C-IDLE (1/2/3 empty cycles each required)",
        ),
        _cp(
            "idle_write_same_addr",
            {"no_write": _v("no_write"), "same_addr_write": _v("same_addr_write")},
            "COV-IDLE",
            ("C-IDLE",),
            ("SC-IDLE-WRITE-HOLD",),
            "valid=0 cycle with wen=1 and waddr equal to held read address",
            "env.checker C-IDLE (recorded change is not a read result)",
        ),
        _cp(
            "idle_output_class",
            {
                "hold": _v("hold"),
                "changed_by_same_addr_write": _v("changed_by_same_addr_write"),
                "changed_by_array": _v("changed_by_array"),
                "not_observed": _v("not_observed"),
            },
            "COV-IDLE",
            ("C-IDLE",),
            ("SC-IDLE-WRITE-HOLD",),
            "valid=0 cycle: io_exceptionReadData_* held/combined output",
            "env.checker C-IDLE (empty-cycle output excluded from transaction queue)",
        ),
        _cp(
            "idle_read_flag",
            {"flag_0": _v(0), "flag_1": _v(1)},
            "COV-IDLE",
            ("C-IDLE",),
            ("SC-IDLE-LENGTHS",),
            "valid=0 cycle: io_exceptionReadData_isForVSnonLeafPTE sampled",
            "env.checker C-IDLE (output observed, not registered)",
        ),
    ),
)

# ---------------------------------------------------------------------------
# COV-RESET -- only write-commit enable is cleared; array/context retained.
# ---------------------------------------------------------------------------

COV_RESET = CoverGroupDef(
    "gpamem.cov_reset",
    (
        _cp(
            "reset_level",
            {"low": _v(0), "high": _v(1)},
            "COV-RESET",
            ("C-RESET-EFFECT",),
            ("SC-RESET-CANCEL-UNCOMMITTED", "SC-RESET-PRESERVE-COMMITTED"),
            "every rising edge: reset async level",
            "env.checker C-RESET-EFFECT (reset window recorded)",
        ),
        _cp(
            "reset_window",
            {
                "sampled_uncommitted": _v("sampled_uncommitted"),
                "idle_cycle": _v("idle_cycle"),
                "not_observed": _v("not_observed"),
            },
            "COV-RESET",
            ("C-RESET-EFFECT",),
            ("SC-RESET-CANCEL-UNCOMMITTED", "SC-RESET-PRESERVE-COMMITTED"),
            "reset rising edge: write sampled but not committed vs idle cycle",
            "env.checker C-RESET-EFFECT (two windows required separately)",
        ),
        _cp(
            "canceled_write_class",
            {
                "absent_old_value_kept": _v("absent_old_value_kept"),
                "present_new_value_leaked": _v("present_new_value_leaked"),
                "not_observed": _v("not_observed"),
            },
            "COV-RESET",
            ("C-RESET-EFFECT",),
            ("SC-RESET-CANCEL-UNCOMMITTED",),
            "T+2 after release: canceled write must not appear",
            "env.checker C-RESET-EFFECT (old value readback)",
        ),
        _cp(
            "committed_preserved",
            {
                "preserved": _v("preserved"),
                "changed": _v("changed"),
                "not_observed": _v("not_observed"),
            },
            "COV-RESET",
            ("C-RESET-EFFECT",),
            ("SC-RESET-PRESERVE-COMMITTED",),
            "after release: previously committed entry readback",
            "env.checker C-RESET-EFFECT (array not cleared)",
        ),
        _cp(
            "wen_release_class",
            {
                "held_commit_once": _v("held_commit_once"),
                "revoked_no_commit": _v("revoked_no_commit"),
                "not_observed": _v("not_observed"),
            },
            "COV-RESET",
            ("C-RESET-WEN-HOLD",),
            ("SC-RESET-WEN-HOLD-COMMIT", "SC-RESET-WEN-REVOKE-NOCOMMIT"),
            "release edge: wen held vs revoked pair",
            "env.checker C-RESET-WEN-HOLD (paired commit/no-commit)",
        ),
        _cp(
            "reset_scope_class",
            {
                "only_wen_dup_last": _v("only_wen_dup_last"),
                "array_cleared": _v("array_cleared"),
                "context_cleared": _v("context_cleared"),
                "not_observed": _v("not_observed"),
            },
            "COV-RESET",
            ("C-RESET-EFFECT",),
            ("SC-RESET-PRESERVE-COMMITTED",),
            "after release: write-commit enable only vs array/context effects",
            "env.checker C-RESET-EFFECT (three effects judged separately)",
        ),
    ),
)

#: Formal functional groups.  Nothing else may be added to this mapping.
FORMAL_GROUPS: Tuple[CoverGroupDef, ...] = (
    COV_WRITE,
    COV_READ,
    COV_OFFSET,
    COV_BYPASS,
    COV_BANK,
    COV_IDLE,
    COV_RESET,
)

FORMAL_GROUP_NAMES: Tuple[str, ...] = tuple(group.name for group in FORMAL_GROUPS)

#: Field-to-bin-label mirror.  It is kept next to the definitions so the
#: consistency self-check can prove that every declared bin has a legal
#: stimulus entry, a sampling phase and a comparison owner.
BIN_LABELS: Dict[str, Dict[str, Tuple[str, ...]]] = {
    "gpamem.cov_write": {
        "write_enable": ("wen_0", "wen_1"),
        "write_entry": ("entry_0", "entry_1", "entry_15", "entry_16", "entry_31", "entry_32", "entry_63"),
        "write_bank": ("bank_0", "bank_1", "bank_2", "bank_3"),
        "write_data_class": ("all_zero", "all_one", "max_minus_one", "sign_bit", "middle"),
        "write_flag": ("flag_0", "flag_1"),
        "write_order_class": ("single_write", "same_addr_overwrite", "different_addr", "no_write"),
        "write_commit_readback": ("committed_match", "committed_mismatch", "not_observed"),
    },
    "gpamem.cov_read": {
        "read_valid": ("valid_0", "valid_1"),
        "read_ptr": ("ptr_0", "ptr_1", "ptr_15", "ptr_16", "ptr_31", "ptr_32", "ptr_63"),
        "read_mode": ("single", "continuous"),
        "read_latency_class": ("t_plus_1", "not_t_plus_1"),
        "read_flag": ("flag_0", "flag_1"),
    },
    "gpamem.cov_offset": {
        "offset_value": ("off_0", "off_1", "off_31", "off_other"),
        "is_rvc": ("rvc_0", "rvc_1"),
        "offset_combo": (
            "off0_rvc0",
            "off0_rvc1",
            "off1_rvc0",
            "off1_rvc1",
            "off31_rvc0",
            "off31_rvc1",
        ),
        "stored_class": ("zero", "one", "max", "max_minus_one", "sign_bit", "middle", "not_observed"),
        "underflow_class": ("minus2_from_zero", "minus2_from_one", "not_underflow"),
        "flag_passthrough": ("match", "mismatch", "not_observed"),
    },
    "gpamem.cov_bypass": {
        "same_cycle_wen": ("wen_0", "wen_1"),
        "same_cycle_valid": ("valid_0", "valid_1"),
        "bypass_kind": (
            "hit_same_addr",
            "miss_same_bank",
            "miss_diff_bank",
            "reset_suppressed",
            "not_observed",
        ),
        "bypass_result_class": (
            "uses_wdata",
            "uses_old_stored",
            "suppressed_old_stored",
            "not_observed",
        ),
    },
    "gpamem.cov_bank": {
        "bank_read_valid": ("valid_0", "valid_1"),
        "bank_id": ("bank_0", "bank_1", "bank_2", "bank_3"),
        "read_bank_id": ("bank_0", "bank_1", "bank_2", "bank_3"),
        "addr_boundary": ("addr_0", "addr_63", "interior"),
        "bank_entry": ("entry_0", "entry_15", "interior"),
        "parallel_direction": ("write_a_read_b", "write_b_read_a", "not_observed"),
        "unselected_bank_preserved": ("preserved", "changed", "not_observed"),
    },
    "gpamem.cov_idle": {
        "idle_valid": ("valid_0", "valid_1"),
        "idle_length": ("len_1", "len_2", "len_3", "none"),
        "idle_write_same_addr": ("no_write", "same_addr_write"),
        "idle_output_class": (
            "hold",
            "changed_by_same_addr_write",
            "changed_by_array",
            "not_observed",
        ),
        "idle_read_flag": ("flag_0", "flag_1"),
    },
    "gpamem.cov_reset": {
        "reset_level": ("low", "high"),
        "reset_window": ("sampled_uncommitted", "idle_cycle", "not_observed"),
        "canceled_write_class": (
            "absent_old_value_kept",
            "present_new_value_leaked",
            "not_observed",
        ),
        "committed_preserved": ("preserved", "changed", "not_observed"),
        "wen_release_class": ("held_commit_once", "revoked_no_commit", "not_observed"),
        "reset_scope_class": (
            "only_wen_dup_last",
            "array_cleared",
            "context_cleared",
            "not_observed",
        ),
    },
}

#: Logical field -> real pin used for direct binding.  Fields not listed are
#: transaction-derived and are supplied by CoverageContext from a monitor
#: snapshot (see CoverageSample); they never read an internal DUT register.
DIRECT_FIELDS: Dict[str, Dict[str, str]] = {
    "gpamem.cov_write": {
        "write_enable": WEN,
        "write_entry": WADDR,
        "write_flag": WFLAG,
    },
    "gpamem.cov_read": {
        "read_valid": RVALID,
        "read_ptr": FTPTR,
        "read_flag": RFLAG,
    },
    "gpamem.cov_offset": {
        "offset_value": FTQOFF,
        "is_rvc": ISRVC,
    },
    "gpamem.cov_bypass": {
        "same_cycle_wen": WEN,
        "same_cycle_valid": RVALID,
    },
    "gpamem.cov_bank": {
        "bank_read_valid": RVALID,
    },
    "gpamem.cov_idle": {
        "idle_valid": RVALID,
        "idle_read_flag": RFLAG,
    },
    "gpamem.cov_reset": {
        "reset_level": "reset",
    },
}


# ---------------------------------------------------------------------------
# Traceability metadata (group -> requirement -> checkpoint -> scenario).
# ---------------------------------------------------------------------------

#: The complete ID inventory from the two signed specification files.  The
#: module refuses (in validate_definition_consistency) to reference anything
#: outside these sets, so a typo cannot silently create a new ID.
REQUIREMENT_IDS: Tuple[str, ...] = (
    "R-WRITE-ENTRY",
    "R-WRITE-COMMIT",
    "R-WRITE-ORDER",
    "R-WRITE-OBSERVE",
    "R-READ-ACCEPT",
    "R-READ-RETURN",
    "R-OFFSET-FORMULA",
    "R-OFFSET-ENCODING",
    "R-BYPASS",
    "R-BANK",
    "R-IDLE",
    "R-RESET-EFFECT",
    "R-RESET-WEN-HOLD",
    "R-RESET-UNDEFINED",
    "R-ENTRY-LIFECYCLE",
    "R-RESET-WEN-RELOAD",
    "R-RESET-EDGE-RACE",
)

CHECKPOINT_IDS: Tuple[str, ...] = (
    "C-WRITE-COMMIT",
    "C-WRITE-ORDER",
    "C-READ-DATA",
    "C-OFFSET-FORMULA",
    "C-BYPASS",
    "C-BANK",
    "C-IDLE",
    "C-RESET-EFFECT",
    "C-RESET-WEN-HOLD",
    "C-OPEN-RESET",
    "C-OPEN-LIFECYCLE",
    "C-WRITE-ENTRY-ACCEPT",
    "C-WRITE-OBSERVE",
    "C-READ-ACCEPT",
    "C-OFFSET-ENCODING",
    "C-RESET-WEN-RELOAD",
    "C-RESET-EDGE-RACE",
)

SCENARIO_IDS: Tuple[str, ...] = (
    "SC-WRITE-ACCEPT-BOUNDARY",
    "SC-WRITE-COMMIT-LEDGER",
    "SC-WRITE-ORDER-OVERWRITE",
    "SC-WRITE-NO-RESPONSE",
    "SC-READ-ACCEPT-PTR-BOUNDARY",
    "SC-READ-SINGLE-BACKTOBACK",
    "SC-OFFSET-FORMULA-MATRIX",
    "SC-OFFSET-UNDERFLOW-WRAP",
    "SC-BYPASS-HIT-SAME-ADDR",
    "SC-BYPASS-MISS-SAME-BANK",
    "SC-BYPASS-MISS-DIFF-BANK",
    "SC-BYPASS-RESET-SUPPRESS",
    "SC-BANK-PARALLEL-RW",
    "SC-BANK-ENTRY-BOUNDARY",
    "SC-IDLE-LENGTHS",
    "SC-IDLE-WRITE-HOLD",
    "SC-RESET-CANCEL-UNCOMMITTED",
    "SC-RESET-PRESERVE-COMMITTED",
    "SC-RESET-WEN-HOLD-COMMIT",
    "SC-RESET-WEN-REVOKE-NOCOMMIT",
    "SC-OFFSET-ENCODING-DEFERRED",
    "SC-RESET-UNDEFINED-DEFERRED",
    "SC-ENTRY-LIFECYCLE-DEFERRED",
    "SC-RESET-WEN-RELOAD-DEFERRED",
    "SC-RESET-EDGE-RACE-OOD",
)

ACTIVE_SCENARIO_IDS: Tuple[str, ...] = SCENARIO_IDS[:20]

GROUP_TRACEABILITY: Dict[str, Dict[str, Any]] = {
    "gpamem.cov_write": {
        "cov_id": "COV-WRITE",
        "requirements": (
            "R-WRITE-ENTRY",
            "R-WRITE-COMMIT",
            "R-WRITE-ORDER",
            "R-WRITE-OBSERVE",
        ),
        "checkpoints": (
            "C-WRITE-ENTRY-ACCEPT",
            "C-WRITE-COMMIT",
            "C-WRITE-ORDER",
            "C-WRITE-OBSERVE",
        ),
        "scenarios": (
            "SC-WRITE-ACCEPT-BOUNDARY",
            "SC-WRITE-COMMIT-LEDGER",
            "SC-WRITE-ORDER-OVERWRITE",
            "SC-WRITE-NO-RESPONSE",
        ),
        "observation_ports": (
            "io_fromIFU_gpAddrMem_wen/waddr/wdata_gpaddr/"
            "wdata_isForVSnonLeafPTE at the wen=1 rising edge; "
            "io_exceptionReadData_gpaddr/isForVSnonLeafPTE at T+2 "
            "(T+1 is bypass only)"
        ),
        "sample_phase": "wen=1 rising edge T for accept; T+2 normal readback",
        "closing_standard": (
            "entry 0/63, bank 0..3 and all-zero/all-one data sampled and "
            "compared; every accepted write has one T+2 readback equal to the "
            "shadow array; unselected/unwritten controls checked"
        ),
        "sampling_mode": "direct pins plus monitor snapshot for history classes",
    },
    "gpamem.cov_read": {
        "cov_id": "COV-READ",
        "requirements": ("R-READ-ACCEPT", "R-READ-RETURN"),
        "checkpoints": ("C-READ-ACCEPT", "C-READ-DATA"),
        "scenarios": (
            "SC-READ-ACCEPT-PTR-BOUNDARY",
            "SC-READ-SINGLE-BACKTOBACK",
        ),
        "observation_ports": (
            "io_exceptionReadAddr_valid/bits_ftqPtr_value/bits_ftqOffset/"
            "bits_isRVC at the valid=1 rising edge; "
            "io_exceptionReadData_gpaddr/isForVSnonLeafPTE at T+1"
        ),
        "sample_phase": "valid=1 rising edge T; output compared at T+1",
        "closing_standard": (
            "ftqPtr 0 and 63 hit; single read and 4-cycle back-to-back read "
            "hit; every accepted read has exactly one T+1 comparison"
        ),
        "sampling_mode": "direct pins plus monitor snapshot for read-run class",
    },
    "gpamem.cov_offset": {
        "cov_id": "COV-OFFSET",
        "requirements": ("R-OFFSET-FORMULA",),
        "checkpoints": ("C-OFFSET-FORMULA",),
        "scenarios": (
            "SC-OFFSET-FORMULA-MATRIX",
            "SC-OFFSET-UNDERFLOW-WRAP",
        ),
        "observation_ports": (
            "io_exceptionReadAddr_bits_ftqOffset/bits_isRVC at the valid=1 "
            "edge; io_exceptionReadData_gpaddr at T+1; flag compared "
            "separately from the offset sum"
        ),
        "sample_phase": "T accept; T+1 gpaddr and flag",
        "closing_standard": (
            "all six ftqOffset x isRVC combinations hit; stored 0/1/max/mid "
            "hit; out-stored mod 2^56 difference equals the independent "
            "formula; -2 from stored 0 and 1 both hit; flag match checked"
        ),
        "sampling_mode": "direct pins plus monitor snapshot for stored/formula classes",
    },
    "gpamem.cov_bypass": {
        "cov_id": "COV-BYPASS",
        "requirements": ("R-BYPASS",),
        "checkpoints": ("C-BYPASS",),
        "scenarios": (
            "SC-BYPASS-HIT-SAME-ADDR",
            "SC-BYPASS-MISS-SAME-BANK",
            "SC-BYPASS-MISS-DIFF-BANK",
            "SC-BYPASS-RESET-SUPPRESS",
        ),
        "observation_ports": (
            "io_fromIFU_gpAddrMem_* and io_exceptionReadAddr_* at the same "
            "rising edge; io_exceptionReadData_gpaddr/isForVSnonLeafPTE at "
            "T+1 and T+2 readback"
        ),
        "sample_phase": "T common accept; T+1 commit window; T+2 readback",
        "closing_standard": (
            "same-address hit plus same-bank different-entry and different-"
            "bank same-entry non-hits all hit; T+1 equals wdata only on the "
            "full 6-bit hit; T+2 readback confirms commit; reset-suppressed "
            "sample kept separate from the normal hit verdict"
        ),
        "sampling_mode": "direct gating pins plus monitor snapshot classification",
    },
    "gpamem.cov_bank": {
        "cov_id": "COV-BANK",
        "requirements": ("R-BANK",),
        "checkpoints": ("C-BANK",),
        "scenarios": (
            "SC-BANK-PARALLEL-RW",
            "SC-BANK-ENTRY-BOUNDARY",
        ),
        "observation_ports": (
            "io_fromIFU_gpAddrMem_waddr[5:4]/[3:0] and "
            "io_exceptionReadAddr_bits_ftqPtr_value[5:4]/[3:0] at the accept "
            "edge; io_exceptionReadData_* at T+1 and T+2"
        ),
        "sample_phase": "T accept; T+1 read; T+2 normal readback",
        "closing_standard": (
            "bank 0..3, address 0/63 and bank entry 0/15 all hit; both "
            "parallel directions exercised; unselected bank read back "
            "unchanged"
        ),
        "sampling_mode": "direct read-valid pin plus monitor snapshot classification",
    },
    "gpamem.cov_idle": {
        "cov_id": "COV-IDLE",
        "requirements": ("R-IDLE",),
        "checkpoints": ("C-IDLE",),
        "scenarios": ("SC-IDLE-LENGTHS", "SC-IDLE-WRITE-HOLD"),
        "observation_ports": (
            "io_exceptionReadAddr_valid=0 cycles and "
            "io_exceptionReadData_gpaddr/isForVSnonLeafPTE per cycle"
        ),
        "sample_phase": "each valid=0 rising edge; following valid read at its own T+1",
        "closing_standard": (
            "idle runs of 1/2/3 cycles each hit; first valid read after each "
            "run compares at its own T+1; empty-cycle output changes are "
            "recorded but never enter the transaction queue"
        ),
        "sampling_mode": "direct valid/output pins plus monitor snapshot run length",
    },
    "gpamem.cov_reset": {
        "cov_id": "COV-RESET",
        "requirements": ("R-RESET-EFFECT", "R-RESET-WEN-HOLD"),
        "checkpoints": ("C-RESET-EFFECT", "C-RESET-WEN-HOLD"),
        "scenarios": (
            "SC-RESET-CANCEL-UNCOMMITTED",
            "SC-RESET-PRESERVE-COMMITTED",
            "SC-RESET-WEN-HOLD-COMMIT",
            "SC-RESET-WEN-REVOKE-NOCOMMIT",
        ),
        "observation_ports": (
            "reset level at the rising edge; sampled-uncommitted and "
            "idle-cycle windows; io_exceptionReadData_gpaddr/"
            "isForVSnonLeafPTE after release (T+2)"
        ),
        "sample_phase": "reset async high; release edge; T+2 readback",
        "closing_standard": (
            "write-sampled-not-committed and idle-cycle windows both hit; "
            "canceled write does not change the entry; committed content and "
            "read context remain; held-wen and revoked-wen pair recorded"
        ),
        "sampling_mode": "direct reset pin plus monitor snapshot window classification",
    },
}

#: Per-field sampling phase and comparison owner.  These strings name the
#: future checker/assertion location; this module does not implement it.
FIELD_META: Dict[str, Dict[str, Tuple[str, str]]] = {
    "gpamem.cov_write": {
        "write_enable": ("T wen=1 rising edge", "checker C-WRITE-ENTRY-ACCEPT"),
        "write_entry": ("T wen=1 rising edge", "checker C-WRITE-ENTRY-ACCEPT; T+2 C-WRITE-COMMIT"),
        "write_bank": ("T wen=1 rising edge", "checker C-WRITE-COMMIT per-bank shadow"),
        "write_data_class": ("T wen=1 rising edge", "checker C-WRITE-COMMIT 56-bit compare"),
        "write_flag": ("T wen=1 rising edge", "checker C-WRITE-COMMIT flag compare"),
        "write_order_class": ("T of accepted write", "checker C-WRITE-ORDER history"),
        "write_commit_readback": ("T+2 readback", "checker C-WRITE-COMMIT/C-WRITE-OBSERVE"),
    },
    "gpamem.cov_read": {
        "read_valid": ("T valid=1 rising edge", "checker C-READ-ACCEPT"),
        "read_ptr": ("T valid=1 rising edge", "checker C-READ-ACCEPT; T+1 C-READ-DATA"),
        "read_mode": ("T accepted-read run", "checker C-READ-DATA per-accept pairing"),
        "read_latency_class": ("T+1 output", "checker C-READ-DATA fixed delay"),
        "read_flag": ("T+1 output", "checker C-READ-DATA flag compare"),
    },
    "gpamem.cov_offset": {
        "offset_value": ("T valid=1 rising edge", "checker C-OFFSET-FORMULA input"),
        "is_rvc": ("T valid=1 rising edge", "checker C-OFFSET-FORMULA input"),
        "offset_combo": ("T valid=1 rising edge", "checker C-OFFSET-FORMULA six combinations"),
        "stored_class": ("T+1 with write history", "checker C-OFFSET-FORMULA difference"),
        "underflow_class": ("T+1 underflow sample", "checker C-OFFSET-FORMULA wrap"),
        "flag_passthrough": ("T+1 output flag", "checker C-OFFSET-FORMULA flag separate"),
    },
    "gpamem.cov_bypass": {
        "same_cycle_wen": ("T common edge", "checker C-BYPASS write side"),
        "same_cycle_valid": ("T common edge", "checker C-BYPASS read side"),
        "bypass_kind": ("T+1 commit window", "checker C-BYPASS hit/non-hit classes"),
        "bypass_result_class": ("T+1 output", "checker C-BYPASS T+1 then T+2 readback"),
    },
    "gpamem.cov_bank": {
        "bank_read_valid": ("T accept edge", "checker C-BANK parallel read"),
        "bank_id": ("T write accept", "checker C-BANK write bank"),
        "read_bank_id": ("T read accept", "checker C-BANK read bank"),
        "addr_boundary": ("T write accept", "checker C-BANK boundary readback"),
        "bank_entry": ("T write accept", "checker C-BANK entry boundary"),
        "parallel_direction": ("T common edge", "checker C-BANK both directions"),
        "unselected_bank_preserved": ("T+2 readback", "checker C-BANK unselected hold"),
    },
    "gpamem.cov_idle": {
        "idle_valid": ("every rising edge", "checker C-IDLE not a transaction"),
        "idle_length": ("each valid=0 edge", "checker C-IDLE 1/2/3 lengths"),
        "idle_write_same_addr": ("valid=0 cycle", "checker C-IDLE same-address write"),
        "idle_output_class": ("valid=0 cycle output", "checker C-IDLE output not registered"),
        "idle_read_flag": ("valid=0 cycle output", "checker C-IDLE output observed"),
    },
    "gpamem.cov_reset": {
        "reset_level": ("every rising edge", "checker C-RESET-EFFECT window record"),
        "reset_window": ("reset rising edge", "checker C-RESET-EFFECT two windows"),
        "canceled_write_class": ("T+2 after release", "checker C-RESET-EFFECT canceled write"),
        "committed_preserved": ("after release", "checker C-RESET-EFFECT array retained"),
        "wen_release_class": ("release edge", "checker C-RESET-WEN-HOLD paired control"),
        "reset_scope_class": ("after release", "checker C-RESET-EFFECT three effects"),
    },
}

#: Bin-level legal-entry overrides.  A missing key means the whole group's
#: declared scenario set is the legal entry set for that bin.
BIN_SCENARIO_OVERRIDES: Dict[Tuple[str, str, str], Tuple[str, ...]] = {
    ("gpamem.cov_write", "write_order_class", "same_addr_overwrite"): (
        "SC-WRITE-ORDER-OVERWRITE",
    ),
    ("gpamem.cov_write", "write_order_class", "different_addr"): (
        "SC-WRITE-ORDER-OVERWRITE",
    ),
    ("gpamem.cov_write", "write_commit_readback", "committed_match"): (
        "SC-WRITE-COMMIT-LEDGER",
    ),
    ("gpamem.cov_write", "write_commit_readback", "not_observed"): (
        "SC-WRITE-NO-RESPONSE",
    ),
    ("gpamem.cov_offset", "underflow_class", "minus2_from_zero"): (
        "SC-OFFSET-UNDERFLOW-WRAP",
    ),
    ("gpamem.cov_offset", "underflow_class", "minus2_from_one"): (
        "SC-OFFSET-UNDERFLOW-WRAP",
    ),
    ("gpamem.cov_bypass", "bypass_kind", "hit_same_addr"): (
        "SC-BYPASS-HIT-SAME-ADDR",
    ),
    ("gpamem.cov_bypass", "bypass_kind", "miss_same_bank"): (
        "SC-BYPASS-MISS-SAME-BANK",
    ),
    ("gpamem.cov_bypass", "bypass_kind", "miss_diff_bank"): (
        "SC-BYPASS-MISS-DIFF-BANK",
    ),
    ("gpamem.cov_bypass", "bypass_kind", "reset_suppressed"): (
        "SC-BYPASS-RESET-SUPPRESS",
    ),
    ("gpamem.cov_bank", "parallel_direction", "write_a_read_b"): (
        "SC-BANK-PARALLEL-RW",
    ),
    ("gpamem.cov_bank", "parallel_direction", "write_b_read_a"): (
        "SC-BANK-PARALLEL-RW",
    ),
    ("gpamem.cov_idle", "idle_length", "len_1"): ("SC-IDLE-LENGTHS",),
    ("gpamem.cov_idle", "idle_length", "len_2"): ("SC-IDLE-LENGTHS",),
    ("gpamem.cov_idle", "idle_length", "len_3"): ("SC-IDLE-LENGTHS",),
    ("gpamem.cov_idle", "idle_write_same_addr", "same_addr_write"): (
        "SC-IDLE-WRITE-HOLD",
    ),
    ("gpamem.cov_reset", "reset_window", "sampled_uncommitted"): (
        "SC-RESET-CANCEL-UNCOMMITTED",
    ),
    ("gpamem.cov_reset", "reset_window", "idle_cycle"): (
        "SC-RESET-PRESERVE-COMMITTED",
    ),
    ("gpamem.cov_reset", "wen_release_class", "held_commit_once"): (
        "SC-RESET-WEN-HOLD-COMMIT",
    ),
    ("gpamem.cov_reset", "wen_release_class", "revoked_no_commit"): (
        "SC-RESET-WEN-REVOKE-NOCOMMIT",
    ),
}

#: group -> field -> bin label -> legal entry / phase / comparison owner.
#: This table is built only from the declared metadata and is checked against
#: BIN_LABELS by validate_definition_consistency().
BIN_ACCEPTANCE: Dict[str, Dict[str, Dict[str, Any]]] = {}


def _build_bin_acceptance() -> Dict[str, Dict[str, Dict[str, Any]]]:
    table: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for group_name, fields in BIN_LABELS.items():
        meta = GROUP_TRACEABILITY[group_name]
        table[group_name] = {}
        for field_name, labels in fields.items():
            phase, comparison = FIELD_META[group_name][field_name]
            for label in labels:
                key = field_name + "." + label
                scenarios = BIN_SCENARIO_OVERRIDES.get(
                    (group_name, field_name, label), meta["scenarios"]
                )
                table[group_name][key] = {
                    "cov_id": meta["cov_id"],
                    "requirements": meta["requirements"],
                    "checkpoints": meta["checkpoints"],
                    "scenarios": scenarios,
                    "sample_phase": phase,
                    "comparison_owner": comparison,
                }
    return table


BIN_ACCEPTANCE = _build_bin_acceptance()


# ---------------------------------------------------------------------------
# Monitor snapshot and transaction-derived classification.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CoverageSample:
    """One monitor snapshot delivered to the coverage context.

    The monitor owns capture: it reads all 12 ports at the accepted edge (or
    at the phase named by the group) and fills the transaction facts below.
    No field is read from a DUT internal register.  The optional notes are the
    monitor's independently derived classes; this module only validates and
    buckets them.
    """

    cycle: int = 0
    reset: int = 0
    wen: int = 0
    waddr: int = 0
    wdata_gpaddr: int = 0
    wdata_flag: int = 0
    read_valid: int = 0
    ftq_ptr: int = 0
    ftq_offset: int = 0
    is_rvc: int = 0
    read_gpaddr: int = 0
    read_flag: int = 0
    write_accepted: bool = False
    read_accepted: bool = False
    read_output_is_t1: bool = False
    stored_gpaddr: Optional[int] = None
    stored_flag: Optional[int] = None
    accepted_read_run: int = 1
    empty_run_length: int = 0
    notes: Mapping[str, Any] = field(default_factory=dict)


BYPASS_KINDS = (
    "hit_same_addr",
    "miss_same_bank",
    "miss_diff_bank",
    "reset_suppressed",
    "not_observed",
)

BYPASS_RESULTS = (
    "uses_wdata",
    "uses_old_stored",
    "suppressed_old_stored",
    "not_observed",
)

RESET_WINDOWS = ("sampled_uncommitted", "idle_cycle", "not_observed")


def classify_gpaddr(value: int) -> str:
    """Classify a 56-bit stored/written value for the plan bins."""
    value = int(value) & MAX_GPADDR
    if value == 0:
        return "zero"
    if value == 1:
        return "one"
    if value == MAX_GPADDR:
        return "max"
    if value == MAX_GPADDR - 1:
        return "max_minus_one"
    if value == SIGN_BIT_GPADDR:
        return "sign_bit"
    if value == 0x0123456789ABCD:
        return "middle"
    return "not_observed"


def classify_read_mode(accepted_run: int) -> str:
    """Single read versus back-to-back run (>=2 accepted reads)."""
    return "continuous" if int(accepted_run) >= 2 else "single"


def classify_offset_combo(offset: int, is_rvc: int) -> str:
    """Return one of the six required ftqOffset x isRVC classes."""
    return "off" + str(int(offset)) + "_rvc" + str(int(is_rvc))


def classify_underflow(offset: int, is_rvc: int, stored: Optional[int]) -> str:
    """Classify the -2 underflow samples required by SC-OFFSET-UNDERFLOW-WRAP."""
    if int(offset) != 0 or int(is_rvc) != 0:
        return "not_underflow"
    if stored is None:
        return "not_underflow"
    if int(stored) == 0:
        return "minus2_from_zero"
    if int(stored) == 1:
        return "minus2_from_one"
    return "not_underflow"


def classify_flag_passthrough(read_flag: Optional[int], stored_flag: Optional[int]) -> str:
    """Flag must equal the stored flag and must not enter the offset sum."""
    if read_flag is None or stored_flag is None:
        return "not_observed"
    return "match" if int(read_flag) == int(stored_flag) else "mismatch"


def _normalize(value: Any, allowed: Tuple[str, ...], default: str = "not_observed") -> str:
    return value if value in allowed else default


class CoverageContext:
    """Stateful bridge between monitor snapshots and bound cover points.

    The environment creates one context per Execution, passes it to
    build_coverage(), and calls observe(snapshot) from the single monitor
    consumer path before the sampling edge.  Derived fields are exposed as
    zero-argument callables in the bind fields; direct fields are bound to the
    real pins instead.  No simulation is started here.
    """

    def __init__(self) -> None:
        self._last: Optional[CoverageSample] = None
        self._derived: Dict[str, Any] = {}
        self._prev_accepted: bool = False
        self._prev_waddr: Optional[int] = None

    # -- lifecycle ---------------------------------------------------------
    def observe(self, sample: CoverageSample) -> Mapping[str, Any]:
        """Record one snapshot and return its derived coverage field values."""
        if not isinstance(sample, CoverageSample):
            raise TypeError("observe() expects a CoverageSample")
        derived = self._derive(sample)
        self._derived = derived
        self._prev_accepted = bool(sample.write_accepted)
        if sample.write_accepted:
            self._prev_waddr = int(sample.waddr)
        self._last = sample
        return dict(derived)

    def value(self, field_name: str) -> Any:
        """Return the latest derived value for one bound cover point."""
        return self._derived.get(field_name)

    def snapshot(self) -> Optional[CoverageSample]:
        return self._last

    def reset(self) -> None:
        self._last = None
        self._derived = {}
        self._prev_accepted = False
        self._prev_waddr = None

    # -- classification ----------------------------------------------------
    def _derive(self, sample: CoverageSample) -> Dict[str, Any]:
        notes = sample.notes or {}
        read_flag = int(sample.read_flag) if sample.read_accepted or sample.read_output_is_t1 else None

        if sample.write_accepted:
            if self._prev_accepted and self._prev_waddr == int(sample.waddr):
                order = "same_addr_overwrite"
            elif self._prev_accepted:
                order = "different_addr"
            else:
                order = "single_write"
        else:
            order = "no_write"

        idle_write = notes.get("idle_write_same_addr")
        if idle_write is None:
            held_ptr = self._last.ftq_ptr if self._last is not None else None
            if (
                int(sample.read_valid) == 0
                and int(sample.wen) == 1
                and held_ptr is not None
                and int(sample.waddr) == int(held_ptr)
            ):
                idle_write = "same_addr_write"
            else:
                idle_write = "no_write"

        return {
            "write_bank": int(sample.waddr) >> 4,
            "write_data_class": classify_gpaddr(int(sample.wdata_gpaddr)),
            "write_order_class": order,
            "write_commit_readback": _normalize(
                notes.get("write_commit_readback"),
                ("committed_match", "committed_mismatch", "not_observed"),
            ),
            "read_mode": classify_read_mode(sample.accepted_read_run),
            "read_latency_class": (
                "t_plus_1" if sample.read_output_is_t1 else "not_t_plus_1"
            ),
            "offset_combo": classify_offset_combo(sample.ftq_offset, sample.is_rvc),
            "stored_class": (
                classify_gpaddr(sample.stored_gpaddr)
                if sample.stored_gpaddr is not None
                else "not_observed"
            ),
            "underflow_class": classify_underflow(
                sample.ftq_offset, sample.is_rvc, sample.stored_gpaddr
            ),
            "flag_passthrough": classify_flag_passthrough(
                read_flag, sample.stored_flag
            ),
            "bypass_kind": _normalize(notes.get("bypass_kind"), BYPASS_KINDS),
            "bypass_result_class": _normalize(
                notes.get("bypass_result_class"), BYPASS_RESULTS
            ),
            "bank_id": int(sample.waddr) >> 4,
            "read_bank_id": int(sample.ftq_ptr) >> 4,
            "addr_boundary": (
                "addr_0"
                if int(sample.waddr) == 0
                else "addr_63"
                if int(sample.waddr) == 63
                else "interior"
            ),
            "bank_entry": (
                "entry_0"
                if (int(sample.waddr) & 0xF) == 0
                else "entry_15"
                if (int(sample.waddr) & 0xF) == 15
                else "interior"
            ),
            "parallel_direction": _normalize(
                notes.get("parallel_direction"),
                ("write_a_read_b", "write_b_read_a", "not_observed"),
            ),
            "unselected_bank_preserved": (
                "preserved"
                if notes.get("unselected_bank_preserved") is True
                else "changed"
                if notes.get("unselected_bank_preserved") is False
                else "not_observed"
            ),
            "idle_length": (
                "len_1"
                if int(sample.empty_run_length) == 1
                else "len_2"
                if int(sample.empty_run_length) == 2
                else "len_3"
                if int(sample.empty_run_length) >= 3
                else "none"
            ),
            "idle_write_same_addr": idle_write,
            "idle_output_class": _normalize(
                notes.get("idle_output_class"),
                (
                    "hold",
                    "changed_by_same_addr_write",
                    "changed_by_array",
                    "not_observed",
                ),
            ),
            "reset_window": _normalize(notes.get("reset_window"), RESET_WINDOWS),
            "canceled_write_class": _normalize(
                notes.get("canceled_write_class"),
                (
                    "absent_old_value_kept",
                    "present_new_value_leaked",
                    "not_observed",
                ),
            ),
            "committed_preserved": _normalize(
                notes.get("committed_preserved"),
                ("preserved", "changed", "not_observed"),
            ),
            "wen_release_class": _normalize(
                notes.get("wen_release_class"),
                ("held_commit_once", "revoked_no_commit", "not_observed"),
            ),
            "reset_scope_class": _normalize(
                notes.get("reset_scope_class"),
                (
                    "only_wen_dup_last",
                    "array_cleared",
                    "context_cleared",
                    "not_observed",
                ),
            ),
        }


# ---------------------------------------------------------------------------
# Assembly interface used by the later environment.
# ---------------------------------------------------------------------------

def _require_ports(pins: Any) -> None:
    missing = [name for name in PIN_NAMES if not hasattr(pins, name)]
    if missing:
        raise AttributeError(
            "GPAMem coverage bind plan requires the real top-level pins "
            + ", ".join(missing)
        )


def definitions() -> Mapping[str, CoverGroupDef]:
    """Return the formal group definitions (no runtime object created)."""
    return {group.name: group for group in FORMAL_GROUPS}


def groups() -> Tuple[Any, ...]:
    """Instantiate the seven formal groups without binding or Execution."""
    return tuple(group.instantiate(group.name) for group in FORMAL_GROUPS)


def build_coverage(
    backend: Any,
    clock: Any,
    pins: Any,
    context: Optional[CoverageContext] = None,
) -> Any:
    """Bind the formal groups and return an Execution with coverage attached.

    Direct cover points bind the real pins listed in DIRECT_FIELDS.  Derived
    cover points bind a callable reading CoverageContext, which the monitor
    feeds through observe().  The caller owns the ctx and may also obtain it
    from the returned Execution attribute gpamem_coverage_context.
    """
    _require_ports(pins)
    ctx = context if context is not None else CoverageContext()
    runtime_groups = []
    for definition in FORMAL_GROUPS:
        group_name = definition.name
        group = definition.instantiate(group_name)
        direct = DIRECT_FIELDS.get(group_name, {})
        fields: Dict[str, Any] = {}
        for field_name in BIN_LABELS[group_name]:
            if field_name in direct:
                fields[field_name] = getattr(pins, direct[field_name])
            else:
                fields[field_name] = partial(ctx.value, field_name)
        group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
        runtime_groups.append(group)
    execution = Execution(backend, coverage=runtime_groups)
    try:
        execution.gpamem_coverage_context = ctx
        execution.gpamem_coverage_groups = tuple(runtime_groups)
    except AttributeError:
        # Execution may be slotted; the caller can keep its own ctx.
        pass
    return execution


def attach(backend: Any, clock: Any, pins: Any, context: Optional[CoverageContext] = None) -> Any:
    """Alias kept for environments that name the assembly step attach()."""
    return build_coverage(backend, clock, pins, context=context)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, never a formal target).
# ---------------------------------------------------------------------------

AUX_GROUP_NAME = "gpamem.coverage.selftest"

AUX_SELFTEST = CoverGroupDef(
    AUX_GROUP_NAME,
    (
        _cp(
            "classifier",
            {
                "ok": _v("ok"),
                "mismatch": _v("mismatch"),
            },
            "AUX-SELFTEST",
            (),
            (),
            "local sample only; capture=False; never counted in COV targets",
            "selftest_report() local assertion only",
        ),
    ),
    # capture=False is applied at instantiation below; the auxiliary group is
    # excluded from FORMAL_GROUPS and from build_coverage().
)


def build_selftest_group(name: str = AUX_GROUP_NAME) -> Any:
    """Create the auxiliary group explicitly opt-out of managed capture."""
    return AUX_SELFTEST.instantiate(name, capture=False)


def selftest_report(group: Any, require_ok: bool = True) -> Any:
    """Read the local report of the auxiliary group and assert its isolation."""
    if getattr(group, "name", AUX_GROUP_NAME) != AUX_GROUP_NAME:
        raise AssertionError("selftest_report() only accepts the auxiliary group")
    if AUX_GROUP_NAME in FORMAL_GROUP_NAMES:
        raise AssertionError("auxiliary group must never be a formal target")
    report = group.report()
    if require_ok and report is None:
        raise AssertionError("auxiliary coverage report() returned no data")
    return report


# ---------------------------------------------------------------------------
# Deferred / out-of-domain items: kept visible, never formal PASS targets.
# ---------------------------------------------------------------------------

DEFERRED_OPEN_ITEMS: Dict[str, Dict[str, Any]] = {
    "R-OFFSET-ENCODING": {
        "checkpoint": "C-OFFSET-ENCODING",
        "scenario": "SC-OFFSET-ENCODING-DEFERRED",
        "status": "deferred",
        "basis": "open",
        "open_item": "O-PARAM-01",
        "reason": (
            "isRVC encoding, halfword unit and the -2 correction have no "
            "independent interface specification; only the bounded formula "
            "2*ftqOffset - 2*(~isRVC) is checked by COV-OFFSET"
        ),
        "owner": "IFU and exception-path field specification",
        "close_condition": "provide versioned ftqOffset/isRVC encoding and instruction-length rules",
    },
    "R-RESET-UNDEFINED": {
        "checkpoint": "C-OPEN-RESET",
        "scenario": "SC-RESET-UNDEFINED-DEFERRED",
        "status": "deferred",
        "basis": "open",
        "open_item": "O-RESET-01",
        "reason": (
            "post-reset array/read-address/offset initial values are undefined "
            "and the release edge is not synchronized inside the DUT"
        ),
        "owner": "system reset and initialization specification",
        "close_condition": "provide reset/init spec and prove synchronized release",
    },
    "R-ENTRY-LIFECYCLE": {
        "checkpoint": "C-OPEN-LIFECYCLE",
        "scenario": "SC-ENTRY-LIFECYCLE-DEFERRED",
        "status": "deferred",
        "basis": "open",
        "open_item": "O-ENV-02",
        "reason": (
            "no valid bit; read-before-write and same-cycle same-address "
            "exclusion depend on external producer guarantees"
        ),
        "owner": "IFU and integration contract",
        "close_condition": "provide entry lifecycle and address-exclusion contract",
    },
    "R-RESET-WEN-RELOAD": {
        "checkpoint": "C-RESET-WEN-RELOAD",
        "scenario": "SC-RESET-WEN-RELOAD-DEFERRED",
        "status": "deferred",
        "basis": "inferred",
        "open_item": "D-RESET-WEN-RELOAD",
        "reason": (
            "release-edge re-capture of the current payload is an RTL-refined "
            "boundary; the producer protocol for changing payload during reset "
            "is not confirmed"
        ),
        "owner": "IFU write side and integration",
        "close_condition": "confirm whether waddr/wdata must stay stable or wen must be revoked",
    },
    "R-RESET-EDGE-RACE": {
        "checkpoint": "C-RESET-EDGE-RACE",
        "scenario": "SC-RESET-EDGE-RACE-OOD",
        "status": "out-of-domain",
        "basis": "open",
        "open_item": "O-RESET-EDGE-01",
        "reason": (
            "reset and array write rising edge in the same simulation instant "
            "have no explicit priority; event scheduling is tool dependent"
        ),
        "owner": "system reset specification",
        "close_condition": "define reset setup/hold relative to clock before applying the same edge",
    },
}

NON_FORMAL_IDS = frozenset(
    item_id
    for entry in DEFERRED_OPEN_ITEMS.values()
    for item_id in (entry["checkpoint"], entry["scenario"])
)

#: Open items preserved from the design/verification specifications.  This
#: module neither resolves nor closes them.
OPEN_ITEMS: Dict[str, Dict[str, str]] = {
    "O-BASELINE-01": {
        "status": "open",
        "issue": "task baseline a0c2a26cb differs from provided-document control id 41eaf381...",
        "owner": "user to confirm the identifier mapping; byte SHA-256 remains the input identity",
    },
    "O-RESET-01": {
        "status": "open",
        "issue": "post-reset initial values and release synchronization undefined",
        "owner": "system reset/initialization specification",
    },
    "O-ENV-01": {
        "status": "open",
        "issue": "no output valid; consumer sampling/payload-hold contract missing",
        "owner": "exception consumer and integration",
    },
    "O-ENV-02": {
        "status": "open",
        "issue": "no valid bit; read-before-write and address exclusion depend on external guarantees",
        "owner": "IFU and integration",
    },
    "O-PARAM-01": {
        "status": "open",
        "issue": "no parameter declaration; isRVC encoding and -2 correction basis missing",
        "owner": "IFU/exception path specification",
    },
    "O-VERIF-01": {
        "status": "open",
        "issue": "no simulation/regression/coverage run has been performed by this stage",
        "owner": "later build and execution stages",
    },
    "O-RESET-EDGE-01": {
        "status": "open",
        "issue": "same-edge reset/write priority undefined",
        "owner": "system reset specification",
    },
}

DIFFERENCES: Dict[str, Dict[str, str]] = {
    "D-BYPASS-CYCLE": {
        "status": "open",
        "note": (
            "P-BYPASS sentence conflict retained; COV-BYPASS checks the wider "
            "latched-address condition (same-cycle and held-address hit) as "
            "adopted by R-BYPASS/C-BYPASS, pending interface-owner confirmation"
        ),
    },
    "D-RESET-WEN-RELOAD": {
        "status": "open",
        "note": "release-edge re-capture is inferred from RTL; no independent oracle",
    },
    "D-RESET-EDGE-RACE": {
        "status": "open",
        "note": "same-edge priority undefined; out-of-domain until reset spec exists",
    },
    "D-PORT-COUNT": {
        "status": "recorded",
        "note": "task prose says 13 ports; RTL and appendix A declare 12; this module uses the 12 real ports",
    },
}

#: Explicit declaration of this round: definitions only, no execution credit.
EVIDENCE_STATUS: Dict[str, Any] = {
    "run": None,
    "coverage_dat": None,
    "bins_reached": 0,
    "functional_pass": None,
    "status": "not_executed",
    "declaration": (
        "This module contains coverage definitions and interfaces only. "
        "No simulation was run, no coverage.dat was produced, no bin was "
        "reached and no scenario is PASS.  Real sampling and comparison "
        "belong to the later environment/test execution stages."
    ),
}


# ---------------------------------------------------------------------------
# Executable consistency check (metadata only; not simulation).
# ---------------------------------------------------------------------------

def validate_definition_consistency() -> None:
    """Fail loudly if IDs, fields, bins or bind targets drift out of sync."""
    assert len(FORMAL_GROUPS) == 7, "exactly seven formal functional groups are required"
    assert len(FORMAL_GROUP_NAMES) == len(set(FORMAL_GROUP_NAMES)) == 7
    assert set(FORMAL_GROUP_NAMES) == set(BIN_LABELS)
    assert set(FORMAL_GROUP_NAMES) == set(GROUP_TRACEABILITY)
    assert set(FORMAL_GROUP_NAMES) == set(FIELD_META)
    assert set(FORMAL_GROUP_NAMES) == set(DIRECT_FIELDS)

    requirement_ids = set(REQUIREMENT_IDS)
    checkpoint_ids = set(CHECKPOINT_IDS)
    scenario_ids = set(SCENARIO_IDS)

    for group_name in FORMAL_GROUP_NAMES:
        meta = GROUP_TRACEABILITY[group_name]
        assert group_name.startswith(GROUP_PREFIX + "cov_"), group_name
        assert meta["cov_id"].startswith("COV-"), group_name
        assert meta["requirements"], group_name + " has no requirement"
        assert meta["checkpoints"], group_name + " has no checkpoint"
        assert meta["scenarios"], group_name + " has no scenario"
        for rid in meta["requirements"]:
            assert rid in requirement_ids, (group_name, rid)
        for cid in meta["checkpoints"]:
            assert cid in checkpoint_ids, (group_name, cid)
        for sid in meta["scenarios"]:
            assert sid in scenario_ids, (group_name, sid)
            assert sid in ACTIVE_SCENARIO_IDS, (group_name, sid, "formal group must use active scenarios")
        assert meta["observation_ports"], group_name
        assert meta["sample_phase"], group_name
        assert meta["closing_standard"], group_name

        fields = BIN_LABELS[group_name]
        assert set(fields) == set(FIELD_META[group_name]), group_name
        assert set(FIELD_META[group_name]) >= set(DIRECT_FIELDS[group_name])
        for field_name, labels in fields.items():
            assert labels, (group_name, field_name)
            assert len(labels) == len(set(labels)), (group_name, field_name, "duplicate bin")
            assert field_name in FIELD_META[group_name], (group_name, field_name)
        for field_name, pin_name in DIRECT_FIELDS[group_name].items():
            assert pin_name in PIN_WIDTHS, (group_name, field_name, pin_name)
            assert field_name in fields, (group_name, field_name)

    expected_bins = {
        (group_name, field_name + "." + label)
        for group_name, fields in BIN_LABELS.items()
        for field_name, labels in fields.items()
        for label in labels
    }
    actual_bins = {
        (group_name, key)
        for group_name, entries in BIN_ACCEPTANCE.items()
        for key in entries
    }
    assert expected_bins == actual_bins, "bin acceptance table is not in sync with bin labels"
    for group_name, entries in BIN_ACCEPTANCE.items():
        for key, entry in entries.items():
            assert entry["scenarios"], (group_name, key)
            assert entry["sample_phase"], (group_name, key)
            assert entry["comparison_owner"], (group_name, key)
            for sid in entry["scenarios"]:
                assert sid in ACTIVE_SCENARIO_IDS, (group_name, key, sid)

    deferred_requirements = set(DEFERRED_OPEN_ITEMS)
    formal_requirements = {
        rid for meta in GROUP_TRACEABILITY.values() for rid in meta["requirements"]
    }
    assert not (deferred_requirements & formal_requirements), "deferred requirement leaked into a formal group"
    assert AUX_GROUP_NAME not in FORMAL_GROUP_NAMES
    assert not any(
        item_id in BIN_LABELS or item_id in GROUP_TRACEABILITY
        for item_id in NON_FORMAL_IDS
    ), "deferred/out-of-domain id must not be a formal group"
    assert set(DIFFERENCES) >= {"D-BYPASS-CYCLE", "D-RESET-WEN-RELOAD", "D-RESET-EDGE-RACE", "D-PORT-COUNT"}


def local_selfcheck() -> Dict[str, Any]:
    """Run metadata checks plus a local classifier sample; no DUT involved."""
    validate_definition_consistency()
    ctx = CoverageContext()
    sample = CoverageSample(
        cycle=1,
        reset=0,
        wen=1,
        waddr=63,
        wdata_gpaddr=MAX_GPADDR,
        wdata_flag=1,
        read_valid=1,
        ftq_ptr=0,
        ftq_offset=0,
        is_rvc=0,
        read_gpaddr=MAX_GPADDR - 2,
        read_flag=1,
        write_accepted=True,
        read_accepted=True,
        read_output_is_t1=True,
        stored_gpaddr=0,
        stored_flag=1,
        accepted_read_run=4,
        notes={"write_commit_readback": "committed_match", "bypass_kind": "hit_same_addr"},
    )
    fields = ctx.observe(sample)
    assert fields["write_bank"] == 3
    assert fields["write_data_class"] == "max"
    assert fields["write_order_class"] == "single_write"
    assert fields["read_mode"] == "continuous"
    assert fields["offset_combo"] == "off0_rvc0"
    assert fields["stored_class"] == "zero"
    assert fields["underflow_class"] == "minus2_from_zero"
    assert fields["flag_passthrough"] == "match"
    assert fields["bypass_kind"] == "hit_same_addr"
    assert fields["bank_id"] == 3
    assert fields["bank_entry"] == "entry_15"
    assert fields["addr_boundary"] == "addr_63"
    assert EVIDENCE_STATUS["status"] == "not_executed"
    return {
        "formal_groups": list(FORMAL_GROUP_NAMES),
        "bins": sum(len(labels) for fields in BIN_LABELS.values() for labels in fields.values()),
        "derived_sample": dict(fields),
        "execution_claimed": False,
        "evidence": dict(EVIDENCE_STATUS),
    }
