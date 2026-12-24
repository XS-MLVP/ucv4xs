"""Real-DUT scenario cases for the eight active scenarios that were still
declared as templates in stage 13.

Each case now builds a legal precondition, drives the real exported FpRegFile
pins through the transaction environment, compares the observed post-edge
snapshot against an independent oracle (``env.oracle`` / fixed input constants,
never a DUT readback) and settles with a bounded ``finish()`` that must report
no outstanding transaction.  The ten scenarios already implemented in
``test_api_functional.py`` are not rewritten here; the final selftest only
mechanically checks that every active scenario still has a scenario marker.

Traceability identifiers live in ``docs/spec/verification/FpRegFile.md``
(scenarios) and ``docs/spec/design/FpRegFile.md`` (requirements/checkpoints).
The ``@pytest.mark.scenario`` marker declares association; the assertions and
the shared ``env`` checker are what actually compare hardware.
"""

import re
from pathlib import Path

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env.ports import (
    PORT_GROUPS,
    PORT_SPECS,
    _signal_direction,
    _signal_width,
    inspect_port_map,
)
from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import WriteRequest

_TESTS_DIR = Path(__file__).resolve().parent
_VERIFICATION_SPEC = _TESTS_DIR.parent / "docs" / "spec" / "verification" / "FpRegFile.md"
_SCENARIO_MARKER = re.compile(r'@pytest\.mark\.scenario\("(S-[A-Z0-9-]+)"\)')
_SCENARIO_BLOCK = re.compile(
    r"^  - id: (S-[A-Z0-9-]+)\n(.*?)(?=^  - id:|\Z)", re.MULTILINE | re.DOTALL
)

MASK = (1 << 64) - 1
ALT_A = 0xAAAAAAAAAAAAAAAA
ALT_B = 0x5555555555555555
PAT_A = 0x0123456789ABCDEF
PAT_B = 0xFEDCBA9876543210
PAT_C = 0x0F0F0F0F0F0F0F0F
PAT_D = 0xF0F0F0F0F0F0F0F0
PHI = 0x9E3779B97F4A7C15


async def _finish_bounded(env, expected_cycles):
    """Close the scenario: no pending request, exact edge count, real compares."""

    stats = await env.finish()
    assert stats["outstanding_writes"] == 0
    assert stats["outstanding_reads"] == 0
    assert stats["cycles"] == expected_cycles
    assert stats["checked"] > 0
    return stats


@pytest.mark.scenario("S-PORT-MAP")
async def test_template_port_map_matches_io_contract(fp_reg_file__env):
    """FR-PORT-01 / C-PORT-01: real exported port set matches the IO contract.

    Stimulus: statically enumerate the real top-level exported pins of the
    compiled DUT only.

    Expected: exactly 306 pins with the contract directions and widths (1 clock,
    14 read ports, 7 write ports, 256 debug slots; read/write address 8 bits,
    read/write data 64 bits) and no reset/valid/ready/flush/error pin.

    Oracle: ``FpRegFile_RTL/FpRegFile.md#附录-aio-定义与接口约束`` versus the
    inspected real pin map.

    Completion: all 306 pins checked one by one; a structural range check, never
    a positive functional PASS.
    """

    env = fp_reg_file__env
    mapping = inspect_port_map(getattr(env, "dut"))
    expected_names = {spec.name for spec in PORT_SPECS}
    assert set(mapping) == expected_names
    assert len(mapping) == 306
    assert {group: len(names) for group, names in PORT_GROUPS.items()} == {
        "clock": 1,
        "read_addr": 14,
        "read_data": 14,
        "write_wen": 7,
        "write_addr": 7,
        "write_data": 7,
        "debug": 256,
    }
    for spec in PORT_SPECS:
        signal = getattr(getattr(env, "dut"), spec.name)
        assert _signal_width(signal) == spec.width, spec.name
        assert _signal_direction(signal) == spec.direction, spec.name
        assert mapping[spec.name] == spec


@pytest.mark.scenario("S-PORT-SCOPE")
async def test_template_port_scope_has_no_control_or_error_pins(fp_reg_file__env):
    """FR-PORT-03 / C-PORT-03: explicit absence of control/error interfaces.

    Stimulus: statically review the real top-level port list; do not drive and
    do not expect any reset/valid/ready/flush/error/clock-gating control pin.

    Expected: none of those control or error interfaces exist; cross-port
    ordering, write arbitration, handshake completion, error reporting,
    gating and cancel/replay have no positive obligation in this DUT layer.

    Oracle: ``FpRegFile_RTL/FpRegFile.md#时序与状态`` and
    ``#附录-aio-定义与接口约束``.

    Completion: confirm the absence of each listed interface.  This is a scope
    statement only and never a positive functional PASS.
    """

    env = fp_reg_file__env
    forbidden = re.compile(
        r"(reset|rst|valid|ready|flush|error|cancel|replay|gate|enable)", re.I
    )
    offenders = []
    exported = []
    for name in dir(getattr(env, "dut")):
        if name != "clock" and not name.startswith("io_"):
            continue
        signal = getattr(getattr(env, "dut"), name)
        if not (callable(getattr(signal, "W", None)) and callable(getattr(signal, "IsInIO", None))):
            continue
        exported.append(name)
        if forbidden.search(name):
            offenders.append(name)
    assert exported, "no exported pins found on the real DUT"
    assert not offenders, "unexpected control/error pins: %s" % offenders
    assert set(PORT_GROUPS) == {
        "clock",
        "read_addr",
        "read_data",
        "write_wen",
        "write_addr",
        "write_data",
        "debug",
    }


@pytest.mark.scenario("S-MEM-SWEEP")
async def test_template_memory_sweep_all_256_addresses(fp_reg_file__env):
    """FR-MEM-01 / C-MEM-01: every architectural address is independently addressable.

    Stimulus: through the 7 write ports write a mutually distinguishable 64-bit
    value to each of the 256 addresses ``0..255`` (batched 7 per edge); observe
    each write through the debug mirror and then read every address back; then
    rewrite some addresses with new values.

    Expected: all 256 indices are addressable, read data and ``debug[K]`` equal
    the latest value written to that index, with no aliasing or out-of-range
    behaviour.

    Oracle: independent 256x64 software array updated only from the recorded
    write history; index ``K`` is the architectural index, never remapped.

    Completion: each of the 256 addresses written at least once and read back or
    debug-compared, explicitly including addresses 0 and 255.
    """

    env = fp_reg_file__env
    values = {}
    sweep = list(range(256))
    for start in range(0, 256, 7):
        batch = sweep[start:start + 7]
        for port, addr in enumerate(batch):
            if addr == 0:
                data = 0
            elif addr == 255:
                data = MASK
            else:
                data = (PAT_A ^ (addr * PHI)) & MASK
            values[addr] = data
            env.emit_write(port=port, addr=addr, data=data)
        read_vector = tuple(batch[index % len(batch)] for index in range(14))
        observation = await env.accept(read_addrs=read_vector)
        for addr in batch:
            assert observation.debug[addr] == values[addr], "debug[%d]" % addr

    rewrite_cycles = 0
    for addr in (0, 1, 128, 254, 255):
        data = (PAT_B ^ (addr * PHI)) & MASK
        values[addr] = data
        observation = await env.write((addr + 3) % 7, addr, data)
        rewrite_cycles += 1
        assert observation.debug[addr] == data, "rewrite debug[%d]" % addr

    read_cycles = 0
    for start in range(0, 256, 14):
        chunk = sweep[start:start + 14]
        vector = chunk + [chunk[-1]] * (14 - len(chunk))
        observation = await env.accept(read_addrs=vector)
        read_cycles += 1
        for port, addr in enumerate(chunk):
            assert observation.response(port).addr == addr
            assert observation.response(port).data == values[addr], "read[%d]" % addr

    (final,) = await env.settle(1, read_addrs=0)
    for addr in range(256):
        assert final.debug[addr] == values[addr], "final debug[%d]" % addr

    expected_cycles = (256 + 6) // 7 + rewrite_cycles + read_cycles + 1
    await _finish_bounded(env, expected_cycles)


@pytest.mark.scenario("S-INPUT-STABLE")
async def test_template_input_stability_and_legal_domains(fp_reg_file__env):
    """FR-INPUT-01 / C-INPUT-01: legal, stable producer inputs on every sampled edge.

    Stimulus: initialize an address, then on one edge present a ``wen=0`` write
    on port 0 to that same address with a contradictory data word, an active
    write on port 1 to a different address, and a read address in range.

    Expected: the sampled read addresses and write requests equal the recorded
    history, all addresses are in ``0..255``; the ``wen=0`` port writes nothing
    while the active port commits.

    Oracle: ``FpRegFile_RTL/FpRegFile.md#事务模型`` legal domain plus the
    environment input history and the independent oracle.

    Completion: the edge records a stable, in-range input history with no
    violation; this is an environment precondition check, not a DUT PASS/FAIL.
    """

    env = fp_reg_file__env
    addr_a, addr_b, ctrl = 5, 6, 7
    await env.write(0, addr_a, PAT_A)

    env.emit_write(port=0, addr=addr_a, data=MASK, wen=False)
    env.emit_write(port=1, addr=addr_b, data=PAT_B, wen=True)
    observation = await env.accept(read_addrs=ctrl)

    assert observation.read_addrs == (ctrl,) * 14
    assert all(0 <= addr < 256 for addr in observation.read_addrs)
    assert observation.active_writes == (WriteRequest(1, addr_b, PAT_B, True),)
    assert all(response.addr == ctrl for response in observation.responses)
    for item in observation.writes:
        assert 0 <= item.port < 7
        assert 0 <= item.addr < 256
        assert 0 <= item.data <= MASK
    assert observation.debug[addr_a] == PAT_A
    assert observation.debug[addr_b] == PAT_B

    await _finish_bounded(env, 2)


@pytest.mark.scenario("S-READ-FOLLOW")
async def test_template_read_follows_same_address_write(fp_reg_file__env):
    """FR-READ-03 / C-READ-03: read data follows the current store combinatorially.

    Stimulus: hold a read address ``A`` for several edges; between those edges
    write a new value to a different address ``B`` as a control, then write a new
    value to ``A``.

    Expected: while ``A`` is unwritten the read data holds; the write to ``B``
    does not change the read of ``A``; after the edge that writes ``A`` the read
    data follows the new value with pre-edge old and post-edge new snapshots.

    Oracle: independent 256x64 array plus write history rebuilt before each
    sample.

    Completion: one address-hold plus same-address write observes old-to-new;
    the off-address control leaves the read unchanged.
    """

    env = fp_reg_file__env
    addr_a, addr_b = 40, 41
    old, new = PAT_A, PAT_B
    await env.write(0, addr_a, old)
    await env.write(1, addr_b, ALT_A)

    held = await env.read(addr_a)
    assert all(response.addr == addr_a for response in held.responses)
    assert all(response.data == old for response in held.responses)

    (idle,) = await env.settle(1, read_addrs=addr_a)
    assert all(response.data == old for response in idle.responses)

    env.emit_write(port=2, addr=addr_b, data=ALT_B)
    observation = await env.accept(read_addrs=addr_a)
    assert all(response.addr == addr_a for response in observation.responses)
    assert all(response.data == old for response in observation.responses)
    assert observation.debug[addr_a] == old
    assert observation.debug[addr_b] == ALT_B

    env.emit_write(port=3, addr=addr_a, data=new)
    observation = await env.accept(read_addrs=addr_a)
    for port in range(14):
        assert observation.pre_response(port).addr == addr_a
        assert observation.pre_response(port).data == old
        assert observation.response(port).addr == addr_a
        assert observation.response(port).data == new
    assert observation.debug[addr_a] == new

    (after,) = await env.settle(1, read_addrs=addr_a)
    assert all(response.data == new for response in after.responses)

    await _finish_bounded(env, 7)


@pytest.mark.scenario("S-MERGE-ZERO")
async def test_template_merge_zero_identity_and_clear(fp_reg_file__env):
    """FR-MERGE-01 / C-MERGE-01: zero is the OR identity; one port can clear.

    Stimulus: write a non-zero pattern to ``A``; then a single-port all-zero
    write to ``A``; then a multi-port same-address write where one port drives
    all zero while other ports drive ones.

    Expected: the single-port all-zero write clears ``A`` to zero; in the
    multi-port case the zero port does not clear the ones driven by the other
    ports, and the result is the bitwise OR of all hitting port data.

    Oracle: independent bitwise-OR model plus the recorded previous state of
    ``A``.

    Completion: both the single-port clear and the multi-port
    zero-does-not-clear results are observed and compared over the full 64 bits.
    """

    env = fp_reg_file__env
    addr = 0x5A
    await env.write(0, addr, MASK)

    cleared = await env.write(0, addr, 0)
    assert all(response.data == 0 for response in cleared.responses)
    assert cleared.debug[addr] == 0

    await env.write(1, addr, PAT_C)

    env.emit_write(port=0, addr=addr, data=0)
    env.emit_write(port=1, addr=addr, data=PAT_A)
    env.emit_write(port=2, addr=addr, data=ALT_B)
    expected = PAT_A | ALT_B
    observation = await env.accept(read_addrs=addr)
    assert all(
        response.addr == addr and response.data == expected
        for response in observation.responses
    )
    assert observation.debug[addr] == expected

    await _finish_bounded(env, 4)


@pytest.mark.scenario("S-RW-OFFADDR")
async def test_template_off_address_read_write_no_crosstalk(fp_reg_file__env):
    """FR-RW-01 / C-RW-01: same-edge read/write to different addresses do not couple.

    Stimulus: on one edge write address ``A`` while the read ports latch a
    different address ``B``; then swap to write ``B`` while reading ``A``.

    Expected: with distinct addresses the read data equals the current value of
    ``B`` and is unaffected by the write to ``A``; the swapped case is symmetric.

    Oracle: independent 256x64 array plus write history.

    Completion: one off-address pair in both directions, each compared with the
    full 64-bit value.
    """

    env = fp_reg_file__env
    addr_a, addr_b = 0x11, 0x22
    await env.write(0, addr_a, PAT_A)
    await env.write(1, addr_b, PAT_B)

    new_a = PAT_C
    env.emit_write(port=2, addr=addr_a, data=new_a)
    observation = await env.accept(read_addrs=addr_b)
    assert all(response.addr == addr_b for response in observation.responses)
    assert all(response.data == PAT_B for response in observation.responses)
    assert observation.debug[addr_a] == new_a
    assert observation.debug[addr_b] == PAT_B

    new_b = PAT_D
    env.emit_write(port=4, addr=addr_b, data=new_b)
    observation = await env.accept(read_addrs=addr_a)
    assert all(response.addr == addr_a for response in observation.responses)
    assert all(response.data == new_a for response in observation.responses)
    assert observation.debug[addr_b] == new_b
    assert observation.debug[addr_a] == new_a

    await _finish_bounded(env, 4)


@pytest.mark.scenario("S-INIT-NORESET")
async def test_template_no_reset_unknown_until_first_write(fp_reg_file__env):
    """FR-INIT-01 / C-INIT-01: no reset pin, unknown before first write, known after.

    Stimulus: start with no reset applied (the top level has no reset pin);
    first observe a read of an unwritten address, then run a known write to it.

    Expected: the store and read data are indeterminate before the first write
    and excluded from value comparison; after the first write the target read and
    debug mirror are determinate and equal the written value.

    Oracle: ``FpRegFile_RTL/FpRegFile.md#p-init`` (no reset, empty ``initial``)
    plus the known write history.

    Completion: confirm the absence of a reset pin, that pre-first-write unknown
    values are skipped rather than judged wrong, and that the post-write target
    read/debug match the model.
    """

    env = fp_reg_file__env
    addr = 0x63
    for name in dir(getattr(env, "dut")):
        if name != "clock" and not name.startswith("io_"):
            continue
        signal = getattr(getattr(env, "dut"), name)
        if not (callable(getattr(signal, "W", None)) and callable(getattr(signal, "IsInIO", None))):
            continue
        lowered = name.lower()
        assert "reset" not in lowered and "rst" not in lowered

    first = await env.accept(read_addrs=addr)
    assert all(response.addr == addr for response in first.responses)
    assert first.skipped_uninitialized > 0

    observation = await env.write(0, addr, PAT_B)
    assert observation.debug[addr] == PAT_B
    assert all(
        response.addr == addr and response.data == PAT_B
        for response in observation.responses
    )

    held = await env.read(addr)
    assert all(response.data == PAT_B for response in held.responses)
    assert held.debug[addr] == PAT_B

    await _finish_bounded(env, 3)


@pytest.mark.selftest
def test_active_scenarios_have_traceable_entry():
    """Mechanical consistency check: every active scenario has a test marker.

    This only proves association between the accepted verification spec and the
    collected test entries; it does not prove an oracle, an actual comparison or
    behavioural completeness.
    """

    spec_text = _VERIFICATION_SPEC.read_text(encoding="utf-8")
    active = set()
    for match in _SCENARIO_BLOCK.finditer(spec_text):
        scenario, block = match.group(1), match.group(2)
        if re.search(r"^    status: active$", block, re.MULTILINE):
            active.add(scenario)

    marked = set()
    for path in sorted(_TESTS_DIR.glob("test_*.py")):
        marked.update(_SCENARIO_MARKER.findall(path.read_text(encoding="utf-8")))

    assert active, "verification spec lists no active scenario"
    missing = sorted(active - marked)
    assert not missing, "active scenarios without a test marker: %s" % missing
