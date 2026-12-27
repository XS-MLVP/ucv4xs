"""Model-only checks against the accepted CHI E.b excerpt and fixed leaf contract."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.rxdat import model as model
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, ResponseError


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Byte zero is the least significant byte of the abstract 256-bit sample.
# The literal codewords follow odd parity in CHI E.b §9.6 and §13.10.52.
LOW_BYTES = bytes.fromhex(
    "00 01 03 7f 80 ff c0 11  81 02 22 04 44 08 88 10 "
    "12 20 24 40 48 80 90 01  a0 02 c0 04 11 08 22 10"
)
HIGH_BYTES = bytes.fromhex(
    "80 03 01 ff 7f fe 40 10  02 03 05 08 10 30 50 80 "
    "00 03 ff c0 01 7f 80 08  01 03 80 ff 7f 00 08 11"
)
LOW_CHECK = 0x555555E5
HIGH_CHECK = 0xAA0F660A


def dat_beat(data_id, payload, data_check):
    # Fixed leaf vector. Opcode/history legality still needs endpoint evidence.
    return DatBeat(
        valid=1, txn_id=0xB83, home_nid=0x6C1, opcode=0xD, resp_err=0, resp=6,
        db_id=0xDA6, data_id=data_id, trace_tag=1,
        data=int.from_bytes(payload, "little"), data_check=data_check, poison=0,
    )


@pytest.mark.parametrize("arrival", [(0b00, 0b10), (0b10, 0b00)], ids=["low-first", "high-first"])
def test_chi_line_placement_via_leaf_candidates(rxdat_reference_model, arrival):
    # CHI E.b §2.10.4 defines the offsets. The mask, last, local index and
    # duplicated payload are fixed leaf encodings from the RXDAT design contract.
    beats = {
        0b00: dat_beat(0b00, LOW_BYTES, LOW_CHECK),
        0b10: dat_beat(0b10, HIGH_BYTES, HIGH_CHECK),
    }
    leaf_fields = {0b00: (0, 0b01), 0b10: (1, 0b10)}
    reconstructed = {}
    for data_id in arrival:
        beat = beats[data_id]
        window = rxdat_reference_model(beat)
        assert window.response is not None
        assert window.refill is not None
        assert (window.response.last, window.refill.beat_mask) == leaf_fields[data_id]
        assert window.response.mshr_id == window.refill.mshr_id == 0x83
        assert window.refill.low_data == window.refill.high_data == beat.data
        if window.refill.beat_mask == 0b01:
            reconstructed[0] = window.refill.low_data.to_bytes(32, "little")
        else:
            reconstructed[32] = window.refill.high_data.to_bytes(32, "little")

    # These are offsets in an abstract CHI line. The reconstruction is local
    # to the self-test, with actual endpoint order and consumer completion OPEN.
    assert reconstructed == {0: LOW_BYTES, 32: HIGH_BYTES}


def require_codeword(actual, expected):
    assert actual == expected, f"DataCheck {actual:#010x}, expected {expected:#010x}"


@pytest.mark.parametrize(
    ("data_id", "payload", "codeword"),
    [(0b00, LOW_BYTES, LOW_CHECK), (0b10, HIGH_BYTES, HIGH_CHECK)],
    ids=["datid-00", "datid-10"],
)
def test_chi_odd_parity_and_single_bit_controls(rxdat_reference_model, data_id, payload, codeword):
    beat = dat_beat(data_id, payload, codeword)
    require_codeword(model.odd_data_check(beat.data), codeword)
    assert rxdat_reference_model(beat).response.corrupt == 0  # Leaf structure.

    # Flip just one check bit or just one data bit, including bytes 0, 31
    # and both sides of each eight-byte boundary. A paired flip repairs parity.
    for byte_index in range(32):
        check_bit = 1 << byte_index
        changed_data = beat.data ^ (1 << (8 * byte_index))
        flipped = codeword ^ check_bit
        require_codeword(model.odd_data_check(changed_data), flipped)

        check_fault = replace(beat, data_check=flipped)
        data_fault = replace(beat, data=changed_data)
        repaired = replace(data_fault, data_check=flipped)
        assert rxdat_reference_model(check_fault).response.corrupt == 1, byte_index
        assert rxdat_reference_model(data_fault).response.corrupt == 1, byte_index
        assert rxdat_reference_model(repaired).response.corrupt == 0, byte_index
    assert rxdat_reference_model(beat).response.corrupt == 0


@pytest.mark.parametrize(
    "codeword",
    [0x55555555, 0x33333333, 0x0F0F0F0F, 0x00FF00FF, 0x0000FFFF],
    ids=["index-bit-0", "index-bit-1", "index-bit-2", "index-bit-3", "index-bit-4"],
)
def test_chi_parity_byte_position_signatures(codeword):
    # Five independent position signatures distinguish every pair of bytes.
    # 0x03 has two set bits and pairs with 1. 0x01 has one and pairs with 0.
    for expected in (codeword, codeword ^ 0xFFFFFFFF):
        payload = bytes(0x03 if expected & (1 << i) else 0x01 for i in range(32))
        require_codeword(model.odd_data_check(int.from_bytes(payload, "little")), expected)


@pytest.mark.parametrize("wrong_rule", ["even-parity", "swapped-bytes-0-and-1"])
def test_fixed_codeword_rejects_wrong_rule(wrong_rule):
    require_codeword(model.odd_data_check(int.from_bytes(LOW_BYTES, "little")), LOW_CHECK)
    if wrong_rule == "even-parity":
        actual = LOW_CHECK ^ 0xFFFFFFFF
    else:
        payload = LOW_BYTES[1::-1] + LOW_BYTES[2:]
        actual = model.odd_data_check(int.from_bytes(payload, "little"))
    with pytest.raises(AssertionError, match="DataCheck"):
        require_codeword(actual, LOW_CHECK)


def require_poison_regions(actual, expected):
    assert actual == expected, f"Poison regions {actual}, expected {expected}"


@pytest.mark.parametrize(
    ("mark", "start", "stop"),
    [(0b0001, 0, 8), (0b0010, 8, 16), (0b0100, 16, 24), (0b1000, 24, 32)],
    ids=["bytes-0-7", "bytes-8-15", "bytes-16-23", "bytes-24-31"],
)
def test_chi_poison_region_and_leaf_summary(rxdat_reference_model, mark, start, stop):
    # CHI E.b §9.5 and §13.10.53, with Poison enabled and RespErr=OK.
    # LOW_BYTES has different data in all four regions. Leaf corrupt is structural.
    clean = dat_beat(0b00, LOW_BYTES, LOW_CHECK)
    require_poison_regions(model.poisoned_regions(clean.poison), ())
    assert rxdat_reference_model(clean).response.corrupt == 0
    marked = replace(clean, poison=mark)
    require_poison_regions(model.poisoned_regions(marked.poison), (range(start, stop),))
    assert rxdat_reference_model(marked).response.corrupt == 1
    assert rxdat_reference_model(clean).response.corrupt == 0


def test_fixed_poison_region_rejects_adjacent_swap():
    expected = (range(0, 8),)
    require_poison_regions(model.poisoned_regions(0b0001), expected)
    with pytest.raises(AssertionError, match="Poison regions"):
        require_poison_regions(model.poisoned_regions(0b0010), expected)


@pytest.mark.parametrize(
    ("code", "meaning", "checks_apply"),
    [(0b00, "OK", True), (0b01, "EXOK", True),
     (0b10, "DERR", False), (0b11, "NDERR", False)],
    ids=["ok", "exok-conditional", "derr", "nderr"],
)
def test_chi_resperr_meaning_and_check_applicability(
    rxdat_reference_model, monkeypatch, code, meaning, checks_apply,
):
    # CHI E.b §9.2, §9.4 and §9.8. EXOK assumes a successful exclusive history;
    # test the model's interpretation without claiming that this vector has it.
    assert ResponseError(code).name == meaning
    beat = replace(dat_beat(0b00, LOW_BYTES, LOW_CHECK), resp_err=code)
    if code == 0b00:
        beat.require_normal_presentation()
    else:
        with pytest.raises(ValueError, match="needs endpoint history"):
            beat.require_normal_presentation()

    calls = []
    odd_data_check = model.odd_data_check
    poisoned_regions = model.poisoned_regions

    def record_data_check(data):
        calls.append("DataCheck")
        return odd_data_check(data)

    def record_poison(poison):
        calls.append("Poison")
        return poisoned_regions(poison)

    monkeypatch.setattr(model, "odd_data_check", record_data_check)
    monkeypatch.setattr(model, "poisoned_regions", record_poison)
    clean = rxdat_reference_model(beat)
    assert sorted(calls) == (["DataCheck", "Poison"] if checks_apply else [])
    assert clean.response.resp_err == code
    assert clean.response.corrupt == (0 if checks_apply else 1)

    # Check one isolated parity fault and one isolated Poison mark. The leaf's
    # corrupt prediction alone cannot show whether those fields were consulted.
    for variant in (replace(beat, data_check=LOW_CHECK ^ 1), replace(beat, poison=0b0100)):
        calls.clear()
        window = rxdat_reference_model(variant)
        assert bool(calls) == checks_apply
        assert window.response.resp_err == code
        assert window.response.corrupt == 1
