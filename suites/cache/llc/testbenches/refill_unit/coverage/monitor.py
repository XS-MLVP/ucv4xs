"""Functional-coverage monitor for llc/refill_unit.

The monitor is the single transaction-consumption path for formal cover groups.
It receives the actual pins driven for a cycle plus the immutable DUT output
snapshot taken after the rising edge, advances a private independent reference
model, and classifies the observed behavior into the formal observations in
``coverage.py``.  It never reads DUT internal state and is disabled for
selftest/envcheck fixtures so those runs cannot contribute formal credit.
"""

from __future__ import annotations

from typing import Any, Mapping

from suites.cache.llc.testbenches.refill_unit.coverage import observation, sample_observation
from suites.cache.llc.testbenches.refill_unit.model import (
    ALL_MASK,
    ALLOC_TASK_FIELDS,
    NUM_BUFFERS,
    SNOOP_OPCODE,
    STASH_REFILL_OPCODE,
    RefillUnitReferenceModel,
    arbiter_choose,
)


def _lowest_set_index(mask: int) -> int | None:
    if mask == 0:
        return None
    return (mask & -mask).bit_length() - 1


def _popcount(mask: int) -> int:
    return int(mask).bit_count()


def _rows(snapshot: Any) -> tuple[tuple[int, int, int, int], ...]:
    return tuple(
        (item.valid, item.set, item.tag, item.reqID) for item in snapshot.refill
    )


def _pre_rows(buffers: list[Any]) -> tuple[tuple[int, int, int, int], ...]:
    return tuple(
        (buf.valid, buf.task["set"], buf.task["tag"], buf.task["reqID"])
        for buf in buffers
    )


def _task_all_zero(snapshot: Any) -> bool:
    return all(value == 0 for value in snapshot.task.values())


def _cancel_condition(buf: Any) -> bool:
    return bool(
        buf.valid
        and buf.task["chiOpcode"] != STASH_REFILL_OPCODE
        and not buf.state_w_datRsp
        and not buf.isWrite
        and buf.state_w_snpRsp
        and not buf.beat0
        and not buf.beat1
    )


def _is_eligible(buf: Any) -> bool:
    return bool(
        buf.valid
        and buf.state_w_datRsp
        and not buf.state_s_refill
        and (not buf.task["replSnp"] or buf.state_w_snpRsp)
    )


def _decode_inputs(pins: Mapping[str, int]) -> dict[str, Any]:
    def val(name: str) -> int:
        return int(pins.get(name, 0))

    alloc = None
    if val("io_alloc_valid"):
        alloc = {
            "valid": 1,
            "state_w_snpRsp": val("io_alloc_bits_state_w_snpRsp"),
            "isWrite": val("io_alloc_bits_isWrite"),
        }
        for field_name in ALLOC_TASK_FIELDS:
            alloc[field_name] = val(f"io_alloc_bits_task_{field_name}")

    def data_response(prefix: str) -> dict[str, int] | None:
        if not val(f"{prefix}_valid"):
            return None
        return {
            "valid": 1,
            "txnID": val(f"{prefix}_bits_txnID"),
            "opcode": val(f"{prefix}_bits_opcode"),
            "resp": val(f"{prefix}_bits_resp"),
            "srcID": val(f"{prefix}_bits_srcID"),
            "dataID": val(f"{prefix}_bits_dataID"),
            "data": val(f"{prefix}_bits_data_data"),
        }

    resp = None
    if val("io_resp_valid"):
        resp = {
            "valid": 1,
            "txnID": val("io_resp_bits_txnID"),
            "opcode": val("io_resp_bits_opcode"),
            "srcID": val("io_resp_bits_srcID"),
        }

    bypass0 = None
    if val("io_bypassData_0_valid"):
        bypass0 = {
            "valid": 1,
            "txnID": val("io_bypassData_0_bits_txnID"),
            "data": val("io_bypassData_0_bits_data_data"),
        }
    bypass1 = None
    if val("io_bypassData_1_valid"):
        bypass1 = {
            "valid": 1,
            "txnID": val("io_bypassData_1_bits_txnID"),
            "data": val("io_bypassData_1_bits_data_data"),
        }
    bypass = None
    if bypass0 is not None or bypass1 is not None:
        bypass = {"ch0": bypass0, "ch1": bypass1}

    read = None
    if val("io_read_valid"):
        read = {"valid": 1, "id": val("io_read_bits_id")}

    return {
        "reset": 1 if val("reset") else 0,
        "task_ready": 1 if val("io_task_ready") else 0,
        "alloc": alloc,
        "resp_data": data_response("io_respData"),
        "resp": resp,
        "sn_resp_data": data_response("io_snRespData"),
        "bypass": bypass,
        "read": read,
    }


class CoverageMonitor:
    """Classify real DUT cycles and sample the formal cover groups."""

    def __init__(self) -> None:
        self.model = RefillUnitReferenceModel()
        self.ever_allocated_mask = 0
        self.alloc_meta: dict[int, dict[str, Any]] = {}
        self.reissue_pending: set[int] = set()
        self.pending_data_keep: dict[int, tuple[int, int]] = {}
        self.last_snapshot: Any = None
        self.prev_pre_eligible = 0
        self.last_new_eligible = 0
        self.miss_rows: tuple[tuple[int, int, int, int], ...] | None = None
        self.miss_wait = 0
        self.quiet_cycles = 0
        self.read_has_been_issued = False
        self.reset_release_cycles: int | None = None
        self.reset_first_alloc_seen = False
        self.reset_arb_zero_pending = False

    def _emit(self, base: dict[str, Any], extras: list[dict[str, Any]]) -> None:
        sample_observation(base)
        for extra in extras:
            sample_observation(extra)

    def on_reset_immediate(self, snapshot: Any) -> None:
        self.model.async_reset()
        self.ever_allocated_mask = 0
        self.alloc_meta.clear()
        self.reissue_pending.clear()
        self.pending_data_keep.clear()
        self.prev_pre_eligible = 0
        self.last_new_eligible = 0
        self.miss_rows = None
        self.miss_wait = 0
        self.quiet_cycles = 0
        self.read_has_been_issued = False
        self.reset_release_cycles = None
        self.reset_first_alloc_seen = False
        self.reset_arb_zero_pending = True
        self.last_snapshot = snapshot

        all_task_zero = snapshot.task_valid == 0 and _task_all_zero(snapshot)
        refill_zero = all(
            item.valid == 0 and item.set == 0 and item.tag == 0 and item.reqID == 0
            for item in snapshot.refill
        )
        data_zero = snapshot.data0 == 0 and snapshot.data1 == 0
        if not (all_task_zero and refill_zero and data_zero):
            return

        base = observation(
            reset_case="async_assert",
            reset_timing="async_before_edge",
            reset_outputs_zero="task_zero",
        )
        extras = [
            observation(reset_outputs_zero="refillinfo_zero"),
            observation(reset_outputs_zero="data_zero"),
        ]
        self._emit(base, extras)

    def on_reset_hold(self, snapshot: Any) -> None:
        self.last_snapshot = snapshot
        if snapshot.task_valid != 0 or not _task_all_zero(snapshot):
            return
        if not all(item.valid == 0 for item in snapshot.refill):
            return
        if snapshot.data0 != 0 or snapshot.data1 != 0:
            return
        self._emit(
            observation(
                reset_case="hold_suppressed",
                reset_timing="during_hold",
            ),
            [],
        )

    def on_reset_release(self, snapshot: Any) -> None:
        self.model.async_reset()
        self.last_snapshot = snapshot
        self.reset_release_cycles = 0
        self.reset_first_alloc_seen = False

    def on_cycle(self, pins: Mapping[str, int], snapshot: Any) -> None:
        decoded = _decode_inputs(pins)
        if decoded["reset"]:
            self.on_reset_immediate(snapshot)
            return

        alloc = decoded["alloc"]
        rn = decoded["resp_data"]
        sn = decoded["sn_resp_data"]
        resp = decoded["resp"]
        bypass = decoded["bypass"]
        read = decoded["read"]
        task_ready = decoded["task_ready"]

        alloc_active = alloc is not None
        rn_active = rn is not None
        sn_active = sn is not None
        resp_active = resp is not None
        bypass_active = bypass is not None
        read_active = read is not None
        read_id = read["id"] if read is not None else 0

        bypass0 = bypass.get("ch0") if bypass is not None else None
        bypass1 = bypass.get("ch1") if bypass is not None else None
        bypass0_active = bypass0 is not None
        bypass1_active = bypass1 is not None
        if bypass0_active:
            bypass_txn = bypass0["txnID"]
        elif bypass1_active:
            bypass_txn = bypass1["txnID"]
        else:
            bypass_txn = 0

        any_input_event = bool(
            alloc_active
            or rn_active
            or sn_active
            or resp_active
            or bypass_active
            or read_active
        )

        pre_buffers = self.model.buffers
        pre_rid = self.model.rid_reg
        pre_pending = self.model.pending_mask
        pre_rr = self.model.rr_grant_mask
        pre_eligible = self.model.eligible_mask()
        pre_chosen_oh = arbiter_choose(pre_eligible, pre_pending, pre_rr)
        pre_chosen_idx = _lowest_set_index(pre_chosen_oh)
        pre_task_valid = 1 if pre_eligible else 0
        pre_valid_mask = 0
        for index, buf in enumerate(pre_buffers):
            if buf.valid:
                pre_valid_mask |= 1 << index
        insert_idx = None
        for index, buf in enumerate(pre_buffers):
            if not buf.valid:
                insert_idx = index
                break

        rn_hit = [False] * NUM_BUFFERS
        sn_hit = [False] * NUM_BUFFERS
        bypass_hit = [False] * NUM_BUFFERS
        for index, buf in enumerate(pre_buffers):
            rn_hit[index] = bool(
                rn_active and buf.valid and buf.task["reqID"] == rn["txnID"]
            )
            sn_hit[index] = bool(
                sn_active
                and buf.valid
                and buf.task["reqID"] == sn["txnID"]
                and buf.task["chiOpcode"] == STASH_REFILL_OPCODE
            )
            bypass_hit[index] = bool(
                bypass_active
                and buf.valid
                and buf.task["reqID"] == bypass_txn
                and buf.task["chiOpcode"] == STASH_REFILL_OPCODE
            )

        rn_match_mask = 0
        sn_match_mask = 0
        bypass_match_mask = 0
        for index, buf in enumerate(pre_buffers):
            if not buf.valid:
                continue
            if rn_active and buf.task["reqID"] == rn["txnID"]:
                rn_match_mask |= 1 << index
            if sn_active and buf.task["reqID"] == sn["txnID"]:
                sn_match_mask |= 1 << index
            if bypass_active and buf.task["reqID"] == bypass_txn:
                bypass_match_mask |= 1 << index
        sn_hit_mask = 0
        bypass_hit_mask = 0
        rn_hit_mask = 0
        for index in range(NUM_BUFFERS):
            if rn_hit[index]:
                rn_hit_mask |= 1 << index
            if sn_hit[index]:
                sn_hit_mask |= 1 << index
            if bypass_hit[index]:
                bypass_hit_mask |= 1 << index
        sn_nonstash_mask = sn_match_mask & ~sn_hit_mask
        bypass_nonstash_mask = bypass_match_mask & ~bypass_hit_mask

        expected = self.model.step(
            reset=0,
            task_ready=task_ready,
            alloc=alloc,
            resp_data=rn,
            resp=resp,
            sn_resp_data=sn,
            bypass=bypass,
            read=read,
        )
        post_buffers = self.model.buffers
        post_eligible = self.model.eligible_mask()
        post_chosen_oh = arbiter_choose(
            post_eligible, self.model.pending_mask, self.model.rr_grant_mask
        )
        post_chosen_idx = _lowest_set_index(post_chosen_oh)
        post_rid = self.model.rid_reg

        base = observation()
        extras: list[dict[str, Any]] = []
        extra_keys: set[tuple[str, Any]] = set()

        def add_extra(**overrides: Any) -> None:
            key = tuple(sorted(overrides.items()))
            if key in extra_keys:
                return
            extra_keys.add(key)
            extras.append(observation(**overrides))

        actual_rows = _rows(snapshot)
        pre_rows = _pre_rows(pre_buffers)

        reset_cycle = None
        if self.reset_release_cycles is not None:
            self.reset_release_cycles += 1
            reset_cycle = self.reset_release_cycles
            if reset_cycle > 2:
                self.reset_release_cycles = None

        alloc_applied = bool(
            alloc_active
            and insert_idx is not None
            and snapshot.refill[insert_idx].valid == 1
            and snapshot.refill[insert_idx].set == alloc["set"]
            and snapshot.refill[insert_idx].tag == alloc["tag"]
            and snapshot.refill[insert_idx].reqID == alloc["reqID"]
        )

        if (
            reset_cycle == 1
            and alloc_applied
            and insert_idx == 0
            and self.reset_first_alloc_seen is False
        ):
            base["reset_case"] = "release_first_alloc"
            base["reset_timing"] = "release_cycle1"
            self.reset_first_alloc_seen = True
        elif reset_cycle == 2 and self.reset_first_alloc_seen:
            base["reset_case"] = "release_first_alloc"
            base["reset_timing"] = "release_cycle2"
            self.reset_release_cycles = None

        if self.reset_arb_zero_pending and expected.task_valid == 1:
            lowest_post_eligible = _lowest_set_index(post_eligible)
            if (
                snapshot.task_valid == 1
                and snapshot.task.get("bufID") == lowest_post_eligible
                and expected.task.get("bufID") == lowest_post_eligible
            ):
                add_extra(reset_outputs_zero="arb_zero")
                self.reset_arb_zero_pending = False

        if alloc_active:
            if pre_valid_mask == ALL_MASK:
                if read_active:
                    base["alloc_place"] = "full_read"
                    if snapshot.refill[read_id].valid == 0:
                        base["alloc_full_read_cleared"] = 1
                else:
                    base["alloc_place"] = "full"
            elif alloc_applied and insert_idx is not None:
                ever_before = bool((self.ever_allocated_mask >> insert_idx) & 1)
                if pre_valid_mask == 0 and insert_idx == 0:
                    place = "empty"
                elif ever_before:
                    place = "reuse"
                else:
                    place = "low"
                base["alloc_place"] = place
                base["alloc_index"] = insert_idx
                base["alloc_fields_info"] = 1
                post_alloc = post_buffers[insert_idx]
                if (
                    not _is_eligible(post_alloc)
                    and post_alloc.state_w_datRsp == 0
                    and not post_alloc.beat0
                    and not post_alloc.beat1
                ):
                    base["alloc_fields_init"] = 1

                meta = {
                    "bufID_input": alloc.get("bufID", 0),
                    "first": pre_buffers[insert_idx].task["refillTask"] == 0,
                    "realloc": pre_buffers[insert_idx].task["refillTask"] != 0,
                }
                self.alloc_meta[insert_idx] = meta
                if (
                    pre_buffers[insert_idx].state_s_refill
                    or pre_buffers[insert_idx].task["refillTask"]
                ):
                    self.reissue_pending.add(insert_idx)
                if place == "reuse" and (
                    pre_buffers[insert_idx].data0 != 0
                    or pre_buffers[insert_idx].data1 != 0
                ):
                    self.pending_data_keep[insert_idx] = (
                        pre_buffers[insert_idx].data0,
                        pre_buffers[insert_idx].data1,
                    )
                self.ever_allocated_mask |= 1 << insert_idx

        if post_rid in self.pending_data_keep:
            old_data0, old_data1 = self.pending_data_keep[post_rid]
            if snapshot.data0 == old_data0 and snapshot.data1 == old_data1:
                base["alloc_fields_data_keep"] = 1
                del self.pending_data_keep[post_rid]
        for index in list(self.pending_data_keep):
            old_data0, old_data1 = self.pending_data_keep[index]
            if (
                post_buffers[index].data0 != old_data0
                or post_buffers[index].data1 != old_data1
            ):
                del self.pending_data_keep[index]

        if snapshot.task_valid == 1 and expected.task_valid == 1:
            task_index = snapshot.task.get("bufID", -1)
            if task_index == post_chosen_idx and 0 <= task_index < NUM_BUFFERS:
                meta = self.alloc_meta.get(task_index)
                if meta is not None:
                    base["alloc_fields_task"] = 1
                    base["alloc_bufid_check"] = (
                        "same_as_index"
                        if meta["bufID_input"] == task_index
                        else "differs_from_input"
                    )
                    base["alloc_refilltask"] = (
                        "first_alloc" if meta["first"] else "realloc"
                    )

        handshake = bool(pre_task_valid and task_ready and pre_chosen_idx is not None)
        reissue_handshake = False
        if handshake and pre_chosen_idx is not None:
            if pre_chosen_idx in self.reissue_pending:
                base["alloc_srefill_reissue"] = 1
                reissue_handshake = True
                self.reissue_pending.discard(pre_chosen_idx)

        rni = _lowest_set_index(rn_hit_mask)
        if rni is not None:
            buf = pre_buffers[rni]
            post = post_buffers[rni]
            base["rn_site"] = (
                "stash_hit"
                if buf.task["chiOpcode"] == STASH_REFILL_OPCODE
                else "nonstash_hit"
            )
            base["rn_beat"] = "beat1" if (rn["dataID"] >> 1) & 1 else "beat0"
            base["rn_dataid0"] = "one" if rn["dataID"] & 1 else "zero"
            base["rn_opcode"] = "op1" if rn["opcode"] == SNOOP_OPCODE else "op0"
            base["rn_resp"] = "zero" if rn["resp"] == 0 else "nonzero"
            base["rn_iswrite"] = "write" if buf.isWrite else "read"
            if read_active and read_id == rni:
                base["rn_stage"] = "read_priority_release"
            elif buf.isWrite and rn["resp"] == 0:
                base["rn_stage"] = "write_free_release"
            elif post.state_w_datRsp:
                base["rn_stage"] = "complete_ready"
            else:
                base["rn_stage"] = "pending_one_beat"

        sni_mask = sn_hit_mask & ~rn_hit_mask
        sni = _lowest_set_index(sni_mask)
        if sni is not None:
            buf = pre_buffers[sni]
            post = post_buffers[sni]
            base["sn_site"] = "stash_hit"
            base["sn_beat"] = "beat1" if (sn["dataID"] >> 1) & 1 else "beat0"
            base["sn_opcode"] = "op1" if sn["opcode"] == SNOOP_OPCODE else "op0"
            base["sn_resp"] = "zero" if sn["resp"] == 0 else "nonzero"
            base["sn_iswrite"] = "write" if buf.isWrite else "read"
            if read_active and read_id == sni:
                base["sn_stage"] = "read_priority_release"
            elif buf.isWrite and sn["resp"] == 0:
                base["sn_stage"] = "write_free_release"
            elif post.state_w_datRsp:
                base["sn_stage"] = "complete_ready"
            else:
                base["sn_stage"] = "pending_one_beat"
        elif sn_active:
            nonstash_idx = _lowest_set_index(sn_nonstash_mask)
            if nonstash_idx is not None:
                buf = pre_buffers[nonstash_idx]
                base["sn_site"] = "nonstash_ignored"
                base["sn_beat"] = "beat1" if (sn["dataID"] >> 1) & 1 else "beat0"
                base["sn_opcode"] = "op1" if sn["opcode"] == SNOOP_OPCODE else "op0"
                base["sn_resp"] = "zero" if sn["resp"] == 0 else "nonzero"
                base["sn_iswrite"] = "write" if buf.isWrite else "read"

        if bypass_active:
            if bypass0_active and bypass1_active:
                if bypass0["txnID"] == bypass1["txnID"]:
                    base["bypass_channel"] = "both_same_txn"
                else:
                    base["bypass_channel"] = "both_diff_txn"
            elif bypass0_active:
                base["bypass_channel"] = "only_ch0"
            else:
                base["bypass_channel"] = "only_ch1"

            byi = _lowest_set_index(bypass_hit_mask)
            if byi is not None:
                base["bypass_site"] = "stash_hit"
                src_for_byi = "rn" if rn_hit[byi] else ("sn" if sn_hit[byi] else "bypass")
                if src_for_byi == "bypass":
                    post = post_buffers[byi]
                    base["bypass_stage"] = (
                        "two_beats_complete"
                        if post.state_w_datRsp
                        else "one_beat_pending"
                    )
                    if snapshot.refill[byi].valid == 1:
                        base["bypass_norelease_check"] = "valid_kept"
                    if (
                        snapshot.task_valid == 1
                        and snapshot.task.get("bufID") == byi
                        and snapshot.task.get("resp") == 0
                    ):
                        base["bypass_resp_check"] = "forced_zero_observed"
            elif bypass_nonstash_mask:
                base["bypass_site"] = "nonstash_ignored"
            else:
                base["bypass_site"] = "nomatch"

        miss_kinds: list[str] = []
        if rn_active and rn_hit_mask == 0:
            miss_kinds.append("rn_nomatch")
        if sn_active and sn_hit_mask == 0:
            if sn_nonstash_mask:
                miss_kinds.append("sn_nonstash")
            elif sn_match_mask == 0:
                miss_kinds.append("sn_nomatch")
        if bypass_active and bypass_hit_mask == 0:
            if bypass_nonstash_mask:
                miss_kinds.append("bypass_nonstash")
            elif bypass_match_mask == 0:
                miss_kinds.append("bypass_nomatch")
        if resp_active and resp["opcode"] != SNOOP_OPCODE:
            miss_kinds.append("resp_opcode_non1")
        if miss_kinds:
            base["miss_kind"] = miss_kinds[0]
            for kind in miss_kinds[1:]:
                add_extra(miss_kind=kind)
            self.miss_wait = 0
            self.miss_rows = actual_rows
        elif not any_input_event and self.miss_rows is not None:
            if actual_rows == self.miss_rows:
                self.miss_wait += 1
                if self.miss_wait >= 2:
                    base["miss_stable"] = "stable_two_cycles"
            else:
                self.miss_rows = None
                self.miss_wait = 0
        else:
            self.miss_rows = None
            self.miss_wait = 0

        write_free_events: list[tuple[str, str, str]] = []
        if read_active and pre_buffers[read_id].valid:
            write_free_events.append(
                ("read_same_cycle", "read_only", "read_priority_released")
            )
        for index, buf in enumerate(pre_buffers):
            if rn_hit[index] and not (read_active and read_id == index):
                resp_val = rn["resp"]
                condition = (
                    "write_resp0"
                    if buf.isWrite and resp_val == 0
                    else ("write_resp_nonzero" if buf.isWrite else "read_only")
                )
                outcome = (
                    "released" if buf.isWrite and resp_val == 0 else "kept"
                )
                write_free_events.append(("rn", condition, outcome))
            elif sn_hit[index] and not rn_hit[index] and not (
                read_active and read_id == index
            ):
                resp_val = sn["resp"]
                condition = (
                    "write_resp0"
                    if buf.isWrite and resp_val == 0
                    else ("write_resp_nonzero" if buf.isWrite else "read_only")
                )
                outcome = (
                    "released" if buf.isWrite and resp_val == 0 else "kept"
                )
                write_free_events.append(("sn", condition, outcome))
            elif (
                bypass_hit[index]
                and not rn_hit[index]
                and not sn_hit[index]
                and not (read_active and read_id == index)
            ):
                write_free_events.append(("bypass", "bypass_hit", "kept"))

        unique_wf: list[tuple[str, str, str]] = []
        for event in write_free_events:
            if event not in unique_wf:
                unique_wf.append(event)
        if unique_wf:
            first_source, first_condition, first_outcome = unique_wf[0]
            base["wf_source"] = first_source
            base["wf_condition"] = first_condition
            base["wf_outcome"] = first_outcome
            for source, condition, outcome in unique_wf[1:]:
                add_extra(
                    wf_source=source,
                    wf_condition=condition,
                    wf_outcome=outcome,
                )

        prio_events: list[tuple[str, str, str, str]] = []
        for index, buf in enumerate(pre_buffers):
            hits = int(rn_hit[index]) + int(sn_hit[index]) + int(bypass_hit[index])
            if hits < 2:
                continue
            if rn_hit[index] and sn_hit[index] and bypass_hit[index]:
                combo = "rn_sn_bypass"
            elif rn_hit[index] and sn_hit[index]:
                combo = "rn_sn"
            elif rn_hit[index] and bypass_hit[index]:
                combo = "rn_bypass"
            else:
                combo = "sn_bypass"
            winner = "rn" if rn_hit[index] else "sn"
            resp_val = rn["resp"] if winner == "rn" else sn["resp"]
            release = (
                "winner_released"
                if buf.isWrite and resp_val == 0
                else "winner_kept"
            )
            progress = (
                "completed_after_merge"
                if post_buffers[index].state_w_datRsp
                else "pending_after_merge"
            )
            prio_events.append((combo, winner, release, progress))
        unique_prio: list[tuple[str, str, str, str]] = []
        for event in prio_events:
            if event not in unique_prio:
                unique_prio.append(event)
        if unique_prio:
            combo, winner, release, progress = unique_prio[0]
            base["prio_combo"] = combo
            base["prio_winner"] = winner
            base["prio_release"] = release
            base["prio_progress"] = progress
            for combo, winner, release, progress in unique_prio[1:]:
                add_extra(
                    prio_combo=combo,
                    prio_winner=winner,
                    prio_release=release,
                    prio_progress=progress,
                )

        resp_candidates_mask = 0
        resp_match_all_mask = 0
        if resp_active:
            for index, buf in enumerate(pre_buffers):
                if buf.valid and buf.task["reqID"] == resp["txnID"]:
                    resp_match_all_mask |= 1 << index
                    if not buf.state_w_snpRsp:
                        resp_candidates_mask |= 1 << index
        combo_requested = bool(
            resp_active
            and rn_active
            and resp["opcode"] == SNOOP_OPCODE
            and rn["opcode"] == SNOOP_OPCODE
            and resp["txnID"] == rn["txnID"]
        )

        snoop_path = None
        snoop_srcid = None
        snoop_gate = None
        affected_idx = None
        if combo_requested:
            snoop_path = "resp_and_respdata"
            snoop_srcid = (
                "nonzero"
                if resp["srcID"] != 0 or rn["srcID"] != 0
                else "all_zero"
            )
            if resp_candidates_mask:
                snoop_gate = "combo_wsnp0"
                affected_idx = _lowest_set_index(resp_candidates_mask)
            elif resp_match_all_mask:
                snoop_gate = "combo_wsnp1_ignored"
        elif resp_active and resp["opcode"] == SNOOP_OPCODE:
            snoop_path = "resp_only"
            snoop_srcid = "nonzero" if resp["srcID"] != 0 else "all_zero"
            if resp_candidates_mask:
                snoop_gate = "resp_wsnp0"
                affected_idx = _lowest_set_index(resp_candidates_mask)
            elif resp_match_all_mask:
                snoop_gate = "resp_wsnp1_ignored"
        elif rn_active and rn["opcode"] == SNOOP_OPCODE and rn_hit_mask:
            snoop_path = "respdata_only"
            snoop_srcid = "nonzero" if rn["srcID"] != 0 else "all_zero"
            affected_idx = _lowest_set_index(rn_hit_mask)
            assert affected_idx is not None
            snoop_gate = (
                "data_wsnp1_applied"
                if pre_buffers[affected_idx].state_w_snpRsp
                else "data_wsnp0"
            )
        elif sn_active and sn["opcode"] == SNOOP_OPCODE and sn_hit_mask:
            snoop_path = "sndata_only"
            snoop_srcid = "nonzero" if sn["srcID"] != 0 else "all_zero"
            affected_idx = _lowest_set_index(sn_hit_mask)
            assert affected_idx is not None
            snoop_gate = (
                "data_wsnp1_applied"
                if pre_buffers[affected_idx].state_w_snpRsp
                else "data_wsnp0"
            )

        if snoop_path is not None:
            base["snoop_path"] = snoop_path
            base["snoop_opcode"] = "op1"
        elif (resp_active and resp["opcode"] != SNOOP_OPCODE) or (
            rn_active and rn["opcode"] != SNOOP_OPCODE and rn_hit_mask
        ) or (sn_active and sn["opcode"] != SNOOP_OPCODE and sn_hit_mask):
            base["snoop_opcode"] = "op0"
        if snoop_srcid is not None:
            base["snoop_srcid"] = snoop_srcid
        if snoop_gate is not None:
            base["snoop_gate"] = snoop_gate
        if affected_idx is not None and not (
            snoop_gate in ("combo_wsnp1_ignored", "resp_wsnp1_ignored")
        ):
            post_buf = post_buffers[affected_idx]
            snp_vec = post_buf.task["snpVec_0"]
            if snapshot.task_valid == 1 and snapshot.task.get("bufID") == affected_idx:
                snp_vec = snapshot.task["snpVec_0"]
            base["snoop_snpvec"] = "kept_1" if snp_vec else "cleared_0"
            base["snoop_wsnprsp"] = (
                "ready" if post_buf.state_w_snpRsp else "pending"
            )

        if combo_requested and resp_candidates_mask and rn["srcID"] != 0 and resp["srcID"] != 0:
            base["snoop_prio"] = "combo_and_srcids"
        elif (
            rn_active
            and rn["opcode"] != SNOOP_OPCODE
            and sn_active
            and sn["opcode"] == SNOOP_OPCODE
            and bool(rn_hit_mask & sn_hit_mask)
        ):
            base["snoop_prio"] = "rn_non1_blocks_sn1"
            base["same_snoop_block"] = "rn_non1_blocks_sn1"

        snoop_multi_values: list[str] = []
        if (
            snoop_path in ("resp_only", "resp_and_respdata")
            and _popcount(resp_candidates_mask) >= 2
        ):
            snoop_multi_values.append("lowest_index_only")
        if (
            (rn_active and rn["opcode"] == SNOOP_OPCODE and _popcount(rn_hit_mask) >= 2)
            or (sn_active and sn["opcode"] == SNOOP_OPCODE and _popcount(sn_hit_mask) >= 2)
        ):
            snoop_multi_values.append("broadcast_all_matching")
        if sn_active and sn["opcode"] == SNOOP_OPCODE and sn_nonstash_mask:
            snoop_multi_values.append("nonstash_skipped_sn")
        if snoop_multi_values:
            base["snoop_multi"] = snoop_multi_values[0]
            for value in snoop_multi_values[1:]:
                add_extra(snoop_multi=value)

        post_states: set[str] = set()
        for buf in post_buffers:
            if not buf.valid:
                continue
            if _is_eligible(buf):
                post_states.add(
                    "eligible_replsnp_ready"
                    if buf.task["replSnp"]
                    else "eligible_data_only"
                )
            elif buf.state_w_datRsp and buf.state_s_refill:
                post_states.add("already_srefill")
            elif (
                buf.state_w_datRsp
                and buf.task["replSnp"]
                and not buf.state_w_snpRsp
            ):
                post_states.add("replsnp_wsnp0")
            else:
                post_states.add("data_incomplete")
        if not any(buf.valid for buf in post_buffers):
            elig_state = "no_valid"
        elif "eligible_data_only" in post_states:
            elig_state = "eligible_data_only"
        elif "eligible_replsnp_ready" in post_states:
            elig_state = "eligible_replsnp_ready"
        elif "already_srefill" in post_states:
            elig_state = "already_srefill"
        elif "replsnp_wsnp0" in post_states:
            elig_state = "replsnp_wsnp0"
        else:
            elig_state = "data_incomplete"
        base["elig_state"] = elig_state
        base["elig_task_valid"] = (
            "valid_selected" if snapshot.task_valid == 1 else "invalid_quiet"
        )
        if (
            post_eligible == 0
            and snapshot.task_valid == 0
            and _task_all_zero(snapshot)
        ):
            base["elig_empty_zero"] = 1

        rr_candidates = pre_rr & pre_pending & pre_eligible
        rr_choice = rr_candidates & -rr_candidates if rr_candidates else 0
        rr_intersect = bool(rr_choice and (rr_choice & pre_eligible))
        if pre_eligible == 0:
            arb_case = None
        elif self.prev_pre_eligible == 0:
            arb_case = "reselect_after_empty"
        elif pre_eligible & self.last_new_eligible:
            arb_case = "new_eligible_joined"
        elif _popcount(pre_eligible) == 1:
            arb_case = "single_eligible"
        elif rr_intersect:
            arb_case = "rr_intersect_selected"
        else:
            arb_case = "fallback_lowest"
        if arb_case is not None:
            base["arb_case"] = arb_case
            base["arb_ready"] = "ready1" if task_ready else "ready0"
            base["arb_refill_advance"] = (
                "mask_advances_on_ready1"
                if task_ready
                else "mask_advances_on_ready0"
            )
        if snapshot.task_valid == 1:
            slot = snapshot.task.get("bufID", -1)
            if 0 <= slot < NUM_BUFFERS:
                base["arb_slot"] = slot

        once_events: list[tuple[str, str | None]] = []
        if reissue_handshake:
            once_events.append(("realloc_reissue", "issue_count_checked"))
        if pre_task_valid and task_ready:
            if _popcount(pre_eligible) == 1:
                once_events.append(("handshake_single", "issue_count_checked"))
            else:
                once_events.append(("handshake_multi", "issue_count_checked"))
        elif pre_task_valid and not task_ready and pre_chosen_idx is not None:
            if _popcount(pre_eligible) == 1:
                if post_chosen_idx == pre_chosen_idx:
                    once_events.append(("ready0_single_stable", None))
            elif post_chosen_idx != pre_chosen_idx:
                once_events.append(("ready0_multi_select_change", None))
        if handshake and pre_chosen_idx is not None and pre_buffers[
            pre_chosen_idx
        ].state_s_refill == 0:
            if not any(event[1] == "issue_count_checked" for event in once_events):
                once_events.append(("handshake_single", "issue_count_checked"))
        if pre_chosen_idx is not None:
            for index, buf in enumerate(pre_buffers):
                if (
                    buf.state_s_refill
                    and index != pre_chosen_idx
                    and not (alloc_active and insert_idx == index)
                ):
                    once_events.append((None, "no_repeat_until_realloc"))
                    break
        if once_events:
            first_event, first_outcome = once_events[0]
            if first_event is not None:
                base["once_event"] = first_event
            if first_outcome is not None:
                base["once_outcome"] = first_outcome
            for event, outcome in once_events[1:]:
                if event is not None:
                    add_extra(once_event=event)
                if outcome is not None:
                    add_extra(once_outcome=outcome)

        idle_cases: list[str] = []
        if read_active:
            base["read_kind"] = (
                "valid_slot" if pre_buffers[read_id].valid else "invalid_slot"
            )
            base["read_index"] = read_id
            if (
                alloc_active
                and insert_idx == read_id
                and not pre_buffers[read_id].valid
            ):
                base["read_same_cycle"] = "alloc_same_index"
                base["same_read_alloc"] = "read_alloc_same_invalid"
            elif pre_buffers[read_id].valid and (
                rn_hit[read_id]
                or sn_hit[read_id]
                or bypass_hit[read_id]
            ):
                base["read_same_cycle"] = "resp_same_index"
                if rn_hit[read_id]:
                    base["same_read_resp"] = "read_rn"
                    base["same_cancel_resp"] = "cancel_with_rn"
                elif sn_hit[read_id]:
                    base["same_read_resp"] = "read_sn"
                    base["same_cancel_resp"] = "cancel_with_sn"
                else:
                    base["same_read_resp"] = "read_bypass"
            if pre_buffers[read_id].valid:
                if snapshot.refill[read_id].valid == 0:
                    base["read_effect"] = "valid_cleared"
                if (
                    snapshot.data0 == pre_buffers[read_id].data0
                    and snapshot.data1 == pre_buffers[read_id].data1
                ):
                    add_extra(read_effect="data_retained")
            else:
                if (
                    snapshot.data0 == post_buffers[read_id].data0
                    and snapshot.data1 == post_buffers[read_id].data1
                ):
                    idle_cases.append("invalid_slot_residual")
            self.read_has_been_issued = True
        else:
            if (
                not self.read_has_been_issued
                and post_rid == 0
                and snapshot.data0 == 0
                and snapshot.data1 == 0
                and post_buffers[0].data0 == 0
                and post_buffers[0].data1 == 0
            ):
                idle_cases.append("reset_zero")
            if (
                self.read_has_been_issued
                and post_rid == pre_rid
                and snapshot.data0 == post_buffers[post_rid].data0
                and snapshot.data1 == post_buffers[post_rid].data1
            ):
                idle_cases.append("hold_last_index")
            if (
                (rn_hit_mask | sn_hit_mask | bypass_hit_mask) & (1 << post_rid)
            ) and (
                snapshot.data0 == post_buffers[post_rid].data0
                and snapshot.data1 == post_buffers[post_rid].data1
            ):
                idle_cases.append("resp_update_follows")
        if idle_cases:
            base["idle_case"] = idle_cases[0]
            for value in idle_cases[1:]:
                add_extra(idle_case=value)

        cancel_cases: list[tuple[str, str]] = []
        cancel_effects: list[str] = []
        for index, buf in enumerate(pre_buffers):
            if not buf.valid:
                continue
            same_cycle = (
                "cancel_with_rn"
                if rn_hit[index]
                else (
                    "cancel_with_sn"
                    if sn_active and ((sn_match_mask >> index) & 1)
                    else "cancel_alone"
                )
            )
            if _cancel_condition(buf):
                cancel_cases.append(("cancel_applied", same_cycle))
                if snapshot.refill[index].valid == 0:
                    cancel_effects.append("only_valid_cleared")
                if (
                    snapshot.refill[index].set == buf.task["set"]
                    and snapshot.refill[index].tag == buf.task["tag"]
                    and snapshot.refill[index].reqID == buf.task["reqID"]
                ):
                    cancel_effects.append("fields_retained")
            else:
                keep = None
                if buf.task["chiOpcode"] == STASH_REFILL_OPCODE:
                    keep = "keep_stash"
                elif buf.isWrite:
                    keep = "keep_iswrite"
                elif buf.beat0 or buf.beat1:
                    keep = "keep_beatvalid"
                elif buf.state_w_datRsp:
                    keep = "keep_wdatrsp"
                if keep is not None and same_cycle == "cancel_alone":
                    cancel_cases.append((keep, "cancel_alone"))
                if (
                    buf.state_w_datRsp
                    and keep != "keep_wdatrsp"
                    and same_cycle == "cancel_alone"
                ):
                    cancel_cases.append(("keep_wdatrsp", "cancel_alone"))
        if cancel_cases:
            base["cancel_case"], base["cancel_same_cycle"] = cancel_cases[0]
            for case, same_cycle in cancel_cases[1:]:
                add_extra(cancel_case=case, cancel_same_cycle=same_cycle)
        if cancel_effects:
            base["cancel_effect"] = cancel_effects[0]
            for effect in cancel_effects[1:]:
                add_extra(cancel_effect=effect)
        for case, same_cycle in cancel_cases:
            if case == "cancel_applied" and same_cycle == "cancel_with_rn":
                base["same_cancel_resp"] = "cancel_with_rn"
            if case == "cancel_applied" and same_cycle == "cancel_with_sn":
                base["same_cancel_resp"] = "cancel_with_sn"

        info_events: list[tuple[str, int]] = []
        if alloc_applied and insert_idx is not None:
            info_events.append(("alloc_update", insert_idx))
            if (self.ever_allocated_mask >> insert_idx) & 1:
                info_events.append(("reuse_update", insert_idx))
        for index, buf in enumerate(pre_buffers):
            if not buf.valid:
                continue
            if read_active and read_id == index:
                info_events.append(("read_hold", index))
            elif _cancel_condition(buf):
                info_events.append(("cancel_hold", index))
            elif rn_hit[index] or sn_hit[index]:
                resp_val = rn["resp"] if rn_hit[index] else sn["resp"]
                if buf.isWrite and resp_val == 0:
                    info_events.append(("release_hold", index))
        unique_info: list[tuple[str, int]] = []
        for event in info_events:
            if event not in unique_info:
                unique_info.append(event)
        if unique_info:
            base["info_event"], base["info_slot"] = unique_info[0]
            base["info_field"] = "valid"
            for event, slot in unique_info[1:]:
                add_extra(info_event=event, info_slot=slot)
            for field_name in ("set", "tag", "reqid"):
                add_extra(info_field=field_name)

        quiet_state_kept = bool(
            not any_input_event
            and actual_rows == pre_rows
            and any(buf.valid and not _cancel_condition(buf) for buf in pre_buffers)
        )
        if quiet_state_kept:
            self.quiet_cycles += 1
        else:
            self.quiet_cycles = 0

        ready0_single_stable = bool(
            pre_task_valid
            and task_ready == 0
            and _popcount(pre_eligible) == 1
            and post_chosen_idx == pre_chosen_idx
            and snapshot.task_valid == 1
            and snapshot.task.get("bufID") == pre_chosen_idx
            and quiet_state_kept
        )
        ready0_multi_changes = bool(
            pre_task_valid
            and task_ready == 0
            and _popcount(pre_eligible) > 1
            and post_chosen_idx != pre_chosen_idx
            and quiet_state_kept
        )
        idle_two_cycles = bool(self.quiet_cycles >= 2 and quiet_state_kept)
        autonomous_cancel = bool(
            not any_input_event
            and task_ready == 0
            and any(_cancel_condition(buf) for buf in pre_buffers)
        )

        hold_entries: list[tuple[str, str]] = []
        if idle_two_cycles:
            hold_entries.append(("idle_two_cycles", "state_kept"))
        if ready0_single_stable:
            hold_entries.append(("ready0_single_stable", "state_kept"))
        if ready0_multi_changes:
            hold_entries.append(("ready0_multi_changes", "state_kept"))
        if autonomous_cancel:
            hold_entries.append(("autonomous_cancel", "cancel_only_valid"))
        if hold_entries:
            first_case, first_effect = hold_entries[0]
            base["hold_case"] = first_case
            base["hold_effect"] = first_effect
            for case, effect in hold_entries[1:]:
                add_extra(hold_case=case, hold_effect=effect)

        if cancel_cases:
            cancel_with_rn = any(
                case == "cancel_applied" and same == "cancel_with_rn"
                for case, same in cancel_cases
            )
            cancel_with_sn = any(
                case == "cancel_applied" and same == "cancel_with_sn"
                for case, same in cancel_cases
            )
            if cancel_with_rn:
                base["same_cancel_resp"] = "cancel_with_rn"
            if cancel_with_sn:
                base["same_cancel_resp"] = "cancel_with_sn"

        if (
            rn_hit_mask
            and sn_hit_mask
            and bypass_hit_mask
            and (rn_hit_mask & sn_hit_mask & bypass_hit_mask)
        ):
            base["same_resp_prio"] = "rn_sn_bypass_all"

        self.prev_pre_eligible = pre_eligible
        self.last_new_eligible = post_eligible & ~pre_eligible
        self.last_snapshot = snapshot
        self._emit(base, extras)
