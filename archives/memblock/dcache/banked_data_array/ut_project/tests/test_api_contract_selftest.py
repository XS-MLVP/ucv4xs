"""API boundary self-tests for BankedDataArray (selftest / envcheck).

These nodes verify the transaction constructors and env API reject unknown
fields, missing required fields, out-of-domain values, mismatched ports and
misuse before reset/start.  They are infrastructure self-checks only and do
not claim any DUT functional scenario credit.
"""

from __future__ import annotations

import pytest

from transactions import (
    BANK_MASK_ALL,
    DATA_MASK,
    ReadlineControl,
    ReadlineRequest,
    ReadlineResponse,
    ReadRequest,
    ReadResponse,
    WriteRequest,
    low_addr,
    way_en_for,
)


def _minimal_read(port: int = 0) -> ReadRequest:
    return ReadRequest(
        port=port,
        addr=low_addr(0),
        addr_dup=low_addr(0),
        way_en=way_en_for(0),
        bank_mask=1,
        lqidx_flag=0,
        lqidx_value=0,
    )


def _minimal_write() -> WriteRequest:
    return WriteRequest.single_bank(0, low_addr(0), 0, 0x1234)


@pytest.mark.selftest
def test_transaction_unknown_and_missing_fields_rejected():
    with pytest.raises(TypeError):
        ReadRequest(
            port=0,
            addr=0,
            addr_dup=0,
            way_en=1,
            bank_mask=1,
            lqidx_flag=0,
            lqidx_value=0,
            unknown_field=1,
        )
    with pytest.raises(TypeError):
        ReadRequest(
            port=0,
            addr=0,
            addr_dup=0,
            way_en=1,
            bank_mask=1,
            lqidx_flag=0,
        )
    with pytest.raises(TypeError):
        WriteRequest(
            wmask=1,
            data=tuple([0] * 32),
            dup_valid=1,
            way_en=tuple([0] * 32),
            addr=tuple([0] * 32),
        )
    with pytest.raises(TypeError):
        WriteRequest(
            wmask=1,
            data=tuple([0] * 32),
            dup_valid=1,
            way_en=tuple([0] * 32),
            addr=tuple([0] * 32),
            valid=True,
            unknown_field=1,
        )
    assert _minimal_read().port == 0
    assert _minimal_write().valid is True


@pytest.mark.selftest
def test_transaction_legal_domain_rejected():
    with pytest.raises(ValueError):
        _minimal_read(port=3)
    with pytest.raises(ValueError):
        ReadRequest(
            port=0,
            addr=1 << 48,
            addr_dup=0,
            way_en=1,
            bank_mask=1,
            lqidx_flag=0,
            lqidx_value=0,
        )
    with pytest.raises(ValueError):
        ReadRequest(
            port=0,
            addr=0,
            addr_dup=0,
            way_en=0b11,
            bank_mask=1,
            lqidx_flag=0,
            lqidx_value=0,
        )
    with pytest.raises(ValueError):
        ReadRequest(
            port=0,
            addr=0,
            addr_dup=0,
            way_en=0,
            bank_mask=1,
            lqidx_flag=0,
            lqidx_value=0,
        )
    with pytest.raises(ValueError):
        ReadRequest(
            port=0,
            addr=0,
            addr_dup=0,
            way_en=1,
            bank_mask=BANK_MASK_ALL + 1,
            lqidx_flag=0,
            lqidx_value=0,
        )
    with pytest.raises(ValueError):
        ReadRequest(
            port=0,
            addr=0,
            addr_dup=0,
            way_en=1,
            bank_mask=1,
            lqidx_flag=0,
            lqidx_value=128,
        )
    with pytest.raises(TypeError):
        _minimal_read(port=True)
    with pytest.raises(ValueError):
        WriteRequest(
            wmask=1,
            data=tuple([0] * 31),
            dup_valid=1,
            way_en=tuple([0] * 32),
            addr=tuple([0] * 32),
            valid=True,
        )
    with pytest.raises(ValueError):
        WriteRequest(
            wmask=1,
            data=(DATA_MASK + 1,) + tuple([0] * 31),
            dup_valid=1,
            way_en=tuple([0] * 32),
            addr=tuple([0] * 32),
            valid=True,
        )
    with pytest.raises(TypeError):
        WriteRequest(
            wmask=1,
            data=tuple([0] * 32),
            dup_valid=1,
            way_en=tuple([0] * 32),
            addr=tuple([0] * 32),
            valid=1,
        )
    with pytest.raises(ValueError):
        ReadlineRequest(addr=0, rmask=BANK_MASK_ALL + 1, way=0)
    with pytest.raises(ValueError):
        ReadlineRequest(addr=0, rmask=1, way=4)
    with pytest.raises(TypeError):
        ReadlineControl(can_go=1)
    with pytest.raises(ValueError):
        low_addr(0x40)
    with pytest.raises(ValueError):
        way_en_for(4)


@pytest.mark.selftest
def test_response_records_validate_domain():
    with pytest.raises(ValueError):
        ReadResponse(port=0, slots=tuple([0] * 7))
    with pytest.raises(ValueError):
        ReadResponse(port=0, slots=(DATA_MASK + 1,) + tuple([0] * 7))
    with pytest.raises(ValueError):
        ReadlineResponse(
            raw_data=tuple([0] * 31),
            error_mask=tuple([0] * 32),
            correctable=tuple([0] * 32),
            uncorrectable=tuple([0] * 32),
        )
    with pytest.raises(ValueError):
        ReadlineResponse(
            raw_data=(DATA_MASK + 1,) + tuple([0] * 31),
            error_mask=tuple([0] * 32),
            correctable=tuple([0] * 32),
            uncorrectable=tuple([0] * 32),
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_api_rejects_misuse_before_clock(env):
    with pytest.raises(TypeError):
        await env.write({"wmask": 1})
    with pytest.raises(TypeError):
        await env.read("not-a-request")
    with pytest.raises(ValueError):
        await env.read_batch([_minimal_read(0), None])
    with pytest.raises(ValueError):
        await env.read_cycle([None, _minimal_read(0), None])
    with pytest.raises(TypeError):
        await env.read_cycle([None, "bad", None])
    with pytest.raises(ValueError):
        await env.finish(observe_cycles=-1)
    assert env.checker.counts["snapshots"] == 0


@pytest.mark.selftest
async def test_env_api_requires_started_environment(native_dut):
    from env import BankedDataArrayEnv

    stopped = BankedDataArrayEnv(native_dut)
    with pytest.raises(RuntimeError) as excinfo:
        await stopped.idle(1)
    assert "not started" in str(excinfo.value)
