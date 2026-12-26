"""Interface-level selftests for the LqPAddrModule transaction API.

These tests validate the admission boundary and the explicit separation of
request issue, acceptance, response and finish phases in `env/`.  They are
`selftest/envcheck` evidence only and do not claim DUT functional coverage or
scenario PASS; real `@pytest.mark.api` scenarios are implemented in a later
stage.
"""

from __future__ import annotations

import pytest

from transactions import (
    MaskSnapshot,
    ProtocolError,
    QueryKeys,
    WriteCycle,
    WritePortCommand,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transactions_validate_legal_domain_and_fields():
    # Legal boundaries are accepted.
    assert WritePortCommand(1, 0, 0).waddr == 0
    assert WritePortCommand(1, 95, 0xFFFF).waddr == 95
    cycle = WriteCycle.from_rows([(0, 0x1357), None, (95, 0xFFFF)])
    assert cycle.enabled_ports() == ((0, 0, 0x1357), (2, 95, 0xFFFF))
    assert cycle.as_field_values()["io_waddr_2"] == 95
    keys = QueryKeys(viol0=0x0000, viol1=0xFFFF, viol2=0x1357, release2=0x2468)
    assert keys.as_dict() == {
        "viol0": 0,
        "viol1": 0xFFFF,
        "viol2": 0x1357,
        "release2": 0x2468,
    }

    # Missing and unknown field mappings are rejected explicitly, never
    # zero-filled or ignored.
    cycle_fields = WriteCycle.idle().as_field_values()
    missing_write = dict(cycle_fields)
    missing_write.pop("io_waddr_1")
    with pytest.raises(ValueError, match="missing required fields") as exc:
        WriteCycle.from_field_values(missing_write)
    assert "io_waddr_1" in str(exc.value)

    extra_write = dict(cycle_fields)
    extra_write["io_wen_3"] = 1
    with pytest.raises(ValueError, match="unknown fields") as exc:
        WriteCycle.from_field_values(extra_write)
    assert "io_wen_3" in str(exc.value)

    # Full Bundle snapshots may carry unrelated pins only when allow_extra=True.
    assert WriteCycle.from_field_values(extra_write, allow_extra=True) == WriteCycle.idle()

    key_fields = keys.as_field_values()
    missing_key = dict(key_fields)
    missing_key.pop("io_releaseMdata_2")
    with pytest.raises(ValueError, match="missing required fields") as exc:
        QueryKeys.from_field_values(missing_key)
    assert "io_releaseMdata_2" in str(exc.value)

    extra_key = dict(key_fields)
    extra_key["io_releaseMdata_0"] = 0
    with pytest.raises(ValueError, match="unknown fields") as exc:
        QueryKeys.from_field_values(extra_key)
    assert "io_releaseMdata_0" in str(exc.value)
    assert QueryKeys.from_field_values(extra_key, allow_extra=True) == keys

    with pytest.raises(TypeError, match="mapping"):
        WriteCycle.from_field_values([1, 2, 3])
    with pytest.raises(TypeError, match="mapping"):
        QueryKeys.from_field_values(None)

    # Legal-domain violations are rejected at construction before any driver.
    with pytest.raises(ValueError, match="outside"):
        WritePortCommand(1, 96, 0)
    with pytest.raises(ValueError, match="outside"):
        WritePortCommand(1, 0, 0x10000)
    with pytest.raises(ValueError, match="outside"):
        WritePortCommand(-1, 0, 0)
    with pytest.raises(ValueError, match="outside"):
        WritePortCommand(2, 0, 0)
    with pytest.raises(ValueError, match="outside"):
        WriteCycle.single(3, 0, 1)
    with pytest.raises(ValueError, match="distinct"):
        WriteCycle.from_rows([(5, 0x11), (5, 0x22), None])
    with pytest.raises(ValueError, match="port rows"):
        WriteCycle.from_rows([(5, 0x11), None])
    with pytest.raises(ValueError, match="exactly 3 ports"):
        WriteCycle((WritePortCommand(0, 0, 0), WritePortCommand(0, 0, 0)))
    with pytest.raises((TypeError, ValueError), match="ports must be"):
        WriteCycle(("bad", WritePortCommand(0, 0, 0), WritePortCommand(0, 0, 0)))

    # Disabled ports may repeat addresses; only enabled addresses must differ.
    disabled_duplicates = WriteCycle(
        (
            WritePortCommand(0, 7, 0x1111),
            WritePortCommand(0, 7, 0x2222),
            WritePortCommand(1, 7, 0x3333),
        )
    )
    assert disabled_duplicates.enabled_ports() == ((2, 7, 0x3333),)

    # Types are not coerced: bool/str/float are rejected at the boundary.
    with pytest.raises(TypeError, match="wen must be an int"):
        WritePortCommand(True, 0, 0)
    with pytest.raises(TypeError, match="waddr must be an int"):
        WritePortCommand(1, "0", 0)
    with pytest.raises(TypeError, match="wdata must be an int"):
        WritePortCommand(1, 0, 1.5)
    with pytest.raises(TypeError, match="waddr must be an int"):
        WriteCycle.from_rows([("0", "0x11"), None, None])
    with pytest.raises(TypeError, match="viol0 must be an int"):
        QueryKeys(viol0=True, viol1=0, viol2=0, release2=0)
    with pytest.raises(ValueError, match="outside"):
        QueryKeys(viol0=0x10000, viol1=0, viol2=0, release2=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_api_phase_separation_and_minimal_fixed_oracle(env):
    keys = QueryKeys(viol0=0x1357, viol1=0x2468, viol2=0x0000, release2=0x1357)
    cycle = WriteCycle.single(0, 0, 0x1357)

    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }

    # Phase 1: issue query keys only; no acceptance or response yet.
    env.drive_query_keys(keys)
    assert env.pending_obligations()["pending_comb"] == 0
    assert env.accepted_writes == 0

    # Phase 3 on an empty written mask: sample returns immutable keys/masks.
    pre = await env.sample()
    assert pre.keys == keys
    assert env.model.written_bitmask() == 0
    assert env.pending_obligations()["pending_comb"] == 0

    # Phase 1 for the write path: staged is not accepted until accept_write().
    env.stage_write(cycle)
    assert env.pending_obligations()["staged_write"] is True
    assert env.accepted_writes == 0
    assert env.model.slot_value(0) is None
    with pytest.raises(ProtocolError, match="already staged"):
        env.stage_write(WriteCycle.idle())
    with pytest.raises(ProtocolError, match="staged but was never accepted"):
        await env.finish()

    # Cancel the unaccepted request without advancing the clock.
    env.quiesce_write()
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }
    assert env.accepted_writes == 0
    assert env.model.slot_value(0) is None

    # Phase 2: accept at exactly one rising edge and update the independent
    # model from the actual sampled write inputs.
    env.stage_write(cycle)
    accepted = await env.accept_write()
    assert accepted.cycle == cycle
    assert accepted.keys == keys
    assert env.accepted_writes == 1
    assert env.model.slot_value(0) == 0x1357
    assert env.model.written_bitmask() == 1 << 0
    with pytest.raises(ProtocolError, match="no staged write cycle"):
        await env.accept_write()

    # Phase 3: response compared against fixed independent expected over the
    # written mask.  Unwritten slots stay masked (CAM-INIT open).
    post = await env.sample()
    assert post.keys == keys
    written = env.model.written_bitmask()
    assert written == 1 << 0
    masked = MaskSnapshot(
        viol0=post.masks.viol0 & written,
        viol1=post.masks.viol1 & written,
        viol2=post.masks.viol2 & written,
        release2=post.masks.release2 & written,
    )
    assert masked == MaskSnapshot(viol0=1, viol1=0, viol2=0, release2=1)

    # Phase 4: completion reports settled obligations; no extra traffic.
    report = await env.finish()
    assert report["accepted_writes"] == 1
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_api_rejects_illegal_calls_without_side_effects(env):
    with pytest.raises(TypeError, match="WriteCycle"):
        env.stage_write("not-a-cycle")
    with pytest.raises(TypeError, match="QueryKeys"):
        env.drive_query_keys("not-keys")
    with pytest.raises(ProtocolError, match="no staged write cycle"):
        await env.accept_write()

    # Admission rejection happens before driving: no model/write/obligation
    # state was created by the rejected calls.
    assert env.accepted_writes == 0
    assert env.model.written_count() == 0
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }

    # A legal issue can be quiesced without acceptance and still finish clean.
    env.stage_write(WriteCycle.idle())
    env.quiesce_write()
    report = await env.finish()
    assert report["accepted_writes"] == 0
    assert report["checker_failed"] == 0
