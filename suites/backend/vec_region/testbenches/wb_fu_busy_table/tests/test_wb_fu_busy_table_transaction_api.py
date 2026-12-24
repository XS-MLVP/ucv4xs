"""Legal-domain and transaction-phase self-checks for the environment API.

These are environment self-checks, not DUT functional scenarios.  They prove
that the stable transaction entry point rejects unknown/missing fields and
out-of-domain values instead of zero-filling or truncating, and that a real
native DUT distinguishes request emission, rising-edge acceptance and the
registered response.
"""

import pytest

from suites.backend.vec_region.testbenches.wb_fu_busy_table.env.transactions import (
    ChannelRequest,
    EdgeRequest,
    EdgeResponse,
    TransactionFieldError,
    check_channel,
)


@pytest.mark.selftest
def test_channel_request_accepts_full_legal_domain():
    assert ChannelRequest(valid=0, bits=0).as_tuple() == (0, 0)
    assert ChannelRequest(valid=1, bits=15).as_tuple() == (1, 15)
    assert ChannelRequest(valid=True, bits=11).valid == 1
    assert ChannelRequest.parse({"valid": 1, "bits": 5}, name="ch3").as_tuple() == (1, 5)


@pytest.mark.selftest
@pytest.mark.parametrize("valid", [2, -1, None, "1", 1.0])
def test_channel_request_rejects_illegal_valid(valid):
    with pytest.raises(TransactionFieldError):
        ChannelRequest(valid=valid, bits=0)


@pytest.mark.selftest
@pytest.mark.parametrize("bits", [16, -1, None, "3", 1.0, True])
def test_channel_request_rejects_illegal_bits(bits):
    with pytest.raises(TransactionFieldError):
        ChannelRequest(valid=1, bits=bits)


@pytest.mark.selftest
@pytest.mark.parametrize("channel", [0, 1, 2, 5, True, "3", 3.0, None])
def test_channel_number_rejects_outside_domain(channel):
    with pytest.raises(TransactionFieldError):
        check_channel(channel)


@pytest.mark.selftest
def test_edge_request_rejects_missing_and_unknown_fields():
    with pytest.raises(TransactionFieldError, match="missing"):
        EdgeRequest.from_mapping({"ch3": (1, 0)})
    with pytest.raises(TransactionFieldError, match="unknown"):
        EdgeRequest.from_mapping({"ch3": (1, 0), "ch4": (0, 0), "ch5": (1, 1)})
    with pytest.raises(TransactionFieldError, match="missing"):
        EdgeRequest.from_mapping(
            {"ch3": {"valid": 1, "bits": 0}, "ch4": {"valid": 0}}
        )
    with pytest.raises(TransactionFieldError, match="unknown"):
        EdgeRequest.from_mapping(
            {
                "ch3": {"valid": 1, "bits": 0, "idx": 2},
                "ch4": {"valid": 0, "bits": 0},
            }
        )


@pytest.mark.selftest
def test_channel_request_rejects_wrong_tuple_shape():
    with pytest.raises(TransactionFieldError, match="2 values"):
        ChannelRequest.parse((1,), name="ch3")
    with pytest.raises(TransactionFieldError, match="expected"):
        ChannelRequest.parse("10", name="ch3")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_phases_on_real_native_dut(wb_fu_busy_table__env):
    """Request emission, edge acceptance and registered response are distinct."""
    env = wb_fu_busy_table__env
    await env.reset()
    initial = env.observe()
    assert initial["busy3"] == 0
    assert initial["busy4"] == 0

    request = env.make_request(
        ch3={"valid": 1, "bits": 2},
        ch4={"valid": 0, "bits": 0},
    )
    emitted = await env.emit(request)
    assert emitted is request
    pending = env.observe()
    assert pending["reset"] == 0
    assert pending["ch3_valid"] == 1
    assert pending["ch3_bits"] == 2
    assert pending["busy3"] == 0, "registered output must not follow the pending input"

    response = await env.accept()
    assert isinstance(response, EdgeResponse)
    assert response.request is request
    assert response.edge >= 1
    assert response.sampled is True
    assert response.reset_held is False
    assert response.accepted == {3: True, 4: False}
    assert response.accepted_valid(3) is True
    assert response.accepted_valid(4) is False
    assert response.window(3) == 0x004
    assert response.busy3 == 0x004
    assert response.busy4 == 0x000
    assert response.pre["busy3"] == 0x000
    assert response["busy3"] == 0x004

    shifted = await env.tick()
    assert shifted.busy3 == 0x002
    assert shifted.accepted == {3: False, 4: False}

    response = await env.offer(4, 1)
    assert response.busy3 == 0x001
    assert response.busy4 == 0x002
    assert response.accepted_valid(4) is True

    result = await env.finish()
    assert result["outstanding_edges"] == 0
    assert result["captured_edges"] == result["checked_edges"]
    assert result["release_pending"] is False


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_offer_rejects_illegal_channel(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    with pytest.raises(TransactionFieldError):
        await env.offer(5, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_offer_rejects_illegal_bits(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    with pytest.raises(TransactionFieldError):
        await env.offer(3, 16)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_drive_rejects_missing_channel(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    with pytest.raises(TransactionFieldError, match="missing"):
        await env.drive({"ch3": (1, 0)})
