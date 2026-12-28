"""Independent, transaction-level oracle for IssueQueueLdu.

The model tracks accepted uops and their source-ready state.  It never reads
DUT internals; expected fields are derived from the accepted input history and
the public configuration constants documented in the design spec.
"""

from collections import deque
from dataclasses import replace
from typing import Any

from suites.backend.int_region.testbenches.iq_ldu.transactions import LDU_FU_TYPE, SRC_READY, SRC_TYPE_XP, Uop


def _data_source(uop: Uop) -> int:
    if (uop.src_type & 1) and uop.psrc == 0:
        return 0
    if uop.src_type == 0:
        return 4
    return 8


class QueueOracle:
    """FIFO/oldest model with explicit source-ready obligations."""

    def __init__(self) -> None:
        self._pending: deque[Uop] = deque()
        self.accepted: list[Uop] = []

    def clear(self) -> None:
        self._pending.clear()
        self.accepted.clear()

    @property
    def outstanding(self) -> int:
        return len(self._pending)

    @property
    def accepted_count(self) -> int:
        return len(self.accepted)

    def accept(self, uop: Uop) -> None:
        if uop.fu_type & LDU_FU_TYPE == 0:
            raise ValueError("only LDU uops are accepted by this model")
        self._pending.append(uop)
        self.accepted.append(uop)

    def mark_ready(self, pdest: int) -> int:
        """Wake matching busy sources and return the number of entries changed."""
        changed = 0
        updated: deque[Uop] = deque()
        for uop in self._pending:
            if (
                uop.src_state != SRC_READY
                and uop.src_type == SRC_TYPE_XP
                and uop.psrc == (pdest & 0xFF)
            ):
                uop = replace(uop, src_state=SRC_READY)
                changed += 1
            updated.append(uop)
        self._pending = updated
        return changed

    def next_eligible(self) -> Uop | None:
        for uop in self._pending:
            if uop.src_state == SRC_READY:
                return uop
        return None

    def pop_expected(self) -> Uop:
        uop = self.next_eligible()
        if uop is None:
            raise LookupError("no eligible uop in independent model")
        self._pending.remove(uop)
        return uop

    @staticmethod
    def expected_deq(uop: Uop) -> dict[str, int]:
        uid = uop.uid & 0xFF
        return {
            "deq_fuType": uop.fu_type,
            "deq_robIdx_value": uid,
            "deq_chanelIdx": uop.channel & 0x7,
            "deq_rfWen": uop.rf_wen,
            "deq_fpWen": uop.fp_wen,
            "deq_vecWen": uop.vec_wen,
            "deq_v0Wen": uop.v0_wen,
            "deq_pdest": (uop.pdest or uid) & 0xFF,
            "deq_ftqIdx_value": (uop.ftq_value or uid) & 0x3F,
            "deq_ftqOffset": (uop.ftq_offset or (uid & 0x1F)) & 0x1F,
            "deq_dataSource": _data_source(uop),
            "og1_isRVC": uop.is_rvc,
            "og1_fuOpType": (uop.fu_op_type or ((uid * 7) & 0xFFF)) & 0xFFF,
            "og1_selImm": uop.sel_imm,
            "og1_imm": (uop.imm or (0x1000 + uid)) & 0xFFFFFFFF,
            "og1_vtype_illegal": uop.vtype_illegal,
            "og1_vtype_vma": uop.vtype_vma,
            "og1_vtype_vta": uop.vtype_vta,
            "og1_vtype_vsew": uop.vtype_vsew,
            "og1_vtype_vlmul": uop.vtype_vlmul,
            "og1_psrc_0": uop.psrc,
            "og1_psrcV0": uop.psrc_v0,
            "og1_psrcVl": uop.psrc_vl,
            "og1_storeSetHit": uop.store_set_hit,
            "og1_waitSqIdx_first_flag": uop.wait_sq_first,
            "og1_waitSqIdx_second_flag": uop.wait_sq_second,
            "og1_waitSqIdx_value": uop.wait_sq_value,
            "og1_loadWaitBit": uop.load_wait_bit,
            "og1_loadWaitStrict": uop.load_wait_strict,
            "og1_ssid": uop.ssid,
            "og1_lqIdx_flag": uop.lq_flag,
            "og1_lqIdx_value": uop.lq_value,
            "og1_sqIdx_first_flag": uop.sq_first_flag,
            "og1_sqIdx_second_flag": uop.sq_second_flag,
            "og1_sqIdx_value": uop.sq_value,
        }


def expected_wakeup(
    *,
    valid: int,
    rf_wen: int,
    fp_wen: int,
    pdest: int,
    rc_dest: int,
) -> dict[str, int]:
    """Expected one-cycle registered wakeupToIQ_0 output."""
    result: dict[str, Any] = {
        "wakeup_valid": int(bool(valid)),
        "wakeup_rcDest": rc_dest & 0x3F,
    }
    if valid:
        result.update(
            {
                "wakeup_rfWen": int(bool(rf_wen)),
                "wakeup_fpWen": int(bool(fp_wen)),
                "wakeup_pdest": pdest & 0xFF,
            }
        )
        for index in range(7):
            result[f"wakeup_pdestCopy_{index}"] = pdest & 0xFF
            result[f"wakeup_rfWenCopy_{index}"] = int(bool(rf_wen))
        result["wakeup_fpWenCopy_5"] = int(bool(fp_wen))
        result["wakeup_fpWenCopy_6"] = int(bool(fp_wen))
    return result
