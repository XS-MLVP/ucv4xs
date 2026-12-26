"""Environment fixture positive/negative self-checks (not DUT functional credit).

Every test here is marked `selftest` and `envcheck`.  Legal controls must
PASS and single-error controls must fail at the promised checkpoint.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace

import pytest
from toffee import ScoreboardMismatch, SignalDriver

from checker import CheckerError, DCacheChecker, ObligationError, IndependentByteMemory
from env.bundle import (
    CHANNEL_GROUPS,
    DCacheBundle,
    INPUT_OWNERS,
    OUTPUT_OBSERVERS,
    PORT_SPECS,
    OwnershipError,
    PortMappingError,
    validate_ownership,
    validate_port_mapping,
)
from env.monitor import Snapshot
from transactions import (
    AtomicRequest,
    L2GrantData,
    LoadRequest,
    StoreRequest,
    TransactionError,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


class _DuplicateClaimDriver(SignalDriver):
    """Minimal driver used to prove runtime claim conflicts raise."""

    async def send(self, transaction):
        return None


def _load_request(uid: int = 1, vaddr: int = 0x1000) -> LoadRequest:
    addr = vaddr & ((1 << 48) - 1)
    return LoadRequest(
        lane=0,
        cmd=0,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=0xFFFF,
        instrtype=0,
        lqIdx_flag=0,
        lqIdx_value=0,
        s1_paddr_dup_lsu=addr,
        s1_paddr_dup_dcache=addr,
        uid=uid,
    )


async def test_bundle_binds_all_real_ports_and_rejects_mismatch(env):
    validate_ownership()
    validate_port_mapping(env.dut)
    assert isinstance(env.bundle, DCacheBundle)
    assert len(env.bundle) == len(PORT_SPECS) == 857
    assert len(env.bundle.inputs()) == 437
    assert len(env.bundle.outputs()) == 420
    assert set(INPUT_OWNERS) == set(env.bundle.inputs())
    assert set(OUTPUT_OBSERVERS) == set(env.bundle.outputs())
    assert "clock" in CHANNEL_GROUPS["clock"]

    # Missing declared pin must fail, not zero-fill.
    missing_specs = dict(PORT_SPECS)
    missing_specs.pop("io_lsu_load_0_req_valid")
    with pytest.raises(PortMappingError, match="missing from declared map"):
        validate_port_mapping(env.dut, missing_specs)

    # Unmapped actual DUT pin must fail.
    extra_specs = dict(PORT_SPECS)
    extra_specs["not_a_real_pin"] = replace(PORT_SPECS["clock"], name="not_a_real_pin")
    with pytest.raises(PortMappingError, match="missing from actual DUT"):
        validate_port_mapping(env.dut, extra_specs)

    # Width mismatch must fail.
    width_specs = dict(PORT_SPECS)
    width_specs["io_lsu_load_0_req_valid"] = replace(
        PORT_SPECS["io_lsu_load_0_req_valid"], width=2
    )
    with pytest.raises(PortMappingError, match="width mismatch"):
        validate_port_mapping(env.dut, width_specs)

    # Direction mismatch must fail.
    dir_specs = dict(PORT_SPECS)
    dir_specs["clock"] = replace(PORT_SPECS["clock"], direction="out")
    with pytest.raises(PortMappingError, match="expected DUT output"):
        validate_port_mapping(env.dut, dir_specs)

    # Ownership gaps and unknown owners must fail.
    bad_owners = dict(INPUT_OWNERS)
    bad_owners.pop("reset")
    with pytest.raises(OwnershipError, match="without an owner"):
        validate_ownership(input_owners=bad_owners)

    bad_observers = dict(OUTPUT_OBSERVERS)
    bad_observers.pop("io_error_valid")
    with pytest.raises(OwnershipError, match="without an observer"):
        validate_ownership(output_observers=bad_observers)

    # A driver must reject attempts to drive a pin it does not own.
    with pytest.raises(OwnershipError, match="unowned pins"):
        env.drivers["load0"].drive_values({"io_lsu_store_req_valid": 1})


async def test_reset_idle_outputs_known_and_snapshot_immutable(env):
    snap = await env.reset(cycles=4, release_cycles=2)
    env.checker.check_reset_idle(snap)
    env.checker.check_outputs_known(snap)
    assert len(snap.values) == 857
    assert snap.u("reset") == 0
    assert snap.u("io_lsu_load_0_req_ready") == 1
    with pytest.raises(FrozenInstanceError):
        snap.cycle = 999

    # Every reset cycle produced exactly one snapshot in order.
    assert [s.cycle for s in env.snapshots()] == list(range(1, env.monitor.cycle + 1))

    # Paired negative control: wrong expected value is rejected by Scoreboard.
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_snapshot_value(
            expected={"io_lsu_load_0_req_ready": 0},
            actual={"io_lsu_load_0_req_ready": snap.u("io_lsu_load_0_req_ready")},
        )
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_fields(
            snap, {"io_lsu_load_0_req_ready": 0}, context="negative-control"
        )


async def test_duplicate_driver_claim_is_rejected(env):
    # The env's drivers already claim every input pin during Execution entry.
    duplicate = _DuplicateClaimDriver([env.bundle["reset"]], name="duplicate_reset")
    with pytest.raises(RuntimeError, match="already have a driver"):
        await duplicate.__aenter__()
    duplicate.close()

    duplicate_valid = _DuplicateClaimDriver(
        [env.bundle["io_lsu_load_0_req_valid"]], name="duplicate_load_valid"
    )
    with pytest.raises(RuntimeError, match="already have a driver"):
        await duplicate_valid.__aenter__()
    duplicate_valid.close()


async def test_load_handshake_and_same_edge_channel_snapshot(env):
    await env.reset(cycles=4, release_cycles=2)
    before = env.monitor.cycle
    req = _load_request(uid=11, vaddr=0x1000)
    receipt = await env.send_load(req)
    after_send = env.monitor.cycle
    assert after_send > before
    accepted_snap = env.last_snapshot
    assert accepted_snap is not None
    # Offer vs accept: the receipt separates first valid from valid&&ready.
    assert receipt.kind == "load" and receipt.uid == 11 and receipt.lane == 0
    assert receipt.obligation == ("load", 11)
    assert receipt.accepted
    assert receipt.offered_cycle <= receipt.accepted_cycle
    assert env.obligation_status()["offered"] == 1
    assert env.obligation_status()["accepted"] == 1
    assert env.outstanding_obligations() == (("load", 11),)
    # The same-edge snapshot contains both request pins and all channel pins.
    assert accepted_snap.u("io_lsu_load_0_req_valid") == 1
    assert accepted_snap.u("io_lsu_load_0_req_ready") == 1
    assert len(accepted_snap.values) == 857
    assert env.checker.status()["accepted"] == 1
    assert env.checker.outstanding() == (("load", 11),)

    # Cold miss: observe the DUT A-channel request and compare its fields to
    # the independent input request (address/size) and protocol candidate.
    a_obs = await env.wait_for_l2_a_request(timeout_cycles=10)
    channel, snap = a_obs.channel, a_obs.snapshot
    env.check_l2_a_request(a_obs, req)
    env.checker.check_fields(
        snap,
        {
            f"auto_client_nodes_out_{channel}_a_valid": 1,
            f"auto_client_nodes_out_{channel}_a_ready": 1,
            f"auto_client_nodes_out_{channel}_a_bits_opcode": 6,
            f"auto_client_nodes_out_{channel}_a_bits_size": 6,
            f"auto_client_nodes_out_{channel}_a_bits_address": req.vaddr & ((1 << 48) - 1),
        },
        context="cold-load-A-request",
    )
    source = snap.u(f"auto_client_nodes_out_{channel}_a_bits_source")
    assert 0 <= source <= 15

    # L2 GrantData: both beats and the DUT wakeup are observed on real pins.
    line_data = int.from_bytes(bytes(range(1, 65)), "little")
    grant = L2GrantData(
        channel=channel, source=source, data=line_data, echo0=0, echo1=1
    )
    # The observed A request source/address binds the independent byte line.
    grant_events = await env.send_grant_data(grant)
    assert len(grant_events) == 2
    assert env.checker.memory.read_window(req.vaddr, 64) == line_data
    d_handshakes = [
        s
        for s in env.snapshots()
        if s.u(f"auto_client_nodes_out_{channel}_d_valid")
        and s.u(f"auto_client_nodes_out_{channel}_d_ready")
    ]
    assert len(d_handshakes) >= 2
    env.checker.check_fields(
        d_handshakes[-2],
        {
            f"auto_client_nodes_out_{channel}_d_valid": 1,
            f"auto_client_nodes_out_{channel}_d_ready": 1,
            f"auto_client_nodes_out_{channel}_d_bits_opcode": 5,
            f"auto_client_nodes_out_{channel}_d_bits_size": 6,
            f"auto_client_nodes_out_{channel}_d_bits_source": source,
            f"auto_client_nodes_out_{channel}_d_bits_data": grant.beats()[0],
        },
        context="l2-grant-data-beat0",
    )
    env.checker.check_fields(
        d_handshakes[-1],
        {
            f"auto_client_nodes_out_{channel}_d_bits_opcode": 5,
            f"auto_client_nodes_out_{channel}_d_bits_source": source,
            f"auto_client_nodes_out_{channel}_d_bits_data": grant.beats()[1],
        },
        context="l2-grant-data-beat1",
    )
    wakeup = [
        s for s in env.snapshots() if s.u("io_lsu_loadWakeup_0_valid") == 1
    ]
    assert wakeup, "D GrantData did not produce a monitored loadWakeup event"
    assert wakeup[0].u("io_lsu_loadWakeup_0_bits_mshrId") == source & 0xF

    # Response observation is distinct from acceptance and from finish.
    env.record_response(("load", 11), detail="wakeup and refill observed")
    assert env.obligation_status()["responded"] == 1
    assert env.outstanding_obligations() == (("load", 11),)
    with pytest.raises(ObligationError):
        env.checker.finish(timeout_cycles=4, observe_cycles=0)
    env.complete_obligation(("load", 11))
    await env.finish(timeout_cycles=40, observe_cycles=2)


async def test_checker_completion_and_oracle_negative_controls(env):
    # Bounded completion: accepted but unsettled obligation blocks finish.
    env.checker.note_offered(("load", 900), "load")
    env.checker.note_accepted(("load", 900), 1)
    with pytest.raises(ObligationError, match="unsettled"):
        env.checker.finish(timeout_cycles=4, observe_cycles=1)
    env.checker.note_completed(("load", 900), 2)
    env.checker.finish(timeout_cycles=4, observe_cycles=1)

    # Duplicate/out-of-order obligation updates are rejected.
    with pytest.raises(CheckerError, match="duplicate obligation"):
        env.checker.note_offered(("load", 900), "load")
    with pytest.raises(CheckerError, match="cannot complete"):
        env.checker.note_completed(("load", 901), 3)

    # Independent byte oracle: masked merge differs from wrong full overwrite.
    memory = IndependentByteMemory(fill=0xAA)
    line = 0x2000
    memory.write_line(line, int.from_bytes(bytes([0x11] * 64), "little"))
    store = StoreRequest(
        vaddr=line,
        addr=line,
        data=int.from_bytes(bytes([0x22] * 64), "little"),
        mask=0x00FF,  # only first 8 bytes
        id=3,
        uid=7,
    )
    memory.apply_store(store.addr, store.data, store.mask)
    correct = memory.read_window(line, 16)
    wrong_full_overwrite = int.from_bytes(bytes([0x22] * 64), "little")
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_snapshot_value(
            expected=wrong_full_overwrite & ((1 << 128) - 1),
            actual=correct,
        )
    assert correct & 0xFF == 0x22
    assert (correct >> 8) & 0xFF == 0x22
    assert (correct >> 64) & 0xFF == 0x11
    masked = memory.mask_window(correct, 0x000F)
    assert masked == int.from_bytes(bytes([0x22, 0x22, 0x22, 0x22] + [0] * 12), "little")
    with pytest.raises(TransactionError):
        StoreRequest(vaddr=line, addr=line, data=0, mask=1 << 64, id=0)
    with pytest.raises(TransactionError):
        LoadRequest(
            lane=3, cmd=0, vaddr=0, vaddr_dup=0, mask=0, instrtype=0,
            lqIdx_flag=0, lqIdx_value=0,
        )


def test_transaction_api_strict_fields_minimal_legal_and_oracle_window():
    """API-level controls: strict field validation and independent byte oracle."""

    req = LoadRequest.minimal(address=0x1000, uid=5)
    assert req.lane == 0 and req.mask == 0x00FF
    assert req.vaddr == req.vaddr_dup == 0x1000
    assert req.s1_paddr_dup_lsu == req.s1_paddr_dup_dcache == 0x1000
    assert req.is128Req == req.s1_kill == req.s2_kill == 0
    assert req.lqIdx_flag == 0 and req.lqIdx_value == 0

    # Unknown and missing fields are rejected at the boundary, not defaulted.
    with pytest.raises(TransactionError, match="unexpected keyword"):
        LoadRequest(
            lane=0, cmd=0, vaddr=0, vaddr_dup=0, mask=0, instrtype=0,
            lqIdx_flag=0, lqIdx_value=0, bogus=1,
        )
    with pytest.raises(TransactionError, match="missing"):
        LoadRequest(lane=0)
    with pytest.raises(TransactionError, match="unexpected keyword"):
        AtomicRequest(
            cmd=0, vaddr=0, addr=0, word_idx=0, amo_data=0, amo_mask=0,
            amo_cmp=0, extra=1,
        )
    with pytest.raises(TransactionError):
        LoadRequest.minimal(address=0x1000, lane=True)
    with pytest.raises(TransactionError):
        LoadRequest.minimal(address=0x1008)  # 16B-aligned candidate required
    with pytest.raises(TransactionError):
        LoadRequest.minimal(address=1 << 48)
    with pytest.raises(TransactionError):
        LoadRequest.minimal(address=0x1000, mask=1 << 16)
    with pytest.raises(TransactionError):
        StoreRequest.minimal(address=0x1004, data=0)
    store = StoreRequest.minimal(address=0x1040, data=0xAB, mask=0x1, id=3)
    assert store.addr == 0x1040 and store.mask == 1 and store.id == 3

    # Independent byte oracle: selected bytes compare, unselected are don't-care.
    memory = IndependentByteMemory()
    line = 0x1000
    memory.write_line(line, int.from_bytes(bytes(range(1, 65)), "little"))
    checker = DCacheChecker()
    checker.memory = memory
    pin = "io_lsu_load_0_resp_bits_data"
    selected = memory.mask_window(memory.read_aligned_window(line, 16), 0x00FF)
    stale_unselected = sum(0xCC << (8 * index) for index in range(8, 16))
    good_snapshot = Snapshot(
        cycle=7, tick=7, values={pin: selected | stale_unselected}
    )
    assert (
        checker.check_load_window(
            good_snapshot, pin, address=line, mask16=0x00FF
        )
        == selected
    )
    bad_snapshot = Snapshot(
        cycle=8, tick=8, values={pin: (selected ^ (0xFF << 8)) | stale_unselected}
    )
    with pytest.raises(ScoreboardMismatch):
        checker.check_load_window(bad_snapshot, pin, address=line, mask16=0x00FF)

    # Alignment of the response window base is explicit.
    assert memory.read_aligned_window(line + 7, 16) == memory.read_aligned_window(
        line, 16
    )


def test_obligation_response_is_distinct_from_completion():
    """Offered/accepted/responded/completed states are distinct obligations."""

    checker = DCacheChecker()
    checker.note_offered(("load", 50), "load")
    checker.note_accepted(("load", 50), 3)
    checker.note_responded(("load", 50), 5, detail="response compared")
    assert checker.status()["responded"] == 1
    assert checker.outstanding() == (("load", 50),)
    with pytest.raises(ObligationError):
        checker.finish(timeout_cycles=4, observe_cycles=0)
    checker.note_completed(("load", 50), 6)
    checker.finish(timeout_cycles=4, observe_cycles=0)
    with pytest.raises(CheckerError, match="cannot record response"):
        checker.note_responded(("load", 50), 7)
