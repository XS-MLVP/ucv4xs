"""Environment self-check: real positive paths plus single-fault controls.

These nodes use the real native DUT through the root ``env`` fixture.  The
positive cases prove the transaction API, the same-edge 17-port sampling and the
full-width comparison actually run; the negative cases inject exactly one fault
at a known layer and require the environment to reject it at the promised check
point (checker compare, completion, or undefined handling).  This is facility
evidence, not DUT functional credit.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import (
    CheckerMismatch,
    READ_PORT_COUNT,
    UnsettledWriteError,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_positive_write_commit_read_roundtrip(sync_data_module_template_backend_pc_64_entry__env):
    """A committed write is read back at full 50-bit width by the checker."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    values = {
        0x05: 1,
        0x2A: (1 << 50) - 1,
    }
    for address, value in values.items():
        env.write(address, value)
    assert env.writes_accepted == len(values)
    assert env.writes_committed == len(values)
    assert env.pending is None

    for address, value in values.items():
        snapshot = env.read(0, address)
        assert snapshot.compared[0] is True
        assert snapshot.bypass[0] is False
        assert snapshot.expected[0] == value
        assert snapshot.rdata[0] == value

    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_positive_same_address_write_bypass(sync_data_module_template_backend_pc_64_entry__env):
    """An accepted write bypasses a same-address registered read for one cycle."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    address = 0x13
    old = 0xAA
    new = (1 << 50) - 3

    env.write(address, old)
    before = env.read(0, address)
    assert before.rdata[0] == old
    assert before.bypass[0] is False

    effective = env.accept_write(address, new)
    # The accept edge still shows the old committed data; the bypass of this
    # write is observable on the following (commit/sample) edge.
    assert effective.bypass[0] is False
    assert effective.rdata[0] == old

    committed = env.commit_write()
    assert committed.committed is not None
    assert committed.committed.data == new
    assert committed.bypass[0] is True
    assert committed.expected[0] == new
    assert committed.rdata[0] == new
    assert env.checker.bypass_checks >= 1

    after = env.hold(1)
    assert after.rdata[0] == new
    assert after.bypass[0] is False
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_positive_all_ports_sampled_in_one_edge(sync_data_module_template_backend_pc_64_entry__env):
    """All 17 read ports are captured and compared in the same cycle."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    addresses = [(port * 3) % 64 for port in range(READ_PORT_COUNT)]
    assert len(set(addresses)) == READ_PORT_COUNT
    values = [((port + 1) << 40) | (0xABC + port) for port in range(READ_PORT_COUNT)]
    for address, value in zip(addresses, values):
        env.write(address, value)

    snapshot = env.read_many({port: address for port, address in enumerate(addresses)})
    assert len(snapshot.rdata) == READ_PORT_COUNT
    assert snapshot.compared == (True,) * READ_PORT_COUNT
    assert snapshot.bypass == (False,) * READ_PORT_COUNT
    assert snapshot.rdata == tuple(values)
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_tampered_expected_is_rejected(sync_data_module_template_backend_pc_64_entry__env):
    """A wrong expected value must fail at the checker, not pass silently."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    address = 0x21
    good = 0x123456789AB & ((1 << 50) - 1)
    env.write(address, good)
    assert env.model.value(address) == good

    # Inject a single fault into the independent oracle only; the DUT still
    # holds the correct value, so the next read must be a real mismatch.
    bad = good ^ 0x1
    env.model.commit(address, bad)

    with pytest.raises(CheckerMismatch) as excinfo:
        env.read(0, address)

    assert "mismatch" in str(excinfo.value)
    recorded = env.checker.mismatches[-1]
    assert recorded["expected"] == bad
    assert recorded["actual"] == good
    assert recorded["bypass"] is False


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_unsettled_write_is_not_cleared(sync_data_module_template_backend_pc_64_entry__env):
    """``finish`` reports an accepted-but-uncommitted write instead of hiding it."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    env.accept_write(0x11, 0x55)
    assert env.pending is not None
    assert env.writes_accepted == 1
    assert env.writes_committed == 0

    with pytest.raises(UnsettledWriteError):
        env.finish()

    # Completion did not commit, reset or fabricate a response to clear it.
    assert env.pending is not None
    env.commit_write()
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_undefined_read_is_counted_not_passed(sync_data_module_template_backend_pc_64_entry__env):
    """An address never written is reported as undefined, never a zero pass."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    snapshot = env.read(0, 0x3F)
    assert snapshot.compared[0] is False
    assert snapshot.expected[0] is None
    assert env.checker.compared_port_cycles == 0
    assert env.checker.undefined_skips >= 1
    env.finish()
