"""Independent cycle-level reference model for the ResponseUnit DUT.

Scope and provenance
--------------------
This module predicts the ResponseUnit outputs and next slot state from the
specification-level behavior rules recorded in ``docs/spec/design/response_unit.md``
and ``docs/spec/verification/response_unit.md``.  It targets the current
``public-9b0eeb0a5`` DefaultConfig snapshot
(``9b0eeb0a578200b0cff50e0f03f10d459adef1ab``).  Every rule is derived in
``derive`` mode from that staged RTL snapshot and is therefore *inferred*, not
confirmed by an independent protocol document.  The model never reads DUT
outputs, pins, waveforms or runtime state: it is a pure Python state machine.

Applicable configuration
------------------------
* 16 response slots (``SLOT_COUNT = 16``).
* One ``alloc_s4`` and one ``alloc_s6`` event per cycle, both without a
  ready/ack pin (design R-ALLOC-FULL); allocation is dropped when no free slot
  remains and never overwrites an occupied slot.
* 256-bit data beats (``DATA_WIDTH``) with two beat-valid flags per slot.
* Single clock; one call to :meth:`ResponseUnitModel.step` represents one
  rising edge.

Input identity and units
------------------------
* Slot identity is ``task.reqID`` (12 bit).  Stream channels match a slot when
  ``buffer_valid`` is set and ``task.reqID == channel.txnID``; ``task.txnID``
  is *not* the matching key (verification FC-MATCH-ID / R-MATCH-ID).
* When several slots match one channel the lowest slot index is updated.
* ``dataID[1]`` selects beat 0 or beat 1; ``dataID[0]`` is not used by the
  staged RTL (design R-DATAID-ZERO, OPEN).
* ``snRxdat``/``bypassData_0``/``bypassData_1`` require ``opcode == 0x04``;
  ``snRxrsp`` accepts ``opcode in {0x04, 0x05}``; ``rnRxdat`` requires
  ``opcode == 0x01``; ``rnRxrsp`` uses ``opcode 0x01`` for snoop
  acknowledgement and ``opcode 0x02`` for completion acknowledgement.
* Opcodes ``0x07`` and ``0x26`` are the read opcodes selecting ``txdat``;
  every other opcode selects ``txrsp`` (verification FC-TX-RSP / FC-TX-DAT).

State meaning (per slot)
------------------------
``valid``
    Slot is occupied.  Cleared when ``will_free`` releases it (the release is
    visible in ``respInfo_valid`` one cycle before the register clears).
``state_w_datRsp`` / ``state_w_snpRsp`` / ``state_w_compack`` / ``state_w_comp``
    Input-side completion indicators.  ``will_free`` requires all six of
    ``state_w_datRsp``, ``state_s_comp``, ``state_w_compack``,
    ``state_w_snpRsp``, ``state_w_comp`` and ``state_s_urgentRead``.
``state_s_comp`` / ``state_s_urgentRead``
    Output-side handshake state: ``txrsp``/``txdat`` and ``urgentRead``
    handshakes respectively.
``beatValids_0`` / ``beatValids_1``
    Per-beat data validity flags (one beat, not a count).
``snpVec_0`` / ``resp``
    Mutable task fields: snoop-vector bit reduced by snoop/RN responses, and
    response code modified by an RN data error response for read-unique
    opcode ``0x07`` (``resp[2] == 1`` sets bit 0x04).
``data_0`` / ``data_1``
    256-bit data beats.  ``alloc_s4`` deliberately retains previously stored
    data (design R-S4-STALE-DATA, OPEN); ``alloc_s6`` loads both beats.
``is_miss``
    Mapped miss indicator, loaded by ``alloc_s4`` and forced to 0 by
    ``alloc_s6``.

Output timing contract
----------------------
Mirrors ``ResponseUnitEnv.step`` / ``ResponseUnitMonitor``: the snapshot
returned by :meth:`step` is the pre-edge output view presented during the
cycle that just ended.  Handshake payloads pair that snapshot's ``valid`` with
the ``ready`` supplied in the same :class:`CycleInputs`; register effects of
the inputs appear in the next :meth:`step` snapshot.  To predict a DUT
sequence before driving it::

    model = ResponseUnitModel()
    for cycle_inputs in sequence:
        expected = model.outputs(cycle_inputs)  # pre-edge, matches env.step()
        actual = await env.step(cycle_inputs)
        env.compare_snapshot("M-...", expected=expected, actual=actual)

Known OPEN items (kept unproven rather than silently assumed)
-------------------------------------------------------------
* No independent protocol document is present in ``derive`` mode.  Every rule
  below is an inferred characterization of the current RTL snapshot and cannot
  establish hardware acceptance by itself.
* ``dataID[0]`` is ignored (R-DATAID-ZERO); duplicate/out-of-order beats,
  duplicate ``reqID`` matching, and the legality of same-cycle multi-channel
  conflicts remain OPEN.
* ``alloc_s4`` retains stale data beats (R-S4-STALE-DATA); full-slot drops and
  same-cycle allocation quota have no independent acknowledgement contract
  (R-ALLOC-FULL); ``alloc_s6`` forced completion/miss values remain inferred
  (R-S6-FORCED / R-S6-MISS).
* ``rnRxdat + rnRxrsp`` same-cycle snoop reduction is intentionally not gated
  by ``task_replSnp``, while the data/error path is gated; producer legality is
  OPEN.  Error-response opcode semantics remain inferred (R-RESP-ERR).
* ``urgentRead`` payload while ``valid == 0`` is unspecified (P-10), and its
  protocol meaning and invalid-channel payload constraints are OPEN.  Invalid
  channels and slots use zero/default payloads here and must be masked during
  comparison; in particular the RTL's combinational ``txrsp.chiOpcode`` can be
  ``0x04`` while ``txrsp.valid == 0`` (P-13).
* ``respInfo`` same-cycle combinational ``w_compack`` ignores slot validity and
  internal preconditions (P-07 / R-INFO-COMPACK), and ``valid`` drops one cycle
  early on ``will_free`` (P-11); consumer sampling phase is OPEN.
* Backpressure payload stability is not asserted here (R-TX-ARB-STABLE); the
  model recomputes combinational outputs each cycle from the state.  Fairness
  beyond the inferred round-robin state machine and downstream field trimming
  are also OPEN.
* In-flight reset cancellation/replay semantics are not defined by an
  independent contract (R-RESET-INFLIGHT); :meth:`reset` only clears the model
  to the zero state observed after reset assertion.
* ``txrsp_bits_chiOpcode`` transform (P-12) maps to 0x04/0x05 as characterized
  from the staged RTL; its CHI protocol meaning remains OPEN.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from .env.api import RESPINFO_FIELD_SPECS
from .env.transactions import (
    CycleInputs,
    OutputSnapshot,
    RespInfoOut,
    RespInfoSnapshot,
    Task,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)

SLOT_COUNT = 16
READ_OPCODES = frozenset((0x07, 0x26))

__all__ = [
    "ArbiterState",
    "READ_OPCODES",
    "ResponseUnitModel",
    "SLOT_COUNT",
    "SlotState",
    "snapshot_differences",
]

_SLOT_MASK = (1 << SLOT_COUNT) - 1
_SLOT_WIDTHS = tuple(dict(RESPINFO_FIELD_SPECS) for _ in range(SLOT_COUNT))


@dataclass
class SlotState:
    """Mutable state of one response slot.

    Field names mirror the observable architecture (``valid``, task fields,
    completion flags, two data beats, beat valids, ``is_miss``).  ``snpVec_0``
    and ``resp`` are the mutable copies of the corresponding task fields.
    """

    valid: int = 0
    task: Task = field(default_factory=Task)
    snpVec_0: int = 0
    resp: int = 0
    state_w_datRsp: int = 0
    state_w_snpRsp: int = 0
    state_w_compack: int = 0
    state_w_comp: int = 0
    state_s_comp: int = 0
    state_s_urgentRead: int = 0
    beatValids_0: int = 0
    beatValids_1: int = 0
    data_0: int = 0
    data_1: int = 0
    is_miss: int = 0


@dataclass(frozen=True)
class ArbiterState:
    """Round-robin state of one output arbiter (16-bit masks)."""

    pending_mask: int = 0
    rr_grant_mask: int = 0


@dataclass(frozen=True)
class _Matches:
    sn_rxdat: int | None = None
    sn_rxrsp: int | None = None
    bypass0: int | None = None
    bypass1: int | None = None
    rn_rxdat: int | None = None
    rn_rxrsp_snp: int | None = None
    rn_rxrsp_compack: int | None = None
    combined: int | None = None


@dataclass(frozen=True)
class _EvalInfo:
    """Combinational evaluation result shared by ``outputs`` and ``step``."""

    will_free: tuple[bool, ...]
    txrsp_mask: int
    txrsp_chosen_oh: int
    txrsp_idx: int | None
    txdat_mask: int
    txdat_chosen_oh: int
    txdat_idx: int | None
    urgent_mask: int
    urgent_idx: int | None


def _is_read(slot: SlotState) -> bool:
    return slot.task.chiOpcode in READ_OPCODES


def _will_free(slot: SlotState) -> bool:
    """A slot is released only when all six completion conditions hold."""
    return bool(
        slot.valid
        and slot.state_w_datRsp
        and slot.state_s_comp
        and slot.state_w_compack
        and slot.state_w_snpRsp
        and slot.state_w_comp
        and slot.state_s_urgentRead
    )


def _lowest_index(mask: int) -> int | None:
    if not mask:
        return None
    return (mask & -mask).bit_length() - 1


def _arb_choice(mask: int, arbiter: ArbiterState) -> tuple[int | None, int]:
    """Choose the output slot: round-robin candidate if present, else lowest."""
    if not mask:
        return None, 0
    eligible_rr = arbiter.rr_grant_mask & arbiter.pending_mask
    rr_one_hot = eligible_rr & -eligible_rr
    chosen = rr_one_hot if (rr_one_hot & mask) else (mask & -mask)
    return chosen.bit_length() - 1, chosen


def _next_arbiter(mask: int, chosen_oh: int) -> ArbiterState:
    """Advance pending/grant masks after one successful handshake."""
    pending = mask & ~chosen_oh & _SLOT_MASK
    grant = 0
    for bit in range(1, SLOT_COUNT):
        if chosen_oh & ((1 << bit) - 1):
            grant |= 1 << bit
    return ArbiterState(pending_mask=pending, rr_grant_mask=grant)


def _txrsp_payload(slot: SlotState) -> TxrspOut:
    original = slot.task.chiOpcode
    mapped_high = original in (0x1B, 0x17) or (original == 0x42 and bool(slot.is_miss))
    return TxrspOut(
        valid=1,
        tgtID=slot.task.tgtID,
        srcID=slot.task.srcID,
        txnID=slot.task.txnID,
        dbID=slot.task.dbID,
        chiOpcode=0x05 if mapped_high else 0x04,
        resp=slot.resp,
        fwdState=slot.task.fwdState,
        pCrdType=slot.task.pCrdType,
    )


def _txdat_payload(slot: SlotState) -> TxdatOut:
    return TxdatOut(
        valid=1,
        tgtID=slot.task.tgtID,
        srcID=slot.task.srcID,
        txnID=slot.task.txnID,
        homeNID=slot.task.homeNID,
        dbID=slot.task.dbID,
        resp=slot.resp,
        fwdState=slot.task.fwdState,
        data_0=slot.data_0,
        data_1=slot.data_1,
    )


def _urgent_payload(slot: SlotState) -> UrgentOut:
    return UrgentOut(
        valid=1,
        set=slot.task.set,
        bank=slot.task.bank,
        tag=slot.task.tag,
        tgtID=slot.task.tgtID,
        srcID=slot.task.srcID,
        txnID=slot.task.reqID,
        pCrdType=slot.task.pCrdType,
    )


def _respinfo_out(slot: SlotState, will_free: bool, inputs: CycleInputs) -> RespInfoOut:
    same_cycle_compack = bool(
        inputs.rnRxrsp is not None
        and inputs.rnRxrsp.opcode == 0x02
        and inputs.rnRxrsp.txnID == slot.task.reqID
    )
    return RespInfoOut(
        valid=int(bool(slot.valid and not will_free)),
        set=slot.task.set,
        tag=slot.task.tag,
        opcode=slot.task.chiOpcode,
        reqID=slot.task.reqID,
        w_snpRsp=slot.state_w_snpRsp,
        w_compdata=slot.state_w_datRsp,
        w_compack=int(bool(slot.state_w_compack or same_cycle_compack)),
        is_miss=slot.is_miss,
    )


class ResponseUnitModel:
    """Pure-Python independent predictor for ResponseUnit outputs/state."""

    def __init__(self) -> None:
        self.slots: list[SlotState] = [SlotState() for _ in range(SLOT_COUNT)]
        self.txrsp_arbiter = ArbiterState()
        self.txdat_arbiter = ArbiterState()
        self.cycle = 0

    # -- lifecycle ----------------------------------------------------------

    def reset(self) -> None:
        """Clear every slot register and both arbiter masks to zero."""
        self.slots = [SlotState() for _ in range(SLOT_COUNT)]
        self.txrsp_arbiter = ArbiterState()
        self.txdat_arbiter = ArbiterState()
        self.cycle = 0

    def will_free_mask(self) -> int:
        """16-bit mask of slots whose six completion conditions all hold."""
        mask = 0
        for index, slot in enumerate(self.slots):
            if _will_free(slot):
                mask |= 1 << index
        return mask

    # -- observation / step -------------------------------------------------

    def outputs(self, inputs: CycleInputs | None = None) -> OutputSnapshot:
        """Predict the pre-edge output snapshot without changing state."""
        inputs = inputs if inputs is not None else CycleInputs()
        snapshot, _ = self._evaluate(inputs)
        return snapshot

    def step(self, inputs: CycleInputs | None = None) -> OutputSnapshot:
        """Return the pre-edge snapshot, then apply one rising edge of inputs."""
        inputs = inputs if inputs is not None else CycleInputs()
        snapshot, evaluation = self._evaluate(inputs)
        self._advance(inputs, evaluation)
        self.cycle += 1
        return snapshot

    # -- combinational evaluation ------------------------------------------

    def _evaluate(self, inputs: CycleInputs) -> tuple[OutputSnapshot, _EvalInfo]:
        will_free = tuple(_will_free(slot) for slot in self.slots)
        txrsp_mask = 0
        txdat_mask = 0
        urgent_mask = 0

        for index, slot in enumerate(self.slots):
            base_ready = (
                slot.valid
                and slot.state_w_datRsp
                and slot.state_w_snpRsp
                and slot.state_s_urgentRead
                and not slot.state_s_comp
            )
            if base_ready:
                if _is_read(slot):
                    txdat_mask |= 1 << index
                elif slot.state_w_comp:
                    txrsp_mask |= 1 << index
            if slot.valid and not slot.state_s_urgentRead:
                urgent_mask |= 1 << index

        txrsp_idx, txrsp_oh = _arb_choice(txrsp_mask, self.txrsp_arbiter)
        txdat_idx, txdat_oh = _arb_choice(txdat_mask, self.txdat_arbiter)
        urgent_idx = _lowest_index(urgent_mask)

        txrsp = _txrsp_payload(self.slots[txrsp_idx]) if txrsp_mask else TxrspOut()
        txdat = _txdat_payload(self.slots[txdat_idx]) if txdat_mask else TxdatOut()
        urgent = _urgent_payload(self.slots[urgent_idx]) if urgent_mask else UrgentOut()
        resp_slots = tuple(
            _respinfo_out(slot, wf, inputs)
            for slot, wf in zip(self.slots, will_free)
        )
        snapshot = OutputSnapshot(
            cycle=self.cycle,
            txrsp=txrsp,
            txdat=txdat,
            urgentRead=urgent,
            respinfo=RespInfoSnapshot(slots=resp_slots, slot_widths=_SLOT_WIDTHS),
            widths={},
        )
        evaluation = _EvalInfo(
            will_free=will_free,
            txrsp_mask=txrsp_mask,
            txrsp_chosen_oh=txrsp_oh,
            txrsp_idx=txrsp_idx,
            txdat_mask=txdat_mask,
            txdat_chosen_oh=txdat_oh,
            txdat_idx=txdat_idx,
            urgent_mask=urgent_mask,
            urgent_idx=urgent_idx,
        )
        return snapshot, evaluation

    # -- allocation / channel matching -------------------------------------

    def _alloc_targets(self, inputs: CycleInputs) -> tuple[int | None, int | None]:
        """Return ``(s4_slot, s6_slot)``: lowest free slots, s6 first.

        ``alloc_s6`` claims the lowest free slot.  ``alloc_s4`` claims the
        lowest free slot that ``alloc_s6`` did not claim in the same cycle.
        When no slot remains the allocation is silently dropped.
        """
        free = [index for index, slot in enumerate(self.slots) if not slot.valid]
        s6_slot = free[0] if (inputs.s6 is not None and free) else None
        remaining = [index for index in free if index != s6_slot]
        s4_slot = remaining[0] if (inputs.s4 is not None and remaining) else None
        return s4_slot, s6_slot

    def _match_indices(self, inputs: CycleInputs) -> _Matches:
        slots = self.slots

        def first(predicate: Any) -> int | None:
            for index, slot in enumerate(slots):
                if predicate(slot):
                    return index
            return None

        sn_rxdat = None
        if inputs.snRxdat is not None and inputs.snRxdat.opcode == 0x04:
            txn_id = inputs.snRxdat.txnID
            sn_rxdat = first(lambda s: s.valid and s.task.reqID == txn_id)

        sn_rxrsp = None
        if inputs.snRxrsp is not None and inputs.snRxrsp.opcode in (0x04, 0x05):
            txn_id = inputs.snRxrsp.txnID
            sn_rxrsp = first(lambda s: s.valid and s.task.reqID == txn_id)

        bypass0 = None
        if inputs.bypass0 is not None and inputs.bypass0.opcode == 0x04:
            txn_id = inputs.bypass0.txnID
            bypass0 = first(lambda s: s.valid and s.task.reqID == txn_id)

        bypass1 = None
        if inputs.bypass1 is not None and inputs.bypass1.opcode == 0x04:
            txn_id = inputs.bypass1.txnID
            bypass1 = first(lambda s: s.valid and s.task.reqID == txn_id)

        rn_rxdat = None
        if inputs.rnRxdat is not None and inputs.rnRxdat.opcode == 0x01:
            txn_id = inputs.rnRxdat.txnID
            rn_rxdat = first(
                lambda s: s.valid and s.task.reqID == txn_id and s.task.replSnp == 0
            )

        rn_rxrsp_snp = None
        rn_rxrsp_compack = None
        if inputs.rnRxrsp is not None:
            txn_id = inputs.rnRxrsp.txnID
            if inputs.rnRxrsp.opcode == 0x01:
                rn_rxrsp_snp = first(
                    lambda s: (
                        s.valid
                        and s.task.reqID == txn_id
                        and s.state_w_snpRsp == 0
                    )
                )
            elif inputs.rnRxrsp.opcode == 0x02:
                rn_rxrsp_compack = first(
                    lambda s: (
                        s.valid
                        and s.task.reqID == txn_id
                        and s.state_w_datRsp
                        and s.state_s_comp
                        and not s.state_w_compack
                    )
                )

        combined = None
        if (
            inputs.rnRxdat is not None
            and inputs.rnRxrsp is not None
            and inputs.rnRxdat.opcode == 0x01
            and inputs.rnRxrsp.opcode == 0x01
            and inputs.rnRxdat.txnID == inputs.rnRxrsp.txnID
        ):
            txn_id = inputs.rnRxrsp.txnID
            combined = first(
                lambda s: (
                    s.valid
                    and s.task.reqID == txn_id
                    and s.state_w_snpRsp == 0
                )
            )

        return _Matches(
            sn_rxdat=sn_rxdat,
            sn_rxrsp=sn_rxrsp,
            bypass0=bypass0,
            bypass1=bypass1,
            rn_rxdat=rn_rxdat,
            rn_rxrsp_snp=rn_rxrsp_snp,
            rn_rxrsp_compack=rn_rxrsp_compack,
            combined=combined,
        )

    # -- clock-edge state transition ---------------------------------------

    def _advance(self, inputs: CycleInputs, evaluation: _EvalInfo) -> None:
        old_slots = self.slots
        s4_target, s6_target = self._alloc_targets(inputs)
        matches = self._match_indices(inputs)

        txrsp_fire = bool(inputs.ready.txrsp and evaluation.txrsp_mask)
        txdat_fire = bool(inputs.ready.txdat and evaluation.txdat_mask)
        urgent_fire = bool(inputs.ready.urgentRead and evaluation.urgent_mask)

        next_slots: list[SlotState] = []
        for index in range(SLOT_COUNT):
            old = old_slots[index]
            new = replace(old)
            wf = evaluation.will_free[index]

            alloc_s4 = s4_target == index
            alloc_s6 = s6_target == index
            sn_dat = matches.sn_rxdat == index
            sn_rsp = matches.sn_rxrsp == index
            bp0 = matches.bypass0 == index
            bp1 = matches.bypass1 == index
            rn_dat = matches.rn_rxdat == index
            rn_rsp_snp = matches.rn_rxrsp_snp == index
            rn_rsp_compack = matches.rn_rxrsp_compack == index
            combined = matches.combined == index

            # 1. Occupancy.
            new.valid = 0 if wf else int(bool(old.valid or alloc_s4 or alloc_s6))

            # 2. Task fields and mutable response/snoop-vector fields.
            if alloc_s4:
                source = inputs.s4
                new.task = source.task
                new.snpVec_0 = source.task.snpVec_0
                new.resp = source.task.resp
                new.state_w_snpRsp = source.state_w_snpRsp
            elif alloc_s6:
                source = inputs.s6
                new.task = source.task
                new.snpVec_0 = source.task.snpVec_0
                new.resp = source.task.resp
                new.state_w_snpRsp = source.state_w_snpRsp
            else:
                rn_rxdat_evt = inputs.rnRxdat if rn_dat else None
                rn_rxrsp_evt = inputs.rnRxrsp if (rn_rsp_snp or rn_rsp_compack) else None
                if (
                    rn_rxdat_evt is not None
                    and ((rn_rxdat_evt.resp >> 2) & 1)
                    and old.task.chiOpcode == 0x07
                ):
                    new.resp = old.resp | 0x04
                if (
                    combined
                    and inputs.rnRxdat is not None
                    and inputs.rnRxrsp is not None
                ):
                    # The combined snoop reduction does not inspect replSnp;
                    # the data/error paths remain gated by rn_dat.
                    keep = int(inputs.rnRxdat.srcID != 0) & int(
                        inputs.rnRxrsp.srcID != 0
                    )
                    new.snpVec_0 = old.snpVec_0 & keep
                    new.state_w_snpRsp = 1 - new.snpVec_0
                elif rn_rsp_snp and rn_rxrsp_evt is not None:
                    new.snpVec_0 = old.snpVec_0 & int(rn_rxrsp_evt.srcID != 0)
                    new.state_w_snpRsp = 1 - new.snpVec_0
                elif rn_dat and rn_rxdat_evt is not None:
                    new.snpVec_0 = old.snpVec_0 & int(rn_rxdat_evt.srcID != 0)
                    new.state_w_snpRsp = 1 - new.snpVec_0

            # 3. Completion flags (compack, comp).
            if alloc_s4:
                new.state_w_compack = inputs.s4.state_w_compack
            elif alloc_s6:
                new.state_w_compack = 0
            else:
                new.state_w_compack = old.state_w_compack
            if rn_rsp_compack:
                new.state_w_compack = 1

            suppress_w_comp = bool(
                rn_dat
                and inputs.rnRxdat is not None
                and ((inputs.rnRxdat.resp >> 2) & 1)
                and old.task.chiOpcode in (0x08, 0x09)
            )
            if suppress_w_comp:
                new.state_w_comp = 0
            elif sn_rsp:
                new.state_w_comp = 1
            elif alloc_s4:
                new.state_w_comp = inputs.s4.state_w_comp
            elif alloc_s6:
                new.state_w_comp = 1
            else:
                new.state_w_comp = old.state_w_comp

            # 4. Data beats, beat valids, and w_datRsp.
            bp0_evt = inputs.bypass0 if bp0 else None
            bp1_evt = inputs.bypass1 if bp1 else None
            rn_evt = inputs.rnRxdat if rn_dat else None
            sn_evt = inputs.snRxdat if sn_dat else None

            if rn_evt is not None:
                rn_beat = (rn_evt.dataID >> 1) & 1
                rn_bv0 = old.beatValids_0 | (1 - rn_beat)
                rn_bv1 = old.beatValids_1 | rn_beat
                rn_datrsp = int(bool(rn_bv0 and rn_bv1))
            else:
                rn_bv0 = 0
                rn_bv1 = 0
                rn_datrsp = 0

            if rn_evt is not None:
                datrsp_base = rn_datrsp
            elif sn_evt is not None:
                datrsp_base = int((old.beatValids_0 + old.beatValids_1) == 1)
            elif alloc_s4:
                datrsp_base = inputs.s4.state_w_datRsp
            elif alloc_s6:
                datrsp_base = 1
            else:
                datrsp_base = old.state_w_datRsp
            new.state_w_datRsp = 0 if wf else int(
                bool(bp1_evt is not None or bp0_evt is not None or datrsp_base)
            )

            if bp1_evt is not None and ((bp1_evt.dataID >> 1) & 1) == 0:
                new.data_0 = bp1_evt.data
            elif bp0_evt is not None:
                new.data_0 = bp0_evt.data
            elif rn_evt is not None and ((rn_evt.dataID >> 1) & 1) == 0:
                new.data_0 = rn_evt.data
            elif sn_evt is not None and ((sn_evt.dataID >> 1) & 1) == 0:
                new.data_0 = sn_evt.data
            elif alloc_s6:
                new.data_0 = inputs.s6.data_0

            if bp1_evt is not None and ((bp1_evt.dataID >> 1) & 1) == 1:
                new.data_1 = bp1_evt.data
            elif rn_evt is not None and ((rn_evt.dataID >> 1) & 1) == 1:
                new.data_1 = rn_evt.data
            elif sn_evt is not None and ((sn_evt.dataID >> 1) & 1) == 1:
                new.data_1 = sn_evt.data
            elif alloc_s6:
                new.data_1 = inputs.s6.data_1

            if rn_evt is not None:
                beat0_base = rn_bv0
            elif sn_evt is not None:
                beat0_base = old.beatValids_0 | int(
                    ((sn_evt.dataID >> 1) & 1) == 0
                )
            elif alloc_s4:
                beat0_base = 0
            else:
                beat0_base = 1 if alloc_s6 else old.beatValids_0
            new.beatValids_0 = int(
                bool(
                    (bp1_evt is not None and ((bp1_evt.dataID >> 1) & 1) == 0)
                    or bp0_evt is not None
                    or beat0_base
                )
            )

            if rn_evt is not None:
                beat1_base = rn_bv1
            elif sn_evt is not None:
                beat1_base = old.beatValids_1 | ((sn_evt.dataID >> 1) & 1)
            elif alloc_s4:
                beat1_base = 0
            else:
                beat1_base = 1 if alloc_s6 else old.beatValids_1
            new.beatValids_1 = int(
                bool(
                    (bp1_evt is not None and ((bp1_evt.dataID >> 1) & 1) == 1)
                    or beat1_base
                )
            )

            # 5. Output-side handshake state.
            txrsp_chosen = bool(txrsp_fire and evaluation.txrsp_idx == index)
            txdat_chosen = bool(txdat_fire and evaluation.txdat_idx == index)
            urgent_chosen = bool(urgent_fire and evaluation.urgent_idx == index)
            new.state_s_comp = int(
                bool(
                    txrsp_chosen
                    or txdat_chosen
                    or ((not alloc_s4 and not alloc_s6) and old.state_s_comp)
                )
            )
            if rn_rsp_snp and inputs.rnRxrsp is not None:
                snp_after_rxrsp = old.snpVec_0 & int(inputs.rnRxrsp.srcID != 0)
                urgent_base = int(
                    bool(
                        snp_after_rxrsp
                        or old.beatValids_1
                        or old.beatValids_0
                        or old.state_w_datRsp
                    )
                )
                new.state_s_urgentRead = int(bool(urgent_base or urgent_chosen))
            else:
                new.state_s_urgentRead = int(
                    bool(alloc_s4 or alloc_s6 or old.state_s_urgentRead or urgent_chosen)
                )

            # 6. is_miss mapping.
            if alloc_s4:
                new.is_miss = inputs.s4.is_miss
            elif alloc_s6:
                new.is_miss = 0
            else:
                new.is_miss = old.is_miss

            next_slots.append(new)

        if txrsp_fire:
            self.txrsp_arbiter = _next_arbiter(
                evaluation.txrsp_mask, evaluation.txrsp_chosen_oh
            )
        if txdat_fire:
            self.txdat_arbiter = _next_arbiter(
                evaluation.txdat_mask, evaluation.txdat_chosen_oh
            )
        self.slots = next_slots


def snapshot_differences(
    expected: OutputSnapshot,
    actual: OutputSnapshot,
    *,
    include_invalid_payload: bool = False,
) -> list[str]:
    """Return field-level differences between two output snapshots.

    Payload fields of invalid channels/slots are don't-care and are skipped
    unless ``include_invalid_payload`` is set.  The function never reads DUT
    state; it is used by model self-checks and can also be used to show that
    an alternative (wrong) rule produces a distinguishable snapshot.
    """
    differences: list[str] = []
    for channel in ("txrsp", "txdat", "urgentRead"):
        exp = getattr(expected, channel)
        act = getattr(actual, channel)
        if exp.valid != act.valid:
            differences.append(
                f"{channel}.valid: expected {exp.valid} actual {act.valid}"
            )
        elif exp.valid or include_invalid_payload:
            for name in exp.__dataclass_fields__:
                if name == "valid":
                    continue
                exp_value = getattr(exp, name)
                act_value = getattr(act, name)
                if exp_value != act_value:
                    differences.append(
                        f"{channel}.{name}: expected {exp_value} actual {act_value}"
                    )

    for index, (exp, act) in enumerate(
        zip(expected.respinfo.slots, actual.respinfo.slots)
    ):
        if exp.valid != act.valid:
            differences.append(
                f"respinfo[{index}].valid: expected {exp.valid} actual {act.valid}"
            )
        elif exp.valid or include_invalid_payload:
            for name in exp.__dataclass_fields__:
                if name == "valid":
                    continue
                exp_value = getattr(exp, name)
                act_value = getattr(act, name)
                if exp_value != act_value:
                    differences.append(
                        f"respinfo[{index}].{name}: "
                        f"expected {exp_value} actual {act_value}"
                    )
    return differences
