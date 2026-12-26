"""Snapshot decoding and comparison helpers for VecRegionModule."""

from __future__ import annotations


def vpwb_events(snap):
    """Return all vector-register writebacks observed in one snapshot."""
    events = []
    for i in range(7):
        if snap[f"vpwb_{i}_wen"].as_int():
            events.append({
                "channel": i,
                "pdest": snap[f"vpwb_{i}_pdest"].as_int(),
                "data": snap[f"vpwb_{i}_data"].as_int(),
            })
    return events


def rob_events(snap):
    """Return all ROB writeback events observed in one snapshot."""
    events = []
    for i in range(6):
        if snap[f"rob_wb_{i}_valid"].as_int():
            item = {
                "channel": i,
                "flag": snap[f"rob_wb_{i}_flag"].as_int(),
                "robIdx": snap[f"rob_wb_{i}_value"].as_int(),
                "isFormer": snap[f"rob_wb_{i}_isFormer"].as_int(),
            }
            if i < 2:
                item["fflags"] = snap[f"rob_wb_{i}_fflags"].as_int()
            if i < 4:
                item["vxsat"] = snap[f"rob_wb_{i}_vxsat"].as_int()
                item["exc2"] = snap[f"rob_wb_{i}_exc2"].as_int()
            events.append(item)
    return events


def wakeup_events(snap):
    events = []
    for i in range(7):
        if snap[f"wakeup_{i}_wen"].as_int():
            events.append({
                "channel": i,
                "pdest": snap[f"wakeup_{i}_pdest"].as_int(),
                "delay": snap[f"wakeup_{i}_delay"].as_int(),
            })
    return events


def vstd_events(snap):
    events = []
    for q in (4, 5):
        if snap[f"vstd_out_{q}_valid"].as_int():
            events.append({
                "queue": q,
                "fuType": snap[f"vstd_out_{q}_fuType"].as_int(),
                "fuOpType": snap[f"vstd_out_{q}_fuOpType"].as_int(),
                "data": snap[f"vstd_out_{q}_data"].as_int(),
                "sq_first": snap[f"vstd_out_{q}_sq_first"].as_int(),
                "sq_second": snap[f"vstd_out_{q}_sq_second"].as_int(),
                "sq_value": snap[f"vstd_out_{q}_sq_value"].as_int(),
            })
    return events


def idle_signals(snap):
    """Return the tuple of all activity indicators expected quiet in idle."""
    values = []
    for i in range(7):
        values.append(snap[f"vpwb_{i}_wen"].as_int())
        values.append(snap[f"v0wb_{i}_wen"].as_int())
        values.append(snap[f"wakeup_{i}_wen"].as_int())
    values.append(snap["vlwb_wen"].as_int())
    values.append(snap["vlwakeup_wen"].as_int())
    for i in range(6):
        values.append(snap[f"rob_wb_{i}_valid"].as_int())
    for i in (6, 7, 8):
        values.append(snap[f"rob_vld_{i}_valid"].as_int())
    for q in (4, 5):
        values.append(snap[f"vstd_out_{q}_valid"].as_int())
    return tuple(values)


def summarize_window(snapshots):
    """Collect cycle-indexed events over a captured observation window."""
    summary = {
        "vpwb": [],
        "rob": [],
        "wakeup": [],
        "vstd": [],
        "idle_activity": [],
    }
    for cycle, snap in enumerate(snapshots, start=1):
        for ev in vpwb_events(snap):
            summary["vpwb"].append((cycle, ev))
        for ev in rob_events(snap):
            summary["rob"].append((cycle, ev))
        for ev in wakeup_events(snap):
            summary["wakeup"].append((cycle, ev))
        for ev in vstd_events(snap):
            summary["vstd"].append((cycle, ev))
        if any(idle_signals(snap)):
            summary["idle_activity"].append(cycle)
    return summary
