"""Independent field comparison, obligation tracking and coverage sampling.

`EnvChecker` uses Toffee's direct `Scoreboard.check(expected=..., actual=...)`
for payload comparisons. Expected values come from the test/model input
history; this module never reads DUT internals or derives expected from actual.
The same single checker consumption path classifies each already-compared
observation into the formal functional coverage groups in `coverage.py`,
using only captured snapshots and the checker's independent input-history
ledger.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from toffee import Scoreboard

from .monitor import (
    CycleSnapshot,
    MdpTrainSnapshot,
    QueryBits,
    RollbackSnapshot,
)

ROLLBACK_REQUIRED_FIELDS = frozenset(
    {
        "valid",
        "ftqIdx_flag",
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "robIdx_flag",
        "robIdx_value",
        "robIdx_isFormer",
        "stFtqIdx_flag",
        "stFtqIdx_value",
        "stFtqOffset",
        "stIsRVC",
    }
)

MDP_TRAIN_REQUIRED_FIELDS = frozenset(
    {
        "valid",
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "stFtqIdx_value",
        "stFtqOffset",
        "stIsRVC",
    }
)

ROLLBACK_RESPONSE_TICKS = 8
PERF_DELAY_TICKS = 4
POOL_SIZE = 56
ROLLBACK_GROUP_SIZE = 8


def rollback_actual_dict(snapshot: RollbackSnapshot) -> dict[str, int]:
    bits = snapshot.bits
    return {
        "valid": snapshot.valid,
        "ftqIdx_flag": bits.ftq_idx.flag,
        "ftqIdx_value": bits.ftq_idx.value,
        "ftqOffset": bits.ftq_offset,
        "isRVC": bits.is_rvc,
        "robIdx_flag": bits.rob_idx.flag,
        "robIdx_value": bits.rob_idx.value,
        "robIdx_isFormer": bits.rob_idx.is_former,
        "stFtqIdx_flag": bits.st_ftq_idx.flag,
        "stFtqIdx_value": bits.st_ftq_idx.value,
        "stFtqOffset": bits.st_ftq_offset,
        "stIsRVC": bits.st_is_rvc,
    }


def mdp_train_actual_dict(snapshot: MdpTrainSnapshot) -> dict[str, int]:
    bits = snapshot.bits
    return {
        "valid": snapshot.valid,
        "ftqIdx_value": bits.ftq_idx_value,
        "ftqOffset": bits.ftq_offset,
        "isRVC": bits.is_rvc,
        "stFtqIdx_value": bits.st_ftq_idx_value,
        "stFtqOffset": bits.st_ftq_offset,
        "stIsRVC": bits.st_is_rvc,
    }


def _rollback_projection(snapshot: RollbackSnapshot) -> dict[str, int]:
    bits = snapshot.bits
    return {
        "ftqIdx_value": bits.ftq_idx.value,
        "ftqOffset": bits.ftq_offset,
        "isRVC": bits.is_rvc,
        "stFtqIdx_value": bits.st_ftq_idx.value,
        "stFtqOffset": bits.st_ftq_offset,
        "stIsRVC": bits.st_is_rvc,
    }


def _expected_rollback(expected: Mapping[str, Any] | None) -> dict[str, int]:
    if expected is None:
        return {"valid": 0}
    if not isinstance(expected, Mapping):
        raise TypeError(
            f"expected rollback must be a mapping or None, got {type(expected).__name__}"
        )
    if "valid" not in expected:
        raise ValueError("expected rollback must explicitly declare valid")
    valid = expected["valid"]
    if valid == 0:
        return {"valid": 0}
    if valid != 1:
        raise ValueError(f"expected rollback valid must be 0 or 1, got {valid!r}")
    keys = set(expected)
    missing = sorted(ROLLBACK_REQUIRED_FIELDS - keys)
    extra = sorted(keys - ROLLBACK_REQUIRED_FIELDS)
    if missing or extra:
        raise ValueError(
            f"expected rollback field set mismatch: missing={missing}, extra={extra}"
        )
    return {name: int(expected[name]) for name in ROLLBACK_REQUIRED_FIELDS}


def _expected_mdp_train(expected: Mapping[str, Any] | None) -> dict[str, int]:
    if expected is None:
        return {"valid": 0}
    if not isinstance(expected, Mapping):
        raise TypeError(
            f"expected mdpTrain must be a mapping or None, got {type(expected).__name__}"
        )
    if "valid" not in expected:
        raise ValueError("expected mdpTrain must explicitly declare valid")
    valid = expected["valid"]
    if valid == 0:
        return {"valid": 0}
    if valid != 1:
        raise ValueError(f"expected mdpTrain valid must be 0 or 1, got {valid!r}")
    keys = set(expected)
    missing = sorted(MDP_TRAIN_REQUIRED_FIELDS - keys)
    extra = sorted(keys - MDP_TRAIN_REQUIRED_FIELDS)
    if missing or extra:
        raise ValueError(
            f"expected mdpTrain field set mismatch: missing={missing}, extra={extra}"
        )
    return {name: int(expected[name]) for name in MDP_TRAIN_REQUIRED_FIELDS}


# ---------------------------------------------------------------------------
# Independent input-history helpers (candidate inferred rules from the specs)
# ---------------------------------------------------------------------------


def _sq_key(ptr: Any) -> int:
    return (ptr.first_flag << 7) | (ptr.second_flag << 6) | ptr.value


def _sq_is_before(left: Any, right: Any) -> bool:
    diff = (_sq_key(right) - _sq_key(left)) & 0xFF
    return 0 < diff < 128


def _sq_is_not_before(left: Any, right: Any) -> bool:
    return not _sq_is_before(left, right)


def _rob_before_slot(left: Any, right: Any) -> bool:
    if left.flag == right.flag:
        return left.value < right.value
    return left.value >= right.value


def _rob_older(left: Any, right: Any) -> bool:
    if _rob_before_slot(left, right):
        return True
    if _rob_before_slot(right, left):
        return False
    return left.is_former == 1 and right.is_former == 0


def _redirect_flushes(load_rob: Any, redirect: Any) -> bool:
    if not redirect.valid:
        return False
    r = redirect.rob_idx
    if load_rob.flag == r.flag and load_rob.value == r.value:
        if redirect.level == 1 and load_rob.is_former == r.is_former:
            return True
        return load_rob.is_former == 0 and r.is_former == 1
    return _rob_before_slot(r, load_rob)


def _partial_paddr_match(load_paddr: int, store_paddr: int, wlineflag: int) -> bool:
    lp = (load_paddr >> 4) & 0xFFFFFF
    sp = (store_paddr >> 4) & 0xFFFFFF
    if (lp >> 2) != (sp >> 2):
        return False
    if wlineflag == 1:
        return True
    return (lp & 0x3) == (sp & 0x3)


def _mask_overlap(load_mask: int, store_mask: int) -> bool:
    return (load_mask & store_mask) != 0


@dataclass
class _QueryRecord:
    accepted_tick: int
    lane: int
    alloc_seq: int
    bits: QueryBits
    active: bool = True
    released_tick: int | None = None
    release_causes: tuple[str, ...] = ()


class EnvChecker:
    """Direct-scoreboard field checker plus per-cycle obligation ledger."""

    def __init__(self, coverage: Any = None, *, max_differences: int = 20) -> None:
        self.scoreboard = Scoreboard(
            "LoadQueueRAW.env", max_differences=max_differences
        )
        self.coverage = coverage
        self._snapshots: list[CycleSnapshot] = []
        self._snapshots_by_tick: dict[int, CycleSnapshot] = {}
        self._observed_rollbacks: list[tuple[int, int]] = []
        self._checked_rollbacks: set[tuple[int, int]] = set()
        self._observed_mdp: list[int] = []
        self._checked_mdp: set[int] = set()
        self._cycle_count = 0

        # Independent input-history ledger and coverage bookkeeping.
        self._records: list[_QueryRecord] = []
        self._active_records: list[_QueryRecord] = []
        self._lane_accepts: dict[tuple[int, int], _QueryRecord] = {}
        self._released_records: list[_QueryRecord] = []
        self._release_events: dict[int, list[tuple[_QueryRecord, tuple[str, ...]]]] = (
            defaultdict(list)
        )
        self._revoke_events: dict[int, dict[str, Any]] = {}
        self._ptr_events: dict[int, dict[str, Any]] = {}
        self._reset_events: dict[int, bool] = {}
        self._in_reset = False
        self._last_reset_release_tick: int | None = None
        self._warmup_until_tick: int | None = None
        self._last_reset_had_allocated = False
        self._pre_reset_records: list[_QueryRecord] = []
        self._prev_sq_ptr: Any = None
        self._prev_lq_full: int | None = None
        self._stalled_keys: set[tuple[Any, ...]] = set()
        self._since_reset_release = False
        self._since_reset_revoke_release = False
        self._revoke_release_ticks: list[int] = []
        self._checked_ports_by_tick: dict[int, set[int]] = defaultdict(set)
        self._expected_valid_by_tick: dict[int, dict[int, int]] = defaultdict(dict)
        self._expected_by_tick: dict[int, dict[int, dict[str, int]]] = defaultdict(dict)
        self._sampled_snapshots: set[int] = set()
        self._sampled_store_responses: set[tuple[int, int]] = set()
        self._paired_store_ticks: set[tuple[int, int]] = set()
        self._perf_sampled: set[int] = set()
        self._redirect_sampled: set[int] = set()
        self._revoke_sampled: set[int] = set()
        self._release_sampled: set[int] = set()
        self._empty_bubble_sampled: set[int] = set()
        self._order_two_port_sampled: set[int] = set()

    @property
    def snapshots(self) -> tuple[CycleSnapshot, ...]:
        return tuple(self._snapshots)

    @property
    def cycle_count(self) -> int:
        return self._cycle_count

    def on_snapshot(self, snapshot: CycleSnapshot) -> None:
        """Record one per-cycle snapshot and check structural invariants."""

        self._snapshots.append(snapshot)
        self._snapshots_by_tick[snapshot.tick] = snapshot
        self._cycle_count += 1
        r0, r1 = snapshot.rollback
        mdp = snapshot.mdp_train
        any_valid = bool(r0.valid or r1.valid)
        if bool(mdp.valid) != any_valid:
            raise AssertionError(
                f"tick={snapshot.tick}: io_mdpTrain_valid={mdp.valid} but "
                f"io_rollback_0_valid={r0.valid}, io_rollback_1_valid={r1.valid}"
            )
        if r0.valid:
            self._observed_rollbacks.append((snapshot.tick, 0))
        if r1.valid:
            self._observed_rollbacks.append((snapshot.tick, 1))
        if mdp.valid:
            self._observed_mdp.append(snapshot.tick)
            valid_ports = [
                port for port, snap in enumerate(snapshot.rollback) if snap.valid
            ]
            actual_projection = {
                key: value
                for key, value in mdp_train_actual_dict(mdp).items()
                if key != "valid"
            }
            if len(valid_ports) == 1:
                expected_projection = _rollback_projection(
                    snapshot.rollback[valid_ports[0]]
                )
                if actual_projection != expected_projection:
                    raise AssertionError(
                        f"tick={snapshot.tick}: mdpTrain fields {actual_projection} do not match "
                        f"the only valid rollback port {valid_ports[0]}: {expected_projection}"
                    )
            elif len(valid_ports) == 2:
                projections = [
                    _rollback_projection(snapshot.rollback[port])
                    for port in valid_ports
                ]
                if actual_projection not in projections:
                    raise AssertionError(
                        f"tick={snapshot.tick}: mdpTrain fields {actual_projection} match neither "
                        f"valid rollback port projection: {projections}"
                    )
        self._update_ledger(snapshot)

    # -- independent input-history ledger ---------------------------------
    def _active_records_at(self, tick: int) -> list[_QueryRecord]:
        return [
            rec
            for rec in self._records
            if rec.accepted_tick <= tick
            and (rec.released_tick is None or rec.released_tick > tick)
        ]

    def _release_record(
        self, rec: _QueryRecord, tick: int, causes: tuple[str, ...]
    ) -> None:
        if not rec.active:
            return
        rec.active = False
        rec.released_tick = tick
        rec.release_causes = causes
        if rec in self._active_records:
            self._active_records.remove(rec)
        self._released_records.append(rec)
        self._release_events[tick].append((rec, causes))
        self._since_reset_release = True
        if "revoke" in causes:
            self._since_reset_revoke_release = True
            self._revoke_release_ticks.append(tick)

    def _update_ledger(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        if snapshot.reset == 1:
            if not self._in_reset:
                self._in_reset = True
                had = bool(self._active_records)
                self._reset_events[tick] = had
                self._last_reset_had_allocated = had
                if had:
                    self._pre_reset_records.extend(self._active_records)
                for rec in list(self._active_records):
                    self._release_record(rec, tick, ("reset",))
                self._active_records.clear()
                self._stalled_keys.clear()
                self._since_reset_release = False
                self._since_reset_revoke_release = False
                self._revoke_release_ticks.clear()
                self._last_reset_release_tick = None
                self._warmup_until_tick = None
            return
        if self._in_reset:
            self._in_reset = False
            self._last_reset_release_tick = tick
            self._warmup_until_tick = tick + 8

        causes_by_seq: dict[int, set[str]] = defaultdict(set)
        active_now = list(self._active_records)
        for rec in active_now:
            if _sq_is_not_before(snapshot.sq_ptr, rec.bits.sq_idx):
                causes_by_seq[rec.alloc_seq].add("ptr")
        if snapshot.redirect.valid:
            for rec in active_now:
                if _redirect_flushes(rec.bits.rob_idx, snapshot.redirect):
                    causes_by_seq[rec.alloc_seq].add("redirect")

        revoke_event: dict[str, Any] = {
            "last_hits": 0,
            "lastlast_hits": 0,
            "both_hits": 0,
            "released": [],
            "last_bits": 0,
            "lastlast_bits": 0,
        }
        any_revoke_bits = False
        for lane in range(3):
            q = snapshot.query[lane]
            last_bit = q.revoke_last_cycle
            lastlast_bit = q.revoke_last_last_cycle
            if not (last_bit or lastlast_bit):
                continue
            any_revoke_bits = True
            revoke_event["last_bits"] += int(bool(last_bit))
            revoke_event["lastlast_bits"] += int(bool(lastlast_bit))
            target_last = self._lane_accepts.get((lane, tick - 2))
            target_lastlast = self._lane_accepts.get((lane, tick - 4))
            last_hit = bool(last_bit and target_last is not None and target_last.active)
            lastlast_hit = bool(
                lastlast_bit and target_lastlast is not None and target_lastlast.active
            )
            if last_hit:
                revoke_event["last_hits"] += 1
                causes_by_seq[target_last.alloc_seq].add("revoke")
                revoke_event["released"].append(target_last)
            if lastlast_hit:
                revoke_event["lastlast_hits"] += 1
                causes_by_seq[target_lastlast.alloc_seq].add("revoke")
                revoke_event["released"].append(target_lastlast)
            if last_bit and lastlast_bit and last_hit and lastlast_hit:
                revoke_event["both_hits"] += 1
        if any_revoke_bits:
            self._revoke_events[tick] = revoke_event

        rec_by_seq = {rec.alloc_seq: rec for rec in active_now}
        for seq, causes in causes_by_seq.items():
            if causes:
                self._release_record(
                    rec_by_seq[seq], tick, tuple(sorted(causes))
                )

        ptr_event: dict[str, Any] = {"changed": False, "wraps": []}
        if self._prev_sq_ptr is not None:
            prev = self._prev_sq_ptr
            cur = snapshot.sq_ptr
            if (
                prev.first_flag,
                prev.second_flag,
                prev.value,
            ) != (
                cur.first_flag,
                cur.second_flag,
                cur.value,
            ):
                ptr_event["changed"] = True
                prev_key = _sq_key(prev)
                cur_key = _sq_key(cur)
                if cur_key > prev_key:
                    if prev_key <= 63 and cur_key >= 64:
                        ptr_event["wraps"].append("63_64")
                    if prev_key <= 127 and cur_key >= 128:
                        ptr_event["wraps"].append("127_128")
        self._prev_sq_ptr = snapshot.sq_ptr
        if ptr_event["changed"]:
            self._ptr_events[tick] = ptr_event

        for lane in range(3):
            q = snapshot.query[lane]
            if q.req_valid == 1:
                flushed = snapshot.redirect.valid and _redirect_flushes(
                    q.bits.rob_idx, snapshot.redirect
                )
                needs = _sq_is_before(snapshot.sq_ptr, q.bits.sq_idx) and not flushed
                key = self._query_key(lane, q.bits)
                if needs and q.req_ready == 0:
                    self._stalled_keys.add(key)
                if q.req_ready == 1 and needs:
                    rec = _QueryRecord(
                        accepted_tick=tick,
                        lane=lane,
                        alloc_seq=len(self._records),
                        bits=q.bits,
                    )
                    self._records.append(rec)
                    self._active_records.append(rec)
                    self._lane_accepts[(lane, tick)] = rec
                    self._stalled_keys.discard(key)
        self._prev_lq_full = snapshot.lq_full

    @staticmethod
    def _query_key(lane: int, bits: QueryBits) -> tuple[Any, ...]:
        return (
            lane,
            bits.rob_idx.flag,
            bits.rob_idx.value,
            bits.rob_idx.is_former,
            bits.paddr,
            bits.sq_idx.first_flag,
            bits.sq_idx.second_flag,
            bits.sq_idx.value,
            bits.mask,
            bits.is_rvc,
            bits.ftq_ptr.flag,
            bits.ftq_ptr.value,
            bits.ftq_offset,
        )

    # -- public comparison API --------------------------------------------
    def check_rollback(
        self,
        port: int,
        expected: Mapping[str, Any] | None,
        actual: RollbackSnapshot,
    ) -> None:
        """Compare one port's rollback against independent expected fields."""

        if port not in (0, 1):
            raise ValueError(f"rollback port must be 0 or 1, got {port!r}")
        expected_dict = _expected_rollback(expected)
        if expected_dict == {"valid": 0}:
            actual_dict = {"valid": actual.valid}
        else:
            actual_dict = rollback_actual_dict(actual)
        self.scoreboard.check(expected=expected_dict, actual=actual_dict)
        if expected_dict.get("valid") == 1:
            self._checked_rollbacks.add((actual.tick, port))
        tick = actual.tick
        self._expected_valid_by_tick[tick][port] = (
            1 if expected_dict.get("valid") == 1 else 0
        )
        self._expected_by_tick[tick][port] = dict(expected_dict)
        self._checked_ports_by_tick[tick].add(port)
        self._sample_store_response(tick, port, expected_dict, actual)
        if {0, 1} <= self._checked_ports_by_tick[tick]:
            self._sample_checked_snapshot(tick)

    def check_mdp_train(
        self,
        expected: Mapping[str, Any] | None,
        actual: MdpTrainSnapshot,
    ) -> None:
        """Compare mdpTrain against independent expected fields."""

        expected_dict = _expected_mdp_train(expected)
        if expected_dict == {"valid": 0}:
            actual_dict = {"valid": actual.valid}
        else:
            actual_dict = mdp_train_actual_dict(actual)
        self.scoreboard.check(expected=expected_dict, actual=actual_dict)
        if expected_dict.get("valid") == 1:
            self._checked_mdp.add(actual.tick)
        self._sample_mdp_train(expected_dict, actual)

    def check_no_rollback(
        self, snapshot: CycleSnapshot, ports: tuple[int, ...] = (0, 1)
    ) -> None:
        for port in ports:
            self.check_rollback(port, None, snapshot.rollback[port])

    def check_perf_snapshot(
        self, snapshot: CycleSnapshot, expected_0: int, expected_1: int
    ) -> None:
        actual_0 = snapshot.perf.perf_0
        actual_1 = snapshot.perf.perf_1
        if actual_0 != expected_0:
            raise AssertionError(
                f"tick={snapshot.tick}: perf_0={actual_0} expected={expected_0}"
            )
        if actual_1 != expected_1:
            raise AssertionError(
                f"tick={snapshot.tick}: perf_1={actual_1} expected={expected_1}"
            )
        if (actual_0 >> 2) != 0:
            raise AssertionError(
                f"tick={snapshot.tick}: perf_0 high bits not zero: {actual_0:#x}"
            )
        if (actual_1 >> 1) != 0:
            raise AssertionError(
                f"tick={snapshot.tick}: perf_1 high bits not zero: {actual_1:#x}"
            )
        self._sample_perf_snapshot(snapshot, expected_0, expected_1)

    def finish_check(self) -> dict[str, Any]:
        """Verify every observed valid event was explicitly checked."""

        unchecked_rollbacks = [
            item for item in self._observed_rollbacks if item not in self._checked_rollbacks
        ]
        unchecked_mdp = [
            tick for tick in self._observed_mdp if tick not in self._checked_mdp
        ]
        if unchecked_rollbacks:
            raise AssertionError(
                "unchecked valid rollback observations remain at (tick, port): "
                f"{unchecked_rollbacks}"
            )
        if unchecked_mdp:
            raise AssertionError(
                f"unchecked valid mdpTrain observations remain at tick(s): {unchecked_mdp}"
            )
        return {
            "cycles": self._cycle_count,
            "observed_rollbacks": len(self._observed_rollbacks),
            "checked_rollbacks": len(self._checked_rollbacks),
            "observed_mdp_train": len(self._observed_mdp),
            "checked_mdp_train": len(self._checked_mdp),
            "scoreboard": self.scoreboard.status,
        }


    # -- formal coverage sampling (after independent comparison) -----------
    def _sample_checked_snapshot(self, tick: int) -> None:
        if self.coverage is None or tick in self._sampled_snapshots:
            return
        snapshot = self._snapshots_by_tick.get(tick)
        if snapshot is None:
            return
        self._sampled_snapshots.add(tick)

        if snapshot.reset == 1:
            if self._reset_events.get(tick) is False:
                self.coverage.sample_reset(reset_case=0)
            return

        r0, r1 = snapshot.rollback
        ports_bits = (r0.valid, r1.valid)
        port_code = {
            (0, 0): 0,
            (1, 0): 1,
            (0, 1): 2,
            (1, 1): 3,
        }[ports_bits]
        self.coverage.sample_output(rollback_ports=port_code)

        expected_ports = self._expected_valid_by_tick.get(tick, {})
        any_expected_valid = any(v == 1 for v in expected_ports.values())
        if any_expected_valid:
            self.coverage.sample_output(rollback_case=0)
            if self._identity_distinguished(tick):
                self.coverage.sample_output(rollback_case=3)
        else:
            self.coverage.sample_output(rollback_case=2)
        prev_snap = self._snapshots_by_tick.get(tick - 2)
        next_snap = self._snapshots_by_tick.get(tick + 2)
        adjacent_valid = bool(
            (prev_snap is not None and any(r.valid for r in prev_snap.rollback))
            or (next_snap is not None and any(r.valid for r in next_snap.rollback))
        )
        if (r0.valid and r1.valid) or adjacent_valid:
            self.coverage.sample_output(rollback_case=1)

        self._sample_alloc_and_capacity(snapshot)
        self._sample_idle_case(snapshot)
        self._sample_redirect_snapshot(snapshot)
        self._sample_revoke_snapshot(snapshot)
        self._sample_release_snapshot(snapshot)
        self._sample_order_two_port(snapshot)
        if (
            tick not in self._empty_bubble_sampled
            and not r0.valid
            and not r1.valid
            and all(q.req_valid == 0 for q in snapshot.query)
            and all(s.valid == 0 for s in snapshot.store_in)
            and snapshot.redirect.valid == 0
        ):
            self._empty_bubble_sampled.add(tick)
            self.coverage.sample_pipeline(pipeline_case=6)

    def _identity_distinguished(self, tick: int) -> bool:
        for expected in self._expected_by_tick.get(tick, {}).values():
            if expected.get("valid") != 1:
                continue
            if (
                expected.get("ftqIdx_flag", 0)
                or expected.get("stFtqIdx_flag", 0)
                or expected.get("robIdx_flag", 0)
                or expected.get("ftqIdx_value", 0) != expected.get("stFtqIdx_value", 0)
                or expected.get("isRVC", 0) != expected.get("stIsRVC", 0)
            ):
                return True
        return False

    def _classify_alloc_lane(self, snapshot: CycleSnapshot, lane: int) -> tuple[int, bool, bool]:
        q = snapshot.query[lane]
        flushed = bool(
            snapshot.redirect.valid and _redirect_flushes(q.bits.rob_idx, snapshot.redirect)
        )
        needs = bool(
            _sq_is_before(snapshot.sq_ptr, q.bits.sq_idx) and not flushed
        )
        if q.req_valid == 0:
            return 0, False, False
        if flushed:
            return 4, False, True
        if needs and q.req_ready == 1:
            return 2, True, False
        if needs and q.req_ready == 0:
            return 3, True, False
        if q.req_ready == 1:
            return 1, False, False
        return 3, False, False

    def _sample_alloc_and_capacity(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        active_lanes = 0
        needs_lanes = 0
        for lane in range(3):
            outcome, needs, _flushed = self._classify_alloc_lane(snapshot, lane)
            q = snapshot.query[lane]
            if q.req_valid == 1:
                active_lanes += 1
                if needs:
                    needs_lanes += 1
                self.coverage.sample_alloc(alloc_outcome=outcome)
        if active_lanes == 0:
            self.coverage.sample_alloc(alloc_outcome=0)
        else:
            pack_code = {0: 0, 1: 1, 2: 2, 3: 3}[needs_lanes]
            self.coverage.sample_alloc(alloc_pack=pack_code)

        active_count = len(self._active_records_at(tick))
        free = max(0, POOL_SIZE - active_count)
        free_bucket = 0 if free == 0 else (1 if free == 1 else (2 if free == 2 else 3))
        self.coverage.sample_alloc(
            capacity_free=free_bucket, lqfull=snapshot.lq_full
        )

        overflow = any(
            snapshot.query[lane].req_valid == 1
            and snapshot.query[lane].req_ready == 0
            and self._classify_alloc_lane(snapshot, lane)[1]
            and snapshot.lq_full == 1
            for lane in range(3)
        )
        if overflow:
            self.coverage.sample_alloc(capacity_event=0)
        if self._is_recovery_tick(snapshot):
            self.coverage.sample_alloc(capacity_event=1)
            if self._since_reset_revoke_release and any(
                0 <= tick - rt <= 16 for rt in self._revoke_release_ticks
            ):
                self.coverage.sample_pipeline(revoke_case=4)

    def _is_recovery_tick(self, snapshot: CycleSnapshot) -> bool:
        tick = snapshot.tick
        prev = self._snapshots_by_tick.get(tick - 2)
        if prev is not None and prev.lq_full == 1 and snapshot.lq_full == 0:
            return True
        for lane in range(3):
            q = snapshot.query[lane]
            if q.req_valid != 1 or q.req_ready != 1:
                continue
            outcome, needs, _ = self._classify_alloc_lane(snapshot, lane)
            if not needs:
                continue
            key = self._query_key(lane, q.bits)
            for old in self._snapshots:
                if old.tick >= tick:
                    break
                oq = old.query[lane]
                if (
                    oq.req_valid == 1
                    and oq.req_ready == 0
                    and self._query_key(lane, oq.bits) == key
                ):
                    return True
        return False

    def _sample_idle_case(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        if any(r.valid for r in snapshot.rollback):
            return
        if any(q.req_valid for q in snapshot.query):
            return
        if any(s.valid for s in snapshot.store_in):
            return
        if snapshot.redirect.valid:
            return
        payload_nonzero = False
        for q in snapshot.query:
            b = q.bits
            if (
                b.paddr
                or b.mask
                or b.data_valid
                or b.is_rvc
                or b.ftq_offset
                or b.ftq_ptr.value
                or b.ftq_ptr.flag
                or b.rob_idx.value
                or b.rob_idx.flag
                or b.rob_idx.is_former
                or b.sq_idx.value
                or b.sq_idx.first_flag
                or b.sq_idx.second_flag
            ):
                payload_nonzero = True
        for s in snapshot.store_in:
            b = s.bits
            if (
                b.paddr
                or b.mask
                or b.tlb_miss
                or b.wlineflag
                or b.uop.is_rvc
                or b.uop.ftq_offset
                or b.uop.ftq_ptr.value
                or b.uop.ftq_ptr.flag
                or b.uop.rob_idx.value
                or b.uop.rob_idx.flag
                or b.uop.rob_idx.is_former
            ):
                payload_nonzero = True
        if (
            snapshot.redirect.level
            or snapshot.redirect.rob_idx.value
            or snapshot.redirect.rob_idx.flag
            or snapshot.redirect.rob_idx.is_former
        ):
            payload_nonzero = True
        if payload_nonzero:
            self.coverage.sample_output(idle_case=1)
            return
        if (
            self._last_reset_release_tick is not None
            and self._warmup_until_tick is not None
            and self._last_reset_release_tick <= tick <= self._warmup_until_tick
        ):
            self.coverage.sample_output(idle_case=3)
            return
        self.coverage.sample_output(idle_case=2)
        if not self._active_records_at(tick):
            self.coverage.sample_output(idle_case=0)

    def _sample_redirect_snapshot(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        if not snapshot.redirect.valid:
            return
        self.coverage.sample_pipeline(
            redirect_case=5 if snapshot.redirect.level == 0 else 6
        )
        if tick not in self._redirect_sampled:
            self._redirect_sampled.add(tick)
            prev = self._snapshots_by_tick.get(tick - 2)
            if prev is not None and prev.redirect.valid:
                self.coverage.sample_pipeline(redirect_case=7)
        for qt in (tick, tick - 2):
            qsnap = self._snapshots_by_tick.get(qt)
            if qsnap is None:
                continue
            for lane in range(3):
                q = qsnap.query[lane]
                if q.req_valid == 1 and q.req_ready == 1:
                    flushed = _redirect_flushes(q.bits.rob_idx, snapshot.redirect)
                    self.coverage.sample_pipeline(
                        redirect_case=0 if flushed else 1
                    )

    def _sample_revoke_snapshot(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        event = self._revoke_events.get(tick)
        if event is not None:
            if event["last_hits"] > 0:
                self.coverage.sample_pipeline(revoke_case=0)
            if event["lastlast_hits"] > 0:
                self.coverage.sample_pipeline(revoke_case=1)
            if event["both_hits"] > 0:
                self.coverage.sample_pipeline(revoke_case=2)

    def _sample_release_snapshot(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        events = self._release_events.get(tick)
        if events:
            causes = set()
            combined = False
            for _rec, rec_causes in events:
                causes.update(rec_causes)
                if len(rec_causes) >= 2:
                    combined = True
            if "ptr" in causes:
                self.coverage.sample_pipeline(drain_case=0)
            if "redirect" in causes:
                self.coverage.sample_pipeline(drain_case=1)
            if "revoke" in causes:
                self.coverage.sample_pipeline(drain_case=2)
            if combined:
                self.coverage.sample_pipeline(drain_case=3)
            ptr_event = self._ptr_events.get(tick)
            if ptr_event:
                for wrap in ptr_event["wraps"]:
                    if wrap == "63_64":
                        self.coverage.sample_pipeline(drain_case=4)
                    elif wrap == "127_128":
                        self.coverage.sample_pipeline(drain_case=5)

    @staticmethod
    def _load_identity(bits: Any) -> tuple[int, ...]:
        return (
            bits.ftq_idx.flag,
            bits.ftq_idx.value,
            bits.ftq_offset,
            bits.is_rvc,
            bits.rob_idx.flag,
            bits.rob_idx.value,
            bits.rob_idx.is_former,
        )

    def _sample_order_two_port(self, snapshot: CycleSnapshot) -> None:
        tick = snapshot.tick
        if tick in self._order_two_port_sampled:
            return
        if not (snapshot.rollback[0].valid and snapshot.rollback[1].valid):
            return
        expected = self._expected_valid_by_tick.get(tick, {})
        if expected.get(0) != 1 or expected.get(1) != 1:
            return
        if self._load_identity(snapshot.rollback[0].bits) != self._load_identity(
            snapshot.rollback[1].bits
        ):
            self._order_two_port_sampled.add(tick)
            self.coverage.sample_order(order_select=3)


    def _find_store_snapshot(self, response_tick: int, port: int) -> CycleSnapshot | None:
        candidate = self._snapshots_by_tick.get(
            response_tick - ROLLBACK_RESPONSE_TICKS
        )
        if candidate is not None and candidate.store_in[port].valid == 1:
            return candidate
        return None

    def _sample_store_response(
        self,
        response_tick: int,
        port: int,
        expected_dict: Mapping[str, int],
        actual: RollbackSnapshot,
    ) -> None:
        if self.coverage is None:
            return
        response_key = (response_tick, port)
        if response_key in self._sampled_store_responses:
            return
        self._sampled_store_responses.add(response_key)
        store_snap = self._find_store_snapshot(response_tick, port)
        if store_snap is None:
            return
        store_tick = store_snap.tick
        pair_key = (store_tick, port)
        if pair_key in self._paired_store_ticks:
            return
        self._paired_store_ticks.add(pair_key)
        store = store_snap.store_in[port].bits
        expected_valid = expected_dict.get("valid") == 1

        # Pipeline stimulus history class.
        if store.tlb_miss == 1:
            self.coverage.sample_pipeline(pipeline_case=5)
        else:
            same_cycle_accept = any(
                q.req_valid == 1 and q.req_ready == 1 for q in store_snap.query
            )
            prev_snap = self._snapshots_by_tick.get(store_tick - 2)
            next_snap = self._snapshots_by_tick.get(store_tick + 2)
            prev_accept = bool(
                prev_snap is not None
                and any(
                    q.req_valid == 1 and q.req_ready == 1 for q in prev_snap.query
                )
            )
            dual = (
                store_snap.store_in[0].valid == 1
                and store_snap.store_in[1].valid == 1
            )
            adjacent_store = bool(
                (prev_snap is not None and (prev_snap.store_in[0].valid or prev_snap.store_in[1].valid))
                or (next_snap is not None and (next_snap.store_in[0].valid or next_snap.store_in[1].valid))
            )
            if same_cycle_accept:
                self.coverage.sample_pipeline(pipeline_case=2)
            elif prev_accept:
                self.coverage.sample_pipeline(pipeline_case=1)
            elif dual:
                self.coverage.sample_pipeline(pipeline_case=4)
            elif adjacent_store:
                self.coverage.sample_pipeline(pipeline_case=3)
            else:
                self.coverage.sample_pipeline(pipeline_case=0)

        if store.tlb_miss == 1:
            return
        if any(store_tick < rt <= response_tick for rt in self._reset_events):
            return

        active_at_store = self._active_records_at(store_tick)
        selected = None
        if expected_valid:
            selected = self._match_expected_record(expected_dict, active_at_store)
        matching_addr = [
            rec
            for rec in active_at_store
            if _partial_paddr_match(rec.bits.paddr, store.paddr, store.wlineflag)
        ]
        suppressed_by_redirect = self._redirect_window_flushes(
            store_tick, store, response_tick
        )
        revoked_at_store = self._revoke_released_matching(store, store_tick)

        if active_at_store:
            if selected is not None:
                rel_rec = selected
            elif matching_addr:
                rel_rec = next(
                    (r for r in matching_addr if r.bits.data_valid == 1),
                    matching_addr[0],
                )
            else:
                rel_rec = next(
                    (r for r in active_at_store if r.bits.data_valid == 1),
                    active_at_store[0],
                )
            addr_match = 1 if matching_addr else 0
            addr_kind = self._classify_address(rel_rec.bits.paddr, store)[1]
            overlap = 1 if _mask_overlap(rel_rec.bits.mask, store.mask) else 0
            mask_kind = self._classify_mask(rel_rec.bits.mask, store.mask)
            self.coverage.sample_conflict(
                addr_match=addr_match,
                addr_kind=addr_kind,
                mask_overlap=overlap,
                mask_kind=mask_kind,
            )

            younger_candidates = [
                rec
                for rec in active_at_store
                if _rob_older(store.uop.rob_idx, rec.bits.rob_idx)
                and _partial_paddr_match(rec.bits.paddr, store.paddr, store.wlineflag)
                and _mask_overlap(rec.bits.mask, store.mask)
            ]
            valid_cands = [
                rec for rec in younger_candidates if rec.bits.data_valid == 1
            ]
            invalid_cands = [
                rec for rec in younger_candidates if rec.bits.data_valid == 0
            ]
            if selected is not None:
                if selected.bits.data_valid == 1:
                    self.coverage.sample_conflict(data_outcome=0)
                if invalid_cands:
                    self.coverage.sample_conflict(data_outcome=1)
            elif not suppressed_by_redirect and not revoked_at_store:
                if invalid_cands and not valid_cands:
                    self.coverage.sample_conflict(data_outcome=2)

            if selected is not None:
                age_relation = self._age_relation(
                    selected.bits.rob_idx, store.uop.rob_idx
                )
                self.coverage.sample_order(age_relation=age_relation)
                if len(valid_cands) >= 2 and self._is_oldest(selected, valid_cands):
                    self.coverage.sample_order(order_select=0)
                    groups = {
                        rec.alloc_seq // ROLLBACK_GROUP_SIZE for rec in valid_cands
                    }
                    if len(groups) > 1:
                        self.coverage.sample_order(order_select=2)
                same_slot_pairs = [
                    (a, b)
                    for a in valid_cands
                    for b in valid_cands
                    if a is not b
                    and a.bits.rob_idx.flag == b.bits.rob_idx.flag
                    and a.bits.rob_idx.value == b.bits.rob_idx.value
                    and a.bits.rob_idx.is_former != b.bits.rob_idx.is_former
                ]
                if same_slot_pairs and selected.bits.rob_idx.is_former == 1:
                    self.coverage.sample_order(order_select=1)
            elif not suppressed_by_redirect and not revoked_at_store:
                older_same_cands = [
                    rec
                    for rec in active_at_store
                    if rec.bits.data_valid == 1
                    and _partial_paddr_match(
                        rec.bits.paddr, store.paddr, store.wlineflag
                    )
                    and _mask_overlap(rec.bits.mask, store.mask)
                    and not _rob_older(store.uop.rob_idx, rec.bits.rob_idx)
                ]
                if older_same_cands and not valid_cands:
                    for rec in older_same_cands:
                        self.coverage.sample_order(
                            age_relation=self._age_relation(
                                rec.bits.rob_idx, store.uop.rob_idx
                            )
                        )
                    self.coverage.sample_order(order_select=4)

            released_before = [
                rec
                for rec in self._released_records
                if rec.released_tick is not None
                and rec.release_causes != ("reset",)
            ]
            if selected is not None and any(
                rec.released_tick <= selected.accepted_tick
                for rec in released_before
            ):
                self.coverage.sample_alloc(capacity_event=2)
                self.coverage.sample_pipeline(drain_case=6)
                self.coverage.sample_conflict(data_outcome=3)
            if not expected_valid and not matching_addr:
                released_match = [
                    rec
                    for rec in released_before
                    if rec.bits.paddr == store.paddr
                ]
                if released_match:
                    self.coverage.sample_alloc(capacity_event=3)
                    self.coverage.sample_pipeline(drain_case=7)
                    self.coverage.sample_conflict(data_outcome=3)
                    for rec in released_match:
                        self._sample_release_for_record(rec)
                pre_reset_match = [
                    rec
                    for rec in self._pre_reset_records
                    if rec.bits.paddr == store.paddr
                ]
                if pre_reset_match and self._last_reset_had_allocated:
                    self.coverage.sample_reset(reset_case=1)
            if selected is not None and self._last_reset_release_tick is not None:
                if selected.accepted_tick >= self._last_reset_release_tick:
                    self.coverage.sample_reset(reset_case=2)
            if not expected_valid:
                for rec in self._released_records:
                    if (
                        "revoke" in rec.release_causes
                        and rec.bits.paddr == store.paddr
                    ):
                        event = self._revoke_events.get(rec.released_tick)
                        if event is not None:
                            if event["last_hits"] > 0:
                                self.coverage.sample_pipeline(revoke_case=0)
                            if event["lastlast_hits"] > 0:
                                self.coverage.sample_pipeline(revoke_case=1)
                            if event["both_hits"] > 0:
                                self.coverage.sample_pipeline(revoke_case=2)
                        if rec.released_tick == store_tick:
                            self.coverage.sample_pipeline(revoke_case=3)
            if selected is not None and self._since_reset_revoke_release:
                self.coverage.sample_pipeline(revoke_case=5)
        else:
            if not expected_valid and self._last_reset_had_allocated:
                if any(
                    rec.bits.paddr == store.paddr
                    for rec in self._pre_reset_records
                ):
                    self.coverage.sample_reset(reset_case=1)
            if not expected_valid:
                for rec in self._released_records:
                    if rec.released_tick is None:
                        continue
                    if rec.bits.paddr != store.paddr:
                        continue
                    if rec.release_causes != ("reset",):
                        self.coverage.sample_alloc(capacity_event=3)
                        self.coverage.sample_pipeline(drain_case=7)
                        self.coverage.sample_conflict(data_outcome=3)
                        self._sample_release_for_record(rec)
                    if "revoke" in rec.release_causes:
                        event = self._revoke_events.get(rec.released_tick)
                        if event is not None:
                            if event["last_hits"] > 0:
                                self.coverage.sample_pipeline(revoke_case=0)
                            if event["lastlast_hits"] > 0:
                                self.coverage.sample_pipeline(revoke_case=1)
                            if event["both_hits"] > 0:
                                self.coverage.sample_pipeline(revoke_case=2)
                        if rec.released_tick == store_tick:
                            self.coverage.sample_pipeline(revoke_case=3)

        self._sample_redirect_window(
            store_snap, store, response_tick, expected_dict, selected
        )

    def _sample_redirect_window(
        self,
        store_snap: CycleSnapshot,
        store: Any,
        response_tick: int,
        expected_dict: Mapping[str, int],
        selected: _QueryRecord | None,
    ) -> None:
        store_tick = store_snap.tick
        expected_valid = expected_dict.get("valid") == 1
        window_records = [
            rec
            for rec in self._records
            if rec.accepted_tick <= store_tick
            and (rec.released_tick is None or rec.released_tick >= store_tick)
        ]
        for redirect_tick in (
            store_tick,
            store_tick + 2,
            store_tick + 4,
            store_tick + 6,
            response_tick,
        ):
            redir_snap = self._snapshots_by_tick.get(redirect_tick)
            if redir_snap is None or not redir_snap.redirect.valid:
                continue
            flushed = any(
                _redirect_flushes(rec.bits.rob_idx, redir_snap.redirect)
                for rec in window_records
            )
            delay = (redirect_tick - store_tick) // 2
            if delay >= 3 and expected_valid and selected is not None:
                self.coverage.sample_pipeline(redirect_case=4)
            if flushed:
                if delay == 0:
                    self.coverage.sample_pipeline(redirect_case=2)
                elif delay in (1, 2):
                    self.coverage.sample_pipeline(redirect_case=3)
            elif expected_valid and selected is not None:
                self.coverage.sample_pipeline(redirect_case=8)


    @staticmethod
    def _match_expected_record(
        expected: Mapping[str, int], candidates: list[_QueryRecord]
    ) -> _QueryRecord | None:
        for rec in candidates:
            b = rec.bits
            if (
                b.rob_idx.flag == expected["robIdx_flag"]
                and b.rob_idx.value == expected["robIdx_value"]
                and b.rob_idx.is_former == expected["robIdx_isFormer"]
                and b.ftq_ptr.flag == expected["ftqIdx_flag"]
                and b.ftq_ptr.value == expected["ftqIdx_value"]
                and b.ftq_offset == expected["ftqOffset"]
                and b.is_rvc == expected["isRVC"]
            ):
                return rec
        return None

    @staticmethod
    def _is_oldest(selected: _QueryRecord, candidates: list[_QueryRecord]) -> bool:
        for rec in candidates:
            if rec is selected:
                continue
            if _rob_older(rec.bits.rob_idx, selected.bits.rob_idx):
                return False
        return True

    @staticmethod
    def _age_relation(load_rob: Any, store_rob: Any) -> int:
        if load_rob.flag == store_rob.flag and load_rob.value == store_rob.value:
            return 2
        if _rob_older(store_rob, load_rob):
            return 0
        return 1

    @staticmethod
    def _classify_address(load_paddr: int, store: Any) -> tuple[int, int]:
        lp = (load_paddr >> 4) & 0xFFFFFF
        sp = (store.paddr >> 4) & 0xFFFFFF
        if lp == sp:
            if (load_paddr >> 28) != (store.paddr >> 28):
                return 1, 4
            return 1, 0
        if (lp >> 2) == (sp >> 2):
            if store.wlineflag == 1:
                return 1, 1
            return 0, 2
        return 0, 3

    @staticmethod
    def _classify_mask(load_mask: int, store_mask: int) -> int:
        if store_mask == 0:
            return 0
        overlap = load_mask & store_mask
        if overlap == 0:
            return 1
        if store_mask == load_mask:
            return 4
        if bin(overlap).count("1") == 1:
            return 2
        return 3

    def _redirect_window_flushes(
        self, store_tick: int, store: Any, response_tick: int
    ) -> bool:
        window_records = [
            rec
            for rec in self._records
            if rec.accepted_tick <= store_tick
            and (rec.released_tick is None or rec.released_tick >= store_tick)
            and rec.bits.data_valid == 1
            and _partial_paddr_match(rec.bits.paddr, store.paddr, store.wlineflag)
            and _mask_overlap(rec.bits.mask, store.mask)
            and _rob_older(store.uop.rob_idx, rec.bits.rob_idx)
        ]
        for redirect_tick in range(store_tick, response_tick + 1, 2):
            redir_snap = self._snapshots_by_tick.get(redirect_tick)
            if redir_snap is None or not redir_snap.redirect.valid:
                continue
            if any(
                _redirect_flushes(rec.bits.rob_idx, redir_snap.redirect)
                for rec in window_records
            ):
                return True
        return False

    def _revoke_released_matching(self, store: Any, store_tick: int) -> bool:
        event = self._revoke_events.get(store_tick)
        if event is None:
            return False
        for rec in event["released"]:
            if (
                rec.bits.paddr == store.paddr
                and _mask_overlap(rec.bits.mask, store.mask)
                and rec.bits.data_valid == 1
                and _rob_older(store.uop.rob_idx, rec.bits.rob_idx)
            ):
                return True
        return False

    def _sample_release_for_record(self, rec: _QueryRecord) -> None:
        if rec.released_tick is None:
            return
        causes = set(rec.release_causes)
        if causes == {"reset"}:
            return
        if "ptr" in causes:
            self.coverage.sample_pipeline(drain_case=0)
        if "redirect" in causes:
            self.coverage.sample_pipeline(drain_case=1)
        if "revoke" in causes:
            self.coverage.sample_pipeline(drain_case=2)
        if len(causes) >= 2:
            self.coverage.sample_pipeline(drain_case=3)
        ptr_event = self._ptr_events.get(rec.released_tick)
        if ptr_event:
            for wrap in ptr_event["wraps"]:
                if wrap == "63_64":
                    self.coverage.sample_pipeline(drain_case=4)
                elif wrap == "127_128":
                    self.coverage.sample_pipeline(drain_case=5)

    def _sample_mdp_train(
        self, expected_dict: Mapping[str, int], actual: MdpTrainSnapshot
    ) -> None:
        if self.coverage is None:
            return
        if expected_dict.get("valid") != 1:
            self.coverage.sample_output(train_case=0)
            return
        snapshot = self._snapshots_by_tick.get(actual.tick)
        if snapshot is None:
            return
        r0, r1 = snapshot.rollback
        if r0.valid and not r1.valid:
            code = 1
        elif r1.valid and not r0.valid:
            code = 2
        elif r0.valid and r1.valid:
            id0 = self._load_identity(r0.bits)
            id1 = self._load_identity(r1.bits)
            if id0 == id1:
                code = 6
            elif _rob_older(r0.bits.rob_idx, r1.bits.rob_idx):
                code = 3
            elif _rob_older(r1.bits.rob_idx, r0.bits.rob_idx):
                code = 4
            else:
                code = 5
        else:
            return
        self.coverage.sample_output(train_case=code)

    def _sample_perf_snapshot(
        self, snapshot: CycleSnapshot, expected_0: int, expected_1: int
    ) -> None:
        if self.coverage is None or snapshot.tick in self._perf_sampled:
            return
        self._perf_sampled.add(snapshot.tick)
        if 0 <= expected_0 <= 3:
            self.coverage.sample_output(perf_fire_count=expected_0)
        if expected_1 in (0, 1):
            self.coverage.sample_output(perf_rollback_flag=expected_1)
        self.coverage.sample_output(perf_high_bits=0)
