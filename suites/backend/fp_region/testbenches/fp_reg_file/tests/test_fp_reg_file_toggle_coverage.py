"""Coverage-driven memory sweep exercising every stored bit with both values.

The baseline random and template cases write one distinguishable value per
address, so many of the 256x64 storage bits (and the mirrored debug outputs that
read them) never observe both a 0 and a 1.  This deterministic case adds a legal
full-pattern sweep over the existing ``S-MEM-SWEEP`` scenario: every address is
written with all ones and then with all zeros through all seven write ports, and
each phase is followed by a 14-port read sweep of the whole address space.

The expected data still comes only from the recorded write history in
``env.oracle`` (never a DUT readback), and the shared environment checker compares
the post-edge read/debug snapshot on every cycle.  The case asserts the same
relationship locally and closes with a bounded ``finish()``.
"""

import pytest

MASK = (1 << 64) - 1
ADDRESSES = 256
READ_PORTS = 14
WRITE_PORTS = 7


async def _finish_bounded(env, expected_cycles):
    """Close the scenario: no pending request, exact edge count, real compares."""

    stats = await env.finish()
    assert stats["outstanding_writes"] == 0
    assert stats["outstanding_reads"] == 0
    assert stats["cycles"] == expected_cycles
    assert stats["checked"] > 0
    return stats


@pytest.mark.scenario("S-MEM-SWEEP")
async def test_template_memory_full_pattern_toggle_sweep(fp_reg_file__env):
    """FR-MEM-01 / FR-READ-02: all addresses, all bits, both fill values.

    Stimulus: for ``data`` in (all ones, all zeros), write ``data`` to every
    address ``0..255`` (all seven ports active on the same address), then read
    every address back through all 14 read ports.

    Expected: read data and ``debug[K]`` equal the latest value written to
    ``K``; the full 64-bit word is compared, so a truncated width would differ.

    Oracle: independent 256x64 software array updated only from the recorded
    write history; the DUT memory and read outputs are never read for expected.

    Completion: each address is written and read at both fill values, every
    write port participates, and no transaction is left outstanding.
    """

    env = fp_reg_file__env
    cycles = 0
    sweep = list(range(ADDRESSES))

    for data in (MASK, 0):
        for addr in sweep:
            for port in range(WRITE_PORTS):
                env.emit_write(port=port, addr=addr, data=data)
            await env.accept(read_addrs=0)
            cycles += 1

        for start in range(0, ADDRESSES, READ_PORTS):
            chunk = sweep[start:start + READ_PORTS]
            vector = chunk + [chunk[-1]] * (READ_PORTS - len(chunk))
            observation = await env.accept(read_addrs=vector)
            for port, addr in enumerate(chunk):
                assert observation.response(port).addr == addr
                assert observation.response(port).data == data, (
                    "phase=%#x read[%d] addr=%d" % (data, port, addr)
                )
            cycles += 1

        odd_vector = tuple(range(1, READ_PORTS + 1))
        observation = await env.accept(read_addrs=odd_vector)
        for port, addr in enumerate(odd_vector):
            assert observation.response(port).addr == addr
            assert observation.response(port).data == data, (
                "phase=%#x odd[%d] addr=%d" % (data, port, addr)
            )
        cycles += 1

    await _finish_bounded(env, cycles)
