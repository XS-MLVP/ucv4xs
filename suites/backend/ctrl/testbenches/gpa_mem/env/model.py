#coding=utf8
"""Independent register-level reference model for GPAMem.

The model is a mirror of the published design contract, not a copy of a
particular RTL expression:

* a write accepted at edge T captures waddr/wdata into the write-hold registers;
* the held write is committed to the 4-bank x 16-entry array at edge T+1 when
  the write-commit enable survives that edge;
* a read accepted at edge T captures the read address and the offset/isRVC
  context; the response is the array/bypass value at edge T+1 plus
  2*ftqOffset - 2*(~isRVC) modulo 2**56;
* a same-cycle write and read to the same full 6-bit address is served by the
  held write data (the bypass path) before the array commit is visible;
* asynchronous reset clears only the write-commit enable.  It does not clear
  the array, the read address context, the offset context or the write-hold
  data.  Array entries that were never written therefore remain unknown rather
  than being invented as zero.

The model never reads a DUT output to construct expected data.  Unknown array
entries are returned as None so the environment can leave a read OPEN under
O-RESET-01 instead of turning it into a pass or a fail.
"""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

from .transactions import MASK56, MAX_ADDR, ReadObservation


class GPAMemReferenceModel:
    """Register-level mirror of the documented GPAMem contract."""

    BANKS = 4
    ENTRIES = 16

    def __init__(self) -> None:
        # None means "not written since the model was created".  Reset does not
        # make an entry known, and it does not clear a known entry.
        self.array: List[List[Optional[int]]] = [
            [None] * self.ENTRIES for _ in range(self.BANKS)
        ]
        self.flags: List[List[Optional[int]]] = [
            [None] * self.ENTRIES for _ in range(self.BANKS)
        ]
        self.waddr_dup: Optional[int] = None
        self.r_gpaddr: Optional[int] = None
        self.r_flag: Optional[int] = None
        self.raddr_dup: Optional[int] = None
        self.ftq_offset: Optional[int] = None
        self.is_rvc: Optional[int] = None
        self.wen_last: int = 0
        self.commits: int = 0

    # -- pure inspection before the state update --------------------------
    def peek(self, ptr: int) -> Tuple[Optional[int], Optional[int]]:
        """Return (gpaddr, flag) stored at a 6-bit address, or (None, None)."""

        ptr = int(ptr)
        if ptr < 0 or ptr > MAX_ADDR:
            raise ValueError(f"ptr {ptr} outside [0, {MAX_ADDR}]")
        bank = ptr >> 4
        entry = ptr & 0xF
        return self.array[bank][entry], self.flags[bank][entry]

    def will_commit(self, reset: int) -> bool:
        """True iff the held write would be committed at this edge."""

        return bool(self.wen_last) and not bool(reset)

    def commit_target(self) -> Optional[Tuple[int, int, int]]:
        """Return (waddr, gpaddr, flag) currently held for commit, if any."""

        if self.waddr_dup is None or self.r_gpaddr is None or self.r_flag is None:
            return None
        return self.waddr_dup, self.r_gpaddr, self.r_flag

    def compute_output(self, reset: int) -> Optional[ReadObservation]:
        """Compute the pre-edge read-response value from current state.

        The method returns None when the selected stored entry is still
        unknown; the caller must leave that read OPEN.  A same-cycle bypass hit
        is known even when the underlying entry is unknown.
        """

        if self.raddr_dup is None:
            return None
        if self.ftq_offset is None or self.is_rvc is None:
            return None

        raddr = int(self.raddr_dup)
        bank = raddr >> 4
        entry = raddr & 0xF

        bypass = (
            bool(self.wen_last)
            and not bool(reset)
            and self.waddr_dup is not None
            and int(self.waddr_dup) == raddr
        )
        if bypass:
            if self.r_gpaddr is None or self.r_flag is None:
                return None
            mem_gpaddr = int(self.r_gpaddr)
            mem_flag = int(self.r_flag)
        else:
            mem_gpaddr = self.array[bank][entry]
            mem_flag = self.flags[bank][entry]
            if mem_gpaddr is None or mem_flag is None:
                return None

        # {1'h0, ftqOffset, 1'h0} - {5'h0, ~isRVC, 1'h0} is a signed 7-bit
        # value: 2*offset - 2*(1-isRVC).  Sign-extend and add modulo 2**56,
        # except when isForVSnonLeafPTE (flag) is asserted, in which case
        # the stored gpaddr is returned directly without offset adjustment.
        flag = int(mem_flag) & 1
        if flag:
            gpaddr = int(mem_gpaddr) & MASK56
        else:
            offset_raw = (2 * int(self.ftq_offset) - 2 * (1 - int(self.is_rvc))) & 0x7F
            if offset_raw & 0x40:
                offset_raw -= 0x80
            gpaddr = (int(mem_gpaddr) + offset_raw) & MASK56
        return ReadObservation(
            gpaddr=gpaddr,
            flag=flag,
        )

    # -- state update ------------------------------------------------------
    def apply(self, sample: Any) -> None:
        """Advance the model by exactly one sampled rising edge.

        Ordering is contractual and must stay in this order:

        1. commit the write captured at the previous edge if the commit enable
           survives this edge (reset suppresses it);
        2. load this edge's write capture;
        3. load this edge's read-address/offset capture;
        4. update the commit enable to this edge's wen (reset forces zero).

        The array and the read/offset context are intentionally not reset.
        """

        reset = int(sample.reset)

        # 1. Commit the write captured at the previous edge.
        if self.wen_last and not reset:
            target = self.commit_target()
            if target is None:
                raise AssertionError(
                    "commit enable is set without a complete write capture"
                )
            waddr, gpaddr, flag = target
            bank = int(waddr) >> 4
            entry = int(waddr) & 0xF
            self.array[bank][entry] = int(gpaddr) & MASK56
            self.flags[bank][entry] = int(flag) & 1
            self.commits += 1

        # 2. Capture the current write request, whether or not reset is high.
        if int(sample.wen):
            self.waddr_dup = int(sample.waddr)
            self.r_gpaddr = int(sample.wdata_gpaddr) & MASK56
            self.r_flag = int(sample.wdata_flag) & 1

        # 3. Capture the accepted read address and its offset context.
        if int(sample.read_valid):
            self.raddr_dup = int(sample.ftq_ptr)
            self.ftq_offset = int(sample.ftq_offset)
            self.is_rvc = int(sample.is_rvc)

        # 4. The only state asynchronous reset clears.
        self.wen_last = 0 if reset else int(sample.wen)

    # -- diagnostics -------------------------------------------------------
    def state_snapshot(self) -> dict:
        """Return a copy of model state for diagnostics, never for expected."""

        return {
            "array": [list(bank) for bank in self.array],
            "flags": [list(bank) for bank in self.flags],
            "waddr_dup": self.waddr_dup,
            "r_gpaddr": self.r_gpaddr,
            "r_flag": self.r_flag,
            "raddr_dup": self.raddr_dup,
            "ftq_offset": self.ftq_offset,
            "is_rvc": self.is_rvc,
            "wen_last": self.wen_last,
            "commits": self.commits,
        }


__all__ = ["GPAMemReferenceModel"]
