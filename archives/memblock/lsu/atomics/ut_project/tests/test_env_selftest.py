"""Environment self-checks: known correct/wrong samples for the AtomicsUnit env.

These tests validate only the request/sample/compare chain and its
discrimination against single-sided deviations; they are not DUT functional
scenario credit.
"""

from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
    SIZE_B,
    SIZE_W,
    OUTPUT_PINS,
    SPEC_WIDTHS,
    DcacheResponse,
    DtlbsResponse,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
)


def _expected_amo_add_w():
    """Independent hand-computed expectations for one AMO.ADD.W transaction."""
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        src0=0x1040,
        rob_idx_flag=1,
        rob_idx_value=0x21,
        rob_idx_is_former=1,
        pdest=0x33,
    )
    std_value = 0xDEADBEEFCAFEBABE
    word = std_value & 0xFFFFFFFF
    broadcast = (word << 96) | (word << 64) | (word << 32) | word
    paddr = 0x8058
    fullva = 0x1040
    rob = {"robIdx_flag": 1, "robIdx_value": 0x21, "robIdx_isFormer": 1}
    exceptions = {f"exceptionVec_{i}": 0 for i in (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)}
    expected = {
        "sta_accept": [{
            "cycle": 1,
            "fu_op_type": sta.fu_op_type,
            "src0": sta.src0,
            "rob_idx_flag": 1,
            "rob_idx_value": 0x21,
            "rob_idx_is_former": 1,
            "pdest": 0x33,
        }],
        "std_sent": [{
            "cycle": 2,
            "lane": 0,
            "uop_idx": 0,
            "src0": std_value,
            "delay_cycles": 0,
        }],
        "dtlb_requests": [
            {"valid": 1, "vaddr": fullva & ((1 << 50) - 1), "fullva": fullva,
             "cmd": 5, "cycle": 2, **rob},
            {"valid": 1, "vaddr": fullva & ((1 << 50) - 1), "fullva": fullva,
             "cmd": 5, "cycle": 3, **rob},
        ],
        "dcache_req": [{
            "valid": 1,
            "cmd": 9,  # M_XA_ADD inferred from design spec/RTL mapping
            "vaddr": fullva,
            "addr": paddr & ~0x3F,
            "word_idx": (paddr >> 3) & 0x7,
            "amo_data": broadcast,
            "amo_mask": 0xF << (paddr & 0x7),
            "amo_cmp": broadcast,
            "cycle": 5,
        }],
        "to_rob": [{
            "cycle": 8,
            "valid": 1,
            **rob,
            **exceptions,
            "trigger": 0xF,
            "isMMIO": 0,
        }],
        "to_int_rf": [{
            "cycle": 8,
            "valid": 1,
            "pdest": 0x33,
            # W sign extension of 0x87654321 selected at paddr[2:0]*8 = 0
            "data": 0xFFFFFFFF87654321,
        }],
        "feedback_valid_cycles": [3],
        "flush_valid_cycles": [],
        "exception_info": [],
    }
    return sta, std_value, expected


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_known_correct_and_wrong_samples(env):
    sta, std_value, expected = _expected_amo_add_w()
    env.set_static(sbuf_empty=1)
    result = await env.execute_transaction(
        sta,
        stds=[StdRequest(lane=0, uop_idx=0, src0=std_value, delay_cycles=0)],
        dtlb_responses=[DtlbsResponse(
            paddr=0x8058, gpaddr=0x123456789ABC0000, fullva=0x1040,
            pbmt=0, miss=0, is_vs_nonleaf=0,
        )],
        dcache_responses=[DcacheResponse(
            data=0x00000000000000000000000087654321, id=0,
        )],
        max_cycles=40,
        observe_cycles=2,
    )
    assert result.completed

    # Known-correct samples are accepted at each declared comparison point.
    env.compare("M-ACCEPT-IN-LATCH", expected=expected["sta_accept"],
                actual=result.sta_accept_events)
    env.compare("M-STD-NONCAS-SLOT", expected=expected["std_sent"],
                actual=result.std_sent)
    env.compare("M-TLB-REQ-FIELDS", expected=expected["dtlb_requests"],
                actual=result.dtlb_requests)
    env.compare("M-CACHE-REQ-CMD", expected=expected["dcache_req"],
                actual=result.dcache_req_handshakes)
    env.compare("M-CACHE-REQ-ADDR", expected=expected["dcache_req"],
                actual=result.dcache_req_handshakes)
    env.compare("M-CACHE-REQ-DATA", expected=expected["dcache_req"],
                actual=result.dcache_req_handshakes)
    env.compare("M-CACHE-REQ-MASK", expected=expected["dcache_req"],
                actual=result.dcache_req_handshakes)
    env.compare("M-WB-ROB-NORMAL-COUNT", expected=1,
                actual=len(result.to_rob_events))
    env.compare("M-WB-ROB-NORMAL-FIELDS", expected=expected["to_rob"],
                actual=result.to_rob_events)
    env.compare("M-WB-INT-COUNT", expected=1,
                actual=len(result.to_int_rf_events))
    env.compare("M-WB-INT-FIELDS", expected=expected["to_int_rf"],
                actual=result.to_int_rf_events)
    env.compare("M-WB-FEEDBACK-DELAY", expected=expected["feedback_valid_cycles"],
                actual=result.feedback_slow_valid_cycles)
    env.compare("M-SBUF-EMPTY-NOFLUSH", expected=expected["flush_valid_cycles"],
                actual=result.flush_sbuffer_valid_cycles)
    env.compare("M-CACHE-RESP-FINISH", expected=expected["exception_info"],
                actual=result.exception_info_events)

    # Single-deviation negative controls must fail at the matching matrix id.
    wrong_pdest = [dict(result.to_int_rf_events[0], pdest=0x34)]
    with pytest.raises(ScoreboardMismatch, match="M-WB-INT-FIELDS"):
        env.compare("M-WB-INT-FIELDS", expected=expected["to_int_rf"],
                    actual=wrong_pdest)

    wrong_identity = [dict(item, robIdx_value=0x22) for item in result.to_rob_events]
    with pytest.raises(ScoreboardMismatch, match="M-WB-ROB-NORMAL-FIELDS"):
        env.compare("M-WB-ROB-NORMAL-FIELDS", expected=expected["to_rob"],
                    actual=wrong_identity)

    wrong_data = [dict(result.to_int_rf_events[0], data=0x87654321)]
    with pytest.raises(ScoreboardMismatch, match="M-WB-INT-FIELDS"):
        env.compare("M-WB-INT-FIELDS", expected=expected["to_int_rf"],
                    actual=wrong_data)

    wrong_dtlb = [
        dict(result.dtlb_requests[0], cmd=4),
        dict(result.dtlb_requests[1], cmd=4),
    ]
    with pytest.raises(ScoreboardMismatch, match="M-TLB-REQ-FIELDS"):
        env.compare("M-TLB-REQ-FIELDS", expected=expected["dtlb_requests"],
                    actual=wrong_dtlb)

    # Missing response and extra response with same total accounted separately.
    with pytest.raises(ScoreboardMismatch, match="M-WB-ROB-NORMAL-COUNT"):
        env.compare("M-WB-ROB-NORMAL-COUNT", expected=1, actual=0)
    with pytest.raises(ScoreboardMismatch, match="M-WB-ROB-NORMAL-COUNT"):
        env.compare("M-WB-ROB-NORMAL-COUNT", expected=1, actual=2)

    # Same content moved by one cycle must fail timing-aware comparison.
    moved = [dict(result.to_rob_events[0], cycle=9)]
    with pytest.raises(ScoreboardMismatch, match="M-WB-ROB-NORMAL-FIELDS"):
        env.compare("M-WB-ROB-NORMAL-FIELDS", expected=expected["to_rob"],
                    actual=moved)

    # Wrong broadcast / mask samples are rejected.
    wrong_mask = [dict(result.dcache_req_handshakes[0], amo_mask=0x1)]
    with pytest.raises(ScoreboardMismatch, match="M-CACHE-REQ-MASK"):
        env.compare("M-CACHE-REQ-MASK", expected=expected["dcache_req"],
                    actual=wrong_mask)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_width_report_accepts_spec_and_flags_missing(env):
    """Width observation is separate from payload comparison and adapts to binding."""
    sta = StaRequest(fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_B),
                     src0=0x1000, rob_idx_value=7, pdest=5)
    result = await env.execute_transaction(
        sta,
        dtlb_responses=[DtlbsResponse(paddr=0x2000, fullva=0x1000)],
        dcache_responses=[DcacheResponse(data=0x1122334455667788, id=0)],
        max_cycles=40,
    )
    snapshot = result.last_snapshot()
    report = env.binding_width_report(snapshot)
    assert report["complete"] is True
    assert report["missing"] == {} and report["extra"] == {}
    for field_name, pin in OUTPUT_PINS.items():
        assert report["observed"][field_name] == SPEC_WIDTHS[pin]

    # Synthetic clipped output: high 64 bits of amo_data missing must be reported
    # separately, while the remaining fields still form a comparable payload.
    clipped = {
        field_name: SimpleNamespace(width=SPEC_WIDTHS[pin])
        for field_name, pin in OUTPUT_PINS.items()
    }
    clipped["dcache_req_amo_data"] = SimpleNamespace(width=64)
    bad_report = env.binding_width_report(clipped)
    assert bad_report["complete"] is False
    assert bad_report["missing"]["dcache_req_amo_data"] == {
        "spec": 128, "sampled": 64, "missing_bits": 64,
    }
    # Payload compare still rejects a truncated value using a 128-bit expectation.
    with pytest.raises(ScoreboardMismatch, match="M-CACHE-REQ-DATA"):
        env.compare("M-CACHE-REQ-DATA", expected={"amo_data": 1 << 100},
                    actual={"amo_data": (1 << 100) & ((1 << 64) - 1)})

    # A restored 128-bit value compares its high bit through the same path.
    env.compare("M-CACHE-REQ-DATA", expected={"amo_data": 1 << 100},
                actual={"amo_data": 1 << 100})


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_reset_clears_visible_state(env):
    await env.reset()
    record = await env.step()
    snap = record.outputs
    visible = {
        "in_ready": snap["in_ready"].as_int(),
        "toRob_valid": snap["toRob_valid"].as_int(),
        "toIntRf_valid": snap["toIntRf_valid"].as_int(),
        "dtlb_req_valid": snap["dtlb_req_valid"].as_int(),
        "dcache_req_valid": snap["dcache_req_valid"].as_int(),
        "excinfo_valid": snap["excinfo_valid"].as_int(),
        "feedback_slow_valid": snap["feedback_slow_valid"].as_int(),
    }
    env.compare("M-RESET-IDLE-OUT", expected={
        "in_ready": 1, "toRob_valid": 0, "toIntRf_valid": 0,
        "dtlb_req_valid": 0, "dcache_req_valid": 0,
        "excinfo_valid": 0, "feedback_slow_valid": 0,
    }, actual=visible)



class _ControlledValue:
    """Controlled spec-width LogicValue stand-in for width/restore self-checks."""

    def __init__(self, width: int, value: int = 0):
        self.width = width
        self._value = value
        self.is_known = True

    def as_int(self) -> int:
        return self._value


def _controlled_output_snapshot(*, widths=None, overrides=None):
    widths = widths or {}
    overrides = overrides or {}
    return {
        field_name: _ControlledValue(
            widths.get(field_name, SPEC_WIDTHS[pin]),
            overrides.get(field_name, 0),
        )
        for field_name, pin in OUTPUT_PINS.items()
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_controlled_spec_width_restored_bit(env):
    """A spec-width controlled snapshot passes; flipping only a restored bit fails."""
    full_value = (1 << 100) | 0x5
    good = _controlled_output_snapshot(
        overrides={"dcache_req_amo_data": full_value, "dcache_req_amo_mask": 0xF}
    )
    report = env.binding_width_report(good)
    assert report["complete"] is True
    accepted = {
        "amo_data": good["dcache_req_amo_data"].as_int(),
        "amo_mask": good["dcache_req_amo_mask"].as_int(),
    }
    env.compare(
        "M-CACHE-REQ-DATA",
        expected={"amo_data": full_value, "amo_mask": 0xF},
        actual=accepted,
    )

    # Flip only bit 100 (the restored high half) while keeping spec width.
    restored_bug = _controlled_output_snapshot(
        overrides={"dcache_req_amo_data": full_value & ~(1 << 100),
                   "dcache_req_amo_mask": 0xF}
    )
    assert env.binding_width_report(restored_bug)["complete"] is True
    bug_actual = {
        "amo_data": restored_bug["dcache_req_amo_data"].as_int(),
        "amo_mask": restored_bug["dcache_req_amo_mask"].as_int(),
    }
    with pytest.raises(ScoreboardMismatch, match="M-CACHE-REQ-DATA"):
        env.compare(
            "M-CACHE-REQ-DATA",
            expected={"amo_data": full_value, "amo_mask": 0xF},
            actual=bug_actual,
        )

    # Clipped binding: report missing bits separately but keep visible mask check.
    clipped = _controlled_output_snapshot(
        widths={"dcache_req_amo_data": 64},
        overrides={"dcache_req_amo_data": full_value & ((1 << 64) - 1),
                   "dcache_req_amo_mask": 0xF},
    )
    clipped_report = env.binding_width_report(clipped)
    assert clipped_report["missing"]["dcache_req_amo_data"]["missing_bits"] == 64
    assert clipped["dcache_req_amo_mask"].as_int() == 0xF
    with pytest.raises(ScoreboardMismatch, match="M-CACHE-REQ-DATA"):
        env.compare(
            "M-CACHE-REQ-DATA",
            expected={"amo_data": full_value, "amo_mask": 0xF},
            actual={"amo_data": clipped["dcache_req_amo_data"].as_int(),
                    "amo_mask": clipped["dcache_req_amo_mask"].as_int()},
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_total_unchanged_ownership_and_timing_errors(env):
    """Same-total reuse of response identity or shifted timing is rejected."""
    base = [
        {"robIdx_flag": 0, "robIdx_value": 1, "robIdx_isFormer": 0, "pdest": 5, "cycle": 8},
        {"robIdx_flag": 0, "robIdx_value": 2, "robIdx_isFormer": 0, "pdest": 6, "cycle": 9},
    ]
    env.compare("M-WB-ROB-NORMAL-FIELDS", expected=base, actual=base)
    swapped = [base[1], base[0]]
    with pytest.raises(ScoreboardMismatch, match="M-WB-ROB-NORMAL-FIELDS"):
        env.compare("M-WB-ROB-NORMAL-FIELDS", expected=base, actual=swapped)
    moved = [dict(base[0], cycle=7), base[1]]
    with pytest.raises(ScoreboardMismatch, match="M-WB-ROB-NORMAL-FIELDS"):
        env.compare("M-WB-ROB-NORMAL-FIELDS", expected=base, actual=moved)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_allowed_dcache_backpressure(env):
    """A contract-allowed wait (ready low for one cycle) passes with shifted timing."""
    env.set_static(sbuf_empty=1)
    state = {"valid_cycles": 0}

    def ready(step, snapshot):
        if snapshot["dcache_req_valid"].as_int() == 1:
            state["valid_cycles"] += 1
            return 1 if state["valid_cycles"] > 1 else 0
        return 1

    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_B),
        src0=0x1000,
        rob_idx_value=7,
        pdest=5,
    )
    std_value = 0x1122334455667788
    byte = std_value & 0xFF
    broadcast = int.from_bytes(bytes([byte]) * 16, "little")
    result = await env.execute_transaction(
        sta,
        stds=[StdRequest(lane=1, uop_idx=0, src0=std_value, delay_cycles=0)],
        dtlb_responses=[DtlbsResponse(paddr=0x2000, fullva=0x1000)],
        dcache_responses=[DcacheResponse(data=0xA5A5A5A5A5A5A5A5, id=0)],
        dcache_ready=ready,
        max_cycles=48,
    )
    assert result.completed
    assert [e["cycle"] for e in result.dcache_req_observed] == [5, 6]
    obs_fields = ("valid", "cmd", "vaddr", "addr", "word_idx", "amo_data", "amo_mask", "amo_cmp")
    assert all(result.dcache_req_observed[0][k] == result.dcache_req_observed[1][k]
               for k in obs_fields)
    env.compare("M-CACHE-REQ-BP", expected={
        "observed_cycles": [5, 6],
        "handshake_cycles": [6],
        "stable_fields": True,
    }, actual={
        "observed_cycles": [e["cycle"] for e in result.dcache_req_observed],
        "handshake_cycles": [e["cycle"] for e in result.dcache_req_handshakes],
        "stable_fields": all(
            result.dcache_req_observed[0][k] == result.dcache_req_observed[1][k]
            for k in obs_fields
        ),
    })
    expected_req = [{
        "valid": 1, "cmd": 6, "vaddr": 0x1000, "addr": 0x2000, "word_idx": 0,
        "amo_data": broadcast, "amo_mask": 1, "amo_cmp": broadcast, "cycle": 6,
    }]
    env.compare("M-CACHE-REQ-CMD", expected=expected_req,
                actual=result.dcache_req_handshakes)
    env.compare("M-WB-INT-FIELDS", expected=[{
        "cycle": 9, "valid": 1, "pdest": 5, "data": 0xFFFFFFFFFFFFFFA5,
    }], actual=result.to_int_rf_events)
    env.compare("M-WB-ROB-NORMAL-FIELDS", expected=[{
        "cycle": 9, "valid": 1, "robIdx_flag": 0, "robIdx_value": 7,
        "robIdx_isFormer": 0,
        **{f"exceptionVec_{i}": 0 for i in (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)},
        "trigger": 0xF, "isMMIO": 0,
    }], actual=result.to_rob_events)
