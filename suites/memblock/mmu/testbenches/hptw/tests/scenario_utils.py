"""Shared helpers for HPTW scenario tests (not a test module)."""

from __future__ import annotations

from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import model_walk, walk_read_map


def records_between(env, start_cycle, end_cycle):
    return [rec for rec in env.history if start_cycle <= rec.index <= end_cycle]


def first_fire(records, attr):
    for rec in records:
        if getattr(rec, attr):
            return rec
    raise AssertionError(f"no record fired {attr}")


def walk_pairs(env, result):
    m_recs = [rec for rec in result.records if rec.m_fire]
    by_index = {rec.index: rec for rec in env.history}
    pairs = []
    for m_rec in m_recs:
        prot_rec = by_index.get(m_rec.index - 1)
        if prot_rec is None:
            raise AssertionError(f"missing protection-sample record before M at {m_rec.index}")
        pairs.append((prot_rec, m_rec))
    return pairs


async def run_walk(env, cfg, request, ptes, timeout_cycles=200):
    start, steps = model_walk(cfg, request, ptes)
    read_map = walk_read_map(steps, ptes)
    env.set_config(cfg)
    env.memory.set_map(read_map)
    result = await env.transact(request, timeout_cycles=timeout_cycles)
    return start, steps, read_map, result


def mbr_fire_counts(records):
    return {
        "m_fires": sum(rec.m_fire for rec in records),
        "b_fires": sum(rec.b_fire for rec in records),
        "br_fires": sum(rec.br_fire for rec in records),
        "r_fires": sum(rec.r_fire for rec in records),
    }
