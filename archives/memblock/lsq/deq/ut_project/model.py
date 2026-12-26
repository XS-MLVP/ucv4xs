"""Independent cycle-level reference model for DeqModule.

The model is written from the design specification statements
(ut_project/docs/spec/design/DeqModule.md, basis=inferred/open) and the
candidate legal input domain.  It does not read DUT internals or live outputs
to form expected values.  At each posedge snapshot the model returns the
pre-edge combinational outputs (the values sampled by synchronous peers at
that edge) and then advances its own state for the next cycle.

All conclusions derived from this model remain inferred/open until an
independent interface contract is supplied; see the design spec residuals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from transactions import DeqInputs

__all__ = [
    "ModelEvent",
    "ModelResult",
    "ModelState",
    "DeqReferenceModel",
]


def _rotl(value: int, bits: int, width: int) -> int:
    if width <= 0:
        return 0
    shift = bits % width
    mask = (1 << width) - 1
    value &= mask
    if shift == 0:
        return value
    return ((value << shift) | (value >> (width - shift))) & mask


def _rotl_bytes(value: int, byte_shift: int, width: int = 128) -> int:
    return _rotl(value, byte_shift * 8, width)


def _cacheable(memory_type: int) -> bool:
    return (memory_type & 0x3) == 0


def _ptr_byte(ptr: tuple[int, int]) -> int:
    return ((ptr[0] & 1) << 1) | (ptr[1] & 1)


def _ptr_next(ptr: tuple[int, int], amount: int) -> tuple[int, int]:
    value = (_ptr_byte(ptr) + amount) & 0x3
    return (value >> 1, value & 1)


def _sqptr8(first: int, second: int, value: int) -> int:
    return ((first & 1) << 7) | ((second & 1) << 6) | (value & 0x3F)


def _sqptr_parts(byte: int) -> tuple[int, int, int]:
    byte &= 0xFF
    return ((byte >> 7) & 1, (byte >> 6) & 1, byte & 0x3F)


@dataclass(frozen=True)
class ModelEvent:
    """Obligation event emitted by the model for the checker ledger."""

    action: str  # offer | accept | complete | cancel | response
    kind: str
    uid: str
    identity: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ModelResult:
    outputs: Mapping[str, Mapping[str, int]]
    events: tuple[ModelEvent, ...]
    internal: Mapping[str, Any]


@dataclass
class ModelState:
    cbo_state: int = 0
    uncache_state: int = 0
    credit: int = 0
    has_hw_error: int = 0
    has_access_fault: int = 0
    force_write: int = 0
    allocated: list[bool] = field(default_factory=lambda: [False, False])
    enq_ptr: list[tuple[int, int]] = field(
        default_factory=lambda: [(0, 0), (0, 1)]
    )
    deq_ptr: list[tuple[int, int]] = field(
        default_factory=lambda: [(0, 0), (0, 1)]
    )
    entries: list[dict[str, Any] | None] = field(
        default_factory=lambda: [None, None]
    )
    sbuf_uid_counter: int = 0
    uncache_uid_counter: int = 0
    cbo_uid_counter: int = 0
    uncache_uid: str | None = None
    cbo_uid: str | None = None


class DeqReferenceModel:
    """Independent reference model for one DeqModule instance."""

    def __init__(self) -> None:
        self.state = ModelState()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def reset(self) -> None:
        """Reset state registers (entries data is intentionally retained)."""
        old = self.state
        new = ModelState(
            sbuf_uid_counter=old.sbuf_uid_counter,
            uncache_uid_counter=old.uncache_uid_counter,
            cbo_uid_counter=old.cbo_uid_counter,
            entries=old.entries,
        )
        self.state = new

    def step(self, inputs: DeqInputs) -> ModelResult:
        """Evaluate one posedge snapshot and advance internal state."""
        inputs.validate()
        events: list[ModelEvent] = []
        if inputs.reset:
            events.extend(self._cancel_events())
            self.reset()
            comb = self._evaluate(self.state, inputs)
            return ModelResult(comb["outputs"], tuple(events), self._internal(comb))
        comb = self._evaluate(self.state, inputs)
        events.extend(self._events_before_update(self.state, comb, inputs))
        next_state = self._advance(self.state, comb, inputs, events)
        self.state = next_state
        return ModelResult(comb["outputs"], tuple(events), self._internal(comb))

    # ------------------------------------------------------------------
    # Combinational evaluation
    # ------------------------------------------------------------------
    def _evaluate(self, st: ModelState, x: DeqInputs) -> dict[str, Any]:
        # --- lane rotations/masks -------------------------------------
        vaddr0 = x.rdata0_vaddr & ((1 << 50) - 1)
        vaddr1 = x.rdata1_vaddr & ((1 << 50) - 1)
        off0 = vaddr0 & 0xF
        off1 = vaddr1 & 0xF
        out_data0 = _rotl_bytes(x.rdata0_data, off0, 128)
        out_mask0 = _rotl(x.rdata0_byte_mask, off0, 16)
        out_data1 = _rotl_bytes(x.rdata1_data, off1, 128)
        out_mask1 = _rotl(x.rdata1_byte_mask, off1, 16)
        unalign_mask0 = (0xFFFF << off0) & 0xFFFF

        is_nc = bool(x.rdata0_memory_type & 1) and not bool(
            x.rdata0_memory_type & 2
        )
        head_is_cbo_zero = bool(x.rdata0_is_cbo) and (
            (x.rdata0_cbo_type & 0x3) == 0x3
        )
        unalign_stall1 = bool(x.rdata1_cross16_byte) and not bool(
            x.rdata0_cross16_byte
        )

        # --- EnterSbufferQueue state/pointers --------------------------
        entries = st.entries
        allocated = st.allocated
        deq_ptr0 = st.deq_ptr[0]
        deq_ptr1 = st.deq_ptr[1]
        enq_ptr0 = st.enq_ptr[0]
        enq_ptr1 = st.enq_ptr[1]

        req_valid0 = bool(allocated[deq_ptr0[1]])
        req_valid1 = bool(allocated[deq_ptr1[1]])
        entry_sel0 = entries[deq_ptr0[1]]
        entry_sel1 = entries[deq_ptr1[1]]

        fire0 = req_valid0 and bool(x.sbuffer_req0_ready)
        fire1 = req_valid1 and bool(x.sbuffer_req1_ready)
        deq_same0 = (
            (not deq_ptr0[1] and fire0) or (not deq_ptr1[1] and fire1)
        )
        deq_same1 = (
            (bool(deq_ptr0[1]) and fire0) or (bool(deq_ptr1[1]) and fire1)
        )
        dq_ready0 = (not allocated[enq_ptr0[1]]) or (
            deq_same1 if enq_ptr0[1] else deq_same0
        )
        dq_ready1 = (
            (not allocated[enq_ptr1[1]])
            or (deq_same1 if enq_ptr1[1] else deq_same0)
        ) and dq_ready0
        dq_empty = (
            enq_ptr0[1] == deq_ptr0[1] and enq_ptr0[0] == deq_ptr0[0]
        )

        cbo_stall0 = bool(x.rdata0_is_cbo) and not (
            st.cbo_state == 1 and dq_empty
        )
        cacheable0 = _cacheable(x.rdata0_memory_type)
        cacheable1 = _cacheable(x.rdata1_memory_type)
        to_sbuf_valid0 = (
            cacheable0
            and not cbo_stall0
            and (
                not x.rdata0_cross16_byte
                or (dq_ready0 and dq_ready1)
            )
            and bool(x.rdata0_committed)
            and not bool(x.rdata0_vec_inactive)
        )
        normal_lane1 = (
            cacheable1
            and cacheable0
            and not bool(x.rdata1_is_cbo)
            and not bool(x.rdata0_is_cbo)
            and not cbo_stall0
            and not unalign_stall1
            and bool(x.rdata1_committed)
            and not bool(x.rdata1_vec_inactive)
            and to_sbuf_valid0
        )
        split_lane1 = bool(x.rdata0_cross16_byte) and to_sbuf_valid0
        to_sbuf_valid1 = normal_lane1 or split_lane1

        can_enq0 = dq_ready0 and to_sbuf_valid0
        can_enq1 = dq_ready1 and to_sbuf_valid1
        enq_num = int(can_enq0) + int(can_enq1)
        deq_num = int(fire0) + int(fire1)

        p_fire0 = int((not x.rdata0_cross16_byte) and can_enq1)
        p_fire1 = int(can_enq0)
        if head_is_cbo_zero:
            p_fire0 = 0
            p_fire1 = 0

        deq_ptr_move0 = bool(entry_sel0 and entry_sel0.get("deq_ptr_move")) and fire0
        deq_ptr_move1 = bool(entry_sel1 and entry_sel1.get("deq_ptr_move")) and fire1

        # --- credit / deq mask ----------------------------------------
        uses0 = (
            _cacheable(x.deq0_memory_type)
            and not bool(x.deq0_is_cbo)
            and not bool(x.deq0_vec_inactive)
        )
        uses1 = (
            _cacheable(x.deq1_memory_type)
            and not bool(x.deq1_is_cbo)
            and not bool(x.deq1_vec_inactive)
        )
        credit = st.credit & 0x7F
        if uses0:
            cond0 = credit != 0
        else:
            cond0 = bool(x.deq0_handle_finish) or bool(x.deq0_vec_inactive)
        deq_mask0 = bool(x.deq0_committed) and cond0
        if uses1:
            if uses0:
                cond1 = credit >= 2
            else:
                cond1 = credit != 0
        else:
            cond1 = bool(x.deq1_handle_finish) or bool(x.deq1_vec_inactive)
        deq_mask1 = deq_mask0 and bool(x.deq1_committed) and cond1
        deq_count = int(deq_mask0) + int(deq_mask1)

        deq_ptr_ext0 = _sqptr8(
            x.deq_ptr0_first_flag, x.deq_ptr0_second_flag, x.deq_ptr0_value
        )
        deq_ptr_ext1 = _sqptr8(
            x.deq_ptr1_first_flag, x.deq_ptr1_second_flag, x.deq_ptr1_value
        )
        deq_next0 = (deq_ptr_ext0 + deq_count) & 0xFF
        deq_next1 = (deq_ptr_ext1 + deq_count) & 0xFF
        n0f, n0s, n0v = _sqptr_parts(deq_next0)
        n1f, n1s, n1v = _sqptr_parts(deq_next1)

        uq_sq_idx = _sqptr8(
            x.uq_sq_idx_first_flag,
            x.uq_sq_idx_second_flag,
            x.uq_sq_idx_value,
        )
        uq_ready = (deq_ptr_ext0 == uq_sq_idx) and (deq_count != 0)

        # --- FSM/outputs ----------------------------------------------
        uncache_req_valid = st.uncache_state == 1
        dcache_req_valid = st.cbo_state == 3
        dcache_resp_ready = st.cbo_state == 4
        writeback_valid = (st.uncache_state == 4) or (st.cbo_state == 5)
        flush = st.cbo_state == 2
        mmio_busy = st.uncache_state != 0

        rdata_inactive_valid0 = (
            bool(x.rdata0_committed) and dq_empty and bool(x.rdata0_vec_inactive)
        )
        inactive_b1 = (
            bool(x.rdata1_committed)
            and dq_empty
            and bool(x.rdata1_vec_inactive)
            and (rdata_inactive_valid0 or bool(p_fire0))
        )
        a_event = (
            (st.uncache_state == 2 and bool(x.uncache_id_resp_valid)
             and not bool(x.uncache_id_resp_is2lq))
            or (bool(x.writeback_ready) and writeback_valid)
        )
        rdata_move_cnt = (
            int(bool(a_event))
            + int(rdata_inactive_valid0)
            + int(inactive_b1)
            + int(p_fire0)
            + int(p_fire1)
        ) & 0x3

        # --- Sbuffer payload construction -----------------------------
        addr0 = (
            ((x.rdata0_paddr_high & 0xFFFFFFFFF) << 12) | (vaddr0 & 0xFF0)
        ) & ((1 << 48) - 1)
        sbuf0 = {
            "addr": addr0,
            "wline": int(
                (not x.rdata0_cross16_byte)
                and bool(x.rdata0_is_cbo)
                and ((x.rdata0_cbo_type & 0x3) == 0x3)
            ),
            "vaddr": vaddr0 & ~0xF,
            "data": out_data0,
            "mask": out_mask0 & unalign_mask0,
            "deq_ptr_move": int(
                (not x.rdata0_cross16_byte) and not head_is_cbo_zero
            ),
        }
        rdata_ptr8 = _sqptr8(
            x.rdata_ptr0_first_flag,
            x.rdata_ptr0_second_flag,
            x.rdata_ptr0_value,
        )
        uq_addr_match = (rdata_ptr8 == uq_sq_idx) and bool(x.uq_valid)
        if uq_addr_match:
            addr1 = x.uq_paddr & ((1 << 48) - 1)
        elif x.rdata0_cross16_byte:
            addr1 = (addr0 + 0x10) & ((1 << 48) - 1)
        else:
            addr1 = (
                ((x.rdata1_paddr_high & 0xFFFFFFFFF) << 12)
                | (vaddr1 & 0xFF0)
            ) & ((1 << 48) - 1)
        sbuf1 = {
            "addr": addr1,
            "wline": int(
                (not x.rdata0_cross16_byte)
                and bool(x.rdata1_is_cbo)
                and ((x.rdata1_cbo_type & 0x3) == 0x3)
            ),
            "vaddr": (
                ((vaddr0 & ~0xF) + 0x10) & ((1 << 50) - 1)
                if x.rdata0_cross16_byte
                else (vaddr1 & ~0xF)
            ),
            "data": out_data0 if x.rdata0_cross16_byte else out_data1,
            "mask": (
                out_mask0 & ((~unalign_mask0) & 0xFFFF)
                if x.rdata0_cross16_byte
                else out_mask1
            ),
            "deq_ptr_move": 1,
        }

        def _entry_payload(entry: dict[str, Any] | None) -> dict[str, int]:
            if entry is None:
                return {
                    "vaddr": 0, "data": 0, "mask": 0, "addr": 0, "wline": 0
                }
            return {
                "vaddr": entry["vaddr"],
                "data": entry["data"],
                "mask": entry["mask"],
                "addr": entry["addr"],
                "wline": entry["wline"],
            }

        sbuf_out0 = _entry_payload(entry_sel0)
        sbuf_out1 = _entry_payload(entry_sel1)

        # --- Uncache/CBO payloads -------------------------------------
        half_select = bool((vaddr0 >> 3) & 1)
        uncache_data = (
            (out_data0 >> 64) & ((1 << 64) - 1)
            if half_select
            else out_data0 & ((1 << 64) - 1)
        )
        uncache_mask = (
            (out_mask0 >> 8) & 0xFF if half_select else out_mask0 & 0xFF
        )
        uncache_addr = (
            ((x.rdata0_paddr_high & 0xFFFFFFFFF) << 12) | (vaddr0 & 0xFFF)
        ) & ((1 << 48) - 1)
        dcache_addr = (
            ((x.rdata0_paddr_high & 0xFFFFFFFFF) << 12) | (vaddr0 & 0xFFF)
        ) & ((1 << 64) - 1)
        debug_is_mmio = int(bool(x.rdata0_memory_type & 2))
        debug_is_ncio = int(bool(x.rdata0_memory_type & 1)) & (
            0 if bool(x.rdata0_memory_type & 2) else 1
        )

        outputs: dict[str, dict[str, int]] = {
            "uncache_req": {
                "valid": int(uncache_req_valid),
                "rob_idx_flag": x.head_rob_flag,
                "rob_idx_value": x.head_rob_value,
                "rob_idx_is_former": x.head_rob_is_former,
                "addr": uncache_addr,
                "vaddr": vaddr0,
                "data": uncache_data,
                "mask": uncache_mask,
                "id": x.rdata_ptr0_value & 0x3F,
                "nc": int(is_nc),
                "mem_back_type_mm": int(not bool(x.rdata0_memory_type & 4)),
            },
            "dcache": {
                "req_valid": int(dcache_req_valid),
                "req_opcode": x.rdata0_cbo_type & 0x3,
                "req_address": dcache_addr,
                "resp_ready": int(dcache_resp_ready),
            },
            "mmio_busy": {"mmio_busy": int(mmio_busy)},
            "sbuffer_req0": {
                "valid": int(req_valid0),
                **sbuf_out0,
            },
            "sbuffer_req1": {
                "valid": int(req_valid1),
                **sbuf_out1,
            },
            "writeback": {
                "valid": int(writeback_valid),
                "rob_idx_flag": x.head_rob_flag,
                "rob_idx_value": x.head_rob_value,
                "rob_idx_is_former": x.head_rob_is_former,
                "exc_19": st.has_hw_error,
                "exc_7": st.has_access_fault,
                "debug_is_mmio": debug_is_mmio,
                "debug_is_ncio": debug_is_ncio,
            },
            "exception_info": {
                "valid": int(writeback_valid),
                "rob_idx_flag": x.head_rob_flag,
                "rob_idx_value": x.head_rob_value,
                "rob_idx_is_former": x.head_rob_is_former,
                "exc_19": st.has_hw_error,
                "exc_7": st.has_access_fault,
                "vaddr": vaddr0 & ((1 << 64) - 1),
                "is_hyper": x.rdata0_is_hyper & 1,
            },
            "sbuffer_ctrl": {
                "flush": int(flush),
                "force_write": st.force_write & 1,
            },
            "ptr_ext": {
                "deq_next0_first_flag": n0f,
                "deq_next0_second_flag": n0s,
                "deq_next0_value": n0v,
                "deq_next1_first_flag": n1f,
                "deq_next1_second_flag": n1s,
                "deq_next1_value": n1v,
            },
            "counts": {
                "rdata_move_cnt": rdata_move_cnt,
                "sq_deq_cnt": deq_count & 0x3,
            },
            "unalign_queue": {"ready": int(uq_ready)},
        }

        return {
            "outputs": outputs,
            "fire0": fire0,
            "fire1": fire1,
            "req_valid0": req_valid0,
            "req_valid1": req_valid1,
            "deq_ptr_move0": deq_ptr_move0,
            "deq_ptr_move1": deq_ptr_move1,
            "can_enq0": can_enq0,
            "can_enq1": can_enq1,
            "enq_num": enq_num,
            "deq_num": deq_num,
            "dq_ready0": dq_ready0,
            "dq_ready1": dq_ready1,
            "dq_empty": dq_empty,
            "to_sbuf_valid0": to_sbuf_valid0,
            "to_sbuf_valid1": to_sbuf_valid1,
            "p_fire0": p_fire0,
            "p_fire1": p_fire1,
            "deq_mask0": deq_mask0,
            "deq_mask1": deq_mask1,
            "uses0": uses0,
            "uses1": uses1,
            "deq_count": deq_count,
            "sbuf0": sbuf0,
            "sbuf1": sbuf1,
            "uncache_req_valid": uncache_req_valid,
            "dcache_req_valid": dcache_req_valid,
            "dcache_resp_ready": dcache_resp_ready,
            "writeback_valid": writeback_valid,
            "flush": flush,
            "mmio_busy": mmio_busy,
            "head_is_cbo_zero": head_is_cbo_zero,
        }

    # ------------------------------------------------------------------
    # Obligation events and state advance
    # ------------------------------------------------------------------
    def _cancel_events(self) -> list[ModelEvent]:
        st = self.state
        events: list[ModelEvent] = []
        for index in range(2):
            if st.allocated[index]:
                entry = st.entries[index]
                if entry and entry.get("uid"):
                    events.append(
                        ModelEvent("cancel", "sbuffer_req", entry["uid"])
                    )
        if st.uncache_uid:
            events.append(
                ModelEvent("cancel", "uncache", st.uncache_uid)
            )
        if st.cbo_uid:
            events.append(ModelEvent("cancel", "cbo", st.cbo_uid))
        return events

    def _events_before_update(
        self, st: ModelState, comb: dict[str, Any], x: DeqInputs
    ) -> list[ModelEvent]:
        events: list[ModelEvent] = []
        # Sbuffer downstream completions
        if comb["fire0"]:
            entry = st.entries[st.deq_ptr[0][1]]
            if entry and entry.get("uid"):
                events.append(
                    ModelEvent("complete", "sbuffer_req", entry["uid"],
                               {"port": 0})
                )
        if comb["fire1"]:
            entry = st.entries[st.deq_ptr[1][1]]
            if entry and entry.get("uid"):
                events.append(
                    ModelEvent("complete", "sbuffer_req", entry["uid"],
                               {"port": 1})
                )
        # Uncache lifecycle
        if st.uncache_state == 1 and comb["uncache_req_valid"] and x.uncache_req_ready:
            if st.uncache_uid:
                events.append(
                    ModelEvent("accept", "uncache", st.uncache_uid,
                               {"id": x.rdata_ptr0_value & 0x3F,
                                "nc": int(bool(x.rdata0_memory_type & 1)
                                           and not bool(x.rdata0_memory_type & 2))})
                )
        if (st.uncache_state == 2 and x.uncache_id_resp_valid
                and not x.uncache_id_resp_is2lq and st.uncache_uid):
            events.append(
                ModelEvent("complete", "uncache", st.uncache_uid,
                           {"path": "nc_idresp"})
            )
        # CBO lifecycle
        if st.cbo_state == 3 and comb["dcache_req_valid"] and x.dcache_req_ready:
            if st.cbo_uid:
                events.append(
                    ModelEvent("accept", "cbo", st.cbo_uid,
                               {"opcode": x.rdata0_cbo_type & 0x3})
                )
        if st.cbo_state == 4 and comb["dcache_resp_ready"] and x.dcache_resp_valid:
            if st.cbo_uid:
                events.append(
                    ModelEvent("response", "cbo", st.cbo_uid,
                               {"denied": int(x.dcache_resp_denied),
                                "corrupt": int(x.dcache_resp_corrupt)})
                )
        # Writeback completion for both possible sources
        if comb["writeback_valid"] and x.writeback_ready:
            if st.uncache_state == 4 and st.uncache_uid:
                events.append(
                    ModelEvent("complete", "uncache", st.uncache_uid,
                               {"path": "mmio_writeback"})
                )
            if st.cbo_state == 5 and st.cbo_uid:
                events.append(
                    ModelEvent("complete", "cbo", st.cbo_uid,
                               {"path": "cbo_writeback"})
                )
        return events

    def _advance(
        self,
        st: ModelState,
        comb: dict[str, Any],
        x: DeqInputs,
        events: list[ModelEvent],
    ) -> ModelState:
        new = ModelState(
            cbo_state=st.cbo_state,
            uncache_state=st.uncache_state,
            credit=st.credit,
            has_hw_error=st.has_hw_error,
            has_access_fault=st.has_access_fault,
            force_write=st.force_write,
            allocated=list(st.allocated),
            enq_ptr=list(st.enq_ptr),
            deq_ptr=list(st.deq_ptr),
            entries=list(st.entries),
            sbuf_uid_counter=st.sbuf_uid_counter,
            uncache_uid_counter=st.uncache_uid_counter,
            cbo_uid_counter=st.cbo_uid_counter,
            uncache_uid=st.uncache_uid,
            cbo_uid=st.cbo_uid,
        )

        # --- entries / queue update -----------------------------------
        entries = list(st.entries)
        # Lane 0 enqueue into slot enq_ptr0.value
        if comb["can_enq0"]:
            slot = st.enq_ptr[0][1]
            uid = f"sbuf-{new.sbuf_uid_counter}"
            new.sbuf_uid_counter += 1
            entries[slot] = {
                **comb["sbuf0"],
                "uid": uid,
                "source": "lane0",
            }
            events.append(
                ModelEvent("offer", "sbuffer_req", uid,
                           {"addr": comb["sbuf0"]["addr"],
                            "port_slot": slot})
            )
        # Lane 1 has priority when both target the same slot (as in RTL)
        if comb["can_enq1"]:
            slot = st.enq_ptr[1][1]
            uid = f"sbuf-{new.sbuf_uid_counter}"
            new.sbuf_uid_counter += 1
            entries[slot] = {
                **comb["sbuf1"],
                "uid": uid,
                "source": "lane1",
            }
            events.append(
                ModelEvent("offer", "sbuffer_req", uid,
                           {"addr": comb["sbuf1"]["addr"],
                            "port_slot": slot})
            )
        new.entries = entries

        # allocated update: set wins over clear
        set0 = ((not st.enq_ptr[0][1]) and comb["can_enq0"]) or (
            (not st.enq_ptr[1][1]) and comb["can_enq1"]
        )
        set1 = (bool(st.enq_ptr[0][1]) and comb["can_enq0"]) or (
            bool(st.enq_ptr[1][1]) and comb["can_enq1"]
        )
        clear0 = ((not st.deq_ptr[0][1]) and comb["fire0"]) or (
            (not st.deq_ptr[1][1]) and comb["fire1"]
        )
        clear1 = (bool(st.deq_ptr[0][1]) and comb["fire0"]) or (
            bool(st.deq_ptr[1][1]) and comb["fire1"]
        )
        new.allocated[0] = bool(set0) or (
            (not clear0) and st.allocated[0]
        )
        new.allocated[1] = bool(set1) or (
            (not clear1) and st.allocated[1]
        )
        new.enq_ptr[0] = _ptr_next(st.enq_ptr[0], comb["enq_num"])
        new.enq_ptr[1] = _ptr_next(st.enq_ptr[1], comb["enq_num"])
        new.deq_ptr[0] = _ptr_next(st.deq_ptr[0], comb["deq_num"])
        new.deq_ptr[1] = _ptr_next(st.deq_ptr[1], comb["deq_num"])

        # --- credit ----------------------------------------------------
        credit = (
            st.credit
            + int(comb["deq_ptr_move0"])
            + int(comb["deq_ptr_move1"])
            - int(comb["deq_mask0"] and comb["uses0"])
            - int(comb["deq_mask1"] and comb["uses1"])
        ) & 0x7F
        new.credit = credit

        # --- forceWrite hysteresis ------------------------------------
        new.force_write = int(
            (x.valid_cnt > 0x3B)
            or ((x.valid_cnt > 0x36) and bool(st.force_write))
        )

        # --- exception registers --------------------------------------
        if st.uncache_state == 3:
            new.has_hw_error = 0
            new.has_access_fault = 0
        elif st.cbo_state == 4:
            new.has_hw_error = int(
                bool(x.dcache_resp_valid) and bool(x.dcache_resp_corrupt)
            )
            new.has_access_fault = int(
                bool(x.dcache_resp_valid) and bool(x.dcache_resp_denied)
            )
        elif st.uncache_state == 4 or st.cbo_state == 5:
            new.has_hw_error = 0
            new.has_access_fault = 0
        else:
            new.has_hw_error = st.has_hw_error
            new.has_access_fault = st.has_access_fault

        # --- uncache FSM ----------------------------------------------
        uncache_entry = (
            (not _cacheable(x.rdata0_memory_type))
            and not bool(x.rdata0_is_cbo)
            and bool(x.rdata0_data_valid)
            and bool(x.rdata0_addr_valid)
            and not bool(x.rdata0_has_exception)
            and bool(x.rdata0_committed)
        )
        if st.uncache_state == 0:
            if uncache_entry:
                uid = f"uncache-{new.uncache_uid_counter}"
                new.uncache_uid_counter += 1
                new.uncache_uid = uid
                new.uncache_state = 1
                events.append(
                    ModelEvent("offer", "uncache", uid,
                               {"rob_idx": x.head_rob_value,
                                "id": x.rdata_ptr0_value & 0x3F})
                )
        elif st.uncache_state == 1:
            if x.uncache_req_ready and comb["uncache_req_valid"]:
                new.uncache_state = 2 if bool(
                    (x.rdata0_memory_type & 1)
                    and not (x.rdata0_memory_type & 2)
                ) else 3
        elif st.uncache_state == 2:
            if x.uncache_id_resp_valid and not x.uncache_id_resp_is2lq:
                new.uncache_state = 0
                new.uncache_uid = None
        elif st.uncache_state == 3:
            if x.uncache_resp_valid:
                new.uncache_state = 4
        elif st.uncache_state == 4:
            if x.writeback_ready and comb["writeback_valid"]:
                new.uncache_state = 0
                new.uncache_uid = None

        # --- CBO FSM --------------------------------------------------
        cbo_entry = (
            bool(x.rdata0_data_valid)
            and bool(x.rdata0_addr_valid)
            and not bool(x.rdata0_has_exception)
            and bool(x.rdata0_is_cbo)
            and bool(x.rdata0_committed)
        )
        cbo_zero = (x.rdata0_cbo_type & 0x3) == 0x3
        if st.cbo_state == 0:
            if cbo_entry:
                uid = f"cbo-{new.cbo_uid_counter}"
                new.cbo_uid_counter += 1
                new.cbo_uid = uid
                new.cbo_state = 1 if cbo_zero else 2
                events.append(
                    ModelEvent("offer", "cbo", uid,
                               {"rob_idx": x.head_rob_value,
                                "cbo_type": x.rdata0_cbo_type & 0x3})
                )
        elif st.cbo_state == 1:
            if comb["dq_ready0"] and comb["to_sbuf_valid0"]:
                new.cbo_state = 2
        elif st.cbo_state == 2:
            if x.sbuffer_resp_empty and comb["dq_empty"]:
                new.cbo_state = 5 if cbo_zero else 3
        elif st.cbo_state == 3:
            if x.dcache_req_ready and comb["dcache_req_valid"]:
                new.cbo_state = 4
        elif st.cbo_state == 4:
            if comb["dcache_resp_ready"] and x.dcache_resp_valid:
                new.cbo_state = 5
        elif st.cbo_state == 5:
            if x.writeback_ready and comb["writeback_valid"]:
                new.cbo_state = 0
                new.cbo_uid = None

        return new

    @staticmethod
    def _internal(comb: dict[str, Any]) -> Mapping[str, Any]:
        keys = (
            "dq_ready0", "dq_ready1", "dq_empty", "to_sbuf_valid0",
            "to_sbuf_valid1", "can_enq0", "can_enq1", "deq_count",
            "uncache_req_valid", "dcache_req_valid", "dcache_resp_ready",
            "writeback_valid", "flush", "mmio_busy",
        )
        return {key: comb[key] for key in keys}
