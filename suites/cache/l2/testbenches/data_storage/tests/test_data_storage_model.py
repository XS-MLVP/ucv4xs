"""Independent fixed-answer tests for the planned DataStorage history.

Sources: current design P-INGRESS/P-HOLD/P-STORAGE/P-READ/P-RESET and
P-ECC-CODE-RULE, current verification's independent criteria, and baseline
public-9b0eeb0a5 / DefaultConfig. No same-baseline behavior document was
supplied, so these are inferred diagnostic controls, not confirmed product
oracle claims. No native instance, live output or RTL-derived expected value
is used.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.data_storage.checker import DataStorageChecker
from suites.cache.l2.testbenches.data_storage.coverage import Stamp
from suites.cache.l2.testbenches.data_storage.model import (
    MAIN_READ_BASIS,
    ORACLE_SCOPE,
    ReadWindow,
    TargetEffect,
    encode_math_ecc,
    inspect_math_ecc,
)
from suites.cache.l2.testbenches.data_storage.transactions import MainRequest, MbistCommand, ReadResponse


# The written words, from most-significant slice 3 down to slice 0.
A = 0x00000000000000000000000000000044_00000000000000000000000000000033_00000000000000000000000000000022_00000000000000000000000000000011
B = 0x00000000000000000000000000000054_00000000000000000000000000000053_00000000000000000000000000000052_00000000000000000000000000000051
C = 0x00000000000000000000000000000074_00000000000000000000000000000073_00000000000000000000000000000072_00000000000000000000000000000071
D = 0x00000000000000000000000000000094_00000000000000000000000000000093_00000000000000000000000000000092_00000000000000000000000000000091
MIXED = 0x00000000000000000000000000000094_00000000000000000000000000000033_00000000000000000000000000000022_00000000000000000000000000000091
REVERSED_A = 0x00000000000000000000000000000011_00000000000000000000000000000022_00000000000000000000000000000033_00000000000000000000000000000044
ACCESS = TargetEffect.ACCESS
SUPPRESSED = TargetEffect.SUPPRESSED
NO_EDGE = TargetEffect.NO_EDGE


def write(uid, way, set_index, payload):
    return MainRequest(uid, True, True, True, way, set_index, payload)


def read(uid, way, set_index):
    return MainRequest(uid, True, True, False, way, set_index, 0)


def raw_write(uid, data):
    return MbistCommand(
        uid=uid, request=True, all_slices=False, array=0x1B,
        read=False, write=True, address=0, read_address=0,
        byte_enable=True, data=data,
    )


def assert_window(actual, expected):
    assert actual == expected, "planned read-window fields differ"
    if expected.qualified and expected.payload is not None:
        # Independently bind the response record to the fixed expected window.
        assert actual.response() == ReadResponse(
            expected.uid, expected.epoch, expected.cycle, expected.tick,
            expected.payload, expected.error,
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_oracle_scope_binds_current_configuration_units_and_open_boundaries():
    assert ORACLE_SCOPE.baseline == "public-9b0eeb0a5"
    assert ORACLE_SCOPE.commit == "9b0eeb0a578200b0cff50e0f03f10d459adef1ab"
    assert ORACLE_SCOPE.config == "DefaultConfig"
    assert ORACLE_SCOPE.top == "DataStorage"
    assert ORACLE_SCOPE.confirmed_behavior_inputs == ()
    assert MAIN_READ_BASIS == ORACLE_SCOPE.ordinary_basis
    assert "inferred" in ORACLE_SCOPE.ordinary_basis
    assert "inferred" in ORACLE_SCOPE.ecc_basis
    assert "OPEN" in ORACLE_SCOPE.mbist_basis
    assert set(ORACLE_SCOPE.open_boundaries) == {
        "OPEN-PARENT-CONTRACT",
        "OPEN-ECC-CONTRACT",
        "OPEN-MBIST-CONTRACT",
        "OPEN-DFT-MACRO",
    }
    for token in ("UID", "512-bit", "128-bit", "137 bits", "bank=set[0]"):
        assert token in ORACLE_SCOPE.identity_and_units
    assert "SUPPRESSED" in ORACLE_SCOPE.state_model
    assert "quiet reset" in ORACLE_SCOPE.state_model


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_checker_pairs_exact_response_with_wrong_payload_error_phase_and_identity():
    checker = DataStorageChecker()
    checker.offer("read-a")
    checker.accept("read-a", Stamp(0, "read-a", 1, 2))
    expected = ReadResponse("read-a", 0, 2, 4, A, False)
    comparison = {
        "basis": MAIN_READ_BASIS,
        "checkpoint": "C-READ-WINDOW",
        "phase": "rising-sample",
    }

    for wrong in (
        replace(expected, payload=B),
        replace(expected, error=True),
        replace(expected, cycle=3, tick=6),
        replace(expected, epoch=1),
    ):
        with pytest.raises(AssertionError):
            checker.complete(
                "read-a", expected=expected, actual=wrong, **comparison,
            )
        assert checker.outstanding == {"read-a"}

    with pytest.raises(ValueError, match="expected read identity and phase"):
        checker.complete(
            "read-a", expected=replace(expected, uid="read-b"),
            actual=expected, **comparison,
        )
    assert checker.outstanding == {"read-a"}

    checker.complete(
        "read-a", expected=expected, actual=expected, **comparison,
    )
    assert not checker.outstanding
    checker.finish()
    with pytest.raises(ValueError, match="no live completion obligation"):
        checker.complete(
            "read-a", expected=expected, actual=expected, **comparison,
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_checker_payload_mask_limits_comparison_to_known_diagnostic_lanes():
    checker = DataStorageChecker()
    checker.offer("masked-read")
    checker.accept("masked-read", Stamp(0, "masked-read", 1, 2))
    expected = ReadResponse("masked-read", 0, 2, 4, 0x11, False)
    actual = replace(expected, payload=A)

    checker.complete(
        "masked-read", expected=expected, actual=actual,
        basis=MAIN_READ_BASIS, checkpoint="C-READ-HAZARD",
        phase="rising-sample", payload_mask=0xFF,
    )
    assert not checker.outstanding
    checker.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_checker_rejects_duplicate_identity_and_unsettled_obligation():
    checker = DataStorageChecker()
    checker.offer("lost")
    with pytest.raises(ValueError, match="reused transaction uid"):
        checker.offer("lost")
    checker.accept("lost", Stamp(0, "lost", 1, 2))

    with pytest.raises(AssertionError, match="unsettled accepted transaction UIDs"):
        checker.finish()
    assert checker.outstanding == {"lost"}
    checker.cancel("lost")
    checker.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_bank_way_slice_and_address_history(data_storage_reference_model):
    m = data_storage_reference_model
    m.step(1, 12, write("a", 0, 0, A))
    m.step(2, 14, write("b", 0, 1, B))
    m.step(3, 16, write("c", 1, 0, C))
    m.step(4, 18)
    # Explicit coordinates derived from the launch address contract.
    assert [m.slice_payload(0, 0, i) for i in range(4)] == [0x11, 0x22, 0x33, 0x44]
    assert [m.slice_payload(1, 0, i) for i in range(4)] == [0x51, 0x52, 0x53, 0x54]
    assert [m.slice_payload(0, 512, i) for i in range(4)] == [0x71, 0x72, 0x73, 0x74]
    assert [m.slice_payload(0, 1, i) for i in range(4)] == [None] * 4

    # N=5 followed immediately by a distinct-bank read at N=6.
    first = m.step(5, 20, read("read-a", 0, 0))
    assert first.offered_uid == "read-a"
    assert first.ingress_bank == 0
    assert first.target_effects == (ACCESS,) * 4
    assert_window(first.window, ReadWindow(0, 5, 20, None, None, 0, False, False))
    expected_a = ReadWindow(0, 6, 22, "read-a", 0, A, False, True)
    actual_a = m.step(6, 22, read("read-b", 0, 1)).window
    assert_window(actual_a, expected_a)
    assert_window(m.step(7, 24, read("read-c", 1, 0)).window,
                  ReadWindow(0, 7, 24, "read-b", 1, B, False, True))
    assert_window(m.step(8, 26).window,
                  ReadWindow(0, 8, 26, "read-c", 0, C, False, True))
    assert_window(m.step(9, 28).window,
                  ReadWindow(0, 9, 28, None, None, 0, False, False))

    # Frozen wrong-answer variants use values from the other input histories.
    # Dropping bank or way identity, reversing slices, or shifting the identity
    # or window must each fail the same comparison that accepts the good case.
    for wrong in (
        replace(expected_a, payload=B),
        replace(expected_a, payload=C),
        replace(expected_a, payload=REVERSED_A),
        replace(expected_a, bank=1),
        replace(expected_a, uid="read-b"),
        replace(expected_a, epoch=1),
        replace(expected_a, cycle=5),
        replace(expected_a, tick=24),
        replace(expected_a, qualified=False),
    ):
        with pytest.raises(AssertionError, match="planned read-window fields differ"):
            assert_window(wrong, expected_a)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_unknown_zero_and_endpoint_words(data_storage_reference_model):
    m = data_storage_reference_model
    # Unwritten address 1 is unknown, including error status.
    m.step(1, 2, read("unknown", 0, 2))
    unknown = m.step(2, 4).window
    assert_window(unknown, ReadWindow(0, 2, 4, "unknown", 0, None, None, True))
    with pytest.raises(ValueError, match="contains unknown slice data or error status"):
        unknown.response()

    # The last way/set pairs map to local word 4095 in distinct banks.
    # Set both outer payload bits and wide interior slice bits.
    endpoint = 0x80000000000000000000000000000004_40000000000000000000000000000003_20000000000000000000000000000002_10000000000000000000000000000001
    m.step(3, 6, write("zero", 7, 1022, 0))
    m.step(4, 8, write("last", 7, 1023, endpoint))
    assert [m.slice_payload(0, 4095, i) for i in range(4)] == [0, 0, 0, 0]
    assert [m.slice_payload(1, 4095, i) for i in range(4)] == [
        (1 << 124) | 1, (1 << 125) | 2, (1 << 126) | 3, (1 << 127) | 4,
    ]
    assert m.slice_payload(1, 4094, 0) is None

    m.step(5, 10, read("read-zero", 7, 1022))
    zero = m.step(6, 12, read("read-last", 7, 1023)).window
    assert_window(zero, ReadWindow(0, 6, 12, "read-zero", 0, 0, False, True))
    assert_window(m.step(7, 14).window,
                  ReadWindow(0, 7, 14, "read-last", 1, endpoint, False, True))
    empty = m.step(8, 16).window
    assert_window(empty, ReadWindow(0, 8, 16, None, None, 0, False, False))
    assert (zero.payload, zero.error) == (empty.payload, empty.error)
    with pytest.raises(ValueError, match="no qualified ordinary read"):
        empty.response()
    with pytest.raises(ValueError, match="12-bit unsigned field"):
        m.slice_payload(0, 4096, 0)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_partial_access_reset_and_explicit_reissue(data_storage_reference_model):
    m = data_storage_reference_model
    m.step(1, 2, write("a", 0, 0, A))
    m.step(2, 4, write("b", 0, 1, B))
    m.step(3, 6, write("c", 1, 0, C))
    m.step(4, 8)
    partial = m.step(5, 10, write("d-partial", 0, 0, D),
                     diagnostic=True, target_effects=(ACCESS, SUPPRESSED, NO_EDGE, ACCESS))
    assert partial.target_effects == (ACCESS, SUPPRESSED, NO_EDGE, ACCESS)
    m.step(6, 12)
    m.step(7, 14, read("partial-read", 0, 0))
    assert_window(m.step(8, 16).window,
                  ReadWindow(0, 8, 16, "partial-read", 0, MIXED, False, True))
    # All slices lack a planned edge: no new data, including after idle/reset.
    m.step(9, 18, write("no-edge", 0, 0, B), diagnostic=True,
           target_effects=(NO_EDGE,) * 4)
    m.step(10, 20)
    m.step(11, 22, read("cancel-me", 0, 0))
    with pytest.raises(ValueError, match="quiet reset must name pending read UIDs"):
        m.quiet_reset(12, 24, cancel_read_uids=("wrong-uid",))
    assert m.epoch == 0
    assert_window(m.quiet_reset(12, 24, cancel_read_uids=("cancel-me",)),
                  ReadWindow(1, 12, 24, None, None, 0, False, False))
    with pytest.raises(ValueError, match="reused transaction uid 'cancel-me'"):
        m.step(13, 26, read("cancel-me", 0, 0))
    m.step(13, 26, read("after-reset", 0, 0))
    assert_window(m.step(14, 28, read("bank-one", 0, 1)).window,
                  ReadWindow(1, 14, 28, "after-reset", 0, MIXED, False, True))
    assert_window(m.step(15, 30, read("way-one", 1, 0)).window,
                  ReadWindow(1, 15, 30, "bank-one", 1, B, False, True))
    assert_window(m.step(16, 32).window,
                  ReadWindow(1, 16, 32, "way-one", 0, C, False, True))
    m.step(17, 34, write("d-reissued", 0, 0, D))
    m.step(18, 36)
    m.step(19, 38, read("after-reissue", 0, 0))
    assert_window(m.step(20, 40).window,
                  ReadWindow(1, 20, 40, "after-reissue", 0, D, False, True))


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("enable,valid", [(False, True), (True, False), (False, False)])
def test_unqualified_inputs_and_illegal_plan_controls(data_storage_reference_model, enable, valid):
    m = data_storage_reference_model
    m.step(1, 2, write("initial", 0, 0, A))
    m.step(2, 4)
    unqualified = replace(write("inactive", 0, 0, B), enable=enable, valid=valid)
    if enable != valid:
        with pytest.raises(ValueError, match="mixed ordinary qualification requires diagnostic=True"):
            m.step(3, 6, unqualified)
    with pytest.raises(ValueError, match="target effects require qualified input"):
        m.step(3, 6, unqualified, diagnostic=True, target_effects=(ACCESS,) * 4)
    result = m.step(3, 6, unqualified, diagnostic=enable != valid)
    assert result.offered_uid == "inactive"
    assert result.ingress_bank is None
    assert result.target_effects == ()
    assert_window(result.window, ReadWindow(0, 3, 6, None, None, 0, False, False))

    next_read = read("verify-inactive", 0, 0)
    with pytest.raises(ValueError, match="record each main rising edge"):
        m.step(5, 10, next_read)
    with pytest.raises(ValueError, match="record each main rising edge"):
        m.step(4, 9, next_read)
    with pytest.raises(ValueError, match="diagnostic access requires an explicit four-slice"):
        m.step(4, 8, next_read, diagnostic=True)
    with pytest.raises(ValueError, match="one TargetEffect per bank-local slice"):
        m.step(4, 8, next_read, diagnostic=True, target_effects=(ACCESS,))
    with pytest.raises(ValueError, match="partial or missing target access requires diagnostic=True"):
        m.step(4, 8, next_read, target_effects=(ACCESS, SUPPRESSED, ACCESS, ACCESS))
    m.step(4, 8, next_read)
    adjacent = read("same-bank", 0, 0)
    with pytest.raises(ValueError, match="adjacent same-bank ordinary traffic requires diagnostic=True"):
        m.step(5, 10, adjacent)
    # Failed plans have not changed the expected edge or consumed the UID.
    assert_window(m.step(5, 10).window,
                  ReadWindow(0, 5, 10, "verify-inactive", 0, A, False, True))
    m.step(6, 12, adjacent)
    actual = m.step(7, 14, write("explicit-hazard", 1, 0, C), diagnostic=True,
                    target_effects=(ACCESS,) * 4).window
    assert_window(actual, ReadWindow(0, 7, 14, "same-bank", 0, C, False, False))
    with pytest.raises(ValueError, match="no qualified ordinary read"):
        actual.response()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_raw_word_view_and_ordinary_view_invalidation(data_storage_reference_model):
    m = data_storage_reference_model
    m.step(1, 2, write("ordinary", 0, 0, A))
    m.step(2, 4, write("other-bank", 0, 1, B))
    m.step(3, 6, write("other-address", 0, 2, C))
    m.step(4, 8)
    command = raw_write("raw", (1 << 136) | 0x5A)
    coords = dict(bank=0, address=0, slice_index=0)
    assert m.raw_word(**coords) is None
    m.plan_raw_write(command, **coords, effect=NO_EDGE)
    assert m.raw_word(**coords) is None
    assert m.slice_payload(0, 0, 0) == 0x11
    m.plan_raw_write(replace(command, uid="raw-reissued"), **coords, effect=ACCESS)
    assert m.raw_word(**coords) == (1 << 136) | 0x5A
    assert m.slice_payload(0, 0, 0) is None
    assert m.slice_payload(0, 0, 1) == 0x22
    assert m.slice_payload(0, 1, 0) == 0x71
    assert m.slice_payload(1, 0, 0) == 0x51
    assert m.raw_word(0, 0, 1) is None
    assert m.raw_word(0, 1, 0) is None
    assert m.raw_word(1, 0, 0) is None
    # The raw input is opaque, not an assumed mathematical codeword.
    m.plan_raw_write(raw_write("blocked", 0), **coords, effect=SUPPRESSED)
    assert m.raw_word(**coords) == command.data
    with pytest.raises(ValueError, match="raw write requires a write input"):
        m.plan_raw_write(replace(command, write=False), **coords, effect=ACCESS)
    with pytest.raises(ValueError, match="137-bit unsigned field"):
        m.plan_raw_write(raw_write("too-wide", 1 << 137), **coords, effect=ACCESS)
    m.step(5, 10, read("opaque", 0, 0))
    with pytest.raises(ValueError, match="isolated MBIST history"):
        m.plan_raw_write(raw_write("overlap", 0), **coords, effect=ACCESS)
    opaque = m.step(6, 12).window
    assert_window(opaque, ReadWindow(0, 6, 12, "opaque", 0, None, None, True))
    with pytest.raises(ValueError, match="contains unknown slice data or error status"):
        opaque.response()
    m.step(7, 14, write("reinitialize", 0, 0, D))
    assert m.raw_word(**coords) is None
    assert m.slice_payload(0, 0, 0) == 0x91
    m.step(8, 16)
    m.step(9, 18, read("known-again", 0, 0))
    assert_window(m.step(10, 20).window,
                  ReadWindow(0, 10, 20, "known-again", 0, D, False, True))


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("repeat", [0, 1])
def test_fixture_starts_without_uid_history_epoch_or_cached_words(data_storage_reference_model, repeat):
    # Both cases deliberately reuse the same UID and coordinates.
    m = data_storage_reference_model
    assert m.epoch == 0
    assert m.slice_payload(0, 0, 0) is None
    assert m.raw_word(1, 4095, 3) is None
    assert_window(m.step(1, 2, write("repeat-case-uid", 0, 0, A)).window,
                  ReadWindow(0, 1, 2, None, None, 0, False, False))
    command = replace(raw_write("repeat-raw", repeat + 1), array=0x22,
                      address=4095, read_address=4095)
    m.plan_raw_write(command, bank=1, address=4095, slice_index=3, effect=ACCESS)
    assert m.raw_word(1, 4095, 3) == repeat + 1
    m.quiet_reset(2, 4)
    assert m.epoch == 1
    assert m.slice_payload(0, 0, 0) == 0x11


# Fixed solutions for synthetic Hamming positions 1..136 and overall parity
# at 137. Information bit 0 is position 3; its check positions are 1 and 2.
# Info positions 3, 5, 136 have XOR 142 = 2+4+8+128.
# The seven corresponding set bits require overall parity at position 137.
@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.scenario("S-ECC-MATH")
@pytest.mark.parametrize("payload,positions", [
    pytest.param(0, (), id="zero"),
    pytest.param(1, (1, 2, 3, 137), id="information-bit-zero"),
    pytest.param((1 << 127) | 3, (2, 3, 4, 5, 8, 128, 136, 137), id="nonzero-endpoint"),
])
@pytest.mark.parametrize("flips,syndrome,odd,payload_xor,error", [
    pytest.param((), 0, False, 0, False, id="clean"),
    pytest.param((3,), 3, True, 1, True, id="information"),
    pytest.param((4,), 4, True, 0, True, id="hamming-check"),
    pytest.param((137,), 0, True, 0, True, id="overall-check"),
    pytest.param((3, 4), 7, False, 1, True, id="information-and-check"),
    pytest.param((3, 137), 3, False, 1, True, id="information-and-overall"),
    pytest.param((4, 137), 4, False, 0, True, id="check-and-overall"),
])
def test_math_ecc_fixed_vectors(payload, positions, flips, syndrome, odd, payload_xor, error):
    expected_word = sum(1 << (p - 1) for p in positions)
    assert encode_math_ecc(payload) == expected_word
    # Inspect the independently specified codeword, not the encoder's result.
    received = expected_word ^ sum(1 << (p - 1) for p in flips)
    result = inspect_math_ecc(received)
    assert result.raw_payload == payload ^ payload_xor
    assert result.syndrome == syndrome
    assert result.odd_parity is odd
    assert result.error is error


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.scenario("S-ECC-MATH")
def test_math_ecc_wrong_error_predicates_are_distinguished():
    # For zero baseline, positions 3+4 give syndrome 7 and even total parity;
    # position 137 alone gives zero syndrome and odd total parity.
    clean = inspect_math_ecc(0)
    double = inspect_math_ecc(0xC)
    overall = inspect_math_ecc(1 << 136)

    def parity_only(result):
        return result.odd_parity

    def syndrome_only(result):
        return result.syndrome != 0

    assert (clean.error, double.error, overall.error) == (False, True, True)
    assert (parity_only(clean), parity_only(double), parity_only(overall)) == (False, False, True)
    assert (syndrome_only(clean), syndrome_only(double), syndrome_only(overall)) == (False, True, False)
