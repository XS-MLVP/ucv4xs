"""Per-scenario test templates for the still-unimplemented active scenarios.

This file is the stage-13 (``create_test_case_templates``) entry point for every
``status: active`` scenario in
``docs/spec/verification/IssuePipeFaluFmulFdiv.md`` that does not yet have a
functional implementation.  Each test is a deliberate *explicit-fail* template:

* it is tagged with the real scenario ID via ``@pytest.mark.scenario(...)`` so
  the scenario -> checkpoint -> requirement trace is machine-visible;
* its docstring states the legal stimulus, the independent oracle/expected
  result and the completion obligation taken verbatim in meaning from the
  verification spec;
* its body is ``assert False, "Not implemented"`` so a collector can never
  mistake the placeholder for a passing DUT observation.

The templates are marked ``template`` so a later stage can run the real suite
with ``-m "not template"`` while it removes the placeholders one scenario at a
time.  Collection here is *not* DUT functional evidence; only the six
already-implemented scenarios in ``tests/test_api_basic.py`` have real native
evidence, and even those are directional (see the stage-12 record).

No numeric FP data/fflags oracle is used anywhere here (OPEN-FP-DATA-01); the
finer FALU/FMUL ``fuType``/``opcode`` writeback encoding remains inferred
(OPEN-ENV-01); the exact FDIV completion cycle remains OPEN-FDIV-LAT-01; the
same-robIdx level/isFormer flush boundary remains OPEN-FLUSH-SEM-01.
"""

import random
import struct

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env import build_request

_LANE_MASK = 0x7
_DOUBLE_ONE = 0x3FF0000000000000


def _double(value: float) -> int:
    """Exact 64-bit IEEE-754 double bits, used as an independent value source."""

    return struct.unpack(">Q", struct.pack(">d", float(value)))[0]


def _lane_value(table: dict[int, int], source: int) -> int:
    """Eight-entry writeback lane table: index 7 aliases lane 0."""

    index = source & _LANE_MASK
    if index == 7:
        index = 0
    return table[index]


async def _fdiv_src0(
    env,
    *,
    rob_idx: int,
    fp_next: dict[int, int],
    fp0: dict[int, int],
    rd_data: dict[int, int],
    fp_ren: tuple[int, int, int],
    delay: tuple[int, int, int],
    source: tuple[int, int, int],
    idle: int = 24,
) -> int:
    """Return the real ``wb.fp.data`` of an FDIV whose src1 is 1.0.

    For normal finite ``x`` the IEEE-754 identity ``x / 1.0 == x`` holds
    exactly, so the quotient exposes the bypass-selected ``src0`` value on an
    exported writeback without reading any DUT internal.  The other two
    operands are driven to distinct values so a wrong selection is visible.
    """

    env.drive_fp_wb0_next(fp_next)
    env.drive_fp_wb0(fp0)
    env.drive_fp_rd_data(rd_data)
    # A non-busy busy table lets the divider publish its ahead wakeup and
    # finish; it does not change the bypass selection under test.
    env.drive_busy_table_empty(1)
    request = build_request(
        robIdx_value=rob_idx,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x40 + (rob_idx & 0xF),
        fpRen=fp_ren,
        bypassDelay=delay,
        bypassSource=source,
        psrc=(0, 0, 0),
    )
    await env.request(request)
    snapshots = [env.last_snapshot] + await env.idle(idle)
    hits = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == rob_idx
    ]
    assert len(hits) == 1, (
        f"FDIV robIdx=0x{rob_idx:x} expected exactly one writeback, saw {len(hits)}"
    )
    assert int(hits[0].get("wb.fp.wen", 0)) == 1
    return int(hits[0].get("wb.fp.data", 0))


@pytest.mark.scenario("S-ENTRY-CONT")
async def test_entry_continuous_accept(pipe_falu_fmul_fdiv__env):
    """S-ENTRY-CONT -> C-ENTRY -> R-ENTRY-ACCEPT.

    Stimulus: drive `issue0.req` valid=1 with distinct robIdx/pdest on several
    consecutive rising edges, payload stable while valid, flush/ldCancel/
    is0RdFail all inactive; start from an empty pipeline after reset.
    Oracle: input uop history + #P-ISSUE-ACCEPT (valid-driven accept, no ready).
    Expected/Completion: each uop becomes one live is0 transaction; is0 success
    stays 0 and no fail/srcCancel; ex0.observe shows each identity exactly once,
    in issue order, with no extra or missing transaction.
    Forbidden: transactions outside the input history, duplicate accept, or
    writeback the spec did not order.
    """

    env = pipe_falu_fmul_fdiv__env
    requests = [
        build_request(
            robIdx_value=0x70 + index,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x50 + index,
        )
        for index in range(4)
    ]

    transactions = []
    snapshots = []
    for request in requests:
        transactions.append(await env.request(request))
        snapshots.append(env.last_snapshot)
    snapshots += await env.idle(10)

    assert [env.accept(tx) for tx in transactions] == [True] * len(requests)

    for snapshot in snapshots:
        assert snapshot.get("response.is0.success", 0) == 0
        assert snapshot.get("response.is0.fail", 0) == 0
        assert all(
            int(snapshot.get(f"response.is0.srcCancel_{lane}", 0)) == 0
            for lane in range(3)
        )

    events = [snapshot for snapshot in snapshots if snapshot.get("ex0_observe.valid")]
    assert len(events) == len(requests), (
        f"expected {len(requests)} ex0 mirrors, saw {len(events)}"
    )
    for request, event in zip(requests, events):
        assert int(event["ex0_observe.ctrl.robIdx_value"]) == request.robIdx_value
        assert int(event["ex0_observe.ctrl.uopIdx"]) == request.uopIdx
        assert event["response.ex0.success"] == 1
        assert event["response.ex0.fail"] == 0

    env.finish(require_complete=True)


@pytest.mark.scenario("S-PIPE-CONT-FRM")
async def test_pipe_static_frm_latched(pipe_falu_fmul_fdiv__env):
    """S-PIPE-CONT-FRM -> C-PIPE -> R-PIPE-ADVANCE.

    Stimulus: continuous legal uops whose ctrl_frm is a static value != 3'b111,
    while live in_frm changes; uops advance one stage per edge, no flush/cancel.
    Oracle: #P-PIPE-ADVANCE frm latch rule + input uop history.
    Expected/Completion: ex0.observe.bits_ctrl_frm keeps the uop's latched static
    frm, not the live in_frm; every uop's ex0 identity and writeback order is
    accounted once with no loss/duplication/reorder.
    Forbidden: overwriting the static frm with live in_frm or extra writeback.
    """

    env = pipe_falu_fmul_fdiv__env
    requests = [
        build_request(
            robIdx_value=0x60 + index,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x10 + index,
            frm=2,
        )
        for index in range(3)
    ]
    env.drive_frm(5)
    transactions = []
    snapshots = []
    for index, request in enumerate(requests):
        if index == 1:
            env.drive_frm(1)
        elif index == 2:
            env.drive_frm(6)
        transactions.append(await env.request(request))
        snapshots.append(env.last_snapshot)
    snapshots += await env.idle(10)

    for request in requests:
        events = [
            snapshot
            for snapshot in snapshots
            if snapshot.get("ex0_observe.valid")
            and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0))
            == request.robIdx_value
        ]
        assert len(events) == 1, (
            f"uop 0x{request.robIdx_value:x} did not reach ex0 exactly once"
        )
        assert int(events[0]["ex0_observe.ctrl.frm"]) == 2, (
            "static ctrl_frm was overwritten by the live in_frm"
        )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-PIPE-DYN-FRM")
async def test_pipe_dynamic_frm(pipe_falu_fmul_fdiv__env):
    """S-PIPE-DYN-FRM -> C-PIPE -> R-PIPE-ADVANCE.

    Stimulus: a legal uop with ctrl_frm=3'b111 while in_frm changes before ex0,
    paired with a static-frm control uop.
    Oracle: #P-PIPE-ADVANCE dynamic-frm resolution + input/config history.
    Expected/Completion: the dynamic uop reflects live in_frm at the ex0 valid
    edge; the static control keeps its latched value; identities/order otherwise
    match, and both samples settle uniquely.
    Forbidden: dynamic selection leaking into other uops' frm or writeback.
    """

    env = pipe_falu_fmul_fdiv__env
    dynamic = build_request(
        robIdx_value=0x70, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x20, frm=7
    )
    static = build_request(
        robIdx_value=0x71, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x21, frm=3
    )

    env.drive_frm(1)
    await env.request(dynamic)
    snapshots = [env.last_snapshot]
    env.drive_frm(4)
    await env.request(static)
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(10)

    dynamic_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x70
    ]
    static_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x71
    ]
    assert len(dynamic_ex0) == 1 and len(static_ex0) == 1
    assert int(dynamic_ex0[0]["ex0_observe.ctrl.frm"]) == 4, (
        "dynamic (frm=7) uop did not resolve to the live in_frm=4"
    )
    assert int(static_ex0[0]["ex0_observe.ctrl.frm"]) == 3, (
        "static frm was overwritten by live in_frm"
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-PIPE-STALL")
async def test_pipe_single_cycle_stall(pipe_falu_fmul_fdiv__env):
    """S-PIPE-STALL -> C-PIPE -> R-PIPE-ADVANCE.

    Stimulus: insert a single in_is0Next_valid=0 stall edge in a continuous legal
    stream, payload stable during the stall; no flush/cancel.
    Oracle: #P-PIPE-ADVANCE per-edge advance + input uop history.
    Expected/Completion: the stall edge advances no new transaction; following
    uops continue in order; ex0.observe and writeback never duplicate or drop a
    valid uop; bubble count matches the stimulus.
    Forbidden: duplicate writeback, reorder, or swallowing a valid uop.
    """

    env = pipe_falu_fmul_fdiv__env
    requests = [
        build_request(
            robIdx_value=0x80 + index,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x38 + index,
        )
        for index in range(3)
    ]
    transactions = []
    snapshots = []
    transactions.append(await env.request(requests[0]))
    snapshots.append(env.last_snapshot)
    transactions.append(await env.request(requests[1]))
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(1)  # single-cycle in_is0Next_valid=0 stall
    transactions.append(await env.request(requests[2]))
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(10)

    events = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) in {0x80, 0x81, 0x82}
    ]
    observed = [int(snapshot["ex0_observe.ctrl.robIdx_value"]) for snapshot in events]
    assert observed == [0x80, 0x81, 0x82], (
        f"stall changed issue order or lost a uop: {observed}"
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-PIPE-WB-ORDER")
async def test_pipe_writeback_order_identity(pipe_falu_fmul_fdiv__env):
    """S-PIPE-WB-ORDER -> C-PIPE -> R-PIPE-ADVANCE.

    Stimulus: mix legal FALU and FMUL uops (both fuType[14]=0) from valid
    pre-states, emit continuously and observe writeback; no FDIV (unfixed
    latency).  Oracle: input uop history + #P-PIPE-ADVANCE aggregation order.
    Expected/Completion: writeback robIdx/pdest identity order equals emission
    order, each exactly once; numeric data stays a model-stage obligation.
    Forbidden: reorder, duplicate or lost writeback due to differing latency.
    """

    env = pipe_falu_fmul_fdiv__env
    requests = [
        build_request(
            robIdx_value=0x40 + index,
            uopIdx=0,
            fuType=1 << 12,
            opcode=0,
            fpWen=1,
            pdest=0x30 + index,
            latency=(0, 1, 2, 0)[index],
        )
        for index in range(4)
    ]
    transactions = []
    snapshots = []
    for request in requests:
        transactions.append(await env.request(request))
        snapshots.append(env.last_snapshot)
    snapshots += await env.idle(24)

    expected = [request.robIdx_value for request in requests]
    wb_events = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) in expected
    ]
    observed = [int(snapshot["wb.rob.robIdx_value"]) for snapshot in wb_events]
    assert observed == expected, (
        f"writeback identity order mismatch: expected={expected} observed={observed}"
    )
    for request, snapshot in zip(requests, wb_events):
        assert snapshot["wb.fp.wen"] == 1
        assert snapshot["wb.fp.pdest"] == request.pdest

    env.finish(require_complete=True)


@pytest.mark.scenario("S-BYPASS-D0")
async def test_bypass_delay0_selects_fpnext(pipe_falu_fmul_fdiv__env):
    """S-BYPASS-D0 -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: ex0-valid transaction with fpRen_n=1, bypassDelay_n=0 and a chosen
    bypassSource_n; the writeback net puts a distinct 64-bit value on the
    matching wb.fpNext lane while wb.fp0 and srcData differ; combinational.
    Oracle: independent #P-BYPASS delay/source decode + stimulus-side lane data.
    Expected/Completion: ex0.observe.bits_data_src_n equals the wb.fpNext lane
    value for every selected source, bit-compared; no un-compared encoding.
    Forbidden: fp0/srcData or another lane influencing the selection.
    """

    env = pipe_falu_fmul_fdiv__env
    fp_next = {lane: _double(2.0 + lane) for lane in range(7)}
    fp0 = {lane: _double(16.0 + lane) for lane in range(7)}
    rd_data = {0: _double(32.0), 1: _DOUBLE_ONE, 2: _double(33.0)}
    try:
        # For each representative source the selected src0 must be fpNext[lane]
        # (bypassDelay=0); FDIV(src0 / 1.0) exposes that exact value.
        for source in (0, 3, 4, 5, 6, 7):
            quotient = await _fdiv_src0(
                env,
                rob_idx=0x80 + source,
                fp_next=fp_next,
                fp0=fp0,
                rd_data=rd_data,
                fp_ren=(1, 1, 0),
                delay=(0, 2, 0),
                source=(source, 0, 0),
            )
            expected = _lane_value(fp_next, source)
            assert quotient == expected, (
                f"delay=0 source={source}: expected={expected:#018x} "
                f"observed={quotient:#018x}"
            )
            assert quotient != _lane_value(fp0, source)
            assert quotient != rd_data[0]
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.scenario("S-BYPASS-D1")
async def test_bypass_delay1_selects_fp0(pipe_falu_fmul_fdiv__env):
    """S-BYPASS-D1 -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: as S-BYPASS-D0 but bypassDelay_n=1; writeback puts the distinct
    value on the matching wb.fp0 lane while wb.fpNext and srcData differ.
    Oracle: independent #P-BYPASS delay=1 decode + stimulus-side lane data.
    Expected/Completion: ex0.observe.bits_data_src_n equals the wb.fp0 lane value
    for the selected source, bit-compared.
    Forbidden: fpNext/srcData leaking into the delay=1 result.
    """

    env = pipe_falu_fmul_fdiv__env
    fp_next = {lane: _double(2.0 + lane) for lane in range(7)}
    fp0 = {lane: _double(16.0 + lane) for lane in range(7)}
    rd_data = {0: _double(32.0), 1: _DOUBLE_ONE, 2: _double(33.0)}
    try:
        for source in (0, 3, 4, 5, 6, 7):
            quotient = await _fdiv_src0(
                env,
                rob_idx=0x82 + source,
                fp_next=fp_next,
                fp0=fp0,
                rd_data=rd_data,
                fp_ren=(1, 1, 0),
                delay=(1, 2, 0),
                source=(source, 0, 0),
            )
            expected = _lane_value(fp0, source)
            assert quotient == expected, (
                f"delay=1 source={source}: expected={expected:#018x} "
                f"observed={quotient:#018x}"
            )
            assert quotient != _lane_value(fp_next, source)
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.scenario("S-BYPASS-HIGH")
async def test_bypass_high_bit_selects_srcdata(pipe_falu_fmul_fdiv__env):
    """S-BYPASS-HIGH -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: bypassDelay_n[1]=1 with a distinct FP-register-file srcData value,
    while wb.fpNext and wb.fp0 differ.
    Oracle: independent #P-BYPASS high-bit-priority decode + stimulus srcData.
    Expected/Completion: ex0.observe.bits_data_src_n equals the srcData value and
    is distinguishable from the delay=0/1 samples.
    Forbidden: wb.fpNext/fp0 overriding the high-bit srcData selection.
    """

    env = pipe_falu_fmul_fdiv__env
    fp_next = {lane: _double(2.0 + lane) for lane in range(7)}
    fp0 = {lane: _double(16.0 + lane) for lane in range(7)}
    highlight = _double(4.0)
    rd_data = {0: highlight, 1: _DOUBLE_ONE, 2: _double(33.0)}
    try:
        # Both high-bit encodings (2 and 3) must take srcData (rdData0); the
        # FDIV(src0 / 1.0) writeback is the exact selected src0 value.
        for index, (source, delay) in enumerate(((0, 2), (5, 3))):
            quotient = await _fdiv_src0(
                env,
                rob_idx=0x88 + index,
                fp_next=fp_next,
                fp0=fp0,
                rd_data=rd_data,
                fp_ren=(1, 1, 0),
                delay=(delay, 2, 0),
                source=(source, 0, 0),
            )
            assert quotient == highlight, (
                f"delay={delay} source={source}: expected srcData={highlight:#018x} "
                f"observed={quotient:#018x}"
            )
            assert quotient != _lane_value(fp_next, source)
            assert quotient != _lane_value(fp0, source)
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.scenario("S-BYPASS-SRCSEL")
async def test_bypass_source_lane_table(pipe_falu_fmul_fdiv__env):
    """S-BYPASS-SRCSEL -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: directed walk of bypassSource representative values 0,3,4,5,6,7
    with delay=0/1, each lane carrying a unique value; covers load sources 4/5/6
    and index 7 aliasing lane0.
    Oracle: independent #P-BYPASS 8-entry lane table (index 7 -> lane0).
    Expected/Completion: indices 0..6 select lane0..6 and index 7 selects lane0,
    compared per representative source; 4/5/6 also carry load-cancel eligibility.
    Forbidden: mapping index 7 to a non-lane0 or dropping 4/5/6 cancel eligibility.
    """

    env = pipe_falu_fmul_fdiv__env
    fp_next = {lane: _double(2.0 + lane) for lane in range(7)}
    fp0 = {lane: _double(16.0 + lane) for lane in range(7)}
    rd_data = {0: _double(32.0), 1: _DOUBLE_ONE, 2: _double(33.0)}
    try:
        # Delay=0 map of every 3-bit index; index 7 must reuse lane0.  The
        # selected src0 is exposed through FDIV(src0 / 1.0) == src0.
        for source in (0, 1, 2, 3, 4, 5, 6, 7):
            quotient = await _fdiv_src0(
                env,
                rob_idx=0x90 + source,
                fp_next=fp_next,
                fp0=fp0,
                rd_data=rd_data,
                fp_ren=(1, 1, 0),
                delay=(0, 2, 0),
                source=(source, 0, 0),
            )
            expected = _lane_value(fp_next, source)
            assert quotient == expected, (
                f"delay=0 source={source}: expected={expected:#018x} "
                f"observed={quotient:#018x}"
            )
            if source == 7:
                assert quotient == fp_next[0], "index 7 did not alias lane0"

        # Delay=1 representative for the load-source indices 4/5/6.
        for source in (4, 5, 6):
            quotient = await _fdiv_src0(
                env,
                rob_idx=0xA0 + source,
                fp_next=fp_next,
                fp0=fp0,
                rd_data=rd_data,
                fp_ren=(1, 1, 0),
                delay=(1, 2, 0),
                source=(source, 0, 0),
            )
            assert quotient == fp0[source], (
                f"delay=1 source={source}: expected={fp0[source]:#018x} "
                f"observed={quotient:#018x}"
            )
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.scenario("S-BYPASS-FPREN0")
async def test_bypass_fpren0_outputs_zero(pipe_falu_fmul_fdiv__env):
    """S-BYPASS-FPREN0 -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: drive one source fpRen_n=0 while its bypassDelay/source still point
    at valid lane data, paired with an fpRen=1 sample of the same controls.
    Oracle: #P-BYPASS fpRen=0 => 0 rule with paired control.
    Expected/Completion: the fpRen=0 source yields 0 at ex0.observe.bits_data_src_n
    while the fpRen=1 control yields the selected data; the pair matches uniquely.
    Forbidden: leaking lane/srcData data when fpRen=0.
    """

    env = pipe_falu_fmul_fdiv__env
    fp_next = {lane: _double(2.0 + lane) for lane in range(7)}
    fp0 = {lane: _double(16.0 + lane) for lane in range(7)}
    rd_data = {0: _double(32.0), 1: _DOUBLE_ONE, 2: _double(33.0)}
    try:
        # fpRen=1 control: selected src0 = fpNext lane2; src1 is fixed at 1.0,
        # so the FDIV quotient must equal that selected value exactly.
        selected = await _fdiv_src0(
            env,
            rob_idx=0xB0,
            fp_next=fp_next,
            fp0=fp0,
            rd_data=rd_data,
            fp_ren=(1, 1, 0),
            delay=(0, 2, 0),
            source=(2, 0, 0),
        )
        assert selected == fp_next[2]

        # fpRen=0 for src0: P-BYPASS says that source is forced to 0, so
        # 0 / 1.0 = +0 and the writeback must be all zero, not the lane value.
        suppressed = await _fdiv_src0(
            env,
            rob_idx=0xB1,
            fp_next=fp_next,
            fp0=fp0,
            rd_data=rd_data,
            fp_ren=(0, 1, 0),
            delay=(0, 2, 0),
            source=(2, 0, 0),
        )
        assert suppressed == 0, f"fpRen=0 leaked {suppressed:#018x} instead of 0"
        assert suppressed != fp_next[2]
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.scenario("S-RDADDR-REQ")
async def test_rdaddr_request_per_channel(pipe_falu_fmul_fdiv__env):
    """S-RDADDR-REQ -> C-RDADDR -> R-RDADDR.

    Stimulus: is1Next-valid transaction driving fpRen_n=1, bypassDelay_n[1]=1 for
    three sources, channel 2 with fmaSrc3Wait==0; distinct psrc/robIdx*/chanelIdx.
    Oracle: independent #P-RDADDR fpRen/bypassDelay[1]/fmaSrc3Wait condition +
    input history.
    Expected/Completion: rdAddr.is0[n].ren=1 with addr=psrc_n and matching
    robIdx_*/chanelIdx on each channel, sampled combinationally; no cross-talk.
    Forbidden: asserting ren when gated, or crossing one source's identity onto
    another channel.
    """

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0x63,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x43,
        chanelIdx=5,
        psrc=(0x11, 0x22, 0x33),
        fpRen=(1, 1, 1),
        bypassDelay=(2, 2, 2),
        fmaSrc3Wait=0,
    )
    await env.request(request)
    snapshots = [env.last_snapshot] + await env.idle(2)
    ren_cycles = [
        snapshot
        for snapshot in snapshots
        if any(int(snapshot.get(f"rd_addr.ch{i}.ren", 0)) for i in range(3))
    ]
    assert ren_cycles, "no rdAddr request was issued for the fpRen=1/high-delay uop"
    ren = ren_cycles[0]
    for index, psrc in enumerate((0x11, 0x22, 0x33)):
        assert ren[f"rd_addr.ch{index}.ren"] == 1
        assert ren[f"rd_addr.ch{index}.addr"] == psrc
        assert ren[f"rd_addr.ch{index}.robIdx_value"] == 0x63
        assert ren[f"rd_addr.ch{index}.chanelIdx"] == 5

    snapshots += await env.idle(6)
    env.finish(require_complete=True)


@pytest.mark.scenario("S-RDADDR-GATE")
async def test_rdaddr_gate_conditions(pipe_falu_fmul_fdiv__env):
    """S-RDADDR-GATE -> C-RDADDR -> R-RDADDR.

    Stimulus: construct fpRen_n=0, bypassDelay_n[1]=0, and channel-2
    fmaSrc3Wait!=0 controls against the S-RDADDR-REQ baseline.
    Oracle: independent #P-RDADDR gate conditions + paired controls.
    Expected/Completion: the gated channel has ren=0 while satisfied channels are
    unaffected; channel 2 issues no request when fmaSrc3Wait!=0.
    Forbidden: issuing a gated read request or a wrong address.
    """

    # fpRen=0 on source 0: channel 0 must be gated, channels 1/2 unaffected.
    env = pipe_falu_fmul_fdiv__env
    case = build_request(
        robIdx_value=0x64,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x44,
        chanelIdx=3,
        psrc=(0x11, 0x22, 0x33),
        fpRen=(0, 1, 1),
        bypassDelay=(2, 2, 2),
        fmaSrc3Wait=0,
    )
    await env.request(case)
    snapshots = [env.last_snapshot] + await env.idle(2)
    ren = [
        snapshot
        for snapshot in snapshots
        if any(int(snapshot.get(f"rd_addr.ch{i}.ren", 0)) for i in range(3))
    ]
    assert ren, "gated sample did not produce any read request"
    ren = ren[0]
    assert ren["rd_addr.ch0.ren"] == 0
    assert ren["rd_addr.ch1.ren"] == 1
    assert ren["rd_addr.ch2.ren"] == 1
    assert ren["rd_addr.ch1.addr"] == 0x22
    assert ren["rd_addr.ch2.addr"] == 0x33

    # bypassDelay[1]=0 on source 0: channel 0 must be gated.
    case = build_request(
        robIdx_value=0x65,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x45,
        chanelIdx=4,
        psrc=(0x11, 0x22, 0x33),
        fpRen=(1, 1, 1),
        bypassDelay=(0, 2, 2),
        fmaSrc3Wait=0,
    )
    await env.request(case)
    snapshots = [env.last_snapshot] + await env.idle(2)
    ren = [
        snapshot
        for snapshot in snapshots
        if any(int(snapshot.get(f"rd_addr.ch{i}.ren", 0)) for i in range(3))
    ]
    assert ren, "delay-gated sample did not produce any read request"
    ren = ren[0]
    assert ren["rd_addr.ch0.ren"] == 0
    assert ren["rd_addr.ch1.ren"] == 1
    assert ren["rd_addr.ch2.ren"] == 1

    # channel 2 fmaSrc3Wait!=0: only channel 2 is gated.  A matching M2 entry
    # keeps the fma-src3 wait from cancelling the transaction.
    env.drive_fp_wb_m2_vec(0, wen=1, pdest=0x33)
    case = build_request(
        robIdx_value=0x66,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x46,
        chanelIdx=5,
        psrc=(0x11, 0x22, 0x33),
        fpRen=(1, 1, 1),
        bypassDelay=(2, 2, 2),
        bypassSource=(0, 0, 0),
        fmaSrc3Wait=1,
    )
    await env.request(case)
    snapshots = [env.last_snapshot] + await env.idle(2)
    ren = [
        snapshot
        for snapshot in snapshots
        if any(int(snapshot.get(f"rd_addr.ch{i}.ren", 0)) for i in range(3))
    ]
    assert ren, "channel-2 gate sample did not produce any read request"
    ren = ren[0]
    assert ren["rd_addr.ch0.ren"] == 1
    assert ren["rd_addr.ch1.ren"] == 1
    assert ren["rd_addr.ch2.ren"] == 0

    snapshots += await env.idle(8)
    env.finish(require_complete=True)


@pytest.mark.scenario("S-WAKEUP-FIXED")
async def test_wakeup_fixed_latency(pipe_falu_fmul_fdiv__env):
    """S-WAKEUP-FIXED -> C-WAKEUP -> R-WAKEUP-M2M4.

    Stimulus: legal uops at is0 (latency=1), is1 (latency=2) and ex0 (latency=3)
    with fpWen=1 and fuType[14]=0; no cancel.
    Oracle: independent #P-WAKEUP fixed-latency conditions + input identity.
    Expected/Completion: the matching source raises M2 wen=1 with pdest equal to
    the uop's pdest; is1Lat asserts for the is0 latency=1 source; M2
    loadDependency stays 0; three samples settle.
    Forbidden: M2 wakeup for fuType[14]=1 or fpWen=0.
    """

    env = pipe_falu_fmul_fdiv__env
    for latency in (1, 2, 3):
        pdest = 0x50 + latency
        request = build_request(
            robIdx_value=pdest,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=pdest,
            latency=latency,
        )
        await env.request(request)
        snapshots = [env.last_snapshot] + await env.idle(4)
        hits = [
            snapshot
            for snapshot in snapshots
            if snapshot.get("wakeup.m2.wen")
            and int(snapshot.get("wakeup.m2.pdest", 0)) == pdest
        ]
        assert hits, f"latency={latency} source did not raise the fixed M2 wakeup"
        for snapshot in hits:
            assert int(snapshot.get("wakeup.m2.loadDependency_0", 0)) == 0
            assert int(snapshot.get("wakeup.m2.loadDependency_1", 0)) == 0
            assert int(snapshot.get("wakeup.m2.loadDependency_2", 0)) == 0
        if latency == 1:
            assert int(hits[0].get("wakeup.is1Lat", 0)) == 1, (
                "is1Lat did not assert for the is0 latency=1 source"
            )

    # fpWen=0 must not produce a fixed-latency M2 wakeup.
    control = build_request(
        robIdx_value=0x54,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=0,
        pdest=0x54,
        latency=1,
    )
    await env.request(control)
    snapshots = [env.last_snapshot] + await env.idle(4)
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x54
        for snapshot in snapshots
    ), "fpWen=0 source still raised a fixed M2 wakeup"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-WAKEUP-FMA-M4")
async def test_wakeup_fma_m4(pipe_falu_fmul_fdiv__env):
    """S-WAKEUP-FMA-M4 -> C-WAKEUP -> R-WAKEUP-M2M4.

    Stimulus: ex0Next transaction with fuType[12]=1 and opcode[5]=1 (FMA),
    distinct pdest; plus an opcode[5]=0 control.
    Oracle: independent #P-WAKEUP FMA-M4 condition + paired control.
    Expected/Completion: the FMA condition raises m4Out.wen=1 with matching pdest;
    the control does not; m4Out.isLoad stays 0.
    Forbidden: triggering this M4 source for non-FMA conditions.
    """

    env = pipe_falu_fmul_fdiv__env
    fma = build_request(
        robIdx_value=0x58,
        uopIdx=0,
        fuType=1 << 12,
        opcode=0x20,
        fpWen=1,
        pdest=0x58,
    )
    await env.request(fma)
    snapshots = [env.last_snapshot] + await env.idle(4)
    assert any(
        snapshot.get("wakeup.m4.wen")
        and int(snapshot.get("wakeup.m4.pdest", 0)) == 0x58
        and int(snapshot.get("wakeup.m4.isLoad", 0)) == 0
        for snapshot in snapshots
    ), "FMA (opcode[5]=1) did not raise the M4 wakeup"

    control = build_request(
        robIdx_value=0x59,
        uopIdx=0,
        fuType=1 << 12,
        opcode=0x00,
        fpWen=1,
        pdest=0x59,
    )
    await env.request(control)
    snapshots = [env.last_snapshot] + await env.idle(4)
    assert not any(
        snapshot.get("wakeup.m4.wen")
        and int(snapshot.get("wakeup.m4.pdest", 0)) == 0x59
        for snapshot in snapshots
    ), "non-FMA opcode[5]=0 still raised the M4 wakeup"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-WAKEUP-FMUL-M4")
async def test_wakeup_fmul_m4(pipe_falu_fmul_fdiv__env):
    """S-WAKEUP-FMUL-M4 -> C-WAKEUP -> R-WAKEUP-M2M4.

    Stimulus: is1Next-valid transaction with latency=2, fuType[12]=1,
    opcode[5]=0 and opcode[9:6]=4'h4 (FMUL special case); plus controls with
    opcode[9:6]!=4'h4 or latency!=2.
    Oracle: independent #P-WAKEUP FMUL-M4 condition + paired controls.
    Expected/Completion: the special-case sample raises m4Out.wen=1 with matching
    pdest; controls do not; m4Out.isLoad stays 0.
    Forbidden: triggering FMUL-M4 when any special-case condition is missing.
    """

    env = pipe_falu_fmul_fdiv__env
    special = build_request(
        robIdx_value=0x5A,
        uopIdx=0,
        fuType=1 << 12,
        opcode=0x100,
        fpWen=1,
        pdest=0x5A,
        latency=2,
    )
    await env.request(special)
    snapshots = [env.last_snapshot] + await env.idle(3)
    assert any(
        snapshot.get("wakeup.m4.wen")
        and int(snapshot.get("wakeup.m4.pdest", 0)) == 0x5A
        and int(snapshot.get("wakeup.m4.isLoad", 0)) == 0
        for snapshot in snapshots
    ), "FMUL special case did not raise the M4 wakeup"

    # opcode[9:6]!=4 and latency!=2 are each necessary conditions.
    for index, (opcode, latency) in enumerate(((0x140, 2), (0x100, 1))):
        pdest = 0x5B + index
        control = build_request(
            robIdx_value=pdest,
            uopIdx=0,
            fuType=1 << 12,
            opcode=opcode,
            fpWen=1,
            pdest=pdest,
            latency=latency,
        )
        await env.request(control)
        snapshots = [env.last_snapshot] + await env.idle(4)
        assert not any(
            snapshot.get("wakeup.m4.wen")
            and int(snapshot.get("wakeup.m4.pdest", 0)) == pdest
            for snapshot in snapshots
        ), f"FMUL M4 triggered without a special-case condition (opcode={opcode:#x}, latency={latency})"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-WAKEUP-NONFIXED")
async def test_wakeup_nonfixed_busy_gate(pipe_falu_fmul_fdiv__env):
    """S-WAKEUP-NONFIXED -> C-WAKEUP -> R-WAKEUP-M2M4.

    Stimulus: launch one FDIV so FEX1 emits outFuWakeUp; run with
    in_busyTableEmpty=1 and =0 from the same pre-state, plus a same-edge fixed
    source to test pdest merge priority.
    Oracle: independent #P-WAKEUP non-fixed gate + pdest priority + FDIV identity.
    Expected/Completion: busyTableEmpty=1 raises wen=1 with the FDIV pdest and
    outranks the fixed source; busyTableEmpty=0 raises no wen; no absolute-cycle
    assumption.
    Forbidden: publishing non-fixed wakeup when busyTable.empty=0, or the fixed
    source overriding the non-fixed pdest priority.
    """

    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_rd_data({0: _double(1.0), 1: _double(2.0), 2: _double(3.0)})

    # busyTableEmpty=1: the FDIV ahead wakeup is published with the FDIV pdest.
    env.drive_busy_table_empty(1)
    first = build_request(
        robIdx_value=0xC0,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x60,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(first)
    snapshots = [env.last_snapshot] + await env.idle(40)
    assert any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x60
        for snapshot in snapshots
    ), "busyTable.empty=1 did not publish the non-fixed FDIV wakeup"

    # busyTableEmpty=0: no non-fixed wakeup leaves the DUT while gated.
    env.drive_busy_table_empty(0)
    second = build_request(
        robIdx_value=0xC1,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x61,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(second)
    snapshots = [env.last_snapshot] + await env.idle(6)
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x61
        for snapshot in snapshots
    ), "non-fixed wakeup leaked while busyTable.empty=0"
    env.drive_busy_table_empty(1)
    snapshots += await env.idle(80)
    assert any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xC1
        for snapshot in snapshots
    ), "gated FDIV did not complete after busyTable.empty was released"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-WAKEUP-CANCEL")
async def test_wakeup_cancel_suppresses_m2(pipe_falu_fmul_fdiv__env):
    """S-WAKEUP-CANCEL -> C-WAKEUP -> R-WAKEUP-M2M4.

    Stimulus: set up an ex1LoadM4Cancel pre-state with both a fixed M2 source and
    a legal M4 source; add a no-cancel control.
    Oracle: independent #P-WAKEUP cancel-suppression rule + paired control.
    Expected/Completion: ex1LoadM4Cancel suppresses M2 wen but leaves M4 intact;
    the control emits both per their conditions; the pair matches uniquely.
    Forbidden: cancel suppressing M4, or the cancelled M2 wakeup leaking.
    """

    # A matching M2 entry for source2 keeps the wait==2 fma-src3 path alive so
    # only the LoadM4 cancel remains.  Three latency=1 fixed sources are issued
    # on consecutive edges so the one whose M2 register lands on the ex1 cancel
    # edge is exposed, independent of an exact pipeline offset.
    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_wb_m2_vec(5, wen=1, pdest=0x66)

    def cancel_uop(rob_idx):
        return build_request(
            robIdx_value=rob_idx,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=0,
            latency=0,
            psrc=(0, 0, 0x66),
            bypassSource=(0, 0, 5),
            bypassDelay=(0, 0, 2),
            fmaSrc3Wait=2,
            fmaSrc3LoadM4=1,
        )

    def fixed_uop(pdest):
        return build_request(
            robIdx_value=pdest,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            latency=1,
            pdest=pdest,
        )

    fixed_pdests = (0x65, 0x66, 0x67)

    await env.request(cancel_uop(0xC5))
    snapshots = [env.last_snapshot] + await env.idle(1)
    env.drive_ld_cancel(1, "ld2Cancel", 1)
    try:
        for pdest in fixed_pdests:
            await env.request(fixed_uop(pdest))
            snapshots.append(env.last_snapshot)
        snapshots += await env.idle(2)
    finally:
        env.clear_ld_cancel(1)
    snapshots += await env.idle(6)

    hit_pdests = {
        int(snapshot.get("wakeup.m2.pdest", 0))
        for snapshot in snapshots
        if snapshot.get("wakeup.m2.wen")
    } & set(fixed_pdests)
    assert any(
        snapshot.get("response.ex1.fail")
        and snapshot.get("response.ex1.srcCancel_2")
        for snapshot in snapshots
    ), "ex1 LoadM4 cancel did not surface on resp.ex1"

    # No-cancel control must publish all three fixed M2 wakeups; the cancelled
    # run must miss at least the one that coincided with the ex1 cancel edge.
    await env.request(cancel_uop(0xC6))
    snapshots = [env.last_snapshot] + await env.idle(1)
    for pdest in fixed_pdests:
        await env.request(fixed_uop(pdest))
        snapshots.append(env.last_snapshot)
    snapshots += await env.idle(8)
    control_pdests = {
        int(snapshot.get("wakeup.m2.pdest", 0))
        for snapshot in snapshots
        if snapshot.get("wakeup.m2.wen")
    } & set(fixed_pdests)
    assert control_pdests == set(fixed_pdests), (
        f"control did not publish all fixed M2 wakeups: {sorted(control_pdests)}"
    )
    assert hit_pdests < set(fixed_pdests), (
        "ex1LoadM4Cancel did not suppress any coincident fixed M2 wakeup; "
        f"hit={sorted(hit_pdests)} control={sorted(control_pdests)}"
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FDIV-COMPLETE-ID")
async def test_fdiv_completion_identity_once(pipe_falu_fmul_fdiv__env):
    """S-FDIV-COMPLETE-ID -> C-FDIV-COMPLETE -> R-FDIV-COMPLETE.

    Stimulus: launch one un-flushed/un-cancelled FDIV/SQRT, record its robIdx and
    pdest, wait in a bounded window without assuming an exact cycle count.
    Oracle: launch history + #P-FDIV-COMPLETE exactly-once writeback rule.
    Expected/Completion: exactly one wb.robOut.valid with matching robIdx and
    wb.fpOut.wen=1 with matching pdest; no duplicate or extra writeback; a
    missing completion in the window is a gap/blocked, not a PASS.
    Forbidden: duplicate writeback or writeback of a non-launched identity.
    """

    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_rd_data({0: _double(1.0), 1: _double(2.0), 2: _double(3.0)})
    env.drive_busy_table_empty(1)
    request = build_request(
        robIdx_value=0xE0,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x70,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(request)
    snapshots = [env.last_snapshot] + await env.idle(64)

    completions = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xE0
    ]
    assert len(completions) == 1, (
        f"one successful launch must complete exactly once; saw {len(completions)} "
        "writeback event(s) in the bounded window"
    )
    completion = completions[0]
    assert completion["wb.fp.wen"] == 1, "completion must assert wb.fpOut.wen"
    assert completion["wb.fp.pdest"] == 0x70, "completion pdest must match the launch"
    # No writeback may be attributed to an identity that was never launched.
    assert all(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xE0
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
    ), "unexpected writeback of a non-launched identity"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FDIV-AHEAD-WAKEUP")
async def test_fdiv_ahead_wakeup_three_cycles(pipe_falu_fmul_fdiv__env):
    """S-FDIV-AHEAD-WAKEUP -> C-FDIV-COMPLETE -> R-FDIV-COMPLETE.

    Stimulus: as S-FDIV-COMPLETE-ID while watching the outFuWakeUp non-fixed
    wakeup, run separately with in_busyTableEmpty=1 and =0.
    Oracle: #P-FDIV-COMPLETE ahead-3 relation + #P-WAKEUP busy gate, counted in
    rising edges.
    Expected/Completion: busyTableEmpty=1 shows a pdest-matching non-fixed M2
    wakeup exactly 3 edges before completion; =0 shows none; relative relation
    only, no absolute-cycle assertion.
    Forbidden: ahead wakeup when gated off, or at/after the completion edge.
    """

    env = pipe_falu_fmul_fdiv__env
    rd_data = {0: _double(1.0), 1: _double(2.0), 2: _double(3.0)}
    env.drive_fp_rd_data(rd_data)

    # busyTableEmpty=1: the FEX1 ahead-3 non-fixed wakeup is published.  The
    # exported M2 is one documented register later than the internal ahead
    # signal, so on the exported port it leads the writeback by 3-1 = 2 edges.
    env.drive_busy_table_empty(1)
    first = build_request(
        robIdx_value=0xE1,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x71,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(first)
    snapshots = [env.last_snapshot] + await env.idle(64)
    wb_index = [
        index
        for index, snapshot in enumerate(snapshots)
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xE1
    ]
    wake_index = [
        index
        for index, snapshot in enumerate(snapshots)
        if snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x71
    ]
    assert len(wb_index) == 1, f"expected one FDIV completion, saw {len(wb_index)}"
    assert len(wake_index) == 1, f"expected one ahead M2 wakeup, saw {len(wake_index)}"
    assert wake_index[0] < wb_index[0], "ahead wakeup did not precede completion"
    assert wb_index[0] - wake_index[0] == 2, (
        "exported M2 must lead the writeback by 2 edges "
        f"(internal ahead-3 minus the 1-cycle M2 register); saw {wb_index[0] - wake_index[0]}"
    )

    # busyTableEmpty=0: the non-fixed wakeup must be gated off.  Hold it off for
    # the early window, then release so the same divider can finish and be
    # compared; no wakeup may leak while gated.
    env.drive_busy_table_empty(0)
    second = build_request(
        robIdx_value=0xE2,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x72,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(second)
    snapshots = [env.last_snapshot] + await env.idle(4)
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x72
        for snapshot in snapshots
    ), "non-fixed wakeup leaked while busyTable.empty=0"
    env.drive_busy_table_empty(1)
    snapshots += await env.idle(64)
    assert any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xE2
        for snapshot in snapshots
    ), "gated sample did not complete after busyTable.empty was released"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-RESP-LAT1")
async def test_response_fail_lat1_next(pipe_falu_fmul_fdiv__env):
    """S-RESP-LAT1 -> C-RESPONSE -> R-RESPONSE.

    Stimulus: an is1 transaction with latency=1 plus an ex0 failure/cancel; add a
    control with latency!=1 or a clean ex0.
    Oracle: independent #P-RESPONSE ex0RespFailLat1Next condition.
    Expected/Completion: latency=1 with ex0 fail/cancel asserts
    resp.failLat1Next; the control does not; the pair matches uniquely.
    Forbidden: asserting failLat1Next without a fail/cancel or when latency!=1.
    """

    # latency=1 at is1 with an ex0 source-cancel condition must set failLat1Next.
    env = pipe_falu_fmul_fdiv__env
    env.drive_ld_cancel(0, "ld2Cancel", 1)
    try:
        hit = build_request(
            robIdx_value=0xB4,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x24,
            latency=1,
            bypassSource=(4, 0, 0),
            bypassDelay=(0, 0, 0),
        )
        await env.request(hit)
        snapshots = [env.last_snapshot] + await env.idle(3)
    finally:
        env.clear_ld_cancel(0)
    assert any(snapshot.get("response.failLat1Next") for snapshot in snapshots), (
        "latency=1 is1 transaction did not assert failLat1Next on an ex0 cancel"
    )

    # latency!=1 with the same ex0 cancel must not set failLat1Next.
    env.drive_ld_cancel(0, "ld2Cancel", 1)
    try:
        wrong_latency = build_request(
            robIdx_value=0xB5,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x25,
            latency=2,
            bypassSource=(4, 0, 0),
            bypassDelay=(0, 0, 0),
        )
        await env.request(wrong_latency)
        snapshots = [env.last_snapshot] + await env.idle(3)
    finally:
        env.clear_ld_cancel(0)
    assert not any(snapshot.get("response.failLat1Next") for snapshot in snapshots), (
        "failLat1Next asserted for a latency!=1 transaction"
    )

    # latency=1 with a clean ex0 must not set failLat1Next and must reach ex0.
    clean = build_request(
        robIdx_value=0xB6, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x26,
        latency=1,
    )
    await env.request(clean)
    snapshots = [env.last_snapshot] + await env.idle(8)
    assert not any(snapshot.get("response.failLat1Next") for snapshot in snapshots)
    assert any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xB6
        for snapshot in snapshots
    ), "clean latency=1 transaction did not reach ex0"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-CANCEL-SRC3")
async def test_cancel_fma_src3_mismatch(pipe_falu_fmul_fdiv__env):
    """S-CANCEL-SRC3 -> C-SRC-CANCEL -> R-SRC-CANCEL.

    Stimulus: is0/is1 transaction with fmaSrc3Wait!=0 and wakeup.m2Vec not
    matching the pdest (or wen=0); add a pdest-matching control.
    Oracle: independent #P-SRC-CANCEL fmaSrc3Wait vs m2Vec match rule.
    Expected/Completion: the mismatched transaction ends with srcCancel/fail and
    no writeback; the matching control is not cancelled.
    Forbidden: false cancel on a match, or continuing to writeback on a mismatch.
    """

    # is0 form: fmaSrc3Wait==1 with a non-matching M2 pdest cancels lane 2.
    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_wb_m2_vec(2, wen=1, pdest=0x34)
    is0_mismatch = build_request(
        robIdx_value=0xB0,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x20,
        psrc=(0, 0, 0x33),
        bypassSource=(0, 0, 2),
        fmaSrc3Wait=1,
    )
    await env.request(is0_mismatch)
    snapshots = [env.last_snapshot] + await env.idle(4)
    is0_cancel = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("response.is0.fail")
        or any(
            int(snapshot.get(f"response.is0.srcCancel_{lane}", 0))
            for lane in range(3)
        )
    ]
    assert len(is0_cancel) == 1, (
        f"expected one is0 fma-src3 cancel, saw {len(is0_cancel)}"
    )
    assert is0_cancel[0]["response.is0.srcCancel_2"] == 1
    assert is0_cancel[0]["response.is0.success"] == 0
    assert not any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xB0
        for snapshot in snapshots
    ), "is0 fma-src3 mismatch unexpectedly advanced"

    # is0 control: the same transaction with a pdest-matching M2 wakeup is not
    # cancelled and reaches ex0.
    env.drive_fp_wb_m2_vec(2, wen=1, pdest=0x33)
    is0_match = build_request(
        robIdx_value=0xB1,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x20,
        psrc=(0, 0, 0x33),
        bypassSource=(0, 0, 2),
        fmaSrc3Wait=1,
    )
    await env.request(is0_match)
    snapshots = [env.last_snapshot] + await env.idle(8)
    assert not any(snapshot.get("response.is0.fail") for snapshot in snapshots)
    assert not any(
        snapshot.get(f"response.is0.srcCancel_{lane}")
        for snapshot in snapshots
        for lane in range(3)
    )
    assert any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xB1
        for snapshot in snapshots
    ), "is0 fma-src3 control did not advance to ex0"

    # is1 form: fmaSrc3Wait==2 with a non-matching M2 pdest cancels at is1.
    env.drive_fp_wb_m2_vec(2, wen=1, pdest=0x44)
    is1_mismatch = build_request(
        robIdx_value=0xB2,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x20,
        psrc=(0, 0, 0x43),
        bypassSource=(0, 0, 2),
        fmaSrc3Wait=2,
    )
    await env.request(is1_mismatch)
    snapshots = [env.last_snapshot] + await env.idle(5)
    is1_cancel = [snapshot for snapshot in snapshots if snapshot.get("response.is1.fail")]
    assert len(is1_cancel) == 1, f"expected one is1 fma-src3 cancel, saw {len(is1_cancel)}"
    assert is1_cancel[0]["response.is1.srcCancel_2"] == 1
    assert not any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xB2
        for snapshot in snapshots
    ), "is1 fma-src3 mismatch unexpectedly advanced"

    # is1 control: matching M2 wakeup keeps the transaction alive.
    env.drive_fp_wb_m2_vec(2, wen=1, pdest=0x43)
    is1_match = build_request(
        robIdx_value=0xB3,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x20,
        psrc=(0, 0, 0x43),
        bypassSource=(0, 0, 2),
        fmaSrc3Wait=2,
    )
    await env.request(is1_match)
    snapshots = [env.last_snapshot] + await env.idle(8)
    assert not any(snapshot.get("response.is1.fail") for snapshot in snapshots)
    assert any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xB3
        for snapshot in snapshots
    ), "is1 fma-src3 control did not advance to ex0"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-CANCEL-LOADM4")
async def test_cancel_loadm4_same_cycle(pipe_falu_fmul_fdiv__env):
    """S-CANCEL-LOADM4 -> C-SRC-CANCEL -> R-SRC-CANCEL.

    Stimulus: ex0Deq/ex1Deq with fmaSrc3LoadM4 asserted and the matching
    in_ldCancel channel driven on the same edge; add a no-ldCancel control.
    Oracle: independent #P-SRC-CANCEL LoadM4 vs ldCancel same-edge rule.
    Expected/Completion: the same-edge hit produces ex0/ex1 fail/srcCancel (ex0
    lane2 includes loadM4, ex1 includes loadM4 cancel) with no writeback; the
    control is not cancelled.
    Forbidden: LoadM4 cancel without ldCancel, or writeback when hit.
    """

    # ex0 LoadM4: fmaSrc3Wait==1, source2==4, matching M2 wakeup removes the
    # only other cancel path, so the same-edge ldCancel0 must raise the ex0
    # loadM4 cancel.  ldCancel is held one extra edge so the failed ex0 deq
    # cannot be re-admitted as ex1 and silently write back.
    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_wb_m2_vec(4, wen=1, pdest=0x55)
    ex0_request = build_request(
        robIdx_value=0xC0,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x21,
        psrc=(0, 0, 0x55),
        bypassSource=(0, 0, 4),
        bypassDelay=(0, 0, 2),
        fmaSrc3Wait=1,
        fmaSrc3LoadM4=1,
    )
    await env.request(ex0_request)
    snapshots = [env.last_snapshot]
    env.drive_ld_cancel(0, "ld2Cancel", 1)
    try:
        snapshots += await env.idle(5)
    finally:
        env.clear_ld_cancel(0)
    snapshots += await env.idle(2)

    ex0_events = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xC0
    ]
    assert len(ex0_events) == 1, f"expected one ex0 mirror, saw {len(ex0_events)}"
    assert ex0_events[0]["response.ex0.fail"] == 1
    assert ex0_events[0]["response.ex0.srcCancel_2"] == 1
    assert ex0_events[0]["response.ex0.success"] == 0
    assert not any(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xC0
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
    ), "ex0 LoadM4-cancelled transaction unexpectedly wrote back"

    # ex1 LoadM4: fmaSrc3Wait==2, source2==5, same-edge ldCancel1 at ex1.
    env.drive_fp_wb_m2_vec(5, wen=1, pdest=0x66)
    ex1_request = build_request(
        robIdx_value=0xC1,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x23,
        psrc=(0, 0, 0x66),
        bypassSource=(0, 0, 5),
        bypassDelay=(0, 0, 2),
        fmaSrc3Wait=2,
        fmaSrc3LoadM4=1,
    )
    await env.request(ex1_request)
    snapshots = [env.last_snapshot]
    env.drive_ld_cancel(1, "ld2Cancel", 1)
    try:
        snapshots += await env.idle(6)
    finally:
        env.clear_ld_cancel(1)
    snapshots += await env.idle(3)

    ex1_cancel = [snapshot for snapshot in snapshots if snapshot.get("response.ex1.fail")]
    assert len(ex1_cancel) == 1, f"expected one ex1 cancellation, saw {len(ex1_cancel)}"
    assert ex1_cancel[0]["response.ex1.srcCancel_2"] == 1
    assert ex1_cancel[0]["response.ex1.success"] == 0
    assert not any(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xC1
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
    ), "ex1 LoadM4-cancelled transaction unexpectedly wrote back"

    # Control: identical ex0 LoadM4 setup without any ldCancel must not cancel.
    env.drive_fp_wb_m2_vec(4, wen=1, pdest=0x77)
    control = build_request(
        robIdx_value=0xC2,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x24,
        psrc=(0, 0, 0x77),
        bypassSource=(0, 0, 4),
        bypassDelay=(0, 0, 2),
        fmaSrc3Wait=1,
        fmaSrc3LoadM4=1,
    )
    await env.request(control)
    snapshots = [env.last_snapshot] + await env.idle(8)
    control_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xC2
    ]
    assert len(control_ex0) == 1
    assert control_ex0[0]["response.ex0.fail"] == 0
    assert all(
        int(control_ex0[0].get(f"response.ex0.srcCancel_{lane}", 0)) == 0
        for lane in range(3)
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-CANCEL-MULTI")
async def test_cancel_multiple_lanes(pipe_falu_fmul_fdiv__env):
    """S-CANCEL-MULTI -> C-SRC-CANCEL -> R-SRC-CANCEL.

    Stimulus: hit two or more load-source cancel lanes on one transaction (e.g.
    idx4 and idx5 ldCancel) and layer the fmaSrc3 condition for multi-source
    contention.
    Oracle: independent #P-SRC-CANCEL multi-source bitwise-OR rule.
    Expected/Completion: srcCancel merges all hit lanes with fail asserted; no
    writeback or success; the bitmap matches the independent judgement per bit.
    Forbidden: success or partial writeback from a multi-source cancel.
    """

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0xD0,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=0x22,
        bypassSource=(4, 5, 0),
        bypassDelay=(1, 1, 0),
    )
    await env.request(request)
    snapshots = [env.last_snapshot]

    # Two load-source lanes (idx4 -> ldCancel0, idx5 -> ldCancel1) asserted on
    # the same edge; the independent judgement is the per-lane OR of the two
    # matching channels, so lanes 0 and 1 must both cancel and lane 2 stay 0.
    env.drive_ld_cancel(0, "ld2Cancel", 1)
    env.drive_ld_cancel(1, "ld2Cancel", 1)
    try:
        snapshots += await env.idle(1)
    finally:
        env.clear_ld_cancel(0)
        env.clear_ld_cancel(1)
    snapshots += await env.idle(4)

    is1_cancel = [snapshot for snapshot in snapshots if snapshot.get("response.is1.fail")]
    assert len(is1_cancel) == 1, f"expected one is1 cancel assertion, saw {len(is1_cancel)}"
    cancel = is1_cancel[0]
    assert cancel["response.is1.srcCancel_0"] == 1
    assert cancel["response.is1.srcCancel_1"] == 1
    assert cancel.get("response.is1.srcCancel_2", 0) == 0
    assert cancel["response.is1.success"] == 0

    assert not any(
        int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xD0
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
    ), "multi-source cancelled transaction unexpectedly reached ex0"
    assert not any(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xD0
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
    ), "multi-source cancelled transaction unexpectedly wrote back"

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FLUSH-ENTRY")
async def test_flush_entry_rejects(pipe_falu_fmul_fdiv__env):
    """S-FLUSH-ENTRY -> C-FLUSH -> R-FLUSH.

    Stimulus: flush valid on the same edge as the issue0.req uop, level=1 and
    flush robIdx pointing at that entry uop, payload stable.
    Oracle: #P-FLUSH entry compare + #P-ISSUE-ACCEPT flush rejection.
    Expected/Completion: the entry uop creates no live transaction; no
    same-identity ex0.observe/writeback/wakeup; is0 may show cancel/fail; a
    non-hit control is established, distinguishable from the hit.
    Forbidden: flush-hit uop causing writeback or wakeup.
    """

    env = pipe_falu_fmul_fdiv__env
    victim = build_request(
        robIdx_value=0x50, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x10
    )
    control = build_request(
        robIdx_value=0x51, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x11
    )

    env.drive_flush(level=1, robIdx_flag=0, robIdx_value=0x50)
    try:
        victim_tx = await env.request(victim)
        entry = env.last_snapshot
    finally:
        env.clear_flush()

    assert env.accept(victim_tx) is False
    assert env.checker.rejected == 1
    assert entry["flush.valid"] == 1
    assert entry["flush.bits.level"] == 1

    snapshots = [entry] + await env.idle(6)
    assert not any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x50
        for snapshot in snapshots
    ), "flush-hit entry uop unexpectedly reached ex0"
    assert not any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x50
        for snapshot in snapshots
    ), "flush-hit entry uop unexpectedly wrote back"
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x10
        for snapshot in snapshots
    ), "flush-hit entry uop unexpectedly published a wakeup"

    # A different-robIdx control is not covered by the flush and must survive.
    control_tx = await env.request(control)
    assert env.accept(control_tx) is True
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(8)
    control_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x51
    ]
    assert len(control_ex0) == 1
    assert control_ex0[0]["response.ex0.success"] == 1

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FLUSH-STAGES")
async def test_flush_stages_younger(pipe_falu_fmul_fdiv__env):
    """S-FLUSH-STAGES -> C-FLUSH -> R-FLUSH.

    Stimulus: place distinct-robIdx transactions at is0, is1 and ex0, then flush
    level=0 at a robIdx older than all three (flag^value wrap) so all are younger.
    Oracle: independent #P-FLUSH robIdx age/flag^value comparison.
    Expected/Completion: all three younger transactions stop (no advance, no
    writeback, no wakeup); older control transactions continue and write back;
    ex0.observe.valid used only as indirect no-advance evidence (OP-13).
    Forbidden: cancelling older-than-target transactions or letting a cancelled
    transaction complete.
    """

    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_rd_data({0: _double(1.0), 1: _double(2.0), 2: _double(3.0)})
    env.drive_busy_table_empty(1)

    older = build_request(
        robIdx_value=0x6F,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x60,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    younger = [
        build_request(
            robIdx_value=0x71 + index,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x61 + index,
        )
        for index in range(3)
    ]

    older_tx = await env.request(older)
    snapshots = [env.last_snapshot]
    younger_tx = []
    for request in younger:
        younger_tx.append(await env.request(request))
        snapshots.append(env.last_snapshot)

    # level=0 flush at the older 0x70 cancels all three younger stages
    # (0x71/0x72/0x73) while the older FDIV 0x6F keeps running.
    env.drive_flush(level=0, robIdx_flag=0, robIdx_value=0x70)
    try:
        snapshots += await env.idle(4)
    finally:
        env.clear_flush()
    snapshots += await env.idle(24)

    younger_values = {0x71, 0x72, 0x73}
    assert not any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) in younger_values
        for snapshot in snapshots
    ), "younger-than-target transaction unexpectedly wrote back"
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) in {0x61, 0x62, 0x63}
        for snapshot in snapshots
    ), "younger-than-target transaction unexpectedly published a wakeup"
    older_wb = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x6F
    ]
    assert len(older_wb) == 1, "older-than-target FDIV did not complete exactly once"
    assert older_wb[0]["wb.fp.pdest"] == 0x60

    for tx in younger_tx:
        env.withdraw(tx)

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FLUSH-FDIV")
async def test_flush_fdiv_no_completion(pipe_falu_fmul_fdiv__env):
    """S-FLUSH-FDIV -> C-FLUSH -> R-FLUSH.

    Stimulus: launch one FDIV, then before completion drive a level=1 flush at a
    younger-or-same robIdx target; add a no-flush control of the same launch.
    Oracle: #P-FLUSH in-flight FDIV cancel + #P-FDIV-COMPLETE flush priority.
    Expected/Completion: the flushed sample produces no FDIV completion writeback
    or wakeup; the control produces exactly one completion; already-issued reads
    are not withdrawn and not counted as failure.
    Forbidden: a flushed FDIV writing back or waking ahead.
    """

    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_rd_data({0: _double(1.0), 1: _double(3.0), 2: _double(5.0)})
    env.drive_busy_table_empty(1)

    victim = build_request(
        robIdx_value=0xE4,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x74,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(victim)
    # Let the divider start (ex0 -> FEX1) but flush well before its finish.
    snapshots = [env.last_snapshot] + await env.idle(3)
    env.drive_flush(level=1, robIdx_flag=0, robIdx_value=0xE4)
    try:
        snapshots += await env.idle(3)
    finally:
        env.clear_flush()
    snapshots += await env.idle(24)

    assert not any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xE4
        for snapshot in snapshots
    ), "flushed in-flight FDIV still wrote back"
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x74
        for snapshot in snapshots
    ), "flushed in-flight FDIV still published a wakeup"

    # No-flush control of the same launch must complete exactly once.
    control = build_request(
        robIdx_value=0xE5,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x75,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(control)
    snapshots = [env.last_snapshot] + await env.idle(300)
    control_wb = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xE5
    ]
    assert len(control_wb) == 1, "un-flushed FDIV control must complete exactly once"
    assert control_wb[0]["wb.fp.pdest"] == 0x75

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FLUSH-YOUNGER")
async def test_flush_age_wrap_younger(pipe_falu_fmul_fdiv__env):
    """S-FLUSH-YOUNGER -> C-FLUSH -> R-FLUSH.

    Stimulus: several distinct-robIdx in-flight transactions crossing the flag
    wrap (target flag=0/value=7, younger flag=1/value=0, older flag=0/value=6),
    flush level=0 at the target.
    Oracle: independent #P-FLUSH flag^value wrap age rule + input history.
    Expected/Completion: younger transactions are cancelled, older survive; the
    cancelled/survived set matches the independent age judgement per identity.
    Forbidden: wrap comparison reversing age or cancelling unrelated same-age
    transactions.
    """

    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_rd_data({0: _double(1.0), 1: _double(2.0), 2: _double(3.0)})
    env.drive_busy_table_empty(1)

    older = build_request(
        robIdx_flag=0,
        robIdx_value=0x06,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x60,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    younger = [
        build_request(
            robIdx_flag=flag,
            robIdx_value=value,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x61 + index,
        )
        for index, (flag, value) in enumerate(((1, 0x00), (1, 0x01), (0, 0x08)))
    ]

    older_tx = await env.request(older)
    snapshots = [env.last_snapshot]
    younger_tx = []
    for request in younger:
        younger_tx.append(await env.request(request))
        snapshots.append(env.last_snapshot)

    # level=0 flush at flag=0/value=7: flag^value makes (1,0),(1,1),(0,8)
    # younger and keeps (0,6) older, independent of the DUT's internals.
    env.drive_flush(level=0, robIdx_flag=0, robIdx_value=0x07)
    try:
        snapshots += await env.idle(4)
    finally:
        env.clear_flush()
    snapshots += await env.idle(24)

    younger_values = {0x00, 0x01, 0x08}
    assert not any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) in younger_values
        for snapshot in snapshots
    ), "wrap-younger transaction unexpectedly wrote back"
    assert not any(
        (snapshot.get("wakeup.m2.wen") and int(snapshot.get("wakeup.m2.pdest", 0)) in {0x61, 0x62, 0x63})
        for snapshot in snapshots
    ), "wrap-younger transaction unexpectedly published a wakeup"
    older_wb = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x06
    ]
    assert len(older_wb) == 1, "older-than-target FDIV did not complete exactly once"
    assert older_wb[0]["wb.fp.pdest"] == 0x60

    # The three younger transactions were independently judged flushed.
    for tx in younger_tx:
        env.withdraw(tx)

    env.finish(require_complete=True)


@pytest.mark.scenario("S-FLUSH-COMPETE")
async def test_flush_wins_over_completion(pipe_falu_fmul_fdiv__env):
    """S-FLUSH-COMPETE -> C-FLUSH -> R-FLUSH.

    Stimulus: force an FDIV expected completion edge to coincide with a flush
    targeting that transaction; add a no-flush control of the same launch.
    Oracle: independent #P-FLUSH flush-over-completion rule.
    Expected/Completion: same-edge competition gives flush priority (no
    wb.robOut.valid/wb.fpOut.wen/wakeup); the control completes exactly once; the
    two samples are distinguishable.
    Forbidden: completion beating flush or a double writeback on the same edge.
    """

    env = pipe_falu_fmul_fdiv__env
    rd_data = {0: _double(1.0), 1: _double(2.0), 2: _double(3.0)}
    env.drive_fp_rd_data(rd_data)
    env.drive_busy_table_empty(1)

    # Measure the deterministic completion offset of one launch, then reset and
    # replay the identical launch with a same-robIdx level=1 flush on that edge.
    control = build_request(
        robIdx_value=0xD0,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x76,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(control)
    snapshots = [env.last_snapshot] + await env.idle(40)
    control_wb = [
        index
        for index, snapshot in enumerate(snapshots)
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xD0
    ]
    assert len(control_wb) == 1, (
        f"control FDIV must complete exactly once, saw {len(control_wb)}"
    )
    completion_edge = control_wb[0]

    await env.reset()
    env.drive_fp_rd_data(rd_data)
    env.drive_busy_table_empty(1)
    victim = build_request(
        robIdx_value=0xD1,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x77,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    await env.request(victim)
    snapshots = [env.last_snapshot]
    snapshots += await env.idle(max(0, completion_edge - 2))
    flush_start = len(snapshots)
    env.drive_flush(level=1, robIdx_flag=0, robIdx_value=0xD1)
    try:
        snapshots += await env.idle(4)  # covers the predicted completion edge
    finally:
        env.clear_flush()
    snapshots += await env.idle(20)

    victim_wb = [
        index
        for index, snapshot in enumerate(snapshots)
        if snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0xD1
    ]
    assert not victim_wb, (
        "flush did not prevent the predicted completion edge; "
        f"control completion_edge={completion_edge}, victim writebacks at {victim_wb}"
    )
    # A wakeup may already have been published before the flush edge; it is not
    # retractable.  No NEW ahead wakeup may appear from the flush edge onward.
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x77
        for snapshot in snapshots[flush_start:]
    ), "flush victim published a new wakeup at/after the flush edge"

    env.finish(require_complete=False)


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_inflight_clears(pipe_falu_fmul_fdiv__env):
    """S-RESET-INFLIGHT -> C-RESET -> R-RESET.

    Stimulus: hold FALU/FMUL transactions at is0/is1/ex0 and one FDIV in flight;
    assert reset asynchronously (high) off the rising edge, hold, release, then
    send a first legal uop.
    Oracle: #P-RESET async active-high clear contract + input history.
    Expected/Completion: during reset resp.*/wb.*/wakeup.* are inactive and
    ex0.observe.valid=0; in-flight transactions (incl. FDIV) are dropped with no
    residual writeback/wakeup; the first post-release uop re-pipelines from empty.
    Forbidden: retaining old valid/response/writeback/wakeup or writing an
    in-flight FDIV completion.
    """

    env = pipe_falu_fmul_fdiv__env
    env.drive_fp_rd_data({0: _double(1.0), 1: _double(3.0), 2: _double(5.0)})
    env.drive_busy_table_empty(1)
    fdiv = build_request(
        robIdx_value=0xC7,
        uopIdx=0,
        fuType=1 << 14,
        opcode=6,
        fpWen=1,
        pdest=0x27,
        fpRen=(1, 1, 0),
        bypassDelay=(2, 2, 0),
        psrc=(0, 0, 0),
    )
    falu_a = build_request(
        robIdx_value=0xC8, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x28
    )
    falu_b = build_request(
        robIdx_value=0xC9, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x29
    )

    in_flight = [await env.request(fdiv)]
    in_flight.append(await env.request(falu_a))
    in_flight.append(await env.request(falu_b))
    reset_snapshots = await env.reset()

    for snapshot in reset_snapshots:
        assert snapshot.get("wb.rob.valid", 0) == 0
        assert snapshot.get("wb.fp.wen", 0) == 0
        assert snapshot.get("wakeup.m2.wen", 0) == 0
        assert snapshot.get("wakeup.m4.wen", 0) == 0
        assert snapshot.get("ex0_observe.valid", 0) == 0

    snapshots = reset_snapshots + await env.idle(30)
    for identity in (0xC7, 0xC8, 0xC9):
        assert not any(
            snapshot.get("wb.rob.valid")
            and int(snapshot.get("wb.rob.robIdx_value", 0)) == identity
            for snapshot in snapshots
        ), f"reset retained a writeback for robIdx=0x{identity:x}"
    assert not any(
        snapshot.get("wakeup.m2.wen")
        and int(snapshot.get("wakeup.m2.pdest", 0)) == 0x27
        for snapshot in snapshots
    ), "reset retained the in-flight FDIV wakeup"

    post = build_request(
        robIdx_value=0xCA, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x2A
    )
    await env.request(post)
    snapshots = [env.last_snapshot] + await env.idle(8)
    post_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xCA
    ]
    assert len(post_ex0) == 1, "first post-release uop did not re-pipeline"
    assert post_ex0[0]["response.ex0.success"] == 1

    for tx in in_flight:
        env.withdraw(tx)
    env.finish(require_complete=True)


@pytest.mark.scenario("S-RESET-IDLE")
async def test_reset_idle_replays_first(pipe_falu_fmul_fdiv__env):
    """S-RESET-IDLE -> C-RESET -> R-RESET.

    Stimulus: with an empty pipeline and no in-flight transaction, assert and
    release reset, then send one legal uop; add an identical no-reset control
    sequence.
    Oracle: #P-RESET idle-reset contract + input history.
    Expected/Completion: outputs are inactive during reset; the first post-release
    uop is established and advances with no fabricated response/writeback,
    matching the control sequence.
    Forbidden: idle reset fabricating a transaction, response or wakeup.
    """

    env = pipe_falu_fmul_fdiv__env
    reset_snapshots = await env.reset()
    for snapshot in reset_snapshots:
        assert snapshot.get("wb.rob.valid", 0) == 0
        assert snapshot.get("wb.fp.wen", 0) == 0
        assert snapshot.get("wakeup.m2.wen", 0) == 0
        assert snapshot.get("wakeup.m4.wen", 0) == 0
        assert snapshot.get("ex0_observe.valid", 0) == 0

    first = build_request(
        robIdx_value=0xA5, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x15
    )
    await env.request(first)
    snapshots = [env.last_snapshot] + await env.idle(8)
    first_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xA5
    ]
    assert len(first_ex0) == 1, "first post-reset uop did not advance exactly once"
    assert first_ex0[0]["response.ex0.success"] == 1
    assert first_ex0[0]["response.ex0.fail"] == 0

    # Identical no-reset control sequence behaves the same.
    control = build_request(
        robIdx_value=0xA6, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=0x16
    )
    await env.request(control)
    snapshots = [env.last_snapshot] + await env.idle(8)
    control_ex0 = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0xA6
    ]
    assert len(control_ex0) == 1
    assert control_ex0[0]["response.ex0.success"] == 1

    env.finish(require_complete=True)


# ---------------------------------------------------------------------------
# Stage 15 coverage refinement: directed legal stimuli for reachable bins that
# the earlier scenario tests did not yet drive (bypass delay x source matrix,
# single read-request channel, single load-cancel lane 1).  Each test uses the
# same independent oracle and completion obligation as its scenario siblings.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-BYPASS-SRCSEL")
async def test_bypass_delay_source_matrix(pipe_falu_fmul_fdiv__env):
    """S-BYPASS-SRCSEL/S-BYPASS-D0/D1/HIGH -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: drive the full 3 x 8 matrix of bypassDelay class (0 -> wb.fpNext,
    1 -> wb.fp0, high -> srcData) times bypassSource index 0..7 on src0, with a
    unique value per lane and normal operands; each uop is an FDIV whose src1 is
    1.0 so the writeback exposes the selected src0 exactly.
    Oracle: independent #P-BYPASS 8-entry lane table (index 7 aliases lane0) and
    the delay precedence rule; values come from the stimulus, not the DUT.
    Expected/Completion: for every (delayclass, source) the writeback equals the
    independently selected 64-bit value; one completion per launch.
    Forbidden: any other lane / delay layer leaking into the selection.
    """

    env = pipe_falu_fmul_fdiv__env
    fp_next = {lane: _double(2.0 + lane) for lane in range(7)}
    fp0 = {lane: _double(16.0 + lane) for lane in range(7)}
    highlight = _double(4.0)
    rd_data = {0: highlight, 1: _DOUBLE_ONE, 2: _double(33.0)}
    try:
        for delay in (0, 1, 2):
            for source in range(8):
                rob_idx = 0x30 + delay * 8 + source
                quotient = await _fdiv_src0(
                    env,
                    rob_idx=rob_idx,
                    fp_next=fp_next,
                    fp0=fp0,
                    rd_data=rd_data,
                    fp_ren=(1, 1, 0),
                    delay=(delay, 2, 0),
                    source=(source, 0, 0),
                    idle=48,
                )
                if delay == 0:
                    expected = _lane_value(fp_next, source)
                elif delay == 1:
                    expected = _lane_value(fp0, source)
                else:
                    expected = highlight
                assert quotient == expected, (
                    f"delay={delay} source={source}: expected={expected:#018x} "
                    f"observed={quotient:#018x}"
                )
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.scenario("S-RDADDR-REQ")
async def test_rdaddr_single_channel(pipe_falu_fmul_fdiv__env):
    """S-RDADDR-REQ -> C-RDADDR -> R-RDADDR.

    Stimulus: one is1Next transaction per case with exactly one source enabled
    for RF read (fpRen_n=1, bypassDelay_n[1]=1, channel 2 fmaSrc3Wait==0); the
    other sources have fpRen=0 so no request is issued for them.
    Oracle: independent #P-RDADDR per-channel ren/addr/identity condition.
    Expected/Completion: only the enabled channel asserts ren with addr=psrc_n,
    matching robIdx/chanelIdx; each case is a single-channel request.
    Forbidden: a gated channel issuing ren or an address from another source.
    """

    env = pipe_falu_fmul_fdiv__env
    cases = [
        # (fpRen, bypassDelay, enabled channel)
        ((1, 0, 0), (2, 0, 0), 0),
        ((0, 1, 0), (0, 2, 0), 1),
        ((0, 0, 1), (0, 0, 2), 2),
    ]
    for index, (fp_ren, delay, enabled) in enumerate(cases):
        rob_idx = 0x67 + index
        request = build_request(
            robIdx_value=rob_idx,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=0x30 + index,
            chanelIdx=5,
            psrc=(0x11, 0x22, 0x33),
            fpRen=fp_ren,
            bypassDelay=delay,
            fmaSrc3Wait=0,
        )
        await env.request(request)
        snapshots = [env.last_snapshot] + await env.idle(2)
        ren_cycles = [
            snapshot
            for snapshot in snapshots
            if any(int(snapshot.get(f"rd_addr.ch{i}.ren", 0)) for i in range(3))
        ]
        assert ren_cycles, f"enabled channel {enabled} issued no read request"
        ren = ren_cycles[0]
        for channel in range(3):
            want = 1 if channel == enabled else 0
            got = int(ren.get(f"rd_addr.ch{channel}.ren", 0))
            assert got == want, (
                f"channel {channel} ren: expected={want} observed={got}"
            )
        assert int(ren[f"rd_addr.ch{enabled}.addr"]) == (0x11, 0x22, 0x33)[enabled]
        assert int(ren[f"rd_addr.ch{enabled}.robIdx_value"]) == rob_idx
        assert int(ren[f"rd_addr.ch{enabled}.chanelIdx"]) == 5

    snapshots = await env.idle(8)
    env.finish(require_complete=True)


@pytest.mark.scenario("S-CANCEL-LD-MATCH")
async def test_source_cancel_is1_lane1_terminates_without_writeback(pipe_falu_fmul_fdiv__env):
    """S-CANCEL-LD-MATCH -> C-SRC-CANCEL -> R-SRC-CANCEL (single lane 1).

    Stimulus: a load source on src1 with bypassSource idx5 and bypassDelay[1]=1,
    then ldCancel lane 1 on the second beat; no other cancel source.
    Oracle: independent #P-SRC-CANCEL load idx 5 -> ldCancel lane 1 match rule.
    Expected/Completion: exactly one is1 srcCancel_1 with fail, lanes 0/2 clear,
    no ex0 mirror and no writeback; completion obligation withdrawn by the
    environment's documented pre-ex0 cancel rule.
    Forbidden: success or writeback of the cancelled lane-1 transaction.
    """

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0x61,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=9,
        bypassSource=(0, 5, 0),
        bypassDelay=(0, 1, 0),
    )
    await env.request(request)
    snapshots = [env.last_snapshot]
    env.drive_ld_cancel(1, "ld2Cancel", 1)
    try:
        snapshots += await env.idle(4)
    finally:
        env.clear_ld_cancel(1)
    snapshots += await env.idle(6)

    cancel_cycles = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("response.is1.fail")
        or any(snapshot.get(f"response.is1.srcCancel_{lane}") for lane in range(3))
    ]
    assert len(cancel_cycles) == 1, (
        f"expected one is1 cancel assertion, saw {len(cancel_cycles)}"
    )
    cancel = cancel_cycles[0]
    assert cancel["response.is1.srcCancel_1"] == 1
    assert cancel.get("response.is1.srcCancel_0", 0) == 0
    assert cancel.get("response.is1.srcCancel_2", 0) == 0
    assert cancel["response.is1.fail"] == 1
    assert cancel["response.is1.success"] == 0

    assert not any(
        snapshot.get("ex0_observe.valid")
        and int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x61
        for snapshot in snapshots
    ), "lane-1 cancelled transaction unexpectedly reached ex0"
    assert not any(
        snapshot.get("wb.rob.valid")
        and int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x61
        for snapshot in snapshots
    ), "lane-1 cancelled transaction unexpectedly wrote back"

    env.finish(require_complete=True)


# ---------------------------------------------------------------------------
# Stage 17: constrained-random scenarios (``@pytest.mark.random``).
#
# These tests *extend* the directed scenario checks above; they never replace a
# key directed combination and never supply the missing independent FP oracle
# (OPEN-FP-DATA-01).  Values come from a runner-seeded RNG (the same
# ``--toffee-ut-seed`` value that the root fixture forwards to the native
# constructor), so a directed replay and a full run drive the identical case.
# Every expected value is derived from the driven input history and the
# confirmed ``#P-*`` decode, never read back from the DUT.
# ---------------------------------------------------------------------------


def _runner_seed(request):
    """Return the runner-requested seed (same default as ``conftest.py``)."""

    option = getattr(request.config.option, "toffee_ut_seed", None)
    return 1 if option is None else int(option)


def _seeded_rng(request, salt):
    return random.Random(_runner_seed(request) ^ salt)


def _finite_bits(rng):
    """A random finite normal IEEE-754 double.

    Sign, exponent (kept in a normal mid-range) and all 52 mantissa bits stay
    random, so the full 64-bit bypass data path is exercised while the identity
    ``x / 1.0 == x`` stays exact and the divider latency stays bounded.
    """

    sign = rng.getrandbits(1)
    exponent = rng.randrange(0x100, 0x700)
    mantissa = rng.getrandbits(52)
    return (sign << 63) | (exponent << 52) | mantissa


def _unique_finite_bits(rng, count):
    values = []
    while len(values) < count:
        candidate = _finite_bits(rng)
        if candidate == _DOUBLE_ONE or candidate in values:
            continue
        values.append(candidate)
    return values


def _mapped_lane(source):
    index = source & _LANE_MASK
    return 0 if index == 7 else index


_BYPASS_RANDOM_MODES = [
    pytest.param(
        "S-BYPASS-D0",
        0,
        id="S-BYPASS-D0",
        marks=pytest.mark.scenario("S-BYPASS-D0"),
    ),
    pytest.param(
        "S-BYPASS-D1",
        1,
        id="S-BYPASS-D1",
        marks=pytest.mark.scenario("S-BYPASS-D1"),
    ),
    pytest.param(
        "S-BYPASS-HIGH",
        2,
        id="S-BYPASS-HIGH",
        marks=pytest.mark.scenario("S-BYPASS-HIGH"),
    ),
    pytest.param(
        "S-BYPASS-SRCSEL",
        3,
        id="S-BYPASS-SRCSEL",
        marks=pytest.mark.scenario("S-BYPASS-SRCSEL"),
    ),
    pytest.param(
        "S-BYPASS-FPREN0",
        4,
        id="S-BYPASS-FPREN0",
        marks=pytest.mark.scenario("S-BYPASS-FPREN0"),
    ),
]


@pytest.mark.random
@pytest.mark.parametrize("scenario, mode", _BYPASS_RANDOM_MODES)
async def test_random_bypass_select(pipe_falu_fmul_fdiv__env, request, scenario, mode):
    """Constrained-random bypass selection -> C-BYPASS -> R-BYPASS-SELECT.

    Stimulus: for each trial a fresh 64-bit lane table is drawn from the
    runner-seeded RNG (sign/exponent/mantissa random, finite normal) and a
    random ``bypassSource``/``bypassDelay`` selects src0.  ``mode`` keeps the
    per-scenario contract: D0 delay=0, D1 delay=1, HIGH delay[1]=1, SRCSEL the
    8-entry lane table at delay 0/1, FPREN0 fpRen=0 with fpRen=1 as the same
    control.  The selected value is observed through the FDIV(src0 / 1.0)
    writeback, which is exactly src0 for finite normal values.
    Oracle: independent #P-BYPASS delay/source decode plus the stimulus-side
    lane data; no DUT internal is read.
    Expected/Completion: every selected value is bit-equal to the decoded lane
    value (or 0 for fpRen=0) and distinguishable from the unselected lanes.
    Forbidden: another lane/fp0/fpNext/srcData value leaking into the selection.
    """

    env = pipe_falu_fmul_fdiv__env
    rng = _seeded_rng(request, 0xB1A5)
    trials = 5
    try:
        for trial in range(trials):
            pool = _unique_finite_bits(rng, 16)
            fp_next = {lane: pool[lane] for lane in range(7)}
            fp0 = {lane: pool[7 + lane] for lane in range(7)}
            src_data = pool[14]
            rd_data = {0: src_data, 1: _DOUBLE_ONE, 2: pool[15]}

            source = rng.randrange(8)
            if mode == 0:
                delay, fp_ren = 0, 1
            elif mode == 1:
                delay, fp_ren = 1, 1
            elif mode == 2:
                delay, fp_ren = rng.choice((2, 3)), 1
            elif mode == 3:
                delay, fp_ren = rng.choice((0, 1)), 1
            else:
                delay, fp_ren = rng.choice((0, 1, 2, 3)), 0

            rob_idx = rng.randrange(0x100)
            quotient = await _fdiv_src0(
                env,
                rob_idx=rob_idx,
                fp_next=fp_next,
                fp0=fp0,
                rd_data=rd_data,
                fp_ren=(fp_ren, 1, 0),
                delay=(delay, 2, 0),
                source=(source, 0, 0),
                idle=256,
            )

            mapped = _mapped_lane(source)
            if fp_ren == 0:
                expected = 0
            elif delay & 0x2:
                expected = src_data
            elif delay == 0:
                expected = fp_next[mapped]
            else:
                expected = fp0[mapped]

            assert quotient == expected, (
                f"{scenario} trial {trial}: source={source} delay={delay} "
                f"fpRen={fp_ren} expected={expected:#018x} "
                f"observed={quotient:#018x}"
            )
            if fp_ren == 0:
                assert quotient != src_data
            elif delay & 0x2:
                assert quotient != fp_next[mapped]
                assert quotient != fp0[mapped]
            elif delay == 0:
                assert quotient != fp0[mapped]
                assert quotient != src_data
            else:
                assert quotient != fp_next[mapped]
                assert quotient != src_data
    finally:
        env.clear_fp_data_sources()

    env.finish(require_complete=True)


@pytest.mark.random
@pytest.mark.scenario("S-RDADDR-REQ")
async def test_random_rdaddr_identity(pipe_falu_fmul_fdiv__env, request):
    """Constrained-random RF read request identity -> C-RDADDR -> R-RDADDR.

    Stimulus: five trials with random ``psrc`` (three 8-bit addresses), random
    ``robIdx_flag/value/isFormer`` and ``chanelIdx``; fpRen=1, bypassDelay[1]=1
    and fmaSrc3Wait=0 so all three channels issue.
    Oracle: independent #P-RDADDR gate decode plus the driven input history.
    Expected/Completion: every channel ren=1 with addr=psrc_n and the exact
    robIdx(flag/value/isFormer)/chanelIdx identity of the driving uop, with no
    cross-channel mix-up.
    Forbidden: gated ren or another source's address/identity on a channel.
    """

    env = pipe_falu_fmul_fdiv__env
    rng = _seeded_rng(request, 0xADD2)
    for trial in range(5):
        rob_flag = rng.getrandbits(1)
        rob_value = rng.randrange(0x100)
        rob_former = rng.getrandbits(1)
        chan = rng.randrange(8)
        psrc = tuple(rng.randrange(0x100) for _ in range(3))
        case = build_request(
            robIdx_flag=rob_flag,
            robIdx_value=rob_value,
            robIdx_isFormer=rob_former,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=rng.randrange(0x100),
            chanelIdx=chan,
            psrc=psrc,
            fpRen=(1, 1, 1),
            bypassDelay=(2, 2, 2),
            bypassSource=(0, 0, 0),
            fmaSrc3Wait=0,
        )
        await env.request(case)
        snapshots = [env.last_snapshot] + await env.idle(2)
        ren_cycles = [
            snapshot
            for snapshot in snapshots
            if any(int(snapshot.get(f"rd_addr.ch{i}.ren", 0)) for i in range(3))
        ]
        assert ren_cycles, f"trial {trial}: no rdAddr request was issued"
        ren = ren_cycles[0]
        for index in range(3):
            assert ren[f"rd_addr.ch{index}.ren"] == 1
            assert int(ren[f"rd_addr.ch{index}.addr"]) == psrc[index]
            assert int(ren[f"rd_addr.ch{index}.robIdx_flag"]) == rob_flag
            assert int(ren[f"rd_addr.ch{index}.robIdx_value"]) == rob_value
            assert int(ren[f"rd_addr.ch{index}.robIdx_isFormer"]) == rob_former
            assert int(ren[f"rd_addr.ch{index}.chanelIdx"]) == chan
        snapshots += await env.idle(8)

    env.finish(require_complete=True)


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-CONT")
async def test_random_entry_stream(pipe_falu_fmul_fdiv__env, request):
    """Constrained-random continuous entry stream -> C-ENTRY -> R-ENTRY-ACCEPT.

    Stimulus: a random number (2..6) of consecutive valid uops with distinct
    random 8-bit ``robIdx_value`` identities and random ``pdest``; no
    flush/cancel.
    Oracle: driven input history plus #P-ISSUE-ACCEPT (valid-driven accept).
    Expected/Completion: every uop is accepted; is0 success stays 0 with no
    fail/srcCancel; each identity appears at ex0.observe exactly once in issue
    order with no extra or missing transaction.
    Forbidden: accepting a payload outside the input history or dropping /
    duplicating an ex0 identity.
    """

    env = pipe_falu_fmul_fdiv__env
    rng = _seeded_rng(request, 0xE17C)
    count = rng.randrange(2, 7)
    values = rng.sample(range(0x40, 0x100), count)
    requests = [
        build_request(
            robIdx_value=value,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=rng.randrange(0x100),
        )
        for value in values
    ]

    transactions = []
    snapshots = []
    for req in requests:
        transactions.append(await env.request(req))
        snapshots.append(env.last_snapshot)
    snapshots += await env.idle(12)

    assert [env.accept(tx) for tx in transactions] == [True] * count
    for snapshot in snapshots:
        assert snapshot.get("response.is0.success", 0) == 0
        assert snapshot.get("response.is0.fail", 0) == 0
        assert all(
            int(snapshot.get(f"response.is0.srcCancel_{lane}", 0)) == 0
            for lane in range(3)
        )

    observed = [
        int(snapshot["ex0_observe.ctrl.robIdx_value"])
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
    ]
    assert observed == values, (
        f"entry stream identity/order mismatch: expected={values} observed={observed}"
    )

    env.finish(require_complete=True)


@pytest.mark.random
@pytest.mark.scenario("S-PIPE-STALL")
async def test_random_stall_stream(pipe_falu_fmul_fdiv__env, request):
    """Constrained-random single-cycle stall -> C-PIPE -> R-PIPE-ADVANCE.

    Stimulus: a random stream (3..6 uops) with distinct random 8-bit robIdx
    identities and one in_is0Next_valid=0 stall edge at a random interior
    position; no flush/cancel.
    Oracle: driven input history plus #P-PIPE-ADVANCE per-edge advance.
    Expected/Completion: the stall adds no transaction; every uop still appears
    at ex0.observe exactly once in issue order with no duplicate or lost
    identity.
    Forbidden: advance on the stall edge, reorder, or swallow a valid uop.
    """

    env = pipe_falu_fmul_fdiv__env
    rng = _seeded_rng(request, 0x57A1)
    count = rng.randrange(3, 7)
    values = rng.sample(range(0x20, 0x80), count)
    requests = [
        build_request(
            robIdx_value=value,
            uopIdx=0,
            fuType=1,
            opcode=1,
            fpWen=1,
            pdest=rng.randrange(0x100),
        )
        for value in values
    ]
    stall_index = rng.randrange(1, count)

    transactions = []
    snapshots = []
    for index, req in enumerate(requests):
        if index == stall_index:
            snapshots += await env.idle(1)
        transactions.append(await env.request(req))
        snapshots.append(env.last_snapshot)
    snapshots += await env.idle(12)

    assert [env.accept(tx) for tx in transactions] == [True] * count
    observed = [
        int(snapshot["ex0_observe.ctrl.robIdx_value"])
        for snapshot in snapshots
        if snapshot.get("ex0_observe.valid")
    ]
    assert observed == values, (
        f"stall changed order/duplicated: expected={values} observed={observed}"
    )

    env.finish(require_complete=True)
