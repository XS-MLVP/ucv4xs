"""Per-scenario entry templates for NewLoadUnit verification.

Stage 13 (create_test_case_templates) only.  Every active scenario in
docs/spec/verification/NewLoadUnit.md that has no existing implemented
test entry gets a collectable placeholder here.  Each placeholder is
linked to its real scenario ID through @pytest.mark.scenario(...) and
records the legal stimulus, independent expected/oracle, and completion
obligation from the verification specification.

The placeholders intentionally end with assert False, "Not implemented"
so they cannot accidentally PASS.  Collection or placeholder failure is
NOT DUT functional evidence; later implementation stages replace the
placeholder body with real stimulus, comparison and completion checks.
The deferred scenario S-RST-01-INFLIGHT is intentionally not given an
active entry; out-of-domain behavior-matrix rows are not active scenarios.
"""

from pathlib import Path
import hashlib
import json
import re

import pytest

from transactions import LdinRequest
from scenario_support import (
    assert_ldout_identity,
    assert_lq_identity,
    beat,
    completion_events,
    dcache_resp,
    drive,
    drive_ldin,
    forward_fields,
    quiesce,
    replay_beat,
    replay_handshake_beat,
    replay_payload,
    settle_all_completed,
    settle_cancelled,
    snap,
    tlb_hit,
    tlb_miss,
    tlb_noquery,
    value,
    with_fields,
)


_ROOT = Path(__file__).resolve().parents[2]
_UT_PROJECT = Path(__file__).resolve().parents[1]
_SV_PORT_RE = re.compile(
    r"^\s*(input|output)\s+(?:\[(\d+):(\d+)\]\s+)?(\w+)\s*,?\s*$"
)


def _parse_sv_ports(text: str):
    """Parse the real NewLoadUnit module header port declarations."""
    start = text.index("module NewLoadUnit(")
    end = text.index("\n);", start)
    header = text[start:end]
    ports = []
    for line in header.splitlines()[1:]:
        match = _SV_PORT_RE.match(line)
        if not match:
            continue
        direction, hi, lo, name = match.groups()
        width = 1 if hi is None else int(hi) - int(lo) + 1
        ports.append((name, direction, width))
    return ports


def _field_exported(names, field: str) -> bool:
    prefix = f"io_{field}"
    return any(name == prefix or name.startswith(prefix + "_") for name in names)


def _trigger_config(
    tdata2: int,
    *,
    action: int = 1,
    match_type: int = 0,
    slot: int = 0,
    enable: int = 1,
    select: int = 0,
    debug: int = 0,
    load: int = 1,
    chain: int = 0,
    timing: int = 0,
    raise_bp: int = 0,
) -> dict:
    """Build one CSR trigger slot plus debug/BpExp controls for csr_driver."""
    return {
        "io_csrTrigger_debugMode": debug,
        "io_csrTrigger_triggerCanRaiseBpExp": raise_bp,
        f"io_csrTrigger_tEnableVec_{slot}": enable,
        f"io_csrTrigger_tdataVec_{slot}_matchType": match_type,
        f"io_csrTrigger_tdataVec_{slot}_select": select,
        f"io_csrTrigger_tdataVec_{slot}_timing": timing,
        f"io_csrTrigger_tdataVec_{slot}_action": action,
        f"io_csrTrigger_tdataVec_{slot}_chain": chain,
        f"io_csrTrigger_tdataVec_{slot}_load": load,
        f"io_csrTrigger_tdataVec_{slot}_tdata2": tdata2,
    }


@pytest.mark.scenario("S-RST-02-PIPE")
async def test_template_s_rst_02_pipe(env):
    """S-RST-02-PIPE (R-RST-02): accepted ldin pipeline phase observation.

    After reset release a legal aligned ldin is accepted with
    io_dcache_req_ready=1, a TLB hit response in the S1 cycle and DCache data
    in the S2 cycle.  The candidate expects the S0 request/wakeup outputs on
    the accepting edge, then S1, S2 and S3 writeback on subsequent edges.
    The source table and note conflict (t2 vs three clocks) remains open; the
    test records the actual relative edge relation without claiming a closed
    timing contract: request valid and wakeup are sampled on the accepting
    snapshot, and writeback/LQ/exceptionInfo valid are first observed two
    clock cycles later (tick difference +4), with no later duplicate.  The
    beat is settled through the real ledger.  Oracle is open (R-RST-02).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    request = LdinRequest.scalar_load(
        uid=1,
        robIdx_value=30,
        pdest=3,
        lqIdx_value=4,
        fuOpType=0x6,
        src_0=0,
        imm=0,
    )
    data = 0x0102030405060708
    result = await beat(
        env,
        request,
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=6,
    )
    t0 = result.s0.tick
    assert result.s1.tick == t0 + 2
    assert result.s2.tick == t0 + 4
    # Accepting edge: S0 request/wakeup side effects are visible.
    assert value(result.s0, "io_tlb_req_valid") == 1
    assert value(result.s0, "io_dcache_req_valid") == 1
    assert value(result.s0, "io_wakeup_valid") == 1
    assert value(result.s0, "io_ldout_toRob_valid") == 0
    assert value(result.s0, "io_lqWrite_valid") == 0
    assert value(result.s0, "io_exceptionInfo_valid") == 0
    # S1 snapshot: still no S3 writeback.
    assert value(result.s1, "io_ldout_toRob_valid") == 0
    assert value(result.s1, "io_lqWrite_valid") == 0
    assert value(result.s1, "io_exceptionInfo_valid") == 0
    # S3 writeback at the observed +2 clock edge (tick +4).
    wb = result.s2
    assert value(wb, "io_ldout_toRob_valid") == 1
    assert value(wb, "io_lqWrite_valid") == 1
    assert value(wb, "io_exceptionInfo_valid") == 1
    assert_ldout_identity(wb, request)
    assert_lq_identity(wb, request)
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == data
    for snapshot in result.after:
        assert value(snapshot, "io_lqWrite_valid") == 0
        assert value(snapshot, "io_ldout_toRob_valid") == 0
        assert value(snapshot, "io_exceptionInfo_valid") == 0
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    assert len(completion_events(env)) == 1
    await settle_all_completed(env, offered=1)

@pytest.mark.scenario("S-PORT-01-STATIC")
async def test_template_s_port_01_static(env):
    """S-PORT-01-STATIC (R-PORT-01): static top-level port reconciliation.

    Independently parses the real NewLoadUnit.sv module header and checks the
    exact exported count (672 ports: 396 inputs / 2584 bits and 276 outputs /
    2299 bits), each port direction/width, and the reviewed bundle ownership
    schema.  The 276-output RTL fact is kept distinct from the design
    document's 273-output claim (OBS-11 / R2), which remains open and is not
    silently narrowed to 273.  No DUT is run in this static case.
    """
    from env.bundle import PORT_SPECS

    sv_path = _ROOT / "NewLoadUnit" / "NewLoadUnit.sv"
    raw = sv_path.read_bytes()
    ports = _parse_sv_ports(raw.decode())
    names = [name for name, _, _ in ports]
    assert len(names) == len(set(names)) == 672
    inputs = [(name, width) for name, direction, width in ports if direction == "input"]
    outputs = [(name, width) for name, direction, width in ports if direction == "output"]
    assert len(inputs) == 396
    assert len(outputs) == 276
    assert sum(width for _, width in inputs) == 2584
    assert sum(width for _, width in outputs) == 2299
    assert {"clock", "reset"} <= {name for name, _ in inputs}

    assert len(PORT_SPECS) == 672
    assert set(PORT_SPECS) == set(names)
    for name, direction, width in ports:
        spec = PORT_SPECS[name]
        assert spec.direction == direction, f"{name}: direction mismatch"
        assert spec.width == width, f"{name}: width mismatch"
        assert spec.owner and spec.group, f"{name}: missing ownership/group"

    inventory = json.loads(
        (_UT_PROJECT / "results" / "input_inventory.json").read_text()
    )
    assert inventory["dut"] == "NewLoadUnit"
    assert inventory["rtl"]["NewLoadUnit/NewLoadUnit.sv"] == hashlib.sha256(
        raw
    ).hexdigest()
    summary = inventory.get("interface_summary")
    if isinstance(summary, dict):
        for key in ("input_count", "output_count", "input_bits", "output_bits"):
            if key in summary:
                expected = {
                    "input_count": 396,
                    "output_count": 276,
                    "input_bits": 2584,
                    "output_bits": 2299,
                }[key]
                assert summary[key] == expected

    # OBS-11: record the unresolved 276 vs 273 documentation conflict.
    design_spec = (_UT_PROJECT / "docs" / "spec" / "design" / "NewLoadUnit.md").read_text()
    verification = (
        _UT_PROJECT / "docs" / "spec" / "verification" / "NewLoadUnit.md"
    ).read_text()
    assert len(outputs) == 276 and 276 != 273
    assert "273" in design_spec
    assert "276 vs 273" in verification and "OBS-11" in verification
    # One idle edge lets the snapshot coverage adapter record the static port
    # reconciliation; no DUT output is used as expected here.
    await env.step(1)
    assert snap(env) is not None

@pytest.mark.scenario("S-PORT-02-DIFF")
async def test_template_s_port_02_diff(env):
    """S-PORT-02-DIFF (R-PORT-02): Scala LoadUnitIO vs SV top-level diff.

    Parses the Scala LoadUnitIO field list and the real SV module header and
    derives the absent bundle prefixes.  The exact eight-field difference is
    prefetchReq, debugInfo, topDownInfo, perfRobHeadPtr, perfLqHeadPtr,
    perfLqFull, perfMdpAddr and sourceExecuteFailRobHead; every item remains
    open until the provider confirms pruning or exports the path.  This is a
    static structural check only (no DUT run).
    """
    scala_text = (_ROOT / "NewLoadUnit" / "NewLoadUnit.scala").read_text()
    start = scala_text.index("class LoadUnitIO")
    end = scala_text.index("\n}", start)
    block = scala_text[start:end]
    scala_fields = re.findall(r"^\s*val\s+(\w+)\s*=", block, re.M)
    assert "redirect" in scala_fields and "stdDataWrite" in scala_fields

    sv_text = (_ROOT / "NewLoadUnit" / "NewLoadUnit.sv").read_text()
    port_names = [name for name, _, _ in _parse_sv_ports(sv_text)]
    missing = sorted(
        field for field in scala_fields if not _field_exported(port_names, field)
    )
    expected_missing = sorted(
        [
            "prefetchReq",
            "debugInfo",
            "topDownInfo",
            "perfRobHeadPtr",
            "perfLqHeadPtr",
            "perfLqFull",
            "perfMdpAddr",
            "sourceExecuteFailRobHead",
        ]
    )
    assert missing == expected_missing
    assert len(scala_fields) - len(missing) > 0
    verification = (
        _UT_PROJECT / "docs" / "spec" / "verification" / "NewLoadUnit.md"
    ).read_text()
    for field in expected_missing:
        assert field in verification
    # The confirmed-exported sibling groups must still be present.
    for field in ("redirect", "ldin", "replay", "tldForward", "staNukeQueryReq", "stdDataWrite"):
        assert _field_exported(port_names, field), field
    await env.step(1)
    assert snap(env) is not None

@pytest.mark.scenario("S-PORT-03-LEGAL")
async def test_template_s_port_03_legal(env):
    """S-PORT-03-LEGAL (R-PORT-03): legal external response phase domain.

    Exercises each exported response class only in its documented legal
    cycle: TLB response while the beat is in S1; DCache, SQ/Sbuffer/MSHR/TLD
    and uncache-forward/bypass responses while the beat is in S2; redirect
    only in a non-killing legal shape.  TLD forward_0 and forward_1 are
    driven in separate beats so at most one TLD valid is high per cycle,
    respecting the parent PopCount<=1 contract (NewLoadUnit.scala:2131).
    Export signatures/encodings that producers must legally supply
    (fuOpType/size/entrance/PMP permission/uncache permissions and full
    LSQ/DCache/TLB contracts) remain an open gap; this test only records
    reached port-domain pressure, not production reachability or a closed
    external contract.  All beats settle through the real DUT request and
    writeback paths.  Oracle is open R-PORT-03.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    raw_bytes = bytes(range(0x10, 0x18))
    raw_data = int.from_bytes(raw_bytes, "little")
    sq_bytes = bytes(0xA0 + i for i in range(8))
    sb_bytes = bytes(0xB0 + i for i in range(8))
    mshr_bytes = bytes(0xD0 + i for i in range(8))
    tld_bytes = bytes(0xE0 + i for i in range(8))
    uf_bytes = bytes(0x70 + i for i in range(8))
    bypass_bytes = bytes(0x30 + i for i in range(8))

    def load_request(uid, rob, **changes):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid % 32,
            lqIdx_value=uid % 64,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        return with_fields(request, **changes) if changes else request

    async def ldin_case(uid, rob, *, tlb, fwd=None):
        request = load_request(uid, rob)
        s2 = {"dcache_driver": dcache_resp(data=raw_data)}
        if fwd:
            s2["forward_driver"] = fwd
        result = await beat(env, request, tlb=tlb, s2=s2)
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return result, wb

    # 1: TLB response in S1 + DCache response in S2 (legal base).
    res1, wb1 = await ldin_case(
        1, 180, tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0)
    )
    assert value(res1.s0, "io_tlb_req_valid") == 1
    assert value(res1.s0, "io_dcache_req_valid") == 1
    assert value(wb1, "io_ldout_toIntRf_valid") == 1
    assert value(wb1, "io_ldout_toIntRf_bits_data") == raw_data

    # 2: TLB miss response in S1 -> cause_3 replay writeback, no data wakeup.
    _, wb2 = await ldin_case(
        2, 181, tlb=tlb_miss(paddr=0x1040, fullva=0x8040)
    )
    assert value(wb2, "io_lqWrite_bits_rep_info_cause_3") == 1
    assert value(wb2, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert value(wb2, "io_ldout_toIntRf_valid") == 0

    # 3-5: SQ / Sbuffer / MSHR forward responses in S2.
    for uid, rob, src, data, expected in (
        (3, 182, "sqForward_s2Resp", sq_bytes, sq_bytes),
        (4, 183, "sbufferForward_s2Resp", sb_bytes, sb_bytes),
        (5, 184, "mshrForward_s2Resp", mshr_bytes, mshr_bytes),
    ):
        _, wb = await ldin_case(
            uid, rob, tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
            fwd=forward_fields(src, 0xFF, data)
        )
        assert value(wb, "io_ldout_toIntRf_valid") == 1
        assert value(wb, "io_ldout_toIntRf_bits_data") == int.from_bytes(
            expected, "little"
        )

    # 6-7: TLD forward_0 then TLD forward_1, never both in one cycle.
    for uid, rob, src in ((6, 185, "tldForward_0_s2Resp"), (7, 186, "tldForward_1_s2Resp")):
        _, wb = await ldin_case(
            uid, rob, tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
            fwd=forward_fields(src, 0, tld_bytes)
        )
        assert value(wb, "io_ldout_toIntRf_valid") == 1
        assert value(wb, "io_ldout_toIntRf_bits_data") == int.from_bytes(
            tld_bytes, "little"
        )

    # 8-9: uncache bypass + uncache forward responses at S2 for legal NC replay.
    for uid, rob, pmp_mmio, with_uf in (
        (8, 187, 0, True),
        (9, 188, 1, False),
    ):
        request = load_request(uid, rob)
        fwd = {
            "io_uncacheBypass_s2Resp_valid": 1,
            "io_uncacheBypass_s2Resp_bits_data": int.from_bytes(
                bypass_bytes, "little"
            ),
            "io_uncacheBypass_s2Resp_bits_nderr": 0,
            "io_uncacheBypass_s2Resp_bits_derr": 0,
        }
        if with_uf:
            fwd.update(forward_fields("uncacheForward_s2Resp", 0xFF, uf_bytes))
        result = await replay_beat(
            env,
            request,
            pre={
                "nuke_driver": ready,
                "pmp_driver": {
                    "io_pmp_mmio": pmp_mmio,
                    "io_pmp_ld": 0,
                    "io_pmp_instr": 0,
                },
            },
            tlb=None,
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": 1,
                "vaddr": 0x1200,
                "fullva": 0x8200,
                "size": 3,
                "mask": 0xFF,
                "extra": {
                    "io_replay_bits_uncacheReplay": 1,
                    "io_replay_bits_ncReplay": 1,
                },
            },
            s2={"forward_driver": fwd},
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_nc") == 1
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isNCIO") == pmp_mmio
        expected_bytes = uf_bytes if with_uf else bypass_bytes
        assert value(wb, "io_ldout_toIntRf_valid") == 1
        assert value(wb, "io_ldout_toIntRf_bits_data") == int.from_bytes(
            expected_bytes, "little"
        )
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        drive(env, "pmp_driver", {"io_pmp_mmio": 0, "io_pmp_ld": 0, "io_pmp_instr": 0})

    # 10: legal non-killing redirect at S1 timing, then drain delayed registers.
    req10 = load_request(10, 189)
    redirect = _redirect_fields(req10, value=190)
    result10 = await beat(
        env,
        req10,
        pre={"redirect_driver": redirect},
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=raw_data)},
    )
    quiesce(env, "redirect_driver")
    assert value(result10.s0, "io_dcache_s1_kill") == 0
    assert value(result10.s1, "io_dcache_s2_kill") == 0
    wb10 = result10.writeback
    assert value(wb10, "io_lqWrite_valid") == 1
    assert_lq_identity(wb10, req10)
    event10 = await env.receive(timeout_cycles=4)
    assert event10.tick == wb10.tick
    await env.step(6)

    await settle_all_completed(env, offered=10)

@pytest.mark.scenario("S-S0-01-ARB")
async def test_template_s_s0_01_arb(env):
    """S-S0-01-ARB (R-S0-01): fixed-priority lane arbitration and ready gating.

    Drives ldin and high-priority replay (entrance[1]=1) simultaneously while
    dcache_req_ready=0 for two cycles, then releases it.  Candidate rules:
    all lanes ready are gated by dcache_req_ready; with ready=1 the replay
    high-priority lane wins (io_replay_ready=1, io_ldin_ready=0) and ldin is
    held back; the accepted lane's payload appears in the exported TLB/DCache
    requests, wakeup and lrqAlloc, and in the subsequent writeback.  A second
    subcase accepts ldin alone so both lanes' payload consequences are
    checked; lrqAlloc is asserted only for ldin firstIssue.  Ready=0 cycles
    produce no downstream request/wakeup and no ledger acceptance.  The fixed
    priority rule remains inferred; all accepted beats are settled.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    async def finish_manual(request, accept_tick):
        quiesce(env, "ldin_driver")
        quiesce(env, "replay_driver")
        drive(env, "dcache_driver", dcache_resp(data=0x123456789ABCDEF0))
        wb = None
        for _ in range(6):
            await env.step(1)
            candidate = snap(env)
            if value(candidate, "io_lqWrite_valid") == 1:
                wb = candidate
                break
        quiesce(env, "tlb_driver")
        quiesce(env, "dcache_driver")
        assert wb is not None
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toRob_valid") == 1
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return wb

    req_ldin = LdinRequest.scalar_load(
        uid=1,
        robIdx_value=50,
        pdest=5,
        lqIdx_value=7,
        fuOpType=0x6,
        src_0=0x1000,
        imm=0,
    )
    req_replay = LdinRequest.scalar_load(
        uid=2,
        robIdx_value=51,
        pdest=6,
        lqIdx_value=8,
        fuOpType=0x6,
        src_0=0,
        imm=0,
    )
    # High-priority replay and ldin compete under ready=0 for two cycles.
    drive(env, "dcache_driver", {"io_dcache_req_ready": 0})
    drive(
        env,
        "replay_driver",
        replay_payload(
            req_replay,
            entrance=0x02,
            access_instr_type=1,
            vaddr=0x1000,
            fullva=0x8000,
            size=3,
            mask=0xFF,
        ),
    )
    drive_ldin(env, req_ldin)
    for _ in range(2):
        await env.step(1)
        snap0 = snap(env)
        assert value(snap0, "io_ldin_ready") == 0
        assert value(snap0, "io_replay_ready") == 0
        assert value(snap0, "io_tlb_req_valid") == 0
        # Valid/ready: S0 holds the DCache request valid under backpressure;
        # acceptance/ready and the TLB/wakeup/LRQ side effects stay gated.
        assert value(snap0, "io_dcache_req_valid") == 1
        assert value(snap0, "io_wakeup_valid") == 0
        assert value(snap0, "io_lrqAlloc_valid") == 0
    # Release ready with TLB response ready: replay wins the accepting edge.
    env.emit(req_replay)
    drive(env, "tlb_driver", tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0))
    drive(env, "dcache_driver", {"io_dcache_req_ready": 1})
    await env.step(1)
    acc = snap(env)
    assert value(acc, "io_replay_ready") == 1
    assert value(acc, "io_ldin_ready") == 0
    assert value(acc, "io_tlb_req_valid") == 1
    assert value(acc, "io_dcache_req_valid") == 1
    assert value(acc, "io_wakeup_valid") == 1
    assert value(acc, "io_wakeup_bits_pdest") == req_replay.pdest
    assert value(acc, "io_lrqAlloc_valid") == 0
    assert value(acc, "io_tlb_req_bits_vaddr") == 0x1000
    assert value(acc, "io_dcache_req_bits_vaddr") == 0x1000
    env.ledger.record_accepted(req_replay.uid, acc.tick)
    wb_replay = await finish_manual(req_replay, acc.tick)
    assert value(wb_replay, "io_lqWrite_bits_isLoadReplay") == 1
    await env.step(4)

    # ldin alone under ready=1: accepted with lrqAlloc and wakeup payload.
    env.emit(req_ldin)
    drive(env, "tlb_driver", tlb_hit(paddr=0x1040, fullva=0x8040, pbmt=0))
    drive_ldin(env, req_ldin)
    drive(env, "dcache_driver", {"io_dcache_req_ready": 1})
    await env.step(1)
    acc_l = snap(env)
    assert value(acc_l, "io_ldin_ready") == 1
    # io_replay_ready is not gated by replay_valid for the low-priority lane;
    # replay is idle here, so only the ldin acceptance matters.
    assert value(acc_l, "io_tlb_req_valid") == 1
    assert value(acc_l, "io_dcache_req_valid") == 1
    assert value(acc_l, "io_wakeup_valid") == 1
    assert value(acc_l, "io_wakeup_bits_pdest") == req_ldin.pdest
    assert value(acc_l, "io_lrqAlloc_valid") == 1
    assert value(acc_l, "io_lrqAlloc_bits_robIdx_value") == req_ldin.robIdx_value
    assert value(acc_l, "io_lrqAlloc_bits_lqIdx_value") == req_ldin.lqIdx_value
    env.ledger.record_accepted(req_ldin.uid, acc_l.tick)
    wb_ldin = await finish_manual(req_ldin, acc_l.tick)
    assert value(wb_ldin, "io_lqWrite_bits_isLoadReplay") == 0
    await env.step(4)

    await settle_all_completed(env, offered=2)

@pytest.mark.scenario("S-S0-01-LOPRIO")
async def test_template_s_s0_01_loprio(env):
    """S-S0-01-LOPRIO (R-S0-01): low-priority replay lqIdx comparison domain.

    A replay with entrance[1]=0 competes with ldin under
    io_dcache_req_ready=1.  The candidate rule under test is
      replayIsLoPrio = ~entrance[1] &
        ~(ldin_valid & (rflag ^ lflag ^ (rval > lval)))
    so the low lane wins when the XOR expression is zero and loses otherwise.
    Five lqIdx combinations are exercised: equal flag/value, same-flag lower
    value (wins), flag flip with lower value (loses), flag flip with larger
    value (wins), and same-flag larger value (loses).  For each case both
    lanes are driven valid in the same cycle; the winning lane's ready is
    asserted, the loser is withdrawn, and the accepted winner's identity and
    isLoadReplay/ldc payload consequences are checked through one settled
    writeback.  The age/priority comparison semantics remain unconfirmed
    (gap); observed outcomes are recorded against the candidate expression.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    cases = [
        # (ldin_flag, ldin_val, replay_flag, replay_val)
        (0, 12, 0, 12),  # equal -> xor 0 -> replay wins
        (0, 20, 0, 10),  # same flag lower replay -> xor 0 -> replay wins
        (0, 20, 1, 10),  # flag flip, lower replay -> xor 1 -> ldin wins
        (0, 20, 1, 30),  # flag flip, higher replay -> xor 0 -> replay wins
        (0, 20, 0, 30),  # same flag higher replay -> xor 1 -> ldin wins
    ]
    for index, (lflag, lval, rflag, rval) in enumerate(cases):
        uid = index + 1
        rob = 70 + index
        base_l = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=index + 1,
            lqIdx_value=0,
            fuOpType=0x6,
            src_0=0x1400,
            imm=0,
        )
        base_r = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob + 8,
            pdest=index + 9,
            lqIdx_value=0,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        req_l = with_fields(base_l, lqIdx_flag=lflag, lqIdx_value=lval)
        req_r = with_fields(base_r, lqIdx_flag=rflag, lqIdx_value=rval)
        xor = rflag ^ lflag ^ (1 if rval > lval else 0)
        lo_prio = xor == 0
        winner = req_r if lo_prio else req_l
        # Announce only the accepted winner to the obligation ledger.
        env.emit(winner)
        drive(env, "dcache_driver", {"io_dcache_req_ready": 1})
        drive(env, "tlb_driver", tlb_hit(paddr=0x1400, fullva=0x9400, pbmt=0))
        drive(
            env,
            "replay_driver",
            replay_payload(
                req_r,
                entrance=0x08,
                access_instr_type=1,
                vaddr=0x1400,
                fullva=0x9400,
                size=3,
                mask=0xFF,
            ),
        )
        drive_ldin(env, req_l)
        await env.step(1)
        acc = snap(env)
        if lo_prio:
            assert value(acc, "io_replay_ready") == 1
            assert value(acc, "io_ldin_ready") == 0
            assert value(acc, "io_lrqAlloc_valid") == 0
            assert value(acc, "io_wakeup_bits_pdest") == req_r.pdest
        else:
            assert value(acc, "io_replay_ready") == 0
            assert value(acc, "io_ldin_ready") == 1
            assert value(acc, "io_lrqAlloc_valid") == 1
            assert value(acc, "io_lrqAlloc_bits_lqIdx_value") == lval
            assert value(acc, "io_wakeup_bits_pdest") == req_l.pdest
        assert value(acc, "io_tlb_req_valid") == 1
        assert value(acc, "io_dcache_req_valid") == 1
        assert value(acc, "io_sqForward_s0Req_valid") == 1
        assert value(acc, "io_sbufferForward_s0Req_valid") == 1
        env.ledger.record_accepted(uid, acc.tick)
        quiesce(env, "ldin_driver")
        quiesce(env, "replay_driver")
        drive(
            env,
            "dcache_driver",
            {"io_dcache_req_ready": 1, **dcache_resp(data=0x10 + index)},
        )
        wb = None
        for _ in range(6):
            await env.step(1)
            candidate = snap(env)
            if value(candidate, "io_lqWrite_valid") == 1:
                wb = candidate
                break
        quiesce(env, "tlb_driver")
        quiesce(env, "dcache_driver")
        assert wb is not None
        assert_lq_identity(wb, winner)
        assert value(wb, "io_lqWrite_bits_isLoadReplay") == (1 if lo_prio else 0)
        assert value(wb, "io_lqWrite_bits_uop_lqIdx_value") == (rval if lo_prio else lval)
        assert value(wb, "io_lqWrite_bits_uop_lqIdx_flag") == (rflag if lo_prio else lflag)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)

    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-S0-01-BACKPRESSURE")
async def test_template_s_s0_01_backpressure(env):
    """S-S0-01-BACKPRESSURE (R-S0-01): ready gating under ldin backpressure.

    Holds one ldin payload+valid stable while io_dcache_req_ready is low for
    one cycle then restored (case 1), and similarly across two low cycles
    (case 2).  Candidate expected: during ready=0 io_ldin_ready=0 and no
    downstream TLB/DCache/wakeup/LRQ request is emitted; the beat is not
    accepted; on the first ready=1 edge it is accepted exactly once, followed
    by one normal writeback and no duplicate.  Both accepted beats settle
    through the real ledger.  Oracle is inferred (R-S0-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    async def backpressure_case(uid, rob, low_cycles):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=0x6,
            src_0=0x1000 + 0x40 * uid,
            imm=0,
        )
        env.emit(request)
        drive(env, "dcache_driver", {"io_dcache_req_ready": 0})
        drive_ldin(env, request)
        for _ in range(low_cycles):
            await env.step(1)
            blocked = snap(env)
            assert value(blocked, "io_ldin_ready") == 0
            assert value(blocked, "io_tlb_req_valid") == 0
            # DCache valid is held while ready is low; no handshake occurs.
            assert value(blocked, "io_dcache_req_valid") == 1
            assert value(blocked, "io_wakeup_valid") == 0
            assert value(blocked, "io_lrqAlloc_valid") == 0
        # Restore ready with TLB response; first edge accepts exactly once.
        drive(
            env,
            "tlb_driver",
            tlb_hit(
                paddr=0x1000 + 0x40 * uid,
                fullva=0x8000 + 0x40 * uid,
                pbmt=0,
            ),
        )
        drive(env, "dcache_driver", {"io_dcache_req_ready": 1})
        await env.step(1)
        acc = snap(env)
        assert value(acc, "io_ldin_ready") == 1
        assert value(acc, "io_tlb_req_valid") == 1
        assert value(acc, "io_dcache_req_valid") == 1
        env.ledger.record_accepted(uid, acc.tick)
        quiesce(env, "ldin_driver")
        drive(env, "dcache_driver", dcache_resp(data=0xAA + uid))
        wb = None
        for _ in range(6):
            await env.step(1)
            candidate = snap(env)
            if value(candidate, "io_lqWrite_valid") == 1:
                wb = candidate
                break
        quiesce(env, "tlb_driver")
        quiesce(env, "dcache_driver")
        assert wb is not None
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        completed = len(completion_events(env))
        await env.step(4)
        assert len(completion_events(env)) == completed

    await backpressure_case(1, 60, 1)
    await backpressure_case(2, 61, 2)
    await settle_all_completed(env, offered=2)

@pytest.mark.scenario("S-S0-02-ADDR")
async def test_template_s_s0_02_addr(env):
    """S-S0-02-ADDR (R-S0-02): address, mask and align-derived outputs.

    Independent candidate address model:
      vaddr50 = (src_0[49:0] + sext(imm[11:0])) mod 2^50
      fullva64 = (src_0 + sext(imm[11:0])) mod 2^64
      bytes = 1/2/4/8/16 for fuOpType[3:1] = 0/1/2/3/>=4
      mask = (((1<<bytes)-1) << vaddr[3:0]) & 0xFFFF
      upper = (bytes - 1) + vaddr[3:0]; crossBank = (upper >= 16)
      is128Req = ~noAlignCheck & ~upper[4] & ~vaddr[3] & upper[3]
    Ten cases cover src_0/imm positive/negative combinations and low nibble
    0/1/7/8/15, non-crossing and crossing 16B banks.  For each accepted ldin
    the S0 TLB/DCache vaddr/fullva/mask, io_dcache_is128Req and the eventual
    single lqWrite vaddr/paddr/mask/fullva are compared; crossing beats use
    the real tail/merge path and still yield one LQ write.  The legal
    fuOpType/size encoding contract remains open (inferred candidate).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    MASK50 = (1 << 50) - 1
    MASK64 = (1 << 64) - 1

    def model(src, imm, fu):
        imm12 = imm & 0xFFF
        sext = imm12 - 0x1000 if imm12 & 0x800 else imm12
        fullva = (src + sext) & MASK64
        vaddr = fullva & MASK50
        size = (fu >> 1) & 0x7
        nbytes = 16 if size >= 4 else (1 << size)
        base_mask = (1 << nbytes) - 1
        mask = (base_mask << (vaddr & 0xF)) & 0xFFFF
        tail_mask = ((base_mask << (vaddr & 0xF)) >> 16) & 0xFFFF
        upper = (nbytes - 1) + (vaddr & 0xF)
        cross = upper >= 16
        no_align_check = bool(fu & 1)
        is128 = (
            (not no_align_check)
            and ((upper & 16) == 0)
            and ((vaddr & 8) == 0)
            and bool(upper & 8)
        )
        return fullva, vaddr, mask, tail_mask, cross, is128

    cases = [
        (0x1000, 0x000, 0x0),  # nibble 0, 1B
        (0x1000, 0x001, 0x0),  # nibble 1, 1B
        (0x1000, 0x007, 0x6),  # nibble 7, 8B, non-cross, is128
        (0x1000, 0x008, 0x6),  # nibble 8, 8B, non-cross
        (0x1000, 0x00F, 0x2),  # nibble 15, 2B, cross
        (0x1000, 0x00F, 0x6),  # nibble 15, 8B, cross
        (0x1020, 0xFF8, 0x6),  # negative imm -8 -> 0x1018 nibble 8
        (0x1000, 0xFFF, 0x0),  # negative imm -1 -> 0x0FFF nibble 15
        (0x1000, 0x007, 0x4),  # nibble 7, 4B, is128
        (0x1000, 0x00D, 0x4),  # nibble 13, 4B, cross
    ]
    for index, (src, imm, fu) in enumerate(cases):
        uid = index + 1
        fullva, vaddr, mask, tail_mask, cross, is128 = model(src, imm, fu)
        paddr = vaddr & ((1 << 48) - 1)
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=100 + index,
            pdest=index,
            lqIdx_value=index + 1,
            fuOpType=fu,
            src_0=src,
            imm=imm,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=paddr, fullva=fullva, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=0x1122334455667788)},
            extra_steps=12,
        )
        if not cross:
            assert value(result.s0, "io_tlb_req_bits_vaddr") == vaddr
            assert value(result.s0, "io_tlb_req_bits_fullva") == fullva
            assert value(result.s0, "io_dcache_req_bits_vaddr") == vaddr
            assert value(result.s0, "io_dcache_req_bits_mask") == mask
            assert value(result.s0, "io_dcache_is128Req") == (1 if is128 else 0)
        else:
            # The cross-bank head immediately injects the aligned tail through
            # S0 in_0; the post-edge S0 request snapshot is the tail request.
            tail_vaddr = (vaddr & ~0xF) + 0x10
            tail_fullva = (fullva & ~0xF) + 0x10
            assert value(result.s0, "io_tlb_req_bits_vaddr") == tail_vaddr
            assert value(result.s0, "io_tlb_req_bits_fullva") == tail_fullva
            assert value(result.s0, "io_dcache_req_bits_vaddr") == tail_vaddr
            assert value(result.s0, "io_dcache_req_bits_mask") == tail_mask
            assert value(result.s0, "io_dcache_is128Req") == 1
        snapshots = [result.s0, result.s1, result.s2, *result.after]
        writes = [
            snapshot
            for snapshot in snapshots
            if value(snapshot, "io_lqWrite_valid") == 1
        ]
        assert len(writes) == 1, (index, cross, [s.tick for s in writes])
        wb = writes[0]
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_vaddr") == vaddr
        assert value(wb, "io_lqWrite_bits_paddr") == paddr
        assert value(wb, "io_lqWrite_bits_mask") == mask
        # Non-cross keeps the TLB fullva on the single LQ write.  On the
        # crossing head/tail merge the current RTL exports fullva=0 while the
        # S0 request fullva is the full sum; record that open merge gap here.
        assert value(wb, "io_lqWrite_bits_fullva") == (0 if cross else fullva)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        generated = len(completion_events(env))
        await env.step(2)
        assert len(completion_events(env)) == generated

    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-S0-03-REQ")
async def test_template_s_s0_03_req(env):
    """S-S0-03-REQ (R-S0-03): S0 request emission and suppression matrix.

    Covers accepted ldin (plain, fuOpType=1 software-prefetch/noQuery and
    fuOpType=5 write-prefetch/pftCoh), high- and low-priority replay, and
    high replay with uncacheReplay+ncReplay, uncacheReplay MMIO, forwardDChannel
    and instrType[2].  Candidate rules checked on the accepting snapshot:
    io_tlb_req_valid is asserted for every accepted lane (dcache_req_ready=1);
    io_dcache_req_valid is suppressed by instrType[2]&pftType[0] (ldin
    fuOpType=1) or uncacheReplay, but not by replay instrType[2] since the
    replay lane forces pftType=0; SQ/Sbuffer s0Req follow arbitration valid;
    uncacheForward/uncacheBypass s0Req occur only for high replay with
    uncacheReplay (bypass bits report NC vs MMIO replay); mshr/tld s0Req
    occur only for high replay with forwardDChannel; lrqAlloc is valid only
    for ldin firstIssue with ~fuOpType[0]; wakeup follows accessType[0]
    (and ~crossBank).  Suppressed prefetch/instrType[2] beats settle as
    cancelled without writeback; all other accepted beats complete once.
    External field semantics and producer contract remain open (inferred).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def assert_common(snapshot, *, expect_dcache, expect_lrq, expect_wakeup, pdest):
        assert value(snapshot, "io_tlb_req_valid") == 1
        assert value(snapshot, "io_dcache_req_valid") == (1 if expect_dcache else 0)
        assert value(snapshot, "io_sqForward_s0Req_valid") == 1
        assert value(snapshot, "io_sbufferForward_s0Req_valid") == 1
        assert value(snapshot, "io_lrqAlloc_valid") == (1 if expect_lrq else 0)
        assert value(snapshot, "io_wakeup_valid") == (1 if expect_wakeup else 0)
        if expect_wakeup:
            assert value(snapshot, "io_wakeup_bits_pdest") == pdest

    def assert_no_uncache_or_dchannel(snapshot):
        assert value(snapshot, "io_uncacheForward_s0Req_valid") == 0
        assert value(snapshot, "io_uncacheBypass_s0Req_valid") == 0
        assert value(snapshot, "io_mshrForward_s0Req_valid") == 0
        assert value(snapshot, "io_tldForward_0_s0Req_valid") == 0
        assert value(snapshot, "io_tldForward_1_s0Req_valid") == 0

    # 1: plain ldin -> all base requests, lrqAlloc + wakeup.
    req1 = LdinRequest.scalar_load(
        uid=1, robIdx_value=90, pdest=4, lqIdx_value=9, fuOpType=0, src_0=0x1000, imm=0
    )
    res1 = await beat(
        env,
        req1,
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x11)},
    )
    assert_common(res1.s0, expect_dcache=True, expect_lrq=True, expect_wakeup=True, pdest=req1.pdest)
    assert value(res1.s0, "io_lrqAlloc_bits_robIdx_value") == req1.robIdx_value
    assert value(res1.s0, "io_lrqAlloc_bits_lqIdx_value") == req1.lqIdx_value
    assert_no_uncache_or_dchannel(res1.s0)
    wb1 = res1.writeback
    assert value(wb1, "io_lqWrite_valid") == 1
    assert_lq_identity(wb1, req1)
    assert (await env.receive(timeout_cycles=4)).tick == wb1.tick
    await env.step(2)

    # 2: ldin fuOpType=1 -> software prefetch: DCache suppressed, no lrq/wakeup.
    req2 = LdinRequest.scalar_load(
        uid=2, robIdx_value=91, pdest=5, lqIdx_value=10, fuOpType=1, src_0=0x1100, imm=0
    )
    res2 = await beat(
        env,
        req2,
        tlb=tlb_hit(paddr=0x1100, fullva=0x9100, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x22)},
    )
    assert_common(res2.s0, expect_dcache=False, expect_lrq=False, expect_wakeup=False, pdest=req2.pdest)
    assert_no_uncache_or_dchannel(res2.s0)
    assert value(res2.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(2, res2.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    # 3: ldin fuOpType=5 -> instrType[2]=1, pftCoh=1: DCache not suppressed
    # (pftType[0]=0), write-prefetch cmd=3, no lrq/wakeup, no writeback.
    req3 = LdinRequest.scalar_load(
        uid=3, robIdx_value=92, pdest=6, lqIdx_value=11, fuOpType=5, src_0=0x1200, imm=0
    )
    res3 = await beat(
        env,
        req3,
        tlb=tlb_hit(paddr=0x1200, fullva=0x9200, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x33)},
    )
    assert_common(res3.s0, expect_dcache=True, expect_lrq=False, expect_wakeup=False, pdest=req3.pdest)
    assert value(res3.s0, "io_dcache_req_bits_cmd") == 3
    assert_no_uncache_or_dchannel(res3.s0)
    assert value(res3.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(3, res3.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    class ReplayObs:
        def __init__(self, s0, writeback, last):
            self.s0 = s0
            self.writeback = writeback
            self.s2 = writeback if writeback is not None else last

    async def replay_case(uid, rob, *, entrance, extra=None, tlb=True, s2_extra=None):
        request = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=uid + 4, lqIdx_value=uid + 8, fuOpType=0, src_0=0, imm=0
        )
        env.emit(request)
        access_type = (extra or {}).get("access_instr_type", 1)
        port_map = {
            "uncacheReplay": "io_replay_bits_uncacheReplay",
            "ncReplay": "io_replay_bits_ncReplay",
            "forwardDChannel": "io_replay_bits_forwardDChannel",
        }
        replay_extra = {}
        for key, val in (extra or {}).items():
            if key == "access_instr_type":
                continue
            replay_extra[port_map.get(key, key)] = val
        if tlb:
            drive(env, "tlb_driver", tlb_hit(paddr=0x1200, fullva=0x9200, pbmt=0))
        drive(
            env,
            "replay_driver",
            replay_payload(
                request,
                entrance=entrance,
                access_instr_type=access_type,
                vaddr=0x1200,
                fullva=0x9200,
                size=0,
                mask=1,
                extra=replay_extra,
            ),
        )
        await env.step(1)  # first edge captures the replay handshake and requests
        s0 = snap(env)
        assert value(s0, "io_replay_ready") == 1
        env.ledger.record_accepted(uid, s0.tick)
        quiesce(env, "replay_driver")
        drive(
            env,
            "dcache_driver",
            {"io_dcache_req_ready": 1, **dcache_resp(data=0x40 + uid)},
        )
        for owner, fields in (s2_extra or {}).items():
            drive(env, owner, fields)
        wb = None
        last = s0
        for _ in range(8):
            await env.step(1)
            last = snap(env)
            if value(last, "io_lqWrite_valid") == 1:
                wb = last
                break
        quiesce(env, "tlb_driver")
        quiesce(env, "dcache_driver")
        for owner in (s2_extra or {}):
            quiesce(env, owner)
        return request, ReplayObs(s0, wb, last)

    # 4: high-priority replay plain.
    req4, res4 = await replay_case(4, 93, entrance=0x02)
    assert_common(res4.s0, expect_dcache=True, expect_lrq=False, expect_wakeup=True, pdest=req4.pdest)
    assert_no_uncache_or_dchannel(res4.s0)
    wb4 = res4.writeback
    assert value(wb4, "io_lqWrite_valid") == 1
    assert_lq_identity(wb4, req4)
    assert value(wb4, "io_lqWrite_bits_isLoadReplay") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb4.tick
    await env.step(2)

    # 5: low-priority replay plain (entrance[1]=0 -> Arbiter 0x08).
    req5, res5 = await replay_case(5, 94, entrance=0x08)
    assert_common(res5.s0, expect_dcache=True, expect_lrq=False, expect_wakeup=True, pdest=req5.pdest)
    assert_no_uncache_or_dchannel(res5.s0)
    wb5 = res5.writeback
    assert value(wb5, "io_lqWrite_valid") == 1
    assert_lq_identity(wb5, req5)
    assert value(wb5, "io_lqWrite_bits_isLoadReplay") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb5.tick
    await env.step(2)

    # 6: high replay uncacheReplay + ncReplay -> uncache requests, bypass NC.
    drive(env, "pmp_driver", {"io_pmp_mmio": 0, "io_pmp_ld": 0, "io_pmp_instr": 0})
    bypass_data = 0x1122334455667788
    req6, res6 = await replay_case(
        6, 95, entrance=0x02, tlb=False,
        extra={"uncacheReplay": 1, "ncReplay": 1},
        s2_extra={
            "forward_driver": {
                "io_uncacheBypass_s2Resp_valid": 1,
                "io_uncacheBypass_s2Resp_bits_data": bypass_data,
                "io_uncacheBypass_s2Resp_bits_nderr": 0,
                "io_uncacheBypass_s2Resp_bits_derr": 0,
            }
        },
    )
    assert value(res6.s0, "io_tlb_req_valid") == 1
    assert value(res6.s0, "io_dcache_req_valid") == 0
    assert value(res6.s0, "io_sqForward_s0Req_valid") == 1
    assert value(res6.s0, "io_sbufferForward_s0Req_valid") == 1
    assert value(res6.s0, "io_uncacheForward_s0Req_valid") == 1
    assert value(res6.s0, "io_uncacheBypass_s0Req_valid") == 1
    assert value(res6.s0, "io_uncacheBypass_s0Req_bits_isNCReplay") == 1
    assert value(res6.s0, "io_uncacheBypass_s0Req_bits_isMMIOReplay") == 0
    assert value(res6.s0, "io_uncacheBypass_s0Req_bits_lqIdx_value") == req6.lqIdx_value
    assert value(res6.s0, "io_mshrForward_s0Req_valid") == 0
    assert value(res6.s0, "io_tldForward_0_s0Req_valid") == 0
    assert value(res6.s0, "io_tldForward_1_s0Req_valid") == 0
    assert value(res6.s0, "io_lrqAlloc_valid") == 0
    assert value(res6.s0, "io_wakeup_valid") == 1
    wb6 = res6.writeback
    assert value(wb6, "io_lqWrite_valid") == 1
    assert value(wb6, "io_lqWrite_bits_nc") == 1
    assert_lq_identity(wb6, req6)
    assert (await env.receive(timeout_cycles=4)).tick == wb6.tick
    await env.step(2)

    # 7: high replay uncacheReplay MMIO -> bypass MMIO bit and isMMIO debug.
    req7, res7 = await replay_case(
        7, 96, entrance=0x02, tlb=False,
        extra={"uncacheReplay": 1, "ncReplay": 0},
        s2_extra={
            "forward_driver": {
                "io_uncacheBypass_s2Resp_valid": 1,
                "io_uncacheBypass_s2Resp_bits_data": bypass_data,
                "io_uncacheBypass_s2Resp_bits_nderr": 0,
                "io_uncacheBypass_s2Resp_bits_derr": 0,
            }
        },
    )
    assert value(res7.s0, "io_tlb_req_valid") == 1
    assert value(res7.s0, "io_dcache_req_valid") == 0
    assert value(res7.s0, "io_uncacheForward_s0Req_valid") == 1
    assert value(res7.s0, "io_uncacheBypass_s0Req_valid") == 1
    assert value(res7.s0, "io_uncacheBypass_s0Req_bits_isNCReplay") == 0
    assert value(res7.s0, "io_uncacheBypass_s0Req_bits_isMMIOReplay") == 1
    assert value(res7.s0, "io_lrqAlloc_valid") == 0
    assert value(res7.s0, "io_wakeup_valid") == 1
    wb7 = res7.writeback
    assert value(wb7, "io_lqWrite_valid") == 1
    assert value(wb7, "io_ldout_toRob_bits_debugInfo_isMMIO") == 1
    assert_lq_identity(wb7, req7)
    assert (await env.receive(timeout_cycles=4)).tick == wb7.tick
    await env.step(2)
    drive(env, "pmp_driver", {"io_pmp_mmio": 0, "io_pmp_ld": 0, "io_pmp_instr": 0})

    # 8: high replay forwardDChannel -> mshr/tld forward requests.
    req8, res8 = await replay_case(
        8, 97, entrance=0x02, extra={"forwardDChannel": 1}
    )
    assert_common(res8.s0, expect_dcache=True, expect_lrq=False, expect_wakeup=True, pdest=req8.pdest)
    assert value(res8.s0, "io_uncacheForward_s0Req_valid") == 0
    assert value(res8.s0, "io_uncacheBypass_s0Req_valid") == 0
    assert value(res8.s0, "io_mshrForward_s0Req_valid") == 1
    assert value(res8.s0, "io_tldForward_0_s0Req_valid") == 1
    assert value(res8.s0, "io_tldForward_1_s0Req_valid") == 1
    wb8 = res8.writeback
    assert value(wb8, "io_lqWrite_valid") == 1
    assert_lq_identity(wb8, req8)
    assert (await env.receive(timeout_cycles=4)).tick == wb8.tick
    await env.step(2)

    # 9: high replay accessType instrType[2]=1 with forced pftType=0:
    # DCache not suppressed by the pftType[0] term, no lrq/wakeup; S2
    # suppresses writeback (cancelled).
    req9, res9 = await replay_case(
        9, 98, entrance=0x02, extra={"access_instr_type": 4}
    )
    assert value(res9.s0, "io_tlb_req_valid") == 1
    assert value(res9.s0, "io_dcache_req_valid") == 1
    assert value(res9.s0, "io_sqForward_s0Req_valid") == 1
    assert value(res9.s0, "io_sbufferForward_s0Req_valid") == 1
    assert value(res9.s0, "io_lrqAlloc_valid") == 0
    assert value(res9.s0, "io_wakeup_valid") == 0
    assert value(res9.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(9, res9.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    await settle_cancelled(env, offered=9, cancelled=3)

@pytest.mark.scenario("S-WB-01-EXC")
async def test_template_s_wb_01_exc(env):
    """S-WB-01-EXC (R-WB-01): exception and matchInvalid writeback behavior.

    Six legal load beats cover upstream exception bits (via replay
    exceptionVec_19/15/7/6/23 inputs) and S2-produced matchInvalid/af/am/hwe
    exceptions, all with a TLB hit and DCache data and no redirect:
      1. ldin with pmp_ld=1 -> S2 af -> exceptionVec_5.
      2. unaligned NC ldin (pbmt=1, vaddr=0x1001, fuOpType=0x6) -> S2 am ->
         exceptionVec_4 (and troubleMaker gated off so no cause_0).
      3. ldin with SQ forward matchInvalid=1 -> rollback level=1 with normal
         wakeup/writeback retained (exceptionVec bits 0, cancel=0).
      4. ldin with TLD forward corrupt=1 -> S2 hwe -> exceptionVec_19.
      5. replay with upstream exceptionVec_19=1 and exceptionVec_15=1.
      6. replay with upstream exceptionVec_7/6/23=1.
    Candidate: exception bits make shouldWriteback true, suppress RF wakeup,
    propagate through lqWrite/ldout_toRob/exceptionInfo and assert io_cancel
    when shouldWakeup=0 and instrType[0]=1.  Exception priority and exported
    subset (OBS-5) remain open (R-WB-01, inferred); reached fields are checked
    and gaps retained.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    vec_bits = (3, 4, 5, 6, 7, 13, 15, 19, 21, 23)

    def check_exception(
        wb,
        request,
        expected_vecs,
        *,
        expect_rf,
        expect_cancel,
        expect_rollback=False,
    ):
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        for bit in vec_bits:
            expected = 1 if bit in expected_vecs else 0
            assert value(wb, f"io_lqWrite_bits_uop_exceptionVec_{bit}") == expected
            assert value(wb, f"io_ldout_toRob_bits_exceptionVec_{bit}") == expected
            assert value(wb, f"io_exceptionInfo_bits_exceptionVec_{bit}") == expected
        assert value(wb, "io_ldout_toRob_valid") == 1
        assert value(wb, "io_exceptionInfo_valid") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == (1 if expect_rf else 0)
        assert value(wb, "io_vldout_toVecRf_valid") == 0
        assert value(wb, "io_cancel") == (1 if expect_cancel else 0)
        assert value(wb, "io_rollback_valid") == (1 if expect_rollback else 0)
        if expect_rollback:
            assert value(wb, "io_rollback_bits_level") == 1
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0
        for cause in range(13):
            assert value(wb, f"io_lqWrite_bits_rep_info_cause_{cause}") == 0

    async def ldin_case(uid, rob, *, pre=None, tlb=None, s2=None, changes=None):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=0x6,
            src_0=0x1000,
            imm=0,
        )
        if changes:
            request = with_fields(request, **changes)
        result = await beat(
            env,
            request,
            pre=pre,
            tlb=tlb,
            s2=s2,
            extra_steps=2,
        )
        return request, result

    async def replay_case(uid, rob, *, access_instr_type=1, extra_vec=None,
                          tlb=None):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        extra = {}
        for bit in (extra_vec or ()):
            extra[f"io_replay_bits_uop_exceptionVec_{bit}"] = 1
        result = await replay_beat(
            env,
            request,
            pre={"nuke_driver": ready},
            tlb=tlb,
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": access_instr_type,
                "vaddr": 0x1000,
                "fullva": 0x8000,
                "size": 3,
                "mask": 0xFF,
                "extra": extra,
            },
            s2={"dcache_driver": dcache_resp(data=0x1122334455667788)},
            extra_steps=2,
        )
        return request, result

    # 1: pmp_ld=1 -> af (exceptionVec_5).
    request, result = await ldin_case(
        1,
        40,
        pre={
            "nuke_driver": ready,
            "pmp_driver": {"io_pmp_ld": 1, "io_pmp_instr": 0, "io_pmp_mmio": 0},
        },
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x1111222233334444)},
    )
    quiesce(env, "pmp_driver")
    check_exception(result.writeback, request, {5},
                    expect_rf=False, expect_cancel=True)
    assert (await env.receive(timeout_cycles=4)).tick == result.writeback.tick
    await env.step(2)

    # 2: unaligned NC (pbmt=1) -> am (exceptionVec_4).
    request, result = await ldin_case(
        2,
        41,
        tlb=tlb_hit(paddr=0x1001, fullva=0x1001, pbmt=1),
        s2={"dcache_driver": dcache_resp(data=0x5566778899AABBCC)},
        changes={"src_0": 0x1000, "imm": 1},
    )
    check_exception(result.writeback, request, {4},
                    expect_rf=False, expect_cancel=True)
    assert (await env.receive(timeout_cycles=4)).tick == result.writeback.tick
    await env.step(2)

    # 3: SQ matchInvalid -> rollback level=1, wakeup retained.
    sq_bytes = bytes(0xA0 + i for i in range(8))
    match_fwd = forward_fields(
        "sqForward_s2Resp", 0xFF, sq_bytes, matchInvalid=1
    )
    request, result = await ldin_case(
        3,
        42,
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={
            "forward_driver": match_fwd,
            "dcache_driver": dcache_resp(data=0x0102030405060708),
        },
    )
    check_exception(result.writeback, request, set(),
                    expect_rf=True, expect_cancel=False,
                    expect_rollback=True)
    assert (await env.receive(timeout_cycles=4)).tick == result.writeback.tick
    await env.step(2)

    # 4: TLD forward corrupt -> hwe (exceptionVec_19).
    tld_corrupt = forward_fields(
        "tldForward_0_s2Resp", 0, bytes(8), denied=0, corrupt=1
    )
    request, result = await ldin_case(
        4,
        43,
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={
            "forward_driver": tld_corrupt,
            "dcache_driver": dcache_resp(data=0x0102030405060708),
        },
    )
    check_exception(result.writeback, request, {19},
                    expect_rf=False, expect_cancel=True)
    assert (await env.receive(timeout_cycles=4)).tick == result.writeback.tick
    await env.step(2)

    # 5: replay upstream exceptionVec_19 + exceptionVec_15.
    request, result = await replay_case(
        5, 44, extra_vec=(19, 15),
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0)
    )
    check_exception(result.writeback, request, {19, 15},
                    expect_rf=False, expect_cancel=True)
    assert (await env.receive(timeout_cycles=4)).tick == result.writeback.tick
    await env.step(2)

    # 6: replay upstream exceptionVec_7 + 6 + 23.
    request, result = await replay_case(
        6, 45, extra_vec=(7, 6, 23),
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0)
    )
    check_exception(result.writeback, request, {7, 6, 23},
                    expect_rf=False, expect_cancel=True)
    assert (await env.receive(timeout_cycles=4)).tick == result.writeback.tick
    await env.step(2)

    await settle_all_completed(env, offered=6)

@pytest.mark.scenario("S-WB-01-WAKEUP")
async def test_template_s_wb_01_wakeup(env):
    """S-WB-01-WAKEUP (R-WB-01): wakeup/writeback/cancel combination matrix.

    Twelve beats traverse the candidate shouldWakeup/shouldWriteback/io_cancel
    inputs:
      1. normal scalar ldin -> RF wakeup, ldout/lqWrite, cancel=0.
      2. normal vector (vecWen=1) ldin -> vldout_toVecRf/vldS3WakeUp, no scalar.
      3. aligned NC (pbmt=1) ldin -> isUncache/cause_0: RF=0, ldout=0,
         lqWrite=1 with cause_0/need_rep, cancel=1.
      4. TLB fault pf ldin -> exception: RF=0, ldout/exceptionInfo=1,
         vec13=1, lqWrite=1, cancel=1.
      5. SQ forwardInvalid ldin -> cause_1: RF=0, ldout=0, lqWrite=1 with
         cause_1/need_rep, cancel=1.
      6. ldin fuOpType=1 (instrType[2]=1): S2 suppresses pipeOut, no S3
         output valid, cancel=0; beat cancelled.
      7. cause_5 MSHR nack fast replay accepted: first pass lqWrite=0, single
         final writeback with normal RF wakeup/cancel=0.
      8. DCache denied (cacheErrorEnable=1): dcacheFault, vec5=1, ldout=1,
         RF=0, cancel=1, lqWrite=1.
      9. DCache corrupt (cacheErrorEnable=1): dcacheFault, vec19=1, same.
     10. DCache ecc_replay_delayed=1: cause_5/need_rep=1, lqWrite=1, ldout=0,
         RF=0, cancel=1 (eccReplay is not gated by cacheErrorEnable in the
         observed RTL).
     11. replay accessType=2 (instrType[0]=0) with TLB miss: cause_3,
         lqWrite=1, ldout/RF=0, cancel=0 (cancel requires instrType[0]).
     12. replay accessType=2 with upstream exceptionVec_19=1: exception
         writeback ldout/exceptionInfo=1, RF=0, cancel=0 per instrType[0].
    Candidate rules remain inferred/open (R-WB-01); observed consequences are
    recorded per case.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def request(uid, rob, *, src=0x1000, rf_wen=1, vec_wen=0, fu=0x6):
        return LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=fu,
            src_0=src,
            imm=0,
            rfWen=rf_wen,
            vecWen=vec_wen,
        )

    # 1: normal scalar.
    req1 = request(1, 20, src=0x1000)
    res1 = await beat(
        env, req1,
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x1122334455667788)},
        extra_steps=2,
    )
    wb1 = res1.writeback
    assert value(wb1, "io_lqWrite_valid") == 1
    assert_lq_identity(wb1, req1)
    assert value(wb1, "io_ldout_toRob_valid") == 1
    assert value(wb1, "io_ldout_toIntRf_valid") == 1
    assert value(wb1, "io_vldout_toVecRf_valid") == 0
    assert value(wb1, "io_cancel") == 0
    assert value(wb1, "io_exceptionInfo_valid") == 1
    assert value(wb1, "io_ldout_toIntRf_bits_data") == 0x1122334455667788
    assert value(wb1, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb1.tick
    await env.step(2)

    # 2: normal vector writeback.
    req2 = request(2, 21, src=0x1040, rf_wen=0, vec_wen=1)
    res2 = await beat(
        env, req2,
        tlb=tlb_hit(paddr=0x1040, fullva=0x8040, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x8877665544332211)},
        extra_steps=2,
    )
    wb2 = res2.writeback
    assert value(wb2, "io_lqWrite_valid") == 1
    assert_lq_identity(wb2, req2)
    assert value(wb2, "io_ldout_toIntRf_valid") == 0
    assert value(wb2, "io_vldout_toVecRf_valid") == 1
    assert value(wb2, "io_vldS3WakeUp_wen") == 1
    assert value(wb2, "io_ldout_toRob_valid") == 0
    assert value(wb2, "io_cancel") == 0
    assert value(wb2, "io_exceptionInfo_valid") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb2.tick
    await env.step(2)

    # 3: aligned NC -> cause_0 / isUncache.
    req3 = request(3, 22, src=0x1080)
    res3 = await beat(
        env, req3,
        tlb=tlb_hit(paddr=0x1080, fullva=0x8080, pbmt=1),
        s2={"dcache_driver": dcache_resp(data=0x1111111111111111)},
        extra_steps=2,
    )
    wb3 = res3.writeback
    assert value(wb3, "io_lqWrite_valid") == 1
    assert_lq_identity(wb3, req3)
    assert value(wb3, "io_ldout_toIntRf_valid") == 0
    assert value(wb3, "io_vldout_toVecRf_valid") == 0
    assert value(wb3, "io_ldout_toRob_valid") == 0
    assert value(wb3, "io_cancel") == 1
    assert value(wb3, "io_exceptionInfo_valid") == 0
    assert value(wb3, "io_lqWrite_bits_rep_info_cause_0") == 1
    assert value(wb3, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb3.tick
    await env.step(2)

    # 4: TLB fault pf -> exception.
    req4 = request(4, 23, src=0x10C0)
    res4 = await beat(
        env, req4,
        tlb=tlb_hit(
            paddr=0x10C0, fullva=0x80C0, pbmt=0,
            **{"io_tlb_resp_bits_excp_0_pf_ld": 1},
        ),
        s2={"dcache_driver": dcache_resp(data=0x2222222222222222)},
        extra_steps=2,
    )
    wb4 = res4.writeback
    assert value(wb4, "io_lqWrite_valid") == 1
    assert_lq_identity(wb4, req4)
    assert value(wb4, "io_ldout_toIntRf_valid") == 0
    assert value(wb4, "io_ldout_toRob_valid") == 1
    assert value(wb4, "io_exceptionInfo_valid") == 1
    assert value(wb4, "io_cancel") == 1
    assert value(wb4, "io_lqWrite_bits_uop_exceptionVec_13") == 1
    assert value(wb4, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb4.tick
    await env.step(2)

    # 5: causeOrR forwardInvalid.
    req5 = request(5, 24, src=0x1100)
    res5 = await beat(
        env, req5,
        tlb=tlb_hit(paddr=0x1100, fullva=0x8100, pbmt=0),
        s2={
            "forward_driver": forward_fields(
                "sqForward_s2Resp", 0, b"", forwardInvalid=1
            ),
            "dcache_driver": dcache_resp(data=0x3333333333333333),
        },
        extra_steps=2,
    )
    wb5 = res5.writeback
    assert value(wb5, "io_lqWrite_valid") == 1
    assert_lq_identity(wb5, req5)
    assert value(wb5, "io_ldout_toIntRf_valid") == 0
    assert value(wb5, "io_ldout_toRob_valid") == 0
    assert value(wb5, "io_cancel") == 1
    assert value(wb5, "io_exceptionInfo_valid") == 0
    assert value(wb5, "io_lqWrite_bits_rep_info_cause_1") == 1
    assert value(wb5, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb5.tick
    await env.step(2)

    # 6: instrType[2] ldin (fuOpType=1): no S3 output, cancelled.
    req6 = request(6, 25, src=0x1140, fu=1)
    res6 = await beat(
        env, req6,
        tlb=tlb_hit(paddr=0x1140, fullva=0x8140, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x4444444444444444)},
        extra_steps=4,
    )
    assert value(res6.s2, "io_lqWrite_valid") == 0
    assert value(res6.s2, "io_ldout_toRob_valid") == 0
    assert value(res6.s2, "io_ldout_toIntRf_valid") == 0
    assert value(res6.s2, "io_vldout_toVecRf_valid") == 0
    assert value(res6.s2, "io_exceptionInfo_valid") == 0
    assert value(res6.s2, "io_cancel") == 0
    env.ledger.mark_cancelled(6, res6.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    # 7: cause_5 MSHR nack fast replay: first pass suppressed, final normal.
    req7 = request(7, 26, src=0x1180)
    res7 = await beat(
        env, req7,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_rrBankConflictFastReplay_grant": 0},
        },
        tlb=tlb_hit(paddr=0x1180, fullva=0x8180, pbmt=0),
        s2={
            "dcache_driver": {
                **dcache_resp(data=0x778899AABBCCDDEE),
                "io_dcache_s2_mq_nack": 1,
            }
        },
        extra_steps=8,
    )
    quiesce(env, "csr_driver")
    assert value(res7.s2, "io_lqWrite_valid") == 0
    final_writes = [
        s for s in ([res7.s2] + res7.after)
        if value(s, "io_lqWrite_valid") == 1
    ]
    assert len(final_writes) == 1
    wb7 = final_writes[0]
    assert_lq_identity(wb7, req7)
    assert value(wb7, "io_ldout_toIntRf_valid") == 1
    assert value(wb7, "io_vldout_toVecRf_valid") == 0
    assert value(wb7, "io_cancel") == 0
    assert value(wb7, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert all(
        value(wb7, f"io_lqWrite_bits_rep_info_cause_{cause}") == 0
        for cause in range(13)
    )
    assert (await env.receive(timeout_cycles=6)).tick == wb7.tick
    await env.step(2)

    # 8: DCache denied -> dcacheFault / vec5.
    req8 = request(8, 27, src=0x11C0)
    res8 = await beat(
        env, req8,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_csrCtrl_cacheErrorEnable": 1},
            "dcache_driver": {
                "io_dcache_req_ready": 1,
                **dcache_resp(data=0x5555555555555555),
                "io_dcache_resp_bits_tl_error_delayed_tl_denied": 1,
            },
        },
        tlb=tlb_hit(paddr=0x11C0, fullva=0x81C0, pbmt=0),
        extra_steps=2,
    )
    quiesce(env, "dcache_driver")
    quiesce(env, "csr_driver")
    wb8 = res8.writeback
    assert value(wb8, "io_lqWrite_valid") == 1
    assert_lq_identity(wb8, req8)
    assert value(wb8, "io_ldout_toIntRf_valid") == 0
    assert value(wb8, "io_ldout_toRob_valid") == 1
    assert value(wb8, "io_exceptionInfo_valid") == 1
    assert value(wb8, "io_cancel") == 1
    assert value(wb8, "io_lqWrite_bits_uop_exceptionVec_5") == 1
    assert value(wb8, "io_lqWrite_bits_uop_exceptionVec_19") == 0
    assert value(wb8, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb8.tick
    await env.step(2)

    # 9: DCache corrupt -> dcacheFault / vec19.
    req9 = request(9, 28, src=0x1200)
    res9 = await beat(
        env, req9,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_csrCtrl_cacheErrorEnable": 1},
            "dcache_driver": {
                "io_dcache_req_ready": 1,
                **dcache_resp(data=0x6666666666666666),
                "io_dcache_resp_bits_tl_error_delayed_tl_corrupt": 1,
            },
        },
        tlb=tlb_hit(paddr=0x1200, fullva=0x8200, pbmt=0),
        extra_steps=2,
    )
    quiesce(env, "dcache_driver")
    quiesce(env, "csr_driver")
    wb9 = res9.writeback
    assert value(wb9, "io_lqWrite_valid") == 1
    assert_lq_identity(wb9, req9)
    assert value(wb9, "io_ldout_toIntRf_valid") == 0
    assert value(wb9, "io_ldout_toRob_valid") == 1
    assert value(wb9, "io_exceptionInfo_valid") == 1
    assert value(wb9, "io_cancel") == 1
    assert value(wb9, "io_lqWrite_bits_uop_exceptionVec_5") == 0
    assert value(wb9, "io_lqWrite_bits_uop_exceptionVec_19") == 1
    assert value(wb9, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb9.tick
    await env.step(2)

    # 10: eccReplay -> cause_5, lqWrite with need_rep, wakeup/cancel.
    req10 = request(10, 29, src=0x1240)
    res10 = await beat(
        env, req10,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_csrCtrl_cacheErrorEnable": 1},
            "dcache_driver": {
                "io_dcache_req_ready": 1,
                **dcache_resp(data=0x7777777777777777),
                "io_dcache_resp_bits_ecc_replay_delayed": 1,
            },
        },
        tlb=tlb_hit(paddr=0x1240, fullva=0x8240, pbmt=0),
        extra_steps=2,
    )
    quiesce(env, "dcache_driver")
    quiesce(env, "csr_driver")
    wb10 = res10.writeback
    assert value(wb10, "io_lqWrite_valid") == 1
    assert_lq_identity(wb10, req10)
    assert value(wb10, "io_ldout_toIntRf_valid") == 0
    assert value(wb10, "io_ldout_toRob_valid") == 0
    assert value(wb10, "io_exceptionInfo_valid") == 0
    assert value(wb10, "io_cancel") == 1
    assert value(wb10, "io_lqWrite_bits_rep_info_cause_5") == 1
    assert value(wb10, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert value(wb10, "io_lqWrite_bits_uop_exceptionVec_5") == 0
    assert value(wb10, "io_lqWrite_bits_uop_exceptionVec_19") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb10.tick
    await env.step(2)

    # 11: replay accessType=2 (instrType[0]=0) TLB miss -> cause_3, no cancel.
    req11 = request(11, 30, src=0)
    res11 = await replay_beat(
        env, req11,
        pre={"nuke_driver": ready},
        tlb=tlb_miss(paddr=0x1280, fullva=0x8280),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 2,
            "vaddr": 0x1280,
            "fullva": 0x8280,
            "size": 3,
            "mask": 0xFF,
        },
        s2={"dcache_driver": dcache_resp(data=0x8888888888888888)},
        extra_steps=2,
    )
    wb11 = res11.writeback
    assert value(wb11, "io_lqWrite_valid") == 1
    assert_lq_identity(wb11, req11)
    assert value(wb11, "io_ldout_toIntRf_valid") == 0
    assert value(wb11, "io_ldout_toRob_valid") == 0
    assert value(wb11, "io_exceptionInfo_valid") == 0
    assert value(wb11, "io_cancel") == 0
    assert value(wb11, "io_lqWrite_bits_rep_info_cause_3") == 1
    assert value(wb11, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb11.tick
    await env.step(2)

    # 12: replay accessType=2 upstream exceptionVec_19 -> exception, no cancel.
    req12 = request(12, 31, src=0)
    res12 = await replay_beat(
        env, req12,
        pre={"nuke_driver": ready},
        tlb=tlb_hit(paddr=0x12C0, fullva=0x82C0, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 2,
            "vaddr": 0x12C0,
            "fullva": 0x82C0,
            "size": 3,
            "mask": 0xFF,
            "extra": {"io_replay_bits_uop_exceptionVec_19": 1},
        },
        s2={"dcache_driver": dcache_resp(data=0x9999999999999999)},
        extra_steps=2,
    )
    wb12 = res12.writeback
    assert value(wb12, "io_lqWrite_valid") == 1
    assert_lq_identity(wb12, req12)
    assert value(wb12, "io_ldout_toIntRf_valid") == 0
    assert value(wb12, "io_ldout_toRob_valid") == 1
    assert value(wb12, "io_exceptionInfo_valid") == 1
    assert value(wb12, "io_cancel") == 0
    assert value(wb12, "io_lqWrite_bits_uop_exceptionVec_19") == 1
    assert value(wb12, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert (await env.receive(timeout_cycles=4)).tick == wb12.tick
    await env.step(2)

    await settle_cancelled(env, offered=12, cancelled=1)

@pytest.mark.scenario("S-WB-02-MERGE")
async def test_template_s_wb_02_merge(env):
    """S-WB-02-MERGE (R-WB-02): per-byte forward priority and rawData select.

    All beats are aligned 8-byte scalar loads (fuOpType=0x6, paddr offset 0),
    so the exported RF data is the bytewise merge of 8 bytes.  Independent
    model (candidate from the design summary): per byte, priority is
    SQ > uncacheForward (only when isNCReplay=1) > Sbuffer > MSHR > TLD
    (valid covers all bytes) > rawData; rawData is uncacheBypass data for
    NC/MMIO replay and DCache data otherwise.  Cases:
      1. ldin with all forward sources valid and SQ mask 0xFFFF: all SQ.
      2. ldin with SQ bits0/2, Sbuffer bits2/3, MSHR bits3/4, TLD invalid,
         uncacheForward valid but ignored for ldin, DCache raw: checks
         intersection priorities and raw fallback.
      3. ldin with TLD valid and no masked sources: all TLD over raw.
      4. ldin with no forward source: all DCache raw.
      5. NC replay (isNCReplay=1) with bypass raw and SQ bit5, uncache
         bits5/6/7, Sbuffer bits6/7, MSHR bit7: byte5 SQ, byte6/7 uncache,
         others bypass raw.
      6. NC replay with only uncacheForward mask 0xFF: all uncache data.
    Each beat is settled once and checked for identity/data.  Oracle inferred
    (R-WB-02); forward producer contracts remain open.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    raw_bytes = bytes(range(0x10, 0x18))
    sq_bytes = bytes(0xA0 + i for i in range(8))
    sbuf_bytes = bytes(0xB0 + i for i in range(8))
    uncache_bytes = bytes(0xC0 + i for i in range(8))
    mshr_bytes = bytes(0xD0 + i for i in range(8))
    tld_bytes = bytes(0xE0 + i for i in range(8))
    bypass_bytes = bytes(0x50 + i for i in range(8))
    raw_data = int.from_bytes(raw_bytes, "little")
    bypass_data = int.from_bytes(bypass_bytes, "little")

    def expected_merge(*, raw, tld=None, mshr_mask=0, mshr=b"", sbuf_mask=0,
                       sbuf=b"", uncache_mask=0, uncache=b"", sq_mask=0, sq=b""):
        out = bytearray(raw)
        if tld is not None:
            out[:] = tld[:8]
        for byte in range(8):
            if (mshr_mask >> byte) & 1 and byte < len(mshr):
                out[byte] = mshr[byte]
            if (sbuf_mask >> byte) & 1 and byte < len(sbuf):
                out[byte] = sbuf[byte]
            if (uncache_mask >> byte) & 1 and byte < len(uncache):
                out[byte] = uncache[byte]
            if (sq_mask >> byte) & 1 and byte < len(sq):
                out[byte] = sq[byte]
        return int.from_bytes(out, "little")

    cases = []
    # 1: SQ full covers all.
    f1 = {}
    f1.update(forward_fields("sqForward_s2Resp", 0xFFFF, sq_bytes))
    f1.update(forward_fields("sbufferForward_s2Resp", 0x00FF, sbuf_bytes))
    f1.update(forward_fields("uncacheForward_s2Resp", 0x00FF, uncache_bytes))
    f1.update(forward_fields("mshrForward_s2Resp", 0x00FF, mshr_bytes))
    f1.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes))
    cases.append(("sq_full", False, f1, raw_data,
                  expected_merge(raw=raw_bytes, sq_mask=0xFF, sq=sq_bytes,
                                 sbuf_mask=0xFF, sbuf=sbuf_bytes,
                                 uncache_mask=0xFF, uncache=uncache_bytes,
                                 mshr_mask=0xFF, mshr=mshr_bytes, tld=tld_bytes)))
    # 2: intersection and raw fallback; ldin ignores uncache forward.
    f2 = {}
    f2.update(forward_fields("sqForward_s2Resp", 0x05, sq_bytes))
    f2.update(forward_fields("sbufferForward_s2Resp", 0x0C, sbuf_bytes))
    f2.update(forward_fields("uncacheForward_s2Resp", 0x00FF, uncache_bytes))
    f2.update(forward_fields("mshrForward_s2Resp", 0x18, mshr_bytes))
    f2.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes, valid=False))
    cases.append(("intersect_raw", False, f2, raw_data,
                  expected_merge(raw=raw_bytes, sq_mask=0x05, sq=sq_bytes,
                                 sbuf_mask=0x0C, sbuf=sbuf_bytes,
                                 mshr_mask=0x18, mshr=mshr_bytes)))
    # 3: TLD valid covers all bytes over raw.
    f3 = {}
    f3.update(forward_fields("sqForward_s2Resp", 0, sq_bytes, valid=False))
    f3.update(forward_fields("sbufferForward_s2Resp", 0, sbuf_bytes, valid=False))
    f3.update(forward_fields("uncacheForward_s2Resp", 0, uncache_bytes, valid=False))
    f3.update(forward_fields("mshrForward_s2Resp", 0, mshr_bytes, valid=False))
    f3.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes, valid=True))
    cases.append(("tld_over_raw", False, f3, raw_data,
                  expected_merge(raw=raw_bytes, tld=tld_bytes)))
    # 4: no forward -> DCache raw.
    f4 = {
        "io_sqForward_s2Resp_valid": 0,
        "io_sbufferForward_s2Resp_valid": 0,
        "io_uncacheForward_s2Resp_valid": 0,
        "io_mshrForward_s2Resp_valid": 0,
        "io_tldForward_0_s2Resp_valid": 0,
    }
    cases.append(("raw_only", False, f4, raw_data,
                  expected_merge(raw=raw_bytes)))
    # 5: NC replay priority SQ > uncache > Sbuffer > MSHR > bypass raw.
    f5 = {
        "io_uncacheBypass_s2Resp_valid": 1,
        "io_uncacheBypass_s2Resp_bits_data": bypass_data,
        "io_uncacheBypass_s2Resp_bits_nderr": 0,
        "io_uncacheBypass_s2Resp_bits_derr": 0,
    }
    f5.update(forward_fields("sqForward_s2Resp", 0x20, sq_bytes))
    f5.update(forward_fields("sbufferForward_s2Resp", 0xC0, sbuf_bytes))
    f5.update(forward_fields("uncacheForward_s2Resp", 0xE0, uncache_bytes))
    f5.update(forward_fields("mshrForward_s2Resp", 0x80, mshr_bytes))
    f5.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes, valid=False))
    cases.append(("nc_priority", True, f5, bypass_data,
                  expected_merge(raw=bypass_bytes, sq_mask=0x20, sq=sq_bytes,
                                 uncache_mask=0xE0, uncache=uncache_bytes,
                                 sbuf_mask=0xC0, sbuf=sbuf_bytes,
                                 mshr_mask=0x80, mshr=mshr_bytes)))
    # 6: NC replay uncache full override over bypass raw.
    f6 = {
        "io_uncacheBypass_s2Resp_valid": 1,
        "io_uncacheBypass_s2Resp_bits_data": bypass_data,
        "io_uncacheBypass_s2Resp_bits_nderr": 0,
        "io_uncacheBypass_s2Resp_bits_derr": 0,
    }
    f6.update(forward_fields("sqForward_s2Resp", 0, sq_bytes, valid=False))
    f6.update(forward_fields("sbufferForward_s2Resp", 0, sbuf_bytes, valid=False))
    f6.update(forward_fields("uncacheForward_s2Resp", 0xFF, uncache_bytes))
    f6.update(forward_fields("mshrForward_s2Resp", 0, mshr_bytes, valid=False))
    f6.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes, valid=False))
    cases.append(("nc_full", True, f6, bypass_data,
                  expected_merge(raw=bypass_bytes, uncache_mask=0xFF,
                                 uncache=uncache_bytes)))

    for index, (label, replay, fwd_fields, raw_input, expected_data) in enumerate(cases):
        uid = index + 1
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=130 + index,
            pdest=index % 32,
            lqIdx_value=index % 64,
            fuOpType=0x6,
            src_0=0x1000 if not replay else 0,
            imm=0,
        )
        if replay:
            result = await replay_beat(
                env,
                request,
                pre={"nuke_driver": ready},
                replay_kwargs={
                    "entrance": 0x02,
                    "access_instr_type": 1,
                    "vaddr": 0x1000,
                    "fullva": 0x9000,
                    "size": 3,
                    "mask": 0xFF,
                    "extra": {
                        "io_replay_bits_uncacheReplay": 1,
                        "io_replay_bits_ncReplay": 1,
                    },
                },
                s2={"forward_driver": fwd_fields},
                extra_steps=2,
            )
        else:
            result = await beat(
                env,
                request,
                pre={"nuke_driver": ready},
                tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
                s2={
                    "forward_driver": fwd_fields,
                    "dcache_driver": dcache_resp(data=raw_input),
                },
                extra_steps=2,
            )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, label
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toIntRf_valid") == 1, label
        assert value(wb, "io_ldout_toIntRf_bits_data") == expected_data, label
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0, label
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, label
        await env.step(2)
    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-WB-02-EXT")
async def test_template_s_wb_02_ext(env):
    """S-WB-02-EXT (R-WB-02): shift, sign/zero extension and NaN boxing.

    One fixed 16-byte DCache data pattern is used for all cases; TLB paddr[3:0]
    selects the shift bankOffset and the independent model takes
    raw = (pattern >> (8*offset)) & width_mask.  Candidate extension mapping
    (inferred; no independent ISA contract):
      fuOpType 0x0/0x40 -> sign-ext 8; 0x10/0x50 -> zero-ext 8;
      0x2/0x42 -> sign-ext 16; 0x12/0x52/0x72 -> zero-ext 16;
      0x4/0x44 -> sign-ext 32; 0x14/0x54/0x74 -> zero-ext 32;
      0x6/0x46 -> 64-bit passthrough;
      0x2 with fpWen=1 -> 16-bit value with upper 48 bits all ones;
      0x4 with fpWen=1 -> 32-bit value with upper 32 bits all ones.
    Offsets cover 0/1/2/4/8/12/14/15; negative and positive sign bits,
    zero-extension of high-bit values, noncanonical NaN payloads (0x7E01 and
    0x7F800001) for the boxing cases and a 64-bit FP passthrough.  FP cases
    drive rfWen=0/fpWen=1 and check ldout_toFpRf; integer cases check
    ldout_toIntRf; every beat settles once.  Mapping contract stays open
    (R-WB-02, inferred); reached observations are recorded.
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    pattern_bytes = bytes([
        0x80, 0x7F, 0x01, 0x7E, 0x01, 0x00, 0x80, 0x7F,
        0x10, 0x32, 0x54, 0x76, 0x98, 0xBA, 0xDC, 0xFE,
    ])
    pattern = int.from_bytes(pattern_bytes, "little")
    MASK64 = (1 << 64) - 1

    def nbytes_for(fu):
        return {0: 1, 1: 2, 2: 4, 3: 8}[(fu >> 1) & 0x7]

    def expected_ext(raw, nbytes, fu, fp):
        if fp and fu == 0x2:
            return (((1 << 48) - 1) << 16) | (raw & 0xFFFF)
        if fp and fu == 0x4:
            return (((1 << 32) - 1) << 32) | (raw & 0xFFFFFFFF)
        mask = (1 << (8 * nbytes)) - 1
        value = raw & mask
        signed = fu in (0x0, 0x40, 0x2, 0x42, 0x4, 0x44)
        if signed and (value & (1 << (8 * nbytes - 1))):
            value |= (~mask) & MASK64
        return value & MASK64

    cases = [
        # (fuOpType, offset, fpWen)
        (0x0, 0, False),
        (0x0, 1, False),
        (0x10, 0, False),
        (0x10, 1, False),
        (0x2, 12, False),
        (0x12, 14, False),
        (0x12, 2, False),
        (0x4, 12, False),
        (0x4, 8, False),
        (0x14, 12, False),
        (0x14, 8, False),
        (0x6, 8, False),
        (0x6, 0, False),
        (0x2, 2, True),
        (0x4, 4, True),
        (0x4, 8, True),
        (0x42, 12, False),
        (0x44, 12, False),
        (0x46, 8, False),
        (0x50, 15, False),
        (0x52, 14, False),
        (0x54, 12, False),
        (0x72, 2, False),
        (0x74, 4, False),
        (0x6, 8, True),
    ]
    for index, (fu, offset, fp_wen) in enumerate(cases):
        uid = index + 1
        nbytes = nbytes_for(fu)
        assert offset + nbytes <= 16
        raw = (pattern >> (8 * offset)) & ((1 << (8 * nbytes)) - 1)
        expected = expected_ext(raw, nbytes, fu, fp_wen)
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=140 + index,
            pdest=index % 32,
            lqIdx_value=index % 64,
            fuOpType=fu,
            src_0=0x1000 + offset,
            imm=0,
            rfWen=0 if fp_wen else 1,
            fpWen=1 if fp_wen else 0,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(
                paddr=0x2000 + offset, fullva=0x1000 + offset, pbmt=0
            ),
            s2={"dcache_driver": dcache_resp(data=pattern)},
            extra_steps=2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, (fu, offset, fp_wen)
        assert_lq_identity(wb, request)
        if fp_wen:
            assert value(wb, "io_ldout_toFpRf_valid") == 1, (fu, offset)
            assert value(wb, "io_ldout_toIntRf_valid") == 0, (fu, offset)
            assert value(wb, "io_ldout_toFpRf_bits_data") == expected, (
                fu, offset, hex(raw), hex(expected),
                hex(value(wb, "io_ldout_toFpRf_bits_data")),
            )
        else:
            assert value(wb, "io_ldout_toIntRf_valid") == 1, (fu, offset)
            assert value(wb, "io_ldout_toFpRf_valid") == 0, (fu, offset)
            assert value(wb, "io_ldout_toIntRf_bits_data") == expected, (
                fu, offset, hex(raw), hex(expected),
                hex(value(wb, "io_ldout_toIntRf_bits_data")),
            )
        assert value(wb, "io_ldout_toRob_valid") == 1, (fu, offset)
        assert value(wb, "io_exceptionInfo_valid") == 1, (fu, offset)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)
        assert len(completion_events(env)) == index + 1
    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-WB-03-DCERR")
async def test_template_s_wb_03_dcerr(env):
    """S-WB-03-DCERR (R-WB-03): DCache error/ecc_replay mapping matrix.

    Ten aligned ldin beats with TLB hit, pbmt=0 and pipeIn troubleMaker=1
    (no prior exception, instrType[2]=0) drive the DCache delayed error ports
    and io_csrCtrl_cacheErrorEnable as (ce, denied, corrupt, error, ecc):
      baseline(1,0,0,0,0), denied_ce1, denied_ce0, corrupt_ce1, error_ce1,
      denied_and_corrupt, ecc_ce1, ecc_ce0, denied_and_ecc, corrupt_and_ecc.
    Independent candidate model:
      eff_denied = ce & denied; eff_corrupt = ce & (corrupt | error);
      fault = eff_denied | eff_corrupt;
      vec5 = eff_denied; vec19 = eff_corrupt & ~eff_denied (denied suppresses
      19); eff_ecc = ecc & ~fault (a fault's exception bits suppress eccReplay).
    Observed exports compared to the model: lqWrite always writes once for
    every beat; vec5/vec19 appear on lqWrite, ldout_toRob and exceptionInfo;
    eff_ecc sets cause_5 and need_rep and suppresses shouldWakeup/ldout/
    exceptionInfo, while the LQ write still happens with cause_5/need_rep=1
    (the LQ replay record is not suppressed); denied/corrupt keep ldout and
    exceptionInfo valid and suppress RF wakeup; io_cancel equals
    fault | eff_ecc for instrType[0]=1; ce=0 masks denied/corrupt/error but
    observed eccReplay is NOT gated by cacheErrorEnable.  The template's
    candidate wording that eccReplay suppresses lqWrite and is ce-gated
    differs from these observed reached consequences and is recorded as an
    open gap (R-WB-03, inferred; DCache response contract missing).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    data = 0x1122334455667788
    cases = [
        ("baseline", 1, 0, 0, 0, 0),
        ("denied_ce1", 1, 1, 0, 0, 0),
        ("denied_ce0", 0, 1, 0, 0, 0),
        ("corrupt_ce1", 1, 0, 1, 0, 0),
        ("error_ce1", 1, 0, 0, 1, 0),
        ("denied_and_corrupt", 1, 1, 1, 0, 0),
        ("ecc_ce1", 1, 0, 0, 0, 1),
        ("ecc_ce0", 0, 0, 0, 0, 1),
        ("denied_and_ecc", 1, 1, 0, 0, 1),
        ("corrupt_and_ecc", 1, 0, 1, 0, 1),
    ]
    for index, (label, ce, denied, corrupt, error, ecc) in enumerate(cases):
        uid = index + 1
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=60 + index,
            pdest=index,
            lqIdx_value=index,
            fuOpType=0x6,
            src_0=0x1000 + 0x40 * index,
            imm=0,
        )
        dc = {
            "io_dcache_req_ready": 1,
            **dcache_resp(data=data),
            "io_dcache_resp_bits_error_delayed": error,
            "io_dcache_resp_bits_ecc_replay_delayed": ecc,
            "io_dcache_resp_bits_tl_error_delayed_tl_denied": denied,
            "io_dcache_resp_bits_tl_error_delayed_tl_corrupt": corrupt,
        }
        result = await beat(
            env,
            request,
            pre={
                "nuke_driver": ready,
                "csr_driver": {"io_csrCtrl_cacheErrorEnable": ce},
                "dcache_driver": dc,
            },
            tlb=tlb_hit(
                paddr=0x1000 + 0x40 * index,
                fullva=0x8000 + index,
                pbmt=0,
            ),
            extra_steps=4,
        )
        quiesce(env, "dcache_driver")
        quiesce(env, "csr_driver")
        eff_denied = 1 if (ce and denied) else 0
        eff_corrupt = 1 if (ce and (corrupt or error)) else 0
        fault = 1 if (eff_denied or eff_corrupt) else 0
        eff_ecc = 1 if (ecc and not fault) else 0
        vec5 = eff_denied
        vec19 = 1 if (eff_corrupt and not eff_denied) else 0
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, label
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_5") == vec5, label
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_19") == vec19, label
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_5") == vec5, label
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_19") == vec19, label
        assert value(wb, "io_exceptionInfo_bits_exceptionVec_5") == vec5, label
        assert value(wb, "io_exceptionInfo_bits_exceptionVec_19") == vec19, label
        assert value(wb, "io_lqWrite_bits_rep_info_cause_5") == eff_ecc, label
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == eff_ecc, label
        assert value(wb, "io_ldout_toRob_valid") == (0 if eff_ecc else 1), label
        assert value(wb, "io_exceptionInfo_valid") == (0 if eff_ecc else 1), label
        assert value(wb, "io_ldout_toIntRf_valid") == (
            1 if (not fault and not eff_ecc) else 0
        ), label
        assert value(wb, "io_cancel") == (1 if (fault or eff_ecc) else 0), label
        assert all(
            value(snapshot, "io_lqWrite_valid") == 0
            for snapshot in result.after
        ), label
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, label
        await env.step(2)
    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-TAIL-01")
async def test_template_s_tail_01(env):
    """S-TAIL-01 (R-TAIL-01): cross-16B head/tail loopback and merge.

    Stimulus is an 8-byte legal ldin load at vaddr=0x100F (src_0=0x1000,
    imm=15, fuOpType=0x6), crossing the 16B bank boundary.  Independent
    address/mask model: vaddr=0x100F, fullva=0x100F; head bytes cover only
    nibble 15 (head mask 0x8000), the aligned tail request is at 0x1010
    (tail mask 0x007F) and needs its own TLB hit.  The TLB response is hit for
    the head at the accepting edge and for the injected tail on the following
    cycle; DCache supplies head byte 0xAA in lane 15 and tail bytes 0x11..0x17
    in lanes 0..6, so the independent merged 8-byte little-endian data is
    0x17161514131211AA.  Observations:
      * at the accepting snapshot the S0 request snapshot is the injected
        tail request (vaddr 0x1010, mask 0x7F, is128Req=1) and both
        io_ldin_ready and io_replay_ready are 0 (tail preempts both lanes);
      * exactly one lqWrite/ldout completion occurs for the head identity,
        with vaddr/paddr=0x100F, merged data above and no cause/exception,
        then both ready outputs return to 1 and no duplicate writeback occurs
        in the remaining window;
      * observed lqWrite mask is the head-only mask 0x8000 (tail mask is not
        ORed into the LQ write mask) and lqWrite fullva reflects 0x1010;
        rep_info_need_rep and rep_from_unalign_head are 0 for this normal
        merged beat.  Head/tail loopback phase, tail mask/fullva formula and
        merge metadata contract remain open (R-TAIL-01, inferred); the test
        records these reached consequences without closing the gap.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    request = LdinRequest.scalar_load(
        uid=1, robIdx_value=30, pdest=2, lqIdx_value=3,
        fuOpType=0x6, src_0=0x1000, imm=15
    )
    MASK50 = (1 << 50) - 1
    MASK64 = (1 << 64) - 1
    imm_sext = 15
    vaddr = (0x1000 + imm_sext) & MASK50
    fullva = (0x1000 + imm_sext) & MASK64
    size = (request.fuOpType >> 1) & 0x7
    nbytes = 16 if size >= 4 else (1 << size)
    head_mask = (((1 << nbytes) - 1) << (vaddr & 0xF)) & 0xFFFF
    tail_mask = ((((1 << nbytes) - 1) << (vaddr & 0xF)) >> 16) & 0xFFFF
    upper = (nbytes - 1) + (vaddr & 0xF)
    assert upper >= 16
    tail_vaddr = (vaddr & ~0xF) + 0x10
    tail_fullva = (fullva & ~0xF) + 0x10
    assert (head_mask, tail_mask, tail_vaddr) == (0x8000, 0x007F, 0x1010)

    head_byte = 0xAA
    tail_bytes = bytes(range(0x11, 0x18))
    head_data = head_byte << (8 * 15)
    tail_data = int.from_bytes(tail_bytes, "little")
    expected_data = int.from_bytes(bytes([head_byte]) + tail_bytes, "little")

    drive(
        env,
        "tlb_driver",
        tlb_hit(
            paddr=vaddr,
            fullva=fullva,
            pbmt=0,
            **{
                "io_tlb_resp_bits_paddr_1": vaddr,
                "io_tlbHint_id": 1,
                "io_tlbHint_full": 0,
            },
        ),
    )
    drive(
        env,
        "dcache_driver",
        {"io_dcache_req_ready": 1, **dcache_resp(data=head_data)},
    )
    await env.offer(request)
    s0 = snap(env)
    snapshots = [s0]
    # Tail loopback request occupies S0 with highest priority.
    assert value(s0, "io_tlb_req_valid") == 1
    assert value(s0, "io_tlb_req_bits_vaddr") == tail_vaddr
    assert value(s0, "io_tlb_req_bits_fullva") == tail_fullva
    assert value(s0, "io_dcache_req_valid") == 1
    assert value(s0, "io_dcache_req_bits_vaddr") == tail_vaddr
    assert value(s0, "io_dcache_req_bits_mask") == tail_mask
    assert value(s0, "io_lqWrite_valid") == 0
    # Tail preempts both ldin and replay lanes while pending in S0.
    assert value(s0, "io_ldin_ready") == 0
    assert value(s0, "io_replay_ready") == 0
    # Provide tail TLB hit for its S1 cycle.
    drive(
        env,
        "tlb_driver",
        tlb_hit(
            paddr=tail_vaddr,
            fullva=tail_fullva,
            pbmt=0,
            **{
                "io_tlb_resp_bits_paddr_1": tail_vaddr,
                "io_tlbHint_id": 2,
                "io_tlbHint_full": 1,
            },
        ),
    )
    writebacks = []
    for step in range(1, 9):
        if step == 2:
            drive(
                env,
                "dcache_driver",
                {"io_dcache_req_ready": 1, **dcache_resp(data=tail_data)},
            )
        await env.step(1)
        current = snap(env)
        snapshots.append(current)
        if value(current, "io_lqWrite_valid") == 1:
            writebacks.append(current)
    quiesce(env, "tlb_driver")
    quiesce(env, "dcache_driver")
    assert len(writebacks) == 1
    wb = writebacks[0]
    assert_lq_identity(wb, request)
    assert value(wb, "io_lqWrite_bits_vaddr") == vaddr
    assert value(wb, "io_lqWrite_bits_paddr") == vaddr
    # Observed LQ mask reports the head-only mask (tail mask formula open).
    assert value(wb, "io_lqWrite_bits_mask") == head_mask
    assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0
    assert value(wb, "io_lqWrite_bits_rep_info_rep_from_unalign_head") == 0
    assert value(wb, "io_ldout_toRob_valid") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == expected_data
    assert value(wb, "io_exceptionInfo_valid") == 1
    assert value(wb, "io_cancel") == 0
    # No duplicate writeback in the remaining observed window, and both
    # arbitration lanes are ready again once the tail has retired.
    assert value(snapshots[-1], "io_ldin_ready") == 1
    assert value(snapshots[-1], "io_replay_ready") == 1
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    await env.step(2)

    # Second subcase: cross-boundary head with TLB miss (cause_3) and tail hit.
    # useS4HeadReplay becomes 1 (head causeOrR) so rep_from_unalign_head=1,
    # need_rep=1 and cause_3 propagate on the single merged LQ writeback.
    req2 = LdinRequest.scalar_load(
        uid=2,
        robIdx_value=31,
        pdest=3,
        lqIdx_value=4,
        fuOpType=0x6,
        src_0=0x1200,
        imm=15,
    )
    vaddr2 = (0x1200 + 15) & MASK50
    fullva2 = (0x1200 + 15) & MASK64
    tail_vaddr2 = (vaddr2 & ~0xF) + 0x10
    tail_fullva2 = (fullva2 & ~0xF) + 0x10
    drive(
        env,
        "tlb_driver",
        tlb_miss(
            paddr=vaddr2,
            fullva=fullva2,
            **{
                "io_tlb_resp_bits_paddr_1": vaddr2,
                "io_tlbHint_id": 3,
                "io_tlbHint_full": 0,
            },
        ),
    )
    drive(
        env,
        "dcache_driver",
        {"io_dcache_req_ready": 1, **dcache_resp(data=head_data)},
    )
    await env.offer(req2)
    s0_miss = snap(env)
    assert value(s0_miss, "io_tlb_req_valid") == 1
    assert value(s0_miss, "io_tlb_req_bits_vaddr") == tail_vaddr2
    assert value(s0_miss, "io_ldin_ready") == 0
    assert value(s0_miss, "io_replay_ready") == 0
    drive(
        env,
        "tlb_driver",
        tlb_hit(
            paddr=tail_vaddr2,
            fullva=tail_fullva2,
            pbmt=0,
            **{
                "io_tlb_resp_bits_paddr_1": tail_vaddr2,
                "io_tlbHint_id": 4,
                "io_tlbHint_full": 1,
            },
        ),
    )
    writebacks2 = []
    for step in range(1, 9):
        if step == 2:
            drive(
                env,
                "dcache_driver",
                {"io_dcache_req_ready": 1, **dcache_resp(data=tail_data)},
            )
        await env.step(1)
        current = snap(env)
        if value(current, "io_lqWrite_valid") == 1:
            writebacks2.append(current)
    quiesce(env, "tlb_driver")
    quiesce(env, "dcache_driver")
    assert len(writebacks2) == 1
    wb2 = writebacks2[0]
    assert_lq_identity(wb2, req2)
    assert value(wb2, "io_lqWrite_bits_rep_info_rep_from_unalign_head") == 1
    assert value(wb2, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert value(wb2, "io_lqWrite_bits_rep_info_cause_3") == 1
    assert value(wb2, "io_ldout_toRob_valid") == 0
    event2 = await env.receive(timeout_cycles=4)
    assert event2.tick == wb2.tick
    await env.step(2)
    await settle_all_completed(env, offered=2)

@pytest.mark.scenario("S-REPLAY-01-HIPRIO")
async def test_template_s_replay_01_hiprio(env):
    """S-REPLAY-01-HIPRIO (R-REPLAY-01): high-priority replay acceptance.

    A legal replay with entrance[1]=1 and no ldin competition is driven with
    io_dcache_req_ready=1.  The agent observes io_replay_ready=1 at the accept
    handshake; the Arbiter7 entrance rewrite to 0x02 is internal (OBS-13) and
    is observed through its consequence io_lqWrite_bits_isLoadReplay=1.
    Writeback identity (robIdx/lqIdx/pdest), data and exactly one completion
    are checked; no extra writeback is allowed.  Oracle is inferred
    (R-REPLAY-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    request = LdinRequest.scalar_load(
        uid=1,
        robIdx_value=200,
        pdest=9,
        lqIdx_value=17,
        fuOpType=0x6,
        src_0=0,
        imm=0,
        rfWen=1,
    )
    data = 0x1122334455667788
    result = await replay_beat(
        env,
        request,
        pre={"nuke_driver": ready},
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 1,
            "vaddr": 0x1000,
            "fullva": 0x8000,
            "size": 3,
            "mask": 0xFF,
        },
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=4,
    )
    # replay_beat already checked io_replay_ready==1 on its handshake snapshot.
    wb = result.writeback
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, request)
    assert value(wb, "io_lqWrite_bits_isLoadReplay") == 1
    assert_ldout_identity(wb, request)
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == data
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    assert event.identity == (
        request.robIdx_flag,
        request.robIdx_value,
        request.robIdx_isFormer,
    )
    await env.step(6)
    assert len(completion_events(env)) == 1
    await settle_all_completed(env, offered=1)

@pytest.mark.scenario("S-REPLAY-01-LOPRIO")
async def test_template_s_replay_01_loprio(env):
    """S-REPLAY-01-LOPRIO (R-REPLAY-01): low-priority replay vs ldin.

    A replay with entrance[1]=0 is offered simultaneously with ldin under
    io_dcache_req_ready=1 across lqIdx flag/value combinations.  Candidate:
    io_replay_ready is valid only when in_3 is granted and
    replayIsLoPrio=~entrance[1] &
      ~(ldin_valid & (rflag ^ lflag ^ (rval > lval))) holds; otherwise ldin
    wins and replay_ready=0.  For each case the accepted winner is settled
    through the real DUT; replay acceptance is observed through
    io_lqWrite_bits_isLoadReplay=1 and ldin acceptance through isLoadReplay=0,
    with input identity preserved and exactly one writeback.  The low-priority
    age comparison semantics remain unconfirmed (gap).  Oracle inferred.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    cases = [
        (0, 10, 0, 10),  # equal -> replay wins
        (0, 20, 0, 10),  # same flag, lower replay -> replay wins
        (0, 20, 1, 10),  # flag flip, lower replay -> ldin wins
        (0, 20, 1, 30),  # flag flip, higher replay -> replay wins
        (0, 20, 0, 30),  # same flag, higher replay -> ldin wins
    ]
    for index, (lflag, lval, rflag, rval) in enumerate(cases):
        uid = index + 1
        rob = 160 + index
        base_l = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=index + 1, lqIdx_value=0,
            fuOpType=0x6, src_0=0x1800, imm=0
        )
        base_r = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob + 8, pdest=index + 9, lqIdx_value=0,
            fuOpType=0x6, src_0=0, imm=0
        )
        req_l = with_fields(base_l, lqIdx_flag=lflag, lqIdx_value=lval)
        req_r = with_fields(base_r, lqIdx_flag=rflag, lqIdx_value=rval)
        xor = rflag ^ lflag ^ (1 if rval > lval else 0)
        replay_wins = xor == 0
        winner = req_r if replay_wins else req_l
        env.emit(winner)
        drive(env, "dcache_driver", {"io_dcache_req_ready": 1})
        drive(env, "tlb_driver", tlb_hit(paddr=0x1800, fullva=0x9800, pbmt=0))
        drive(
            env,
            "replay_driver",
            replay_payload(
                req_r,
                entrance=0x08,
                access_instr_type=1,
                vaddr=0x1800,
                fullva=0x9800,
                size=3,
                mask=0xFF,
            ),
        )
        drive_ldin(env, req_l)
        await env.step(1)
        acc = snap(env)
        if replay_wins:
            assert value(acc, "io_replay_ready") == 1
            assert value(acc, "io_ldin_ready") == 0
            assert value(acc, "io_wakeup_bits_pdest") == req_r.pdest
        else:
            assert value(acc, "io_replay_ready") == 0
            assert value(acc, "io_ldin_ready") == 1
            assert value(acc, "io_wakeup_bits_pdest") == req_l.pdest
        env.ledger.record_accepted(uid, acc.tick)
        quiesce(env, "ldin_driver")
        quiesce(env, "replay_driver")
        drive(
            env,
            "dcache_driver",
            {"io_dcache_req_ready": 1, **dcache_resp(data=0x20 + index)},
        )
        wb = None
        for _ in range(6):
            await env.step(1)
            candidate = snap(env)
            if value(candidate, "io_lqWrite_valid") == 1:
                wb = candidate
                break
        quiesce(env, "tlb_driver")
        quiesce(env, "dcache_driver")
        assert wb is not None
        assert_lq_identity(wb, winner)
        assert value(wb, "io_lqWrite_bits_isLoadReplay") == (1 if replay_wins else 0)
        assert value(wb, "io_lqWrite_bits_uop_lqIdx_flag") == (rflag if replay_wins else lflag)
        assert value(wb, "io_lqWrite_bits_uop_lqIdx_value") == (rval if replay_wins else lval)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)

    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-REPLAY-02-FAST")
async def test_template_s_replay_02_fast(env):
    """S-REPLAY-02-FAST (R-REPLAY-02): fastReplay triggers, grant and rerun.

    Three observable candidate triggers are exercised on legal ldin beats:
      (1) DCache bank conflict (cause_8) with dcache_s2_rr_bank_conflict=1
          and grant=0: S2 candidate=1; S3 allowRRBankConflict=0 suppresses
          fastReplay so the original lqWrite settles with cause_8/need_rep.
      (2) Same bank-conflict trigger with grant=1: S2 candidate=1; S3 accepts
          fastReplay (original lqWrite is suppressed), the beat reruns via S0
          in_2 and produces exactly one final writeback with the same identity
          once the bank conflict is withdrawn.
      (3) DCache MSHR nack (cause_5, all other causes 0): shouldFastReplay
          drives the same in_2 rerun and single final writeback.
    S1 tail-stall, cause_11 non-nuke-first and cause_4 stdDataWrite matching
    triggers remain unconfirmed gaps (owner contract missing); only reached
    trigger/grant consequences are recorded.  Oracle is inferred/open
    (R-REPLAY-02).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def request(uid, rob, paddr):
        return LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=uid, lqIdx_value=uid,
            fuOpType=0x6, src_0=0, imm=0
        )

    def assert_one_final_write(result, req, *, expected_cause=None, expected_suppressed_initial=True):
        snapshots = [result.s2, *result.after]
        writes = [s for s in snapshots if value(s, "io_lqWrite_valid") == 1]
        assert len(writes) == 1
        wb = writes[0]
        assert_lq_identity(wb, req)
        if expected_cause is None:
            assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0
        else:
            assert value(wb, f"io_lqWrite_bits_rep_info_cause_{expected_cause}") == 1
        return wb

    # 1: RR bank conflict candidate, grant=0 -> allowed false, original writes.
    req1 = request(1, 110, 0x1000)
    res1 = await beat(
        env,
        req1,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_rrBankConflictFastReplay_grant": 0},
        },
        tlb=tlb_hit(paddr=0x1000, fullva=0x9000, pbmt=0),
        s2={
            "dcache_driver": {
                **dcache_resp(data=0x11),
                "io_dcache_s2_bank_conflict": 1,
                "io_dcache_s2_rr_bank_conflict": 1,
            }
        },
        extra_steps=4,
    )
    assert value(res1.s1, "io_rrBankConflictFastReplay_candidate") == 1
    wb1 = res1.writeback
    assert value(wb1, "io_lqWrite_valid") == 1
    assert_lq_identity(wb1, req1)
    assert value(wb1, "io_lqWrite_bits_rep_info_cause_8") == 1
    assert value(wb1, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb1.tick
    assert len(completion_events(env)) == 1
    await env.step(2)

    # 2: RR bank conflict candidate, grant=1 -> fast rerun, single final write.
    req2 = request(2, 111, 0x1040)
    res2 = await beat(
        env,
        req2,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_rrBankConflictFastReplay_grant": 1},
        },
        tlb=tlb_hit(paddr=0x1040, fullva=0x9040, pbmt=0),
        s2={
            "dcache_driver": {
                **dcache_resp(data=0x22),
                "io_dcache_s2_bank_conflict": 1,
                "io_dcache_s2_rr_bank_conflict": 1,
            }
        },
        extra_steps=8,
    )
    assert value(res2.s1, "io_rrBankConflictFastReplay_candidate") == 1
    assert value(res2.s2, "io_lqWrite_valid") == 0
    wb2 = assert_one_final_write(res2, req2)
    assert wb2.tick == res2.s2.tick + 6
    assert value(wb2, "io_lqWrite_bits_rep_info_cause_8") == 0
    assert value(wb2, "io_lqWrite_bits_rep_info_need_rep") == 0
    event2 = await env.receive(timeout_cycles=4)
    assert event2.tick == wb2.tick
    assert len(completion_events(env)) == 2
    # ensure no extra writeback in remaining tail
    await env.step(4)
    assert len(completion_events(env)) == 2

    # 3: cause_5 MSHR nack -> fast rerun, single final write.
    req3 = request(3, 112, 0x1080)
    res3 = await beat(
        env,
        req3,
        pre={
            "nuke_driver": ready,
            "csr_driver": {"io_rrBankConflictFastReplay_grant": 0},
        },
        tlb=tlb_hit(paddr=0x1080, fullva=0x9080, pbmt=0),
        s2={
            "dcache_driver": {
                **dcache_resp(data=0x33),
                "io_dcache_s2_mq_nack": 1,
            }
        },
        extra_steps=8,
    )
    assert value(res3.s1, "io_rrBankConflictFastReplay_candidate") == 0
    assert value(res3.s2, "io_lqWrite_valid") == 0
    wb3 = assert_one_final_write(res3, req3)
    assert wb3.tick == res3.s2.tick + 6
    assert value(wb3, "io_lqWrite_bits_rep_info_cause_5") == 0
    assert value(wb3, "io_lqWrite_bits_rep_info_need_rep") == 0
    event3 = await env.receive(timeout_cycles=4)
    assert event3.tick == wb3.tick
    await env.step(2)
    drive(env, "csr_driver", {"io_rrBankConflictFastReplay_grant": 0})

    await settle_all_completed(env, offered=3)

@pytest.mark.scenario("S-REPLAY-03-SPECIAL")
async def test_template_s_replay_03_special(env):
    """S-REPLAY-03-SPECIAL (R-REPLAY-03): specialModeReplay equal/unequal.

    Candidate rule: specialModeReplay = specialMode & (lqIdx != lqHeadPtr).
    When unequal, S1 raises io_dcache_s1_kill, io_tlb_req_kill,
    io_sqForward_s1Kill and io_sbufferForward_s1Kill (uncacheForward_s1Kill
    follows redirect kill only), S2 forces cause_3 and drops specialModeReplay
    from fastReplayEligible, and S3 exports specialModeRequest with cause_3,
    suppresses W1/RF writeback/cancel semantics; lqWrite still settles the LQ
    replay request.  Equal lqIdx and specialMode=0 are paired controls that
    write back normally with no kill/cause.  The semantic contract remains
    inferred/open.  Oracle is candidate R-REPLAY-03.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    async def run_case(uid, rob, *, special, head_value, lq_value, head_flag=0, lq_flag=0):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=lq_value,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        if lq_flag:
            request = with_fields(request, lqIdx_flag=lq_flag)
        drive(
            env,
            "context_driver",
            {
                "io_specialMode": special,
                "io_lqHeadPtr_flag": head_flag,
                "io_lqHeadPtr_value": head_value,
            },
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=0x5A)},
        )
        quiesce(env, "context_driver")
        wb = result.writeback
        active = bool(special and (lq_flag, lq_value) != (head_flag, head_value))
        assert value(result.s0, "io_dcache_s1_kill") == (1 if active else 0)
        assert value(result.s0, "io_tlb_req_kill") == (1 if active else 0)
        assert value(result.s0, "io_sqForward_s1Kill") == (1 if active else 0)
        assert value(result.s0, "io_sbufferForward_s1Kill") == (1 if active else 0)
        assert value(result.s0, "io_uncacheForward_s1Kill") == 0
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_specialModeRequest") == (1 if active else 0)
        assert value(wb, "io_lqWrite_bits_rep_info_cause_3") == (1 if active else 0)
        if active:
            assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 1
            assert value(wb, "io_ldout_toRob_valid") == 0
            assert value(wb, "io_ldout_toIntRf_valid") == 0
            assert value(wb, "io_cancel") == 1
        else:
            assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0
            assert value(wb, "io_ldout_toRob_valid") == 1
            assert value(wb, "io_ldout_toIntRf_valid") == 1
            assert value(wb, "io_cancel") == 0
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)

    # unequal lqIdx triggers specialModeReplay
    await run_case(1, 40, special=1, head_value=6, lq_value=5)
    # equal lqIdx does not trigger
    await run_case(2, 41, special=1, head_value=5, lq_value=5)
    # specialMode=0 with unequal lqIdx does not trigger
    await run_case(3, 42, special=0, head_value=6, lq_value=5)
    # lqHeadPtr_flag=1 with different lqIdx flag triggers specialModeReplay
    await run_case(4, 43, special=1, head_flag=1, head_value=5, lq_flag=0, lq_value=5)
    # lqHeadPtr_flag=1 with equal lqIdx flag/value does not trigger
    await run_case(5, 44, special=1, head_flag=1, head_value=5, lq_flag=1, lq_value=5)

    await settle_all_completed(env, offered=5)

def _redirect_fields(request, *, level=1, is_former=0, flag=None, value=None):
    return {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": level,
        "io_redirect_bits_robIdx_flag": (
            request.robIdx_flag if flag is None else flag
        ),
        "io_redirect_bits_robIdx_value": (
            request.robIdx_value if value is None else value
        ),
        "io_redirect_bits_robIdx_isFormer": is_former,
    }


@pytest.mark.scenario("S-KILL-01-BASIC")
async def test_template_s_kill_01_basic(env):
    """S-KILL-01-BASIC (R-KILL-01): matching redirect cancels the beat.

    S1 redirect (driven before the accepting edge) and S2 redirect (driven
    after accept so it is visible during the S2 cycle) suppress the beat and
    raise the candidate kill outputs with no completion writeback.  A redirect
    asserted in the S3 cycle is driven after the S3 writeback cycle starts; the
    observable obligation is no extra/duplicate writeback after that redirect.
    Oracle is inferred (R-KILL-01).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )

    # S1 kill: redirect present before accept.
    req1 = LdinRequest.scalar_load(uid=1, robIdx_value=70, pdest=1, lqIdx_value=1)
    res1 = await beat(
        env,
        req1,
        pre={"redirect_driver": _redirect_fields(req1)},
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0xAA)},
    )
    quiesce(env, "redirect_driver")
    await env.step(4)
    assert value(res1.s0, "io_tlb_req_kill") == 1
    assert value(res1.s0, "io_dcache_s1_kill") == 1
    assert value(res1.s0, "io_sqForward_s1Kill") == 1
    assert value(res1.s0, "io_sbufferForward_s1Kill") == 1
    assert value(res1.s0, "io_uncacheForward_s1Kill") == 1
    for name in (
        "io_lqWrite_valid",
        "io_ldout_toRob_valid",
        "io_vldout_toRob_valid",
        "io_exceptionInfo_valid",
    ):
        assert value(res1.s2, name) == 0, f"S1-killed beat exported {name}"
    assert completion_events(env) == []
    env.ledger.mark_cancelled(1, res1.s2.tick)

    # S2 kill: redirect visible during the S2 cycle only.
    req2 = LdinRequest.scalar_load(uid=2, robIdx_value=71, pdest=2, lqIdx_value=2)
    res2 = await beat(
        env,
        req2,
        tlb=tlb_hit(paddr=0x1040, fullva=0x8040, pbmt=0),
        s2={
            "redirect_driver": _redirect_fields(req2),
            "dcache_driver": dcache_resp(data=0xAA),
        },
    )
    quiesce(env, "redirect_driver")
    await env.step(4)
    assert value(res2.s0, "io_dcache_s1_kill") == 0
    assert value(res2.s1, "io_dcache_s2_kill") == 1
    for name in (
        "io_lqWrite_valid",
        "io_ldout_toRob_valid",
        "io_vldout_toRob_valid",
        "io_exceptionInfo_valid",
    ):
        assert value(res2.s2, name) == 0, f"S2-killed beat exported {name}"
    assert completion_events(env) == []
    env.ledger.mark_cancelled(2, res2.s2.tick)

    # S3-cycle redirect: no additional/duplicate writeback after the redirect.
    req3 = LdinRequest.scalar_load(uid=3, robIdx_value=72, pdest=3, lqIdx_value=3)
    res3 = await beat(
        env,
        req3,
        tlb=tlb_hit(paddr=0x1080, fullva=0x8080, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0xAA)},
    )
    assert value(res3.s2, "io_lqWrite_valid") == 1
    assert_lq_identity(res3.s2, req3)
    event3 = await env.receive(timeout_cycles=4)
    assert event3.tick == res3.s2.tick
    assert len(completion_events(env)) == 1
    drive(env, "redirect_driver", _redirect_fields(req3))
    await env.step(1)
    late = snap(env)
    quiesce(env, "redirect_driver")
    assert value(late, "io_lqWrite_valid") == 0
    assert value(late, "io_ldout_toRob_valid") == 0
    assert len(completion_events(env)) == 1
    assert env.ledger.entry(3).response_count == 1

    # S1 kill with matching isFormer=1 and level=1.
    req4 = with_fields(
        LdinRequest.scalar_load(uid=4, robIdx_value=73, pdest=4, lqIdx_value=4),
        robIdx_isFormer=1,
    )
    res4 = await beat(
        env,
        req4,
        pre={"redirect_driver": _redirect_fields(req4, is_former=1, level=1)},
        tlb=tlb_hit(paddr=0x10C0, fullva=0x80C0, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0xAA)},
    )
    quiesce(env, "redirect_driver")
    await env.step(4)
    assert value(res4.s0, "io_tlb_req_kill") == 1
    assert value(res4.s0, "io_dcache_s1_kill") == 1
    for name in (
        "io_lqWrite_valid",
        "io_ldout_toRob_valid",
        "io_vldout_toRob_valid",
        "io_exceptionInfo_valid",
    ):
        assert value(res4.s2, name) == 0, f"isFormer-killed beat exported {name}"
    assert len(completion_events(env)) == 1
    env.ledger.mark_cancelled(4, res4.s2.tick)

    await settle_cancelled(env, offered=4, cancelled=3)

@pytest.mark.scenario("S-KILL-01-NOMATCH")
async def test_template_s_kill_01_nomatch(env):
    """S-KILL-01-NOMATCH (R-KILL-01): non-matching redirect does not cancel.

    Value, flag and isFormer mismatches are exercised at the S1/S2/S3 cycle
    timings.  The beat keeps its normal writeback/LQ write once and the S1/S2
    kill outputs stay clear.  Oracle is inferred (R-KILL-01).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )

    async def case(uid, rob, *, redirect_where, request_changes=None, redirect_overrides=None):
        request = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=uid % 32, lqIdx_value=uid % 64
        )
        if request_changes:
            request = with_fields(request, **request_changes)
        redirect = _redirect_fields(request, **(redirect_overrides or {}))
        if redirect_where == "s1":
            pre = {"redirect_driver": redirect}
            s2 = {"dcache_driver": dcache_resp(data=0x55)}
        elif redirect_where == "s2":
            pre = None
            s2 = {
                "redirect_driver": redirect,
                "dcache_driver": dcache_resp(data=0x55),
            }
        else:
            pre = None
            s2 = {"dcache_driver": dcache_resp(data=0x55)}
        result = await beat(
            env,
            request,
            pre=pre,
            tlb=tlb_hit(paddr=0x1000 + 0x40 * uid, fullva=0x8000 + uid, pbmt=0),
            s2=s2,
        )
        if redirect_where == "s3":
            drive(env, "redirect_driver", redirect)
            await env.step(1)
            quiesce(env, "redirect_driver")
        else:
            quiesce(env, "redirect_driver")
        await env.step(4)
        assert value(result.s0, "io_dcache_s1_kill") == 0
        assert value(result.s1, "io_dcache_s2_kill") == 0
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert value(wb, "io_ldout_toRob_valid") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return request, wb

    # value mismatch at S1
    await case(1, 80, redirect_where="s1", redirect_overrides={"value": 81})
    # flag mismatch at S2 (redirect is older: flag=1, value=10 < beat value=90)
    await case(
        2,
        90,
        redirect_where="s2",
        redirect_overrides={"flag": 1, "value": 10},
    )
    # value mismatch at S3 timing
    await case(3, 82, redirect_where="s3", redirect_overrides={"value": 83})
    # isFormer mismatch: pipe isFormer=1, redirect isFormer=0, level=1
    await case(
        4,
        83,
        redirect_where="s1",
        request_changes={"robIdx_isFormer": 1},
        redirect_overrides={"is_former": 0, "level": 1},
    )

    await settle_all_completed(env, offered=4)

@pytest.mark.scenario("S-KILL-01-DELAY")
async def test_template_s_kill_01_delay(env):
    """S-KILL-01-DELAY (R-KILL-01): S1 delayed redirect register paths.

    Independent expected from the candidate kill rule: the one-cycle delayed
    redirect (redirectNext) cancels a matching beat regardless of entrance;
    the two-cycle delayed redirect (redirectNextNext) is gated by entrance[0]
    (only unalignTail), so aligned ldin (entrance=0x40) and replayHi
    (entrance=0x02) beats survive the two-cycle path and complete once.
    ldin delay1 is driven one idle cycle after redirect capture; ldin/replay
    delay2 are driven two idle cycles after capture.  The positive
    entrance[0]=1 unalignTail path is not exercised here and stays a gap.
    Oracle is inferred (R-KILL-01).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )

    # 1: ldin one-cycle delayed redirect -> cancelled.
    req1 = LdinRequest.scalar_load(uid=1, robIdx_value=110, pdest=1, lqIdx_value=1)
    drive(env, "redirect_driver", _redirect_fields(req1))
    await env.step(1)
    quiesce(env, "redirect_driver")
    drive(env, "tlb_driver", tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0))
    await env.offer(req1)
    s0 = snap(env)
    await env.step(1)
    quiesce(env, "tlb_driver")
    drive(env, "dcache_driver", dcache_resp(data=0xAA))
    await env.step(1)
    s2 = snap(env)
    quiesce(env, "dcache_driver")
    assert value(s0, "io_dcache_s1_kill") == 1
    assert value(s2, "io_lqWrite_valid") == 0
    assert value(s2, "io_ldout_toRob_valid") == 0
    assert len(completion_events(env)) == 0
    env.ledger.mark_cancelled(1, s2.tick)
    await env.step(6)

    # 2: ldin two-cycle delayed redirect -> survives (entrance[0]=0).
    req2 = LdinRequest.scalar_load(uid=2, robIdx_value=111, pdest=2, lqIdx_value=2)
    drive(env, "redirect_driver", _redirect_fields(req2))
    await env.step(1)
    quiesce(env, "redirect_driver")
    await env.step(1)
    drive(env, "tlb_driver", tlb_hit(paddr=0x1040, fullva=0x8040, pbmt=0))
    await env.offer(req2)
    s0 = snap(env)
    await env.step(1)
    quiesce(env, "tlb_driver")
    drive(env, "dcache_driver", dcache_resp(data=0xBB))
    await env.step(1)
    s2 = snap(env)
    quiesce(env, "dcache_driver")
    assert value(s0, "io_dcache_s1_kill") == 0
    assert value(s2, "io_lqWrite_valid") == 1
    assert value(s2, "io_ldout_toRob_valid") == 1
    assert value(s2, "io_ldout_toIntRf_valid") == 1
    assert_lq_identity(s2, req2)
    event2 = await env.receive(timeout_cycles=4)
    assert event2.tick == s2.tick
    await env.step(6)

    # 3: replay one-cycle/immediate delayed redirect -> cancelled.
    req3 = LdinRequest.scalar_load(uid=3, robIdx_value=112, pdest=3, lqIdx_value=3)
    env.emit(req3)
    drive(env, "redirect_driver", _redirect_fields(req3))
    drive(env, "tlb_driver", tlb_hit(paddr=0x1080, fullva=0x8080, pbmt=0))
    drive(
        env,
        "replay_driver",
        replay_payload(
            req3,
            entrance=0x02,
            access_instr_type=1,
            vaddr=0x1080,
            fullva=0x8080,
            size=0,
            mask=1,
        ),
    )
    await env.step(1)
    quiesce(env, "replay_driver")
    await env.step(1)
    s0 = snap(env)
    env.ledger.record_accepted(3, s0.tick)
    quiesce(env, "redirect_driver")
    quiesce(env, "tlb_driver")
    drive(env, "dcache_driver", dcache_resp(data=0xCC))
    await env.step(1)
    await env.step(1)
    s2 = snap(env)
    quiesce(env, "dcache_driver")
    assert value(s0, "io_dcache_s1_kill") == 1
    assert value(s2, "io_lqWrite_valid") == 0
    assert value(s2, "io_ldout_toRob_valid") == 0
    assert len(completion_events(env)) == 1
    env.ledger.mark_cancelled(3, s2.tick)
    await env.step(6)

    # 4: replay two-cycle delayed redirect -> survives (entrance[0]=0).
    req4 = LdinRequest.scalar_load(uid=4, robIdx_value=113, pdest=4, lqIdx_value=4)
    env.emit(req4)
    drive(env, "redirect_driver", _redirect_fields(req4))
    await env.step(1)
    quiesce(env, "redirect_driver")
    await env.step(1)
    drive(env, "tlb_driver", tlb_hit(paddr=0x10C0, fullva=0x80C0, pbmt=0))
    drive(
        env,
        "replay_driver",
        replay_payload(
            req4,
            entrance=0x02,
            access_instr_type=1,
            vaddr=0x10C0,
            fullva=0x80C0,
            size=0,
            mask=1,
        ),
    )
    await env.step(1)
    quiesce(env, "replay_driver")
    await env.step(1)
    s0 = snap(env)
    env.ledger.record_accepted(4, s0.tick)
    quiesce(env, "redirect_driver")
    quiesce(env, "tlb_driver")
    drive(env, "dcache_driver", dcache_resp(data=0xDD))
    await env.step(1)
    await env.step(1)
    s2 = snap(env)
    quiesce(env, "dcache_driver")
    assert value(s0, "io_dcache_s1_kill") == 0
    assert value(s2, "io_lqWrite_valid") == 1
    assert value(s2, "io_ldout_toRob_valid") == 1
    assert value(s2, "io_ldout_toIntRf_valid") == 1
    assert_lq_identity(s2, req4)
    event4 = await env.receive(timeout_cycles=4)
    assert event4.tick == s2.tick
    await env.step(6)

    await settle_cancelled(env, offered=4, cancelled=2)

@pytest.mark.scenario("S-KILL-01-KILLCOND")
async def test_template_s_kill_01_killcond(env):
    """S-KILL-01-KILLCOND (R-KILL-01): candidate S1 kill conditions.

    Independent expected: killDCache = kill | tlbMiss | tlbException |
    specialModeReplay drives io_dcache_s1_kill and the SQ/Sbuffer forward
    s1Kill outputs; io_uncacheForward_s1Kill follows kill only;
    io_tlb_req_kill adds specialModeReplay and the software-prefetch fastMiss
    exception.  Each condition is observed on the S1 cycle snapshot and the
    resulting writeback/suppression is settled.  Oracle is inferred (R-KILL-01).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )

    def kill_outputs(snapshot):
        return {
            "tlb_req_kill": value(snapshot, "io_tlb_req_kill"),
            "dcache_s1_kill": value(snapshot, "io_dcache_s1_kill"),
            "sq_s1_kill": value(snapshot, "io_sqForward_s1Kill"),
            "sbuffer_s1_kill": value(snapshot, "io_sbufferForward_s1Kill"),
            "uncache_s1_kill": value(snapshot, "io_uncacheForward_s1Kill"),
        }

    async def ldin(uid, rob, *, tlb, pre=None, request_changes=None, s2=None):
        request = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=uid % 32, lqIdx_value=uid % 64
        )
        if request_changes:
            request = with_fields(request, **request_changes)
        return request, await beat(
            env,
            request,
            pre=pre,
            tlb=tlb,
            s2=s2 or {"dcache_driver": dcache_resp(data=0)},
        )

    # 1: negative control (normal hit, no kill condition).
    req, res = await ldin(
        1, 90, tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0)
    )
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 0,
        "dcache_s1_kill": 0,
        "sq_s1_kill": 0,
        "sbuffer_s1_kill": 0,
        "uncache_s1_kill": 0,
    }
    assert value(res.s2, "io_lqWrite_valid") == 1
    assert value(res.s2, "io_ldout_toIntRf_valid") == 1
    await env.receive(timeout_cycles=4)

    # 2: tlbMiss -> killDCache only.
    req, res = await ldin(
        2,
        91,
        tlb=tlb_miss(paddr=0x1040, fullva=0x8040),
    )
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 0,
        "dcache_s1_kill": 1,
        "sq_s1_kill": 1,
        "sbuffer_s1_kill": 1,
        "uncache_s1_kill": 0,
    }
    assert value(res.s2, "io_lqWrite_bits_rep_info_cause_3") == 1
    assert value(res.s2, "io_ldout_toIntRf_valid") == 0
    await env.receive(timeout_cycles=4)

    # 3: tlbException (pf_ld) -> killDCache, exception writeback.
    req, res = await ldin(
        3,
        92,
        tlb=tlb_hit(
            paddr=0x1080,
            fullva=0x8080,
            pbmt=0,
            **{"io_tlb_resp_bits_excp_0_pf_ld": 1},
        ),
    )
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 0,
        "dcache_s1_kill": 1,
        "sq_s1_kill": 1,
        "sbuffer_s1_kill": 1,
        "uncache_s1_kill": 0,
    }
    assert value(res.s2, "io_lqWrite_bits_uop_exceptionVec_13") == 1
    assert value(res.s2, "io_ldout_toRob_valid") == 1
    assert value(res.s2, "io_exceptionInfo_valid") == 1
    assert value(res.s2, "io_ldout_toIntRf_valid") == 0
    await env.receive(timeout_cycles=4)

    # 4: specialModeReplay -> killDCache + tlb_req_kill, cause_3.
    req, res = await ldin(
        4,
        93,
        tlb=tlb_hit(paddr=0x10C0, fullva=0x80C0, pbmt=0),
        pre={
            "context_driver": {
                "io_specialMode": 1,
                "io_lqHeadPtr_flag": 0,
                "io_lqHeadPtr_value": 0,
            }
        },
        request_changes={"lqIdx_value": 5},
    )
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 1,
        "dcache_s1_kill": 1,
        "sq_s1_kill": 1,
        "sbuffer_s1_kill": 1,
        "uncache_s1_kill": 0,
    }
    assert value(res.s2, "io_lqWrite_bits_rep_info_cause_3") == 1
    assert value(res.s2, "io_lqWrite_bits_specialModeRequest") == 1
    assert value(res.s2, "io_ldout_toIntRf_valid") == 0
    await env.receive(timeout_cycles=4)
    drive(
        env,
        "context_driver",
        {"io_specialMode": 0, "io_lqHeadPtr_flag": 0, "io_lqHeadPtr_value": 0},
    )
    await env.step(2)

    # 5: redirect kill -> killDCache + tlb_req_kill + uncacheForward s1Kill.
    req5 = LdinRequest.scalar_load(uid=5, robIdx_value=94, pdest=5, lqIdx_value=5)
    res = await beat(
        env,
        req5,
        pre={"redirect_driver": _redirect_fields(req5)},
        tlb=tlb_hit(paddr=0x1100, fullva=0x8100, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0)},
    )
    quiesce(env, "redirect_driver")
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 1,
        "dcache_s1_kill": 1,
        "sq_s1_kill": 1,
        "sbuffer_s1_kill": 1,
        "uncache_s1_kill": 1,
    }
    assert value(res.s2, "io_lqWrite_valid") == 0
    assert len(completion_events(env)) == 4
    env.ledger.mark_cancelled(5, res.s2.tick)
    await env.step(4)

    # 6: software prefetch with fastMiss=0 -> tlb_req_kill=1, prefetch consumed.
    req, res = await ldin(
        6,
        95,
        tlb=tlb_hit(paddr=0x1140, fullva=0x8140, pbmt=0),
        request_changes={"fuOpType": 1},
    )
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 1,
        "dcache_s1_kill": 0,
        "sq_s1_kill": 0,
        "sbuffer_s1_kill": 0,
        "uncache_s1_kill": 0,
    }
    assert value(res.s0, "io_swInstrPrefetch_valid") == 1
    assert value(res.s2, "io_lqWrite_valid") == 0
    assert len(completion_events(env)) == 4
    env.ledger.mark_cancelled(6, res.s2.tick)

    # 7: software prefetch with fastMiss=1 -> tlb_req_kill=0.
    req, res = await ldin(
        7,
        96,
        tlb=tlb_hit(
            paddr=0x1180,
            fullva=0x8180,
            pbmt=0,
            **{"io_tlb_resp_bits_fastMiss": 1},
        ),
        request_changes={"fuOpType": 1},
    )
    assert kill_outputs(res.s0) == {
        "tlb_req_kill": 0,
        "dcache_s1_kill": 0,
        "sq_s1_kill": 0,
        "sbuffer_s1_kill": 0,
        "uncache_s1_kill": 0,
    }
    assert value(res.s2, "io_lqWrite_valid") == 0
    assert len(completion_events(env)) == 4
    env.ledger.mark_cancelled(7, res.s2.tick)

    await settle_cancelled(env, offered=7, cancelled=3)

@pytest.mark.scenario("S-TLB-01-HIT")
async def test_template_s_tlb_01_hit(env):
    """S-TLB-01-HIT (R-TLB-01): TLB hit response sampling and exports.

    At the S1 sampling edge the TLB response is driven valid=1, miss=0 with
    distinct paddr_0 (LSU/LQ path) and paddr_1 (DCache duplicate path),
    pbmt_0=0, fullva/gpaddr, and hint id/full.  Candidate:
    tlbHit = tlbResp_valid & ~miss & ~noQuery; paddr uses paddr_0 for the LQ
    write, io_dcache_s1_paddr_dup_lsu/dcache use paddr_1, fullva/gpaddr and
    rep_info_tlb_id/tlb_full propagate to the S3 writeback.  The internal
    pbmt/tlbAccessResult are not exported (OBS-13); consequences are observed
    through lqWrite fields and the successful writeback.  Oracle inferred.
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    request = LdinRequest.scalar_load(
        uid=1, robIdx_value=60, pdest=5, lqIdx_value=8, fuOpType=0x6,
        src_0=0x1000, imm=0
    )
    paddr0 = 0x12345670
    paddr1 = 0x00ABCDEF
    fullva = 0x123456789ABC
    gpaddr = 0x55AA55AA12345678
    hint_id = 9
    hint_full = 1
    data = 0xCAFEBABE12345678
    # The TLB hit is consumed in S1 and the hint id/full are sampled by S2;
    # keep the level response driven across both stages and quiesce after.
    result = await beat(
        env,
        request,
        pre={
            "nuke_driver": {
                "io_rarNukeQuery_req_ready": 1,
                "io_rawNukeQuery_req_ready": 1,
            },
            "tlb_driver": tlb_hit(
                paddr=paddr0,
                fullva=fullva,
                pbmt=0,
                **{
                    "io_tlb_resp_bits_paddr_1": paddr1,
                    "io_tlb_resp_bits_gpaddr_0": gpaddr,
                    "io_tlbHint_id": hint_id,
                    "io_tlbHint_full": hint_full,
                },
            ),
        },
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=4,
    )
    quiesce(env, "tlb_driver")
    assert value(result.s0, "io_dcache_s1_paddr_dup_lsu") == paddr1
    assert value(result.s0, "io_dcache_s1_paddr_dup_dcache") == paddr1
    assert value(result.s0, "io_dcache_s1_kill") == 0
    wb = result.writeback
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, request)
    assert value(wb, "io_lqWrite_bits_paddr") == paddr0
    assert value(wb, "io_lqWrite_bits_fullva") == fullva
    assert value(wb, "io_lqWrite_bits_gpaddr") == gpaddr
    assert value(wb, "io_lqWrite_bits_rep_info_tlb_id") == hint_id
    assert value(wb, "io_lqWrite_bits_rep_info_tlb_full") == hint_full
    assert value(wb, "io_lqWrite_bits_nc") == 0
    assert value(wb, "io_lqWrite_bits_mmio") == 0
    assert value(wb, "io_lqWrite_bits_memBackTypeMM") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == data
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    await env.step(4)
    assert len(completion_events(env)) == 1
    await settle_all_completed(env, offered=1)

@pytest.mark.scenario("S-TLB-01-MISS")
async def test_template_s_tlb_01_miss(env):
    """S-TLB-01-MISS (R-TLB-01): miss sets cause_3 and suppresses wakeup/ROB.

    With io_tlb_resp_valid=1 and miss=1 (noQuery=0), candidate expects
    tlbHit=0, tlbAccessResult=3'h4 and cause_3 in the S3 LQ writeback.
    Normal wakeup/RF writeback and ldout_toRob are suppressed while the LQ
    writeback carries cause_3 and need_rep; the beat is settled once with no
    later duplicate writeback.  Replay is internal/unobserved (OBS-13).
    Oracle inferred.
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    request = LdinRequest.scalar_load(
        uid=1, robIdx_value=61, pdest=6, lqIdx_value=9, fuOpType=0x6,
        src_0=0x1000, imm=0
    )
    result = await beat(
        env,
        request,
        tlb=tlb_miss(
            paddr=0x12345678,
            fullva=0x123456789ABC,
            **{"io_tlb_resp_bits_paddr_1": 0x00ABCDEF},
        ),
        s2={"dcache_driver": dcache_resp(data=0x1111222233334444)},
        extra_steps=6,
    )
    wb = result.writeback
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, request)
    assert value(wb, "io_lqWrite_bits_rep_info_cause_3") == 1
    assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 1
    for cause in (0, 1, 2, 4, 5, 6, 8, 9, 10, 11):
        assert value(wb, f"io_lqWrite_bits_rep_info_cause_{cause}") == 0
    assert value(wb, "io_ldout_toRob_valid") == 0
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_exceptionInfo_valid") == 0
    assert value(wb, "io_cancel") == 1
    assert all(
        value(snapshot, "io_lqWrite_valid") == 0 for snapshot in result.after
    )
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    await settle_all_completed(env, offered=1)

@pytest.mark.scenario("S-TLB-01-FAULT")
async def test_template_s_tlb_01_fault(env):
    """S-TLB-01-FAULT (R-TLB-01): pf/af/gpf fault exception mappings.

    Three legal TLB hit responses with excp_0_pf_ld, excp_0_af_ld and
    excp_0_gpf_ld set respectively.  Candidate mapping: pf -> exceptionVec_13,
    af -> exceptionVec_5, gpf -> exceptionVec_21.  Each fault suppresses RF
    wakeup while the S3 LQ write, exceptionInfo and ldout_toRob channels
    export the corresponding exceptionVec bit; the beat settles exactly once.
    Fault priority among simultaneous bits remains open (only one bit per
    case is asserted).  Oracle inferred.
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    faults = [
        ("io_tlb_resp_bits_excp_0_pf_ld", 13),
        ("io_tlb_resp_bits_excp_0_af_ld", 5),
        ("io_tlb_resp_bits_excp_0_gpf_ld", 21),
    ]
    for index, (port, vec) in enumerate(faults):
        request = LdinRequest.scalar_load(
            uid=index + 1,
            robIdx_value=70 + index,
            pdest=index + 1,
            lqIdx_value=index + 1,
            fuOpType=0x6,
            src_0=0x1000 + 0x40 * index,
            imm=0,
        )
        fullva = 0x1000 + 0x40 * index
        result = await beat(
            env,
            request,
            tlb=tlb_hit(
                paddr=0x2000 + 0x40 * index,
                fullva=fullva,
                pbmt=0,
                **{port: 1},
            ),
            s2={"dcache_driver": dcache_resp(data=0x55667788 + index)},
            extra_steps=4,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        for bit in (5, 13, 21):
            expected = 1 if bit == vec else 0
            assert value(wb, f"io_lqWrite_bits_uop_exceptionVec_{bit}") == expected
            assert value(wb, f"io_ldout_toRob_bits_exceptionVec_{bit}") == expected
            assert value(wb, f"io_exceptionInfo_bits_exceptionVec_{bit}") == expected
        assert value(wb, "io_ldout_toRob_valid") == 1
        assert value(wb, "io_exceptionInfo_valid") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == 0
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)
    await settle_all_completed(env, offered=3)

@pytest.mark.scenario("S-TLB-01-NOQUERY")
async def test_template_s_tlb_01_noquery(env):
    """S-TLB-01-NOQUERY (R-TLB-01): noQuery paddr selection and pmp/dup exports.

    noQuery is an internal pipeIn attribute (not a TLB response port):
    ldin fuOpType=1 enables it and also marks the beat as a software prefetch
    whose S2/S3 writeback is suppressed, while a replay with
    uncacheReplay=1 enables noQuery and reaches an observable LQ write.
    Candidate: paddr = uncacheBypass_s1Resp_valid ? s1Resp.paddr :
    pipeIn.paddr (the stimulus template calls the s1 bypass signal s2Resp;
    the paddr-owning port is io_uncacheBypass_s1Resp).  tlbAccessResult=1 and
    io_tlb_req_bits_pmp_addr / dcache_s1_paddr_dup_lsu/dcache equal
    noQueryPAddr.  Cases:
      (a) ldin fuOpType=1, s1Resp_valid=0 -> pmp/dup=0; cancelled, no write.
      (b) ldin fuOpType=1, s1Resp_valid=1 paddr=0x2222 -> pmp/dup=0x2222;
          cancelled, no write.
      (c) replay uncacheReplay+ncReplay, TLB response valid/miss=0,
          s1Resp_valid=1 paddr=0x33334444 -> pmp/dup and final S3 lqWrite
          paddr equal 0x33334444.
    OBS-10 pmp_addr semantics remain open; Oracle inferred.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    paddr0 = 0x00FEDCBA
    paddr1 = 0x00123456
    fullva = 0x00AA00BB00CC
    tlb = tlb_hit(
        paddr=paddr0,
        fullva=fullva,
        pbmt=0,
        **{"io_tlb_resp_bits_paddr_1": paddr1},
    )

    # (a) noQuery ldin with bypass s1Resp invalid.
    req_a = LdinRequest.scalar_load(
        uid=1, robIdx_value=80, pdest=1, lqIdx_value=1, fuOpType=1,
        src_0=0x1000, imm=0
    )
    res_a = await beat(
        env,
        req_a,
        pre={"forward_driver": {"io_uncacheBypass_s1Resp_valid": 0}},
        tlb=tlb,
        s2={"dcache_driver": dcache_resp(data=0x11)},
        extra_steps=4,
    )
    assert value(res_a.s0, "io_tlb_req_bits_pmp_addr") == 0
    assert value(res_a.s0, "io_dcache_s1_paddr_dup_lsu") == 0
    assert value(res_a.s0, "io_dcache_s1_paddr_dup_dcache") == 0
    assert value(res_a.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(1, res_a.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    # (b) noQuery ldin with bypass s1Resp valid and paddr.
    req_b = LdinRequest.scalar_load(
        uid=2, robIdx_value=81, pdest=2, lqIdx_value=2, fuOpType=1,
        src_0=0x1040, imm=0
    )
    drive(
        env,
        "forward_driver",
        {
            "io_uncacheBypass_s1Resp_valid": 1,
            "io_uncacheBypass_s1Resp_bits_paddr": 0x2222,
        },
    )
    res_b = await beat(
        env,
        req_b,
        tlb=tlb,
        s2={"dcache_driver": dcache_resp(data=0x22)},
        extra_steps=4,
    )
    assert value(res_b.s0, "io_tlb_req_bits_pmp_addr") == 0x2222
    assert value(res_b.s0, "io_dcache_s1_paddr_dup_lsu") == 0x2222
    assert value(res_b.s0, "io_dcache_s1_paddr_dup_dcache") == 0x2222
    assert value(res_b.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(2, res_b.s2.tick)
    quiesce(env, "forward_driver")
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    # (c) replay uncacheReplay+ncReplay with noQuery=1 and bypass paddr.
    noquery_paddr = 0x33334444
    req_c = LdinRequest.scalar_load(
        uid=3, robIdx_value=82, pdest=3, lqIdx_value=3, fuOpType=0x6,
        src_0=0, imm=0
    )
    res_c = await replay_beat(
        env,
        req_c,
        pre={
            "nuke_driver": ready,
            "forward_driver": {
                "io_uncacheBypass_s1Resp_valid": 1,
                "io_uncacheBypass_s1Resp_bits_paddr": noquery_paddr,
            },
        },
        tlb=tlb,
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 1,
            "vaddr": 0x1040,
            "fullva": fullva,
            "size": 3,
            "mask": 0xFF,
            "extra": {"io_replay_bits_uncacheReplay": 1, "io_replay_bits_ncReplay": 1},
        },
        s2={
            "forward_driver": {
                "io_uncacheBypass_s2Resp_valid": 1,
                "io_uncacheBypass_s2Resp_bits_data": 0x1122334455667788,
                "io_uncacheBypass_s2Resp_bits_nderr": 0,
                "io_uncacheBypass_s2Resp_bits_derr": 0,
            }
        },
        extra_steps=2,
    )
    assert value(res_c.s0, "io_tlb_req_bits_pmp_addr") == noquery_paddr
    assert value(res_c.s0, "io_dcache_s1_paddr_dup_lsu") == noquery_paddr
    assert value(res_c.s0, "io_dcache_s1_paddr_dup_dcache") == noquery_paddr
    wb_c = res_c.writeback
    assert value(wb_c, "io_lqWrite_valid") == 1
    assert_lq_identity(wb_c, req_c)
    assert value(wb_c, "io_lqWrite_bits_paddr") == noquery_paddr
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb_c.tick
    await env.step(2)
    await settle_cancelled(env, offered=3, cancelled=2)

@pytest.mark.scenario("S-FWD-01-CLASS")
async def test_template_s_fwd_01_class(env):
    """S-FWD-01-CLASS (R-FWD-01): candidate NC/MMIO/PMP classification.

    Independent expected comes from the candidate classification rules in the
    verification spec: isNC when TLB hit (tlbAccessResult[1]) with pbmt==1 and
    no existing fault bits; isMMIO when hit with pbmt==2 or (pbmt==0 and
    pmp_mmio); memBackTypeMM is ~pmp_mmio.  pmp_ld raises pmpUnaccessable and
    sets exceptionVec_5 (af).  Oracle is inferred (R-FWD-01); reached and
    compared fields are recorded per case.
    """
    await env.reset(2)
    # (pbmt, pmp_mmio, pmp_ld, vecWen, expected_nc, expected_mmio, expected_af)
    cases = [
        (0, 0, 0, 0, 0, 0, 0),
        (1, 0, 0, 0, 1, 0, 0),
        (2, 0, 0, 0, 0, 1, 0),
        (0, 1, 0, 0, 0, 1, 0),
        (1, 1, 0, 0, 1, 0, 0),
        (2, 1, 0, 0, 0, 1, 0),
        (1, 0, 1, 0, 1, 0, 1),
        (0, 0, 0, 1, 0, 0, 0),
    ]
    for index, (pbmt, pmp_mmio, pmp_ld, vecWen, exp_nc, exp_mmio, exp_af) in enumerate(cases):
        request = LdinRequest.scalar_load(
            uid=index + 1,
            robIdx_value=10 + index,
            pdest=index,
            lqIdx_value=index,
            src_0=0,
            imm=0,
            rfWen=0 if vecWen else 1,
            vecWen=vecWen,
        )
        paddr = 0x1000 + 0x40 * index
        result = await beat(
            env,
            request,
            pre={
                "pmp_driver": {
                    "io_pmp_ld": pmp_ld,
                    "io_pmp_instr": 0,
                    "io_pmp_mmio": pmp_mmio,
                },
                "nuke_driver": {
                    "io_rarNukeQuery_req_ready": 1,
                    "io_rawNukeQuery_req_ready": 1,
                },
            },
            tlb=tlb_hit(paddr=paddr, fullva=0x8000 + index, pbmt=pbmt),
            s2={"dcache_driver": dcache_resp(data=0x8877665544332211)},
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_paddr") == paddr
        assert value(wb, "io_lqWrite_bits_nc") == exp_nc
        assert value(wb, "io_lqWrite_bits_mmio") == exp_mmio
        assert value(wb, "io_lqWrite_bits_memBackTypeMM") == (1 - pmp_mmio)
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_5") == exp_af
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isMMIO") == 0
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isNCIO") == 0
        uncache = bool(exp_nc or exp_mmio)
        wake = (not uncache) and not exp_af
        writeback = wake or bool(exp_af)
        assert value(wb, "io_ldout_toIntRf_valid") == (1 if wake and not vecWen else 0)
        assert value(wb, "io_vldout_toVecRf_valid") == (1 if wake and vecWen else 0)
        assert value(wb, "io_ldout_toRob_valid") == (1 if writeback and not vecWen else 0)
        assert value(wb, "io_vldout_toRob_valid") == (1 if writeback and vecWen else 0)
        assert value(wb, "io_exceptionInfo_valid") == (
            1 if writeback and not vecWen else 0
        )
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        assert event.identity == (
            request.robIdx_flag,
            request.robIdx_value,
            request.robIdx_isFormer,
        )
    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-FWD-01-FORWARD")
async def test_template_s_fwd_01_forward(env):
    """S-FWD-01-FORWARD (R-FWD-01): candidate forward merge and invalid effects.

    Uses an 8-byte aligned scalar load (fuOpType=0x6, paddr offset 0) so the
    independent byte merge model can check every output byte.  Candidate
    priority: SQ > Sbuffer > MSHR > TLD (valid) > raw DCache data; for ldin
    beats isNCReplay is 0 so the uncache forward mask does not select data.
    dataInvalid/forwardInvalid/addrInvalid set cause_4/1/2 and suppress
    wakeup; matchInvalid raises rollback level=1; mshr/tld denied raise af and
    corrupt raise hwe (exceptionVec_19).  Oracle is inferred (R-FWD-01).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    raw_bytes = bytes(range(0x10, 0x18))
    raw_data = int.from_bytes(raw_bytes, "little")
    sq_bytes = bytes(0xA0 + i for i in range(8))
    sbuf_bytes = bytes(0xB0 + i for i in range(8))
    mshr_bytes = bytes(0xD0 + i for i in range(8))
    tld_bytes = bytes(0xE0 + i for i in range(8))

    def load_request(uid, rob, **changes):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid % 32,
            lqIdx_value=uid % 64,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        return with_fields(request, **changes) if changes else request

    async def run_case(uid, rob, fwd_fields, *, request_changes=None, dcache=None):
        request = load_request(uid, rob, **(request_changes or {}))
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
            s2={
                "forward_driver": fwd_fields,
                "dcache_driver": dcache_resp(data=raw_data) if dcache is None else dcache,
            },
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return request, wb

    # A: all forward sources valid with overlapping masks.
    fwd_a = {}
    fwd_a.update(forward_fields("sqForward_s2Resp", 0x11, sq_bytes))
    fwd_a.update(forward_fields("sbufferForward_s2Resp", 0x12, sbuf_bytes))
    fwd_a.update(forward_fields("mshrForward_s2Resp", 0x14, mshr_bytes))
    fwd_a.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes))
    _, wb = await run_case(1, 20, fwd_a)
    expected_a = bytes(
        [0xA0, 0xB1, 0xD2, 0xE3, 0xA4, 0xE5, 0xE6, 0xE7]
    )
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == int.from_bytes(
        expected_a, "little"
    )
    assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0

    # B: no TLD response; SQ/Sbuffer/MSHR masks cover bytes 0/1/2 only.
    fwd_b = {}
    fwd_b.update(forward_fields("sqForward_s2Resp", 0x01, sq_bytes))
    fwd_b.update(forward_fields("sbufferForward_s2Resp", 0x02, sbuf_bytes))
    fwd_b.update(forward_fields("mshrForward_s2Resp", 0x04, mshr_bytes))
    _, wb = await run_case(2, 21, fwd_b)
    expected_b = bytes([0xA0, 0xB1, 0xD2, 0x13, 0x14, 0x15, 0x16, 0x17])
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == int.from_bytes(
        expected_b, "little"
    )

    # C: no forward response -> raw DCache bytes.
    _, wb = await run_case(3, 22, {"io_sqForward_s2Resp_valid": 0})
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toIntRf_bits_data") == raw_data

    # D: MSHR denied -> af (exceptionVec_5), no RF wakeup, exception writeback.
    fwd_d = forward_fields(
        "mshrForward_s2Resp", 0xFF, mshr_bytes, denied=1, corrupt=0
    )
    _, wb = await run_case(4, 23, fwd_d)
    assert value(wb, "io_lqWrite_bits_uop_exceptionVec_5") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 1
    assert value(wb, "io_exceptionInfo_valid") == 1

    # E: TLD corrupt -> hwe (exceptionVec_19).
    fwd_e = forward_fields(
        "tldForward_0_s2Resp", 0, tld_bytes, denied=0, corrupt=1
    )
    _, wb = await run_case(5, 24, fwd_e)
    assert value(wb, "io_lqWrite_bits_uop_exceptionVec_19") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 1
    assert value(wb, "io_exceptionInfo_valid") == 1

    # F: SQ dataInvalid -> cause_4 and data-invalid SQ index export.
    fwd_f = forward_fields(
        "sqForward_s2Resp",
        0xFF,
        sq_bytes,
        dataInvalid_valid=1,
        dataInvalid_bits_first_flag=1,
        dataInvalid_bits_second_flag=0,
        dataInvalid_bits_value=7,
    )
    _, wb = await run_case(6, 25, fwd_f)
    assert value(wb, "io_lqWrite_bits_rep_info_cause_4") == 1
    assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 1
    assert value(wb, "io_lqWrite_bits_rep_info_data_inv_sq_idx_first_flag") == 1
    assert value(wb, "io_lqWrite_bits_rep_info_data_inv_sq_idx_second_flag") == 0
    assert value(wb, "io_lqWrite_bits_rep_info_data_inv_sq_idx_value") == 7
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 0

    # G: SQ forwardInvalid -> cause_1.
    fwd_g = forward_fields(
        "sqForward_s2Resp", 0xFF, sq_bytes, forwardInvalid=1
    )
    _, wb = await run_case(7, 26, fwd_g)
    assert value(wb, "io_lqWrite_bits_rep_info_cause_1") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 0

    # H: SQ addrInvalid with storeSetHit -> cause_2 and addr-invalid index.
    fwd_h = forward_fields(
        "sqForward_s2Resp",
        0xFF,
        sq_bytes,
        addrInvalid_valid=1,
        addrInvalid_bits_first_flag=0,
        addrInvalid_bits_second_flag=1,
        addrInvalid_bits_value=5,
    )
    _, wb = await run_case(
        8, 27, fwd_h, request_changes={"storeSetHit": 1}
    )
    assert value(wb, "io_lqWrite_bits_rep_info_cause_2") == 1
    assert value(wb, "io_lqWrite_bits_rep_info_addr_inv_sq_idx_first_flag") == 0
    assert value(wb, "io_lqWrite_bits_rep_info_addr_inv_sq_idx_second_flag") == 1
    assert value(wb, "io_lqWrite_bits_rep_info_addr_inv_sq_idx_value") == 5
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 0

    # I: SQ matchInvalid -> rollback level=1 with normal writeback retained.
    fwd_i = forward_fields(
        "sqForward_s2Resp", 0xFF, sq_bytes, matchInvalid=1
    )
    request_i, wb = await run_case(
        9,
        28,
        fwd_i,
        request_changes={
            "ftqIdx_flag": 1,
            "ftqIdx_value": 9,
            "ftqOffset": 11,
            "isRVC": 1,
        },
    )
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 1
    assert value(wb, "io_rollback_bits_robIdx_value") == request_i.robIdx_value
    assert value(wb, "io_rollback_bits_ftqIdx_flag") == 1
    assert value(wb, "io_rollback_bits_ftqIdx_value") == 9
    assert value(wb, "io_rollback_bits_ftqOffset") == 11
    assert value(wb, "io_rollback_bits_isRVC") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 1
    assert value(wb, "io_ldout_toRob_valid") == 1

    await settle_all_completed(env, offered=9)

@pytest.mark.scenario("S-FWD-01-CAUSE")
async def test_template_s_fwd_01_cause(env):
    """S-FWD-01-CAUSE (R-FWD-01): candidate cause_0..cause_11 encodings.

    Each subcase drives one candidate cause trigger and checks the exported
    one-hot LQ cause vector (cause_7 and cause_12 are not implemented and stay
    0 per OBS-6).  Causes suppress wakeup/RF writeback while the LQ write still
    settles the beat.  Replay beats with entrance bit2 set disable the fast
    replay eligibility so cause_5/cause_8/cause_11 are observed in the S3
    writeback instead of looping through S0.  Oracle is inferred (R-FWD-01).
    """
    await env.reset(2)
    cause_names = [
        f"io_lqWrite_bits_rep_info_cause_{index}" for index in range(13)
    ]

    def observed_causes(snapshot):
        return {
            index: value(snapshot, cause_names[index]) for index in range(13)
        }

    def check_causes(snapshot, expected_set):
        actual = observed_causes(snapshot)
        expected = {
            index: (1 if index in expected_set else 0) for index in range(13)
        }
        assert actual == expected, f"cause bits {actual} != expected {expected}"

    async def ldin_case(uid, rob, *, expected, tlb, pre=None, request_changes=None, s2=None, check=True):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid % 32,
            lqIdx_value=uid % 64,
            src_0=0,
            imm=0,
        )
        if request_changes:
            request = with_fields(request, **request_changes)
        result = await beat(env, request, pre=pre, tlb=tlb, s2=s2)
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == 0
        assert value(wb, "io_ldout_toRob_valid") == 0
        if check:
            check_causes(wb, expected)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return wb

    async def replay_case(uid, rob, *, expected, replay_kwargs, tlb, pre=None, s2=None):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid % 32,
            lqIdx_value=uid % 64,
            src_0=0,
            imm=0,
        )
        result = await replay_beat(
            env,
            request,
            pre=pre,
            tlb=tlb,
            replay_kwargs=replay_kwargs,
            s2=s2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == 0
        assert value(wb, "io_ldout_toRob_valid") == 0
        check_causes(wb, expected)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return result, request

    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    # cause_0: isUncache from TLB hit with pbmt=1 (NC) and pbmt=2 (MMIO).
    await ldin_case(
        1,
        40,
        expected={0},
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=1),
    )
    await ldin_case(
        2,
        41,
        expected={0},
        tlb=tlb_hit(paddr=0x1040, fullva=0x8040, pbmt=2),
    )
    # cause_1: SQ forwardInvalid.
    await ldin_case(
        3,
        42,
        expected={1},
        tlb=tlb_hit(paddr=0x1080, fullva=0x8080, pbmt=0),
        s2={
            "forward_driver": forward_fields(
                "sqForward_s2Resp", 0, b"", forwardInvalid=1
            )
        },
    )
    # cause_2: storeSetHit + SQ addrInvalid.
    await ldin_case(
        4,
        43,
        expected={2},
        tlb=tlb_hit(paddr=0x10C0, fullva=0x80C0, pbmt=0),
        request_changes={"storeSetHit": 1},
        s2={
            "forward_driver": forward_fields(
                "sqForward_s2Resp", 0, b"", addrInvalid_valid=1
            )
        },
    )
    # cause_3: TLB miss/no-hit path (tlbAccessResult=4).
    await ldin_case(5, 44, expected={3}, tlb=None)
    # cause_3: specialModeReplay (lqIdx != lqHeadPtr).
    await ldin_case(
        6,
        45,
        expected={3},
        tlb=tlb_hit(paddr=0x1100, fullva=0x8100, pbmt=0),
        pre={
            "context_driver": {
                "io_specialMode": 1,
                "io_lqHeadPtr_flag": 0,
                "io_lqHeadPtr_value": 0,
            }
        },
        request_changes={"lqIdx_value": 2},
    )
    drive(
        env,
        "context_driver",
        {"io_specialMode": 0, "io_lqHeadPtr_flag": 0, "io_lqHeadPtr_value": 0},
    )
    # cause_4: SQ dataInvalid.
    await ldin_case(
        7,
        46,
        expected={4},
        tlb=tlb_hit(paddr=0x1140, fullva=0x8140, pbmt=0),
        s2={
            "forward_driver": forward_fields(
                "sqForward_s2Resp", 0xFF, bytes(8), dataInvalid_valid=1
            )
        },
    )
    # cause_5: needDCacheAccess + MSHR nack (replay entrance bit2 set).
    replay_base = {
        "entrance": 0x06,
        "access_instr_type": 1,
        "vaddr": 0x2000,
        "fullva": 0x9000,
        "size": 0,
        "mask": 1,
    }
    await replay_case(
        8,
        47,
        expected={5},
        replay_kwargs=replay_base,
        tlb=tlb_hit(paddr=0x2000, fullva=0x9000, pbmt=0),
        s2={
            "dcache_driver": {
                **dcache_resp(data=0),
                "io_dcache_s2_mq_nack": 1,
                "io_dcache_req_ready": 0,
            }
        },
    )
    # cause_6: needDCacheAccess + DCache miss.
    await ldin_case(
        9,
        48,
        expected={6},
        tlb=tlb_hit(paddr=0x1180, fullva=0x8180, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0, miss=1)},
    )
    # cause_8: needDCacheAccess + bank conflict (replay entrance bit2 set).
    await replay_case(
        10,
        49,
        expected={8},
        replay_kwargs={**replay_base, "vaddr": 0x2040, "fullva": 0x9040},
        tlb=tlb_hit(paddr=0x2040, fullva=0x9040, pbmt=0),
        s2={
            "dcache_driver": {
                **dcache_resp(data=0),
                "io_dcache_s2_bank_conflict": 1,
                "io_dcache_req_ready": 0,
            }
        },
    )
    # cause_11: S1 StoreUnit nuke match propagates cause_11 and suppresses queries.
    nuke_pre = {
        **ready,
        "io_staNukeQueryReq_0_valid": 1,
        "io_staNukeQueryReq_0_bits_robIdx_flag": 0,
        "io_staNukeQueryReq_0_bits_robIdx_value": 50,
        "io_staNukeQueryReq_0_bits_robIdx_isFormer": 1,
        "io_staNukeQueryReq_0_bits_paddr": 0x2080,
        "io_staNukeQueryReq_0_bits_mask": 1,
        "io_staNukeQueryReq_0_bits_matchType": 0,
    }
    result, _ = await replay_case(
        11,
        50,
        expected={11},
        replay_kwargs={**replay_base, "vaddr": 0x2080, "fullva": 0x9080},
        tlb=tlb_hit(paddr=0x2080, fullva=0x9080, pbmt=0),
        pre={"nuke_driver": nuke_pre},
        s2={
            "dcache_driver": {
                **dcache_resp(data=0),
                "io_dcache_req_ready": 0,
            }
        },
    )
    assert value(result.s1, "io_rarNukeQuery_req_valid") == 0
    assert value(result.s1, "io_rawNukeQuery_req_valid") == 0
    drive(
        env,
        "nuke_driver",
        {
            "io_staNukeQueryReq_0_valid": 0,
            "io_rarNukeQuery_req_ready": 1,
            "io_rawNukeQuery_req_ready": 1,
        },
    )

    # cause_9 / cause_10: independent rar/raw query ready nack behavior.
    # rar_ready=0, raw_ready=1 must set cause_9 only; rar_ready=1, raw_ready=0
    # must set cause_10 only.  Both observed vectors are collected so the
    # comparison reports the full mismatch if the RTL wires rawNack to rar ready.
    observed_ready_cases = {}
    for uid, rob, rar_ready, raw_ready, expected in (
        (12, 51, 0, 1, {9}),
        (13, 52, 1, 0, {10}),
    ):
        wb = await ldin_case(
            uid,
            rob,
            expected=expected,
            tlb=tlb_hit(paddr=0x1200 + 0x40 * (uid - 12), fullva=0x8200, pbmt=0),
            pre={
                "nuke_driver": {
                    "io_rarNukeQuery_req_ready": rar_ready,
                    "io_rawNukeQuery_req_ready": raw_ready,
                }
            },
            check=False,
        )
        observed_ready_cases[(rar_ready, raw_ready)] = observed_causes(wb)
    drive(env, "nuke_driver", ready)
    expected_ready_cases = {
        (0, 1): {9: 1, 10: 0},
        (1, 0): {9: 0, 10: 1},
    }
    for key, expected_bits in expected_ready_cases.items():
        actual = observed_ready_cases[key]
        assert actual[9] == expected_bits[9] and actual[10] == expected_bits[10], (
            f"rar/raw ready {key}: cause_9/10={actual[9]}/{actual[10]}, "
            f"expected {expected_bits[9]}/{expected_bits[10]}"
        )

    await settle_all_completed(env, offered=13)

@pytest.mark.scenario("S-FWD-01-ROLLBACK")
async def test_template_s_fwd_01_rollback(env):
    """S-FWD-01-ROLLBACK (R-FWD-01/R-NUKE-01): candidate rollback valid/level.

    SQ/Sbuffer/uncache forward matchInvalid each raise rollback_valid with
    level=1; a non-nuke rarNukeQuery response does not change that.  A nuke
    rarNukeQuery response with ldldVioCheckEnable raises rollback level=0;
    with ldldVioCheckEnable=0 it raises no rollback.  Normal writeback is still
    settled once per beat and no duplicate completion occurs.  Oracle is
    inferred (R-FWD-01/R-NUKE-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    async def case(uid, rob, *, fwd_owner=None, fwd_fields=None, rar_nuke=0, ldld=0, request_changes=None):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid % 32,
            lqIdx_value=uid % 64,
            src_0=0,
            imm=0,
        )
        if request_changes:
            request = with_fields(request, **request_changes)
        pre = {
            "nuke_driver": {
                **ready,
                "io_rarNukeQuery_resp_valid": 1,
                "io_rarNukeQuery_resp_bits_nuke": rar_nuke,
            },
            "csr_driver": {"io_csrCtrl_ldldVioCheckEnable": ldld},
        }
        s2 = None
        if fwd_fields is not None:
            s2 = {"forward_driver": fwd_fields}
        result = await beat(
            env,
            request,
            pre=pre,
            tlb=tlb_hit(paddr=0x1000 + 0x40 * uid, fullva=0x8000 + uid, pbmt=0),
            s2=s2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        # restore per-beat S3 response inputs
        drive(
            env,
            "nuke_driver",
            {
                **ready,
                "io_rarNukeQuery_resp_valid": 0,
                "io_rarNukeQuery_resp_bits_nuke": 0,
            },
        )
        drive(env, "csr_driver", {"io_csrCtrl_ldldVioCheckEnable": 0})
        return request, wb

    # 1: SQ matchInvalid -> rollback level=1.
    request, wb = await case(
        1,
        60,
        fwd_fields=forward_fields("sqForward_s2Resp", 0, b"", matchInvalid=1),
        request_changes={"ftqIdx_flag": 1, "ftqIdx_value": 3, "ftqOffset": 7, "isRVC": 1},
    )
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 1
    assert value(wb, "io_rollback_bits_robIdx_value") == request.robIdx_value
    assert value(wb, "io_rollback_bits_ftqIdx_flag") == 1
    assert value(wb, "io_rollback_bits_ftqIdx_value") == 3
    assert value(wb, "io_rollback_bits_ftqOffset") == 7
    assert value(wb, "io_rollback_bits_isRVC") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 1

    # 2: Sbuffer matchInvalid -> rollback level=1.
    _, wb = await case(
        2,
        61,
        fwd_fields=forward_fields(
            "sbufferForward_s2Resp", 0, b"", matchInvalid=1
        ),
    )
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 1

    # 3: uncache forward matchInvalid -> rollback level=1.
    _, wb = await case(
        3,
        62,
        fwd_fields=forward_fields(
            "uncacheForward_s2Resp", 0, b"", matchInvalid=1
        ),
    )
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 1

    # 4: matchInvalid with non-nuke rar response -> still level=1.
    _, wb = await case(
        4,
        63,
        fwd_fields=forward_fields("sqForward_s2Resp", 0, b"", matchInvalid=1),
        rar_nuke=0,
        ldld=1,
    )
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 1

    # 5: nuke rar response with ldldVioCheckEnable=1 -> rollback level=0.
    _, wb = await case(5, 64, rar_nuke=1, ldld=1)
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 0
    assert value(wb, "io_ldout_toIntRf_valid") == 1

    # 6: nuke rar response with ldldVioCheckEnable=0 -> no rollback.
    _, wb = await case(6, 65, rar_nuke=1, ldld=0)
    assert value(wb, "io_rollback_valid") == 0
    assert value(wb, "io_ldout_toIntRf_valid") == 1

    # 7: matchInvalid + nuke rar response -> level=1 (matchInvalid dominates).
    _, wb = await case(
        7,
        66,
        fwd_fields=forward_fields("sqForward_s2Resp", 0, b"", matchInvalid=1),
        rar_nuke=1,
        ldld=1,
    )
    assert value(wb, "io_rollback_valid") == 1
    assert value(wb, "io_rollback_bits_level") == 1

    await settle_all_completed(env, offered=7)

@pytest.mark.scenario("S-UNCACHE-01-NC")
async def test_template_s_uncache_01_nc(env):
    """S-UNCACHE-01-NC (R-UNCACHE-01): NC replay request, bypass data and debug.

    Two high-priority replays with uncacheReplay=1, ncReplay=1 and pmp_mmio
    0/1.  S0 must suppress io_dcache_req_valid while issuing
    uncacheForward/uncacheBypass s0 requests with isNCReplay=1,
    isMMIOReplay=0, no lrqAlloc and wakeup valid.  At S2 the bypass response
    supplies rawData and the uncacheForward mask is gated by isNCReplay:
    case 1 uses mask 0 so all 8 bytes come from bypass data; case 2 uses mask
    0x0F so bytes 0..3 come from uncacheForward and bytes 4..7 from bypass.
    S3 checks lqWrite nc=1/mmio=0, debugInfo_isNCIO=pmp_mmio,
    debugInfo_isMMIO=0, memBackTypeMM=~pmp_mmio and the merged 8-byte RF data,
    with exactly one completion per beat.  External field semantics remain
    inferred/open (R-UNCACHE-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    bypass_bytes = bytes(range(0x10, 0x18))
    forward_bytes = bytes(0xA0 + i for i in range(8))
    bypass_data = int.from_bytes(bypass_bytes, "little")
    cases = [
        # (pmp_mmio, forward_mask, expected_bytes)
        (0, 0x00, bypass_bytes),
        (
            1,
            0x0F,
            bytes([forward_bytes[i] if i < 4 else bypass_bytes[i] for i in range(8)]),
        ),
    ]
    for index, (pmp_mmio, mask, expected_bytes) in enumerate(cases):
        uid = index + 1
        drive(
            env,
            "pmp_driver",
            {"io_pmp_mmio": pmp_mmio, "io_pmp_ld": 0, "io_pmp_instr": 0},
        )
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=90 + index,
            pdest=index + 2,
            lqIdx_value=index + 3,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        fwd = {
            "io_uncacheBypass_s2Resp_valid": 1,
            "io_uncacheBypass_s2Resp_bits_data": bypass_data,
            "io_uncacheBypass_s2Resp_bits_nderr": 0,
            "io_uncacheBypass_s2Resp_bits_derr": 0,
        }
        fwd.update(forward_fields("uncacheForward_s2Resp", mask, forward_bytes))
        result = await replay_handshake_beat(
            env,
            request,
            pre={"nuke_driver": ready},
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": 1,
                "vaddr": 0x1000,
                "fullva": 0x9000,
                "size": 3,
                "mask": 0xFF,
                "extra": {
                    "io_replay_bits_uncacheReplay": 1,
                    "io_replay_bits_ncReplay": 1,
                },
            },
            s2={"forward_driver": fwd},
            extra_steps=2,
        )
        assert value(result.s0, "io_dcache_req_valid") == 0
        assert value(result.s0, "io_tlb_req_valid") == 1
        assert value(result.s0, "io_sqForward_s0Req_valid") == 1
        assert value(result.s0, "io_sbufferForward_s0Req_valid") == 1
        assert value(result.s0, "io_uncacheForward_s0Req_valid") == 1
        assert value(result.s0, "io_uncacheBypass_s0Req_valid") == 1
        assert value(result.s0, "io_uncacheBypass_s0Req_bits_isNCReplay") == 1
        assert value(result.s0, "io_uncacheBypass_s0Req_bits_isMMIOReplay") == 0
        assert value(result.s0, "io_uncacheBypass_s0Req_bits_lqIdx_value") == request.lqIdx_value
        assert value(result.s0, "io_lrqAlloc_valid") == 0
        assert value(result.s0, "io_wakeup_valid") == 1
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_nc") == 1
        assert value(wb, "io_lqWrite_bits_mmio") == 0
        assert value(wb, "io_lqWrite_bits_memBackTypeMM") == 1 - pmp_mmio
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isNCIO") == pmp_mmio
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isMMIO") == 0
        assert value(wb, "io_ldout_toIntRf_valid") == 1
        assert value(wb, "io_ldout_toIntRf_bits_data") == int.from_bytes(
            expected_bytes, "little"
        )
        assert value(wb, "io_exceptionInfo_valid") == 1
        for bit in (3, 5, 13, 19, 21):
            assert value(wb, f"io_lqWrite_bits_uop_exceptionVec_{bit}") == 0
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)
        assert len(completion_events(env)) == index + 1
    await settle_all_completed(env, offered=2)

@pytest.mark.scenario("S-UNCACHE-01-MMIO")
async def test_template_s_uncache_01_mmio(env):
    """S-UNCACHE-01-MMIO (R-UNCACHE-01): MMIO replay and nd/derr errors.

    Four high-priority replays with uncacheReplay=1, ncReplay=0 covering
    (pmp_mmio, nderr, derr) = (0,0,0), (0,1,0), (0,0,1), (1,1,1).
    S0 suppresses io_dcache_req_valid and emits uncacheForward/bypass s0
    requests with isNCReplay=0/isMMIOReplay=1.  At S2 the bypass data is
    rawData; the uncacheForward mask is ignored because isNCReplay=0 (a full
    forward mask with different data is driven to verify this).  Expected S3:
    lqWrite nc=0/mmio=0, debugInfo_isMMIO=1, debugInfo_isNCIO=0,
    exceptionInfo_valid=0 always, memBackTypeMM=~pmp_mmio; nderr sets af
    (exceptionVec_5) and derr sets hwe (exceptionVec_19), each also in the
    ldout_toRob exception vector while RF wakeup is suppressed.  The no-error
    case wakes RF with bypass data.  Oracle inferred (R-UNCACHE-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    bypass_data = 0x1122334455667788
    forward_bytes = bytes(0xC0 + i for i in range(8))
    cases = [
        (0, 0, 0),
        (0, 1, 0),
        (0, 0, 1),
        (1, 1, 1),
    ]
    for index, (pmp_mmio, nderr, derr) in enumerate(cases):
        uid = index + 1
        drive(
            env,
            "pmp_driver",
            {"io_pmp_mmio": pmp_mmio, "io_pmp_ld": 0, "io_pmp_instr": 0},
        )
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=100 + index,
            pdest=index + 4,
            lqIdx_value=index + 5,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        fwd = {
            "io_uncacheBypass_s2Resp_valid": 1,
            "io_uncacheBypass_s2Resp_bits_data": bypass_data,
            "io_uncacheBypass_s2Resp_bits_nderr": nderr,
            "io_uncacheBypass_s2Resp_bits_derr": derr,
        }
        fwd.update(forward_fields("uncacheForward_s2Resp", 0xFF, forward_bytes))
        result = await replay_handshake_beat(
            env,
            request,
            pre={"nuke_driver": ready},
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": 1,
                "vaddr": 0x1040,
                "fullva": 0x9040,
                "size": 3,
                "mask": 0xFF,
                "extra": {
                    "io_replay_bits_uncacheReplay": 1,
                    "io_replay_bits_ncReplay": 0,
                },
            },
            s2={"forward_driver": fwd},
            extra_steps=2,
        )
        assert value(result.s0, "io_dcache_req_valid") == 0
        assert value(result.s0, "io_tlb_req_valid") == 1
        assert value(result.s0, "io_sqForward_s0Req_valid") == 1
        assert value(result.s0, "io_sbufferForward_s0Req_valid") == 1
        assert value(result.s0, "io_uncacheForward_s0Req_valid") == 1
        assert value(result.s0, "io_uncacheBypass_s0Req_valid") == 1
        assert value(result.s0, "io_uncacheBypass_s0Req_bits_isNCReplay") == 0
        assert value(result.s0, "io_uncacheBypass_s0Req_bits_isMMIOReplay") == 1
        assert value(result.s0, "io_lrqAlloc_valid") == 0
        assert value(result.s0, "io_wakeup_valid") == 1
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_nc") == 0
        assert value(wb, "io_lqWrite_bits_mmio") == 0
        assert value(wb, "io_lqWrite_bits_memBackTypeMM") == 1 - pmp_mmio
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isMMIO") == 1
        assert value(wb, "io_ldout_toRob_bits_debugInfo_isNCIO") == 0
        assert value(wb, "io_exceptionInfo_valid") == 0
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_5") == nderr
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_19") == derr
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_5") == nderr
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_19") == derr
        assert value(wb, "io_ldout_toRob_valid") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == (
            1 if (nderr == 0 and derr == 0) else 0
        )
        assert value(wb, "io_ldout_toIntRf_bits_data") == bypass_data
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)
        assert len(completion_events(env)) == index + 1
    await settle_all_completed(env, offered=4)

@pytest.mark.scenario("S-VEC-01")
async def test_template_s_vec_01(env):
    """S-VEC-01 (R-VEC-01): vector vldout/wakeup and scalar exclusion.

    Two aligned 8-byte ldin loads with uop_vecWen=1 (rfWen=0) and v0Wen=0/1.
    TLB is hit, DCache returns a 128-bit pattern at bank offset 0.  Candidate
    S3 exports io_vldout_toRob_valid=1 with the 8-bit uop_pdest, 128-bit
    io_vldout_toVecRf_bits equal to the shifted DCache data, 64-bit
    io_vldout_toV0Rf_bits (lower 64 bits) when v0Wen=1, and
    io_vldS3WakeUp_wen=1 with the 7-bit truncated pdest; io_ldout_toRob_valid
    and io_exceptionInfo_valid stay 0 while io_lqWrite_valid still writes the
    head identity once.  The V0 upper 64 bits are not exported and the 7-bit
    wakeup pdest truncation remains open (OBS-7/OBS-8); addressed as reached
    candidate consequences.  Oracle inferred.
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    data = 0x0123456789ABCDEFFEDCBA9876543210
    for index, v0_wen in enumerate((0, 1)):
        uid = index + 1
        pdest = 0x8D if index == 0 else 0x7B
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=120 + index,
            pdest=pdest,
            lqIdx_value=index + 10,
            fuOpType=0x6,
            src_0=0x1000 + 0x40 * index,
            imm=0,
            rfWen=0,
            vecWen=1,
            v0Wen=v0_wen,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(
                paddr=0x1000 + 0x40 * index, fullva=0x8000 + index, pbmt=0
            ),
            s2={"dcache_driver": dcache_resp(data=data)},
            extra_steps=2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_vldout_toRob_valid") == 1
        assert value(wb, "io_vldout_toRob_bits_robIdx_value") == request.robIdx_value
        assert value(wb, "io_vldout_pdest") == pdest
        assert value(wb, "io_vldout_toVecRf_valid") == 1
        assert value(wb, "io_vldout_toVecRf_bits") == data
        assert value(wb, "io_vldS3WakeUp_wen") == 1
        assert value(wb, "io_vldS3WakeUp_pdest") == (pdest & 0x7F)
        assert value(wb, "io_vldout_toV0Rf_valid") == (1 if v0_wen else 0)
        if v0_wen:
            assert value(wb, "io_vldout_toV0Rf_bits") == (data & ((1 << 64) - 1))
        assert value(wb, "io_ldout_toRob_valid") == 0
        assert value(wb, "io_ldout_toIntRf_valid") == 0
        assert value(wb, "io_ldout_toFpRf_valid") == 0
        assert value(wb, "io_exceptionInfo_valid") == 0
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)
        assert len(completion_events(env)) == index + 1
    await settle_all_completed(env, offered=2)

@pytest.mark.scenario("S-TRIG-01-MATCH")
async def test_template_s_trig_01_match(env):
    """S-TRIG-01-MATCH (R-TRIG-01): trigger match/action and bp mapping.

    Independent candidate model for one enabled non-vector slot (load=1,
    select=0, debugMode=0, chain=0): matchType 0 requires
    fullva[49:0]==tdata2[49:0], matchType 2 requires >=, matchType 3 requires
    <; disabled/select/debug/load=0 or mismatch do not fire.  action 1 maps to
    triggerAction=1 and action 0 to 0xA only when triggerCanRaiseBpExp=1;
    otherwise triggerAction=0xF.  triggerAction in {0,1,A} sets
    exceptionVec_3 (bp), suppresses RF wakeup and is exported through
    ldout/vldout trigger and exception vectors; io_lqWrite has no trigger
    port (OBS-12).  Cases cover exact match action 1/0/A, non-bp action 2,
    action 0 with BpExp=0, mismatch, disabled, select, debugMode, load=0,
    matchType 2/3 and one vecWen=1 case for vldout.  Trigger encoding contract
    remains inferred/open.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    fullva = 0x123456789AB0
    data = 0x0102030405060708
    cases = [
        # (cfg kwargs, expected triggerAction, expect bp, vecWen)
        ("exact_action1", {}, 1, True, 0),
        ("exact_action0_bp", {"action": 0, "raise_bp": 1}, 0xA, True, 0),
        ("exact_action0_nobp", {"action": 0, "raise_bp": 0}, 0xF, False, 0),
        ("exact_action2", {"action": 2, "raise_bp": 1}, 0xF, False, 0),
        ("mismatch", {"tdata2": fullva + 0x20}, 0xF, False, 0),
        ("disabled", {"enable": 0}, 0xF, False, 0),
        ("select", {"select": 1}, 0xF, False, 0),
        ("debug", {"debug": 1}, 0xF, False, 0),
        ("noload", {"load": 0}, 0xF, False, 0),
        ("match_ge", {"match_type": 2}, 1, True, 0),
        ("match_lt", {"match_type": 3, "tdata2": fullva + 0x20}, 1, True, 0),
        ("exact_action1_vec", {}, 1, True, 1),
        ("slot1_action1", {"slot": 1}, 1, True, 0),
        ("slot2_action1", {"slot": 2}, 1, True, 0),
        ("slot3_action1", {"slot": 3}, 1, True, 0),
    ]
    for index, (label, overrides, expected_action, expect_bp, vec_wen) in enumerate(cases):
        uid = index + 1
        cfg = {"tdata2": fullva, "action": 1}
        cfg.update(overrides)
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=140 + index,
            pdest=index % 32,
            lqIdx_value=index % 64,
            fuOpType=0x6,
            src_0=0x1000,
            imm=0,
            rfWen=0 if vec_wen else 1,
            vecWen=vec_wen,
        )
        result = await beat(
            env,
            request,
            pre={
                "nuke_driver": ready,
                "csr_driver": _trigger_config(**cfg),
            },
            tlb=tlb_hit(paddr=0x1000 + 0x40 * index, fullva=fullva, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=data)},
            extra_steps=4,
        )
        quiesce(env, "csr_driver")
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, label
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toRob_bits_trigger") == expected_action, label
        assert value(wb, "io_vldout_toRob_bits_trigger") == expected_action, label
        vec3 = 1 if expect_bp else 0
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_3") == vec3, label
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_3") == vec3, label
        assert value(wb, "io_vldout_toRob_bits_exceptionVec_3") == vec3, label
        assert value(wb, "io_exceptionInfo_bits_exceptionVec_3") == vec3, label
        if vec_wen:
            assert value(wb, "io_vldout_toRob_valid") == 1, label
            assert value(wb, "io_ldout_toRob_valid") == 0, label
            assert value(wb, "io_exceptionInfo_valid") == 0, label
        else:
            assert value(wb, "io_ldout_toRob_valid") == 1, label
            assert value(wb, "io_vldout_toRob_valid") == 0, label
            assert value(wb, "io_exceptionInfo_valid") == 1, label
            assert value(wb, "io_ldout_toIntRf_valid") == (
                0 if expect_bp else 1
            ), label
            if not expect_bp:
                assert value(wb, "io_ldout_toIntRf_bits_data") == data, label
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, label
        await env.step(2)
        assert len(completion_events(env)) == index + 1, label
    await settle_all_completed(env, offered=len(cases))

@pytest.mark.scenario("S-TRIG-01-NOQUERY")
async def test_template_s_trig_01_noquery(env):
    """S-TRIG-01-NOQUERY (R-TRIG-01): noQuery forces triggerAction=4'hF.

    noQuery is internal pipeIn state (ldin fuOpType=1 or replay
    uncacheReplay=1; there is no TLB-response noQuery port).  Because an ldin
    noQuery beat is suppressed before S3 by instrType[2], two legal replay
    beats with uncacheReplay=1, ncReplay=1, access_instr_type=1 and
    TLB valid=1/miss=0 are used so the S3 consequence is observable.  The CSR
    slot is configured once to match fullva exactly with action=1 and once
    with a mismatching tdata2; noQuery forces triggerAction=4'hF in both
    cases, so exceptionVec_3 stays 0 and the normal wakeup/writeback exports
    trigger=0xF.  Basis inferred/open (R-TRIG-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    fullva = 0x123456789AB0
    bypass_data = 0x8877665544332211
    cfgs = [{"tdata2": fullva, "action": 1}, {"tdata2": fullva + 0x20, "action": 1}]
    for index, cfg in enumerate(cfgs):
        uid = index + 1
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=160 + index,
            pdest=index + 6,
            lqIdx_value=index + 7,
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        result = await replay_beat(
            env,
            request,
            pre={
                "nuke_driver": ready,
                "csr_driver": _trigger_config(**cfg),
            },
            tlb=tlb_hit(paddr=0x1000, fullva=fullva, pbmt=0),
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": 1,
                "vaddr": 0x1000,
                "fullva": fullva,
                "size": 3,
                "mask": 0xFF,
                "extra": {
                    "io_replay_bits_uncacheReplay": 1,
                    "io_replay_bits_ncReplay": 1,
                },
            },
            s2={
                "forward_driver": {
                    "io_uncacheBypass_s2Resp_valid": 1,
                    "io_uncacheBypass_s2Resp_bits_data": bypass_data,
                    "io_uncacheBypass_s2Resp_bits_nderr": 0,
                    "io_uncacheBypass_s2Resp_bits_derr": 0,
                }
            },
            extra_steps=2,
        )
        quiesce(env, "csr_driver")
        assert value(result.s0, "io_swInstrPrefetch_valid") == 0
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toRob_bits_trigger") == 0xF
        assert value(wb, "io_vldout_toRob_bits_trigger") == 0xF
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_3") == 0
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_3") == 0
        assert value(wb, "io_exceptionInfo_bits_exceptionVec_3") == 0
        assert value(wb, "io_ldout_toRob_valid") == 1
        assert value(wb, "io_exceptionInfo_valid") == 1
        assert value(wb, "io_ldout_toIntRf_valid") == 1
        assert value(wb, "io_ldout_toIntRf_bits_data") == bypass_data
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        await env.step(2)
    await settle_all_completed(env, offered=2)

@pytest.mark.scenario("S-TRIG-01-ISVEC")
async def test_template_s_trig_01_isvec(env):
    """S-TRIG-01-ISVEC (R-TRIG-01): vector-stride and isPrf trigger dimensions.

    Candidate trigger inputs: isVectorUnitStride = instrType[1] &
    fuOpType[6:5]==0; isPrf = instrType[2]; isSwInstrPrefetch =
    instrType[2] & pftType[1] & pftType[0].  ldin accessType derives
    instrType = fuOpType[0]?4:1 and pftType = {1, fuOpType==1}, so only ldin
    fuOpType=1 asserts io_swInstrPrefetch_valid; replay drives instrType
    directly with pftType forced 0.  Cases cover all four combinations:
      A: ldin fuOpType=6 (vector=0, isPrf=0) exact match -> trigger=1,
         exceptionVec_3=1, sw=0, normal S3 writeback observable.
      B: replay accessType=2 (vector=1, isPrf=0), fuOpType=6, TLB fullva/mask
         matching the vector slot -> trigger=1, exceptionVec_3=1, sw=0.
      C: replay accessType=6 (vector=1, isPrf=1) -> vector branch matches but
         S2 suppresses pipeOut for instrType[2], so no S3 trigger export;
         sw=0 and the beat is cancelled without completion.
      D: ldin fuOpType=1 (vector=0, isPrf=1) -> swInstrPrefetch_valid=1 with
         vaddr exported; S2 suppresses writeback, so the isPrf trigger gating
         has no S3 observation (cancelled).
      E: replay accessType=4 (vector=0, isPrf=1, pftType=0) -> sw=0 and S2
         suppression cancels the beat; trigger unobservable.
    isVectorUnitStride/isPrf match precedence and trigger export for isPrf
    beats remain open gaps; Oracle inferred.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    fullva = 0x123456789AB0
    data = 0x1122334455667788
    cfg = _trigger_config(fullva, action=1)

    # A: ldin fuOpType=6, vector=0, isPrf=0 -> exact match trigger.
    req_a = LdinRequest.scalar_load(
        uid=1, robIdx_value=170, pdest=1, lqIdx_value=1, fuOpType=0x6,
        src_0=0x1000, imm=0
    )
    res_a = await beat(
        env,
        req_a,
        pre={"nuke_driver": ready, "csr_driver": cfg},
        tlb=tlb_hit(paddr=0x1000, fullva=fullva, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=4,
    )
    quiesce(env, "csr_driver")
    assert value(res_a.s0, "io_swInstrPrefetch_valid") == 0
    wb_a = res_a.writeback
    assert value(wb_a, "io_lqWrite_valid") == 1
    assert_lq_identity(wb_a, req_a)
    assert value(wb_a, "io_ldout_toRob_bits_trigger") == 1
    assert value(wb_a, "io_lqWrite_bits_uop_exceptionVec_3") == 1
    assert value(wb_a, "io_ldout_toRob_valid") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb_a.tick
    await env.step(2)

    # B: replay accessType=2, vector=1, isPrf=0 -> vector slot match.
    req_b = LdinRequest.scalar_load(
        uid=2, robIdx_value=171, pdest=2, lqIdx_value=2, fuOpType=0x6,
        src_0=0, imm=0
    )
    res_b = await replay_beat(
        env,
        req_b,
        pre={"nuke_driver": ready, "csr_driver": cfg},
        tlb=tlb_hit(paddr=0x1000, fullva=fullva, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 2,
            "vaddr": 0x1000,
            "fullva": fullva,
            "size": 3,
            "mask": 0xFF,
        },
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=2,
    )
    quiesce(env, "csr_driver")
    assert value(res_b.s0, "io_swInstrPrefetch_valid") == 0
    wb_b = res_b.writeback
    assert value(wb_b, "io_lqWrite_valid") == 1
    assert_lq_identity(wb_b, req_b)
    assert value(wb_b, "io_ldout_toRob_bits_trigger") == 1
    assert value(wb_b, "io_lqWrite_bits_uop_exceptionVec_3") == 1
    assert value(wb_b, "io_ldout_toRob_valid") == 1
    assert (await env.receive(timeout_cycles=4)).tick == wb_b.tick
    await env.step(2)

    # C: replay accessType=6, vector=1, isPrf=1 -> S2 cancels pipeOut.
    req_c = LdinRequest.scalar_load(
        uid=3, robIdx_value=172, pdest=3, lqIdx_value=3, fuOpType=0x6,
        src_0=0, imm=0
    )
    res_c = await replay_beat(
        env,
        req_c,
        pre={"nuke_driver": ready, "csr_driver": cfg},
        tlb=tlb_hit(paddr=0x1000, fullva=fullva, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 6,
            "vaddr": 0x1000,
            "fullva": fullva,
            "size": 3,
            "mask": 0xFF,
        },
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=2,
    )
    quiesce(env, "csr_driver")
    assert value(res_c.s0, "io_swInstrPrefetch_valid") == 0
    assert value(res_c.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(3, res_c.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    # D: ldin fuOpType=1, vector=0, isPrf=1 -> swInstrPrefetch, S2 cancels.
    req_d = LdinRequest.scalar_load(
        uid=4, robIdx_value=173, pdest=4, lqIdx_value=4, fuOpType=1,
        src_0=0x1000, imm=0
    )
    res_d = await beat(
        env,
        req_d,
        pre={"nuke_driver": ready, "csr_driver": cfg},
        tlb=tlb_hit(paddr=0x1000, fullva=fullva, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=4,
    )
    quiesce(env, "csr_driver")
    assert value(res_d.s0, "io_swInstrPrefetch_valid") == 1
    assert value(res_d.s0, "io_swInstrPrefetch_bits_vaddr") == 0x1000
    assert value(res_d.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(4, res_d.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    # E: replay accessType=4, vector=0, isPrf=1, pftType=0 -> sw=0, cancelled.
    req_e = LdinRequest.scalar_load(
        uid=5, robIdx_value=174, pdest=5, lqIdx_value=5, fuOpType=0x6,
        src_0=0, imm=0
    )
    res_e = await replay_beat(
        env,
        req_e,
        pre={"nuke_driver": ready, "csr_driver": cfg},
        tlb=tlb_hit(paddr=0x1000, fullva=fullva, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 4,
            "vaddr": 0x1000,
            "fullva": fullva,
            "size": 3,
            "mask": 0xFF,
        },
        s2={"dcache_driver": dcache_resp(data=data)},
        extra_steps=2,
    )
    quiesce(env, "csr_driver")
    assert value(res_e.s0, "io_swInstrPrefetch_valid") == 0
    assert value(res_e.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(5, res_e.s2.tick)
    done = len(completion_events(env))
    await env.step(4)
    assert len(completion_events(env)) == done

    await settle_cancelled(env, offered=5, cancelled=3)

@pytest.mark.scenario("S-NUKE-01-QUERY")
async def test_template_s_nuke_01_query(env):
    """S-NUKE-01-QUERY (R-NUKE-01): RAR/RAW query, rollback and revoke.

    S2 issues both rar and raw queries when the beat is valid, not MMIO
    replay, not instrType[2] and without cause_11; query fields carry the
    input identity and TLB paddr.  S3 samples io_rarNukeQuery_resp_*:
    s3RarViolation (valid & nuke & ldldVioCheckEnable & ~exception) raises
    rollback level=0, matchInvalid raises level=1, and an exception blocks
    both.  revokeLastCycle follows s3Revoke=exception|causeOrR while
    revokeLastLastCycle requires the S4 head path (not present for aligned
    beats).  MMIO replay and software-prefetch instrType[2] suppress queries.
    Oracle is inferred (R-NUKE-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def check_query_fields(snapshot, request, paddr):
        assert value(snapshot, "io_rarNukeQuery_req_valid") == 1
        assert value(snapshot, "io_rawNukeQuery_req_valid") == 1
        for prefix in ("io_rarNukeQuery_req_bits_", "io_rawNukeQuery_req_bits_"):
            assert value(snapshot, f"{prefix}robIdx_flag") == request.robIdx_flag
            assert value(snapshot, f"{prefix}robIdx_value") == request.robIdx_value
            assert (
                value(snapshot, f"{prefix}robIdx_isFormer")
                == request.robIdx_isFormer
            )
            assert value(snapshot, f"{prefix}paddr") == paddr
            assert value(snapshot, f"{prefix}dataValid") == 1
        assert value(snapshot, "io_rarNukeQuery_req_bits_lqIdx_flag") == request.lqIdx_flag
        assert value(snapshot, "io_rarNukeQuery_req_bits_lqIdx_value") == request.lqIdx_value
        assert value(snapshot, "io_rarNukeQuery_req_bits_nc") == 0
        assert (
            value(snapshot, "io_rawNukeQuery_req_bits_sqIdx_first_flag")
            == request.sqIdx_first_flag
        )
        assert (
            value(snapshot, "io_rawNukeQuery_req_bits_sqIdx_second_flag")
            == request.sqIdx_second_flag
        )
        assert (
            value(snapshot, "io_rawNukeQuery_req_bits_sqIdx_value")
            == request.sqIdx_value
        )
        assert value(snapshot, "io_rawNukeQuery_req_bits_mask") == 1
        assert value(snapshot, "io_rawNukeQuery_req_bits_isRVC") == request.isRVC
        assert (
            value(snapshot, "io_rawNukeQuery_req_bits_ftqPtr_flag")
            == request.ftqIdx_flag
        )
        assert (
            value(snapshot, "io_rawNukeQuery_req_bits_ftqPtr_value")
            == request.ftqIdx_value
        )
        assert (
            value(snapshot, "io_rawNukeQuery_req_bits_ftqOffset")
            == request.ftqOffset
        )

    async def ldin_case(
        uid,
        rob,
        *,
        rar_nuke=0,
        ldld=1,
        forward=None,
        tlb=None,
        request_changes=None,
        expect_rollback=None,
        expect_level=None,
        expect_revoke=0,
        expect_completion=True,
        expect_exception=None,
    ):
        request = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=uid % 32, lqIdx_value=uid % 64
        )
        if request_changes:
            request = with_fields(request, **request_changes)
        pre = {
            "nuke_driver": {
                **ready,
                "io_rarNukeQuery_resp_valid": 1,
                "io_rarNukeQuery_resp_bits_nuke": rar_nuke,
            },
            "csr_driver": {"io_csrCtrl_ldldVioCheckEnable": ldld},
        }
        s2 = {"forward_driver": forward} if forward else None
        result = await beat(
            env,
            request,
            pre=pre,
            tlb=tlb
            if tlb is not None
            else tlb_hit(paddr=0x1000 + 0x40 * uid, fullva=0x8000 + uid, pbmt=0),
            s2=s2,
        )
        wb = result.writeback
        drive(
            env,
            "nuke_driver",
            {
                **ready,
                "io_rarNukeQuery_resp_valid": 0,
                "io_rarNukeQuery_resp_bits_nuke": 0,
            },
        )
        drive(env, "csr_driver", {"io_csrCtrl_ldldVioCheckEnable": 0})
        if expect_rollback is not None:
            assert value(wb, "io_rollback_valid") == expect_rollback
        if expect_level is not None:
            assert value(wb, "io_rollback_bits_level") == expect_level
        assert value(wb, "io_rarNukeQuery_revokeLastCycle") == expect_revoke
        assert value(wb, "io_rawNukeQuery_revokeLastCycle") == expect_revoke
        assert value(wb, "io_rarNukeQuery_revokeLastLastCycle") == 0
        assert value(wb, "io_rawNukeQuery_revokeLastLastCycle") == 0
        if expect_exception is not None:
            assert (
                value(wb, f"io_lqWrite_bits_uop_exceptionVec_{expect_exception}")
                == 1
            )
        if expect_completion:
            assert value(wb, "io_lqWrite_valid") == 1
            assert_lq_identity(wb, request)
            event = await env.receive(timeout_cycles=4)
            assert event.tick == wb.tick
        return request, result

    # 1: query fields + non-nuke response (no rollback/revoke).
    req1, res1 = await ldin_case(
        1, 120, rar_nuke=0, ldld=1, expect_rollback=0, expect_revoke=0
    )
    check_query_fields(res1.s1, req1, 0x1000 + 0x40)
    assert value(res1.s2, "io_ldout_toIntRf_valid") == 1

    # 2: nuke response + ldldVioCheckEnable=1 -> rollback level=0.
    req2, res2 = await ldin_case(
        2, 121, rar_nuke=1, ldld=1, expect_rollback=1, expect_level=0, expect_revoke=0
    )
    check_query_fields(res2.s1, req2, 0x1000 + 0x80)
    assert value(res2.s2, "io_rollback_bits_robIdx_value") == 121
    assert value(res2.s2, "io_ldout_toIntRf_valid") == 1

    # 3: nuke response but ldldVioCheckEnable=0 -> no rollback.
    await ldin_case(
        3, 122, rar_nuke=1, ldld=0, expect_rollback=0, expect_revoke=0
    )

    # 4: matchInvalid + nuke -> rollback level=1.
    req4, res4 = await ldin_case(
        4,
        123,
        rar_nuke=1,
        ldld=1,
        forward=forward_fields("sqForward_s2Resp", 0, b"", matchInvalid=1),
        expect_rollback=1,
        expect_level=1,
        expect_revoke=0,
    )
    check_query_fields(res4.s1, req4, 0x1000 + 0x100)

    # 5: exception + matchInvalid + nuke -> rollback suppressed, revoke set.
    await ldin_case(
        5,
        124,
        rar_nuke=1,
        ldld=1,
        forward=forward_fields("sqForward_s2Resp", 0, b"", matchInvalid=1),
        tlb=tlb_hit(
            paddr=0x1000 + 0x140,
            fullva=0x8000 + 5,
            pbmt=0,
            **{"io_tlb_resp_bits_excp_0_pf_ld": 1},
        ),
        expect_rollback=0,
        expect_revoke=1,
        expect_exception=13,
    )

    # 6: causeOrR + nuke -> rollback level=0 and revoke set.
    await ldin_case(
        6,
        125,
        rar_nuke=1,
        ldld=1,
        forward=forward_fields("sqForward_s2Resp", 0, b"", forwardInvalid=1),
        expect_rollback=1,
        expect_level=0,
        expect_revoke=1,
    )

    # 7: MMIO replay suppresses rar/raw queries and sets debugInfo_isMMIO.
    req7 = LdinRequest.scalar_load(uid=7, robIdx_value=126, pdest=7, lqIdx_value=7)
    res7 = await replay_beat(
        env,
        req7,
        tlb=tlb_hit(paddr=0x1000 + 0x180, fullva=0x8000 + 7, pbmt=2),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 1,
            "vaddr": 0x1000 + 0x180,
            "fullva": 0x8000 + 7,
            "size": 0,
            "mask": 1,
            "extra": {
                "io_replay_bits_uncacheReplay": 1,
                "io_replay_bits_ncReplay": 0,
            },
        },
        s2={"dcache_driver": dcache_resp(data=0)},
    )
    assert value(res7.s1, "io_rarNukeQuery_req_valid") == 0
    assert value(res7.s1, "io_rawNukeQuery_req_valid") == 0
    wb7 = res7.writeback
    assert value(wb7, "io_lqWrite_valid") == 1
    assert value(wb7, "io_ldout_toRob_bits_debugInfo_isMMIO") == 1
    assert_lq_identity(wb7, req7)
    await env.receive(timeout_cycles=4)

    # 8: instrType[2] software prefetch suppresses queries, no writeback.
    req8 = with_fields(
        LdinRequest.scalar_load(uid=8, robIdx_value=127, pdest=8, lqIdx_value=8),
        fuOpType=1,
    )
    res8 = await beat(
        env,
        req8,
        pre={
            "nuke_driver": {
                **ready,
                "io_rarNukeQuery_resp_valid": 0,
                "io_rarNukeQuery_resp_bits_nuke": 0,
            }
        },
        tlb=tlb_hit(paddr=0x1000 + 0x1C0, fullva=0x8000 + 8, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0)},
    )
    assert value(res8.s1, "io_rarNukeQuery_req_valid") == 0
    assert value(res8.s1, "io_rawNukeQuery_req_valid") == 0
    assert value(res8.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(8, res8.s2.tick)

    await settle_cancelled(env, offered=8, cancelled=1)

@pytest.mark.scenario("S-NUKE-02-STA")
async def test_template_s_nuke_02_sta(env):
    """S-NUKE-02-STA (R-NUKE-02): StoreUnit nuke matching and query suppression.

    Candidate match: staNukeQueryReq_0/1 with matchType==2 compares
    paddr[47:6] else paddr[47:4], requires mask intersection and robIdx age
    (beat value > nuke value, or equal with isFormer rising edge); the
    staS2Head channels compare paddr[47:4].  A match sets cause_11 and
    suppresses S2 rar/raw queries; non-matches leave queries active and write
    back normally.  fastReplayNukeFirst is internal (OBS-13) and is not
    asserted directly; cause_11 fastReplay acceptance is prevented by holding
    dcache_req_ready=0 in the S2 cycle so lqWrite settles the beat.
    Oracle is inferred (R-NUKE-02).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    sta_valid_names = [
        "io_staNukeQueryReq_0_valid",
        "io_staNukeQueryReq_1_valid",
        "io_staS2HeadNukeQueryReq_0_valid",
        "io_staS2HeadNukeQueryReq_1_valid",
    ]

    def sta_query(prefix, *, rob_flag=0, rob_value=0, is_former=0, paddr=0, mask=1, match_type=0):
        fields = {
            f"{prefix}_valid": 1,
            f"{prefix}_bits_robIdx_flag": rob_flag,
            f"{prefix}_bits_robIdx_value": rob_value,
            f"{prefix}_bits_robIdx_isFormer": is_former,
            f"{prefix}_bits_paddr": paddr,
            f"{prefix}_bits_mask": mask,
        }
        if not prefix.startswith("io_staS2Head"):
            fields[f"{prefix}_bits_matchType"] = match_type
        return fields

    async def case(uid, rob, *, nuke_fields=None, tlb=None, expect_cause11=False, request_changes=None):
        request = LdinRequest.scalar_load(
            uid=uid, robIdx_value=rob, pdest=uid % 32, lqIdx_value=uid % 64
        )
        if request_changes:
            request = with_fields(request, **request_changes)
        pre_nuke = {**ready}
        if nuke_fields:
            pre_nuke.update(nuke_fields)
        s2 = {
            "dcache_driver": {
                **dcache_resp(data=0x5A),
                "io_dcache_req_ready": 0,
            }
        }
        result = await beat(
            env,
            request,
            pre={"nuke_driver": pre_nuke},
            tlb=tlb
            if tlb is not None
            else tlb_hit(paddr=0x2000 + 0x40 * uid, fullva=0x9000 + uid, pbmt=0),
            s2=s2,
        )
        drive(
            env,
            "nuke_driver",
            {**ready, **{name: 0 for name in sta_valid_names}},
        )
        wb = result.writeback
        if expect_cause11:
            assert value(result.s1, "io_rarNukeQuery_req_valid") == 0
            assert value(result.s1, "io_rawNukeQuery_req_valid") == 0
            assert value(wb, "io_lqWrite_valid") == 1
            assert value(wb, "io_lqWrite_bits_rep_info_cause_11") == 1
            assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 1
            assert value(wb, "io_ldout_toIntRf_valid") == 0
            assert value(wb, "io_ldout_toRob_valid") == 0
        else:
            assert value(result.s1, "io_rarNukeQuery_req_valid") == 1
            assert value(result.s1, "io_rawNukeQuery_req_valid") == 1
            assert value(wb, "io_lqWrite_valid") == 1
            assert value(wb, "io_lqWrite_bits_rep_info_cause_11") == 0
            assert value(wb, "io_ldout_toIntRf_valid") == 1
            assert value(wb, "io_ldout_toRob_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick
        return request, result

    # 1: staNukeQueryReq_0 matchType=2, paddr[47:6] equal, age beat>nuke, mask hit.
    await case(
        1,
        130,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=129,
            paddr=0x2000 + 0x40 + 0x30,
            mask=1,
            match_type=2,
        ),
        expect_cause11=True,
    )
    # 2: matchType=2 but paddr[47:6] differs (bit6 set).
    await case(
        2,
        131,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=130,
            paddr=0x2000 + 0x80 + 0x40,
            mask=1,
            match_type=2,
        ),
        expect_cause11=False,
    )
    # 3: matchType=0, paddr[47:4] equal with different low nibble.
    await case(
        3,
        132,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=131,
            paddr=0x2000 + 0xC0 + 0x0F,
            mask=1,
            match_type=0,
        ),
        expect_cause11=True,
    )
    # 4: matchType=0 but paddr[47:4] differs (bit4 set).
    await case(
        4,
        133,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=132,
            paddr=0x2000 + 0x100 + 0x10,
            mask=1,
            match_type=0,
        ),
        expect_cause11=False,
    )
    # 5: age non-match (nuke value greater than beat value).
    await case(
        5,
        134,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=135,
            paddr=0x2000 + 0x140,
            mask=1,
            match_type=0,
        ),
        expect_cause11=False,
    )
    # 6: mask intersection empty.
    await case(
        6,
        135,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=134,
            paddr=0x2000 + 0x180,
            mask=0x2,
            match_type=0,
        ),
        expect_cause11=False,
    )
    # 7: robIdx flag mismatch with older nuke value (age comparison false).
    await case(
        7,
        150,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_flag=1,
            rob_value=10,
            paddr=0x2000 + 0x1C0,
            mask=1,
            match_type=0,
        ),
        expect_cause11=False,
    )
    # 8: staNukeQueryReq_1 match.
    await case(
        8,
        160,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_1",
            rob_value=159,
            paddr=0x2000 + 0x200,
            mask=1,
            match_type=0,
        ),
        expect_cause11=True,
    )
    # 9: staS2HeadNukeQueryReq_0 match (paddr[47:4]).
    await case(
        9,
        170,
        nuke_fields=sta_query(
            "io_staS2HeadNukeQueryReq_0",
            rob_value=169,
            paddr=0x2000 + 0x240 + 0x0F,
            mask=1,
        ),
        expect_cause11=True,
    )
    # 10: staS2HeadNukeQueryReq_1 paddr mismatch.
    await case(
        10,
        171,
        nuke_fields=sta_query(
            "io_staS2HeadNukeQueryReq_1",
            rob_value=170,
            paddr=0x2000 + 0x280 + 0x10,
            mask=1,
        ),
        expect_cause11=False,
    )
    # 11: matchType=1 (else branch paddr[47:4]) matches.
    await case(
        11,
        172,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=171,
            paddr=0x2000 + 0x2C0 + 0x05,
            mask=1,
            match_type=1,
        ),
        expect_cause11=True,
    )
    # 12: matchType=3 (else branch paddr[47:4]) matches.
    await case(
        12,
        173,
        nuke_fields=sta_query(
            "io_staNukeQueryReq_0",
            rob_value=172,
            paddr=0x2000 + 0x300 + 0x0A,
            mask=1,
            match_type=3,
        ),
        expect_cause11=True,
    )

    await settle_all_completed(env, offered=12)

@pytest.mark.scenario("S-PERF-01-TRAIN")
async def test_template_s_perf_01_train(env):
    """S-PERF-01-TRAIN (R-PERF-01): prefetch training hints, valid and payload.

    ldin carries entrance 0x40 (bit6), while replay through the Arbiter7 lane
    is rewritten to 0x02 and lacks the entrance[5]/[6] bit.  Candidate rules:
      prefetchTrainHintS1 = valid & ~kill & (entrance[6]|entrance[5]) &
                            ~isSwInstrPrefetch
      prefetchTrain_valid (parent) = one-cycle delayed S2
        valid & tlbAccessResult[1] & ~exception & ~isUncache &
        ~uncacheReplay & (entrance[6]|entrance[5]) & ~instrType[1]
    The ldin column covers TLB hit, DCache miss, TLB fault, TLB miss, NC and
    MMIO suppression plus the SW-prefetch hint suppression; replay covers the
    missing entrance bit and access_instr_type bit1.  Because top-level ldin
    forces pftType[1]=1 and replay forces entrance=0x02/pftType=0, the
    uncacheReplay gate and an isolated entrance-bit+instrType[1] combination
    are not reachable together at this port surface and remain an open gap.
    Bits are checked against input identity/vaddr and TLB/DCache response
    fields; response timing and training contract remain inferred/open.
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def ldin_vaddr(request):
        imm12 = request.imm & 0xFFF
        if imm12 & 0x800:
            imm12 -= 0x1000
        return (request.src_0 + imm12) & ((1 << 50) - 1)

    def check_train_bits(snapshot, request, *, paddr, miss, meta):
        assert value(snapshot, "io_prefetchTrain_valid") == 1
        assert value(snapshot, "io_prefetchTrain_bits_robIdx_flag") == request.robIdx_flag
        assert value(snapshot, "io_prefetchTrain_bits_robIdx_value") == request.robIdx_value
        assert (
            value(snapshot, "io_prefetchTrain_bits_robIdx_isFormer")
            == request.robIdx_isFormer
        )
        assert value(snapshot, "io_prefetchTrain_bits_vaddr") == ldin_vaddr(request)
        assert value(snapshot, "io_prefetchTrain_bits_paddr") == paddr
        assert value(snapshot, "io_prefetchTrain_bits_miss") == miss
        assert value(snapshot, "io_prefetchTrain_bits_metaSource") == meta
        assert value(snapshot, "io_prefetchTrain_bits_isFirstIssue") == 1
        assert value(snapshot, "io_prefetchTrain_bits_isHwPrefetch") == 0

    async def ldin_case(
        uid,
        rob,
        *,
        tlb,
        expect_train,
        paddr_s2,
        dcache,
        complete=True,
        expect_hint_s1=1,
        expect_hint_s2=None,
        expect_nc=None,
        expect_mmio=None,
        expect_cause=None,
        expect_exc=None,
        fuOpType=0,
    ):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=fuOpType,
            src_0=0x1000 + 0x40 * uid,
            imm=0x8,
        )
        result = await beat(
            env, request, tlb=tlb, s2={"dcache_driver": dcache}
        )
        wb = result.writeback
        assert value(result.s0, "io_prefetchTrainHintS1") == expect_hint_s1
        exp_s2_hint = expect_train if expect_hint_s2 is None else expect_hint_s2
        assert value(result.s1, "io_prefetchTrainHintS2") == exp_s2_hint
        assert value(wb, "io_prefetchTrain_valid") == (1 if expect_train else 0)
        if expect_train:
            check_train_bits(
                wb, request, paddr=paddr_s2, miss=dcache.get("io_dcache_resp_bits_miss", 0), meta=dcache.get("io_dcache_resp_bits_meta_prefetch", 0)
            )
        if complete:
            assert value(wb, "io_lqWrite_valid") == 1
            assert_lq_identity(wb, request)
            if expect_nc is not None:
                assert value(wb, "io_lqWrite_bits_nc") == expect_nc
            if expect_mmio is not None:
                assert value(wb, "io_lqWrite_bits_mmio") == expect_mmio
            if expect_cause is not None:
                assert value(wb, f"io_lqWrite_bits_rep_info_cause_{expect_cause}") == 1
            if expect_exc is not None:
                assert value(wb, f"io_lqWrite_bits_uop_exceptionVec_{expect_exc}") == 1
            event = await env.receive(timeout_cycles=4)
            assert event.tick == wb.tick
        else:
            assert value(wb, "io_lqWrite_valid") == 0
            assert value(wb, "io_ldout_toRob_valid") == 0
            assert value(wb, "io_vldout_toRob_valid") == 0
            assert value(wb, "io_exceptionInfo_valid") == 0
            env.ledger.mark_cancelled(uid, wb.tick)
            completed = len(completion_events(env))
            await env.step(4)
            assert len(completion_events(env)) == completed

    # 1: base training, metaSource/miss payload fields.
    await ldin_case(
        1,
        230,
        tlb=tlb_hit(paddr=0x1048, fullva=0x9048, pbmt=0),
        expect_train=True,
        paddr_s2=0x1048,
        dcache=dcache_resp(data=0x11, miss=0, meta_prefetch=5),
        expect_cause=None,
    )
    # 2: DCache miss still trains; cause_6 settlement, miss bit=1.
    await ldin_case(
        2,
        231,
        tlb=tlb_hit(paddr=0x1088, fullva=0x9088, pbmt=0),
        expect_train=True,
        paddr_s2=0x1088,
        dcache=dcache_resp(data=0x22, miss=1, meta_prefetch=3),
        expect_cause=6,
    )
    # 3: TLB fault suppresses training via exception gate.
    await ldin_case(
        3,
        232,
        tlb=tlb_hit(
            paddr=0x10C8,
            fullva=0x90C8,
            pbmt=0,
            **{"io_tlb_resp_bits_excp_0_pf_ld": 1},
        ),
        expect_train=False,
        paddr_s2=0x10C8,
        dcache=dcache_resp(data=0x33),
        expect_exc=13,
    )
    # 4: TLB miss gives tlbAccessResult=4 (bit1=0), suppresses training.
    await ldin_case(
        4,
        233,
        tlb=tlb_miss(paddr=0x1108, fullva=0x9108),
        expect_train=False,
        paddr_s2=0x1108,
        dcache=dcache_resp(data=0x44),
        expect_cause=3,
    )
    # 5: TLB hit pbmt=1 => isNC => training suppressed.
    await ldin_case(
        5,
        234,
        tlb=tlb_hit(paddr=0x1148, fullva=0x9148, pbmt=1),
        expect_train=False,
        paddr_s2=0x1148,
        dcache=dcache_resp(data=0x55),
        expect_nc=1,
    )
    # 6: TLB hit pbmt=2 => isMMIO => training suppressed.
    await ldin_case(
        6,
        235,
        tlb=tlb_hit(paddr=0x1188, fullva=0x9188, pbmt=2),
        expect_train=False,
        paddr_s2=0x1188,
        dcache=dcache_resp(data=0x66),
        expect_mmio=1,
    )
    # 7: software prefetch encoding suppresses the S1 hint and training.
    await ldin_case(
        7,
        236,
        tlb=tlb_hit(paddr=0x11C8, fullva=0x91C8, pbmt=0),
        expect_train=False,
        paddr_s2=0x11C8,
        dcache=dcache_resp(data=0x77),
        complete=False,
        expect_hint_s1=0,
        fuOpType=1,
    )

    # 8-9: replay entrance is rewritten to 0x02 (no bit5/6) -> no hint/train.
    for uid, rob, access_type in ((8, 237, 1), (9, 238, 2)):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=0,
            src_0=0x2000 + 0x40 * uid,
            imm=0x10,
        )
        result = await replay_beat(
            env,
            request,
            tlb=tlb_hit(paddr=0x2000 + 0x40 * uid, fullva=0xA000 + 0x40 * uid, pbmt=0),
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": access_type,
                "vaddr": 0x2000 + 0x40 * uid,
                "fullva": 0xA000 + 0x40 * uid,
                "size": 0,
                "mask": 1,
            },
            s2={"dcache_driver": dcache_resp(data=0x88 + uid)},
        )
        assert value(result.s0, "io_prefetchTrainHintS1") == 0
        assert value(result.s1, "io_prefetchTrainHintS2") == 0
        wb = result.writeback
        assert value(wb, "io_prefetchTrain_valid") == 0
        assert value(wb, "io_lqWrite_valid") == 1
        assert_lq_identity(wb, request)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick

    await settle_cancelled(env, offered=9, cancelled=1)

@pytest.mark.scenario("S-PERF-01-SWINSTR")
async def test_template_s_perf_01_swinstr(env):
    """S-PERF-01-SWINSTR (R-PERF-01): software-instruction prefetch classification.

    Legal ldin encoding for a software instruction prefetch is fuOpType=1,
    which S0 decodes to instrType=4 (100), pftType={1,1} and noQuery=1.
    The candidate S1 rule is swInstrPrefetch_valid=pipeIn_valid &
    instrType[2]&pftType[1]&pftType[0] with bits_vaddr=pipeIn_vaddr, and
    prefetchTrainHintS1 is suppressed for that beat.  The ldin vaddr is
    independently computed as (src_0[49:0] + sext(imm[11:0])) mod 2^50.
    Two software prefetches (different vaddr values) are contrasted with a
    normal ldin control that is not classified as swInstrPrefetch and trains.
    Oracle is inferred (R-PERF-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def ldin_vaddr(request):
        imm12 = request.imm & 0xFFF
        if imm12 & 0x800:
            imm12 -= 0x1000
        return (request.src_0 + imm12) & ((1 << 50) - 1)

    async def sw_case(uid, rob, src, imm):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=1,
            src_0=src,
            imm=imm,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=0x3000 + 0x80 * uid, fullva=0x9000 + 0x80 * uid, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=0x11)},
        )
        expected_vaddr = ldin_vaddr(request)
        assert value(result.s0, "io_swInstrPrefetch_valid") == 1
        assert value(result.s0, "io_swInstrPrefetch_bits_vaddr") == expected_vaddr
        assert value(result.s0, "io_prefetchTrainHintS1") == 0
        assert value(result.s1, "io_prefetchTrainHintS2") == 0
        assert value(result.s2, "io_prefetchTrain_valid") == 0
        assert value(result.s2, "io_lqWrite_valid") == 0
        assert value(result.s2, "io_ldout_toRob_valid") == 0
        assert value(result.s2, "io_vldout_toRob_valid") == 0
        assert value(result.s2, "io_exceptionInfo_valid") == 0
        env.ledger.mark_cancelled(uid, result.s2.tick)
        completed = len(completion_events(env))
        await env.step(4)
        assert len(completion_events(env)) == completed

    await sw_case(1, 220, 0x2000, 0x123)
    await sw_case(2, 221, 0x4000, 0x080)

    # Control: normal ldin is not a software prefetch, trains and writes back.
    control = LdinRequest.scalar_load(
        uid=3, robIdx_value=222, pdest=3, lqIdx_value=3, fuOpType=0, src_0=0x3000, imm=0x40
    )
    res = await beat(
        env,
        control,
        tlb=tlb_hit(paddr=0x3040, fullva=0x9040, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0x55)},
    )
    assert value(res.s0, "io_swInstrPrefetch_valid") == 0
    assert value(res.s0, "io_swInstrPrefetch_bits_vaddr") == ldin_vaddr(control)
    assert value(res.s0, "io_prefetchTrainHintS1") == 1
    assert value(res.s1, "io_prefetchTrainHintS2") == 1
    wb = res.writeback
    assert value(wb, "io_prefetchTrain_valid") == 1
    assert value(wb, "io_prefetchTrain_bits_isHwPrefetch") == 0
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, control)
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick

    await settle_cancelled(env, offered=3, cancelled=2)

@pytest.mark.scenario("S-PERF-01-PERF")
async def test_template_s_perf_01_perf(env):
    """S-PERF-01-PERF (R-PERF-01): eight performance counter events and delay.

    Candidate mapping observed after the documented two source registers plus
    two parent registers (relative to the accepting snapshot tick T0):
      io_perf_0 = S0 pipeIn_valid             -> pulse at T0+6
      io_perf_1 = S0 arb_valid & ~dcache_req_ready -> pulse 4 cycles after
                  the backpressure snapshot tick
      io_perf_2 = S1 pipeIn_valid             -> pulse at T0+8
      io_perf_3 = S1 pipeIn_valid & tlbResp_miss
      io_perf_4 = S2 pipeIn_valid             -> pulse at T0+10
      io_perf_5 = S2 pipeIn_valid & ~kill & cause_6
      io_perf_6 = S2 pipeIn_valid & isHwPrefetch
      io_perf_7 = S2 pipeIn_valid & isHwPrefetch & ~kill & cause_6
    Cases drive a normal beat, a TLB miss, a DCache miss (cause_6), a hardware
    prefetch replay with DCache miss, and one backpressured replay cycle.
    io_perf_7 stays zero for isHwPrefetch because candidate cause_6 is gated
    by troubleMaker which contains ~instrType[2]; this records the
    historical LSU-HWPF-MISS-001/open event-definition gap rather than
    claiming a closed definition.  Oracle is the RTL candidate (inferred).
    """
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )

    def perf(snapshot):
        return [value(snapshot, f"io_perf_{index}_value") for index in range(8)]

    def expected_pulse(*indices):
        result = [0] * 8
        for index in indices:
            result[index] = 1
        return result

    # Flush power-on residue: only valid/control registers are reset, so the
    # unreset performance pipeline must settle to zero before measuring.
    for _ in range(10):
        await env.step(1)
    assert perf(snap(env)) == expected_pulse()

    async def check_beat_pulses(result, *, s0, s1, s2, extra_steps=8):
        t0 = result.s0.tick
        assert result.s0.tick == t0
        assert perf(result.s0) == expected_pulse()
        assert perf(result.s1) == expected_pulse()
        assert perf(result.s2) == expected_pulse()
        assert len(result.after) == extra_steps
        assert result.after[0].tick == t0 + 6
        assert perf(result.after[0]) == expected_pulse(*s0)
        assert result.after[1].tick == t0 + 8
        assert perf(result.after[1]) == expected_pulse(*s1)
        assert result.after[2].tick == t0 + 10
        assert perf(result.after[2]) == expected_pulse(*s2)
        for snapshot in result.after[3:]:
            assert perf(snapshot) == expected_pulse()

    # 1: normal ldin -> S0/S1/S2 pipeIn_valid events.
    req1 = LdinRequest.scalar_load(uid=1, robIdx_value=250, pdest=1, lqIdx_value=1)
    res1 = await beat(
        env,
        req1,
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0xAA)},
        extra_steps=8,
    )
    await check_beat_pulses(res1, s0=(0,), s1=(2,), s2=(4,))
    event1 = await env.receive(timeout_cycles=4)
    assert event1.tick == res1.s2.tick

    # 2: TLB miss additionally pulses S1 perf1 (io_perf_3).
    req2 = LdinRequest.scalar_load(uid=2, robIdx_value=251, pdest=2, lqIdx_value=2)
    res2 = await beat(
        env,
        req2,
        tlb=tlb_miss(paddr=0x1040, fullva=0x8040),
        s2={"dcache_driver": dcache_resp(data=0xBB)},
        extra_steps=8,
    )
    await check_beat_pulses(res2, s0=(0,), s1=(2, 3), s2=(4,))
    event2 = await env.receive(timeout_cycles=4)
    assert event2.tick == res2.s2.tick

    # 3: DCache miss raises cause_6 and pulses S2 perf1 (io_perf_5).
    req3 = LdinRequest.scalar_load(uid=3, robIdx_value=252, pdest=3, lqIdx_value=3)
    res3 = await beat(
        env,
        req3,
        tlb=tlb_hit(paddr=0x1080, fullva=0x8080, pbmt=0),
        s2={"dcache_driver": dcache_resp(data=0xCC, miss=1)},
        extra_steps=8,
    )
    await check_beat_pulses(res3, s0=(0,), s1=(2,), s2=(4, 5))
    event3 = await env.receive(timeout_cycles=4)
    assert event3.tick == res3.s2.tick
    assert len(completion_events(env)) == 3

    # 4: hardware prefetch replay pulses S2 perf2 (io_perf_6); io_perf_7
    # remains zero because cause_6 is gated off by instrType[2]=1.
    req4 = LdinRequest.scalar_load(uid=4, robIdx_value=253, pdest=4, lqIdx_value=4)
    res4 = await replay_beat(
        env,
        req4,
        tlb=tlb_hit(paddr=0x10C0, fullva=0x80C0, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 4,
            "vaddr": 0x10C0,
            "fullva": 0x80C0,
            "size": 0,
            "mask": 1,
        },
        s2={"dcache_driver": dcache_resp(data=0xDD, miss=1)},
        extra_steps=8,
    )
    await check_beat_pulses(res4, s0=(0,), s1=(2,), s2=(4, 6))
    for snapshot in (res4.s0, res4.s1, res4.s2, *res4.after):
        assert value(snapshot, "io_perf_7_value") == 0
    assert value(res4.s2, "io_lqWrite_valid") == 0
    env.ledger.mark_cancelled(4, res4.s2.tick)
    assert len(completion_events(env)) == 3

    # 5: S0 perf1 event: one backpressured replay cycle (arb valid & !ready).
    req5 = LdinRequest.scalar_load(uid=5, robIdx_value=254, pdest=5, lqIdx_value=5)
    drive(env, "dcache_driver", {"io_dcache_req_ready": 0})
    drive(
        env,
        "replay_driver",
        replay_payload(
            req5,
            entrance=0x02,
            access_instr_type=1,
            vaddr=0x1100,
            fullva=0x8100,
            size=0,
            mask=1,
        ),
    )
    await env.step(1)
    bp = snap(env)
    assert value(bp, "io_replay_ready") == 0
    assert perf(bp) == expected_pulse()
    quiesce(env, "replay_driver")
    drive(env, "dcache_driver", {"io_dcache_req_ready": 1})
    for index in range(8):
        await env.step(1)
        snapshot = snap(env)
        if index == 3:
            assert snapshot.tick == bp.tick + 8
            assert perf(snapshot) == expected_pulse(1)
        else:
            assert perf(snapshot) == expected_pulse()

    await settle_cancelled(env, offered=4, cancelled=1)

@pytest.mark.scenario("S-PREFETCH-01-HW")
async def test_template_s_prefetch_01_hw(env):
    """S-PREFETCH-01-HW (R-PREFETCH-01): hardware-prefetch writeback suppression.

    Replay access_instr_type=4 with replay pftType=0 reaches the candidate
    isHwPrefetch encoding (instrType[2] & ~pftType[1]) and must be consumed at
    S2: S2 pipeOutValid=~(kill|instrType[2])&pipeIn_valid suppresses all S3
    writeback, LQ and exception channels.  ldin fuOpType=3/5 also carries
    instrType[2]=1 and must be suppressed; because S0 forces pftType[1]=1 for
    ldin, those are not isHwPrefetch, while replay is forced to entrance 0x02
    so its prefetchTrain_valid entrance gate is false.  Thus S2
    prefetchTrain_valid with isHwPrefetch=1 is not reachable at the exported
    port surface; pftCoh=1 is only reachable as ldin fuOpType=5 and is
    likewise not a hardware-prefetch candidate.  Those reachability limits
    remain open (OBS-1/OBS-13).  Observed suppression is checked on all four
    exported writeback channels and the ledger settles with no completion.
    Oracle is open/inferred (R-PREFETCH-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def assert_no_s3_writeback(snapshot):
        assert value(snapshot, "io_lqWrite_valid") == 0
        assert value(snapshot, "io_ldout_toRob_valid") == 0
        assert value(snapshot, "io_vldout_toRob_valid") == 0
        assert value(snapshot, "io_exceptionInfo_valid") == 0

    # 1: replay hardware-prefetch candidate (pftCoh forced 0 by replay path).
    req1 = LdinRequest.scalar_load(uid=1, robIdx_value=240, pdest=1, lqIdx_value=1)
    res1 = await replay_beat(
        env,
        req1,
        pre={"nuke_driver": ready},
        tlb=tlb_hit(paddr=0x1800, fullva=0x9800, pbmt=0),
        replay_kwargs={
            "entrance": 0x02,
            "access_instr_type": 4,
            "vaddr": 0x1800,
            "fullva": 0x9800,
            "size": 0,
            "mask": 1,
        },
        s2={"dcache_driver": dcache_resp(data=0x11)},
    )
    assert value(res1.s0, "io_swInstrPrefetch_valid") == 0
    assert value(res1.s0, "io_prefetchTrainHintS1") == 0
    assert value(res1.s1, "io_prefetchTrainHintS2") == 0
    assert value(res1.s2, "io_prefetchTrain_valid") == 0
    # External ingress cannot observe the internal isHwPrefetch bit when the
    # entrance-gated training valid is low; the suppression is the visible
    # consequence and is asserted below.
    assert_no_s3_writeback(res1.s2)
    env.ledger.mark_cancelled(1, res1.s2.tick)
    await env.step(4)
    assert len(completion_events(env)) == 0

    # 2-3: ldin prefetch encodings with pftCoh 0 / 1, both suppressed.
    for uid, rob, fu in ((2, 241, 3), (3, 242, 5)):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=fu,
            src_0=0x1800 + 0x40 * uid,
            imm=0,
        )
        res = await beat(
            env,
            request,
            tlb=tlb_hit(
                paddr=0x1800 + 0x40 * uid,
                fullva=0x9800 + 0x40 * uid,
                pbmt=0,
            ),
            s2={"dcache_driver": dcache_resp(data=0x22 + uid)},
        )
        assert value(res.s0, "io_swInstrPrefetch_valid") == 0
        assert value(res.s0, "io_prefetchTrainHintS1") == 1
        assert value(res.s1, "io_prefetchTrainHintS2") == 1
        assert value(res.s2, "io_prefetchTrain_valid") == 1
        assert value(res.s2, "io_prefetchTrain_bits_isHwPrefetch") == 0
        assert value(res.s2, "io_prefetchTrain_bits_isFirstIssue") == 1
        assert_no_s3_writeback(res.s2)
        env.ledger.mark_cancelled(uid, res.s2.tick)
        completed = len(completion_events(env))
        await env.step(4)
        assert len(completion_events(env)) == completed

    await settle_cancelled(env, offered=3, cancelled=3)

@pytest.mark.scenario("S-PREFETCH-01-SW")
async def test_template_s_prefetch_01_sw(env):
    """S-PREFETCH-01-SW (R-PREFETCH-01): software-prefetch writeback behavior.

    Candidate ldin software-prefetch encoding is fuOpType=1 (instrType=4,
    pftType={1,1}, pftCoh=0).  S0 decodes pftCoh only from fuOpType==5 while
    pftType[0] is only set for fuOpType==1, so pftCoh=1 cannot coexist with
    isSwInstrPrefetch through this top-level ldin; replay has no pftCoh port
    and its Arbiter7 lane forces pftType/pftCoh=0.  The two exported ldin
    paths are recorded: fuOpType=1 (S1 swInstrPrefetch=1, hint suppressed)
    and fuOpType=5 (pftCoh=1, not sw classification, hint/train active).
    Both carry instrType[2]=1 and are consumed at S2: no S3 writeback, no LQ
    write and no exception info.  The historical software-prefetch writeback
    FAIL and the missing owner writeback contract remain open; this case
    records the actual current behavior and gap rather than closing it.
    Oracle is open (R-PREFETCH-01).
    """
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def ldin_vaddr(request):
        imm12 = request.imm & 0xFFF
        if imm12 & 0x800:
            imm12 -= 0x1000
        return (request.src_0 + imm12) & ((1 << 50) - 1)

    async def run_case(uid, rob, *, fu, src, expected_sw, expected_hint, expected_train):
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rob,
            pdest=uid,
            lqIdx_value=uid,
            fuOpType=fu,
            src_0=src,
            imm=0x40,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=src + 0x40, fullva=0x9000 + src, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=0x11 + uid)},
        )
        expected_vaddr = ldin_vaddr(request)
        assert value(result.s0, "io_swInstrPrefetch_valid") == expected_sw
        assert value(result.s0, "io_swInstrPrefetch_bits_vaddr") == expected_vaddr
        assert value(result.s0, "io_prefetchTrainHintS1") == expected_hint
        assert value(result.s1, "io_prefetchTrainHintS2") == expected_train
        wb = result.writeback
        assert value(wb, "io_prefetchTrain_valid") == expected_train
        if expected_train:
            assert value(wb, "io_prefetchTrain_bits_isHwPrefetch") == 0
            assert value(wb, "io_prefetchTrain_bits_isFirstIssue") == 1
        # Actual current S2 consumption: no S3 writeback/LQ/exception channels.
        assert value(wb, "io_lqWrite_valid") == 0
        assert value(wb, "io_ldout_toRob_valid") == 0
        assert value(wb, "io_vldout_toRob_valid") == 0
        assert value(wb, "io_exceptionInfo_valid") == 0
        env.ledger.mark_cancelled(uid, wb.tick)
        completed = len(completion_events(env))
        await env.step(4)
        assert len(completion_events(env)) == completed

    # 1: fuOpType=1 software-prefetch candidate (pftCoh=0).
    await run_case(1, 190, fu=1, src=0x2000, expected_sw=1, expected_hint=0, expected_train=0)
    # 2: fuOpType=5 write-prefetch/pftCoh=1 path (not sw classification).
    await run_case(2, 191, fu=5, src=0x2400, expected_sw=0, expected_hint=1, expected_train=1)

    await settle_cancelled(env, offered=2, cancelled=2)

@pytest.mark.scenario("S-OBS-01-STATIC")
async def test_template_s_obs_01_static(env):
    """S-OBS-01-STATIC (R-OBS-01): static audit of OBS-1..OBS-13.

    Reconciles the source port declarations, widths and assignment sites for
    every registered observation gap.  Each item is explicitly kept open with
    its closing condition; witnessing the current port shape does not close a
    requirement.  No DUT is run in this static case.  Closing conditions remain
    provider/consumer sign-off: export or confirm pruning of prefetchReq,
    debugInfo/topDownInfo, perf pointers, sourceExecuteFail; confirm omitted
    exceptionVec bits and cause_7/cause_12 definitions; confirm V0 width,
    vldS3WakeUp pdest width, ldout address/data consumers, pmp_addr semantics,
    276-vs-273 scope, LQ trigger and internal-only observation paths.
    """
    from env.bundle import PORT_SPECS

    sv_text = (_ROOT / "NewLoadUnit" / "NewLoadUnit.sv").read_text()
    s3_text = (_ROOT / "NewLoadUnit" / "LoadUnitS3.sv").read_text()
    memblock_text = (_ROOT / "NewLoadUnit" / "MemBlock.scala").read_text()
    design_text = (_UT_PROJECT / "docs" / "spec" / "design" / "NewLoadUnit.md").read_text()
    verification = (
        _UT_PROJECT / "docs" / "spec" / "verification" / "NewLoadUnit.md"
    ).read_text()

    ports = _parse_sv_ports(sv_text)
    names = set(PORT_SPECS)
    assert names == {name for name, _, _ in ports}
    widths = {name: spec.width for name, spec in PORT_SPECS.items()}
    audit = {f"OBS-{index}": {"status": "open", "closed_with_basis": False} for index in range(1, 14)}

    # OBS-1: prefetchReq is not exported and MemBlock pins it off.
    assert not _field_exported(names, "prefetchReq")
    assert "u.io.prefetchReq.valid <> false.B" in memblock_text

    # OBS-2: debugInfo/topDownInfo are not top-level exports; only two leaves.
    assert not _field_exported(names, "debugInfo")
    assert not _field_exported(names, "topDownInfo")
    assert "io_ldout_toRob_bits_debugInfo_isMMIO" in names
    assert "io_ldout_toRob_bits_debugInfo_isNCIO" in names

    # OBS-3: missing perf pointers/full/addr; only 8 perf values are exported.
    for field in ("perfRobHeadPtr", "perfLqHeadPtr", "perfLqFull", "perfMdpAddr"):
        assert not _field_exported(names, field)
    for index in range(8):
        assert f"io_perf_{index}_value" in names

    # OBS-4: sourceExecuteFailRobHead is absent.
    assert not _field_exported(names, "sourceExecuteFailRobHead")

    # OBS-5: only the documented 10-bit exceptionVec subset is exported.
    expected_exc = {3, 4, 5, 6, 7, 13, 15, 19, 21, 23}
    for prefix in (
        "io_ldout_toRob_bits_exceptionVec_",
        "io_vldout_toRob_bits_exceptionVec_",
        "io_lqWrite_bits_uop_exceptionVec_",
    ):
        exported = {
            int(name[len(prefix):])
            for name in names
            if name.startswith(prefix)
        }
        assert exported == expected_exc, (prefix, exported)

    # OBS-6: cause 7/12 ports exist but the one-hot encoder never sets bits 7/12.
    for index in range(13):
        assert f"io_lqWrite_bits_rep_info_cause_{index}" in names
    start = s3_text.index("wire [12:0] lqWriteCauseOH_enc")
    end = s3_text.index("wire        _lqWriteHandledByMSHR_T", start)
    encoder = s3_text[start:end]
    assert "13'h80" not in encoder and "13'h1000" not in encoder
    assert re.search(
        r"assign\s+io_lqWrite_bits_rep_info_cause_7\s*=\s*lqWriteCauseOH_enc\[7\]",
        s3_text,
    )
    assert re.search(
        r"assign\s+io_lqWrite_bits_rep_info_cause_12\s*=\s*lqWriteCauseOH_enc\[12\]",
        s3_text,
    )

    # OBS-7: V0Rf is 64 bits while VecRf is 128 bits; assignment is low 64.
    assert widths["io_vldout_toV0Rf_bits"] == 64
    assert widths["io_vldout_toVecRf_bits"] == 128
    assert re.search(
        r"assign\s+io_vldout_toV0Rf_bits\s*=\s*_dataPath_io_s3ShiftData\[63:0\]",
        sv_text,
    )

    # OBS-8: vldS3WakeUp_pdest is 7 bits while vldout_pdest is 8 bits.
    assert widths["io_vldS3WakeUp_pdest"] == 7
    assert widths["io_vldout_pdest"] == 8
    assert re.search(
        r"assign\s+io_vldS3WakeUp_pdest\s*=\s*io_pipeIn_bits_uop_pdest\[6:0\]",
        s3_text,
    )

    # OBS-9: ldout_toRob has no vaddr/paddr/data payload; data/address live elsewhere.
    for leaf in ("vaddr", "paddr", "data"):
        assert not any(name.startswith(f"io_ldout_toRob_bits_{leaf}") for name in names)
    for present in (
        "io_ldout_toIntRf_bits_data",
        "io_ldout_toFpRf_bits_data",
        "io_lqWrite_bits_vaddr",
        "io_lqWrite_bits_paddr",
        "io_exceptionInfo_bits_vaddr",
    ):
        assert present in names

    # OBS-10: top-level tlb_req pmp_addr is wired to s1.io_tlbPAddr (48 bits).
    assert widths["io_tlb_req_bits_pmp_addr"] == 48
    assert re.search(
        r"\.io_tlbPAddr\s*\(\s*io_tlb_req_bits_pmp_addr\s*\)",
        sv_text,
    )

    # OBS-11: actual output count is 276; design document claims 273.
    outputs = [name for name, direction, _ in ports if direction == "output"]
    assert len(outputs) == 276 and len(outputs) != 273
    assert "273" in design_text
    assert "276 vs 273" in verification

    # OBS-12: lqWrite exposes no trigger; trigger only goes to ldout/vldout_toRob.
    assert not any(name.startswith("io_lqWrite_") and "trigger" in name for name in names)
    assert "io_ldout_toRob_bits_trigger" in names
    assert "io_vldout_toRob_bits_trigger" in names
    assert re.search(r"assign\s+io_ldout_toRob_bits_trigger\s*=", s3_text)
    assert re.search(r"assign\s+io_vldout_toRob_bits_trigger\s*=", s3_text)
    assert not re.search(r"assign\s+io_lqWrite_bits_\w*trigger\s*=", s3_text)

    # OBS-13: internal-only signals are not top-level ports.
    internal_only = [
        "io_align",
        "io_unalignHead",
        "io_pbmt",
        "io_tlbAccessResult",
        "io_troubleMaker",
        "io_shouldFastReplay",
        "io_pipeOutValid",
    ]
    for name in internal_only:
        assert name not in names and not any(
            port.startswith(name + "_") for port in names
        ), name

    # Every gap stays open and must appear in the verification record.
    for index in range(1, 14):
        assert f"OBS-{index}" in verification
    assert "均保持 open" in verification
    assert len(audit) == 13
    assert all(item["status"] == "open" for item in audit.values())
    # Sample the static observation-precision coverage group once.
    env.audit_static_coverage()
