"""Environment self-checks for the mem_unit ToffeeUT project.

These cases run on the real Picker DUT only to prove that the environment
chain (drive -> per-edge monitor snapshot -> ``ut_check`` comparison), the
capture=False coverage audit path and the bounded/cleanup lifecycle work and
reject a single deviation.  They are marked ``selftest``/``envcheck`` and are
never DUT functional evidence.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.llc.testbenches.mem_unit.coverage import MemUnitCoverage, audit_traceability
from suites.cache.llc.testbenches.mem_unit.env import (
    INPUT_SCHEMAS,
    S4_TASK_FIELDS,
    S6_TASK_FIELDS,
    TASK_WIDTHS,
    W_DATA,
    MemUnitEnv,
    OutstandingObligationError,
    ResponseTimeoutError,
    Task,
    TransactionRequest,
    build_alloc_s4_request,
    build_alloc_s6_request,
    build_rn_rxdat_request,
    build_rn_rxrsp_request,
    build_sn_rxrsp_request,
    build_urgent_read_request,
    expected_port_table,
    output_width_table,
    validate_channel_payload,
    validate_port_contract,
)


# Distinctive legal field values (all inside the derived port widths) so a
# slot/field mix-up cannot accidentally match the expectation.
TASK = Task(
    set=0x1234,
    bank=0x2,
    tag=0x5A5A5A5,
    off=0x15,
    size=0x5,
    refillTask=1,
    bufID=0xA,
    reqID=0x321,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x123,
    srcID=0x456,
    txnID=0x789,
    homeNID=0x321,
    dbID=0xABC,
    fwdNID=0x111,
    fwdTxnID=0x222,
    chiOpcode=0x01,
    resp=0x4,
    fwdState=0x2,
    pCrdType=0x9,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=1,
    allowRetry=0,
    order=0x2,
    memAttr_allocate=1,
    memAttr_cacheable=1,
    memAttr_device=0,
    memAttr_ewa=1,
    snpAttr=1,
)

TASK_S4 = Task(
    set=0x0AAA,
    bank=0x1,
    tag=0x1234567,
    off=0x2A,
    reqID=0xABC,
    txnID=0x0F0,
    chiOpcode=0x1D,
    tgtID=0x055,
    srcID=0x0AA,
    homeNID=0x033,
    dbID=0x123,
    pCrdType=0x3,
)

ZERO_SLOT = {
    "valid": 0,
    "set": 0,
    "tag": 0,
    "opcode": 0,
    "reqID": 0,
    "w_datRsp": 0,
}


def _empty_mem_info() -> list[dict[str, int]]:
    return [dict(ZERO_SLOT) for _ in range(16)]


def _expected_s6_slot0(task: Task) -> list[dict[str, int]]:
    """Independent expectation for one s6 allocation into an empty buffer.

    Derived from the design spec FC-ALLOC-S6: the lowest empty slot (slot 0)
    captures the task identity and forces ``w_datRsp=1``; every other slot
    stays invalid/zero.  The value is computed only from the driven task, never
    from the DUT observation.
    """
    slot = {
        "valid": 1,
        "set": task.set,
        "tag": task.tag,
        "opcode": task.chiOpcode,
        "reqID": task.reqID,
        "w_datRsp": 1,
    }
    return [slot] + [_empty_mem_info()[i] for i in range(1, 16)]


def _expected_s4_slot0(task: Task, *, w_datRsp: int) -> list[dict[str, int]]:
    """Independent expectation for one s4 allocation into an empty buffer.

    Derived from FC-ALLOC-S4: slot 0 captures set/tag/opcode/reqID and the
    input ``w_datRsp`` state bit; every other slot stays invalid/zero.
    """
    slot = {
        "valid": 1,
        "set": task.set,
        "tag": task.tag,
        "opcode": task.chiOpcode,
        "reqID": task.reqID,
        "w_datRsp": w_datRsp,
    }
    return [slot] + [_empty_mem_info()[i] for i in range(1, 16)]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_port_contract_and_widths(mem_unit_env):
    """Binding metadata and sampled widths must match the derived spec."""
    counts = validate_port_contract(mem_unit_env.dut)
    table = expected_port_table()
    assert counts["total"] == len(table)
    assert counts["inputs"] + counts["outputs"] == len(table)

    snapshot = await mem_unit_env.reset()
    assert mem_unit_env.check_output_widths(snapshot) == []
    assert snapshot.valid_slots() == []

    # Negative control: a clipped output width must be reported separately and
    # never folded into a zero-filled comparison.
    port_name, spec_width = output_width_table()["txreq.set"]
    assert port_name == "io_txreq_bits_set"
    clipped = replace(
        snapshot,
        widths={**snapshot.widths, "txreq.set": snapshot.widths["txreq.set"] - 1},
    )
    gaps = mem_unit_env.check_output_widths(clipped)
    assert len(gaps) == 1
    assert port_name in gaps[0]
    assert "not observable" not in gaps[0]

    # Controlled spec-width snapshot: the legal comparison passes, then only
    # the restored high bit is flipped and the same field comparison fails.
    expected_txreq = {key: 0 for key in snapshot.txreq}
    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, snapshot)

    restored_txreq = dict(snapshot.txreq)
    restored_txreq["set"] ^= 1 << (spec_width - 1)
    restored = replace(snapshot, txreq=restored_txreq)
    assert mem_unit_env.check_output_widths(restored) == []
    with pytest.raises(ScoreboardMismatch, match="M-TXREQ-ARB-FIELDS"):
        mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, restored)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_snapshots_are_deeply_immutable(mem_unit_env):
    """Each retained edge snapshot detaches and rejects mutation of its fields."""
    first = await mem_unit_env.reset()
    assert first.inputs["txreq_ready"]["ready"] == 0

    with pytest.raises(TypeError):
        first.txreq["valid"] = 1
    with pytest.raises(TypeError):
        first.inputs["txreq_ready"]["ready"] = 1
    with pytest.raises(TypeError):
        first.widths["txreq.set"] = 0
    with pytest.raises(TypeError):
        first.raw["txreq"] = {}

    mem_unit_env.set_txreq_ready(1)
    later = await mem_unit_env.tick()
    assert first.inputs["txreq_ready"]["ready"] == 0
    assert later.inputs["txreq_ready"]["ready"] == 1
    assert first.txreq["valid"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_alloc_s6_observation_and_comparison(mem_unit_env):
    """Known-good s6 allocation is driven, observed and compared; single-field
    deviations of the same snapshot are rejected at the comparison point."""
    reset_snapshot = await mem_unit_env.reset()
    assert reset_snapshot.valid_slots() == []
    assert reset_snapshot.txreq["valid"] == 0
    assert reset_snapshot.txdat["valid"] == 0
    assert reset_snapshot.bypass_data_0["valid"] == 0
    assert reset_snapshot.bypass_data_1["valid"] == 0

    snapshot = await mem_unit_env.alloc_s6(
        TASK, data_0=0x0123456789ABCDEF, data_1=0xFEDCBA9876543210
    )
    # Completion timing: the helper returns at the first edge after the drive
    # window (no polling until the expected value appears).
    assert snapshot.cycle == reset_snapshot.cycle + 1
    expected = _expected_s6_slot0(TASK)

    # Positive control: the full 16-slot memInfo observation matches.
    mem_unit_env.check_mem_info("M-ALLOC-S6-SLOT", expected, snapshot)
    mem_unit_env.check_mem_info("M-ALLOC-S6-FIELDS", expected, snapshot)

    # The single-cycle pulse was accepted once: the next edge keeps slot 0
    # only and never allocates a second slot.
    next_snapshot = await mem_unit_env.tick()
    assert next_snapshot.cycle == snapshot.cycle + 1
    mem_unit_env.check_mem_info("M-ALLOC-S6-COUNT", expected, next_snapshot)

    # Reset clears the non-empty buffer.
    cleared = await mem_unit_env.reset()
    mem_unit_env.check_mem_info("M-ALLOC-S6-COUNT", _empty_mem_info(), cleared)

    # Negative control: one wrong field in the expected observation.
    wrong_field = [dict(slot) for slot in expected]
    wrong_field[0]["reqID"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-ALLOC-S6-FIELDS"):
        mem_unit_env.check_mem_info("M-ALLOC-S6-FIELDS", wrong_field, snapshot)

    # Negative control: same fields, total unchanged, but recorded in the
    # wrong slot identity (ownership error).
    wrong_slot = [dict(slot) for slot in expected]
    wrong_slot[0], wrong_slot[1] = dict(wrong_slot[1]), dict(wrong_slot[0])
    with pytest.raises(ScoreboardMismatch, match="M-ALLOC-S6-SLOT"):
        mem_unit_env.check_mem_info("M-ALLOC-S6-SLOT", wrong_slot, snapshot)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_alloc_s4_known_answer_variation(mem_unit_env):
    """A different legal input history (s4 state from input) must compare
    against its own independent expectation, not a fixed s6 answer."""
    expected_0 = _expected_s4_slot0(TASK_S4, w_datRsp=0)
    await mem_unit_env.reset()
    snapshot_0 = await mem_unit_env.alloc_s4(
        TASK_S4, s_issueDat=1, w_datRsp=0, w_dbid=0, w_comp=0
    )
    mem_unit_env.check_mem_info("M-ALLOC-S4-SLOT", expected_0, snapshot_0)
    mem_unit_env.check_mem_info("M-ALLOC-S4-STATE", expected_0, snapshot_0)

    expected_1 = _expected_s4_slot0(TASK_S4, w_datRsp=1)
    await mem_unit_env.reset()
    snapshot_1 = await mem_unit_env.alloc_s4(
        TASK_S4, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1
    )
    mem_unit_env.check_mem_info("M-ALLOC-S4-SLOT", expected_1, snapshot_1)
    mem_unit_env.check_mem_info("M-ALLOC-S4-STATE", expected_1, snapshot_1)

    # Negative control: only the input-driven w_datRsp bit is wrong.
    with pytest.raises(ScoreboardMismatch, match="M-ALLOC-S4-STATE"):
        mem_unit_env.check_mem_info("M-ALLOC-S4-STATE", expected_0, snapshot_1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_channel_comparisons_after_reset(mem_unit_env):
    """Idle txreq/txdat/bypass snapshots compare as independent zeros and a
    single-field deviation is rejected on the same comparison path."""
    snapshot = await mem_unit_env.reset()

    expected_txreq = {key: 0 for key in snapshot.txreq}
    expected_txdat = {key: 0 for key in snapshot.txdat}
    expected_bypass0 = {key: 0 for key in snapshot.bypass_data_0}
    expected_bypass1 = {key: 0 for key in snapshot.bypass_data_1}

    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, snapshot)
    mem_unit_env.check_txdat("M-TXDAT-ARB-FIELDS", expected_txdat, snapshot)
    mem_unit_env.check("M-BYPASS-UR-FIELDS", expected_bypass0, snapshot.bypass_data_0)
    mem_unit_env.check("M-BYPASS-UR-FIELDS", expected_bypass1, snapshot.bypass_data_1)

    wrong_txreq = replace(
        snapshot, txreq={**snapshot.txreq, "txnID": snapshot.txreq["txnID"] ^ 1}
    )
    with pytest.raises(ScoreboardMismatch, match="M-TXREQ-ARB-FIELDS"):
        mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, wrong_txreq)

    wrong_txdat = replace(
        snapshot, txdat={**snapshot.txdat, "data_0": snapshot.txdat["data_0"] ^ 1}
    )
    with pytest.raises(ScoreboardMismatch, match="M-TXDAT-ARB-FIELDS"):
        mem_unit_env.check_txdat("M-TXDAT-ARB-FIELDS", expected_txdat, wrong_txdat)

    wrong_bypass = {
        **snapshot.bypass_data_0,
        "txnID": snapshot.bypass_data_0["txnID"] ^ 1,
    }
    with pytest.raises(ScoreboardMismatch, match="M-BYPASS-UR-FIELDS"):
        mem_unit_env.check("M-BYPASS-UR-FIELDS", expected_bypass0, wrong_bypass)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_api_validation_boundaries():
    """Unknown, missing and out-of-range fields are rejected at the API
    boundary before any request can reach the DUT; complete payloads pass."""
    full = {
        "valid": 1,
        "task": TASK.s6_dict(),
        "data": {"data_0": 0x1234, "data_1": 0x5678},
    }
    assert validate_channel_payload("alloc_s6", full) == full
    assert TransactionRequest.from_mapping("alloc_s6", full).payload == full

    # Unknown top-level and nested keys.
    with pytest.raises(ValueError, match="unknown fields"):
        validate_channel_payload("alloc_s6", {**full, "ghost": 1})
    bad_task = {**TASK.s6_dict(), "ghost": 1}
    with pytest.raises(ValueError, match="unknown fields"):
        validate_channel_payload("alloc_s6", {**full, "task": bad_task})

    # Missing top-level and nested fields (never silently zero-filled).
    no_data = {key: value for key, value in full.items() if key != "data"}
    with pytest.raises(ValueError, match="missing field"):
        validate_channel_payload("alloc_s6", no_data)
    missing_task_key = {
        key: value for key, value in TASK.s6_dict().items() if key != "reqID"
    }
    with pytest.raises(ValueError, match="missing field"):
        validate_channel_payload("alloc_s6", {**full, "task": missing_task_key})

    # Out-of-range, wrong type and unknown channel.
    too_wide = {
        **full,
        "task": {**TASK.s6_dict(), "set": 1 << TASK_WIDTHS["set"]},
    }
    with pytest.raises(ValueError, match="out of range"):
        validate_channel_payload("alloc_s6", too_wide)
    with pytest.raises(ValueError, match="out of range"):
        validate_channel_payload(
            "alloc_s6",
            {**full, "data": {"data_0": 1 << W_DATA, "data_1": 0}},
        )
    with pytest.raises(ValueError, match="expected int"):
        validate_channel_payload("alloc_s6", {**full, "valid": True})
    with pytest.raises(ValueError, match="unknown transaction channel"):
        validate_channel_payload("control", {"clock": 0, "reset": 0})

    # Strict task factory: full channel field set only, no unknown/missing keys.
    assert Task.from_fields(TASK.s6_dict(), channel="s6") == TASK
    s4_fields = {name: getattr(TASK_S4, name) for name in S4_TASK_FIELDS}
    assert Task.from_fields(s4_fields, channel="s4") == TASK_S4
    with pytest.raises(ValueError, match="missing fields"):
        Task.from_fields(missing_task_key, channel="s6")
    with pytest.raises(ValueError, match="unknown fields"):
        Task.from_fields(bad_task, channel="s6")
    with pytest.raises(ValueError, match="unknown fields"):
        Task.from_fields(
            {**{name: 0 for name in S6_TASK_FIELDS}, "bogus": 0}, channel="s4"
        )
    with pytest.raises(ValueError, match="out of range"):
        Task.from_fields(too_wide["task"], channel="s6")

    # Builders validate scalar fields and keep the complete channel shape.
    req = build_alloc_s6_request(TASK, data_0=0x11, data_1=0x22)
    assert req.channel == "alloc_s6"
    assert set(req.payload["task"]) == set(S6_TASK_FIELDS)
    assert set(req.payload) == set(INPUT_SCHEMAS["alloc_s6"])
    with pytest.raises(ValueError, match="out of range"):
        build_alloc_s6_request(TASK, data_0=1 << W_DATA, data_1=0)
    with pytest.raises(TypeError, match="Task"):
        build_alloc_s4_request({"set": 0}, w_datRsp=0)
    # Every request builder is publicly callable and returns a validated request.
    assert build_urgent_read_request(
        set=1, bank=1, tag=2, tgtID=3, srcID=4, txnID=5, pCrdType=6
    ).channel == "urgent_read_req"
    assert build_sn_rxrsp_request(txnID=1, dbID=2, opcode=0x04).channel == "sn_rxrsp"
    assert build_rn_rxdat_request(
        txnID=1, resp=0x4, dataID=1, data=0xAA
    ).channel == "rn_rxdat"
    assert build_rn_rxrsp_request(txnID=1).channel == "rn_rxrsp"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_offer_receive_finish(mem_unit_env):
    """Offer, acceptance, response and finish are distinct steps: a request is
    driven once, the first valid&&ready txreq is the response, the slot release
    completes the obligation and finish checks conservation without fabrication.
    """
    idle = await mem_unit_env.reset()
    assert mem_unit_env.outstanding == []

    # Missing respInfo fields must be rejected rather than zero-filled.
    with pytest.raises(TypeError):
        mem_unit_env.set_resp_info(0, valid=1)
    with pytest.raises(ValueError, match="out of range"):
        mem_unit_env.set_resp_info(16, valid=0, opcode=0, reqID=0, w_snpRsp=0, w_compdata=0)

    request = build_alloc_s6_request(TASK, data_0=0x11, data_1=0x22)
    result = await mem_unit_env.offer(request)
    assert result.request is request
    assert result.accepted is True
    assert result.acceptance_basis == "sampled-edge"
    assert result.offered_cycle == idle.cycle
    assert result.sampled_cycle == idle.cycle + 1
    mem_unit_env.check_mem_info("M-ALLOC-S6-FIELDS", _expected_s6_slot0(TASK), result.snapshot)
    assert mem_unit_env.check_output_widths(result.snapshot) == []
    assert result.widths == result.snapshot.widths
    assert result.widths["txreq.set"] == output_width_table()["txreq.set"][1]
    assert len(mem_unit_env.outstanding) == 1
    record = mem_unit_env.outstanding[0]
    assert record.state == "accepted"
    assert record.channel == "alloc_s6"
    assert record.identity["reqID"] == TASK.reqID
    assert record.accepted_cycle == result.sampled_cycle

    # Presented with ready=0 is not a response: the bounded wait raises.
    with pytest.raises(ResponseTimeoutError, match="no txreq response within 2 cycles"):
        await mem_unit_env.receive("txreq", timeout_cycles=2)

    # The first valid && ready handshake is the response, carrying widths.
    mem_unit_env.set_txreq_ready(1)
    response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert response.kind == "txreq"
    assert response.handshake is True
    assert response.widths["txreq.set"] == output_width_table()["txreq.set"][1]
    expected_txreq = {key: 0 for key in response.payload}
    expected_txreq.update(
        {
            "valid": 1,
            "set": TASK.set,
            "bank": TASK.bank,
            "tag": TASK.tag,
            "size": TASK.size,
            "tgtID": TASK.tgtID,
            "srcID": TASK.srcID,
            "txnID": TASK.txnID,
            "chiOpcode": TASK.chiOpcode,
            "pCrdType": TASK.pCrdType,
            "expCompAck": TASK.expCompAck,
            "allowRetry": TASK.allowRetry,
            "order": TASK.order,
            "memAttr_allocate": TASK.memAttr_allocate,
            "memAttr_cacheable": TASK.memAttr_cacheable,
            "memAttr_device": TASK.memAttr_device,
            "memAttr_ewa": TASK.memAttr_ewa,
            "snpAttr": TASK.snpAttr,
        }
    )
    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, response.snapshot)

    # Negative control: consuming the first response does not leave or create a
    # duplicate response.  A second bounded receive must observe silence.
    with pytest.raises(ResponseTimeoutError, match="no txreq response within 1 cycles"):
        await mem_unit_env.receive("txreq", timeout_cycles=1)

    # A non-0x1D txreq handshake releases the slot at that edge, completing the
    # allocation obligation; finish observes a quiet, conserved end state.
    assert mem_unit_env.outstanding == []
    assert response.post_snapshot.valid_slots() == []
    mem_unit_env.set_txreq_ready(0)
    final_snapshot = await mem_unit_env.finish(
        timeout_cycles=2, observe_cycles=2, expected_outstanding=0, expect_quiet=True
    )
    assert final_snapshot.valid_slots() == []
    assert mem_unit_env.check_output_widths(final_snapshot) == []

    # An accepted allocation that never releases stays outstanding; finish
    # reports it instead of fabricating completion, and reset cancels it.
    await mem_unit_env.alloc_s6(TASK, data_0=0x33, data_1=0x44)
    assert len(mem_unit_env.outstanding) == 1
    with pytest.raises(OutstandingObligationError, match="expected 0 outstanding"):
        await mem_unit_env.finish(timeout_cycles=2, observe_cycles=0, expected_outstanding=0)
    cleared = await mem_unit_env.reset()
    assert mem_unit_env.outstanding == []
    assert mem_unit_env.obligations[-1].state == "cancelled"
    assert cleared.valid_slots() == []


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_urgent_read_acceptance(mem_unit_env):
    """urgentRead distinguishes presented from accepted via io_urgentRead_ready;
    txreq carries the spec fixed values and no buffer slot is allocated."""
    await mem_unit_env.reset()
    urgent = build_urgent_read_request(
        set=0x0111,
        bank=0x1,
        tag=0x0222,
        tgtID=0x033,
        srcID=0x044,
        txnID=0x055,
        pCrdType=0x6,
    )
    mem_unit_env.set_txreq_ready(0)
    blocked = await mem_unit_env.offer(urgent)
    assert blocked.accepted is False
    assert blocked.acceptance_basis == "urgent-read-ready"
    assert blocked.snapshot.urgent_read_ready == 0
    assert blocked.snapshot.txreq["valid"] == 1
    assert blocked.snapshot.valid_slots() == []

    mem_unit_env.set_txreq_ready(1)
    accepted = await mem_unit_env.offer(urgent)
    assert accepted.accepted is True
    assert accepted.acceptance_basis == "urgent-read-ready"
    assert accepted.snapshot.urgent_read_ready == 1
    expected_txreq = {key: 0 for key in accepted.snapshot.txreq}
    expected_txreq.update(
        {
            "valid": 1,
            "set": urgent.payload["set"],
            "bank": urgent.payload["bank"],
            "tag": urgent.payload["tag"],
            "size": 0x6,
            "tgtID": urgent.payload["tgtID"],
            "srcID": urgent.payload["srcID"],
            "txnID": urgent.payload["txnID"],
            "chiOpcode": 0x04,
            "pCrdType": urgent.payload["pCrdType"],
            "allowRetry": 1,
        }
    )
    mem_unit_env.check_txreq("M-TXREQ-URGENT-FIELDS", expected_txreq, accepted.snapshot)
    assert accepted.snapshot.valid_slots() == []

    # urgentRead is a combinational pass-through, not an outstanding buffer
    # transaction; after deassertion the channel settles.
    assert mem_unit_env.outstanding == []
    mem_unit_env.set_txreq_ready(0)
    final_snapshot = await mem_unit_env.finish(
        timeout_cycles=1, observe_cycles=1, expected_outstanding=0, expect_quiet=True
    )
    assert final_snapshot.txreq["valid"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_lifecycle_cleanup_and_bounded_history(mem_unit_native_dut, mem_unit_ut_check):
    """The context manager starts one Execution and releases monitor ->
    Execution -> backend; history stays bounded across many edges."""
    mem_env = MemUnitEnv(mem_unit_native_dut, check=mem_unit_ut_check)
    assert mem_env._execution is None
    assert mem_env._backend is None
    assert mem_env._exit_stack is None
    assert mem_env.history == []

    async with mem_env:
        assert mem_env._execution is not None
        assert mem_env._backend is not None
        await mem_env.reset()
        await mem_env.alloc_s6(TASK, data_0=0x1, data_1=0x2)
        assert len(mem_env.history) >= 3

        last = await mem_env.tick(cycles=515)
        assert last.cycle == mem_env.history[-1].cycle
        assert len(mem_env.history) == 512

    assert mem_env._execution is None
    assert mem_env._backend is None
    assert mem_env._exit_stack is None


class BodyError(RuntimeError):
    """First error raised inside a test body."""


class CleanupError(RuntimeError):
    """Separate error raised during environment cleanup."""


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_body_error_preserved_and_cleanup_runs(mem_unit_native_dut, mem_unit_ut_check):
    """A body error propagates unchanged while the environment still closes."""
    mem_env = MemUnitEnv(mem_unit_native_dut, check=mem_unit_ut_check)
    with pytest.raises(BodyError, match="first body error") as excinfo:
        async with mem_env:
            await mem_env.reset()
            raise BodyError("first body error")
    assert str(excinfo.value) == "first body error"
    assert mem_env._execution is None
    assert mem_env._backend is None
    assert mem_env._exit_stack is None


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_cleanup_error_reported_separately(mem_unit_native_dut, mem_unit_ut_check):
    """An error raised only during cleanup is reported as its own error."""
    mem_env = MemUnitEnv(mem_unit_native_dut, check=mem_unit_ut_check)

    async def failing_cleanup() -> None:
        raise CleanupError("cleanup-only error")

    with pytest.raises(CleanupError, match="cleanup-only error") as excinfo:
        async with mem_env:
            await mem_env.reset()
            mem_env._exit_stack.push_async_callback(failing_cleanup)
    assert str(excinfo.value) == "cleanup-only error"
    assert mem_env._execution is None
    assert mem_env._backend is None
    assert mem_env._exit_stack is None


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_body_error_kept_when_cleanup_also_fails(mem_unit_native_dut, mem_unit_ut_check):
    """When both fail, the cleanup error propagates and the first body error
    stays reachable in the exception context."""
    mem_env = MemUnitEnv(mem_unit_native_dut, check=mem_unit_ut_check)

    async def failing_cleanup() -> None:
        raise CleanupError("cleanup error after body failure")

    with pytest.raises(CleanupError, match="cleanup error after body failure") as excinfo:
        async with mem_env:
            await mem_env.reset()
            mem_env._exit_stack.push_async_callback(failing_cleanup)
            raise BodyError("body error before cleanup")
    context = excinfo.value.__context__
    assert isinstance(context, BodyError)
    assert str(context) == "body error before cleanup"
    assert mem_env._execution is None
    assert mem_env._backend is None
    assert mem_env._exit_stack is None


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_audit_group_hits():
    """Auxiliary capture=False coverage sampling reports exactly the sampled
    bins; formal DUT groups stay untouched during self-checks."""
    cov = MemUnitCoverage(instance_prefix="env_selftest", run_id="selftest")
    first = {
        "requirement_closure_ok": True,
        "reference_pairing_ok": True,
        "scenario_status_ok": False,
        "coverage_link_ok": True,
    }
    result = cov.sample_audit(first)
    assert result == first

    report = cov.report()
    audit_report = report["AUX-COVERAGE-AUDIT"]
    counts = audit_report["points"][0]["counts"]
    assert counts == {
        "requirement_closure_ok": 1,
        "reference_pairing_ok": 1,
        "scenario_status_ok": 0,
        "coverage_link_ok": 1,
    }
    assert cov.audit.samples == 3
    assert cov.audit.point_coverage("traceability_audit") == 75.0
    assert cov.audit.goal_met is False

    cov.sample_audit({**first, "scenario_status_ok": True})
    assert cov.audit.samples == 7
    assert cov.audit.point_coverage("traceability_audit") == 100.0
    assert cov.audit.goal_met is True
    assert cov.audit.report()["points"][0]["counts"] == {
        "requirement_closure_ok": 2,
        "reference_pairing_ok": 2,
        "scenario_status_ok": 1,
        "coverage_link_ok": 2,
    }

    for attr, name in MemUnitCoverage.FORMAL_ATTRS:
        assert getattr(cov, attr).samples == 0, f"{name} captured during selftest"
        assert report[name]["points"]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_traceability_audit_and_open_legal_domain():
    """The real traceability audit closes planned CKs while open CKs stay open."""
    result = audit_traceability()
    assert result["ok"] is True
    assert result["requirement_closure_ok"] is True
    assert result["reference_pairing_ok"] is True
    assert result["scenario_status_ok"] is True
    assert result["coverage_link_ok"] is True
    assert len(result["declared_cks"]) == 26
    assert set(result["declared_cks"]) - set(result["planned_cks"]) == {
        "CK-TXREQ-STABLE",
        "CK-RESET-INFLIGHT",
        "CK-LEGAL-DOMAIN",
    }

    cov = MemUnitCoverage(instance_prefix="env_audit", run_id="selftest")
    sampled = cov.sample_audit()
    assert sampled == result
    report = cov.report()["AUX-COVERAGE-AUDIT"]
    assert report["points"][0]["counts"] == {
        "requirement_closure_ok": 1,
        "reference_pairing_ok": 1,
        "scenario_status_ok": 1,
        "coverage_link_ok": 1,
    }
    assert report["points"][1]["counts"] == {"open_contract_not_measured": 0}
    assert cov.audit.point_coverage("traceability_audit") == 100.0
    assert cov.audit.goal_met is True
    for attr, name in MemUnitCoverage.FORMAL_ATTRS:
        assert getattr(cov, attr).samples == 0, f"{name} captured during audit"
    with pytest.raises(KeyError, match="coverage sample missing keys"):
        cov.sample_alloc({})
