"""Independent reference model for llc/refill_unit (top: RefillUnit).

Oracle basis and limits
-----------------------
This module is an executable transcription of the behavioural rules in
``ut_project/docs/spec/design/refill_unit.md``.  That specification was
inferred from the staged ``public-9b0eeb0a5`` DefaultConfig RTL (commit
``9b0eeb0a578200b0cff50e0f03f10d459adef1ab``); every rule is ``inferred`` and
no independent CHI/openLLC protocol contract was supplied for this task.  The
model never reads DUT outputs and never imports DUT code.  It is therefore an
independent implementation of the recorded rules, not an independent
confirmation that the rules are the hardware contract.

Applicable configuration
------------------------
The RTL has no module parameters: a fixed 16-entry buffer array (indices 0..15).
One :meth:`RefillUnitReferenceModel.step` call represents one rising ``clock``
edge.  ``reset`` is high-active asynchronous and clears every register and
output immediately, without waiting for an edge.

Identity, units and granularity
-------------------------------
* Buffer identity is the physical index 0..15.  ``io_task_bits_bufID`` is the
  stored buffer index, never the alloc ``bufID`` input.
* Transaction identity is the 12-bit ``reqID`` captured at allocation, matched
  against the 12-bit response ``txnID``.  In-flight reqIDs are assumed unique
  by the upstream producer; the model still applies the documented broadcast to
  every matching valid buffer so a discriminator can observe duplicates.
* Data granularity is two 256-bit beats.  ``dataID[1]`` selects beat 0/1 and
  ``dataID[0]`` is ignored; bypass channel 0/1 maps directly to beat 0/1.
* ``chiOpcode == 0x22`` identifies a stash refill; every other opcode is
  non-stash.  ``opcode == 1`` on ``io_resp``/``io_respData``/``io_snRespData``
  marks the snoop-update path.
* ``state_w_datRsp`` means both beats were captured, ``state_s_refill`` means a
  task was handshaken and must not re-issue, and ``state_w_snpRsp`` is
  ``~snpVec_0`` after a snoop update and gates ``replSnp`` issue eligibility.

Not modelled as dynamic comparisons
-----------------------------------
Internal state with no direct port (``w_datRsp``, ``w_snpRsp``, ``beatValids``,
``isWrite``, ``s_refill``, arbiter masks) is tracked so outputs and later
eligibility can be computed, but tests must not claim to observe it directly.
``task_resp`` written on a released or read buffer has no observing port; the
model tracks it only for later computation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


TASK_FIELDS: tuple[str, ...] = (
    "set",
    "bank",
    "tag",
    "off",
    "size",
    "refillTask",
    "bufID",
    "reqID",
    "replSnp",
    "snpVec_0",
    "tgtID",
    "srcID",
    "txnID",
    "dbID",
    "fwdNID",
    "fwdTxnID",
    "chiOpcode",
    "resp",
    "fwdState",
    "pCrdType",
    "retToSrc",
    "doNotGoToSD",
    "expCompAck",
    "allowRetry",
    "order",
    "memAttr_allocate",
    "memAttr_cacheable",
    "memAttr_device",
    "memAttr_ewa",
    "snpAttr",
)

# io_alloc_bits_task_* has every task field except refillTask.
ALLOC_TASK_FIELDS: tuple[str, ...] = tuple(
    name for name in TASK_FIELDS if name != "refillTask"
)

NUM_BUFFERS = 16
STASH_REFILL_OPCODE = 0x22
SNOOP_OPCODE = 0x1
ALL_MASK = (1 << NUM_BUFFERS) - 1


@dataclass(frozen=True)
class RefillInfo:
    """One ``io_refillInfo_<idx>`` mirror."""

    valid: int
    set: int
    tag: int
    reqID: int


@dataclass(frozen=True)
class ExpectedOutputs:
    """Expected observable outputs after one rising edge (or after reset)."""

    task_valid: int
    task: dict[str, int]
    data0: int
    data1: int
    refill: tuple[RefillInfo, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_valid": self.task_valid,
            "task": dict(self.task),
            "data0": self.data0,
            "data1": self.data1,
            "refill": [
                {
                    "valid": item.valid,
                    "set": item.set,
                    "tag": item.tag,
                    "reqID": item.reqID,
                }
                for item in self.refill
            ],
        }


@dataclass
class BufferState:
    """All registered state of one refill buffer (pre- or post-edge)."""

    task: dict[str, int] = field(
        default_factory=lambda: {name: 0 for name in TASK_FIELDS}
    )
    valid: int = 0
    state_s_refill: int = 0
    state_w_datRsp: int = 0
    state_w_snpRsp: int = 0
    data0: int = 0
    data1: int = 0
    beat0: int = 0
    beat1: int = 0
    isWrite: int = 0


def _lowest_set_index(mask: int) -> int | None:
    if mask == 0:
        return None
    return (mask & -mask).bit_length() - 1


def arbiter_choose(valid_mask: int, pending_mask: int, rr_grant_mask: int) -> int:
    """Return the one-hot FastArbiter selection for the given masks.

    Inferred rule (FC-ISSUE-ARB): take the lowest bit of
    ``rr_grant_mask & pending_mask`` when that bit is currently valid;
    otherwise fall back to the lowest currently valid bit.  Returns 0 when
    nothing is valid.
    """
    valid_mask &= ALL_MASK
    if valid_mask == 0:
        return 0
    rr_candidates = (rr_grant_mask & pending_mask) & ALL_MASK
    rr_choice = rr_candidates & -rr_candidates
    if rr_choice and (rr_choice & valid_mask):
        return rr_choice
    return valid_mask & -valid_mask


def arbiter_next_masks(valid_mask: int, chosen_oh: int) -> tuple[int, int]:
    """Return ``(pendingMask, rrGrantMask)`` after an edge with valid inputs.

    ``pendingMask`` keeps the other valid bits and ``rrGrantMask`` marks every
    index strictly above the chosen one.  Callers keep the old masks when
    ``valid_mask == 0``.
    """
    valid_mask &= ALL_MASK
    chosen_oh &= ALL_MASK
    if valid_mask == 0:
        raise ValueError("arbiter masks only update when at least one input is valid")
    chosen_index = _lowest_set_index(chosen_oh)
    if chosen_index is None:
        raise ValueError("chosen_oh must be one-hot and non-zero")
    pending = valid_mask & (~chosen_oh & ALL_MASK)
    rr_grant = (~((1 << (chosen_index + 1)) - 1)) & ALL_MASK
    return pending, rr_grant


def diff_outputs(expected: Any, actual: Any) -> list[tuple[str, Any, Any]]:
    """Compare two output mappings (or ``ExpectedOutputs``) field by field.

    Returns ``(path, expected_value, actual_value)`` for every mismatch.  This
    is a plain structural comparator; it never derives expected values from
    ``actual``.
    """
    if isinstance(expected, ExpectedOutputs):
        expected = expected.to_dict()
    if isinstance(actual, ExpectedOutputs):
        actual = actual.to_dict()
    if hasattr(actual, "to_dict") and not isinstance(actual, Mapping):
        actual = actual.to_dict()

    diffs: list[tuple[str, Any, Any]] = []
    for key in ("task_valid", "data0", "data1"):
        if expected.get(key) != actual.get(key):
            diffs.append((key, expected.get(key), actual.get(key)))

    expected_task = expected.get("task", {})
    actual_task = actual.get("task", {})
    for name in TASK_FIELDS:
        if expected_task.get(name) != actual_task.get(name):
            diffs.append(
                (f"task.{name}", expected_task.get(name), actual_task.get(name))
            )
    for name in sorted(set(expected_task) | set(actual_task)):
        if name not in TASK_FIELDS and expected_task.get(name) != actual_task.get(name):
            diffs.append(
                (f"task.{name}", expected_task.get(name), actual_task.get(name))
            )

    expected_refill = expected.get("refill", ())
    actual_refill = actual.get("refill", ())
    if len(expected_refill) != len(actual_refill):
        diffs.append(("refill.length", len(expected_refill), len(actual_refill)))
    for index in range(min(len(expected_refill), len(actual_refill))):
        exp_item = expected_refill[index]
        act_item = actual_refill[index]
        for name in ("valid", "set", "tag", "reqID"):
            exp_value = exp_item.get(name) if isinstance(exp_item, Mapping) else getattr(exp_item, name)
            act_value = act_item.get(name) if isinstance(act_item, Mapping) else getattr(act_item, name)
            if exp_value != act_value:
                diffs.append((f"refill[{index}].{name}", exp_value, act_value))
    return diffs


def _active(payload: Mapping[str, Any] | None) -> bool:
    return payload is not None and payload.get("valid", 1) == 1


class RefillUnitReferenceModel:
    """Executable oracle for the documented refill_unit rules.

    The default instance implements the design-spec rules.  Subclasses in
    ``model_variants.py`` override individual hooks to freeze representative
    wrong algorithms for discriminating model self-checks.
    """

    def __init__(self) -> None:
        self.buffers: list[BufferState] = [BufferState() for _ in range(NUM_BUFFERS)]
        self.rid_reg = 0
        self.pending_mask = 0
        self.rr_grant_mask = 0

    # -- state lifecycle ------------------------------------------------------

    def _clear_state(self) -> None:
        self.buffers = [BufferState() for _ in range(NUM_BUFFERS)]
        self.rid_reg = 0
        self.pending_mask = 0
        self.rr_grant_mask = 0

    def async_reset(self) -> None:
        """Apply the asynchronous high-active reset immediately."""
        self._clear_state()

    # -- pre-edge helpers -----------------------------------------------------

    def _lowest_invalid_index(self) -> int | None:
        for index, buf in enumerate(self.buffers):
            if not buf.valid:
                return index
        return None

    def eligible_mask(self) -> int:
        mask = 0
        for index, buf in enumerate(self.buffers):
            if self._is_eligible(buf):
                mask |= 1 << index
        return mask

    def _is_eligible(self, buf: BufferState) -> bool:
        return bool(
            buf.valid
            and buf.state_w_datRsp
            and not buf.state_s_refill
            and (not buf.task["replSnp"] or buf.state_w_snpRsp)
        )

    def _cancel_condition(self, buf: BufferState) -> bool:
        return bool(
            buf.valid
            and buf.task["chiOpcode"] != STASH_REFILL_OPCODE
            and not buf.state_w_datRsp
            and not buf.isWrite
            and buf.state_w_snpRsp
            and not buf.beat0
            and not buf.beat1
        )

    def _beat_index(self, data_id: int) -> int:
        return (data_id >> 1) & 1

    def _priority_source(self, rn: bool, sn: bool, byp: bool) -> str | None:
        if rn:
            return "rn"
        if sn:
            return "sn"
        if byp:
            return "bypass"
        return None

    def _releases_valid(self, source: str, is_write: int, resp_value: int) -> bool:
        return bool(source in ("rn", "sn") and is_write and resp_value == 0)

    def _snoop_opcode_ok(self, opcode: int) -> bool:
        return opcode == SNOOP_OPCODE

    def _allocated_buf_id(self, index: int, alloc: Mapping[str, int]) -> int:
        return index

    def _allocated_refill_task(self, previous: int) -> int:
        return 1

    def _alloc_clears_data(self) -> bool:
        return False

    def _read_clears_valid(self) -> bool:
        return True

    def _read_has_priority(self) -> bool:
        return True

    def _handshake_sets_s_refill(self, task_ready: int, pre_task_valid: int) -> bool:
        return bool(task_ready and pre_task_valid)

    def _arbiter_choose(
        self, valid_mask: int, pending_mask: int, rr_grant_mask: int
    ) -> int:
        return arbiter_choose(valid_mask, pending_mask, rr_grant_mask)

    def _arbiter_next_masks(
        self, valid_mask: int, chosen_oh: int
    ) -> tuple[int, int]:
        return arbiter_next_masks(valid_mask, chosen_oh)

    def _after_arbiter_update(self, chosen_oh: int) -> None:
        """Hook for variants that track the last grant outside the masks."""

    # -- observation ----------------------------------------------------------

    def observe(self) -> ExpectedOutputs:
        """Combinational outputs for the current registered state."""
        eligible = self.eligible_mask()
        chosen = self._arbiter_choose(
            eligible, self.pending_mask, self.rr_grant_mask
        )
        if chosen:
            chosen_index = _lowest_set_index(chosen)
            assert chosen_index is not None
            task = dict(self.buffers[chosen_index].task)
        else:
            task = {name: 0 for name in TASK_FIELDS}

        refill = tuple(
            RefillInfo(
                valid=buf.valid,
                set=buf.task["set"],
                tag=buf.task["tag"],
                reqID=buf.task["reqID"],
            )
            for buf in self.buffers
        )
        return ExpectedOutputs(
            task_valid=1 if eligible else 0,
            task=task,
            data0=self.buffers[self.rid_reg].data0,
            data1=self.buffers[self.rid_reg].data1,
            refill=refill,
        )

    # -- one clock edge -------------------------------------------------------

    def step(
        self,
        *,
        reset: int = 0,
        task_ready: int = 0,
        alloc: Mapping[str, int] | None = None,
        resp_data: Mapping[str, int] | None = None,
        resp: Mapping[str, int] | None = None,
        sn_resp_data: Mapping[str, int] | None = None,
        bypass: Mapping[str, Any] | None = None,
        read: Mapping[str, int] | int | None = None,
    ) -> ExpectedOutputs:
        """Apply one rising edge and return the post-edge expected outputs."""
        if reset:
            self.async_reset()
            return self.observe()

        if isinstance(read, int) and not isinstance(read, bool):
            read_payload: Mapping[str, int] | None = {"valid": 1, "id": read}
        else:
            read_payload = read

        pre_eligible = self.eligible_mask()
        pre_task_valid = 1 if pre_eligible else 0
        pre_chosen_oh = self._arbiter_choose(
            pre_eligible, self.pending_mask, self.rr_grant_mask
        )
        pre_chosen_index = _lowest_set_index(pre_chosen_oh)

        alloc_active = _active(alloc)
        insert_index = self._lowest_invalid_index()
        alloc_to = insert_index if alloc_active and insert_index is not None else None

        rn_active = _active(resp_data)
        sn_active = _active(sn_resp_data)
        resp_active = _active(resp)
        read_active = _active(read_payload)
        read_index = read_payload.get("id", 0) if read_payload is not None else 0

        bypass0 = bypass.get("ch0") if bypass is not None else None
        bypass1 = bypass.get("ch1") if bypass is not None else None
        bypass0_active = _active(bypass0)
        bypass1_active = _active(bypass1)
        bypass_active = bypass0_active or bypass1_active
        if bypass0_active:
            bypass_txn = bypass0.get("txnID", 0)
        elif bypass1_active:
            bypass_txn = bypass1.get("txnID", 0)
        else:
            bypass_txn = 0

        rn_txn = resp_data.get("txnID", 0) if resp_data is not None else 0
        sn_txn = sn_resp_data.get("txnID", 0) if sn_resp_data is not None else 0
        resp_txn = resp.get("txnID", 0) if resp is not None else 0
        rn_opcode = resp_data.get("opcode", 0) if resp_data is not None else 0
        sn_opcode = sn_resp_data.get("opcode", 0) if sn_resp_data is not None else 0
        resp_opcode = resp.get("opcode", 0) if resp is not None else 0

        rn_hit = [False] * NUM_BUFFERS
        sn_hit = [False] * NUM_BUFFERS
        bypass_hit = [False] * NUM_BUFFERS
        for index, buf in enumerate(self.buffers):
            rn_hit[index] = bool(
                rn_active and buf.valid and buf.task["reqID"] == rn_txn
            )
            sn_hit[index] = bool(
                sn_active
                and buf.valid
                and buf.task["reqID"] == sn_txn
                and buf.task["chiOpcode"] == STASH_REFILL_OPCODE
            )
            bypass_hit[index] = bool(
                bypass_active
                and buf.valid
                and buf.task["reqID"] == bypass_txn
                and buf.task["chiOpcode"] == STASH_REFILL_OPCODE
            )

        combined_candidates = 0
        resp_candidates = 0
        for index, buf in enumerate(self.buffers):
            if (
                buf.valid
                and buf.task["reqID"] == resp_txn
                and not buf.state_w_snpRsp
            ):
                combined_candidates |= 1 << index
                if self._snoop_opcode_ok(resp_opcode):
                    resp_candidates |= 1 << index
        combined_snoop_active = bool(
            resp_active
            and rn_active
            and self._snoop_opcode_ok(resp_opcode)
            and self._snoop_opcode_ok(rn_opcode)
            and rn_txn == resp_txn
            and combined_candidates != 0
        )
        combined_snoop_index = _lowest_set_index(combined_candidates)
        resp_snoop_active = bool(
            resp_active
            and self._snoop_opcode_ok(resp_opcode)
            and resp_candidates != 0
        )
        resp_snoop_index = _lowest_set_index(resp_candidates)

        handshake = self._handshake_sets_s_refill(task_ready, pre_task_valid)

        new_buffers: list[BufferState] = []
        for index, buf in enumerate(self.buffers):
            old_task = buf.task
            cancel = self._cancel_condition(buf)
            rn = rn_hit[index]
            sn = sn_hit[index]
            byp = bypass_hit[index]
            alloc_here = alloc_to == index

            source = self._priority_source(rn, sn, byp)
            data0, data1 = buf.data0, buf.data1
            beat0, beat1 = buf.beat0, buf.beat1
            if source == "rn":
                resp_value = resp_data.get("resp", 0)
                beat = self._beat_index(resp_data.get("dataID", 0))
                if beat == 0:
                    data0 = resp_data.get("data", 0)
                    beat0 = 1
                else:
                    data1 = resp_data.get("data", 0)
                    beat1 = 1
            elif source == "sn":
                resp_value = sn_resp_data.get("resp", 0)
                beat = self._beat_index(sn_resp_data.get("dataID", 0))
                if beat == 0:
                    data0 = sn_resp_data.get("data", 0)
                    beat0 = 1
                else:
                    data1 = sn_resp_data.get("data", 0)
                    beat1 = 1
            elif source == "bypass":
                resp_value = 0
                if bypass0_active:
                    data0 = bypass0.get("data", 0)
                    beat0 = 1
                if bypass1_active:
                    data1 = bypass1.get("data", 0)
                    beat1 = 1
            elif alloc_here:
                resp_value = alloc.get("resp", 0)
                beat0 = beat1 = 0
                if self._alloc_clears_data():
                    data0 = data1 = 0
            else:
                resp_value = old_task["resp"]

            if read_active and read_index == index and self._read_has_priority():
                w_dat_rsp = 0
            elif source is not None:
                w_dat_rsp = 1 if (beat0 and beat1) else 0
            elif alloc_here:
                w_dat_rsp = 0
            else:
                w_dat_rsp = buf.state_w_datRsp

            if source is not None:
                releases = self._releases_valid(source, buf.isWrite, resp_value)
                valid_from_response = 0 if releases else 1
            elif alloc_here:
                valid_from_response = 1
            else:
                valid_from_response = buf.valid

            if (
                read_active
                and read_index == index
                and self._read_clears_valid()
                and self._read_has_priority()
            ):
                valid = 0
            elif cancel:
                valid = 0
            else:
                valid = valid_from_response

            new_task = dict(old_task)
            if alloc_here:
                for field_name in ALLOC_TASK_FIELDS:
                    new_task[field_name] = alloc.get(field_name, 0)
                new_task["refillTask"] = self._allocated_refill_task(
                    old_task["refillTask"]
                )
                new_task["bufID"] = self._allocated_buf_id(index, alloc)
            if source is not None or alloc_here:
                new_task["resp"] = resp_value

            snp_vec = old_task["snpVec_0"]
            w_snp = buf.state_w_snpRsp
            if combined_snoop_active and combined_snoop_index == index:
                snp_vec = (
                    snp_vec
                    & int(resp_data.get("srcID", 0) != 0)
                    & int(resp.get("srcID", 0) != 0)
                )
                w_snp = 1 - snp_vec
            elif resp_snoop_active and resp_snoop_index == index:
                snp_vec = snp_vec & int(resp.get("srcID", 0) != 0)
                w_snp = 1 - snp_vec
            elif rn:
                if self._snoop_opcode_ok(rn_opcode):
                    snp_vec = snp_vec & int(resp_data.get("srcID", 0) != 0)
                    w_snp = 1 - snp_vec
                elif alloc_here:
                    snp_vec = alloc.get("snpVec_0", 0)
                    w_snp = alloc.get("state_w_snpRsp", 0)
            elif sn and self._snoop_opcode_ok(sn_opcode):
                snp_vec = snp_vec & int(sn_resp_data.get("srcID", 0) != 0)
                w_snp = 1 - snp_vec
            elif alloc_here:
                snp_vec = alloc.get("snpVec_0", 0)
                w_snp = alloc.get("state_w_snpRsp", 0)
            new_task["snpVec_0"] = snp_vec

            if alloc_here:
                s_refill = 0
            elif handshake and pre_chosen_index == index:
                s_refill = 1
            else:
                s_refill = buf.state_s_refill

            new_buffers.append(
                BufferState(
                    task=new_task,
                    valid=valid,
                    state_s_refill=s_refill,
                    state_w_datRsp=w_dat_rsp,
                    state_w_snpRsp=w_snp,
                    data0=data0,
                    data1=data1,
                    beat0=beat0,
                    beat1=beat1,
                    isWrite=alloc.get("isWrite", 0) if alloc_here else buf.isWrite,
                )
            )

        self.buffers = new_buffers
        if pre_eligible != 0:
            self.pending_mask, self.rr_grant_mask = self._arbiter_next_masks(
                pre_eligible, pre_chosen_oh
            )
            self._after_arbiter_update(pre_chosen_oh)
        if read_active:
            self.rid_reg = read_index
        return self.observe()
