"""Bind the independent RXSNP expectations to checked native edge observations."""

from collections.abc import Mapping

from toffee import Scoreboard

from suites.cache.l2.testbenches.rxsnp.coverage import (
    DERIVED_FIELDS,
    IDENTITY_FIELDS,
    METADATA_FIELDS,
    SAVED_FIELDS,
    CheckedEdge,
    CheckedReset,
    SlotObservation,
    Terminal,
)
from suites.cache.l2.testbenches.rxsnp.model import (
    QUEUE_CAPACITY,
    RxsnpModel,
    canonical_source_from_snoop,
    canonical_source_from_wire,
    expected_task_from_source,
    idle_source_mapping,
)
from suites.cache.l2.testbenches.rxsnp.transactions import SLOT_COUNT


_BASE_TASK_FIELDS = (
    "src_id",
    "txn_id",
    "fwd_nid",
    "fwd_txn_id",
    "chi_opcode",
    "tag",
    "set",
    "off",
    "ret_to_src",
    "trace_tag",
)

_RELEASE_TASK_FIELDS = (
    "snp_hit_release",
    "snp_hit_release_to_inval",
    "snp_hit_release_to_clean",
    "snp_hit_release_with_data",
    "snp_hit_release_idx",
    "snp_hit_release_meta_dirty",
    "snp_hit_release_meta_state",
    "snp_hit_release_meta_clients",
    "snp_hit_release_meta_alias",
    "snp_hit_release_meta_prefetch",
    "snp_hit_release_meta_prefetch_src",
    "snp_hit_release_meta_accessed",
    "snp_hit_release_meta_tag_err",
    "snp_hit_release_meta_data_err",
    "snp_hit_release_meta_cdp_pf_depth",
)

_TASK_ALIASES = {
    "opcode": "chi_opcode",
    "offset_bytes": "off",
    "hit": "snp_hit_release",
    "slot": "snp_hit_release_idx",
    "to_inval": "snp_hit_release_to_inval",
    "to_clean": "snp_hit_release_to_clean",
    "with_data": "snp_hit_release_with_data",
    "dirty": "snp_hit_release_meta_dirty",
    "state": "snp_hit_release_meta_state",
    "clients": "snp_hit_release_meta_clients",
    "alias": "snp_hit_release_meta_alias",
    "prefetch": "snp_hit_release_meta_prefetch",
    "prefetch_src": "snp_hit_release_meta_prefetch_src",
    "accessed": "snp_hit_release_meta_accessed",
    "tag_err": "snp_hit_release_meta_tag_err",
    "data_err": "snp_hit_release_meta_data_err",
    "cdp_pf_depth": "snp_hit_release_meta_cdp_pf_depth",
    "meta_dirty": "snp_hit_release_meta_dirty",
    "meta_state": "snp_hit_release_meta_state",
    "meta_clients": "snp_hit_release_meta_clients",
    "meta_alias": "snp_hit_release_meta_alias",
    "meta_prefetch": "snp_hit_release_meta_prefetch",
    "meta_prefetch_src": "snp_hit_release_meta_prefetch_src",
    "meta_accessed": "snp_hit_release_meta_accessed",
    "meta_tag_err": "snp_hit_release_meta_tag_err",
    "meta_data_err": "snp_hit_release_meta_data_err",
    "meta_cdp_pf_depth": "snp_hit_release_meta_cdp_pf_depth",
}

def _normalize_task(raw: Mapping[str, int]) -> dict[str, int]:
    if not isinstance(raw, Mapping):
        raise AssertionError("target valid requires a complete task payload snapshot")
    required = _BASE_TASK_FIELDS + _RELEASE_TASK_FIELDS
    actual = set(raw)
    required_set = set(required)
    missing = [name for name in required if name not in actual]
    unexpected = sorted(str(name) for name in actual - required_set)
    if missing or unexpected:
        raise AssertionError(
            "observed task payload fields differ: "
            f"missing={missing}, unexpected={unexpected}"
        )
    normalized = {name: int(raw[name]) for name in required}
    for alias, source in _TASK_ALIASES.items():
        normalized[alias] = normalized[source]
    return normalized


def _canonical_source(raw: Mapping[str, int]) -> dict[str, int]:
    try:
        return canonical_source_from_wire(raw)
    except (KeyError, TypeError, ValueError) as exc:
        raise AssertionError(f"observed source payload is invalid: {exc}") from exc


def _release_expectation(head: Mapping[str, int], slots, history_nest):
    head_task = expected_task_from_source(head)
    set_value = head_task["set"]
    tag_value = head_task["tag"]
    matched: list[int] = []
    for index, slot in enumerate(slots):
        hit = (
            slot.valid
            and slot.set == set_value
            and slot.meta_tag == tag_value
            and ((not slot.dir_hit) or (not slot.s_cmoresp))
            and slot.meta_state != 0
            and bool(history_nest[index])
            and bool(slot.w_rprobeacklast)
            and not slot.w_releaseack
        )
        if hit:
            matched.append(index)

    def bit_or(attr: str) -> int:
        value = 0
        for index in matched:
            value |= int(getattr(slots[index], attr))
        return value

    hit = bool(matched)
    return {
        "snp_hit_release": int(hit),
        "snp_hit_release_to_inval": int(
            any(not slots[index].release_to_clean for index in matched)
        ),
        "snp_hit_release_to_clean": int(
            any(bool(slots[index].release_to_clean) for index in matched)
        ),
        "snp_hit_release_with_data": int(
            any(bool(slots[index].replace_data) for index in matched)
        ),
        "snp_hit_release_idx": min(matched) if matched else 15,
        "snp_hit_release_meta_dirty": bit_or("meta_dirty"),
        "snp_hit_release_meta_state": bit_or("meta_state"),
        "snp_hit_release_meta_clients": bit_or("meta_clients"),
        "snp_hit_release_meta_alias": bit_or("meta_alias"),
        "snp_hit_release_meta_prefetch": bit_or("meta_prefetch"),
        "snp_hit_release_meta_prefetch_src": bit_or("meta_prefetch_src"),
        "snp_hit_release_meta_accessed": bit_or("meta_accessed"),
        "snp_hit_release_meta_tag_err": bit_or("meta_tag_err"),
        "snp_hit_release_meta_data_err": bit_or("meta_data_err"),
        "snp_hit_release_meta_cdp_pf_depth": bit_or("meta_cdp_pf_depth"),
        "hit_slots": tuple(matched),
    }


def _gate_expectation(head: Mapping[str, int], slots, history_block):
    head_task = expected_task_from_source(head)
    set_value = head_task["set"]
    tag_value = head_task["tag"]
    request: list[bool] = []
    replacement: list[bool] = []
    cmo: list[bool] = []
    for index, slot in enumerate(slots):
        b_req = (
            slot.valid
            and slot.set == set_value
            and slot.req_tag == tag_value
            and (slot.w_grantfirst or (slot.alias_task and not slot.w_rprobeacklast))
            and (slot.block_refill or slot.w_releaseack)
            and not slot.will_free
        )
        b_repl = (
            slot.valid
            and slot.set == set_value
            and slot.meta_tag == tag_value
            and not slot.dir_hit
            and slot.meta_state != 0
            and bool(slot.s_cmoresp)
            and bool(slot.w_repl_resp)
            and (
                (not slot.w_rprobeacklast)
                or bool(slot.w_releaseack)
                or not bool(history_block[index])
            )
            and not slot.will_free
        )
        b_cmo = (
            slot.valid
            and bool(slot.dir_hit)
            and slot.meta_state != 0
            and not slot.s_cmoresp
            and (
                (not slot.s_release)
                or (not slot.w_rprobeacklast)
                or (not slot.s_cmometaw)
            )
            and not slot.will_free
        )
        request.append(bool(b_req))
        replacement.append(bool(b_repl))
        cmo.append(bool(b_cmo))
    mask = (
        (1 if any(request) else 0)
        | (2 if any(replacement) else 0)
        | (4 if any(cmo) else 0)
    )
    return mask, tuple(request), tuple(replacement), tuple(cmo)


def _select_slot(slots, head: Mapping[str, int], request, replacement, cmo):
    head_task = expected_task_from_source(head)
    set_value = head_task["set"]
    tag_value = head_task["tag"]

    def replacement_shaped(slot) -> bool:
        return (
            not slot.dir_hit
            and slot.meta_state != 0
            and bool(slot.s_cmoresp)
            and bool(slot.w_repl_resp)
        )

    request_candidates = [
        index
        for index, slot in enumerate(slots)
        if slot.valid
        and not replacement_shaped(slot)
        and (
            (slot.set == set_value and slot.req_tag == tag_value)
            or slot.w_grantfirst
            or slot.alias_task
            or slot.block_refill
            or slot.w_releaseack
        )
    ]
    if request_candidates:
        return min(request_candidates), "request"

    replacement_candidates = [
        index
        for index, slot in enumerate(slots)
        if slot.valid
        and (
            (slot.set == set_value and slot.meta_tag == tag_value)
            or replacement[index]
            or replacement_shaped(slot)
        )
    ]
    if replacement_candidates:
        return min(replacement_candidates), "replacement"

    cmo_candidates = [
        index
        for index, slot in enumerate(slots)
        if slot.valid
        and (
            slot.dir_hit
            or slot.meta_state != 0
            or slot.s_cmoresp
            or slot.s_release
            or slot.s_cmometaw
            or slot.w_rprobeacklast
        )
    ]
    if cmo_candidates:
        return min(cmo_candidates), "cmo"

    valid_candidates = [index for index, slot in enumerate(slots) if slot.valid]
    if valid_candidates:
        return min(valid_candidates), None
    return None, None


class RxsnpChecker:
    """Compare every pre-edge public snapshot against independent expectations."""

    def __init__(self, *, diagnostic: bool = False):
        self._diagnostic = bool(diagnostic)
        self._model = RxsnpModel()
        self._history_block = [0] * SLOT_COUNT
        self._history_nest = [0] * SLOT_COUNT
        self._previous_blocked_head = None
        self._post_reset = False

        self._control_board = Scoreboard("rxsnp drive controls")
        self._source_board = Scoreboard("rxsnp source payload")
        self._queue_board = Scoreboard("rxsnp queue handshake")
        self._gate_board = Scoreboard("rxsnp blocker gate")
        self._map_board = Scoreboard("rxsnp task mapping")
        self._release_board = Scoreboard("rxsnp release metadata")
        self._reset_board = Scoreboard("rxsnp reset state")

    @property
    def diagnostic(self) -> bool:
        return self._diagnostic

    @property
    def pending(self):
        return self._model.pending

    @property
    def history_block(self):
        return tuple(self._history_block)

    @property
    def history_nest(self):
        return tuple(self._history_nest)

    def offer(self, snoop) -> None:
        self._model.offer(snoop)

    def _expected_source(self, frame) -> dict[str, int]:
        if frame.snoop is not None:
            return canonical_source_from_snoop(frame.snoop)
        if frame.inactive_payload is not None:
            return canonical_source_from_snoop(frame.inactive_payload)
        return idle_source_mapping()

    def _check_drive(self, frame, snapshot) -> dict[str, int]:
        self._control_board.check(
            expected=(frame.reset, frame.ready, frame.slots, frame.snoop is not None),
            actual=(
                snapshot.reset,
                snapshot.target_ready,
                snapshot.slots,
                snapshot.source_valid,
            ),
        )
        actual_source = _canonical_source(snapshot.source)
        expected_source = self._expected_source(frame)
        self._source_board.check(expected=expected_source, actual=actual_source)
        return actual_source

    def _check_reset_state(self, snapshot) -> None:
        self._reset_board.check(
            expected=(True, True, False),
            actual=(snapshot.reset, snapshot.source_ready, snapshot.target_valid),
        )

    def _slot_observation(self, index, slot, head, *, previous_repl, block_mask):
        head_task = expected_task_from_source(head)
        request_match = slot.set == head_task["set"] and slot.req_tag == head_task["tag"]
        metadata_match = slot.set == head_task["set"] and slot.meta_tag == head_task["tag"]
        return SlotObservation(
            index=index,
            valid=slot.valid,
            request_match=request_match,
            metadata_match=metadata_match,
            previous_repl=previous_repl,
            current_repl=slot.w_repl_resp,
            probe_last=slot.w_rprobeacklast,
            release_ack=slot.w_releaseack,
            will_free=slot.will_free,
            grant_first=slot.w_grantfirst,
            alias_task=slot.alias_task,
            block_refill=slot.block_refill,
            dir_hit=slot.dir_hit,
            cmo_resp=slot.s_cmoresp,
            release=slot.s_release,
            cmo_meta_w=slot.s_cmometaw,
            meta_state=slot.meta_state,
            tag_err=slot.meta_tag_err,
            data_err=slot.meta_data_err,
            cmo_due=frozenset({"cmo"}) if block_mask & 4 else frozenset(),
        )

    @staticmethod
    def _representative_history(slots, history_block, selected):
        if selected is not None:
            return int(history_block[selected]), int(slots[selected].w_repl_resp)
        for index, slot in enumerate(slots):
            if history_block[index] or slot.w_repl_resp:
                return int(history_block[index]), int(slot.w_repl_resp)
        return 0, 0

    def _error_context(self, snapshot, *, delivered, hit_slots, block_mask):
        if delivered:
            if self._previous_blocked_head == delivered:
                return "released_after_block"
            if hit_slots:
                return "matched_hit"
            valid_error = any(
                slot.valid and (slot.meta_tag_err or slot.meta_data_err)
                for slot in snapshot.slots
            )
            invalid_error = any(
                not slot.valid and (slot.meta_tag_err or slot.meta_data_err)
                for slot in snapshot.slots
            )
            if valid_error:
                return "valid_mismatch_masked"
            if invalid_error:
                return "invalid_slot_masked"
            return "clean_no_hit"
        if self._model.pending and block_mask:
            return "blocked_wait_no_consume"
        return None

    def consume(self, cycle: int, frame, snapshot) -> CheckedEdge:
        actual_source = self._check_drive(frame, snapshot)
        pre_pending = self._model.pending
        head_entry = self._model.head
        head_source = head_entry[1] if head_entry is not None else None

        if frame.reset:
            self._check_reset_state(snapshot)
            previous_repl, current_repl = self._representative_history(
                snapshot.slots, self._history_block, None
            )
            return CheckedEdge(
                cycle=cycle,
                checks=frozenset({"C-RESET"}),
                reset=True,
                source_valid=snapshot.source_valid,
                source_ready=snapshot.source_ready,
                target_valid=snapshot.target_valid,
                target_ready=snapshot.target_ready,
                pending=(),
                accepted=None,
                delivered=None,
                source=actual_source if snapshot.source_valid else None,
                raw_source=actual_source,
                head=None,
                task=None,
                block_mask=0,
                previous_repl=previous_repl,
                current_repl=current_repl,
                diagnostic=self._diagnostic,
            )

        expected_ready = len(pre_pending) < QUEUE_CAPACITY
        self._queue_board.check(
            expected=expected_ready,
            actual=snapshot.source_ready,
        )

        block_mask = 0
        request = replacement = cmo = (False,) * SLOT_COUNT
        selected = None
        slot_gate = None
        slot_observation = None
        hit_slots: tuple[int, ...] = ()
        expected_task = None
        normalized_task = None
        checks = {"C-HANDOFF", "C-QUEUE", "C-BLOCK"}
        checked_fields = set()
        metadata_fields = set()
        error_context = None

        if head_source is not None:
            block_mask, request, replacement, cmo = _gate_expectation(
                head_source, snapshot.slots, self._history_block
            )
            expected_target_valid = block_mask == 0
            self._gate_board.check(
                expected=expected_target_valid,
                actual=snapshot.target_valid,
            )
            selected, slot_gate = _select_slot(
                snapshot.slots, head_source, request, replacement, cmo
            )
            previous_repl, current_repl = self._representative_history(
                snapshot.slots, self._history_block, selected
            )
            if selected is not None:
                slot_observation = self._slot_observation(
                    selected,
                    snapshot.slots[selected],
                    head_source,
                    previous_repl=previous_repl,
                    block_mask=block_mask,
                )

            if snapshot.target_valid and snapshot.target_ready:
                expected_task = expected_task_from_source(head_source)
                release = _release_expectation(
                    head_source, snapshot.slots, self._history_nest
                )
                hit_slots = release.pop("hit_slots")
                if len(hit_slots) > 1 and not self._diagnostic:
                    raise AssertionError(
                        "multiple release hits require an isolated diagnostic session"
                    )
                expected_task.update(release)
                normalized_task = _normalize_task(snapshot.task)
                self._map_board.check(
                    expected=tuple(expected_task[name] for name in _BASE_TASK_FIELDS),
                    actual=tuple(normalized_task[name] for name in _BASE_TASK_FIELDS),
                )
                self._release_board.check(
                    expected=tuple(expected_task[name] for name in _RELEASE_TASK_FIELDS),
                    actual=tuple(normalized_task[name] for name in _RELEASE_TASK_FIELDS),
                )
                checks.update({"C-FIELDS", "C-ADDRESS", "C-RELEASE", "C-ERROR"})
                checked_fields.update(SAVED_FIELDS)
                checked_fields.update(DERIVED_FIELDS)
                checked_fields.update(IDENTITY_FIELDS)
                metadata_fields.update(METADATA_FIELDS)
                error_context = self._error_context(
                    snapshot,
                    delivered=pre_pending[0],
                    hit_slots=hit_slots,
                    block_mask=block_mask,
                )
            elif block_mask:
                error_context = self._error_context(
                    snapshot,
                    delivered=None,
                    hit_slots=(),
                    block_mask=block_mask,
                )
        else:
            previous_repl, current_repl = self._representative_history(
                snapshot.slots, self._history_block, None
            )
            self._gate_board.check(expected=False, actual=snapshot.target_valid)

        target_transfer = bool(
            (not frame.reset) and snapshot.target_valid and snapshot.target_ready
        )
        accepted_uid = None
        if not frame.reset and snapshot.source_valid and snapshot.source_ready:
            accepted_uid = frame.snoop.uid if frame.snoop is not None else None
        accepted_uid, delivered_uid = self._model.advance(
            accepted_uid=accepted_uid,
            accepted_source=actual_source if accepted_uid is not None else None,
            target_transfer=target_transfer,
        )

        if self._post_reset:
            checks.add("C-RESET")

        if block_mask and pre_pending:
            self._previous_blocked_head = pre_pending[0]
        elif target_transfer:
            self._previous_blocked_head = None
        elif not pre_pending:
            self._previous_blocked_head = None

        return CheckedEdge(
            cycle=cycle,
            checks=frozenset(checks),
            reset=False,
            source_valid=snapshot.source_valid,
            source_ready=snapshot.source_ready,
            target_valid=snapshot.target_valid,
            target_ready=snapshot.target_ready,
            pending=pre_pending,
            accepted=accepted_uid,
            delivered=delivered_uid,
            source=actual_source if snapshot.source_valid else None,
            raw_source=actual_source,
            head=dict(head_source) if head_source is not None else None,
            task=normalized_task,
            block_mask=block_mask,
            previous_repl=previous_repl,
            current_repl=current_repl,
            slot=slot_observation,
            slot_gate=slot_gate,
            hit_slots=hit_slots,
            checked_fields=frozenset(checked_fields),
            metadata_fields=frozenset(metadata_fields),
            error_context=error_context,
            diagnostic_checks=(
                frozenset({"lowest_index", "metadata_or", "direction_or", "error_or"})
                if self._diagnostic and len(hit_slots) > 1
                else frozenset()
            ),
            diagnostic=self._diagnostic,
        )

    def commit_history(self, slots) -> None:
        if len(slots) != SLOT_COUNT:
            raise ValueError(f"expected {SLOT_COUNT} slots when committing history")
        self._history_block = [int(slot.w_repl_resp) for slot in slots]
        self._history_nest = [int(slot.w_repl_resp) for slot in slots]

    def cancel(self, frame, snapshot, withdrawn_snoop) -> CheckedReset:
        self._check_drive(frame, snapshot)
        self._check_reset_state(snapshot)
        withdrawn_uid = withdrawn_snoop.uid if withdrawn_snoop is not None else None
        cancelled, withdrawn = self._model.cancel(withdrawn_uid)
        return CheckedReset(
            cycle=0,
            occupancy=len(cancelled),
            rising_edges=0,
            pending=cancelled,
            cancelled=cancelled,
            reset_level=snapshot.reset,
            source_valid=snapshot.source_valid,
            source_ready=snapshot.source_ready,
            target_valid=snapshot.target_valid,
            target_ready=snapshot.target_ready,
            diagnostic=self._diagnostic,
        )

    def check_reset_release(self, frame, snapshot) -> None:
        self._check_drive(frame, snapshot)
        self._reset_board.check(
            expected=(False, True, False),
            actual=(snapshot.reset, snapshot.source_ready, snapshot.target_valid),
        )

    def mark_post_reset(self) -> None:
        self._post_reset = True

    def require_settled(self, minimum_accepted: int) -> None:
        self._model.require_settled(minimum_accepted)

    def terminal(
        self,
        minimum_accepted: int,
        quiet_cycles: int,
        required_quiet_cycles: int,
    ) -> Terminal:
        completion = self._model.complete(
            minimum_accepted, quiet_cycles, required_quiet_cycles
        )
        terminal = Terminal(
            completion.accepted,
            completion.delivered,
            completion.cancelled,
            quiet_cycles,
            required_quiet_cycles,
            diagnostic=self._diagnostic,
        )
        terminal.validate()
        return terminal
