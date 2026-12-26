"""Environment facility positive and negative controls (stage 8.7).

These tests run against the real native MainPipe DUT through the env fixture.
Positive controls exercise the legal store-hit path (full line and partial
byte with data_readline/data_resp merge).  Negative controls inject exactly one
error at the environment/checker boundary and assert it is rejected at the
promised checkpoint.  All are marked selftest+envcheck and contribute no DUT
functional coverage credit.
"""

import pytest

from toffee import ScoreboardMismatch

from env import (
    AcceptanceTimeout,
    CheckerError,
    CheckerIncompleteError,
    TransactionRequest,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def _store_hit(env, *, set_index=0, way=0, tag=0, coh=3, line_data=0,
                     addr=0, vaddr=0, data=0, mask=(1 << 64) - 1, id=5,
                     timeout_cycles=20):
    env.set_array_line(set_index, way, tag=tag, coh=coh, data=line_data)
    await env.reset()
    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=data, mask=mask, id=id
    )
    response = await env.receive_response(timeout_cycles=timeout_cycles)
    return request, response


async def test_env_store_hit_positive(env):
    request, response = await _store_hit(env, id=5)
    assert request.accepted is True
    assert request.accepted_cycle is not None
    assert response.kind == "store_hit_resp"
    assert response.id == 5
    snap = response.snapshot
    # Same-cycle full snapshot catches both the response and the S3 write.
    assert snap["io_store_hit_resp_valid"] == 1
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_miss_req_valid"] == 0
    env.checker.check_store_hit(response, expected_id=5, expected_wmask=0xFFFFFFFF)
    status = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


async def test_env_store_partial_byte_positive(env):
    # One byte in bank 0: data_readline/rmask must merge old bank 0 with new byte.
    request, response = await _store_hit(
        env, line_data=0xA55A, data=0x3C, mask=0x1, id=7
    )
    assert request.accepted is True
    assert response.kind == "store_hit_resp" and response.id == 7
    snap = response.snapshot
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0x1
    assert snap["io_data_write_bits_data_0"] == 0xA53C
    assert snap["io_data_readline_bits_rmask"] == 0x1
    env.checker.check_store_hit(response, expected_id=7, expected_wmask=0x1)
    status = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0


async def test_env_wrong_field_negative(env):
    env.set_faults("wrong_field")
    request, response = await _store_hit(env, id=5)
    assert request.accepted is True
    with pytest.raises(ScoreboardMismatch) as excinfo:
        env.checker.check_store_hit(
            response, expected_id=5, expected_wmask=0xFFFFFFFF
        )
    message = str(excinfo.value)
    assert "4294967295" in message and "4294967294" in message
    env.clear_faults()
    status = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert status["completed"] == 1


async def test_env_wrong_identity_negative(env):
    env.set_faults("wrong_identity")
    env.set_array_line(0, 0, tag=0, coh=3, data=0)
    await env.reset()
    request = await env.send_store(
        addr=0, vaddr=0, data=0, mask=(1 << 64) - 1, id=5
    )
    assert request.accepted is True
    with pytest.raises(CheckerError) as excinfo:
        await env.receive_response(timeout_cycles=20)
    assert "unaccepted identity" in str(excinfo.value)
    env.clear_faults()
    await env.reset()


async def test_env_drop_response_negative(env):
    env.set_faults("drop_response")
    env.set_array_line(0, 0, tag=0, coh=3, data=0)
    await env.reset()
    request = await env.send_store(
        addr=0, vaddr=0, data=0, mask=(1 << 64) - 1, id=5
    )
    assert request.accepted is True
    with pytest.raises(CheckerIncompleteError) as excinfo:
        await env.finish(timeout_cycles=12, observe_cycles=0)
    assert "not completed" in str(excinfo.value)
    env.clear_faults()
    await env.reset()


async def test_env_duplicate_response_negative(env):
    env.set_faults("duplicate_response")
    env.set_array_line(0, 0, tag=0, coh=3, data=0)
    await env.reset()
    request = await env.send_store(
        addr=0, vaddr=0, data=0, mask=(1 << 64) - 1, id=5
    )
    assert request.accepted is True
    with pytest.raises(CheckerError) as excinfo:
        await env.receive_response(timeout_cycles=20)
    assert "duplicate response" in str(excinfo.value)
    env.clear_faults()
    await env.reset()


async def test_env_zero_accept_negative(env):
    env.set_faults("no_accept")
    env.set_array_line(0, 0, tag=0, coh=3, data=0)
    await env.reset()
    with pytest.raises(AcceptanceTimeout) as excinfo:
        await env.send_store(
            addr=0, vaddr=0, data=0, mask=(1 << 64) - 1, id=5,
            timeout_cycles=5,
        )
    assert "not accepted" in str(excinfo.value)
    env.clear_faults()
    await env.reset()


async def test_env_accepted_not_completed_negative(env):
    env.set_faults("accepted_not_completed")
    env.set_array_line(0, 0, tag=0, coh=3, data=0)
    await env.reset()
    request = await env.send_store(
        addr=0, vaddr=0, data=0, mask=(1 << 64) - 1, id=5
    )
    assert request.accepted is True
    response = await env.receive_response(timeout_cycles=20)
    assert response.kind == "store_hit_resp"
    with pytest.raises(CheckerIncompleteError) as excinfo:
        await env.finish(timeout_cycles=5, observe_cycles=0)
    assert "not completed" in str(excinfo.value)
    env.clear_faults()
    await env.reset()


async def test_env_request_validation(env):
    bad = TransactionRequest(channel="store_req", fields={"addr": 0})
    with pytest.raises(ValueError, match="field mismatch"):
        await env.send(bad, timeout_cycles=1)
    overflow = TransactionRequest(
        channel="store_req",
        fields={"vaddr": 0, "addr": 0, "data": 0, "mask": 0, "id": 64},
    )
    with pytest.raises(ValueError, match="does not fit unsigned 6 bits"):
        await env.send(overflow, timeout_cycles=1)
