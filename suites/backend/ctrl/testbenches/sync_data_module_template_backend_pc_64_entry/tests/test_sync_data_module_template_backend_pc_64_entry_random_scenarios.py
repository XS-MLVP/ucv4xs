
"""Constrained-random legal stimulus on the real DUT.

Every random draw comes from the SDK RNG that the root fixture seeds
(xspcomm.XSeed(--toffee-ut-seed) before the DUT is constructed), so a requested
seed reproduces the exact stimulus.  Randomness is confined to the legal domain:
read ports 0..16, 6-bit addresses and full 50-bit payloads.

Expected values stay independent of the DUT:

* env.IndependentModel (64 x 50, updated only from committed write events) is
  the checker oracle for every sampled edge, including the bypass cycle, and
* this module keeps its own literal write history (oracle) and asserts every
  bypass/miss value against the literal input payload.

A free random stream alone cannot promise that a corner is exercised at all, so
each round keeps a deterministic class guarantee (single/multi-port hit,
held-address bypass, cross-bank miss, cross-entry miss, hold + other-address
write + reissue, concurrent read/write, consecutive same-port reads, all-port
read, back-to-back writes).  The random part varies ports, addresses, payloads,
hold lengths and the read/write interleaving inside those classes.
"""

import hashlib

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xspcomm = _ucv_load_xspcomm('sync_data_module_template_backend_pc_64_entry')
from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import ADDRESS_SPACE, DATA_LIMIT, READ_PORT_COUNT

DATA_MASK = DATA_LIMIT - 1


def rnd(bound: int) -> int:
    """Draw a value in [0, bound) from the fixture-seeded SDK RNG."""

    assert bound > 0
    return int(xspcomm.xRandom(0, bound)) % bound


def random_payload() -> int:
    """A 50-bit payload built from two SDK-RNG draws."""

    return ((rnd(1 << 25) << 25) | rnd(1 << 25)) & DATA_MASK


def fresh_payload(*forbidden: int) -> int:
    """A random 50-bit payload distinct from every forbidden value."""

    value = random_payload()
    while value in forbidden:
        value = random_payload()
    return value


def stimulus_digest(values: dict) -> str:
    """Short digest of the drawn stimulus for the run receipt."""

    text = ",".join(f"{key:#04x}:{values[key]:#014x}" for key in sorted(values))
    return hashlib.sha256(text.encode("ascii")).hexdigest()[:16]


def pick_ports(count: int):
    """Draw *count* distinct read ports without replacement."""

    pool = list(range(READ_PORT_COUNT))
    chosen = []
    for _ in range(count):
        chosen.append(pool.pop(rnd(len(pool))))
    return chosen


def pick_addresses(count: int):
    """Draw *count* distinct addresses without replacement."""

    pool = list(range(ADDRESS_SPACE))
    chosen = []
    for _ in range(count):
        chosen.append(pool.pop(rnd(len(pool))))
    return chosen


MODES = (
    "hit",
    "multi_hit",
    "byp_hold",
    "cross_bank",
    "cross_entry",
    "hold",
    "concurrent",
    "consec",
    "iface",
    "all_ports",
    "back_to_back",
    "stream",
)


@pytest.mark.random
@pytest.mark.scenario("RD-DATA-PATTERNS")
def test_random_payload_roundtrip(sync_data_module_template_backend_pc_64_entry__env, request):
    """Random 50-bit payloads survive commit and random-order readback.

    Oracle: the test's own literal write history plus the independent 64x50
    model.  Completion: every accepted read is compared on the following edge.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    written = {}
    for address in pick_addresses(ADDRESS_SPACE):
        value = random_payload()
        written[address] = value
        env.write(address, value)

    # A degenerate RNG that repeats payloads would hide payload aliasing; this
    # guards the stimulus facility, it is not a DUT expectation.
    assert len(set(written.values())) == ADDRESS_SPACE
    seed = request.config.getoption("--toffee-ut-seed")
    print(
        "random-stimulus test=payload seed=%s digest=%s"
        % (seed, stimulus_digest(written))
    )

    compared = 0
    for address in pick_addresses(ADDRESS_SPACE):
        port = rnd(READ_PORT_COUNT)
        tx = env.read_transaction(port, address)
        assert tx.response.compared is True
        assert tx.response.bypass is False
        assert tx.response.expected == written[address]
        assert tx.data == written[address]
        compared += 1

    # Same-cycle multi-port sampling of random addresses and payloads.
    ports = pick_ports(READ_PORT_COUNT)
    requests = dict(zip(ports, pick_addresses(READ_PORT_COUNT)))
    snapshot = env.read_many(requests)
    for port, address in requests.items():
        assert snapshot.registered_addr[port] == address
        assert snapshot.compared[port] is True
        assert snapshot.expected[port] == written[address]
        assert snapshot.rdata[port] == written[address]

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_accepted"] == ADDRESS_SPACE
    assert summary["writes_committed"] == ADDRESS_SPACE
    assert compared == ADDRESS_SPACE


@pytest.mark.random
@pytest.mark.scenario("BYP-SAME")
@pytest.mark.scenario("BYP-SAME-MULTIPORT")
@pytest.mark.scenario("BYP-HOLD")
@pytest.mark.scenario("BYP-CROSS-BANK")
@pytest.mark.scenario("BYP-CROSS-ENTRY")
@pytest.mark.scenario("HOLD-MULTI-CYCLE")
@pytest.mark.scenario("HOLD-OTHER-WRITE")
@pytest.mark.scenario("HOLD-REISSUE")
@pytest.mark.scenario("WR-COMMIT")
@pytest.mark.scenario("WR-BACK-TO-BACK")
@pytest.mark.scenario("RD-ACCEPT-INTERLEAVE")
@pytest.mark.scenario("RD-DATA-CONSEC")
@pytest.mark.scenario("RD-DATA-ALL-PORTS")
@pytest.mark.scenario("IFACE-CONSEC")
@pytest.mark.scenario("IFACE-CONCURRENT")
def test_random_bypass_hold_and_pipeline_classes(sync_data_module_template_backend_pc_64_entry__env, request):
    """Randomised legal history around every bypass/hold/pipeline corner.

    Each mode forces the distinguishing class, then randomises ports, addresses,
    payloads, hold length and interleaving inside it.  Expected values are the
    environment's independent model (all accepted reads are compared one edge
    after acceptance) and the literal payloads written by this test.
    """

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    oracle = {}
    for address in range(ADDRESS_SPACE):
        value = random_payload()
        oracle[address] = value
        env.write(address, value)

    seen = {mode: 0 for mode in MODES}
    forced_hits = 0

    for _round in range(2):
        for mode in MODES:
            if mode in ("hit", "multi_hit"):
                address = rnd(ADDRESS_SPACE)
                if mode == "hit":
                    count = 1 + rnd(3)
                else:
                    count = 3 + rnd(READ_PORT_COUNT - 3)
                ports = pick_ports(count)
                env.read_many({port: address for port in ports})
                new_value = fresh_payload(oracle[address])
                env.accept_write(address, new_value)
                commit = env.commit_write()
                assert commit.committed is not None
                assert commit.committed.address == address
                assert commit.committed.data == new_value
                for port in ports:
                    assert commit.registered_addr[port] == address
                    assert commit.bypass[port] is True
                    assert commit.expected[port] == new_value
                    assert commit.rdata[port] == new_value
                    forced_hits += 1
                oracle[address] = new_value
                seen[mode] += 1

            elif mode == "byp_hold":
                address = rnd(ADDRESS_SPACE)
                port = pick_ports(1)[0]
                held = env.read_many({port: address})
                assert held.rdata[port] == oracle[address]
                new_value = fresh_payload(oracle[address])
                accepted = env.accept_write(address, new_value)
                assert accepted.ren[port] == 0
                commit = env.commit_write()
                assert commit.ren[port] == 0
                assert commit.registered_addr[port] == address
                assert commit.bypass[port] is True
                assert commit.expected[port] == new_value
                assert commit.rdata[port] == new_value
                oracle[address] = new_value
                forced_hits += 1
                seen[mode] += 1

            elif mode in ("cross_bank", "cross_entry"):
                address = rnd(ADDRESS_SPACE)
                bank, entry = address >> 4, address & 0xF
                if mode == "cross_bank":
                    other = (((bank + 1 + rnd(3)) % 4) << 4) | entry
                    assert (address & 0xF) == (other & 0xF)
                    assert (address >> 4) != (other >> 4)
                else:
                    other = (bank << 4) | ((entry + 1 + rnd(15)) % 16)
                    assert (address >> 4) == (other >> 4)
                    assert (address & 0xF) != (other & 0xF)
                assert other != address
                miss_port, hit_port = pick_ports(2)
                env.read_many({miss_port: other, hit_port: address})
                new_value = fresh_payload(oracle[address], oracle[other])
                env.accept_write(address, new_value)
                commit = env.commit_write()
                assert commit.committed is not None
                assert commit.committed.data == new_value
                assert commit.registered_addr[miss_port] == other
                assert commit.bypass[miss_port] is False
                assert commit.expected[miss_port] == oracle[other]
                assert commit.rdata[miss_port] == oracle[other]
                assert commit.rdata[miss_port] != new_value
                assert commit.registered_addr[hit_port] == address
                assert commit.bypass[hit_port] is True
                assert commit.expected[hit_port] == new_value
                assert commit.rdata[hit_port] == new_value
                oracle[address] = new_value
                forced_hits += 1
                seen[mode] += 1

            elif mode == "hold":
                address, other = pick_addresses(2)
                port = pick_ports(1)[0]
                first = env.read_many({port: address})
                assert first.rdata[port] == oracle[address]
                env.hold(1 + rnd(4))
                new_value = fresh_payload(oracle[other], oracle[address])
                env.accept_write(other, new_value)
                commit = env.commit_write()
                assert commit.committed is not None
                assert commit.committed.address == other
                assert commit.ren[port] == 0
                assert commit.registered_addr[port] == address
                assert commit.bypass[port] is False
                assert commit.expected[port] == oracle[address]
                assert commit.rdata[port] == oracle[address]
                assert commit.rdata[port] != new_value
                oracle[other] = new_value
                # HOLD-REISSUE: the held port switches to the new address.
                tx = env.read_transaction(port, other)
                assert tx.response.bypass is False
                assert tx.response.expected == oracle[other]
                assert tx.data == oracle[other]
                seen[mode] += 1

            elif mode == "concurrent":
                address, read_address = pick_addresses(2)
                read_port, probe_port = pick_ports(2)
                new_value = fresh_payload(oracle[address], oracle[read_address])
                env.stream_edge(
                    reads={read_port: read_address}, write=(address, new_value)
                )
                commit = env.commit_write()
                assert commit.committed is not None
                assert commit.committed.address == address
                assert commit.committed.data == new_value
                assert commit.registered_addr[read_port] == read_address
                assert commit.bypass[read_port] is False
                assert commit.expected[read_port] == oracle[read_address]
                assert commit.rdata[read_port] == oracle[read_address]
                oracle[address] = new_value
                tx = env.read_transaction(probe_port, address)
                assert tx.data == new_value
                seen[mode] += 1

            elif mode == "consec":
                address, other = pick_addresses(2)
                port = pick_ports(1)[0]
                env.stream_edge(reads={port: address})
                second = env.stream_edge(reads={port: other})
                assert second.registered_addr[port] == address
                assert second.expected[port] == oracle[address]
                assert second.rdata[port] == oracle[address]
                third = env.stream_edge()
                assert third.registered_addr[port] == other
                assert third.expected[port] == oracle[other]
                assert third.rdata[port] == oracle[other]
                assert third.bypass[port] is False
                seen[mode] += 1

            elif mode == "iface":
                # IFACE-CONSEC: eight consecutive read-active edges, no stall.
                for _ in range(8):
                    reads = {
                        port: rnd(ADDRESS_SPACE)
                        for port in pick_ports(1 + rnd(3))
                    }
                    env.stream_edge(reads=reads)
                settle = env.stream_edge()
                assert settle.reset == 0
                seen[mode] += 1

            elif mode == "all_ports":
                # RD-DATA-ALL-PORTS: all 17 ports read random addresses at once.
                all_requests = {
                    port: rnd(ADDRESS_SPACE) for port in range(READ_PORT_COUNT)
                }
                env.stream_edge(reads=all_requests)
                sample = env.stream_edge()
                for port, address in all_requests.items():
                    assert sample.registered_addr[port] == address
                    assert sample.compared[port] is True
                    assert sample.expected[port] == oracle[address]
                    assert sample.rdata[port] == oracle[address]
                seen[mode] += 1

            elif mode == "back_to_back":
                address = rnd(ADDRESS_SPACE)
                first_value = fresh_payload(oracle[address])
                second_value = fresh_payload(oracle[address], first_value)
                env.stream_edge(write=(address, first_value))
                first_commit = env.stream_edge(write=(address, second_value))
                assert first_commit.committed is not None
                assert first_commit.committed.address == address
                assert first_commit.committed.data == first_value
                oracle[address] = first_value
                second_commit = env.stream_edge()
                assert second_commit.committed is not None
                assert second_commit.committed.data == second_value
                oracle[address] = second_value
                tx = env.read_transaction(rnd(READ_PORT_COUNT), address)
                assert tx.data == second_value
                seen[mode] += 1

            else:  # stream
                for _ in range(6):
                    reads = {}
                    for port in range(READ_PORT_COUNT):
                        if rnd(3) == 0:
                            reads[port] = rnd(ADDRESS_SPACE)
                    write = None
                    if rnd(2) == 0:
                        write = (rnd(ADDRESS_SPACE), random_payload())
                    snapshot = env.stream_edge(reads=reads, write=write)
                    if snapshot.accepted is not None:
                        oracle[snapshot.accepted.address] = snapshot.accepted.data
                seen[mode] += 1

    if env.pending is not None:
        env.commit_write()
    env.hold(2)

    summary = env.finish()
    assert summary["mismatches"] == 0
    assert summary["writes_discarded"] == 0
    assert summary["writes_accepted"] == summary["writes_committed"]
    assert summary["bypass_checks"] >= forced_hits
    assert summary["compared_port_cycles"] >= forced_hits
    for address in range(ADDRESS_SPACE):
        assert env.model.value(address) == oracle[address]
    for mode, count in seen.items():
        assert count >= 1, f"random rounds never exercised {mode}"
    seed = request.config.getoption("--toffee-ut-seed")
    print(
        "random-stimulus test=classes seed=%s digest=%s forced_hits=%d"
        % (seed, stimulus_digest(oracle), forced_hits)
    )
