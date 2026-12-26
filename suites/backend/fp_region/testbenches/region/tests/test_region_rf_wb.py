"""Template entries for the remaining RF/WB scenarios.

Each entry carries the real verification scenario id from
docs/spec/verification/FltRegionModule.md and records the planned legal
stimulus, independent expected result and completion obligation. The bodies
are explicit placeholders until the batch implementation stage; they must not
be counted as DUT evidence.
"""
from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.region.checker import expected_wb, normalize_writebacks
from suites.backend.fp_region.testbenches.region.env import bundle as port_bundle
from suites.backend.fp_region.testbenches.region.tests.scenario_helpers import f32, preload, wb_by_rob
from suites.backend.fp_region.testbenches.region.transactions import (
    CMP_FEQ,
    FMT_F32,
    FU_FALU,
    FU_FMUL,
    OP_FADD,
    OP_FMA_ADD,
    Uop,
    alu_op,
    fcmp_op,
    make_opcode,
)


def _pulses(snapshots, wen_key, fields):
    rows = []
    for cyc, s in snapshots:
        if s[wen_key]:
            rows.append({"cycle": cyc, **{f: s[f] for f in fields}})
    return rows


@pytest.mark.asyncio
@pytest.mark.scenario("S-RF")
async def test_rf_write_read_and_same_addr(region__env, ut_check, region__model):
    """S-RF (CK-RF-ACCESS): write known values through legal writeback to
    several pdest, then read them back via dependent operations and the top
    read ports; also cover same-cycle same-address read/write.

    Expected: read values match independent register history; same-address
    read/write follows the confirmed forwarding/old-value rule.
    Completion: every written address is read back and compared, no stale
    value remains. Covers M-RF-WRITE-READ and M-RF-SAMEADDR.
    """
    env = region__env
    model = region__model
    vals = {
        10: f32(0x3F800000),  # 1.0
        11: f32(0x40000000),  # 2.0
        12: f32(0x40800000),  # 4.0
        13: f32(0x41000000),  # 8.0
    }
    ports = (2, 6, 7, 8)
    for i, (addr, val) in enumerate(vals.items()):
        await env.write_fp_reg(addr, val, port=ports[i])
    snap01 = await env.vec_read_multi([(0, 10, 60), (1, 11, 61)], cycles=2)
    snap23 = await env.vec_read_multi([(0, 12, 62), (1, 13, 63)], cycles=2)
    vec_reads = {
        10: snap01["out_toVecRegion_is2RdDataNext_0_0_0_data"],
        11: snap01["out_toVecRegion_is2RdDataNext_1_0_0_data"],
        12: snap23["out_toVecRegion_is2RdDataNext_0_0_0_data"],
        13: snap23["out_toVecRegion_is2RdDataNext_1_0_0_data"],
    }
    d_a, f_a = model.fadd(FMT_F32, vals[10], vals[11])
    d_b, f_b = model.fadd(FMT_F32, vals[12], vals[13])
    a = alu_op(OP_FADD, FMT_F32, psrc_0=10, psrc_1=11, pdest=14, rob_value=60)
    b = alu_op(OP_FADD, FMT_F32, psrc_0=12, psrc_1=13, pdest=15, rob_value=61)
    await env.offer(a, 0, 0)
    await env.offer(b, 1, 0)
    await env.finish(timeout_cycles=40, observe_cycles=2)
    snap_14 = await env.vec_read_multi([(0, 14, 64)], cycles=2)
    read14 = snap_14["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    expected = {
        "vec_reads": vals,
        "pipeline_writebacks": [
            expected_wb(pipe=0, pdest=14, data=d_a, fflags=f_a, rob_value=60),
            expected_wb(pipe=1, pdest=15, data=d_b, fflags=f_b, rob_value=61),
        ],
        "read_back_pipeline_value": d_a,
    }
    actual = {
        "vec_reads": vec_reads,
        "pipeline_writebacks": normalize_writebacks(env.events),
        "read_back_pipeline_value": read14,
    }
    ut_check("M-RF-WRITE-READ", expected=expected, actual=actual)
    env.coverage.sample_rf(rf_access=0, arb_load=0)

    # Same-address read/write: hold a vec read on address 20 while a producer
    # uop writes a new value to the same address. The read must only ever show
    # the old or the new value (never a corrupted mix) and settle on the new.
    await env.reset()
    old = f32(0x3F800000)  # 1.0
    await env.write_fp_reg(1, old, port=6)
    await env.write_fp_reg(2, f32(0x40000000), port=7)
    await env.write_fp_reg(20, old, port=8)
    pre = await env.vec_read_multi([(0, 20, 65)], cycles=2)
    pre_read = pre["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    new_data, new_flags = model.fadd(FMT_F32, old, f32(0x40000000))
    prod = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=20, rob_value=70)
    await env.offer(prod, 0, 0)
    start = len(env.snapshots)
    await env.vec_read_multi([(0, 20, 66)], cycles=16)
    # First captured edge still reflects the previous read address; the read
    # address 20 is registered at that edge and visible from the next one.
    window = [s["out_toVecRegion_is2RdDataNext_0_0_0_data"]
              for _, s in env.snapshots[start + 1:]]
    await env.finish(timeout_cycles=40, observe_cycles=2)
    prod_ev = [e for e in env.events if e.rob_value == 70]
    same_expected = {
        "initial_read": old,
        "allowed_values_only": True,
        "saw_old": True,
        "saw_new": True,
        "final_read": new_data,
        "producer": [expected_wb(pipe=0, pdest=20, data=new_data, fflags=new_flags,
                                 rob_value=70)],
    }
    same_actual = {
        "initial_read": pre_read,
        "allowed_values_only": all(v in (old, new_data) for v in window),
        "saw_old": old in window,
        "saw_new": new_data in window,
        "final_read": window[-1] if window else -1,
        "producer": normalize_writebacks(prod_ev),
    }
    ut_check("M-RF-SAMEADDR", expected=same_expected, actual=same_actual)
    env.coverage.sample_rf(rf_access=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-RF-ARB")
async def test_rf_arbiter_concurrent_requests(region__env, ut_check, region__model):
    """S-RF-ARB (CK-RF-ARB): issue multiple pipelines in the same cycle with
    different psrc plus int/vec read requests to create port contention.

    Expected: each granted request returns the value of its address; conflicting
    requests complete within a bounded number of cycles with no wrong data.
    Completion: all concurrent request results and read-port data compared.
    Covers M-ARB-CONCURRENT.
    """
    env = region__env
    model = region__model
    vals = {
        1: f32(0x3F800000), 2: f32(0x40000000), 3: f32(0x40800000),
        4: f32(0x41000000), 5: f32(0x3F000000), 6: f32(0x40400000),
    }
    await preload(env, vals)
    pairs = [(1, 2, 0, 150, 160), (2, 3, 1, 151, 161),
             (3, 4, 2, 152, 162), (4, 1, 3, 153, 163)]
    entries = []
    expected_wbs = []
    for p0, p1, g, rob, pdest in pairs:
        u = alu_op(OP_FADD, FMT_F32, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fadd(FMT_F32, vals[p0], vals[p1])
        expected_wbs.append(expected_wb(pipe=g, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        entries.append((u, g, 0))
    await env.offer_many(entries)
    snap = await env.vec_read_multi([(0, 5, 70), (1, 6, 71)], cycles=4)
    rd0 = snap["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    rd1 = snap["out_toVecRegion_is2RdDataNext_1_0_0_data"]
    fail0 = snap["out_toVecRegion_is1RdDataFailNext_0_0_0"]
    fail1 = snap["out_toVecRegion_is1RdDataFailNext_1_0_0"]
    await env.finish(timeout_cycles=60, observe_cycles=2)
    expected = {
        "writebacks": expected_wbs,
        "vec_reads": {0: vals[5], 1: vals[6]},
        "vec_fail": {0: 0, 1: 0},
    }
    actual = {
        "writebacks": normalize_writebacks(env.events),
        "vec_reads": {0: rd0, 1: rd1},
        "vec_fail": {0: fail0, 1: fail1},
    }
    ut_check("M-ARB-CONCURRENT", expected=expected, actual=actual)
    env.coverage.sample_rf(arb_load=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-BYPASS")
async def test_bypass_forward_and_rf_fallback(region__env, ut_check, region__model):
    """S-BYPASS (CK-BYPASS): submit a producer uop followed back-to-back by a
    consumer of its pdest (adjacent cycle and gap >= 2 cycles).

    Expected: consumer result matches independent expectation; bypass hit does
    not wait for RF writeback, and after the bypass window the RF read matches.
    Completion: both dependency chains' writebacks and timing compared.
    Covers M-BYPASS-FWD and M-BYPASS-RF.
    """
    env = region__env
    model = region__model
    a_bits, b_bits, c_bits = f32(0x3F800000), f32(0x40000000), f32(0x40800000)
    prod_data, prod_flags = model.fadd(FMT_F32, a_bits, b_bits)          # 3.0
    cons_data, cons_flags = model.fadd(FMT_F32, prod_data, c_bits)       # 7.0
    await preload(env, {1: a_bits, 2: b_bits, 3: c_bits})

    # Back-to-back producer/consumer: consumer waits on producer pdest 80.
    prod = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=80, rob_value=200)
    cons = alu_op(OP_FADD, FMT_F32, psrc_0=80, psrc_1=3, pdest=81, rob_value=201,
                  srcState_0=0)
    await env.offer(prod, 0, 0)
    await env.offer(cons, 0, 1)
    await env.finish(timeout_cycles=40, observe_cycles=2)
    by_rob = wb_by_rob(env)
    gap = (by_rob[201].cycle - by_rob[200].cycle) if (200 in by_rob and 201 in by_rob) else None
    fwd_expected = {
        "producer": [expected_wb(pipe=0, pdest=80, data=prod_data, fflags=prod_flags,
                                 rob_value=200)],
        "consumer": [expected_wb(pipe=0, pdest=81, data=cons_data, fflags=cons_flags,
                                 rob_value=201)],
        "ordered": True,
        "bounded_gap": True,
    }
    fwd_actual = {
        "producer": normalize_writebacks([by_rob[200]]) if 200 in by_rob else [],
        "consumer": normalize_writebacks([by_rob[201]]) if 201 in by_rob else [],
        "ordered": gap is not None and gap > 0,
        "bounded_gap": gap is not None and gap <= 12,
    }
    ut_check("M-BYPASS-FWD", expected=fwd_expected, actual=fwd_actual)
    env.coverage.sample_rf(bypass_path=0)

    # RF fallback: producer completes and value reaches RF before consumer is
    # submitted with srcState=1 (source already available in register file).
    await env.reset()
    await preload(env, {1: a_bits, 2: b_bits, 3: c_bits})
    prod2 = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=90, rob_value=210)
    await env.send(prod2, group=0, sub=0, timeout_cycles=40)
    await env.cycles(6)
    snap = await env.vec_read_request(90, slot=0, cycles=2)
    rf_value = snap["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    cons2 = alu_op(OP_FADD, FMT_F32, psrc_0=90, psrc_1=3, pdest=91, rob_value=211,
                   srcState_0=1)
    await env.send(cons2, group=0, sub=1, timeout_cycles=40)
    await env.finish(timeout_cycles=40, observe_cycles=2)
    by_rob2 = wb_by_rob(env)
    rf_expected = {
        "rf_read": prod_data,
        "producer": [expected_wb(pipe=0, pdest=90, data=prod_data, fflags=prod_flags,
                                 rob_value=210)],
        "consumer": [expected_wb(pipe=0, pdest=91, data=cons_data, fflags=cons_flags,
                                 rob_value=211)],
    }
    rf_actual = {
        "rf_read": rf_value,
        "producer": normalize_writebacks([by_rob2[210]]) if 210 in by_rob2 else [],
        "consumer": normalize_writebacks([by_rob2[211]]) if 211 in by_rob2 else [],
    }
    ut_check("M-BYPASS-RF", expected=rf_expected, actual=rf_actual)
    env.coverage.sample_rf(bypass_path=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB")
async def test_writeback_broadcast_and_topdown(region__env, ut_check, region__model):
    """S-WB (CK-WB-BROADCAST): submit legal uops with distinct pdest/robIdx
    across multiple pipelines producing same/adjacent-cycle writebacks and
    check every broadcast channel.

    Expected: pdest/data/robIdx/fflags consistent and exactly once across
    fpWbNext/fpWb/rob/wakeup channels; topdown count equals actual issues.
    Completion: all channels and topdown count compared, writeback count
    conserved. Covers M-WB-FPWB, M-WB-ROB, M-WB-WAKEUP, M-WB-TOPDOWN.
    """
    env = region__env
    model = region__model
    vals = {1: f32(0x3F800000), 2: f32(0x40000000),
            3: f32(0x40800000), 4: f32(0x41000000)}
    await preload(env, vals)
    cases = [
        (1, 2, 0, 160, 20),
        (2, 3, 1, 161, 21),
        (3, 4, 2, 162, 22),
        (4, 1, 3, 163, 23),
    ]
    entries = []
    expected_wbs = []
    for p0, p1, g, pdest, rob in cases:
        u = alu_op(OP_FADD, FMT_F32, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fadd(FMT_F32, vals[p0], vals[p1])
        expected_wbs.append(expected_wb(pipe=g, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        entries.append((u, g, 0))
    start = len(env.snapshots)
    await env.offer_many(entries)
    await env.finish(timeout_cycles=60, observe_cycles=4)
    window = env.snapshots[start:]
    wb_by_pipe = {r["pipe"]: r for r in expected_wbs}
    wbnext_cycles = {e.pipe: e.cycle for e in env.events if e.kind == "fpWbNext"}

    fpwb_rows, vecwb_rows, rob_rows, wake_rows = {}, {}, {}, {}
    offset_ok = True
    for i in range(4):
        rows = _pulses(window, f"out_fpWb_{i}_wen",
                       [f"out_fpWb_{i}_pdest", f"out_fpWb_{i}_data"])
        fpwb_rows[i] = [{"pdest": r[f"out_fpWb_{i}_pdest"],
                         "data": r[f"out_fpWb_{i}_data"]} for r in rows]
        if len(rows) == 1 and i in wbnext_cycles:
            offset_ok = offset_ok and (rows[0]["cycle"] == wbnext_cycles[i] + 1)
        else:
            offset_ok = False
        vrows = _pulses(window, f"out_toVecRegion_wbWakeUp_{i}_wen",
                        [f"out_toVecRegion_wbWakeUp_{i}_pdest", f"out_toVecRegion_wb0_{i}"])
        vecwb_rows[i] = [{"pdest": r[f"out_toVecRegion_wbWakeUp_{i}_pdest"],
                          "data": r[f"out_toVecRegion_wb0_{i}"]} for r in vrows]
        rrows = _pulses(window, f"out_toRob_writeback_{i}_0_valid",
                        [f"out_toRob_writeback_{i}_0_bits_robIdx_value",
                         f"out_toRob_writeback_{i}_0_bits_robIdx_flag",
                         f"out_toRob_writeback_{i}_0_bits_fflags"])
        rob_rows[i] = [{"rob": r[f"out_toRob_writeback_{i}_0_bits_robIdx_value"],
                        "flag": r[f"out_toRob_writeback_{i}_0_bits_robIdx_flag"],
                        "fflags": r[f"out_toRob_writeback_{i}_0_bits_fflags"]} for r in rrows]
        wrows = _pulses(window, f"out_toDispatch_wakeUpFp_{i}_wen",
                        [f"out_toDispatch_wakeUpFp_{i}_pdest"])
        wake_rows[i] = [{"pdest": r[f"out_toDispatch_wakeUpFp_{i}_pdest"]} for r in wrows]

    exp_fpwb = {i: [{"pdest": wb_by_pipe[i]["pdest"], "data": wb_by_pipe[i]["data"]}]
                for i in range(4)}
    exp_rob = {i: [{"rob": wb_by_pipe[i]["rob_value"], "flag": wb_by_pipe[i]["rob_flag"],
                    "fflags": wb_by_pipe[i]["fflags"]}] for i in range(4)}
    exp_wake = {i: [{"pdest": wb_by_pipe[i]["pdest"]}] for i in range(4)}
    ut_check("M-WB-FPWB",
             expected={"fpWbNext": expected_wbs, "fpWb": exp_fpwb,
                       "vec_wb0": exp_fpwb, "fpWb_offset_one_cycle": True},
             actual={"fpWbNext": normalize_writebacks(env.events), "fpWb": fpwb_rows,
                     "vec_wb0": vecwb_rows, "fpWb_offset_one_cycle": offset_ok})
    ut_check("M-WB-ROB", expected=exp_rob, actual=rob_rows)
    issued_total = sum(s["out_toTopDownMod_uopTopDown_uopsIssuedCnt"] for _, s in window)
    issued_cycles = sum(s["out_toTopDownMod_uopTopDown_uopsIssued"] for _, s in window)
    issued_consistent = all(
        (s["out_toTopDownMod_uopTopDown_uopsIssued"] == 1)
        == (s["out_toTopDownMod_uopTopDown_uopsIssuedCnt"] > 0)
        for _, s in window
    )
    no_store_ok = all(s["out_toTopDownMod_uopTopDown_noStoreIssued"] == 1 for _, s in window)
    ut_check("M-WB-TOPDOWN",
             expected={"total_issued": 4, "issued_cycles_between_1_and_4": True,
                       "issued_consistent": True, "no_store_issued": True},
             actual={"total_issued": issued_total,
                     "issued_cycles_between_1_and_4": 1 <= issued_cycles <= 4,
                     "issued_consistent": issued_consistent,
                     "no_store_issued": no_store_ok})
    env.coverage.sample_wb(wb_channel=3)

    # int wakeupF2I channel from a gpWen uop on pipe 0
    await env.reset()
    await preload(env, {1: vals[1], 2: vals[2]})
    cmp_data, cmp_flags = model.fcmp(FMT_F32, "feq", vals[1], vals[1])
    start2 = len(env.snapshots)
    cmp_uop = fcmp_op(CMP_FEQ, FMT_F32, psrc_0=1, psrc_1=1, pdest=164, rob_value=24)
    await env.offer(cmp_uop, 0, 0)
    await env.finish(timeout_cycles=40, observe_cycles=4)
    window2 = env.snapshots[start2:]
    f2i_rows = _pulses(window2, "out_toIntRegion_wakeupF2I_wen",
                       ["out_toIntRegion_wakeupF2I_pdest"])
    f2i_actual = [{"pdest": r["out_toIntRegion_wakeupF2I_pdest"]} for r in f2i_rows]
    gp_expected = [expected_wb(kind="gpWbNext", pipe=0, pdest=164, data=cmp_data,
                               fflags=cmp_flags, rob_value=24)]
    ut_check("M-WB-WAKEUP",
             expected={"dispatch": exp_wake, "vec_wb0": exp_fpwb,
                       "int_wakeupF2I": [{"pdest": 164}],
                       "gp_writeback": gp_expected},
             actual={"dispatch": wake_rows, "vec_wb0": vecwb_rows,
                     "int_wakeupF2I": f2i_actual,
                     "gp_writeback": normalize_writebacks(env.events)})
    env.coverage.sample_wb(wb_channel=0)
    env.coverage.sample_wb(wb_channel=1)
    env.coverage.sample_wb(wb_channel=2)


@pytest.mark.asyncio
@pytest.mark.scenario("S-BUSYTABLE")
async def test_busy_table_occupancy_and_blocking(region__env, ut_check, region__model):
    """S-BUSYTABLE (CK-BUSYTABLE): submit uops occupying different function/
    writeback ports and drive busyTableI2F, observing busy table output and
    blocking.

    Expected: busyTableF2I matches the independent occupancy model; when busy
    the corresponding uop does not write back out of order; recovers after
    release.
    Completion: busy output sequence and writeback order compared within a
    bounded window. Covers M-BUSY-OCCUPY.
    """
    env = region__env
    model = region__model
    a_bits, b_bits = f32(0x3F800000), f32(0x40000000)
    d_add, f_add = model.fadd(FMT_F32, a_bits, b_bits)
    d_cmp, f_cmp = model.fcmp(FMT_F32, "feq", a_bits, a_bits)

    # Part A: one gpWen uop on pipe 0 occupies the 3-stage gpWen tracker;
    # independent model predicts the one-hot shift 4 -> 2 -> 1 -> 0.
    await env.reset()
    await preload(env, {1: a_bits, 2: b_bits})
    cmp_uop = fcmp_op(CMP_FEQ, FMT_F32, psrc_0=1, psrc_1=1, pdest=120, rob_value=220)
    await env.offer(cmp_uop, 0, 0)
    await env.finish(timeout_cycles=40, observe_cycles=6)
    seq = [s["out_toIntRegion_busyTableF2I"] for _, s in env.snapshots]
    nonzero = [v for v in seq if v != 0]
    occ_expected = {
        "writebacks": [expected_wb(kind="gpWbNext", pipe=0, pdest=120, data=d_cmp,
                                   fflags=f_cmp, rob_value=220)],
        "busy_nonzero_sequence": [4, 2, 1],
        "reset_busy": 0,
    }
    occ_actual = {
        "writebacks": normalize_writebacks(env.events),
        "busy_nonzero_sequence": nonzero,
        "reset_busy": seq[0] if seq else -1,
    }
    ut_check("M-BUSY-OCCUPY", expected=occ_expected, actual=occ_actual)

    # Part B: fpWen-only uop on pipe 0 must not assert gpWen busy bits.
    await env.reset()
    await preload(env, {1: a_bits, 2: b_bits})
    add_uop = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=121, rob_value=221)
    await env.offer(add_uop, 0, 0)
    await env.finish(timeout_cycles=40, observe_cycles=4)
    seq_add = [s["out_toIntRegion_busyTableF2I"] for _, s in env.snapshots]
    add_expected = {
        "writebacks": [expected_wb(pipe=0, pdest=121, data=d_add, fflags=f_add,
                                   rob_value=221)],
        "busy_all_zero": True,
    }
    add_actual = {
        "writebacks": normalize_writebacks(env.events),
        "busy_all_zero": all(v == 0 for v in seq_add),
    }
    ut_check("M-BUSY-OCCUPY", expected=add_expected, actual=add_actual)

    # Part C: busyTableI2F bit for latency=1 blocks the latency=1 pipe-0 uop
    # until released, then the uop completes with the independent value.
    await env.reset()
    await preload(env, {1: a_bits, 2: b_bits})
    await env.set_busy_i2f(2)
    block_uop = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=122, rob_value=222)
    await env.offer(block_uop, 0, 0)
    await env.cycles(10)
    blocked_events = [e for e in env.events if e.rob_value == 222]
    await env.set_busy_i2f(0)
    await env.finish(timeout_cycles=40, observe_cycles=2)
    block_expected = {
        "blocked_while_busy": 0,
        "writebacks": [expected_wb(pipe=0, pdest=122, data=d_add, fflags=f_add,
                                   rob_value=222)],
        "busy_released_zero": True,
    }
    block_actual = {
        "blocked_while_busy": len(blocked_events),
        "writebacks": normalize_writebacks(env.events),
        "busy_released_zero":
            env.latest_snapshot()["out_toIntRegion_busyTableF2I"] == 0,
    }
    ut_check("M-BUSY-OCCUPY", expected=block_expected, actual=block_actual)
    env.coverage.sample_wb(busy_state=1)
    env.coverage.sample_wb(busy_state=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-INT2FP")
async def test_int2fp_wakeup_and_writeback_forward(region__env, ut_check, region__model):
    """S-INT2FP (CK-INT2FP): drive in_fromIntRegion fpWbNext/fpWbM3Wakeup/
    loadFpWbM4Wakeup/wakeupFromI2F with same/offset-cycle combinations against
    FP pipeline writebacks.

    Expected: int-region wakeup/writeback forwarded to outputs without loss;
    merged result with FP writeback matches independent expectation.
    Completion: each forwarded output and merged result compared.
    Covers M-INT2FP-FORWARD.
    """
    env = region__env
    model = region__model
    val6 = f32(0x40400000)  # 3.0
    val2 = f32(0x3F800000)  # 1.0

    # Part A: int fpWbNext_6_0 -> wb0_4 / out_fpWb_4 / vec wakeup 4
    start = len(env.snapshots)
    await env.write_fp_reg(140, val6, port=6)
    window = env.snapshots[start:]
    wb4 = _pulses(window, "out_fpWb_4_wen",
                  ["out_fpWb_4_pdest", "out_fpWb_4_data"])
    wu4 = _pulses(window, "out_toVecRegion_wbWakeUp_4_wen",
                  ["out_toVecRegion_wbWakeUp_4_pdest", "out_toVecRegion_wb0_4"])
    rd140 = await env.vec_read_multi([(0, 140, 80)], cycles=2)
    rd140_val = rd140["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    part_a_expected = {
        "fpWb_4": [{"pdest": 140, "data": val6}],
        "vec_wakeup_4": [{"pdest": 140, "data": val6}],
        "rf_read": val6,
    }
    part_a_actual = {
        "fpWb_4": [{"pdest": r["out_fpWb_4_pdest"], "data": r["out_fpWb_4_data"]}
                   for r in wb4],
        "vec_wakeup_4": [{"pdest": r["out_toVecRegion_wbWakeUp_4_pdest"],
                          "data": r["out_toVecRegion_wb0_4"]} for r in wu4],
        "rf_read": rd140_val,
    }

    # Part B: int fpWbNext_2_0 -> merged pipe-0 writeback channel + fpExuOut
    start = len(env.snapshots)
    await env.write_fp_reg(141, val2, port=2)
    window = env.snapshots[start:]
    wb0 = _pulses(window, "out_fpWb_0_wen",
                  ["out_fpWb_0_pdest", "out_fpWb_0_data"])
    exu0 = _pulses(window, "out_toIntRegion_fpExuOut_0_0_bits_toFpRf_valid",
                   ["out_toIntRegion_fpExuOut_0_0_bits_pdest",
                    "out_toIntRegion_fpExuOut_0_0_bits_toFpRf_bits"])
    part_b_expected = {
        "fpWb_0": [{"pdest": 141, "data": val2}],
        "fpExuOut_0_0": [{"pdest": 141, "data": val2}],
    }
    part_b_actual = {
        "fpWb_0": [{"pdest": r["out_fpWb_0_pdest"], "data": r["out_fpWb_0_data"]}
                   for r in wb0],
        "fpExuOut_0_0": [{"pdest": r["out_toIntRegion_fpExuOut_0_0_bits_pdest"],
                          "data": r["out_toIntRegion_fpExuOut_0_0_bits_toFpRf_bits"]}
                         for r in exu0],
    }
    ut_check("M-INT2FP-FORWARD",
             expected={"fpWbNext_6_0": part_a_expected,
                       "fpWbNext_2_0": part_b_expected},
             actual={"fpWbNext_6_0": part_a_actual,
                     "fpWbNext_2_0": part_b_actual})
    env.coverage.sample_wb(int2fp_kind=0)

    # Part C: int M3 wakeups 0..3 -> dispatch wakeUpFp 0/4/5/6
    start = len(env.snapshots)
    await env.drive_int_m3_wakeup(pdest=142, slot=1, load_dep=(1, 2, 3), cycles=1)
    await env.drive_int_m3_wakeup(pdest=143, slot=2, cycles=1)
    await env.drive_int_m3_wakeup(pdest=144, slot=3, cycles=1)
    await env.drive_int_m3_wakeup(pdest=145, slot=0, cycles=1)
    await env.cycles(2)
    window = env.snapshots[start:]
    w4 = _pulses(window, "out_toDispatch_wakeUpFp_4_wen",
                 ["out_toDispatch_wakeUpFp_4_pdest",
                  "out_toDispatch_wakeUpFp_4_loadDependency_0",
                  "out_toDispatch_wakeUpFp_4_loadDependency_1",
                  "out_toDispatch_wakeUpFp_4_loadDependency_2"])
    w5 = _pulses(window, "out_toDispatch_wakeUpFp_5_wen",
                 ["out_toDispatch_wakeUpFp_5_pdest"])
    w6 = _pulses(window, "out_toDispatch_wakeUpFp_6_wen",
                 ["out_toDispatch_wakeUpFp_6_pdest"])
    w0 = _pulses(window, "out_toDispatch_wakeUpFp_0_wen",
                 ["out_toDispatch_wakeUpFp_0_pdest"])
    m3_expected = {
        "slot1_to_4": [{"pdest": 142, "loadDependency_0": 1,
                        "loadDependency_1": 2, "loadDependency_2": 3}],
        "slot2_to_5": [{"pdest": 143}],
        "slot3_to_6": [{"pdest": 144}],
        "slot0_to_0": [{"pdest": 145}],
    }
    m3_actual = {
        "slot1_to_4": [{"pdest": r["out_toDispatch_wakeUpFp_4_pdest"],
                        "loadDependency_0": r["out_toDispatch_wakeUpFp_4_loadDependency_0"],
                        "loadDependency_1": r["out_toDispatch_wakeUpFp_4_loadDependency_1"],
                        "loadDependency_2": r["out_toDispatch_wakeUpFp_4_loadDependency_2"]}
                       for r in w4],
        "slot2_to_5": [{"pdest": r["out_toDispatch_wakeUpFp_5_pdest"]} for r in w5],
        "slot3_to_6": [{"pdest": r["out_toDispatch_wakeUpFp_6_pdest"]} for r in w6],
        "slot0_to_0": [{"pdest": r["out_toDispatch_wakeUpFp_0_pdest"]} for r in w0],
    }
    ut_check("M-INT2FP-FORWARD", expected=m3_expected, actual=m3_actual)
    env.coverage.sample_wb(int2fp_kind=1)

    # Part D: int M4 wakeup releases an FMA consumer blocked on source 2.
    # src2 loadDependency points at bypass source index 4 (int fpWbNext_6),
    # so the wakeup and the matching load writeback are driven together.
    await env.reset()
    await env.write_fp_reg(1, val2, port=6)
    await env.write_fp_reg(2, f32(0x40000000), port=7)
    await env.write_fp_reg(150, val6, port=8)
    load_dep = [0] * 9
    load_dep[6] = 1  # src2_0 load dependency -> bypassSource_2_idx = 4
    cons = Uop(
        fuType=FU_FALU | FU_FMUL,
        opcode=make_opcode(OP_FMA_ADD, FMT_F32, bit5=1),
        psrc_0=1, psrc_1=2, psrc_2=150, pdest=165, rob_value=85,
        latency=3, srcType_2=2, srcState_2=0, loadDependency=tuple(load_dep),
    ).validate()
    await env.offer(cons, 0, 0)
    await env.cycles(4)
    early = [e for e in env.events if e.rob_value == 85]
    payload = {name: 0 for name in port_bundle.INT_PRELOAD_FIELDS}
    payload["in_fromIntRegion_loadFpWbM4Wakeup_4_valid"] = 1
    payload["in_fromIntRegion_loadFpWbM4Wakeup_4_bits"] = 150
    payload["in_fromIntRegion_fpWbNext_6_0_wen"] = 1
    payload["in_fromIntRegion_fpWbNext_6_0_pdest"] = 150
    payload["in_fromIntRegion_fpWbNext_6_0_data"] = val6
    # Matching M3 wakeup on slot 1 feeds fpWbM2Vec_4 (bypass source index 4)
    payload["in_fromIntRegion_fpWbM3Wakeup_1_wen"] = 1
    payload["in_fromIntRegion_fpWbM3Wakeup_1_pdest"] = 150
    await env._to_falling()
    env.int_preload.drive(payload)
    await env.cycles(6)
    await env._to_falling()
    env.int_preload.drive({name: 0 for name in port_bundle.INT_PRELOAD_FIELDS})
    await env.finish(timeout_cycles=40, observe_cycles=2)
    d_cons, f_cons = model.fma(FMT_F32, val2, f32(0x40000000), val6)
    ut_check("M-INT2FP-FORWARD",
             expected={"blocked_before_m4": 0,
                       "writebacks": [expected_wb(pipe=0, pdest=165, data=d_cons,
                                                  fflags=f_cons, rob_value=85)]},
             actual={"blocked_before_m4": len(early),
                     "writebacks": normalize_writebacks(env.events)})
    env.coverage.sample_wb(int2fp_kind=2)

    # Part E: drive in_fromIntRegion_wakeupFromI2F. In this RTL the input has
    # no internal fanout, so a consumer waiting on that pdest must stay blocked
    # and no writeback/wakeup output may become active. This is a no-effect
    # control for the wakeup_i2f input class, not a forwarding proof.
    await env.reset()
    await env.write_fp_reg(2, f32(0x40000000), port=7)
    blocked = alu_op(OP_FADD, FMT_F32, psrc_0=200, psrc_1=2, pdest=170,
                     rob_value=95, srcState_0=0)
    await env.offer(blocked, 0, 0)
    await env.cycles(3)
    start = len(env.snapshots)
    await env.drive_int_wakeup(pdest=200, delay=0, cycles=3)
    window = env.snapshots[start:]
    active_keys = (
        [f"out_fpWbNext_{i}_0_wen" for i in range(4)]
        + ["out_gpWbNext_0_0_wen"]
        + [f"out_toRob_writeback_{i}_0_valid" for i in range(4)]
        + [f"out_fpWb_{i}_wen" for i in range(7)]
        + [f"out_toDispatch_wakeUpFp_{i}_wen" for i in range(7)]
        + ["out_toIntRegion_wakeupF2I_wen"]
        + [f"out_toVecRegion_wbWakeUp_{i}_wen" for i in range(7)]
    )
    active = sum(1 for _, s in window for k in active_keys if s[k])
    woken = [e for e in env.events if e.rob_value == 95]
    ut_check("M-INT2FP-FORWARD",
             expected={"woken_by_wakeup_i2f": 0, "outputs_active": 0},
             actual={"woken_by_wakeup_i2f": len(woken),
                     "outputs_active": active})
    env.coverage.sample_wb(int2fp_kind=3)
    await env.reset()


@pytest.mark.asyncio
@pytest.mark.scenario("S-VEC")
async def test_vec_read_and_writeback_interaction(region__env, ut_check, region__model):
    """S-VEC (CK-VEC): drive in_fromVecRegion read requests and wbNext/
    wbM3Wakeup, interacting with FP pipeline writebacks.

    Expected: read data matches independent register history; wbWakeUp/wb0
    matches writeback expectation; is1RdDataFailNext matches arbitration result.
    Completion: read and writeback outputs compared within a bounded window.
    Covers M-VEC-RD and M-VEC-WB.
    """
    env = region__env
    model = region__model
    vals = {170: f32(0x3F800000), 171: f32(0x40000000),
            172: f32(0x40800000), 173: f32(0x41000000)}
    ports = (2, 6, 7, 8)
    for i, (addr, val) in enumerate(vals.items()):
        await env.write_fp_reg(addr, val, port=ports[i])
    snap = await env.vec_read_multi([(0, 170, 90), (1, 171, 91)], cycles=2)
    rd_expected = {
        "vec_data": {0: vals[170], 1: vals[171]},
        "int_data": {12: vals[170], 13: vals[171]},
        "fail": {0: 0, 1: 0},
    }
    rd_actual = {
        "vec_data": {
            0: snap["out_toVecRegion_is2RdDataNext_0_0_0_data"],
            1: snap["out_toVecRegion_is2RdDataNext_1_0_0_data"],
        },
        "int_data": {
            12: snap["out_toIntRegion_fpRfRdataOut_12"],
            13: snap["out_toIntRegion_fpRfRdataOut_13"],
        },
        "fail": {
            0: snap["out_toVecRegion_is1RdDataFailNext_0_0_0"],
            1: snap["out_toVecRegion_is1RdDataFailNext_1_0_0"],
        },
    }
    ut_check("M-VEC-RD", expected=rd_expected, actual=rd_actual)
    env.coverage.sample_wb(vec_kind=0)

    val_wb = f32(0x40400000)  # 3.0
    start = len(env.snapshots)
    await env.write_vec_reg(174, val_wb)
    await env.cycles(1)
    window = env.snapshots[start:]
    wb6 = _pulses(window, "out_fpWb_6_wen",
                  ["out_fpWb_6_pdest", "out_fpWb_6_data"])
    wu6 = _pulses(window, "out_toVecRegion_wbWakeUp_6_wen",
                  ["out_toVecRegion_wbWakeUp_6_pdest", "out_toVecRegion_wb0_6"])
    start2 = len(env.snapshots)
    await env.drive_vec_wakeup(pdest=175, delay=0, load_dep=(1, 2, 3), cycles=1)
    await env.cycles(1)
    window2 = env.snapshots[start2:]
    wu = _pulses(window2, "out_toDispatch_wakeUpFp_6_wen",
                 ["out_toDispatch_wakeUpFp_6_pdest",
                  "out_toDispatch_wakeUpFp_6_loadDependency_0",
                  "out_toDispatch_wakeUpFp_6_loadDependency_1",
                  "out_toDispatch_wakeUpFp_6_loadDependency_2"])
    rd174 = await env.vec_read_multi([(0, 174, 92)], cycles=2)
    rd174_val = rd174["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    wb_expected = {
        "fpWb_6": [{"pdest": 174, "data": val_wb}],
        "vec_wakeup_6": [{"pdest": 174, "data": val_wb}],
        "dispatch_wakeup_6": [{"pdest": 175, "loadDependency_0": 1,
                               "loadDependency_1": 2, "loadDependency_2": 3}],
        "read_back": val_wb,
    }
    wb_actual = {
        "fpWb_6": [{"pdest": r["out_fpWb_6_pdest"], "data": r["out_fpWb_6_data"]}
                   for r in wb6],
        "vec_wakeup_6": [{"pdest": r["out_toVecRegion_wbWakeUp_6_pdest"],
                          "data": r["out_toVecRegion_wb0_6"]} for r in wu6],
        "dispatch_wakeup_6": [{"pdest": r["out_toDispatch_wakeUpFp_6_pdest"],
                               "loadDependency_0": r["out_toDispatch_wakeUpFp_6_loadDependency_0"],
                               "loadDependency_1": r["out_toDispatch_wakeUpFp_6_loadDependency_1"],
                               "loadDependency_2": r["out_toDispatch_wakeUpFp_6_loadDependency_2"]}
                              for r in wu],
        "read_back": rd174_val,
    }
    ut_check("M-VEC-WB", expected=wb_expected, actual=wb_actual)
    env.coverage.sample_wb(vec_kind=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-RF")
async def test_rf_full_address_sweep(region__env, ut_check, region__model):
    """S-RF (CK-RF-ACCESS): write every FP register address (0..255) with
    complementary 64-bit patterns through the four legal int-region writeback
    ports, then read every address back through the two vec read ports.

    Expected: after each sweep every address returns the pattern written in
    that sweep (independent input history); no stale value remains.
    Completion: all 256 addresses compared after each sweep.
    """
    env = region__env
    model = region__model
    patterns = (
        0xFFFFFFFFFFFFFFFF,
        0x0000000000000000,
        0xAAAAAAAAAAAAAAAA,
        0x5555555555555555,
    )
    ports = (2, 6, 7, 8)
    for pat in patterns:
        for base in range(0, 256, 4):
            await env.write_fp_regs_many(
                [(base + i, pat) for i in range(4)], ports=ports)
        await env.cycles(3)
        observed = {}
        for base in range(0, 256, 2):
            a, b = base, base + 1
            snap = await env.vec_read_multi(
                [(0, a, base), (1, b, base + 1)], cycles=2)
            observed[a] = snap["out_toVecRegion_is2RdDataNext_0_0_0_data"]
            observed[b] = snap["out_toVecRegion_is2RdDataNext_1_0_0_data"]
        expected = {addr: pat for addr in range(256)}
        ut_check("M-RF-WRITE-READ", expected=expected, actual=observed)
    env.coverage.sample_rf(rf_access=0, arb_load=1)
