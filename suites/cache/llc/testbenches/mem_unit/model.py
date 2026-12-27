"""Independent reference model for the staged ``mem_unit`` RTL.

Source and scope
----------------
The model is derived from ``ut_project/docs/spec/design/mem_unit.md`` (the
requirements ``FC-*`` and timing/priority notes are ``inferred`` from
``inputs/rtl/MemUnit.sv`` and the two ``FastArbiter`` modules; no independent
interface document was supplied in ``document_mode=derive``).  It never reads
DUT outputs to construct an expectation and does not replay the RTL's generated
priority encoders or net-level assignments: it keeps an explicit per-slot
transaction/state ledger and implements the documented behavioral rules.

Applicable configuration and units
----------------------------------
* DUT ``llc/mem_unit`` under XiangShan ``public-9b0eeb0a5``
  (``DefaultConfig``, commit ``9b0eeb0a578200b0cff50e0f03f10d459adef1ab``),
  fixed 16 buffer slots ``buffer_0..buffer_15``; there are no design
  parameters.  The implementation is a characterization inferred from the
  current ``inputs/rtl/MemUnit.sv`` (SHA-256
  ``90a9d9fe0a46645413df723ee8885b255cd520cec17e33da5198bf6fa3308c38``)
  and its two registered arbiters, not an independently confirmed golden.
  The model never reads DUT outputs to construct an expectation.
* One ``step`` corresponds to one rising ``clock`` edge; ``reset`` is an
  asynchronous active-high clear modelled by :meth:`MemUnitModel.reset`.
* Inputs use the same channel/payload shapes and derived widths as
  :mod:`env.bundle` (``alloc_s4``, ``alloc_s6``, ``urgent_read_req``,
  ``sn_rxrsp``, ``rn_rxdat``, ``rn_rxrsp``, ``txreq_ready``, ``txdat_ready``,
  ``resp_info``).
* Granularity: one 16-slot state ledger; task fields are single registers,
  data is two 256-bit beats (``data_0``/``data_1``), ``beat_valids`` is 2 bits,
  and responses/allocation are sampled as single-edge events.  ``memInfo`` is
  a combinational view of the slot registers; ``bypassData_0/1`` and
  ``txreq``/``txdat`` are combinational views of state plus current inputs.

Identity
--------
Physical slot index ``0..15`` is a buffer position, not an architecture
identity.  Matching uses the driven transaction fields: ``task.reqID`` matches
``sn_rxrsp.txnID`` / ``rn_rxdat.txnID`` / ``rn_rxrsp.txnID``,
``task.txnID`` is the outgoing request/data identity (and is replaced by
``sn_rxrsp.dbID`` for opcodes ``0x05``/``0x06``), and the inferred bypass
conflict key is the 40-bit ``{tag[26:0], set[12:0]}`` only.

State meaning
-------------
``ModelSlot`` holds ``valid``, the full S6 task field set, the five state bits
``s_issue_req`` / ``s_issue_dat`` / ``w_dat_rsp`` / ``w_dbid`` / ``w_comp``,
both 256-bit data beats and ``beat_valids``.  Releasing a slot clears only
``valid``; the remaining registers retain their last values (visible on
``memInfo`` because its other fields are not gated by ``valid``).
``BypassRegister`` holds the registered ``fakeRsp`` values and valid pulse.
Each :class:`RoundRobinArbiter` holds the remaining candidate set and last
selected slot: the txreq arbiter advances on every edge with candidates
(``io_out_ready`` is tied high), while the txdat arbiter advances only on
``io_txdat_ready``.

Unconfirmed boundaries
----------------------
``FC-TXREQ-STABLE`` (payload/hold contract while ``txreq_ready=0``),
``FC-RESET-INFLIGHT``, ``FC-LEGAL-DOMAIN`` and the bypass ``dataID``/opcode
semantics remain ``open`` in the specification.  This model predicts the
inferred RTL characterization for comparison, but a match must not be reported
as confirmation of those open contracts.  In-flight reset cancellation and
reset-duration side effects are intentionally not asserted beyond the
asynchronous clear of all state.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from suites.cache.llc.testbenches.mem_unit.env.bundle import (
    INPUT_SCHEMAS,
    OUTPUT_SCHEMAS,
    S4_TASK_FIELDS,
    S6_TASK_FIELDS,
    TASK_WIDTHS,
)

SLOT_COUNT = 16

# Inferred fixed encodings from the design spec (basis: inferred).
OPCODE_0X1D = 0x1D
OPCODE_0X04 = 0x04
OPCODE_0X05 = 0x05
OPCODE_0X06 = 0x06
OPCODE_0X07 = 0x07
OPCODE_0X26 = 0x26
BLOCK_OPCODES: tuple[int, ...] = (OPCODE_0X07, OPCODE_0X26)
S4_FIXED_SIZE = 0x6
BYPASS_OPCODE = OPCODE_0X04
BYPASS_CHANNEL_1_DATA_ID = 0x2

# Input channels owned by the model (control/clock/reset are handled by the env).
INPUT_CHANNEL_NAMES: tuple[str, ...] = tuple(
    name for name in INPUT_SCHEMAS if name != "control"
)

# Output fields derived from the port schema, so no key can silently drift.
TXREQ_FIELDS: tuple[str, ...] = tuple(
    name for name in OUTPUT_SCHEMAS["txreq"] if name != "valid"
)
TXDAT_TASK_FIELDS: tuple[str, ...] = tuple(
    name
    for name in OUTPUT_SCHEMAS["txdat"]
    if name not in ("valid", "data_0", "data_1")
)
MEMINFO_FIELDS: tuple[str, ...] = tuple(OUTPUT_SCHEMAS["mem_info"]["m0"].keys())
BYPASS_0_FIELDS: tuple[str, ...] = tuple(OUTPUT_SCHEMAS["bypass_data_0"].keys())
BYPASS_1_FIELDS: tuple[str, ...] = tuple(OUTPUT_SCHEMAS["bypass_data_1"].keys())

MODEL_OUTPUT_CHANNELS: tuple[str, ...] = (
    "mem_info",
    "txreq",
    "txdat",
    "bypass_data_0",
    "bypass_data_1",
    "urgent_read_ready",
)

for _field in TXREQ_FIELDS:
    if _field not in S6_TASK_FIELDS:
        raise AssertionError(f"txreq field {_field!r} is not an S6 task field")
for _field in TXDAT_TASK_FIELDS:
    if _field not in S6_TASK_FIELDS:
        raise AssertionError(f"txdat field {_field!r} is not an S6 task field")


# ---------------------------------------------------------------------------
# Input construction / validation helpers
# ---------------------------------------------------------------------------


def _zero_like(schema: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: (_zero_like(value) if isinstance(value, Mapping) else 0)
        for key, value in schema.items()
    }


def _merge_known(
    schema: Mapping[str, Any],
    overrides: Mapping[str, Any],
    *,
    path: str,
) -> dict[str, Any]:
    """Merge a partial payload over a zero template, validating every leaf.

    Missing leaves mean the channel is idle (0) for that field.  Unknown keys,
    non-integer values (including ``bool``) and values outside the derived port
    width are rejected instead of being silently truncated or defaulted.
    """
    if not isinstance(overrides, Mapping):
        raise ValueError(f"{path}: expected mapping, got {type(overrides).__name__}")
    unknown = sorted(set(overrides) - set(schema))
    if unknown:
        raise ValueError(f"{path}: unknown fields {unknown}")
    out: dict[str, Any] = {}
    for key, leaf in schema.items():
        if isinstance(leaf, Mapping):
            sub = overrides.get(key, {})
            out[key] = _merge_known(leaf, sub, path=f"{path}.{key}")
        else:
            value = overrides.get(key, 0)
            width = int(leaf.width)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(
                    f"{path}.{key}: expected int, got {type(value).__name__}"
                )
            if not 0 <= value < (1 << width):
                raise ValueError(
                    f"{path}.{key}: {value:#x} out of range for width {width}"
                )
            out[key] = value
    return out


def idle_inputs() -> dict[str, Any]:
    """Return every model-owned input channel in its idle (all-zero) state."""
    return {name: _zero_like(INPUT_SCHEMAS[name]) for name in INPUT_CHANNEL_NAMES}


def complete_inputs(inputs: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return a complete, validated input tree from a (possibly partial) map."""
    if inputs is None:
        return idle_inputs()
    if not isinstance(inputs, Mapping):
        raise ValueError(f"inputs: expected mapping, got {type(inputs).__name__}")
    unknown = sorted(set(inputs) - set(INPUT_CHANNEL_NAMES))
    if unknown:
        raise ValueError(f"inputs: unknown channels {unknown}")
    complete = idle_inputs()
    for channel, payload in inputs.items():
        complete[channel] = _merge_known(
            INPUT_SCHEMAS[channel], payload, path=channel
        )
    return complete


def merge_inputs(*parts: Mapping[str, Any]) -> dict[str, Any]:
    """Shallow-merge channel dictionaries (later parts win per channel)."""
    merged: dict[str, Any] = {}
    for part in parts:
        merged.update(part)
    return merged


def ready_inputs(*, txreq: int = 0, txdat: int = 0) -> dict[str, Any]:
    """Return the two level-driven ready inputs."""
    return {"txreq_ready": {"ready": txreq}, "txdat_ready": {"ready": txdat}}


def resp_info_entry(
    *,
    valid: int,
    opcode: int = 0,
    reqID: int = 0,
    w_snpRsp: int = 0,
    w_compdata: int = 0,
) -> dict[str, int]:
    """Build one complete ``respInfo`` entry."""
    return {
        "valid": valid,
        "opcode": opcode,
        "reqID": reqID,
        "w_snpRsp": w_snpRsp,
        "w_compdata": w_compdata,
    }


def resp_info_input(index: int, entry: Mapping[str, int]) -> dict[str, Any]:
    """Return a partial ``respInfo`` channel payload for one entry index."""
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < 16:
        raise ValueError(f"respInfo index out of range: {index!r}")
    return {"resp_info": {f"m{index}": dict(entry)}}


def _task_fields(
    allowed: Sequence[str], overrides: Mapping[str, int], *, path: str
) -> dict[str, int]:
    unknown = sorted(set(overrides) - set(allowed))
    if unknown:
        raise ValueError(f"{path}: unknown fields {unknown}")
    out: dict[str, int] = {}
    for name in allowed:
        value = overrides.get(name, 0)
        width = TASK_WIDTHS[name]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{path}.{name}: expected int, got {type(value).__name__}")
        if not 0 <= value < (1 << width):
            raise ValueError(
                f"{path}.{name}: {value:#x} out of range for width {width}"
            )
        out[name] = value
    return out


def make_task(**overrides: int) -> dict[str, int]:
    """Build a complete S6 task field mapping (unspecified fields are 0)."""
    return _task_fields(S6_TASK_FIELDS, overrides, path="task")


def make_s4_task(**overrides: int) -> dict[str, int]:
    """Build a complete S4 task field mapping (unspecified fields are 0)."""
    return _task_fields(S4_TASK_FIELDS, overrides, path="task.s4")


def alloc_s6_input(
    task: Mapping[str, int],
    *,
    data_0: int = 0,
    data_1: int = 0,
    valid: int = 1,
) -> dict[str, Any]:
    """Build a complete ``alloc_s6`` channel mapping."""
    fields = _task_fields(S6_TASK_FIELDS, task, path="alloc_s6.task")
    payload = {
        "valid": valid,
        "task": fields,
        "data": {"data_0": data_0, "data_1": data_1},
    }
    return {
        "alloc_s6": _merge_known(
            INPUT_SCHEMAS["alloc_s6"], payload, path="alloc_s6"
        )
    }


def alloc_s4_input(
    task: Mapping[str, int],
    *,
    s_issueDat: int = 0,
    w_datRsp: int = 0,
    w_dbid: int = 0,
    w_comp: int = 0,
    valid: int = 1,
) -> dict[str, Any]:
    """Build a complete ``alloc_s4`` channel mapping."""
    fields = _task_fields(S4_TASK_FIELDS, task, path="alloc_s4.task")
    payload = {
        "valid": valid,
        "state": {
            "s_issueDat": s_issueDat,
            "w_datRsp": w_datRsp,
            "w_dbid": w_dbid,
            "w_comp": w_comp,
        },
        "task": fields,
    }
    return {
        "alloc_s4": _merge_known(
            INPUT_SCHEMAS["alloc_s4"], payload, path="alloc_s4"
        )
    }


def urgent_read_input(
    *,
    set: int,
    bank: int = 0,
    tag: int,
    tgtID: int = 0,
    srcID: int = 0,
    txnID: int = 0,
    pCrdType: int = 0,
    valid: int = 1,
) -> dict[str, Any]:
    """Build a complete ``urgent_read_req`` channel mapping."""
    payload = {
        "valid": valid,
        "set": set,
        "bank": bank,
        "tag": tag,
        "tgtID": tgtID,
        "srcID": srcID,
        "txnID": txnID,
        "pCrdType": pCrdType,
    }
    return {
        "urgent_read_req": _merge_known(
            INPUT_SCHEMAS["urgent_read_req"], payload, path="urgent_read_req"
        )
    }


def sn_rxrsp_input(
    *, txnID: int, dbID: int = 0, opcode: int = 0, valid: int = 1
) -> dict[str, Any]:
    """Build a complete ``sn_rxrsp`` channel mapping."""
    payload = {
        "valid": valid,
        "txnID": txnID,
        "dbID": dbID,
        "opcode": opcode,
    }
    return {
        "sn_rxrsp": _merge_known(
            INPUT_SCHEMAS["sn_rxrsp"], payload, path="sn_rxrsp"
        )
    }


def rn_rxdat_input(
    *,
    txnID: int,
    resp: int = 0,
    dataID: int = 0,
    data: int = 0,
    valid: int = 1,
) -> dict[str, Any]:
    """Build a complete ``rn_rxdat`` channel mapping."""
    payload = {
        "valid": valid,
        "txnID": txnID,
        "resp": resp,
        "dataID": dataID,
        "data": data,
    }
    return {
        "rn_rxdat": _merge_known(
            INPUT_SCHEMAS["rn_rxdat"], payload, path="rn_rxdat"
        )
    }


def rn_rxrsp_input(*, txnID: int, valid: int = 1) -> dict[str, Any]:
    """Build a complete ``rn_rxrsp`` channel mapping."""
    return {
        "rn_rxrsp": _merge_known(
            INPUT_SCHEMAS["rn_rxrsp"],
            {"valid": valid, "txnID": txnID},
            path="rn_rxrsp",
        )
    }


# ---------------------------------------------------------------------------
# State ledgers
# ---------------------------------------------------------------------------


@dataclass
class ModelSlot:
    """One buffer slot ledger (valid + task + state + data)."""

    valid: int = 0
    task: dict[str, int] = field(
        default_factory=lambda: {name: 0 for name in S6_TASK_FIELDS}
    )
    s_issue_req: int = 0
    s_issue_dat: int = 0
    w_dat_rsp: int = 0
    w_dbid: int = 0
    w_comp: int = 0
    data_0: int = 0
    data_1: int = 0
    beat_valids: int = 0

    def copy(self) -> "ModelSlot":
        return ModelSlot(
            valid=self.valid,
            task=dict(self.task),
            s_issue_req=self.s_issue_req,
            s_issue_dat=self.s_issue_dat,
            w_dat_rsp=self.w_dat_rsp,
            w_dbid=self.w_dbid,
            w_comp=self.w_comp,
            data_0=self.data_0,
            data_1=self.data_1,
            beat_valids=self.beat_valids,
        )

    def view(self) -> dict[str, int]:
        """Return a flat debug view of every register in this slot."""
        return {
            "valid": self.valid,
            **{name: self.task[name] for name in S6_TASK_FIELDS},
            "s_issue_req": self.s_issue_req,
            "s_issue_dat": self.s_issue_dat,
            "w_dat_rsp": self.w_dat_rsp,
            "w_dbid": self.w_dbid,
            "w_comp": self.w_comp,
            "data_0": self.data_0,
            "data_1": self.data_1,
            "beat_valids": self.beat_valids,
        }


@dataclass
class BypassRegister:
    """Registered bypass channel values (fakeRsp_0/1 + valid_REG)."""

    valid: int = 0
    txn_id: int = 0
    opcode: int = 0
    data_0: int = 0
    data_1: int = 0
    data_id: int = 0

    def copy(self) -> "BypassRegister":
        return BypassRegister(
            valid=self.valid,
            txn_id=self.txn_id,
            opcode=self.opcode,
            data_0=self.data_0,
            data_1=self.data_1,
            data_id=self.data_id,
        )


class RoundRobinArbiter:
    """Independent round-robin selection over 16 slot indices.

    The observable contract is stated as: after a selection at slot ``c`` the
    arbiter prefers the lowest still-pending candidate strictly above ``c``;
    if that candidate is no longer valid (or none exists), it falls back to
    the lowest valid index.  ``advance`` captures the candidate set and chosen
    slot when the arbiter is allowed to move.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._pending: set[int] = set()
        self._last: int | None = None

    @property
    def pending(self) -> tuple[int, ...]:
        return tuple(sorted(self._pending))

    @property
    def last_chosen(self) -> int | None:
        return self._last

    def select(self, valids: Sequence[int]) -> int | None:
        candidates = [index for index, valid in enumerate(valids) if valid]
        if not candidates:
            return None
        if self._last is not None:
            preferred = [index for index in self._pending if index > self._last]
            if preferred:
                candidate = min(preferred)
                if valids[candidate]:
                    return candidate
        return min(candidates)

    def advance(self, valids: Sequence[int], chosen: int | None) -> None:
        if chosen is None:
            return
        self._pending = {
            index for index, valid in enumerate(valids) if valid and index != chosen
        }
        self._last = chosen

    def view(self) -> dict[str, Any]:
        return {"pending": list(self.pending), "last_chosen": self._last}


# ---------------------------------------------------------------------------
# Reference model
# ---------------------------------------------------------------------------


class MemUnitModel:
    """Cycle-level independent behavioral model of ``mem_unit``.

    Call :meth:`reset` to establish the post-reset state and :meth:`step` once
    per rising edge with the inputs sampled at that edge.  ``step`` returns the
    expected post-edge output snapshot (state after the edge with the same
    input levels still applied), matching the environment's per-edge snapshot
    convention.  :meth:`outputs` is side-effect free and can be used for
    pre-edge/drive-window comparisons.
    """

    def __init__(self) -> None:
        self.slots: list[ModelSlot] = []
        self.txreq_arb = RoundRobinArbiter()
        self.txdat_arb = RoundRobinArbiter()
        self.bypass = BypassRegister()
        self.cycle = 0
        self.reset()

    # -- state lifecycle -------------------------------------------------
    def reset(self) -> None:
        """Clear all slots, bypass registers and both arbiter states."""
        self.slots = [ModelSlot() for _ in range(SLOT_COUNT)]
        self.bypass = BypassRegister()
        self.txreq_arb.reset()
        self.txdat_arb.reset()
        self.cycle = 0

    def slot_views(self) -> list[dict[str, int]]:
        return [slot.view() for slot in self.slots]

    def state_view(self) -> dict[str, Any]:
        return {
            "cycle": self.cycle,
            "slots": self.slot_views(),
            "txreq_arb": self.txreq_arb.view(),
            "txdat_arb": self.txdat_arb.view(),
            "bypass": {
                "valid": self.bypass.valid,
                "txn_id": self.bypass.txn_id,
                "opcode": self.bypass.opcode,
                "data_0": self.bypass.data_0,
                "data_1": self.bypass.data_1,
                "data_id": self.bypass.data_id,
            },
        }

    # -- combinational evaluation ---------------------------------------
    def _evaluate(self, inp: Mapping[str, Any]) -> dict[str, Any]:
        """Evaluate combinational outputs and every decision for this cycle."""
        slots = self.slots
        ur = inp["urgent_read_req"]
        s4 = inp["alloc_s4"]
        s6 = inp["alloc_s6"]
        s4_task = s4["task"]
        s6_task = s6["task"]

        # Bypass conflict rules (FC-BYPASS-UR / FC-BYPASS-S4).
        ur_conflict_slots: list[int] = []
        if ur["valid"]:
            ur_key = (ur["tag"], ur["set"])
            ur_conflict_slots = [
                index
                for index, slot in enumerate(slots)
                if slot.valid
                and slot.task["chiOpcode"] == OPCODE_0X1D
                and (slot.task["tag"], slot.task["set"]) == ur_key
            ]
        s6_ur_conflict = bool(
            ur["valid"]
            and s6["valid"]
            and s6_task["chiOpcode"] == OPCODE_0X1D
            and (s6_task["tag"], s6_task["set"]) == (ur["tag"], ur["set"])
        )
        bypass_ur = bool(ur["valid"] and (ur_conflict_slots or s6_ur_conflict))

        s4_conflict_slots: list[int] = []
        s4_is_0x04 = bool(s4["valid"] and s4_task["chiOpcode"] == OPCODE_0X04)
        if s4_is_0x04:
            s4_key = (s4_task["tag"], s4_task["set"])
            s4_conflict_slots = [
                index
                for index, slot in enumerate(slots)
                if slot.valid
                and slot.task["chiOpcode"] == OPCODE_0X1D
                and (slot.task["tag"], slot.task["set"]) == s4_key
            ]
        s4_s6_conflict = bool(
            s4_is_0x04
            and s6["valid"]
            and s6_task["chiOpcode"] == OPCODE_0X1D
            and (s6_task["tag"], s6_task["set"])
            == (s4_task["tag"], s4_task["set"])
        )
        bypass_s4 = bool(s4_is_0x04 and (s4_conflict_slots or s4_s6_conflict))
        bypass_any = bypass_ur or bypass_s4

        if bypass_s4:
            conflict_index = s4_conflict_slots[0] if s4_conflict_slots else SLOT_COUNT
            bypass_txn_id = s4_task["txnID"]
        else:
            conflict_index = ur_conflict_slots[0] if ur_conflict_slots else SLOT_COUNT
            bypass_txn_id = ur["txnID"]
        if conflict_index < SLOT_COUNT:
            bypass_data_0 = slots[conflict_index].data_0
            bypass_data_1 = slots[conflict_index].data_1
        else:
            bypass_data_0 = s6["data"]["data_0"]
            bypass_data_1 = s6["data"]["data_1"]

        # txreq arbitration (FC-TXREQ-ARB).
        txreq_valids = [
            int(slot.valid and slot.w_dat_rsp and not slot.s_issue_req)
            for slot in slots
        ]
        txreq_has_valid = any(txreq_valids)
        txreq_chosen = self.txreq_arb.select(txreq_valids)
        if txreq_chosen is None:
            arb_bits = {name: 0 for name in TXREQ_FIELDS}
            arb_opcode = 0
            arb_reqid = 0
        else:
            chosen_slot = slots[txreq_chosen]
            arb_bits = {name: int(chosen_slot.task[name]) for name in TXREQ_FIELDS}
            arb_opcode = chosen_slot.task["chiOpcode"]
            arb_reqid = chosen_slot.task["reqID"]

        # respInfo combinationally blocks only a selected 0x1D request
        # (FC-TXREQ-BLOCK).
        blocked = False
        if txreq_has_valid and arb_opcode == OPCODE_0X1D:
            for index in range(SLOT_COUNT):
                entry = inp["resp_info"][f"m{index}"]
                if (
                    entry["valid"]
                    and not entry["w_compdata"]
                    and entry["w_snpRsp"]
                    and entry["opcode"] in BLOCK_OPCODES
                    and entry["reqID"] == arb_reqid
                ):
                    blocked = True
                    break

        urgent_direct = bool(ur["valid"] and not bypass_ur)
        if urgent_direct:
            txreq = {
                "valid": 1,
                "set": ur["set"],
                "bank": ur["bank"],
                "tag": ur["tag"],
                "size": S4_FIXED_SIZE,
                "tgtID": ur["tgtID"],
                "srcID": ur["srcID"],
                "txnID": ur["txnID"],
                "chiOpcode": OPCODE_0X04,
                "pCrdType": ur["pCrdType"],
                "expCompAck": 0,
                "allowRetry": 1,
                "order": 0,
                "memAttr_allocate": 0,
                "memAttr_cacheable": 0,
                "memAttr_device": 0,
                "memAttr_ewa": 0,
                "snpAttr": 0,
            }
        else:
            txreq = {
                "valid": int(txreq_has_valid and not blocked),
                **arb_bits,
            }

        urgent_read_ready = int(
            (inp["txreq_ready"]["ready"] and not bypass_ur)
            or (bypass_ur and not bypass_s4)
        )
        # True txreq handshake: urgentRead direct pass-through has no buffer
        # side effect, while a bypassed urgentRead still allows the arbiter to
        # hand its selected buffered request.
        true_handshake = bool(
            inp["txreq_ready"]["ready"]
            and txreq_has_valid
            and not blocked
            and ((not ur["valid"]) or bypass_ur)
        )

        # txdat arbitration (FC-TXDAT-ARB).
        txdat_valids = [
            int(
                slot.valid
                and slot.w_dat_rsp
                and slot.task["chiOpcode"] == OPCODE_0X1D
                and slot.s_issue_req
                and slot.w_dbid
                and not slot.s_issue_dat
            )
            for slot in slots
        ]
        txdat_has_valid = any(txdat_valids)
        txdat_chosen = self.txdat_arb.select(txdat_valids)
        if txdat_chosen is None:
            txdat = {
                "valid": 0,
                **{name: 0 for name in TXDAT_TASK_FIELDS},
                "data_0": 0,
                "data_1": 0,
            }
        else:
            chosen_slot = slots[txdat_chosen]
            txdat = {
                "valid": 1,
                **{
                    name: int(chosen_slot.task[name])
                    for name in TXDAT_TASK_FIELDS
                },
                "data_0": chosen_slot.data_0,
                "data_1": chosen_slot.data_1,
            }

        # memInfo view (FC-MEMINFO): fields are retained on invalid slots.
        mem_info = [
            {
                "valid": int(slot.valid),
                "set": slot.task["set"],
                "tag": slot.task["tag"],
                "opcode": slot.task["chiOpcode"],
                "reqID": slot.task["reqID"],
                "w_datRsp": int(slot.w_dat_rsp),
            }
            for slot in slots
        ]

        # Registered bypass outputs (valid pulse lasts one cycle when the
        # conflict is not re-presented).
        bypass_data_0_out = {
            "valid": int(self.bypass.valid),
            "txnID": self.bypass.txn_id,
            "opcode": self.bypass.opcode,
            "data": self.bypass.data_0,
        }
        bypass_data_1_out = {
            "valid": int(self.bypass.valid),
            "txnID": self.bypass.txn_id,
            "opcode": self.bypass.opcode,
            "dataID": self.bypass.data_id,
            "data": self.bypass.data_1,
        }

        # Response match predicates are evaluated against pre-edge state.
        rn = inp["rn_rxdat"]
        rn_rxdat_matches = [
            index
            for index, slot in enumerate(slots)
            if slot.valid
            and not slot.w_dat_rsp
            and slot.task["chiOpcode"] == OPCODE_0X1D
            and slot.task["reqID"] == rn["txnID"]
        ]
        rn_rxdat_hit = bool(rn["valid"] and rn_rxdat_matches)
        rn_rxdat_idx = rn_rxdat_matches[0] if rn_rxdat_matches else None

        rnr = inp["rn_rxrsp"]
        rn_rxrsp_matches = [
            index
            for index, slot in enumerate(slots)
            if slot.valid
            and not slot.w_dat_rsp
            and slot.task["chiOpcode"] == OPCODE_0X1D
            and slot.task["reqID"] == rnr["txnID"]
        ]
        rn_rxrsp_hit = bool(rnr["valid"] and rn_rxrsp_matches)
        rn_rxrsp_idx = rn_rxrsp_matches[0] if rn_rxrsp_matches else None

        sn = inp["sn_rxrsp"]
        sn_matches = [
            index
            for index, slot in enumerate(slots)
            if slot.valid
            and slot.s_issue_req
            and slot.task["reqID"] == sn["txnID"]
        ]
        sn_hit = bool(sn["valid"] and sn_matches)
        sn_idx = sn_matches[0] if sn_matches else None

        outputs = {
            "mem_info": mem_info,
            "txreq": txreq,
            "txdat": txdat,
            "bypass_data_0": bypass_data_0_out,
            "bypass_data_1": bypass_data_1_out,
            "urgent_read_ready": urgent_read_ready,
        }
        return {
            "outputs": outputs,
            "bypass_ur": bypass_ur,
            "bypass_s4": bypass_s4,
            "bypass_any": bypass_any,
            "bypass_txn_id": bypass_txn_id,
            "bypass_data_0": bypass_data_0,
            "bypass_data_1": bypass_data_1,
            "txreq_valids": txreq_valids,
            "txreq_has_valid": txreq_has_valid,
            "txreq_chosen": txreq_chosen,
            "txreq_blocked": blocked,
            "urgent_direct": urgent_direct,
            "true_handshake": true_handshake,
            "txdat_valids": txdat_valids,
            "txdat_has_valid": txdat_has_valid,
            "txdat_chosen": txdat_chosen,
            "rn_rxdat_hit": rn_rxdat_hit,
            "rn_rxdat_idx": rn_rxdat_idx,
            "rn_rxrsp_hit": rn_rxrsp_hit,
            "rn_rxrsp_idx": rn_rxrsp_idx,
            "sn_hit": sn_hit,
            "sn_idx": sn_idx,
        }

    def outputs(
        self, inputs: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Return the expected output snapshot for current state + inputs."""
        return self._evaluate(complete_inputs(inputs))["outputs"]

    # -- state transitions ----------------------------------------------
    @staticmethod
    def _write_s6(slot: ModelSlot, payload: Mapping[str, Any]) -> None:
        slot.task = {
            name: int(payload["task"][name]) for name in S6_TASK_FIELDS
        }
        slot.valid = 1
        slot.s_issue_req = 0
        slot.s_issue_dat = 0
        slot.w_dat_rsp = 1
        slot.w_dbid = 0
        slot.w_comp = 0
        slot.data_0 = int(payload["data"]["data_0"])
        slot.data_1 = int(payload["data"]["data_1"])
        slot.beat_valids = 0b11

    @staticmethod
    def _write_s4(slot: ModelSlot, payload: Mapping[str, Any]) -> None:
        task = {name: 0 for name in S6_TASK_FIELDS}
        for name in S4_TASK_FIELDS:
            task[name] = int(payload["task"][name])
        task["size"] = S4_FIXED_SIZE
        task["order"] = 0
        task["expCompAck"] = 0
        task["allowRetry"] = 1
        task["memAttr_allocate"] = 0
        task["memAttr_cacheable"] = 0
        task["memAttr_device"] = 0
        task["memAttr_ewa"] = 0
        task["snpAttr"] = 0
        slot.task = task
        slot.valid = 1
        slot.s_issue_req = 0
        slot.s_issue_dat = int(payload["state"]["s_issueDat"])
        slot.w_dat_rsp = int(payload["state"]["w_datRsp"])
        slot.w_dbid = int(payload["state"]["w_dbid"])
        slot.w_comp = int(payload["state"]["w_comp"])
        slot.beat_valids = 0
        # s4 does not clear or load data_0/data_1 (FC-ALLOC-S4).

    def step(
        self,
        inputs: Mapping[str, Any] | None = None,
        *,
        reset: bool = False,
    ) -> dict[str, Any]:
        """Advance one rising edge and return the post-edge output snapshot."""
        inp = complete_inputs(inputs)
        if reset:
            self.reset()
            self.cycle += 1
            return self.outputs(inp)

        comb = self._evaluate(inp)
        old_slots = [slot.copy() for slot in self.slots]

        # Allocation decisions read the pre-edge valid vector (FC-ALLOC-*).
        empty = [index for index, slot in enumerate(old_slots) if not slot.valid]
        s6_alloc = bool(inp["alloc_s6"]["valid"] and empty)
        s6_index = empty[0] if s6_alloc else None
        free_for_s4 = [
            index for index in empty if not (inp["alloc_s6"]["valid"] and index == s6_index)
        ]
        s4_alloc = bool(
            inp["alloc_s4"]["valid"]
            and free_for_s4
            and not comb["bypass_s4"]
        )
        s4_index = free_for_s4[0] if s4_alloc else None

        next_slots = [slot.copy() for slot in old_slots]
        if s6_alloc and s6_index is not None:
            self._write_s6(next_slots[s6_index], inp["alloc_s6"])
        if s4_alloc and s4_index is not None:
            self._write_s4(next_slots[s4_index], inp["alloc_s4"])

        # snRxrsp field updates (FC-RESP-SN / FC-STATE-WDBID/WCOMP).
        sn = inp["sn_rxrsp"]
        if comb["sn_hit"] and comb["sn_idx"] is not None:
            slot = next_slots[comb["sn_idx"]]
            opcode = sn["opcode"]
            if opcode == OPCODE_0X05:
                slot.w_dbid = 1
                slot.w_comp = 1
                slot.task["txnID"] = sn["dbID"]
            elif opcode == OPCODE_0X06:
                slot.w_dbid = 1
                slot.task["txnID"] = sn["dbID"]
            elif opcode == OPCODE_0X04:
                slot.w_comp = 1

        # rnRxdat data beats / error release (FC-RESP-RNXDAT).
        rn = inp["rn_rxdat"]
        if comb["rn_rxdat_hit"] and comb["rn_rxdat_idx"] is not None:
            slot = next_slots[comb["rn_rxdat_idx"]]
            if (rn["resp"] >> 2) & 1:
                beat = (rn["dataID"] >> 1) & 1
                slot.beat_valids |= 1 << beat
                if beat == 0:
                    slot.data_0 = rn["data"]
                else:
                    slot.data_1 = rn["data"]
                slot.w_dat_rsp = 1 if slot.beat_valids == 0b11 else 0
            # resp[2]==0 only releases the matched slot (handled below).

        # txreq / txdat handshake side effects.
        if comb["true_handshake"] and comb["txreq_chosen"] is not None:
            chosen_index = comb["txreq_chosen"]
            if old_slots[chosen_index].task["chiOpcode"] == OPCODE_0X1D:
                next_slots[chosen_index].s_issue_req = 1
        txdat_handshake = bool(
            inp["txdat_ready"]["ready"]
            and comb["txdat_has_valid"]
            and comb["txdat_chosen"] is not None
        )
        if txdat_handshake and comb["txdat_chosen"] is not None:
            next_slots[comb["txdat_chosen"]].s_issue_dat = 1

        # Release decisions use pre-edge register values.
        for index, old in enumerate(old_slots):
            if not old.valid:
                continue
            completion_release = bool(
                old.task["chiOpcode"] == OPCODE_0X1D
                and old.s_issue_req
                and old.s_issue_dat
                and old.w_dbid
                and old.w_comp
                and old.w_dat_rsp
            )
            non_1d_handshake_release = bool(
                comb["true_handshake"]
                and comb["txreq_chosen"] == index
                and old.task["chiOpcode"] != OPCODE_0X1D
            )
            rn_rxrsp_release = bool(
                comb["rn_rxrsp_hit"] and comb["rn_rxrsp_idx"] == index
            )
            rn_rxdat_error_release = bool(
                comb["rn_rxdat_hit"]
                and comb["rn_rxdat_idx"] == index
                and not ((rn["resp"] >> 2) & 1)
            )
            if (
                completion_release
                or non_1d_handshake_release
                or rn_rxrsp_release
                or rn_rxdat_error_release
            ):
                next_slots[index].valid = 0

        # Register bypass outputs; only the valid bit clears without a new
        # conflict, matching fakeRsp register retention (FC-BYPASS-*).
        if comb["bypass_any"]:
            self.bypass.valid = 1
            self.bypass.txn_id = comb["bypass_txn_id"]
            self.bypass.opcode = BYPASS_OPCODE
            self.bypass.data_0 = comb["bypass_data_0"]
            self.bypass.data_1 = comb["bypass_data_1"]
            self.bypass.data_id = BYPASS_CHANNEL_1_DATA_ID
        else:
            self.bypass.valid = 0

        # Arbiters consume the pre-edge candidate vectors and selections.
        if comb["txreq_has_valid"]:
            self.txreq_arb.advance(comb["txreq_valids"], comb["txreq_chosen"])
        if inp["txdat_ready"]["ready"] and comb["txdat_has_valid"]:
            self.txdat_arb.advance(comb["txdat_valids"], comb["txdat_chosen"])

        self.slots = next_slots
        self.cycle += 1
        # Post-edge combinational outputs use the new registers while the
        # sampled edge inputs are still applied.
        return self.outputs(inp)


class ModelScope:
    """Own one isolated :class:`MemUnitModel` for the lifetime of a case.

    Entering the scope creates a brand-new model, so slots, bypass registers,
    arbiter history and the cycle counter never leak between cases.  Exiting
    the scope (normal return or body exception) calls :meth:`MemUnitModel.reset`
    so no dirty state survives the case.
    """

    def __init__(self) -> None:
        self.model = MemUnitModel()
        self.closed = False

    def __enter__(self) -> MemUnitModel:
        return self.model

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        try:
            self.model.reset()
        finally:
            self.closed = True


# ---------------------------------------------------------------------------
# Snapshot comparison and checker helpers
# ---------------------------------------------------------------------------


def snapshot_output_dict(snapshot: Any) -> dict[str, Any]:
    """Convert an ``env.OutputSnapshot`` into the model's output shape."""
    return {
        "mem_info": snapshot.mem_info_dicts(),
        "txreq": dict(snapshot.txreq),
        "txdat": dict(snapshot.txdat),
        "bypass_data_0": dict(snapshot.bypass_data_0),
        "bypass_data_1": dict(snapshot.bypass_data_1),
        "urgent_read_ready": int(snapshot.urgent_read_ready),
    }


def _diff(expected: Any, actual: Any, path: str = "") -> list[str]:
    diffs: list[str] = []
    if isinstance(expected, Mapping):
        if not isinstance(actual, Mapping):
            return [
                f"{path or '<root>'}: expected mapping, got "
                f"{type(actual).__name__}"
            ]
        for key, exp_value in expected.items():
            child = f"{path}.{key}" if path else str(key)
            if key not in actual:
                diffs.append(f"{child}: missing in actual")
            else:
                diffs.extend(_diff(exp_value, actual[key], child))
        for key in actual:
            if key not in expected:
                child = f"{path}.{key}" if path else str(key)
                diffs.append(f"{child}: unexpected in actual")
        return diffs
    if isinstance(expected, (list, tuple)):
        if not isinstance(actual, (list, tuple)):
            return [
                f"{path or '<root>'}: expected sequence, got "
                f"{type(actual).__name__}"
            ]
        if len(expected) != len(actual):
            diffs.append(
                f"{path or '<root>'}: expected {len(expected)} items, "
                f"actual {len(actual)}"
            )
        for index in range(min(len(expected), len(actual))):
            child = f"{path}[{index}]" if path else f"[{index}]"
            diffs.extend(_diff(expected[index], actual[index], child))
        return diffs
    if expected != actual:
        diffs.append(f"{path or '<root>'}: expected {expected!r}, actual {actual!r}")
    return diffs


def compare_outputs(
    expected: Mapping[str, Any],
    actual: Any,
    *,
    channels: Sequence[str] | None = None,
    actual_is_snapshot: bool = False,
) -> list[str]:
    """Return field-level differences between expected model and actual data.

    ``actual`` may be a raw output mapping (same shape as :meth:`outputs`) or,
    with ``actual_is_snapshot=True``, an ``env.OutputSnapshot``.
    """
    actual_map = snapshot_output_dict(actual) if actual_is_snapshot else actual
    selected = tuple(channels) if channels is not None else MODEL_OUTPUT_CHANNELS
    exp_sel = {name: expected[name] for name in selected}
    act_sel = {name: actual_map[name] for name in selected}
    return _diff(exp_sel, act_sel)


class ModelChecker:
    """Compare DUT snapshots against :class:`MemUnitModel`.

    ``check`` is a strict comparison callable (the root ``ut_check`` fixture
    binds Toffee ``Scoreboard(cell).check(expected=..., actual=...)``).  The
    expected value is always generated from the model first; the actual
    snapshot is consumed only by the comparison callback.  When ``check`` is
    omitted, a plain ``AssertionError`` with the field-level diff is raised.
    """

    def __init__(
        self,
        check: Callable[..., Any] | None = None,
        *,
        model: MemUnitModel | None = None,
    ) -> None:
        self.check = check
        self.model = model if model is not None else MemUnitModel()

    def reset(self) -> None:
        self.model.reset()

    def outputs_now(self, inputs: Mapping[str, Any] | None = None) -> dict[str, Any]:
        return self.model.outputs(inputs)

    def step(self, inputs: Mapping[str, Any] | None = None) -> dict[str, Any]:
        return self.model.step(inputs)

    def check_snapshot(
        self,
        snapshot: Any,
        matrix_id: str,
        *,
        advance: bool = True,
        inputs: Mapping[str, Any] | None = None,
        channels: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Advance (or not) the model by one snapshot and compare outputs.

        ``advance=True`` expects ``snapshot`` to be the post-edge observation
        for ``snapshot.inputs`` and calls :meth:`MemUnitModel.step` first.
        ``advance=False`` compares the current model state against a
        drive-window observation without changing model state.
        """
        source_inputs = snapshot.inputs if inputs is None else inputs
        expected = (
            self.model.step(source_inputs)
            if advance
            else self.model.outputs(source_inputs)
        )
        actual = snapshot_output_dict(snapshot)
        selected = tuple(channels) if channels is not None else MODEL_OUTPUT_CHANNELS
        expected_sel = {name: expected[name] for name in selected}
        actual_sel = {name: actual[name] for name in selected}
        if self.check is not None:
            self.check(matrix_id, expected=expected_sel, actual=actual_sel)
        else:
            diffs = _diff(expected_sel, actual_sel)
            if diffs:
                raise AssertionError(
                    f"{matrix_id}: reference model mismatch: " + "; ".join(diffs)
                )
        return expected
