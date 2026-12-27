import pytest

from suites.soc.aia.testbenches.imsic.checker import (
    expected_claim,
    expected_msi_pending,
    expected_pending_mask,
    expected_topei,
    expected_write,
)
from suites.soc.aia.testbenches.imsic.coverage import ProtocolCoverage
from suites.soc.aia.testbenches.imsic.transactions import (
    EIDELIVERY,
    EIP_WORDS,
    EIE_WORDS,
    EITHRESHOLD,
    InterruptFile,
    MsiSource,
    identities_to_words,
)

ALL_ONES = (1 << 64) - 1
FILES = (
    ("m", 0),
    ("s", 0),
    ("vs", 1),
    ("vs", 2),
    ("vs", 3),
    ("vs", 4),
    ("vs", 5),
    ("vs", 6),
    ("vs", 7),
)
MSI_IDENTITIES = (1, 63, 64, 127, 128, 191, 192, 255)
CLAIM_IDENTITIES = (1, 63, 64, 127, 128, 191, 192, 255)


def _files(env):
    return [InterruptFile(env, mode, guest) for mode, guest in FILES]


def _pattern(file_index, selector_index):
    return (
        (0x0123456789ABCDEF * (file_index + 1))
        ^ (0x1111111111111111 * (selector_index + 1))
    ) & ALL_ONES


def _set_mask(file_index, selector_index):
    return (
        (0x0F0F0F0F0F0F0F0F * (file_index + 1))
        ^ (0x0101010101010101 * selector_index)
    ) & ALL_ONES


def _clear_mask(file_index, selector_index):
    return (
        (0x3333333333333333 * (file_index + 1))
        ^ (0x1010101010101010 * selector_index)
    ) & ALL_ONES


def _top_field(sample, file_index):
    key = "mtopei" if file_index == 0 else "stopei" if file_index == 1 else "vstopei"
    return sample[key].as_int()


@pytest.mark.uncertain(
    reason=(
        "AIA indirect-register semantics are independent, but this baseline's "
        "CSR privilege table, write-operation encoding, response validity on "
        "illegal access and producer timing are inferred from the exposed RTL interface."
    ),
    reference="RISC-V AIA v1.0 IMSIC; ut_project/docs/spec/design/IMSIC.md#验收和证据边界",
)
@pytest.mark.api
@pytest.mark.scenario("SC-CSR")
@pytest.mark.scenario("SC-WRITE")
def test_csr_write_routes_and_reserved_bits(imsic_env, imsic_check):
    env = imsic_env
    ut_check = imsic_check
    files = _files(env)
    coverage = ProtocolCoverage()
    initial_expected = []
    initial_actual = []
    final_expected = []
    final_actual = []
    marker_expected = []
    marker_actual = []
    no_write_illegal = []

    selectors = EIE_WORDS + EIP_WORDS
    for file in files:
        coverage.observe_route(file.file_index)
        file.write(EIDELIVERY, 1)
        assert file.read(EIDELIVERY) == 1
        file.write(EIDELIVERY, 0)
        assert file.read(EIDELIVERY) == 0
        file.write(EIDELIVERY, 1)
        file.write(EITHRESHOLD, 0x123456789ABCDEF0)
        assert file.read(EITHRESHOLD) == 0x123456789ABCDEF0
        file.write(EITHRESHOLD, 0)
        assert file.read(EITHRESHOLD) == 0

        expected_by_selector = {}
        for selector_index, selector in enumerate(selectors):
            base = _pattern(file.file_index, selector_index)
            file.write(selector, base, operation=1)
            coverage.observe_write(1)
            expected = expected_write(0, base, 1, selector=selector)
            observed = file.read(selector)
            expected_by_selector[selector] = expected
            initial_expected.append(expected)
            initial_actual.append(observed)

            set_bits = _set_mask(file.file_index, selector_index)
            file.set_bits(selector, set_bits)
            coverage.observe_write(2)
            expected = expected_write(expected, set_bits, 2, selector=selector)
            assert file.read(selector) == expected
            expected_by_selector[selector] = expected

            clear_bits = _clear_mask(file.file_index, selector_index)
            file.clear_bits(selector, clear_bits)
            coverage.observe_write(3)
            expected = expected_write(expected, clear_bits, 3, selector=selector)
            assert file.read(selector) == expected
            expected_by_selector[selector] = expected

            samples = env.csr_transaction(
                selector,
                data=ALL_ONES,
                write=True,
                operation=0,
                **file._access_kwargs(),
            )
            coverage.observe_write(0)
            no_write_illegal.append(
                int(any(sample["illegal"].as_int() for sample in samples))
            )
            assert file.read(selector) == expected

        final_expected.extend(expected_by_selector[selector] for selector in selectors)
        final_actual.extend(file.read(selector) for selector in selectors)
        marker_expected.append(expected_by_selector[EIE_WORDS[0]])
        marker_actual.append(file.read(EIE_WORDS[0]))

    ut_check("M-WRITE-1", expected=tuple(initial_expected), actual=tuple(initial_actual))
    ut_check("M-WRITE-2", expected=tuple(final_expected), actual=tuple(final_actual))
    ut_check("M-CSR-2", expected=tuple(marker_expected), actual=tuple(marker_actual))

    legal_samples = env.csr_transaction(EIDELIVERY, priv=3, virt=0, guest=0)
    legal_valid = sum(sample["valid"].as_int() for sample in legal_samples)
    legal_illegal = int(any(sample["illegal"].as_int() for sample in legal_samples))
    invalid_cases = (
        dict(priv=2, virt=0, guest=0),
        dict(priv=1, virt=1, guest=0),
        dict(priv=1, virt=1, guest=8),
    )
    invalid_valid = []
    invalid_illegal = []
    for context in invalid_cases:
        samples = env.csr_transaction(EIDELIVERY, **context)
        invalid_valid.append(sum(sample["valid"].as_int() for sample in samples))
        invalid_illegal.append(int(any(sample["illegal"].as_int() for sample in samples)))
    ut_check(
        "M-CSR-1",
        expected=(1, 1, 1, 1),
        actual=(legal_valid, *invalid_valid),
    )
    ut_check(
        "M-CSR-3",
        expected=(0, 1, 1, 1) + tuple([1] * len(no_write_illegal)),
        actual=(legal_illegal, *invalid_illegal, *no_write_illegal),
    )
    env.idle()


@pytest.mark.uncertain(
    reason=(
        "AIA MSI pending semantics are independent, but the 12-bit request "
        "encoding, synchronizer latency and bounded ack window lack a baseline "
        "producer/consumer contract."
    ),
    reference="RISC-V AIA v1.0 IMSIC; ut_project/docs/spec/design/IMSIC.md#验收和证据边界",
)
@pytest.mark.api
@pytest.mark.scenario("SC-MSI")
@pytest.mark.scenario("SC-PRIORITY")
def test_msi_routing_acceptance_and_notification(imsic_env, imsic_check):
    env = imsic_env
    ut_check = imsic_check
    files = _files(env)
    msi = MsiSource(env)
    coverage = ProtocolCoverage()
    enabled = [ALL_ONES & ~1, ALL_ONES, ALL_ONES, ALL_ONES]
    pending_by_file = {index: [0, 0, 0, 0] for index in range(9)}
    accepted_expected = []
    accepted_actual = []
    route_expected = []
    route_actual = []
    notification_expected = []
    notification_actual = []

    for file in files:
        file.configure(enabled, [0, 0, 0, 0], threshold=0, delivery=1)
        coverage.observe_route(file.file_index)
        for identity in MSI_IDENTITIES:
            ack_cycles, release_cycles = msi.send(file.file_index, identity)
            accepted_expected.append(True)
            accepted_actual.append(ack_cycles >= 1 and release_cycles >= 1)
            pending_by_file[file.file_index] = expected_msi_pending(
                pending_by_file[file.file_index], identity
            )
            expected_words = tuple(pending_by_file[file.file_index])
            observed_words = tuple(file.read_words(EIP_WORDS))
            route_expected.append((file.file_index, identity, expected_words))
            route_actual.append((file.file_index, identity, observed_words))

            file_tops = [
                expected_topei(enabled, pending_by_file[index], threshold=0)
                for index in range(9)
            ]
            expected_mask = expected_pending_mask(file_tops)
            actual_mask = env.outputs.sample()["pending"].as_int()
            notification_expected.append(expected_mask)
            notification_actual.append(actual_mask)

    ut_check("M-MSI-1", expected=tuple(accepted_expected), actual=tuple(accepted_actual))
    ut_check("M-MSI-2", expected=tuple(route_expected), actual=tuple(route_actual))
    ut_check(
        "M-PRIORITY-2",
        expected=tuple(notification_expected),
        actual=tuple(notification_actual),
    )


@pytest.mark.uncertain(
    reason=(
        "AIA claim semantics are independent, but the exact claim pulse phase, "
        "same-cycle arbitration and virtual-context timing are inferred from "
        "the exposed RTL interface."
    ),
    reference="RISC-V AIA v1.0 IMSIC; ut_project/docs/spec/design/IMSIC.md#验收和证据边界",
)
@pytest.mark.api
@pytest.mark.scenario("SC-CLAIM")
def test_claim_clears_priority_and_preserves_other_files(imsic_env, imsic_check):
    env = imsic_env
    ut_check = imsic_check
    files = _files(env)
    coverage = ProtocolCoverage()
    enabled = identities_to_words(range(1, 256))
    pending_words = identities_to_words(CLAIM_IDENTITIES)
    pending_by_file = {index: list(pending_words) for index in range(9)}
    for file in files:
        file.configure(enabled, pending_words, threshold=0, delivery=1)

    expected_masks = [expected_pending_mask([
        expected_topei(enabled, pending_by_file[index], threshold=0)
        for index in range(9)
    ])]
    actual_masks = [env.outputs.sample()["pending"].as_int()]
    claimed_expected = []
    claimed_actual = []
    remaining_expected = []
    remaining_actual = []

    for file in files:
        coverage.observe_claim(file.file_index)
        for _ in CLAIM_IDENTITIES:
            expected_top, updated = expected_claim(
                enabled, pending_by_file[file.file_index], threshold=0
            )
            before, _accepted, after = file.claim()
            claimed_expected.append(expected_top)
            claimed_actual.append(_top_field(before, file.file_index))
            pending_by_file[file.file_index] = updated
            next_top = expected_topei(enabled, updated, threshold=0)
            remaining_expected.append(next_top)
            remaining_actual.append(_top_field(after, file.file_index))

            file_tops = [
                expected_topei(enabled, pending_by_file[index], threshold=0)
                for index in range(9)
            ]
            expected_masks.append(expected_pending_mask(file_tops))
            actual_masks.append(after["pending"].as_int())
        final_words = tuple(file.read_words(EIP_WORDS))
        remaining_expected.append((file.file_index, "eip", (0, 0, 0, 0)))
        remaining_actual.append((file.file_index, "eip", final_words))

    ut_check("M-CLAIM-1", expected=tuple(claimed_expected), actual=tuple(claimed_actual))
    ut_check(
        "M-CLAIM-2",
        expected=tuple(remaining_expected + expected_masks),
        actual=tuple(remaining_actual + actual_masks),
    )


@pytest.mark.uncertain(
    reason=(
        "AIA reset values are independent, but asynchronous assertion, per-domain "
        "release and in-flight cancellation timing lack a baseline reset contract."
    ),
    reference="RISC-V AIA v1.0 IMSIC; ut_project/docs/spec/design/IMSIC.md#验收和证据边界",
)
@pytest.mark.api
@pytest.mark.scenario("SC-RESET")
def test_reset_clears_state_and_recovers(imsic_env, imsic_check):
    env = imsic_env
    ut_check = imsic_check
    files = _files(env)
    msi = MsiSource(env)
    coverage = ProtocolCoverage()
    enabled = identities_to_words((5, 37, 130, 255))
    pending = identities_to_words((5, 37))
    files[0].configure(enabled, pending, threshold=0, delivery=1)
    files[1].configure(enabled, pending, threshold=0, delivery=1)
    assert env.outputs.sample()["pending"].as_int() & 0b11 == 0b11

    asserted, released = env.functional_reset()
    coverage.observe_reset(0)
    reset_values = []
    for sample in asserted + released:
        reset_values.append((
            sample["pending"].as_int(),
            sample["mtopei"].as_int(),
            sample["stopei"].as_int(),
            sample["vstopei"].as_int(),
            sample["ack"].as_int(),
        ))
    ut_check(
        "M-RESET-1",
        expected=tuple([(0, 0, 0, 0, 0)] * len(reset_values)),
        actual=tuple(reset_values),
    )
    for file in files[:2]:
        assert file.read(EIDELIVERY) == 0
        assert file.read(EITHRESHOLD) == 0
        assert file.read_words(EIE_WORDS) == [0, 0, 0, 0]
        assert file.read_words(EIP_WORDS) == [0, 0, 0, 0]

    files[0].write(EIDELIVERY, 1)
    files[0].write(EIE_WORDS[0], 1 << 5)
    msi.send(0, 37)
    assert files[0].read(EIP_WORDS[0]) == (1 << 37)

    asserted, released = env.functional_reset(
        msi_req=(2 << 8) | 17,
        pre_assert_cycles=2,
    )
    coverage.observe_reset(1)
    old_request_values = [
        (sample["pending"].as_int(), sample["ack"].as_int())
        for sample in asserted + released
    ]
    ut_check(
        "M-RESET-2",
        expected=tuple([(0, 0)] * len(old_request_values)),
        actual=tuple(old_request_values),
    )

    files[0].write(EIDELIVERY, 1)
    files[0].write(EIE_WORDS[0], 1 << 37)
    ack_cycles, release_cycles = msi.send(0, 37)
    assert ack_cycles >= 1 and release_cycles >= 1
    observed = files[0].read(EIP_WORDS[0])
    ut_check("M-RESET-3", expected=1 << 37, actual=observed)
