"""Transaction-level functional coverage sampler for ForwardModule.

Consumption path
----------------
ForwardModuleEnvironment._consume_result() calls
ForwardCoverageSampler.observe(snapshot, result, handles, checker) once per
clock edge, after the immutable monitor snapshot has been through the
independent checker comparison. The sampler is therefore fed the same
CycleSnapshot and CycleCheckResult as the checker; it never reads DUT internal
nets, never invents expected values and never samples from a test.

Every derived sample is computed from the public pins captured in the
snapshot history (S0 = edge two cycles before a response, S1 = edge one cycle
before, S2 = response edge) and from the immutable issued-query record (used
only for the fixed-seed stimulus-mode metadata). Classification conventions:

- Candidate/selection/age/byte/physical-set analysis mirrors the independent
  input-side reference model in transactions.forward_model_expected but is
  evaluated for every completed response, including responses compared by the
  basic-API minimal oracle.
- A point without an applicable case in a response receives a neutral default
  value that is always one of the declared bins already exercised by a real
  applicable case (for example precise_target_state=retired when the wait path
  is not precise-MDP, or multi_coverage=single_full when there is no
  candidate). These defaults only keep the Toffee sample call shape valid;
  every bin hit is also produced by at least one applicable legal stimulus
  with an independent comparison.
- Kill coverage is sampled from the monitor ledger: a cancelled UID is sampled
  suppressed only on its due S2 edge after the checker confirmed no valid
  response; non-killed completions sample the kept-response control.
- Live phase: S1_TO_S2_EDGE is a live input change visible between the S1 and
  S2 snapshots of a response; DURING_S2_VALID is a live input change observed
  between the S2 snapshot of a response and the following edge, i.e. while
  that response's s2Resp.valid was asserted. Both derive from snapshots only.
- Store data/mask changes between S1 and S2 are classified as snapshot hold
  (data_hold / mask_hold / both_hold) from the selected slot fields; only
  paddr/cross16Byte/isCbo/deqPtr/upper/addrValid changes count as live fields.
"""

from __future__ import annotations

import coverage as fc
from transactions import (
    FORWARD_BYTES,
    LANE_COUNT,
    SIZE_BYTES,
    STORE_SLOT_COUNT,
    LoadQuery,
    SqPtr,
    ring_distance,
    sq_ptr_dec,
    sq_ptr_is_after,
    sq_ptr_is_before,
    sq_ptr_is_not_before,
)


def _ptr(mapping):
    return SqPtr(
        int(mapping["first_flag"]),
        int(mapping["second_flag"]),
        int(mapping["value"]),
    )


def _decode_store(raw, slot):
    node = raw["store_bank"][f"slot_{slot}"]
    data = node["data"]
    ctrl = node["ctrl"]
    return {
        "slot": slot,
        "size": int(data["size"]),
        "vaddr": int(data["vaddr"]),
        "paddr_high": int(data["paddr_high"]),
        "byte_mask": int(data["byte_mask"]),
        "data": int(data["data"]),
        "cbo_type": int(data["cbo_type"]),
        "data_valid": int(ctrl["data_valid"]) & 1,
        "addr_valid": int(ctrl["addr_valid"]) & 1,
        "cross_16_byte": int(ctrl["cross_16_byte"]) & 1,
        "is_cbo": int(ctrl["is_cbo"]) & 1,
    }


def _store_present(store):
    return bool(
        store["size"]
        or store["vaddr"]
        or store["paddr_high"]
        or store["byte_mask"]
        or store["data"]
        or store["cbo_type"]
        or store["data_valid"]
        or store["addr_valid"]
        or store["cross_16_byte"]
        or store["is_cbo"]
    )


def _lane_inputs(raw, lane):
    node = raw["query"][f"lane_{lane}"]
    s0 = node["s0_req"]
    return {
        "s0_valid": int(s0["valid"]) & 1,
        "vaddr": int(s0["vaddr"]),
        "sq_idx": _ptr(s0["sq_idx"]),
        "size": int(s0["size"]),
        "load_wait_bit": int(s0["load_wait_bit"]) & 1,
        "load_wait_strict": int(s0["load_wait_strict"]) & 1,
        "wait_sq_idx": _ptr(s0["wait_sq_idx"]),
        "s1_paddr": int(node["s1_req"]["paddr"]),
        "s1_kill": int(node["s1_kill"]) & 1,
    }


def _decode_cycle(snapshot):
    raw = snapshot.raw.as_dict() if hasattr(snapshot.raw, "as_dict") else snapshot.raw
    lanes = tuple(_lane_inputs(raw, lane) for lane in range(LANE_COUNT))
    stores = {slot: _decode_store(raw, slot) for slot in range(STORE_SLOT_COUNT)}
    unalign = []
    for index in range(2):
        node = raw["unalign"][f"entry_{index}"]
        unalign.append(
            {
                "index": index,
                "paddr": int(node["paddr"]),
                "sq_idx": _ptr(node["sq_idx"]),
                "valid": int(raw["unalign_valid"][f"valid_{index}"]) & 1,
            }
        )
    ctrl = raw["ctrl_info"]
    return {
        "lanes": lanes,
        "stores": stores,
        "unalign": tuple(unalign),
        "deq_ptr": _ptr(ctrl["deq_ptr"]),
        "physical_queue_upper": _ptr(ctrl["physical_queue_upper"]),
    }


def _query_from_snapshots(s0, s1, lane, handle_query=None):
    lane0 = s0["lanes"][lane]
    lane1 = s1["lanes"][lane]
    if lane0["s0_valid"] != 1:
        return None
    try:
        return LoadQuery(
            lane=lane,
            vaddr=lane0["vaddr"],
            sq_idx=lane0["sq_idx"],
            size=lane0["size"],
            load_wait_bit=lane0["load_wait_bit"],
            load_wait_strict=lane0["load_wait_strict"],
            wait_sq_idx=lane0["wait_sq_idx"],
            s1_paddr=lane1["s1_paddr"],
            s1_kill=lane1["s1_kill"],
        )
    except (TypeError, ValueError):
        return None


# Live input field categories (same numeric encoding as coverage.py constants).
_LIVE_FIELD_PADDR = fc.LIVE_FIELD_PADDR
_LIVE_FIELD_CROSS16 = fc.LIVE_FIELD_CROSS16BYTE
_LIVE_FIELD_ISCBO = fc.LIVE_FIELD_ISCBO
_LIVE_FIELD_DEQPTR = fc.LIVE_FIELD_DEQPTR
_LIVE_FIELD_UPPER = fc.LIVE_FIELD_PHYSICAL_QUEUE_UPPER
_LIVE_FIELD_ADDRVALID = fc.LIVE_FIELD_ADDRVALID


def _live_field_changes(prev_dec, cur_dec):
    changes = set()
    if prev_dec["deq_ptr"] != cur_dec["deq_ptr"]:
        changes.add(_LIVE_FIELD_DEQPTR)
    if prev_dec["physical_queue_upper"] != cur_dec["physical_queue_upper"]:
        changes.add(_LIVE_FIELD_UPPER)
    prev_stores = prev_dec["stores"]
    cur_stores = cur_dec["stores"]
    for slot in range(STORE_SLOT_COUNT):
        a = prev_stores[slot]
        b = cur_stores[slot]
        if a["paddr_high"] != b["paddr_high"] or (a["vaddr"] & 0xFFF) != (b["vaddr"] & 0xFFF):
            changes.add(_LIVE_FIELD_PADDR)
        if a["cross_16_byte"] != b["cross_16_byte"]:
            changes.add(_LIVE_FIELD_CROSS16)
        if a["is_cbo"] != b["is_cbo"]:
            changes.add(_LIVE_FIELD_ISCBO)
        if a["addr_valid"] != b["addr_valid"]:
            changes.add(_LIVE_FIELD_ADDRVALID)
    return changes


def _unalign_payload_present(entry):
    return bool(entry["paddr"] or entry["sq_idx"] != SqPtr())


def _snapshot_hold_kind(bank1, bank2, selected_slot):
    if selected_slot is None:
        return fc.SNAPSHOT_BOTH_HOLD
    a = bank1[selected_slot]
    b = bank2[selected_slot]
    data_changed = a["data"] != b["data"]
    mask_changed = a["byte_mask"] != b["byte_mask"]
    if data_changed and not mask_changed:
        return fc.SNAPSHOT_DATA_HOLD
    if mask_changed and not data_changed:
        return fc.SNAPSHOT_MASK_HOLD
    return fc.SNAPSHOT_BOTH_HOLD


def _outcomes_for_response(actual):
    outcomes = []
    if actual.forward_invalid:
        outcomes.append(fc.LIVE_OUTCOME_FORWARD_INVALID)
    if actual.match_invalid:
        outcomes.append(fc.LIVE_OUTCOME_MATCH_INVALID)
    if actual.addr_invalid_valid:
        outcomes.append(fc.LIVE_OUTCOME_ADDR_INVALID)
    if actual.data_invalid_valid:
        outcomes.append(fc.LIVE_OUTCOME_DATA_UNKNOWN)
    if not outcomes:
        outcomes.append(fc.LIVE_OUTCOME_NO_CHANGE)
    return outcomes


def _analyze(query, s0, s1, s2):
    """Independent input-side analysis used only to label observed coverage."""
    deq0 = s0["deq_ptr"]
    upper0 = s0["physical_queue_upper"]
    key_load = ring_distance(deq0, query.sq_idx)
    key_upper = ring_distance(deq0, upper0)
    if key_load > 128 or key_upper > 128:
        return None
    load_out_of_range = sq_ptr_is_after(query.sq_idx, upper0)
    domain_limit = key_upper if load_out_of_range else key_load
    domain_slots = [
        slot
        for slot in range(STORE_SLOT_COUNT)
        if ((slot - deq0.value) & 0x3F) < domain_limit
    ]
    forward_limit_value = upper0.value if load_out_of_range else query.sq_idx.value
    different_flag0 = (deq0.first_flag, deq0.second_flag) != (
        query.sq_idx.first_flag,
        query.sq_idx.second_flag,
    )

    def low_segment(slot):
        return (
            different_flag0
            and slot < deq0.value
            and slot < forward_limit_value
        )

    load_start = query.vaddr & 0xF
    load_bytes = SIZE_BYTES[query.size]
    load_end = load_start + load_bytes - 1
    load_page_tag = query.vaddr >> 12
    load_page_off = (query.vaddr >> 4) & 0xFF
    bank1 = s1["stores"]
    bank2 = s2["stores"]

    def is_next16b(store):
        return (
            store["cross_16_byte"] == 1
            and ((store["vaddr"] >> 4) & 0xFF) + 1 == load_page_off
            and (store["vaddr"] >> 12) == load_page_tag
        )

    def is_same16b(store):
        return (
            ((store["vaddr"] >> 4) & 0xFF) == load_page_off
            and (store["vaddr"] >> 12) == load_page_tag
        )

    def same_line_vaddr(store):
        return (store["vaddr"] >> 6) == (query.vaddr >> 6)

    def overlap(store):
        store_start = store["vaddr"] & 0xF
        store_end = store_start + SIZE_BYTES[store["size"]] - 1
        if is_next16b(store):
            load_range_start = load_start + 16
            load_range_end = load_end + 16
        else:
            load_range_start = load_start
            load_range_end = load_end
        return store_start <= load_range_end and store_end >= load_range_start

    candidates = []
    overlap_candidates = []
    for slot in domain_slots:
        store = bank1.get(slot)
        if store is None or not _store_present(store) or not store["addr_valid"]:
            continue
        nxt = is_next16b(store)
        vaddr_match = (
            is_same16b(store) or nxt or (store["is_cbo"] == 1 and same_line_vaddr(store))
        ) and store["addr_valid"] == 1
        ov = overlap(store)
        if ov:
            overlap_candidates.append(slot)
            if vaddr_match:
                candidates.append((slot, (slot - deq0.value) & 0x3F))
    selected_slot = None
    if candidates:
        selected_slot = max(candidates, key=lambda item: item[1])[0]
    selected_store = bank1.get(selected_slot) if selected_slot is not None else None
    multi_match = len(candidates) >= 2
    selected_next16b = bool(selected_store is not None and is_next16b(selected_store))

    data_valid_vec = bool(
        selected_store is not None
        and selected_store["data_valid"]
        and (selected_store["cbo_type"] == 3 or not selected_store["is_cbo"])
    )
    if selected_store is None:
        full_overlap = False
    else:
        store_start = selected_store["vaddr"] & 0xF
        store_end = store_start + SIZE_BYTES[selected_store["size"]] - 1
        if selected_next16b:
            load_range_start = load_start + 16
            load_range_end = load_end + 16
        else:
            load_range_start = load_start
            load_range_end = load_end
        full_overlap = (
            store_start <= load_range_start and store_end >= load_range_end
        )
    safe_forward = (not multi_match) or full_overlap
    cbo_fail = bool(
        selected_store is not None
        and selected_store["is_cbo"]
        and selected_store["cbo_type"] != 3
    )
    unalign_match = any(
        entry["valid"] == 1
        and sq_ptr_is_before(entry["sq_idx"], query.sq_idx)
        and (entry["paddr"] >> 4) == (query.s1_paddr >> 4)
        for entry in s1["unalign"]
    )

    def physical_match(store):
        store_paddr = (store["paddr_high"] << 12) | (store["vaddr"] & 0xFFF)
        same16b_pa = (store_paddr >> 4) == (query.s1_paddr >> 4)
        next16b_pa = (
            store["cross_16_byte"] == 1
            and (store_paddr >> 12) == (query.s1_paddr >> 12)
            and ((store_paddr >> 4) & 0xFF) + 1 == ((query.s1_paddr >> 4) & 0xFF)
        )
        same_line_pa = (store_paddr >> 6) == (query.s1_paddr >> 6)
        return same16b_pa or next16b_pa or (store["is_cbo"] == 1 and same_line_pa)

    paddr_match_slots = {
        slot
        for slot in overlap_candidates
        if physical_match(bank2[slot])
    }
    vaddr_forward_slots = {slot for slot, _ in candidates}
    return {
        "deq0": deq0,
        "upper0": upper0,
        "key_load": key_load,
        "key_upper": key_upper,
        "load_out_of_range": load_out_of_range,
        "domain_slots": domain_slots,
        "domain_limit": domain_limit,
        "forward_limit_value": forward_limit_value,
        "different_flag0": different_flag0,
        "low_segment": low_segment,
        "load_start": load_start,
        "load_bytes": load_bytes,
        "load_end": load_end,
        "load_page_tag": load_page_tag,
        "load_page_off": load_page_off,
        "is_next16b": is_next16b,
        "is_same16b": is_same16b,
        "same_line_vaddr": same_line_vaddr,
        "overlap": overlap,
        "selected_slot": selected_slot,
        "selected_store": selected_store,
        "selected_next16b": selected_next16b,
        "candidates": candidates,
        "overlap_candidates": overlap_candidates,
        "multi_match": multi_match,
        "full_overlap": full_overlap,
        "safe_forward": safe_forward,
        "cbo_fail": cbo_fail,
        "data_valid_vec": data_valid_vec,
        "unalign_match": unalign_match,
        "vaddr_forward_slots": vaddr_forward_slots,
        "paddr_match_slots": paddr_match_slots,
        "backward_delta": bool((not multi_match) or full_overlap),
    }


class ForwardCoverageSampler:
    """Feeds the formal derived coverage groups from immutable snapshots."""

    def __init__(self, recorder=None):
        # Share the environment's single CoverageRecorder so every group has
        # exactly one instance and appears once in the functional report.
        self._rec = recorder if recorder is not None else fc.CoverageRecorder()
        self._cycles = {}
        self._accepted_lanes = {}
        self._pending_kills = []
        self._pending_live = []
        self._prev_s0_valid = (0, 0, 0)
        self._prev_resp_valid = False
        self._seen_cancel = False

    # Compatibility accessor (the recorder is owned by the environment too).
    @property
    def recorder(self):
        return self._rec

    def _sample_completed(
        self, cycle, lane, query, actual, s0, s1, s2, uid, handles, checker
    ):
        analysis = _analyze(query, s0, s1, s2)
        if analysis is None:
            return
        A = analysis
        bank1 = s1["stores"]
        bank2 = s2["stores"]
        present1 = [
            (slot, st) for slot, st in bank1.items() if _store_present(st)
        ]
        selected_slot = A["selected_slot"]
        selected = A["selected_store"]
        handle = None
        if handles is not None and uid is not None:
            handle = handles.get(uid)
        source = ""
        if handle is not None:
            expected = getattr(handle, "expected", None)
            if expected is not None:
                source = getattr(expected, "source", "") or ""
        seed_mode = (
            fc.SEED_CONSTRAINED_RANDOM_FIXED
            if "random-seed" in source.lower()
            else fc.SEED_DIRECTED
        )

        # Kill kept-response control: every compared valid response is a kept
        # response; suppressed responses are sampled on the cancel due edge.
        self._rec.sample_kill(fc.KILL_KEPT_RESPONSE, fc.KILL_NEXT_UID_CLEAN)

        def geometry_match(st):
            return (
                A["is_same16b"](st)
                or A["is_next16b"](st)
                or (st["is_cbo"] == 1 and A["same_line_vaddr"](st))
            )

        matching_present = [
            (slot, st)
            for slot, st in present1
            if geometry_match(st) and A["overlap"](st)
        ]

        # ---- G-AGE ----
        deq0 = A["deq0"]
        upper0 = A["upper0"]
        load_out_of_range = A["load_out_of_range"]
        if load_out_of_range:
            age_region = fc.AGE_OUT_OF_WINDOW
        elif selected_slot is not None:
            age_region = fc.AGE_IN_WINDOW
        elif matching_present:
            if any(slot < deq0.value for slot, _ in matching_present):
                age_region = fc.AGE_RETIRED_BEFORE_DEQ
            else:
                age_region = fc.AGE_YOUNGER_THAN_LOAD
        else:
            age_region = fc.AGE_IN_WINDOW
        if A["key_load"] == 128 or A["key_upper"] == 128:
            wrap_phase = fc.WRAP_FULL_POOL_128_ENDPOINT
        elif deq0.first_flag != query.sq_idx.first_flag:
            wrap_phase = fc.WRAP_MULTI_FLAG
        elif (
            deq0.second_flag != query.sq_idx.second_flag
            or (deq0.value + min(A["domain_limit"], 64)) > 64
        ):
            wrap_phase = fc.WRAP_TWO_SEGMENTS
        else:
            wrap_phase = fc.WRAP_NONE
        load_range_bin = (
            fc.LOAD_BEYOND_UPPER if load_out_of_range else fc.LOAD_WITHIN_UPPER
        )
        domain_set = set(A["domain_slots"])
        has_invalid_domain = any(
            slot in domain_set
            and not st["addr_valid"]
            and geometry_match(st)
            and A["overlap"](st)
            for slot, st in present1
        )
        addr_filter = (
            fc.ADDR_VALID0_EXCLUDED
            if has_invalid_domain
            else fc.ADDR_VALID1_CONSIDERED
        )
        self._rec.sample_age(age_region, wrap_phase, load_range_bin, addr_filter)

        # ---- G-SELECT ----
        candidate_count = len(A["candidates"])
        if candidate_count == 0:
            count_bin = fc.CANDIDATE_NONE
            select_bin = fc.SELECT_NO_CANDIDATE
        elif candidate_count == 1:
            count_bin = fc.CANDIDATE_SINGLE
            select_bin = fc.SELECT_SINGLE_CANDIDATE
        else:
            count_bin = fc.CANDIDATE_MULTI
            select_bin = fc.SELECT_YOUNGEST_MULTI
        if selected is None:
            ready_bin = fc.YOUNGEST_READY
        elif A["data_valid_vec"]:
            ready_bin = fc.YOUNGEST_READY
        else:
            ready_bin = fc.YOUNGEST_NOT_READY_NO_FALLBACK
        if candidate_count >= 2:
            coverage_bin = (
                fc.COVERAGE_MULTI_FULL
                if A["full_overlap"]
                else fc.COVERAGE_MULTI_PARTIAL
            )
        else:
            coverage_bin = fc.COVERAGE_SINGLE_FULL
        self._rec.sample_select(
            count_bin,
            select_bin,
            ready_bin,
            coverage_bin,
            1 if actual.data_invalid_valid else 0,
        )

        # ---- G-BYTE-RANGE ----
        if selected is None:
            range_bin = (
                fc.RANGE_NO_OVERLAP if present1 else fc.RANGE_ALIGNED_SAME_16B
            )
        else:
            store_start = selected["vaddr"] & 0xF
            store_end = store_start + SIZE_BYTES[selected["size"]] - 1
            if A["selected_next16b"]:
                load_range_start = A["load_start"] + 16
                load_range_end = A["load_end"] + 16
            else:
                load_range_start = A["load_start"]
                load_range_end = A["load_end"]
            if (
                selected["cross_16_byte"] == 1
                or A["selected_next16b"]
                or store_end > 15
            ):
                range_bin = fc.RANGE_CROSS_16B_STORE
            elif store_end < load_range_end:
                range_bin = fc.RANGE_SHORTENED_NO_TAIL
            elif store_start == load_range_start:
                range_bin = fc.RANGE_ALIGNED_SAME_16B
            else:
                range_bin = fc.RANGE_UNALIGNED_OVERLAP
        load_cross_bin = (
            fc.LOAD_CROSSES_16B
            if A["load_end"] > 15
            else fc.LOAD_NO_CROSS_16B
        )
        self._rec.sample_byte_range(query.size, range_bin, load_cross_bin)

        # ---- G-BYTE-ROTATE ----
        if selected is not None:
            rot_offset = A["load_start"]
            rot_length = A["load_bytes"]
            if rot_length not in fc.ROTATION_LENGTHS:
                rot_offset, rot_length = 0, 1
        else:
            rot_offset, rot_length = 0, 1
        self._rec.sample_byte_rotate(rot_offset, rot_length)

        # ---- G-CROSS-16B ----
        if selected is not None:
            cross16_mode = (
                fc.CROSS16_NEXT_16B_HIT
                if A["selected_next16b"]
                else fc.CROSS16_SAME_16B
            )
        else:
            page_diff_rel = any(
                st["cross_16_byte"] == 1
                and ((st["vaddr"] >> 4) & 0xFF) + 1 == A["load_page_off"]
                and (st["vaddr"] >> 12) != A["load_page_tag"]
                for _, st in present1
            )
            any_diff_page = any(
                (st["vaddr"] >> 12) != A["load_page_tag"] for _, st in present1
            )
            short_no_cross = any(
                st["cross_16_byte"] == 0
                and ((st["vaddr"] >> 4) & 0xFF) + 1 == A["load_page_off"]
                and (st["vaddr"] >> 12) == A["load_page_tag"]
                for _, st in present1
            )
            if page_diff_rel or any_diff_page:
                cross16_mode = fc.CROSS16_PAGE_TAG_MISMATCH
            elif short_no_cross:
                cross16_mode = fc.CROSS16_SHORTENED_NO_CROSS
            else:
                cross16_mode = fc.CROSS16_SAME_16B
        page_rel = (
            fc.PAGE_DIFFERENT_PAGE
            if any(
                (st["vaddr"] >> 12) != A["load_page_tag"] for _, st in present1
            )
            else fc.PAGE_SAME_PAGE
        )
        self._rec.sample_cross16(cross16_mode, page_rel)

        # ---- G-CROSS-PAGE ----
        uq_entries = list(s1["unalign"])
        uq_active = [
            entry
            for entry in uq_entries
            if entry["valid"] == 1 or _unalign_payload_present(entry)
        ]
        if uq_active:
            categories = []
            for entry in uq_active:
                older = sq_ptr_is_before(entry["sq_idx"], query.sq_idx)
                after = sq_ptr_is_after(entry["sq_idx"], query.sq_idx)
                addr_match = (entry["paddr"] >> 4) == (query.s1_paddr >> 4)
                if entry["valid"] == 1 and older and addr_match:
                    rel = fc.CROSS_PAGE_OLDER_VALID_MATCH
                elif entry["valid"] == 1 and older and not addr_match:
                    rel = fc.CROSS_PAGE_ADDR_MISMATCH
                elif entry["valid"] == 1 and after:
                    rel = fc.CROSS_PAGE_YOUNGER_PAGE
                elif entry["valid"] == 1:
                    rel = fc.CROSS_PAGE_WRONG_SQ
                else:
                    rel = fc.CROSS_PAGE_INVALID_PAGE
                categories.append((rel, entry["index"]))
            priority = (
                fc.CROSS_PAGE_OLDER_VALID_MATCH,
                fc.CROSS_PAGE_ADDR_MISMATCH,
                fc.CROSS_PAGE_YOUNGER_PAGE,
                fc.CROSS_PAGE_WRONG_SQ,
                fc.CROSS_PAGE_INVALID_PAGE,
            )
            chosen_rel, chosen_item = min(
                categories, key=lambda item: priority.index(item[0])
            )
            self._rec.sample_cross_page(
                chosen_rel, chosen_item, 1 if actual.forward_invalid else 0
            )

        # ---- G-VAPA ----
        def physical_address(st):
            return (st["paddr_high"] << 12) | (st["vaddr"] & 0xFFF)

        alias_pair = False
        same_va_pair = False
        for first_index in range(len(present1)):
            first_store = present1[first_index][1]
            for second_index in range(first_index + 1, len(present1)):
                second_store = present1[second_index][1]
                if (
                    physical_address(first_store) == physical_address(second_store)
                    and (first_store["vaddr"] >> 12)
                    != (second_store["vaddr"] >> 12)
                ):
                    alias_pair = True
                if (
                    first_store["vaddr"] == second_store["vaddr"]
                    and first_store["paddr_high"] != second_store["paddr_high"]
                ):
                    same_va_pair = True
        if alias_pair:
            va_pa_rel = fc.VAPA_ALIAS_SAME_PA
        elif same_va_pair:
            va_pa_rel = fc.VAPA_SAME_VA_DIFF_PA
        elif A["paddr_match_slots"] != A["vaddr_forward_slots"]:
            va_pa_rel = fc.VAPA_SET_MISMATCH
        else:
            va_pa_rel = fc.VAPA_CONSISTENT
        safe_gating = (
            fc.SAFE_FORWARD_TRUE if A["safe_forward"] else fc.SAFE_FORWARD_FALSE
        )
        if actual.match_invalid:
            alias_guard = fc.ALIAS_BLOCKED_MATCH_INVALID
        elif actual.forward_invalid:
            alias_guard = fc.ALIAS_BLOCKED_FORWARD_INVALID
        elif actual.addr_invalid_valid or actual.data_invalid_valid:
            alias_guard = fc.ALIAS_BLOCKED_WAIT
        else:
            alias_guard = fc.ALIAS_NON_ALIAS_NO_FLAG
        changed_before_s2 = _live_field_changes(s1, s2)
        pa_changed_before = bool(
            changed_before_s2
            & {
                fc.LIVE_FIELD_PADDR,
                fc.LIVE_FIELD_CROSS16BYTE,
                fc.LIVE_FIELD_ISCBO,
            }
        )
        live_pa_bin = (
            fc.LIVE_PA_UPDATED_BEFORE_S2 if pa_changed_before else fc.LIVE_PA_STABLE
        )
        self._rec.sample_vapa(va_pa_rel, safe_gating, alias_guard, live_pa_bin)

        # ---- G-WAIT ----
        if query.load_wait_strict:
            wait_path_bin = (
                fc.WAIT_STRICT_SHADOWS_PRECISE
                if query.load_wait_bit
                else fc.WAIT_STRICT
            )
        elif query.load_wait_bit:
            wait_path_bin = fc.WAIT_PRECISE_MDP
        else:
            wait_path_bin = fc.WAIT_LOAD_WAIT_BIT0
        deq2 = s2["deq_ptr"]
        upper2 = s2["physical_queue_upper"]
        if query.load_wait_strict or not query.load_wait_bit:
            precise_state = fc.PRECISE_RETIRED
        else:
            wait_ptr = query.wait_sq_idx
            retired = sq_ptr_is_before(wait_ptr, deq2)
            out_of_window = sq_ptr_is_not_before(wait_ptr, upper2) and not retired
            if retired:
                precise_state = fc.PRECISE_RETIRED
            elif out_of_window:
                precise_state = fc.PRECISE_OUT_OF_WINDOW
            else:
                wait_store = bank2.get(wait_ptr.value)
                if wait_store is None or not wait_store["addr_valid"]:
                    precise_state = fc.PRECISE_IN_WINDOW_ADDR_VALID0
                else:
                    precise_state = fc.PRECISE_IN_WINDOW_ADDR_VALID1
        if actual.addr_invalid_valid:
            identity_src = (
                fc.IDENTITY_STRICT_LOAD_MINUS_ONE
                if query.load_wait_strict
                else fc.IDENTITY_PRECISE_WAIT_SQIDX
            )
        elif actual.data_invalid_valid:
            identity_src = fc.IDENTITY_DATA_SELECTED_SLOT
        else:
            identity_src = fc.IDENTITY_STRICT_LOAD_MINUS_ONE
        if actual.addr_invalid_valid:
            identity_ptr = actual.addr_invalid
        elif actual.data_invalid_valid:
            identity_ptr = actual.data_invalid
        else:
            identity_ptr = query.sq_idx
        in_window = sq_ptr_is_not_before(
            identity_ptr, deq2
        ) and sq_ptr_is_before(identity_ptr, upper2)
        if not in_window:
            identity_region = fc.IDENTITY_REGION_OUTSIDE_PHYSICAL_WINDOW
        elif deq2.first_flag != upper2.first_flag:
            identity_region = fc.IDENTITY_REGION_CROSS_FLAG
        elif identity_ptr.value < deq2.value:
            identity_region = fc.IDENTITY_REGION_LOW_SEGMENT
        else:
            identity_region = fc.IDENTITY_REGION_HIGH_SEGMENT
        if (
            actual.data_invalid_valid
            and selected_slot is not None
            and A["low_segment"](selected_slot)
        ):
            data_flag_src = fc.DATA_INVALID_FLAG_UPPER
        else:
            data_flag_src = fc.DATA_INVALID_FLAG_DEQ_OPERATION
        self._rec.sample_wait(
            wait_path_bin,
            precise_state,
            1 if actual.addr_invalid_valid else 0,
            1 if actual.data_invalid_valid else 0,
            identity_src,
            identity_region,
            data_flag_src,
        )

        # ---- G-CBO ----
        if selected is None:
            cbo_kind = fc.CBO_NORMAL_STORE
            cbo_dv = 1
            cbo_off = fc.CBO_SAME_16B_OFFSET
        else:
            if selected["is_cbo"]:
                cbo_kind = (
                    fc.CBO_ZERO_FORWARD
                    if selected["cbo_type"] == 3
                    else fc.CBO_OTHER_FORWARD_INVALID
                )
            else:
                cbo_kind = fc.CBO_NORMAL_STORE
            cbo_dv = 1 if selected["data_valid"] else 0
            if (selected["vaddr"] >> 4) == (query.vaddr >> 4):
                cbo_off = fc.CBO_SAME_16B_OFFSET
            elif (selected["vaddr"] >> 6) == (query.vaddr >> 6):
                cbo_off = fc.CBO_DIFFERENT_16B_SAME_CACHELINE
            else:
                cbo_off = fc.CBO_SAME_16B_OFFSET
        self._rec.sample_cbo(cbo_kind, cbo_dv, cbo_off)

        # ---- G-UQ ----
        if uq_active:
            entry = min(
                uq_active,
                key=lambda item: (0 if item["valid"] == 1 else 1, item["index"]),
            )
            uq_age_bin = (
                fc.UQ_OLDER_THAN_LOAD
                if sq_ptr_is_before(entry["sq_idx"], query.sq_idx)
                else fc.UQ_YOUNGER_THAN_LOAD
            )
            uq_addr_bin = (
                fc.UQ_ADDR_MATCH_PADDR_47_4
                if (entry["paddr"] >> 4) == (query.s1_paddr >> 4)
                else fc.UQ_ADDR_MISMATCH
            )
            self._rec.sample_uq(
                1 if entry["valid"] else 0,
                uq_age_bin,
                uq_addr_bin,
                1 if actual.forward_invalid else 0,
                entry["index"],
            )

        # ---- G-LIVE ----
        hold_bin = _snapshot_hold_kind(bank1, bank2, selected_slot)
        outcomes = _outcomes_for_response(actual)
        if changed_before_s2:
            for field in sorted(changed_before_s2):
                for outcome in outcomes:
                    self._rec.sample_live(
                        field, fc.LIVE_PHASE_S1_TO_S2_EDGE, hold_bin, outcome
                    )
        else:
            for outcome in outcomes:
                self._rec.sample_live(
                    fc.LIVE_FIELD_NONE, fc.LIVE_PHASE_NONE, hold_bin, outcome
                )
        self._pending_live.append(
            {
                "cycle": cycle,
                "lane": lane,
                "hold": hold_bin,
                "outcomes": outcomes,
                "vapa": (va_pa_rel, safe_gating, alias_guard),
            }
        )

        # ---- G-IDLE (disabled old UQ payload ignored control) ----
        if (
            not actual.forward_invalid
            and any(
                entry["valid"] == 0 and _unalign_payload_present(entry)
                for entry in uq_entries
            )
        ):
            self._rec.sample_idle(fc.IDLE_OLD_UQ_PAYLOAD_DISABLED, 1)

        # ---- G-CONCURRENT ----
        if (
            checker is not None
            and checker.outstanding() == 0
            and not checker.has_inflight()
        ):
            accepted_at_s0 = tuple(self._accepted_lanes.get(cycle - 2, ()))
            prev_cycle = self._cycles.get(cycle - 3)
            prev_same_lane = bool(
                prev_cycle is not None
                and prev_cycle["lanes"][lane]["s0_valid"] == 1
            )
            if prev_same_lane:
                conc_bin = fc.CONC_BACK_TO_BACK_SAME_LANE
            elif len(accepted_at_s0) >= 3:
                conc_bin = fc.CONC_THREE_LANES_SAME_CYCLE
            elif len(accepted_at_s0) == 2:
                conc_bin = fc.CONC_TWO_LANES
            else:
                conc_bin = fc.CONC_SINGLE_LANE
            self._rec.sample_concurrent(conc_bin, lane, 1, seed_mode)

    def observe(self, snapshot, result, *, handles=None, checker=None):
        if snapshot is None or result is None or snapshot.raw is None:
            return
        dec = _decode_cycle(snapshot)
        cycle = result.cycle
        self._cycles[cycle] = dec
        for old_cycle in [c for c in self._cycles if c < cycle - 3]:
            del self._cycles[old_cycle]
        s0 = self._cycles.get(cycle - 2)
        s1 = self._cycles.get(cycle - 1)
        s2 = dec
        prev_s0_valid = self._prev_s0_valid
        prev_resp_valid = self._prev_resp_valid
        cur_s0_valid = tuple(lane["s0_valid"] for lane in dec["lanes"])
        cur_resp_valid = any(
            snapshot.responses[lane].valid == 1 for lane in range(LANE_COUNT)
        )

        accepted_lanes = tuple(ev.lane for ev in result.lanes if ev.accepted)
        if accepted_lanes:
            self._accepted_lanes[cycle] = accepted_lanes
            for old_cycle in [
                c for c in self._accepted_lanes if c < cycle - 2
            ]:
                del self._accepted_lanes[old_cycle]

        for ev in result.lanes:
            if ev.cancelled:
                self._seen_cancel = True
                self._pending_kills.append({"lane": ev.lane, "due": cycle + 1})

        remaining_kills = []
        for pending in self._pending_kills:
            if pending["due"] == cycle:
                if snapshot.responses[pending["lane"]].valid == 0:
                    self._rec.sample_kill(
                        fc.KILL_SUPPRESSED_NO_RESPONSE, fc.KILL_NEXT_UID_CLEAN
                    )
            elif pending["due"] > cycle:
                remaining_kills.append(pending)
        self._pending_kills = remaining_kills

        old_pending_live = self._pending_live
        self._pending_live = []
        if old_pending_live and s1 is not None:
            changed_during = _live_field_changes(s1, s2)
            if changed_during:
                pa_during = changed_during & {
                    fc.LIVE_FIELD_PADDR,
                    fc.LIVE_FIELD_CROSS16BYTE,
                    fc.LIVE_FIELD_ISCBO,
                }
                for pending in old_pending_live:
                    if pending["cycle"] != cycle - 1:
                        continue
                    for field in changed_during:
                        for outcome in pending["outcomes"]:
                            self._rec.sample_live(
                                field,
                                fc.LIVE_PHASE_DURING_S2_VALID,
                                pending["hold"],
                                outcome,
                            )
                    if pa_during:
                        rel, safe_gating, alias_guard = pending["vapa"]
                        self._rec.sample_vapa(
                            rel,
                            safe_gating,
                            alias_guard,
                            fc.LIVE_PA_UPDATED_DURING_S2,
                        )

        # Cycle-level idle samples from the same snapshot.
        any_event = any(
            ev.accepted or ev.completed or ev.cancelled for ev in result.lanes
        )
        if (
            all(v == 0 for v in cur_s0_valid)
            and not cur_resp_valid
            and not any_event
        ):
            self._rec.sample_idle(fc.IDLE_INVALID_S0_NO_OBLIGATION, 0)
        if prev_resp_valid and not cur_resp_valid and all(v == 0 for v in cur_s0_valid):
            self._rec.sample_idle(fc.IDLE_DRAIN_AFTER_VALID, 0)
        if any(
            entry["valid"] == 0 and _unalign_payload_present(entry)
            for entry in dec["unalign"]
        ):
            self._rec.sample_idle(fc.IDLE_OLD_UQ_PAYLOAD_DISABLED, 0)
        for lane in range(LANE_COUNT):
            if dec["lanes"][lane]["s0_valid"] == 1 and prev_s0_valid[lane] == 0:
                self._rec.sample_idle(fc.IDLE_VALID_QUERY_AFTER_GAP, 0)

        if s0 is not None and s1 is not None:
            for ev in result.lanes:
                if not ev.completed:
                    continue
                actual = ev.completed_actual
                if actual is None or actual.valid != 1:
                    continue
                uid = ev.completed_uid
                query = _query_from_snapshots(s0, s1, ev.lane)
                if query is None:
                    continue
                self._sample_completed(
                    cycle, ev.lane, query, actual, s0, s1, s2, uid, handles, checker
                )

        self._prev_s0_valid = cur_s0_valid
        self._prev_resp_valid = cur_resp_valid
