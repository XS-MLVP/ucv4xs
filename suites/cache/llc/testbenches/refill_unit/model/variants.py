"""Frozen wrong-rule variants of the refill_unit reference model.

These classes are **not** oracles.  Each overrides one documented rule of
:class:`ut_project.model.RefillUnitReferenceModel` with a representative wrong
algorithm from the verification spec's "代表性错误算法" table.  Model
self-checks run the same legal sample through the canonical model and a variant
and require the outputs to differ at the exact field that the rule governs.

The variants deliberately keep every other rule identical, so a differing
result isolates the sampled rule rather than a broader model change.
"""

from __future__ import annotations

from typing import Mapping

from suites.cache.llc.testbenches.refill_unit.model import (
    ALL_MASK,
    NUM_BUFFERS,
    BufferState,
    RefillUnitReferenceModel,
    _lowest_set_index,
)


class HighestFreeIndexModel(RefillUnitReferenceModel):
    """Wrong: allocate the highest free buffer instead of the lowest."""

    def _lowest_invalid_index(self) -> int | None:
        for index in range(NUM_BUFFERS - 1, -1, -1):
            if not self.buffers[index].valid:
                return index
        return None


class AllocBufIdModel(RefillUnitReferenceModel):
    """Wrong: store the alloc ``bufID`` input instead of the buffer index."""

    def _allocated_buf_id(self, index: int, alloc: Mapping[str, int]) -> int:
        return alloc.get("bufID", 0)


class AllocClearsDataModel(RefillUnitReferenceModel):
    """Wrong: an allocation clears the buffer's existing data registers."""

    def _alloc_clears_data(self) -> bool:
        return True


class IgnoreDataIdMsbModel(RefillUnitReferenceModel):
    """Wrong: ignore ``dataID[1]`` and always capture beat 0."""

    def _beat_index(self, data_id: int) -> int:
        return 0


class SnOverRnModel(RefillUnitReferenceModel):
    """Wrong: prefer io_snRespData over io_respData on a same-cycle hit."""

    def _priority_source(self, rn: bool, sn: bool, byp: bool) -> str | None:
        if sn:
            return "sn"
        if rn:
            return "rn"
        if byp:
            return "bypass"
        return None


class BypassReleasesModel(RefillUnitReferenceModel):
    """Wrong: a bypass hit performs the write-success release too."""

    def _releases_valid(self, source: str, is_write: int, resp_value: int) -> bool:
        return bool(source in ("rn", "sn", "bypass") and is_write and resp_value == 0)


class SnoopAnyOpcodeModel(RefillUnitReferenceModel):
    """Wrong: treat every opcode as a snoop update instead of opcode == 1."""

    def _snoop_opcode_ok(self, opcode: int) -> bool:
        return True


class StrictRoundRobinModel(RefillUnitReferenceModel):
    """Wrong: pick the lowest valid index strictly above the last grant.

    The spec rule first consults ``rrGrantMask & pendingMask`` and may fall back
    to a lower valid index when a newly valid entry is not yet pending; strict
    round-robin ignores pending history and wraps around instead.
    """

    def __init__(self) -> None:
        super().__init__()
        self._last_grant = -1

    def _clear_state(self) -> None:
        super()._clear_state()
        self._last_grant = -1

    def _arbiter_choose(
        self, valid_mask: int, pending_mask: int, rr_grant_mask: int
    ) -> int:
        valid_mask &= ALL_MASK
        if valid_mask == 0:
            return 0
        above = valid_mask & (~((1 << (self._last_grant + 1)) - 1) & ALL_MASK)
        if above:
            return above & -above
        return valid_mask & -valid_mask

    def _after_arbiter_update(self, chosen_oh: int) -> None:
        chosen_index = _lowest_set_index(chosen_oh)
        if chosen_index is not None:
            self._last_grant = chosen_index


class SynchronousResetModel(RefillUnitReferenceModel):
    """Wrong: ignore asynchronous reset assertion until the next clock edge."""

    def async_reset(self) -> None:
        return None

    def step(self, *, reset: int = 0, **kwargs):
        if reset:
            self._clear_state()
            return self.observe()
        return super().step(**kwargs)


class CancelAnyNonStashModel(RefillUnitReferenceModel):
    """Wrong: cancel every valid non-stash buffer regardless of other state."""

    def _cancel_condition(self, buf: BufferState) -> bool:
        return bool(buf.valid and buf.task["chiOpcode"] != 0x22)


class IgnoreReplSnpModel(RefillUnitReferenceModel):
    """Wrong: issue whenever data is ready, ignoring replSnp snoop readiness."""

    def _is_eligible(self, buf: BufferState) -> bool:
        return bool(
            buf.valid and buf.state_w_datRsp and not buf.state_s_refill
        )


class ReadKeepsValidModel(RefillUnitReferenceModel):
    """Wrong: a read does not release the buffer's valid bit."""

    def _read_clears_valid(self) -> bool:
        return False


class NoReadPriorityModel(RefillUnitReferenceModel):
    """Wrong: a same-cycle response keeps valid/w_datRsp against a read."""

    def _read_has_priority(self) -> bool:
        return False


class IssueIgnoresReadyModel(RefillUnitReferenceModel):
    """Wrong: set state_s_refill on io_task_valid even when io_task_ready=0."""

    def _handshake_sets_s_refill(self, task_ready: int, pre_task_valid: int) -> bool:
        return bool(pre_task_valid)
