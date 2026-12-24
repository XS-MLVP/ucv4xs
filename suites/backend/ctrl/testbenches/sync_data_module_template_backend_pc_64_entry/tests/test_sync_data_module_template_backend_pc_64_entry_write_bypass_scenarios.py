"""Implemented G-WRITE and G-BYPASS scenarios on the real DUT.

Each write is observed at both documented phases: the write-effective cycle
bypass and the post-commit ordinary read.  The bypass hit is decided from the
environment's recorded read/write addresses, never from a copied DUT comparator,
and every expected value is a 50-bit literal written by the test.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import DATA_LIMIT


DATA_MASK = DATA_LIMIT - 1


def pattern(index: int, salt: int = 0) -> int:
    """A deterministic 50-bit pattern unique for distinct (index, salt=0)."""

    return ((0x2AAAAAAAAAAAA ^ ((index + 1) * 0x0000010000000001)) + salt) & DATA_MASK


@pytest.mark.scenario("WR-BACK-TO-BACK")
def test_wr_back_to_back_template(sync_data_module_template_backend_pc_64_entry__env):
    """Two writes to the same address commit in accept order.

    Oracle: accept-order history + independent model.  Completion: both writes
    commit once and the final read returns d2.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 0
    a = 0x21
    d1, d2 = pattern(0x21), pattern(0x22)
    assert d1 != d2

    edge_e0 = env.accept_write(a, d1)
    assert edge_e0.committed is None
    assert edge_e0.accepted is not None
    assert edge_e0.accepted.address == a
    assert edge_e0.accepted.data == d1

    # E1 accepts d2 and commits d1 on the same edge.
    edge_e1 = env.accept_write(a, d2)
    assert edge_e1.committed is not None
    assert edge_e1.committed.address == a
    assert edge_e1.committed.data == d1
    assert edge_e1.accepted is not None
    assert edge_e1.accepted.data == d2

    # E2 commits d2.
    edge_e2 = env.commit_write()
    assert edge_e2.committed is not None
    assert edge_e2.committed.address == a
    assert edge_e2.committed.data == d2
    assert env.model.value(a) == d2

    tx = env.read_transaction(port, a)
    assert tx.response.compared is True
    assert tx.response.bypass is False
    assert tx.response.expected == d2
    assert tx.data == d2

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == 2
    assert summary["writes_committed"] == 2


@pytest.mark.scenario("WR-SINGLE-BANK")
def test_wr_single_bank_template(sync_data_module_template_backend_pc_64_entry__env):
    """One write updates exactly the targeted bank of one entry.

    Oracle: independent address mapping + preloaded model values.  Completion:
    every bank serves as target once and the other three are read back.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    entry = 7
    addresses = [(bank << 4) | entry for bank in range(4)]
    current = {address: pattern(0x30 + bank) for bank, address in enumerate(addresses)}
    assert len(set(current.values())) == 4
    for address, value in current.items():
        env.write(address, value)

    for target_bank in range(4):
        target_address = addresses[target_bank]
        new_value = pattern(0x40 + target_bank)
        assert new_value != current[target_address]
        env.write(target_address, new_value)
        current[target_address] = new_value

        for bank in range(4):
            address = addresses[bank]
            tx = env.read_transaction(bank, address)
            assert tx.response.compared is True
            assert tx.response.bypass is False
            assert tx.response.expected == current[address]
            assert tx.data == current[address]
            if bank == target_bank:
                assert tx.data == new_value
            else:
                assert tx.data != new_value

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == summary["writes_committed"]


@pytest.mark.scenario("BYP-SAME")
def test_byp_same_template(sync_data_module_template_backend_pc_64_entry__env):
    """A same-address write bypasses the same-edge registered read.

    Oracle: input write data d_new + environment-known address equality.
    Completion: compare the hit on the write-effective edge, then a normal read
    after commit.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 0
    a = 0x12
    d_old = pattern(a)
    d_new = d_old ^ 0x3
    assert d_new != d_old
    env.write(a, d_old)

    env.emit_read(port, a)
    env.emit_write(a, d_new)
    batch = env.accept_emitted()
    observed = env.observe_accept(batch)

    response = observed.responses[0]
    assert response.accept is batch.reads[0]
    assert response.address == a
    assert response.response_cycle == batch.edge_cycle + 1
    assert response.bypass is True
    assert response.expected == d_new
    assert response.data == d_new
    assert observed.write is not None
    assert observed.write.address == a
    assert observed.write.data == d_new

    after = env.read_transaction(port, a)
    assert after.response.bypass is False
    assert after.response.expected == d_new
    assert after.data == d_new

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["bypass_checks"] >= 1


@pytest.mark.scenario("BYP-SAME-MULTIPORT")
def test_byp_same_multiport_template(sync_data_module_template_backend_pc_64_entry__env):
    """Every port registered to the write address sees the bypass.

    Oracle: per-port registered-address history + write input + model.
    Completion: every hit port compared to d_new and the non-hit port compared
    to its own stored value in the same write-effective cycle.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    a = 0x33
    b = 0x3C
    d_old_a = pattern(a)
    value_b = pattern(b)
    d_new = d_old_a ^ 0x5
    assert d_new != d_old_a
    assert value_b != d_new
    env.write(a, d_old_a)
    env.write(b, value_b)

    hit_ports = [0, 1, 2]
    miss_port = 3
    env.read_many({port: a for port in hit_ports} | {miss_port: b})

    env.accept_write(a, d_new)
    committed = env.commit_write()
    assert committed.committed is not None
    assert committed.committed.address == a
    assert committed.committed.data == d_new

    for port in hit_ports:
        assert committed.registered_addr[port] == a
        assert committed.bypass[port] is True
        assert committed.expected[port] == d_new
        assert committed.rdata[port] == d_new
    assert committed.registered_addr[miss_port] == b
    assert committed.bypass[miss_port] is False
    assert committed.expected[miss_port] == value_b
    assert committed.rdata[miss_port] == value_b
    assert len(hit_ports) + 1 == 4

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["bypass_checks"] >= len(hit_ports)


@pytest.mark.scenario("BYP-HOLD")
def test_byp_hold_template(sync_data_module_template_backend_pc_64_entry__env):
    """A held address is bypassed even when io_ren_i is low.

    Oracle: recorded held-address history + input write data.  Completion: the
    write-effective cycle is proven to have ren=0, compared to d_new, then a
    post-commit read confirms d_new.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 4
    a = 0x25
    d_old = pattern(a)
    d_new = d_old ^ 0x9
    assert d_new != d_old
    env.write(a, d_old)

    held = env.read(port, a)
    assert held.rdata[port] == d_old

    accepted = env.accept_write(a, d_new)
    assert accepted.ren[port] == 0
    committed = env.commit_write()
    assert committed.ren[port] == 0
    assert committed.registered_addr[port] == a
    assert committed.bypass[port] is True
    assert committed.expected[port] == d_new
    assert committed.rdata[port] == d_new

    after = env.read_transaction(port, a)
    assert after.response.bypass is False
    assert after.data == d_new

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["bypass_checks"] >= 1


@pytest.mark.scenario("BYP-CROSS-BANK")
def test_byp_cross_bank_template(sync_data_module_template_backend_pc_64_entry__env):
    """Same entry, different bank must not bypass.

    Oracle: independent model at B + address map; B must keep d_old and differ
    from d_new while the same-bank port on A is the paired positive control.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    a, b = 0x12, 0x02
    assert (a & 0xF) == (b & 0xF)
    assert (a >> 4) != (b >> 4)
    old_a = pattern(a)
    old_b = pattern(b)
    d_new = old_a ^ 0x7
    assert d_new != old_a
    assert old_b != d_new
    env.write(a, old_a)
    env.write(b, old_b)

    env.read_many({0: b, 1: a})
    env.accept_write(a, d_new)
    committed = env.commit_write()

    assert committed.registered_addr[0] == b
    assert committed.bypass[0] is False
    assert committed.expected[0] == old_b
    assert committed.rdata[0] == old_b
    assert committed.rdata[0] != d_new

    assert committed.registered_addr[1] == a
    assert committed.bypass[1] is True
    assert committed.expected[1] == d_new
    assert committed.rdata[1] == d_new

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("BYP-CROSS-ENTRY")
def test_byp_cross_entry_template(sync_data_module_template_backend_pc_64_entry__env):
    """Same bank, different low nibble must not bypass.

    Oracle: independent model at B; the port must keep d_old and not take d_new.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    a, b = 0x12, 0x13
    assert (a >> 4) == (b >> 4)
    assert (a & 0xF) != (b & 0xF)
    old_a = pattern(a)
    old_b = pattern(b)
    d_new = old_a ^ 0xB
    assert d_new != old_a
    assert old_b != d_new
    env.write(a, old_a)
    env.write(b, old_b)

    env.read_many({0: b, 1: a})
    env.accept_write(a, d_new)
    committed = env.commit_write()

    assert committed.registered_addr[0] == b
    assert committed.bypass[0] is False
    assert committed.expected[0] == old_b
    assert committed.rdata[0] == old_b
    assert committed.rdata[0] != d_new

    assert committed.registered_addr[1] == a
    assert committed.bypass[1] is True
    assert committed.rdata[1] == d_new

    summary = env.finish()
    assert summary["mismatches"] == 0
