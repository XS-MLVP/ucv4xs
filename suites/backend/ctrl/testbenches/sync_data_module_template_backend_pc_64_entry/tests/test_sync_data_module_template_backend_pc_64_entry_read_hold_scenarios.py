"""Implemented G-READ and G-HOLD scenarios on the real DUT.

Every expected value comes from this test's own write history or the
environment's independent 64 x 50 software model; no test reads a DUT internal,
drives a physical pin, or calls Step.  Each scenario states the legal stimulus,
the independent oracle and the completion obligation it actually executes.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import DATA_LIMIT, READ_PORT_COUNT


DATA_MASK = DATA_LIMIT - 1


def pattern(index: int, salt: int = 0) -> int:
    """A deterministic 50-bit pattern unique for distinct (index, salt=0)."""

    return ((0x2AAAAAAAAAAAA ^ ((index + 1) * 0x0000010000000001)) + salt) & DATA_MASK


@pytest.mark.scenario("RD-ACCEPT-INTERLEAVE")
def test_rd_accept_interleave_template(sync_data_module_template_backend_pc_64_entry__env):
    """Valid/invalid/valid read history on one port.

    Oracle: per-port accepted-read history + independent model.  Completion:
    compare A after E1 and B after E3, prove the E2 held edge accepted no read,
    and leave no unsettled read.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 3
    a, b = 0x12, 0x2B
    value_a, value_b = pattern(a), pattern(b)
    assert value_a != value_b
    env.write(a, value_a)
    env.write(b, value_b)

    reads_before = len(env.read_history)

    # E1: ren=1, raddr=A (accept edge).
    env.emit_read(port, a)
    batch_e1 = env.accept_emitted()
    assert batch_e1.reads[0].port == port
    assert batch_e1.reads[0].address == a
    assert len(env.read_history) == reads_before + 1
    accepted_after_e1 = env.reads_accepted

    # E2: held edge, ren=0; it samples A and must not accept a read.
    observed_e1 = env.observe_accept(batch_e1)
    response_a = observed_e1.responses[0]
    assert response_a.accept is batch_e1.reads[0]
    assert response_a.response_cycle == batch_e1.edge_cycle + 1
    assert response_a.address == a
    assert response_a.compared is True
    assert response_a.bypass is False
    assert response_a.expected == value_a
    assert response_a.data == value_a
    assert env.reads_accepted == accepted_after_e1
    assert env.last.ren[port] == 0
    assert env.last.registered_addr[port] == a
    assert env.last.rdata[port] == value_a

    # E3: ren=1, raddr=B; the E2 edge did not change the registered address.
    env.emit_read(port, b)
    batch_e3 = env.accept_emitted()
    assert batch_e3.reads[0].address == b
    assert env.reads_accepted == accepted_after_e1 + 1
    observed_e3 = env.observe_accept(batch_e3)
    response_b = observed_e3.responses[0]
    assert response_b.address == b
    assert response_b.response_cycle == batch_e3.edge_cycle + 1
    assert response_b.compared is True
    assert response_b.bypass is False
    assert response_b.expected == value_b
    assert response_b.data == value_b
    assert response_b.data != response_a.data

    port_reads = [event for event in env.read_history if event.port == port]
    assert [event.address for event in port_reads] == [a, b]
    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["reads_accepted"] == len(env.read_history)


@pytest.mark.scenario("RD-DATA-ALL-PORTS")
def test_rd_data_all_ports_template(sync_data_module_template_backend_pc_64_entry__env):
    """All 17 read ports sampled on one edge without crosstalk.

    Oracle: independent model indexed by each port's registered address plus the
    independent bank/entry map.  Completion: one full-width comparison per port
    on the same response edge.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    addresses = [0, 15, 16, 31, 32, 47, 48, 63, 1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert len(addresses) == READ_PORT_COUNT
    assert len(set(addresses)) == READ_PORT_COUNT
    # Cover every bank and the entry-0 / entry-15 boundaries in the address set.
    assert {address >> 4 for address in addresses} == {0, 1, 2, 3}
    assert 0 in {address & 0xF for address in addresses}
    assert 15 in {address & 0xF for address in addresses}

    values = [pattern(address) for address in addresses]
    assert len(set(values)) == READ_PORT_COUNT
    for address, value in zip(addresses, values):
        env.write(address, value)

    snapshot = env.read_many({port: address for port, address in enumerate(addresses)})
    assert snapshot.registered_addr == tuple(addresses)
    assert snapshot.compared == (True,) * READ_PORT_COUNT
    assert snapshot.bypass == (False,) * READ_PORT_COUNT
    assert snapshot.expected == tuple(values)
    assert snapshot.rdata == tuple(values)
    for port, address in enumerate(addresses):
        assert env.model.value(address) == values[port]

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["reads_accepted"] >= READ_PORT_COUNT


@pytest.mark.scenario("RD-DATA-CONSEC")
def test_rd_data_consec_template(sync_data_module_template_backend_pc_64_entry__env):
    """Consecutive reads on one port replace the previous result.

    Stimulus uses one rising edge per read (io_ren_i=1 on both E1 and E2), so
    the second registered address really does replace the first.  Oracle:
    ordered request history + independent model.  Completion: compare A on the
    edge after E1 and B on the edge after E2.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 0
    a, b = 0x05, 0x2A
    value_a, value_b = pattern(a), pattern(b)
    assert value_a != value_b
    env.write(a, value_a)
    env.write(b, value_b)

    # E1: ren=1 A.  The port was not registered before, so this edge has no
    # legal response to compare; it only registers A.
    edge_e1 = env.stream_read(port, a)
    assert edge_e1.ren[port] == 1
    assert edge_e1.raddr[port] == a
    assert edge_e1.compared[port] is False

    # E2: ren=1 B, while the output of the E1 registration is visible.
    edge_e2 = env.stream_read(port, b)
    assert edge_e2.ren[port] == 1
    assert edge_e2.raddr[port] == b
    assert edge_e2.registered_addr[port] == a
    assert edge_e2.compared[port] is True
    assert edge_e2.bypass[port] is False
    assert edge_e2.expected[port] == value_a
    assert edge_e2.rdata[port] == value_a

    # E3: held edge; B's response replaces A.
    edge_e3 = env.hold(1)
    assert edge_e3.registered_addr[port] == b
    assert edge_e3.compared[port] is True
    assert edge_e3.expected[port] == value_b
    assert edge_e3.rdata[port] == value_b
    assert edge_e3.rdata[port] != edge_e2.rdata[port]

    port_reads = [event for event in env.read_history if event.port == port]
    assert [event.address for event in port_reads] == [a, b]
    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("HOLD-MULTI-CYCLE")
def test_hold_multi_cycle_template(sync_data_module_template_backend_pc_64_entry__env):
    """A registered address holds its data across idle edges.

    Oracle: independent model at A + recorded held-address history.  Completion:
    compare every edge of a five-edge hold window, then end it with a new read.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 5
    a, b = 0x1A, 0x1B
    value_a, value_b = pattern(a), pattern(b)
    env.write(a, value_a)
    env.write(b, value_b)

    first = env.read(port, a)
    assert first.compared[port] is True
    assert first.rdata[port] == value_a

    window = []
    for _ in range(5):
        snapshot = env.hold(1)
        window.append(snapshot)
        assert snapshot.ren[port] == 0
        assert snapshot.registered_addr[port] == a
        assert snapshot.compared[port] is True
        assert snapshot.bypass[port] is False
        assert snapshot.expected[port] == value_a
        assert snapshot.rdata[port] == value_a

    # End the window by re-issuing io_ren_i=1 on a different address.
    ending = env.read(port, b)
    assert ending.registered_addr[port] == b
    assert ending.compared[port] is True
    assert ending.rdata[port] == value_b
    assert len(window) == 5

    port_reads = [event for event in env.read_history if event.port == port]
    assert [event.address for event in port_reads] == [a, b]
    summary = env.finish()
    assert summary["mismatches"] == 0


@pytest.mark.scenario("HOLD-OTHER-WRITE")
def test_hold_other_write_template(sync_data_module_template_backend_pc_64_entry__env):
    """A write to another address must not disturb a held port.

    Oracle: independent model at A and B; the B write updates only B.  Completion:
    compare the held port at B's accept/effective edge and after commit, and
    confirm B committed while A is unchanged.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 1
    a, b = 0x12, 0x23
    assert (a >> 4) != (b >> 4)
    value_a = pattern(a)
    value_b_old = pattern(b)
    value_b_new = value_b_old ^ 0x1
    assert value_b_new != value_b_old
    env.write(a, value_a)
    env.write(b, value_b_old)

    held = env.read(port, a)
    assert held.rdata[port] == value_a

    # B's accept edge: this write is not effective yet, A must still hold.
    accepted = env.accept_write(b, value_b_new)
    assert accepted.registered_addr[port] == a
    assert accepted.bypass[port] is False
    assert accepted.rdata[port] == value_a

    # B's effective/commit edge: the held A port must stay at A's value.
    committed = env.commit_write()
    assert committed.committed is not None
    assert committed.committed.address == b
    assert committed.committed.data == value_b_new
    assert committed.registered_addr[port] == a
    assert committed.bypass[port] is False
    assert committed.expected[port] == value_a
    assert committed.rdata[port] == value_a
    assert env.model.value(a) == value_a
    assert env.model.value(b) == value_b_new

    after = env.hold(1)
    assert after.registered_addr[port] == a
    assert after.rdata[port] == value_a

    read_b = env.read(port, b)
    assert read_b.compared[port] is True
    assert read_b.rdata[port] == value_b_new

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == summary["writes_committed"]


@pytest.mark.scenario("HOLD-REISSUE")
def test_hold_reissue_template(sync_data_module_template_backend_pc_64_entry__env):
    """A new read edge interrupts a hold and switches the held address.

    Oracle: request history + independent model at A and B.  Completion: compare
    B after the re-issue and across the following held edges.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    port = 2
    a, b = 0x04, 0x35
    value_a, value_b = pattern(a), pattern(b)
    assert value_a != value_b
    env.write(a, value_a)
    env.write(b, value_b)

    first = env.read(port, a)
    assert first.rdata[port] == value_a
    for _ in range(2):
        held = env.hold(1)
        assert held.ren[port] == 0
        assert held.registered_addr[port] == a
        assert held.rdata[port] == value_a

    # E1: re-issue io_ren_i=1 with B.
    env.emit_read(port, b)
    batch = env.accept_emitted()
    assert batch.reads[0].address == b
    observed = env.observe_accept(batch)
    response = observed.responses[0]
    assert response.address == b
    assert response.response_cycle == batch.edge_cycle + 1
    assert response.compared is True
    assert response.expected == value_b
    assert response.data == value_b

    # E2 onwards: ren=0 keeps B.
    for _ in range(2):
        held = env.hold(1)
        assert held.ren[port] == 0
        assert held.registered_addr[port] == b
        assert held.rdata[port] == value_b

    port_reads = [event for event in env.read_history if event.port == port]
    assert [event.address for event in port_reads] == [a, b]
    summary = env.finish()
    assert summary["mismatches"] == 0
