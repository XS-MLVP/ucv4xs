"""Implemented G-RESET, G-CONFIG, G-ASSUME and G-IFACE scenarios.

The reset scenarios use the environment's reset_sequence, which exposes the
reset-high edges for observation; they never touch the reset pin.  ASSUME-STABLE
remains an environment input-stability check and gives no DUT data-correctness
credit.  Every expected value comes from the test's own write history or the
independent model.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import DATA_LIMIT, READ_PORT_COUNT
from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env.bundle import ALL_PORTS


DATA_MASK = DATA_LIMIT - 1


def pattern(index: int, salt: int = 0) -> int:
    """A deterministic 50-bit pattern unique for distinct (index, salt=0)."""

    return ((0x2AAAAAAAAAAAA ^ ((index + 1) * 0x0000010000000001)) + salt) & DATA_MASK


@pytest.mark.scenario("RST-INFLIGHT")
def test_rst_inflight_template(sync_data_module_template_backend_pc_64_entry__env):
    """Reset before the commit edge discards an accepted write.

    Oracle: write-event record + pre-reset snapshot + independent model.
    Completion: the in-flight write is classified discarded, A is observed in
    the reset window and after release, and a fresh write completes normally.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 0
    a = 0x17
    d_old = pattern(a)
    d_inflight = d_old ^ 0x11
    d_fresh = d_old ^ 0x22
    assert d_old != d_inflight != d_fresh
    env.write(a, d_old)
    registered = env.read(port, a)
    assert registered.rdata[port] == d_old

    env.accept_write(a, d_inflight)
    assert env.pending is not None
    commits_before = env.writes_committed
    compares_before = env.checker.compared_port_cycles

    high, release = env.reset_sequence(cycles=3)
    assert env.pending is None
    assert env.writes_discarded == 1
    assert env.writes_committed == commits_before
    assert len(high) == 3
    for snapshot in high:
        assert snapshot.reset == 1
        assert snapshot.committed is None
        assert snapshot.registered_addr[port] == a
        assert snapshot.compared[port] is True
        assert snapshot.expected[port] == d_old
        assert snapshot.rdata[port] == d_old
    assert release.reset == 0
    assert release.registered_addr[port] == a
    assert release.rdata[port] == d_old
    # The read path really was observed while reset was asserted.
    assert env.checker.compared_port_cycles > compares_before

    after = env.read_transaction(port, a)
    assert after.response.expected == d_old
    assert after.data == d_old

    fresh = env.write_transaction(a, d_fresh)
    assert fresh.accepted is True
    assert fresh.committed is True
    read_fresh = env.read_transaction(port, a)
    assert read_fresh.response.expected == d_fresh
    assert read_fresh.data == d_fresh

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_discarded"] == 1


@pytest.mark.scenario("RST-NO-INFLIGHT")
def test_rst_no_inflight_template(sync_data_module_template_backend_pc_64_entry__env):
    """Reset with no accepted write must not create a commit.

    Oracle: pre-reset snapshot + independent model.  Completion: the reset
    window contains zero commits and the post-release write is read back as d1.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 1
    a = 0x2A
    d1 = pattern(a)
    assert env.pending is None

    commits_before = env.writes_committed
    writes_before = len(env.write_history)
    high, release = env.reset_sequence(cycles=3)

    assert len(env.write_history) == writes_before
    assert env.writes_committed == commits_before
    assert env.writes_discarded == 0
    assert all(snapshot.committed is None for snapshot in high)
    assert release.reset == 0

    written = env.write_transaction(a, d1)
    assert written.accepted is True
    assert written.committed is True
    assert env.writes_committed == commits_before + 1

    tx = env.read_transaction(port, a)
    assert tx.response.compared is True
    assert tx.response.expected == d1
    assert tx.data == d1

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("RST-PRESERVE")
def test_rst_preserve_template(sync_data_module_template_backend_pc_64_entry__env):
    """Reset preserves committed storage and does not mask the read path.

    Oracle: pre-reset written snapshot + independent model.  Completion: every
    written address is read back after release, the held port is observed while
    reset is high, and the reset creates no new commit.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    addresses = [0x0F, 0x10, 0x1F, 0x20, 0x2F, 0x30]
    assert {address >> 4 for address in addresses} == {0, 1, 2, 3}
    values = {address: pattern(address) for address in addresses}
    assert len(set(values.values())) == len(addresses)
    for address, value in values.items():
        env.write(address, value)

    port = 7
    held_address = 0x10
    held = env.read(port, held_address)
    assert held.rdata[port] == values[held_address]

    snapshot_before = env.model.snapshot()
    commits_before = env.writes_committed
    compares_before = env.checker.compared_port_cycles

    high, release = env.reset_sequence(cycles=3)
    assert env.model.snapshot() == snapshot_before
    assert env.writes_committed == commits_before
    assert env.writes_discarded == 0
    assert len(high) == 3
    for snapshot in high:
        assert snapshot.reset == 1
        assert snapshot.committed is None
        assert snapshot.registered_addr[port] == held_address
        assert snapshot.compared[port] is True
        assert snapshot.rdata[port] == values[held_address]
    assert env.checker.compared_port_cycles > compares_before
    assert release.reset == 0

    for address in addresses:
        tx = env.read_transaction(port, address)
        assert tx.response.compared is True
        assert tx.response.expected == values[address]
        assert tx.data == values[address]

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("CFG-BOUNDARY")
def test_cfg_boundary_template(sync_data_module_template_backend_pc_64_entry__env):
    """The eight address-space boundaries map uniquely.

    Oracle: independent bank/entry map + model.  Completion: eight write-then-read
    full-width comparisons covering the 15/16, 31/32 and 47/48 transitions.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    addresses = [0, 15, 16, 31, 32, 47, 48, 63]
    values = {address: pattern(address) for address in addresses}
    assert len(set(values.values())) == len(addresses)
    for address in addresses:
        env.write(address, values[address])
    for index, address in enumerate(addresses):
        port = index % READ_PORT_COUNT
        tx = env.read_transaction(port, address)
        assert tx.response.compared is True
        assert tx.response.bypass is False
        assert tx.response.expected == values[address]
        assert tx.data == values[address]

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == summary["writes_committed"]


@pytest.mark.scenario("CFG-BANK-UNIQUE")
def test_cfg_bank_unique_template(sync_data_module_template_backend_pc_64_entry__env):
    """Each bank's entry 0 and entry 15 are independent.

    Oracle: independent address map + model.  Completion: every bank contributes
    an entry-0 and an entry-15 write-then-read comparison.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    entries = (0, 7, 15)
    addresses = [(bank << 4) | entry for bank in range(4) for entry in entries]
    values = {address: pattern(address) for address in addresses}
    assert len(set(values.values())) == len(addresses)
    for address in addresses:
        env.write(address, values[address])

    for index, address in enumerate(addresses):
        port = index % READ_PORT_COUNT
        tx = env.read_transaction(port, address)
        assert tx.response.compared is True
        assert tx.response.expected == values[address]
        assert tx.data == values[address]

    for bank in range(4):
        for entry in (0, 15):
            address = (bank << 4) | entry
            assert address in values
            assert env.model.value(address) == values[address]

    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("CFG-SWEEP")
def test_cfg_sweep_template(sync_data_module_template_backend_pc_64_entry__env):
    """Directed sweep of all 64 addresses.

    Oracle: independent bank/entry map + 64x50 model.  Completion: 64
    write-then-read full-width comparisons; report the covered address count.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    patterns = {address: pattern(address) for address in range(64)}
    assert len(set(patterns.values())) == 64
    for address in range(64):
        env.write(address, patterns[address])

    covered = 0
    for address in range(64):
        port = address % READ_PORT_COUNT
        tx = env.read_transaction(port, address)
        assert tx.response.compared is True
        assert tx.response.bypass is False
        assert tx.response.expected == patterns[address]
        assert tx.data == patterns[address]
        covered += 1
    assert covered == 64
    print(f"CFG-SWEEP covered_addresses={covered}/64")

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == 64
    assert summary["writes_committed"] == 64


@pytest.mark.scenario("ASSUME-STABLE")
def test_assume_stable_template(sync_data_module_template_backend_pc_64_entry__env):
    """Producer address/data stability on compared edges (environment check).

    Every accepted read/write edge is checked against the stimulus this test
    intended; a mismatch is an environment issue, never a DUT failure.  This
    node provides no DUT data-correctness credit.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 0
    a, b = 0x0C, 0x0D
    value_a, value_b = pattern(a), pattern(b)
    violations = []
    accepted_edges = 0

    for address, value in ((a, value_a), (b, value_b)):
        snapshot = env.accept_write(address, value)
        if snapshot.wen != 1 or snapshot.waddr != address or snapshot.wdata != value:
            violations.append(("write", snapshot.cycle, address, snapshot.waddr, value, snapshot.wdata))
        accepted_edges += 1
        env.commit_write()

    for address in (a, b, a):
        env.emit_read(port, address)
        batch = env.accept_emitted()
        snapshot = env.last
        if snapshot.ren[port] != 1 or snapshot.raddr[port] != address:
            violations.append(("read", snapshot.cycle, address, snapshot.raddr[port]))
        accepted_edges += 1
        env.observe_accept(batch)

    # A final accepted write with a stable address/data pair.
    c = 0x1C
    value_c = pattern(c)
    env.emit_write(c, value_c)
    batch = env.accept_emitted()
    snapshot = env.last
    if snapshot.wen != 1 or snapshot.waddr != c or snapshot.wdata != value_c:
        violations.append(("write", snapshot.cycle, c, snapshot.waddr, value_c, snapshot.wdata))
    accepted_edges += 1
    observed = env.observe_accept(batch)
    assert observed.write is not None
    assert observed.write.data == value_c

    assert not violations, f"environment input-stability violation: {violations}"
    assert accepted_edges == 6
    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("IFACE-CONSEC")
def test_iface_consec_template(sync_data_module_template_backend_pc_64_entry__env):
    """Consecutive valid edges are accepted without any handshake.

    Ten consecutive rising edges carry io_ren_i=1 with alternating addresses
    and three of them also carry io_wen_0=1.  No ready/valid/busy pin is driven
    or awaited.  Oracle: per-edge request history + independent model + port
    table.  Completion: every valid read edge is compared on its following edge
    and all writes commit.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 0
    addresses = [0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09]
    values = {address: pattern(address) for address in addresses}
    for address in addresses:
        env.write(address, values[address])

    write_edges = {
        1: (0x31, pattern(0x31)),
        3: (0x33, pattern(0x33)),
        5: (0x35, pattern(0x35)),
    }
    edges = []
    for index, address in enumerate(addresses):
        write = write_edges.get(index)
        snapshot = env.stream_edge({port: address}, write=write)
        edges.append(snapshot)
        assert snapshot.ren[port] == 1
        assert snapshot.raddr[port] == address
        if index > 0:
            previous = addresses[index - 1]
            assert snapshot.registered_addr[port] == previous
            assert snapshot.compared[port] is True
            assert snapshot.bypass[port] is False
            assert snapshot.rdata[port] == values[previous]
        if write is not None:
            assert snapshot.wen == 1
            assert snapshot.waddr == write[0]
            assert snapshot.wdata == write[1]

    final = env.hold(1)
    assert final.registered_addr[port] == addresses[-1]
    assert final.compared[port] is True
    assert final.rdata[port] == values[addresses[-1]]
    assert env.pending is None

    port_names = [spec.name for spec in ALL_PORTS]
    forbidden = ("ready", "valid", "busy", "full", "empty", "error", "cancel")
    assert [name for name in port_names if any(token in name for token in forbidden)] == []

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == summary["writes_committed"]


@pytest.mark.scenario("IFACE-CONCURRENT")
def test_iface_concurrent_template(sync_data_module_template_backend_pc_64_entry__env):
    """A read and a write accepted on the same edge both complete.

    Oracle: request history + independent model.  Completion: the same-edge read
    is compared against R's stored value and the write is confirmed by a
    post-commit read of A.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    r_address, a_address = 0x06, 0x27
    value_r = pattern(r_address)
    value_a_old = pattern(a_address)
    value_a_new = value_a_old ^ 0x13
    assert value_r != value_a_new
    env.write(r_address, value_r)
    env.write(a_address, value_a_old)

    env.emit_read(0, r_address)
    env.emit_write(a_address, value_a_new)
    batch = env.accept_emitted()
    observed = env.observe_accept(batch)

    response = observed.responses[0]
    assert response.address == r_address
    assert response.response_cycle == batch.edge_cycle + 1
    assert response.bypass is False
    assert response.compared is True
    assert response.expected == value_r
    assert response.data == value_r
    assert observed.write is not None
    assert observed.write.address == a_address
    assert observed.write.data == value_a_new

    tx_a = env.read_transaction(1, a_address)
    assert tx_a.response.compared is True
    assert tx_a.data == value_a_new
    tx_r = env.read_transaction(2, r_address)
    assert tx_r.response.compared is True
    assert tx_r.data == value_r

    summary = env.finish()
    assert summary["mismatches"] == 0
