import pytest

from suites.soc.aia.testbenches.imsic_wrap.checker import machine_topei


SELECTORS = (0x70, 0x72, 0x80, 0x82, 0x84, 0x86, 0xC0, 0xC2, 0xC4, 0xC6)
ALL_ONES = (1 << 64) - 1


def _inferred_register_value(selector, written):
    if selector == 0x70:
        return written & 1
    if selector in (0x80, 0xC0):
        return written & ~1
    return written


@pytest.mark.uncertain(
    reason=(
        "Wrapper CSR address, privilege, guest-file and write-operation mapping "
        "is inferred from public-9b0eeb0a5 RTL because the independent contract is missing."
    ),
    reference="ut_project/docs/spec/design/IMSIC_WRAP.md#职责与验收边界",
)
async def test_inferred_csr_write_and_selection(imsic_wrap_env):
    env = imsic_wrap_env
    await env.reset_pulse()
    for file in range(9):
        for selector in SELECTORS:
            for written in (0, ALL_ONES):
                await env.write(selector, written, file=file)
                observed = await env.read(selector, file=file)
                expected = _inferred_register_value(selector, written)
                assert observed == expected, (
                    f"file={file} selector={selector:#x} "
                    f"observed={observed:#x} expected={expected:#x}"
                )

    await env.write(0x80, 0, file=0)
    await env.write(0x80, 0xAAAA_AAAA_AAAA_AAAA, file=0, op=2)
    assert await env.read(0x80, file=0) == (0xAAAA_AAAA_AAAA_AAAA & ~1)
    await env.write(0x80, 0xAAAA_AAAA_AAAA_AAAA, file=0, op=3)
    assert await env.read(0x80, file=0) == 0

    await env.write(0x72, 0, file=0)
    await env.write(0x72, 0x5555_5555_5555_5555, file=0, op=2)
    assert await env.read(0x72, file=0) == 0x5555_5555_5555_5555
    await env.write(0x72, 0x5555_5555_5555_5555, file=0, op=3)
    assert await env.read(0x72, file=0) == 0

    await env.access(0x80, priv=0, virt=0, expect_illegal=True)
    await env.access(0x80, priv=1, virt=1, guest=0, expect_illegal=True)
    await env.access(0x80, priv=1, virt=1, guest=8, expect_illegal=True)
    await env.access(0x80, op=0, expect_illegal=True)
    await env.access(0x81, expect_illegal=True)


@pytest.mark.uncertain(
    reason=(
        "MSI payload timing, per-file TOPEI selection and claim ordering are "
        "inferred from public-9b0eeb0a5 RTL and the existing AIA TOPEI oracle; "
        "the independent wrapper contract is missing."
    ),
    reference="ut_project/docs/spec/verification/IMSIC_WRAP.md#范围与假设",
)
async def test_inferred_multigroup_msi_claim(imsic_wrap_env):
    env = imsic_wrap_env
    await env.write(0x70, 1, file=0)
    await env.write(0x72, 0, file=0)
    for selector in (0xC0, 0xC2, 0xC4, 0xC6):
        await env.write(selector, ALL_ONES, file=0)

    for interrupt_id in (0x42, 0x82, 0xC2):
        await env.send_msi(interrupt_id)
        for _ in range(3):
            await env.tick()
        expected = (interrupt_id << 16) | interrupt_id
        assert await env.observe_topei(0) == expected

        await env.claim_interrupt(0)
        for _ in range(3):
            await env.tick()
        assert await env.observe_topei(0) == 0


@pytest.mark.uncertain(
    reason=(
        "MSI payload timing, per-file TOPEI selection and claim ordering are "
        "inferred from public-9b0eeb0a5 RTL and the existing AIA TOPEI oracle; "
        "the independent wrapper contract is missing."
    ),
    reference="ut_project/docs/spec/verification/IMSIC_WRAP.md#范围与假设",
)
async def test_inferred_msi_claim_and_reset(imsic_wrap_env):
    env = imsic_wrap_env
    await env.reset_pulse()
    for file in range(9):
        await env.write(0x70, 1, file=file)
        await env.write(0x72, 0, file=file)
        await env.write(0xC0, ALL_ONES & ~1, file=file)
        await env.write(0x80, 0, file=file)

        await env.send_msi((file << 8) | 2)
        await env.send_msi((file << 8) | 7)
        for _ in range(3):
            sample = await env.tick()
        assert sample["pending"].as_int() & (1 << file), (
            f"file={file} pending={sample['pending'].as_int():#x}"
        )
        actual = await env.observe_topei(file)
        expected = machine_topei(ALL_ONES & ~1, 0x84)
        assert actual == expected == 0x0002_0002

        await env.claim_interrupt(file)
        for _ in range(3):
            await env.tick()
        actual = await env.observe_topei(file)
        assert actual == 0x0007_0007

        await env.claim_interrupt(file)
        for _ in range(3):
            await env.tick()
        assert await env.observe_topei(file) == 0

    env.drive_msi_request(0x0002)
    await env.tick()
    await env.tick()
    env.drive_reset(1)
    await env.tick()
    env.drive_msi_request(0, valid=False)
    env.drive_reset(0)
    for _ in range(6):
        await env.tick()
    assert env.sample_msi_ack() == 0
    for selector in SELECTORS:
        assert await env.read(selector, file=0) == 0
