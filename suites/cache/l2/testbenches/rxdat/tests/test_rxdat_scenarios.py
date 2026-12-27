"""Real RXDAT scenarios through the transaction API.

The CHI E.b input rules and the captured leaf format have separate oracles.
Structural probes leave endpoint history, feature enables, source-to-pin
binding, consumer policy and parent-side effects open.
"""

import os

from collections import Counter
from dataclasses import replace
from itertools import product
from random import Random

import pytest

from suites.cache.l2.testbenches.rxdat.coverage import (
    GAP10_DATACHECK, GAP10_HISTORY, GAP10_POISON_CLEAR, GAP10_SOURCE,
    CoverageSelection, ProtocolApplicability,
)
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, LineHalf, RefillWrite, Response, ResponseError, WindowKey

# Use the fixed API metadata with distinguishable byte patterns and a full ID.
BASE = DatBeat(
    valid=1, txn_id=0xF5A, home_nid=0x5A3, opcode=0x4, resp_err=ResponseError.OK,
    resp=0x5, db_id=0xA6C, data_id=LineHalf.LOW, trace_tag=1,
    data=0, data_check=0xFFFFFFFF, poison=0,
)
HALVES = [
    pytest.param(LineHalf.LOW, id="datid-00"),
    pytest.param(LineHalf.HIGH, id="datid-10"),
]
POSITION = {LineHalf.LOW: (0, 0b01), LineHalf.HIGH: (1, 0b10)}


def _beat(data_id, raw, **fields):
    """Pack the local probe from recorded source bytes and the CHI parity rule."""
    assert len(raw) == 32
    # CHI E.b, inputs/docs/rxdat-chi-eb.md:12. Pick the bit by counting
    # the ones in the source byte together with that candidate bit.
    check = sum(
        (1 << i) for i, byte in enumerate(raw) if (byte | 0x100).bit_count() % 2
    )
    return replace(
        BASE, data_id=data_id, data=int.from_bytes(raw, "little"), data_check=check, **fields,
    )


def _source_bytes(half):
    if half == LineHalf.LOW:
        return bytes(0x20 + i for i in range(32))
    return bytes(0xC0 + (7 * i + 3) % 32 for i in range(32))


def _bad_bytes(raw, check):
    """Classify byte/check codewords without the environment's leaf model."""
    return tuple(
        i for i, byte in enumerate(raw)
        if (byte.bit_count() + ((check >> i) & 1)) % 2 != 1
    )


class _History:
    """Bind stable observations to pre-drive identities and explicit lane obligations."""

    def __init__(self, rxdat_env):
        self.env = rxdat_env
        self.windows = 0
        self.expected = Counter()
        self.observed = Counter()
        self.compared = Counter()

    async def present(self, beat, source, step, coverage, *, corrupt=0, structural=True):
        self.windows += 1  # Initial idle is ordinal 0, supplied by the fixture.
        key = WindowKey(self.windows, source, beat.txn_id)

        # Captured local format, inputs/rtl/RXDAT.sv:31-34 and :71-80.
        # The tests supply the corruption expectation from the scenario.
        position = POSITION.get(beat.data_id)
        index = int(beat.txn_id).to_bytes(2, "little")[0]
        response = None
        refill = None
        if beat.valid:
            if position is not None:
                response = Response(
                    1, index, position[0], corrupt, beat.opcode, beat.home_nid,
                    beat.db_id, beat.resp, beat.resp_err, beat.trace_tag,
                )
            mask = 0 if position is None else position[1]
            refill = RefillWrite(1, index, beat.data, beat.data, mask)

        window = await self.env.exchange(
            beat, source_id=source, coverage=coverage, structural=structural,
        )
        identity = f"{key!r} {step}"
        assert window.key == key, identity
        assert window.input == beat, identity

        for lane, want, got in (
            ("response", response, window.response), ("refill", refill, window.refill),
        ):
            self.expected[lane] += want is not None
            self.observed[lane] += got.valid
            assert got.valid == int(want is not None), f"{identity} {lane}.valid"
            if want is not None:
                assert got == want, f"{identity} {lane} payload"
                self.compared[lane] += 1

        evidence = self.env.last_coverage
        assert evidence.comparison_performed and evidence.comparison_passed, identity
        if self.windows <= 2 or not beat.valid:
            print(f"RXDAT first stable {identity} input={window.input!r} "
                  f"response={window.response if window.response.valid else 'valid=0'} "
                  f"refill={window.refill if window.refill.valid else 'valid=0'} "
                  f"coverage={evidence.sampled_point}/{evidence.submitted_value}")
        return window

    async def finish(self, source, response, refill, *, terminal=None):
        before = self.observed.copy()
        terminal = DatBeat.idle() if terminal is None else terminal
        assert terminal.valid == 0
        await self.present(terminal, source, "withdrawal", VALID)
        assert self.observed == before
        totals = Counter(response=response, refill=refill)
        assert self.expected == self.observed == self.compared == totals
        self.env.finish()
        print(f"RXDAT finish: {self.windows + 1} stable windows including initial idle, "
              f"response={response} refill={refill} expected/observed/compared, "
              "missing=0 extra=0 duplicate=0")


VALID = CoverageSelection("S-VALID-SNAPSHOT", "CP-VALID-SNAPSHOT")
CHECK_PINS = CoverageSelection("S-CHECK-PINS", "CP-CHECK-PINS")
RESPERR_DIAG = CoverageSelection("S-RESPERR-DIAG", "CP-CHI-RESPERR")


@pytest.mark.scenario("S-LINE-POS")
@pytest.mark.parametrize(
    "order",
    [
        pytest.param((LineHalf.LOW, LineHalf.HIGH), id="low-first"),
        pytest.param((LineHalf.HIGH, LineHalf.LOW), id="high-first"),
    ],
)
async def test_line_position_by_data_id(rxdat_env, order):
    """Reconstruct the source line by DataID and the actual candidate selects."""
    # CHI E.b, inputs/docs/rxdat-chi-eb.md:10-11. Order permission is OPEN-001.
    source_line = _source_bytes(LineHalf.LOW) + _source_bytes(LineHalf.HIGH)
    offsets = {0b00: 0, 0b10: 32}
    coverage = CoverageSelection("S-LINE-POS", "CP-CHI-LINE")
    history = _History(rxdat_env)
    recovered = {}
    for half in order:
        offset = offsets[half]
        sent = _beat(half, source_line[offset:offset + 32])
        observed = await history.present(sent, "source-line", f"byte {offset}", coverage)
        assert rxdat_env.last_coverage.sampled_point is None
        key = (observed.key.source_id, observed.key.txn_id, offset)
        assert key not in recovered
        actual = (observed.refill.low_data, observed.refill.high_data)
        selected = observed.refill.beat_mask.bit_length() - 1
        recovered[key] = actual[selected].to_bytes(32, "little")

    assert recovered[("source-line", 0xF5A, 0)] + recovered[("source-line", 0xF5A, 32)] == source_line
    await history.finish("source-line", 2, 2)


@pytest.mark.scenario("S-PORT-SHAPE")
async def test_native_port_shape_against_captured_interface(rxdat_env):
    """Use the Bundle audit and verify wide boundary values through real transactions."""
    audit = rxdat_env.port_audit
    assert Counter(port.channel for port in audit) == {"ingress": 12, "response": 10, "refill": 4}
    assert len({port.name for port in audit}) == 26
    for port in audit:
        print(f"RXDAT native shape {port.channel} {port.direction} {port.name} "
              f"width={port.width} native_width={port.native_width}")

    coverage = CoverageSelection("S-PORT-SHAPE", "CP-PORT-SHAPE")
    history = _History(rxdat_env)
    for half, data_bit in product(POSITION, (0, 255)):
        raw = (1 << data_bit).to_bytes(32, "little")
        sent = _beat(half, raw, txn_id=0xFFF, home_nid=0x7FF, db_id=0xFFF, opcode=0xF, resp=7)
        source = f"port-{half:02b}"
        await history.present(sent, source, f"data bit {data_bit}", coverage)
        check_bit = data_bit // 8
        poison_bit = data_bit // 64
        sent = replace(sent, data_check=sent.data_check ^ (1 << check_bit), poison=1 << poison_bit)
        await history.present(sent, source, f"check {check_bit} / poison {poison_bit}", coverage, corrupt=1)
        assert rxdat_env.last_coverage.sampled_point == "CP-PORT-SHAPE"
    await history.finish("port-audit", 8, 8)


@pytest.mark.scenario("S-TXN-SLICE")
@pytest.mark.parametrize("half", HALVES)
async def test_full_txn_id_to_both_leaf_indexes(rxdat_env, half):
    """Sweep high and low fields independently at each leaf position."""
    coverage = CoverageSelection("S-TXN-SLICE", "CP-TXN-SLICE")
    history = _History(rxdat_env)
    base = _beat(half, _source_bytes(half))
    for high in range(16):
        txn = (high << 8) | 0x5A
        observed = await history.present(replace(base, txn_id=txn), "high-nibble", f"txn={txn:#05x}", coverage)
        assert observed.response.mshr_id == observed.refill.mshr_id == 0x5A
    for low in range(256):
        txn = 0xF00 | low
        observed = await history.present(replace(base, txn_id=txn), "low-byte", f"txn={txn:#05x}", coverage)
        assert observed.response.mshr_id == observed.refill.mshr_id == low
    await history.finish("txn-index", 272, 272)


@pytest.mark.scenario("S-CHI-DATACHECK", "S-CHECK-PINS")
@pytest.mark.parametrize("half", HALVES)
async def test_chi_odd_parity_on_presented_bytes(rxdat_env, half):
    """Use the CHI codeword oracle on source bytes with leaf pin diagnostics."""
    # Current inputs establish the odd-parity rule. Endpoint enable and bit
    # binding are OPEN-001, so use the structural checkpoint for the DUT.
    history = _History(rxdat_env)
    for inverse in (0, 1):
        raw = bytes(0x03 if (i % 2) ^ inverse else 0x01 for i in range(32))
        clean = _beat(half, raw)
        assert clean.data_check == (0x55555555 if inverse else 0xAAAAAAAA)
        for i in range(32):
            bit = 1 << i
            changed = raw[:i] + bytes([raw[i] ^ 1]) + raw[i + 1:]
            data_flip = replace(clean, data=int.from_bytes(changed, "little"))
            for name, beat, bad in (
                ("clean", clean, ()),
                ("check flip", replace(clean, data_check=clean.data_check ^ bit), (i,)),
                ("data flip", data_flip, (i,)),
                ("double flip", replace(data_flip, data_check=clean.data_check ^ bit), ()),
                ("restore", clean, ()),
            ):
                source = f"parity-{half:02b}-{inverse}-{i}"
                observation = await history.present(
                    beat, source, name, CHECK_PINS, corrupt=int(bool(bad)),
                )
                actual = observation.input
                assert _bad_bytes(actual.data.to_bytes(32, "little"), actual.data_check) == bad
    await history.finish("parity-probes", 320, 320)


@pytest.mark.scenario("S-CHI-POISON", "S-CHECK-PINS")
@pytest.mark.parametrize("half", HALVES)
async def test_chi_poison_by_source_region(rxdat_env, half):
    """Compare marked source regions with the sampled local one-hot masks."""
    # CHI E.b defines the eight-byte unit. The local packing below is a probe.
    # RXDAT's summary cannot establish a permuted endpoint-to-pin mapping.
    history = _History(rxdat_env)
    raw = _source_bytes(half)
    clean = _beat(half, raw)
    await history.present(clean, "poison-clean", "all regions clean", CHECK_PINS)
    for start, pin in ((0, 0x1), (8, 0x2), (16, 0x4), (24, 0x8)):
        source = f"poison-bytes-{start}-{start + 7}"
        observation = await history.present(
            replace(clean, poison=pin), source, "single source mark", CHECK_PINS, corrupt=1,
        )
        actual = observation.input
        assert actual.poison == pin
        sampled = actual.data.to_bytes(32, "little")
        assert sampled[start:start + 8] == raw[start:start + 8]
        for neighbor in (start - 1, start + 8):
            if 0 <= neighbor < len(raw):
                assert sampled[neighbor] == raw[neighbor]
        print(f"RXDAT local poison {source} packed={actual.poison:#x} "
              f"bytes={sampled[start:start + 8].hex()}")
        await history.present(clean, source, "clear mark", CHECK_PINS)
    await history.finish("poison-probes", 9, 9)


@pytest.mark.scenario("S-CHECK-PINS")
@pytest.mark.parametrize("half", HALVES)
async def test_check_pin_byte_signatures_and_isolated_poison(rxdat_env, half):
    """Separate clean byte signatures, isolated check positions and Poison pins."""
    history = _History(rxdat_env)
    for bit, inverse in product(range(5), (0, 1)):
        raw = bytes(0x01 if ((i >> bit) & 1) ^ inverse else 0x03 for i in range(32))
        await history.present(_beat(half, raw), f"signature-{bit}", f"inverse={inverse}", CHECK_PINS)

    clean = _beat(half, _source_bytes(half))
    await history.present(clean, "check-pins", "isolated probe control", CHECK_PINS)
    for bit in range(32):
        wrong = replace(clean, data_check=clean.data_check ^ (1 << bit))
        await history.present(wrong, "check-pins", f"check {bit}", CHECK_PINS, corrupt=1)
        assert rxdat_env.last_coverage.submitted_value == 1
        await history.present(clean, "check-pins", f"restore check {bit}", CHECK_PINS)
    for bit in range(4):
        wrong = replace(clean, poison=1 << bit)
        await history.present(wrong, "check-pins", f"poison {bit}", CHECK_PINS, corrupt=1)
        await history.present(clean, "check-pins", f"clear poison {bit}", CHECK_PINS)
    await history.finish("check-pins", 83, 83)


@pytest.mark.scenario("S-RESPERR-OK", "S-RESPERR-DIAG")
async def test_normal_ok_response_with_applicability(rxdat_env):
    """Compare raw 00 in the normal API subset, with endpoint applicability open."""
    # CHI E.b assigns 00 to OK. The accepted inputs do not authorize the
    # specific source Opcode/history or establish feature applicability.
    history = _History(rxdat_env)
    for half in POSITION:
        beat = _beat(half, _source_bytes(half))
        observed = await history.present(
            beat, "ok-leaf-control", f"position {half:02b}", RESPERR_DIAG, structural=False,
        )
        assert observed.input.resp_err == observed.response.resp_err == 0
        assert rxdat_env.last_coverage.sampled_point == "RESPERR-DIAG"
    await history.finish("ok-leaf-control", 2, 2)


@pytest.mark.scenario("S-RESPERR-DIAG")
@pytest.mark.parametrize("half", HALVES)
async def test_resperr_four_leaf_codes_and_recovery(rxdat_env, half):
    """Check all raw codes and structural corrupt while the refill stays current."""
    history = _History(rxdat_env)
    clean = _beat(half, _source_bytes(half))
    for code, corrupt in ((0, 0), (1, 0), (2, 1), (3, 1), (0, 0)):
        await history.present(
            replace(clean, resp_err=code), "resperr-diag", f"code {code:02b}", RESPERR_DIAG,
            corrupt=corrupt,
        )
        assert rxdat_env.last_coverage.submitted_value == code
    await history.finish("resperr-diag", 5, 5)


@pytest.mark.scenario("S-CORRUPT")
@pytest.mark.parametrize("half", HALVES)
@pytest.mark.parametrize("error", [pytest.param(2, id="derr"), pytest.param(3, id="nderr")])
async def test_corrupt_three_sources_and_clearing(rxdat_env, half, error):
    """Exercise the full local OR table and bracket the isolated pin probes."""
    coverage = CoverageSelection("S-CORRUPT", "CP-CORRUPT")
    history = _History(rxdat_env)
    clean = _beat(half, _source_bytes(half))
    rows = (0b000, 0b010, 0b000, 0b001, 0b000, 0b100, 0b011, 0b101, 0b110, 0b111, 0b000)
    for row in rows:
        sent = replace(
            clean,
            resp_err=error if row & 4 else 0,
            data_check=clean.data_check ^ int(bool(row & 2)),
            poison=row & 1,
        )
        await history.present(sent, "corrupt-table", f"row {row:03b}", coverage, corrupt=int(row != 0))
    await history.finish("corrupt-table", 11, 11)


@pytest.mark.api
@pytest.mark.scenario("S-COMB", "S-BEAT", "S-VALID-SNAPSHOT")
async def test_valid_matrix_and_changed_idle(rxdat_env):
    """Cover all eight valid × DataID inputs and current payload across gaps."""
    history = _History(rxdat_env)
    comb = CoverageSelection("S-COMB", "CP-COMB")
    for data_id in (2, 0, 1, 3):
        sent = _beat(data_id, bytes([0x91 + data_id]) * 32, txn_id=0x500 + data_id)
        before = replace(sent, valid=0, home_nid=0x107, data=3, data_check=0, db_id=1)
        after = replace(sent, valid=0, home_nid=0x76F, data=1 << 255, data_check=1, db_id=2)
        source = f"matrix-{data_id:02b}"
        await history.present(before, source, "changed idle before", VALID)
        await history.present(sent, source, "active", VALID)
        await history.present(after, source, "changed idle after", comb)
    await history.finish("matrix", 2, 4)


@pytest.mark.api
@pytest.mark.scenario("S-COMB", "S-BEAT", "S-DATID-DIAG", "S-VALID-SNAPSHOT", "S-REFILL")
async def test_mixed_contiguous_leaf_windows(rxdat_env):
    """Associate a mixed 00→10→01→11→idle sequence without a forced gap."""
    history = _History(rxdat_env)
    comb = CoverageSelection("S-COMB", "CP-COMB")
    diag = CoverageSelection("S-DATID-DIAG", "CP-DATID-DIAG")
    for data_id in (0, 2, 1, 3):
        beat = _beat(data_id, bytes(range(0x20 * data_id, 0x20 * (data_id + 1))), txn_id=0xF50 + data_id)
        await history.present(beat, f"mixed-{data_id:02b}", "consecutive", comb if data_id in POSITION else diag)
    await history.finish("mixed-11", 2, 4, terminal=replace(beat, valid=0))


@pytest.mark.api
@pytest.mark.scenario("S-META")
@pytest.mark.parametrize("half", HALVES)
async def test_metadata_one_field_at_a_time(rxdat_env, half):
    """Check each response field using isolated changes at both positions."""
    coverage = CoverageSelection("S-META", "CP-META")
    history = _History(rxdat_env)
    base = _beat(half, _source_bytes(half))
    await history.present(base, "metadata", "baseline", coverage)
    for name, values in (
        ("opcode", (0, 7, 8, 15)),
        ("home_nid", (0, 0x400, 0x7FF)),
        ("db_id", (0, 0x800, 0xFFF)),
        ("resp", (0, 4, 7)),
        ("trace_tag", (0, 1)),
        ("resp_err", (0, 1, 2, 3)),
    ):
        for value in values:
            corrupt = int(name == "resp_err" and value in (2, 3))
            await history.present(
                replace(base, **{name: value}), "metadata", f"{name}={value:#x}", coverage,
                corrupt=corrupt,
            )
    await history.finish("metadata", 20, 20)


@pytest.mark.api
@pytest.mark.scenario("S-REFILL")
async def test_refill_data_boundaries(rxdat_env):
    """Compare both 256-bit slices, including the endpoints of the 512-bit port."""
    coverage = CoverageSelection("S-REFILL", "CP-REFILL")
    history = _History(rxdat_env)
    for half, data in product(POSITION, (0, (1 << 256) - 1, 1, 1 << 255)):
        sent = _beat(half, data.to_bytes(32, "little"))
        await history.present(sent, "refill-edges", f"position {half:02b} data={data:#x}", coverage)
    await history.finish("refill-edges", 8, 8)


@pytest.mark.scenario("S-LINE-POS")
@pytest.mark.random
async def test_seeded_line_payload_and_two_positions(rxdat_env, request, record_property):
    """Exercise clean low/high leaf pairs with a reproducible, pre-drive byte oracle."""
    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    record_property("rxdat_stimulus_seed", seed)
    generator = Random(seed)
    history = _History(rxdat_env)
    coverage = CoverageSelection("S-LINE-POS", "CP-CHI-LINE")

    for case in range(8):
        source = f"seed-{seed}-line-{case}"
        line = generator.randbytes(64)
        recovered = bytearray(64)
        # CHI E.b Tables 2-15 and 13-40 locate the halves by DataID.
        for offset, data_id, mask in ((0, 0b00, 0b01), (32, 0b10, 0b10)):
            raw = line[offset:offset + 32]
            sent = _beat(data_id, raw)
            assert sent.data.to_bytes(32, "little") == raw
            assert not _bad_bytes(raw, sent.data_check)
            actual = await history.present(
                sent, source, f"byte {offset}", coverage, structural=False,
            )
            assert actual.input.data_id == data_id
            assert actual.input.data.to_bytes(32, "little") == raw
            assert actual.response.last == (offset == 32)
            assert actual.refill.beat_mask == mask
            assert rxdat_env.last_coverage.sampled_point is None
            selected = actual.refill.beat_mask.bit_length() - 1
            payload = (actual.refill.low_data, actual.refill.high_data)[selected]
            recovered[32 * selected:32 * (selected + 1)] = payload.to_bytes(32, "little")
        assert recovered == line, source
    await history.finish("withdrawal", 16, 16)


@pytest.mark.scenario("S-LINE-POS")
async def test_ordinary_read_projection(rxdat_env):
    """Reconstruct the source line by DataID and the actual candidate selects."""
    # CHI E.b, inputs/docs/rxdat-chi-eb.md:10-11. Order permission is OPEN-001.
    # Generated from operator_inputs/llc-ordinary-dat-20261211/run.log:1,20-23.
    # Keep the raw target mismatch outside the leaf protocol counters.
    original = 0x803a04000080000000c9800000000000000e
    routed = 0x803a04000080000000c9800000000000002e
    words = (
        0x127dffd40040c0810181c20246c7484a0a8c3fc004554cc0014282ac73bff8062eb70040bfffffffc000000000108008000010800,
        0x3ad861fbf7f9fe00c0c30f5b9fe2bf029ffc448d195fa79c1527dff6eb7a2d1090024023fffffffc000100000108008000010800,
    )
    source_line = (
        bytes.fromhex("01030204060708091b1d21282a30ff0011553300050a0ab1ceffe018badc0102")[::-1]
        + bytes.fromhex("fdfe7f803030c3d6e7f8afc0a7ff11234657e9e70549f7fdbade8b4424009008")[::-1]
    )
    assert original ^ routed == 0x20
    requester = (original >> 15) & 0x7FF
    txn = (original >> 26) & 0xFFF
    assert (requester, txn, routed >> 136 & 0x7FF) == (0, 0, 0x080)
    offsets = {0b00: 0, 0b10: 32}
    coverage = CoverageSelection("S-LINE-POS", "CP-CHI-LINE")
    history = _History(rxdat_env)
    recovered = {}
    for j, half in enumerate((LineHalf.LOW, LineHalf.HIGH)):
        word = words[j]
        # Archived violation of IHI 0050E.b 2.6.1 Fig 2-26, step 3.
        target = (word >> 4) & 0x7FF
        assert target == 0x080 and target != requester
        assert (word >> 26) & 0xFFF == txn
        print(f"RN DAT {j} expected TgtID={requester:#05x} observed={target:#05x}")
        offset = offsets[half]
        sent = DatBeat(
            valid=1,
            txn_id=(word >> 26) & 0xFFF,
            home_nid=(word >> 38) & 0x7FF,
            opcode=(word >> 49) & 0xF,
            resp_err=(word >> 53) & 0x3,
            resp=(word >> 55) & 0x7,
            db_id=(word >> 65) & 0xFFF,
            data_id=(word >> 79) & 0x3,
            trace_tag=(word >> 93) & 0x1,
            data=(word >> 130) & ((1 << 256) - 1),
            data_check=(word >> 386) & 0xFFFFFFFF,
            poison=(word >> 418) & 0xF,
        )
        assert sent == _beat(
            half, source_line[offset:offset + 32], txn_id=txn,
            home_nid=2, db_id=0, resp=2, trace_tag=0,
        )
        observed = await history.present(sent, "ordinary-read", f"byte {offset}", coverage)
        assert rxdat_env.last_coverage.sampled_point is None
        key = (observed.key.source_id, observed.key.txn_id, offset)
        assert key not in recovered
        actual = (observed.refill.low_data, observed.refill.high_data)
        selected = observed.refill.beat_mask.bit_length() - 1
        recovered[key] = actual[selected].to_bytes(32, "little")

    assert recovered[("ordinary-read", txn, 0)] + recovered[("ordinary-read", txn, 32)] == source_line
    await history.finish("ordinary-read", 2, 2)


@pytest.mark.scenario("S-LINE-POS", "S-RESPERR-OK")
async def test_writeback_overlap_read_projection(rxdat_env):
    selection = CoverageSelection(
        "S-LINE-POS", "CP-CHI-LINE", ProtocolApplicability(endpoint_history=GAP10_HISTORY),
    )
    await _check_gap10_read(rxdat_env, selection, (0, 2))


@pytest.mark.scenario("S-RESPERR-OK")
async def test_writeback_overlap_ok_response(rxdat_env):
    selection = CoverageSelection(
        "S-RESPERR-OK", "CP-CHI-RESPERR", ProtocolApplicability(endpoint_history=GAP10_HISTORY),
    )
    await _check_gap10_read(rxdat_env, selection, (0, 0))


@pytest.mark.scenario("S-CHI-DATACHECK")
async def test_writeback_overlap_clean_datacheck(rxdat_env):
    selection = CoverageSelection(
        "S-CHI-DATACHECK", "CP-CHI-DATACHECK",
        ProtocolApplicability(endpoint_history=GAP10_HISTORY, data_check_binding=GAP10_DATACHECK),
    )
    await _check_gap10_read(rxdat_env, selection, (0, 0))


@pytest.mark.scenario("S-CHI-POISON")
async def test_writeback_overlap_poison_clear(rxdat_env):
    selection = CoverageSelection(
        "S-CHI-POISON", "CP-CHI-POISON",
        ProtocolApplicability(
            endpoint_history=GAP10_HISTORY,
            data_check_binding=GAP10_DATACHECK,
            poison_binding=GAP10_POISON_CLEAR,
        ),
    )
    await _check_gap10_read(rxdat_env, selection, (0, 0))


@pytest.mark.scenario("S-CHI-DATACHECK")
async def test_writeback_overlap_datacheck_link_fault(rxdat_env):
    selection = CoverageSelection(
        "S-CHI-DATACHECK", "CP-CHI-DATACHECK",
        ProtocolApplicability(
            endpoint_history=GAP10_HISTORY,
            data_check_binding=GAP10_DATACHECK,
            poison_binding=GAP10_POISON_CLEAR,
            data_check_fault_bit=31,
        ),
    )
    await _check_gap10_read(rxdat_env, selection, (0, 1))


async def _check_gap10_read(rxdat_env, selection, expected_samples):
    """Compare two DAT windows using the original AXI R and CHI rules."""
    from suites.cache.l2.testbenches.rxdat.checker import check_compdata_identity
    from suites.cache.l2.testbenches.rxdat.env.replay import gap10_emission

    matched = gap10_emission()
    read_req = matched.original[0]
    txn_id = (read_req >> 26) & 0xFFF
    check_compdata_identity(read_req, matched.words)
    history = _History(rxdat_env)
    recovered = {}
    assert matched.source[0] != matched.source[1]
    positions = (LineHalf.LOW, LineHalf.HIGH)
    for half, beat, data, sample in zip(positions, matched.beats, matched.source, expected_samples, strict=True):
        expected_bytes = data.to_bytes(32, "little")
        assert beat == _beat(
            half, expected_bytes, txn_id=txn_id, home_nid=2, db_id=0, resp=2, trace_tag=0,
        )
        fault_bit = selection.applicability.data_check_fault_bit
        presented = beat
        failed_bytes = ()
        if fault_bit is not None and half == LineHalf.HIGH:
            presented = replace(beat, data_check=beat.data_check ^ (1 << fault_bit))
            failed_bytes = (fault_bit,)
        window = await history.present(
            presented, GAP10_SOURCE, half.name, selection, corrupt=int(bool(failed_bytes)), structural=False,
        )
        assert window.response.resp_err == ResponseError.OK
        assert _bad_bytes(expected_bytes, window.input.data_check) == failed_bytes
        if selection.applicability.poison_binding is not None:
            # The independent source presented an intact 64-byte line.
            # CHI E.b §9.5 defines one mark for each 64-bit chunk.
            regions = tuple(expected_bytes[i:i + 8] for i in range(0, 32, 8))
            assert len(set(regions)) == 4
            assert tuple((window.input.poison >> i) & 1 for i in range(len(regions))) == (0, 0, 0, 0)
        assert rxdat_env.last_coverage.sampled_point == selection.checkpoint_id
        assert rxdat_env.last_coverage.submitted_value == sample
        selected = window.refill.beat_mask.bit_length() - 1
        byte_offset = 32 * selected
        assert byte_offset == {LineHalf.LOW: 0, LineHalf.HIGH: 32}[half]
        key = (window.key.source_id, window.key.txn_id, byte_offset)
        assert key not in recovered
        recovered[key] = (window.refill.low_data, window.refill.high_data)[selected]

    assert tuple(recovered[(GAP10_SOURCE, txn_id, offset)] for offset in (0, 32)) == matched.source
    await history.finish(GAP10_SOURCE, 2, 2)


@pytest.mark.api
@pytest.mark.scenario("S-CORRUPT")
@pytest.mark.parametrize("error", list(ResponseError))
async def test_check_poison_and_identity_boundaries(rxdat_env, error):
    """Check coincident and isolated faults across halves with a reused low ID.

    These are structural inputs. The source permissions for poison and
    non-OK response classes are separate protocol obligations.
    """
    history = _History(rxdat_env)
    coverage = CoverageSelection("S-CORRUPT", "CP-CORRUPT")
    source = f"boundary-{int(error)}"
    steps = 0
    for half, txn_id in ((LineHalf.LOW, 0x05A), (LineHalf.HIGH, 0xF5A)):
        clean = _beat(half, _source_bytes(half), txn_id=txn_id)
        for lane in (0, 15, 16, 31):
            marker = 1 << (lane // 16)
            for bad, poison in ((False, marker), (True, marker), (True, 0), (False, 0)):
                beat = replace(clean, resp_err=error, poison=poison,
                               data_check=clean.data_check ^ (int(bad) << lane))
                expect = int(bad or bool(poison) or error in (ResponseError.DERR, ResponseError.NDERR))
                await history.present(beat, source, f"step-{steps}", coverage, corrupt=expect)
                steps += 1
        await history.present(clean, source, "clean recovery", coverage, corrupt=0)
        steps += 1
    await history.finish(source, steps, steps)
