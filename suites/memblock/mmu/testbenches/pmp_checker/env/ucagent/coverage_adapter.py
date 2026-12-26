"""Coverage classification and sampling for the PMPChecker environment.

Every sample is derived from the real stable input group just driven and the
snapshot actually returned by the DUT for that group.  Sampling happens once
in the environment's unique consume path; the classifier itself is pure and
uses the independent model's selection of the same inputs.
"""

from __future__ import annotations

from suites.memblock.mmu.testbenches.pmp_checker import coverage as coverage_model
from suites.memblock.mmu.testbenches.pmp_checker.model import (
    DEBUG_WINDOW_HIGH,
    DEBUG_WINDOW_LOW,
    MASK48,
    PMA_FIELDS,
    PMP_FIELDS,
    entry_base,
)


def _field(entry, name):
    if isinstance(entry, dict):
        return int(entry[name])
    return int(getattr(entry, name))


def input_signature(config, request):
    """Return a comparable canonical description of one stable input group."""
    return {
        "mode": int(config.mode) & 0x3,
        "debug": int(config.debug) & 0x1,
        "addr": int(request.addr),
        "cmd": int(request.cmd) & 0x7,
        "pmp": tuple(
            tuple(_field(entry, name) for name in PMP_FIELDS)
            for entry in config.pmp
        ),
        "pma": tuple(
            tuple(_field(entry, name) for name in PMA_FIELDS)
            for entry in config.pma
        ),
    }


def _window_position(addr):
    addr = int(addr)
    if addr < DEBUG_WINDOW_LOW:
        return "below"
    if addr == DEBUG_WINDOW_LOW:
        return "in_low"
    if addr < DEBUG_WINDOW_HIGH:
        return "in_high"
    return "above"


def _range_labels(addr, entries):
    labels = set()
    addr = int(addr)
    for index, entry in enumerate(entries):
        if (_field(entry, "cfg_a") & 0x3) != 1:
            continue
        lower = 0 if index == 0 else entry_base(_field(entries[index - 1], "addr"))
        upper = entry_base(_field(entry, "addr"))
        prev_disabled = index > 0 and (_field(entries[index - 1], "cfg_a") & 0x3) == 0
        if lower > upper:
            labels.add("empty_inverted")
        elif lower == upper:
            labels.add("empty_equal")
        else:
            if lower <= addr < upper:
                if index == 0:
                    labels.add("first_item_zero_lower")
                if addr == lower:
                    labels.add("lower_inclusive_hit")
                if prev_disabled:
                    labels.add("disabled_prev_lower")
            elif addr == upper:
                labels.add("upper_exclusive_miss")
            if prev_disabled and lower > 0 and addr == lower - 1:
                labels.add("disabled_prev_lower")
    return labels


def _mask_labels(addr, entries):
    labels = set()
    addr = int(addr)
    for entry in entries:
        cfg_a = _field(entry, "cfg_a") & 0x3
        if cfg_a not in (2, 3):
            continue
        base = entry_base(_field(entry, "addr"))
        mask = _field(entry, "mask") & MASK48
        hit = (addr & (MASK48 ^ mask)) == (base & (MASK48 ^ mask))
        if hit and cfg_a == 2:
            labels.add("code2_match")
        if hit and cfg_a == 3:
            labels.add("code3_match")
        if mask == MASK48:
            labels.add("allones_match")
        elif mask != 0:
            labels.add("partial_match" if hit else "partial_nomatch")
        if hit and (_field(entry, "addr") & 0x3FF) != 0:
            labels.add("item_low10_ignored")
        if (mask & 0xFFF) == 0 and hit:
            labels.add("req_low12_compared")
        if (mask & 0xFFF) != 0:
            labels.add("req_low12_masked")
    return labels


def _priority_labels(config, state):
    labels = set()
    for table, entries, hits in (
        ("pmp", config.pmp, state["pmp_hits"]),
        ("pma", config.pma, state["pma_hits"]),
    ):
        if not hits:
            continue
        selected = hits[0]
        if selected == 0:
            labels.add("first_item_index0")
        if selected == 31:
            labels.add("last_item_index31")
        if selected > 0:
            labels.add("min_index_later")
        if len(hits) > 1:
            entry = entries[selected]
            if table == "pmp":
                bypass = state["H"] & (1 - (_field(entry, "cfg_l") & 1))
                r = (_field(entry, "cfg_r") & 1) | bypass
                w = (_field(entry, "cfg_w") & 1) | bypass
                x = (_field(entry, "cfg_x") & 1) | bypass
            else:
                r = _field(entry, "cfg_r") & 1
                w = _field(entry, "cfg_w") & 1
                x = _field(entry, "cfg_x") & 1
            if not (r and w and x):
                labels.add("min_index_first_reject")
            if table == "pmp" and state["H"] == 1:
                if (_field(entry, "cfg_l") & 1) == 1 and any(
                    (_field(entries[j], "cfg_l") & 1) == 0 for j in hits[1:]
                ):
                    labels.add("hlock_not_merged")
    if (
        state["pmp_index"] is not None
        and state["pma_index"] is not None
        and state["pmp_index"] != state["pma_index"]
    ):
        labels.add("cross_table_diff_index")
    if state["pmp_index"] is None or state["pma_index"] is None:
        labels.add("no_hit_default")
    return labels


def _pmp_labels(config, state):
    labels = set()
    mode = int(config.mode) & 0x3
    labels.add("mode0_0" if (mode & 1) == 0 else "mode0_1")
    if state["pmp_index"] is None:
        labels.add("pmp_miss")
    else:
        entry = config.pmp[state["pmp_index"]]
        locked = _field(entry, "cfg_l") & 1
        if state["H"] == 1 and locked == 0:
            labels.add("bypass_l0_h1")
            if not (state["pma_r"] and state["pma_w"] and state["pma_x"]):
                labels.add("bypass_not_pma")
        if state["H"] == 1 and locked == 1:
            labels.add("lock_l1_h1")
    return labels


def _pmp_cfg_l(config, state):
    if state["pmp_index"] is None:
        return 0
    return _field(config.pmp[state["pmp_index"]], "cfg_l") & 1


def _pma_cross(state):
    pmp_hit = state["pmp_index"] is not None
    pma_hit = state["pma_index"] is not None
    if pmp_hit and pma_hit:
        return "pmp_hit_pma_hit"
    if pmp_hit:
        return "pmp_hit_pma_miss"
    if pma_hit:
        return "pmp_miss_pma_hit"
    return "pmp_miss_pma_miss"


def _cmd_case_labels(cmd, state, actual):
    labels = set()
    rejected = bool(actual.ld or actual.st or actual.instr)
    if cmd == 3 and not rejected:
        labels.add("cmd3_no_reject")
    if cmd in (0, 4) and actual.st == 0 and actual.instr == 0:
        labels.add("unselected_zero")
    elif cmd in (1, 5) and actual.ld == 0 and actual.instr == 0:
        labels.add("unselected_zero")
    elif cmd in (2, 6) and actual.ld == 0 and actual.st == 0:
        labels.add("unselected_zero")
    elif cmd == 3 and not rejected:
        labels.add("unselected_zero")
    elif cmd == 7 and actual.st == 0:
        labels.add("unselected_zero")
    if cmd in (0, 1, 2, 3, 6, 7) and state["T"] == 0:
        labels.add("normal_t0")
    if cmd == 4 and state["T"] == 0 and actual.ld == 1:
        labels.add("atomic_t0_reject")
    if cmd == 5 and state["T"] == 0 and actual.st == 1:
        labels.add("atomic_t0_reject")
    if cmd == 7 and actual.ld == 1 and actual.instr == 1:
        labels.add("cmd7_dual_reject")
    return labels


def _comb_labels(previous, current, actual, state):
    labels = set()
    if previous is None:
        return labels
    if previous == current:
        labels.add("repeat_group")
        return labels
    changed = []
    if previous["addr"] != current["addr"]:
        changed.append("single_address_change")
    if previous["cmd"] != current["cmd"]:
        changed.append("single_cmd_change")
    if previous["mode"] != current["mode"]:
        changed.append("single_mode_change")
    if previous["debug"] != current["debug"]:
        changed.append("single_debug_change")
    entry_changes = 0
    for table in ("pmp", "pma"):
        for before, after in zip(previous[table], current[table]):
            if before != after:
                entry_changes += 1
    if entry_changes == 1:
        changed.append("single_entry_change")
    if len(changed) == 1:
        labels.add(changed[0])
    expected = state["response"]
    if (
        int(actual.ld) == expected["ld"]
        and int(actual.st) == expected["st"]
        and int(actual.instr) == expected["instr"]
        and int(actual.mmio) == expected["mmio"]
        and int(actual.atomic) == expected["atomic"]
    ):
        labels.add("no_history_after_change")
    return labels


def sample_group(config, request, actual, state, previous_signature):
    """Sample every formal coverage group from one real input/output group."""
    addr = int(request.addr)
    debug = int(config.debug) & 1
    cmd = int(request.cmd) & 0x7

    cfg_a_codes = {
        _field(entry, "cfg_a") & 0x3
        for table in (config.pmp, config.pma)
        for entry in table
    }
    for code in sorted(cfg_a_codes):
        coverage_model.sample_region_config(code)

    range_labels = _range_labels(addr, config.pmp) | _range_labels(
        addr, config.pma
    )
    for label in sorted(range_labels):
        coverage_model.sample_region_range(label)

    mask_labels = _mask_labels(addr, config.pmp) | _mask_labels(
        addr, config.pma
    )
    for label in sorted(mask_labels):
        coverage_model.sample_region_mask(label)

    for label in sorted(_priority_labels(config, state)):
        coverage_model.sample_region_priority(label)

    coverage_model.sample_window_gate(_window_position(addr), debug)

    cfg_l = _pmp_cfg_l(config, state)
    for label in sorted(_pmp_labels(config, state)):
        coverage_model.sample_permission_pmp(
            int(config.mode) & 0x3, label, state["H"], cfg_l
        )

    attr_persist = (
        "cmd_rejected_attr_kept"
        if (actual.ld or actual.st or actual.instr)
        else "allowed_attr"
    )
    coverage_model.sample_permission_pma(
        state["pma_r"],
        state["pma_w"],
        state["pma_x"],
        state["pma_c"],
        state["pma_t"],
        _pma_cross(state),
        attr_persist,
    )

    rwxct = (
        (state["R"] & 1)
        | ((state["W"] & 1) << 1)
        | ((state["X"] & 1) << 2)
        | ((state["C"] & 1) << 3)
        | ((state["T"] & 1) << 4)
    )
    for label in sorted(_cmd_case_labels(cmd, state, actual)):
        coverage_model.sample_response_cmd(cmd, rwxct, label)

    current_signature = input_signature(config, request)
    for label in sorted(_comb_labels(previous_signature, current_signature, actual, state)):
        coverage_model.sample_combinational(label)
    return current_signature
