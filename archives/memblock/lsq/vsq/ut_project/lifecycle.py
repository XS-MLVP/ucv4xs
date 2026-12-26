"""Independent input-history lifecycle ledger for VirtualStoreQueue scenarios.

Derived only from the inferred candidate rules in
ut_project/docs/spec/design/VirtualStoreQueue.md and
ut_project/docs/spec/verification/VirtualStoreQueue.md (derive mode:
inferred/open). It is driven only by declared transaction inputs and reset
history; it never reads DUT registers, internal states, or DUT outputs. The
caller aligns its snapshot outputs with the public environment API edges and
compares them through checkpoint-labelled checker calls.

Covered inferred rules:
- R-ADMIT-ORDER/SNAPSHOT: lane compression valid&&needAlloc, slot allocation,
  ROB identity / numLsElem / end snapshot.
- R-ENDPTR-TAIL/SNAPSHOT and R-PRECOMMIT-*: tail, precommit pointer, valid
  phase, precommit payload/headRobIdx capture.
- R-RETIRE-PREFIX/ADVANCE: contiguous prefix before ROB head, 8-slot cap,
  retire pipeline and retiredPtr flow accumulation.
- R-REDIRECT-CAPTURE/RECOVER: needCancel, rollback, survivor/empty recovery
  pointer and redirectPtr valid phase.
- R-EMPTY: full 8-bit virtual head/tail equality.
"""

from __future__ import annotations

from dataclasses import dataclass

from transactions import DispatchRequest, PhysicalPtr, RedirectRequest, RobIdx


def _phys_ge(deq_ptr: int, end_ptr: int) -> bool:
    """Circular 8-bit physical pointer >= comparison (inferred candidate)."""

    d_hi = (deq_ptr >> 7) & 1
    e_hi = (end_ptr >> 7) & 1
    d_low = deq_ptr & 0x7F
    e_low = end_ptr & 0x7F
    return bool(d_hi ^ e_hi ^ (1 if d_low >= e_low else 0))


def _is_before_slot(entry: RobIdx, head: RobIdx) -> bool:
    same = entry.flag == head.flag and entry.value == head.value
    circular = bool(
        (entry.flag ^ head.flag ^ (1 if entry.value < head.value else 0))
    )
    same_slot_former = (
        same and entry.is_former == 1 and head.is_former == 0
    )
    return circular or same_slot_former


def _need_flush(entry: RobIdx, redirect: RobIdx, level: int) -> bool:
    same = entry.flag == redirect.flag and entry.value == redirect.value
    same_entry = (
        bool(level)
        and same
        and entry.is_former == redirect.is_former
    )
    younger = bool(
        (entry.flag ^ redirect.flag ^ (1 if entry.value > redirect.value else 0))
    )
    same_former_latter = (
        same and entry.is_former == 0 and redirect.is_former == 1
    )
    return same_entry or younger or same_former_latter


def _circ_le(ptr: int, other: int) -> bool:
    return bool(
        ((ptr >> 7) & 1)
        ^ ((other >> 7) & 1)
        ^ (1 if (ptr & 0x7F) <= (other & 0x7F) else 0)
    )


def _circ_gt(ptr: int, other: int) -> bool:
    return bool(
        ((ptr >> 7) & 1)
        ^ ((other >> 7) & 1)
        ^ (1 if (ptr & 0x7F) > (other & 0x7F) else 0)
    )


def _circ_enq_ge(enq: int, deq: int) -> bool:
    return bool(
        ((enq >> 7) & 1)
        ^ ((deq >> 7) & 1)
        ^ (1 if (enq & 0x7F) >= (deq & 0x7F) else 0)
    )


@dataclass
class LedgerState:
    empty: int = 1
    enq_ptr: int = 0
    sq_recover_stall: int = 0
    redirect_ptr_valid: int = 0
    redirect_ptr: int = 0
    precommit_ptr_valid: int = 0
    precommit_ptr: int = 0
    retired_ptr: int = 0
    head_rob_idx: tuple[int, int, int] = (0, 0, 0)

    def output_fields(self) -> dict:
        return {
            "empty": self.empty,
            "enq_ptr": self.enq_ptr,
            "sq_recover_stall": self.sq_recover_stall,
            "redirect_ptr_valid": self.redirect_ptr_valid,
            "redirect_ptr": self.redirect_ptr,
            "precommit_ptr_valid": self.precommit_ptr_valid,
            "precommit_ptr": self.precommit_ptr,
            "retired_ptr": self.retired_ptr,
            "head_rob_idx": self.head_rob_idx,
        }


class LifecycleLedger:
    """Cycle-stepped independent expected ledger for one DUT input history."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.allocated = [False] * 128
        self.data_rob = [RobIdx(0, 0, 0)] * 128
        self.data_req = [0] * 128
        self.data_end = [0] * 128
        self.enq_v = 0
        self.deq_v = 0
        self.pre_commit_ptr = 0
        self.allow_enqueue = True
        self.enq_phys = 0
        self.rob_head_internal = RobIdx(0, 0, 0)
        self.redirect_valid_reg = False
        self.redirect_bits = RedirectRequest.idle()
        self.need_cancel_reg_mask = [False] * 128
        self.need_cancel_reg_valid = False
        self.redirect_last_valid_ptr = 0
        self.redirect_last_valid_ptr_valid = False
        self.to_phys_redirect_valid = False
        # Walk state machine (inferred R-REDIRECT-CAPTURE/RECOVER):
        # 0=idle, 1=release (wait for retired head), 2=walk (redirect active).
        self.walk_state = 0
        self.to_phys_redirect_ptr = 0
        self.retire_vec_reg = [False] * 8
        self.retire_req_num_vec = [0] * 8
        self.retire_req_num_reg = 0
        self.retire_valid_reg = False
        self.to_phys_retire_ptr = 0
        self.precommit_valid_reg = False
        self.phys_precommit_ptr = 0
        self.head_rob_idx = RobIdx(0, 0, 0)
        self.rob_head_input = RobIdx(0, 0, 0)
        self.deq_input = 0

    # -- input drivers -----------------------------------------------------

    def drive_rob_head(self, rob_idx: RobIdx) -> None:
        self.rob_head_input = rob_idx

    def drive_deq_ptr(self, ptr: PhysicalPtr | int) -> None:
        self.deq_input = ptr.as_int() if isinstance(ptr, PhysicalPtr) else int(ptr)

    # -- edge update -------------------------------------------------------

    def tick(
        self,
        *,
        dispatch: DispatchRequest | None = None,
        redirect: RedirectRequest | None = None,
        rob_head: RobIdx | None = None,
        deq_ptr: PhysicalPtr | int | None = None,
    ) -> LedgerState:
        if rob_head is not None:
            self.drive_rob_head(rob_head)
        if deq_ptr is not None:
            self.drive_deq_ptr(deq_ptr)

        raw_redirect_valid = bool(redirect is not None and redirect.valid)
        pre_state = self.walk_state
        # DUT redirectReg.valid = (RegNext(io.redirect.valid) && state==idle)
        # || state==walk; state is idle in ordinary redirect histories but a
        # retired head delays redirectReg.valid through release->walk.
        redirect_reg_valid = bool(
            (self.redirect_valid_reg and pre_state == 0) or pre_state == 2
        )
        head_slot = self.deq_v & 0x7F
        head_is_retired = bool(
            self.allocated[head_slot]
            and _is_before_slot(self.data_rob[head_slot], self.rob_head_internal)
        )
        if pre_state == 0:
            state_next = 1 if (raw_redirect_valid and head_is_retired) else 0
        elif pre_state == 1:
            state_next = 2 if not head_is_retired else 1
        else:
            state_next = 0
        old_need_cancel_valid = self.need_cancel_reg_valid
        old_last_valid_ptr_valid = self.redirect_last_valid_ptr_valid
        old_enq_v = self.enq_v
        old_deq_v = self.deq_v

        # Combinational cancellation mask from the registered redirect.
        need_cancel = [False] * 128
        if redirect_reg_valid:
            for slot in range(128):
                if self.allocated[slot] and _need_flush(
                    self.data_rob[slot],
                    self.redirect_bits.rob_idx,
                    self.redirect_bits.level,
                ):
                    need_cancel[slot] = True

        # Accepted dispatch lanes (ascending lane order).
        accepted: list[tuple[int, object, int]] = []
        if dispatch is not None and self.allow_enqueue:
            for lane_index, lane in enumerate(dispatch.lanes):
                if lane.valid and lane.need_alloc:
                    slot = (self.enq_v + len(accepted)) & 0x7F
                    accepted.append((lane_index, lane, slot))
        enq_number = len(accepted)
        enq_set_slots = {slot for _, _, slot in accepted}
        if raw_redirect_valid:
            enq_set_slots = set()

        # Per-slot retirement/release base and carry chain (8 slots).
        release = [False] * 8
        base = [False] * 8
        carry = [False] * 8
        slots_j: list[int] = []
        for j in range(8):
            slot_j = (self.deq_v + j) & 0x7F
            slots_j.append(slot_j)
            release[j] = self.allocated[slot_j] and _phys_ge(
                self.deq_input, self.data_end[slot_j]
            )
            base[j] = self.allocated[slot_j] and _is_before_slot(
                self.data_rob[slot_j], self.rob_head_internal
            )
            carry[j] = (base[j] and (j == 0 or carry[j - 1])) or release[j]

        retire_count_reg = sum(1 for bit in self.retire_vec_reg if bit)
        deq_next = (self.deq_v + retire_count_reg) & 0xFF
        retire_valid_old = any(self.retire_vec_reg)

        # Precommit move and pointer next.
        pre_slot = self.pre_commit_ptr & 0x7F
        pre_entry = self.data_rob[pre_slot]
        pre_move = bool(
            self.allocated[pre_slot]
            and pre_entry.flag == self.rob_head_internal.flag
            and pre_entry.value == self.rob_head_internal.value
            and pre_entry.is_former == self.rob_head_internal.is_former
        )
        if redirect_reg_valid:
            pre_ptr_next = deq_next
        elif pre_move and self.pre_commit_ptr != self.enq_v:
            pre_ptr_next = (self.pre_commit_ptr + 1) & 0xFF
        elif _circ_le(self.pre_commit_ptr, self.deq_v):
            pre_ptr_next = deq_next
        else:
            pre_ptr_next = self.pre_commit_ptr
        pre_valid_next = bool(
            _circ_gt(self.pre_commit_ptr, self.deq_v) or pre_move
        )

        # Physical tail update.
        if self.to_phys_redirect_valid:
            enq_phys_next = self.to_phys_redirect_ptr
        elif accepted and not raw_redirect_valid:
            enq_phys_next = accepted[-1][1].req_end_ptr.as_int()
        else:
            enq_phys_next = self.enq_phys

        cancel_count = sum(1 for bit in self.need_cancel_reg_mask if bit)
        if self.need_cancel_reg_valid:
            enq_v_next = (self.enq_v - cancel_count) & 0xFF
        else:
            enq_v_next = (self.enq_v + enq_number) & 0xFF

        # Redirect recovery selection from current (pre-edge) state.
        retire_next_old = (
            self.to_phys_retire_ptr
            + (self.retire_req_num_reg & 0xFF if self.retire_valid_reg else 0)
        ) & 0xFF
        empty_old = self.deq_v == self.enq_v
        if not empty_old:
            recover_ptr = self.data_end[self.redirect_last_valid_ptr & 0x7F]
        else:
            recover_ptr = retire_next_old

        # Registered state updates.
        retired_stepped = (
            self.to_phys_retire_ptr
            + (self.retire_req_num_reg & 0xFF if self.retire_valid_reg else 0)
        ) & 0xFF
        new_allocated = list(self.allocated)
        new_data_rob = list(self.data_rob)
        new_data_req = list(self.data_req)
        new_data_end = list(self.data_end)

        retired_slots = {
            slots_j[j] for j in range(8) if carry[j]
        }
        cancelled_slots = {
            slot
            for slot in range(128)
            if (need_cancel[slot] or slot in retired_slots)
        }
        for slot in cancelled_slots:
            new_allocated[slot] = False
        for _, lane, slot in accepted:
            if slot in enq_set_slots:
                new_allocated[slot] = True
                new_data_rob[slot] = lane.rob_idx
                new_data_req[slot] = lane.num_ls_elem
                new_data_end[slot] = lane.req_end_ptr.as_int()

        new_retire_vec_reg = carry
        new_retire_req_num_vec = list(self.retire_req_num_vec)
        for j in range(8):
            if carry[j]:
                new_retire_req_num_vec[j] = self.data_req[slots_j[j]]
        new_retire_req_num_reg = self.retire_req_num_reg
        if retire_valid_old:
            new_retire_req_num_reg = sum(
                self.retire_req_num_vec[j]
                for j in range(8)
                if self.retire_vec_reg[j]
            )

        self.allocated = new_allocated
        self.data_rob = new_data_rob
        self.data_req = new_data_req
        self.data_end = new_data_end
        self.deq_v = deq_next
        self.enq_v = enq_v_next
        self.enq_phys = enq_phys_next & 0xFF
        # robHeadPtr is RegEnable(io.fromRob.robHeadPtr, state===idle).
        if pre_state == 0:
            self.rob_head_internal = self.rob_head_input
        # allowEnqueue := enqPtrVec.head >= deqPtrVec.head && state===idle
        self.allow_enqueue = (
            _circ_enq_ge(old_enq_v, old_deq_v) and pre_state == 0
        )

        self.to_phys_retire_ptr = retired_stepped
        self.retire_valid_reg = retire_valid_old
        self.retire_req_num_reg = new_retire_req_num_reg
        self.retire_vec_reg = new_retire_vec_reg
        self.retire_req_num_vec = new_retire_req_num_vec

        self.precommit_valid_reg = pre_valid_next
        self.pre_commit_ptr = pre_ptr_next
        if pre_move:
            self.phys_precommit_ptr = self.data_end[pre_slot]
            self.head_rob_idx = pre_entry

        self.redirect_valid_reg = raw_redirect_valid
        if raw_redirect_valid:
            self.redirect_bits = redirect
        self.need_cancel_reg_mask = need_cancel
        self.need_cancel_reg_valid = redirect_reg_valid
        self.redirect_last_valid_ptr_valid = old_need_cancel_valid
        self.to_phys_redirect_valid = old_last_valid_ptr_valid
        if old_last_valid_ptr_valid:
            self.to_phys_redirect_ptr = recover_ptr
        if old_need_cancel_valid:
            self.redirect_last_valid_ptr = (
                old_enq_v - (cancel_count + 1)
            ) & 0xFF
        self.walk_state = state_next

        return self.outputs()

    def outputs(self) -> LedgerState:
        retired = (
            self.to_phys_retire_ptr
            + (self.retire_req_num_reg & 0xFF if self.retire_valid_reg else 0)
        ) & 0xFF
        stall = bool(
            self.walk_state != 0
            or self.need_cancel_reg_valid
            or self.redirect_last_valid_ptr_valid
            or self.to_phys_redirect_valid
        )
        redirect_reg_valid = bool(
            (self.redirect_valid_reg and self.walk_state == 0)
            or self.walk_state == 2
        )
        pre_valid = bool(
            self.precommit_valid_reg and not redirect_reg_valid
        )
        return LedgerState(
            empty=int(self.deq_v == self.enq_v),
            enq_ptr=self.enq_phys,
            sq_recover_stall=int(stall),
            redirect_ptr_valid=int(self.to_phys_redirect_valid),
            redirect_ptr=self.to_phys_redirect_ptr,
            precommit_ptr_valid=int(pre_valid),
            precommit_ptr=self.phys_precommit_ptr,
            retired_ptr=retired,
            head_rob_idx=self.head_rob_idx.as_key(),
        )
