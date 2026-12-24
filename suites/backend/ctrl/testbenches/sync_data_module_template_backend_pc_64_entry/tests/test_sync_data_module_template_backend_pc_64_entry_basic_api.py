"""Basic transaction API conformance on the real DUT.

These nodes are DUT functional credit for the basic transactions they actually
execute: every expected value is a 50-bit literal the test itself wrote (input
history), never a DUT readback or an internal register.  They also prove the API
keeps emit, accept, response and completion distinct and rejects illegal field
sets instead of zero-filling or truncating.  No node drives a physical pin or
calls Step; all driving and comparison go through the environment API.

Scenario associations refer to ids published in
`docs/spec/verification/SyncDataModuleTemplate_BackendPC_64entry.md`:
WR-COMMIT (post-commit visibility), RD-DATA-REPEAT (constant same-address
value across repeated reads with no write) and RD-DATA-PATTERNS (0, all-ones
and highest-bit-only full-width payloads).  A tag only declares the
association; the run's real comparisons and completion checks are the evidence.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import (
    DATA_LIMIT,
    READ_PORT_COUNT,
    InvalidAddressError,
    InvalidDataError,
    InvalidReadPortError,
    MissingFieldError,
    UnknownFieldError,
)

DATA_MASK = DATA_LIMIT - 1


def assert_first_response(transaction):
    """The response must be sampled on exactly the first held edge after accept.

    This pins the contract phase instead of polling until the data looks right:
    the accepted request edge is E_n, the read data is observable on E_{n+1},
    and the response object must belong to that accepted request.
    """

    assert transaction.accept is not None
    assert transaction.response is not None
    assert transaction.response.accept is transaction.accept
    assert transaction.response.port == transaction.accept.port
    assert transaction.response.address == transaction.accept.address
    assert (
        transaction.response.response_cycle
        == transaction.accept.accept_cycle + 1
    )


@pytest.mark.api
@pytest.mark.scenario("WR-COMMIT", "RD-DATA-REPEAT")
def test_api_write_then_read_uses_constant_oracle(sync_data_module_template_backend_pc_64_entry__env):
    """A committed write is read back twice; expected is the literal we wrote."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    address = 0x21
    value = 0x2AAAAAAAAAAAA & DATA_MASK

    written = env.write_transaction(address, value)
    assert written.emitted is True
    assert written.accepted is True
    assert written.committed is True
    assert written.settled is True
    assert written.complete.address == address
    assert written.complete.data == value

    first = env.read_transaction(4, address)
    assert first.emitted is True
    assert first.accepted is True
    assert first.responded is True
    assert first.settled is True
    assert first.response.compared is True
    assert first.response.bypass is False
    assert first.response.expected == value
    assert first.data == value
    assert_first_response(first)

    writes_before_repeat = len(env.write_history)
    second = env.read_transaction(4, address)
    assert first.settled is True
    assert second.accepted is True
    assert second.settled is True
    assert second.response.compared is True
    assert second.response.bypass is False
    assert second.response.expected == value
    assert second.data == value
    assert second.data == first.data
    assert len(env.write_history) == writes_before_repeat
    assert_first_response(second)

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["reads_accepted"] == 2
    assert (
        summary["writes_accepted"]
        == summary["writes_committed"] + summary["writes_discarded"]
    )


@pytest.mark.api
@pytest.mark.scenario("RD-DATA-PATTERNS")
def test_api_full_width_payload_is_not_truncated(sync_data_module_template_backend_pc_64_entry__env):
    """The all-ones 50-bit payload survives write and read unchanged."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    address = 0x3F
    value = 0x3FFFFFFFFFFFF  # 2**50 - 1, the full 50-bit payload
    assert value == DATA_MASK

    env.write_transaction(address, value)
    tx = env.read_transaction(0, address)
    assert tx.response.compared is True
    assert tx.response.expected == value
    assert tx.data == value
    assert_first_response(tx)

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.api
def test_api_emit_is_not_accept(sync_data_module_template_backend_pc_64_entry__env):
    """Emitting a request neither advances the clock nor accepts the read."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    address = 0x10
    value = 0x5
    env.write_transaction(address, value)

    prepared = env.read_request({"port": 2, "address": address})
    assert prepared.emitted is False
    assert prepared.emit_cycle is None

    accepted_before = env.reads_accepted
    emitted = env.emit(prepared)
    assert emitted.emitted is True
    assert emitted.emit_cycle is not None
    # emit registered the request but the edge was not advanced.
    assert env.reads_accepted == accepted_before

    batch = env.accept_emitted()
    assert len(batch.reads) == 1
    assert batch.reads[0].port == 2
    assert batch.reads[0].address == address
    assert env.reads_accepted == accepted_before + 1

    observed = env.observe_accept(batch)
    response = observed.responses[0]
    assert response.accept is batch.reads[0]
    assert response.response_cycle == batch.edge_cycle + 1
    assert response.data == value
    assert response.expected == value
    assert response.compared is True
    assert response.settled is True

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["reads_accepted"] == 1


@pytest.mark.api
@pytest.mark.scenario("RD-DATA-PATTERNS")
def test_api_accepts_legal_boundaries(sync_data_module_template_backend_pc_64_entry__env):
    """Legal extreme address/data values are accepted, not truncated."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    pairs = [(0, 0), (63, DATA_MASK), (16, 1 << 49)]
    for address, value in pairs:
        env.write_transaction(address, value)
    for address, value in pairs:
        tx = env.read_transaction(16, address)
        assert tx.response.compared is True
        assert tx.response.expected == value
        assert tx.data == value
        assert_first_response(tx)

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.api
@pytest.mark.scenario("RD-DATA-PATTERNS", "CFG-SWEEP")
def test_api_alternating_payload_roundtrip(sync_data_module_template_backend_pc_64_entry__env):
    """The 0xA5A5-style alternating 50-bit payload survives write and read back.

    Oracle: the alternating literal written by this test, captured from the
    exported io_rdata_i_addr.  Completion: each written address is read back and
    compared full-width.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    alt = 0xA5A5A5A5A5A5 & DATA_MASK
    assert alt not in (0, DATA_MASK, 1 << 49)

    addresses = [0x0A, 0x2B, 0x3C]
    for address in addresses:
        env.write_transaction(address, alt)
    for address in addresses:
        tx = env.read_transaction(address % READ_PORT_COUNT, address)
        assert tx.response.compared is True
        assert tx.response.bypass is False
        assert tx.response.expected == alt
        assert tx.data == alt
        assert_first_response(tx)

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.api
@pytest.mark.parametrize("port", [-1, 17, 100])
def test_api_rejects_out_of_domain_read_port(sync_data_module_template_backend_pc_64_entry__env, port):
    env = sync_data_module_template_backend_pc_64_entry__env
    with pytest.raises(InvalidReadPortError):
        env.read_request({"port": port, "address": 0})


@pytest.mark.api
@pytest.mark.parametrize("address", [-1, 64, 1000])
def test_api_rejects_out_of_domain_address(sync_data_module_template_backend_pc_64_entry__env, address):
    env = sync_data_module_template_backend_pc_64_entry__env
    with pytest.raises(InvalidAddressError):
        env.read_request({"port": 0, "address": address})
    with pytest.raises(InvalidAddressError):
        env.write_request({"address": address, "data": 0})


@pytest.mark.api
@pytest.mark.parametrize("data", [-1, DATA_LIMIT, DATA_LIMIT + 7])
def test_api_rejects_out_of_domain_data(sync_data_module_template_backend_pc_64_entry__env, data):
    env = sync_data_module_template_backend_pc_64_entry__env
    with pytest.raises(InvalidDataError):
        env.write_request({"address": 0, "data": data})


@pytest.mark.api
def test_api_rejects_unknown_fields(sync_data_module_template_backend_pc_64_entry__env):
    env = sync_data_module_template_backend_pc_64_entry__env
    with pytest.raises(UnknownFieldError):
        env.read_request({"port": 0, "address": 0, "ren": 1})
    with pytest.raises(UnknownFieldError):
        env.write_request({"address": 0, "data": 0, "bank": 1})


@pytest.mark.api
def test_api_rejects_missing_fields(sync_data_module_template_backend_pc_64_entry__env):
    env = sync_data_module_template_backend_pc_64_entry__env
    with pytest.raises(MissingFieldError):
        env.read_request({"port": 0})
    with pytest.raises(MissingFieldError):
        env.write_request({"address": 3})
    with pytest.raises(MissingFieldError):
        env.write_request({"data": 3})


@pytest.mark.api
@pytest.mark.scenario("RD-DATA-PATTERNS", "CFG-SWEEP")
def test_full_width_toggle_sweep_on_all_ports(sync_data_module_template_backend_pc_64_entry__env):
    """Legal 0 / all-ones sweep over all 64 entries, read by every port.

    Oracle: the zero and full-width all-ones literals written by this test,
    compared through every read port.  Completion: after each value change
    every port compares the full-width value on entry 0, and every port reads
    low-nibble entries 0..15 plus one address from banks 1..3 so the entry
    decoder and bank address bits are exercised.  No illegal probe or unwritten
    address is used.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    zero = 0
    ones = DATA_MASK
    assert zero != ones
    addresses = list(range(16)) + [16, 32, 48]

    for address in range(64):
        env.write_transaction(address, zero)
    for port in range(READ_PORT_COUNT):
        for address in addresses:
            tx = env.read_transaction(port, address)
            assert tx.response.compared is True
            assert tx.response.expected == zero
            assert tx.data == zero

    for address in range(64):
        env.write_transaction(address, ones)
    for port in range(READ_PORT_COUNT):
        for address in addresses:
            tx = env.read_transaction(port, address)
            assert tx.response.compared is True
            assert tx.response.expected == ones
            assert tx.data == ones

    for address in range(64):
        env.write_transaction(address, zero)
    for port in range(READ_PORT_COUNT):
        tx = env.read_transaction(port, 0)
        assert tx.response.compared is True
        assert tx.response.expected == zero
        assert tx.data == zero

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["reads_accepted"] == READ_PORT_COUNT * (2 * len(addresses) + 1)
    assert summary["writes_accepted"] == summary["writes_committed"]
